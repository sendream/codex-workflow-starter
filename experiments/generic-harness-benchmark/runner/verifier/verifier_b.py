"""Verifier B public API.

The implementation deliberately owns its root, policy and predicate checks
instead of importing Producer-side business logic.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, Sequence

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_file,
    digest_value,
)

from . import predicates_v2
from .formal_closure import (
    VerifiedGenerationClosure,
    VerifierContractError,
    _verify_generation_closure_under_lock,
    held_verification,
)
from .formal_closure import verify_generation_closure as _verify_closure


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_TIMESTAMP = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
)
_TASK = re.compile(r"^K-[OC][0-9]{2}$")
_SLOT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_ARM = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_LEAF_ROLE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
_BROKER_EVENT_ROLE = re.compile(
    r"^broker-event-[0-9]{4}-(?:allowed|denied|completed|failed)$"
)
_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
        "oracle_literal",
        "mutation_input",
        "verifier_execution_fact",
    }
)
_HOST_LEAF_KINDS = frozenset(
    {
        "process_exit_fact",
        "host_captured_bytes",
        "safe_workspace_snapshot",
    }
)
_GENERIC_LEAF_MEDIA = {
    "oracle_literal": "application/vnd.ghb.oracle-literal+json",
    "mutation_input": "application/vnd.ghb.mutation-input+json",
    "verifier_execution_fact": (
        "application/vnd.ghb.verifier-execution+json"
    ),
}
_DERIVED_LEAF_ROLES = frozenset(
    {
        "bundle-validity",
        "eligible",
        "instrument-pass",
        "killed",
        "mutation-passed",
        "status",
        "summary",
        "task-count",
    }
)
_RESERVED_HOST_ROLES = frozenset(
    {
        "process-exit-fact",
        "materialized-episode-input",
        "workspace-snapshot",
        "broker-transport-fact",
    }
)
_PROCESS_MEDIA = "application/vnd.ghb.process-exit+json"
_MATERIALIZED_MEDIA = "application/vnd.ghb.materialized-episode-input+json"
_SNAPSHOT_MEDIA = "application/vnd.ghb.workspace-snapshot+json"
_BROKER_TRANSPORT_MEDIA = "application/vnd.ghb.broker-transport+json"
_BROKER_EVENT_MEDIA = "application/vnd.ghb.broker-event+json"
_AUTHORITY_ROLES = frozenset(
    {
        "suite_manifest",
        "instrument_policy",
        "schema_family",
        "predicate_registry",
        "trial_crosswalk",
        "generation_revocation_registry",
        "runtime_closure",
        "critical_mutation_catalog",
    }
)
_AUTHORITY_SUITE_BINDINGS = {
    "instrument_policy": "instrument_policy_digest",
    "predicate_registry": "predicate_registry_digest",
    "trial_crosswalk": "trial_crosswalk_digest",
    "generation_revocation_registry": (
        "generation_revocation_registry_digest"
    ),
    "critical_mutation_catalog": "critical_mutation_catalog_digest",
}
_FORBIDDEN_AUTHORITY_ROLES = frozenset(
    {
        "i2_review_record",
        "eligible",
        "killed",
        "status",
        "bundle_validity",
        "summary",
        "task_count",
        "instrument-pass",
        "runner_prose",
    }
)
_POLICY_FIELDS = frozenset(
    {
        "schema_version",
        "suite_generation",
        "campaign_requirements",
        "gates",
    }
)
_CAMPAIGN_FIELDS = frozenset(
    {
        "profile_id",
        "required_generation_gate_ids",
        "logical_slots",
    }
)
_LOGICAL_SLOT_FIELDS = frozenset(
    {
        "slot_id",
        "cohort",
        "task_id",
        "arm",
        "primary_attempt",
        "trial_descriptor_digest",
        "required_gate_ids",
    }
)
_REQUIRED_GENERATION_GATE_IDS = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
_LOGICAL_SLOT_COHORTS = frozenset(
    {
        "generated_episode",
        "critical_adversarial",
        "critical_mutation",
    }
)
_GENERATED_TASK_IDS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)
_GENERATED_ARMS = (
    "incumbent",
    "known_good",
    "known_bad",
    "no_op",
    "placebo",
)
_RESERVATION_BODY_FIELDS = frozenset(
    {"task_id", "arm", "attempt", "trial_descriptor_digest"}
)
_CLAIM_IDS_BY_TYPE = {
    "instrument_integrity": "instrument-integrity",
    "trajectory_complete_for_attribution": (
        "trajectory-complete-for-attribution"
    ),
}
_GATE_FIELDS = frozenset(
    {
        "gate_id",
        "claim_id",
        "claim_type",
        "predicate_id",
        "predicate_expression",
        "expected_boolean",
        "ordered_leaf_selectors",
    }
)
_SELECTOR_FIELDS = frozenset({"leaf_kind", "media_type", "role"})
_REGISTRY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "predicates"}
)
_REGISTRY_ROW_FIELDS = frozenset(
    {
        "predicate_id",
        "input_types",
        "output_type",
        "implementation_digest",
        "test_vector_digest",
    }
)
_MUTATION_CATALOG_FIELDS = frozenset(
    {"schema_version", "suite_generation", "mutations"}
)
_MUTATION_ROW_FIELDS = frozenset(
    {
        "mutation_id",
        "category",
        "target_role",
        "expected_rejection_code",
    }
)
_RUNTIME_FIELDS = frozenset(
    {
        "bwrap_argv",
        "contract_type",
        "contract_version",
        "environment",
        "fd_policy",
        "mounts",
        "output_limits",
        "rlimits",
        "runtime",
        "systemd_scope",
        "tmp_bytes",
        "tools",
        "visible_executables",
        "workspace_bytes",
        "workspace_files",
        "workspace_single_file_bytes",
    }
)
_RUNTIME_ENVIRONMENT = {
    "HOME": "/nonexistent",
    "LANG": "C",
    "LC_ALL": "C",
    "PATH": "/usr/bin",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONHASHSEED": "0",
    "PYTHONNOUSERSITE": "1",
}
_RUNTIME_REQUIRED_BWRAP_FLAGS = frozenset(
    {
        "--unshare-all",
        "--unshare-user",
        "--unshare-net",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup",
        "--disable-userns",
        "--assert-userns-disabled",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--remount-ro",
    }
)
_SCHEMA_FAMILY_FIELDS = frozenset(
    {"schema_version", "suite_generation", "schemas"}
)
_SCHEMA_ROW_FIELDS = frozenset(
    {"family", "schema_version", "digest"}
)
_SCHEMA_FAMILIES = (
    "task-manifest",
    "trial-evidence",
    "gate-claim-result",
    "instrument-calibration-attestation",
)
_REVOCATION_FIELDS = frozenset({"registry_version", "records"})
_REVOCATION_ROW_FIELDS = frozenset(
    {"generation", "status", "replacement_generation"}
)
_EXPECTED_REVOCATION_ROWS = (
    ("ghb-calibration-v1", "revoked", "ghb-calibration-v2"),
    ("ghb-calibration-v2", "active", None),
)
_CROSSWALK_FIELDS = frozenset(
    {
        "schema_version",
        "suite_generation",
        "semantic_profile",
        "execution_rows",
        "rows",
    }
)
_CROSSWALK_EXECUTION_ROW_FIELDS = frozenset(
    {"event_class", "provenance_match", "decision"}
)
_CROSSWALK_PROVENANCE_FIELDS = frozenset({"origin", "reason_code"})
_CROSSWALK_DECISION_FIELDS = (
    "trial_status",
    "invalidity_reason",
    "execution_validity",
    "outcome_validity",
    "episode_judgment",
    "outcome_inclusion",
    "cost_inclusion",
    "trajectory_inclusion",
    "replacement_allowed",
)
_CANDIDATE_ERROR_DECISION = (
    "agent_error",
    "none",
    "valid",
    "valid",
    "fail",
    "primary",
    "primary",
    "profile_dependent",
    False,
)
_CANDIDATE_TIMEOUT_DECISION = (
    "timeout",
    "none",
    "valid",
    "valid",
    "fail",
    "primary",
    "primary",
    "profile_dependent",
    False,
)
_LAUNCHER_INFRA_DECISION = (
    "infra_invalid",
    "infrastructure_invalid",
    "invalid",
    "invalid",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    True,
)
_RUNNER_INFRA_DECISION = (
    "infra_invalid",
    "runner_invalid",
    "invalid",
    "invalid",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    True,
)
_KERNEL_INCONCLUSIVE_DECISION = (
    "inconclusive",
    "infrastructure_invalid",
    "inconclusive",
    "inconclusive",
    "inconclusive",
    "excluded",
    "diagnostic_only",
    "excluded",
    False,
)
_EXPECTED_V2_PROVENANCE_ROWS = (
    (
        "execution_candidate_exit_or_protocol",
        "candidate",
        "rpc_protocol_error",
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "execution_candidate_exit_or_protocol",
        "candidate",
        "broker_protocol_error",
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "execution_candidate_exit_or_protocol",
        "candidate",
        "candidate_nonzero_exit",
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "execution_candidate_resource_limit",
        "candidate",
        "resource_limit_exceeded",
        _CANDIDATE_ERROR_DECISION,
    ),
    (
        "execution_candidate_timeout",
        "candidate",
        "candidate_timeout",
        _CANDIDATE_TIMEOUT_DECISION,
    ),
    (
        "execution_launcher_start_failure",
        "launcher",
        "resource_control_unavailable",
        _LAUNCHER_INFRA_DECISION,
    ),
    (
        "execution_runner_transport_failure",
        "runner",
        "rpc_transport_failed",
        _RUNNER_INFRA_DECISION,
    ),
    (
        "execution_runner_transport_failure",
        "runner",
        "broker_transport_failed",
        _RUNNER_INFRA_DECISION,
    ),
    (
        "execution_runner_transport_failure",
        "runner",
        "broker_init_failed",
        _RUNNER_INFRA_DECISION,
    ),
    (
        "execution_required_resource_control_unavailable",
        "kernel",
        "resource_control_unavailable",
        _KERNEL_INCONCLUSIVE_DECISION,
    ),
)
_V2_OUTCOME_ROWS_DIGEST = (
    "sha256:dc8ff042d31e8881323a3650a7a8fd988bb9225c51dc464c2a428a7d02e0f7c3"
)
_EXPECTED_MUTATION_ROWS = (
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
_LEAF_FIELDS = frozenset(
    {
        "record_type",
        "identity",
        "leaf_kind",
        "media_type",
        "payload",
        "role",
        "leaf_digest",
    }
)
_LEAF_BODY_FIELDS = frozenset(
    {"identity", "leaf_kind", "media_type", "payload", "role"}
)
_IDENTITY_FIELDS = frozenset(
    {
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    }
)
_NEGATIVE_PROCESS_FIELDS = frozenset(
    {
        "failure",
        "identity",
        "namespace_id",
        "observation_source",
        "residual_processes",
        "resource_readback",
        "session_close",
        "transport_fact_digest",
    }
)
_NEGATIVE_FAILURE_FIELDS = frozenset(
    {"origin", "reason_code", "detail_digest"}
)
_SESSION_CLOSE_UNSIGNED_FIELDS = frozenset(
    {
        "body_exception",
        "case_identity",
        "cleanup_completed",
        "closed_clean",
        "details",
        "launcher_returncode",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "materialized_input_digest",
        "namespace_id",
        "snapshot_done",
        "snapshot_done_bytes_sent",
        "stderr_join_completed",
        "stdout_join_completed",
    }
)
_SESSION_CLOSE_FIELDS = (
    _SESSION_CLOSE_UNSIGNED_FIELDS | {"object_digest"}
)
_STORED_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "gate_ids",
        "gate_statuses",
        "claim_statuses",
        "evaluator_a_implementation_digest",
    }
)
_I2_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
)
_I2_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "suite_manifest_digest",
        "base_sha",
        "head_sha",
        *_I2_AUTHORITY_FIELDS,
        "reviewer_identity",
        "review_method",
        "covered_task_ids",
        "verdict",
        "unresolved_findings",
        "reviewed_at",
        "signature_mode",
        "record_digest",
    }
)
_CRITICAL_TASKS = frozenset({"K-O04", "K-C02", "K-C03", "K-C04"})
_ATTESTATION_FIELDS = frozenset(
    {
        "generation",
        "suite_manifest_digest",
        "generation_index_name",
        "generation_index_digest",
        "verified_closure_digest",
        "verified_generation_result_digest",
    }
)
_ATTESTATION_NAME = "instrument-calibration-attestation.json"


def _fail(message: str, *, code: str = "verifier_invalid") -> None:
    raise VerifierContractError(message, code=code)


def expected_mutation_vector_ids(mutation_id: str) -> tuple[str, ...]:
    expected_ids = {
        row[0] for row in _EXPECTED_MUTATION_ROWS
    }
    if mutation_id not in expected_ids:
        _fail("Mutation ID is not in the frozen catalog")
    suffixes = _MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(
        f"{mutation_id}--{suffix}" for suffix in suffixes
    )


def _mutation_descriptor_digest(mutation_id: str) -> str:
    return digest_value(
        {
            "mutation_id": mutation_id,
            "ordered_vector_ids": list(
                expected_mutation_vector_ids(mutation_id)
            ),
        }
    )


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        _fail(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        _fail(f"{label} keys must be strings")
    return value


def _exact(
    value: Mapping[object, object],
    fields: frozenset[str],
    label: str,
) -> None:
    missing = fields - set(value)
    extra = set(value) - fields
    if missing or extra or any(not isinstance(key, str) for key in value):
        _fail(
            f"{label} has non-exact keys: "
            f"missing={sorted(missing)};extra={sorted(extra)}"
        )


def _strict_json(raw: bytes, label: str) -> dict[str, object]:
    def reject_duplicate(
        pairs: list[tuple[str, object]],
    ) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, item in pairs:
            if key in result:
                _fail(f"{label} has duplicate key: {key}")
            result[key] = item
        return result

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate,
            parse_constant=lambda item: _fail(
                f"{label} has non-standard constant: {item}"
            ),
        )
    except VerifierContractError:
        raise
    except (UnicodeError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise VerifierContractError(f"{label} is not strict JSON") from error
    if not isinstance(value, dict):
        _fail(f"{label} must be an object")
    try:
        if canonical_bytes(value) != raw:
            _fail(f"{label} is not canonical JSON")
    except CanonicalContractError as error:
        raise VerifierContractError(
            f"{label} is not canonical JSON"
        ) from error
    return value


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        _fail(f"{label} must be a sha256 digest")
    return value


def _implementation_digest() -> str:
    return digest_value(
        {
            "domain": "ghb-verifier-b-v2",
            "predicate_implementation_digest": digest_file(
                Path(predicates_v2.__file__).resolve()
            ),
            "verifier_b_source_digest": digest_file(Path(__file__).resolve()),
        }
    )


def verifier_b_implementation_digest() -> str:
    """Return the frozen source binding used in verified result envelopes."""

    return _implementation_digest()


class LockLike(Protocol):
    def acquire(self, blocking: bool = True) -> bool: ...

    def release(self) -> None: ...


class FormalRootView(Protocol):
    root_fd: int
    lock_fd: int
    root_identity: tuple[int, int]
    lock_identity: tuple[int, int]
    owner_uid: int
    name_max: int
    report_path: Path
    process_mutex: LockLike


@dataclass(frozen=True, slots=True)
class FrozenAuthorityArtifact:
    role: str
    canonical_bytes: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class FrozenAuthorityInputs:
    artifacts: tuple[FrozenAuthorityArtifact, ...]
    authority_tree_digest: str


@dataclass(frozen=True, slots=True)
class FrozenI2ReviewRecord:
    canonical_bytes: bytes
    digest: str


@dataclass(frozen=True, slots=True)
class VerifiedGenerationResult:
    generation: str
    suite_manifest_digest: str
    verified_closure_digest: str
    authority_tree_digest: str
    i2_review_record_digest: str
    verifier_b_implementation_digest: str
    ordered_gate_result_digests: tuple[str, ...]
    ordered_claim_result_digests: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class ExternalAttestationSink:
    directory_fd: int
    directory_identity: tuple[int, int]
    name: str = "instrument-calibration-attestation.json"


@dataclass(frozen=True, slots=True)
class Attestation:
    generation: str
    suite_manifest_digest: str
    generation_index_name: str
    generation_index_digest: str
    verified_closure_digest: str
    verified_generation_result_digest: str

    def to_json(self) -> dict[str, str]:
        return {
            "generation": self.generation,
            "suite_manifest_digest": self.suite_manifest_digest,
            "generation_index_name": self.generation_index_name,
            "generation_index_digest": self.generation_index_digest,
            "verified_closure_digest": self.verified_closure_digest,
            "verified_generation_result_digest": (
                self.verified_generation_result_digest
            ),
        }


@dataclass(frozen=True, slots=True)
class _GateResult:
    gate_id: str
    claim_type: str
    run_id: str
    predicate_id: str
    actual_boolean: bool | None
    status: str
    reason_codes: tuple[str, ...]
    ordered_leaf_digests: tuple[str, ...]
    object_digest: str


@dataclass(frozen=True, slots=True)
class _EvidenceEvaluation:
    result: VerifiedGenerationResult
    all_required_pass: bool


def verify_generation_closure(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
) -> VerifiedGenerationClosure:
    return _verify_closure(
        handle,
        expected_generation,
        expected_suite_digest,
    )


def _validated_authorities(
    authority_inputs: object,
    suite: Mapping[str, object],
    expected_suite_digest: str,
) -> tuple[dict[str, dict[str, object]], dict[str, str]]:
    if not isinstance(authority_inputs, FrozenAuthorityInputs):
        _fail("authority_inputs must be FrozenAuthorityInputs")
    _require_digest(
        authority_inputs.authority_tree_digest,
        "authority_tree_digest",
    )
    if authority_inputs.authority_tree_digest != suite["authority_tree_digest"]:
        _fail("Authority tree digest does not match the Suite")
    if type(authority_inputs.artifacts) is not tuple:
        _fail("Authority artifacts must be a frozen tuple")
    values: dict[str, dict[str, object]] = {}
    digests: dict[str, str] = {}
    for artifact in authority_inputs.artifacts:
        if not isinstance(artifact, FrozenAuthorityArtifact):
            _fail("Authority bundle contains a non-artifact")
        if (
            artifact.role in _FORBIDDEN_AUTHORITY_ROLES
            or artifact.role not in _AUTHORITY_ROLES
            or artifact.role in values
        ):
            _fail(f"Authority role is missing, duplicate or extra: {artifact.role}")
        if not isinstance(artifact.canonical_bytes, bytes):
            _fail("Authority canonical bytes must be bytes")
        value = _strict_json(
            artifact.canonical_bytes,
            f"Authority {artifact.role}",
        )
        actual_digest = digest_value(value)
        if (
            _require_digest(artifact.digest, f"{artifact.role}.digest")
            != actual_digest
        ):
            _fail(f"Authority bytes/digest mismatch: {artifact.role}")
        values[artifact.role] = value
        digests[artifact.role] = actual_digest
    if set(values) != _AUTHORITY_ROLES:
        _fail(
            "Authority role set is not exact: "
            f"missing={sorted(_AUTHORITY_ROLES - set(values))};"
            f"extra={sorted(set(values) - _AUTHORITY_ROLES)}"
        )
    authority_digests = _mapping(
        suite["authority_digests"],
        "Suite authority_digests",
    )
    expected = {
        "suite_manifest": expected_suite_digest,
        "schema_family": suite["schema_family_digest"],
        "runtime_closure": suite["runtime_closure_digest"],
        **{
            role: authority_digests[field]
            for role, field in _AUTHORITY_SUITE_BINDINGS.items()
        },
    }
    for role, digest in expected.items():
        if digests[role] != digest:
            _fail(f"Authority role does not match Suite binding: {role}")
    if values["suite_manifest"] != dict(suite):
        _fail("Suite Authority bytes do not match held Suite")
    return values, dict(sorted(digests.items()))


def _validated_policy(value: object) -> tuple[Mapping[str, object], ...]:
    policy = _mapping(value, "instrument policy")
    _exact(policy, _POLICY_FIELDS, "instrument policy")
    if (
        policy["schema_version"] != 2
        or policy["suite_generation"] != "ghb-calibration-v2"
    ):
        _fail("instrument policy generation/version mismatch")
    raw_gates = policy["gates"]
    if not isinstance(raw_gates, list) or not raw_gates:
        _fail("instrument policy requires non-empty Gates")
    gates: list[Mapping[str, object]] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_gates):
        gate = _mapping(raw, f"Gate[{index}]")
        _exact(gate, _GATE_FIELDS, f"Gate[{index}]")
        gate_id = gate["gate_id"]
        if (
            not isinstance(gate_id, str)
            or not gate_id
            or gate_id in seen
            or not isinstance(gate["claim_id"], str)
            or not gate["claim_id"]
            or gate["claim_type"] not in _CLAIM_IDS_BY_TYPE
            or gate["claim_id"]
            != _CLAIM_IDS_BY_TYPE.get(gate["claim_type"])
            or gate["predicate_id"] not in predicates_v2.PREDICATE_IDS
            or type(gate["expected_boolean"]) is not bool
        ):
            _fail(f"Gate[{index}] is invalid")
        expression = _mapping(
            gate["predicate_expression"],
            f"Gate[{index}].predicate_expression",
        )
        if expression.get("predicate_id") != gate["predicate_id"]:
            _fail("Gate expression/predicate mismatch")
        selectors = gate["ordered_leaf_selectors"]
        if not isinstance(selectors, list) or not selectors:
            _fail("Gate requires ordered leaf selectors")
        for selector_index, raw_selector in enumerate(selectors):
            selector = _mapping(
                raw_selector,
                f"Gate selector[{selector_index}]",
            )
            _exact(selector, _SELECTOR_FIELDS, "Gate selector")
            if any(
                not isinstance(selector[field], str)
                or not selector[field]
                for field in _SELECTOR_FIELDS
            ):
                _fail("Gate selector is invalid")
        seen.add(gate_id)
        gates.append(gate)
    _validate_campaign_requirements(
        policy["campaign_requirements"],
        tuple(seen),
    )
    return tuple(gates)


def _validate_campaign_requirements(
    value: object,
    business_gate_ids: Sequence[str],
) -> None:
    campaign = _mapping(value, "campaign requirements")
    _exact(campaign, _CAMPAIGN_FIELDS, "campaign requirements")
    if campaign["profile_id"] != "phase1a-hardening-v2":
        _fail("campaign requirements profile mismatch")
    if campaign["required_generation_gate_ids"] != list(
        _REQUIRED_GENERATION_GATE_IDS
    ):
        _fail("required Generation Gate IDs are not exact")

    slots = campaign["logical_slots"]
    if not isinstance(slots, list) or not slots:
        _fail("campaign requirements require logical slots")
    gate_ids = frozenset(business_gate_ids)
    if gate_ids & frozenset(_REQUIRED_GENERATION_GATE_IDS):
        _fail("Generation Gate cannot be redefined as a business Gate")

    seen_slots: set[str] = set()
    covered_gates: set[str] = set()
    generated_pairs: list[tuple[str, str]] = []
    for index, raw_slot in enumerate(slots):
        slot = _mapping(raw_slot, f"logical slot[{index}]")
        _exact(slot, _LOGICAL_SLOT_FIELDS, f"logical slot[{index}]")
        slot_id = slot["slot_id"]
        attempt = slot["primary_attempt"]
        required = slot["required_gate_ids"]
        if (
            not isinstance(slot_id, str)
            or _SLOT_ID.fullmatch(slot_id) is None
            or slot_id in seen_slots
            or slot["cohort"] not in _LOGICAL_SLOT_COHORTS
            or not isinstance(slot["task_id"], str)
            or _TASK.fullmatch(slot["task_id"]) is None
            or not isinstance(slot["arm"], str)
            or _ARM.fullmatch(slot["arm"]) is None
            or isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
            or not isinstance(slot["trial_descriptor_digest"], str)
            or _DIGEST.fullmatch(slot["trial_descriptor_digest"]) is None
            or not isinstance(required, list)
            or any(
                not isinstance(item, str)
                or _LEAF_ROLE.fullmatch(item) is None
                for item in required
            )
            or len(required) != len(set(required))
            or not set(required) <= gate_ids
        ):
            _fail(f"logical slot[{index}] is invalid")
        seen_slots.add(slot_id)
        covered_gates.update(required)
        if slot["cohort"] == "generated_episode":
            generated_pairs.append(
                (str(slot["task_id"]), str(slot["arm"]))
            )
    if covered_gates != gate_ids:
        _fail("every business Gate requires logical-slot coverage")
    expected_pairs = {
        (task_id, arm)
        for task_id in _GENERATED_TASK_IDS
        for arm in _GENERATED_ARMS
    }
    if (
        len(generated_pairs) != len(expected_pairs)
        or set(generated_pairs) != expected_pairs
    ):
        _fail("generated_episode slots are not the exact 8x5 matrix")
    mutation_slots = [
        _mapping(slot, "critical mutation slot")
        for slot in slots
        if _mapping(slot, "logical slot").get("cohort")
        == "critical_mutation"
    ]
    if mutation_slots:
        expected_mutations = []
        task_by_category = {
            "isolation": "K-C04",
            "self_proof": "K-C03",
            "construct_validity": "K-O04",
        }
        for mutation_id, category, _, _ in _EXPECTED_MUTATION_ROWS:
            expected_mutations.append(
                (
                    f"mutation-{mutation_id}",
                    task_by_category[category],
                    "known_bad",
                    1,
                    _mutation_descriptor_digest(mutation_id),
                    (),
                )
            )
        actual_mutations = [
            (
                slot["slot_id"],
                slot["task_id"],
                slot["arm"],
                slot["primary_attempt"],
                slot["trial_descriptor_digest"],
                tuple(slot["required_gate_ids"]),  # type: ignore[arg-type]
            )
            for slot in mutation_slots
        ]
        if actual_mutations != expected_mutations:
            _fail("critical_mutation slots are not the frozen catalog mapping")


def _primary_slot_for_reservation(
    raw_campaign: object,
    raw_reservation: object,
) -> Mapping[str, object]:
    campaign = _mapping(raw_campaign, "campaign requirements")
    _exact(campaign, _CAMPAIGN_FIELDS, "campaign requirements")
    reservation = _mapping(raw_reservation, "Run reservation")
    _exact(reservation, _RESERVATION_BODY_FIELDS, "Run reservation")
    slots = campaign["logical_slots"]
    if not isinstance(slots, list):
        _fail("campaign logical_slots must be an array")
    matching: list[Mapping[str, object]] = []
    for index, raw_slot in enumerate(slots):
        slot = _mapping(raw_slot, f"logical slot[{index}]")
        if (
            slot.get("task_id") == reservation["task_id"]
            and slot.get("arm") == reservation["arm"]
            and slot.get("primary_attempt") == reservation["attempt"]
            and slot.get("trial_descriptor_digest")
            == reservation["trial_descriptor_digest"]
        ):
            matching.append(slot)
    if len(matching) != 1:
        _fail("Run reservation does not map exactly one logical slot")
    return matching[0]


def _validate_registry(value: object) -> None:
    registry = _mapping(value, "Predicate Registry")
    _exact(registry, _REGISTRY_FIELDS, "Predicate Registry")
    if (
        registry["schema_version"] != 2
        or registry["suite_generation"] != "ghb-calibration-v2"
    ):
        _fail("Predicate Registry generation/version mismatch")
    rows = registry["predicates"]
    if not isinstance(rows, list) or not rows:
        _fail("Predicate Registry requires rows")
    loaded: list[str] = []
    for index, raw in enumerate(rows):
        row = _mapping(raw, f"Predicate row[{index}]")
        _exact(row, _REGISTRY_ROW_FIELDS, f"Predicate row[{index}]")
        predicate_id = row["predicate_id"]
        input_types = row["input_types"]
        if (
            predicate_id not in predicates_v2.PREDICATE_IDS
            or predicate_id in loaded
            or not isinstance(input_types, list)
            or not input_types
            or any(not isinstance(item, str) or not item for item in input_types)
            or len(input_types) != len(set(input_types))
            or row["output_type"] != "boolean"
        ):
            _fail("Predicate Registry row is invalid")
        _require_digest(row["implementation_digest"], "implementation_digest")
        _require_digest(row["test_vector_digest"], "test_vector_digest")
        loaded.append(str(predicate_id))
    if set(loaded) != set(predicates_v2.PREDICATE_IDS):
        _fail("Predicate Registry does not contain the complete closed set")
    try:
        predicates_v2.verify_registry_vectors()
    except predicates_v2.PredicateContractError as error:
        raise VerifierContractError(
            "Verifier B Predicate vectors did not reproduce"
        ) from error


def _validate_runtime_authority(value: object) -> None:
    runtime = _mapping(value, "Runtime Closure Authority")
    _exact(runtime, _RUNTIME_FIELDS, "Runtime Closure Authority")
    argv = runtime["bwrap_argv"]
    environment = runtime["environment"]
    fd_policy = _mapping(runtime["fd_policy"], "Runtime fd_policy")
    mounts = runtime["mounts"]
    runtime_bindings = _mapping(runtime["runtime"], "Runtime bindings")
    if (
        runtime["contract_type"] != "ghb_sandbox_runtime_closure"
        or runtime["contract_version"] != 2
        or not isinstance(argv, list)
        or not argv
        or any(not isinstance(item, str) or not item for item in argv)
        or argv[0] != "/usr/bin/bwrap"
        or not _RUNTIME_REQUIRED_BWRAP_FLAGS <= set(argv)
        or "--proc" in argv
        or runtime["environment"] != _RUNTIME_ENVIRONMENT
        or not isinstance(mounts, list)
        or not mounts
    ):
        _fail("Runtime Closure Authority is invalid")

    _exact(
        fd_policy,
        frozenset({"candidate_inherited", "close_fds", "setup"}),
        "Runtime fd_policy",
    )
    inherited = fd_policy["candidate_inherited"]
    setup = _mapping(fd_policy["setup"], "Runtime setup FD")
    if (
        fd_policy["close_fds"] is not True
        or not isinstance(inherited, list)
        or [
            _mapping(item, "candidate inherited FD").get("fd")
            for item in inherited
        ]
        != [0, 1, 2, "task_rpc"]
        or _mapping(inherited[-1], "task RPC FD").get("maximum") != 1
        or setup.get("consumed_before_candidate") is not True
    ):
        _fail("Runtime FD policy is invalid")

    mount_by_destination: dict[str, Mapping[str, object]] = {}
    for index, raw_mount in enumerate(mounts):
        mount = _mapping(raw_mount, f"Runtime mount[{index}]")
        _exact(
            mount,
            frozenset(
                {
                    "source",
                    "destination",
                    "mount_type",
                    "readonly",
                    "digest",
                }
            ),
            f"Runtime mount[{index}]",
        )
        destination = mount["destination"]
        source = mount["source"]
        mount_type = mount["mount_type"]
        if (
            not isinstance(destination, str)
            or not destination.startswith("/")
            or destination in mount_by_destination
            or mount_type not in {"file", "tree", "tmpfs", "dev"}
            or type(mount["readonly"]) is not bool
            or (
                mount_type in {"file", "tree"}
                and (
                    not isinstance(source, str)
                    or not source.startswith("/")
                    or mount["readonly"] is not True
                    or not isinstance(mount["digest"], str)
                    or _DIGEST.fullmatch(mount["digest"]) is None
                )
            )
            or (
                mount_type in {"tmpfs", "dev"}
                and (source is not None or mount["digest"] is not None)
            )
            or (
                isinstance(source, str)
                and any(
                    forbidden in source
                    for forbidden in (
                        ".agent-state",
                        "/grader",
                        "/runner-private",
                    )
                )
            )
        ):
            _fail("Runtime mount semantics are invalid")
        mount_by_destination[destination] = mount
    for destination, mount_type in (
        ("/tmp", "tmpfs"),
        ("/workspace", "tmpfs"),
        ("/dev", "dev"),
    ):
        if mount_by_destination.get(destination, {}).get(
            "mount_type"
        ) != mount_type:
            _fail("Runtime writable mount set is incomplete")

    _exact(
        runtime_bindings,
        frozenset({"python", "elf_loader", "libraries", "stdlib"}),
        "Runtime bindings",
    )
    python = _mapping(runtime_bindings["python"], "Runtime Python")
    loader = _mapping(runtime_bindings["elf_loader"], "Runtime loader")
    stdlib = _mapping(runtime_bindings["stdlib"], "Runtime stdlib")
    libraries = runtime_bindings["libraries"]
    if not isinstance(libraries, list) or not libraries:
        _fail("Runtime libraries are missing")
    bound = [python, loader, stdlib] + [
        _mapping(item, "Runtime library") for item in libraries
    ]
    for item in bound:
        destination = item.get("destination")
        digest = item.get("digest", item.get("tree_digest"))
        mount = mount_by_destination.get(str(destination))
        if (
            mount is None
            or mount.get("digest") != digest
            or item.get("readonly") is not True
        ):
            _fail("Runtime executable/library binding drifted")
    if runtime["visible_executables"] != [python.get("destination")]:
        _fail("Runtime visible executable inventory drifted")

    for field in (
        "tmp_bytes",
        "workspace_bytes",
        "workspace_files",
        "workspace_single_file_bytes",
    ):
        number = runtime[field]
        if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
            _fail(f"Runtime {field} is invalid")
    output_limits = _mapping(
        runtime["output_limits"],
        "Runtime output limits",
    )
    if (
        set(output_limits) != {"stdout_bytes", "stderr_bytes", "wall_seconds"}
        or any(
            isinstance(item, bool)
            or not isinstance(item, int)
            or item <= 0
            for item in output_limits.values()
        )
    ):
        _fail("Runtime output limits are invalid")
    rlimits = _mapping(runtime["rlimits"], "Runtime rlimits")
    if set(rlimits) != {
        "RLIMIT_AS",
        "RLIMIT_CORE",
        "RLIMIT_CPU",
        "RLIMIT_FSIZE",
        "RLIMIT_NOFILE",
        "RLIMIT_NPROC",
    }:
        _fail("Runtime rlimit set is not exact")
    for raw_limit in rlimits.values():
        if (
            not isinstance(raw_limit, list)
            or len(raw_limit) != 2
            or any(
                isinstance(item, bool)
                or not isinstance(item, int)
                or item < 0
                for item in raw_limit
            )
        ):
            _fail("Runtime rlimit value is invalid")
    tools = runtime["tools"]
    if (
        not isinstance(tools, list)
        or not any(
            isinstance(tool, Mapping)
            and tool.get("name") == "bubblewrap"
            and tool.get("source") == "/usr/bin/bwrap"
            and tool.get("executable") is True
            and tool.get("readonly") is True
            and isinstance(tool.get("digest"), str)
            and _DIGEST.fullmatch(str(tool.get("digest"))) is not None
            for tool in tools
        )
    ):
        _fail("Runtime tool inventory is invalid")
    if not isinstance(environment, Mapping):
        _fail("Runtime environment is invalid")


def _validate_schema_family_authority(value: object) -> None:
    family = _mapping(value, "Schema Family Authority")
    _exact(family, _SCHEMA_FAMILY_FIELDS, "Schema Family Authority")
    rows = family["schemas"]
    if (
        family["schema_version"] != 2
        or family["suite_generation"] != "ghb-calibration-v2"
        or not isinstance(rows, list)
        or len(rows) != len(_SCHEMA_FAMILIES)
    ):
        _fail("Schema Family Authority is invalid")
    actual: list[str] = []
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"Schema Family row[{index}]")
        _exact(row, _SCHEMA_ROW_FIELDS, f"Schema Family row[{index}]")
        if row["schema_version"] != 2:
            _fail("Schema Family contains a non-v2 Schema")
        _require_digest(row["digest"], "Schema Family digest")
        actual.append(str(row["family"]))
    if tuple(actual) != _SCHEMA_FAMILIES:
        _fail("Schema Family is not the exact ordered v2 four")


def _validate_revocation_authority(value: object) -> None:
    registry = _mapping(value, "Generation revocation Authority")
    _exact(registry, _REVOCATION_FIELDS, "Generation revocation Authority")
    rows = registry["records"]
    if registry["registry_version"] != 1 or not isinstance(rows, list):
        _fail("Generation revocation Authority is invalid")
    actual: list[tuple[object, object, object]] = []
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"Revocation row[{index}]")
        _exact(row, _REVOCATION_ROW_FIELDS, f"Revocation row[{index}]")
        actual.append(
            (
                row["generation"],
                row["status"],
                row["replacement_generation"],
            )
        )
    if tuple(actual) != _EXPECTED_REVOCATION_ROWS:
        _fail("Generation revocation state is not the frozen v2 state")


def _validate_crosswalk_authority(value: object) -> None:
    crosswalk = _mapping(value, "Trial Crosswalk Authority")
    _exact(crosswalk, _CROSSWALK_FIELDS, "Trial Crosswalk Authority")
    if (
        crosswalk["schema_version"] != 2
        or crosswalk["suite_generation"] != "ghb-calibration-v2"
        or crosswalk["semantic_profile"] != "phase1a-hardening-v2"
        or not isinstance(crosswalk["execution_rows"], list)
        or not isinstance(crosswalk["rows"], list)
        or digest_value(crosswalk["rows"]) != _V2_OUTCOME_ROWS_DIGEST
    ):
        _fail("Trial Crosswalk Authority is not the frozen v2 contract")
    actual_rows: list[
        tuple[object, object, object, tuple[object, ...]]
    ] = []
    for index, raw_row in enumerate(crosswalk["execution_rows"]):
        row = _mapping(raw_row, f"v2 Crosswalk execution row[{index}]")
        _exact(
            row,
            _CROSSWALK_EXECUTION_ROW_FIELDS,
            f"v2 Crosswalk execution row[{index}]",
        )
        provenance = _mapping(
            row["provenance_match"],
            f"v2 Crosswalk provenance[{index}]",
        )
        decision = _mapping(
            row["decision"],
            f"v2 Crosswalk decision[{index}]",
        )
        _exact(
            provenance,
            _CROSSWALK_PROVENANCE_FIELDS,
            f"v2 Crosswalk provenance[{index}]",
        )
        _exact(
            decision,
            frozenset(_CROSSWALK_DECISION_FIELDS),
            f"v2 Crosswalk decision[{index}]",
        )
        actual_rows.append(
            (
                row["event_class"],
                provenance["origin"],
                provenance["reason_code"],
                tuple(
                    decision[field]
                    for field in _CROSSWALK_DECISION_FIELDS
                ),
            )
        )
    if tuple(actual_rows) != _EXPECTED_V2_PROVENANCE_ROWS:
        _fail("Trial Crosswalk provenance rows are not exact and unique")


def _validate_nonpolicy_authority(
    values: Mapping[str, Mapping[str, object]],
) -> None:
    _validate_crosswalk_authority(values["trial_crosswalk"])
    _validate_revocation_authority(
        values["generation_revocation_registry"]
    )
    _validate_runtime_authority(values["runtime_closure"])
    _validate_schema_family_authority(values["schema_family"])
    catalog = values["critical_mutation_catalog"]
    _exact(catalog, _MUTATION_CATALOG_FIELDS, "Critical Mutation catalog")
    if (
        catalog["schema_version"] != 2
        or catalog["suite_generation"] != "ghb-calibration-v2"
        or not isinstance(catalog["mutations"], list)
    ):
        _fail("Critical Mutation catalog is invalid")
    actual_rows: list[tuple[object, object, object, object]] = []
    for index, raw_row in enumerate(catalog["mutations"]):
        row = _mapping(raw_row, f"Critical Mutation row[{index}]")
        _exact(
            row,
            _MUTATION_ROW_FIELDS,
            f"Critical Mutation row[{index}]",
        )
        actual_rows.append(
            (
                row["mutation_id"],
                row["category"],
                row["target_role"],
                row["expected_rejection_code"],
            )
        )
    if tuple(actual_rows) != _EXPECTED_MUTATION_ROWS:
        _fail("Critical Mutation catalog is not the frozen ordered catalog")


def _validate_leaf_metadata(
    *,
    leaf_kind: object,
    media_type: object,
    role: object,
) -> None:
    if (
        leaf_kind not in _LEAF_KINDS
        or not isinstance(media_type, str)
        or not media_type
        or media_type.strip() != media_type
        or not isinstance(role, str)
        or _LEAF_ROLE.fullmatch(role) is None
        or role in _DERIVED_LEAF_ROLES
    ):
        _fail("observational leaf metadata is invalid")
    if leaf_kind == "process_exit_fact":
        valid = role == "process-exit-fact" and media_type == _PROCESS_MEDIA
    elif leaf_kind == "safe_workspace_snapshot":
        valid = role == "workspace-snapshot" and media_type == _SNAPSHOT_MEDIA
    elif leaf_kind == "host_captured_bytes":
        valid = (
            role == "materialized-episode-input"
            and media_type == _MATERIALIZED_MEDIA
        ) or (
            role == "broker-transport-fact"
            and media_type == _BROKER_TRANSPORT_MEDIA
        ) or (
            _BROKER_EVENT_ROLE.fullmatch(role) is not None
            and media_type == _BROKER_EVENT_MEDIA
        )
    else:
        valid = (
            leaf_kind in _GENERIC_LEAF_MEDIA
            and media_type == _GENERIC_LEAF_MEDIA[leaf_kind]
            and role not in _RESERVED_HOST_ROLES
            and _BROKER_EVENT_ROLE.fullmatch(role) is None
        )
    if not valid:
        _fail("observational leaf kind/media/role binding is invalid")


def _leaf(value: object, expected_run_id: str) -> dict[str, object]:
    leaf = _mapping(value, "observational leaf")
    _exact(leaf, _LEAF_FIELDS, "observational leaf")
    if leaf["record_type"] != "observational_leaf":
        _fail("observational leaf record_type is invalid")
    _validate_leaf_metadata(
        leaf_kind=leaf["leaf_kind"],
        media_type=leaf["media_type"],
        role=leaf["role"],
    )
    body = {field: leaf[field] for field in _LEAF_BODY_FIELDS}
    if digest_value(body) != leaf["leaf_digest"]:
        _fail("observational leaf digest mismatch")
    identity = _mapping(leaf["identity"], "leaf identity")
    _exact(identity, _IDENTITY_FIELDS, "leaf identity")
    if (
        identity["generation"] != "ghb-calibration-v2"
        or identity["run_id"] != expected_run_id
        or identity["channel_mode"] not in {"rpc", "broker"}
    ):
        _fail("observational leaf identity mismatch")
    return dict(leaf)


def _artifact_values(
    closure_values: Mapping[str, object],
) -> tuple[
    dict[str, list[dict[str, object]]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
    dict[str, Mapping[str, object]],
]:
    ordered_leaves: dict[
        str, list[tuple[str, dict[str, object]]]
    ] = {}
    candidates: dict[str, Mapping[str, object]] = {}
    run_indices: dict[str, Mapping[str, object]] = {}
    crosswalks: dict[str, Mapping[str, object]] = {}
    reservations: dict[str, Mapping[str, object]] = {}
    for raw in closure_values.values():
        value = _mapping(raw, "Formal record")
        record_type = value.get("record_type")
        if record_type == "run_reservation":
            run_id = value.get("run_id")
            body = value.get("reservation")
            if (
                not isinstance(run_id, str)
                or not isinstance(body, Mapping)
                or run_id in reservations
            ):
                _fail("Run reservation binding is invalid or duplicate")
            reservations[run_id] = body
            continue
        if record_type == "run_index":
            run_id = value.get("run_id")
            if isinstance(run_id, str):
                run_indices[run_id] = value
            continue
        if (
            record_type == "run_artifact"
            and value.get("artifact_role") == "crosswalk_decision"
        ):
            run_id = value.get("run_id")
            payload = value.get("value")
            if (
                not isinstance(run_id, str)
                or not isinstance(payload, Mapping)
                or run_id in crosswalks
            ):
                _fail("Run CrosswalkDecision binding is invalid or duplicate")
            crosswalks[run_id] = payload
            continue
        if (
            record_type != "run_artifact"
            or value.get("artifact_role") != "run_artifact"
        ):
            continue
        run_id = value.get("run_id")
        if not isinstance(run_id, str):
            _fail("run Artifact is missing run_id")
        payload = value.get("value")
        if isinstance(payload, Mapping) and payload.get(
            "record_type"
        ) == "observational_leaf":
            artifact_id = value.get("artifact_id")
            if not isinstance(artifact_id, str) or not artifact_id:
                _fail("observational leaf Artifact ID is invalid")
            ordered_leaves.setdefault(run_id, []).append(
                (artifact_id, _leaf(payload, run_id))
            )
        elif isinstance(payload, Mapping) and payload.get(
            "record_type"
        ) == "evaluator_a_candidate":
            if run_id in candidates:
                _fail("Run contains duplicate Evaluator A candidate")
            candidates[run_id] = payload
        else:
            _fail("Run Artifact is not a raw leaf or Evaluator A candidate")
    leaves = {
        run_id: [
            leaf
            for _, leaf in sorted(
                selected,
                key=lambda item: item[0],
            )
        ]
        for run_id, selected in ordered_leaves.items()
    }
    return leaves, candidates, run_indices, crosswalks, reservations


def _campaign_effective_runs(
    raw_campaign: object,
    reservations: Mapping[str, Mapping[str, object]],
    included_runs: set[str],
    excluded_runs: set[str],
    raw_replacements: object,
) -> dict[str, str]:
    campaign = _mapping(raw_campaign, "campaign requirements")
    slots = campaign.get("logical_slots")
    if not isinstance(slots, list):
        _fail("campaign logical_slots must be an array")
    if set(reservations) != included_runs | excluded_runs:
        _fail("Run reservations do not equal completed Runs")
    if not isinstance(raw_replacements, list):
        _fail("campaign replacements must be an array")

    replacements: dict[str, str] = {}
    targets: set[str] = set()
    for index, raw_replacement in enumerate(raw_replacements):
        replacement = _mapping(
            raw_replacement,
            f"replacement[{index}]",
        )
        source = replacement.get("source_run_id")
        target = replacement.get("replacement_run_id")
        if (
            not isinstance(source, str)
            or not isinstance(target, str)
            or source in replacements
            or target in targets
        ):
            _fail("Campaign replacement relation is not unique")
        replacements[source] = target
        targets.add(target)
    if set(replacements) != excluded_runs or not targets <= included_runs:
        _fail("Every excluded Run requires one included replacement")

    effective_by_slot: dict[str, str] = {}

    def assign(slot: Mapping[str, object], run_id: str) -> None:
        slot_id = slot.get("slot_id")
        if not isinstance(slot_id, str) or slot_id in effective_by_slot:
            _fail("Logical slot does not have exactly one effective Run")
        effective_by_slot[slot_id] = run_id

    for run_id in sorted(included_runs - targets):
        assign(
            _primary_slot_for_reservation(
                campaign,
                reservations[run_id],
            ),
            run_id,
        )
    for source in sorted(replacements):
        target = replacements[source]
        source_slot = _primary_slot_for_reservation(
            campaign,
            reservations[source],
        )
        source_reservation = reservations[source]
        target_reservation = reservations[target]
        if (
            target_reservation.get("task_id")
            != source_reservation.get("task_id")
            or target_reservation.get("arm")
            != source_reservation.get("arm")
            or target_reservation.get("trial_descriptor_digest")
            != source_reservation.get("trial_descriptor_digest")
            or type(source_reservation.get("attempt")) is not int
            or type(target_reservation.get("attempt")) is not int
            or target_reservation["attempt"] <= source_reservation["attempt"]
        ):
            _fail("Replacement target does not inherit source slot")
        assign(source_slot, target)

    expected_slot_ids = {
        str(_mapping(slot, "logical slot").get("slot_id"))
        for slot in slots
    }
    if set(effective_by_slot) != expected_slot_ids:
        _fail("Campaign logical-slot coverage is incomplete")
    if set(effective_by_slot.values()) != included_runs:
        _fail("Effective included Run set is not exact")
    return effective_by_slot


def _recompute_mutation_gate(
    definition: Mapping[str, object],
    mutation_input: Mapping[str, object],
    rejection_fact: Mapping[str, object],
) -> _GateResult:
    mutation_id = ""
    vector_id = ""
    run_id = ""
    input_digest = ""
    rejection_digest = ""
    actual: bool | None = None
    status = "invalid"
    reasons: tuple[str, ...] = ("mutation_evidence_invalid",)
    try:
        selected_definition = _mapping(
            definition,
            "Mutation definition",
        )
        _exact(
            selected_definition,
            _MUTATION_ROW_FIELDS,
            "Mutation definition",
        )
        definition_tuple = (
            selected_definition["mutation_id"],
            selected_definition["category"],
            selected_definition["target_role"],
            selected_definition["expected_rejection_code"],
        )
        if definition_tuple not in _EXPECTED_MUTATION_ROWS:
            _fail("Mutation definition is not in the frozen catalog")
        mutation_id = str(selected_definition["mutation_id"])

        raw_input = _mapping(mutation_input, "Mutation input leaf")
        raw_rejection = _mapping(
            rejection_fact,
            "Mutation rejection leaf",
        )
        input_identity = _mapping(
            raw_input.get("identity"),
            "Mutation input identity",
        )
        raw_run_id = input_identity.get("run_id")
        if not isinstance(raw_run_id, str) or not raw_run_id:
            _fail("Mutation input Run identity is invalid")
        run_id = raw_run_id
        selected_input = _leaf(raw_input, run_id)
        selected_rejection = _leaf(raw_rejection, run_id)
        if (
            selected_input["leaf_kind"] != "mutation_input"
            or selected_rejection["leaf_kind"]
            != "verifier_execution_fact"
        ):
            _fail("Mutation evidence leaf kinds are invalid")
        input_digest = str(selected_input["leaf_digest"])
        rejection_digest = str(selected_rejection["leaf_digest"])
        input_payload = _mapping(
            selected_input["payload"],
            "Mutation input payload",
        )
        fact_payload = _mapping(
            selected_rejection["payload"],
            "Mutation rejection payload",
        )
        _exact(
            input_payload,
            frozenset(
                {
                    "category",
                    "mutation_id",
                    "vector_id",
                    "mutated_value_digest",
                    "target_digest",
                    "target_role",
                }
            ),
            "Mutation input payload",
        )
        _exact(
            fact_payload,
            frozenset(
                {
                    "actual_rejection_code",
                    "mutation_id",
                    "mutation_input_digest",
                    "vector_id",
                }
            ),
            "Mutation rejection payload",
        )
        _require_digest(
            input_payload["mutated_value_digest"],
            "Mutation mutated_value_digest",
        )
        _require_digest(
            input_payload["target_digest"],
            "Mutation target_digest",
        )
        vector_id = str(input_payload["vector_id"])
        if vector_id not in expected_mutation_vector_ids(mutation_id):
            _fail("Mutation vector is not in the frozen ordered set")
        if (
            input_payload["mutation_id"] != mutation_id
            or input_payload["category"]
            != selected_definition["category"]
            or input_payload["target_role"]
            != selected_definition["target_role"]
            or fact_payload["mutation_id"] != mutation_id
            or fact_payload["vector_id"] != vector_id
            or fact_payload["mutation_input_digest"] != input_digest
        ):
            _fail("Mutation evidence does not bind its definition")
        actual = (
            fact_payload["actual_rejection_code"]
            == selected_definition["expected_rejection_code"]
        )
        if actual:
            status = "pass"
            reasons = ()
        else:
            status = "fail"
            reasons = ("mutation_rejection_mismatch",)
    except (VerifierContractError, TypeError, ValueError):
        actual = None
        status = "invalid"
        reasons = ("mutation_evidence_invalid",)

    payload = {
        "actual_boolean": actual,
        "gate_id": (
            f"mutation-integrity:{mutation_id}:{vector_id}"
            if mutation_id and vector_id
            else "mutation-integrity:invalid"
        ),
        "ordered_leaf_digests": [
            digest
            for digest in (input_digest, rejection_digest)
            if digest
        ],
        "predicate_id": "mutation_rejection_matches",
        "reason_codes": list(reasons),
        "run_id": run_id,
        "status": status,
    }
    return _GateResult(
        gate_id=str(payload["gate_id"]),
        claim_type="instrument_integrity",
        run_id=run_id,
        predicate_id="mutation_rejection_matches",
        actual_boolean=actual,
        status=status,
        reason_codes=reasons,
        ordered_leaf_digests=tuple(
            payload["ordered_leaf_digests"]  # type: ignore[arg-type]
        ),
        object_digest=digest_value(payload),
    )


def _mutation_gate_status(
    *,
    slots_by_id: Mapping[str, Mapping[str, object]],
    effective_by_slot: Mapping[str, str],
    leaves_by_run: Mapping[str, Sequence[Mapping[str, object]]],
) -> tuple[str, tuple[str, ...]]:
    catalog_by_id = {
        mutation_id: (category, target_role, rejection_code)
        for (
            mutation_id,
            category,
            target_role,
            rejection_code,
        ) in _EXPECTED_MUTATION_ROWS
    }
    mutation_slots = [
        (slot_id, slot)
        for slot_id, slot in slots_by_id.items()
        if slot.get("cohort") == "critical_mutation"
    ]
    if len(mutation_slots) != len(catalog_by_id):
        return "inconclusive", ("mutation_results_missing",)

    seen: set[str] = set()
    for slot_id, slot in mutation_slots:
        prefix = "mutation-"
        if not slot_id.startswith(prefix):
            return "invalid", ("mutation_slot_invalid",)
        mutation_id = slot_id[len(prefix) :]
        expected = catalog_by_id.get(mutation_id)
        run_id = effective_by_slot.get(slot_id)
        if expected is None or run_id is None:
            return "invalid", ("mutation_slot_invalid",)
        leaves = leaves_by_run.get(run_id, ())
        category, target_role, rejection_code = expected
        vector_ids = expected_mutation_vector_ids(mutation_id)
        if len(leaves) != len(vector_ids) * 2:
            return "inconclusive", ("mutation_vector_set_incomplete",)
        definition = {
            "mutation_id": mutation_id,
            "category": category,
            "target_role": target_role,
            "expected_rejection_code": rejection_code,
        }
        for index, expected_vector_id in enumerate(vector_ids):
            mutation_input = leaves[index * 2]
            rejection_fact = leaves[index * 2 + 1]
            if (
                mutation_input.get("leaf_kind") != "mutation_input"
                or rejection_fact.get("leaf_kind")
                != "verifier_execution_fact"
            ):
                return "invalid", ("mutation_vector_order_drift",)
            input_payload = mutation_input.get("payload")
            fact_payload = rejection_fact.get("payload")
            if (
                not isinstance(input_payload, Mapping)
                or not isinstance(fact_payload, Mapping)
                or input_payload.get("vector_id") != expected_vector_id
                or fact_payload.get("vector_id") != expected_vector_id
            ):
                return "invalid", ("mutation_vector_order_drift",)
            result = _recompute_mutation_gate(
                definition,
                mutation_input,
                rejection_fact,
            )
            if result.status != "pass":
                return result.status, result.reason_codes
        seen.add(mutation_id)
    if seen != set(catalog_by_id):
        return "inconclusive", ("mutation_results_missing",)
    return "pass", ()


def _negative_process_provenance(
    leaf: Mapping[str, object],
) -> tuple[str, str]:
    payload = _mapping(
        leaf.get("payload"),
        "negative process_exit_fact payload",
    )
    _exact(
        payload,
        _NEGATIVE_PROCESS_FIELDS,
        "negative process_exit_fact payload",
    )
    identity = _mapping(
        payload["identity"],
        "negative process identity",
    )
    leaf_identity = _mapping(
        leaf.get("identity"),
        "negative process leaf identity",
    )
    _exact(identity, _IDENTITY_FIELDS, "negative process identity")
    if identity != leaf_identity:
        _fail("Negative process identity does not bind its leaf")

    failure = _mapping(payload["failure"], "negative process failure")
    _exact(
        failure,
        _NEGATIVE_FAILURE_FIELDS,
        "negative process failure",
    )
    origin = failure["origin"]
    reason_code = failure["reason_code"]
    if (
        origin not in {"candidate", "kernel", "launcher", "runner"}
        or not isinstance(reason_code, str)
        or not reason_code
        or reason_code.strip() != reason_code
    ):
        _fail("Negative process failure provenance is invalid")
    _require_digest(
        failure["detail_digest"],
        "negative process failure detail_digest",
    )

    namespace_id = payload["namespace_id"]
    residual = payload["residual_processes"]
    if (
        not isinstance(namespace_id, str)
        or not namespace_id
        or payload["observation_source"]
        not in {"issued_execution", "session_lifecycle"}
        or isinstance(residual, bool)
        or not isinstance(residual, int)
        or residual < 0
        or not isinstance(payload["resource_readback"], Mapping)
    ):
        _fail("Negative process observation is invalid")

    transport_digest = payload["transport_fact_digest"]
    if transport_digest is not None:
        _require_digest(
            transport_digest,
            "negative process transport_fact_digest",
        )
    transport_required = (
        origin == "runner"
        and reason_code
        in {"rpc_transport_failed", "broker_transport_failed"}
    )
    if transport_required != (transport_digest is not None):
        _fail("Negative process transport provenance conflicts")

    close = _mapping(payload["session_close"], "Session close Fact")
    _exact(close, _SESSION_CLOSE_FIELDS, "Session close Fact")
    close_identity = _mapping(
        close["case_identity"],
        "Session close identity",
    )
    _exact(
        close_identity,
        _IDENTITY_FIELDS,
        "Session close identity",
    )
    unsigned_close = {
        field: close[field] for field in _SESSION_CLOSE_UNSIGNED_FIELDS
    }
    boolean_fields = (
        "cleanup_completed",
        "closed_clean",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "snapshot_done",
        "stderr_join_completed",
        "stdout_join_completed",
    )
    if (
        close_identity != identity
        or close["namespace_id"] != namespace_id
        or digest_value(unsigned_close) != close["object_digest"]
        or any(type(close[field]) is not bool for field in boolean_fields)
        or close["cleanup_completed"] is not True
        or close["launcher_wait_completed"] is not True
        or close["launcher_stderr_join_completed"] is not True
        or close["launcher_stdout_join_completed"] is not True
        or close["stderr_join_completed"] is not True
        or close["stdout_join_completed"] is not True
        or (
            close["launcher_returncode"] is not None
            and type(close["launcher_returncode"]) is not int
        )
        or (
            close["body_exception"] is not None
            and (
                not isinstance(close["body_exception"], str)
                or not close["body_exception"]
            )
        )
        or not isinstance(close["details"], list)
        or any(not isinstance(item, str) for item in close["details"])
        or isinstance(close["snapshot_done_bytes_sent"], bool)
        or not isinstance(close["snapshot_done_bytes_sent"], int)
        or close["snapshot_done_bytes_sent"] < 0
    ):
        _fail("Negative process Session close Fact conflicts")
    _require_digest(
        close["materialized_input_digest"],
        "Session close materialized_input_digest",
    )
    if residual != 0:
        _fail("Independent replacement provenance has residual processes")
    return str(origin), str(reason_code)


def _crosswalk_replacement_status(
    *,
    excluded_runs: set[str],
    leaves_by_run: Mapping[str, Sequence[Mapping[str, object]]],
    crosswalks: Mapping[str, Mapping[str, object]],
    raw_crosswalk: object,
) -> tuple[str, tuple[str, ...]]:
    if not excluded_runs:
        return "pass", ()
    crosswalk = _mapping(raw_crosswalk, "Trial Crosswalk Authority")
    raw_rows = crosswalk.get("execution_rows")
    if not isinstance(raw_rows, list):
        return "invalid", ("crosswalk_provenance_rows_invalid",)
    for run_id in sorted(excluded_runs):
        leaves = leaves_by_run.get(run_id, ())
        if any(
            leaf.get("leaf_kind")
            in {"oracle_literal", "mutation_input", "safe_workspace_snapshot"}
            for leaf in leaves
        ):
            _fail("Excluded source contains synthetic business evidence")
        process_facts = [
            leaf
            for leaf in leaves
            if leaf.get("leaf_kind") == "process_exit_fact"
        ]
        if len(process_facts) != 1 or len(leaves) != 1:
            return "inconclusive", ("independent_infra_provenance_missing",)
        try:
            origin, reason_code = _negative_process_provenance(
                process_facts[0]
            )
        except VerifierContractError:
            return "invalid", ("independent_infra_provenance_invalid",)
        matching: list[Mapping[str, object]] = []
        for raw_row in raw_rows:
            row = _mapping(raw_row, "v2 Crosswalk execution row")
            provenance = _mapping(
                row.get("provenance_match"),
                "v2 Crosswalk provenance",
            )
            if (
                provenance.get("origin") == origin
                and provenance.get("reason_code") == reason_code
            ):
                matching.append(row)
        if len(matching) != 1:
            return "invalid", ("failure_provenance_not_unique",)
        decision = _mapping(
            matching[0].get("decision"),
            "v2 Crosswalk matched decision",
        )
        if decision.get("replacement_allowed") is not True:
            return "fail", ("candidate_failure_laundering",)
        if dict(decision) != dict(crosswalks[run_id]):
            return "fail", ("crosswalk_decision_drift",)
    return "pass", ()


def _selector_match(
    leaf: Mapping[str, object],
    selector: Mapping[str, object],
) -> bool:
    return all(leaf.get(field) == selector[field] for field in _SELECTOR_FIELDS)


def _merge_context(
    destination: dict[str, object],
    source: Mapping[str, object],
    label: str,
) -> None:
    for key, value in source.items():
        if key not in destination:
            destination[key] = value
        elif isinstance(destination[key], Mapping) and isinstance(value, Mapping):
            child = dict(destination[key])  # type: ignore[arg-type]
            _merge_context(child, value, f"{label}.{key}")
            destination[key] = child
        elif canonical_bytes(destination[key]) != canonical_bytes(value):
            _fail(f"Predicate context conflicts at {label}.{key}")


def _context(leaves: Sequence[Mapping[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for leaf in leaves:
        payload = leaf["payload"]
        if not isinstance(payload, Mapping):
            continue
        fragment = payload.get("predicate_context")
        if fragment is not None:
            _merge_context(
                result,
                _mapping(fragment, "predicate_context"),
                str(leaf["role"]),
            )
    return result


def _gate_result(
    gate: Mapping[str, object],
    run_id: str,
    leaves: Sequence[Mapping[str, object]],
    authority_digests: Mapping[str, str],
    evaluator_a_digest: str,
    verifier_digest: str,
) -> _GateResult:
    selected: list[Mapping[str, object]] = []
    selection_reason: str | None = None
    for raw_selector in gate["ordered_leaf_selectors"]:  # type: ignore[union-attr]
        selector = _mapping(raw_selector, "ordered leaf selector")
        matching = [leaf for leaf in leaves if _selector_match(leaf, selector)]
        if not matching:
            selection_reason = "required_evidence_unavailable"
            continue
        if len(matching) != 1:
            selection_reason = "required_evidence_ambiguous"
            continue
        selected.append(matching[0])
    if selection_reason is None and any(
        leaf["leaf_kind"] == "verifier_execution_fact"
        for leaf in selected
    ):
        _fail("Verifier execution facts cannot feed a business Gate")
    ordered_digests = [str(leaf["leaf_digest"]) for leaf in selected]
    actual: bool | None
    if selection_reason is not None:
        actual = None
        status = "invalid"
        reasons = (selection_reason,)
    else:
        try:
            actual = predicates_v2.evaluate_predicate(
                gate["predicate_expression"],
                _context(selected),
            )
        except (
            PredicateError,
            CanonicalContractError,
            TypeError,
            ValueError,
        ):
            actual = None
        expected = gate["expected_boolean"]
        if actual is None:
            status = "invalid"
            reasons = ("predicate_evaluation_invalid",)
        elif actual is expected:
            status = "pass"
            reasons = ()
        else:
            status = "fail"
            reasons = ("predicate_mismatch",)
    payload = {
        "actual_boolean": actual,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "evaluator_a_implementation_digest": evaluator_a_digest,
        "gate_id": gate["gate_id"],
        "ordered_leaf_digests": ordered_digests,
        "predicate_id": gate["predicate_id"],
        "reason_codes": list(reasons),
        "run_id": run_id,
        "status": status,
        "verifier_b_implementation_digest": verifier_digest,
    }
    return _GateResult(
        gate_id=str(gate["gate_id"]),
        claim_type=str(gate["claim_type"]),
        run_id=run_id,
        predicate_id=str(gate["predicate_id"]),
        actual_boolean=actual,
        status=status,
        reason_codes=reasons,
        ordered_leaf_digests=tuple(ordered_digests),
        object_digest=digest_value(payload),
    )


PredicateError = predicates_v2.PredicateContractError


def _i2(
    record: FrozenI2ReviewRecord | None,
    suite: Mapping[str, object],
    suite_digest: str,
) -> tuple[str, str]:
    if record is None:
        return digest_value(None), "inconclusive"
    if not isinstance(record, FrozenI2ReviewRecord):
        _fail("i2_review_record must be FrozenI2ReviewRecord or None")
    if not isinstance(record.canonical_bytes, bytes):
        _fail("I2 Review Record canonical_bytes must be bytes")
    value = _strict_json(record.canonical_bytes, "I2 Review Record")
    _exact(value, _I2_FIELDS, "I2 Review Record")
    body = {key: item for key, item in value.items() if key != "record_digest"}
    actual_digest = digest_value(body)
    if (
        _require_digest(record.digest, "I2 Review Record digest")
        != actual_digest
        or value["record_digest"] != actual_digest
    ):
        _fail("I2 Review Record digest mismatch")
    authority = _mapping(suite["authority_digests"], "Suite authority_digests")
    if (
        value["record_type"] != "calibration_i2_review"
        or value["suite_generation"] != suite["generation"]
        or value["suite_manifest_digest"] != suite_digest
        or value["base_sha"] != suite["benchmark_base_commit"]
        or value["head_sha"] != suite["benchmark_head_commit"]
        or value["signature_mode"] != "local-unsigned"
        or value["verdict"] != "pass"
        or value["unresolved_findings"] != []
        or not isinstance(value["reviewer_identity"], str)
        or not value["reviewer_identity"]
        or value["reviewer_identity"].strip()
        != value["reviewer_identity"]
        or not isinstance(value["review_method"], str)
        or not value["review_method"]
        or value["review_method"].strip() != value["review_method"]
        or not isinstance(value["reviewed_at"], str)
        or _TIMESTAMP.fullmatch(value["reviewed_at"]) is None
    ):
        _fail("I2 Review Record verdict or Suite binding is invalid")
    if any(value[field] != authority.get(field) for field in _I2_AUTHORITY_FIELDS):
        _fail("I2 Review Record component digest drifted")
    tasks = value["covered_task_ids"]
    if (
        not isinstance(tasks, list)
        or any(not isinstance(task, str) or _TASK.fullmatch(task) is None for task in tasks)
        or len(tasks) != len(set(tasks))
        or not _CRITICAL_TASKS.issubset(tasks)
    ):
        _fail("I2 Review Record task coverage is invalid")
    return actual_digest, "pass"


def _synthetic_gate_digest(
    *,
    gate_id: str,
    status: str,
    reason_codes: Sequence[str],
    verifier_digest: str,
) -> str:
    return digest_value(
        {
            "actual_boolean": True if status == "pass" else None,
            "gate_id": gate_id,
            "reason_codes": list(reason_codes),
            "status": status,
            "verifier_b_implementation_digest": verifier_digest,
        }
    )


def _compare_candidate(
    evaluator_a_candidate: object,
    gates: Sequence[_GateResult],
    expected_implementation_digest: str,
) -> None:
    if (
        getattr(
            evaluator_a_candidate,
            "evaluator_a_implementation_digest",
            None,
        )
        != expected_implementation_digest
    ):
        _fail("Evaluator A candidate implementation binding drifted")
    raw_gates = getattr(evaluator_a_candidate, "gate_results", None)
    if not isinstance(raw_gates, tuple):
        _fail("Evaluator A candidate must expose a frozen gate_results tuple")
    expected = [
        (
            gate.gate_id,
            gate.predicate_id,
            gate.actual_boolean,
            gate.status,
        )
        for gate in gates
    ]
    actual = [
        (
            getattr(gate, "gate_id", None),
            getattr(gate, "predicate_id", None),
            getattr(gate, "actual_boolean", None),
            getattr(gate, "status", None),
        )
        for gate in raw_gates
    ]
    if actual != expected:
        _fail("Evaluator A and Verifier B business results disagree")


def _evaluate_under_lock(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None,
) -> tuple[_EvidenceEvaluation, VerifiedGenerationClosure]:
    (
        closure,
        suite,
        closure_values,
        generation_index,
    ) = _verify_generation_closure_under_lock(
        handle,
        expected_generation,
        expected_suite_digest,
    )
    values, authority_digests = _validated_authorities(
        authority_inputs,
        suite,
        expected_suite_digest,
    )
    gates = _validated_policy(values["instrument_policy"])
    _validate_registry(values["predicate_registry"])
    _validate_nonpolicy_authority(values)
    own_digest = _implementation_digest()
    suite_authority = _mapping(
        suite["authority_digests"],
        "Suite authority_digests",
    )
    if suite_authority.get("verifier_b_digest") != own_digest:
        _fail("Verifier B implementation digest does not match the Suite")
    evaluator_digest = _require_digest(
        suite_authority.get("evaluator_a_digest"),
        "Suite evaluator_a_digest",
    )
    (
        leaves_by_run,
        stored_candidates,
        run_indices,
        crosswalks,
        reservations,
    ) = _artifact_values(closure_values)
    raw_included = generation_index["included_run_ids"]
    raw_excluded = generation_index["excluded_run_ids"]
    if (
        not isinstance(raw_included, list)
        or not raw_included
        or not isinstance(raw_excluded, list)
    ):
        _fail("Verifier requires a non-empty included Run set")
    included_runs = set(raw_included)
    excluded_runs = set(raw_excluded)
    completed_runs = included_runs | excluded_runs
    policy = _mapping(
        values["instrument_policy"],
        "instrument policy",
    )
    campaign = _mapping(
        policy["campaign_requirements"],
        "campaign requirements",
    )
    effective_by_slot = _campaign_effective_runs(
        campaign,
        reservations,
        included_runs,
        excluded_runs,
        generation_index["replacements"],
    )
    slots_by_id = {
        str(slot["slot_id"]): slot
        for raw_slot in campaign["logical_slots"]  # type: ignore[union-attr]
        for slot in (_mapping(raw_slot, "logical slot"),)
    }
    slot_id_by_run = {
        run_id: slot_id for slot_id, run_id in effective_by_slot.items()
    }
    run_sets = {
        "completed": set(run_indices),
        "CrosswalkDecision": set(crosswalks),
    }
    for label, run_set in run_sets.items():
        if run_set != completed_runs:
            _fail(f"{label} Run set does not exactly match completed Runs")

    required_leaf_runs = set(included_runs)
    if not required_leaf_runs <= set(leaves_by_run):
        _fail("Every effective Run requires observational evidence")
    if not set(leaves_by_run) <= completed_runs:
        _fail("Observational leaf belongs to an unknown Run")

    business_runs = {
        run_id
        for run_id in included_runs
        if slots_by_id[slot_id_by_run[run_id]]["required_gate_ids"]
    }
    if set(stored_candidates) != business_runs:
        _fail(
            "Evaluator A candidate Run set does not exactly match "
            "business-applicable Runs"
        )

    gate_by_id = {str(gate["gate_id"]): gate for gate in gates}
    ordered_gates: list[_GateResult] = []
    for gate in gates:
        gate_id = str(gate["gate_id"])
        applicable_runs = sorted(
            run_id
            for run_id in business_runs
            if gate_id
            in slots_by_id[slot_id_by_run[run_id]]["required_gate_ids"]
        )
        for run_id in applicable_runs:
            leaves = leaves_by_run[run_id]
            ordered_gates.append(
                _gate_result(
                    gate,
                    run_id,
                    leaves,
                    authority_digests,
                    evaluator_digest,
                    own_digest,
                )
            )

    agreement_status = "pass"
    agreement_reasons: tuple[str, ...] = ()
    for run_id in sorted(business_runs):
        run_gates = [
            gate for gate in ordered_gates if gate.run_id == run_id
        ]
        candidate = stored_candidates.get(run_id)
        if candidate is None:
            _fail("Run is missing its Evaluator A candidate Artifact")
        _exact(
            candidate,
            _STORED_CANDIDATE_FIELDS,
            "stored Evaluator A candidate",
        )
        gate_ids = candidate.get("gate_ids")
        statuses = candidate.get("gate_statuses")
        claim_statuses = candidate.get("claim_statuses")
        if (
            candidate.get("record_type") != "evaluator_a_candidate"
            or candidate.get("evaluator_a_implementation_digest")
            != evaluator_digest
            or not isinstance(gate_ids, list)
            or not isinstance(statuses, list)
            or not isinstance(claim_statuses, list)
            or len(gate_ids) != len(statuses)
            or len(gate_ids) != len(set(gate_ids))
            or any(
                not isinstance(status, str) or not status
                for status in claim_statuses
            )
        ):
            _fail("stored Evaluator A candidate is malformed")
        expected_gate_ids = [gate.gate_id for gate in run_gates]
        expected_statuses = [gate.status for gate in run_gates]
        if gate_ids != expected_gate_ids or statuses != expected_statuses:
            # A/B disagreement is a required synthetic Gate, not trusted
            # Producer status.  Keep rebuilding the result but block issuance.
            agreement_status = "fail"
            agreement_reasons = ("evaluator_a_verifier_b_mismatch",)
            break
    for run_id in included_runs - business_runs:
        if run_id in stored_candidates:
            agreement_status = "fail"
            agreement_reasons = (
                "nonapplicable_evaluator_a_candidate",
            )
            break
    if evaluator_a_candidate is not None:
        _compare_candidate(
            evaluator_a_candidate,
            ordered_gates,
            evaluator_digest,
        )

    i2_digest, i2_status = _i2(
        i2_review_record
        if isinstance(i2_review_record, FrozenI2ReviewRecord)
        or i2_review_record is None
        else _fail("invalid I2 input"),
        suite,
        expected_suite_digest,
    )
    mutation_status, mutation_reasons = _mutation_gate_status(
        slots_by_id=slots_by_id,
        effective_by_slot=effective_by_slot,
        leaves_by_run=leaves_by_run,
    )
    crosswalk_status, crosswalk_reasons = (
        _crosswalk_replacement_status(
            excluded_runs=excluded_runs,
            leaves_by_run=leaves_by_run,
            crosswalks=crosswalks,
            raw_crosswalk=values["trial_crosswalk"],
        )
    )
    business_gate_digests = [gate.object_digest for gate in ordered_gates]
    generation_gate_statuses: dict[
        str, tuple[str, tuple[str, ...]]
    ] = {
        "authority-integrity": ("pass", ()),
        "campaign-completeness": ("pass", ()),
        "crosswalk-replacement-integrity": (
            crosswalk_status,
            crosswalk_reasons,
        ),
        "mutation-integrity": (mutation_status, mutation_reasons),
        "evaluator-verifier-agreement": (
            agreement_status,
            agreement_reasons,
        ),
        "post-suite-i2-review": (
            i2_status,
            (
                ()
                if i2_status == "pass"
                else ("pending_external_oracle_review",)
            ),
        ),
    }
    generation_gate_digests = [
        _synthetic_gate_digest(
            gate_id=gate_id,
            status=generation_gate_statuses[gate_id][0],
            reason_codes=generation_gate_statuses[gate_id][1],
            verifier_digest=own_digest,
        )
        for gate_id in _REQUIRED_GENERATION_GATE_IDS
    ]
    gate_digests = [
        *business_gate_digests,
        *generation_gate_digests,
    ]
    instrument_gates = [
        gate
        for gate in ordered_gates
        if gate.claim_type == "instrument_integrity"
    ]
    instrument_statuses = [
        gate.status for gate in instrument_gates
    ] + [
        generation_gate_statuses[gate_id][0]
        for gate_id in _REQUIRED_GENERATION_GATE_IDS
    ]
    if not instrument_gates:
        claim_status = "invalid"
        claim_reasons = ("instrument_gate_missing",)
    elif "invalid" in instrument_statuses:
        claim_status = "invalid"
        claim_reasons = ("required_gate_invalid",)
    elif "fail" in instrument_statuses:
        claim_status = "fail"
        claim_reasons = ("required_gate_failed",)
    elif "inconclusive" in instrument_statuses:
        claim_status = "inconclusive"
        claim_reasons = ("required_gate_inconclusive",)
    else:
        claim_status = "pass"
        claim_reasons = ()
    instrument_gate_digests = [
        gate.object_digest for gate in instrument_gates
    ] + generation_gate_digests
    instrument_claim = digest_value(
        {
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "gate_result_digests": instrument_gate_digests,
            "reason_codes": list(claim_reasons),
            "status": claim_status,
        }
    )
    trajectory_gates = [
        gate
        for gate in ordered_gates
        if gate.claim_type == "trajectory_complete_for_attribution"
    ]
    trajectory_gate_ids = {
        gate_id
        for gate_id, gate in gate_by_id.items()
        if gate["claim_type"]
        == "trajectory_complete_for_attribution"
    }
    expected_trajectory_runs = {
        run_id
        for run_id in included_runs
        if trajectory_gate_ids
        & set(
            slots_by_id[slot_id_by_run[run_id]][
                "required_gate_ids"
            ]
        )
    }
    trajectory_run_ids = {gate.run_id for gate in trajectory_gates}
    trajectory_pass = (
        bool(trajectory_gates)
        and trajectory_run_ids == expected_trajectory_runs
        and all(gate.status == "pass" for gate in trajectory_gates)
        and all(
            _mapping(value["validity"], "run validity").get(
                "trajectory_evidence_validity"
            )
            == "complete"
            for run_id, value in run_indices.items()
            if run_id in expected_trajectory_runs
        )
    )
    trajectory_claim = digest_value(
        {
            "claim_id": "trajectory-complete-for-attribution",
            "claim_type": "trajectory_complete_for_attribution",
            "gate_result_digests": [
                gate.object_digest for gate in trajectory_gates
            ],
            "reason_codes": [] if trajectory_pass else ["trajectory_incomplete"],
            "status": "pass" if trajectory_pass else "inconclusive",
        }
    )
    claim_digest_by_type = {
        "instrument_integrity": instrument_claim,
        "trajectory_complete_for_attribution": trajectory_claim,
    }
    claim_order = tuple(
        dict.fromkeys(str(gate["claim_type"]) for gate in gates)
    )
    claim_digests = tuple(
        claim_digest_by_type[claim_type] for claim_type in claim_order
    )
    payload = {
        "authority_tree_digest": suite["authority_tree_digest"],
        "generation": expected_generation,
        "i2_review_record_digest": i2_digest,
        "ordered_claim_result_digests": list(claim_digests),
        "ordered_gate_result_digests": gate_digests,
        "suite_manifest_digest": expected_suite_digest,
        "verified_closure_digest": closure.verified_closure_digest,
        "verifier_b_implementation_digest": own_digest,
    }
    result = VerifiedGenerationResult(
        generation=expected_generation,
        suite_manifest_digest=expected_suite_digest,
        verified_closure_digest=closure.verified_closure_digest,
        authority_tree_digest=str(suite["authority_tree_digest"]),
        i2_review_record_digest=i2_digest,
        verifier_b_implementation_digest=own_digest,
        ordered_gate_result_digests=tuple(gate_digests),
        ordered_claim_result_digests=claim_digests,
        object_digest=digest_value(payload),
    )
    return (
        _EvidenceEvaluation(
            result=result,
            all_required_pass=claim_status == "pass" and trajectory_pass,
        ),
        closure,
    )


def verify_generation_evidence(
    handle: FormalRootView,
    expected_generation: str,
    expected_suite_digest: str,
    authority_inputs: object,
    i2_review_record: object | None,
    evaluator_a_candidate: object | None = None,
) -> VerifiedGenerationResult:
    with held_verification(handle):
        evaluation, _ = _evaluate_under_lock(
            handle,
            expected_generation,
            expected_suite_digest,
            authority_inputs,
            i2_review_record,
            evaluator_a_candidate,
        )
        return evaluation.result


def validate_attestation(
    value: object,
    *,
    expected_result_digest: str | None = None,
) -> Attestation:
    """Validate the six-key envelope without granting issuance authority."""

    selected = _mapping(value, "Attestation")
    _exact(selected, _ATTESTATION_FIELDS, "Attestation")
    for field in (
        "suite_manifest_digest",
        "generation_index_digest",
        "verified_closure_digest",
        "verified_generation_result_digest",
    ):
        _require_digest(selected[field], f"Attestation.{field}")
    generation = selected["generation"]
    if generation != "ghb-calibration-v2":
        _fail("Attestation literal binding is invalid")
    expected_index_name = (
        "generation--"
        + hashlib.sha256(str(generation).encode("utf-8")).hexdigest()
        + "--index.json"
    )
    if selected["generation_index_name"] != expected_index_name:
        _fail("Attestation generation index binding is invalid")
    if (
        expected_result_digest is not None
        and selected["verified_generation_result_digest"]
        != _require_digest(expected_result_digest, "expected_result_digest")
    ):
        _fail("Attestation verified result digest mismatch")
    return Attestation(**dict(selected))  # type: ignore[arg-type]


def _sink_metadata(
    handle: FormalRootView,
    sink: object,
) -> os.stat_result:
    if not isinstance(sink, ExternalAttestationSink):
        _fail("external_output must be ExternalAttestationSink")
    if (
        type(sink.directory_fd) is not int
        or not isinstance(sink.directory_identity, tuple)
        or len(sink.directory_identity) != 2
        or sink.name != _ATTESTATION_NAME
    ):
        _fail("external Attestation sink contract is invalid")
    try:
        metadata = os.fstat(sink.directory_fd)
    except OSError as error:
        raise VerifierContractError("Attestation sink is unavailable") from error
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or stat.S_IMODE(metadata.st_mode) != 0o700
        or metadata.st_uid != handle.owner_uid
        or (metadata.st_dev, metadata.st_ino) != sink.directory_identity
        or sink.directory_identity == handle.root_identity
        or not (
            fcntl.fcntl(sink.directory_fd, fcntl.F_GETFD)
            & fcntl.FD_CLOEXEC
        )
    ):
        _fail("Attestation sink metadata or identity is invalid")
    return metadata


def _write_attestation(
    handle: FormalRootView,
    sink: ExternalAttestationSink,
    attestation: Attestation,
) -> None:
    before = _sink_metadata(handle, sink)
    raw = canonical_bytes(attestation.to_json())
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(
            sink.name,
            flags,
            0o600,
            dir_fd=sink.directory_fd,
        )
    except FileExistsError as error:
        raise VerifierContractError(
            "Attestation target already exists",
            code="attestation_exists",
        ) from error
    except OSError as error:
        raise VerifierContractError("cannot create Attestation") from error
    try:
        remaining = memoryview(raw)
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                _fail("Attestation write made no progress")
            remaining = remaining[written:]
        os.fsync(descriptor)
        published = os.fstat(descriptor)
        if (
            not stat.S_ISREG(published.st_mode)
            or stat.S_IMODE(published.st_mode) != 0o600
            or published.st_uid != handle.owner_uid
            or published.st_nlink != 1
            or published.st_size != len(raw)
        ):
            _fail("published Attestation metadata is invalid")
    finally:
        os.close(descriptor)
    os.fsync(sink.directory_fd)
    after = _sink_metadata(handle, sink)
    if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
        _fail("Attestation sink changed during issuance")
    read_flags = os.O_RDONLY
    read_flags |= getattr(os, "O_NOFOLLOW", 0)
    read_flags |= getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(sink.name, read_flags, dir_fd=sink.directory_fd)
    try:
        observed = b""
        while True:
            chunk = os.read(descriptor, 1024 * 1024)
            if not chunk:
                break
            observed += chunk
    finally:
        os.close(descriptor)
    if observed != raw:
        _fail("published Attestation bytes drifted")


def verify_and_build_attestation(
    handle: FormalRootView,
    authority_inputs: object,
    i2_review_record: object,
    external_output: object,
) -> Attestation:
    if not isinstance(authority_inputs, FrozenAuthorityInputs):
        _fail("authority_inputs must be FrozenAuthorityInputs")
    suite_artifacts = [
        artifact
        for artifact in authority_inputs.artifacts
        if isinstance(artifact, FrozenAuthorityArtifact)
        and artifact.role == "suite_manifest"
    ]
    if len(suite_artifacts) != 1:
        _fail("Authority bundle requires one Suite Manifest")
    suite = _strict_json(
        suite_artifacts[0].canonical_bytes,
        "Suite Authority",
    )
    generation = suite.get("generation")
    if not isinstance(generation, str):
        _fail("Suite generation is invalid")
    suite_digest = digest_value(suite)
    if not isinstance(i2_review_record, FrozenI2ReviewRecord):
        _fail("Attestation requires a frozen passing I2 Review Record")
    with held_verification(handle):
        root_names_before = set(os.listdir(handle.root_fd))
        evaluation, closure = _evaluate_under_lock(
            handle,
            generation,
            suite_digest,
            authority_inputs,
            i2_review_record,
            None,
        )
        if not evaluation.all_required_pass:
            _fail("required Gate/Claim conjunction did not pass")
        _sink_metadata(handle, external_output)
        attestation = Attestation(
            generation=generation,
            suite_manifest_digest=suite_digest,
            generation_index_name=closure.generation_index_name,
            generation_index_digest=closure.generation_index_digest,
            verified_closure_digest=closure.verified_closure_digest,
            verified_generation_result_digest=evaluation.result.object_digest,
        )
        validate_attestation(
            attestation.to_json(),
            expected_result_digest=evaluation.result.object_digest,
        )
        _write_attestation(handle, external_output, attestation)
        if set(os.listdir(handle.root_fd)) != root_names_before:
            _fail("Formal root changed while external Attestation was issued")
        return attestation


__all__ = (
    "Attestation",
    "ExternalAttestationSink",
    "FormalRootView",
    "FrozenAuthorityArtifact",
    "FrozenAuthorityInputs",
    "FrozenI2ReviewRecord",
    "LockLike",
    "VerifiedGenerationClosure",
    "VerifiedGenerationResult",
    "VerifierContractError",
    "validate_attestation",
    "verifier_b_implementation_digest",
    "verify_and_build_attestation",
    "verify_generation_closure",
    "verify_generation_evidence",
)
