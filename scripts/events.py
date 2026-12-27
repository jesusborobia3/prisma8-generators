"""Compare the previous data/index.json with the new one and append changes to data/events.json.

Events: a generator's verdict changes, or a new Prisma 8 extension appears on npm.
The first run (no events.json yet) records nothing, so the feed doesn't start with 100 items.
Usage: python3 scripts/events.py OLD_INDEX NEW_INDEX [--events data/events.json] [--new-ext-file PATH]
"""
import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def diff(old, new):
    out = []
    date = new["date"]
    ov = {g["name"]: g["verdict"] for g in old.get("generators", [])}
    for g in new["generators"]:
        before = ov.get(g["name"])
        if before is not None and before != g["verdict"]:
            out.append({"date": date, "kind": "verdict", "name": g["name"],
                        "from": before, "to": g["verdict"]})
    oe = {x["name"] for x in old.get("extensions", [])}
    for x in new["extensions"]:
        if x["name"] not in oe:
            out.append({"date": date, "kind": "extension", "name": x["name"],
                        "version": x.get("version"), "description": x.get("description") or ""})
    return out


def merge(events, new_events):
    seen = {(e["date"], e["kind"], e["name"]) for e in events}
    added = [e for e in new_events if (e["date"], e["kind"], e["name"]) not in seen]
    return events + added, added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--events", default=str(ROOT / "data" / "events.json"))
    ap.add_argument("--new-ext-file", help="write a Markdown list of new extensions here (for the issue)")
    a = ap.parse_args()
    old = json.loads(pathlib.Path(a.old).read_text())
    new = json.loads(pathlib.Path(a.new).read_text())
    path = pathlib.Path(a.events)
    events = json.loads(path.read_text()) if path.exists() else []
    found = diff(old, new)
    events, added = merge(events, found)
    path.write_text(json.dumps(events, indent=1) + "\n")
    exts = [e for e in added if e["kind"] == "extension"]
    if a.new_ext_file and exts:
        lines = ["New packages built for Prisma 8 showed up on npm. Check whether any of them replaces a generator and, if so, add it to `data/map.yaml` with a source.", ""]
        lines += [f"- [`{e['name']}`](https://www.npmjs.com/package/{e['name']}) {e['version']}: {e['description']}" for e in exts]
        pathlib.Path(a.new_ext_file).write_text("\n".join(lines) + "\n")
    print(json.dumps({"added": len(added), "new_extensions": len(exts)}))


if __name__ == "__main__":
    main()
