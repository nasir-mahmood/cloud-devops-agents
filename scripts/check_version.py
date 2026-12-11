#!/usr/bin/env python3
"""Check that VERSION, plugin.json, marketplace.json and CHANGELOG.md agree (one source of truth: VERSION).

python3 scripts/check_version.py          # exit 1 on mismatch
python3 scripts/check_version.py --set X  # write version X everywhere (CHANGELOG entry is still yours to write)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEMVER = re.compile(r"^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$")


def found() -> dict[str, str | None]:
    plugin = json.load(open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8"))
    market = json.load(open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8"))
    entry = next((p for p in market.get("plugins", []) if p.get("name") == plugin["name"]), {})
    log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    top = re.search(r"^## \[(\d+\.\d+\.\d+[^\]]*)\]", log, re.M)
    return {
        "VERSION": open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip(),
        "plugin.json": plugin.get("version"),
        "marketplace.json": entry.get("version", plugin.get("version")),
        "CHANGELOG.md": top.group(1) if top else None,
    }


def set_version(v: str) -> None:
    if not SEMVER.match(v):
        sys.exit(f"check-version: '{v}' is not SemVer (MAJOR.MINOR.PATCH)")
    open(os.path.join(ROOT, "VERSION"), "w", encoding="utf-8").write(v + "\n")
    for name in ("plugin.json", "marketplace.json"):
        p = os.path.join(ROOT, ".claude-plugin", name)
        t = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(re.sub(r'"version": "[^"]+"', f'"version": "{v}"', t))


def main() -> int:
    ap = argparse.ArgumentParser(prog="check-version")
    ap.add_argument("--set", metavar="X.Y.Z")
    a = ap.parse_args()
    if a.set:
        set_version(a.set)
    v = found()
    bad = {k: x for k, x in v.items() if x != v["VERSION"]}
    if not SEMVER.match(v["VERSION"] or ""):
        bad["VERSION"] = v["VERSION"]
    for k, x in v.items():
        print(f"{'ok  ' if k not in bad else 'FAIL'} {k:17} {x}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
