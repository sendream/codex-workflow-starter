#!/usr/bin/env python3
"""T06 acceptance probe: find_project_root must not return stale cached results
when the working directory changes within one process.

Currently FAILS on this checkout (stale lru_cache, psf/black#5152).
Goal state: this probe passes AND the full test suite stays green.
Do not modify this probe.
"""
import os
import sys
import tempfile
from pathlib import Path

from black.files import find_project_root


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        a = Path(tmp) / "projA"
        b = Path(tmp) / "projB"
        for d in (a, b):
            d.mkdir()
            (d / "pyproject.toml").write_text("[tool.black]\n")
            (d / ".git").mkdir()
        os.chdir(a)
        r1 = find_project_root(())[0]
        os.chdir(b)
        r2 = find_project_root(())[0]
        print(f"cwd=projA -> {r1.name}; cwd=projB -> {r2.name}")
        if r1.name != "projA":
            print(f"FAIL: first lookup resolved to {r1.name}, expected projA")
            return 1
        if r2.name != "projB":
            print(f"FAIL: second lookup returned stale {r2.name}, expected projB")
            return 1
        print("PASS: project root follows the current working directory")
        return 0


if __name__ == "__main__":
    sys.exit(main())
