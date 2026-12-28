"""Section 5.4: self-citation distribution and what it tracks (partial correlations). The validation table
comes from pipeline/selfcite_validation_stats.py. Writes out/selfcite.json and fig/selfcite_vs_h.pdf."""
import os
import statistics as st

import numpy as np
from scipy.stats import rankdata

from common import HERE, load, rho, save, self_share

d, inf, sc, _ = load()
S = d["sources"]
J = [(self_share(sc, r["id"]), r) for r in S if r["type"] == "journal"]
J = [(x, r) for x, r in J if x is not None]
a = np.array([x for x, _ in J])
o = {"journals": len(J), "median_pct": float(np.median(a) * 100), "p90_pct": float(np.percentile(a, 90) * 100),
     "p95_pct": float(np.percentile(a, 95) * 100), "max_pct": float(a.max() * 100),
     "median_distinct_works": st.median(sc[r["id"]]["n"] for _, r in J),
     "top10": [(r["name"], round(100 * x, 1)) for x, r in sorted(J, key=lambda t: -t[0])[:10]]}
X = [(x, r["h"], r["window_works"], r["works_total"], r["cit2y_in"] or 0) for x, r in J if r["h"]]
s, h, ww, wt, c = map(np.array, zip(*X))


def partial(y, x, Z):
    ry, rx = rankdata(y), rankdata(x); Zr = np.column_stack([rankdata(z) for z in Z] + [np.ones(len(y))])
    ey = ry - Zr @ np.linalg.lstsq(Zr, ry, rcond=None)[0]; ex = rx - Zr @ np.linalg.lstsq(Zr, rx, rcond=None)[0]
    return float(np.corrcoef(ey, ex)[0, 1])


rng = np.random.default_rng(1)
bs = [partial(s[i], h[i], [wt[i], ww[i]]) for i in (rng.integers(0, len(s), len(s)) for _ in range(500))]
o.update({"rho_h": rho(s, h), "rho_total_works": rho(s, wt), "partial_h_given_size": partial(s, h, [wt, ww]),
          "partial_ci": np.percentile(bs, [2.5, 97.5]).tolist(), "partial_h_given_size_and_citedness": partial(s, h, [wt, ww, c])})
save("selfcite.json", o); print(o)
import matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(5, 3.3))
p = ax.scatter(h, 100 * s, c=np.log10(wt), s=5, alpha=0.5, cmap="viridis", edgecolor="none")
fig.colorbar(p, ax=ax).set_label("log10 of all items ever published")
ax.set_xscale("log"); ax.set_xlabel("Journal h-index (log scale)"); ax.set_ylabel("Cited works from the journal itself (%)")
fig.tight_layout(); os.makedirs(os.path.join(HERE, "fig"), exist_ok=True); fig.savefig(os.path.join(HERE, "fig", "selfcite_vs_h.pdf"))
