#!/usr/bin/env python3
"""Validate held-out eval manifest metadata without running evals or reading samples."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harness_components import MECHANISM_IDS
from run_manifest_contract import CANDIDATE_ID_RE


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
    "sample_set_digest",
    "sample_count",
    "redaction_status",
    "allowed_uses",
    "forbidden_uses",
}
ALLOWED_SOURCE_KINDS = {"private-held-out", "org-private-held-out", "project-private-held-out"}
ALLOWED_REDACTION = {"metadata-only", "redacted", "blocked"}
ALLOWED_FIELDS = REQUIRED_FIELDS | set(FORBIDDEN_TRUE_FLAGS) | {"candidate_id", "component_id"}
REQUIRED_FORBIDDEN_USES = {"default ci", "release approval", "delivery evidence", "risk acceptance"}
FORBIDDEN_ALLOWED_USE_TERMS = ("default ci", "delivery evidence", "release approval", "risk acceptance", "automatic")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")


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
    normalized = re.sub(r"[^a-z0-9]+", " ", text)
    compact = normalized.replace(" ", "")
    forbidden_phrases = (
        "public benchmark",
        "public benchmarks",
        "advisory benchmark",
        "advisory benchmarks",
        "swe bench",
        "swebench",
        "terminal bench",
        "terminalbench",
        "skills bench",
        "skillsbench",
        "bfcl",
        "held-out answers",
        "gold answer",
    )
    tokens = set(normalized.split())
    return any(
        phrase in normalized
        or phrase.replace(" ", "") in compact
        or set(phrase.split()).issubset(tokens)
        for phrase in forbidden_phrases
    )


def string_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item.strip() for item in value)


def normalize_use(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())


def use_contains_forbidden_concept(value: str, term: str) -> bool:
    normalized_value = normalize_use(value)
    normalized_term = normalize_use(term)
    if normalized_term in normalized_value or normalized_term.replace(" ", "") in normalized_value.replace(" ", ""):
        return True
    return set(normalized_term.split()).issubset(set(normalized_value.split()))


def validate_manifest(payload: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    missing = sorted(REQUIRED_FIELDS - set(payload))
    if missing:
        errors.append("missing required fields: " + ", ".join(missing))

    unknown_forbidden = sorted(FORBIDDEN_FIELDS & set(payload))
    if unknown_forbidden:
        errors.append("forbidden held-out answer/sample fields: " + ", ".join(unknown_forbidden))
    unknown_fields = sorted(set(payload) - ALLOWED_FIELDS)
    if unknown_fields:
        errors.append("unknown fields are not allowed in held-out metadata: " + ", ".join(unknown_fields))

    if payload.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be 1")
    if payload.get("type") != "held-out-eval-manifest":
        errors.append("type must be held-out-eval-manifest")
    if not isinstance(payload.get("manifest_id"), str) or not payload.get("manifest_id", "").strip():
        errors.append("manifest_id must be a non-empty string")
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
    if not isinstance(payload.get("source_kind"), str) or payload.get("source_kind") not in ALLOWED_SOURCE_KINDS:
        errors.append("source_kind must be private held-out metadata, not public/advisory benchmark")
    if not isinstance(payload.get("redaction_status"), str) or payload.get("redaction_status") not in ALLOWED_REDACTION:
        errors.append("redaction_status must be metadata-only, redacted, or blocked")
    if isinstance(payload.get("sample_count"), bool) or not isinstance(payload.get("sample_count"), int) or payload.get("sample_count", 0) < 0:
        errors.append("sample_count must be a non-negative integer")
    allowed_uses = payload.get("allowed_uses")
    forbidden_uses = payload.get("forbidden_uses")
    if not string_list(allowed_uses):
        errors.append("allowed_uses must be a non-empty list of strings")
        normalized_allowed: set[str] = set()
    else:
        normalized_allowed = {normalize_use(item) for item in allowed_uses}
        if any(use_contains_forbidden_concept(item, term) for item in normalized_allowed for term in FORBIDDEN_ALLOWED_USE_TERMS):
            errors.append("allowed_uses must not authorize default CI, delivery, release, risk acceptance, or automation")
    if not string_list(forbidden_uses):
        errors.append("forbidden_uses must be a non-empty list of strings")
        normalized_forbidden: set[str] = set()
    else:
        normalized_forbidden = {normalize_use(item) for item in forbidden_uses}
        missing_forbidden = sorted(REQUIRED_FORBIDDEN_USES - normalized_forbidden)
        if missing_forbidden:
            errors.append("forbidden_uses missing required boundaries: " + ", ".join(missing_forbidden))
    overlap = sorted(normalized_allowed & normalized_forbidden)
    if overlap:
        errors.append("allowed_uses and forbidden_uses overlap after normalization: " + ", ".join(overlap))
    sample_ref = payload.get("sample_set_ref") if isinstance(payload.get("sample_set_ref"), str) else ""
    if "metadata" not in sample_ref.lower() or "/" in sample_ref or "\\" in sample_ref:
        errors.append("sample_set_ref must be a metadata-only reference, not a sample path")
    sample_set_digest = payload.get("sample_set_digest")
    if not isinstance(sample_set_digest, str) or not SHA256_RE.fullmatch(sample_set_digest.strip()):
        errors.append("sample_set_digest must be a 64-hex metadata digest")
    text_surface = {
        "manifest_id": payload.get("manifest_id"),
        "sample_set_ref": payload.get("sample_set_ref"),
        "allowed_uses": allowed_uses,
    }
    if contains_forbidden_text(text_surface):
        errors.append("held-out manifest must not reference public/advisory benchmarks or stored answers")

    raw_candidate_id = payload.get("candidate_id")
    raw_component_id = payload.get("component_id")
    if raw_candidate_id is not None and not isinstance(raw_candidate_id, str):
        errors.append("candidate_id must be a string when present")
    if raw_component_id is not None and not isinstance(raw_component_id, str):
        errors.append("component_id must be a string when present")
    candidate_id = raw_candidate_id.strip() if isinstance(raw_candidate_id, str) else ""
    component_id = raw_component_id.strip().lower() if isinstance(raw_component_id, str) else ""
    if bool(candidate_id) != bool(component_id):
        errors.append("candidate_id and component_id are optional but all-or-none")
    if candidate_id and not CANDIDATE_ID_RE.fullmatch(candidate_id):
        errors.append(f"invalid candidate_id: {candidate_id}")
    if component_id and component_id not in MECHANISM_IDS:
        errors.append(f"unknown component_id: {component_id}")

    summary = {
        "manifest_id": str(payload.get("manifest_id", "")),
        "declared_source_kind": str(payload.get("source_kind", "")),
        "held_out_verified": False,
        "sample_set_digest": str(payload.get("sample_set_digest", "")),
        "sample_count": payload.get("sample_count"),
        "explicit_run_only": payload.get("explicit_run_only") is True,
        "stores_answers": payload.get("stores_answers") is True,
        "redaction_status": str(payload.get("redaction_status", "")),
        "metadata_only": payload.get("stores_answers") is False and payload.get("answer_storage") == "not-stored",
        "candidate_id": candidate_id,
        "component_id": component_id,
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
        f"- source_kind: {summary.get('declared_source_kind', '')}",
        f"- held_out_verified: {str(summary.get('held_out_verified', False)).lower()}",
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
