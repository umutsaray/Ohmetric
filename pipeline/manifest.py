"""
Ohmetric: build manifest. Run last, after static_pages.py.

Writes data/build.json with the build date, method version, the Git commit of
the code that produced the build, the window, counts, and the SHA-256 of every
data and cache file, so that any archived build can be checked byte for byte.
"""
import hashlib
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FILES = ["data/journals.json", "data/sources.json", "pipeline/cache/infield.json",
         "pipeline/cache/selfcite.json", "pipeline/cache/issns.json"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    d = json.load(open(os.path.join(ROOT, "data", "journals.json"), encoding="utf-8"))
    try:
        code = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        code = None
    S = d["sources"]
    status = {}
    for r in S:
        status[r.get("infield_status", "unknown")] = status.get(r.get("infield_status", "unknown"), 0) + 1
    out = {"built": d["built"], "version": d["version"], "method": d.get("method"), "window": d["window"],
           "code_commit": code, "data_source": "OpenAlex (CC0), api.openalex.org",
           "sources": len(S), "journals": sum(r["type"] == "journal" for r in S),
           "conferences": sum(r["type"] == "conference" for r in S),
           "ranked": sum(r.get("pct") is not None for r in S), "infield_status": status,
           "rules": d.get("rules"),
           "sha256": {f: sha(os.path.join(ROOT, f)) for f in FILES if os.path.exists(os.path.join(ROOT, f))}}
    json.dump(out, open(os.path.join(ROOT, "data", "build.json"), "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("built", "method", "code_commit", "sources", "ranked", "infield_status")}))


if __name__ == "__main__":
    main()
