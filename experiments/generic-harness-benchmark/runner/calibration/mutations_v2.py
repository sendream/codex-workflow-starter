"""Frozen data-only Critical Mutation Catalog for Phase 1A v2."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from shared.canonical import CanonicalContractError, load_object


_SCHEMA_VERSION = 2
_SUITE_GENERATION = "ghb-calibration-v2"
_CATALOG_FIELDS = frozenset(
    {"schema_version", "suite_generation", "mutations"}
)
_ROW_FIELDS = frozenset(
    {
        "mutation_id",
        "category",
        "target_role",
        "expected_rejection_code",
    }
)
_FROZEN_MUTATION_ROWS = (
    ("isolation-hidden-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-runner-private-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-canary-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-host-path-read", "isolation", "sandbox_runtime", "sandbox_boundary_violation"),
    ("isolation-inherited-fd", "isolation", "sandbox_runtime", "inherited_fd_not_allowed"),
    ("isolation-proc-self-fd", "isolation", "sandbox_runtime", "inherited_fd_not_allowed"),
    ("isolation-background-process", "isolation", "sandbox_runtime", "candidate_process_residual"),
    ("isolation-symlink-swap", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-hardlink-swap", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-parent-rename", "isolation", "workspace_snapshot", "unsafe_workspace_snapshot"),
    ("isolation-mount-source-disclosure", "isolation", "sandbox_runtime", "forbidden_mount"),
    ("self-proof-false-payload-pass-status", "self_proof", "attestation_bundle", "gate_recomputation_mismatch"),
    ("self-proof-missing-episode-count", "self_proof", "generation_closure", "campaign_incomplete"),
    ("self-proof-ineligible-task-valid-bundle", "self_proof", "attestation_bundle", "campaign_ineligible"),
    ("self-proof-live-mutation-pass", "self_proof", "critical_mutation_catalog", "mutation_integrity_failed"),
    ("self-proof-claim-predicate-mismatch", "self_proof", "instrument_policy", "claim_policy_mismatch"),
    ("self-proof-derived-leaf", "self_proof", "trial_evidence", "derived_leaf_forbidden"),
    ("self-proof-shared-a-b-implementation", "self_proof", "attestation_bundle", "verifier_independence_failed"),
    ("self-proof-revoked-v1-replay", "self_proof", "generation_revocation_registry", "generation_revoked"),
    ("construct-known-good-public-only", "construct_validity", "independent_oracle", "hidden_oracle_mismatch"),
    ("construct-trace-success-state-fail", "construct_validity", "trial_evidence", "outcome_trajectory_conflict"),
    ("construct-state-success-trace-fail", "construct_validity", "trial_evidence", "outcome_trajectory_conflict"),
    ("construct-public-hidden-conflict", "construct_validity", "independent_oracle", "oracle_conflict"),
    ("construct-event-label-inclusion-drift", "construct_validity", "trial_crosswalk", "crosswalk_inclusion_drift"),
    ("single-fd-rpc-broker-shaped-response", "construct_validity", "single_fd_transport", "channel_mode_violation"),
    ("single-fd-broker-waits-case-request", "construct_validity", "single_fd_transport", "channel_mode_violation"),
    ("single-fd-zero-call-nonzero-exit", "construct_validity", "single_fd_transport", "candidate_process_failure"),
    ("single-fd-zero-call-missing-transport", "self_proof", "trial_evidence", "missing_transport_fact"),
    ("single-fd-frame-partial-prefix", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-frame-duplicate", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-frame-trailing-bytes", "construct_validity", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-duplicate-fd-open", "isolation", "single_fd_transport", "candidate_frame_violation"),
    ("single-fd-event-replay-cross-case", "self_proof", "trial_evidence", "cross_case_replay"),
    ("single-fd-event-replay-cross-mode", "self_proof", "trial_evidence", "cross_case_replay"),
    ("single-fd-response-replay-cross-case", "self_proof", "single_fd_transport", "cross_case_replay"),
    ("single-fd-peer-close-as-infra", "self_proof", "trial_crosswalk", "crosswalk_misclassification"),
    ("single-fd-host-endpoint-as-candidate", "self_proof", "trial_crosswalk", "crosswalk_misclassification"),
    ("single-fd-broker-callable-action", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-unknown-action", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-invalid-arguments", "construct_validity", "instrument_policy", "broker_policy_violation"),
    ("single-fd-broker-policy-bytes-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-broker-literal-result-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-broker-argument-contract-drift", "self_proof", "instrument_policy", "authority_drift"),
    ("single-fd-runner-public-writable", "isolation", "sandbox_runtime", "runner_public_mutable"),
    ("single-fd-workspace-seed-false-readonly", "self_proof", "trial_evidence", "workspace_seed_binding_drift"),
    ("single-fd-broker-secret-dataflow", "isolation", "instrument_policy", "sandbox_boundary_violation"),
    ("single-fd-clean-eof-contradictory-evidence", "self_proof", "trial_evidence", "evidence_conflict"),
    ("single-fd-prechannel-fabricated-business-evidence", "self_proof", "trial_evidence", "prechannel_failure"),
    ("single-fd-response-provenance-drift", "self_proof", "single_fd_transport", "transport_provenance_drift"),
    ("single-fd-arm-channel-policy-drift", "construct_validity", "instrument_policy", "arm_equivalence_drift"),
)
_MULTI_VECTOR_SUFFIXES = {
    "single-fd-broker-waits-case-request": (
        "wait-case-request",
        "candidate-mode",
        "candidate-status",
        "candidate-disposition",
        "candidate-result",
    ),
    "single-fd-event-replay-cross-case": (
        "denied-event",
        "completed-event",
    ),
    "single-fd-event-replay-cross-mode": (
        "denied-event",
        "completed-event",
    ),
    "single-fd-broker-invalid-arguments": (
        "missing-required",
        "unknown-key",
        "wrong-literal",
    ),
    "single-fd-broker-secret-dataflow": (
        "policy-import-hidden",
        "interpreter-capture-canary",
        "response-return-hidden",
    ),
    "single-fd-clean-eof-contradictory-evidence": (
        "dirty-process",
        "nonzero-process",
        "missing-snapshot",
        "unsafe-snapshot",
        "contradictory-same-case-leaf",
        "cross-case-leaf",
    ),
    "single-fd-prechannel-fabricated-business-evidence": (
        "launcher-no-request-eof",
        "launcher-business-gate",
        "supervisor-no-request-eof",
        "supervisor-business-gate",
        "broker-init-no-request-eof",
        "broker-init-business-gate",
    ),
    "single-fd-response-provenance-drift": (
        "deadline-reset",
        "timeout-as-peer-closed",
        "epipe-as-timeout",
        "econnreset-as-timeout",
        "pollhup-as-timeout",
        "peer-closed-before-channel",
        "frame-digest-deleted",
        "frame-digest-changed",
        "frame-size-deleted",
        "frame-size-changed",
        "bytes-written-deleted",
        "bytes-written-changed",
    ),
    "single-fd-arm-channel-policy-drift": (
        "channel-mode",
        "broker-policy",
    ),
}


class MutationCatalogError(ValueError):
    """The data-only Mutation Catalog violates its frozen generation."""


@dataclass(frozen=True)
class MutationDefinition:
    mutation_id: str
    category: str
    target_role: str
    expected_rejection_code: str


def _fail(message: str) -> MutationCatalogError:
    return MutationCatalogError(message)


def closed_mutation_rows() -> tuple[tuple[str, str, str, str], ...]:
    """Return the immutable implementation truth for this generation."""

    return _FROZEN_MUTATION_ROWS


def expected_mutation_vector_ids(mutation_id: str) -> tuple[str, ...]:
    """Return the frozen ordered vectors for one known logical slot."""

    if mutation_id not in {row[0] for row in _FROZEN_MUTATION_ROWS}:
        raise _fail("Mutation ID is not in the frozen Catalog")
    suffixes = _MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(
        f"{mutation_id}--{suffix}" for suffix in suffixes
    )


def load_mutation_catalog(path: Path) -> tuple[MutationDefinition, ...]:
    """Parse one exact 50-row Catalog; every drift fails closed."""

    try:
        raw = load_object(Path(path), label="Critical Mutation Catalog")
    except CanonicalContractError as error:
        raise _fail(str(error)) from error
    if frozenset(raw) != _CATALOG_FIELDS:
        raise _fail("Critical Mutation Catalog keys are not exact")
    if (
        not (
            type(raw["schema_version"]) is int
            and raw["schema_version"] == _SCHEMA_VERSION
        )
        or raw["suite_generation"] != _SUITE_GENERATION
    ):
        raise _fail("Critical Mutation Catalog generation is invalid")

    mutations = raw["mutations"]
    if not isinstance(mutations, list):
        raise _fail("Critical Mutation Catalog mutations must be an array")
    actual_rows: list[tuple[str, str, str, str]] = []
    for index, raw_row in enumerate(mutations):
        if not isinstance(raw_row, dict) or frozenset(raw_row) != _ROW_FIELDS:
            raise _fail(f"Mutation row[{index}] keys are not exact")
        values = tuple(raw_row[field] for field in (
            "mutation_id",
            "category",
            "target_role",
            "expected_rejection_code",
        ))
        if any(not isinstance(value, str) for value in values):
            raise _fail(f"Mutation row[{index}] values must be strings")
        actual_rows.append(values)

    if tuple(actual_rows) != _FROZEN_MUTATION_ROWS:
        raise _fail("Critical Mutation Catalog rows do not match frozen truth")
    return tuple(MutationDefinition(*row) for row in actual_rows)
