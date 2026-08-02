"""Read-only Stage D authorization boundary for the g10 successor."""

from __future__ import annotations

import re
from typing import Mapping


G10 = "ghb-calibration-v2-g10"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_REVIEW_FIELDS = frozenset(
    {
        "record_type", "suite_generation", "verdict", "unresolved_findings",
        "global_m0_independent_established", "attestation_allowed",
        "phase1b_ready", "review_digest", "attestation_digest",
        "verified_result_digest", "reviewer_identity",
    }
)
_MANIFEST_FIELDS = frozenset(
    {
        "record_type", "manifest_version", "suite_generation", "review_digest",
        "attestation_digest", "verified_result_digest", "model_digest",
        "endpoint_digest", "configuration_digest", "provider_epoch",
        "resource_contract_digest", "trial_cap",
    }
)


class Phase1BAuthorizationError(ValueError):
    """The read-only Phase 1B authorization contract is invalid."""


def _exact(value: Mapping[str, object], fields: frozenset[str], label: str) -> None:
    missing = sorted(fields - set(value))
    extra = sorted(set(value) - fields)
    if missing or extra:
        raise Phase1BAuthorizationError(
            f"{label} fields drifted: missing={missing}, extra={extra}"
        )


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise Phase1BAuthorizationError(f"{label} is not a sha256 digest")
    return value


def _review(value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise Phase1BAuthorizationError("Stage C review is required")
    _exact(value, _REVIEW_FIELDS, "Stage C review")
    if (
        value["record_type"] != "stage_c_global_m0_review"
        or value["suite_generation"] != G10
        or value["verdict"] != "PASS"
        or value["unresolved_findings"] != []
        or value["global_m0_independent_established"] is not True
        or value["attestation_allowed"] is not True
        or value["phase1b_ready"] is not False
        or not isinstance(value["reviewer_identity"], str)
        or not value["reviewer_identity"]
    ):
        raise Phase1BAuthorizationError("Stage C review is not a passing global-M0 record")
    for field in ("review_digest", "attestation_digest", "verified_result_digest"):
        _digest(value[field], f"review.{field}")
    return value


def _manifest(value: object, review: Mapping[str, object]) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise Phase1BAuthorizationError("Stage D manifest is required")
    _exact(value, _MANIFEST_FIELDS, "Stage D manifest")
    if (
        value["record_type"] != "phase1b-experiment-manifest"
        or value["manifest_version"] != 1
        or value["suite_generation"] != G10
        or value["provider_epoch"] == ""
        or type(value["trial_cap"]) is not int
        or value["trial_cap"] != 120
    ):
        raise Phase1BAuthorizationError("Stage D manifest is incomplete")
    for field in (
        "review_digest", "attestation_digest", "verified_result_digest",
        "model_digest", "endpoint_digest", "configuration_digest",
        "resource_contract_digest",
    ):
        _digest(value[field], f"manifest.{field}")
    for field in ("review_digest", "attestation_digest", "verified_result_digest"):
        if value[field] != review[field]:
            raise Phase1BAuthorizationError("Stage D manifest is bound to another Stage C result")
    return value


def check_phase1b_authorization(
    review_record: object,
    stage_d_manifest: object,
) -> dict[str, object]:
    """Return a decision only; never launches a model or writes state."""

    try:
        review = _review(review_record)
        manifest = _manifest(stage_d_manifest, review)
    except Phase1BAuthorizationError as error:
        return {
            "authorized": False,
            "decision": "phase1b_not_authorized",
            "reason_code": "phase1b_not_authorized",
            "detail": str(error),
        }
    return {
        "authorized": True,
        "decision": "authorized",
        "reason_code": "authorized",
        "suite_generation": G10,
        "trial_cap": manifest["trial_cap"],
        "review_digest": review["review_digest"],
        "attestation_digest": review["attestation_digest"],
        "verified_result_digest": review["verified_result_digest"],
    }


__all__ = ["G10", "Phase1BAuthorizationError", "check_phase1b_authorization"]
