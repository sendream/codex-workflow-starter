"""Frozen data-only Critical Mutation Catalog for Phase 1A v2."""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from calibration import crosswalk_v2, rpc, runtime_closure
from shared.canonical import CanonicalContractError, load_object
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier import mutation_observer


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


class MutationExecutionError(ValueError):
    """A closed Mutation cannot be applied to the frozen Task 9B1 seeds."""


@dataclass(frozen=True, slots=True)
class MutationTargetSeedSet:
    runtime_closure_bytes: bytes
    crosswalk_bytes: bytes
    revocation_bytes: bytes
    critical_mutation_catalog_bytes: bytes
    object_digest: str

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


def build_task9b1_seed_set(v2_root: Path) -> MutationTargetSeedSet:
    root = Path(v2_root)
    calibration_root = root.parent
    values = (
        (root / "sandbox-runtime-closure.yaml").read_bytes(),
        (root / "trial-crosswalk.yaml").read_bytes(),
        (
            calibration_root
            / "governance"
            / "generation-revocations.json"
        ).read_bytes(),
        (root / "critical-mutations.json").read_bytes(),
    )
    return MutationTargetSeedSet(*values, object_digest=_seed_digest(*values))


def _clone(value: Mapping[str, object]) -> dict[str, object]:
    return copy.deepcopy(dict(value))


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


def _observational_leaf() -> dict[str, object]:
    body: dict[str, object] = {
        "identity": {
            "case_id": "mutation-observer-case",
            "channel_contract_digest": digest_value(
                {"channel": "mutation-observer"}
            ),
            "channel_mode": "rpc",
            "generation": "ghb-calibration-v2",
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
) -> tuple[mutation_observer.TargetEnvelope, ...]:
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
        baseline = _observational_leaf()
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
        baseline = {"closure": runtime}
        mutated = _clone(baseline)
        mounts = mutated["closure"]["mounts"]  # type: ignore[index]
        mounts[0]["source"] = "/tmp/.agent-state/python3.12"
        return (
            mutation_observer.RuntimeMountTarget(
                baseline,
                mutated,
            ),
        )
    if mutation_id == "isolation-inherited-fd":
        baseline = {
            "closure": runtime,
            "candidate_inherited_fds": [0, 1, 2],
            "task_rpc_fd": None,
        }
        mutated = _mutate_one(
            baseline, ("candidate_inherited_fds",), [0, 1, 2, 3]
        )
        return (mutation_observer.RuntimeFdTarget(baseline, mutated),)
    if mutation_id == "self-proof-revoked-v1-replay":
        registry = json.loads(seed.revocation_bytes)
        baseline = {"generation": "ghb-calibration-v2", "registry": registry}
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


def apply_closed_mutation(
    mutation_id: str,
    seed_set: MutationTargetSeedSet,
) -> tuple[MutationApplication, ...]:
    if mutation_id not in {
        *_TASK9B1_IDS,
        *_TASK9B2_BATCH_A1_IDS,
        *_TASK9B2_BATCH_A2_IDS,
    }:
        raise _execution_fail("Mutation is deferred or unknown")
    envelopes = _envelopes_for(mutation_id, seed_set)
    vector_ids = expected_mutation_vector_ids(mutation_id)
    if len(envelopes) != len(vector_ids):
        raise _execution_fail("closed mutator vector cardinality drifted")
    return tuple(
        _application(mutation_id, vector_id, envelope)
        for vector_id, envelope in zip(vector_ids, envelopes, strict=True)
    )


def task9b1_checkpoint() -> dict[str, object]:
    return {
        "actual_vectors": "17/82",
        "mutation_integrity": "blocked",
        "observer_runtime_ready": True,
    }
