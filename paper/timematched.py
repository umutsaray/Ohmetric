"""Section 6: a time-matched check against SCImago 2024.

SCImago's 2024 Cites/Doc (2 years) counts citations received in 2024 by items published in 2022-2023;
Ohmetric's published value uses 2025 and 2023-2024. This script recomputes Ohmetric's plain in-field
citedness on SCImago's window for the matched, ranked journals (out/scimago_matched_ids.json, written by
scimago.py), caching per-journal sums in cache/timematched.json. Needs OPENALEX_API_KEY; about 2,600 credits.
    python3 timematched.py fetch
    python3 timematched.py stats scimagojr_2024.csv
"""
import csv, json, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import HERE, OUT, boot_rho, load, rho, save
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))

Y, PUB = 2024, (2022, 2023)
CACHE = os.path.join(HERE, "cache", "timematched.json")
IDS = json.load(open(os.path.join(OUT, "scimago_matched_ids.json")))


def fetch(sid):
    import selfcite as sc
    import infield_cit as ic
    flt = (f"primary_location.source.id:{sid},publication_year:{PUB[0]}-{PUB[1]},"
           f"primary_topic.subfield.id:{ic.SCOPE},type:{ic.TYPES}")
    n = c = 0; cursor = "*"
    while cursor:
        d = sc.get("works", {"filter": flt, "select": "id,counts_by_year", "per_page": 200, "cursor": cursor})
        for w in d["results"]:
            n += 1; c += next((x["cited_by_count"] for x in w.get("counts_by_year") or [] if x["year"] == Y), 0)
        cursor = d["meta"].get("next_cursor") if d["results"] else None
    return {"y": Y, "pub": list(PUB), "n": n, "c": c}


if sys.argv[1] == "fetch":
    import selfcite as sc
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    todo = [i for i in IDS if i not in cache]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for k in range(0, len(todo), 24):
            if sc.remaining < 500:
                print("stopping, credits", sc.remaining); break
            b = todo[k:k + 24]
            for sid, r in zip(b, ex.map(fetch, b)):
                cache[sid] = r
            json.dump(cache, open(CACHE, "w"))
            print(len(cache), "/", len(IDS), "credits", sc.remaining, flush=True)
else:
    d, inf, sc_, issns = load()
    cache = json.load(open(CACHE))
    f = lambda x: float(x.replace(",", ".")) if x else None
    by_issn = {}
    with open(sys.argv[2], encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            for i in r["Issn"].split(","):
                i = i.strip().upper()
                if i and i != "-":
                    by_issn[i] = dict(sjr=f(r["SJR"]), c2=f(r["Citations / Doc. (2years)"]))
    norm = lambda i: i.replace("-", "").upper()
    S = {r["id"]: r for r in d["sources"]}
    rows = []
    for sid in IDS:
        r = S[sid]; m = None
        for i in sorted({norm(i) for i in ([r["issn"]] if r["issn"] else []) + issns.get(sid, [])}):
            if i in by_issn: m = by_issn[i]; break
        t = cache.get(sid)
        if m and t and t["n"] >= 30:
            rows.append((t["c"] / t["n"], r["cit2y_in"], m["c2"], m["sjr"]))
    a = np.array(rows)
    o = {"n": len(a), "excluded_below_30_items": sum(1 for s in IDS if s in cache and cache[s]["n"] < 30)}
    for name, j in (("matched_vs_c2", (0, 2)), ("matched_vs_sjr", (0, 3)), ("published_vs_c2", (1, 2)),
                    ("published_vs_sjr", (1, 3)), ("matched_vs_published", (0, 1))):
        x, y = a[:, j[0]], a[:, j[1]]
        o[name] = {"rho": rho(x, y), "ci": boot_rho(x, y)}
    o["ratio_matched_to_c2_median"] = float(np.median(a[:, 0] / np.where(a[:, 2] > 0, a[:, 2], np.nan)[~np.isnan(a[:, 2])])) if False else float(np.nanmedian(np.where(a[:, 2] > 0, a[:, 0] / np.where(a[:, 2] > 0, a[:, 2], 1), np.nan)))
    save("timematched.json", o); print(json.dumps(o, indent=1))
