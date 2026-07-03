#!/usr/bin/env python3
"""Validate held-out eval manifest metadata without running evals or reading samples."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
FORBIDDEN_TRUE_FLAGS = ("default_gate", "runner", "live_llm", "state_source", "writes_default")
FORBIDDEN_FIELDS = {
    "answers",
    "expected_answers",
    "expected_outputs",
    "gold_outputs",
    "labels",
    "samples",
    "sample_paths",
    "raw_samples",
    "public_benchmark_ids",
    "external_advisory_benchmarks",
    "benchmark_results",
    "commands",
    "run_command",
    "install_command",
}
REQUIRED_FIELDS = {
    "schema_version",
    "type",
    "manifest_id",
    "report_only",
    "source_kind",
    "explicit_run_only",
    "stores_answers",
    "answer_storage",
    "sample_set_ref",
    "sample_count",
    "redaction_status",
    "allowed_uses",
    "forbidden_uses",
}
ALLOWED_SOURCE_KINDS = {"private-held-out", "org-private-held-out", "project-private-held-out"}
ALLOWED_REDACTION = {"metadata-only", "redacted", "blocked"}


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_under_root(root: Path, path: Path, label: str) -> Path:
    resolved_root = root.resolve()
    resolved_path = path.resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError:
        raise ValueError(f"{label} must stay inside project root: {path}")
    return resolved_path


def load_manifest(root: Path, manifest_arg: str | None, sources_read: list[str]) -> dict[str, Any]:
    manifest_path = Path(manifest_arg) if manifest_arg else root / ".agents/evals/held-out/held-out-manifest.example.json"
    if not manifest_path.is_absolute():
        manifest_path = root / manifest_path
    manifest_path = ensure_under_root(root, manifest_path, "held-out manifest")
    sources_read.append(rel(root, manifest_path))
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"held-out manifest must be valid JSON: {exc}")
    if not isinstance(payload, dict):
        raise ValueError("held-out manifest must be a JSON object")
    return payload


def contains_forbidden_text(value: Any) -> bool:
    text = json.dumps(value, ensure_ascii=False).lower()
    forbidden_phrases = (
        "public benchmark",
        "advisory benchmark",
        "swe-bench",
        "terminal-bench",
        "skillsbench",
        "bfcl",
        "held-out answers",
        "gold answer",
    )
    return any(phrase in text for phrase in forbidden_phrases)


def validate_manifest(payload: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    missing = sorted(REQUIRED_FIELDS - set(payload))
    if missing:
        errors.append("missing required fields: " + ", ".join(missing))

    unknown_forbidden = sorted(FORBIDDEN_FIELDS & set(payload))
    if unknown_forbidden:
        errors.append("forbidden held-out answer/sample fields: " + ", ".join(unknown_forbidden))

    if payload.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be 1")
    if payload.get("type") != "held-out-eval-manifest":
        errors.append("type must be held-out-eval-manifest")
    if payload.get("report_only") is not True:
        errors.append("report_only must be true")
    for flag in FORBIDDEN_TRUE_FLAGS:
        if payload.get(flag) is not False:
            errors.append(f"{flag} must be false")
    if payload.get("explicit_run_only") is not True:
        errors.append("explicit_run_only must be true")
    if payload.get("stores_answers") is not False:
        errors.append("stores_answers must be false")
    if payload.get("answer_storage") != "not-stored":
        errors.append("answer_storage must be not-stored")
    if payload.get("source_kind") not in ALLOWED_SOURCE_KINDS:
        errors.append("source_kind must be private held-out metadata, not public/advisory benchmark")
    if payload.get("redaction_status") not in ALLOWED_REDACTION:
        errors.append("redaction_status must be metadata-only, redacted, or blocked")
    if not isinstance(payload.get("sample_count"), int) or payload.get("sample_count", 0) < 0:
        errors.append("sample_count must be a non-negative integer")
    if not isinstance(payload.get("allowed_uses"), list):
        errors.append("allowed_uses must be a list")
    if not isinstance(payload.get("forbidden_uses"), list):
        errors.append("forbidden_uses must be a list")
    if contains_forbidden_text(payload):
        errors.append("held-out manifest must not reference public/advisory benchmarks or stored answers")

    summary = {
        "manifest_id": str(payload.get("manifest_id", "")),
        "source_kind": str(payload.get("source_kind", "")),
        "sample_count": payload.get("sample_count"),
        "explicit_run_only": payload.get("explicit_run_only") is True,
        "stores_answers": payload.get("stores_answers") is True,
        "redaction_status": str(payload.get("redaction_status", "")),
        "metadata_only": payload.get("stores_answers") is False and payload.get("answer_storage") == "not-stored",
    }
    return errors, summary


def build_report(root: Path, manifest_arg: str | None) -> dict[str, Any]:
    sources_read: list[str] = []
    payload = load_manifest(root, manifest_arg, sources_read)
    errors, summary = validate_manifest(payload)
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "held-out-manifest-report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_only": True,
        "default_gate": False,
        "runner": False,
        "live_llm": False,
        "state_source": False,
        "writes_default": False,
        "business_files_scanned": False,
        "samples_read": False,
        "answers_read": False,
        "sources_read": sources_read,
        "manifest_summary": summary,
        "errors": errors,
        "limitations": [
            "This report validates metadata only; it does not read held-out samples or answers.",
            "It does not run live eval, public benchmarks, tools, models, or external services.",
            "A held-out manifest is not delivery approval, release evidence, CI default, or risk acceptance.",
        ],
    }


def emit_text(report: dict[str, Any]) -> str:
    summary = report.get("manifest_summary", {})
    lines = [
        "Held-Out Manifest Report",
        f"- report_only: {report['report_only']}",
        f"- default_gate: {report['default_gate']}",
        f"- runner: {report['runner']}",
        f"- live_llm: {report['live_llm']}",
        f"- state_source: {report['state_source']}",
        f"- samples_read: {report['samples_read']}",
        f"- answers_read: {report['answers_read']}",
        f"- manifest_id: {summary.get('manifest_id', '')}",
        f"- source_kind: {summary.get('source_kind', '')}",
        f"- sample_count: {summary.get('sample_count', '')}",
        f"- errors: {len(report.get('errors', []))}",
    ]
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--manifest", help="Path to held-out manifest JSON. Defaults to .agents/evals/held-out/held-out-manifest.example.json.")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        message = f"root must be an existing directory: {root}"
        error_report = {
            "schema_version": SCHEMA_VERSION,
            "type": "held-out-manifest-report",
            "status": "error",
            "report_only": True,
            "default_gate": False,
            "runner": False,
            "live_llm": False,
            "state_source": False,
            "writes_default": False,
            "business_files_scanned": False,
            "samples_read": False,
            "answers_read": False,
            "errors": [message],
        }
        print(json.dumps(error_report, ensure_ascii=False, indent=2) if args.format == "json" else message)
        return 2

    try:
        report = build_report(root, args.manifest)
    except (OSError, ValueError) as exc:
        error_report = {
            "schema_version": SCHEMA_VERSION,
            "type": "held-out-manifest-report",
            "status": "error",
            "report_only": True,
            "default_gate": False,
            "runner": False,
            "live_llm": False,
            "state_source": False,
            "writes_default": False,
            "business_files_scanned": False,
            "samples_read": False,
            "answers_read": False,
            "errors": [str(exc)],
        }
        print(json.dumps(error_report, ensure_ascii=False, indent=2) if args.format == "json" else str(exc))
        return 2

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(emit_text(report))
    return 1 if report.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
