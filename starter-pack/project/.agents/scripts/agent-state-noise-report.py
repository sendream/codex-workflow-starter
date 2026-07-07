#!/usr/bin/env python3
"""Summarize .agent-state size/noise without cleaning or reading raw logs."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
DEFAULT_MAX_DIRS = 10000
DEFAULT_MAX_SECONDS = 10.0
DEFAULT_TOP = 20
DEFAULT_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "dist",
    "build",
    "target",
}


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def new_budget(max_dirs: int, max_seconds: float) -> dict[str, Any]:
    return {
        "max_dirs": max_dirs,
        "max_seconds": max_seconds,
        "dirs_seen": 0,
        "truncated": False,
        "truncated_reason": "",
        "started_at_monotonic": time.monotonic(),
    }


def tick_budget(budget: dict[str, Any]) -> bool:
    budget["dirs_seen"] += 1
    if budget["max_dirs"] >= 0 and budget["dirs_seen"] > budget["max_dirs"]:
        budget["truncated"] = True
        budget["truncated_reason"] = "max_dirs"
        return False
    if budget["max_seconds"] >= 0 and time.monotonic() - budget["started_at_monotonic"] >= budget["max_seconds"]:
        budget["truncated"] = True
        budget["truncated_reason"] = "max_seconds"
        return False
    return True


def path_size(path: Path, budget: dict[str, Any], skip_dirs: set[str]) -> tuple[int, int, bool]:
    if not path.exists():
        return 0, 0, False
    if path.is_file() and not path.is_symlink():
        try:
            return path.stat().st_size, 0, False
        except OSError:
            return 0, 0, False
    total = 0
    files = 0
    truncated = False
    stack = [path]
    while stack:
        current = stack.pop()
        if not tick_budget(budget):
            truncated = True
            break
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if entry.name not in skip_dirs:
                                stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                            files += 1
                    except OSError:
                        continue
        except OSError:
            continue
    return total, files, truncated


def child_dir_summaries(root: Path, base: Path, budget: dict[str, Any], skip_dirs: set[str], top: int) -> list[dict[str, Any]]:
    if not base.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    try:
        entries = list(os.scandir(base))
    except OSError:
        return []
    for entry in entries:
        if entry.name in skip_dirs or entry.is_symlink():
            continue
        path = Path(entry.path)
        if not path.is_dir():
            continue
        size, files, truncated = path_size(path, budget, skip_dirs)
        rows.append({"path": rel(root, path), "bytes": size, "files": files, "truncated": truncated})
    rows.sort(key=lambda item: int(item["bytes"]), reverse=True)
    return rows[:top]


def run_hygiene(root: Path, top: int) -> dict[str, Any]:
    run_root = root / ".agent-state" / "runs"
    if not run_root.is_dir():
        return {
            "present": False,
            "run_count": 0,
            "missing_manifest_count": 0,
            "missing_manifest_samples": [],
        }
    run_dirs = []
    try:
        with os.scandir(run_root) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    run_dirs.append(Path(entry.path))
    except OSError:
        run_dirs = []
    missing = sorted(path.name for path in run_dirs if not (path / "manifest.json").is_file())
    return {
        "present": True,
        "run_count": len(run_dirs),
        "missing_manifest_count": len(missing),
        "missing_manifest_samples": missing[:top],
    }


def recommendation_set(agent_state: dict[str, Any], runs: dict[str, Any], total_bytes: int) -> list[dict[str, str]]:
    recommendations: list[dict[str, str]] = []
    if not agent_state.get("present"):
        return [{"kind": "not-needed", "reason": ".agent-state is absent", "allowed_action": "record-only"}]
    if runs.get("missing_manifest_count", 0):
        recommendations.append(
            {
                "kind": "legacy-debt",
                "reason": f"{runs['missing_manifest_count']} run directories are missing top-level manifest.json",
                "allowed_action": "report-only; use explicit migration/cleanup task before changing files",
            }
        )
    if total_bytes >= 1024 * 1024 * 1024:
        recommendations.append(
            {
                "kind": "cleanup-candidate",
                "reason": ".agent-state is at least 1 GiB",
                "allowed_action": "needs-human-before-delete",
            }
        )
    if not recommendations:
        recommendations.append({"kind": "keep-durable-evidence", "reason": "no size or manifest warning threshold crossed", "allowed_action": "record-only"})
    return recommendations


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    agent_state = root / ".agent-state"
    skip_dirs = set(DEFAULT_SKIP_DIRS) | set(args.ignore_dir or [])
    budget = new_budget(args.max_dirs, args.max_seconds)
    total_bytes, total_files, total_truncated = path_size(agent_state, budget, skip_dirs)
    runs = run_hygiene(root, args.top)
    top_agent_state_dirs = child_dir_summaries(root, agent_state, budget, skip_dirs, args.top)
    top_run_dirs = child_dir_summaries(root, agent_state / "runs", budget, skip_dirs, args.top)
    public_budget = {
        "max_dirs": args.max_dirs,
        "max_seconds": args.max_seconds,
        "dirs_seen": budget["dirs_seen"],
        "truncated": bool(budget["truncated"] or total_truncated),
        "truncated_reason": budget["truncated_reason"],
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "agent-state-noise-report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_only": True,
        "runner": False,
        "state_source": False,
        "writes_default": False,
        "cleanup_executed": False,
        "raw_logs_read": False,
        "business_files_scanned": False,
        "agent_state": {
            "present": agent_state.is_dir(),
            "path": rel(root, agent_state),
            "total_bytes": total_bytes,
            "total_files": total_files,
        },
        "runs": runs,
        "top_agent_state_dirs": top_agent_state_dirs,
        "top_run_dirs": top_run_dirs,
        "scan_budget": public_budget,
        "recommendations": recommendation_set({"present": agent_state.is_dir()}, runs, total_bytes),
        "limitations": [
            "This report reads directory metadata and file sizes only; it does not read raw logs or business source files.",
            "Recommendations are diagnostics, not authorization to delete, compress, migrate, or rewrite evidence.",
            "Durable release/high-risk evidence must be preserved unless a separate user-approved cleanup task says otherwise.",
        ],
    }


def emit_text(report: dict[str, Any]) -> str:
    agent_state = report["agent_state"]
    runs = report["runs"]
    lines = [
        "Agent-State Noise Report",
        f"- report_only: {report['report_only']}",
        f"- cleanup_executed: {report['cleanup_executed']}",
        f"- present: {agent_state['present']}",
        f"- total_bytes: {agent_state['total_bytes']}",
        f"- run_count: {runs['run_count']}",
        f"- missing_manifest_count: {runs['missing_manifest_count']}",
        f"- truncated: {report['scan_budget']['truncated']}",
    ]
    for item in report.get("recommendations", []):
        lines.append(f"- recommendation: {item['kind']} ({item['allowed_action']})")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP, help="Maximum top directory and sample entries to report.")
    parser.add_argument("--max-dirs", type=int, default=DEFAULT_MAX_DIRS, help="Maximum directories to scan before truncating.")
    parser.add_argument("--max-seconds", type=float, default=DEFAULT_MAX_SECONDS, help="Maximum seconds to scan before truncating.")
    parser.add_argument("--ignore-dir", action="append", default=[], help="Additional directory name to skip during metadata scans.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = build_report(args)
    if args.format == "json":
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    else:
        print(emit_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
