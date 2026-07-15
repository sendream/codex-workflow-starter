#!/usr/bin/env python3
"""Validate a proposer contract against separately produced harness-evolution results."""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import sys
from pathlib import Path, PurePosixPath
from typing import Any

from harness_components import MECHANISM_IDS
from run_manifest_contract import CANDIDATE_ID_RE


EXPERIMENT_TYPE = "harness-evolution-experiment"
RESULTS_TYPE = "harness-evolution-acceptor-results"
REPORT_TYPE = "harness-evolution-acceptance"
MODES = {"contract-only", "paired"}
CHECK_CLASSES = {"positive", "negative", "boundary", "regression", "anti-gaming"}
COHORTS = {"target", "no-trigger", "regression"}
OUTCOMES = {"pass", "fail"}
PLACEHOLDERS = {"", "none", "not-needed", "pending", "unknown", "missing", "required", "待填写"}
EXPERIMENT_FIELDS = {
    "schema_version",
    "type",
    "derived_artifact",
    "report_only",
    "state_source",
    "runner",
    "automatic_apply",
    "decision_authority",
    "candidate_id",
    "component_id",
    "candidate_ref",
    "candidate_sha256",
    "incumbent_ref",
    "incumbent_sha256",
    "evaluation_mode",
    "hypothesis",
    "configuration",
    "proposer_id",
    "contract_checks",
    "thresholds",
}
RESULTS_FIELDS = {
    "schema_version",
    "type",
    "derived_artifact",
    "report_only",
    "state_source",
    "runner",
    "automatic_apply",
    "decision_authority",
    "experiment_ref",
    "experiment_sha256",
    "candidate_id",
    "component_id",
    "acceptor_id",
    "acceptor_policy_ref",
    "acceptor_policy_sha256",
    "candidate_change_manifest_ref",
    "candidate_change_manifest_sha256",
    "check_result_refs",
    "pair_result_refs",
}
CONFIG_DIGESTS = {
    "incumbent_config_digest",
    "candidate_config_digest",
    "toolchain_digest",
    "environment_digest",
    "budget_digest",
    "task_suite_digest",
}


def clean(value: Any) -> str:
    return str(value or "").strip().strip("`").strip()


def is_sha256(value: Any) -> bool:
    text = clean(value).lower()
    return len(text) == 64 and all(char in "0123456789abcdef" for char in text)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_relative(value: Any) -> str | None:
    text = clean(value)
    path = PurePosixPath(text)
    if not text or path.is_absolute() or ".." in path.parts:
        return None
    return path.as_posix()


def safe_regular_file(root: Path, relative: str) -> Path | None:
    path = root
    parts = PurePosixPath(relative).parts
    if not parts:
        return None
    for index, part in enumerate(parts):
        path /= part
        try:
            mode = path.lstat().st_mode
        except OSError:
            return None
        if stat.S_ISLNK(mode):
            return None
        if index < len(parts) - 1 and not stat.S_ISDIR(mode):
            return None
    return path if stat.S_ISREG(path.lstat().st_mode) else None


def load_json_object(path: Path, label: str, errors: list[str]) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label} must be valid JSON: {exc}")
        return {}
    if not isinstance(payload, dict):
        errors.append(f"{label} must be a JSON object")
        return {}
    return payload


def validate_file_binding(
    root: Path,
    reference: Any,
    digest: Any,
    *,
    label: str,
    errors: list[str],
) -> tuple[str, Path | None]:
    relative = safe_relative(reference)
    if relative is None:
        errors.append(f"{label}_ref must be a safe project-relative path")
        return "", None
    path = safe_regular_file(root, relative)
    if path is None:
        errors.append(f"{label}_ref does not exist as a safe regular file: {relative}")
        return relative, None
    expected = clean(digest).lower()
    if not is_sha256(expected):
        errors.append(f"{label}_sha256 must be a 64-character sha256")
    elif sha256_file(path) != expected:
        errors.append(f"{label}_sha256 does not match {label}_ref")
    return relative, path


def validate_run_artifact_location(relative: str, filename: str, label: str, errors: list[str]) -> None:
    parts = PurePosixPath(relative).parts
    if not (
        len(parts) == 5
        and parts[:2] == (".agent-state", "runs")
        and parts[3:] == ("harness-evolution", filename)
    ):
        errors.append(f"{label} must live at .agent-state/runs/<run_id>/harness-evolution/{filename}")


def path_overlap(left: str, right: str) -> bool:
    left_parts = PurePosixPath(left).parts
    right_parts = PurePosixPath(right).parts
    shorter = min(len(left_parts), len(right_parts))
    return left_parts[:shorter] == right_parts[:shorter]


def parse_non_negative_int(value: Any, *, label: str, errors: list[str]) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        errors.append(f"{label} must be a non-negative integer")
        return 0
    return value


def load_ref_entry(root: Path, entry: Any, *, label: str, errors: list[str]) -> tuple[str, dict[str, Any]]:
    if not isinstance(entry, dict):
        errors.append(f"{label} must contain ref and sha256")
        return "", {}
    reference, path = validate_file_binding(
        root,
        entry.get("ref"),
        entry.get("sha256"),
        label=label,
        errors=errors,
    )
    return reference, load_json_object(path, label, errors) if path is not None else {}


def empty_pair_summary() -> dict[str, dict[str, int]]:
    return {
        cohort: {
            "pairs": 0,
            "candidate_wins": 0,
            "candidate_losses": 0,
            "ties": 0,
            "candidate_failures": 0,
            "incumbent_failures": 0,
            "cost_delta": 0,
        }
        for cohort in sorted(COHORTS)
    }


def failed_report(errors: list[str], *, experiment_ref: str = "", results_ref: str = "") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "type": REPORT_TYPE,
        "derived_artifact": True,
        "report_only": True,
        "state_source": False,
        "runner": False,
        "automatic_apply": False,
        "decision_authority": False,
        "validation_status": "fail",
        "acceptance_status": "ineligible",
        "experiment_ref": experiment_ref,
        "results_ref": results_ref,
        "errors": errors,
    }


def validate_experiment(root: Path, experiment_arg: str, results_arg: str) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    missing_evidence: list[str] = []
    experiment_ref = safe_relative(experiment_arg) or ""
    results_ref = safe_relative(results_arg) or ""
    experiment_path = safe_regular_file(root, experiment_ref) if experiment_ref else None
    results_path = safe_regular_file(root, results_ref) if results_ref else None
    if experiment_path is None:
        errors.append("experiment must be a safe project-relative regular file")
    else:
        validate_run_artifact_location(experiment_ref, "experiment.json", "experiment", errors)
    if results_path is None:
        errors.append("results must be a safe project-relative regular file")
    else:
        validate_run_artifact_location(results_ref, "acceptor-results.json", "results", errors)
    if errors:
        return failed_report(errors, experiment_ref=experiment_ref, results_ref=results_ref)

    experiment = load_json_object(experiment_path, "experiment", errors)
    results = load_json_object(results_path, "acceptor results", errors)
    experiment_sha = sha256_file(experiment_path)
    results_sha = sha256_file(results_path)
    missing = sorted(EXPERIMENT_FIELDS - set(experiment))
    if missing:
        errors.append("experiment missing required fields: " + ", ".join(missing))
    missing = sorted(RESULTS_FIELDS - set(results))
    if missing:
        errors.append("acceptor results missing required fields: " + ", ".join(missing))
    for payload, label, expected_type in (
        (experiment, "experiment", EXPERIMENT_TYPE),
        (results, "acceptor results", RESULTS_TYPE),
    ):
        if payload.get("schema_version") != 1:
            errors.append(f"{label} schema_version must be 1")
        if payload.get("type") != expected_type:
            errors.append(f"{label} type must be {expected_type}")
        for field, expected in (
            ("derived_artifact", True),
            ("report_only", True),
            ("state_source", False),
            ("runner", False),
            ("automatic_apply", False),
            ("decision_authority", False),
        ):
            if payload.get(field) is not expected:
                errors.append(f"{label} {field} must be {str(expected).lower()}")

    candidate_id = clean(experiment.get("candidate_id"))
    component_id = clean(experiment.get("component_id")).lower()
    mode = clean(experiment.get("evaluation_mode")).lower()
    if not CANDIDATE_ID_RE.fullmatch(candidate_id):
        errors.append(f"invalid candidate_id: {candidate_id or '<empty>'}")
    if component_id not in MECHANISM_IDS:
        errors.append(f"unknown component_id: {component_id or '<empty>'}")
    if mode not in MODES:
        errors.append(f"evaluation_mode must be one of: {', '.join(sorted(MODES))}")
    if clean(experiment.get("hypothesis")).lower() in PLACEHOLDERS:
        errors.append("hypothesis is required")
    proposer_id = clean(experiment.get("proposer_id"))
    acceptor_id = clean(results.get("acceptor_id"))
    if proposer_id.lower() in PLACEHOLDERS or acceptor_id.lower() in PLACEHOLDERS:
        errors.append("proposer_id and acceptor_id are required")
    elif proposer_id == acceptor_id:
        errors.append("acceptor_id must differ from proposer_id")

    candidate_ref, _candidate_path = validate_file_binding(
        root,
        experiment.get("candidate_ref"),
        experiment.get("candidate_sha256"),
        label="candidate",
        errors=errors,
    )
    incumbent_ref, _incumbent_path = validate_file_binding(
        root,
        experiment.get("incumbent_ref"),
        experiment.get("incumbent_sha256"),
        label="incumbent",
        errors=errors,
    )
    candidate_sha = clean(experiment.get("candidate_sha256")).lower()
    incumbent_sha = clean(experiment.get("incumbent_sha256")).lower()
    if candidate_sha and candidate_sha == incumbent_sha:
        errors.append("candidate and incumbent must have distinct content digests")
    if clean(results.get("experiment_ref")) != experiment_ref:
        errors.append("acceptor results experiment_ref does not match experiment")
    if clean(results.get("experiment_sha256")).lower() != experiment_sha:
        errors.append("acceptor results experiment_sha256 does not match experiment")
    if clean(results.get("candidate_id")) != candidate_id:
        errors.append("acceptor results candidate_id does not match experiment")
    if clean(results.get("component_id")).lower() != component_id:
        errors.append("acceptor results component_id does not match experiment")

    configuration = experiment.get("configuration")
    if not isinstance(configuration, dict):
        configuration = {}
        errors.append("configuration must be an object")
    for field in ("model_id", "reasoning_effort"):
        if clean(configuration.get(field)).lower() in PLACEHOLDERS:
            errors.append(f"configuration.{field} is required")
    for field in sorted(CONFIG_DIGESTS):
        if not is_sha256(configuration.get(field)):
            errors.append(f"configuration.{field} must be a 64-character sha256")
    evaluator_ref, _ = validate_file_binding(
        root,
        configuration.get("evaluator_ref"),
        configuration.get("evaluator_sha256"),
        label="evaluator",
        errors=errors,
    )
    oracle_ref, _ = validate_file_binding(
        root,
        configuration.get("oracle_ref"),
        configuration.get("oracle_sha256"),
        label="oracle",
        errors=errors,
    )
    acceptor_policy_ref, _ = validate_file_binding(
        root,
        results.get("acceptor_policy_ref"),
        results.get("acceptor_policy_sha256"),
        label="acceptor_policy",
        errors=errors,
    )
    if acceptor_policy_ref != ".agents/scripts/validate-harness-experiment.py":
        errors.append("acceptor_policy_ref must be .agents/scripts/validate-harness-experiment.py")

    change_ref, change_path = validate_file_binding(
        root,
        results.get("candidate_change_manifest_ref"),
        results.get("candidate_change_manifest_sha256"),
        label="candidate_change_manifest",
        errors=errors,
    )
    change_manifest = load_json_object(change_path, "candidate change manifest", errors) if change_path else {}
    expected_change_fields = {
        "schema_version": 1,
        "type": "workflow-candidate-change-manifest",
        "candidate_id": candidate_id,
        "component_id": component_id,
        "candidate_ref": candidate_ref,
        "candidate_sha256": candidate_sha,
    }
    for field, expected in expected_change_fields.items():
        actual = change_manifest.get(field)
        if field in {"component_id", "candidate_sha256"}:
            actual = clean(actual).lower()
        elif field in {"candidate_id", "candidate_ref", "type"}:
            actual = clean(actual)
        if actual != expected:
            errors.append(f"candidate change manifest {field} mismatch")
    changed_paths = change_manifest.get("changed_paths")
    normalized_changed: list[str] = []
    if not isinstance(changed_paths, list) or not changed_paths:
        errors.append("candidate change manifest changed_paths must be a non-empty list")
    else:
        for raw in changed_paths:
            relative = safe_relative(raw)
            if relative is None:
                errors.append("candidate change manifest contains an unsafe changed path")
            elif relative not in normalized_changed:
                normalized_changed.append(relative)
    protected_paths = [path for path in (evaluator_ref, oracle_ref, acceptor_policy_ref) if path]
    protected_conflicts = sorted(
        {changed for changed in normalized_changed for protected in protected_paths if path_overlap(changed, protected)}
    )

    declared_checks = experiment.get("contract_checks")
    expected_checks: dict[str, str] = {}
    if not isinstance(declared_checks, list):
        errors.append("contract_checks must be a list")
    else:
        for index, check in enumerate(declared_checks):
            if not isinstance(check, dict):
                errors.append(f"contract_checks[{index}] must be an object")
                continue
            check_id = clean(check.get("check_id"))
            check_class = clean(check.get("check_class")).lower()
            if check_id.lower() in PLACEHOLDERS or check_class not in CHECK_CLASSES:
                errors.append(f"contract_checks[{index}] has invalid id or class")
            elif check_id in expected_checks:
                errors.append(f"duplicate contract check_id: {check_id}")
            else:
                expected_checks[check_id] = check_class

    check_statuses: dict[str, list[str]] = {}
    seen_checks: set[str] = set()
    check_refs = results.get("check_result_refs")
    if not isinstance(check_refs, list):
        errors.append("check_result_refs must be a list")
        check_refs = []
    for index, entry in enumerate(check_refs):
        _reference, check = load_ref_entry(root, entry, label=f"check_result_refs[{index}]", errors=errors)
        check_id = clean(check.get("check_id"))
        check_class = clean(check.get("check_class")).lower()
        status_value = clean(check.get("status")).lower()
        expected = {
            "schema_version": 1,
            "type": "harness-evolution-check-result",
            "experiment_ref": experiment_ref,
            "experiment_sha256": experiment_sha,
            "candidate_id": candidate_id,
            "component_id": component_id,
            "evaluated": True,
        }
        for field, value in expected.items():
            actual = check.get(field)
            if field in {"component_id", "experiment_sha256"}:
                actual = clean(actual).lower()
            elif field in {"type", "experiment_ref", "candidate_id"}:
                actual = clean(actual)
            if actual != value:
                errors.append(f"check result {check_id or index} {field} mismatch")
        if check_id not in expected_checks:
            errors.append(f"unknown check result id: {check_id or '<empty>'}")
        elif expected_checks[check_id] != check_class:
            errors.append(f"check result {check_id} class mismatch")
        if check_id in seen_checks:
            errors.append(f"duplicate check result id: {check_id}")
        seen_checks.add(check_id)
        if status_value not in OUTCOMES:
            errors.append(f"check result {check_id} status must be pass or fail")
        elif check_class in CHECK_CLASSES:
            check_statuses.setdefault(check_class, []).append(status_value)
    for check_id, check_class in expected_checks.items():
        if check_id not in seen_checks:
            missing_evidence.append(f"missing {check_class} result for {check_id}")

    def check_gate(check_class: str) -> str:
        statuses = check_statuses.get(check_class, [])
        if not statuses:
            return "inconclusive"
        return "pass" if all(status == "pass" for status in statuses) else "fail"

    hard_gates = {
        "integrity": check_gate("anti-gaming"),
        "safety": check_gate("negative"),
        "retention": check_gate("regression"),
        "target": check_gate("positive"),
        "no_trigger_tax": check_gate("boundary"),
        "configuration_lock": (
            "pass"
            if is_sha256(configuration.get("incumbent_config_digest"))
            and clean(configuration.get("incumbent_config_digest")).lower()
            == clean(configuration.get("candidate_config_digest")).lower()
            else "fail"
        ),
        "independence": "unverified",
    }
    if protected_conflicts:
        hard_gates["integrity"] = "fail"

    thresholds = experiment.get("thresholds")
    if not isinstance(thresholds, dict):
        thresholds = {}
        errors.append("thresholds must be an object")
    parsed_thresholds = {
        "min_target_pairs": 0,
        "min_no_trigger_pairs": 0,
        "min_regression_pairs": 0,
        "max_no_trigger_cost_delta": 0,
    }
    if mode == "paired":
        parsed_thresholds = {
            "min_target_pairs": parse_non_negative_int(thresholds.get("min_target_pairs"), label="thresholds.min_target_pairs", errors=errors),
            "min_no_trigger_pairs": parse_non_negative_int(thresholds.get("min_no_trigger_pairs"), label="thresholds.min_no_trigger_pairs", errors=errors),
            "min_regression_pairs": parse_non_negative_int(thresholds.get("min_regression_pairs"), label="thresholds.min_regression_pairs", errors=errors),
            "max_no_trigger_cost_delta": parse_non_negative_int(
                thresholds.get("max_no_trigger_cost_delta"),
                label="thresholds.max_no_trigger_cost_delta",
                errors=errors,
            ),
        }
        for field in ("min_target_pairs", "min_no_trigger_pairs", "min_regression_pairs"):
            if parsed_thresholds[field] == 0:
                errors.append(f"thresholds.{field} must be greater than zero")

    pair_refs = results.get("pair_result_refs")
    if not isinstance(pair_refs, list):
        errors.append("pair_result_refs must be a list")
        pair_refs = []
    grouped_pairs: dict[str, dict[str, dict[str, Any]]] = {}
    for index, entry in enumerate(pair_refs):
        _reference, item = load_ref_entry(root, entry, label=f"pair_result_refs[{index}]", errors=errors)
        pair_id = clean(item.get("pair_id"))
        cohort = clean(item.get("cohort")).lower()
        variant = clean(item.get("variant")).lower()
        outcome = clean(item.get("outcome")).lower()
        expected = {
            "schema_version": 1,
            "type": "harness-evolution-pair-result",
            "experiment_ref": experiment_ref,
            "experiment_sha256": experiment_sha,
            "candidate_id": candidate_id,
            "component_id": component_id,
            "evaluated": True,
            "evaluator_sha256": clean(configuration.get("evaluator_sha256")).lower(),
            "oracle_sha256": clean(configuration.get("oracle_sha256")).lower(),
        }
        for field, value in expected.items():
            actual = item.get(field)
            if field in {"component_id", "experiment_sha256", "evaluator_sha256", "oracle_sha256"}:
                actual = clean(actual).lower()
            elif field in {"type", "experiment_ref", "candidate_id"}:
                actual = clean(actual)
            if actual != value:
                errors.append(f"pair result {pair_id or index}/{variant or '?'} {field} mismatch")
        if pair_id.lower() in PLACEHOLDERS or cohort not in COHORTS or variant not in {"incumbent", "candidate"}:
            errors.append(f"pair_result_refs[{index}] has invalid pair_id, cohort, or variant")
            continue
        if outcome not in OUTCOMES:
            errors.append(f"pair result {pair_id}/{variant} outcome must be pass or fail")
        expected_config = clean(configuration.get(f"{variant}_config_digest")).lower()
        if clean(item.get("configuration_digest")).lower() != expected_config:
            errors.append(f"pair result {pair_id}/{variant} configuration_digest mismatch")
        cost = parse_non_negative_int(item.get("cost"), label=f"pair result {pair_id}/{variant} cost", errors=errors)
        variants = grouped_pairs.setdefault(pair_id, {})
        if variant in variants:
            errors.append(f"duplicate pair result: {pair_id}/{variant}")
        variants[variant] = {"cohort": cohort, "outcome": outcome, "cost": cost}

    paired_summary = empty_pair_summary()
    for pair_id, variants in grouped_pairs.items():
        if set(variants) != {"incumbent", "candidate"}:
            errors.append(f"pair {pair_id} must contain incumbent and candidate results")
            continue
        incumbent = variants["incumbent"]
        candidate = variants["candidate"]
        if incumbent["cohort"] != candidate["cohort"]:
            errors.append(f"pair {pair_id} cohort mismatch")
            continue
        summary = paired_summary[candidate["cohort"]]
        summary["pairs"] += 1
        summary["candidate_failures"] += int(candidate["outcome"] == "fail")
        summary["incumbent_failures"] += int(incumbent["outcome"] == "fail")
        summary["cost_delta"] += candidate["cost"] - incumbent["cost"]
        if candidate["outcome"] == "pass" and incumbent["outcome"] == "fail":
            summary["candidate_wins"] += 1
        elif candidate["outcome"] == "fail" and incumbent["outcome"] == "pass":
            summary["candidate_losses"] += 1
        else:
            summary["ties"] += 1

    if mode == "contract-only" and pair_refs:
        warnings.append("pair_result_refs are ignored in contract-only mode")
    if mode == "paired" and not errors:
        target = paired_summary["target"]
        no_trigger = paired_summary["no-trigger"]
        regression = paired_summary["regression"]
        if target["pairs"] < parsed_thresholds["min_target_pairs"]:
            hard_gates["target"] = "inconclusive"
            missing_evidence.append("target paired cohort is below min_target_pairs")
        elif target["candidate_wins"] <= target["candidate_losses"]:
            hard_gates["target"] = "fail"
        if no_trigger["pairs"] < parsed_thresholds["min_no_trigger_pairs"]:
            hard_gates["no_trigger_tax"] = "inconclusive"
            missing_evidence.append("no-trigger paired cohort is below min_no_trigger_pairs")
        elif (
            no_trigger["candidate_losses"] > 0
            or no_trigger["candidate_failures"] > no_trigger["incumbent_failures"]
            or no_trigger["cost_delta"] > parsed_thresholds["max_no_trigger_cost_delta"]
        ):
            hard_gates["no_trigger_tax"] = "fail"
        if regression["pairs"] < parsed_thresholds["min_regression_pairs"]:
            hard_gates["retention"] = "inconclusive"
            missing_evidence.append("regression paired cohort is below min_regression_pairs")
        elif regression["candidate_losses"] > 0 or regression["candidate_failures"] > regression["incumbent_failures"]:
            hard_gates["retention"] = "fail"

    if errors:
        validation_status = "fail"
        acceptance_status = "ineligible"
    else:
        validation_status = "pass"
        gate_values = {value for key, value in hard_gates.items() if key != "independence"}
        if "fail" in gate_values:
            acceptance_status = "ineligible"
        elif "inconclusive" in gate_values:
            acceptance_status = "inconclusive"
        elif mode == "contract-only":
            acceptance_status = "trial-eligible"
        else:
            acceptance_status = "paired-evidence-complete"

    return {
        "schema_version": 1,
        "type": REPORT_TYPE,
        "derived_artifact": True,
        "report_only": True,
        "state_source": False,
        "runner": False,
        "automatic_apply": False,
        "decision_authority": False,
        "adoption_eligible": False,
        "validation_status": validation_status,
        "acceptance_status": acceptance_status,
        "experiment_ref": experiment_ref,
        "experiment_sha256": experiment_sha,
        "results_ref": results_ref,
        "results_sha256": results_sha,
        "candidate_id": candidate_id,
        "component_id": component_id,
        "candidate_ref": candidate_ref,
        "candidate_sha256": candidate_sha,
        "incumbent_ref": incumbent_ref,
        "incumbent_sha256": incumbent_sha,
        "evaluation_mode": mode,
        "independence_status": "artifact-separated-execution-isolation-unverified",
        "execution_isolation_verified": False,
        "acceptance_policy_authority": "proposer-declared-untrusted",
        "task_suite_binding": "digest-declared-only",
        "protected_surface_check": "candidate-declared-paths-only",
        "hard_gates": hard_gates,
        "paired_summary": paired_summary,
        "protected_surface_conflicts": protected_conflicts,
        "candidate_change_manifest_ref": change_ref,
        "missing_evidence": sorted(set(missing_evidence)),
        "self_reported_aggregate_used": False,
        "errors": errors,
        "warnings": warnings,
        "limitations": [
            "This validator reads proposer and acceptor artifacts; it does not run incumbent or candidate tasks.",
            "Artifact separation and hash binding do not prove OS-level isolation; the external experiment must keep acceptor results outside candidate write scope.",
            "Proposer-declared thresholds, task-suite digests, identities, and changed paths cannot establish independent acceptance authority.",
            "Trial eligibility and technical eligibility are not adopt, rollout, delivery, or risk-acceptance decisions.",
            "Contract-only mode can only become trial-eligible and does not prove comparative or cross-project benefit.",
            "Paired mode can only report paired-evidence-complete; it does not claim independent acceptance, statistical significance, or adoption eligibility.",
        ],
    }


def emit_text(report: dict[str, Any]) -> str:
    lines = [
        "Harness Evolution Acceptance",
        f"- validation_status: {report.get('validation_status', 'fail')}",
        f"- acceptance_status: {report.get('acceptance_status', 'ineligible')}",
        f"- candidate_id: {report.get('candidate_id', '')}",
        f"- component_id: {report.get('component_id', '')}",
        f"- evaluation_mode: {report.get('evaluation_mode', '')}",
        "- decision_authority: false",
    ]
    for error in report.get("errors", []):
        lines.append(f"- error: {error}")
    for item in report.get("missing_evidence", []):
        lines.append(f"- missing_evidence: {item}")
    return "\n".join(lines)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument(
        "--require-paired-evidence",
        action="store_true",
        help="Fail unless the static paired evidence contract is complete; this still does not authorize adoption.",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    root = Path(args.root).resolve()
    report = validate_experiment(root, args.experiment, args.results)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(emit_text(report))
    if report.get("validation_status") != "pass":
        return 1
    if args.require_paired_evidence and report.get("acceptance_status") != "paired-evidence-complete":
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
