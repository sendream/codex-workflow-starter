"""Finite producer-side global-M0 profile, review and result contracts."""

from __future__ import annotations

import re
from typing import Mapping

from shared.canonical import digest_value


G10 = "ghb-calibration-v2-g10"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
REQUIRED_TASK_IDS = (
    "K-O01", "K-O02", "K-O03", "K-O04",
    "K-C01", "K-C02", "K-C03", "K-C04",
)
REQUIRED_COMPONENT_IDS = (
    "task-arm-oracle-contracts", "sandbox-runtime-closure",
    "fresh-executor-isolation", "source-binding", "runtime-binding",
    "schema-family", "predicate-registry", "trial-crosswalk",
    "evidence-manifest", "evaluator-a", "verifier-b",
    "evaluator-verifier-independence", "mutation-rejection",
    "outcome-inclusion", "replacement-policy", "phase1a-report",
    "attestation-closure",
)
_PROFILE_FIELDS = frozenset(
    {"profile_type", "profile_version", "suite_generation",
     "required_task_ids", "required_component_ids"}
)
_REVIEW_FIELDS = frozenset(
    {
        "record_type", "suite_generation", "review_scope",
        "global_m0_review_profile_digest", "covered_task_ids",
        "covered_component_ids", "instrument_policy_digest", "verdict",
        "unresolved_findings", "suite_manifest_digest",
        "reviewed_source_bundle_digest", "reviewed_generation_index_digest",
        "reviewed_verified_closure_digest", "reviewed_pre_i2_result_digest",
        "reviewed_phase1a_report_digest", "reviewed_evidence_manifest_digest",
        "reviewed_handoff_manifest_digest", "reviewed_handoff_archive_digest",
        "record_digest",
    }
)
_RESULT_FIELDS = frozenset(
    {
        "record_type", "schema_version", "suite_generation",
        "local_required_gates_passed", "global_m0_independent_established",
        "attestation_allowed", "phase1b_ready", "review_record_digest",
    }
)


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ValueError(f"{label} must be a sha256 digest")
    return value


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


def digest_without_record(value: Mapping[str, object]) -> str:
    body = {key: item for key, item in value.items() if key != "record_digest"}
    return digest_value(body)


def validate_review_record(value: object) -> bool:
    if not isinstance(value, Mapping):
        raise ValueError("global-M0 review must be an object")
    missing = sorted(_REVIEW_FIELDS - set(value))
    extra = sorted(set(value) - _REVIEW_FIELDS)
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
        raise ValueError("global-M0 review coverage or verdict is invalid")
    for field in (
        "instrument_policy_digest", "suite_manifest_digest",
        "reviewed_source_bundle_digest", "reviewed_generation_index_digest",
        "reviewed_verified_closure_digest", "reviewed_pre_i2_result_digest",
        "reviewed_phase1a_report_digest", "reviewed_evidence_manifest_digest",
        "reviewed_handoff_manifest_digest", "reviewed_handoff_archive_digest",
        "record_digest",
    ):
        _require_digest(value[field], f"review.{field}")
    if value["record_digest"] != digest_without_record(value):
        raise ValueError("global-M0 review digest mismatch")
    return True


def build_g10_result(
    *,
    local_required_gates_passed: bool,
    global_m0_independent_established: bool,
    attestation_allowed: bool,
    phase1b_ready: bool,
    review_digest: str | None,
) -> dict[str, object]:
    if review_digest is not None:
        _require_digest(review_digest, "review_digest")
    return {
        "record_type": "verified_generation_result",
        "schema_version": 3,
        "suite_generation": G10,
        "local_required_gates_passed": local_required_gates_passed,
        "global_m0_independent_established": global_m0_independent_established,
        "attestation_allowed": attestation_allowed,
        "phase1b_ready": phase1b_ready,
        "review_record_digest": review_digest,
    }


def validate_g10_result(value: object) -> bool:
    if not isinstance(value, Mapping):
        raise ValueError("g10 result must be an object")
    missing = sorted(_RESULT_FIELDS - set(value))
    extra = sorted(set(value) - _RESULT_FIELDS)
    if missing or extra:
        raise ValueError(f"g10 result fields drifted: {missing} {extra}")
    if (
        value["record_type"] != "verified_generation_result"
        or value["schema_version"] != 3
        or value["suite_generation"] != G10
        or type(value["local_required_gates_passed"]) is not bool
        or type(value["global_m0_independent_established"]) is not bool
        or type(value["attestation_allowed"]) is not bool
        or type(value["phase1b_ready"]) is not bool
    ):
        raise ValueError("g10 result literals are invalid")
    if value["review_record_digest"] is not None:
        _require_digest(value["review_record_digest"], "review_record_digest")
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
        raise ValueError("global-M0 result has an impossible positive state")
    return True


def analyze_raw_inclusion(raw: Mapping[str, object]) -> dict[str, str]:
    required = {
        "execution_validity", "outcome_validity",
        "trajectory_evidence_validity", "candidate_caused",
        "replacement_requested",
    }
    if set(raw) != required:
        raise ValueError("raw inclusion facts are not exact")
    if raw["candidate_caused"] is True and raw["replacement_requested"] is True:
        raise ValueError("candidate-caused failure cannot be replaced")
    if raw["outcome_validity"] != "valid":
        outcome = "excluded"
    elif raw["replacement_requested"] is True:
        outcome = "replacement"
    else:
        outcome = "primary"
    trajectory = (
        "primary"
        if raw["trajectory_evidence_validity"] == "complete"
        else "excluded"
    )
    return {"outcome_inclusion": outcome, "trajectory_inclusion": trajectory}


def evaluate_global_m0_gate(
    *,
    pre_i2_result: Mapping[str, object],
    review_record: Mapping[str, object],
    total_slots: int,
    mutation_vectors: int,
    candidate_negative_replacement_count: int,
) -> dict[str, object]:
    """Evaluate the finite pre-attestation conjunction from held summaries."""

    validate_g10_result(pre_i2_result)
    validate_review_record(review_record)
    if (
        pre_i2_result["global_m0_independent_established"]
        or pre_i2_result["attestation_allowed"]
        or pre_i2_result["phase1b_ready"]
        or not pre_i2_result["local_required_gates_passed"]
        or total_slots != 167
        or mutation_vectors != 95
        or candidate_negative_replacement_count != 0
    ):
        return build_g10_result(
            local_required_gates_passed=bool(
                pre_i2_result["local_required_gates_passed"]
            ),
            global_m0_independent_established=False,
            attestation_allowed=False,
            phase1b_ready=False,
            review_digest=None,
        )
    return build_g10_result(
        local_required_gates_passed=True,
        global_m0_independent_established=True,
        attestation_allowed=True,
        phase1b_ready=False,
        review_digest=str(review_record["record_digest"]),
    )


__all__ = [
    "G10", "REQUIRED_TASK_IDS", "REQUIRED_COMPONENT_IDS",
    "build_review_profile", "review_profile_digest", "digest_without_record",
    "validate_review_record", "build_g10_result", "validate_g10_result",
    "analyze_raw_inclusion",
    "evaluate_global_m0_gate",
]
