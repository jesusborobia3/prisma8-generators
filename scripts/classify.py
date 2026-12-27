"""Pure helpers to tell generators apart from runtime libraries (tested)."""

GEN_DEPS = ("@prisma/generator-helper", "@prisma/generator")
P8_DEPS = ("@prisma/orm-framework", "@prisma/orm-toolchain", "@prisma/orm-family-sql",
           "@prisma/orm-postgres", "@prisma/orm-postgres-contrib", "@prisma/orm-sqlite",
           "@prisma/orm-mysql", "@prisma/orm-mongo", "@prisma/orm-mariadb")
P8_WORDS = ("prisma 8", "prisma orm 8", "prisma-8", "prisma@8", "contract.json", "contract emit", "prisma next")


def is_generator(m, docs_list=()):
    """A package is a generator if it ships the generator hook or is in the docs list."""
    if m["name"].startswith("@prisma/"):
        return False
    deps = set(m.get("deps", [])) | set(m.get("peers", {}))
    if any(d in deps for d in P8_DEPS):
        return False
    return m["name"] in docs_list or any(d in deps for d in GEN_DEPS)


def is_prisma8(m):
    name = m["name"]
    if name.startswith(("@prisma/orm-extension-", "prisma-orm-extension-")):
        return True
    if name.startswith("@prisma/"):
        return False
    deps = set(m.get("deps", [])) | set(m.get("peers", {}))
    return any(d in deps for d in P8_DEPS)


def mentions_prisma8(text):
    t = (text or "").lower()
    return [w for w in P8_WORDS if w in t]


def provider_to_package(provider):
    """Map a schema.prisma `provider` string to an npm package name, or None for built-ins."""
    p = provider.strip().strip('"').strip("'")
    if p in ("prisma-client-js", "prisma-client", ""):
        return None
    for prefix in ("npx ", "pnpm exec ", "pnpm dlx ", "yarn ", "bunx ", "bun x "):
        if p.startswith(prefix):
            p = p[len(prefix):].strip()
    if p.startswith(("node ", "tsx ", "ts-node ")):
        p = p.split(None, 1)[1] if " " in p else ""
    if "node_modules/" in p:
        rest = p.split("node_modules/", 1)[1].split("/")
        return "/".join(rest[:2]) if rest[0].startswith("@") else rest[0]
    if p.startswith((".", "/")):
        return None  # local generator script
    p = p.split()[0]
    if p.startswith("@"):
        parts = p.split("/")
        base = "/".join(parts[:2])
    else:
        base = p.split("/")[0]
    # strip a version: pkg@1.2.3 or @scope/pkg@1
    at = base.rfind("@")
    if at > 0:
        base = base[:at]
    return base
