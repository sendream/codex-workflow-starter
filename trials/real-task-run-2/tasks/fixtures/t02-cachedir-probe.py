#!/usr/bin/env python3
"""T02 acceptance probe: black must accept `--cache-dir PATH` on the CLI, use it
for cache files, and let it take precedence over BLACK_CACHE_DIR
(psf/black#5174; precedence modeled on BLACK_NUM_WORKERS / --workers).

Currently FAILS on this checkout (no such option). Goal state: this probe
passes AND the full test suite stays green. Do not modify this probe.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_black(args: list[str], env_extra: dict[str, str]) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "NO_COLOR"}
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "black", *args],
        capture_output=True,
        text=True,
        env=env,
    )


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / "sample.py"
        target.write_text("x = 1\n")
        cli_cache = root / "cli-cache"
        env_cache = root / "env-cache"

        r = run_black(
            ["--cache-dir", str(cli_cache), str(target)],
            {"BLACK_CACHE_DIR": str(env_cache)},
        )
        if r.returncode != 0:
            print(f"FAIL: black --cache-dir exited {r.returncode}")
            print(r.stderr.strip()[:400])
            return 1
        cli_files = list(cli_cache.rglob("*")) if cli_cache.exists() else []
        env_files = list(env_cache.rglob("*")) if env_cache.exists() else []
        print(f"cli cache entries: {len(cli_files)}; env cache entries: {len(env_files)}")
        if not cli_files:
            print("FAIL: --cache-dir was accepted but no cache was written there")
            return 1
        if env_files:
            print("FAIL: BLACK_CACHE_DIR was used despite --cache-dir (wrong precedence)")
            return 1
        print("PASS: --cache-dir works and takes precedence over BLACK_CACHE_DIR")
        return 0


if __name__ == "__main__":
    sys.exit(main())
