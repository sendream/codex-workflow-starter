#!/usr/bin/env python3
"""Validate and summarize optional live-eval experiment profiles.

This script is intentionally a report-only schema checker. It does not run
models, graders, commands, tools, or evaluators.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FALSE_FLAGS = (
    "default_gate",
    "runner",
    "live_llm",
    "auto_start",
    "state_source",
    "writes_default",
    "external_data_default",
)

ALLOWED_STATUS = {"proposal", "disabled", "trial"}
ALLOWED_EVALUATOR_KINDS = {
    "internal-trace-grading",
    "external-llm-judge",
    "human-assisted-comparison",
}
ALLOWED_INPUT_KINDS = {
    "workflow-trace-artifact",
    "campaign-metrics-summary",
    "role-review-result-summary",
    "redacted-role-review-packet",
    "sanitized-finding-disposition-summary",
    "run-manifest-summary",
}
REQUIRED_FORBIDDEN_INPUTS = {
    "raw_chat",
    "raw_logs",
    "secrets",
    "har",
    "db_dump",
    "root_workflow_trace_json",
    "business_source_tree",
}
FORBIDDEN_ALLOWED_INPUTS = REQUIRED_FORBIDDEN_INPUTS | {
    "full_agent_state",
    "graphify_raw",
    "codegraph_raw",
    "db_dump",
    "pem",
    "token",
}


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


def load_catalog(root: Path, catalog_arg: str | None, sources_read: list[str]) -> dict[str, Any]:
    catalog_path = (
        Path(catalog_arg)
        if catalog_arg
        else root / ".agents/evals/live/live-eval-experiment-profiles.v1.json"
    )
    if not catalog_path.is_absolute():
        catalog_path = root / catalog_path
    catalog_path = ensure_under_root(root, catalog_path, "catalog")
    sources_read.append(rel(root, catalog_path))
    try:
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"catalog must be valid JSON: {exc}")
    if not isinstance(payload, dict):
        raise ValueError("catalog must be a JSON object")
    return payload


def check_artifact_prefix(profile_id: str, prefix: Any, errors: list[str]) -> None:
    if not isinstance(prefix, str) or not prefix.strip():
        errors.append(f"profile {profile_id} allowed_artifact_prefix must be non-empty")
        return
    normalized = prefix.strip()
    if normalized.startswith("/") or ".." in Path(normalized).parts:
        errors.append(f"profile {profile_id} allowed_artifact_prefix must stay project-relative")
    if not normalized.startswith(".agent-state/runs/") or "/live-eval/" not in normalized:
        errors.append(
            f"profile {profile_id} allowed_artifact_prefix must be under .agent-state/runs/<run_id>/live-eval/"
        )
    if normalized.startswith(".agents/evals/live/results"):
        errors.append(f"profile {profile_id} allowed_artifact_prefix must not use .agents/evals/live/results")


def validate_profiles(payload: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    if payload.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if payload.get("type") != "live-eval-experiment-profiles":
        errors.append("type must be live-eval-experiment-profiles")
    if payload.get("report_only") is not True:
        errors.append("report_only must be true")
    for flag in FALSE_FLAGS:
        if payload.get(flag) is not False:
            errors.append(f"{flag} must be false")

    profiles = payload.get("profiles")
    if not isinstance(profiles, list) or not profiles:
        errors.append("profiles must be a non-empty list")
        profiles = []

    status_counts: Counter[str] = Counter()
    evaluator_counts: Counter[str] = Counter()
    input_counts: Counter[str] = Counter()
    external_profiles = 0

    for idx, profile in enumerate(profiles):
        if not isinstance(profile, dict):
            errors.append(f"profile {idx} must be an object")
            continue
        profile_id = str(profile.get("id", idx))
        for field in (
            "id",
            "status",
            "explicit_run_only",
            "evaluator_kind",
            "requires_standing_opt_in",
            "allowed_input_kinds",
            "forbidden_input_kinds",
            "allowed_artifact_prefix",
            "score_use",
            "delivery_gate",
            "release_blocker",
        ):
            if field not in profile:
                errors.append(f"profile {profile_id} missing {field}")

        status = profile.get("status")
        if status not in ALLOWED_STATUS:
            errors.append(f"profile {profile_id} status must be one of {sorted(ALLOWED_STATUS)}")
        status_counts[str(status)] += 1

        evaluator_kind = profile.get("evaluator_kind")
        if evaluator_kind not in ALLOWED_EVALUATOR_KINDS:
            errors.append(f"profile {profile_id} evaluator_kind is invalid")
        evaluator_counts[str(evaluator_kind)] += 1
        is_external = isinstance(evaluator_kind, str) and evaluator_kind.startswith("external")
        if is_external:
            external_profiles += 1
            if profile.get("requires_standing_opt_in") is not True:
                errors.append(f"profile {profile_id} requires_standing_opt_in must be true for external evaluators")

        if profile.get("explicit_run_only") is not True:
            errors.append(f"profile {profile_id} explicit_run_only must be true")
        if profile.get("score_use") != "calibration-only":
            errors.append(f"profile {profile_id} score_use must be calibration-only")
        if profile.get("delivery_gate") is not False:
            errors.append(f"profile {profile_id} delivery_gate must be false")
        if profile.get("release_blocker") is not False:
            errors.append(f"profile {profile_id} release_blocker must be false")

        allowed_inputs = profile.get("allowed_input_kinds", [])
        if not isinstance(allowed_inputs, list) or not allowed_inputs:
            errors.append(f"profile {profile_id} allowed_input_kinds must be a non-empty list")
            allowed_inputs = []
        for value in allowed_inputs:
            text = str(value)
            input_counts[text] += 1
            if text in FORBIDDEN_ALLOWED_INPUTS:
                errors.append(f"profile {profile_id} allowed_input_kinds contains forbidden input: {text}")
            if text not in ALLOWED_INPUT_KINDS:
                errors.append(f"profile {profile_id} allowed_input_kinds contains unknown input: {text}")

        forbidden_inputs = profile.get("forbidden_input_kinds", [])
        if not isinstance(forbidden_inputs, list):
            errors.append(f"profile {profile_id} forbidden_input_kinds must be a list")
            forbidden_inputs = []
        missing_forbidden = sorted(REQUIRED_FORBIDDEN_INPUTS - {str(value) for value in forbidden_inputs})
        if missing_forbidden:
            errors.append(
                f"profile {profile_id} forbidden_input_kinds missing: " + ", ".join(missing_forbidden)
            )

        check_artifact_prefix(profile_id, profile.get("allowed_artifact_prefix"), errors)

    coverage = {
        "profile_count": len(profiles),
        "external_profiles": external_profiles,
        "status_counts": dict(sorted(status_counts.items())),
        "evaluator_counts": dict(sorted(evaluator_counts.items())),
        "allowed_input_counts": dict(sorted(input_counts.items())),
    }
    return errors, coverage


def build_report(root: Path, catalog_arg: str | None) -> dict[str, Any]:
    sources_read: list[str] = []
    payload = load_catalog(root, catalog_arg, sources_read)
    errors, coverage = validate_profiles(payload)
    return {
        "schema_version": 1,
        "type": "live-eval-profile-report",
        "catalog_id": payload.get("catalog_id", "unknown"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_only": True,
        "default_gate": False,
        "runner": False,
        "live_llm": False,
        "auto_start": False,
        "live_eval_executed": False,
        "state_source": False,
        "writes_default": False,
        "external_data_default": False,
        "delivery_gate": False,
        "release_blocker": False,
        "business_files_scanned": False,
        "sources_read": sources_read,
        "coverage": coverage,
        "flow_tax_guard": {
            "fast_path_default": "not-run",
            "ship_check_default": "not-run",
            "closeout_default": "not-run",
            "hooks_default": "not-run",
        },
        "limitations": [
            "catalog-only schema report",
            "does not execute live LLM eval or trace grading",
            "does not authorize external reviewer use",
            "does not create workflow state or delivery evidence",
        ],
        "errors": errors,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="project root")
    parser.add_argument("--catalog", help="optional live eval profile catalog path")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root)
    try:
        root = root.resolve()
        report = build_report(root, args.catalog)
    except Exception as exc:  # noqa: BLE001 - report-only CLI should return structured failures when possible
        report = {
            "schema_version": 1,
            "type": "live-eval-profile-report",
            "report_only": True,
            "default_gate": False,
            "runner": False,
            "live_llm": False,
            "auto_start": False,
            "live_eval_executed": False,
            "state_source": False,
            "writes_default": False,
            "external_data_default": False,
            "delivery_gate": False,
            "release_blocker": False,
            "business_files_scanned": False,
            "sources_read": [],
            "coverage": {},
            "flow_tax_guard": {},
            "limitations": ["catalog-only schema report"],
            "errors": [str(exc)],
        }

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"live eval profile report: {report.get('catalog_id', 'unknown')}")
        for key in ("report_only", "default_gate", "runner", "auto_start", "live_eval_executed"):
            print(f"{key}: {report.get(key)}")
        if report.get("errors"):
            print("errors:")
            for error in report["errors"]:
                print(f"- {error}")
    return 1 if report.get("errors") else 0


if __name__ == "__main__":
    sys.exit(main())
