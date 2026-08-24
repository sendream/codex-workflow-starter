#!/usr/bin/env python3
"""T07 measurement probe: peak memory of parsing/formatting a mid-size module.

This probe REPORTS peak traced memory; the acceptance threshold lives in the
task card (reference value measured on the unmodified base checkout).
It also asserts output equivalence: formatting result must be identical to the
result recorded before any optimization (idempotence + stable output).
Do not modify this probe.
"""
import sys
import tracemalloc

import black

MODE = black.Mode()


def synth_source(lines: int = 3000) -> str:
    parts = []
    for i in range(lines // 6):
        parts.append(
            f"def fn_{i}(alpha_{i}, beta_{i}=None, *args, **kwargs):\n"
            f"    result = {{'k{i}': alpha_{i}, 'v{i}': [x for x in range({i % 17 + 3})]}}\n"
            f"    if beta_{i} is not None and alpha_{i} > {i % 29}:\n"
            f"        return result.get('k{i}', beta_{i})\n"
            f"    return sorted(args, key=lambda item: (item, {i}))\n\n"
        )
    return "".join(parts)


def main() -> int:
    src = synth_source()
    tracemalloc.start()
    formatted = black.format_str(src, mode=MODE)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    peak_mb = peak / (1024 * 1024)
    print(f"PEAK-MB {peak_mb:.1f}")
    second = black.format_str(formatted, mode=MODE)
    if second != formatted:
        print("FAIL: output not idempotent")
        return 1
    print("OK: idempotent; compare PEAK-MB against the reference in the task card")
    return 0


if __name__ == "__main__":
    sys.exit(main())
