"""
Ohmetric: in-scope two-year citation mean (methods v0.4).

OpenAlex's 2yr_mean_citedness covers every item a source publishes, including
items outside the Ohmetric scope. A materials journal with one third of its
papers in scope can therefore rank in an engineering subfield on the strength
of citations to its out-of-scope papers. This script computes the same kind of
measure from in-scope items only:

    cit2y_in = citations received in year Y by in-scope items published in
               Y-2 and Y-1, divided by the number of those items

with Y = the last complete year (2025 for the 2023-2025 window). In-scope means
the item's primary topic falls in one of the Ohmetric subfields and its type is
article, review, preprint or conference-paper.

Per-item counts are cached in pipeline/cache/infield.json (resumable, so a run
can stop when the daily OpenAlex budget runs low) and are kept for bootstrap
confidence intervals.

Usage:
    OPENALEX_API_KEY=... python3 infield_cit.py [--budget-floor 400] [--max-minutes 9]
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selfcite as sc  # noqa: E402  shared get(), load(), save() with credit tracking

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "journals.json")
CACHE = os.path.join(HERE, "cache", "infield.json")
SCOPE = "1702|1703|1705|1706|1707|1708|1709|1710|1711|1712|2204|2207|2208"
TYPES = "article|review|preprint|conference-paper"
Y = date.today().year - 1          # citing year: the last complete year
VERSION = 2                         # v2 also stores each item's subfield and type (for field normalisation)
PUB = (Y - 2, Y - 1)               # cited items: the two years before it


def arg(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


FLOOR = arg("--budget-floor", 400)
MAX_MIN = arg("--max-minutes", 9.0)


def fetch(sid):
    """Per-item citations in year Y for in-scope items published in PUB."""
    flt = (f"primary_location.source.id:{sid},publication_year:{PUB[0]}-{PUB[1]},"
           f"primary_topic.subfield.id:{SCOPE},type:{TYPES}")
    years, cites, subs, types, cursor = [], [], [], [], "*"
    while cursor:
        d = sc.get("works", {"filter": flt, "select": "id,publication_year,type,primary_topic,counts_by_year",
                             "per_page": 200, "cursor": cursor})
        for w in d["results"]:
            c = next((x["cited_by_count"] for x in w.get("counts_by_year") or [] if x["year"] == Y), 0)
            years.append(w["publication_year"])
            cites.append(c)
            pt = w.get("primary_topic") or {}
            subs.append(int(((pt.get("subfield") or {}).get("id") or "0").rsplit("/", 1)[-1]))
            types.append({"article": "a", "review": "r", "preprint": "p", "conference-paper": "c"}.get(w.get("type"), "o"))
        cursor = d["meta"].get("next_cursor") if d["results"] else None
    return {"y": Y, "scope": SCOPE, "pub": list(PUB), "years": years, "c": cites, "sf": subs, "t": types,
            "v": VERSION, "fetched": date.today().isoformat()}


def main():
    rows = json.load(open(DATA, encoding="utf-8"))["sources"]
    # ranked sources first (they matter for percentiles), smaller ones after
    order = sorted(rows, key=lambda r: (r["window_works"] < 100, -r["window_works"]))
    cache = sc.load(CACHE)
    todo = [r["id"] for r in order if r["id"] not in cache or cache[r["id"]].get("y") != Y or cache[r["id"]].get("scope") != SCOPE
            or cache[r["id"]].get("v") != VERSION]
    t0, done = time.time(), 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for k in range(0, len(todo), 24):
            if sc.remaining < FLOOR:
                print(f"stopping: {sc.remaining} credits left")
                break
            if (time.time() - t0) / 60 > MAX_MIN:
                print("stopping: time limit for this run")
                break
            batch = todo[k:k + 24]
            for sid, res in zip(batch, ex.map(fetch, batch)):
                cache[sid] = res
                done += 1
            sc.save(CACHE, cache)
            print(f"{len(cache)}/{len(rows)} sources, {sc.remaining} credits left", flush=True)
    left = sum(1 for r in rows if r["id"] not in cache)
    print(f"done this run: {done}; cached {len(cache)}/{len(rows)}; left {left}; credits {sc.remaining}")


if __name__ == "__main__":
    main()
