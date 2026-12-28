"""Build cache/candidates.json: every OpenAlex journal or conference series with at least 20 in-scope items
in the window, with its in-scope and total counts. Needs OPENALEX_API_KEY; about 13 minutes."""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import build_index as b
from collections import defaultdict
per = defaultdict(dict)
for sf in b.SCOPE:
    for src, n in b.counts_by_source_for_subfield(sf).items():
        per[src][sf] = n
cand = [s for s, d in per.items() if sum(d.values()) >= 20]
print("candidates >=20:", len(cand), flush=True)
meta = b.fetch_sources(cand)
out = []
for sid in cand:
    s = meta.get(sid)
    if not s: continue
    yrs = b.by_year(s)
    total = sum(yrs.get(y, {}).get("works_count", 0) for y in range(b.YEARS[0], b.YEARS[1] + 1))
    out.append(dict(id=sid, type=s.get("type"), n_in=sum(per[sid].values()), total=total,
                    country=s.get("country_code"), name=s["display_name"]))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "candidates.json"), "w"))
print("saved", len(out))
