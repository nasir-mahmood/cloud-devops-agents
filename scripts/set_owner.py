#!/usr/bin/env python3
"""Put your GitHub username into every link, before the first push.

  python3 scripts/set_owner.py <github-username>

Replaces the placeholder YOUR-GITHUB-USER in the manifests, README, docs, CODEOWNERS and installer.
Safe to run once; afterwards the placeholder is gone and the command reports 0 files.
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACEHOLDER = "YOUR-GITHUB-USER"
SKIP = {".git", "node_modules", ".pytest_cache", ".ruff_cache", "dist"}


def main() -> int:
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", sys.argv[1]):
        print(__doc__.strip())
        return 2
    user, changed = sys.argv[1], 0
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in files:
            p = os.path.join(d, f)
            if p == os.path.abspath(__file__):
                continue
            try:
                t = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            if PLACEHOLDER in t:
                open(p, "w", encoding="utf-8").write(t.replace(PLACEHOLDER, user))
                changed += 1
                print(f"  updated {os.path.relpath(p, ROOT)}")
    print(f"set-owner: {changed} file(s) now point to github.com/{user}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
