"""
Ohmetric: journal self-citation share (v0, sampled) and ISSN enrichment.

Self-citation share = of the references made by a journal's most recent
articles, the share that point to the same journal. Computed from
a seeded random sample of 50 articles published in the last two complete years (method 0.4;
validated against full reference lists in selfcite_validation.py). Results are cached in pipeline/cache/ so a
run can stop when the daily OpenAlex budget runs low and resume later.

Usage:
    OPENALEX_API_KEY=... python3 selfcite.py [--budget-floor 400]
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = "https://api.openalex.org"
KEY = os.environ.get("OPENALEX_API_KEY", "")
MAILTO = os.environ.get("OPENALEX_MAILTO", "")  # optional contact address, set by the maintainer
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "journals.json")
CACHE = os.path.join(HERE, "cache")
SC_CACHE = os.path.join(CACHE, "selfcite.json")
ISSN_CACHE = os.path.join(CACHE, "issns.json")
SAMPLE = 50
SEED = 20261227
METHOD = "r50"
from datetime import date as _date
YEARS = (_date.today().year - 2, _date.today().year - 1)  # last two complete years; moves each January
TODAY = _date.today().isoformat()
MIN_REFS = 100
FLOOR = int(sys.argv[sys.argv.index("--budget-floor") + 1]) if "--budget-floor" in sys.argv else 400

remaining = 10_000


def get(path, params):
    global remaining
    params = dict(params)
    if KEY:
        params["api_key"] = KEY
    elif MAILTO:
        params["mailto"] = MAILTO
    url = f"{API}/{path}?{urllib.parse.urlencode(params, safe=':|,')}"
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ohmetric-pipeline/0.2"})
            with urllib.request.urlopen(req, timeout=60) as r:
                rem = r.headers.get("X-RateLimit-Remaining")
                if rem is not None:
                    remaining = int(rem)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                body = e.read().decode("utf-8", "replace")
                if "daily_budget" in body or "Insufficient budget" in body:
                    raise SystemExit("Daily OpenAlex budget used up; resume tomorrow.")
                # per-second rate limit: back off and retry
                time.sleep(float(e.headers.get("Retry-After") or 2 ** attempt))
                continue
            time.sleep(2 ** attempt)
        except Exception:  # noqa: BLE001
            time.sleep(2 ** attempt)
    raise RuntimeError("request failed")


def load(p):
    return json.load(open(p)) if os.path.exists(p) else {}


def save(p, obj):
    os.makedirs(CACHE, exist_ok=True)
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w"))
    os.replace(tmp, p)


def enrich_issns(ids):
    cache = load(ISSN_CACHE)
    todo = [i for i in ids if i not in cache]
    for k in range(0, len(todo), 50):
        chunk = todo[k:k + 50]
        d = get("sources", {"filter": "openalex_id:" + "|".join(chunk), "per_page": 50, "select": "id,issn"})
        for s in d["results"]:
            cache[s["id"].rsplit("/", 1)[-1]] = s.get("issn") or []
    save(ISSN_CACHE, cache)
    print("issns:", len(cache))


def self_share(sid):
    d = get("works", {"filter": f"primary_location.source.id:{sid},publication_year:{YEARS[0]}-{YEARS[1]},type:article",
                      "sample": SAMPLE, "seed": SEED, "per_page": SAMPLE,
                      "select": "id,referenced_works"})
    refs = sorted({r.rsplit("/", 1)[-1] for w in d["results"] for r in (w.get("referenced_works") or [])})
    if len(refs) < MIN_REFS:
        return {"n": len(refs), "works": len(d["results"]), "self": None, "m": METHOD, "years": list(YEARS), "fetched": TODAY}
    hits = 0
    for k in range(0, len(refs), 100):
        chunk = refs[k:k + 100]
        c = get("works", {"filter": f"openalex_id:{'|'.join(chunk)},primary_location.source.id:{sid}",
                          "per_page": 1, "select": "id"})
        hits += c["meta"]["count"]
    return {"n": len(refs), "works": len(d["results"]), "self": hits, "m": METHOD, "years": list(YEARS), "fetched": TODAY}


def current(v):
    """A cached estimate counts only if it used this method and this sampling window."""
    return bool(v) and v.get("m") == METHOD and tuple(v.get("years") or (2024, 2025)) == YEARS


def safe_share(sid):
    """self_share, but a source whose requests keep failing is skipped and retried next run."""
    try:
        return self_share(sid)
    except RuntimeError:
        print(f"skipped {sid}: requests failed", flush=True)
        return None


def main():
    db = json.load(open(DATA, encoding="utf-8"))
    rows = db["sources"]
    enrich_issns([r["id"] for r in rows])

    journals = [r for r in rows if r["type"] == "journal"]
    spike = [r for r in journals if any(g["k"] == "volume_spike" for g in r["signals"])]
    rest = sorted((r for r in journals if r not in spike), key=lambda r: -r["window_works"])
    order = spike + rest

    cache = load(SC_CACHE)
    todo = [r["id"] for r in order if not current(cache.get(r["id"]))]
    done = 0
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        for k in range(0, len(todo), 30):
            if remaining < FLOOR:
                print(f"stopping: {remaining} credits left")
                break
            batch = todo[k:k + 30]
            for sid, res in zip(batch, ex.map(safe_share, batch)):
                if res is None:
                    continue
                cache[sid] = res
                done += 1
            save(SC_CACHE, cache)
            print(f"{len(cache)}/{len(order)} journals, {remaining} credits left", flush=True)
    print(f"done this run: {done}; total cached {len(cache)}/{len(order)}; credits left {remaining}")


if __name__ == "__main__":
    main()
