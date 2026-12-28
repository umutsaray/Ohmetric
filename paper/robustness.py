"""Section 7: inclusion thresholds (from cache/candidates.json), rank stability, document-type normalisation,
and the rules the data reversed. Writes out/robustness.json.

cache/candidates.json lists every OpenAlex journal and conference series with at least 20 in-scope items in the
window; build it again with candidates.py (needs an OpenAlex key)."""
import json
import os

import numpy as np

from common import HERE, expected, groups, load, percentiles, rho, save, scores

d, inf, _, _ = load()
S = d["sources"]; Sid = {r["id"]: r for r in S}; rk = [r for r in S if r["pct"] is not None]
C = [c for c in json.load(open(os.path.join(HERE, "cache", "candidates.json"))) if c["type"] in ("journal", "conference") and c["total"] > 0]
o = {"candidates": len(C), "coverage": []}
for mn in (25, 50, 100, 200):
    for num, den, lab in ((1, 5, "20%"), (1, 4, "25%"), (1, 3, "1/3"), (2, 5, "40%"), (1, 2, "50%"), (3, 5, "60%"), (3, 4, "75%")):
        I = [c for c in C if c["n_in"] >= mn and den * c["n_in"] >= num * c["total"]]
        o["coverage"].append({"min": mn, "share": lab, "sources": len(I), "journals": sum(c["type"] == "journal" for c in I),
                              "tr_journals": sum(c["type"] == "journal" and c["country"] == "TR" for c in I)})
p0 = {r["id"]: r["pct"] for r in rk}
o["stability"] = []
for mn, num, den, lab in ((50, 2, 5, "40%"), (50, 1, 2, "50%"), (50, 3, 5, "60%"), (50, 3, 4, "75%"), (100, 1, 3, "1/3"), (200, 1, 3, "1/3")):
    keep = [r for r in rk if sum(r["mix"].values()) >= mn and den * sum(r["mix"].values()) >= num * r["window_works"]]
    p = percentiles(keep, lambda r: r["ncs"]); ids = list(p); dd = np.array([p[i] - p0[i] for i in ids])
    o["stability"].append({"min": mn, "share": lab, "ranked": len(ids), "rho": rho([p0[i] for i in ids], [p[i] for i in ids]),
                           "median_abs_shift": float(np.median(abs(dd))), "p90_abs_shift": float(np.percentile(abs(dd), 90))})
for m in (50, 100):
    keep = [r for r in rk if r["n_in"] >= m]; p = percentiles(keep, lambda r: r["ncs"]); ids = list(p)
    o["stability"].append({"min_infield_items": m, "ranked": len(ids), "rho": rho([p0[i] for i in ids], [p[i] for i in ids]),
                           "median_abs_shift": float(np.median(abs(np.array([p[i] - p0[i] for i in ids]))))})
# document-type normalisation: reviews normalised separately from other items
k0 = lambda sf, y, t, st_: (sf, y, st_); k1 = lambda sf, y, t, st_: (sf, y, st_, "r" if t == "r" else "o")
E1 = expected(S, inf, k1)
alt = {r["id"]: scores(r, inf, E1, k1).mean() for r in rk}
pa = percentiles(rk, lambda r: alt[r["id"]]); dd = np.array([pa[r["id"]] - p0[r["id"]] for r in rk])
revshare = {r["id"]: np.mean(np.array(inf[r["id"]]["t"]) == "r") for r in rk}
heavy = [r["id"] for r in rk if revshare[r["id"]] >= 0.2]
o["review_normalisation"] = {"review_share_of_items": float(np.mean([t == "r" for r in S if inf.get(r["id"]) for t in inf[r["id"]]["t"]])),
                             "rho": rho([p0[r["id"]] for r in rk], [pa[r["id"]] for r in rk]), "ge10": int((abs(dd) >= 10).sum()),
                             "review_heavy_sources": len(heavy), "review_heavy_median_shift": float(np.median([pa[i] - p0[i] for i in heavy]))}
# rules the data reversed
pp = percentiles(rk, lambda r: r["cit2y_in"]); dd = np.array([p0[i] - pp[i] for i in p0])
o["plain_to_score"] = {"median_abs": float(np.median(abs(dd))), "ge10": int((abs(dd) >= 10).sum()), "ge25": int((abs(dd) >= 25).sum())}
n = 0
for r in S:
    if r["type"] != "conference":
        continue
    ys = {p["y"]: p["w"] for p in r["series"]}; b = sum(ys.get(y, 0) for y in (2022, 2023, 2024)) / 3; last = ys.get(2025, 0)
    n += b >= 20 and last >= 200 and last / b >= 3
o["conference_spikes"] = int(n)
fl = []
for (sf, t), rs in {}.items():
    pass
byprim = {}
for r in rk:
    byprim.setdefault(r["primary"], []).append(r)
for rs in byprim.values():
    v = np.array([r["cit2y"] for r in rs]); q1, q3 = np.percentile(v, [25, 75]); fl += [r for r in rs if r["cit2y"] > q3 + 3 * (q3 - q1)]
o["iqr_outliers"] = {"sources": len(fl), "conferences": sum(r["type"] == "conference" for r in fl)}
save("robustness.json", o); print(json.dumps({k: v for k, v in o.items() if k != "coverage"}, indent=1, default=float))
