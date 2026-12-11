"""Shared helpers for cloud-devops-agents scripts and hooks (standard library only).

One source of truth for: project root detection, timestamps, secret redaction, JSON I/O and CLI errors.
Hooks import this module by adding ``<plugin>/scripts`` to ``sys.path``.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from typing import Any, NoReturn

EXIT_OK, EXIT_FAIL, EXIT_USAGE = 0, 1, 2

SECRET_RE = re.compile(
    r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9]{20,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?i:(password|secret|token|api[_-]?key)\s*[=:]\s*)\S+)"
)


def now() -> str:
    """UTC timestamp, ISO 8601, second precision (e.g. 2026-12-04T14:00:00Z)."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def redact(text: Any) -> str:
    """Mask common secret shapes, keeping a short prefix for recognition."""
    return SECRET_RE.sub(lambda m: (m.group(0)[:4] + "****") if not m.group(2) else m.group(2) + "****", str(text))


def project_root(cwd: str | None = None) -> str:
    """Project root: $CLAUDE_PROJECT_DIR, else the nearest parent with .git or .devops, else cwd."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and os.path.isdir(env):
        return env
    start = os.path.abspath(cwd or os.getcwd())
    d = start
    while True:
        if os.path.isdir(os.path.join(d, ".git")) or os.path.isdir(os.path.join(d, ".devops")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return start
        d = parent


def read_json(path: str, default: Any = None) -> Any:
    """Read JSON; return ``default`` if the file is missing or invalid."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path: str, data: Any) -> None:
    """Write JSON atomically (temp file + rename), creating parent folders."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def die(prog: str, message: str, code: int = EXIT_FAIL) -> NoReturn:
    """Print ``<prog>: <message>`` to stderr and exit with ``code``."""
    print(f"{prog}: {message}", file=sys.stderr)
    sys.exit(code)
