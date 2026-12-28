"""Figure 2: plain in-field citedness by subfield and source type. Other figures come from the section scripts."""
import os
import statistics as st

import matplotlib
import numpy as np

from common import HERE, load

matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Patch

d, _, _, _ = load(); S = d["sources"]; SF = {int(k): v for k, v in d["subfields"].items()}
short = {1702: "Artificial Intelligence", 1703: "Comp. Theory & Mathematics", 1705: "Networks & Communications", 1706: "CS Applications",
         1707: "Computer Vision", 1708: "Hardware & Architecture", 1709: "Human-Computer Interaction", 1710: "Information Systems",
         1711: "Signal Processing", 1712: "Software", 2204: "Biomedical Eng.", 2207: "Control & Systems Eng.", 2208: "Electrical & Electronic Eng."}
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
ks = sorted(SF, key=lambda k: st.median([s["cit2y_in"] for s in S if s["primary"] == k and s["pct"] is not None] or [0]))
fig, ax = plt.subplots(figsize=(6.4, 4.4))
for off, t, col in ((-0.18, "journal", "#DCE6F5"), (0.18, "conference", "#F3E7CF")):
    data = [[s["cit2y_in"] for s in S if s["primary"] == k and s["type"] == t and s["pct"] is not None] or [np.nan] for k in ks]
    bp = ax.boxplot(data, positions=np.arange(1, len(ks) + 1) + off, orientation="horizontal", showfliers=False, widths=0.32,
                    patch_artist=True, medianprops=dict(color="#0E2240", lw=1.4))
    for b in bp["boxes"]: b.set(facecolor=col, edgecolor="#0E2240", lw=0.7)
    for w in bp["whiskers"] + bp["caps"]: w.set(color="#0E2240", lw=0.7)
ax.set_yticks(range(1, len(ks) + 1), [short[k] for k in ks])
ax.set_xscale("symlog", linthresh=1); ax.set_xlim(0, None); ax.set_xlabel("In-field two-year citedness (symmetric log scale)")
ax.legend(handles=[Patch(facecolor="#DCE6F5", edgecolor="#0E2240", label="Journals"), Patch(facecolor="#F3E7CF", edgecolor="#0E2240", label="Conference series")],
          frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
fig.tight_layout(); os.makedirs(os.path.join(HERE, "fig"), exist_ok=True); fig.savefig(os.path.join(HERE, "fig", "citedness_by_subfield.pdf"))
