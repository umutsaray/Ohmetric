"""Section 6: validation against SCImago 2024 and the coverage gap.

SCImago data are not redistributed here. Download the 2024 ranking (all subject areas) from
https://www.scimagojr.com/journalrank.php ("Download data") and pass the CSV path:
    python3 scimago.py scimagojr_2024.csv
Writes out/scimago.json and fig/scimago.pdf.
"""
import csv
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import kendalltau

from common import HERE, boot_rho, load, rho, save

SJR = sys.argv[1]
d, inf, sc, issns = load()
S = d["sources"]
f = lambda x: float(x.replace(",", ".")) if x else None
sjr = []
with open(SJR, encoding="utf-8-sig") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        sjr.append(dict(id=r["Sourceid"], type=r["Type"], issn=[i.strip().upper() for i in r["Issn"].split(",") if i.strip() and i.strip() != "-"],
                        sjr=f(r["SJR"]), q=r["SJR Best Quartile"], c2=f(r["Citations / Doc. (2years)"]), cats=r["Categories"]))
by_issn = {i: s for s in sjr for i in s["issn"]}
norm = lambda i: i.replace("-", "").upper()
match = {}
for r in S:
    for i in sorted({norm(i) for i in ([r["issn"]] if r["issn"] else []) + issns.get(r["id"], [])}):
        if i in by_issn:
            match[r["id"]] = by_issn[i]; break
J = [r for r in S if r["type"] == "journal"]
M = [r for r in J if r["pct"] is not None and r["id"] in match and match[r["id"]]["sjr"] is not None and match[r["id"]]["c2"] is not None]
o = {"journals_matched": sum(r["id"] in match for r in J), "ranked_with_values": len(M)}
for name, key in (("plain", "cit2y_in"), ("score", "ncs")):
    x = [r[key] for r in M]
    for tgt in ("c2", "sjr"):
        y = [match[r["id"]][tgt] for r in M]
        o[f"{name}_vs_{tgt}"] = {"rho": rho(x, y), "ci": boot_rho(x, y), "tau": float(kendalltau(x, y).statistic)}
o["sourcewide_vs_c2"] = rho([r["cit2y"] for r in M], [match[r["id"]]["c2"] for r in M])
g = defaultdict(list)
for r in M:
    g[r["primary"]].append(r)
SUB = {int(k): v for k, v in d["subfields"].items()}
o["by_subfield"] = []
for sf, l in sorted(g.items(), key=lambda kv: -len(kv[1])):
    if len(l) < 60:
        continue
    x = np.array([r["ncs"] for r in l]); y1 = np.array([match[r["id"]]["sjr"] for r in l]); y2 = [match[r["id"]]["c2"] for r in l]
    top = lambda v, p: set(np.argsort(v)[::-1][:max(1, round(len(v) * p))])
    o["by_subfield"].append({"subfield": SUB[sf], "n": len(l), "rho_sjr": rho(x, y1), "rho_c2": rho(x, y2),
                             "top10": len(top(x, .1) & top(y1, .1)) / max(1, round(len(l) * .1)),
                             "top25": len(top(x, .25) & top(y1, .25)) / max(1, round(len(l) * .25))})
qq = Counter((min(3, int((100 - r["pct"]) / 25)), match[r["id"]]["q"]) for r in M)
o["quartiles"] = {f"ohmetric_Q{k + 1}": [qq[(k, q)] for q in ("Q1", "Q2", "Q3", "Q4")] for k in range(4)}
# coverage gap: SCImago journals whose first category corresponds to an Ohmetric subfield
cats10 = ["Electrical and Electronic Engineering", "Artificial Intelligence", "Computer Networks and Communications",
          "Computer Vision and Pattern Recognition", "Hardware and Architecture", "Information Systems", "Signal Processing",
          "Software", "Biomedical Engineering", "Control and Systems Engineering"]
cats13 = cats10 + ["Computer Science Applications", "Computational Theory and Mathematics", "Human-Computer Interaction"]
mids = {m["id"] for m in match.values()}
first = lambda s: s["cats"].split(";")[0].split(" (")[0].strip()
for name, cats in (("ten", cats10), ("thirteen", cats13)):
    a = [s for s in sjr if s["type"] == "journal" and first(s) in cats]
    o[f"gap_{name}"] = {"scimago": len(a), "missing": sum(s["id"] not in mids for s in a)}
missing13 = [s for s in sjr if s["type"] == "journal" and first(s) in cats13 and s["id"] not in mids]
save("scimago.json", o)
json_missing = [{"sourceid": s["id"], "issn": s["issn"], "q": s["q"]} for s in missing13]
save("scimago_missing.json", json_missing)
save("scimago_matched_ids.json", sorted(r["id"] for r in M))  # Ohmetric ids only; no SCImago values
# figure: the same matched, ranked journals, positive values only (log axes)
import matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
pts = [(match[r["id"]]["c2"], r["cit2y_in"]) for r in M if match[r["id"]]["c2"] > 0 and r["cit2y_in"] > 0]
x, y = zip(*pts); o["figure_points"] = len(pts); save("scimago.json", o)
fig, ax = plt.subplots(figsize=(4.4, 3.4))
ax.scatter(x, y, s=5, alpha=0.35, color="#1F5FD1", edgecolor="none")
lim = [0.05, max(max(x), max(y)) * 1.2]; ax.plot(lim, lim, color="#C8952C", lw=1, ls="--", label="Equal values")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel("Scopus citations per document, 2 years (SCImago 2024)"); ax.set_ylabel("Ohmetric in-field citedness")
ax.legend(frameon=False, loc="upper left"); fig.tight_layout()
os.makedirs(os.path.join(HERE, "fig"), exist_ok=True); fig.savefig(os.path.join(HERE, "fig", "scimago.pdf"))
print({k: v for k, v in o.items() if k != "by_subfield"}); [print(" ", b) for b in o["by_subfield"]]
