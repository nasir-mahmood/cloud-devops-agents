"""Run every tests/test_*.py and tests/test_*.sh script as one pytest item each.

The scripts stay runnable on their own (`python3 tests/test_x.py`, used by install.sh);
pytest adds standard discovery, reports (-q, --junitxml) and selection (-k).
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


def pytest_collect_file(parent, file_path):
    in_tests = str(file_path.parent) == HERE
    if in_tests and file_path.name.startswith("test_") and file_path.suffix in (".py", ".sh"):
        return ScriptFile.from_parent(parent, path=file_path)
    return None


class ScriptFile(pytest.File):
    def collect(self):
        yield ScriptItem.from_parent(self, name=self.path.stem)


class ScriptItem(pytest.Item):
    def runtest(self):
        cmd = ["bash", str(self.path)] if self.path.suffix == ".sh" else [sys.executable, str(self.path)]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=900, check=False)
        if p.returncode != 0:
            raise ScriptFailed((p.stdout + p.stderr)[-4000:])

    def repr_failure(self, excinfo, style=None):
        return str(excinfo.value) if isinstance(excinfo.value, ScriptFailed) else super().repr_failure(excinfo)

    def reportinfo(self):
        return self.path, 0, f"script: {self.path.name}"


class ScriptFailed(Exception):
    pass
