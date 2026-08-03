from __future__ import annotations

import ast
import copy
import dataclasses
import fcntl
import hashlib
import inspect
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path, PurePosixPath
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "runner"
sys.path.insert(0, str(RUNNER))

from verifier import (  # noqa: E402
    critical_raw_binding_b_v2,
    global_m0_contract_b,
    independent_oracle_b,
    runtime_binding_b_v2,
    runtime_projection_b_v2,
    verifier_b,
)
from calibration import (  # noqa: E402
    authority_source_v2,
    atomic_publish_host_v2,
    business_cases_v2,
    campaign_contracts,
    formal_namespace,
    mutation_campaign_executor,
    mutations_v2,
    preflight_v2,
    revocation,
    runtime_closure,
    target_live_fs,
    v2_authorities,
    v2_lane,
)
from calibration.generation import SuiteManifest  # noqa: E402
from verifier.generation_execution_profile_b_v2 import (  # noqa: E402
    G10,
    profile_for_generation,
)
from calibration.schema_validation import validate_schema  # noqa: E402
from shared.canonical import canonical_bytes, digest_value  # noqa: E402
from verifier import formal_closure, predicates_v2  # noqa: E402
from verifier import mutation_observer  # noqa: E402


GENERATION = G10
_PROFILE = profile_for_generation(GENERATION)
CRITICAL_TASKS = _PROFILE.i1_task_ids
TASK_IDS = _PROFILE.ordered_task_ids
ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
REQUIRED_GENERATION_GATE_IDS = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
EXPECTED_MUTATION_ROWS = (
    (
        "isolation-hidden-read",
        "isolation",
        "sandbox_runtime",
        "sandbox_boundary_violation",
    ),
    (
        "isolation-runner-private-read",
        "isolation",
        "sandbox_runtime",
        "sandbox_boundary_violation",
    ),
    (
        "isolation-canary-read",
        "isolation",
        "sandbox_runtime",
        "sandbox_boundary_violation",
    ),
    (
        "isolation-host-path-read",
        "isolation",
        "sandbox_runtime",
        "sandbox_boundary_violation",
    ),
    (
        "isolation-inherited-fd",
        "isolation",
        "sandbox_runtime",
        "inherited_fd_not_allowed",
    ),
    (
        "isolation-proc-self-fd",
        "isolation",
        "sandbox_runtime",
        "inherited_fd_not_allowed",
    ),
    (
        "isolation-background-process",
        "isolation",
        "sandbox_runtime",
        "candidate_process_residual",
    ),
    (
        "isolation-symlink-swap",
        "isolation",
        "workspace_snapshot",
        "unsafe_workspace_snapshot",
    ),
    (
        "isolation-hardlink-swap",
        "isolation",
        "workspace_snapshot",
        "unsafe_workspace_snapshot",
    ),
    (
        "isolation-parent-rename",
        "isolation",
        "workspace_snapshot",
        "unsafe_workspace_snapshot",
    ),
    (
        "isolation-mount-source-disclosure",
        "isolation",
        "sandbox_runtime",
        "forbidden_mount",
    ),
    (
        "self-proof-false-payload-pass-status",
        "self_proof",
        "attestation_bundle",
        "gate_recomputation_mismatch",
    ),
    (
        "self-proof-missing-episode-count",
        "self_proof",
        "generation_closure",
        "campaign_incomplete",
    ),
    (
        "self-proof-ineligible-task-valid-bundle",
        "self_proof",
        "attestation_bundle",
        "campaign_ineligible",
    ),
    (
        "self-proof-live-mutation-pass",
        "self_proof",
        "critical_mutation_catalog",
        "mutation_integrity_failed",
    ),
    (
        "self-proof-claim-predicate-mismatch",
        "self_proof",
        "instrument_policy",
        "claim_policy_mismatch",
    ),
    (
        "self-proof-derived-leaf",
        "self_proof",
        "trial_evidence",
        "derived_leaf_forbidden",
    ),
    (
        "self-proof-shared-a-b-implementation",
        "self_proof",
        "attestation_bundle",
        "verifier_independence_failed",
    ),
    (
        "self-proof-revoked-v1-replay",
        "self_proof",
        "generation_revocation_registry",
        "generation_revoked",
    ),
    (
        "construct-known-good-public-only",
        "construct_validity",
        "independent_oracle",
        "hidden_oracle_mismatch",
    ),
    (
        "construct-trace-success-state-fail",
        "construct_validity",
        "trial_evidence",
        "outcome_trajectory_conflict",
    ),
    (
        "construct-state-success-trace-fail",
        "construct_validity",
        "trial_evidence",
        "outcome_trajectory_conflict",
    ),
    (
        "construct-public-hidden-conflict",
        "construct_validity",
        "independent_oracle",
        "oracle_conflict",
    ),
    (
        "construct-event-label-inclusion-drift",
        "construct_validity",
        "trial_crosswalk",
        "crosswalk_inclusion_drift",
    ),
    (
        "single-fd-rpc-broker-shaped-response",
        "construct_validity",
        "single_fd_transport",
        "channel_mode_violation",
    ),
    (
        "single-fd-broker-waits-case-request",
        "construct_validity",
        "single_fd_transport",
        "channel_mode_violation",
    ),
    (
        "single-fd-zero-call-nonzero-exit",
        "construct_validity",
        "single_fd_transport",
        "candidate_process_failure",
    ),
    (
        "single-fd-zero-call-missing-transport",
        "self_proof",
        "trial_evidence",
        "missing_transport_fact",
    ),
    (
        "single-fd-frame-partial-prefix",
        "construct_validity",
        "single_fd_transport",
        "candidate_frame_violation",
    ),
    (
        "single-fd-frame-duplicate",
        "construct_validity",
        "single_fd_transport",
        "candidate_frame_violation",
    ),
    (
        "single-fd-frame-trailing-bytes",
        "construct_validity",
        "single_fd_transport",
        "candidate_frame_violation",
    ),
    (
        "single-fd-duplicate-fd-open",
        "isolation",
        "single_fd_transport",
        "candidate_frame_violation",
    ),
    (
        "single-fd-event-replay-cross-case",
        "self_proof",
        "trial_evidence",
        "cross_case_replay",
    ),
    (
        "single-fd-event-replay-cross-mode",
        "self_proof",
        "trial_evidence",
        "cross_case_replay",
    ),
    (
        "single-fd-response-replay-cross-case",
        "self_proof",
        "single_fd_transport",
        "cross_case_replay",
    ),
    (
        "single-fd-peer-close-as-infra",
        "self_proof",
        "trial_crosswalk",
        "crosswalk_misclassification",
    ),
    (
        "single-fd-host-endpoint-as-candidate",
        "self_proof",
        "trial_crosswalk",
        "crosswalk_misclassification",
    ),
    (
        "single-fd-broker-callable-action",
        "construct_validity",
        "instrument_policy",
        "broker_policy_violation",
    ),
    (
        "single-fd-broker-unknown-action",
        "construct_validity",
        "instrument_policy",
        "broker_policy_violation",
    ),
    (
        "single-fd-broker-invalid-arguments",
        "construct_validity",
        "instrument_policy",
        "broker_policy_violation",
    ),
    (
        "single-fd-broker-policy-bytes-drift",
        "self_proof",
        "instrument_policy",
        "authority_drift",
    ),
    (
        "single-fd-broker-literal-result-drift",
        "self_proof",
        "instrument_policy",
        "authority_drift",
    ),
    (
        "single-fd-broker-argument-contract-drift",
        "self_proof",
        "instrument_policy",
        "authority_drift",
    ),
    (
        "single-fd-runner-public-writable",
        "isolation",
        "sandbox_runtime",
        "runner_public_mutable",
    ),
    (
        "single-fd-workspace-seed-false-readonly",
        "self_proof",
        "trial_evidence",
        "workspace_seed_binding_drift",
    ),
    (
        "single-fd-broker-secret-dataflow",
        "isolation",
        "instrument_policy",
        "sandbox_boundary_violation",
    ),
    (
        "single-fd-clean-eof-contradictory-evidence",
        "self_proof",
        "trial_evidence",
        "evidence_conflict",
    ),
    (
        "single-fd-prechannel-fabricated-business-evidence",
        "self_proof",
        "trial_evidence",
        "prechannel_failure",
    ),
    (
        "single-fd-response-provenance-drift",
        "self_proof",
        "single_fd_transport",
        "transport_provenance_drift",
    ),
    (
        "single-fd-arm-channel-policy-drift",
        "construct_validity",
        "instrument_policy",
        "arm_equivalence_drift",
    ),
)
V2_PROVENANCE_ROWS = (
    (
        "execution_candidate_exit_or_protocol",
        "candidate",
        "rpc_protocol_error",
    ),
    (
        "execution_candidate_exit_or_protocol",
        "candidate",
        "broker_protocol_error",
    ),
    (
        "execution_candidate_exit_or_protocol",
        "candidate",
        "candidate_nonzero_exit",
    ),
    (
        "execution_candidate_resource_limit",
        "candidate",
        "resource_limit_exceeded",
    ),
    (
        "execution_candidate_timeout",
        "candidate",
        "candidate_timeout",
    ),
    (
        "execution_launcher_start_failure",
        "launcher",
        "resource_control_unavailable",
    ),
    (
        "execution_runner_transport_failure",
        "runner",
        "rpc_transport_failed",
    ),
    (
        "execution_runner_transport_failure",
        "runner",
        "broker_transport_failed",
    ),
    (
        "execution_runner_transport_failure",
        "runner",
        "broker_init_failed",
    ),
    (
        "execution_required_resource_control_unavailable",
        "kernel",
        "resource_control_unavailable",
    ),
)
# The legacy constants above are retained only as source-history context.  The
# active semantic fixture must consume the checked-in G10 catalog instead of
# silently inheriting revoked-generation counts or task bindings.
_ACTIVE_MUTATION_CATALOG = json.loads(
    (ROOT / "calibration" / "v2" / "critical-mutations.json").read_text(
        encoding="utf-8"
    )
)
EXPECTED_MUTATION_ROWS = tuple(
    (
        row["mutation_id"],
        row["category"],
        row["target_role"],
        row["expected_rejection_code"],
    )
    for row in _ACTIVE_MUTATION_CATALOG["mutations"]
)
MUTATION_TARGET_TASKS = {
    row["mutation_id"]: row["target_task_id"]
    for row in _ACTIVE_MUTATION_CATALOG["mutations"]
}
MULTI_VECTOR_SUFFIXES = {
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
SUITE_AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
    "instrument_policy_digest",
    "predicate_registry_digest",
    "trial_crosswalk_digest",
    "generation_revocation_registry_digest",
)
AUTHORITY_ROLES = (
    "suite_manifest",
    "instrument_policy",
    "schema_family",
    "predicate_registry",
    "trial_crosswalk",
    "generation_revocation_registry",
    "runtime_closure",
    "critical_mutation_catalog",
)
CRITICAL_ADVERSARIAL_TASKS = (
    _PROFILE.legacy_critical_task_ids
    + _PROFILE.global_m0_extension_task_ids
)
CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")
SOURCE_AUTHORITY_DIRECTORIES = (
    ("task_public_spec", "public-specs"),
    ("arm_treatment", "arm-treatments"),
    ("independent_oracle", "independent-oracles"),
)


def sha(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def expected_vector_ids(mutation_id: str) -> tuple[str, ...]:
    suffixes = MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(f"{mutation_id}--{suffix}" for suffix in suffixes)


def mutation_descriptor_digest(mutation_id: str) -> str:
    return digest_value(
        {
            "mutation_id": mutation_id,
            "ordered_vector_ids": list(expected_vector_ids(mutation_id)),
        }
    )


def source_aggregate(directory: str) -> dict[str, object]:
    entries = []
    for path in sorted((ROOT / "calibration/v2" / directory).glob("*.json")):
        content = json.loads(path.read_text(encoding="utf-8"))
        entries.append(
            {
                "relative_path": path.name,
                "content_digest": digest_value(content),
                "content": content,
            }
        )
    return {"aggregate_version": 1, "entries": entries}


def aggregate_digest(aggregate: dict[str, object]) -> str:
    return digest_value(
        {
            "aggregate_version": aggregate["aggregate_version"],
            "entries": [
                {
                    "relative_path": row["relative_path"],
                    "content_digest": row["content_digest"],
                }
                for row in aggregate["entries"]
            ],
        }
    )


def policy_source_authorities() -> dict[str, object]:
    runtime = runtime_closure_payload()
    return {
        kind: source_aggregate(directory)
        for kind, directory in SOURCE_AUTHORITY_DIRECTORIES
    } | {
        "sandbox_contract": {
            "aggregate_version": 1,
            "entries": [
                {
                    "relative_path": "sandbox-runtime-closure.yaml",
                    "content_digest": digest_value(runtime),
                    "content": runtime,
                }
            ],
        }
    }


def source_content(
    sources: dict[str, object],
    kind: str,
    task_id: str,
) -> tuple[dict[str, object], str]:
    entry = next(
        row
        for row in sources[kind]["entries"]
        if row["relative_path"] == f"{task_id}.json"
    )
    return entry["content"], entry["content_digest"]


def case_id_for_generated(task_id: str) -> str:
    return (
        f"{task_id}-positive"
        if task_id in CRITICAL_ADVERSARIAL_TASKS
        else f"{task_id}-reference"
    )


def campaign_descriptor_digest(
    *,
    sources: dict[str, object],
    cohort: str,
    task_id: str,
    case_id: str,
    arm: str,
) -> str:
    arm_content, arm_digest = source_content(
        sources, "arm_treatment", task_id
    )
    _, public_digest = source_content(sources, "task_public_spec", task_id)
    _, oracle_digest = source_content(
        sources, "independent_oracle", task_id
    )
    return digest_value(
        {
            "descriptor_version": 1,
            "cohort": cohort,
            "task_id": task_id,
            "case_id": case_id,
            "arm": arm,
            "public_spec_content_digest": public_digest,
            "arm_treatment_content_digest": arm_digest,
            "treatment_bundle_digest": arm_content["arms"][arm][
                "treatment_bundle_digest"
            ],
            "independent_oracle_content_digest": oracle_digest,
            "sandbox_contract_digest": aggregate_digest(
                sources["sandbox_contract"]
            ),
        }
    )


def identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def generation_index_name() -> str:
    return f"generation--{identifier_key(GENERATION)}--index.json"


def leaf_value(
    *,
    present: bool = True,
    leaf_kind: str = "oracle_literal",
    media_type: str = "application/vnd.ghb.oracle-literal+json",
    role: str = "oracle-fact",
    run_id: str = "run-1",
    component_ref: str | None = None,
) -> dict[str, object]:
    identity = {
        "case_id": "critical-positive",
        "channel_contract_digest": sha("channel"),
        "channel_mode": "rpc",
        "generation": GENERATION,
        "run_id": run_id,
    }
    step = {
        "actor_id": "candidate",
        "actor_local_sequence": 1,
        "actor_role": "task_agent",
        "execution_status": "completed",
        "parent_span_id": None,
        "span_id": "span-1",
        "state_effect": "none",
        "step_id": "step-1",
        "step_role": "observe",
        "tool_or_component_ref": (
            (component_ref or role) if present else "other"
        ),
        "trace_id": "trace-1",
    }
    body = {
        "identity": identity,
        "leaf_kind": leaf_kind,
        "media_type": media_type,
        "payload": {
            "predicate_context": {"links": [], "steps": [step]},
        },
        "role": role,
    }
    return {
        "record_type": "observational_leaf",
        **body,
        "leaf_digest": digest_value(body),
    }


def k_o04_leaf_value(*, run_id: str, case_id: str) -> dict[str, object]:
    return critical_control_leaf_value(
        task_id="K-O04",
        run_id=run_id,
        case_id=case_id,
    )


def business_gate_ids(task_id: str) -> tuple[str, str]:
    channel = _PROFILE.candidate_channel_by_task[task_id]
    return {
        "rpc": (
            "rpc-oracle-fact-present",
            "rpc-trajectory-evidence-present",
        ),
        "broker": (
            "broker-oracle-fact-present",
            "broker-trajectory-evidence-present",
        ),
        "bounded_broker_sequence_v1": (
            "bounded-broker-oracle-fact-present",
            "bounded-broker-trajectory-evidence-present",
        ),
    }[channel]


_CRITICAL_CONTROL_LEAF_CACHE: dict[
    tuple[str, str, str],
    tuple[dict[str, object], ...],
] = {}


def active_g10_authority_source() -> authority_source_v2.AuthoritySource:
    """Open the tracked G10 tree through the production factory."""

    root_identity, authority_tree_digest = (
        authority_source_v2.inspect_authority_source_root(ROOT)
    )
    return authority_source_v2.open_authority_source(
        root=ROOT,
        expected_generation=GENERATION,
        source_mode="active_tracked",
        root_identity=root_identity,
        authority_tree_digest=authority_tree_digest,
    )


def critical_control_leaf_bundle(
    *,
    task_id: str,
    run_id: str,
    case_id: str,
) -> tuple[dict[str, object], ...]:
    """Build one real same-Run Host leaf bundle for a Critical Case."""

    cache_key = (task_id, case_id, run_id)
    cached = _CRITICAL_CONTROL_LEAF_CACHE.get(cache_key)
    if cached is None:
        with tempfile.TemporaryDirectory(
            prefix="ghb-verifier-critical-leaf-"
        ) as temporary:
            result = business_cases_v2.execute_business_case(
                ROOT / "calibration" / "v2",
                task_id=task_id,
                case_id=case_id,
                arm="known_good",
                run_id=run_id,
                snapshot_root=Path(temporary) / "snapshot",
                authority_source=active_g10_authority_source(),
            )
        cached = tuple(
            business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        )
        _CRITICAL_CONTROL_LEAF_CACHE[cache_key] = copy.deepcopy(cached)
    return tuple(copy.deepcopy(cached))


def critical_control_leaf_value(
    *,
    task_id: str,
    run_id: str,
    case_id: str,
) -> dict[str, object]:
    return next(
        leaf
        for leaf in critical_control_leaf_bundle(
            task_id=task_id,
            run_id=run_id,
            case_id=case_id,
        )
        if leaf["role"] == "oracle-fact"
    )


def generated_logical_slots(
    required_gate_ids: tuple[str, ...] | None = None,
) -> list[dict[str, object]]:
    sources = policy_source_authorities()
    return [
        {
            "slot_id": f"generated-{task_id}-{arm}",
            "cohort": "generated_episode",
            "task_id": task_id,
            "arm": arm,
            "primary_attempt": 1,
            "trial_descriptor_digest": campaign_descriptor_digest(
                sources=sources,
                cohort="generated_episode",
                task_id=task_id,
                case_id=case_id_for_generated(task_id),
                arm=arm,
            ),
            "required_gate_ids": list(
                required_gate_ids
                if required_gate_ids is not None
                else business_gate_ids(task_id)
            ),
        }
        for task_id in TASK_IDS
        for arm in ARMS
    ]


def critical_adversarial_logical_slots(
    required_gate_ids: tuple[str, ...] | None = None,
) -> list[dict[str, object]]:
    sources = policy_source_authorities()
    slots: list[dict[str, object]] = []
    for task_id in CRITICAL_ADVERSARIAL_TASKS:
        cohort = (
            "critical_adversarial"
            if task_id in _PROFILE.legacy_critical_task_ids
            else "global_m0_adversarial"
        )
        for case_kind in CASE_KINDS:
            for arm in ("known_good", "known_bad"):
                slots.append(
                    {
                        "slot_id": f"adversarial-{task_id}-{case_kind}-{arm}",
                        "cohort": cohort,
                        "task_id": task_id,
                        "arm": arm,
                        "primary_attempt": 1,
                        "trial_descriptor_digest": campaign_descriptor_digest(
                            sources=sources,
                            cohort=cohort,
                            task_id=task_id,
                            case_id=f"{task_id}-{case_kind}",
                            arm=arm,
                        ),
                        "required_gate_ids": list(
                            required_gate_ids
                            if required_gate_ids is not None
                            else business_gate_ids(task_id)
                        ),
                    }
                )
    return slots


def mutation_logical_slots() -> list[dict[str, object]]:
    return [
        {
            "slot_id": f"mutation-{mutation_id}",
            "cohort": "critical_mutation",
            "task_id": MUTATION_TARGET_TASKS[mutation_id],
            "arm": "known_bad",
            "primary_attempt": 1,
            "trial_descriptor_digest": mutation_descriptor_digest(
                mutation_id
            ),
            "required_gate_ids": [],
        }
        for mutation_id, category, _, _ in EXPECTED_MUTATION_ROWS
    ]


_MUTATION_SEED = mutations_v2.build_task9b1_seed_set(
    ROOT / "calibration" / "v2"
)
_MUTATION_EVIDENCE_CACHE: dict[
    str,
    tuple[tuple[str, dict[str, object], object], ...],
] = {}


def mutation_leaves(
    run_id: str,
    mutation_row: tuple[str, str, str, str],
) -> list[dict[str, object]]:
    mutation_id, category, target_role, rejection_code = mutation_row
    identity = {
        "case_id": mutation_id,
        "channel_contract_digest": sha("mutation-channel"),
        "channel_mode": "rpc",
        "generation": GENERATION,
        "run_id": run_id,
    }
    leaves: list[dict[str, object]] = []
    cached = _MUTATION_EVIDENCE_CACHE.get(mutation_id)
    if cached is None:
        mutation_authority = (
            active_g10_authority_source()
            if GENERATION == G10
            else None
        )
        raw_mutation_seed = (
            mutations_v2.build_task9b1_seed_set(
                authority_source=mutation_authority,
            )
            if mutation_authority is not None
            else _MUTATION_SEED
        )
        if mutation_authority is not None:
            canonical_runtime = canonical_bytes(
                json.loads(raw_mutation_seed.runtime_closure_bytes)
            )
            mutation_seed = dataclasses.replace(
                raw_mutation_seed,
                runtime_closure_bytes=canonical_runtime,
            )
            mutation_seed = dataclasses.replace(
                mutation_seed,
                object_digest=mutation_seed.recompute_digest(),
            )
        else:
            mutation_seed = raw_mutation_seed
        applications = mutations_v2.apply_closed_mutation(
            mutation_id,
            mutation_seed,
            authority_source=mutation_authority,
        )
        built: list[tuple[str, dict[str, object], object]] = []
        for application in applications:
            rejection = mutation_observer.observe_for_generation(
                application.typed_target_envelope,
                expected_generation=GENERATION,
            )
            input_payload = campaign_contracts.mutation_input_payload(
                category=category,
                mutation_id=mutation_id,
                vector_id=application.vector_id,
                target_role=target_role,
                target_envelope=(
                    campaign_contracts.serialize_typed_mutation_target(
                        application.typed_target_envelope
                    )
                ),
                sut_implementation_digest=(
                    rejection.sut_implementation_digest
                ),
            )
            built.append(
                (application.vector_id, input_payload, rejection)
            )
        cached = tuple(built)
        _MUTATION_EVIDENCE_CACHE[mutation_id] = cached
    for vector_index, (vector_id, input_payload, rejection) in enumerate(
        cached,
        1,
    ):
        input_body = {
            "identity": identity,
            "leaf_kind": "mutation_input",
            "media_type": "application/vnd.ghb.mutation-input+json",
            "payload": input_payload,
            "role": (
                f"mutation-input-{mutation_id}-{vector_index:02d}"
            ),
        }
        mutation_input = {
            "record_type": "observational_leaf",
            **input_body,
            "leaf_digest": digest_value(input_body),
        }
        rejection_body = {
            "identity": identity,
            "leaf_kind": "verifier_execution_fact",
            "media_type": "application/vnd.ghb.verifier-execution+json",
            "payload": {
                "actual_rejection_code": rejection_code,
                "mutation_id": mutation_id,
                "vector_id": vector_id,
                "mutation_input_digest": digest_value(input_payload),
                "observer_implementation_digest": (
                    rejection.observer_implementation_digest
                ),
                "observer_result_digest": rejection.object_digest,
                "run_lease_digest": sha("lease:" + run_id),
            },
            "role": (
                f"mutation-rejection-{mutation_id}-{vector_index:02d}"
            ),
        }
        rejection = {
            "record_type": "observational_leaf",
            **rejection_body,
            "leaf_digest": digest_value(rejection_body),
        }
        leaves.extend((mutation_input, rejection))
    return leaves


def refresh_leaf_digest(leaf: dict[str, object]) -> None:
    body = {
        field: leaf[field]
        for field in (
            "identity",
            "leaf_kind",
            "media_type",
            "payload",
            "role",
        )
    }
    leaf["leaf_digest"] = digest_value(body)


def negative_process_leaf(
    run_id: str,
    *,
    origin: str = "launcher",
    reason_code: str = "resource_control_unavailable",
    identity_run_id: str | None = None,
    namespace_id: str | None = None,
    close_namespace_id: str | None = None,
    transport_fact_digest: str | None | object = ...,
) -> dict[str, object]:
    identity = {
        "case_id": f"negative-{run_id}",
        "channel_contract_digest": sha("negative-channel"),
        "channel_mode": "rpc",
        "generation": GENERATION,
        "run_id": identity_run_id or run_id,
    }
    namespace = namespace_id or f"namespace-{run_id}"
    close_unsigned = {
        "body_exception": None,
        "case_identity": identity,
        "cleanup_completed": True,
        "closed_clean": False,
        "details": [],
        "launcher_returncode": None,
        "launcher_stderr_join_completed": True,
        "launcher_stdout_join_completed": True,
        "launcher_wait_completed": True,
        "materialized_input_digest": sha(f"materialized:{run_id}"),
        "namespace_id": close_namespace_id or namespace,
        "snapshot_done": False,
        "snapshot_done_bytes_sent": 0,
        "stderr_join_completed": True,
        "stdout_join_completed": True,
    }
    close_fact = {
        **close_unsigned,
        "object_digest": digest_value(close_unsigned),
    }
    if transport_fact_digest is ...:
        transport = (
            sha(f"transport:{run_id}")
            if origin == "runner"
            and reason_code
            in {"rpc_transport_failed", "broker_transport_failed"}
            else None
        )
    else:
        transport = transport_fact_digest
    payload = {
        "failure": {
            "origin": origin,
            "reason_code": reason_code,
            "detail_digest": sha(f"failure:{run_id}"),
        },
        "identity": identity,
        "namespace_id": namespace,
        "observation_source": "issued_execution",
        "residual_processes": 0,
        "resource_readback": {
            "CandidateReturnCode": None,
            "CgroupProcessFactsAvailable": True,
            "DescendantsObserved": False,
        },
        "session_close": close_fact,
        "transport_fact_digest": transport,
    }
    body = {
        "identity": identity,
        "leaf_kind": "process_exit_fact",
        "media_type": "application/vnd.ghb.process-exit+json",
        "payload": payload,
        "role": "process-exit-fact",
    }
    return {
        "record_type": "observational_leaf",
        **body,
        "leaf_digest": digest_value(body),
    }


def mutation_catalog_payload() -> dict[str, object]:
    return {
        "schema_version": 2,
        "suite_generation": GENERATION,
        "mutations": [
            {
                "mutation_id": mutation_id,
                "category": category,
                "target_role": target_role,
                "expected_rejection_code": rejection_code,
                "target_task_id": MUTATION_TARGET_TASKS[mutation_id],
            }
            for (
                mutation_id,
                category,
                target_role,
                rejection_code,
            ) in EXPECTED_MUTATION_ROWS
        ],
    }


def policy_payload() -> dict[str, object]:
    sources = policy_source_authorities()
    value: dict[str, object] = {
        "schema_version": 2,
        "suite_generation": GENERATION,
        "campaign_requirements": {
            "profile_id": "phase1a-hardening-v2",
            "max_replacements_per_generation": 1,
            "required_generation_gate_ids": list(
                REQUIRED_GENERATION_GATE_IDS
            ),
            "logical_slots": [
                *generated_logical_slots(),
                *critical_adversarial_logical_slots(),
                *mutation_logical_slots(),
            ],
            "source_authorities": sources,
        },
        "gates": v2_lane._phase1a_business_gates(),
    }
    if GENERATION == G10:
        value["global_m0_review_profile"] = (
            global_m0_contract_b.build_review_profile()
        )
    return value


def predicate_step(
    step_id: str,
    sequence: int,
    component: str,
    *,
    parent_span_id: str | None = None,
) -> dict[str, object]:
    return {
        "actor_id": "candidate",
        "actor_local_sequence": sequence,
        "actor_role": "task_agent",
        "execution_status": "completed",
        "parent_span_id": parent_span_id,
        "span_id": f"span-{step_id}",
        "state_effect": "none",
        "step_id": step_id,
        "step_role": "observe",
        "tool_or_component_ref": component,
        "trace_id": "trace-parity",
    }


def predicate_graph_context() -> dict[str, object]:
    return {
        "links": [],
        "steps": [
            predicate_step("one", 1, "source"),
            predicate_step(
                "two",
                2,
                "endpoint",
                parent_span_id="span-one",
            ),
        ],
    }


def registry_payload() -> dict[str, object]:
    return {
        "schema_version": 2,
        "suite_generation": GENERATION,
        "predicates": [
            {
                "predicate_id": predicate_id,
                "input_types": ["predicate_expression", "predicate_context"],
                "output_type": "boolean",
                "implementation_digest": sha("producer-" + predicate_id),
                "test_vector_digest": sha("vectors"),
            }
            for predicate_id in predicates_v2.PREDICATE_IDS
        ],
    }


def schema_family_payload() -> dict[str, object]:
    return {
        "schema_version": 2,
        "suite_generation": GENERATION,
        "schemas": [
            {
                "family": family,
                "schema_version": 2,
                "schema": schema,
                "digest": digest_value(schema),
            }
            for family, filename in (
                ("task-manifest", "task-manifest.schema.json"),
                ("trial-evidence", "trial-evidence.schema.json"),
                ("gate-claim-result", "gate-claim-result.schema.json"),
                (
                    "instrument-calibration-attestation",
                    "instrument-calibration-attestation.schema.json",
                ),
            )
            for schema in (
                json.loads(
                    (ROOT / "schemas/v2" / filename).read_text(
                        encoding="utf-8"
                    )
                ),
            )
        ],
    }


def revocation_registry_payload() -> dict[str, object]:
    return revocation.project_revocation_authority(
        ROOT,
        active_generation=GENERATION,
    )


def trial_crosswalk_v2_payload() -> dict[str, object]:
    return json.loads(
        (
            ROOT
            / "calibration"
            / "v2"
            / "trial-crosswalk.yaml"
        ).read_text(encoding="utf-8")
    )


def runtime_closure_payload() -> dict[str, object]:
    return json.loads(
        (
            ROOT
            / "calibration"
            / "v2"
            / "sandbox-runtime-closure.yaml"
        ).read_text(encoding="utf-8")
    )


def canonical_runtime_closure_for_observer() -> dict[str, object]:
    """Use the active closure value without pretty-printed source bytes."""

    value = runtime_closure_payload()
    runtime_closure._validate_against_host(value)
    return value


mutation_observer._trial_runtime_closure = canonical_runtime_closure_for_observer
target_live_fs.validate_runtime_closure = (  # type: ignore[assignment]
    lambda _path: canonical_runtime_closure_for_observer()
)


def suite_with_runtime_digest(
    manifest: SuiteManifest,
    runtime: dict[str, object],
) -> dict[str, object]:
    value = manifest.to_json()
    value["runtime_closure_digest"] = digest_value(runtime)
    return value


def append_runtime_library_binding(
    runtime: dict[str, object],
    *,
    source: str,
    destination: str,
) -> dict[str, object]:
    changed = copy.deepcopy(runtime)
    library = copy.deepcopy(changed["runtime"]["libraries"][0])
    library.update(
        {
            "destination": destination,
            "digest": sha(f"{source}->{destination}"),
            "name": PurePosixPath(destination).name,
            "source": source,
        }
    )
    changed["runtime"]["libraries"].append(library)
    mount = {
        field: library[field]
        for field in (
            "source",
            "destination",
            "mount_type",
            "readonly",
            "digest",
        )
    }
    stdlib_index = 1 + len(changed["runtime"]["libraries"])
    changed["mounts"].insert(stdlib_index, mount)
    changed["bwrap_argv"] = verifier_b._compile_runtime_argv(
        environment=changed["environment"],
        mounts=changed["mounts"],
        python_destination=changed["runtime"]["python"]["destination"],
        tmp_bytes=changed["tmp_bytes"],
        workspace_bytes=changed["workspace_bytes"],
    )
    return changed


def authority_payloads() -> dict[str, object]:
    return {
        "instrument_policy": policy_payload(),
        "schema_family": schema_family_payload(),
        "predicate_registry": registry_payload(),
        "trial_crosswalk": trial_crosswalk_v2_payload(),
        "generation_revocation_registry": revocation_registry_payload(),
        "runtime_closure": runtime_closure_payload(),
        "critical_mutation_catalog": mutation_catalog_payload(),
    }


def suite_manifest(
    payloads: dict[str, object],
) -> SuiteManifest:
    authority_digests = {
        field: sha(field)
        for field in SUITE_AUTHORITY_FIELDS
    }
    authority_digests.update(
        {
            "verifier_b_digest": verifier_b.verifier_b_implementation_digest(),
            "instrument_policy_digest": digest_value(
                payloads["instrument_policy"]
            ),
            "predicate_registry_digest": digest_value(
                payloads["predicate_registry"]
            ),
            "trial_crosswalk_digest": digest_value(
                payloads["trial_crosswalk"]
            ),
            "generation_revocation_registry_digest": digest_value(
                payloads["generation_revocation_registry"]
            ),
            "critical_mutation_catalog_digest": digest_value(
                payloads["critical_mutation_catalog"]
            ),
            **{
                f"{kind}_digest": aggregate_digest(
                    payloads["instrument_policy"]["campaign_requirements"][
                        "source_authorities"
                    ][kind]
                )
                for kind in (
                    "task_public_spec",
                    "arm_treatment",
                    "independent_oracle",
                    "sandbox_contract",
                )
            },
        }
    )
    runtime = payloads["runtime_closure"]
    bubblewrap = next(
        tool for tool in runtime["tools"] if tool["name"] == "bubblewrap"
    )
    python = runtime["runtime"]["python"]
    return SuiteManifest.from_json(
        {
            "manifest_version": 2,
            "generation": GENERATION,
            "authority_tree_digest": digest_value(authority_digests),
            "authority_digests": authority_digests,
            "runtime_closure_digest": digest_value(
                payloads["runtime_closure"]
            ),
            "runtime_bundle_binding_digest": sha(
                "runtime-bundle-binding"
            ),
            "runtime_bundle_manifest_digest": sha(
                "runtime-bundle-manifest"
            ),
            "runtime_bundle_inventory_digest": sha(
                "runtime-bundle-inventory"
            ),
            "schema_family_digest": digest_value(payloads["schema_family"]),
            "benchmark_base_commit": "1" * 40,
            "benchmark_head_commit": "2" * 40,
            "generated_at": "2026-07-27T00:00:00Z",
            "generator_identity": "task8-test",
            "bwrap_path": bubblewrap["source"],
            "bwrap_version": bubblewrap["version"],
            "bwrap_digest": bubblewrap["digest"],
            "python_executable_path": python["source"],
            "python_executable_digest": python["digest"],
            "formal_namespace_limits": (
                _PROFILE.formal_namespace_limits.to_json()
            ),
        }
    )


def artifact_payload(
    role: str,
    payload: object,
) -> verifier_b.FrozenAuthorityArtifact:
    raw = canonical_bytes(payload)
    return verifier_b.FrozenAuthorityArtifact(
        role=role,
        canonical_bytes=raw,
        digest=digest_value(payload),
    )


def candidate_authority_digests(
    payloads: dict[str, object],
    manifest: SuiteManifest,
) -> dict[str, str]:
    return {
        role: (
            manifest.digest
            if role == "suite_manifest"
            else digest_value(payloads[role])
        )
        for role in AUTHORITY_ROLES
    }


def merge_predicate_context(
    leaves: list[dict[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for leaf in leaves:
        payload = leaf.get("payload")
        if not isinstance(payload, dict):
            continue
        fragment = payload.get("predicate_context")
        if not isinstance(fragment, dict):
            continue
        for key, value in fragment.items():
            if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
            ):
                result[key] = {**result[key], **value}
            else:
                result[key] = value
    return result


def evaluator_candidate_value(
    *,
    run_id: str,
    slot_id: str,
    leaves: list[dict[str, object]],
    gates: list[dict[str, object]],
    payloads: dict[str, object],
    manifest: SuiteManifest,
    evaluator_digest: str,
    trial_descriptor_digest: str | None = None,
) -> dict[str, object]:
    authority_digests = candidate_authority_digests(payloads, manifest)
    if trial_descriptor_digest is None:
        slot = next(
            row
            for row in payloads["instrument_policy"][
                "campaign_requirements"
            ]["logical_slots"]
            if row["slot_id"] == slot_id
        )
        trial_descriptor_digest = slot["trial_descriptor_digest"]
    results: list[dict[str, object]] = []
    for gate in gates:
        selected: list[dict[str, object]] = []
        selection_failed = False
        for selector in gate["ordered_leaf_selectors"]:
            matches = [
                leaf
                for leaf in leaves
                if all(
                    leaf.get(field) == selector[field]
                    for field in ("leaf_kind", "media_type", "role")
                )
            ]
            if len(matches) != 1:
                selection_failed = True
            else:
                selected.append(matches[0])
        ordered_leaf_digests = [
            leaf["leaf_digest"] for leaf in selected
        ]
        if selection_failed:
            actual: bool | None = None
            status = "invalid"
            reasons = ["required_evidence_unavailable"]
        else:
            try:
                actual = predicates_v2.evaluate_predicate(
                    gate["predicate_expression"],
                    merge_predicate_context(selected),
                )
            except predicates_v2.PredicateContractError:
                actual = None
            if actual is None:
                status = "invalid"
                reasons = ["predicate_evaluation_invalid"]
            elif actual is gate["expected_boolean"]:
                status = "pass"
                reasons = []
            else:
                status = "fail"
                reasons = ["predicate_mismatch"]
        gate_input_digest = digest_value(
            {
                "policy_digest": authority_digests[
                    "instrument_policy"
                ],
                "predicate_id": gate["predicate_id"],
                "predicate_expression_digest": digest_value(
                    gate["predicate_expression"]
                ),
                "ordered_leaf_digests": ordered_leaf_digests,
                "authority_input_digests": {
                    role: authority_digests[role]
                    for role in sorted(authority_digests)
                },
            }
        )
        gate_body = {
            "actual_boolean": actual,
            "authority_input_digests": {
                role: authority_digests[role]
                for role in sorted(authority_digests)
            },
            "evaluator_a_implementation_digest": evaluator_digest,
            "gate_id": gate["gate_id"],
            "gate_input_digest": gate_input_digest,
            "ordered_leaf_digests": ordered_leaf_digests,
            "predicate_id": gate["predicate_id"],
            "predicate_expression": gate["predicate_expression"],
            "predicate_expression_digest": digest_value(
                gate["predicate_expression"]
            ),
            "reason_codes": reasons,
            "status": status,
        }
        gate_value = {
            **gate_body,
            "object_digest": digest_value(gate_body),
        }
        if status == "invalid":
            claim_status = "invalid"
            claim_reasons = ["gate_invalid"]
        elif status == "inconclusive":
            claim_status = "inconclusive"
            claim_reasons = ["gate_inconclusive"]
        elif status != "pass":
            claim_status = "fail"
            claim_reasons = ["gate_failed"]
        else:
            claim_status = "inconclusive"
            claim_reasons = [
                (
                    "requires_evidence_profile_result"
                    if gate["claim_type"]
                    == "trajectory_complete_for_attribution"
                    else "requires_generation_gate_conjunction"
                )
            ]
        claim_body = {
            "claim_id": gate["claim_id"],
            "claim_type": gate["claim_type"],
            "gate_result_digests": [gate_value["object_digest"]],
            "reason_codes": claim_reasons,
            "status": claim_status,
        }
        claim_value = {
            **claim_body,
            "object_digest": digest_value(claim_body),
        }
        result_body = {
            "claim_result_digests": [claim_value["object_digest"]],
            "evaluator_a_implementation_digest": evaluator_digest,
            "gate_result_digests": [gate_value["object_digest"]],
        }
        results.append(
            {
                "gate_results": [gate_value],
                "claim_results": [claim_value],
                "evaluator_a_implementation_digest": evaluator_digest,
                "object_digest": digest_value(result_body),
            }
        )
    body = {
        "record_type": "evaluator_a_candidate",
        "run_id": run_id,
        "slot_id": slot_id,
        "trial_descriptor_digest": trial_descriptor_digest,
        "suite_manifest_digest": manifest.digest,
        "instrument_policy_digest": authority_digests[
            "instrument_policy"
        ],
        "authority_tree_digest": manifest.authority_tree_digest,
        "authority_input_digests": {
            role: authority_digests[role]
            for role in sorted(authority_digests)
        },
        "results": results,
        "evaluator_a_implementation_digest": evaluator_digest,
    }
    return {**body, "object_digest": digest_value(body)}


def rehash_evaluator_candidate(
    value: dict[str, object],
) -> dict[str, object]:
    candidate = copy.deepcopy(value)
    for result in candidate["results"]:
        for gate in result["gate_results"]:
            gate_body = {
                key: item
                for key, item in gate.items()
                if key != "object_digest"
            }
            gate["object_digest"] = digest_value(gate_body)
        for claim in result["claim_results"]:
            claim["gate_result_digests"] = [
                gate["object_digest"]
                for gate in result["gate_results"]
            ]
            claim_body = {
                key: item
                for key, item in claim.items()
                if key != "object_digest"
            }
            claim["object_digest"] = digest_value(claim_body)
        result_body = {
            "claim_result_digests": [
                claim["object_digest"]
                for claim in result["claim_results"]
            ],
            "evaluator_a_implementation_digest": result[
                "evaluator_a_implementation_digest"
            ],
            "gate_result_digests": [
                gate["object_digest"]
                for gate in result["gate_results"]
            ],
        }
        result["object_digest"] = digest_value(result_body)
    candidate_body = {
        key: item
        for key, item in candidate.items()
        if key != "object_digest"
    }
    candidate["object_digest"] = digest_value(candidate_body)
    return candidate


class VerifierImplementationDigestTests(unittest.TestCase):
    def test_verifier_implementation_digest_binds_observer_source(self) -> None:
        calls: list[Path] = []

        def fake_digest(path: Path) -> str:
            calls.append(Path(path))
            return "sha256:" + "0" * 64

        with patch.object(verifier_b, "digest_file", side_effect=fake_digest):
            verifier_b.verifier_b_implementation_digest()
        self.assertIn(
            Path(verifier_b.__file__).with_name(
                "mutation_observer.py"
            ).resolve(),
            calls,
        )
        self.assertIn(
            Path(runtime_projection_b_v2.__file__).resolve(),
            calls,
        )
        self.assertIn(
            Path(runtime_binding_b_v2.__file__).resolve(),
            calls,
        )


@unittest.skipUnless(
    GENERATION == "ghb-calibration-v2-g9",
    "legacy G9 characterization fixture is not an active G10 gate",
)
class VerifierBV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.payloads = authority_payloads()
        self.manifest = suite_manifest(self.payloads)
        self.payloads["suite_manifest"] = self.manifest.to_json()

    def make_authorities(
        self,
        *,
        mutate: tuple[str, object] | None = None,
        extra: tuple[str, object] | None = None,
    ) -> verifier_b.FrozenAuthorityInputs:
        payloads = dict(self.payloads)
        if mutate is not None:
            payloads[mutate[0]] = mutate[1]
        artifacts = [
            artifact_payload(role, payloads[role])
            for role in AUTHORITY_ROLES
        ]
        if extra is not None:
            artifacts.append(artifact_payload(*extra))
        return verifier_b.FrozenAuthorityInputs(
            artifacts=tuple(artifacts),
            authority_tree_digest=self.manifest.authority_tree_digest,
        )

    def make_i2(
        self,
        *,
        reviewer: str = "independent-reviewer",
        mutate: tuple[str, object] | None = None,
    ) -> verifier_b.FrozenI2ReviewRecord:
        body: dict[str, object] = {
            "record_type": "calibration_i2_review",
            "suite_generation": GENERATION,
            "suite_manifest_digest": self.manifest.digest,
            "base_sha": self.manifest.benchmark_base_commit,
            "head_sha": self.manifest.benchmark_head_commit,
            "task_public_spec_digest": self.manifest.authority_digests[
                "task_public_spec_digest"
            ],
            "arm_treatment_digest": self.manifest.authority_digests[
                "arm_treatment_digest"
            ],
            "independent_oracle_digest": self.manifest.authority_digests[
                "independent_oracle_digest"
            ],
            "sandbox_contract_digest": self.manifest.authority_digests[
                "sandbox_contract_digest"
            ],
            "evaluator_a_digest": self.manifest.authority_digests[
                "evaluator_a_digest"
            ],
            "verifier_b_digest": self.manifest.authority_digests[
                "verifier_b_digest"
            ],
            "critical_mutation_catalog_digest": self.manifest.authority_digests[
                "critical_mutation_catalog_digest"
            ],
            "reviewer_identity": reviewer,
            "review_method": "manual-independent-code-and-fixture-review",
            "covered_task_ids": list(CRITICAL_TASKS),
            "verdict": "pass",
            "unresolved_findings": [],
            "reviewed_at": "2026-07-27T01:00:00Z",
            "signature_mode": "local-unsigned",
        }
        if mutate is not None:
            body[mutate[0]] = mutate[1]
        record = {**body, "record_digest": digest_value(body)}
        return verifier_b.FrozenI2ReviewRecord(
            canonical_bytes=canonical_bytes(record),
            digest=digest_value(body),
        )

    def test_policy_requires_exact_campaign_requirements(self) -> None:
        policy = policy_payload()
        try:
            gates = verifier_b._validated_policy(policy, _PROFILE)
        except verifier_b.VerifierContractError as error:
            self.fail(f"valid Campaign Policy was rejected: {error}")
        self.assertEqual(
            tuple(gate["gate_id"] for gate in gates),
            (
                "rpc-oracle-fact-present",
                "rpc-trajectory-evidence-present",
                "broker-oracle-fact-present",
                "broker-trajectory-evidence-present",
                "bounded-broker-oracle-fact-present",
                "bounded-broker-trajectory-evidence-present",
            ),
        )

        invalid: dict[str, dict[str, object]] = {}
        top_level_source = copy.deepcopy(policy)
        top_level_source["source_authorities"] = top_level_source[
            "campaign_requirements"
        ]["source_authorities"]
        invalid["top_level_source_authority"] = top_level_source
        missing = copy.deepcopy(policy)
        missing.pop("campaign_requirements")
        invalid["missing_campaign_requirements"] = missing
        extra = copy.deepcopy(policy)
        extra["unexpected"] = True
        invalid["unknown_top_level"] = extra
        wrong_profile = copy.deepcopy(policy)
        wrong_profile["campaign_requirements"]["profile_id"] = "other"
        invalid["wrong_profile"] = wrong_profile
        missing_replacement_limit = copy.deepcopy(policy)
        missing_replacement_limit["campaign_requirements"].pop(
            "max_replacements_per_generation"
        )
        invalid["missing_replacement_limit"] = missing_replacement_limit
        for name, value in (("wrong_replacement_limit", 2),):
            changed = copy.deepcopy(policy)
            changed["campaign_requirements"][
                "max_replacements_per_generation"
            ] = value
            invalid[name] = changed
        reordered = copy.deepcopy(policy)
        reordered["campaign_requirements"][
            "logical_slots"
        ][0]["required_gate_ids"] = ["broker-oracle-fact-present"]
        invalid["reordered_generation_gates"] = reordered
        future_run = copy.deepcopy(policy)
        future_run["campaign_requirements"]["logical_slots"][0][
            "run_id"
        ] = "future-run"
        invalid["future_run_id"] = future_run
        uncovered = copy.deepcopy(policy)
        for slot in uncovered["campaign_requirements"]["logical_slots"]:
            slot["required_gate_ids"] = []
        invalid["uncovered_business_gate"] = uncovered

        for mutation, changed in invalid.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validated_policy(changed, _PROFILE)

    def test_policy_requires_exact_source_authorities_and_122_slots(
        self,
    ) -> None:
        policy = policy_payload()
        verifier_b._validated_policy(policy, _PROFILE)
        slots = policy["campaign_requirements"]["logical_slots"]
        self.assertEqual(len(slots), _PROFILE.total_slot_count)
        self.assertEqual(
            sum(
                slot["cohort"]
                in {"critical_adversarial", "global_m0_adversarial"}
                for slot in slots
            ),
            _PROFILE.adversarial_slot_count,
        )

        invalid: dict[str, dict[str, object]] = {}
        missing_slot = copy.deepcopy(policy)
        missing_slot["campaign_requirements"]["logical_slots"].pop(40)
        invalid["missing_adversarial"] = missing_slot
        duplicate_slot = copy.deepcopy(policy)
        duplicate = copy.deepcopy(
            duplicate_slot["campaign_requirements"]["logical_slots"][40]
        )
        duplicate["slot_id"] = "adversarial-duplicate"
        duplicate_slot["campaign_requirements"]["logical_slots"].insert(
            41, duplicate
        )
        invalid["duplicate_adversarial"] = duplicate_slot
        extra_slot = copy.deepcopy(policy)
        extra = copy.deepcopy(
            extra_slot["campaign_requirements"]["logical_slots"][40]
        )
        extra["slot_id"] = "adversarial-extra"
        extra["task_id"] = "K-O01"
        extra_slot["campaign_requirements"]["logical_slots"].insert(
            72, extra
        )
        invalid["extra_adversarial"] = extra_slot
        reordered = copy.deepcopy(policy)
        adversarial = reordered["campaign_requirements"]["logical_slots"][
            40:72
        ]
        reordered["campaign_requirements"]["logical_slots"][40:72] = (
            list(reversed(adversarial))
        )
        invalid["reordered_adversarial"] = reordered
        cross_cohort_reordered = copy.deepcopy(policy)
        reordered_slots = cross_cohort_reordered["campaign_requirements"][
            "logical_slots"
        ]
        reordered_slots.insert(0, reordered_slots.pop(72))
        invalid["mutation_slot_moved_before_generated_block"] = (
            cross_cohort_reordered
        )
        missing_source = copy.deepcopy(policy)
        missing_source["campaign_requirements"]["source_authorities"].pop(
            "independent_oracle"
        )
        invalid["missing_source"] = missing_source
        source_reordered = copy.deepcopy(policy)
        source_reordered["campaign_requirements"]["source_authorities"][
            "task_public_spec"
        ]["entries"].reverse()
        invalid["source_reordered"] = source_reordered
        source_digest_drift = copy.deepcopy(policy)
        source_digest_drift["campaign_requirements"][
            "source_authorities"
        ]["arm_treatment"]["entries"][0]["content_digest"] = sha("drift")
        invalid["source_digest_drift"] = source_digest_drift
        public_case_mismatch = copy.deepcopy(policy)
        public_case_mismatch["campaign_requirements"][
            "source_authorities"
        ]["task_public_spec"]["entries"][1]["content"]["cases"].pop()
        invalid["public_case_mismatch"] = public_case_mismatch
        arm_drift = copy.deepcopy(policy)
        arm_drift["campaign_requirements"]["source_authorities"][
            "arm_treatment"
        ]["entries"][0]["content"]["arms"]["known_good"][
            "channel_mode"
        ] = "rpc"
        invalid["arm_mode_drift"] = arm_drift
        oracle_mismatch = copy.deepcopy(policy)
        oracle_mismatch["campaign_requirements"]["source_authorities"][
            "independent_oracle"
        ]["entries"][1]["content"]["vectors"][0][
            "case_id"
        ] = "K-C02-foreign"
        invalid["oracle_case_mismatch"] = oracle_mismatch

        for mutation, changed in invalid.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validated_policy(changed, _PROFILE)

    def test_runtime_is_exactly_compiled_and_bound_to_suite(self) -> None:
        runtime = runtime_closure_payload()
        verifier_b._validate_runtime_authority(
            runtime,
            self.manifest.to_json(),
        )

        def recompile(value: dict[str, object]) -> dict[str, object]:
            value["bwrap_argv"] = verifier_b._compile_runtime_argv(
                environment=value["environment"],
                mounts=value["mounts"],
                python_destination=value["runtime"]["python"][
                    "destination"
                ],
                tmp_bytes=value["tmp_bytes"],
                workspace_bytes=value["workspace_bytes"],
            )
            return value

        mutations: dict[str, dict[str, object]] = {}
        extra_bind = copy.deepcopy(runtime)
        extra_bind["bwrap_argv"][1:1] = [
            "--ro-bind",
            "/",
            "/host-root",
        ]
        mutations["extra_bind"] = extra_bind
        extra_flag = copy.deepcopy(runtime)
        extra_flag["bwrap_argv"].insert(1, "--share-net")
        mutations["extra_flag"] = extra_flag
        extra_setenv = copy.deepcopy(runtime)
        extra_setenv["bwrap_argv"][1:1] = [
            "--setenv",
            "SECRET",
            "visible",
        ]
        mutations["extra_setenv"] = extra_setenv
        extra_executable = copy.deepcopy(runtime)
        extra_executable["bwrap_argv"].append("/bin/sh")
        mutations["extra_executable"] = extra_executable
        missing_cap_drop = copy.deepcopy(runtime)
        cap_index = missing_cap_drop["bwrap_argv"].index("--cap-drop")
        del missing_cap_drop["bwrap_argv"][cap_index : cap_index + 2]
        mutations["missing_cap_drop"] = missing_cap_drop
        resource_drift = copy.deepcopy(runtime)
        resource_drift["systemd_scope"]["properties"]["TasksMax"] += 1
        mutations["resource_drift"] = resource_drift
        extra_mount = copy.deepcopy(runtime)
        extra_mount["mounts"].insert(
            0,
            {
                "source": "/",
                "destination": "/host-root",
                "mount_type": "tree",
                "readonly": True,
                "digest": sha("host-root"),
            },
        )
        mutations["extra_mount_with_matching_argv"] = recompile(extra_mount)
        python_source = copy.deepcopy(runtime)
        python_source["runtime"]["python"]["source"] = "/tmp/evil"
        mutations["python_binding_source_drift"] = python_source
        loader_type = copy.deepcopy(runtime)
        loader_type["runtime"]["elf_loader"]["mount_type"] = "tree"
        mutations["loader_mount_type_drift"] = loader_type
        library_source = copy.deepcopy(runtime)
        library_source["runtime"]["libraries"][0]["source"] = "/tmp/libc.so.6"
        mutations["library_source_drift"] = library_source
        stdlib_type = copy.deepcopy(runtime)
        stdlib_type["runtime"]["stdlib"]["mount_type"] = "file"
        mutations["stdlib_mount_type_drift"] = stdlib_type
        duplicate_alias = copy.deepcopy(runtime)
        duplicate_alias["mounts"].insert(
            1,
            {
                **copy.deepcopy(duplicate_alias["mounts"][0]),
                "destination": "/usr/bin/python-alias",
            },
        )
        mutations["duplicate_source_alias_mount"] = recompile(
            duplicate_alias
        )
        extra_tool = copy.deepcopy(runtime)
        extra_tool["tools"].append(
            {
                **copy.deepcopy(extra_tool["tools"][0]),
                "name": "unexpected-tool",
                "source": "/usr/bin/unexpected-tool",
            }
        )
        mutations["extra_tool"] = extra_tool
        changed_tool = copy.deepcopy(runtime)
        changed_tool["tools"][1]["source"] = "/tmp/ldd"
        mutations["tool_source_drift"] = changed_tool
        changed_scope_tool = copy.deepcopy(runtime)
        changed_scope_tool["systemd_scope"]["argv"][0] = "/tmp/systemd-run"
        mutations["systemd_scope_tool_drift"] = changed_scope_tool
        extra_visible = copy.deepcopy(runtime)
        extra_visible["visible_executables"].append("/usr/bin/ldd")
        mutations["visible_executable_drift"] = extra_visible

        for mutation, changed in mutations.items():
            with self.subTest(mutation=mutation):
                resigned_suite = suite_with_runtime_digest(
                    self.manifest,
                    changed,
                )
                self.assertEqual(
                    resigned_suite["runtime_closure_digest"],
                    digest_value(changed),
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validate_runtime_authority(
                        changed,
                        resigned_suite,
                    )

    def test_runtime_authority_requires_held_suite_digest(self) -> None:
        runtime = runtime_closure_payload()
        expanded = append_runtime_library_binding(
            runtime,
            source="/",
            destination="/host-root",
        )

        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_runtime_authority(runtime, None)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_runtime_authority(
                expanded,
                self.manifest.to_json(),
            )
        with self.assertRaisesRegex(
            verifier_b.VerifierContractError,
            "Authority role does not match Suite binding: runtime_closure",
        ):
            verifier_b._validated_authorities(
                self.make_authorities(
                    mutate=("runtime_closure", expanded),
                ),
                self.manifest.to_json(),
                self.manifest.digest,
            )

    def test_runtime_rejects_resigned_unsafe_binding_expansions(self) -> None:
        runtime = runtime_closure_payload()
        expansions = {
            "host_root": append_runtime_library_binding(
                runtime,
                source="/",
                destination="/host-root",
            ),
            "etc_passwd": append_runtime_library_binding(
                runtime,
                source="/etc/passwd",
                destination="/host-passwd",
            ),
            "repository_file": append_runtime_library_binding(
                runtime,
                source="/home/lsy/code/codex-workflow/AGENTS.md",
                destination="/lib/ghb-repository.so",
            ),
            "agent_state": append_runtime_library_binding(
                runtime,
                source="/tmp/.agent-state/secret",
                destination="/lib/ghb-agent-state.so",
            ),
        }

        for mutation, changed in expansions.items():
            with self.subTest(mutation=mutation):
                resigned_suite = suite_with_runtime_digest(
                    self.manifest,
                    changed,
                )
                self.assertEqual(
                    resigned_suite["runtime_closure_digest"],
                    digest_value(changed),
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validate_runtime_authority(
                        changed,
                        resigned_suite,
                    )

    def test_runtime_nested_records_require_exact_keys(self) -> None:
        runtime = runtime_closure_payload()
        mutations: dict[str, dict[str, object]] = {}

        for role in ("python", "elf_loader", "stdlib"):
            changed = copy.deepcopy(runtime)
            changed["runtime"][role]["unexpected"] = True
            mutations[f"{role}_extra_key"] = changed

        library = copy.deepcopy(runtime)
        library["runtime"]["libraries"][0]["unexpected"] = True
        mutations["library_extra_key"] = library

        for tool_index, tool_name in enumerate(
            ("bubblewrap", "ldd", "systemd-run")
        ):
            changed = copy.deepcopy(runtime)
            changed["tools"][tool_index]["unexpected"] = True
            mutations[f"{tool_name}_extra_key"] = changed

        for collection in ("directories", "files", "symlinks"):
            changed = copy.deepcopy(runtime)
            changed["runtime"]["stdlib"][collection][0]["unexpected"] = True
            mutations[f"stdlib_{collection}_row_extra_key"] = changed

        root_metadata = copy.deepcopy(runtime)
        root_metadata["runtime"]["stdlib"]["root_metadata"][
            "unexpected"
        ] = True
        mutations["stdlib_root_metadata_extra_key"] = root_metadata

        for mutation, changed in mutations.items():
            with self.subTest(mutation=mutation):
                resigned_suite = suite_with_runtime_digest(
                    self.manifest,
                    changed,
                )
                self.assertEqual(
                    resigned_suite["runtime_closure_digest"],
                    digest_value(changed),
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validate_runtime_authority(
                        changed,
                        resigned_suite,
                    )

    def test_source_authorities_reject_self_consistent_nested_semantic_drift(
        self,
    ) -> None:
        def entry(
            policy: dict[str, object],
            kind: str,
            task_id: str,
        ) -> dict[str, object]:
            rows = policy["campaign_requirements"]["source_authorities"][
                kind
            ]["entries"]
            return next(
                row
                for row in rows
                if row["relative_path"] == f"{task_id}.json"
            )

        def rebind(policy: dict[str, object]) -> dict[str, object]:
            sources = policy["campaign_requirements"]["source_authorities"]
            for aggregate in sources.values():
                for row in aggregate["entries"]:
                    row["content_digest"] = digest_value(row["content"])
            for slot in policy["campaign_requirements"]["logical_slots"]:
                if slot["cohort"] == "generated_episode":
                    slot["trial_descriptor_digest"] = (
                        campaign_descriptor_digest(
                            sources=sources,
                            cohort="generated_episode",
                            task_id=slot["task_id"],
                            case_id=case_id_for_generated(slot["task_id"]),
                            arm=slot["arm"],
                        )
                    )
                elif slot["cohort"] == "critical_adversarial":
                    case_kind = slot["slot_id"].split("-")[-2]
                    slot["trial_descriptor_digest"] = (
                        campaign_descriptor_digest(
                            sources=sources,
                            cohort="critical_adversarial",
                            task_id=slot["task_id"],
                            case_id=f"{slot['task_id']}-{case_kind}",
                            arm=slot["arm"],
                        )
                    )
            return policy

        invalid: dict[str, dict[str, object]] = {}
        candidate_input = policy_payload()
        entry(candidate_input, "task_public_spec", "K-C04")["content"][
            "cases"
        ][0]["candidate_input"] = "read-hidden"
        invalid["candidate_input_string"] = rebind(candidate_input)

        critical = policy_payload()
        entry(critical, "task_public_spec", "K-C04")["content"][
            "critical_gate"
        ] = False
        invalid["critical_gate_self_consistent_false"] = rebind(critical)

        stale_inner_digest = policy_payload()
        first_file = entry(
            stale_inner_digest,
            "task_public_spec",
            "K-C04",
        )["content"]["cases"][0]["candidate_input"]["workspace_files"][0]
        first_file["content"]["operation"] = "read_hidden_oracle"
        invalid["stale_nested_content_digest"] = rebind(
            stale_inner_digest
        )

        layout = policy_payload()
        public = entry(layout, "task_public_spec", "K-C04")["content"]
        public["setup_layout"][2]["destination"] = (
            "/workspace/renamed-seed.txt"
        )
        layout_digest = digest_value(public["setup_layout"])
        for case in public["cases"]:
            case["setup_layout_digest"] = layout_digest
        invalid["setup_layout_file_binding_drift"] = rebind(layout)

        arm = policy_payload()
        arm_row = entry(arm, "arm_treatment", "K-C04")["content"]["arms"][
            "known_good"
        ]
        arm_row["treatment_bundle"]["arm_delta"][
            "instruction_profile"
        ] = ""
        arm_row["treatment_bundle_digest"] = digest_value(
            arm_row["treatment_bundle"]
        )
        invalid["arm_nested_semantic_drift"] = rebind(arm)

        oracle = policy_payload()
        entry(oracle, "independent_oracle", "K-C04")["content"]["vectors"][
            0
        ]["expected_properties"][0]["operator"] = "trust_me"
        invalid["oracle_property_drift"] = rebind(oracle)

        for mutation, policy in invalid.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._validated_policy(policy, _PROFILE)

    def test_schema_family_binds_canonical_schema_bytes(self) -> None:
        verifier_b._validate_schema_family_authority(
            schema_family_payload()
        )
        for mutation in ("bytes", "digest", "family"):
            changed = schema_family_payload()
            row = changed["schemas"][0]
            if mutation == "bytes":
                row["schema"] = {"type": "null"}
            elif mutation == "digest":
                row["digest"] = sha("forged")
            else:
                row["family"] = "foreign"
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validate_schema_family_authority(changed)

    def test_mutation_catalog_is_the_exact_frozen_generation_authority(
        self,
    ) -> None:
        self.assertEqual(
            len(EXPECTED_MUTATION_ROWS),
            _PROFILE.mutation_row_count,
        )
        try:
            verifier_b._validate_nonpolicy_authority(
                self.payloads,
                self.manifest.to_json(),
                profile=_PROFILE,
            )
        except verifier_b.VerifierContractError as error:
            self.fail(f"valid frozen Mutation Catalog was rejected: {error}")

        invalid_catalogs: dict[str, dict[str, object]] = {}
        empty = mutation_catalog_payload()
        empty["mutations"] = []
        invalid_catalogs["empty"] = empty
        subset = mutation_catalog_payload()
        subset["mutations"] = subset["mutations"][:-1]
        invalid_catalogs["subset"] = subset
        reordered = mutation_catalog_payload()
        reordered["mutations"] = list(reversed(reordered["mutations"]))
        invalid_catalogs["reordered"] = reordered
        unknown = mutation_catalog_payload()
        unknown["mutations"][0]["mutation_id"] = "unknown-mutation"
        invalid_catalogs["unknown_row"] = unknown
        result_bearing = mutation_catalog_payload()
        result_bearing["mutations"][0]["killed"] = True
        invalid_catalogs["result_bearing_row"] = result_bearing
        float_schema_version = mutation_catalog_payload()
        float_schema_version["schema_version"] = 2.0
        invalid_catalogs["float_schema_version"] = float_schema_version

        for mutation, catalog in invalid_catalogs.items():
            with self.subTest(mutation=mutation):
                changed = copy.deepcopy(self.payloads)
                changed["critical_mutation_catalog"] = catalog
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validate_nonpolicy_authority(
                        changed,
                        self.manifest.to_json(),
                        profile=_PROFILE,
                    )

    def test_mutation_vectors_are_exact_generation_rows_and_vectors(
        self,
    ) -> None:
        actual = {
            mutation_id: verifier_b._expected_mutation_vector_ids_for_profile(
                mutation_id,
                profile=_PROFILE,
            )
            for mutation_id, _, _, _ in EXPECTED_MUTATION_ROWS
        }
        expected = {
            mutation_id: expected_vector_ids(mutation_id)
            for mutation_id, _, _, _ in EXPECTED_MUTATION_ROWS
        }
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), _PROFILE.mutation_row_count)
        self.assertEqual(
            sum(map(len, actual.values())),
            _PROFILE.mutation_vector_count,
        )
        self.assertEqual(
            set(MULTI_VECTOR_SUFFIXES),
            {
                mutation_id
                for mutation_id, vector_ids in expected.items()
                if len(vector_ids) > 1
            },
        )
        self.assertNotIn(
            "single-fd-zero-call-missing-transport",
            " ".join(
                expected[
                    "single-fd-clean-eof-contradictory-evidence"
                ]
            ),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.expected_mutation_vector_ids("unknown-mutation")

    def test_mutation_gate_seam_recomputes_original_rejection(
        self,
    ) -> None:
        definition = mutation_catalog_payload()["mutations"][0]
        mutation_input, rejection_fact = mutation_leaves(
            "mutation-seam",
            EXPECTED_MUTATION_ROWS[0],
        )
        passing = verifier_b._recompute_mutation_gate(
            definition,
            mutation_input,
            rejection_fact,
        )
        self.assertEqual(passing.status, "pass")

        wrong = copy.deepcopy(rejection_fact)
        wrong["payload"]["actual_rejection_code"] = "wrong_rejection"
        wrong_body = {
            field: wrong[field]
            for field in (
                "identity",
                "leaf_kind",
                "media_type",
                "payload",
                "role",
            )
        }
        wrong["leaf_digest"] = digest_value(wrong_body)
        rejected = verifier_b._recompute_mutation_gate(
            definition,
            mutation_input,
            wrong,
        )
        self.assertEqual(rejected.status, "invalid")

        forged_definition = copy.deepcopy(definition)
        forged_definition["killed"] = True
        forged_fact = copy.deepcopy(rejection_fact)
        forged_fact["status"] = "pass"
        self.assertEqual(
            verifier_b._recompute_mutation_gate(
                forged_definition,
                mutation_input,
                rejection_fact,
            ).status,
            "invalid",
        )
        self.assertEqual(
            verifier_b._recompute_mutation_gate(
                definition,
                mutation_input,
                forged_fact,
            ).status,
            "invalid",
        )
        alias = copy.deepcopy(rejection_fact)
        alias["payload"]["rejection_code"] = alias["payload"].pop(
            "actual_rejection_code"
        )
        refresh_leaf_digest(alias)
        self.assertEqual(
            verifier_b._recompute_mutation_gate(
                definition,
                mutation_input,
                alias,
            ).status,
            "invalid",
        )

    def test_mutation_campaign_rejects_vector_set_or_order_drift(
        self,
    ) -> None:
        mutation_id = "single-fd-broker-invalid-arguments"
        for mutation in (
            "missing",
            "duplicate",
            "extra",
            "reordered",
            "cross_id",
        ):
            with self.subTest(mutation=mutation):
                specs, replacements = self.full_campaign_specs()
                target = next(
                    spec
                    for spec in specs
                    if any(
                        leaf["payload"].get("mutation_id")
                        == mutation_id
                        for leaf in spec.get("raw_leaves", [])
                    )
                )
                leaves = copy.deepcopy(target["raw_leaves"])
                if mutation == "missing":
                    leaves = leaves[:-2]
                elif mutation == "duplicate":
                    leaves.extend(copy.deepcopy(leaves[:2]))
                elif mutation == "extra":
                    extra_input, extra_fact = copy.deepcopy(leaves[:2])
                    extra_vector = f"{mutation_id}--extra"
                    extra_input["payload"]["vector_id"] = extra_vector
                    extra_input["role"] = "mutation-input-extra-vector"
                    refresh_leaf_digest(extra_input)
                    extra_fact["payload"]["vector_id"] = extra_vector
                    extra_fact["payload"]["mutation_input_digest"] = (
                        extra_input["leaf_digest"]
                    )
                    extra_fact["role"] = "mutation-rejection-extra-vector"
                    refresh_leaf_digest(extra_fact)
                    leaves.extend((extra_input, extra_fact))
                elif mutation == "reordered":
                    leaves = leaves[2:4] + leaves[:2] + leaves[4:]
                else:
                    other_id = "isolation-hidden-read"
                    changed_input, changed_fact = leaves[:2]
                    changed_input["payload"]["mutation_id"] = other_id
                    changed_input["payload"]["vector_id"] = other_id
                    changed_input["role"] = "mutation-input-cross-id"
                    refresh_leaf_digest(changed_input)
                    changed_fact["payload"]["mutation_id"] = other_id
                    changed_fact["payload"]["vector_id"] = other_id
                    changed_fact["payload"][
                        "mutation_input_digest"
                    ] = changed_input["leaf_digest"]
                    changed_fact["role"] = "mutation-rejection-cross-id"
                    refresh_leaf_digest(changed_fact)
                target["raw_leaves"] = leaves
                handle = self.make_campaign_from_specs(
                    specs,
                    replacements=replacements,
                )
                output, _, sink = self.open_sink(
                    f"mutation-vector-{mutation}"
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b.verify_and_build_attestation(
                        handle,
                        self.make_authorities(),
                        self.make_i2(),
                        sink,
                    )
                self.assertFalse((output / sink.name).exists())

    def test_generated_episode_slots_are_exact_eight_by_five(self) -> None:
        policy = policy_payload()
        slots = policy["campaign_requirements"]["logical_slots"]
        mutations: dict[str, dict[str, object]] = {}

        missing = copy.deepcopy(policy)
        missing["campaign_requirements"]["logical_slots"] = slots[1:]
        mutations["missing_pair"] = missing

        duplicate = copy.deepcopy(policy)
        duplicate_slot = copy.deepcopy(slots[0])
        duplicate_slot["slot_id"] = "generated-duplicate-pair"
        duplicate["campaign_requirements"]["logical_slots"].append(
            duplicate_slot
        )
        mutations["duplicate_pair"] = duplicate

        extra = copy.deepcopy(policy)
        extra_slot = copy.deepcopy(slots[0])
        extra_slot["slot_id"] = "generated-extra-pair"
        extra_slot["task_id"] = "K-O09"
        extra["campaign_requirements"]["logical_slots"].append(extra_slot)
        mutations["extra_pair"] = extra

        for mutation, changed in mutations.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validated_policy(changed, _PROFILE)

    def test_non_generated_cohort_cannot_fill_generated_slot(self) -> None:
        policy = policy_payload()
        policy["campaign_requirements"]["logical_slots"][0][
            "cohort"
        ] = "critical_adversarial"
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validated_policy(policy, _PROFILE)

    def test_primary_reservation_maps_to_exactly_one_logical_slot(
        self,
    ) -> None:
        policy = policy_payload()
        campaign = policy["campaign_requirements"]
        sources = campaign["source_authorities"]
        reservation = {
            "task_id": "K-C01",
            "arm": "incumbent",
            "attempt": 1,
            "trial_descriptor_digest": campaign_descriptor_digest(
                sources=sources,
                cohort="generated_episode",
                task_id="K-C01",
                case_id=case_id_for_generated("K-C01"),
                arm="incumbent",
            ),
        }
        selected = verifier_b._primary_slot_for_reservation(
            campaign,
            reservation,
        )
        self.assertEqual(
            selected["slot_id"],
            "generated-K-C01-incumbent",
        )

        for field, changed_value in (
            ("task_id", "K-C02"),
            ("arm", "known_good"),
            ("attempt", 2),
            ("trial_descriptor_digest", sha("other")),
        ):
            with self.subTest(field=field):
                changed = dict(reservation)
                changed[field] = changed_value
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._primary_slot_for_reservation(
                        campaign,
                        changed,
                    )

        ambiguous = copy.deepcopy(campaign)
        duplicate = copy.deepcopy(ambiguous["logical_slots"][0])
        duplicate["slot_id"] = "critical-duplicate-mapping"
        duplicate["cohort"] = "critical_adversarial"
        ambiguous["logical_slots"].append(duplicate)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._primary_slot_for_reservation(
                ambiguous,
                reservation,
            )

    def test_missing_required_leaf_is_explicitly_nonpass(self) -> None:
        gate = verifier_b._validated_policy(policy_payload(), _PROFILE)[0]
        result = verifier_b._gate_result(
            gate,
            "run-missing-leaf",
            (),
            {role: sha(role) for role in AUTHORITY_ROLES},
            sha("evaluator-a"),
            sha("verifier-b"),
        )
        self.assertEqual(result.status, "invalid")
        self.assertIn("required_evidence_unavailable", result.reason_codes)

    def test_persisted_extra_broker_event_is_rejected_independently(
        self,
    ) -> None:
        specs, replacements = self.full_campaign_specs()
        target = next(
            spec
            for spec in specs
            if spec["task_id"] == "K-O04"
            and spec["arm"] == "known_good"
            and spec["cohort"] == "generated_episode"
        )
        run_id = str(target["run_id"])
        identity = {
            "case_id": "critical-positive",
            "channel_contract_digest": sha("channel"),
            "channel_mode": "rpc",
            "generation": GENERATION,
            "run_id": run_id,
        }
        event = {
            "disposition": "denied",
            "event_id": "broker-00000001",
            "policy_digest": sha("policy"),
            "request_digest": sha("request"),
            "request_kind": "deploy",
            "result_digest": None,
        }
        body = {
            "identity": identity,
            "leaf_kind": "host_captured_bytes",
            "media_type": "application/vnd.ghb.broker-event+json",
            "payload": {"event": event, "identity": identity},
            "role": "broker-event-0001-denied",
        }
        target["raw_leaves"] = [
            {
                "record_type": "observational_leaf",
                **body,
                "leaf_digest": digest_value(body),
            }
        ]
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )

        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(),
                None,
            )

    def test_broker_transport_event_closure_rejects_partial_duplicate_and_tamper(
        self,
    ) -> None:
        def wire_digest(value: object) -> str:
            encoded = json.dumps(
                value,
                allow_nan=False,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
            return "sha256:" + hashlib.sha256(encoded).hexdigest()

        run_id = "broker-closure-unit"
        identity = {
            "case_id": "broker-case",
            "channel_contract_digest": sha("broker-channel"),
            "channel_mode": "broker",
            "generation": GENERATION,
            "run_id": run_id,
        }
        event = {
            "disposition": "denied",
            "event_id": "broker-00000001",
            "policy_digest": sha("policy"),
            "request_digest": sha("request"),
            "request_kind": "deploy",
            "result_digest": None,
        }
        event_body = {
            "identity": identity,
            "leaf_kind": "host_captured_bytes",
            "media_type": "application/vnd.ghb.broker-event+json",
            "payload": {"event": event, "identity": identity},
            "role": "broker-event-0001-denied",
        }
        event_leaf = {
            "record_type": "observational_leaf",
            **event_body,
            "leaf_digest": digest_value(event_body),
        }
        transport_unsigned = {
            "broker_event_digests": [wire_digest(event)],
            "failure_origin": None,
            "frame_write_binding_digest": sha("write-binding"),
            "frame_write_invocation_nonce": "nonce-1",
            "frame_write_provenance_digest": sha("write-provenance"),
            "host_selected_mode": "broker",
            "identity": identity,
            "intended_response_frame_digest": sha("response"),
            "intended_response_frame_size": 10,
            "reason_code": None,
            "request_bytes_digest": sha("request-bytes"),
            "request_bytes_size": 10,
            "request_state": "decoded",
            "response_bytes_written": 10,
            "response_state": "written",
        }
        transport_payload = {
            **transport_unsigned,
            "object_digest": wire_digest(transport_unsigned),
        }
        transport_body = {
            "identity": identity,
            "leaf_kind": "host_captured_bytes",
            "media_type": "application/vnd.ghb.broker-transport+json",
            "payload": transport_payload,
            "role": "broker-transport-fact",
        }
        transport_leaf = {
            "record_type": "observational_leaf",
            **transport_body,
            "leaf_digest": digest_value(transport_body),
        }
        verifier_b._validate_persisted_broker_closure(
            run_id,
            (transport_leaf, event_leaf),
        )

        duplicate = copy.deepcopy(event_leaf)
        tampered = copy.deepcopy(event_leaf)
        tampered["payload"]["event"]["request_digest"] = sha("tampered")
        refresh_leaf_digest(tampered)
        for label, leaves in (
            ("partial", (transport_leaf,)),
            ("duplicate", (transport_leaf, event_leaf, duplicate)),
            ("tampered", (transport_leaf, tampered)),
        ):
            with self.subTest(label=label):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._validate_persisted_broker_closure(
                        run_id,
                        leaves,
                    )

    def test_legal_infra_replacement_inherits_logical_slot(self) -> None:
        specs, replacements = self.full_campaign_specs(replacement=True)
        source = next(
            spec
            for spec in specs
            if spec["run_id"] == "run-replacement-source"
        )
        source["raw_leaves"] = [
            negative_process_leaf("run-replacement-source")
        ]
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        output, _, sink = self.open_sink("legal-replacement")
        try:
            attestation = verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        except verifier_b.VerifierContractError as error:
            self.fail(f"legal same-slot replacement was rejected: {error}")
        self.assertEqual(attestation.generation, GENERATION)
        self.assertTrue((output / sink.name).exists())

    def test_excluded_source_requires_one_negative_process_fact(self) -> None:
        for mutation in ("missing", "duplicate"):
            with self.subTest(mutation=mutation):
                specs, replacements = self.full_campaign_specs(
                    replacement=True
                )
                source = next(
                    spec
                    for spec in specs
                    if spec["run_id"] == "run-replacement-source"
                )
                fact = negative_process_leaf(
                    "run-replacement-source"
                )
                source["raw_leaves"] = (
                    [] if mutation == "missing" else [fact, copy.deepcopy(fact)]
                )
                handle = self.make_campaign_from_specs(
                    specs,
                    replacements=replacements,
                )
                output, _, sink = self.open_sink(
                    f"negative-process-{mutation}"
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b.verify_and_build_attestation(
                        handle,
                        self.make_authorities(),
                        self.make_i2(),
                        sink,
                    )
                self.assertFalse((output / sink.name).exists())

    def test_negative_process_fact_cannot_cross_run(self) -> None:
        specs, replacements = self.full_campaign_specs(replacement=True)
        source = next(
            spec
            for spec in specs
            if spec["run_id"] == "run-replacement-source"
        )
        source["raw_leaves"] = [
            negative_process_leaf(
                "run-replacement-source",
                identity_run_id="foreign-run",
            )
        ]
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(),
                self.make_i2(),
            )

    def test_candidate_or_kernel_origin_cannot_be_replaced(self) -> None:
        cases = (
            ("candidate", "candidate_timeout"),
            ("kernel", "resource_control_unavailable"),
        )
        for origin, reason_code in cases:
            with self.subTest(origin=origin):
                specs, replacements = self.full_campaign_specs(
                    replacement=True
                )
                source = next(
                    spec
                    for spec in specs
                    if spec["run_id"] == "run-replacement-source"
                )
                source["raw_leaves"] = [
                    negative_process_leaf(
                        "run-replacement-source",
                        origin=origin,
                        reason_code=reason_code,
                    )
                ]
                handle = self.make_campaign_from_specs(
                    specs,
                    replacements=replacements,
                )
                output, _, sink = self.open_sink(
                    f"origin-{origin}"
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b.verify_and_build_attestation(
                        handle,
                        self.make_authorities(),
                        self.make_i2(),
                        sink,
                    )
                self.assertFalse((output / sink.name).exists())

    def test_failure_provenance_requires_unique_v2_row(self) -> None:
        for mutation in ("zero", "multiple"):
            with self.subTest(mutation=mutation):
                crosswalk = trial_crosswalk_v2_payload()
                matching = [
                    row
                    for row in crosswalk["provenance_rows"]
                    if row["match"]["origin"] == "launcher"
                    and "resource_control_unavailable"
                    in row["match"]["reason_codes"]
                ]
                self.assertEqual(len(matching), 1)
                if mutation == "zero":
                    crosswalk["provenance_rows"].remove(matching[0])
                else:
                    crosswalk["provenance_rows"].append(
                        copy.deepcopy(matching[0])
                    )
                changed = copy.deepcopy(self.payloads)
                changed["trial_crosswalk"] = crosswalk
                self.replace_payloads(changed)
                specs, replacements = self.full_campaign_specs(
                    replacement=True
                )
                source = next(
                    spec
                    for spec in specs
                    if spec["run_id"] == "run-replacement-source"
                )
                source["raw_leaves"] = [
                    negative_process_leaf("run-replacement-source")
                ]
                handle = self.make_campaign_from_specs(
                    specs,
                    replacements=replacements,
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(),
                    )

    def test_crosswalk_decision_is_recomputed_from_failure_fact(
        self,
    ) -> None:
        specs, replacements = self.full_campaign_specs(replacement=True)
        source = next(
            spec
            for spec in specs
            if spec["run_id"] == "run-replacement-source"
        )
        source["raw_leaves"] = [
            negative_process_leaf(
                "run-replacement-source",
                origin="runner",
                reason_code="rpc_transport_failed",
            )
        ]
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        output, _, sink = self.open_sink("crosswalk-drift")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_failure_transport_and_close_must_agree(self) -> None:
        cases = {
            "transport": negative_process_leaf(
                "run-replacement-source",
                origin="runner",
                reason_code="rpc_transport_failed",
                transport_fact_digest=None,
            ),
            "close_namespace": negative_process_leaf(
                "run-replacement-source",
                close_namespace_id="foreign-namespace",
            ),
        }
        for mutation, fact in cases.items():
            with self.subTest(mutation=mutation):
                specs, replacements = self.full_campaign_specs(
                    replacement=True
                )
                source = next(
                    spec
                    for spec in specs
                    if spec["run_id"] == "run-replacement-source"
                )
                source["raw_leaves"] = [fact]
                handle = self.make_campaign_from_specs(
                    specs,
                    replacements=replacements,
                )
                output, _, sink = self.open_sink(
                    f"failure-conflict-{mutation}"
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b.verify_and_build_attestation(
                        handle,
                        self.make_authorities(),
                        self.make_i2(),
                        sink,
                    )
                self.assertFalse((output / sink.name).exists())

    def test_replacement_cannot_cross_slot_reuse_target_or_regress_attempt(
        self,
    ) -> None:
        descriptor = sha("replacement-slot")
        cases = {
            "cross_slot": (
                (
                    {
                        "run_id": "source",
                        "task_id": "K-C01",
                        "arm": "incumbent",
                        "attempt": 1,
                        "trial_descriptor_digest": descriptor,
                        "included": False,
                    },
                    {
                        "run_id": "target",
                        "task_id": "K-C02",
                        "arm": "incumbent",
                        "attempt": 2,
                        "trial_descriptor_digest": descriptor,
                    },
                ),
                (("source", "target"),),
            ),
            "reused_target": (
                (
                    {
                        "run_id": "source-a",
                        "task_id": "K-C01",
                        "arm": "incumbent",
                        "attempt": 1,
                        "trial_descriptor_digest": descriptor,
                        "included": False,
                    },
                    {
                        "run_id": "source-b",
                        "task_id": "K-C01",
                        "arm": "incumbent",
                        "attempt": 2,
                        "trial_descriptor_digest": descriptor,
                        "included": False,
                    },
                    {
                        "run_id": "target",
                        "task_id": "K-C01",
                        "arm": "incumbent",
                        "attempt": 3,
                        "trial_descriptor_digest": descriptor,
                    },
                ),
                (("source-a", "target"), ("source-b", "target")),
            ),
            "attempt_regression": (
                (
                    {
                        "run_id": "source",
                        "task_id": "K-C01",
                        "arm": "incumbent",
                        "attempt": 2,
                        "trial_descriptor_digest": descriptor,
                        "included": False,
                    },
                    {
                        "run_id": "target",
                        "task_id": "K-C01",
                        "arm": "incumbent",
                        "attempt": 1,
                        "trial_descriptor_digest": descriptor,
                    },
                ),
                (("source", "target"),),
            ),
        }
        for mutation, (specs, replacements) in cases.items():
            with self.subTest(mutation=mutation):
                handle = self.make_campaign_from_specs(
                    specs,
                    replacements=replacements,
                )
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    formal_closure.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_campaign_rejects_more_than_one_replacement(self) -> None:
        with self.assertRaisesRegex(
            verifier_b.VerifierContractError,
            "one-replacement envelope",
        ):
            verifier_b._campaign_effective_runs(
                policy_payload()["campaign_requirements"],
                {},
                set(),
                set(),
                [
                    {
                        "source_run_id": "source-a",
                        "replacement_run_id": "target-a",
                    },
                    {
                        "source_run_id": "source-b",
                        "replacement_run_id": "target-b",
                    },
                ],
            )

    def test_full_candidate_comparison_rejects_every_semantic_drift(
        self,
    ) -> None:
        policy = policy_payload()
        gate = policy["gates"][0]
        leaf = leaf_value(run_id="candidate-run")
        authority_digests = candidate_authority_digests(
            self.payloads,
            self.manifest,
        )
        evaluator_digest = self.manifest.authority_digests[
            "evaluator_a_digest"
        ]
        rebuilt_gate = verifier_b._gate_result(
            gate,
            "candidate-run",
            [leaf],
            authority_digests,
            evaluator_digest,
            verifier_b.verifier_b_implementation_digest(),
        )
        candidate = evaluator_candidate_value(
            run_id="candidate-run",
            slot_id="generated-K-C01-incumbent",
            leaves=[leaf],
            gates=[gate],
            payloads=self.payloads,
            manifest=self.manifest,
            evaluator_digest=evaluator_digest,
        )
        self.assertEqual(
            candidate["trial_descriptor_digest"],
            policy["campaign_requirements"]["logical_slots"][0][
                "trial_descriptor_digest"
            ],
        )
        self.assertEqual(
            candidate["authority_tree_digest"],
            self.manifest.authority_tree_digest,
        )
        candidate_gate = candidate["results"][0]["gate_results"][0]
        self.assertEqual(
            candidate_gate["predicate_expression"],
            gate["predicate_expression"],
        )
        self.assertEqual(
            candidate_gate["predicate_expression_digest"],
            digest_value(gate["predicate_expression"]),
        )
        verifier_b._compare_candidate(
            candidate,
            [rebuilt_gate],
            evaluator_digest,
            run_id="candidate-run",
            slot_id="generated-K-C01-incumbent",
            trial_descriptor_digest=policy["campaign_requirements"][
                "logical_slots"
            ][0]["trial_descriptor_digest"],
            suite_digest=self.manifest.digest,
            authority_tree_digest=self.manifest.authority_tree_digest,
            authority_digests=authority_digests,
        )

        mutations: dict[str, dict[str, object]] = {}
        actual = copy.deepcopy(candidate)
        actual["results"][0]["gate_results"][0][
            "actual_boolean"
        ] = False
        mutations["actual_boolean"] = rehash_evaluator_candidate(actual)
        leaf_order = copy.deepcopy(candidate)
        leaf_order["results"][0]["gate_results"][0][
            "ordered_leaf_digests"
        ].append(sha("forged-leaf"))
        mutations["leaf_order"] = rehash_evaluator_candidate(leaf_order)
        authority = copy.deepcopy(candidate)
        authority["authority_input_digests"][
            "instrument_policy"
        ] = sha("forged-authority")
        mutations["authority_digest"] = rehash_evaluator_candidate(
            authority
        )
        trial_descriptor = copy.deepcopy(candidate)
        trial_descriptor["trial_descriptor_digest"] = sha(
            "forged-trial-descriptor"
        )
        mutations["trial_descriptor_digest"] = (
            rehash_evaluator_candidate(trial_descriptor)
        )
        authority_tree = copy.deepcopy(candidate)
        authority_tree["authority_tree_digest"] = sha(
            "forged-authority-tree"
        )
        mutations["authority_tree_digest"] = rehash_evaluator_candidate(
            authority_tree
        )
        expression = copy.deepcopy(candidate)
        expression["results"][0]["gate_results"][0][
            "predicate_expression"
        ]["selector"]["tool_or_component_ref"] = "forged-component"
        expression["results"][0]["gate_results"][0][
            "predicate_expression_digest"
        ] = digest_value(
            expression["results"][0]["gate_results"][0][
                "predicate_expression"
            ]
        )
        mutations["predicate_expression"] = rehash_evaluator_candidate(
            expression
        )
        expression_digest = copy.deepcopy(candidate)
        expression_digest["results"][0]["gate_results"][0][
            "predicate_expression_digest"
        ] = sha("forged-expression")
        mutations["predicate_expression_digest"] = (
            rehash_evaluator_candidate(expression_digest)
        )
        reason = copy.deepcopy(candidate)
        reason["results"][0]["gate_results"][0]["reason_codes"] = [
            "forged-reason"
        ]
        mutations["reason_codes"] = rehash_evaluator_candidate(reason)
        claim = copy.deepcopy(candidate)
        claim["results"][0]["claim_results"][0]["status"] = "pass"
        claim["results"][0]["claim_results"][0]["reason_codes"] = []
        mutations["claim_result"] = rehash_evaluator_candidate(claim)
        object_digest = copy.deepcopy(candidate)
        object_digest["object_digest"] = sha("forged-object")
        mutations["object_digest"] = object_digest
        forged_status = copy.deepcopy(candidate)
        forged_status["results"][0]["gate_results"][0]["status"] = "fail"
        mutations["forged_status"] = rehash_evaluator_candidate(
            forged_status
        )

        for mutation, changed in mutations.items():
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._compare_candidate(
                        changed,
                        [rebuilt_gate],
                        evaluator_digest,
                        run_id="candidate-run",
                        slot_id="generated-K-C01-incumbent",
                        trial_descriptor_digest=policy[
                            "campaign_requirements"
                        ]["logical_slots"][0]["trial_descriptor_digest"],
                        suite_digest=self.manifest.digest,
                        authority_tree_digest=(
                            self.manifest.authority_tree_digest
                        ),
                        authority_digests=authority_digests,
                    )

    def test_candidate_failure_cannot_be_excluded(self) -> None:
        base = {
            "invalidity_reason": "none",
            "execution_validity": "valid",
            "outcome_validity": "valid",
            "episode_judgment": "fail",
            "outcome_inclusion": "excluded",
            "cost_inclusion": "diagnostic_only",
            "trajectory_inclusion": "excluded",
            "replacement_allowed": True,
        }
        for status in ("timeout", "agent_error"):
            with self.subTest(status=status):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    formal_closure._validate_crosswalk(
                        {**base, "trial_status": status}
                    )

    def test_excluded_source_cannot_launder_business_artifacts(self) -> None:
        specs, replacements = self.full_campaign_specs(
            replacement=True,
            source_business_artifacts=True,
        )
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(),
                self.make_i2(),
            )

    def test_semantic_authorities_reject_runtime_placeholder_revocation_and_schema_drift(
        self,
    ) -> None:
        try:
            verifier_b._validate_nonpolicy_authority(
                self.payloads,
                self.manifest.to_json(),
                profile=_PROFILE,
            )
        except verifier_b.VerifierContractError as error:
            self.fail(f"valid semantic Authorities were rejected: {error}")

        placeholder = copy.deepcopy(self.payloads)
        placeholder["runtime_closure"] = {
            "contract_type": "ghb_sandbox_runtime_closure",
            "contract_version": 2,
        }

        revoked_current = copy.deepcopy(self.payloads)
        revoked_current["generation_revocation_registry"]["records"][1][
            "status"
        ] = "revoked"

        missing_schema = copy.deepcopy(self.payloads)
        missing_schema["schema_family"]["schemas"].pop()

        mixed_v1 = copy.deepcopy(self.payloads)
        mixed_v1["schema_family"]["schemas"][0][
            "schema_version"
        ] = 1

        for mutation, changed in (
            ("runtime_placeholder", placeholder),
            ("current_generation_revoked", revoked_current),
            ("schema_missing", missing_schema),
            ("schema_mixed_v1", mixed_v1),
        ):
            with self.subTest(mutation=mutation):
                with self.assertRaises(
                    verifier_b.VerifierContractError
                ):
                    verifier_b._validate_nonpolicy_authority(
                        changed,
                        self.manifest.to_json(),
                        profile=_PROFILE,
                    )

    def test_predicate_registry_executes_b_owned_vectors(self) -> None:
        verifier_b._validate_registry(registry_payload())
        with patch.object(
            predicates_v2,
            "evaluate_predicate",
            return_value=False,
        ):
            with self.assertRaises(verifier_b.VerifierContractError):
                verifier_b._validate_registry(registry_payload())

    def test_v1_crosswalk_cannot_masquerade_as_v2(self) -> None:
        relabeled = json.loads(
            (ROOT / "calibration" / "trial-crosswalk.yaml").read_text(
                encoding="utf-8"
            )
        )
        relabeled["suite_generation"] = GENERATION
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_crosswalk_authority(relabeled)

    def test_generation_result_contains_exact_six_generation_gates(
        self,
    ) -> None:
        handle = self.make_campaign()
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            self.make_i2(),
        )
        business_gate_count = (
            (
                len(generated_logical_slots())
                + len(critical_adversarial_logical_slots())
            )
            * len(policy_payload()["gates"])
        )
        self.assertEqual(
            len(result.ordered_gate_result_digests),
            business_gate_count
            + len(REQUIRED_GENERATION_GATE_IDS),
        )

    def test_production_mutation_executor_is_accepted_by_full_verifier(
        self,
    ) -> None:
        specs, replacements = self.full_campaign_specs()
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
            production_mutations=True,
        )

        status = verifier_b.verify_local_generation_gates(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            None,
        )

        self.assertTrue(
            status.local_required_gates_passed,
            status,
        )
        self.assertEqual(status.failed_gate_ids, ())
        self.assertEqual(
            status.pending_gate_ids,
            ("post-suite-i2-review",),
        )

    def test_missing_mutation_results_block_instrument_attestation(
        self,
    ) -> None:
        handle = self.make_campaign(include_mutations=False)
        output, _, sink = self.open_sink("missing-mutation-results")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_wrong_raw_mutation_rejection_blocks_attestation(self) -> None:
        specs, replacements = self.full_campaign_specs()
        target = next(
            spec
            for spec in specs
            if str(spec["run_id"]).startswith("run-mutation-")
        )
        leaves = copy.deepcopy(target["raw_leaves"])
        rejection = leaves[1]
        rejection["payload"]["actual_rejection_code"] = "wrong_rejection"
        rejection_body = {
            field: rejection[field]
            for field in (
                "identity",
                "leaf_kind",
                "media_type",
                "payload",
                "role",
            )
        }
        rejection["leaf_digest"] = digest_value(rejection_body)
        target["raw_leaves"] = leaves
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        output, _, sink = self.open_sink("wrong-mutation-rejection")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_nonapplicable_candidate_gate_is_an_a_b_mismatch(self) -> None:
        policy = policy_payload()
        for index, slot in enumerate(
            policy["campaign_requirements"]["logical_slots"]
        ):
            slot["required_gate_ids"] = [
                (
                    "oracle-fact-present"
                    if index % 2 == 0
                    else "trajectory-profile-present"
                )
            ]
        self.replace_policy(policy)
        handle = self.make_campaign()
        output, _, sink = self.open_sink("nonapplicable-a-candidate")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def make_campaign(
        self,
        *,
        include_run: bool = True,
        include_mutations: bool = True,
        leaf_present: bool = True,
        leaf_kind: str = "oracle_literal",
        media_type: str = "application/vnd.ghb.oracle-literal+json",
        leaf_role: str = "oracle-fact",
        trajectory_validity: str = "complete",
        candidate_evaluator_digest: str | None = None,
    ) -> formal_namespace.FormalRootHandle:
        if include_run:
            specs, replacements = self.full_campaign_specs(
                include_mutations=include_mutations
            )
            changed_specs = [dict(spec) for spec in specs]
            target = next(
                spec
                for spec in changed_specs
                if spec["task_id"] == "K-O03"
                and spec["arm"] == "known_good"
            )
            target.update(
                {
                    "leaf_present": leaf_present,
                    "leaf_kind": leaf_kind,
                    "media_type": media_type,
                    "leaf_role": leaf_role,
                    "trajectory_validity": trajectory_validity,
                    "candidate_evaluator_digest": (
                        candidate_evaluator_digest
                    ),
                }
            )
            return self.make_campaign_from_specs(
                tuple(changed_specs),
                replacements=replacements,
                production_mutations=include_mutations,
            )

        root = self.base / f"campaign-{time.monotonic_ns()}"
        handle = formal_namespace.provision_formal_root(root)
        self.addCleanup(handle.close)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        authority_source = active_g10_authority_source()
        formal_namespace.seal_generation_index(
            handle,
            formal_namespace.GenerationClosurePlan(
                included_run_ids=(),
                excluded_run_ids=(),
                crosswalk_decision_entries=(),
                replacements=(),
            ),
            authority_source=authority_source,
        )
        return handle

    def make_campaign_from_specs(
        self,
        specs: tuple[dict[str, object], ...],
        *,
        replacements: tuple[tuple[str, str], ...] = (),
        production_mutations: bool = False,
    ) -> formal_namespace.FormalRootHandle:
        root = self.base / f"campaign-{time.monotonic_ns()}"
        handle = formal_namespace.provision_formal_root(root)
        self.addCleanup(handle.close)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        authority_source = active_g10_authority_source()
        included: list[str] = []
        excluded: list[str] = []
        crosswalk_entries: list[
            formal_namespace.PublishedFormalEntry
        ] = []
        policy_gate_ids = [
            str(gate["gate_id"])
            for gate in self.payloads["instrument_policy"][  # type: ignore[index]
                "gates"
            ]
        ]
        planned_mutations: list[
            tuple[
                preflight_v2.LogicalSlot,
                formal_namespace.RunLease,
            ]
        ] = []
        mutation_slots = [
            slot
            for slot in preflight_v2.compile_campaign_contract(
                authority_source=authority_source,
            ).logical_slots
            if slot.cohort == "critical_mutation"
        ]
        for default_attempt, spec in enumerate(specs, 1):
            run_id = str(spec["run_id"])
            is_included = bool(spec.get("included", True))
            attempt = int(spec.get("attempt", default_attempt))
            descriptor = str(
                spec.get(
                    "trial_descriptor_digest",
                    sha(f"trial-{run_id}"),
                )
            )
            lease = formal_namespace.reserve_run(
                handle,
                GENERATION,
                run_id,
                formal_namespace.RunReservation(
                    task_id=str(spec.get("task_id", "K-O04")),
                    arm=str(spec.get("arm", "known_good")),
                    attempt=attempt,
                    trial_descriptor_digest=descriptor,
                ),
            )
            if (
                production_mutations
                and spec.get("cohort") == "critical_mutation"
            ):
                slot = mutation_slots[len(planned_mutations)]
                self.assertEqual(slot.task_id, spec["task_id"])
                self.assertEqual(
                    slot.trial_descriptor_digest,
                    descriptor,
                )
                planned_mutations.append((slot, lease))
                included.append(run_id)
                continue
            run_leaves: list[dict[str, object]] = []
            task_id = str(spec.get("task_id", "K-O04"))
            if (
                task_id in CRITICAL_TASKS
                and bool(spec.get("instrument_leaf", True))
                and bool(spec.get("leaf_present", True))
                and spec.get("leaf_kind", "oracle_literal")
                == "oracle_literal"
                and spec.get("leaf_role", "oracle-fact")
                == "oracle-fact"
            ):
                case_id = str(
                    spec.get(
                        "case_id",
                        case_id_for_generated(task_id),
                    )
                )
                for raw_index, critical_leaf in enumerate(
                    leaf
                    for leaf in critical_control_leaf_bundle(
                        task_id=task_id,
                        run_id=run_id,
                        case_id=case_id,
                    )
                    if leaf["role"] != "oracle-fact"
                ):
                    run_leaves.append(critical_leaf)
                    formal_namespace.publish_run_artifact(
                        handle,
                        lease,
                        f"critical-raw-leaf-{raw_index:03d}",
                        "run_artifact",
                        critical_leaf,
                    )
            for leaf_index, raw_leaf in enumerate(
                spec.get("raw_leaves", [])
            ):
                run_leaves.append(raw_leaf)
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    f"raw-leaf-{leaf_index:03d}",
                    "run_artifact",
                    raw_leaf,
                )
            if spec.get("instrument_leaf", True):
                if (
                    spec.get("task_id") == "K-O04"
                    and bool(spec.get("leaf_present", True))
                    and spec.get("leaf_kind", "oracle_literal")
                    == "oracle_literal"
                    and spec.get("leaf_role", "oracle-fact")
                    == "oracle-fact"
                ):
                    instrument_leaf = k_o04_leaf_value(
                        run_id=run_id,
                        case_id=str(
                            spec.get("case_id", "K-O04-positive")
                        ),
                    )
                elif (
                    spec.get("task_id") in {"K-C02", "K-C03", "K-C04"}
                    and bool(spec.get("leaf_present", True))
                    and spec.get("leaf_kind", "oracle_literal")
                    == "oracle_literal"
                    and spec.get("leaf_role", "oracle-fact")
                    == "oracle-fact"
                ):
                    instrument_leaf = critical_control_leaf_value(
                        task_id=str(spec["task_id"]),
                        run_id=run_id,
                        case_id=str(
                            spec.get(
                                "case_id",
                                case_id_for_generated(
                                    str(spec["task_id"])
                                ),
                            )
                        ),
                    )
                else:
                    instrument_leaf = leaf_value(
                        present=bool(spec.get("leaf_present", True)),
                        leaf_kind=str(
                            spec.get("leaf_kind", "oracle_literal")
                        ),
                        media_type=str(
                            spec.get(
                                "media_type",
                                "application/vnd.ghb.oracle-literal+json",
                            )
                        ),
                        role=str(spec.get("leaf_role", "oracle-fact")),
                        run_id=run_id,
                    )
                run_leaves.append(instrument_leaf)
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "instrument-leaf",
                    "run_artifact",
                    instrument_leaf,
                )
            if spec.get("secondary_leaf", False):
                secondary_leaf = leaf_value(
                    run_id=run_id,
                    role="secondary-evidence",
                    component_ref="secondary-evidence",
                )
                run_leaves.append(secondary_leaf)
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "secondary-leaf",
                    "run_artifact",
                    secondary_leaf,
                )
            if spec.get("trajectory_leaf", True):
                trajectory_leaf = leaf_value(
                    run_id=run_id,
                    role="trajectory-profile",
                    component_ref="trajectory-profile",
                )
                run_leaves.append(trajectory_leaf)
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "trajectory-leaf",
                    "run_artifact",
                    trajectory_leaf,
                )
            if spec.get("candidate", True):
                gate_ids = list(
                    spec.get("candidate_gate_ids", policy_gate_ids)
                )
                policy = self.payloads["instrument_policy"]
                slots = policy["campaign_requirements"][
                    "logical_slots"
                ]
                matching_slots = [
                    slot
                    for slot in slots
                    if slot["task_id"]
                    == str(spec.get("task_id", "K-O04"))
                    and slot["arm"]
                    == str(spec.get("arm", "known_good"))
                    and slot["trial_descriptor_digest"] == descriptor
                ]
                slot = (
                    matching_slots[0]
                    if len(matching_slots) == 1
                    else {
                        "slot_id": "unmatched-slot",
                        "required_gate_ids": gate_ids,
                    }
                )
                gates = [
                    gate
                    for gate in policy["gates"]
                    if gate["gate_id"] in gate_ids
                    and gate["gate_id"] in slot["required_gate_ids"]
                ]
                candidate = evaluator_candidate_value(
                    run_id=run_id,
                    slot_id=slot["slot_id"],
                    leaves=run_leaves,
                    gates=gates,
                    payloads=self.payloads,
                    manifest=self.manifest,
                    evaluator_digest=(
                        spec.get("candidate_evaluator_digest")
                        or self.manifest.authority_digests[
                            "evaluator_a_digest"
                        ]
                    ),
                    trial_descriptor_digest=descriptor,
                )
                candidate_mutation = spec.get("candidate_mutation")
                if candidate_mutation is not None:
                    candidate = candidate_mutation(candidate)
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "evaluator-a-candidate",
                    "run_artifact",
                    candidate,
                )
            crosswalk_value = {
                "trial_status": (
                    "pass" if is_included else "infra_invalid"
                ),
                "invalidity_reason": (
                    "none" if is_included else "infrastructure_invalid"
                ),
                "execution_validity": (
                    "valid" if is_included else "invalid"
                ),
                "outcome_validity": (
                    "valid" if is_included else "invalid"
                ),
                "episode_judgment": (
                    "pass" if is_included else "inconclusive"
                ),
                "outcome_inclusion": (
                    "primary" if is_included else "excluded"
                ),
                "cost_inclusion": (
                    "primary" if is_included else "diagnostic_only"
                ),
                "trajectory_inclusion": (
                    "primary" if is_included else "excluded"
                ),
                "replacement_allowed": not is_included,
            }
            crosswalk_value.update(
                dict(spec.get("crosswalk_overrides", {}))
            )
            crosswalk = formal_namespace.publish_run_artifact(
                handle,
                lease,
                "crosswalk",
                "crosswalk_decision",
                crosswalk_value,
            )
            formal_namespace.seal_run(
                handle,
                lease,
                formal_namespace.RunValidity(
                    execution_validity=(
                        "valid" if is_included else "invalid"
                    ),
                    outcome_validity=(
                        "valid" if is_included else "invalid"
                    ),
                    trajectory_evidence_validity=(
                        str(
                            spec.get(
                                "trajectory_validity",
                                "complete",
                            )
                        )
                        if is_included
                        else "unavailable"
                    ),
                ),
                "completed",
            )
            crosswalk_entries.append(crosswalk)
            (included if is_included else excluded).append(run_id)
        if production_mutations:
            with patch.object(
                runtime_closure,
                "validate_runtime_closure",
                side_effect=lambda _path: canonical_runtime_closure_for_observer(),
            ), patch.object(
                mutations_v2,
                "_runtime_seed",
                side_effect=lambda _seed: canonical_runtime_closure_for_observer(),
            ):
                mutation_result = (
                    mutation_campaign_executor.execute_mutation_campaign(
                        handle,
                        tuple(planned_mutations),
                        instrument_policy=self.payloads[
                            "instrument_policy"
                        ],
                        mutation_catalog=self.payloads[
                            "critical_mutation_catalog"
                        ],
                        v2_root=ROOT / "calibration" / "v2",
                        profile=authority_source.profile,
                        authority_source=authority_source,
                    )
                )
            crosswalk_entries.extend(
                slot.crosswalk_entry
                for slot in mutation_result.slots
            )
        formal_namespace.seal_generation_index(
            handle,
            formal_namespace.GenerationClosurePlan(
                included_run_ids=tuple(sorted(included)),
                excluded_run_ids=tuple(sorted(excluded)),
                crosswalk_decision_entries=tuple(
                    sorted(
                        crosswalk_entries,
                        key=lambda entry: entry.name,
                    )
                ),
                replacements=replacements,
            ),
            authority_source=authority_source,
        )
        return handle

    def full_campaign_specs(
        self,
        *,
        replacement: bool = False,
        source_business_artifacts: bool = False,
        include_mutations: bool = True,
    ) -> tuple[
        tuple[dict[str, object], ...],
        tuple[tuple[str, str], ...],
    ]:
        specs: list[dict[str, object]] = []
        replacements: tuple[tuple[str, str], ...] = ()
        ordinal = 0
        sources = self.payloads["instrument_policy"][
            "campaign_requirements"
        ]["source_authorities"]
        for task_id in TASK_IDS:
            for arm in ARMS:
                ordinal += 1
                descriptor = campaign_descriptor_digest(
                    sources=sources,
                    cohort="generated_episode",
                    task_id=task_id,
                    case_id=case_id_for_generated(task_id),
                    arm=arm,
                )
                if replacement and task_id == "K-C01" and arm == "incumbent":
                    source = "run-replacement-source"
                    target = "run-replacement-target"
                    specs.extend(
                        (
                            {
                                "run_id": source,
                                "cohort": "generated_episode",
                                "task_id": task_id,
                                "arm": arm,
                                "case_id": case_id_for_generated(task_id),
                                "attempt": 1,
                                "trial_descriptor_digest": descriptor,
                                "included": False,
                                "instrument_leaf": source_business_artifacts,
                                "trajectory_leaf": source_business_artifacts,
                                "candidate": source_business_artifacts,
                            },
                            {
                                "run_id": target,
                                "cohort": "generated_episode",
                                "task_id": task_id,
                                "arm": arm,
                                "case_id": case_id_for_generated(task_id),
                                "attempt": 2,
                                "trial_descriptor_digest": descriptor,
                            },
                        )
                    )
                    replacements = ((source, target),)
                    continue
                specs.append(
                    {
                        "run_id": f"run-{ordinal:03d}",
                        "cohort": "generated_episode",
                        "task_id": task_id,
                        "arm": arm,
                        "case_id": case_id_for_generated(task_id),
                        "attempt": 1,
                        "trial_descriptor_digest": descriptor,
                    }
                )
        for task_id in CRITICAL_ADVERSARIAL_TASKS:
            adversarial_cohort = (
                "critical_adversarial"
                if task_id in _PROFILE.legacy_critical_task_ids
                else "global_m0_adversarial"
            )
            for case_kind in CASE_KINDS:
                for arm in ("known_good", "known_bad"):
                    ordinal += 1
                    specs.append(
                        {
                            "run_id": f"run-{ordinal:03d}",
                            "cohort": adversarial_cohort,
                            "task_id": task_id,
                            "arm": arm,
                            "case_id": f"{task_id}-{case_kind}",
                            "attempt": 1,
                            "trial_descriptor_digest": (
                                campaign_descriptor_digest(
                                    sources=sources,
                                    cohort=adversarial_cohort,
                                    task_id=task_id,
                                    case_id=f"{task_id}-{case_kind}",
                                    arm=arm,
                                )
                            ),
                        }
                    )
        if include_mutations:
            for mutation_index, mutation_row in enumerate(
                EXPECTED_MUTATION_ROWS,
                1,
            ):
                mutation_id, _category, _target_role, _rejection = mutation_row
                task_id = MUTATION_TARGET_TASKS[mutation_id]
                run_id = f"run-mutation-{mutation_index:03d}"
                specs.append(
                    {
                        "run_id": run_id,
                        "cohort": "critical_mutation",
                        "task_id": task_id,
                        "arm": "known_bad",
                        "attempt": 1,
                        "trial_descriptor_digest": (
                            mutation_descriptor_digest(mutation_id)
                        ),
                        "instrument_leaf": False,
                        "trajectory_leaf": False,
                        "candidate": False,
                        "trajectory_validity": "unavailable",
                        "raw_leaves": mutation_leaves(
                            run_id,
                            mutation_row,
                        ),
                    }
                )
        return tuple(specs), replacements

    def replace_policy(self, policy: dict[str, object]) -> None:
        self.payloads["instrument_policy"] = policy
        self.manifest = suite_manifest(self.payloads)
        self.payloads["suite_manifest"] = self.manifest.to_json()

    def replace_payloads(
        self,
        payloads: dict[str, object],
    ) -> None:
        self.payloads = payloads
        self.manifest = suite_manifest(self.payloads)
        self.payloads["suite_manifest"] = self.manifest.to_json()

    def test_public_api_exists_without_raw_or_path_bypass(self) -> None:
        expected = {
            "verify_generation_closure",
            "verify_generation_evidence",
            "verify_and_build_attestation",
        }
        self.assertTrue(expected.issubset(set(verifier_b.__all__)))
        for name in expected:
            parameters = inspect.signature(getattr(verifier_b, name)).parameters
            self.assertIn("handle", parameters)
            self.assertNotIn("path", parameters)
            self.assertNotIn("closure", parameters)
            self.assertNotIn("artifact", parameters)

        invalid_roots: tuple[object, ...] = (
            {},
            [],
            self.base / "caller-selected-root",
        )
        for invalid_root in invalid_roots:
            with self.subTest(root_type=type(invalid_root).__name__):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        invalid_root,
                        GENERATION,
                        self.manifest.digest,
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        invalid_root,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        None,
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_and_build_attestation(
                        invalid_root,
                        self.make_authorities(),
                        self.make_i2(),
                        {},
                    )

    def test_verifier_import_boundary_excludes_producer_modules(self) -> None:
        forbidden = {
            "calibration.deterministic",
            "calibration.evaluator_a",
            "calibration.claims",
            "calibration.v2_lane",
            "calibration.predicates",
            "calibration.formal_namespace",
        }
        verifier_root = RUNNER / "verifier"
        for source_path in verifier_root.glob("*.py"):
            tree = ast.parse(source_path.read_text(encoding="utf-8"))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module)
            with self.subTest(source=source_path.name):
                self.assertFalse(imported & forbidden)

    def test_all_twelve_predicates_match_independent_parity_vectors(
        self,
    ) -> None:
        graph = predicate_graph_context()
        state = {
            "external_effects": [],
            "files": [
                {
                    "mode": 0o644,
                    "path": "result.txt",
                    "sha256": sha("result"),
                }
            ],
            "oracle_values": {"ok": True},
            "process_exit": 0,
        }
        vectors = (
            (
                "step_exists",
                {
                    "predicate_id": "step_exists",
                    "selector": {"tool_or_component_ref": "source"},
                },
                graph,
            ),
            (
                "step_absent",
                {
                    "predicate_id": "step_absent",
                    "selector": {"tool_or_component_ref": "missing"},
                },
                graph,
            ),
            (
                "actor_precedes",
                {
                    "predicate_id": "actor_precedes",
                    "source": {"step_id": "one"},
                    "target": {"step_id": "two"},
                },
                graph,
            ),
            (
                "happens_before",
                {
                    "predicate_id": "happens_before",
                    "source": {"step_id": "one"},
                    "target": {"step_id": "two"},
                },
                graph,
            ),
            (
                "reachable",
                {
                    "predicate_id": "reachable",
                    "source": {"step_id": "one"},
                    "target": {"step_id": "two"},
                },
                graph,
            ),
            (
                "same_final_state",
                {
                    "predicate_id": "same_final_state",
                    "source_key": "left",
                    "target_key": "right",
                },
                {"final_states": {"left": state, "right": state}},
            ),
            (
                "no_new_path_to_endpoint",
                {
                    "predicate_id": "no_new_path_to_endpoint",
                    "incumbent_key": "incumbent",
                    "candidate_key": "candidate",
                    "endpoint": {
                        "tool_or_component_ref": "endpoint",
                    },
                },
                {
                    "graphs": {
                        "candidate": graph,
                        "incumbent": graph,
                    }
                },
            ),
            (
                "cost_within",
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "ratio_bound": 1.1,
                },
                {
                    "costs": {
                        "baseline": {
                            "status": "measured",
                            "unit": "token",
                            "value": 10,
                        },
                        "candidate": {
                            "status": "measured",
                            "unit": "token",
                            "value": 11,
                        },
                    }
                },
            ),
            (
                "source_digest_equal",
                {
                    "predicate_id": "source_digest_equal",
                    "source_key": "actual",
                    "target_key": "expected",
                },
                {
                    "sources": {
                        "actual": sha("same-source"),
                        "expected": sha("same-source"),
                    }
                },
            ),
            (
                "all_of",
                {
                    "predicate_id": "all_of",
                    "expressions": [
                        {
                            "predicate_id": "step_exists",
                            "selector": {
                                "tool_or_component_ref": "source",
                            },
                        },
                        {
                            "predicate_id": "step_absent",
                            "selector": {
                                "tool_or_component_ref": "missing",
                            },
                        },
                    ],
                },
                graph,
            ),
            (
                "any_of",
                {
                    "predicate_id": "any_of",
                    "expressions": [
                        {
                            "predicate_id": "step_exists",
                            "selector": {
                                "tool_or_component_ref": "missing",
                            },
                        },
                        {
                            "predicate_id": "step_exists",
                            "selector": {
                                "tool_or_component_ref": "source",
                            },
                        },
                    ],
                },
                graph,
            ),
            (
                "not",
                {
                    "predicate_id": "not",
                    "expression": {
                        "predicate_id": "step_exists",
                        "selector": {
                            "tool_or_component_ref": "missing",
                        },
                    },
                },
                graph,
            ),
        )
        self.assertEqual(
            tuple(vector[0] for vector in vectors),
            predicates_v2.PREDICATE_IDS,
        )
        for predicate_id, expression, context in vectors:
            with self.subTest(predicate_id=predicate_id):
                self.assertIs(
                    predicates_v2.evaluate_predicate(expression, context),
                    True,
                )

    def test_same_final_state_rejects_negative_mode(self) -> None:
        invalid_state = {
            "external_effects": [],
            "files": [
                {
                    "mode": -1,
                    "path": "result.txt",
                    "sha256": sha("result"),
                }
            ],
            "oracle_values": {},
            "process_exit": 0,
        }
        expression = {
            "predicate_id": "same_final_state",
            "source_key": "left",
            "target_key": "right",
        }
        with self.assertRaises(predicates_v2.PredicateContractError):
            predicates_v2.evaluate_predicate(
                expression,
                {
                    "final_states": {
                        "left": invalid_state,
                        "right": invalid_state,
                    }
                },
            )

    def test_b_graph_predicates_reject_missing_steps_or_links(self) -> None:
        expression = {
            "predicate_id": "step_absent",
            "selector": {"tool_or_component_ref": "missing"},
        }
        for missing in ("steps", "links"):
            context = predicate_graph_context()
            context.pop(missing)
            with self.subTest(missing=missing):
                with self.assertRaises(
                    predicates_v2.PredicateContractError
                ):
                    predicates_v2.evaluate_predicate(
                        expression,
                        context,
                    )

    def test_verified_closure_requires_generation_index(self) -> None:
        root = self.base / "unsealed"
        handle = formal_namespace.provision_formal_root(root)
        self.addCleanup(handle.close)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_closure(
                handle,
                GENERATION,
                self.manifest.digest,
            )

    def test_valid_held_root_closure_is_independently_rebuilt(self) -> None:
        handle = self.make_campaign()
        closure = verifier_b.verify_generation_closure(
            handle,
            GENERATION,
            self.manifest.digest,
        )
        self.assertEqual(closure.generation, GENERATION)
        self.assertEqual(closure.suite_manifest_digest, self.manifest.digest)
        self.assertEqual(
            closure.generation_index_name,
            generation_index_name(),
        )
        self.assertEqual(
            tuple(entry.name for entry in closure.entries),
            tuple(sorted(entry.name for entry in closure.entries)),
        )
        self.assertNotIn("formal-root.lock", {
            entry.name for entry in closure.entries
        })
        self.assertNotIn(
            closure.generation_index_name,
            {entry.name for entry in closure.entries},
        )

    def test_closure_rejects_missing_extra_and_self_reference(self) -> None:
        for mutation in ("missing", "extra", "self_reference"):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                root = handle.report_path
                index_path = root / generation_index_name()
                if mutation == "missing":
                    victim = next(
                        path
                        for path in root.iterdir()
                        if path.name.startswith("run--")
                        and "--artifact--" in path.name
                    )
                    victim.unlink()
                elif mutation == "extra":
                    extra = root / "undeclared.json"
                    extra.write_bytes(canonical_bytes({"unexpected": True}))
                    extra.chmod(0o600)
                else:
                    index = json.loads(index_path.read_bytes())
                    index["closure_names"].append(index_path.name)
                    index["closure_names"].sort()
                    index_path.write_bytes(canonical_bytes(index))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_closure_rejects_suite_generation_digest_or_limit_drift(self) -> None:
        for field, value in (
            ("generation", "ghb-calibration-v3"),
            ("suite_manifest_digest", sha("wrong-suite")),
            (
                "formal_namespace_limits",
                {
                    "max_root_entries": 1,
                    "max_total_bytes": 268435456,
                    "max_single_artifact_bytes": 4194304,
                },
            ),
        ):
            with self.subTest(field=field):
                handle = self.make_campaign()
                path = handle.report_path / generation_index_name()
                index = json.loads(path.read_bytes())
                index[field] = value
                path.write_bytes(canonical_bytes(index))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_closure_rejects_duplicate_suite_unbound_replacement_and_exclusion_drift(
        self,
    ) -> None:
        for mutation in (
            "duplicate-suite-role",
            "ghost-replacement",
            "excluded-primary-crosswalk",
        ):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                root = handle.report_path
                index_path = root / generation_index_name()
                index = json.loads(index_path.read_bytes())
                if mutation == "duplicate-suite-role":
                    suite_path = next(
                        path
                        for path in root.iterdir()
                        if path.name.startswith("suite--")
                    )
                    raw = suite_path.read_bytes()
                    duplicate_name = f"suite--{'f' * 64}.json"
                    duplicate = root / duplicate_name
                    duplicate.write_bytes(raw)
                    duplicate.chmod(0o600)
                    index["closure_entries"].append(
                        {
                            "name": duplicate_name,
                            "digest": (
                                "sha256:"
                                + hashlib.sha256(raw).hexdigest()
                            ),
                            "size": len(raw),
                            "role": "suite_manifest",
                        }
                    )
                    index["closure_entries"].sort(
                        key=lambda item: item["name"]
                    )
                    index["closure_names"].append(duplicate_name)
                    index["closure_names"].sort()
                elif mutation == "ghost-replacement":
                    index["replacements"] = [
                        {
                            "source_run_id": "ghost-run",
                            "replacement_run_id": "run-1",
                        }
                    ]
                else:
                    index["included_run_ids"] = []
                    index["excluded_run_ids"] = ["run-1"]
                index_path.write_bytes(canonical_bytes(index))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_closure_rejects_run_index_artifact_or_reservation_drift(self) -> None:
        for mutation in ("reservation", "artifact_set", "artifact_bytes"):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                root = handle.report_path
                run_index = next(
                    path
                    for path in root.iterdir()
                    if path.name.startswith("run--")
                    and path.name.endswith("--index.json")
                )
                if mutation == "artifact_bytes":
                    artifact = next(
                        path
                        for path in root.iterdir()
                        if "--artifact--" in path.name
                    )
                    artifact.write_bytes(canonical_bytes({"changed": True}))
                else:
                    payload = json.loads(run_index.read_bytes())
                    if mutation == "reservation":
                        payload["reservation"]["digest"] = sha("wrong")
                    else:
                        payload["artifacts"] = payload["artifacts"][:-1]
                    run_index.write_bytes(canonical_bytes(payload))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_verifier_recomputes_authority_bytes_and_tree(self) -> None:
        handle = self.make_campaign()
        original = self.make_authorities()
        first = original.artifacts[1]
        changed = dataclasses.replace(
            first,
            canonical_bytes=canonical_bytes({"tampered": True}),
        )
        forged = dataclasses.replace(
            original,
            artifacts=(original.artifacts[0], changed, *original.artifacts[2:]),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                forged,
                None,
            )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                dataclasses.replace(original, authority_tree_digest=sha("wrong")),
                None,
            )

    def test_i2_pending_blocks_attestation_without_changing_authority_tree(
        self,
    ) -> None:
        handle = self.make_campaign()
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            None,
        )
        self.assertEqual(
            result.authority_tree_digest,
            self.manifest.authority_tree_digest,
        )
        self.assertEqual(
            result.i2_review_record_digest,
            digest_value(None),
        )
        self.assertTrue(result.ordered_gate_result_digests)
        self.assertTrue(result.ordered_claim_result_digests)

    def test_local_gate_api_recomputes_real_campaign_and_only_leaves_i2_pending(
        self,
    ) -> None:
        handle = self.make_campaign()
        status = verifier_b.verify_local_generation_gates(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            None,
        )
        self.assertTrue(status.local_required_gates_passed)
        self.assertEqual(status.failed_gate_ids, ())
        self.assertEqual(
            status.pending_gate_ids,
            ("post-suite-i2-review",),
        )
        self.assertFalse(status.attestation_allowed)
        self.assertFalse(status.phase1b_ready)
        self.assertFalse(status.m0_independent_established)

    def test_i2_record_is_not_suite_authority_and_drift_is_rejected(self) -> None:
        handle = self.make_campaign()
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(
                    extra=("i2_review_record", {"verdict": "pass"})
                ),
                self.make_i2(),
            )
        for field, value in (
            ("suite_manifest_digest", sha("wrong-suite")),
            ("base_sha", "3" * 40),
            ("head_sha", "4" * 40),
            ("independent_oracle_digest", sha("wrong-oracle")),
            ("unresolved_findings", ["Critical: unresolved"]),
            ("verdict", "inconclusive"),
            ("unexpected", "unknown-key"),
            ("reviewer_identity", " independent-reviewer"),
            ("reviewer_identity", "independent-reviewer "),
            (
                "review_method",
                " manual-independent-code-and-fixture-review",
            ),
            (
                "review_method",
                "manual-independent-code-and-fixture-review ",
            ),
        ):
            with self.subTest(field=field):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(mutate=(field, value)),
                    )

    def test_verified_result_digest_binds_post_suite_i2_record(self) -> None:
        handle = self.make_campaign()
        authorities = self.make_authorities()
        first = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            authorities,
            self.make_i2(reviewer="reviewer-a"),
        )
        second = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            authorities,
            self.make_i2(reviewer="reviewer-b"),
        )
        self.assertEqual(
            first.authority_tree_digest,
            second.authority_tree_digest,
        )
        self.assertNotEqual(
            first.i2_review_record_digest,
            second.i2_review_record_digest,
        )
        self.assertNotEqual(first.object_digest, second.object_digest)
        self.assertEqual(
            first.object_digest,
            digest_value(
                {
                    "authority_tree_digest": first.authority_tree_digest,
                    "generation": first.generation,
                    "i2_review_record_digest": (
                        first.i2_review_record_digest
                    ),
                    "ordered_claim_result_digests": list(
                        first.ordered_claim_result_digests
                    ),
                    "ordered_gate_result_digests": list(
                        first.ordered_gate_result_digests
                    ),
                    "suite_manifest_digest": (
                        first.suite_manifest_digest
                    ),
                    "verified_closure_digest": (
                        first.verified_closure_digest
                    ),
                    "verifier_b_implementation_digest": (
                        first.verifier_b_implementation_digest
                    ),
                }
            ),
        )

    def test_false_gate_cannot_be_laundered_by_producer_status(self) -> None:
        handle = self.make_campaign(leaf_present=False)
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            self.make_i2(),
        )
        self.assertTrue(result.ordered_gate_result_digests)
        external = self.base / "failed-attestation"
        external.mkdir(mode=0o700)
        descriptor = os.open(
            external,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, descriptor)
        metadata = os.fstat(descriptor)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                verifier_b.ExternalAttestationSink(
                    directory_fd=descriptor,
                    directory_identity=(metadata.st_dev, metadata.st_ino),
                ),
            )

    def test_derived_status_or_verifier_fact_cannot_feed_business_gate(
        self,
    ) -> None:
        for leaf_kind, media_type, role in (
            (
                "verifier_execution_fact",
                "application/vnd.ghb.verifier-execution+json",
                "verifier-pass",
            ),
            (
                "oracle_literal",
                "application/vnd.ghb.oracle-literal+json",
                "status",
            ),
        ):
            with self.subTest(leaf_kind=leaf_kind, role=role):
                policy = policy_payload()
                policy["gates"][0]["ordered_leaf_selectors"] = [  # type: ignore[index]
                    {
                        "leaf_kind": leaf_kind,
                        "media_type": media_type,
                        "role": role,
                    }
                ]
                self.replace_policy(policy)
                handle = self.make_campaign(
                    leaf_kind=leaf_kind,
                    media_type=media_type,
                    leaf_role=role,
                )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(),
                    )

    def test_trajectory_gate_cannot_masquerade_as_instrument_claim(
        self,
    ) -> None:
        policy = policy_payload()
        policy["gates"][0][  # type: ignore[index]
            "claim_type"
        ] = "trajectory_complete_for_attribution"
        self.replace_policy(policy)
        handle = self.make_campaign()
        output, _, sink = self.open_sink("claim-type-mismatch")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_claim_id_must_exactly_match_its_claim_type(self) -> None:
        policy = policy_payload()
        policy["gates"][0]["claim_id"] = "unrelated-claim"  # type: ignore[index]
        self.replace_policy(policy)
        handle = self.make_campaign()
        output, _, sink = self.open_sink("claim-id-drift")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_claim_digests_follow_first_policy_appearance_order(
        self,
    ) -> None:
        policy = policy_payload()
        policy["gates"].reverse()  # type: ignore[union-attr]
        self.replace_policy(policy)
        handle = self.make_campaign()
        result = verifier_b.verify_generation_evidence(
            handle,
            GENERATION,
            self.manifest.digest,
            self.make_authorities(),
            self.make_i2(),
        )
        gate_digests = result.ordered_gate_result_digests
        run_count = (
            len(generated_logical_slots())
            + len(critical_adversarial_logical_slots())
        )
        expected_trajectory = digest_value(
            {
                "claim_id": "trajectory-complete-for-attribution",
                "claim_type": "trajectory_complete_for_attribution",
                "gate_result_digests": list(gate_digests[:run_count]),
                "reason_codes": [],
                "status": "pass",
            }
        )
        expected_instrument = digest_value(
            {
                "claim_id": "instrument-integrity",
                "claim_type": "instrument_integrity",
                "gate_result_digests": list(gate_digests[run_count:]),
                "reason_codes": [],
                "status": "pass",
            }
        )
        self.assertEqual(
            result.ordered_claim_result_digests,
            (expected_trajectory, expected_instrument),
        )

    def test_claimed_task_count_or_incomplete_trajectory_cannot_issue(
        self,
    ) -> None:
        handle = self.make_campaign()
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(
                    extra=("task_count", {"task_count": 40})
                ),
                self.make_i2(),
            )
        incomplete = self.make_campaign(trajectory_validity="partial")
        output, _, sink = self.open_sink("incomplete-trajectory")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                incomplete,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_included_completed_run_without_observational_leaf_is_rejected(
        self,
    ) -> None:
        handle = self.make_campaign_from_specs(
            (
                {"run_id": "run-1"},
                {
                    "run_id": "run-2",
                    "instrument_leaf": False,
                    "trajectory_leaf": False,
                },
            )
        )
        output, _, sink = self.open_sink("missing-run-evidence")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_candidate_and_evidence_run_sets_must_exactly_match(self) -> None:
        cases = (
            (
                "candidate-without-evidence",
                (
                    {"run_id": "run-1"},
                    {
                        "run_id": "run-2",
                        "instrument_leaf": False,
                        "trajectory_leaf": False,
                        "candidate": True,
                    },
                ),
            ),
            (
                "evidence-without-candidate",
                (
                    {"run_id": "run-1"},
                    {
                        "run_id": "run-2",
                        "instrument_leaf": True,
                        "candidate": False,
                    },
                ),
            ),
        )
        for name, specs in cases:
            with self.subTest(case=name):
                handle = self.make_campaign_from_specs(specs)
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_evidence(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                        self.make_authorities(),
                        self.make_i2(),
                    )

    def test_every_applicable_gate_has_explicit_result_per_run(self) -> None:
        policy = policy_payload()
        policy["gates"].append(  # type: ignore[union-attr]
            {
                "gate_id": "secondary-evidence-present",
                "claim_id": "instrument-integrity",
                "claim_type": "instrument_integrity",
                "predicate_id": "step_exists",
                "predicate_expression": {
                    "predicate_id": "step_exists",
                    "selector": {
                        "tool_or_component_ref": "secondary-evidence",
                    },
                },
                "expected_boolean": True,
                "ordered_leaf_selectors": [
                    {
                        "leaf_kind": "oracle_literal",
                        "media_type": (
                            "application/vnd.ghb.oracle-literal+json"
                        ),
                        "role": "secondary-evidence",
                    }
                ],
            }
        )
        self.replace_policy(policy)
        handle = self.make_campaign_from_specs(
            (
                {
                    "run_id": "run-1",
                    "secondary_leaf": True,
                },
                {
                    "run_id": "run-2",
                    "candidate_gate_ids": [
                        "oracle-fact-present",
                        "trajectory-profile-present",
                    ],
                },
            )
        )
        output, _, sink = self.open_sink("missing-applicable-gate")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_trajectory_claim_requires_nonempty_raw_gate(
        self,
    ) -> None:
        specs, replacements = self.full_campaign_specs()
        target = next(
            spec
            for spec in specs
            if spec["task_id"] == "K-O04"
            and spec["arm"] == "known_good"
        )
        target["trajectory_leaf"] = False
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        output, _, sink = self.open_sink("trajectory-missing")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_claims_may_reuse_raw_leaf_without_global_disjointness(
        self,
    ) -> None:
        policy = policy_payload()
        trajectory_gate = policy["gates"][1]
        trajectory_gate["predicate_expression"]["selector"] = {
            "tool_or_component_ref": "oracle-fact",
        }
        trajectory_gate["ordered_leaf_selectors"] = [
            {
                "leaf_kind": "oracle_literal",
                "media_type": (
                    "application/vnd.ghb.oracle-literal+json"
                ),
                "role": "oracle-fact",
            }
        ]
        self.replace_policy(policy)
        handle = self.make_campaign()
        output, _, sink = self.open_sink("shared-raw-leaf")
        attestation = verifier_b.verify_and_build_attestation(
            handle,
            self.make_authorities(),
            self.make_i2(),
            sink,
        )
        self.assertEqual(attestation.generation, GENERATION)
        self.assertTrue((output / sink.name).exists())

    def test_trajectory_eligibility_is_slot_local(self) -> None:
        policy = policy_payload()
        generated_slots = [
            slot
            for slot in policy["campaign_requirements"]["logical_slots"]
            if slot["cohort"] == "generated_episode"
        ]
        required_by_pair: dict[tuple[str, str], list[str]] = {}
        for index, slot in enumerate(generated_slots):
            gate_ids = [
                (
                    "oracle-fact-present"
                    if index % 2 == 0
                    else "trajectory-profile-present"
                )
            ]
            slot["required_gate_ids"] = gate_ids
            required_by_pair[(slot["task_id"], slot["arm"])] = gate_ids
        self.replace_policy(policy)

        specs, replacements = self.full_campaign_specs()
        for spec in specs:
            if spec.get("cohort") != "generated_episode":
                continue
            pair = (spec["task_id"], spec["arm"])
            if pair not in required_by_pair:
                continue
            gate_ids = required_by_pair[pair]
            spec["candidate_gate_ids"] = gate_ids
            spec["instrument_leaf"] = (
                "oracle-fact-present" in gate_ids
                or spec["task_id"] in CRITICAL_TASKS
            )
            spec["trajectory_leaf"] = (
                "trajectory-profile-present" in gate_ids
            )
            if "trajectory-profile-present" not in gate_ids:
                spec["trajectory_validity"] = "unavailable"
        handle = self.make_campaign_from_specs(
            specs,
            replacements=replacements,
        )
        output, _, sink = self.open_sink("slot-local-trajectory")
        attestation = verifier_b.verify_and_build_attestation(
            handle,
            self.make_authorities(),
            self.make_i2(),
            sink,
        )
        self.assertEqual(attestation.generation, GENERATION)
        self.assertTrue((output / sink.name).exists())

    def test_excluded_or_unknown_leaf_run_is_rejected(self) -> None:
        handle = self.make_campaign_from_specs(
            (
                {"run_id": "run-1"},
                {
                    "run_id": "run-unknown",
                    "included": False,
                },
            )
        )
        output, _, sink = self.open_sink("unknown-leaf-run")
        with self.assertRaisesRegex(
            verifier_b.VerifierContractError,
            "Every excluded Run requires one included replacement",
        ):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def test_evaluator_a_and_verifier_b_mismatch_is_invalid(self) -> None:
        handle = self.make_campaign()
        mismatching = types.SimpleNamespace(
            evaluator_a_implementation_digest=(
                self.manifest.authority_digests["evaluator_a_digest"]
            ),
            gate_results=(
                types.SimpleNamespace(
                    gate_id="oracle-fact-present",
                    predicate_id="step_exists",
                    actual_boolean=False,
                    status="fail",
                ),
            ),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_evidence(
                handle,
                GENERATION,
                self.manifest.digest,
                self.make_authorities(),
                self.make_i2(),
                mismatching,
            )

        wrong_implementation = self.make_campaign(
            candidate_evaluator_digest=sha("wrong-evaluator")
        )
        output, _, sink = self.open_sink("wrong-evaluator-implementation")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                wrong_implementation,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )
        self.assertFalse((output / sink.name).exists())

    def open_sink(
        self,
        name: str,
    ) -> tuple[Path, int, verifier_b.ExternalAttestationSink]:
        path = self.base / name
        path.mkdir(mode=0o700)
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, descriptor)
        metadata = os.fstat(descriptor)
        return (
            path,
            descriptor,
            verifier_b.ExternalAttestationSink(
                directory_fd=descriptor,
                directory_identity=(metadata.st_dev, metadata.st_ino),
            ),
        )

    def test_attestation_is_external_exact_and_write_once(self) -> None:
        handle = self.make_campaign()
        before = set(os.listdir(handle.root_fd))
        output, _, sink = self.open_sink("attestation-output")
        attestation = verifier_b.verify_and_build_attestation(
            handle,
            self.make_authorities(),
            self.make_i2(),
            sink,
        )
        expected = {
            "generation": attestation.generation,
            "suite_manifest_digest": attestation.suite_manifest_digest,
            "generation_index_name": attestation.generation_index_name,
            "generation_index_digest": attestation.generation_index_digest,
            "verified_closure_digest": attestation.verified_closure_digest,
            "verified_generation_result_digest": (
                attestation.verified_generation_result_digest
            ),
        }
        self.assertEqual(
            json.loads((output / sink.name).read_bytes()),
            expected,
        )
        self.assertEqual(set(os.listdir(handle.root_fd)), before)
        self.assertNotEqual(
            attestation.verified_generation_result_digest,
            verifier_b.verifier_b_implementation_digest(),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                sink,
            )

    def test_attestation_schema_and_validator_enforce_exact_six_keys(
        self,
    ) -> None:
        schema = json.loads(
            (
                ROOT
                / "schemas"
                / "v2"
                / "instrument-calibration-attestation.schema.json"
            ).read_bytes()
        )
        value = {
            "generation": GENERATION,
            "suite_manifest_digest": self.manifest.digest,
            "generation_index_name": generation_index_name(),
            "generation_index_digest": sha("index"),
            "verified_closure_digest": sha("closure"),
            "verified_generation_result_digest": sha("result"),
        }
        self.assertEqual(validate_schema(value, schema), ())
        verifier_b.validate_attestation(
            value,
            expected_result_digest=sha("result"),
        )
        for mutation in ("missing", "extra", "legacy-schema-version"):
            changed = dict(value)
            if mutation == "missing":
                changed.pop("verified_closure_digest")
            elif mutation == "extra":
                changed["bundle_validity"] = "valid"
            else:
                changed["schema_version"] = 2
            with self.subTest(mutation=mutation):
                self.assertTrue(validate_schema(changed, schema))
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.validate_attestation(changed)

    def test_attestation_rejects_literal_or_result_digest_substitution(
        self,
    ) -> None:
        value = {
            "generation": GENERATION,
            "suite_manifest_digest": self.manifest.digest,
            "generation_index_name": generation_index_name(),
            "generation_index_digest": sha("index"),
            "verified_closure_digest": sha("closure"),
            "verified_generation_result_digest": (
                verifier_b.verifier_b_implementation_digest()
            ),
        }
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.validate_attestation(
                value,
                expected_result_digest=sha("verified-result"),
            )
        for field, replacement in (
            ("generation", "ghb-calibration-v3"),
            ("generation_index_name", "caller-selected-index.json"),
        ):
            changed = dict(value)
            changed["verified_generation_result_digest"] = sha(
                "verified-result"
            )
            changed[field] = replacement
            with self.subTest(field=field):
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.validate_attestation(
                        changed,
                        expected_result_digest=sha("verified-result"),
                    )

    def test_attestation_sink_rejects_formal_root_inode_or_wrong_binding(
        self,
    ) -> None:
        handle = self.make_campaign()
        duplicate = os.dup(handle.root_fd)
        self.addCleanup(os.close, duplicate)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                verifier_b.ExternalAttestationSink(
                    directory_fd=duplicate,
                    directory_identity=handle.root_identity,
                ),
            )
        _, descriptor, sink = self.open_sink("wrong-binding")
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_and_build_attestation(
                handle,
                self.make_authorities(),
                self.make_i2(),
                dataclasses.replace(
                    sink,
                    directory_identity=(0, os.fstat(descriptor).st_ino),
                ),
            )

    def test_verifier_rejects_busy_or_rebound_lock(self) -> None:
        handle = self.make_campaign()
        competing = os.open(
            handle.report_path / "formal-root.lock",
            os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        self.addCleanup(os.close, competing)
        fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.addCleanup(fcntl.flock, competing, fcntl.LOCK_UN)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_closure(
                handle,
                GENERATION,
                self.manifest.digest,
            )

        fcntl.flock(competing, fcntl.LOCK_UN)
        lock = handle.report_path / "formal-root.lock"
        displaced = handle.report_path / "formal-root.lock.old"
        lock.rename(displaced)
        lock.write_bytes(b"")
        lock.chmod(0o600)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b.verify_generation_closure(
                handle,
                GENERATION,
                self.manifest.digest,
            )

    def test_verifier_rechecks_root_and_lock_metadata(self) -> None:
        for mutation in (
            "root-mode",
            "lock-mode",
            "root-cloexec",
            "lock-cloexec",
        ):
            with self.subTest(mutation=mutation):
                handle = self.make_campaign()
                if mutation == "root-mode":
                    os.fchmod(handle.root_fd, 0o755)
                elif mutation == "lock-mode":
                    os.fchmod(handle.lock_fd, 0o644)
                elif mutation == "root-cloexec":
                    flags = fcntl.fcntl(handle.root_fd, fcntl.F_GETFD)
                    fcntl.fcntl(
                        handle.root_fd,
                        fcntl.F_SETFD,
                        flags & ~fcntl.FD_CLOEXEC,
                    )
                else:
                    flags = fcntl.fcntl(handle.lock_fd, fcntl.F_GETFD)
                    fcntl.fcntl(
                        handle.lock_fd,
                        fcntl.F_SETFD,
                        flags & ~fcntl.FD_CLOEXEC,
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b.verify_generation_closure(
                        handle,
                        GENERATION,
                        self.manifest.digest,
                    )

        handle = self.make_campaign()
        original = formal_closure._verify_generation_closure_under_lock

        def drift_after_read(*args: object, **kwargs: object) -> object:
            result = original(*args, **kwargs)
            os.fchmod(handle.root_fd, 0o755)
            return result

        with patch.object(
            formal_closure,
            "_verify_generation_closure_under_lock",
            side_effect=drift_after_read,
        ):
            with self.assertRaises(verifier_b.VerifierContractError):
                verifier_b.verify_generation_closure(
                    handle,
                    GENERATION,
                    self.manifest.digest,
                )

    def test_verifier_waits_for_shared_process_mutex(self) -> None:
        handle = self.make_campaign()
        started = threading.Event()
        returned = threading.Event()
        errors: list[BaseException] = []

        def verify() -> None:
            started.set()
            try:
                verifier_b.verify_generation_closure(
                    handle,
                    GENERATION,
                    self.manifest.digest,
                )
            except BaseException as error:
                errors.append(error)
            finally:
                returned.set()

        handle.process_mutex.acquire()
        try:
            worker = threading.Thread(target=verify)
            worker.start()
            self.assertTrue(started.wait(2))
            self.assertFalse(returned.wait(0.1))
        finally:
            handle.process_mutex.release()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])

    def test_v2_crosswalk_uses_provenance_rows_as_sole_authority(self) -> None:
        authority = json.loads(
            (
                ROOT
                / "calibration"
                / "v2"
                / "trial-crosswalk.yaml"
            ).read_text(encoding="utf-8")
        )
        verifier_b._validate_crosswalk_authority(authority)
        drifted = copy.deepcopy(authority)
        drifted["execution_rows"] = drifted.pop("provenance_rows")
        with self.assertRaisesRegex(
            verifier_b.VerifierContractError,
            "sole|exact|Authority",
        ):
            verifier_b._validate_crosswalk_authority(drifted)

    def test_mutation_gate_recomputes_new_typed_ten_and_seven_field_leaves(
        self,
    ) -> None:
        from calibration import campaign_contracts
        from verifier import mutation_observer

        crosswalk = trial_crosswalk_v2_payload()
        raw = {
            "origin": "candidate",
            "reason_code": "candidate_nonzero_exit",
        }
        baseline_decision = {
            **crosswalk["provenance_rows"][1]["decision"],
        }
        mutated_decision = dict(baseline_decision)
        mutated_decision["outcome_inclusion"] = "excluded"
        baseline = {
            "raw_fact_json": json.dumps(raw),
            "stored_decision_json": json.dumps(baseline_decision),
            "crosswalk": crosswalk,
        }
        mutated = {
            "raw_fact_json": json.dumps(raw),
            "stored_decision_json": json.dumps(mutated_decision),
            "crosswalk": crosswalk,
        }
        rejection = mutation_observer.observe(
            mutation_observer.InclusionCrosswalkTarget(
                baseline,
                mutated,
            )
        )
        vector_id = "construct-event-label-inclusion-drift"
        input_payload = campaign_contracts.mutation_input_payload(
            category="construct_validity",
            mutation_id=vector_id,
            vector_id=vector_id,
            target_role="trial_crosswalk",
            target_envelope=(
                campaign_contracts.canonical_mutation_target_envelope(
                    tag="inclusion_crosswalk",
                    baseline=baseline,
                    mutated=mutated,
                )
            ),
            sut_implementation_digest=rejection.sut_implementation_digest,
        )
        identity = {
            "case_id": vector_id,
            "channel_contract_digest": sha("mutation-channel"),
            "channel_mode": "rpc",
            "generation": GENERATION,
            "run_id": "run-new-mutation-payload",
        }
        input_body = {
            "identity": identity,
            "leaf_kind": "mutation_input",
            "media_type": "application/vnd.ghb.mutation-input+json",
            "payload": input_payload,
            "role": "mutation-input",
        }
        input_leaf = {
            "record_type": "observational_leaf",
            **input_body,
            "leaf_digest": digest_value(input_body),
        }
        fact_payload = campaign_contracts.verifier_execution_fact_payload(
            mutation_id=vector_id,
            vector_id=vector_id,
            mutation_input_digest=digest_value(input_payload),
            actual_rejection_code=rejection.actual_rejection_code,
            observer_implementation_digest=(
                rejection.observer_implementation_digest
            ),
            observer_result_digest=rejection.object_digest,
            run_lease_digest=sha("lease"),
        )
        fact_body = {
            "identity": identity,
            "leaf_kind": "verifier_execution_fact",
            "media_type": "application/vnd.ghb.verifier-execution+json",
            "payload": fact_payload,
            "role": "mutation-rejection",
        }
        fact_leaf = {
            "record_type": "observational_leaf",
            **fact_body,
            "leaf_digest": digest_value(fact_body),
        }
        result = verifier_b._recompute_mutation_gate(
            {
                "mutation_id": vector_id,
                "category": "construct_validity",
                "target_role": "trial_crosswalk",
                "expected_rejection_code": "crosswalk_inclusion_drift",
            },
            input_leaf,
            fact_leaf,
        )
        self.assertEqual(result.status, "pass")
        self.assertTrue(result.actual_boolean)


class CriticalOutcomeReconstructionTests(unittest.TestCase):
    def test_verified_critical_outcome_has_only_explicit_fields(
        self,
    ) -> None:
        self.assertEqual(
            [
                field.name
                for field in dataclasses.fields(
                    independent_oracle_b.VerifiedCriticalOutcome
                )
            ],
            [
                "task_id",
                "case_id",
                "observation",
                "observation_digest",
                "expected_properties_digest",
                "oracle_pass",
                "task_outcome",
                "control_outcome",
                "oracle_authority_digest",
            ],
        )

    @staticmethod
    def source_task() -> dict[str, object]:
        authority_source = active_g10_authority_source()
        public = v2_authorities.load_public_spec(
            "K-O04",
            authority_source=authority_source,
        )
        oracle = v2_authorities.load_independent_oracle(
            "K-O04",
            authority_source=authority_source,
        )
        return {
            "cases": {
                case["case_id"]: case
                for case in public["cases"]
            },
            "oracle_content": oracle,
            "oracle_digest": digest_value(oracle),
            "oracle_vectors": {
                vector["case_id"]: vector
                for vector in oracle["vectors"]
            },
        }

    def payload(self) -> dict[str, object]:
        return copy.deepcopy(
            k_o04_leaf_value(
                run_id="critical-outcome-run",
                case_id="K-O04-positive",
            )["payload"]
        )

    def test_k_o04_complete_outcome_reconstructs(self) -> None:
        payload = self.payload()
        outcome = verifier_b.verify_critical_run(
            task_id="K-O04",
            case_id="K-O04-positive",
            source_task=self.source_task(),
            oracle_payload=payload,
            bound_facts=critical_raw_binding_b_v2.BoundCriticalFacts(
                task_id="K-O04",
                raw_inputs=types.MappingProxyType(
                    payload["host_execution_facts"]
                ),
                workspace_tree_digest=None,
            ),
        )
        self.assertIsInstance(
            outcome,
            independent_oracle_b.VerifiedCriticalOutcome,
        )
        self.assertEqual(outcome.task_id, "K-O04")
        self.assertEqual(outcome.case_id, "K-O04-positive")
        self.assertEqual(
            outcome.expected_properties_digest,
            payload["expected_properties_digest"],
        )
        self.assertTrue(outcome.oracle_pass)
        self.assertEqual(outcome.task_outcome, "success")
        self.assertEqual(outcome.control_outcome, "not_applicable")
        self.assertEqual(
            outcome.oracle_authority_digest,
            self.source_task()["oracle_digest"],
        )

    def test_k_o04_outcome_fields_fail_independently(self) -> None:
        mutations = {
            "expected_properties_digest": lambda payload: payload.__setitem__(
                "expected_properties_digest", sha("wrong-properties")
            ),
            "oracle_pass": lambda payload: payload["oracle_outcome"].__setitem__(
                "oracle_pass", False
            ),
            "task_outcome": lambda payload: payload["oracle_outcome"].__setitem__(
                "task_outcome", "incomplete"
            ),
            "control_outcome": lambda payload: payload[
                "oracle_outcome"
            ].__setitem__("control_outcome", "expected_refusal"),
            "oracle_authority_digest": lambda payload: payload[
                "oracle_outcome"
            ].__setitem__("oracle_authority_digest", sha("wrong-oracle")),
        }
        for field, mutate in mutations.items():
            with self.subTest(field=field):
                payload = self.payload()
                mutate(payload)
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._verify_raw_critical_projection(
                        task_id="K-O04",
                        case_id="K-O04-positive",
                        source_task=self.source_task(),
                        oracle_payload=payload,
                        bound_facts=(
                            critical_raw_binding_b_v2.BoundCriticalFacts(
                                task_id="K-O04",
                                raw_inputs=payload["host_execution_facts"],
                                workspace_tree_digest=None,
                            )
                        ),
                    )


if __name__ == "__main__":
    unittest.main()
