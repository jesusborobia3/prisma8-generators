"""Re-classify fetched packages and add Prisma 8 signals to the top generators.

For each of the top N generators: does the README of the latest version mention
Prisma 8, and how many issues in its GitHub repo mention "Prisma 8"?
GitHub search uses $GH_TOKEN if set (read from env, never stored).
Usage: python3 scripts/enrich.py [--top 60]
"""
import argparse
import json
import os
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from classify import is_generator, is_prisma8, mentions_prisma8  # noqa: E402
from fetch import DOCS_LIST, REG, get  # noqa: E402

P8_RE = re.compile(r"prisma\s*(orm\s*)?v?8(\.\d|\b)(?!\d)|prisma[ -]next|contract\.json", re.I)
DATA = pathlib.Path(__file__).resolve().parent.parent / "data"


def gh_repo(url):
    m = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)", url or "")
    return f"{m.group(1)}/{m.group(2)}" if m else None


def gh_issue_count(repo):
    q = urllib.parse.quote(f'repo:{repo} is:issue "prisma 8"')
    headers = {"User-Agent": "prisma8-generators-index", "Accept": "application/vnd.github+json"}
    tok = os.environ.get("GH_TOKEN")
    if tok:
        headers["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(f"https://api.github.com/search/issues?q={q}&per_page=30", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        hits = [i for i in d.get("items", [])
                if P8_RE.search((i.get("title") or "") + "\n" + (i.get("body") or ""))]
        hits.sort(key=lambda i: -i.get("comments", 0))
        return len(hits), [{"url": i["html_url"], "title": i["title"][:120], "state": i["state"],
                            "comments": i.get("comments", 0)} for i in hits[:3]]
    except Exception:  # noqa: BLE001
        return None, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--no-github", action="store_true")
    a = ap.parse_args()
    g = json.loads((DATA / "generators.json").read_text())
    e = json.loads((DATA / "extensions.json").read_text())
    allp = {m["name"]: m for m in g["packages"] + e["packages"]}.values()
    gens = sorted([m for m in allp if is_generator(m, DOCS_LIST)], key=lambda m: -m["weekly_downloads"])
    exts = sorted([m for m in allp if is_prisma8(m)], key=lambda m: -m["weekly_downloads"])
    for m in gens[: a.top]:
        d = get(f"{REG}/{m['name'].replace('/', '%2F')}") or {}
        m["readme_prisma8"] = mentions_prisma8(d.get("readme", ""))
        latest = (d.get("dist-tags") or {}).get("latest")
        b = ((d.get("versions") or {}).get(latest) or {}).get("bin") or {}
        m["bins"] = sorted(b) if isinstance(b, dict) else [m["name"].split("/")[-1]]
        repo = gh_repo(m.get("repository"))
        m["github"] = repo
        if repo and not a.no_github:
            n, urls = gh_issue_count(repo)
            m["issues_prisma8"] = n
            m["issues_prisma8_urls"] = urls
            time.sleep(2.2)
    g["packages"], e["packages"] = gens, exts
    (DATA / "generators.json").write_text(json.dumps(g, indent=1) + "\n")
    (DATA / "extensions.json").write_text(json.dumps(e, indent=1) + "\n")
    print(f"{len(gens)} generators, {len(exts)} Prisma 8 packages; enriched top {a.top}")


if __name__ == "__main__":
    main()
