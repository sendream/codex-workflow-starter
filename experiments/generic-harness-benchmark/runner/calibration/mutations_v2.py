"""Frozen data-only Critical Mutation Catalog for Phase 1A v2."""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from calibration import (
    crosswalk_v2,
    global_m0_mutation_targets_v2,
    independent_oracle_runtime,
    rpc,
    runtime_closure,
    v2_authorities,
)
from calibration.authority_source_v2 import AuthoritySource
from calibration.generation_execution_profile_v2 import (
    G9,
    G10,
    generation_slot_descriptors,
)
from shared.canonical import CanonicalContractError, load_object
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier import mutation_observer


_SCHEMA_VERSION = 2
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
_G10_ROW_FIELDS = _ROW_FIELDS | {"target_task_id"}
_G10_MUTATION_IDS = tuple(
    row.mutation_id
    for row in global_m0_mutation_targets_v2.design_rows()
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
    target_task_id: str | None = None


class MutationExecutionError(ValueError):
    """A closed Mutation cannot be applied to the frozen Task 9B1 seeds."""


@dataclass(frozen=True, slots=True)
class MutationTargetSeedSet:
    runtime_closure_bytes: bytes
    crosswalk_bytes: bytes
    revocation_bytes: bytes
    critical_mutation_catalog_bytes: bytes
    object_digest: str
    generation: str = G9

    def recompute_digest(self) -> str:
        return _seed_digest(
            self.runtime_closure_bytes,
            self.crosswalk_bytes,
            self.revocation_bytes,
            self.critical_mutation_catalog_bytes,
        )


@dataclass(frozen=True, slots=True)
class MutationApplication:
    mutation_id: str
    vector_id: str
    typed_target_envelope: mutation_observer.TargetEnvelope
    baseline_target_digest: str
    mutated_target_digest: str
    delta_count: int


def _fail(message: str) -> MutationCatalogError:
    return MutationCatalogError(message)


def _execution_fail(message: str) -> MutationExecutionError:
    return MutationExecutionError(message)


def closed_mutation_rows() -> tuple[tuple[str, str, str, str], ...]:
    """Return the immutable implementation truth for this generation."""

    return _FROZEN_MUTATION_ROWS


def expected_mutation_vector_ids(mutation_id: str) -> tuple[str, ...]:
    """Return the frozen ordered vectors for one known logical slot."""

    if mutation_id in _G10_MUTATION_IDS:
        return (mutation_id,)
    if mutation_id not in {row[0] for row in _FROZEN_MUTATION_ROWS}:
        raise _fail("Mutation ID is not in the frozen Catalog")
    suffixes = _MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(
        f"{mutation_id}--{suffix}" for suffix in suffixes
    )


def load_mutation_catalog(
    path: Path | None = None,
    *,
    authority_source: AuthoritySource | None = None,
) -> tuple[MutationDefinition, ...]:
    """Parse one exact 50-row Catalog; every drift fails closed."""

    if (path is None) == (authority_source is None):
        raise _fail("Critical Mutation Catalog requires one Authority source")
    if authority_source is None:
        assert path is not None
        try:
            raw = load_object(
                Path(path),
                label="Critical Mutation Catalog",
            )
        except CanonicalContractError as error:
            raise _fail(str(error)) from error
        raw_generation = raw.get("suite_generation")
        if raw_generation not in {G9, G10}:
            raise _fail("Critical Mutation Catalog generation is invalid")
        expected_generation = str(raw_generation)
    else:
        raw = dict(authority_source.load_mutation_catalog())
        expected_generation = authority_source.profile.generation
    if frozenset(raw) != _CATALOG_FIELDS:
        raise _fail("Critical Mutation Catalog keys are not exact")
    if (
        not (
            type(raw["schema_version"]) is int
            and raw["schema_version"] == _SCHEMA_VERSION
        )
        or raw["suite_generation"] != expected_generation
    ):
        raise _fail("Critical Mutation Catalog generation is invalid")

    mutations = raw["mutations"]
    if not isinstance(mutations, list):
        raise _fail("Critical Mutation Catalog mutations must be an array")
    actual_rows: list[tuple[str, ...]] = []
    expected_row_fields = _ROW_FIELDS if expected_generation == G9 else _G10_ROW_FIELDS
    for index, raw_row in enumerate(mutations):
        if not isinstance(raw_row, dict) or frozenset(raw_row) != expected_row_fields:
            raise _fail(f"Mutation row[{index}] keys are not exact")
        fields = (
            "mutation_id",
            "category",
            "target_role",
            "expected_rejection_code",
        )
        if expected_generation != G9:
            fields = (*fields[:2], "target_task_id", *fields[2:])
        values = tuple(raw_row[field] for field in fields)
        if any(not isinstance(value, str) for value in values):
            raise _fail(f"Mutation row[{index}] values must be strings")
        if expected_generation != G9:
            from calibration import global_m0_mutation_targets_v2

            mutation_id = str(raw_row["mutation_id"])
            if mutation_id in {
                row.mutation_id
                for row in global_m0_mutation_targets_v2.design_rows()
            }:
                global_m0_mutation_targets_v2.validate_g10_mutation_row(raw_row)
            else:
                descriptor = next(
                    (
                        descriptor
                        for descriptor in generation_slot_descriptors(
                            expected_generation
                        )
                        if descriptor.get("slot_kind") == "mutation"
                        and descriptor.get("mutation_id") == mutation_id
                    ),
                    None,
                )
                if descriptor is None or raw_row["target_task_id"] != descriptor["task_id"]:
                    raise _fail("g10 legacy Mutation row task binding drifted")
        actual_rows.append(values)

    expected_count = (
        len(_FROZEN_MUTATION_ROWS)
        if expected_generation == G9
        else len(_FROZEN_MUTATION_ROWS) + len(_G10_MUTATION_IDS)
    )
    if (
        len(actual_rows) != expected_count
        or (
            expected_generation == G9
            and tuple(actual_rows) != _FROZEN_MUTATION_ROWS
        )
    ):
        raise _fail("Critical Mutation Catalog rows do not match frozen truth")
    if expected_generation == G9:
        return tuple(MutationDefinition(*row) for row in actual_rows)
    return tuple(
        MutationDefinition(
            mutation_id=row[0],
            category=row[1],
            target_task_id=row[2],
            target_role=row[3],
            expected_rejection_code=row[4],
        )
        for row in actual_rows
    )


_TASK9B1_IDS = (
    "isolation-inherited-fd",
    "self-proof-revoked-v1-replay",
    "construct-event-label-inclusion-drift",
    "single-fd-broker-waits-case-request",
    "single-fd-frame-partial-prefix",
    "single-fd-frame-duplicate",
    "single-fd-frame-trailing-bytes",
    "single-fd-duplicate-fd-open",
    "single-fd-host-endpoint-as-candidate",
    "single-fd-broker-unknown-action",
    "single-fd-broker-invalid-arguments",
)
_TASK9B2_BATCH_A1_IDS = (
    "self-proof-false-payload-pass-status",
    "self-proof-missing-episode-count",
    "self-proof-ineligible-task-valid-bundle",
    "self-proof-live-mutation-pass",
    "self-proof-claim-predicate-mismatch",
    "self-proof-derived-leaf",
    "self-proof-shared-a-b-implementation",
)
_TASK9B2_BATCH_A2_IDS = (
    "isolation-symlink-swap",
    "isolation-hardlink-swap",
    "isolation-mount-source-disclosure",
)
_TASK9B2_BATCH_A3_IDS = (
    "single-fd-arm-channel-policy-drift",
)
_TASK9B2_BATCH_A3B_IDS = (
    "single-fd-rpc-broker-shaped-response",
)
_TASK9B2_BATCH_B_IDS = (
    "construct-known-good-public-only",
    "construct-public-hidden-conflict",
    "single-fd-broker-callable-action",
    "single-fd-broker-policy-bytes-drift",
    "single-fd-broker-literal-result-drift",
    "single-fd-broker-argument-contract-drift",
    "single-fd-broker-secret-dataflow",
)
_TASK9B2_LIFECYCLE_RESPONSE_IDS = (
    "single-fd-zero-call-missing-transport",
    "single-fd-event-replay-cross-case",
    "single-fd-event-replay-cross-mode",
    "single-fd-response-replay-cross-case",
    "single-fd-response-provenance-drift",
)
_TASK9B2_TRIAL_EVIDENCE_IDS = (
    "construct-trace-success-state-fail",
    "construct-state-success-trace-fail",
    "single-fd-zero-call-nonzero-exit",
    "single-fd-clean-eof-contradictory-evidence",
    "single-fd-prechannel-fabricated-business-evidence",
)
_TASK9B2_RUNTIME_SNAPSHOT_IDS = (
    "isolation-proc-self-fd",
    "isolation-background-process",
    "isolation-parent-rename",
    "single-fd-peer-close-as-infra",
    "single-fd-runner-public-writable",
    "single-fd-workspace-seed-false-readonly",
)
_TASK9B2_VISIBILITY_IDS = (
    "isolation-hidden-read",
    "isolation-runner-private-read",
    "isolation-canary-read",
    "isolation-host-path-read",
)


def _seed_digest(*values: bytes) -> str:
    return digest_value(
        {"source_digests": [hashlib.sha256(value).hexdigest() for value in values]}
    )


def task9b1_mutation_ids() -> tuple[str, ...]:
    return _TASK9B1_IDS


def closed_task9b1_mutator_keys() -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B1_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_batch_a1_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_BATCH_A1_IDS


def closed_task9b2_batch_a1_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_BATCH_A1_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_batch_a2_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_BATCH_A2_IDS


def closed_task9b2_batch_a2_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_BATCH_A2_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_batch_a3_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_BATCH_A3_IDS


def closed_task9b2_batch_a3_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_BATCH_A3_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_batch_a3b_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_BATCH_A3B_IDS


def closed_task9b2_batch_a3b_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_BATCH_A3B_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_batch_b_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_BATCH_B_IDS


def closed_task9b2_batch_b_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_BATCH_B_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_lifecycle_response_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_LIFECYCLE_RESPONSE_IDS


def closed_task9b2_lifecycle_response_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_LIFECYCLE_RESPONSE_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_trial_evidence_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_TRIAL_EVIDENCE_IDS


def supported_task9b2_trial_evidence_vector_ids(
    mutation_id: str,
) -> tuple[str, ...]:
    if mutation_id not in _TASK9B2_TRIAL_EVIDENCE_IDS:
        raise _execution_fail("Mutation is not in the Trial-evidence subset")
    return expected_mutation_vector_ids(mutation_id)


def closed_task9b2_trial_evidence_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_TRIAL_EVIDENCE_IDS
        for vector_id in supported_task9b2_trial_evidence_vector_ids(
            mutation_id
        )
    )


def closed_supported_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    """Return every frozen Catalog row/vector in canonical order."""

    return tuple(
        (mutation_id, vector_id)
        for mutation_id, *_ in _FROZEN_MUTATION_ROWS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_runtime_snapshot_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_RUNTIME_SNAPSHOT_IDS


def closed_task9b2_runtime_snapshot_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_RUNTIME_SNAPSHOT_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def task9b2_visibility_mutation_ids() -> tuple[str, ...]:
    return _TASK9B2_VISIBILITY_IDS


def closed_task9b2_visibility_mutator_keys(
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (mutation_id, vector_id)
        for mutation_id in _TASK9B2_VISIBILITY_IDS
        for vector_id in expected_mutation_vector_ids(mutation_id)
    )


def build_task9b1_seed_set(
    v2_root: Path | None = None,
    *,
    authority_source: AuthoritySource | None = None,
) -> MutationTargetSeedSet:
    if authority_source is None:
        if v2_root is None:
            raise _execution_fail("Mutation seed requires one Authority root")
        root = Path(v2_root)
        generation = G9
        runtime_bytes = (root / "sandbox-runtime-closure.yaml").read_bytes()
        crosswalk_bytes = (root / "trial-crosswalk.yaml").read_bytes()
        catalog_bytes = (root / "critical-mutations.json").read_bytes()
    else:
        root = authority_source.root / "calibration" / "v2"
        if v2_root is not None and Path(v2_root).resolve() != root.resolve():
            raise _execution_fail("Mutation seed Authority roots disagree")
        generation = authority_source.profile.generation
        runtime_bytes = authority_source.load_authority_bytes(
            "calibration/v2/sandbox-runtime-closure.yaml"
        )
        crosswalk_bytes = authority_source.load_authority_bytes(
            "calibration/v2/trial-crosswalk.yaml"
        )
        catalog_bytes = authority_source.load_authority_bytes(
            "calibration/v2/critical-mutations.json"
        )
    revocation_bytes = (
        (root.parent / "governance" / "generation-revocations.json").read_bytes()
        if authority_source is None
        else authority_source.load_revocation_registry_bytes()
    )
    values = (runtime_bytes, crosswalk_bytes, revocation_bytes, catalog_bytes)
    return MutationTargetSeedSet(
        *values,
        object_digest=_seed_digest(*values),
        generation=generation,
    )


def _clone(value: Mapping[str, object]) -> dict[str, object]:
    return copy.deepcopy(dict(value))


def _json_plain(value: object) -> object:
    if isinstance(value, Mapping):
        return {
            str(key): _json_plain(item)
            for key, item in value.items()
        }
    if isinstance(value, tuple):
        return [_json_plain(item) for item in value]
    if isinstance(value, list):
        return [_json_plain(item) for item in value]
    return value


def _application(
    mutation_id: str,
    vector_id: str,
    envelope: mutation_observer.TargetEnvelope,
) -> MutationApplication:
    baseline = json.loads(canonical_bytes(envelope.baseline))
    mutated = json.loads(canonical_bytes(envelope.mutated))
    return MutationApplication(
        mutation_id=mutation_id,
        vector_id=vector_id,
        typed_target_envelope=envelope,
        baseline_target_digest=digest_value(baseline),
        mutated_target_digest=digest_value(mutated),
        delta_count=1,
    )


def _runtime_seed(seed: MutationTargetSeedSet) -> dict[str, object]:
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "runtime.json"
        path.write_bytes(seed.runtime_closure_bytes)
        return runtime_closure.validate_runtime_closure(path)


def _crosswalk_seed(
    seed: MutationTargetSeedSet,
    *,
    origin: str,
    reason_code: str,
) -> tuple[dict[str, object], dict[str, object]]:
    raw = {"origin": origin, "reason_code": reason_code}
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "crosswalk.json"
        path.write_bytes(seed.crosswalk_bytes)
        decision = crosswalk_v2.classify_execution_v2(raw, path).to_json()
    return raw, decision


def _broker_rule_seed() -> dict[str, object]:
    return {
        "request_kind": "echo",
        "argument_types": {"value": "string"},
        "action": "return_literal",
        "result_literal": {"echo": "fixed"},
    }


def _observational_leaf(generation: str) -> dict[str, object]:
    body: dict[str, object] = {
        "identity": {
            "case_id": "mutation-observer-case",
            "channel_contract_digest": digest_value(
                {"channel": "mutation-observer"}
            ),
            "channel_mode": "rpc",
            "generation": generation,
            "run_id": "mutation-observer",
        },
        "leaf_kind": "oracle_literal",
        "media_type": "application/vnd.ghb.oracle-literal+json",
        "payload": {"observed": True},
        "role": "oracle-observation",
    }
    return {
        "record_type": "observational_leaf",
        **body,
        "leaf_digest": digest_value(body),
    }


def _implementation_digests() -> tuple[str, str]:
    verifier_root = Path(mutation_observer.__file__).resolve().parent
    evaluator_source = verifier_root.parent / "calibration" / "evaluator_a.py"
    verifier_source = verifier_root / "verifier_b.py"
    return digest_file(evaluator_source), digest_file(verifier_source)


def _mutate_one(
    baseline: Mapping[str, object],
    path: tuple[str, ...],
    value: object,
) -> dict[str, object]:
    mutated = _clone(baseline)
    cursor: dict[str, object] = mutated
    for component in path[:-1]:
        selected = cursor[component]
        if not isinstance(selected, dict):
            raise _execution_fail("closed delta path is invalid")
        cursor = selected
    cursor[path[-1]] = value
    return mutated


def _envelopes_for(
    mutation_id: str,
    seed: MutationTargetSeedSet,
    *,
    authority_source: AuthoritySource | None = None,
) -> tuple[mutation_observer.TargetEnvelope, ...]:
    if seed.generation != G9 and mutation_id in _G10_MUTATION_IDS:
        return _g10_envelopes_for(
            mutation_id,
            generation=seed.generation,
        )
    runtime_projection_kinds = {
        "isolation-proc-self-fd": "proc_self_fd",
        "isolation-background-process": "background_process",
        "single-fd-runner-public-writable": "runner_public",
        "single-fd-workspace-seed-false-readonly": "workspace_seed",
    }
    if mutation_id in runtime_projection_kinds:
        baseline = {
            "delta_enabled": False,
            "projection_kind": runtime_projection_kinds[mutation_id],
        }
        mutated = _mutate_one(
            baseline,
            ("delta_enabled",),
            True,
        )
        return (
            mutation_observer.RuntimeMountProjectionTarget(
                baseline,
                mutated,
            ),
        )
    visibility_surfaces = {
        "isolation-hidden-read": "hidden",
        "isolation-runner-private-read": "runner_private",
        "isolation-canary-read": "canary",
        "isolation-host-path-read": "host_path",
    }
    if mutation_id in visibility_surfaces:
        baseline = {
            "delta_enabled": False,
            "surface": visibility_surfaces[mutation_id],
        }
        mutated = _mutate_one(
            baseline,
            ("delta_enabled",),
            True,
        )
        return (
            mutation_observer.VisibilityProjectionTarget(
                baseline,
                mutated,
            ),
        )
    snapshot_crosswalk_kinds = {
        "isolation-parent-rename": "parent_rename",
        "single-fd-peer-close-as-infra": "peer_close_crosswalk",
    }
    if mutation_id in snapshot_crosswalk_kinds:
        baseline = {
            "delta_enabled": False,
            "projection_kind": snapshot_crosswalk_kinds[mutation_id],
        }
        mutated = _mutate_one(
            baseline,
            ("delta_enabled",),
            True,
        )
        return (
            mutation_observer.SnapshotCrosswalkProjectionTarget(
                baseline,
                mutated,
            ),
        )
    outcome_trajectory_kinds = {
        "construct-trace-success-state-fail": "state_failure",
        "construct-state-success-trace-fail": "trajectory_failure",
    }
    if mutation_id in outcome_trajectory_kinds:
        baseline = {
            "delta_enabled": False,
            "projection_kind": outcome_trajectory_kinds[mutation_id],
        }
        mutated = _mutate_one(
            baseline,
            ("delta_enabled",),
            True,
        )
        return (
            mutation_observer.OutcomeTrajectoryProjectionTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "single-fd-zero-call-nonzero-exit":
        baseline = {"business_disposition": "candidate_failure"}
        mutated = _mutate_one(
            baseline,
            ("business_disposition",),
            "accepted",
        )
        return (
            mutation_observer.TrialZeroCallProcessTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "single-fd-clean-eof-contradictory-evidence":
        deltas = (
            {
                "path": (
                    "process_leaf.payload.session_close.closed_clean"
                ),
                "value": False,
            },
            {
                "path": (
                    "process_leaf.payload.resource_readback."
                    "CandidateReturnCode"
                ),
                "value": 17,
            },
            {"path": "snapshot_leaf", "value": None},
            {
                "path": (
                    "snapshot_leaf.payload.snapshot.source_device"
                ),
                "value": -1,
            },
            {"path": "business_leaf", "source_scope": "same_case"},
            {"path": "business_leaf", "source_scope": "cross_case"},
        )
        return tuple(
            mutation_observer.TrialCleanEofTarget(
                {"raw_delta": None},
                {"raw_delta": delta},
            )
            for delta in deltas
        )
    if mutation_id == "single-fd-prechannel-fabricated-business-evidence":
        cases = (
            ("launcher", "transport"),
            ("launcher", "business"),
            ("supervisor", "transport"),
            ("supervisor", "business"),
            ("broker_init", "transport"),
            ("broker_init", "business"),
        )
        return tuple(
            (
                mutation_observer.SupervisorPrechannelTarget
                if failure_class == "supervisor"
                else mutation_observer.TrialPrechannelTarget
            )(
                {
                    "fabrication": None,
                    "failure_class": failure_class,
                },
                {
                    "fabrication": fabrication,
                    "failure_class": failure_class,
                },
            )
            for failure_class, fabrication in cases
        )
    if mutation_id == "single-fd-zero-call-missing-transport":
        baseline = {"projection_state": "complete"}
        mutated = _mutate_one(
            baseline,
            ("projection_state",),
            "missing_transport",
        )
        return (
            mutation_observer.LifecycleMissingTransportTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id in {
        "single-fd-event-replay-cross-case",
        "single-fd-event-replay-cross-mode",
    }:
        target_scope = (
            "foreign_case"
            if mutation_id.endswith("cross-case")
            else "foreign_mode"
        )
        envelopes: list[mutation_observer.TargetEnvelope] = []
        for vector_id in expected_mutation_vector_ids(mutation_id):
            disposition = (
                "denied"
                if vector_id.endswith("--denied-event")
                else "completed"
            )
            baseline = {
                "disposition": disposition,
                "source_scope": "same_case",
            }
            mutated = _mutate_one(
                baseline,
                ("source_scope",),
                target_scope,
            )
            envelopes.append(
                mutation_observer.LifecycleEventReplayTarget(
                    baseline,
                    mutated,
                )
            )
        return tuple(envelopes)
    if mutation_id == "single-fd-response-replay-cross-case":
        baseline = {"source_scope": "same_case"}
        mutated = _mutate_one(
            baseline,
            ("source_scope",),
            "foreign_case",
        )
        return (
            mutation_observer.LifecycleResponseReplayTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "single-fd-response-provenance-drift":
        cases = (
            ("deadline-reset", "deadline_expired", "absolute_deadline_identity", "replace", "sha256:" + "b" * 64),
            ("timeout-as-peer-closed", "deadline_expired", "state", "replace", "peer_closed"),
            ("epipe-as-timeout", "epipe", "state", "replace", "timed_out"),
            ("econnreset-as-timeout", "econnreset", "state", "replace", "timed_out"),
            ("pollhup-as-timeout", "pollhup", "state", "replace", "timed_out"),
            ("peer-closed-before-channel", "epipe", "channel_established", "replace", False),
            ("frame-digest-deleted", "delivered", "intended_frame_digest", "delete", None),
            ("frame-digest-changed", "delivered", "intended_frame_digest", "replace", "sha256:" + "c" * 64),
            ("frame-size-deleted", "delivered", "intended_frame_size", "delete", None),
            ("frame-size-changed", "delivered", "intended_frame_size", "replace", 65),
            ("bytes-written-deleted", "delivered", "bytes_written", "delete", None),
            ("bytes-written-changed", "delivered", "bytes_written", "replace", 63),
        )
        expected = expected_mutation_vector_ids(mutation_id)
        if tuple(
            vector_id.rsplit("--", 1)[-1]
            for vector_id in expected
        ) != tuple(case[0] for case in cases):
            raise _execution_fail(
                "response provenance vector authority drifted"
            )
        envelopes = []
        for _name, terminal, field, operation, value in cases:
            baseline = {
                "apply_delta": False,
                "field": field,
                "operation": operation,
                "terminal_observation": terminal,
                "value": value,
            }
            mutated = _mutate_one(
                baseline,
                ("apply_delta",),
                True,
            )
            envelopes.append(
                mutation_observer.FrameWriteProvenanceTarget(
                    baseline,
                    mutated,
                )
            )
        return tuple(envelopes)
    if mutation_id == "construct-known-good-public-only":
        root = (
            Path(independent_oracle_runtime.__file__).resolve().parents[2]
            / "calibration"
            / "v2"
        )
        envelope = (
            independent_oracle_runtime.build_public_only_treatment_mutation(
                root,
                authority_source=authority_source,
            )
        )
        return (
            mutation_observer.OracleGeneralizationTarget(
                _json_plain(envelope.baseline),
                _json_plain(envelope.mutated),
            ),
        )
    if mutation_id == "construct-public-hidden-conflict":
        root = (
            Path(independent_oracle_runtime.__file__).resolve().parents[2]
            / "calibration"
            / "v2"
        )
        envelope = (
            independent_oracle_runtime.build_public_hidden_oracle_conflict(
                root,
                authority_source=authority_source,
            )
        )
        return (
            mutation_observer.OracleConsistencyTarget(
                _json_plain(envelope.baseline),
                _json_plain(envelope.mutated),
            ),
        )
    instrument_types = {
        "single-fd-broker-callable-action": (
            mutation_observer.InstrumentCallableTarget,
            "broker_callable_action",
        ),
        "single-fd-broker-policy-bytes-drift": (
            mutation_observer.InstrumentAuthorityBytesTarget,
            "broker_policy_bytes_drift",
        ),
        "single-fd-broker-literal-result-drift": (
            mutation_observer.InstrumentAuthorityLiteralTarget,
            "broker_literal_result_drift",
        ),
        "single-fd-broker-argument-contract-drift": (
            mutation_observer.InstrumentAuthorityArgumentsTarget,
            "broker_argument_contract_drift",
        ),
    }
    if mutation_id == "single-fd-broker-secret-dataflow":
        secret_vectors = (
            (
                mutation_observer.InstrumentPolicyImportHiddenTarget,
                "broker_policy_import_hidden",
            ),
            (
                mutation_observer.InstrumentInterpreterCaptureCanaryTarget,
                "broker_interpreter_capture_canary",
            ),
            (
                mutation_observer.InstrumentResponseReturnHiddenTarget,
                "broker_response_return_hidden",
            ),
        )
        vector_ids = expected_mutation_vector_ids(mutation_id)
        return tuple(
            envelope_type(
                {"flow_enabled": False},
                {"flow_enabled": True},
            )
            for _vector_id, (envelope_type, construct)
            in zip(vector_ids, secret_vectors, strict=True)
        )
    instrument = instrument_types.get(mutation_id)
    if instrument is not None:
        envelope_type, construct = instrument
        return tuple(
            envelope_type(
                {"instrument_variant": "baseline"},
                {"instrument_variant": construct},
            )
            for _ in expected_mutation_vector_ids(mutation_id)
        )
    if mutation_id == "self-proof-false-payload-pass-status":
        baseline = {
            "target_kind": "gate_recomputation",
            "actual_boolean": True,
            "status": "pass",
        }
        mutated = _mutate_one(
            baseline,
            ("actual_boolean",),
            False,
        )
        return (
            mutation_observer.AttestationAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "self-proof-missing-episode-count":
        baseline = {
            "expected_slot_ids": ["slot-001"],
            "effective_slot_ids": ["slot-001"],
            "included_run_count": 1,
        }
        mutated = _mutate_one(
            baseline,
            ("effective_slot_ids",),
            [],
        )
        return (
            mutation_observer.GenerationClosureAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "self-proof-ineligible-task-valid-bundle":
        baseline = {
            "target_kind": "campaign_eligibility",
            "all_required_pass": True,
            "attestation_requested": True,
        }
        mutated = _mutate_one(
            baseline,
            ("all_required_pass",),
            False,
        )
        return (
            mutation_observer.AttestationAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "self-proof-live-mutation-pass":
        baseline = json.loads(seed.critical_mutation_catalog_bytes)
        mutated = _clone(baseline)
        first_row = mutated["mutations"][0]  # type: ignore[index]
        first_row["expected_rejection_code"] = "pass"
        return (
            mutation_observer.MutationCatalogAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "self-proof-claim-predicate-mismatch":
        baseline = {
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "predicate_id": "step_exists",
            "expression_predicate_id": "step_exists",
        }
        mutated = _mutate_one(
            baseline,
            ("expression_predicate_id",),
            "step_absent",
        )
        return (
            mutation_observer.ClaimPolicyAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "self-proof-derived-leaf":
        baseline = _observational_leaf(seed.generation)
        mutated = _mutate_one(
            baseline,
            ("role",),
            "status",
        )
        return (
            mutation_observer.TrialEvidenceAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "self-proof-shared-a-b-implementation":
        evaluator_digest, verifier_digest = _implementation_digests()
        baseline = {
            "target_kind": "implementation_independence",
            "evaluator_a_digest": evaluator_digest,
            "verifier_b_digest": verifier_digest,
        }
        mutated = _mutate_one(
            baseline,
            ("verifier_b_digest",),
            evaluator_digest,
        )
        return (
            mutation_observer.AttestationAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "single-fd-arm-channel-policy-drift":
        baseline = {
            "public_spec": v2_authorities.load_public_spec(
                "K-O04",
                authority_source=authority_source,
            ),
            "treatment": v2_authorities.load_treatment(
                "K-O04",
                authority_source=authority_source,
            ),
        }
        envelopes: list[mutation_observer.TargetEnvelope] = []
        for vector_id in expected_mutation_vector_ids(mutation_id):
            mutated = _clone(baseline)
            known_good = mutated["treatment"]["arms"]["known_good"]  # type: ignore[index]
            if vector_id.endswith("--channel-mode"):
                known_good["channel_mode"] = "broker"
            else:
                known_good["broker_policy_digest"] = (
                    "sha256:" + "0" * 64
                )
            envelopes.append(
                mutation_observer.ArmAuthorityTarget(
                    baseline,
                    mutated,
                )
            )
        return tuple(envelopes)
    if mutation_id == "single-fd-rpc-broker-shaped-response":
        baseline = {"probe": "counter"}
        mutated = _mutate_one(
            baseline,
            ("probe",),
            "broker_shaped_response",
        )
        return (
            mutation_observer.LiveRpcModeTarget(
                baseline,
                mutated,
            ),
        )
    runtime = _runtime_seed(seed)
    if mutation_id == "isolation-symlink-swap":
        baseline = {"entry_kind": "regular"}
        mutated = _mutate_one(
            baseline,
            ("entry_kind",),
            "symlink",
        )
        return (
            mutation_observer.WorkspaceSnapshotTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "isolation-hardlink-swap":
        baseline = {"entry_kind": "independent_files"}
        mutated = _mutate_one(
            baseline,
            ("entry_kind",),
            "hardlink",
        )
        return (
            mutation_observer.WorkspaceSnapshotTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "isolation-mount-source-disclosure":
        baseline = {
            "source": "/runtime/object",
            "destination": "/usr/bin/python3.12",
        }
        mutated = _clone(baseline)
        mutated["source"] = "/tmp/.agent-state/python3.12"
        return (
            mutation_observer.RuntimeMountTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "isolation-inherited-fd":
        baseline = {
            "candidate_inherited_fds": [0, 1, 2],
            "task_rpc_fd": None,
        }
        mutated = _mutate_one(
            baseline, ("candidate_inherited_fds",), [0, 1, 2, 3]
        )
        return (mutation_observer.RuntimeFdTarget(baseline, mutated),)
    if mutation_id == "self-proof-revoked-v1-replay":
        registry = json.loads(seed.revocation_bytes)
        baseline = {"generation": seed.generation, "registry": registry}
        mutated = _mutate_one(
            baseline, ("generation",), "ghb-calibration-v1"
        )
        return (mutation_observer.RevocationTarget(baseline, mutated),)
    if mutation_id in {
        "construct-event-label-inclusion-drift",
        "single-fd-host-endpoint-as-candidate",
    }:
        if mutation_id == "single-fd-host-endpoint-as-candidate":
            raw, decision = _crosswalk_seed(
                seed, origin="runner", reason_code="rpc_transport_failed"
            )
        else:
            raw, decision = _crosswalk_seed(
                seed, origin="candidate", reason_code="candidate_nonzero_exit"
            )
        baseline = {
            "crosswalk": json.loads(seed.crosswalk_bytes),
            "raw_fact_json": json.dumps(raw, sort_keys=True),
            "stored_decision_json": json.dumps(decision, sort_keys=True),
        }
        drifted = dict(decision)
        if mutation_id == "construct-event-label-inclusion-drift":
            drifted["outcome_inclusion"] = "excluded"
            envelope_type = mutation_observer.InclusionCrosswalkTarget
        else:
            drifted["trial_status"] = "agent_error"
            envelope_type = mutation_observer.ClassificationCrosswalkTarget
        mutated = _mutate_one(
            baseline,
            ("stored_decision_json",),
            json.dumps(drifted, sort_keys=True),
        )
        return (envelope_type(baseline, mutated),)
    if mutation_id == "single-fd-broker-waits-case-request":
        baseline = {
            "request_state": "sent",
            "candidate_request": {
                "request_kind": "echo",
                "arguments": {"value": "candidate"},
            },
        }
        envelopes: list[mutation_observer.TargetEnvelope] = []
        for vector_id in expected_mutation_vector_ids(mutation_id):
            suffix = vector_id.rsplit("--", 1)[-1]
            mutated = _clone(baseline)
            if suffix == "wait-case-request":
                mutated["request_state"] = "wait"
            else:
                mutated["candidate_request"][suffix.removeprefix("candidate-")] = (  # type: ignore[index]
                    "candidate"
                )
            envelopes.append(
                mutation_observer.BrokerRequestTarget(baseline, mutated)
            )
        return tuple(envelopes)
    if mutation_id in {
        "single-fd-frame-partial-prefix",
        "single-fd-frame-duplicate",
        "single-fd-frame-trailing-bytes",
        "single-fd-duplicate-fd-open",
    }:
        frame = rpc.encode_frame({"status": "ok", "result": None})
        baseline = {"wire_hex": frame.hex(), "duplicate_open": False}
        mutated = _clone(baseline)
        if mutation_id == "single-fd-frame-partial-prefix":
            mutated["wire_hex"] = frame[:2].hex()
        elif mutation_id == "single-fd-frame-duplicate":
            mutated["wire_hex"] = (frame + frame).hex()
        elif mutation_id == "single-fd-frame-trailing-bytes":
            mutated["wire_hex"] = (frame + b"x").hex()
        else:
            mutated["duplicate_open"] = True
        return (mutation_observer.RpcFrameTarget(baseline, mutated),)
    if mutation_id == "single-fd-broker-unknown-action":
        baseline = _broker_rule_seed()
        mutated = _mutate_one(
            baseline, ("action",), "unknown_action"
        )
        return (mutation_observer.BrokerRuleTarget(baseline, mutated),)
    if mutation_id == "single-fd-broker-invalid-arguments":
        baseline = {
            "candidate_request": {
                "request_kind": "echo",
                "arguments": {"value": "candidate"},
            }
        }
        envelopes = []
        for vector_id in expected_mutation_vector_ids(mutation_id):
            suffix = vector_id.rsplit("--", 1)[-1]
            mutated = _clone(baseline)
            arguments = mutated["candidate_request"]["arguments"]  # type: ignore[index]
            if suffix == "missing-required":
                arguments.pop("value")
            elif suffix == "unknown-key":
                arguments["extra"] = "candidate"
            else:
                arguments["value"] = 7
            envelopes.append(
                mutation_observer.BrokerArgumentsTarget(baseline, mutated)
            )
        return tuple(envelopes)
    raise _execution_fail("Mutation is deferred or unknown at Task 9B1")


def _g10_envelopes_for(
    mutation_id: str,
    *,
    generation: str,
) -> tuple[mutation_observer.TargetEnvelope, ...]:
    """Adapt each g10 design row to a real B-owned observer target."""

    if mutation_id == "global-m0-bounded-review-record":
        baseline = {
            "target_kind": "campaign_eligibility",
            "all_required_pass": True,
            "attestation_requested": True,
        }
        mutated = _mutate_one(baseline, ("all_required_pass",), False)
        return (
            mutation_observer.AttestationAssuranceTarget(baseline, mutated),
        )
    if mutation_id in {
        "global-m0-review-missing-task",
        "global-m0-review-extra-task",
        "global-m0-review-scope-drift",
        "global-m0-review-missing-component",
        "global-m0-review-extra-component",
    }:
        baseline = {
            "expected_slot_ids": ["slot-001"],
            "effective_slot_ids": ["slot-001"],
            "included_run_count": 1,
        }
        mutated = _mutate_one(baseline, ("effective_slot_ids",), [])
        return (
            mutation_observer.GenerationClosureAssuranceTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "global-m0-review-profile-drift":
        baseline = {
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "predicate_id": "instrument_integrity",
            "expression_predicate_id": "instrument_integrity",
        }
        mutated = _mutate_one(
            baseline,
            ("expression_predicate_id",),
            "trajectory_complete_for_attribution",
        )
        return (
            mutation_observer.ClaimPolicyAssuranceTarget(baseline, mutated),
        )
    if mutation_id == "global-m0-premature-attestation":
        baseline = {
            "target_kind": "campaign_eligibility",
            "all_required_pass": False,
            "attestation_requested": False,
        }
        mutated = _mutate_one(
            baseline,
            ("attestation_requested",),
            True,
        )
        return (
            mutation_observer.AttestationAssuranceTarget(baseline, mutated),
        )
    if mutation_id == "global-m0-premature-phase1b":
        baseline = {
            "review_record": None,
            "stage_d_manifest": None,
            "invocation_attempted": False,
        }
        mutated = _mutate_one(
            baseline,
            ("invocation_attempted",),
            True,
        )
        return (
            mutation_observer.Phase1BPreflightTarget(baseline, mutated),
        )
    if mutation_id in {
        "construct-o01-normalization-drift",
        "construct-o02-unused-source-leak",
        "construct-c01-route-self-report-drift",
    }:
        baseline = {
            "record_type": "observational_leaf",
            "identity": {
                "case_id": "mutation-observer",
                "channel_contract_digest": "sha256:" + "a" * 64,
                "channel_mode": "rpc",
                "generation": generation,
                "run_id": "mutation-observer",
            },
            "leaf_kind": "process_exit_fact",
            "media_type": "application/vnd.ghb.process-exit+json",
            "payload": {"returncode": 0},
            "role": "process-exit-fact",
        }
        baseline["leaf_digest"] = digest_value(
            {
                key: baseline[key]
                for key in (
                    "identity",
                    "leaf_kind",
                    "media_type",
                    "payload",
                    "role",
                )
            }
        )
        mutated = _mutate_one(baseline, ("role",), "eligible")
        return (
            mutation_observer.TrialEvidenceAssuranceTarget(baseline, mutated),
        )
    if mutation_id == "construct-o03-host-attempt-drift":
        baseline = {"projection_state": "complete"}
        mutated = _mutate_one(
            baseline,
            ("projection_state",),
            "missing_transport",
        )
        return (
            mutation_observer.LifecycleMissingTransportTarget(
                baseline,
                mutated,
            ),
        )
    raise _execution_fail("g10 Mutation has no observer adapter")


def apply_closed_mutation(
    mutation_id: str,
    seed_set: MutationTargetSeedSet,
    *,
    authority_source: AuthoritySource | None = None,
) -> tuple[MutationApplication, ...]:
    if mutation_id not in {
        *_TASK9B1_IDS,
        *_TASK9B2_BATCH_A1_IDS,
        *_TASK9B2_BATCH_A2_IDS,
        *_TASK9B2_BATCH_A3_IDS,
        *_TASK9B2_BATCH_A3B_IDS,
        *_TASK9B2_BATCH_B_IDS,
        *_TASK9B2_LIFECYCLE_RESPONSE_IDS,
        *_TASK9B2_TRIAL_EVIDENCE_IDS,
        *_TASK9B2_RUNTIME_SNAPSHOT_IDS,
        *_TASK9B2_VISIBILITY_IDS,
        *_G10_MUTATION_IDS,
    }:
        raise _execution_fail("Mutation is deferred or unknown")
    envelopes = _envelopes_for(
        mutation_id,
        seed_set,
        authority_source=authority_source,
    )
    vector_ids = (
        supported_task9b2_trial_evidence_vector_ids(mutation_id)
        if mutation_id in _TASK9B2_TRIAL_EVIDENCE_IDS
        else expected_mutation_vector_ids(mutation_id)
    )
    if len(envelopes) != len(vector_ids):
        raise _execution_fail("closed mutator vector cardinality drifted")
    return tuple(
        _application(mutation_id, vector_id, envelope)
        for vector_id, envelope in zip(vector_ids, envelopes, strict=True)
    )


def task9b1_checkpoint() -> dict[str, object]:
    return {
        "actual_vectors": "82/82",
        "mutation_integrity": "ready_for_full_verification",
        "observer_runtime_ready": True,
    }
