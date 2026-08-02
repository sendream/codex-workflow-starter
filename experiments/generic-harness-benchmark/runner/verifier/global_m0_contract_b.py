"""Independent verifier-side copy of the finite g10 global-M0 contract."""

from __future__ import annotations

import re
from typing import Mapping

from shared.canonical import digest_value


G10 = "ghb-calibration-v2-g10"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
REQUIRED_TASK_IDS = ("K-O01", "K-O02", "K-O03", "K-O04", "K-C01", "K-C02", "K-C03", "K-C04")
REQUIRED_COMPONENT_IDS = (
    "task-arm-oracle-contracts", "sandbox-runtime-closure", "fresh-executor-isolation",
    "source-binding", "runtime-binding", "schema-family", "predicate-registry",
    "trial-crosswalk", "evidence-manifest", "evaluator-a", "verifier-b",
    "evaluator-verifier-independence", "mutation-rejection", "outcome-inclusion",
    "replacement-policy", "phase1a-report", "attestation-closure",
)
_FIELDS = frozenset({
    "record_type", "suite_generation", "review_scope", "global_m0_review_profile_digest",
    "covered_task_ids", "covered_component_ids", "instrument_policy_digest", "verdict",
    "unresolved_findings", "suite_manifest_digest", "reviewed_source_bundle_digest",
    "reviewed_generation_index_digest", "reviewed_verified_closure_digest",
    "reviewed_pre_i2_result_digest", "reviewed_phase1a_report_digest",
    "reviewed_evidence_manifest_digest", "reviewed_handoff_manifest_digest",
    "reviewed_handoff_archive_digest", "record_digest",
})
_RESULT_FIELDS = frozenset({
    "record_type", "schema_version", "suite_generation", "local_required_gates_passed",
    "global_m0_independent_established", "attestation_allowed", "phase1b_ready",
    "review_record_digest",
})


def _digest(value: object, label: str) -> None:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ValueError(f"{label} is not a sha256 digest")


def build_review_profile() -> dict[str, object]:
    return {
        "profile_type": "global_m0_review_profile",
        "profile_version": 1,
        "suite_generation": G10,
        "required_task_ids": list(REQUIRED_TASK_IDS),
        "required_component_ids": list(REQUIRED_COMPONENT_IDS),
    }


def review_profile_digest() -> str:
    return digest_value(build_review_profile())


def validate_review_record(value: object) -> bool:
    if not isinstance(value, Mapping):
        raise ValueError("global-M0 review is not an object")
    missing = sorted(_FIELDS - set(value))
    extra = sorted(set(value) - _FIELDS)
    if missing or extra:
        raise ValueError(f"global-M0 review fields drifted: {missing} {extra}")
    if (
        value["record_type"] != "calibration_i2_review"
        or value["suite_generation"] != G10
        or value["review_scope"] != "global_m0"
        or value["global_m0_review_profile_digest"] != review_profile_digest()
        or value["covered_task_ids"] != list(REQUIRED_TASK_IDS)
        or value["covered_component_ids"] != list(REQUIRED_COMPONENT_IDS)
        or value["verdict"] != "pass"
        or value["unresolved_findings"] != []
    ):
        raise ValueError("global-M0 review coverage is invalid")
    for field in _FIELDS - {
        "record_type", "suite_generation", "review_scope",
        "global_m0_review_profile_digest", "covered_task_ids",
        "covered_component_ids", "verdict", "unresolved_findings",
    }:
        _digest(value[field], f"review.{field}")
    body = {key: item for key, item in value.items() if key != "record_digest"}
    if value["record_digest"] != digest_value(body):
        raise ValueError("global-M0 review digest mismatch")
    return True


def validate_g10_result(value: object) -> bool:
    if not isinstance(value, Mapping):
        raise ValueError("g10 result is not an object")
    missing = sorted(_RESULT_FIELDS - set(value))
    extra = sorted(set(value) - _RESULT_FIELDS)
    if missing or extra:
        raise ValueError(f"g10 result fields drifted: {missing} {extra}")
    if (
        value["record_type"] != "verified_generation_result"
        or value["schema_version"] != 3
        or value["suite_generation"] != G10
        or any(type(value[field]) is not bool for field in (
            "local_required_gates_passed", "global_m0_independent_established",
            "attestation_allowed", "phase1b_ready",
        ))
    ):
        raise ValueError("g10 result literals are invalid")
    if value["review_record_digest"] is not None:
        _digest(value["review_record_digest"], "review_record_digest")
    if not value["global_m0_independent_established"] and (
        value["attestation_allowed"] or value["phase1b_ready"]
    ):
        raise ValueError("g10 result grants capability before global M0")
    if value["global_m0_independent_established"] and (
        not value["local_required_gates_passed"]
        or not value["attestation_allowed"]
        or value["phase1b_ready"]
        or value["review_record_digest"] is None
    ):
        raise ValueError("g10 result positive state is impossible")
    return True


def analyze_raw_inclusion(raw: Mapping[str, object]) -> dict[str, str]:
    if set(raw) != {
        "execution_validity", "outcome_validity", "trajectory_evidence_validity",
        "candidate_caused", "replacement_requested",
    }:
        raise ValueError("raw inclusion facts are not exact")
    if raw["candidate_caused"] is True and raw["replacement_requested"] is True:
        raise ValueError("candidate-caused failure cannot be replacement")
    return {
        "outcome_inclusion": (
            "excluded" if raw["outcome_validity"] != "valid"
            else "replacement" if raw["replacement_requested"] is True
            else "primary"
        ),
        "trajectory_inclusion": (
            "primary" if raw["trajectory_evidence_validity"] == "complete"
            else "excluded"
        ),
    }


def evaluate_global_m0_gate(
    *,
    pre_i2_result: Mapping[str, object],
    review_record: Mapping[str, object],
    total_slots: int,
    mutation_vectors: int,
    candidate_negative_replacement_count: int,
) -> dict[str, object]:
    validate_g10_result(pre_i2_result)
    validate_review_record(review_record)
    positive = (
        pre_i2_result["local_required_gates_passed"] is True
        and pre_i2_result["global_m0_independent_established"] is False
        and pre_i2_result["attestation_allowed"] is False
        and pre_i2_result["phase1b_ready"] is False
        and total_slots == 167
        and mutation_vectors == 95
        and candidate_negative_replacement_count == 0
    )
    return {
        "record_type": "verified_generation_result",
        "schema_version": 3,
        "suite_generation": G10,
        "local_required_gates_passed": pre_i2_result["local_required_gates_passed"],
        "global_m0_independent_established": positive,
        "attestation_allowed": positive,
        "phase1b_ready": False,
        "review_record_digest": (
            review_record["record_digest"] if positive else None
        ),
    }


__all__ = ["G10", "REQUIRED_TASK_IDS", "REQUIRED_COMPONENT_IDS", "build_review_profile", "review_profile_digest", "validate_review_record", "validate_g10_result", "analyze_raw_inclusion"]
