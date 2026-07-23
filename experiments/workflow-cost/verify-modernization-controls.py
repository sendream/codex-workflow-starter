#!/usr/bin/env python3
"""Verify the digest-bound preregistration for workflow modernization controls.

This is a source-only verifier.  It never runs a candidate, reads business
repositories, or writes experiment state.  Its job is deliberately narrower:
ensure that a proposed one-control result identifies the exact baseline commit,
the bounded source selection, and the candidate content it intends to measure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


EXPERIMENT_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = EXPERIMENT_ROOT.parents[1]
EXPECTED_CANDIDATES = {
    "WM-20260722-hook-narrowing",
    "WM-20260722-selector-contract",
    "WM-20260722-current-task-snapshot",
    "WM-20260722-skill-thinning",
}
REQUIRED_ROUTE_CLASSES = {"target", "negative", "regression"}


def canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def is_sha256(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def is_literal_commit_id(value: object) -> bool:
    return isinstance(value, str) and len(value) == 40 and all(character in "0123456789abcdef" for character in value)


def safe_relative_path(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        return None
    return path.as_posix()


def revision_file_digest(root: Path, revision: str, relative_path: str) -> tuple[str, str | None]:
    result = subprocess.run(
        ["git", "show", f"{revision}:{relative_path}"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        return "missing", None
    return sha256_bytes(result.stdout), None


def verified_revision(root: Path, revision: object) -> str | None:
    if not is_literal_commit_id(revision):
        return None
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{revision}^{{commit}}"],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        return None
    resolved = result.stdout.strip()
    return resolved if len(resolved) == 40 else None


def source_manifest(
    root: Path,
    baseline_revision: str,
    files: list[str],
    candidate_revision: str,
) -> tuple[str | None, str | None, list[dict[str, str]], list[str]]:
    baseline_entries: list[dict[str, str]] = []
    candidate_entries: list[dict[str, str]] = []
    errors: list[str] = []
    for relative_path in files:
        baseline_digest, baseline_error = revision_file_digest(root, baseline_revision, relative_path)
        if baseline_error:
            errors.append(f"{relative_path}: {baseline_error}")
        baseline_entries.append({"path": relative_path, "sha256": baseline_digest})
        candidate_digest, candidate_error = revision_file_digest(root, candidate_revision, relative_path)
        if candidate_error:
            errors.append(f"{relative_path}: {candidate_error}")
            continue
        candidate_entries.append({"path": relative_path, "sha256": candidate_digest})
    if errors:
        return None, None, baseline_entries, errors
    return sha256_bytes(canonical_bytes(baseline_entries)), sha256_bytes(canonical_bytes(candidate_entries)), baseline_entries, []


def validate_contract(root: Path, path: Path) -> dict[str, Any]:
    errors: list[str] = []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"path": path.name, "status": "fail", "errors": [f"invalid JSON: {exc}"]}
    if not isinstance(payload, dict):
        return {"path": path.name, "status": "fail", "errors": ["contract must be a JSON object"]}

    candidate_id = payload.get("candidate_id")
    if candidate_id not in EXPECTED_CANDIDATES:
        errors.append("candidate_id is not a registered modernization control")
    if payload.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if payload.get("type") != "workflow-cost-one-control-experiment":
        errors.append("type must be workflow-cost-one-control-experiment")
    if not isinstance(payload.get("one_control"), str) or not payload["one_control"].strip():
        errors.append("one_control must be concrete")
    if not isinstance(payload.get("repeats"), int) or payload["repeats"] < 4:
        errors.append("repeats must be an integer of at least 4")
    if not isinstance(payload.get("stop_rules"), list) or not any(str(item).strip() for item in payload["stop_rules"]):
        errors.append("stop_rules must contain a concrete rule")

    routes = payload.get("routes")
    route_classes: set[str] = set()
    if not isinstance(routes, list) or not routes:
        errors.append("routes must be a non-empty list")
    else:
        for index, route in enumerate(routes):
            if not isinstance(route, dict) or not isinstance(route.get("route_id"), str) or not route["route_id"].strip():
                errors.append(f"routes[{index}] must include route_id")
                continue
            route_class = route.get("route_class")
            if route_class not in REQUIRED_ROUTE_CLASSES:
                errors.append(f"routes[{index}] has invalid route_class")
                continue
            route_classes.add(route_class)
        if route_classes != REQUIRED_ROUTE_CLASSES:
            errors.append("routes must include target, negative, and regression")

    manifest = payload.get("source_manifest")
    if not isinstance(manifest, dict):
        errors.append("source_manifest must be an object")
    else:
        baseline_revision_raw = manifest.get("baseline_git_revision")
        baseline_revision = verified_revision(root, baseline_revision_raw)
        if not is_literal_commit_id(baseline_revision_raw):
            errors.append("source_manifest.baseline_git_revision must be a literal 40-character commit")
        elif baseline_revision is None:
            errors.append("source_manifest.baseline_git_revision must resolve to an immutable commit")
        candidate_revision_raw = manifest.get("candidate_git_revision")
        candidate_revision = verified_revision(root, candidate_revision_raw)
        if not is_literal_commit_id(candidate_revision_raw):
            errors.append("source_manifest.candidate_git_revision must be a literal 40-character commit")
        elif candidate_revision is None:
            errors.append("source_manifest.candidate_git_revision must resolve to an immutable commit")
        files_raw = manifest.get("files")
        files = [safe_relative_path(value) for value in files_raw] if isinstance(files_raw, list) else []
        if not files or any(value is None for value in files) or len(set(files)) != len(files):
            errors.append("source_manifest.files must be unique safe repository-relative paths")
            files = []
        if baseline_revision is not None and candidate_revision is not None and files:
            baseline_digest, candidate_digest, _entries, manifest_errors = source_manifest(
                root,
                baseline_revision,
                files,
                candidate_revision,
            )
            errors.extend(manifest_errors)
            for label, actual in (("baseline_digest", baseline_digest), ("candidate_digest", candidate_digest)):
                expected = manifest.get(label)
                if not is_sha256(expected):
                    errors.append(f"source_manifest.{label} must be a 64-character sha256")
                elif actual is not None and expected != actual:
                    errors.append(f"source_manifest.{label} does not match the bounded source selection")
                top_level = payload.get(label)
                if expected != top_level:
                    errors.append(f"{label} must match source_manifest.{label}")

    for key in ("baseline_digest", "candidate_digest"):
        if not is_sha256(payload.get(key)):
            errors.append(f"{key} must be a 64-character sha256")
    if payload.get("baseline_digest") == payload.get("candidate_digest"):
        errors.append("baseline_digest and candidate_digest must differ")

    return {
        "path": path.name,
        "candidate_id": candidate_id,
        "status": "pass" if not errors else "fail",
        "errors": errors,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(REPOSITORY_ROOT), help="Workflow source repository root")
    parser.add_argument(
        "--controls-dir",
        default=str(EXPERIMENT_ROOT / "modernization-controls"),
        help="Directory containing preregistered control JSON files",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    controls_dir = Path(args.controls_dir).resolve()
    paths = sorted(controls_dir.glob("*.json")) if controls_dir.is_dir() else []
    reports = [validate_contract(root, path) for path in paths]
    present = {report.get("candidate_id") for report in reports}
    missing = sorted(EXPECTED_CANDIDATES - present)
    if missing:
        reports.append({"path": "<inventory>", "status": "fail", "errors": ["missing controls: " + ", ".join(missing)]})
    duplicate_ids = [candidate for candidate in present if candidate is not None and sum(report.get("candidate_id") == candidate for report in reports) > 1]
    if duplicate_ids:
        reports.append({"path": "<inventory>", "status": "fail", "errors": ["duplicate candidate controls: " + ", ".join(sorted(set(duplicate_ids)))]})
    status = "pass" if reports and all(report["status"] == "pass" for report in reports) else "fail"
    output = {"status": status, "report_only": True, "controls": reports}
    if args.format == "json":
        print(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(f"status: {status}")
        for report in reports:
            print(f"- {report['path']}: {report['status']}")
            for error in report.get("errors", []):
                print(f"  error: {error}")
    return 0 if status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
