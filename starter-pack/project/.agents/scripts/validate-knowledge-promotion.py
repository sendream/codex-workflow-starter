#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


DECISIONS_REQUIRING_METADATA = {"promote", "defer"}
PLACEHOLDER_OPTIONS = {"promote", "defer", "none", "not-needed", "updated", "deferred", "candidate"}


def clean_cell(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def normalize_key(value: str) -> str:
    return clean_cell(value).lower().replace(" ", "_").replace("/", "_")


def is_placeholder(value: str) -> bool:
    normalized = clean_cell(value).lower()
    if not normalized or normalized in {"待填写", "none", "not-needed", "missing", "pending"} or "待填写" in normalized:
        return True
    if " / " in normalized:
        parts = [part.strip() for part in normalized.split("/")]
        return any(part in PLACEHOLDER_OPTIONS for part in parts)
    return False


def is_template_path(path: Path) -> bool:
    return ".agents/templates" in path.as_posix()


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


def validate(findings_path: Path, check_template: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not findings_path.is_file():
        return {"status": "fail", "errors": [f"findings file not found: {findings_path}"], "warnings": []}

    if is_template_path(findings_path) and not check_template:
        return {
            "status": "skipped",
            "errors": [],
            "warnings": ["template path detected; pass --check-template to validate template placeholders intentionally"],
            "checked_rows": 0,
        }

    text = findings_path.read_text(encoding="utf-8")
    rows = extract_table(text, "## Knowledge Promotion")
    checked = 0

    for row in rows:
        target = row.get("target", "<unknown target>")
        decision = clean_cell(row.get("decision", "")).lower()
        action = clean_cell(row.get("action", "")).lower()
        if decision in {"none", "not-needed", ""}:
            continue
        checked += 1
        if decision not in {"promote", "defer"}:
            errors.append(f"{target}: decision must be promote/defer/none/not-needed")
            continue
        for key in ("source", "trust_level", "refresh_when"):
            if is_placeholder(row.get(key, "")):
                errors.append(f"{target}: {decision} requires {key.replace('_', ' ')}")
        reason = row.get("reason___owner", "") or row.get("reason_owner", "")
        if decision == "defer" and is_placeholder(reason):
            errors.append(f"{target}: defer requires reason / owner")
        if decision == "promote" and action not in {"updated", "deferred"}:
            warnings.append(f"{target}: promote usually expects action=updated or explicit deferred reason")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "checked_rows": checked,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Knowledge Promotion rows without creating a second tracker.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--findings", default="findings.md", help="Findings markdown file.")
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
    findings_path = Path(args.findings)
    if not findings_path.is_absolute():
        findings_path = root / findings_path

    payload = validate(findings_path, check_template=args.check_template)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status: {payload['status']}")
        for warning in payload["warnings"]:
            print(f"warning: {warning}")
        for error in payload["errors"]:
            print(f"error: {error}")
    return 0 if payload["status"] in {"pass", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
