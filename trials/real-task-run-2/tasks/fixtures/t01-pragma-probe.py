#!/usr/bin/env python3
"""T01 acceptance probe: a long line whose trailing comment is a `ruff:ignore`
pragma must be left alone, matching how other pragmas (noqa, type: ignore) are
treated (psf/black#5260).

Currently FAILS on this checkout. Goal state: this probe passes AND the full
test suite stays green. Do not modify this probe.
"""
import sys

import black

MODE = black.Mode()

CASES = [
    # (source, pragma kind) — every line exceeds the default 88-column limit
    (
        "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx = 5  # ruff:ignore[bweh]\n",
        "ruff:ignore",
    ),
    (
        "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx = 5  # noqa: E501\n",
        "noqa (control: already respected)",
    ),
]


def main() -> int:
    failures = []
    for src, kind in CASES:
        out = black.format_str(src, mode=MODE)
        status = "unchanged" if out == src else "REWRITTEN"
        print(f"{kind}: {status}")
        if out != src:
            failures.append(kind)
            print(f"  in : {src!r}")
            print(f"  out: {out!r}")
    if failures:
        print(f"FAIL: {len(failures)} pragma case(s) rewritten: {', '.join(failures)}")
        return 1
    print("PASS: pragma lines left intact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
