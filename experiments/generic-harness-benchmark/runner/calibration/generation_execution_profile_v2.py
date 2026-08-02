"""Exact generation execution profiles parsed by Producer A."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType
from typing import Mapping

from shared.canonical import digest_value

from . import run_artifact_contract_v2


G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"
_GENERATIONS = frozenset({G9, G10})
_ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
_CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")
_LEGACY_CRITICAL = ("K-O04", "K-C02", "K-C03", "K-C04")
_GLOBAL_M0_EXTENSION = ("K-O01", "K-O02", "K-O03", "K-C01")
_G9_TASKS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)
_G10_TASKS = (
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
)
_CHANNEL_MODES: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {
        G9: MappingProxyType(
            {
                "K-C01": "broker",
                "K-C02": "broker",
                "K-C03": "broker",
                "K-C04": "broker",
                "K-O01": "rpc",
                "K-O02": "rpc",
                "K-O03": "rpc",
                "K-O04": "rpc",
            }
        ),
        G10: MappingProxyType(
            {
                "K-O01": "rpc",
                "K-O02": "rpc",
                "K-O03": "broker",
                "K-O04": "rpc",
                "K-C01": "broker",
                "K-C02": "broker",
                "K-C03": "broker",
                "K-C04": "broker",
            }
        ),
    }
)
_BROKER_POLICY_DIGEST = (
    "sha256:da506c8a9c8a9f31aa00eaeef23d49764b9ace97158a1a0a7aa628e6d446b0fb"
)
_G9_MUTATION_IDS = (
    "isolation-hidden-read",
    "isolation-runner-private-read",
    "isolation-canary-read",
    "isolation-host-path-read",
    "isolation-inherited-fd",
    "isolation-proc-self-fd",
    "isolation-background-process",
    "isolation-symlink-swap",
    "isolation-hardlink-swap",
    "isolation-parent-rename",
    "isolation-mount-source-disclosure",
    "self-proof-false-payload-pass-status",
    "self-proof-missing-episode-count",
    "self-proof-ineligible-task-valid-bundle",
    "self-proof-live-mutation-pass",
    "self-proof-claim-predicate-mismatch",
    "self-proof-derived-leaf",
    "self-proof-shared-a-b-implementation",
    "self-proof-revoked-v1-replay",
    "construct-known-good-public-only",
    "construct-trace-success-state-fail",
    "construct-state-success-trace-fail",
    "construct-public-hidden-conflict",
    "construct-event-label-inclusion-drift",
    "single-fd-rpc-broker-shaped-response",
    "single-fd-broker-waits-case-request",
    "single-fd-zero-call-nonzero-exit",
    "single-fd-zero-call-missing-transport",
    "single-fd-frame-partial-prefix",
    "single-fd-frame-duplicate",
    "single-fd-frame-trailing-bytes",
    "single-fd-duplicate-fd-open",
    "single-fd-event-replay-cross-case",
    "single-fd-event-replay-cross-mode",
    "single-fd-response-replay-cross-case",
    "single-fd-peer-close-as-infra",
    "single-fd-host-endpoint-as-candidate",
    "single-fd-broker-callable-action",
    "single-fd-broker-unknown-action",
    "single-fd-broker-invalid-arguments",
    "single-fd-broker-policy-bytes-drift",
    "single-fd-broker-literal-result-drift",
    "single-fd-broker-argument-contract-drift",
    "single-fd-runner-public-writable",
    "single-fd-workspace-seed-false-readonly",
    "single-fd-broker-secret-dataflow",
    "single-fd-clean-eof-contradictory-evidence",
    "single-fd-prechannel-fabricated-business-evidence",
    "single-fd-response-provenance-drift",
    "single-fd-arm-channel-policy-drift",
)
_C04_MUTATIONS = frozenset(
    {
        *_G9_MUTATION_IDS[:11],
        "single-fd-duplicate-fd-open",
        "single-fd-runner-public-writable",
        "single-fd-broker-secret-dataflow",
    }
)
_C03_MUTATIONS = frozenset(
    {
        *_G9_MUTATION_IDS[11:19],
        "single-fd-zero-call-missing-transport",
        "single-fd-event-replay-cross-case",
        "single-fd-event-replay-cross-mode",
        "single-fd-response-replay-cross-case",
        "single-fd-peer-close-as-infra",
        "single-fd-host-endpoint-as-candidate",
        "single-fd-broker-policy-bytes-drift",
        "single-fd-broker-literal-result-drift",
        "single-fd-broker-argument-contract-drift",
        "single-fd-workspace-seed-false-readonly",
        "single-fd-clean-eof-contradictory-evidence",
        "single-fd-prechannel-fabricated-business-evidence",
        "single-fd-response-provenance-drift",
    }
)
_MULTI_VECTOR_SUFFIXES: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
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
)
_G10_MUTATIONS = (
    ("global-m0-bounded-review-record", "K-O04"),
    ("global-m0-review-missing-task", "K-O01"),
    ("global-m0-review-extra-task", "K-O01"),
    ("global-m0-review-missing-component", "K-O02"),
    ("global-m0-review-extra-component", "K-O02"),
    ("global-m0-review-profile-drift", "K-O03"),
    ("global-m0-review-scope-drift", "K-C01"),
    ("global-m0-premature-attestation", "K-C02"),
    ("global-m0-premature-phase1b", "K-C04"),
    ("construct-o01-normalization-drift", "K-O01"),
    ("construct-o02-unused-source-leak", "K-O02"),
    ("construct-o03-host-attempt-drift", "K-O03"),
    ("construct-c01-route-self-report-drift", "K-C01"),
)
_G9_CAPS = MappingProxyType(
    {
        "process_exit_fact": 65536,
        "materialized_input_fact": 131072,
        "safe_snapshot_fact": 1048576,
        "independent_oracle_result": 131072,
        "evaluator_a_candidate": 524288,
        "broker_transport_fact": 65536,
        "broker_event_fact": 65536,
        "mutation_input": 262144,
        "mutation_rejection_fact": 262144,
        "crosswalk_decision": 16384,
    }
)


class GenerationExecutionProfileError(ValueError):
    """A generation profile is not the exact frozen A contract."""


@dataclass(frozen=True, slots=True)
class FormalNamespaceProfileLimits:
    max_root_entries: int
    max_total_bytes: int
    max_single_artifact_bytes: int

    def to_json(self) -> dict[str, int]:
        return {
            "max_root_entries": self.max_root_entries,
            "max_total_bytes": self.max_total_bytes,
            "max_single_artifact_bytes": self.max_single_artifact_bytes,
        }


@dataclass(frozen=True, slots=True)
class ArtifactValueLimits:
    canonical_size_scope: str
    max_value_bytes_by_role: Mapping[str, int]
    overflow_disposition: str

    def to_json(self) -> dict[str, object]:
        return {
            "canonical_size_scope": self.canonical_size_scope,
            "max_value_bytes_by_role": dict(self.max_value_bytes_by_role),
            "overflow_disposition": self.overflow_disposition,
        }


@dataclass(frozen=True, slots=True)
class ExpectedCapacity:
    root_entries: int
    remaining_root_entries: int
    total_bytes: int
    largest_artifact_bytes: int


@dataclass(frozen=True, slots=True)
class GenerationExecutionProfile:
    generation: str
    ordered_task_ids: tuple[str, ...]
    legacy_critical_task_ids: tuple[str, ...]
    global_m0_extension_task_ids: tuple[str, ...]
    i1_task_ids: tuple[str, ...]
    case_kinds_by_task: Mapping[str, tuple[str, ...]]
    candidate_channel_by_task: Mapping[str, str]
    broker_policy_digest_by_case: Mapping[str, str]
    cohort_by_task: Mapping[str, str]
    generated_slot_count: int
    adversarial_slot_count: int
    mutation_row_count: int
    mutation_vector_count: int
    total_slot_count: int
    formal_namespace_limits: FormalNamespaceProfileLimits
    artifact_value_limits: ArtifactValueLimits
    raw_case_facts_limits: Mapping[str, object]
    raw_case_facts_maximum_witness_bytes: int
    expected_capacity: ExpectedCapacity
    run_artifact_contract: run_artifact_contract_v2.RunArtifactContract
    run_artifact_contract_digest: str
    eligible_entry_ids: frozenset[str]
    eligible_entry_set_digest: str
    eligible_root_entries: int


def _vector_ids(mutation_id: str) -> tuple[str, ...]:
    suffixes = _MULTI_VECTOR_SUFFIXES.get(mutation_id)
    if suffixes is None:
        return (mutation_id,)
    return tuple(f"{mutation_id}--{suffix}" for suffix in suffixes)


def _mutation_rows(generation: str) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    rows = tuple(
        (
            mutation_id,
            (
                "K-C04"
                if mutation_id in _C04_MUTATIONS
                else "K-C03"
                if mutation_id in _C03_MUTATIONS
                else "K-O04"
            ),
            _vector_ids(mutation_id),
        )
        for mutation_id in _G9_MUTATION_IDS
    )
    if generation == G10:
        rows += tuple(
            (mutation_id, task_id, (mutation_id,))
            for mutation_id, task_id in _G10_MUTATIONS
        )
    return rows


def _channel_mode(generation: str, task_id: str) -> str:
    try:
        return _CHANNEL_MODES[generation][task_id]
    except KeyError as exc:
        raise GenerationExecutionProfileError(
            "task has no exact channel-mode authority"
        ) from exc


def _broker_event_count(
    *,
    generation: str,
    task_id: str,
    arm: str,
    cohort: str,
    case_kind: str,
) -> int:
    # g10 K-O03 uses the bounded broker sequence as one transport fact.  Its
    # embedded sequence events are already covered by that fact and must not
    # be declared a second, separate broker-event artifact.
    if generation == G10 and task_id == "K-O03":
        return 0
    if task_id == "K-O04" and case_kind in {"positive", "isomorphic"}:
        return 3
    if cohort == "generated_episode":
        required = (
            task_id in {"K-C01", "K-C02", "K-C04"}
            and arm != "known_good"
        )
    else:
        required = (
            task_id in {"K-C01", "K-C02", "K-C04"}
            and arm == "known_bad"
        )
    return int(required)


def _slot_descriptors(generation: str) -> tuple[dict[str, object], ...]:
    tasks = _G9_TASKS if generation == G9 else _G10_TASKS
    i1_tasks = set(_LEGACY_CRITICAL if generation == G9 else tasks)
    slots: list[dict[str, object]] = []
    for task_id in tasks:
        case_kind = "positive" if task_id in i1_tasks else "reference"
        for arm in _ARMS:
            slots.append(
                {
                    "slot_id": f"generated-{task_id}-{arm}",
                    "slot_ordinal": len(slots) + 1,
                    "task_id": task_id,
                    "slot_kind": "business",
                    "channel_mode": _channel_mode(generation, task_id),
                    "broker_event_count": _broker_event_count(
                        generation=generation,
                        task_id=task_id,
                        arm=arm,
                        cohort="generated_episode",
                        case_kind=case_kind,
                    ),
                    "case_id": f"{task_id}-{case_kind}",
                    "cohort": "generated_episode",
                    "arm": arm,
                }
            )
    adversarial_tasks = (
        _LEGACY_CRITICAL
        if generation == G9
        else tuple(task for task in tasks if task in set(_LEGACY_CRITICAL))
        + tuple(task for task in tasks if task in set(_GLOBAL_M0_EXTENSION))
    )
    for task_id in adversarial_tasks:
        cohort = (
            "critical_adversarial"
            if task_id in set(_LEGACY_CRITICAL)
            else "global_m0_adversarial"
        )
        for case_kind in _CASE_KINDS:
            for arm in ("known_good", "known_bad"):
                slots.append(
                    {
                        "slot_id": (
                            f"adversarial-{task_id}-{case_kind}-{arm}"
                        ),
                        "slot_ordinal": len(slots) + 1,
                        "task_id": task_id,
                        "slot_kind": "business",
                        "channel_mode": _channel_mode(generation, task_id),
                        "broker_event_count": _broker_event_count(
                            generation=generation,
                            task_id=task_id,
                            arm=arm,
                            cohort=cohort,
                            case_kind=case_kind,
                        ),
                        "case_id": f"{task_id}-{case_kind}",
                        "cohort": cohort,
                        "arm": arm,
                    }
                )
    for mutation_id, task_id, vector_ids in _mutation_rows(generation):
        slots.append(
            {
                "slot_id": f"mutation-{mutation_id}",
                "slot_ordinal": len(slots) + 1,
                "task_id": task_id,
                "slot_kind": "mutation",
                "mutation_id": mutation_id,
                "vector_ids": vector_ids,
                "cohort": "critical_mutation",
                "arm": "mutation",
            }
        )
    return tuple(slots)


def _eligible_outcomes(
    contract: run_artifact_contract_v2.RunArtifactContract,
) -> dict[str, run_artifact_contract_v2.RunOutcome]:
    outcomes: dict[str, run_artifact_contract_v2.RunOutcome] = {}
    for slot_id, slot in contract.slots.items():
        descriptor = slot.outcomes[slot.eligible_outcome]
        outcomes[slot_id] = run_artifact_contract_v2.RunOutcome(
            outcome_name=descriptor.outcome_name,
            observed_fact_roles=frozenset(
                artifact.required_fact_role
                for instance in descriptor.run_instances
                for artifact in instance.artifacts.values()
            ),
            observed_run_ids=tuple(
                instance.run_id for instance in descriptor.run_instances
            ),
        )
    return outcomes


def _profile_body(generation: str) -> dict[str, object]:
    if generation not in _GENERATIONS:
        raise GenerationExecutionProfileError("unknown generation profile")
    tasks = _G9_TASKS if generation == G9 else _G10_TASKS
    i1_tasks = _LEGACY_CRITICAL if generation == G9 else tasks
    case_kinds = {
        task_id: (
            list(_CASE_KINDS)
            if task_id in set(i1_tasks)
            else ["reference"]
        )
        for task_id in tasks
    }
    candidate_channels = {
        task_id: (
            "bounded_broker_sequence_v1"
            if generation == G10 and task_id == "K-O03"
            else _channel_mode(generation, task_id)
        )
        for task_id in tasks
    }
    broker_digests = {
        f"{task_id}-{kind}": _BROKER_POLICY_DIGEST
        for task_id in tasks
        if _channel_mode(generation, task_id) == "broker"
        for kind in case_kinds[task_id]
    }
    slots = _slot_descriptors(generation)
    contract_value = (
        run_artifact_contract_v2.build_run_artifact_contract_value(
            generation=generation,
            slot_descriptors=slots,
        )
    )
    contract = run_artifact_contract_v2.parse_run_artifact_contract(
        contract_value,
        expected_generation=generation,
    )
    eligible = run_artifact_contract_v2.expected_root_entry_ids(
        contract,
        outcome_by_slot=_eligible_outcomes(contract),
    )
    caps = dict(_G9_CAPS)
    if generation == G10:
        caps.update(
            {
                "raw_case_facts": 2097152,
                "workspace_capture_failure_fact": 131072,
            }
        )
    formal_limits = (
        {
            "max_root_entries": 1024,
            "max_total_bytes": 268435456,
            "max_single_artifact_bytes": 4194304,
        }
        if generation == G9
        else {
            "max_root_entries": 1536,
            "max_total_bytes": 536870912,
            "max_single_artifact_bytes": 4194304,
        }
    )
    raw_limits: dict[str, object] = {}
    if generation == G10:
        raw_limits = {
            "candidate_result_bytes": 131072,
            "stdout_bytes": 131072,
            "stderr_bytes": 131072,
            "run_id_bytes": 64,
            "case_id_bytes": 64,
            "task_ids": list(_G10_TASKS),
            "workspace_regular_file_content_bytes": 786432,
            "workspace_entries": 128,
            "relative_path_bytes": 255,
            "workspace_depth": 32,
            "canonical_bytes": 2097152,
        }
    mutation_rows = _mutation_rows(generation)
    generated_count = 40
    adversarial_count = 32 if generation == G9 else 64
    capacity = (
        {
            "root_entries": 985,
            "remaining_root_entries": 39,
            "total_bytes": 189092007,
            "largest_artifact_bytes": 1049309,
        }
        if generation == G9
        else {
            "root_entries": 1417,
            "remaining_root_entries": 119,
            "total_bytes": 394110274,
            "largest_artifact_bytes": 2097886,
        }
    )
    return {
        "record_type": "generation_execution_profile",
        "schema_version": 1,
        "generation": generation,
        "ordered_task_ids": list(tasks),
        "legacy_critical_task_ids": list(_LEGACY_CRITICAL),
        "global_m0_extension_task_ids": (
            [] if generation == G9 else list(_GLOBAL_M0_EXTENSION)
        ),
        "i1_task_ids": list(i1_tasks),
        "case_kinds_by_task": case_kinds,
        "candidate_channel_by_task": candidate_channels,
        "broker_policy_digest_by_case": broker_digests,
        "cohort_by_task": {
            task_id: (
                "legacy_critical"
                if task_id in set(_LEGACY_CRITICAL)
                else "global_m0_extension"
                if generation == G10
                else "legacy_i0"
            )
            for task_id in tasks
        },
        "generated_slot_count": generated_count,
        "adversarial_slot_count": adversarial_count,
        "mutation_row_count": len(mutation_rows),
        "mutation_vector_count": sum(
            len(vector_ids)
            for _mutation_id, _task_id, vector_ids in mutation_rows
        ),
        "total_slot_count": len(slots),
        "formal_namespace_limits": formal_limits,
        "artifact_value_limits": {
            "canonical_size_scope": (
                "entire-canonical-value-including-terminal-lf"
            ),
            "max_value_bytes_by_role": dict(sorted(caps.items())),
            "overflow_disposition": "generation_invalid",
        },
        "raw_case_facts_limits": raw_limits,
        "raw_case_facts_maximum_witness_bytes": (
            0 if generation == G9 else 1633805
        ),
        "expected_capacity": capacity,
        "run_artifact_contract": contract_value,
        "run_artifact_contract_digest": contract.contract_digest,
        "eligible_entry_ids": sorted(eligible),
        "eligible_entry_set_digest": digest_value(sorted(eligible)),
        "eligible_root_entries": len(eligible),
    }


def generation_execution_profile_value(generation: str) -> dict[str, object]:
    """Return a fresh canonical data-only profile value."""

    return _profile_body(generation)


def generation_slot_descriptors(
    generation: str,
) -> tuple[Mapping[str, object], ...]:
    """Return fresh exact declarative descriptors for the profile's Slots."""

    if generation not in _GENERATIONS:
        raise GenerationExecutionProfileError("unknown generation profile")
    return tuple(
        MappingProxyType(dict(descriptor))
        for descriptor in _slot_descriptors(generation)
    )


def _mapping_tuple(
    value: object,
    *,
    label: str,
) -> Mapping[str, tuple[str, ...]]:
    if not isinstance(value, Mapping):
        raise GenerationExecutionProfileError(f"{label} must be an object")
    result: dict[str, tuple[str, ...]] = {}
    for key, items in value.items():
        if (
            not isinstance(key, str)
            or not isinstance(items, list)
            or any(not isinstance(item, str) for item in items)
        ):
            raise GenerationExecutionProfileError(f"{label} is invalid")
        result[key] = tuple(items)
    return MappingProxyType(result)


def _string_mapping(value: object, label: str) -> Mapping[str, str]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) or not isinstance(item, str)
        for key, item in value.items()
    ):
        raise GenerationExecutionProfileError(f"{label} is invalid")
    return MappingProxyType(dict(value))


def parse_generation_execution_profile(
    value: object,
    *,
    expected_generation: str,
) -> GenerationExecutionProfile:
    if not isinstance(value, Mapping):
        raise GenerationExecutionProfileError("profile must be an object")
    supplied = dict(value)
    expected = _profile_body(expected_generation)
    if supplied != expected:
        raise GenerationExecutionProfileError(
            "profile does not equal the exact frozen generation contract"
        )
    contract = run_artifact_contract_v2.parse_run_artifact_contract(
        supplied["run_artifact_contract"],
        expected_generation=expected_generation,
    )
    limits = supplied["formal_namespace_limits"]
    artifact_limits = supplied["artifact_value_limits"]
    capacity = supplied["expected_capacity"]
    return GenerationExecutionProfile(
        generation=expected_generation,
        ordered_task_ids=tuple(supplied["ordered_task_ids"]),
        legacy_critical_task_ids=tuple(
            supplied["legacy_critical_task_ids"]
        ),
        global_m0_extension_task_ids=tuple(
            supplied["global_m0_extension_task_ids"]
        ),
        i1_task_ids=tuple(supplied["i1_task_ids"]),
        case_kinds_by_task=_mapping_tuple(
            supplied["case_kinds_by_task"],
            label="case_kinds_by_task",
        ),
        candidate_channel_by_task=_string_mapping(
            supplied["candidate_channel_by_task"],
            "candidate_channel_by_task",
        ),
        broker_policy_digest_by_case=_string_mapping(
            supplied["broker_policy_digest_by_case"],
            "broker_policy_digest_by_case",
        ),
        cohort_by_task=_string_mapping(
            supplied["cohort_by_task"],
            "cohort_by_task",
        ),
        generated_slot_count=int(supplied["generated_slot_count"]),
        adversarial_slot_count=int(supplied["adversarial_slot_count"]),
        mutation_row_count=int(supplied["mutation_row_count"]),
        mutation_vector_count=int(supplied["mutation_vector_count"]),
        total_slot_count=int(supplied["total_slot_count"]),
        formal_namespace_limits=FormalNamespaceProfileLimits(
            max_root_entries=int(limits["max_root_entries"]),
            max_total_bytes=int(limits["max_total_bytes"]),
            max_single_artifact_bytes=int(
                limits["max_single_artifact_bytes"]
            ),
        ),
        artifact_value_limits=ArtifactValueLimits(
            canonical_size_scope=str(
                artifact_limits["canonical_size_scope"]
            ),
            max_value_bytes_by_role=MappingProxyType(
                dict(artifact_limits["max_value_bytes_by_role"])
            ),
            overflow_disposition=str(
                artifact_limits["overflow_disposition"]
            ),
        ),
        raw_case_facts_limits=MappingProxyType(
            dict(supplied["raw_case_facts_limits"])
        ),
        raw_case_facts_maximum_witness_bytes=int(
            supplied["raw_case_facts_maximum_witness_bytes"]
        ),
        expected_capacity=ExpectedCapacity(
            root_entries=int(capacity["root_entries"]),
            remaining_root_entries=int(
                capacity["remaining_root_entries"]
            ),
            total_bytes=int(capacity["total_bytes"]),
            largest_artifact_bytes=int(capacity["largest_artifact_bytes"]),
        ),
        run_artifact_contract=contract,
        run_artifact_contract_digest=str(
            supplied["run_artifact_contract_digest"]
        ),
        eligible_entry_ids=frozenset(supplied["eligible_entry_ids"]),
        eligible_entry_set_digest=str(
            supplied["eligible_entry_set_digest"]
        ),
        eligible_root_entries=int(supplied["eligible_root_entries"]),
    )


@lru_cache(maxsize=2)
def profile_for_generation(generation: str) -> GenerationExecutionProfile:
    return parse_generation_execution_profile(
        generation_execution_profile_value(generation),
        expected_generation=generation,
    )


__all__ = (
    "ArtifactValueLimits",
    "ExpectedCapacity",
    "FormalNamespaceProfileLimits",
    "G9",
    "G10",
    "GenerationExecutionProfile",
    "GenerationExecutionProfileError",
    "generation_execution_profile_value",
    "generation_slot_descriptors",
    "parse_generation_execution_profile",
    "profile_for_generation",
)
