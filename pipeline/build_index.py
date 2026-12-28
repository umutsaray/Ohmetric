"""
Ohmetric v0 data pipeline.

Pulls journals and conference proceedings for the Ohmetric scope from the
OpenAlex API (CC0 data) and writes site/data/journals.json.

Usage:
    OPENALEX_API_KEY=... python3 build_index.py
"""
import json
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date

API = "https://api.openalex.org"
KEY = os.environ.get("OPENALEX_API_KEY", "")
MAILTO = os.environ.get("OPENALEX_MAILTO", "")  # optional contact address, set by the maintainer

# Scope: OpenAlex subfields (ASJC-based). Names are checked against the API.
SCOPE = {
    1702: "Artificial Intelligence",
    1703: "Computational Theory and Mathematics",
    1705: "Computer Networks and Communications",
    1706: "Computer Science Applications",
    1707: "Computer Vision and Pattern Recognition",
    1708: "Hardware and Architecture",
    1709: "Human-Computer Interaction",
    1710: "Information Systems",
    1711: "Signal Processing",
    1712: "Software",
    2204: "Biomedical Engineering",
    2207: "Control and Systems Engineering",
    2208: "Electrical and Electronic Engineering",
}

_LAST = date.today().year - 1
YEARS = (_LAST - 2, _LAST)     # window for inclusion: the last three complete years, rolling each January
MIN_WORKS = 50                # in-scope works in the window
MIN_RANKED = 100              # items in the window needed for a subfield percentile
MIN_SHARE = 1 / 3             # share of a source's works that fall in scope (exactly one third)

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "journals.json")


def get(path, params=None, tries=5):
    params = dict(params or {})
    if KEY:
        params["api_key"] = KEY
    elif MAILTO:
        params["mailto"] = MAILTO
    url = f"{API}/{path}?{urllib.parse.urlencode(params, safe=':|,*')}"
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ohmetric-pipeline/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            wait = 2 ** attempt
            print(f"  retry {attempt + 1} after {wait}s: {e}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"failed: {url}")


def check_scope():
    for sid, name in SCOPE.items():
        got = get(f"subfields/{sid}")["display_name"]
        if got != name:
            raise SystemExit(f"Subfield {sid} is '{got}', expected '{name}'. Fix SCOPE.")
    print("scope ok:", len(SCOPE), "subfields")


def counts_by_source_for_subfield(sid):
    """{source_id: works} for one subfield in the window."""
    out, cursor = {}, "*"
    flt = (f"publication_year:{YEARS[0]}-{YEARS[1]},"
           f"primary_topic.subfield.id:{sid},"
           f"type:article|review|preprint|conference-paper")
    while cursor:
        d = get("works", {"filter": flt, "group_by": "primary_location.source.id",
                          "per_page": 200, "cursor": cursor})
        for g in d.get("group_by", []):
            key = g["key"]
            if key and key != "unknown":
                out[key.rsplit("/", 1)[-1]] = g["count"]
        cursor = d.get("meta", {}).get("next_cursor")
    return out


def fetch_sources(ids):
    res = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        d = get("sources", {"filter": "openalex_id:" + "|".join(chunk), "per_page": 50})
        for s in d["results"]:
            res[s["id"].rsplit("/", 1)[-1]] = s
        time.sleep(0.1)
    return res


def by_year(s):
    return {c["year"]: c for c in s.get("counts_by_year", [])}


def compute_scores(rows):
    """Percentile of 2-year citedness within the primary subfield, and signals.

    v0.2: the citedness-outlier rule was dropped (it flagged leading venues),
    and the output spike applies to journals only (biennial conferences
    alternate between zero and full output).
    """
    groups = defaultdict(list)
    for r in rows:
        groups[r["primary"]].append(r)
    for sf, rs in groups.items():
        ranked = [r for r in rs if r["window_works"] >= MIN_RANKED]
        vals = sorted(r["cit2y"] for r in ranked)
        n = len(vals)
        for r in rs:
            if r["window_works"] < MIN_RANKED:
                r["pct"] = None
            else:
                below = sum(1 for v in vals if v < r["cit2y"])
                r["pct"] = round(100 * below / max(n - 1, 1)) if n > 1 else 100
            sig = []
            ys = {p["y"]: p["w"] for p in r["series"]}
            prev = [ys.get(y, 0) for y in (YEARS[1] - 3, YEARS[1] - 2, YEARS[1] - 1)]
            base = sum(prev) / 3
            last = ys.get(YEARS[1], 0)
            if r["type"] == "journal" and base >= 20 and last >= 200 and last / base >= 3:
                sig.append({"k": "volume_spike", "v": round(last / base, 1)})
            if last >= 5000:
                sig.append({"k": "very_high_output", "v": last})
            r["signals"] = sig


def resignal():
    with open(OUT, encoding="utf-8") as f:
        out = json.load(f)
    for r in out["sources"]:
        r["primary"] = int(r["primary"])
    compute_scores(out["sources"])
    out["version"] = date.today().isoformat()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("re-scored", len(out["sources"]), "sources")


def main():
    check_scope()
    per_source = defaultdict(dict)  # sid -> {subfield: n}
    for sf in SCOPE:
        c = counts_by_source_for_subfield(sf)
        print(f"subfield {sf}: {len(c)} sources")
        for src, n in c.items():
            per_source[src][sf] = n

    candidates = [s for s, d in per_source.items() if sum(d.values()) >= MIN_WORKS]
    print("candidates:", len(candidates))
    meta = fetch_sources(candidates)

    rows = []
    for sid in candidates:
        s = meta.get(sid)
        if not s or s.get("type") not in ("journal", "conference"):
            continue
        yrs = by_year(s)
        total = sum(yrs.get(y, {}).get("works_count", 0) for y in range(YEARS[0], YEARS[1] + 1))
        in_scope = sum(per_source[sid].values())
        if total == 0:
            continue
        share = min(in_scope / total, 1.0)
        if 3 * in_scope < total:  # integer test: exactly one third, no rounding
            continue
        # largest in-scope subfield; ties go to the lowest subfield id, so the rule is explicit
        primary = max(per_source[sid], key=lambda k: (per_source[sid][k], -int(k)))
        st = s.get("summary_stats") or {}
        series = [{"y": y, "w": yrs.get(y, {}).get("works_count", 0),
                   "c": yrs.get(y, {}).get("cited_by_count", 0)}
                  for y in range(YEARS[1] - 9, YEARS[1] + 1)]
        rows.append({
            "id": sid,
            "name": s["display_name"],
            "type": s["type"],
            "issn": s.get("issn_l"),
            "publisher": s.get("host_organization_name"),
            "country": s.get("country_code"),
            "homepage": s.get("homepage_url"),
            "oa": bool(s.get("is_oa")),
            "doaj": bool(s.get("is_in_doaj")),
            "apc": s.get("apc_usd"),
            "works_total": s.get("works_count"),
            "cites_total": s.get("cited_by_count"),
            "cit2y": round(st.get("2yr_mean_citedness") or 0, 3),
            "h": st.get("h_index"),
            "i10": st.get("i10_index"),
            "window_works": total,
            "scope_share": round(share, 3),
            "primary": primary,
            "mix": {str(k): v for k, v in sorted(per_source[sid].items(), key=lambda kv: -kv[1])},
            "series": series,
        })

    compute_scores(rows)

    rows.sort(key=lambda r: (-r["cit2y"], r["name"]))
    out = {
        "version": date.today().isoformat(),
        "built": date.today().isoformat(),
        "source": "OpenAlex (CC0)",
        "license": "CC BY 4.0 (values computed by Ohmetric); see https://ohmetric.org/#/cite",
        "window": list(YEARS),
        "rules": {"min_works": MIN_WORKS, "min_share": "1/3"},
        "subfields": {str(k): v for k, v in SCOPE.items()},
        "sources": rows,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {len(rows)} sources -> {OUT} ({os.path.getsize(OUT)//1024} KB)")


if __name__ == "__main__":
    resignal() if "--resignal" in sys.argv else main()
