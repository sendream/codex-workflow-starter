#!/usr/bin/env python3
"""Validate an explicit, derived workflow evolution evidence chain."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import stat
import sys
from pathlib import Path
from typing import Any

from harness_components import MECHANISM_IDS
from markdown_document import section, table_dict_rows
from run_manifest_contract import (
    CANDIDATE_ID_RE,
    candidate_file_sha256,
    validate_candidate_result_artifact,
    validate_stream_artifacts,
    validate_workflow_attribution,
    workflow_attribution,
)


DECISIONS = {"adopt", "rollback", "reject", "defer"}
REQUIRED_FIELDS = {
    "schema_version",
    "type",
    "derived_artifact",
    "report_only",
    "state_source",
    "runner",
    "automatic_apply",
    "candidate_id",
    "component_id",
    "candidate_ref",
    "candidate_sha256",
    "validation_runs",
    "pilot_runs",
    "rollback_runs",
    "decision",
    "decision_ref",
    "decision_evidence",
    "rollback_plan",
    "adopted_state_ref",
    "adopted_state_sha256",
    "rollback_target_ref",
    "rollback_target_sha256",
    "held_out_manifest_ref",
}
REQUIRED_V2_FIELDS = {
    "acceptance_report_ref",
    "acceptance_report_sha256",
    "incumbent_ref",
    "incumbent_sha256",
}
PLACEHOLDERS = {"", "none", "not-needed", "pending", "unknown", "missing", "required", "待填写"}


def clean(value: Any) -> str:
    return str(value or "").strip().strip("`").strip()


def rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def safe_regular_file(root: Path, path: Path) -> bool:
    try:
        parts = path.absolute().relative_to(root.absolute()).parts
    except ValueError:
        return False
    current = root
    for index, part in enumerate(parts):
        current /= part
        try:
            mode = current.lstat().st_mode
        except OSError:
            return False
        if stat.S_ISLNK(mode):
            return False
        if index < len(parts) - 1 and not stat.S_ISDIR(mode):
            return False
    return bool(parts) and stat.S_ISREG(mode)


def resolve_project_file(root: Path, raw: Any, *, label: str) -> tuple[Path | None, str | None]:
    value = clean(raw)
    path = Path(value)
    if not value or path.is_absolute() or ".." in path.parts:
        return None, f"{label} must be a safe project-relative path"
    candidate = root / path
    if not safe_regular_file(root, candidate):
        return None, f"{label} does not exist as a safe regular file: {value}"
    return candidate, None


def load_json_object(path: Path, label: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"{label} must be valid JSON: {exc}"
    if not isinstance(payload, dict):
        return None, f"{label} must be a JSON object"
    return payload, None


def load_script_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load validator module: {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_run_ref(
    root: Path,
    raw: Any,
    *,
    candidate_id: str,
    component_id: str,
    expected_phase: str,
    candidate_ref: str,
    candidate_sha256: str,
) -> tuple[list[str], dict[str, Any] | None, str]:
    reference = clean(raw)
    path = Path(reference)
    if (
        path.is_absolute()
        or ".." in path.parts
        or len(path.parts) != 4
        or path.parts[:2] != (".agent-state", "runs")
        or path.name != "manifest.json"
    ):
        return [f"run reference must be .agent-state/runs/<run_id>/manifest.json: {reference}"], None, reference
    manifest_path, path_error = resolve_project_file(root, reference, label="run reference")
    if path_error or manifest_path is None:
        return [path_error or f"missing run reference: {reference}"], None, reference
    payload, load_error = load_json_object(manifest_path, "run manifest")
    if load_error or payload is None:
        return [load_error or f"invalid run manifest: {reference}"], None, reference

    validator = load_script_module(
        "workflow_evolution_run_manifest_validator",
        Path(__file__).with_name("validate-run-manifest.py"),
    )
    formal = validator.validate_manifest(root, manifest_path, True, True)
    errors = [str(item) for item in formal.get("errors", [])]
    errors.extend(validate_workflow_attribution(payload.get("workflow_attribution")))
    attribution = workflow_attribution(payload)
    if attribution is None:
        errors.append(f"{reference}: workflow_attribution is required")
        return errors, payload, reference
    if attribution["candidate_id"] != candidate_id:
        errors.append(
            f"{reference}: candidate_id mismatch: expected {candidate_id}, got {attribution['candidate_id']}"
        )
    if attribution["component_id"] != component_id:
        errors.append(
            f"{reference}: component_id mismatch: expected {component_id}, got {attribution['component_id']}"
        )
    if attribution["phase"] != expected_phase:
        errors.append(f"{reference}: phase mismatch: expected {expected_phase}, got {attribution['phase']}")
    if attribution["task_epoch"] != "current":
        errors.append(f"{reference}: evolution decision evidence requires task_epoch=current")
    if clean(attribution.get("candidate_sha256")).lower() != candidate_sha256:
        errors.append(f"{reference}: candidate_sha256 does not match the evolution candidate")
    if clean(attribution.get("candidate_ref")) != candidate_ref:
        errors.append(f"{reference}: candidate_ref does not match the evolution candidate")
    command_argv = payload.get("command_argv")
    if not isinstance(command_argv, list) or not all(isinstance(item, str) for item in command_argv):
        errors.append(f"{reference}: attributed evolution evidence requires command_argv")
    elif candidate_ref not in command_argv:
        errors.append(f"{reference}: command_argv must receive candidate_ref as an exact argv token")
    candidate_result_ref = clean(attribution.get("candidate_result_ref"))
    if not isinstance(command_argv, list) or candidate_result_ref not in command_argv:
        errors.append(f"{reference}: command_argv must receive candidate_result_ref as an exact argv token")
    errors.extend(f"{reference}: {message}" for message in validate_stream_artifacts(manifest_path, payload))
    errors.extend(f"{reference}: {message}" for message in validate_candidate_result_artifact(manifest_path, payload))
    return errors, payload, reference


def validate_progress_decision(
    root: Path,
    *,
    candidate_id: str,
    component_id: str,
    decision: str,
    chain_path: Path,
    decision_evidence: str,
    rollback_plan: str,
    candidate_sha256: str,
    adopted_state_ref: str,
    adopted_state_sha256: str,
    rollback_target_ref: str,
    rollback_target_sha256: str,
) -> list[str]:
    progress = root / "progress.md"
    if not safe_regular_file(root, progress):
        return ["progress.md is required as workflow evolution decision authority"]
    block = section(progress.read_text(encoding="utf-8", errors="replace"), "## Workflow Evolution Decision")
    rows = table_dict_rows(block, strict=True) if block else []
    matching = [row for row in rows if clean(row.get("candidate_id")) == candidate_id]
    if len(matching) != 1:
        return [f"progress.md#Workflow Evolution Decision requires exactly one row for {candidate_id}"]
    row = matching[0]
    errors: list[str] = []
    if clean(row.get("component_id")).lower() != component_id:
        errors.append("progress decision component_id does not match chain")
    if clean(row.get("decision")).lower() != decision:
        errors.append("progress decision does not match chain decision")
    if clean(row.get("evidence_chain")) != rel(root, chain_path):
        errors.append("progress decision evidence_chain does not reference this chain")
    if clean(row.get("decision_evidence")).lower() in PLACEHOLDERS:
        errors.append("progress decision_evidence is required")
    elif clean(row.get("decision_evidence")) != decision_evidence:
        errors.append("progress decision_evidence does not match chain")
    if clean(row.get("rollback_plan")).lower() in PLACEHOLDERS:
        errors.append("progress rollback_plan is required")
    elif clean(row.get("rollback_plan")) != rollback_plan:
        errors.append("progress rollback_plan does not match chain")
    if clean(row.get("candidate_sha256")).lower() != candidate_sha256:
        errors.append("progress candidate_sha256 does not match chain")
    if decision == "rollback":
        for field, expected in (
            ("adopted_state_ref", adopted_state_ref),
            ("adopted_state_sha256", adopted_state_sha256),
            ("rollback_target_ref", rollback_target_ref),
            ("rollback_target_sha256", rollback_target_sha256),
        ):
            if clean(row.get(field)).lower() != expected.lower():
                errors.append(f"progress {field} does not match rollback chain")
    return errors


def validate_rollback_bindings(
    root: Path,
    *,
    chain_path: Path,
    candidate_id: str,
    component_id: str,
    candidate_ref: str,
    candidate_sha256: str,
    adopted_state_ref: str,
    adopted_state_sha256: str,
    rollback_target_ref: str,
    rollback_target_sha256: str,
) -> list[str]:
    errors: list[str] = []
    adopted_path, adopted_error = resolve_project_file(root, adopted_state_ref, label="adopted_state_ref")
    target_path, target_error = resolve_project_file(root, rollback_target_ref, label="rollback_target_ref")
    if adopted_error or adopted_path is None:
        errors.append(adopted_error or "adopted_state_ref is invalid")
    else:
        try:
            adopted_path.resolve().relative_to(chain_path.parent.resolve())
        except ValueError:
            errors.append("adopted_state_ref must stay under the evolution chain directory")
        actual = hashlib.sha256(adopted_path.read_bytes()).hexdigest()
        if actual != adopted_state_sha256:
            errors.append("adopted_state_sha256 does not match adopted_state_ref")
        adoption, load_error = load_json_object(adopted_path, "adoption record")
        if load_error or adoption is None:
            errors.append(load_error or "adoption record is invalid")
        else:
            expected = {
                "schema_version": 1,
                "type": "workflow-adoption-record",
                "candidate_id": candidate_id,
                "component_id": component_id,
                "candidate_sha256": candidate_sha256,
                "decision": "adopt",
                "prior_state_ref": rollback_target_ref,
                "prior_state_sha256": rollback_target_sha256,
            }
            for field, value in expected.items():
                actual_value = adoption.get(field)
                if field in {"component_id", "candidate_sha256", "decision"}:
                    actual_value = clean(actual_value).lower()
                elif field in {"candidate_id", "type"}:
                    actual_value = clean(actual_value)
                if actual_value != value:
                    errors.append(f"adoption record {field} mismatch")
    if target_error or target_path is None:
        errors.append(target_error or "rollback_target_ref is invalid")
    else:
        try:
            target_path.resolve().relative_to(chain_path.parent.resolve())
        except ValueError:
            errors.append("rollback_target_ref must stay under the evolution chain directory")
        actual = hashlib.sha256(target_path.read_bytes()).hexdigest()
        if actual != rollback_target_sha256:
            errors.append("rollback_target_sha256 does not match rollback_target_ref")
    if rollback_target_ref == candidate_ref or rollback_target_sha256 == candidate_sha256:
        errors.append("rollback target must differ from the candidate and represent a prior state")
    return errors


def validate_held_out_link(
    root: Path,
    raw: Any,
    *,
    candidate_id: str,
    component_id: str,
) -> list[str]:
    reference = clean(raw)
    if reference.lower() in PLACEHOLDERS:
        return []
    path, path_error = resolve_project_file(root, reference, label="held_out_manifest_ref")
    if path_error or path is None:
        return [path_error or "held_out_manifest_ref is invalid"]
    relative = Path(rel(root, path))
    if relative.parts[:3] != (".agents", "evals", "held-out"):
        return ["held_out_manifest_ref must stay under .agents/evals/held-out/"]
    validator = load_script_module(
        "workflow_evolution_held_out_validator",
        Path(__file__).with_name("held-out-manifest-report.py"),
    )
    payload, load_error = load_json_object(path, "held-out manifest")
    if load_error or payload is None:
        return [load_error or "held-out manifest is invalid"]
    errors, _summary = validator.validate_manifest(payload)
    if clean(payload.get("candidate_id")) != candidate_id:
        errors.append("held-out manifest candidate_id does not match chain")
    if clean(payload.get("component_id")).lower() != component_id:
        errors.append("held-out manifest component_id does not match chain")
    return errors


def validate_acceptance_link(
    root: Path,
    *,
    chain_path: Path,
    schema_version: int,
    decision: str,
    candidate_id: str,
    component_id: str,
    candidate_sha256: str,
    incumbent_ref: Any,
    incumbent_sha256: Any,
    acceptance_report_ref: Any,
    acceptance_report_sha256: Any,
) -> tuple[list[str], str]:
    if schema_version == 1:
        return [], "not-required-v1"
    errors: list[str] = []
    reference = clean(acceptance_report_ref)
    digest = clean(acceptance_report_sha256).lower()
    if reference.lower() in PLACEHOLDERS or digest.lower() in PLACEHOLDERS:
        if decision == "adopt":
            errors.append("schema v2 adopt requires an eligible acceptance report")
        return errors, "not-provided"
    path, path_error = resolve_project_file(root, reference, label="acceptance_report_ref")
    if path_error or path is None:
        return [path_error or "acceptance_report_ref is invalid"], "invalid"
    try:
        path.resolve().relative_to(chain_path.parent.resolve())
    except ValueError:
        errors.append("acceptance_report_ref must stay under the evolution chain directory")
    actual_digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != actual_digest:
        errors.append("acceptance_report_sha256 does not match acceptance_report_ref")
    report, load_error = load_json_object(path, "acceptance report")
    if load_error or report is None:
        errors.append(load_error or "acceptance report is invalid")
        return errors, "invalid"
    expected_boundary = {
        "schema_version": 1,
        "type": "harness-evolution-acceptance",
        "derived_artifact": True,
        "report_only": True,
        "state_source": False,
        "runner": False,
        "automatic_apply": False,
        "decision_authority": False,
    }
    for field, expected in expected_boundary.items():
        if report.get(field) != expected:
            errors.append(f"acceptance report {field} mismatch")
    if clean(report.get("candidate_id")) != candidate_id:
        errors.append("acceptance report candidate_id does not match chain")
    if clean(report.get("component_id")).lower() != component_id:
        errors.append("acceptance report component_id does not match chain")
    if clean(report.get("candidate_sha256")).lower() != candidate_sha256:
        errors.append("acceptance report candidate_sha256 does not match chain")
    if clean(report.get("incumbent_ref")) != clean(incumbent_ref):
        errors.append("acceptance report incumbent_ref does not match chain")
    if clean(report.get("incumbent_sha256")).lower() != clean(incumbent_sha256).lower():
        errors.append("acceptance report incumbent_sha256 does not match chain")
    experiment_ref = clean(report.get("experiment_ref"))
    if experiment_ref.lower() in PLACEHOLDERS:
        errors.append("acceptance report experiment_ref is required")
    else:
        acceptor = load_script_module(
            "workflow_evolution_acceptance_validator",
            Path(__file__).with_name("validate-harness-experiment.py"),
        )
        results_ref = clean(report.get("results_ref"))
        if results_ref.lower() in PLACEHOLDERS:
            errors.append("acceptance report results_ref is required")
            recomputed = None
        else:
            recomputed = acceptor.validate_experiment(root, experiment_ref, results_ref)
        if recomputed is not None and report != recomputed:
            errors.append("acceptance report does not match the recomputed experiment result")
    validation_status = clean(report.get("validation_status")).lower()
    acceptance_status = clean(report.get("acceptance_status")).lower()
    if decision == "adopt":
        if validation_status != "pass":
            errors.append(f"schema v2 adopt requires validation_status=pass, got {validation_status or '<empty>'}")
        if acceptance_status != "eligible":
            errors.append(f"schema v2 adopt requires acceptance_status=eligible, got {acceptance_status or '<empty>'}")
        if report.get("execution_isolation_verified") is not True:
            errors.append("schema v2 adopt requires externally verified execution isolation")
        if report.get("adoption_eligible") is not True:
            errors.append("schema v2 adopt requires adoption_eligible=true from an independent acceptor")
    return errors, acceptance_status or "invalid"


def validate_chain(root: Path, chain_arg: str, *, legacy_audit: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    chain_path, path_error = resolve_project_file(root, chain_arg, label="evolution chain")
    if path_error or chain_path is None:
        return {"status": "fail", "errors": [path_error or "evolution chain is missing"]}
    relative = Path(rel(root, chain_path))
    if (
        len(relative.parts) != 5
        or relative.parts[:2] != (".agent-state", "runs")
        or relative.parts[3:] != ("harness-evolution", "evolution-chain.json")
    ):
        errors.append("evolution chain must live at .agent-state/runs/<run_id>/harness-evolution/evolution-chain.json")
    payload, load_error = load_json_object(chain_path, "evolution chain")
    if load_error or payload is None:
        return {"status": "fail", "errors": errors + [load_error or "invalid evolution chain"]}

    schema_version = payload.get("schema_version")
    required_fields = REQUIRED_FIELDS | (REQUIRED_V2_FIELDS if schema_version == 2 else set())
    missing = sorted(required_fields - set(payload))
    if missing:
        errors.append("missing required fields: " + ", ".join(missing))
    if schema_version not in {1, 2}:
        errors.append("schema_version must be 1 or 2")
    if payload.get("type") != "workflow-evolution-chain":
        errors.append("type must be workflow-evolution-chain")
    for key, expected in (
        ("derived_artifact", True),
        ("report_only", True),
        ("state_source", False),
        ("runner", False),
        ("automatic_apply", False),
    ):
        if payload.get(key) is not expected:
            errors.append(f"{key} must be {str(expected).lower()}")

    candidate_id = clean(payload.get("candidate_id"))
    component_id = clean(payload.get("component_id")).lower()
    decision = clean(payload.get("decision")).lower()
    candidate_ref = clean(payload.get("candidate_ref"))
    candidate_sha256 = clean(payload.get("candidate_sha256")).lower()
    adopted_state_ref = clean(payload.get("adopted_state_ref"))
    adopted_state_sha256 = clean(payload.get("adopted_state_sha256")).lower()
    rollback_target_ref = clean(payload.get("rollback_target_ref"))
    rollback_target_sha256 = clean(payload.get("rollback_target_sha256")).lower()
    if not CANDIDATE_ID_RE.fullmatch(candidate_id):
        errors.append(f"invalid candidate_id: {candidate_id or '<empty>'}")
    if component_id not in MECHANISM_IDS:
        errors.append(f"unknown component_id: {component_id or '<empty>'}")
    if decision not in DECISIONS:
        errors.append(f"decision must be one of: {', '.join(sorted(DECISIONS))}")
    if schema_version == 1 and decision == "adopt" and not legacy_audit:
        errors.append(
            "schema v1 adopt is provenance-only; use schema v2 acceptance evidence "
            "or --legacy-audit for an explicit historical audit"
        )
    if candidate_ref.lower() in PLACEHOLDERS:
        errors.append("candidate_ref is required")
    candidate_path, candidate_error = resolve_project_file(root, candidate_ref, label="candidate_ref")
    if candidate_error or candidate_path is None:
        errors.append(candidate_error or "candidate_ref is invalid")
    else:
        try:
            candidate_path.resolve().relative_to(chain_path.parent.resolve())
        except ValueError:
            errors.append("candidate_ref must stay under the evolution chain directory")
        actual_candidate_sha256, digest_error = candidate_file_sha256(root, candidate_ref)
        if digest_error or actual_candidate_sha256 is None:
            errors.append(digest_error or "candidate_ref digest unavailable")
        elif candidate_sha256 != actual_candidate_sha256:
            errors.append("candidate_sha256 does not match candidate_ref")
    if clean(payload.get("decision_ref")) != "progress.md#Workflow Evolution Decision":
        errors.append("decision_ref must be progress.md#Workflow Evolution Decision")
    if clean(payload.get("decision_evidence")).lower() in PLACEHOLDERS:
        errors.append("decision_evidence is required")
    if clean(payload.get("rollback_plan")).lower() in PLACEHOLDERS:
        errors.append("rollback_plan is required")
    if decision == "rollback":
        errors.extend(
            validate_rollback_bindings(
                root,
                chain_path=chain_path,
                candidate_id=candidate_id,
                component_id=component_id,
                candidate_ref=candidate_ref,
                candidate_sha256=candidate_sha256,
                adopted_state_ref=adopted_state_ref,
                adopted_state_sha256=adopted_state_sha256,
                rollback_target_ref=rollback_target_ref,
                rollback_target_sha256=rollback_target_sha256,
            )
        )

    run_groups: dict[str, tuple[str, list[dict[str, Any]]]] = {}
    for field, phase in (
        ("validation_runs", "validation"),
        ("pilot_runs", "pilot"),
        ("rollback_runs", "rollback-check"),
    ):
        refs = payload.get(field)
        if not isinstance(refs, list):
            errors.append(f"{field} must be a list")
            refs = []
        loaded: list[dict[str, Any]] = []
        for raw in refs:
            expected_candidate_ref = rollback_target_ref if phase == "rollback-check" else candidate_ref
            expected_candidate_sha256 = rollback_target_sha256 if phase == "rollback-check" else candidate_sha256
            run_errors, run_payload, _reference = validate_run_ref(
                root,
                raw,
                candidate_id=candidate_id,
                component_id=component_id,
                expected_phase=phase,
                candidate_ref=expected_candidate_ref,
                candidate_sha256=expected_candidate_sha256,
            )
            errors.extend(run_errors)
            if run_payload is not None:
                loaded.append(run_payload)
        run_groups[field] = (phase, loaded)

    validation_runs = payload.get("validation_runs") if isinstance(payload.get("validation_runs"), list) else []
    pilot_runs = payload.get("pilot_runs") if isinstance(payload.get("pilot_runs"), list) else []
    rollback_runs = payload.get("rollback_runs") if isinstance(payload.get("rollback_runs"), list) else []
    if decision == "adopt":
        if not validation_runs:
            errors.append("adopt requires at least one validation run")
        if not pilot_runs:
            errors.append("adopt requires at least one pilot run")
        for field in ("validation_runs", "pilot_runs"):
            if any(clean(item.get("status")).lower() not in {"pass", "passed"} or item.get("exit_code") != 0 for item in run_groups[field][1]):
                errors.append(f"adopt requires all {field} to pass")
    elif decision == "rollback":
        if not validation_runs or not pilot_runs:
            errors.append("rollback requires validation and pilot history")
        if not rollback_runs:
            errors.append("rollback requires at least one rollback-check run")
        for field in ("validation_runs", "pilot_runs"):
            if any(clean(item.get("status")).lower() not in {"pass", "passed"} or item.get("exit_code") != 0 for item in run_groups[field][1]):
                errors.append(f"rollback requires all {field} to pass")
        if any(clean(item.get("status")).lower() not in {"pass", "passed"} or item.get("exit_code") != 0 for item in run_groups["rollback_runs"][1]):
            errors.append("rollback requires rollback-check runs to pass")
    elif decision == "reject":
        if not validation_runs:
            errors.append("reject requires at least one validation run")
        elif not any(
            clean(item.get("status")).lower() in {"fail", "failed", "blocked"}
            and isinstance(item.get("exit_code"), int)
            and item.get("exit_code") != 0
            for item in run_groups["validation_runs"][1]
        ):
            errors.append("reject requires failed or blocked validation evidence")

    errors.extend(
        validate_progress_decision(
            root,
            candidate_id=candidate_id,
            component_id=component_id,
            decision=decision,
            chain_path=chain_path,
            decision_evidence=clean(payload.get("decision_evidence")),
            rollback_plan=clean(payload.get("rollback_plan")),
            candidate_sha256=candidate_sha256,
            adopted_state_ref=adopted_state_ref,
            adopted_state_sha256=adopted_state_sha256,
            rollback_target_ref=rollback_target_ref,
            rollback_target_sha256=rollback_target_sha256,
        )
    )
    errors.extend(
        validate_held_out_link(
            root,
            payload.get("held_out_manifest_ref"),
            candidate_id=candidate_id,
            component_id=component_id,
        )
    )
    acceptance_errors, acceptance_status = validate_acceptance_link(
        root,
        chain_path=chain_path,
        schema_version=schema_version if isinstance(schema_version, int) else 0,
        decision=decision,
        candidate_id=candidate_id,
        component_id=component_id,
        candidate_sha256=candidate_sha256,
        incumbent_ref=payload.get("incumbent_ref"),
        incumbent_sha256=payload.get("incumbent_sha256"),
        acceptance_report_ref=payload.get("acceptance_report_ref"),
        acceptance_report_sha256=payload.get("acceptance_report_sha256"),
    )
    errors.extend(acceptance_errors)
    audit_only = bool(schema_version == 1 and decision == "adopt" and legacy_audit)
    return {
        "schema_version": 1,
        "type": "workflow-evolution-validation",
        "status": "pass" if not errors else "fail",
        "report_only": True,
        "runner": False,
        "state_source": False,
        "automatic_apply": False,
        "decision_authority": False if audit_only else "progress.md",
        "chain": rel(root, chain_path),
        "candidate_id": candidate_id,
        "component_id": component_id,
        "decision": "audit-only" if audit_only else decision,
        "source_decision": decision,
        "legacy_audit": audit_only,
        "audit_only": audit_only,
        "current_adoption_eligible": False,
        "chain_schema_version": schema_version,
        "acceptance_status": acceptance_status,
        "errors": errors,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--chain", required=True)
    parser.add_argument(
        "--legacy-audit",
        action="store_true",
        help="Allow historical schema-v1 adopt chains to be audited without treating them as current adoption evidence.",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    payload = validate_chain(root, args.chain, legacy_audit=args.legacy_audit)
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status: {payload['status']}")
        print(f"decision: {payload['decision']}")
        print(f"acceptance_status: {payload['acceptance_status']}")
        print(f"current_adoption_eligible: {str(payload['current_adoption_eligible']).lower()}")
        print(f"decision_authority: {str(payload['decision_authority']).lower()}")
        for error in payload.get("errors", []):
            print(f"error: {error}")
    return 0 if payload["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
