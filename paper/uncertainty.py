"""Section 5.3: width of percentile ranges, joint bootstrap comparison, small groups. Writes out/uncertainty.json, fig/ci_width.pdf."""
import os
import statistics as st

import numpy as np

from common import HERE, expected, groups, load, rho, save, scores

d, inf, _, _ = load()
S = d["sources"]; rk = [r for r in S if r["pct"] is not None]
o = {"bands": []}
for a, b in [(30, 50), (50, 100), (100, 300), (300, 1000), (1000, 10 ** 9)]:
    w = sorted(r["pct_hi"] - r["pct_lo"] for r in rk if a <= r["n_in"] < b)
    o["bands"].append({"from": a, "to": b, "sources": len(w), "median": st.median(w), "p90": w[int(.9 * len(w))]})
o["median_width"] = st.median([r["pct_hi"] - r["pct_lo"] for r in rk])
G = groups(rk); o["groups"] = len(G); o["groups_lt20"] = sum(len(v) < 20 for v in G.values())
o["groups_lt10"] = sum(len(v) < 10 for v in G.values()); o["sources_in_lt10"] = sum(len(v) for v in G.values() if len(v) < 10)
# joint bootstrap: resample every source of a group at once, rank the resampled means
key = lambda sf, y, t, st_: (sf, y, st_)
E = expected(S, inf, key); rng = np.random.default_rng(7); B = 300; lo = {}; hi = {}
for rs in G.values():
    X = [scores(r, inf, E, key) for r in rs]; n = len(rs); P = np.empty((B, n))
    for b in range(B):
        m = np.array([x[rng.integers(0, x.size, x.size)].mean() for x in X]); P[b] = 100 * m.argsort().argsort() / max(n - 1, 1)
    for i, r in enumerate(rs):
        lo[r["id"]], hi[r["id"]] = np.percentile(P[:, i], [2.5, 97.5])
wo = [r["pct_hi"] - r["pct_lo"] for r in rk]; wj = [hi[r["id"]] - lo[r["id"]] for r in rk]
o["joint"] = {"draws": B, "median_width_joint": float(np.median(wj)), "median_width_published": float(np.median(wo)), "rho_widths": rho(wo, wj),
              "published_inside_joint": float(np.mean([lo[r["id"]] - 1e-9 <= r["pct"] <= hi[r["id"]] + 1e-9 for r in rk]))}
save("uncertainty.json", o); print(o)
import matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(4.8, 3.2))
ax.scatter([r["n_in"] for r in rk], wo, s=4, alpha=0.3, color="#1F5FD1", edgecolor="none")
edges = [30, 50, 100, 200, 500, 1000, 3000, 30000]; mx = []; my = []
for a, b in zip(edges[:-1], edges[1:]):
    v = [r["pct_hi"] - r["pct_lo"] for r in rk if a <= r["n_in"] < b]
    if v: mx.append((a * b) ** .5); my.append(st.median(v))
ax.plot(mx, my, color="#0E2240", lw=1.6, marker="o", ms=3, label="Median")
ax.set_xscale("log"); ax.set_xlabel("In-field items in the two cited years (log scale)"); ax.set_ylabel("Width of 95% percentile range")
ax.legend(frameon=False); fig.tight_layout(); os.makedirs(os.path.join(HERE, "fig"), exist_ok=True); fig.savefig(os.path.join(HERE, "fig", "ci_width.pdf"))
