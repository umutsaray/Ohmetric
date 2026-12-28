"""
Ohmetric scoring, methods v0.5 (v0.4 until every source has per-item subfields).

v0.5: ranks by a field-normalised citation score: each in-field item's citations
divided by the index mean for its subfield, publication year and kind of source.
Percentile ranges leave the source itself out of the comparison group; groups of
fewer than 10 sources also get a rank. Primary-subfield ties go to the lowest id. Run after build_index.py and infield_cit.py.

Changes from v0.3 (responding to an external review):
- The ranking measure is the in-scope two-year citation mean (cit2y_in), from
  pipeline/cache/infield.json, not OpenAlex's source-wide 2yr_mean_citedness.
  OpenAlex's value is kept as cit2y for reference.
- Journals and conference series are ranked separately within each subfield,
  because their citation levels differ (median in-scope means about 2.6 vs 1.3).
- Each ranked source gets a 95% bootstrap interval for cit2y_in and the matching
  percentile range, so readers can see how much a rank could move.
- A source is ranked when it has >= MIN_RANKED items in the window and
  >= MIN_IN in-scope items in the two cited years.
"""
import json
import os
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "journals.json")
INF = os.path.join(HERE, "cache", "infield.json")
MIN_RANKED = 100
MIN_IN = 30
B = 1000
SEED = 20261227
METHOD = "0.5"


def main():
    d = json.load(open(DATA, encoding="utf-8"))
    inf = json.load(open(INF))
    rng = np.random.default_rng(SEED)
    groups = defaultdict(list)
    y_cite = d["window"][1]
    scope = "|".join(str(k) for k in sorted(int(k) for k in d["subfields"]))
    items = {}
    for r in d["sources"]:
        # primary subfield: the largest in-scope subfield, ties to the lowest id
        r["primary"] = max((int(k) for k in r["mix"]), key=lambda k: (r["mix"][str(k)], -k))
        v = inf.get(r["id"])
        # use cached citations only if they belong to this citing year and this scope
        if v and v.get("y") == y_cite and v.get("scope", scope) == scope:
            items[r["id"]] = v
            r["infield_status"] = "complete" if v["c"] else "no_items"
        else:
            r["infield_status"] = "pending"
    # Field normalisation (method 0.5): each item's citations divided by the mean citations of all
    # in-field items in the index with the same subfield and publication year, published in the same kind of
    # source (journal or conference). OpenAlex item types are not used: many proceedings papers are typed as
    # articles, which would compare them with journal articles.
    norm = bool(items) and all(v.get("v", 1) >= 2 for v in items.values())
    expected = {}
    if norm:
        tot = defaultdict(lambda: [0.0, 0])
        stype = {r["id"]: r["type"] for r in d["sources"]}
        for sid, v in items.items():
            for c, sf, y in zip(v["c"], v["sf"], v["years"]):
                e = tot[(sf, y, stype[sid])]; e[0] += c; e[1] += 1
        expected = {k: a / n for k, (a, n) in tot.items() if n}
    for r in d["sources"]:
        v = items.get(r["id"])
        c = np.array(v["c"] if v else [], dtype=float)
        r["n_in"] = int(c.size)
        r["cit2y_in"] = round(float(c.mean()), 3) if c.size else None
        r["ncs"] = None
        x = c
        if norm and c.size:
            e = np.array([expected.get((sf, y, r["type"]), 0.0) for sf, y in zip(v["sf"], v["years"])])
            x = np.where(e > 0, c / np.where(e > 0, e, 1), np.nan)
            x = x[~np.isnan(x)]
            r["ncs"] = round(float(x.mean()), 3) if x.size else None
        r["score"] = r["ncs"] if norm else r["cit2y_in"]
        r["ci"] = None
        r["pct"] = r["pct_lo"] = r["pct_hi"] = r["peers"] = r["rank"] = None
        if r["window_works"] >= MIN_RANKED and x.size >= MIN_IN:
            bs = rng.choice(x, (B, x.size), replace=True).mean(axis=1)
            r["ci"] = [round(float(q), 3) for q in np.percentile(bs, [2.5, 97.5])]
            groups[(r["primary"], r["type"])].append(r)
    for rs in groups.values():
        n = len(rs)
        allv = np.array([r["score"] for r in rs])
        for r in rs:
            # compare with the other sources of the group only (the source itself is left out)
            others = np.sort(np.delete(allv, rs.index(r)))

            def p(x):
                return int(round(100 * np.searchsorted(others, x, side="left") / max(n - 1, 1)))

            r["pct"], r["pct_lo"], r["pct_hi"], r["peers"] = p(r["score"]), p(r["ci"][0]), p(r["ci"][1]), n
            r["rank"] = int(np.sum(others > r["score"])) + 1  # 1 = highest citedness; ties share a rank
    d["method"] = METHOD if norm else "0.4"
    d["rules"].update({"min_in_scope_cited_items": MIN_IN, "ranking_measure": "ncs" if norm else "cit2y_in",
                       "ranked_within": "primary subfield and source type", "bootstrap": B})
    json.dump(d, open(DATA, "w", encoding="utf-8"), ensure_ascii=False)
    print("ranked:", sum(r["pct"] is not None for r in d["sources"]), "of", len(d["sources"]))


if __name__ == "__main__":
    main()
