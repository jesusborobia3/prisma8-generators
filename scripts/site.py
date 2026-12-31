"""Build the static site from data/index.json and data/events.json.

Writes OUT/index.html, OUT/feed.xml and OUT/index.json. No third-party deps.
Usage: python3 scripts/site.py [OUT]   (default: site/)
"""
import html
import json
import pathlib
import re
import sys
from email.utils import format_datetime
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = "https://jesusborobia3.github.io/prisma8-generators/"
REPO = "https://github.com/jesusborobia3/prisma8-generators"
LABEL = {
    "replacement": "Replacement",
    "partial": "Partial",
    "none": "No path yet",
    "unchecked": "Not checked",
}


def anchor(name):
    """Same as anchor() in src/lib.mjs, so CLI links land on the right row."""
    return re.sub(r"[^a-zA-Z0-9]+", "-", re.sub(r"^@", "", name)).lower()


def e(s):
    return html.escape(str(s or ""), quote=True)


def fmt_dl(n):
    n = n or 0
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f} M"
    if n >= 1000:
        return f"{n / 1000:.0f} k"
    return str(n)


def row_html(g):
    a = anchor(g["name"])
    rc_badge = ' <span class="v rc">rc build</span>'
    uses = "".join(
        f'<li><a href="https://www.npmjs.com/package/{e(u["package"])}"><code>{e(u["package"])}</code></a>'
        f'{" " + e(u["version"]) if u.get("version") else ""}'
        f'{rc_badge if "-rc." in (u.get("version") or "") else ""}: {e(u.get("note"))} '
        f'<a href="{e(u["source"])}">source</a></li>'
        for u in g["use"])
    extra = []
    if g["note"]:
        extra.append(f"<p>{e(g['note'])}</p>")
    if uses:
        extra.append(f"<ul>{uses}</ul>")
    if g["issue"]:
        extra.append(f'<p><a href="{e(g["issue"])}">Prisma 8 issue in its repo</a></p>')
    if g.get("source"):
        extra.append(f'<p><a href="{e(g["source"])}">source</a></p>')
    if g["verdict"] == "unchecked":
        extra.append(f'<p>Not checked by hand yet. <a href="{REPO}/blob/main/data/map.yaml">Add it to map.yaml</a> with a source.</p>')
    providers = ", ".join(f"<code>{e(p)}</code>" for p in g["providers"])
    name_link = g["repository"] or f"https://www.npmjs.com/package/{g['name']}"
    published = f" · {e(g['published'])}" if g.get("published") else ""
    return (
        f'<tr id="{a}" data-v="{e(g["verdict"])}" data-q="{e((g["name"] + " " + " ".join(g["providers"]) + " " + (g["description"] or "")).lower())}">'
        f'<td data-l="Generator"><a href="#{a}" class="anc">#</a> <a href="{e(name_link)}"><code>{e(g["name"])}</code></a> {e(g["version"])}{published}'
        f'<div class="sub">provider: {providers}</div></td>'
        f'<td data-l="Downloads/week" class="num">{fmt_dl(g["weekly_downloads"])}</td>'
        f'<td data-l="Prisma 8"><span class="v {e(g["verdict"])}">{LABEL[g["verdict"]]}</span>{"".join(extra)}</td>'
        "</tr>")


def ext_html(x):
    return (f'<tr><td data-l="Package"><a href="https://www.npmjs.com/package/{e(x["name"])}"><code>{e(x["name"])}</code></a> {e(x["version"])}</td>'
            f'<td data-l="Downloads/week" class="num">{fmt_dl(x["weekly_downloads"])}</td>'
            f'<td data-l="What it does">{e(x["description"])}</td></tr>')


CSS = """
body{font:16px/1.5 system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:1rem;color:#1b1b1b}
code{font-size:.92em;word-break:break-word}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #ddd;padding:.5rem;text-align:left;vertical-align:top}
td ul{margin:.3rem 0;padding-left:1.1rem}td p{margin:.3rem 0}
.num{text-align:right;white-space:nowrap}.sub{color:#555;font-size:.88em}
.v{display:inline-block;padding:0 .45rem;border-radius:4px;font-weight:600;font-size:.9em}
.replacement{background:#d7f5dd}.partial,.rc{background:#fff1c2}.none{background:#ffd8d8}.unchecked{background:#e8e8e8}
.anc{color:#999;text-decoration:none}tr:target{background:#fffbe0}
.bar{display:flex;flex-wrap:wrap;gap:.5rem;margin:1rem 0}.bar input{flex:1 1 14rem;padding:.4rem;font-size:1rem}
.bar label{white-space:nowrap}pre{background:#f4f4f4;padding:.6rem;overflow-x:auto}
@media (max-width:700px){thead{display:none}table,tbody,tr,td{display:block;width:auto}
tr{border-bottom:2px solid #ccc;padding:.4rem 0}td{border:0;padding:.2rem 0}.num{text-align:left}
td.num::before{content:attr(data-l) ": ";color:#555}}
"""

JS = """
const q=document.getElementById('q'),boxes=[...document.querySelectorAll('.bar input[type=checkbox]')];
function f(){const s=q.value.trim().toLowerCase(),on=new Set(boxes.filter(b=>b.checked).map(b=>b.value));let n=0;
for(const r of document.querySelectorAll('#gens tbody tr')){const ok=on.has(r.dataset.v)&&(!s||r.dataset.q.includes(s));r.hidden=!ok;if(ok)n++}
document.getElementById('n').textContent=n}
q.addEventListener('input',f);boxes.forEach(b=>b.addEventListener('change',f));
const p=new URLSearchParams(location.search).get('q');if(p){q.value=p}
if(location.hash){const t=document.querySelector(location.hash.replace(/[^#a-z0-9-]/g,''));if(t){t.hidden=false}}
f();
"""


def page(idx, events):
    c, d = idx["counts"], idx["downloads"]
    checked = c["replacement"] + c["partial"] + c["none"]
    rows = "".join(row_html(g) for g in idx["generators"])
    exts = "".join(ext_html(x) for x in sorted(idx["extensions"], key=lambda x: -(x["weekly_downloads"] or 0)))
    boxes = "".join(
        f'<label><input type="checkbox" value="{v}" checked> {LABEL[v]} ({c[v]})</label>' for v in LABEL)
    recent = "".join(f"<li>{e(ev['date'])}: {e(event_title(ev))}</li>" for ev in reversed(events[-10:]))
    recent = f"<h2>Recent changes</h2><ul>{recent}</ul>" if recent else ""
    p7d = idx.get("prisma7") or {}
    p7 = (f'<p><strong>If a generator you need has no Prisma 8 path, stay on Prisma 7:</strong> <code>npm install --save-dev prisma@7</code> and pin it. '
          f'<code>npm install prisma</code> now installs Prisma 8. Prisma 7 gets bug fixes and security updates until {e(p7d["until"])} '
          f'(<a href="{e(p7d["source"])}">Prisma release status</a>).</p>') if p7d.get("until") else ""
    summary = "".join(
        f"<tr><td><span class=\"v {v}\">{LABEL[v]}</span></td><td class=\"num\">{c[v]}</td><td class=\"num\">{fmt_dl(d[v])}</td></tr>"
        for v in ("replacement", "partial", "none"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>What replaces each Prisma generator on Prisma 8</title>
<meta name="description" content="Prisma 8 has no generator blocks. For each community generator, what to use instead, with a source for every answer.">
<link rel="alternate" type="application/rss+xml" title="Changes" href="feed.xml">
<style>{CSS}</style></head><body>
<h1>What replaces each Prisma generator on Prisma 8</h1>
<p>Prisma 8 (stable since 8.0.1, 22 December 2026) has no <code>generator</code> blocks, so every generator in your <code>schema.prisma</code> stops running when you upgrade. This page says what to use instead for the {len(idx['generators'])} most downloaded generators on npm. Each answer links to the README, release or issue that backs it. The {checked} most downloaded are checked by hand (last check: {e(idx['checked'])}); npm data from {e(idx['date'])}.</p>
{p7}
<table><thead><tr><th>Verdict</th><th class="num">Generators</th><th class="num">Downloads/week</th></tr></thead><tbody>{summary}</tbody></table>
<p>Check your own schema (it reads <code>schema.prisma</code> or <code>prisma/schema/</code> and links back here):</p>
<pre>npx github:jesusborobia3/prisma8-generators</pre>
<p><a href="{REPO}">Repository</a> · <a href="index.json">index.json</a> · <a href="feed.xml">RSS of changes</a> · <a href="#extensions">Prisma 8 extensions on npm</a></p>
{recent}
<h2>Generators</h2>
<div class="bar"><input id="q" type="search" placeholder="Filter by name or provider" aria-label="Filter">{boxes}</div>
<p><span id="n"></span> shown.</p>
<table id="gens"><thead><tr><th>Generator</th><th class="num">Downloads/week</th><th>On Prisma 8</th></tr></thead><tbody>{rows}</tbody></table>
<h2 id="extensions">Packages built for Prisma 8 ({len(idx['extensions'])})</h2>
<p>Packages on npm named <code>@prisma/orm-extension-*</code> or <code>prisma-orm-extension-*</code>, or with a peer on <code>@prisma/orm-framework</code>. Being listed here doesn't mean they replace anything.</p>
<table><thead><tr><th>Package</th><th class="num">Downloads/week</th><th>What it does</th></tr></thead><tbody>{exts}</tbody></table>
<p class="sub">Not affiliated with Prisma. Wrong or missing? <a href="{REPO}/blob/main/data/map.yaml">Edit map.yaml</a> with a link to the source. MIT licence.</p>
<script>{JS}</script><script data-goatcounter="https://jesusbs14.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body></html>
"""


def event_title(ev):
    if ev["kind"] == "verdict":
        return f"{ev['name']}: {LABEL.get(ev['from'], ev['from'])} → {LABEL.get(ev['to'], ev['to'])}"
    return f"New Prisma 8 package on npm: {ev['name']} {ev.get('version') or ''}".strip()


def feed(events):
    items = []
    for ev in reversed(events[-50:]):
        dt = datetime.fromisoformat(ev["date"]).replace(tzinfo=timezone.utc)
        link = SITE + ("#" + anchor(ev["name"]) if ev["kind"] == "verdict" else "#extensions")
        guid = f"{ev['date']}-{ev['kind']}-{ev['name']}"
        items.append(
            f"<item><title>{e(event_title(ev))}</title><link>{e(link)}</link>"
            f"<guid isPermaLink=\"false\">{e(guid)}</guid><pubDate>{format_datetime(dt)}</pubDate>"
            f"<description>{e(ev.get('description') or event_title(ev))}</description></item>")
    return ('<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel>'
            "<title>Prisma 8 generator replacements: changes</title>"
            f"<link>{SITE}</link><description>Verdict changes and new Prisma 8 packages on npm.</description>"
            + "".join(items) + "</channel></rss>\n")


def main(out="site"):
    idx = json.loads((DATA / "index.json").read_text())
    ep = DATA / "events.json"
    events = json.loads(ep.read_text()) if ep.exists() else []
    o = pathlib.Path(out)
    o.mkdir(parents=True, exist_ok=True)
    (o / "index.html").write_text(page(idx, events))
    (o / "feed.xml").write_text(feed(events))
    (o / "index.json").write_text(json.dumps(idx) + "\n")
    print(f"wrote {o}/index.html ({len(idx['generators'])} generators), feed.xml ({len(events)} events)")


if __name__ == "__main__":
    main(*sys.argv[1:2])
