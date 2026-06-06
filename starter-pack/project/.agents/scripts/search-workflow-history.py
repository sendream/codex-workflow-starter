#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ALLOWED_PATTERNS = (
    ".agents/tasks/*/summary.md",
    ".agent-state/runs/*/manifest.json",
    ".agent-state/runs/*/summary.md",
)


def archive_summary_diagnostics(root: Path) -> list[dict[str, str]]:
    diagnostics: list[dict[str, str]] = []
    tasks_root = root / ".agents" / "tasks"
    if not tasks_root.is_dir():
        return diagnostics
    for child in sorted(tasks_root.iterdir()):
        if not child.is_dir():
            continue
        if child.name.startswith("."):
            continue
        summary = child / "summary.md"
        if not summary.is_file():
            diagnostics.append(
                {
                    "path": str(child.relative_to(root)),
                    "issue": "missing summary.md; archive is cold data and will not be searched by default",
                }
            )
    return diagnostics


def candidate_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in ALLOWED_PATTERNS:
        files.extend(path for path in root.glob(pattern) if path.is_file())
    return sorted(set(files))


def search(root: Path, query: str, limit: int) -> dict[str, Any]:
    needle = query.lower()
    matches: list[dict[str, Any]] = []
    for path in candidate_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        idx = text.lower().find(needle)
        if idx == -1:
            continue
        start = max(0, idx - 160)
        end = min(len(text), idx + len(query) + 240)
        snippet = text[start:end].replace("\n", " ").strip()
        matches.append(
            {
                "path": str(path.relative_to(root)),
                "snippet": snippet,
            }
        )
        if len(matches) >= limit:
            break
    return {
        "status": "pass",
        "query": query,
        "searched_patterns": ALLOWED_PATTERNS,
        "matches": matches,
        "diagnostics": archive_summary_diagnostics(root),
        "note": "read-only summary/manifest search; raw logs and large artifacts are intentionally skipped",
    }


def emit_text(payload: dict[str, Any]) -> None:
    print(f"status: {payload['status']}")
    print(f"query: {payload['query']}")
    print(f"matches: {len(payload['matches'])}")
    for match in payload["matches"]:
        print(f"- {match['path']}: {match['snippet']}")
    if payload.get("diagnostics"):
        print(f"diagnostics: {len(payload['diagnostics'])}")
        for item in payload["diagnostics"][:10]:
            print(f"- {item['path']}: {item['issue']}")
    print(payload["note"])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Search workflow history summaries and manifests without reading raw logs.")
    parser.add_argument("query", help="Case-insensitive query string.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--limit", type=int, default=20, help="Maximum matches to return.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = search(Path(args.root).resolve(), args.query, max(1, args.limit))
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        emit_text(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
