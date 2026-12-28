"""
Ohmetric: statistics for the self-citation validation (methods v0.4).

Reads the full reference lists collected by selfcite_validation.py
(pipeline/cache/selfcite_full.json) and reports how well sampled estimates
reproduce the full-set value. To match production (selfcite.py samples type
"article" only), reviews are dropped; their types are fetched once and cached.

Estimators compared with the full set of a journal's 2024-2025 articles:
  - the 20 newest articles (the method before v0.4)
  - random samples of 20, 30, 50 and 100 articles, 200 draws each (seeded)
Also reported: Bland-Altman agreement for the 50-article sample, distinct
versus all citation links, and the incoming self-citation share for the
citing year.

Writes pipeline/validation/selfcite_validation.json and .md.

Usage:
    OPENALEX_API_KEY=... python3 selfcite_validation_stats.py
"""
import json
import os
import random
import sys

import numpy as np
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selfcite as sc  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FULL = os.path.join(HERE, "cache", "selfcite_full.json")
DATA = os.path.join(HERE, "..", "data", "journals.json")
OUTD = os.path.join(HERE, "validation")
MIN_ARTICLES = 40     # journals need this many articles with references
DRAWS = 200
SEED = 20261228
CITING_YEAR = 2025


def add_types(full):
    """Fetch the OpenAlex type of every sampled work once and store it."""
    need = [a["id"] for v in full.values() for a in v["arts"] if "t" not in a]
    types = {}
    for k in range(0, len(need), 100):
        chunk = need[k:k + 100]
        d = sc.get("works", {"filter": "openalex_id:" + "|".join(chunk), "select": "id,type", "per_page": 100})
        for w in d["results"]:
            types[w["id"].rsplit("/", 1)[-1]] = w["type"]
    for v in full.values():
        for a in v["arts"]:
            if "t" not in a:
                a["t"] = types.get(a["id"], "unknown")
    if need:
        sc.save(FULL, full)


def share(arts, selfset):
    refs = {r for a in arts for r in a["r"]}
    return sum(1 for r in refs if r in selfset) / len(refs) if refs else np.nan


def link_share(arts, selfset):
    links = [r for a in arts for r in a["r"]]
    return sum(1 for r in links if r in selfset) / len(links) if links else np.nan


def spearman(x, y):
    """Spearman's rho with average ranks for ties (scipy); nan if either side is constant."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    if np.all(x == x[0]) or np.all(y == y[0]):
        return float("nan")
    return float(spearmanr(x, y).statistic)


def summarise(est, full_v, rng):
    d = est - full_v
    boots = []
    for _ in range(1000):
        i = rng.integers(0, len(full_v), len(full_v))
        boots.append(spearman(full_v[i], est[i]))
    return {"rho": spearman(full_v, est), "rho_ci": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            "mae_pts": float(np.median(np.abs(d)) * 100), "p90_abs_err_pts": float(np.percentile(np.abs(d), 90) * 100),
            "bias_pts": float(np.median(d) * 100)}


def main():
    full = json.load(open(FULL))
    add_types(full)
    rows = {r["id"]: r for r in json.load(open(DATA, encoding="utf-8"))["sources"]}
    J = []
    for sid, v in full.items():
        arts = [a for a in v["arts"] if a["r"] and a.get("t") == "article"]
        if len(arts) >= MIN_ARTICLES:
            J.append((sid, arts, set(v["self"])))
    full_v = np.array([share(A, S) for _, A, S in J])
    rng = np.random.default_rng(SEED)
    rnd = random.Random(SEED)
    out = {"journals": len(J), "articles_only": True,
           "full_set": {"median_pct": float(np.median(full_v) * 100), "p90_pct": float(np.percentile(full_v, 90) * 100),
                        "max_pct": float(full_v.max() * 100)}}
    newest = np.array([share(sorted(A, key=lambda a: a["d"] or "", reverse=True)[:20], S) for _, A, S in J])
    out["newest_20"] = summarise(newest, full_v, rng)
    for k in (20, 30, 50, 100):
        draws = [np.array([share(rnd.sample(A, min(k, len(A))), S) for _, A, S in J]) for _ in range(DRAWS)]
        errs = [e - full_v for e in draws]  # all draws, the same ones used for rho
        out[f"random_{k}"] = {
            "rho_median": float(np.nanmedian([spearman(full_v, e) for e in draws])),
            "rho_draw_range": [float(np.nanpercentile([spearman(full_v, e) for e in draws], q)) for q in (2.5, 97.5)],
            "mae_pts": float(np.median([np.median(np.abs(d)) for d in errs]) * 100),
            "p90_abs_err_pts": float(np.median([np.percentile(np.abs(d), 90) for d in errs]) * 100),
            "journals_with_fewer_articles": int(sum(1 for _, A, _ in J if len(A) <= k)),
        }
        if k == 50:
            d = np.concatenate([e - full_v for e in draws]) * 100
            out["bland_altman_50"] = {"mean_diff_pts": float(d.mean()), "loa_pts": [float(d.mean() - 1.96 * d.std()), float(d.mean() + 1.96 * d.std())]}
    links = np.array([link_share(A, S) for _, A, S in J])
    out["distinct_vs_links"] = {"rho": spearman(full_v, links), "median_ratio": float(np.nanmedian(links / np.where(full_v > 0, full_v, np.nan)))}
    inc, outg = [], []
    for (sid, A, S), f in zip(J, full_v):
        r = rows.get(sid)
        c = next((p["c"] for p in r["series"] if p["y"] == CITING_YEAR), 0) if r else 0
        n = sum(1 for a in A if a["y"] == CITING_YEAR for x in a["r"] if x in S)
        if c >= 50:
            inc.append(n / c); outg.append(f)
    inc = np.array(inc)
    out["incoming"] = {"journals": len(inc), "median_pct": float(np.median(inc) * 100), "p90_pct": float(np.percentile(inc, 90) * 100),
                       "max_pct": float(inc.max() * 100), "rho_with_outgoing": spearman(np.array(outg), inc)}
    os.makedirs(OUTD, exist_ok=True)
    json.dump(out, open(os.path.join(OUTD, "selfcite_validation.json"), "w"), indent=1)
    md = [f"# Self-citation validation ({len(J)} journals, articles only)", "",
          "| Estimator | Spearman with full set | Median abs. error (pts) | 90th pct abs. error (pts) |", "|---|---|---|---|",
          f"| 20 newest | {out['newest_20']['rho']:.3f} [{out['newest_20']['rho_ci'][0]:.2f}, {out['newest_20']['rho_ci'][1]:.2f}] | {out['newest_20']['mae_pts']:.2f} | {out['newest_20']['p90_abs_err_pts']:.2f} |"]
    for k in (20, 30, 50, 100):
        o = out[f"random_{k}"]
        md.append(f"| random {k} | {o['rho_median']:.3f} [{o['rho_draw_range'][0]:.2f}, {o['rho_draw_range'][1]:.2f}] | {o['mae_pts']:.2f} | {o['p90_abs_err_pts']:.2f} |")
    ba = out["bland_altman_50"]
    md += ["", f"Bland-Altman, random 50 vs full: mean difference {ba['mean_diff_pts']:+.2f} pts, 95% limits of agreement {ba['loa_pts'][0]:+.2f} to {ba['loa_pts'][1]:+.2f} pts.",
           f"Distinct cited works vs all citation links: Spearman {out['distinct_vs_links']['rho']:.3f}.",
           f"Incoming self-citation {CITING_YEAR} ({out['incoming']['journals']} journals): median {out['incoming']['median_pct']:.1f}%, p90 {out['incoming']['p90_pct']:.1f}%, max {out['incoming']['max_pct']:.1f}%; Spearman with outgoing {out['incoming']['rho_with_outgoing']:.3f}."]
    open(os.path.join(OUTD, "selfcite_validation.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
