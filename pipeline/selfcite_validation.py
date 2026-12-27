"""
Ohmetric: validation of the sampled self-citation share (methods v0.4).

For a stratified sample of journals, fetch every article and review published
in 2024-2025 with its references, and find which references point to the same
journal. Then compare the production estimator (unique references of the 20
newest articles) with random samples of 20, 50 and 100 articles and with the
full set. Also compute the incoming self-citation share for 2025: citations the
journal gave itself in 2025 divided by all citations it received in 2025.

Raw data go to pipeline/cache/selfcite_full.json (resumable).

Usage:
    OPENALEX_API_KEY=... python3 selfcite_validation.py [--n 100] [--budget-floor 500]
"""
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selfcite as sc  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "journals.json")
OUT = os.path.join(HERE, "cache", "selfcite_full.json")
N = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 100
FLOOR = int(sys.argv[sys.argv.index("--budget-floor") + 1]) if "--budget-floor" in sys.argv else 500


def sample_journals():
    rows = json.load(open(DATA, encoding="utf-8"))["sources"]
    scc = sc.load(os.path.join(HERE, "cache", "selfcite.json"))
    pool = []
    for r in rows:
        v = scc.get(r["id"])
        ys = {p["y"]: p["w"] for p in r["series"]}
        n = ys.get(2024, 0) + ys.get(2025, 0)
        if r["type"] == "journal" and v and v.get("self") is not None and 60 <= n <= 400:
            pool.append((v["self"] / v["n"], r["id"]))
    pool.sort()
    rnd = random.Random(20261227)
    q = len(pool) // 4
    picks = []
    for k in range(4):  # equal numbers from each quartile of the production estimate
        picks += rnd.sample(pool[k * q:(k + 1) * q], N // 4)
    return [sid for _, sid in picks]


def fetch(sid):
    arts, cursor = [], "*"
    while cursor:
        d = sc.get("works", {"filter": f"primary_location.source.id:{sid},publication_year:2024-2025,type:article|review",
                             "select": "id,publication_date,publication_year,referenced_works",
                             "per_page": 200, "cursor": cursor})
        for w in d["results"]:
            arts.append({"id": w["id"].rsplit("/", 1)[-1], "d": w["publication_date"], "y": w["publication_year"],
                         "r": [x.rsplit("/", 1)[-1] for x in (w.get("referenced_works") or [])]})
        cursor = d["meta"].get("next_cursor") if d["results"] else None
    refs = sorted({x for a in arts for x in a["r"]})
    def look(chunk):
        return sc.get("works", {"filter": f"openalex_id:{'|'.join(chunk)},primary_location.source.id:{sid}",
                                "per_page": 100, "select": "id,publication_year"})["results"]

    selfref = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for res in ex.map(look, [refs[k:k + 100] for k in range(0, len(refs), 100)]):
            for w in res:
                selfref[w["id"].rsplit("/", 1)[-1]] = w["publication_year"]
    return {"arts": arts, "self": selfref}


def main():
    out = sc.load(OUT)
    for sid in sample_journals():
        if sid in out:
            continue
        if sc.remaining < FLOOR:
            print(f"stopping: {sc.remaining} credits left")
            break
        out[sid] = fetch(sid)
        sc.save(OUT, out)
        print(f"{len(out)}/{N} journals, {sc.remaining} credits left", flush=True)


if __name__ == "__main__":
    main()
