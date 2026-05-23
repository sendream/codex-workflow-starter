#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ALLOWED_EXIT_REASONS = {
    "completed",
    "blocked",
    "failed",
    "user-stopped",
    "retry-limit",
    "tool-loop",
    "not-needed",
}


def clean_cell(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def normalize_key(value: str) -> str:
    return clean_cell(value).lower().replace(" ", "_").replace("/", "_")


def is_placeholder(value: str, *, allow_none: bool = False) -> bool:
    normalized = clean_cell(value).lower()
    if allow_none and normalized in {"none", "not-needed"}:
        return False
    return (
        not normalized
        or normalized in {"待填写", "missing", "pending", "required"}
        or "待填写" in normalized
        or "<run_id>" in normalized
    )


def split_markdown_row(line: str) -> list[str]:
    return [clean_cell(cell) for cell in line.strip().strip("|").split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(set(cell) <= {"-", ":", " "} for cell in cells)


def extract_section(markdown_text: str, heading: str) -> list[str]:
    lines = markdown_text.splitlines()
    in_section = False
    section: list[str] = []
    for line in lines:
        if line.strip() == heading:
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section:
            section.append(line)
    return section


def extract_table(markdown_text: str, heading: str) -> list[dict[str, str]]:
    section = extract_section(markdown_text, heading)
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in section:
        if not line.strip().startswith("|"):
            continue
        cells = split_markdown_row(line)
        if not cells:
            continue
        if header is None:
            header = [normalize_key(cell) for cell in cells]
            continue
        if is_separator_row(cells):
            continue
        if len(cells) != len(header):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def extract_section_text(markdown_text: str, heading: str) -> str:
    return "\n".join(extract_section(markdown_text, heading))


def task_is_high_or_release(task_plan_text: str | None) -> bool:
    if not task_plan_text:
        return False
    risk = extract_section_text(task_plan_text, "## Risk Tier").lower()
    match = re.search(r"(?:^|\n)\s*-\s*tier\s*[:：]\s*`?([a-z-]+)`?", risk)
    if match and match.group(1) in {"low", "standard", "high", "release"}:
        return match.group(1) in {"high", "release"}
    if "low / standard / high / release" in risk:
        return False
    return "high" in risk or "release" in risk


def max_failure_strikes(progress_text: str) -> int:
    strikes = 0
    for row in extract_table(progress_text, "## Failure Loop Guard"):
        raw = clean_cell(row.get("strikes", "0"))
        match = re.search(r"\d+", raw)
        if match:
            strikes = max(strikes, int(match.group(0)))
    return strikes


def parse_health_table(progress_text: str) -> dict[str, str]:
    rows = extract_table(progress_text, "## Execution Loop Health")
    data: dict[str, str] = {}
    for row in rows:
        item = normalize_key(row.get("item", ""))
        value = row.get("value", "")
        if item:
            data[item] = value
    return data


def parse_int(value: str) -> int | None:
    match = re.search(r"\d+", clean_cell(value))
    return int(match.group(0)) if match else None


def risk_words_present(task_text: str | None, progress_text: str) -> bool:
    haystack = f"{task_text or ''}\n{progress_text}".lower()
    return any(
        token in haystack
        for token in (
            "deploy",
            "deployment",
            "external-system",
            "database",
            "db",
            "auth",
            "permission",
            "release",
            "ssh",
            "docker",
            "maven",
            "browser",
        )
    )


def validate(
    progress_path: Path,
    task_plan_path: Path | None = None,
    strict_trigger: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not progress_path.is_file():
        return {"status": "fail", "errors": [f"progress file not found: {progress_path}"], "warnings": []}

    progress_text = progress_path.read_text(encoding="utf-8")
    task_plan_text: str | None = None
    if task_plan_path is not None:
        if not task_plan_path.is_file():
            return {"status": "fail", "errors": [f"task plan file not found: {task_plan_path}"], "warnings": []}
        task_plan_text = task_plan_path.read_text(encoding="utf-8")

    strikes = max_failure_strikes(progress_text)
    strict_required = strict_trigger and (
        task_is_high_or_release(task_plan_text)
        or strikes >= 2
        or risk_words_present(task_plan_text, progress_text)
    )
    health = parse_health_table(progress_text)

    if not health:
        if strict_required:
            errors.append("strict trigger requires Execution Loop Health rows")
        return {
            "status": "pass" if not errors else "fail",
            "errors": errors,
            "warnings": warnings,
            "strict_trigger_required": strict_required,
            "failure_loop_strikes": strikes,
            "retry_count": None,
        }

    for key in (
        "exit_reason",
        "failed_command_or_tool",
        "failure_signature",
        "retry_count",
        "changed_strategy",
        "blocker",
    ):
        if key not in health:
            errors.append(f"Execution Loop Health missing {key}")

    exit_reason = clean_cell(health.get("exit_reason", "")).lower()
    if exit_reason and exit_reason not in ALLOWED_EXIT_REASONS:
        errors.append(f"exit_reason must be one of {', '.join(sorted(ALLOWED_EXIT_REASONS))}")
    if strict_required and is_placeholder(exit_reason):
        errors.append("strict trigger requires exit_reason")

    retry_count = parse_int(health.get("retry_count", ""))
    if retry_count is None:
        errors.append("retry_count must be an integer")
        retry_count = 0

    changed_strategy = clean_cell(health.get("changed_strategy", "")).lower()
    blocker = health.get("blocker", "")
    failure_signature = health.get("failure_signature", "")
    failed_tool = health.get("failed_command_or_tool", "")

    if retry_count >= 2:
        if is_placeholder(failed_tool):
            errors.append("retry_count >= 2 requires failed_command_or_tool")
        if is_placeholder(failure_signature):
            errors.append("retry_count >= 2 requires failure_signature")
        if changed_strategy != "yes" and is_placeholder(blocker):
            errors.append("retry_count >= 2 requires changed_strategy=yes or a concrete blocker")

    if exit_reason in {"failed", "blocked", "retry-limit", "tool-loop"} and is_placeholder(failure_signature):
        errors.append(f"exit_reason={exit_reason} requires failure_signature")

    if changed_strategy not in {"yes", "no", "not-needed"}:
        errors.append("changed_strategy must be yes, no, or not-needed")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "strict_trigger_required": strict_required,
        "failure_loop_strikes": strikes,
        "retry_count": retry_count,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Execution Loop Health for repeated-failure or high-risk tasks.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file.")
    parser.add_argument("--task-plan", default="task_plan.md", help="Task plan markdown file.")
    parser.add_argument("--strict-trigger", action="store_true", help="Require loop health when high-risk or repeated failures are detected.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    progress_path = Path(args.progress)
    if not progress_path.is_absolute():
        progress_path = root / progress_path
    task_plan_path = Path(args.task_plan)
    if not task_plan_path.is_absolute():
        task_plan_path = root / task_plan_path
    if not task_plan_path.exists():
        task_plan_path = None

    payload = validate(progress_path, task_plan_path, strict_trigger=args.strict_trigger)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status: {payload['status']}")
        print(f"strict_trigger_required: {str(payload.get('strict_trigger_required', False)).lower()}")
        print(f"failure_loop_strikes: {payload.get('failure_loop_strikes', 0)}")
        for warning in payload["warnings"]:
            print(f"warning: {warning}")
        for error in payload["errors"]:
            print(f"error: {error}")
    return 0 if payload["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
