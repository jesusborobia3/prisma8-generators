"""Collect Prisma 7 generators and Prisma 8 extensions from npm.

Writes data/generators.json and data/extensions.json. No third-party deps.
Usage: python3 scripts/fetch.py [--limit N]
"""
import argparse
import json
import pathlib
import time
import urllib.parse
import urllib.request
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REG = "https://registry.npmjs.org"
UA = {"User-Agent": "prisma8-generators-index"}

# Community generators listed on prisma.io/docs/orm/prisma-schema/overview/generators (27-12-2026)
DOCS_LIST = [
    "prisma-dbml-generator", "prisma-docs-generator", "prisma-json-schema-generator",
    "prisma-json-types-generator", "typegraphql-prisma", "typegraphql-prisma-nestjs",
    "prisma-typegraphql-types-gen", "nexus-prisma", "prisma-nestjs-graphql", "prisma-appsync",
    "prisma-kysely", "prisma-generator-nestjs-dto", "prisma-erd-generator",
    "prisma-generator-plantuml-erd", "prisma-class-generator", "zod-prisma", "prisma-pothos-types",
    "prisma-generator-pothos-codegen", "prisma-joi-generator", "prisma-yup-generator",
    "prisma-class-validator-generator", "prisma-zod-generator", "prisma-trpc-generator",
    "prisma-json-server-generator", "prisma-trpc-shield-generator", "prisma-custom-models-generator",
    "nestjs-prisma-graphql-crud-gen", "prisma-generator-dart", "prisma-generator-graphql-typedef",
    "prisma-markdown", "prisma-models-graph", "prisma-generator-fake-data", "prisma-generator-drizzle",
    "prisma-generator-express", "prisma-generator-typescript-interfaces", "prismabox", "prisma-openapi",
    "@lexmata/prisma-ent-generator", "@lexmata/prisma-python-generator",
    "@pegasusheavy/nestjs-prisma-graphql", "@tommasomeli/prisma-generator-nestjs-dto",
    # Popular generators missing from the docs page
    "zod-prisma-types", "prisma-dbml-generator", "@quramy/prisma-fabbrica", "drizzle-prisma-generator",
]
SEARCHES = ["keywords:prisma-generator", "keywords:prisma generator", "prisma-generator",
            "prisma generator", "prisma-orm-extension", "keywords:prisma-8", "keywords:prisma-orm-extension"]
from classify import GEN_DEPS, P8_DEPS  # noqa: E402,F401


def get(url, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            if i == retries - 1:
                return None
            time.sleep(2 * (i + 1))


def search(text):
    names = []
    for frm in (0, 250):
        d = get(f"{REG}/-/v1/search?text={urllib.parse.quote(text)}&size=250&from={frm}")
        if not d or not d.get("objects"):
            break
        names += [o["package"]["name"] for o in d["objects"]]
        if len(d["objects"]) < 250:
            break
    return names


def manifest(name):
    d = get(f"{REG}/{name.replace('/', '%2F')}")
    if not d or "dist-tags" not in d:
        return None
    latest = d["dist-tags"].get("latest")
    v = d.get("versions", {}).get(latest, {})
    return {
        "name": name,
        "version": latest,
        "published": (d.get("time") or {}).get(latest, "")[:10],
        "description": (v.get("description") or d.get("description") or "")[:200],
        "repository": repo_url(v.get("repository") or d.get("repository")),
        "deps": sorted(set(v.get("dependencies") or {})),
        "peers": v.get("peerDependencies") or {},
        "deprecated": bool(v.get("deprecated")),
        "bin": bool(v.get("bin")),
    }


def repo_url(r):
    if isinstance(r, dict):
        r = r.get("url")
    if not r:
        return ""
    r = r.replace("git+", "").replace("git://", "https://").replace("ssh://git@", "https://")
    r = r.replace("git@github.com:", "https://github.com/")
    return r[:-4] if r.endswith(".git") else r


def downloads(names):
    out = {}
    plain = [n for n in names if not n.startswith("@")]
    for i in range(0, len(plain), 120):
        chunk = plain[i:i + 120]
        d = get("https://api.npmjs.org/downloads/point/last-week/" + ",".join(chunk)) or {}
        if len(chunk) == 1:
            d = {chunk[0]: d}
        for n, v in d.items():
            out[n] = (v or {}).get("downloads", 0)
    for n in names:
        if n.startswith("@"):
            d = get("https://api.npmjs.org/downloads/point/last-week/" + n) or {}
            out[n] = d.get("downloads", 0)
    return out


def classify(m):
    deps = set(m["deps"]) | set(m["peers"])
    if any(d in deps for d in P8_DEPS):
        return "prisma8"
    if any(d in deps for d in GEN_DEPS):
        return "generator"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    names = list(dict.fromkeys(DOCS_LIST))
    for s in SEARCHES:
        names += search(s)
    names = [n for n in dict.fromkeys(names) if "prisma" in n.lower() or n in DOCS_LIST]
    if a.limit:
        names = names[: a.limit]
    gens, exts = [], []
    for n in names:
        m = manifest(n)
        if not m:
            continue
        kind = classify(m)
        if n.startswith("@prisma/orm-extension-") or n.startswith("prisma-orm-extension-"):
            kind = "prisma8"
        if kind == "generator" or (kind is None and n in DOCS_LIST):
            m["kind"] = "generator"
            gens.append(m)
        elif kind == "prisma8" and not n.startswith(("@prisma/orm-family", "@prisma/orm-target")) \
                and n not in P8_DEPS and n not in ("prisma", "@prisma/cli"):
            m["kind"] = "prisma8"
            exts.append(m)
    dl = downloads([m["name"] for m in gens + exts])
    for m in gens + exts:
        m["weekly_downloads"] = dl.get(m["name"], 0)
    gens.sort(key=lambda m: -m["weekly_downloads"])
    exts.sort(key=lambda m: -m["weekly_downloads"])
    DATA.mkdir(exist_ok=True)
    stamp = time.strftime("%Y-%m-%d", time.gmtime())
    (DATA / "generators.json").write_text(json.dumps({"date": stamp, "packages": gens}, indent=1) + "\n")
    (DATA / "extensions.json").write_text(json.dumps({"date": stamp, "packages": exts}, indent=1) + "\n")
    print(f"{len(names)} candidates, {len(gens)} generators, {len(exts)} Prisma 8 packages")


if __name__ == "__main__":
    main()
