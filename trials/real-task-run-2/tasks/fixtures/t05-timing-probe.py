#!/usr/bin/env python3
"""T05 acceptance probe: subscript-chain formatting must scale near-linearly.

Currently FAILS on this checkout (quadratic behaviour, psf/black#5270).
Goal state: this probe passes AND the full test suite stays green.
Do not modify this probe.
"""
import sys
import time

import black

MODE = black.Mode()


def chain_source(n: int) -> str:
    subs = "".join(f"[{i}]" for i in range(n))
    return f"x{subs} = 1\n"


def measure(n: int) -> float:
    src = chain_source(n)
    black.format_str(src, mode=MODE)  # warmup / cache priming
    best = float("inf")
    for _ in range(3):
        start = time.perf_counter()
        black.format_str(src, mode=MODE)
        best = min(best, time.perf_counter() - start)
    return best


def main() -> int:
    t80 = measure(80)
    t160 = measure(160)
    ratio = t160 / t80 if t80 > 0 else float("inf")
    print(f"t(80)={t80:.3f}s t(160)={t160:.3f}s ratio={ratio:.1f} (linear≈2, quadratic≈4)")
    failures = []
    if t160 > 1.0:
        failures.append(f"t(160)={t160:.3f}s exceeds 1.0s budget")
    if ratio > 3.0:
        failures.append(f"doubling ratio {ratio:.1f} exceeds 3.0 (superlinear)")
    idempotent = black.format_str(chain_source(160), mode=MODE)
    if black.format_str(idempotent, mode=MODE) != idempotent:
        failures.append("output not idempotent")
    for f in failures:
        print(f"FAIL: {f}")
    if not failures:
        print("PASS: near-linear scaling within budget")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
