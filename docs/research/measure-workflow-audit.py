#!/usr/bin/env python3
"""Reproduce local CLI overhead and installed-footprint comparisons (no models)."""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def run(*command: object) -> str:
    result = subprocess.run([str(part) for part in command], text=True, capture_output=True,
                            encoding="utf-8", check=True, timeout=180)
    return result.stdout


def selector(root: Path, prompt: str, task: str, risk: str, scope: str) -> tuple[float, dict]:
    started = time.perf_counter()
    result = run(sys.executable, root / "starter-pack/project/.agents/scripts/context-select.py",
                 "--root", root / "starter-pack/project", "--task-class", task,
                 "--risk-tier", risk, "--impact-scope", scope, "--prompt", prompt)
    return (time.perf_counter() - started) * 1000, json.loads(result)


def profile(root: Path, arguments: list[str]) -> dict:
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp) / "project"
        started = time.perf_counter()
        run("bash", root / "starter-pack/scripts/apply-starter-pack.sh", "--project-dir", target, *arguments)
        elapsed = time.perf_counter() - started
        # Backup manifests are per-run history, not the shipped workflow payload.
        shipped = [path for path in target.rglob("*")
                   if path.is_file() and ".agent-state" not in path.relative_to(target).parts]
        hooks_file = target / ".codex/hooks.json"
        hooks = json.loads(hooks_file.read_text(encoding="utf-8"))["hooks"] if hooks_file.exists() else {}
        return {"file_count": len(shipped), "bytes": sum(p.stat().st_size for p in shipped),
                "hook_events": sorted(hooks),
                "hook_handlers": sum(len(group.get("hooks", [])) for groups in hooks.values() for group in groups),
                "single_install_seconds": round(elapsed, 3)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=11)
    args = parser.parse_args()
    if args.repeats < 3:
        parser.error("--repeats must be at least 3")
    cases = (("readme-review", "审查一下这个 README", "review", "low", "visible"),
             ("explicit-reviewer", "Use a role reviewer to challenge the design", "review", "low", "visible"),
             ("fast-doc-edit", "修复 README 中一个错别字", "fast", "low", "visible"))
    result = {"environment": {"os": platform.system(), "python": platform.python_version()},
              "method": {"repetitions_per_case": args.repeats, "warmups_per_case": 1,
                         "timing": "CLI process wall time; paired order alternates; not agent task latency",
                         "tokens": "selector heuristic estimate; not provider usage",
                         "model_calls": 0, "profile_install_samples": 1}, "selectors": {}, "profiles": {}}
    for name, prompt, task, risk, scope in cases:
        roots = {"before": args.before.resolve(), "after": args.after.resolve()}
        timings: dict[str, list[float]] = {label: [] for label in roots}
        reports = {}
        for root in roots.values():
            selector(root, prompt, task, risk, scope)
        for sample in range(args.repeats):
            for label in (("before", "after") if sample % 2 == 0 else ("after", "before")):
                elapsed, reports[label] = selector(roots[label], prompt, task, risk, scope)
                timings[label].append(elapsed)
        result["selectors"][name] = {
            label: {"median_ms": round(statistics.median(timings[label]), 3),
                    "samples_ms": [round(value, 3) for value in timings[label]],
                    "gate_ids": [item["id"] for item in report["selected_gate_cards"]],
                    "confirmation_count": len(report["needs_confirmation"]),
                    "initial_token_estimate": report["budget"]["initial_load_estimate"],
                    "forecast_token_estimate": report["budget"]["forecast_total_estimate"]}
            for label, report in reports.items()}
    for name, arguments in (("base", []), ("assist", ["--profile", "full", "--merge-hooks", "--hook-preset", "assist"]),
                            ("full", ["--profile", "full", "--merge-hooks"]),
                            ("source-assurance", ["--include-assurance"])):
        result["profiles"][name] = profile(args.after.resolve(), arguments)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
