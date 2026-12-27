"""Join npm data with the hand-checked map into data/index.json (used by the CLI and the web)."""
import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TOP = 60
VERDICTS = ("replacement", "partial", "none", "unchecked")


def load():
    gens = json.loads((DATA / "generators.json").read_text())
    exts = json.loads((DATA / "extensions.json").read_text())
    mp = yaml.safe_load((DATA / "map.yaml").read_text())
    return gens, exts, mp


def validate_map(mp, known_ext=()):
    """Return a list of problems in map.yaml (empty list = fine)."""
    errs = []
    for name, e in (mp.get("generators") or {}).items():
        v = e.get("verdict")
        if v not in VERDICTS[:3]:
            errs.append(f"{name}: bad verdict {v!r}")
        uses = e.get("use") or []
        if v in ("replacement",) and not uses:
            errs.append(f"{name}: replacement without `use`")
        if v == "none" and uses:
            errs.append(f"{name}: verdict none but has `use`")
        if v == "partial" and not uses and not e.get("note"):
            errs.append(f"{name}: partial needs `use` or `note`")
        for u in uses:
            if not u.get("package") or not str(u.get("source", "")).startswith("https://"):
                errs.append(f"{name}: each `use` needs package and an https source")
            if known_ext and u.get("package") not in known_ext:
                errs.append(f"{name}: {u.get('package')} is not in extensions.json")
        if e.get("issue") and not str(e["issue"]).startswith("https://github.com/"):
            errs.append(f"{name}: issue must be a GitHub URL")
        if e.get("source") and not str(e["source"]).startswith("https://"):
            errs.append(f"{name}: source must be an https URL")
    p7 = mp.get("prisma7")
    if p7 is not None and not (str(p7.get("until", ""))[:2] == "20" and str(p7.get("source", "")).startswith("https://www.prisma.io/")):
        errs.append("prisma7: needs `until` (YYYY-MM-DD) and a prisma.io `source`")
    return errs


def build(gens, exts, mp, top=TOP):
    m = mp.get("generators") or {}
    ext_by = {x["name"]: x for x in exts["packages"]}
    rows = []
    for g in gens["packages"][:top]:
        e = m.get(g["name"], {})
        uses = []
        for u in e.get("use") or []:
            x = ext_by.get(u["package"], {})
            uses.append({**u, "version": x.get("version"), "weekly_downloads": x.get("weekly_downloads")})
        rows.append({
            "name": g["name"],
            "version": g["version"],
            "published": g["published"],
            "weekly_downloads": g["weekly_downloads"],
            "description": g["description"],
            "repository": g.get("repository", ""),
            "providers": g.get("bins") or [g["name"].split("/")[-1]],
            "verdict": e.get("verdict", "unchecked"),
            "note": e.get("note", ""),
            "issue": e.get("issue", ""),
            "source": e.get("source", ""),
            "use": uses,
            "issues_prisma8": g.get("issues_prisma8_urls", []),
        })
    providers = {}
    for r in rows:
        for p in r["providers"]:
            providers.setdefault(p, []).append(r["name"])
    for p, names in providers.items():  # package named like the bin first, then by downloads
        names.sort(key=lambda n: (n != p, -next(r["weekly_downloads"] for r in rows if r["name"] == n)))
    counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in VERDICTS}
    dl = {v: sum(r["weekly_downloads"] for r in rows if r["verdict"] == v) for v in VERDICTS}
    return {
        "date": gens["date"],
        "checked": mp.get("checked"),
        "prisma7": mp.get("prisma7") or {},
        "counts": counts,
        "downloads": dl,
        "generators": rows,
        "providers": providers,
        "extensions": [{k: x.get(k) for k in ("name", "version", "published", "weekly_downloads",
                                                "description", "repository")} for x in exts["packages"]],
    }


def main():
    gens, exts, mp = load()
    errs = validate_map(mp, {x["name"] for x in exts["packages"]})
    if errs:
        raise SystemExit("map.yaml:\n  " + "\n  ".join(errs))
    idx = build(gens, exts, mp)
    (DATA / "index.json").write_text(json.dumps(idx, indent=1) + "\n")
    print(idx["counts"], idx["downloads"])


if __name__ == "__main__":
    main()
