"""
Ohmetric scoring, methods v0.4. Run after build_index.py and infield_cit.py.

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
METHOD = "0.4"


def main():
    d = json.load(open(DATA, encoding="utf-8"))
    inf = json.load(open(INF))
    rng = np.random.default_rng(SEED)
    groups = defaultdict(list)
    y_cite = d["window"][1]
    scope = "|".join(str(k) for k in sorted(int(k) for k in d["subfields"]))
    for r in d["sources"]:
        v = inf.get(r["id"])
        # use cached citations only if they belong to this citing year and this scope
        if v and v.get("y") == y_cite and v.get("scope", scope) == scope:
            c = np.array(v["c"], dtype=float)
            r["infield_status"] = "complete" if c.size else "no_items"
        else:
            c = np.array([], dtype=float)
            r["infield_status"] = "pending"
        r["n_in"] = int(c.size)
        r["cit2y_in"] = round(float(c.mean()), 3) if c.size else None
        r["ci"] = None
        r["pct"] = r["pct_lo"] = r["pct_hi"] = r["peers"] = None
        if r["window_works"] >= MIN_RANKED and c.size >= MIN_IN:
            bs = rng.choice(c, (B, c.size), replace=True).mean(axis=1)
            r["ci"] = [round(float(x), 3) for x in np.percentile(bs, [2.5, 97.5])]
            groups[(r["primary"], r["type"])].append(r)
    for rs in groups.values():
        vals = np.sort([r["cit2y_in"] for r in rs])
        n = len(vals)

        def p(x):
            return int(round(min(100, 100 * np.searchsorted(vals, x, side="left") / max(n - 1, 1))))

        for r in rs:
            r["pct"], r["pct_lo"], r["pct_hi"], r["peers"] = p(r["cit2y_in"]), p(r["ci"][0]), p(r["ci"][1]), n
    d["method"] = METHOD
    d["rules"].update({"min_in_scope_cited_items": MIN_IN, "ranking_measure": "cit2y_in",
                       "ranked_within": "primary subfield and source type", "bootstrap": B})
    json.dump(d, open(DATA, "w", encoding="utf-8"), ensure_ascii=False)
    print("ranked:", sum(r["pct"] is not None for r in d["sources"]), "of", len(d["sources"]))


if __name__ == "__main__":
    main()
