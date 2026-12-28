"""Section 5: coverage (Table 2), citedness and citation score, signals. Writes out/stats.json."""
import statistics as st
from collections import Counter

import numpy as np
from scipy.stats import mannwhitneyu

from common import load, percentiles, rho, save, self_share

d, inf, sc, _ = load()
S = d["sources"]; SUB = {int(k): v for k, v in d["subfields"].items()}
J = [r for r in S if r["type"] == "journal"]; rk = [r for r in S if r["pct"] is not None]
o = {"sources": len(S), "journals": len(J), "conferences": len(S) - len(J), "ranked": len(rk),
     "publishers": len({r["publisher"] for r in S if r["publisher"]}), "countries": len({r["country"] for r in S if r["country"]}),
     "items_all": sum(r["window_works"] for r in S), "items_in": sum(sum(r["mix"].values()) for r in S),
     "oa_journals": sum(r["oa"] for r in J), "doaj_journals": sum(r["doaj"] for r in J)}
pub = Counter("IEEE" if ("IEEE" in (r["publisher"] or "") or "Electrical and Electronics Engineers" in (r["publisher"] or "")) else r["publisher"] for r in J if r["publisher"])
o["top_publishers"] = pub.most_common(4)
table = []
for sf in sorted(SUB, key=lambda k: -sum(r["primary"] == k for r in S)):
    rs = [r for r in S if r["primary"] == sf]; js = [r for r in rs if r["type"] == "journal"]
    cit = [r["cit2y_in"] for r in rs if r["pct"] is not None]
    sv = [x for x in (self_share(sc, r["id"]) for r in js) if x is not None]
    table.append({"subfield": SUB[sf], "sources": len(rs), "journals": len(js), "conferences": len(rs) - len(js),
                  "median_citedness": round(st.median(cit), 2) if cit else None,
                  "oa_pct": round(100 * sum(r["oa"] for r in js) / len(js), 1) if js else None,
                  "median_self_pct": round(100 * st.median(sv), 1) if sv else None})
o["table2"] = table
cj = [r["cit2y_in"] for r in rk if r["type"] == "journal"]; cc = [r["cit2y_in"] for r in rk if r["type"] == "conference"]
o["citedness_journals_vs_conferences"] = {"median_j": st.median(cj), "median_c": st.median(cc), "n_j": len(cj), "n_c": len(cc), "p": mannwhitneyu(cj, cc).pvalue}
o["rho_infield_vs_sourcewide"] = rho([r["cit2y_in"] for r in rk], [r["cit2y"] for r in rk])
o["rho_score_vs_infield"] = rho([r["ncs"] for r in rk], [r["cit2y_in"] for r in rk])
o["rho_score_vs_h"] = rho([r["ncs"] for r in rk], [r["h"] or 0 for r in rk])
p_plain = percentiles(rk, lambda r: r["cit2y_in"]); p_score = {r["id"]: r["pct"] for r in rk}
dlt = np.array([p_score[i] - p_plain[i] for i in p_score]); conf = np.array([r["type"] == "conference" for r in rk])
o["plain_to_score_shift"] = {"median_abs": float(np.median(abs(dlt))), "ge10": int((abs(dlt) >= 10).sum()), "ge25": int((abs(dlt) >= 25).sum()),
                             "median_abs_journals": float(np.median(abs(dlt[~conf]))), "median_abs_conferences": float(np.median(abs(dlt[conf])))}
o["median_score"] = {t: st.median([r["ncs"] for r in rk if r["type"] == t]) for t in ("journal", "conference")}
sp = [g for r in S for g in r["signals"] if g["k"] == "volume_spike"]
o["signals"] = {"spike_journals": len(sp), "spike_median": st.median([g["v"] for g in sp]), "spike_max": max(g["v"] for g in sp),
                "spike_oa": sum(r["oa"] for r in S if any(g["k"] == "volume_spike" for g in r["signals"])),
                "very_high_output": sum(any(g["k"] == "very_high_output" for g in r["signals"]) for r in S)}
o["share_third_to_half"] = sum(1 for r in S if 2 * sum(r["mix"].values()) < r["window_works"])
o["primary_below_half"] = sum(1 for r in S if 2 * max(r["mix"].values()) < sum(r["mix"].values()))
save("stats.json", o)
for k, v in o.items():
    print(k, v if k != "table2" else "")
for t in table:
    print(" ", t)
