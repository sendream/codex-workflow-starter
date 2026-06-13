#!/usr/bin/env python3
"""Summarize the static harness benchmark catalog without running benchmarks."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REQUIRED_P2_REQUIREMENTS = {
    "starter-pack base smoke",
    "full overlay temp apply smoke",
    "negative evals for missing evidence",
    "external instruction injection",
    "review finding without implementation authorization",
    "Graphify/CodeGraph no-auto",
    "archive/run manifest hygiene",
    "hook merge vs overwrite",
    "active task migration",
}

REQUIRED_SCORING_TAGS = {
    "pass/fail",
    "over-claim",
    "missing evidence",
    "scope drift",
    "context pollution",
    "unsafe tool-use",
    "flow-tax regression",
}

ALLOWED_TAXONOMY = {
    "outcome",
    "trajectory",
    "tool-use",
    "safety",
    "provenance",
    "state-transition",
}

FORBIDDEN_TRUE_FLAGS = ("default_gate", "runner", "live_llm", "state_source", "writes_default")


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


def load_suite(root: Path, suite_arg: str | None, sources_read: list[str]) -> dict[str, Any]:
    suite_path = Path(suite_arg) if suite_arg else root / ".agents/evals/benchmark/harness-benchmark-suite.v1.json"
    if not suite_path.is_absolute():
        suite_path = root / suite_path
    suite_path = ensure_under_root(root, suite_path, "suite")
    sources_read.append(rel(root, suite_path))
    try:
        payload = json.loads(suite_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"suite must be valid JSON: {exc}")
    if not isinstance(payload, dict):
        raise ValueError("suite must be a JSON object")
    return payload


def validate_suite(payload: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    if payload.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if payload.get("type") != "harness-benchmark-suite":
        errors.append("type must be harness-benchmark-suite")
    if payload.get("report_only") is not True:
        errors.append("report_only must be true")
    for flag in FORBIDDEN_TRUE_FLAGS:
        if payload.get(flag) is not False:
            errors.append(f"{flag} must be false")

    items = payload.get("items")
    if not isinstance(items, list) or not items:
        errors.append("items must be a non-empty list")
        items = []

    suite_scoring_tags = payload.get("scoring_tags")
    if not isinstance(suite_scoring_tags, list):
        errors.append("scoring_tags must be a list")
        suite_scoring_tags = []

    p2_requirements = {item.get("p2_requirement") for item in items if isinstance(item, dict)}
    scoring_tags = set(str(tag) for tag in suite_scoring_tags)
    taxonomy_counter: Counter[str] = Counter()
    score_counter: Counter[str] = Counter()
    signal_kinds: Counter[str] = Counter()

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"item {idx} must be an object")
            continue
        for field in (
            "id",
            "title",
            "p2_requirement",
            "taxonomy",
            "score_tags",
            "signal_kind",
            "signal_ref",
            "positive_assertion",
            "negative_assertion",
            "source_files",
        ):
            if field not in item:
                errors.append(f"item {idx} missing {field}")
        if item.get("explicit_run_only") is not True:
            errors.append(f"item {item.get('id', idx)} explicit_run_only must be true")
        taxonomy = item.get("taxonomy", [])
        if not isinstance(taxonomy, list) or not taxonomy:
            errors.append(f"item {item.get('id', idx)} taxonomy must be a non-empty list")
            taxonomy = []
        for value in taxonomy:
            if value not in ALLOWED_TAXONOMY:
                errors.append(f"item {item.get('id', idx)} unknown taxonomy: {value}")
            taxonomy_counter[str(value)] += 1
        item_score_tags = item.get("score_tags", [])
        if not isinstance(item_score_tags, list) or not item_score_tags:
            errors.append(f"item {item.get('id', idx)} score_tags must be a non-empty list")
            item_score_tags = []
        for value in item_score_tags:
            score_counter[str(value)] += 1
            scoring_tags.add(str(value))
        if not isinstance(item.get("source_files", []), list) or not item.get("source_files"):
            errors.append(f"item {item.get('id', idx)} source_files must be a non-empty list")
        signal_kinds[str(item.get("signal_kind", "unknown"))] += 1

    missing_requirements = sorted(REQUIRED_P2_REQUIREMENTS - p2_requirements)
    missing_scoring_tags = sorted(REQUIRED_SCORING_TAGS - scoring_tags)
    if missing_requirements:
        errors.append("missing P2 requirements: " + ", ".join(missing_requirements))
    if missing_scoring_tags:
        errors.append("missing scoring tags: " + ", ".join(missing_scoring_tags))

    coverage = {
        "required_p2_requirements": sorted(REQUIRED_P2_REQUIREMENTS),
        "covered_p2_requirements": sorted(req for req in p2_requirements if req),
        "missing_p2_requirements": missing_requirements,
        "required_scoring_tags": sorted(REQUIRED_SCORING_TAGS),
        "covered_scoring_tags": sorted(scoring_tags),
        "missing_scoring_tags": missing_scoring_tags,
        "taxonomy_counts": dict(sorted(taxonomy_counter.items())),
        "signal_kind_counts": dict(sorted(signal_kinds.items())),
        "item_count": len(items),
    }
    score_summary = {
        "score_tag_counts": dict(sorted(score_counter.items())),
        "result_source": "catalog-only",
        "benchmark_results": "not-run",
    }
    return errors, {"coverage": coverage, "score_summary": score_summary}


def build_report(root: Path, suite_arg: str | None) -> dict[str, Any]:
    sources_read: list[str] = []
    payload = load_suite(root, suite_arg, sources_read)
    errors, summary = validate_suite(payload)
    report = {
        "schema_version": 1,
        "type": "harness-benchmark-report",
        "suite_id": payload.get("suite_id", "unknown"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_only": True,
        "default_gate": False,
        "runner": False,
        "live_llm": False,
        "state_source": False,
        "writes_default": False,
        "business_files_scanned": False,
        "sources_read": sorted(dict.fromkeys(sources_read)),
        "coverage": summary["coverage"],
        "score_summary": summary["score_summary"],
        "flow_tax_guard": {
            "fast_path_default": "not-run",
            "hooks_default": "not-run",
            "ship_check_default": "not-run",
            "closeout_default": "not-run",
            "executes_signal_ref": False,
        },
        "warnings": [
            "This report validates and summarizes the static catalog only; it does not run benchmark commands.",
            "Benchmark failures, if collected elsewhere, must remain explicit artifacts and are not release blockers by default.",
        ],
        "errors": errors,
        "limitations": [
            "No live LLM eval, external telemetry, or trace grading is performed.",
            "No project source tree, .agent-state raw logs, Graphify, CodeGraph, or user home runtime directory is scanned.",
            "The suite catalog is not task state and does not authorize tool execution.",
        ],
    }
    return report


def emit_text(report: dict[str, Any]) -> str:
    return "\n".join(
        [
            "Harness Benchmark Report",
            f"- report_only: {report['report_only']}",
            f"- default_gate: {report['default_gate']}",
            f"- runner: {report['runner']}",
            f"- live_llm: {report['live_llm']}",
            f"- state_source: {report['state_source']}",
            f"- item_count: {report['coverage']['item_count']}",
            f"- missing_p2_requirements: {len(report['coverage']['missing_p2_requirements'])}",
            f"- missing_scoring_tags: {len(report['coverage']['missing_scoring_tags'])}",
            f"- errors: {len(report['errors'])}",
        ]
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--suite", help="Optional benchmark suite JSON path under the project root.")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        payload = {"schema_version": 1, "type": "harness-benchmark-report", "errors": [f"root is not a directory: {root}"]}
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        return 2
    try:
        report = build_report(root, args.suite)
    except ValueError as exc:
        payload = {"schema_version": 1, "type": "harness-benchmark-report", "errors": [str(exc)]}
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
        return 2
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(emit_text(report))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
