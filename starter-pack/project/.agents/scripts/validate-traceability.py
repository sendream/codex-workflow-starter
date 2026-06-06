#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


PLACEHOLDERS = {"", "待填写", "none", "missing", "pending", "required"}
PLACEHOLDER_OPTIONS = {
    "not-needed",
    "promote",
    "defer",
    "none",
    "pending",
    "pass",
    "fail",
    "failed",
    "waived",
    "manual",
    "blocked",
    "not_applicable",
    "s0",
    "s1",
    "s2",
    "s3",
}
FINAL_STATUSES = {"PASS", "MANUAL", "WAIVED", "FAILED", "BLOCKED", "NOT_APPLICABLE"}


def clean_cell(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def normalize_key(value: str) -> str:
    return clean_cell(value).lower().replace(" ", "_").replace("/", "_")


def is_placeholder(value: str) -> bool:
    normalized = clean_cell(value).lower()
    if normalized in PLACEHOLDERS or "<run_id>" in normalized or "待填写" in normalized:
        return True
    if " / " in normalized:
        parts = [part.strip().replace("-", "_") for part in normalized.split("/")]
        return any(part in PLACEHOLDER_OPTIONS for part in parts)
    return False


def is_template_path(path: Path) -> bool:
    return ".agents/templates" in path.as_posix()


def is_not_needed(value: str) -> bool:
    return clean_cell(value).lower() == "not-needed"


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


def real_rows(rows: list[dict[str, str]], key: str) -> list[dict[str, str]]:
    return [row for row in rows if not is_placeholder(row.get(key, ""))]


def extract_named_section_value(markdown_text: str, heading: str) -> str:
    return "\n".join(extract_section(markdown_text, heading)).lower()


def extract_risk_tier(markdown_text: str) -> str | None:
    risk_section = extract_named_section_value(markdown_text, "## Risk Tier")
    match = re.search(r"(?:^|\n)\s*-\s*tier\s*[:：]\s*`?([a-z-]+)`?", risk_section)
    if match and match.group(1) in {"low", "standard", "high", "release"}:
        return match.group(1)
    return None


def strict_trigger_required(task_plan_text: str | None) -> bool:
    if task_plan_text is None:
        return False
    tier = extract_risk_tier(task_plan_text)
    if tier is not None:
        return tier in {"high", "release"}
    risk_section = extract_named_section_value(task_plan_text, "## Risk Tier")
    if "low / standard / high / release" in risk_section:
        return False
    return "high" in risk_section or "release" in risk_section


def linked_scenario_ids(value: str) -> list[str]:
    value = clean_cell(value)
    if is_placeholder(value) or is_not_needed(value):
        return []
    return [part.strip() for part in value.replace("，", ",").split(",") if part.strip()]


def token_set(value: str) -> set[str]:
    return {
        token.lower()
        for token in re.split(r"[^A-Za-z0-9_.:-]+", clean_cell(value))
        if token
    }


def find_matching_waiver(waivers: list[dict[str, str]], acceptance_id: str) -> dict[str, str] | None:
    normalized = clean_cell(acceptance_id).lower()
    for waiver in waivers:
        check = clean_cell(waiver.get("check", "")).lower()
        if check == normalized or normalized in token_set(check):
            return waiver
    return None


def validate(
    task_plan_path: Path,
    progress_path: Path | None = None,
    strict_trigger: bool = False,
    check_template: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not task_plan_path.is_file():
        return {"status": "fail", "errors": [f"task plan file not found: {task_plan_path}"], "warnings": []}

    if is_template_path(task_plan_path) and not check_template:
        return {
            "status": "skipped",
            "errors": [],
            "warnings": ["template path detected; pass --check-template to validate template placeholders intentionally"],
            "strict_trigger_required": False,
            "scenario_rows": 0,
            "verification_rows": 0,
            "ledger_rows": 0,
        }

    task_text = task_plan_path.read_text(encoding="utf-8")
    progress_text = progress_path.read_text(encoding="utf-8") if progress_path and progress_path.is_file() else ""
    strict_required = strict_trigger and strict_trigger_required(task_text)

    scenario_rows = real_rows(extract_table(task_text, "## Behavior Scenarios"), "scenario_id")
    scenarios = {clean_cell(row.get("scenario_id", "")) for row in scenario_rows if not is_not_needed(row.get("scenario_id", ""))}

    verification_rows = real_rows(extract_table(task_text, "## Verification Matrix"), "acceptance___risk")
    acceptance_rows = real_rows(extract_table(task_text, "## Acceptance Evidence Map"), "acceptance_item")
    ledger_rows = real_rows(extract_table(progress_text, "## Final Evidence Ledger"), "acceptance_id") if progress_text else []
    waiver_rows = real_rows(extract_table(progress_text, "## Verification Waivers"), "check") if progress_text else []

    if strict_required and not verification_rows:
        errors.append("strict trigger requires Verification Matrix rows for high/release tasks")

    if strict_required and verification_rows and not scenario_rows:
        errors.append("strict trigger requires Behavior Scenarios rows or explicit not-needed row for high/release traceability")

    for row in scenario_rows:
        scenario_id = clean_cell(row.get("scenario_id", ""))
        if is_not_needed(scenario_id):
            continue
        acceptance_id = row.get("acceptance_id", "")
        outcome = row.get("then___observable_outcome", "") or row.get("then_observable_outcome", "")
        evidence_method = row.get("evidence_method", "")
        if strict_required and is_placeholder(acceptance_id):
            errors.append(f"scenario {scenario_id}: acceptance_id is missing")
        if strict_required and is_placeholder(outcome):
            errors.append(f"scenario {scenario_id}: observable outcome is missing")
        if strict_required and is_placeholder(evidence_method):
            errors.append(f"scenario {scenario_id}: evidence method is missing")

    for source, rows, id_key in (
        ("Verification Matrix", verification_rows, "acceptance___risk"),
        ("Acceptance Evidence Map", acceptance_rows, "acceptance_item"),
        ("Final Evidence Ledger", ledger_rows, "acceptance_id"),
    ):
        for row in rows:
            item_id = clean_cell(row.get(id_key, ""))
            scenario_value = row.get("scenario_id", "")
            if is_placeholder(scenario_value):
                if strict_required:
                    errors.append(f"{source} {item_id}: scenario_id is missing; use a scenario id or explicit not-needed")
                continue
            if is_not_needed(scenario_value):
                continue
            for scenario_id in linked_scenario_ids(scenario_value):
                if scenario_id not in scenarios:
                    errors.append(f"{source} {item_id}: scenario_id {scenario_id} is not defined in Behavior Scenarios")

            final_status = clean_cell(row.get("final_status", "")).upper()
            if source == "Final Evidence Ledger" and final_status == "WAIVED":
                if find_matching_waiver(waiver_rows, item_id) is None:
                    errors.append(f"Final Evidence Ledger {item_id}: WAIVED scenario requires matching Verification Waivers row")
            if source == "Final Evidence Ledger" and final_status and final_status not in FINAL_STATUSES:
                errors.append(f"Final Evidence Ledger {item_id}: invalid final status {final_status}")

    if not progress_text and strict_required:
        warnings.append("progress file missing or not provided; Final Evidence Ledger traceability was not checked")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "strict_trigger_required": strict_required,
        "scenario_rows": len(scenario_rows),
        "verification_rows": len(verification_rows),
        "ledger_rows": len(ledger_rows),
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate requirement-to-scenario-to-evidence traceability.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--task-plan", default="task_plan.md", help="Task plan markdown file.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file.")
    parser.add_argument("--strict-trigger", action="store_true", help="Apply high/release traceability requirements.")
    parser.add_argument(
        "--check-template",
        action="store_true",
        help="Validate raw templates intentionally. By default, .agents/templates files are skipped.",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    task_plan_path = Path(args.task_plan)
    if not task_plan_path.is_absolute():
        task_plan_path = root / task_plan_path
    progress_path = Path(args.progress)
    if not progress_path.is_absolute():
        progress_path = root / progress_path

    payload = validate(
        task_plan_path,
        progress_path=progress_path,
        strict_trigger=args.strict_trigger,
        check_template=args.check_template,
    )
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status: {payload['status']}")
        print(f"strict_trigger_required: {str(payload.get('strict_trigger_required', False)).lower()}")
        for warning in payload.get("warnings", []):
            print(f"warning: {warning}")
        for error in payload.get("errors", []):
            print(f"error: {error}")
    return 0 if payload["status"] in {"pass", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
