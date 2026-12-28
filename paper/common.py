"""Shared loading and helpers for the paper scripts. All paths are relative to the repository."""
import json
import os
from collections import defaultdict

import numpy as np
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)


def load():
    d = json.load(open(os.path.join(ROOT, "data", "journals.json"), encoding="utf-8"))
    inf = json.load(open(os.path.join(ROOT, "pipeline", "cache", "infield.json")))
    sc = json.load(open(os.path.join(ROOT, "pipeline", "cache", "selfcite.json")))
    issns = json.load(open(os.path.join(ROOT, "pipeline", "cache", "issns.json")))
    return d, inf, sc, issns


def self_share(sc, sid):
    v = sc.get(sid)
    return v["self"] / v["n"] if v and v.get("m") == "r50" and v.get("self") is not None and v["n"] >= 100 else None


def groups(ranked):
    g = defaultdict(list)
    for r in ranked:
        g[(r["primary"], r["type"])].append(r)
    return g


def percentiles(ranked, key):
    """Percentile of each source among the other sources of its type and primary subfield (as score.py)."""
    out = {}
    for rs in groups(ranked).values():
        v = np.array([key(r) for r in rs]); n = len(rs)
        for i, r in enumerate(rs):
            out[r["id"]] = 100 * np.sum(np.delete(v, i) < v[i]) / max(n - 1, 1)
    return out


def expected(sources, inf, key):
    tot = defaultdict(lambda: [0.0, 0])
    for r in sources:
        v = inf.get(r["id"])
        if not v:
            continue
        for c, sf, y, t in zip(v["c"], v["sf"], v["years"], v["t"]):
            e = tot[key(sf, y, t, r["type"])]; e[0] += c; e[1] += 1
    return {k: a / n for k, (a, n) in tot.items() if n}


def scores(r, inf, E, key):
    v = inf[r["id"]]
    x = [c / E[key(sf, y, t, r["type"])] for c, sf, y, t in zip(v["c"], v["sf"], v["years"], v["t"]) if E.get(key(sf, y, t, r["type"]), 0) > 0]
    return np.array(x)


def rho(x, y):
    return float(spearmanr(x, y).statistic)


def boot_rho(x, y, n=1000, seed=1):
    x = np.asarray(x); y = np.asarray(y); rng = np.random.default_rng(seed)
    b = [rho(x[i], y[i]) for i in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return np.percentile(b, [2.5, 97.5]).tolist()


def save(name, obj):
    json.dump(obj, open(os.path.join(OUT, name), "w"), indent=1, default=float)
