"""Section 6: why SCImago journals in the thirteen categories are not in Ohmetric.

Looks up the ISSNs in out/scimago_missing.json (written by scimago.py) in OpenAlex, caching the result in
cache/missing_lookup.json (about 10 requests; needs OPENALEX_API_KEY), then assigns each journal one reason,
using cache/candidates.json (in-scope counts for 2023-2025) and the build.
    python3 missing.py
"""
import json, os, sys
from collections import Counter
from common import HERE, OUT, load, save
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))

CACHE = os.path.join(HERE, "cache", "missing_lookup.json")
miss = json.load(open(os.path.join(OUT, "scimago_missing.json")))
fmt = lambda i: (i[:4] + "-" + i[4:]).upper()
if not os.path.exists(CACHE):
    import selfcite as sc
    allissn = sorted({fmt(i) for m in miss for i in m["issn"] if len(i) == 8})
    found = {}
    for k in range(0, len(allissn), 50):
        b = allissn[k:k + 50]; cursor = "*"
        while cursor:
            d = sc.get("sources", {"filter": "issn:" + "|".join(b), "select": "id,issn,type,display_name,works_count",
                                   "per_page": 200, "cursor": cursor})
            for s in d["results"]:
                found[s["id"].rsplit("/", 1)[-1]] = {"issn": s.get("issn") or [], "type": s["type"], "works": s["works_count"]}
            cursor = d["meta"].get("next_cursor") if d["results"] else None
    json.dump(found, open(CACHE, "w"))
found = json.load(open(CACHE))
by_issn = {}
for sid, s in found.items():
    for i in s["issn"]:
        by_issn.setdefault(i.upper(), []).append(sid)
d, *_ = load()
inc = {r["id"] for r in d["sources"]}
cand = {c["id"]: c for c in json.load(open(os.path.join(HERE, "cache", "candidates.json")))}
reasons, byq = Counter(), Counter()
for m in miss:
    sids = sorted({s for i in m["issn"] if len(i) == 8 for s in by_issn.get(fmt(i), [])})
    if not sids:
        r = "not_in_openalex"
    elif any(s in inc for s in sids):
        r = "in_ohmetric_issn_not_linked"
    else:
        cs = [cand[s] for s in sids if s in cand]
        if not cs:
            r = "under_20_in_scope_items"
        else:
            c = max(cs, key=lambda c: c["n_in"])
            if c["type"] not in ("journal", "conference"):
                r = "openalex_type_not_journal"
            elif c["n_in"] < 50:
                r = "20_to_49_in_scope_items"
            elif 3 * c["n_in"] < c["total"]:
                r = "in_scope_share_below_one_third"
            else:
                r = "other"
    reasons[r] += 1; byq[(r, m["q"])] += 1
o = {"missing": len(miss), "reasons": dict(reasons.most_common()),
     "by_quartile": {r: {q: byq[(r, q)] for q in ("Q1", "Q2", "Q3", "Q4", "-")} for r in reasons}}
save("missing.json", o); print(json.dumps(o, indent=1))
