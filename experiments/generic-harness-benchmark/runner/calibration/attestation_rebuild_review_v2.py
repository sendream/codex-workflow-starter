"""Canonical validator for the second, independent Attestation rebuild."""

from __future__ import annotations

import hashlib
import re
from typing import Mapping



_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_FIELDS = frozenset(
    {
        "handoff_archive_digest", "review_record_digest", "first_result_digest",
        "first_attestation_digest", "rebuild_result_digest",
        "rebuild_attestation_digest", "reviewer_identity", "reviewer_statement",
        "reviewer_statement_digest", "verdict", "unresolved_findings",
    }
)


class AttestationRebuildReviewError(ValueError):
    """A second-review closure record is not independently valid."""


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise AttestationRebuildReviewError(f"{label} is not a sha256 digest")
    return value


def validate_attestation_rebuild_review(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise AttestationRebuildReviewError("review must be an object")
    missing = sorted(_FIELDS - set(value))
    extra = sorted(set(value) - _FIELDS)
    if missing or extra:
        raise AttestationRebuildReviewError(
            f"review fields drifted: missing={missing}, extra={extra}"
        )
    for field in (
        "handoff_archive_digest", "review_record_digest", "first_result_digest",
        "first_attestation_digest", "rebuild_result_digest",
        "rebuild_attestation_digest",
    ):
        _digest(value[field], field)
    if (
        value["verdict"] != "PASS"
        or value["unresolved_findings"] != []
        or not isinstance(value["reviewer_identity"], str)
        or not value["reviewer_identity"]
        or not isinstance(value["reviewer_statement"], str)
        or not value["reviewer_statement"]
    ):
        raise AttestationRebuildReviewError("second review is not a clean PASS")
    if value["first_result_digest"] != value["rebuild_result_digest"]:
        raise AttestationRebuildReviewError("result rebuild digest drifted")
    if value["first_attestation_digest"] != value["rebuild_attestation_digest"]:
        raise AttestationRebuildReviewError("Attestation rebuild digest drifted")
    expected_statement = "sha256:" + hashlib.sha256(
        value["reviewer_statement"].encode("utf-8")
    ).hexdigest()
    if value["reviewer_statement_digest"] != expected_statement:
        raise AttestationRebuildReviewError("reviewer statement digest drifted")
    return {
        **dict(value),
        "record_type": "attestation_rebuild_review",
        "valid": True,
    }


__all__ = [
    "AttestationRebuildReviewError",
    "validate_attestation_rebuild_review",
]
