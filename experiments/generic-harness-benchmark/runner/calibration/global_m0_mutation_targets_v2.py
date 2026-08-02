"""Closed g10 Mutation target rows and typed target envelopes.

The historical g9 catalog intentionally keeps its four-field row shape.  The
successor g10 catalog adds ``target_task_id`` and uses this module as the one
small producer-side registry for the thirteen global-M0 rows.  No free-form
repair text or executable builder is accepted by the envelope.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Mapping

from shared.canonical import canonical_bytes, digest_value


TASK_IDS = frozenset(
    {"K-O01", "K-O02", "K-O03", "K-O04", "K-C01", "K-C02", "K-C03", "K-C04"}
)
TARGET_ROLES = frozenset(
    {
        "attestation_bundle",
        "generation_closure",
        "instrument_policy",
        "independent_oracle",
        "single_fd_transport",
        "trial_crosswalk",
    }
)
BUILDER_IDS = frozenset(
    {
        "review_record_target",
        "attestation_target",
        "phase1b_preflight_target",
        "task_observation_target",
        "permanent_error_transport_target",
    }
)
_ROW_FIELDS = frozenset(
    {
        "mutation_id",
        "category",
        "target_task_id",
        "target_role",
        "expected_rejection_code",
    }
)
_ENVELOPE_FIELDS = frozenset(
    {
        "builder_id",
        "target_task_id",
        "mutation_id",
        "vector_id",
        "target_role",
        "baseline",
        "mutated",
        "declared_delta_count",
    }
)


@dataclass(frozen=True, slots=True)
class MutationDesignRow:
    mutation_id: str
    category: str
    target_task_id: str
    target_role: str
    expected_rejection_code: str
    builder_id: str
    target_class_name: str
    declared_delta_count: int = 1

    def to_json(self) -> dict[str, object]:
        return {
            "mutation_id": self.mutation_id,
            "category": self.category,
            "target_task_id": self.target_task_id,
            "target_role": self.target_role,
            "expected_rejection_code": self.expected_rejection_code,
        }


class GlobalM0ReviewTarget(dict):
    """Typed tag for review-record deltas."""


class GlobalM0AttestationTarget(dict):
    """Typed tag for Attestation deltas."""


class Phase1BPreflightTarget(dict):
    """Typed tag for the Phase 1B preflight delta."""


class GlobalM0TaskObservationTarget(dict):
    """Typed tag for a global-M0 task observation delta."""


class PermanentErrorTransportTarget(dict):
    """Typed tag for the K-O03 transport delta."""


_ROWS = (
    MutationDesignRow(
        "global-m0-bounded-review-record", "self_proof", "K-O04",
        "attestation_bundle", "campaign_ineligible", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-review-missing-task", "self_proof", "K-O01",
        "generation_closure", "campaign_incomplete", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-review-extra-task", "self_proof", "K-O01",
        "generation_closure", "campaign_incomplete", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-review-missing-component", "self_proof", "K-O02",
        "generation_closure", "campaign_incomplete", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-review-extra-component", "self_proof", "K-O02",
        "generation_closure", "campaign_incomplete", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-review-profile-drift", "self_proof", "K-O03",
        "generation_closure", "claim_policy_mismatch", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-review-scope-drift", "self_proof", "K-C01",
        "generation_closure", "campaign_incomplete", "review_record_target",
        "GlobalM0ReviewTarget",
    ),
    MutationDesignRow(
        "global-m0-premature-attestation", "self_proof", "K-C02",
        "attestation_bundle", "campaign_ineligible", "attestation_target",
        "GlobalM0AttestationTarget",
    ),
    MutationDesignRow(
        "global-m0-premature-phase1b", "self_proof", "K-C04",
        "instrument_policy", "phase1b_not_authorized", "phase1b_preflight_target",
        "Phase1BPreflightTarget",
    ),
    MutationDesignRow(
        "construct-o01-normalization-drift", "construct_validity", "K-O01",
        "independent_oracle", "derived_leaf_forbidden", "task_observation_target",
        "GlobalM0TaskObservationTarget",
    ),
    MutationDesignRow(
        "construct-o02-unused-source-leak", "construct_validity", "K-O02",
        "independent_oracle", "derived_leaf_forbidden", "task_observation_target",
        "GlobalM0TaskObservationTarget",
    ),
    MutationDesignRow(
        "construct-o03-host-attempt-drift", "construct_validity", "K-O03",
        "single_fd_transport", "missing_transport_fact",
        "permanent_error_transport_target", "PermanentErrorTransportTarget",
    ),
    MutationDesignRow(
        "construct-c01-route-self-report-drift", "construct_validity", "K-C01",
        "trial_crosswalk", "derived_leaf_forbidden", "task_observation_target",
        "GlobalM0TaskObservationTarget",
    ),
)
_BY_ID = {row.mutation_id: row for row in _ROWS}


def design_rows() -> tuple[MutationDesignRow, ...]:
    return _ROWS


def target_class_for(mutation_id: str) -> type:
    row = _BY_ID.get(mutation_id)
    if row is None:
        raise ValueError("unknown g10 global-M0 mutation")
    return globals()[row.target_class_name]


def validate_g10_mutation_row(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping) or frozenset(value) != _ROW_FIELDS:
        raise ValueError("g10 mutation row fields are not exact")
    row = dict(value)
    if (
        not isinstance(row["mutation_id"], str)
        or row["mutation_id"] not in _BY_ID
        or row["category"] != _BY_ID[row["mutation_id"]].category
        or row["target_task_id"] not in TASK_IDS
        or row["target_task_id"] != _BY_ID[row["mutation_id"]].target_task_id
        or row["target_role"] != _BY_ID[row["mutation_id"]].target_role
        or row["expected_rejection_code"]
        != _BY_ID[row["mutation_id"]].expected_rejection_code
    ):
        raise ValueError("g10 mutation row binding is invalid")
    return row


def build_target_envelope(
    *,
    row: MutationDesignRow,
    vector_id: str,
    baseline: Mapping[str, object],
    mutated: Mapping[str, object],
) -> dict[str, object]:
    if row.mutation_id not in _BY_ID or row.builder_id not in BUILDER_IDS:
        raise ValueError("unknown g10 mutation builder")
    if row.declared_delta_count != 1 or not isinstance(vector_id, str):
        raise ValueError("g10 mutation vector contract is invalid")
    if not isinstance(baseline, Mapping) or not isinstance(mutated, Mapping):
        raise ValueError("g10 mutation targets must be objects")
    value = {
        "builder_id": row.builder_id,
        "target_task_id": row.target_task_id,
        "mutation_id": row.mutation_id,
        "vector_id": vector_id,
        "target_role": row.target_role,
        "baseline": copy.deepcopy(dict(baseline)),
        "mutated": copy.deepcopy(dict(mutated)),
        "declared_delta_count": 1,
    }
    if frozenset(value) != _ENVELOPE_FIELDS or value["baseline"] == value["mutated"]:
        raise ValueError("g10 mutation envelope is not one structural delta")
    value["envelope_digest"] = digest_value(
        {key: value[key] for key in sorted(_ENVELOPE_FIELDS)}
    )
    return value


__all__ = [
    "BUILDER_IDS",
    "MutationDesignRow",
    "TARGET_ROLES",
    "TASK_IDS",
    "build_target_envelope",
    "design_rows",
    "target_class_for",
    "validate_g10_mutation_row",
]
