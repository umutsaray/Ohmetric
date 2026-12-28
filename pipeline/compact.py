"""Write site/data/sources.json: a compact, column-ordered copy of journals.json for the web page."""
import json, os, statistics
D = os.path.join(os.path.dirname(__file__), "..", "data")
d = json.load(open(os.path.join(D, "journals.json"), encoding="utf-8"))
COLS = ["id","name","type","issn","publisher","country","homepage","oa","doaj","apc",
        "works_total","cites_total","cit2y","h","window_works","scope_share","primary","pct",
        "cit2y_in","n_in","pct_lo","pct_hi","peers","ncs","rank"]
y0 = d["sources"][0]["series"][0]["y"]
C = os.path.join(os.path.dirname(__file__), "cache")
sc = json.load(open(os.path.join(C, "selfcite.json"))) if os.path.exists(os.path.join(C, "selfcite.json")) else {}
issns = json.load(open(os.path.join(C, "issns.json"))) if os.path.exists(os.path.join(C, "issns.json")) else {}
share = {k: v["self"] / v["n"] for k, v in sc.items() if v.get("self") is not None}
med = {}
for s in d["sources"]:
    if s["id"] in share:
        med.setdefault(s["primary"], []).append(share[s["id"]])
med = {k: round(statistics.median(v), 3) for k, v in med.items() if len(v) >= 10}
rows = []
for s in d["sources"]:
    r = [s[c] for c in COLS]
    r[0] = s["id"][1:]                       # drop leading "S"
    r[2] = 1 if s["type"] == "conference" else 0
    r[7] = int(s["oa"]); r[8] = int(s["doaj"])
    if r[6]: r[6] = r[6].split(";")[0].split("?")[0]  # drop session ids and query strings
    r[12] = round(s["cit2y"], 2); r[15] = round(s["scope_share"], 2)
    if r[18] is not None: r[18] = round(r[18], 2)
    if r[23] is not None: r[23] = round(r[23], 2)
    r.append([x for k, v in s["mix"].items() for x in (int(k), v)])
    r.append([p["w"] for p in s["series"]])
    r.append([p["c"] for p in s["series"]])
    r.append([[g["k"], g["v"]] for g in s["signals"]])
    v = sc.get(s["id"])
    r.append(None if not v or v.get("self") is None else [round(share[s["id"]], 3), v["n"], med.get(s["primary"]), (v.get("years") or [2024, 2025])])
    r.append(" ".join(i for i in issns.get(s["id"], []) if i != s["issn"]))
    r.append(s.get("infield_status"))
    rows.append(r)
out = {"version": d["version"], "method": d.get("method"), "built": d["built"], "window": d["window"], "y0": y0,
       "subfields": d["subfields"], "cols": COLS + ["mix", "w", "c", "signals", "sc", "issns", "ist"], "rows": rows}
p = os.path.join(D, "sources.json")
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(os.path.getsize(p), "bytes")
