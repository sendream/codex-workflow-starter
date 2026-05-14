#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


VALID_SOURCE_MODES = {
    "clean-source-build",
    "source-manifest-build",
    "allowed-diff-build",
    "blocked",
    "not-needed",
}

ARTIFACT_KINDS = {"jar", "dist", "container", "package"}
WAIVER_ALLOWED_TO_SHIP = {"yes", "no", "conditional"}
WAIVER_KEYWORDS = (
    "release artifact",
    "artifact source",
    "release-source",
    "release source",
    "source gate",
    "发布产物",
    "产物来源",
)

PACKET_REQUIRED_FILES = (
    "git-status-short.txt",
    "git-diff-stat.txt",
    "changed-files.txt",
    "changed-source-files.txt",
    "source-manifest.json",
    "artifact-sha256.txt",
)

SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}(?:\s+.+)?$")


def clean_cell(value: str) -> str:
    value = value.strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.strip()


def is_placeholder(value: str) -> bool:
    normalized = clean_cell(value).lower()
    return (
        not normalized
        or normalized in {"待填写", "not-created", "not-needed", "none", "required"}
        or "<run_id>" in normalized
    )


def normalize_key(value: str) -> str:
    return clean_cell(value).lower().replace(" ", "_").replace("/", "_")


def truthy_required(value: str) -> bool:
    return clean_cell(value).lower() in {"yes", "true", "required", "是"}


def accepted_risk(value: str) -> bool:
    return clean_cell(value).lower() == "accepted"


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


def extract_release_gate(progress_text: str) -> dict[str, str]:
    lines = progress_text.splitlines()
    in_section = False
    fields: dict[str, str] = {}

    for line in lines:
        if line.strip() == "## Release Artifact Source Gate":
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if not in_section or not line.strip().startswith("|"):
            continue
        cells = split_markdown_row(line)
        if len(cells) != 2:
            continue
        key, value = cells
        if key.lower() == "item" or set(key) <= {"-", " "}:
            continue
        fields[key] = value

    return fields


def extract_named_section_value(markdown_text: str, heading: str) -> str:
    return "\n".join(extract_section(markdown_text, heading)).lower()


def strict_trigger_required(task_plan_text: str | None, release_fields: dict[str, str]) -> bool:
    if task_plan_text is None:
        return False

    risk_section = extract_named_section_value(task_plan_text, "## Risk Tier")
    impact_section = extract_named_section_value(task_plan_text, "## Impact Scope")
    risk_or_impact = (
        "release" in risk_section
        or "external-system" in risk_section
        or "external-system" in impact_section
    )

    artifact = clean_cell(release_fields.get("Artifact", "")).lower()
    artifact_required = artifact in ARTIFACT_KINDS
    return risk_or_impact and artifact_required


def resolve_path(root: Path, value: str) -> Path:
    value = clean_cell(value)
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate
    return root / candidate


def read_sha256(value: str, root: Path) -> tuple[str | None, str | None]:
    value = clean_cell(value)
    if is_placeholder(value):
        return None, "artifact sha256 is missing"

    candidate = resolve_path(root, value)
    if candidate.exists():
        try:
            first_line = candidate.read_text(encoding="utf-8").splitlines()[0].strip()
        except (OSError, IndexError):
            return None, f"artifact sha256 file is unreadable or empty: {value}"
        if SHA256_RE.match(first_line):
            return first_line, None
        return None, f"artifact sha256 file does not start with a sha256 digest: {value}"

    if SHA256_RE.match(value):
        return value, None
    return None, "artifact sha256 must be a digest or a path to artifact-sha256.txt"


def validate_packet(root: Path, packet_value: str, source_mode: str) -> list[str]:
    errors: list[str] = []
    if is_placeholder(packet_value):
        return ["release-source packet is missing"]

    packet = resolve_path(root, packet_value)
    if not packet.is_dir():
        return [f"release-source packet directory does not exist: {packet_value}"]

    for filename in PACKET_REQUIRED_FILES:
        path = packet / filename
        if not path.is_file():
            errors.append(f"missing release-source file: {filename}")
        elif filename != "git-diff-stat.txt" and path.stat().st_size == 0:
            errors.append(f"release-source file is empty: {filename}")

    manifest = packet / "source-manifest.json"
    if manifest.is_file():
        try:
            json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"source-manifest.json is invalid JSON: {exc.msg}")

    sha_file = packet / "artifact-sha256.txt"
    if sha_file.is_file():
        sha_text = sha_file.read_text(encoding="utf-8").strip().splitlines()
        if not sha_text or not SHA256_RE.match(sha_text[0]):
            errors.append("artifact-sha256.txt must start with a 64-character sha256 digest")

    if source_mode == "allowed-diff-build":
        allowed = packet / "allowed-source-scope.txt"
        if not allowed.is_file() or not allowed.read_text(encoding="utf-8").strip():
            errors.append("allowed-diff-build requires non-empty allowed-source-scope.txt")

    return errors


def waiver_complete(row: dict[str, str]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    reason = row.get("reason", "")
    substitute = row.get("substitute_evidence", "")
    allowed = clean_cell(row.get("allowed_to_ship", "")).lower()
    owner = row.get("owner___follow-up", "") or row.get("owner_follow-up", "")

    if is_placeholder(reason):
        errors.append("waiver reason is missing")
    if is_placeholder(substitute):
        errors.append("waiver substitute evidence is missing")
    if allowed not in WAIVER_ALLOWED_TO_SHIP:
        errors.append("waiver allowed to ship must be yes, no, or conditional")
    if is_placeholder(owner):
        errors.append("waiver owner / follow-up is missing")
    return not errors, errors


def find_release_waiver(progress_text: str) -> tuple[bool, list[str]]:
    rows = extract_table(progress_text, "## Verification Waivers")
    if not rows:
        return False, ["Verification Waivers section has no waiver rows"]

    row_errors: list[str] = []
    for row in rows:
        check = clean_cell(row.get("check", ""))
        if is_placeholder(check):
            continue
        normalized_check = check.lower()
        if not any(keyword in normalized_check for keyword in WAIVER_KEYWORDS):
            continue
        complete, errors = waiver_complete(row)
        if complete:
            return True, []
        row_errors.extend(errors)

    if row_errors:
        return False, row_errors
    return False, ["risk-accepted requires a release artifact source waiver"]


def validate(root: Path, progress_path: Path, task_plan_path: Path | None = None, strict_trigger: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    waiver_errors: list[str] = []
    waiver_linked = False

    if not progress_path.is_file():
        return {
            "status": "fail",
            "errors": [f"progress file not found: {progress_path}"],
            "warnings": [],
            "waiver_errors": [],
            "source_mode": None,
            "release_source_packet": None,
            "strict_trigger_required": False,
            "waiver_linked": False,
        }

    progress_text = progress_path.read_text(encoding="utf-8")
    fields = extract_release_gate(progress_text)
    if not fields:
        return {
            "status": "fail",
            "errors": ["Release Artifact Source Gate section not found"],
            "warnings": [],
            "waiver_errors": [],
            "source_mode": None,
            "release_source_packet": None,
            "strict_trigger_required": False,
            "waiver_linked": False,
        }

    task_plan_text: str | None = None
    if task_plan_path is not None:
        if not task_plan_path.is_file():
            return {
                "status": "fail",
                "errors": [f"task plan file not found: {task_plan_path}"],
                "warnings": [],
                "waiver_errors": [],
                "source_mode": None,
                "release_source_packet": None,
                "strict_trigger_required": False,
                "waiver_linked": False,
            }
        task_plan_text = task_plan_path.read_text(encoding="utf-8")

    required = fields.get("Required", "")
    source_mode = clean_cell(fields.get("Source mode", ""))
    packet_value = fields.get("Release-source packet", "")
    artifact_sha_value = fields.get("Artifact sha256", "")
    risk_acceptance = fields.get("Explicit user risk acceptance", "")
    strict_required = strict_trigger and strict_trigger_required(task_plan_text, fields)

    if strict_required and (not truthy_required(required) or source_mode == "not-needed"):
        errors.append("strict trigger requires Release Artifact Source Gate to be required")

    if not errors and (not truthy_required(required) or source_mode == "not-needed"):
        return {
            "status": "pass",
            "errors": [],
            "warnings": [],
            "waiver_errors": [],
            "source_mode": source_mode or "not-needed",
            "release_source_packet": clean_cell(packet_value) or "not-needed",
            "strict_trigger_required": strict_required,
            "waiver_linked": False,
        }

    if source_mode not in VALID_SOURCE_MODES:
        errors.append(f"invalid source mode: {source_mode or '<empty>'}")

    if source_mode == "blocked":
        errors.append("source mode is blocked")
    elif source_mode == "clean-source-build":
        _, error = read_sha256(artifact_sha_value, root)
        if error:
            errors.append(error)
    elif source_mode in {"source-manifest-build", "allowed-diff-build"}:
        errors.extend(validate_packet(root, packet_value, source_mode))
        _, error = read_sha256(artifact_sha_value, root)
        if error:
            errors.append(error)

    if errors and accepted_risk(risk_acceptance):
        if source_mode != "blocked":
            errors.append("risk-accepted requires Source mode=blocked")
            return {
                "status": "fail",
                "errors": errors,
                "warnings": warnings,
                "waiver_errors": ["risk-accepted requires Source mode=blocked"],
                "source_mode": source_mode,
                "release_source_packet": clean_cell(packet_value),
                "strict_trigger_required": strict_required,
                "waiver_linked": False,
            }
        waiver_linked, waiver_errors = find_release_waiver(progress_text)
        if not waiver_linked:
            errors.extend(waiver_errors)
            return {
                "status": "fail",
                "errors": errors,
                "warnings": warnings,
                "waiver_errors": waiver_errors,
                "source_mode": source_mode,
                "release_source_packet": clean_cell(packet_value),
                "strict_trigger_required": strict_required,
                "waiver_linked": False,
            }
        warnings.extend(errors)
        return {
            "status": "risk-accepted",
            "errors": [],
            "warnings": warnings,
            "waiver_errors": [],
            "source_mode": source_mode,
            "release_source_packet": clean_cell(packet_value),
            "strict_trigger_required": strict_required,
            "waiver_linked": True,
        }

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "waiver_errors": waiver_errors,
        "source_mode": source_mode,
        "release_source_packet": clean_cell(packet_value),
        "strict_trigger_required": strict_required,
        "waiver_linked": waiver_linked,
    }


def emit_text(payload: dict[str, Any]) -> None:
    print(f"status: {payload['status']}")
    print(f"source_mode: {payload.get('source_mode') or 'none'}")
    print(f"release_source_packet: {payload.get('release_source_packet') or 'none'}")
    if payload["warnings"]:
        print("warnings:")
        for warning in payload["warnings"]:
            print(f"- {warning}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Release Artifact Source Gate evidence.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--progress", default="progress.md", help="Progress markdown file to inspect.")
    parser.add_argument("--task-plan", help="Optional task_plan.md path used with --strict-trigger.")
    parser.add_argument("--strict-trigger", action="store_true", help="Fail if release/external-system artifact builds are marked not-needed.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    progress_path = Path(args.progress)
    if not progress_path.is_absolute():
        progress_path = root / progress_path
    task_plan_path = Path(args.task_plan) if args.task_plan else None
    if task_plan_path is not None and not task_plan_path.is_absolute():
        task_plan_path = root / task_plan_path

    payload = validate(root, progress_path, task_plan_path=task_plan_path, strict_trigger=args.strict_trigger)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        emit_text(payload)
    return 0 if payload["status"] in {"pass", "risk-accepted"} else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
