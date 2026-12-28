"""
Ohmetric: static pages for search engines. Run after score.py.

The interactive site lives at / and uses #/ routes, which search engines treat
as one page. This script writes one plain HTML page per source at
/source/<id>/, a browsable list at /sources/, sitemap.xml and robots.txt.
Each page carries the same numbers as the interactive profile and links to it.
"""
import html
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
D = json.load(open(os.path.join(ROOT, "data", "journals.json"), encoding="utf-8"))
SITE = "https://ohmetric.org"
SC = json.load(open(os.path.join(HERE, "cache", "selfcite.json")))
SUB = {int(k): v for k, v in D["subfields"].items()}
W0, W1 = D["window"]
e = html.escape

CSS = """body{margin:0;background:#F7F9FB;color:#0E2240;font:400 17px/1.55 "Barlow",system-ui,sans-serif}
a{color:#1F5FD1;text-underline-offset:2px}.w{max-width:860px;margin:0 auto;padding:0 24px}
header{background:#fff;border-bottom:1px solid #D5DCE4}header .w{display:flex;align-items:center;gap:10px;height:64px}
header a{display:flex;align-items:center;gap:10px;text-decoration:none;color:#0E2240;font-weight:600;font-size:22px}
h1{font-weight:600;font-size:34px;line-height:1.15;margin:40px 0 6px}.m{color:#4A5A70;margin:0 0 28px}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:20px;border-top:2px solid #0E2240;padding-top:18px;margin:0 0 24px}
dt{color:#4A5A70;font-size:15px}dd{margin:2px 0 0;font-size:26px;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:15px}td,th{text-align:left;padding:7px 8px 7px 0;border-bottom:1px solid #E6EBF1;vertical-align:top}
.n{text-align:right}footer{color:#4A5A70;font-size:14px;margin:48px 0 32px;border-top:1px solid #D5DCE4;padding-top:16px}
.btn{display:inline-block;border:1.5px solid #0E2240;padding:8px 16px;border-radius:3px;text-decoration:none;color:#0E2240;font-weight:500}"""

HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<meta name="description" content="{desc}"><link rel="canonical" href="{url}"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link href="https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&display=swap" rel="stylesheet"><style>{css}</style>{extra}</head><body>
<header><div class="w"><a href="/"><img src="/logo-mark.svg" width="32" height="32" alt="">ohmetric</a></div></header><main class="w">"""
FOOT = """<footer>Ohmetric is an open citation index for electrical, electronic and computer engineering, built on
<a href="https://openalex.org">OpenAlex</a> open data. Build {v}, method {m}. <a href="/#/method">How the numbers are made</a>.</footer></main></body></html>"""


def f2(x):
    return "–" if x is None else f"{x:,.2f}"


def page(s):
    sid, typ = s["id"], ("Conference proceedings" if s["type"] == "conference" else "Journal")
    sub = SUB[s["primary"]]
    url = f"{SITE}/source/{sid}/"
    peers = "conference series" if s["type"] == "conference" else "journals"
    if s["pct"] is None and s.get("infield_status") == "pending":
        rank = "In-field citations for the current window have not been collected yet; the source is ranked after the next weekly build."
    elif s["pct"] is None:
        rank = (f"Listed but not ranked: ranking needs at least 100 items in {W0}–{W1} and at least 30 in-field items "
                f"in {W0}–{W1 - 1} (this source has {s['window_works']:,} and {s['n_in']:,}).")
    else:
        rng = (f"stable at {s['pct']}" if s["pct_lo"] == s["pct_hi"]
               else f"likely between {s['pct_lo']} and {s['pct_hi']}")
        head = (f"Rank {s['rank']} of {s['peers']} {peers} in {sub}" if s["peers"] < 10
                else f"Percentile {s['pct']} among {s['peers']} {peers} in {sub}")
        rank = (f"{head} by citation score ({rng}, given the number of items). "
                f"OpenAlex's 2-year citedness over all of its items, including those outside the field, is {f2(s['cit2y'])}.")
    v = SC.get(sid)
    selfc = (f"{100 * v['self'] / v['n']:.1f}% of the distinct works cited by a sample of its recent articles were published in the journal itself."
             if v and v.get("self") is not None else None)
    def sigtext(g):
        if g["k"] == "volume_spike":
            return f"Output spike: last year about {g['v']} times the average of the three years before."
        return f"Very high output: {g['v']:,} items in one year."
    sig = "".join(f"<li>{e(sigtext(g))}</li>" for g in s["signals"])
    mix = sorted(s["mix"].items(), key=lambda kv: -kv[1])
    desc = (f"{s['name']}: {typ.lower()} in {sub}. 2-year citedness {f2(s['cit2y_in'])}"
            + (f", percentile {s['pct']} among {peers} in the subfield" if s["pct"] is not None else "")
            + f". Open data from Ohmetric, built on OpenAlex.")
    ld = {"@context": "https://schema.org", "@type": "Periodical" if s["type"] == "journal" else "CreativeWorkSeries",
          "name": s["name"], "url": url}
    if s["issn"]:
        ld["issn"] = s["issn"]
    if s["publisher"]:
        ld["publisher"] = {"@type": "Organization", "name": s["publisher"]}
    out = [HEAD.format(title=e(f"{s['name']} — Ohmetric"), desc=e(desc), url=url, css=CSS,
                       extra=f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'),
           f"<h1>{e(s['name'])}</h1>",
           f"<p class=\"m\">{e(s['publisher'] or 'Publisher unknown')}{', ' + e(s['country']) if s['country'] else ''} · {typ}"
           f"{' · ISSN ' + e(s['issn']) if s['issn'] else ''} · Primary subfield: {e(sub)}</p>",
           "<dl>",
           f"<div><dt>Citation score (1.00 = index average)</dt><dd>{f2(s.get('ncs'))}</dd></div>",
           f"<div><dt>2-year citedness, in-field items</dt><dd>{f2(s['cit2y_in'])}</dd></div>",
           f"<div><dt>{'Rank' if (s['peers'] or 99) < 10 else 'Percentile'} among {peers}</dt><dd>{'Not ranked' if s['pct'] is None else (str(s['rank']) + ' of ' + str(s['peers']) if s['peers'] < 10 else s['pct'])}</dd></div>",
           f"<div><dt>h-index</dt><dd>{s['h'] if s['h'] is not None else '–'}</dd></div>",
           f"<div><dt>Items, {W0}–{W1}</dt><dd>{s['window_works']:,}</dd></div></dl>",
           f"<p>{e(rank)}</p>",
           f"<p>{round(100 * s['scope_share'])}% of its items in {W0}–{W1} fall in Ohmetric's scope.</p>",
           "<table><tr><th>Subfield</th><th class=\"n\">Items</th></tr>"
           + "".join(f"<tr><td>{e(SUB[int(k)])}</td><td class=\"n\">{n:,}</td></tr>" for k, n in mix) + "</table>",
           f"<p>Open access: {'yes' if s['oa'] else 'no'}. Listed in DOAJ: {'yes' if s['doaj'] else 'no'}."
           + (f" {e(selfc)}" if selfc else "") + "</p>",
           (f"<h2>Signals</h2><ul>{sig}</ul><p class=\"m\">Signals point to patterns worth a closer look. They are not verdicts.</p>"
            if sig else ""),
           f"<p><a class=\"btn\" href=\"/#/source/{sid}\">Open the interactive profile</a> "
           f"<a href=\"https://openalex.org/sources/{sid}\">Raw record in OpenAlex</a></p>",
           FOOT.format(v=e(D["version"]), m=e(D.get("method", "")))]
    return "\n".join(out)


def main():
    rows = D["sources"]
    base = os.path.join(ROOT, "source")
    shutil.rmtree(base, ignore_errors=True)  # sources that left the index lose their page
    for s in rows:
        os.makedirs(os.path.join(base, s["id"]), exist_ok=True)
        open(os.path.join(base, s["id"], "index.html"), "w", encoding="utf-8").write(page(s))
    # browsable list, by subfield
    by = {}
    for s in rows:
        by.setdefault(s["primary"], []).append(s)
    lst = [HEAD.format(title="All sources — Ohmetric", desc=f"All {len(rows):,} journals and conference proceedings in the Ohmetric index, by subfield.",
                       url=f"{SITE}/sources/", css=CSS, extra=""),
           f"<h1>All sources</h1><p class=\"m\">{len(rows):,} journals and conference proceedings, by primary subfield.</p>"]
    for sf in sorted(by, key=lambda k: SUB[k]):
        items = sorted(by[sf], key=lambda s: s["name"].lower())
        lst.append(f"<h2>{e(SUB[sf])}</h2><ul>" + "".join(
            f"<li><a href=\"/source/{s['id']}/\">{e(s['name'])}</a></li>" for s in items) + "</ul>")
    lst.append(FOOT.format(v=e(D["version"]), m=e(D.get("method", ""))))
    os.makedirs(os.path.join(ROOT, "sources"), exist_ok=True)
    open(os.path.join(ROOT, "sources", "index.html"), "w", encoding="utf-8").write("\n".join(lst))
    day = D["built"][:10]
    urls = [f"{SITE}/", f"{SITE}/sources/"] + [f"{SITE}/source/{s['id']}/" for s in rows]
    open(os.path.join(ROOT, "sitemap.xml"), "w").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc><lastmod>{day}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(ROOT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print("pages:", len(rows))


if __name__ == "__main__":
    main()
