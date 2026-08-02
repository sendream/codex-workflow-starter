"""Verifier B-owned parser and expander for exact Formal root contracts."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Sequence

from shared.canonical import digest_value


_GENERATION = re.compile(r"^ghb-calibration-v2-g(?:9|10)$")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_TASK = re.compile(r"^K-[OC][0-9]{2}$")
_ENTRY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,254}$")
_ALL_OUTCOMES = frozenset(
    {
        "normal_complete",
        "capture_failure",
        "channel_capture_failure",
        "candidate_execution_failure",
        "infra_invalid_source",
        "infra_replacement",
        "mutation_complete",
    }
)


class RunArtifactContractError(ValueError):
    """B cannot independently prove the declarative Run contract."""


@dataclass(frozen=True, slots=True)
class ArtifactRequirement:
    artifact_id: str
    required_fact_role: str


@dataclass(frozen=True, slots=True)
class RunInstance:
    run_role: str
    run_id: str
    attempt: int
    closure_disposition: str
    reservation: str
    artifacts: Mapping[str, ArtifactRequirement]
    run_index: str
    forbidden_artifact_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReplacementRelation:
    source_run_id: str
    replacement_run_id: str


@dataclass(frozen=True, slots=True)
class OutcomeDescriptor:
    outcome_name: str
    run_instances: tuple[RunInstance, ...]
    replacement_relations: tuple[ReplacementRelation, ...]


@dataclass(frozen=True, slots=True)
class SlotContract:
    slot_id: str
    slot_ordinal: int
    task_id: str
    slot_kind: str
    channel_mode: str | None
    mutation_id: str | None
    primary_run_id: str
    eligible_outcome: str
    outcomes: Mapping[str, OutcomeDescriptor]


@dataclass(frozen=True, slots=True)
class RunArtifactContract:
    generation: str
    fixed_entry_ids: tuple[str, ...]
    slots: Mapping[str, SlotContract]
    contract_digest: str


@dataclass(frozen=True, slots=True)
class RunOutcome:
    outcome_name: str
    observed_fact_roles: frozenset[str]
    observed_run_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            self.outcome_name not in _ALL_OUTCOMES
            or type(self.observed_fact_roles) is not frozenset
            or any(not isinstance(item, str) or not item for item in self.observed_fact_roles)
            or type(self.observed_run_ids) is not tuple
            or any(not isinstance(item, str) or _ID.fullmatch(item) is None for item in self.observed_run_ids)
        ):
            raise RunArtifactContractError("B observed outcome is invalid")


def _fail(message: str) -> RunArtifactContractError:
    return RunArtifactContractError(message)


def _obj(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(type(key) is not str for key in value):
        raise _fail(f"{label} must be a string-keyed object")
    return value


def _keys(value: Mapping[str, object], fields: set[str], label: str) -> None:
    if set(value) != fields:
        raise _fail(f"{label} keys are not exact")


def _id(value: object, label: str) -> str:
    if not isinstance(value, str) or _ID.fullmatch(value) is None:
        raise _fail(f"{label} is not a normalized identifier")
    return value


def _key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _reservation(run_id: str) -> str:
    return f"run--{_key(run_id)}--reservation.json"


def _artifact(run_id: str, artifact_id: str) -> str:
    return f"run--{_key(run_id)}--artifact--{_key(artifact_id)}.json"


def _index(run_id: str) -> str:
    return f"run--{_key(run_id)}--index.json"


def fixed_entry_ids(generation: str) -> tuple[str, ...]:
    if _GENERATION.fullmatch(generation) is None:
        raise _fail("B generation is invalid")
    return tuple(
        sorted(
            (
                "formal-root.lock",
                f"suite--{_key(generation)}.json",
                f"generation--{_key(generation)}--index.json",
            )
        )
    )


def _artifacts(value: object, label: str) -> Mapping[str, ArtifactRequirement]:
    raw = _obj(value, label)
    if not raw:
        raise _fail(f"{label} is empty")
    result: dict[str, ArtifactRequirement] = {}
    for artifact_id, descriptor_value in raw.items():
        selected_id = _id(artifact_id, f"{label}.artifact_id")
        descriptor = _obj(descriptor_value, f"{label}.{artifact_id}")
        _keys(descriptor, {"required_fact_role"}, f"{label}.{artifact_id}")
        role = _id(
            descriptor["required_fact_role"],
            f"{label}.{artifact_id}.required_fact_role",
        )
        result[selected_id] = ArtifactRequirement(selected_id, role)
    return MappingProxyType(result)


def _instance(value: object, label: str) -> RunInstance:
    raw = _obj(value, label)
    _keys(
        raw,
        {
            "run_role",
            "run_id",
            "attempt",
            "closure_disposition",
            "reservation",
            "artifacts",
            "run_index",
            "forbidden_artifact_ids",
        },
        label,
    )
    if raw["run_role"] not in {"primary", "source", "replacement"}:
        raise _fail(f"{label}.run_role is invalid")
    if type(raw["attempt"]) is not int or raw["attempt"] not in {1, 2}:
        raise _fail(f"{label}.attempt is invalid")
    if raw["closure_disposition"] not in {"included", "excluded"}:
        raise _fail(f"{label}.closure_disposition is invalid")
    if raw["reservation"] != "required" or raw["run_index"] != "required":
        raise _fail(f"{label} reservation/index is invalid")
    parsed_artifacts = _artifacts(raw["artifacts"], f"{label}.artifacts")
    forbidden = raw["forbidden_artifact_ids"]
    if (
        not isinstance(forbidden, list)
        or forbidden != sorted(forbidden)
        or len(forbidden) != len(set(forbidden))
        or any(not isinstance(item, str) or _ID.fullmatch(item) is None for item in forbidden)
        or set(forbidden) & set(parsed_artifacts)
    ):
        raise _fail(f"{label}.forbidden_artifact_ids is invalid")
    return RunInstance(
        run_role=str(raw["run_role"]),
        run_id=_id(raw["run_id"], f"{label}.run_id"),
        attempt=int(raw["attempt"]),
        closure_disposition=str(raw["closure_disposition"]),
        reservation="required",
        artifacts=parsed_artifacts,
        run_index="required",
        forbidden_artifact_ids=tuple(forbidden),
    )


def _outcome(name: str, value: object, label: str) -> OutcomeDescriptor:
    if name not in _ALL_OUTCOMES:
        raise _fail(f"{label} name is invalid")
    raw = _obj(value, label)
    _keys(raw, {"run_instances", "replacement_relations"}, label)
    instances_value = raw["run_instances"]
    if not isinstance(instances_value, list) or not instances_value:
        raise _fail(f"{label}.run_instances is invalid")
    instances = tuple(
        _instance(item, f"{label}.run_instances[{index}]")
        for index, item in enumerate(instances_value)
    )
    if len({item.run_id for item in instances}) != len(instances):
        raise _fail(f"{label} repeats a Run ID")
    relation_values = raw["replacement_relations"]
    if not isinstance(relation_values, list):
        raise _fail(f"{label}.replacement_relations is invalid")
    relations: list[ReplacementRelation] = []
    for index, relation_value in enumerate(relation_values):
        relation = _obj(relation_value, f"{label}.relation[{index}]")
        _keys(relation, {"source_run_id", "replacement_run_id"}, label)
        relations.append(
            ReplacementRelation(
                _id(relation["source_run_id"], "source_run_id"),
                _id(relation["replacement_run_id"], "replacement_run_id"),
            )
        )
    if name == "infra_replacement":
        if (
            len(instances) != 2
            or tuple(item.run_role for item in instances) != ("source", "replacement")
            or tuple(item.attempt for item in instances) != (1, 2)
            or tuple(item.closure_disposition for item in instances)
            != ("excluded", "included")
            or len(relations) != 1
            or relations[0].source_run_id != instances[0].run_id
            or relations[0].replacement_run_id != instances[1].run_id
        ):
            raise _fail(f"{label} replacement relation is invalid")
    elif len(instances) != 1 or relations:
        raise _fail(f"{label} must have one unpaired Run")
    return OutcomeDescriptor(name, instances, tuple(relations))


def _slot(
    slot_id: str,
    value: object,
    *,
    expected_generation: str,
) -> SlotContract:
    _id(slot_id, "slot_id")
    raw = _obj(value, f"slot {slot_id}")
    _keys(
        raw,
        {
            "slot_ordinal",
            "task_id",
            "slot_kind",
            "channel_mode",
            "mutation_id",
            "primary_run_id",
            "eligible_outcome",
            "outcomes",
        },
        f"slot {slot_id}",
    )
    ordinal = raw["slot_ordinal"]
    if type(ordinal) is not int or ordinal < 1:
        raise _fail(f"slot {slot_id} ordinal is invalid")
    task_id = raw["task_id"]
    if not isinstance(task_id, str) or _TASK.fullmatch(task_id) is None:
        raise _fail(f"slot {slot_id} task is invalid")
    kind = raw["slot_kind"]
    if kind == "business":
        expected_outcomes = {
            "normal_complete",
            "capture_failure",
            "candidate_execution_failure",
            "infra_invalid_source",
            "infra_replacement",
        }
        if expected_generation == "ghb-calibration-v2-g10":
            expected_outcomes.add("channel_capture_failure")
        eligible = "normal_complete"
        if raw["channel_mode"] not in {"rpc", "broker"} or raw["mutation_id"] is not None:
            raise _fail(f"slot {slot_id} business discriminator is invalid")
    elif kind == "mutation":
        expected_outcomes = {
            "mutation_complete",
            "infra_invalid_source",
            "infra_replacement",
        }
        eligible = "mutation_complete"
        if raw["channel_mode"] is not None:
            raise _fail(f"slot {slot_id} mutation channel is forbidden")
        _id(raw["mutation_id"], f"slot {slot_id}.mutation_id")
    else:
        raise _fail(f"slot {slot_id} kind is invalid")
    primary = _id(raw["primary_run_id"], f"slot {slot_id}.primary_run_id")
    if primary != f"phase1a-{ordinal:04d}":
        raise _fail(f"slot {slot_id} Run ID contradicts its ordinal")
    outcomes_value = _obj(raw["outcomes"], f"slot {slot_id}.outcomes")
    if set(outcomes_value) != expected_outcomes or raw["eligible_outcome"] != eligible:
        raise _fail(f"slot {slot_id} outcome union is invalid")
    outcomes = {
        name: _outcome(name, item, f"slot {slot_id}.outcomes.{name}")
        for name, item in outcomes_value.items()
    }
    for name, descriptor in outcomes.items():
        expected_ids = (
            (primary, primary + "-replacement")
            if name == "infra_replacement"
            else (primary,)
        )
        if tuple(item.run_id for item in descriptor.run_instances) != expected_ids:
            raise _fail(f"slot {slot_id} contains a caller-shaped Run ID")
    return SlotContract(
        slot_id=slot_id,
        slot_ordinal=ordinal,
        task_id=task_id,
        slot_kind=str(kind),
        channel_mode=(
            None if raw["channel_mode"] is None else str(raw["channel_mode"])
        ),
        mutation_id=(
            None if raw["mutation_id"] is None else str(raw["mutation_id"])
        ),
        primary_run_id=primary,
        eligible_outcome=eligible,
        outcomes=MappingProxyType(outcomes),
    )


def parse_run_artifact_contract(
    value: object,
    *,
    expected_generation: str,
) -> RunArtifactContract:
    raw = _obj(value, "B RunArtifactContract")
    _keys(
        raw,
        {
            "record_type",
            "schema_version",
            "generation",
            "fixed_entry_ids",
            "slots",
            "contract_digest",
        },
        "B RunArtifactContract",
    )
    if (
        _GENERATION.fullmatch(expected_generation) is None
        or raw["record_type"] != "run_artifact_contract"
        or raw["schema_version"] != 1
        or raw["generation"] != expected_generation
    ):
        raise _fail("B RunArtifactContract identity is invalid")
    declared_digest = raw["contract_digest"]
    body = {key: item for key, item in raw.items() if key != "contract_digest"}
    if (
        not isinstance(declared_digest, str)
        or _DIGEST.fullmatch(declared_digest) is None
        or digest_value(body) != declared_digest
    ):
        raise _fail("B RunArtifactContract digest mismatch")
    fixed = raw["fixed_entry_ids"]
    if (
        not isinstance(fixed, list)
        or fixed != sorted(fixed)
        or len(fixed) != len(set(fixed))
        or tuple(fixed) != fixed_entry_ids(expected_generation)
    ):
        raise _fail("B fixed entry IDs are invalid")
    slots_value = _obj(raw["slots"], "B RunArtifactContract.slots")
    if not slots_value:
        raise _fail("B RunArtifactContract has no slots")
    slots = {
        slot_id: _slot(
            slot_id,
            item,
            expected_generation=expected_generation,
        )
        for slot_id, item in slots_value.items()
    }
    if tuple(item.slot_ordinal for item in slots.values()) != tuple(
        range(1, len(slots) + 1)
    ):
        raise _fail("B slot ordinals are not contiguous")
    if len({item.primary_run_id for item in slots.values()}) != len(slots):
        raise _fail("B primary Run IDs are duplicated")
    return RunArtifactContract(
        expected_generation,
        tuple(fixed),
        MappingProxyType(slots),
        declared_digest,
    )


def expected_root_entry_ids(
    contract: RunArtifactContract,
    *,
    outcome_by_slot: Mapping[str, RunOutcome],
) -> frozenset[str]:
    if not isinstance(contract, RunArtifactContract):
        raise _fail("B requires its parsed RunArtifactContract")
    if not isinstance(outcome_by_slot, Mapping) or set(outcome_by_slot) != set(contract.slots):
        raise _fail("B outcomes do not cover the exact Slot set")
    entries = set(contract.fixed_entry_ids)
    for slot_id, slot in contract.slots.items():
        observed = outcome_by_slot[slot_id]
        if not isinstance(observed, RunOutcome):
            raise _fail(f"B slot {slot_id} outcome type is invalid")
        descriptor = slot.outcomes.get(observed.outcome_name)
        if descriptor is None:
            raise _fail(f"B slot {slot_id} outcome is forbidden")
        run_ids = tuple(item.run_id for item in descriptor.run_instances)
        fact_roles = frozenset(
            artifact.required_fact_role
            for instance in descriptor.run_instances
            for artifact in instance.artifacts.values()
        )
        if observed.observed_run_ids != run_ids or observed.observed_fact_roles != fact_roles:
            raise _fail(f"B slot {slot_id} facts or Run IDs drifted")
        for instance in descriptor.run_instances:
            entries.add(_reservation(instance.run_id))
            entries.update(
                _artifact(instance.run_id, artifact_id)
                for artifact_id in instance.artifacts
            )
            entries.add(_index(instance.run_id))
    return frozenset(entries)


def require_exact_root_entry_ids(
    contract: RunArtifactContract,
    *,
    outcome_by_slot: Mapping[str, RunOutcome],
    actual_entry_ids: object,
) -> frozenset[str]:
    if (
        not isinstance(actual_entry_ids, (set, frozenset))
        or any(not isinstance(item, str) or _ENTRY.fullmatch(item) is None for item in actual_entry_ids)
    ):
        raise _fail("B actual entry IDs are invalid")
    expected = expected_root_entry_ids(contract, outcome_by_slot=outcome_by_slot)
    if frozenset(actual_entry_ids) != expected:
        raise _fail("B actual Formal root is not the exact outcome set")
    return expected


def observed_outcomes_from_root_entry_ids(
    contract: RunArtifactContract,
    *,
    actual_entry_ids: object,
) -> Mapping[str, RunOutcome]:
    """Independently reconstruct B outcomes from held entry names."""

    if (
        not isinstance(contract, RunArtifactContract)
        or not isinstance(actual_entry_ids, (set, frozenset))
        or any(
            not isinstance(name, str) or _ENTRY.fullmatch(name) is None
            for name in actual_entry_ids
        )
    ):
        raise _fail("B held Formal entry IDs are invalid")
    actual = frozenset(actual_entry_ids)
    reconstructed: dict[str, RunOutcome] = {}
    complete = set(contract.fixed_entry_ids)
    for slot_id, slot in contract.slots.items():
        candidates: list[
            tuple[str, OutcomeDescriptor, frozenset[str]]
        ] = []
        possible: set[str] = set()
        for name, descriptor in slot.outcomes.items():
            entries = frozenset(
                entry
                for run in descriptor.run_instances
                for entry in (
                    _reservation(run.run_id),
                    *(
                        _artifact(run.run_id, artifact_id)
                        for artifact_id in run.artifacts
                    ),
                    _index(run.run_id),
                )
            )
            candidates.append((name, descriptor, entries))
            possible.update(entries)
        held = actual.intersection(possible)
        matches = [
            candidate
            for candidate in candidates
            if candidate[2] == held
        ]
        if len(matches) != 1:
            raise _fail(f"B slot {slot_id} outcome is not uniquely held")
        name, descriptor, entries = matches[0]
        complete.update(entries)
        reconstructed[slot_id] = RunOutcome(
            outcome_name=name,
            observed_fact_roles=frozenset(
                artifact.required_fact_role
                for run in descriptor.run_instances
                for artifact in run.artifacts.values()
            ),
            observed_run_ids=tuple(
                run.run_id for run in descriptor.run_instances
            ),
        )
    if frozenset(complete) != actual:
        raise _fail("B held Formal root contains a non-contract entry")
    return MappingProxyType(reconstructed)


def observed_outcomes_from_held_root(
    contract: RunArtifactContract,
    *,
    actual_entry_ids: object,
    held_runs: object,
    replacement_relations: object,
) -> Mapping[str, RunOutcome]:
    """Independently bind B's selected outcomes to held Run records."""

    reconstructed = observed_outcomes_from_root_entry_ids(
        contract,
        actual_entry_ids=actual_entry_ids,
    )
    require_exact_root_entry_ids(
        contract,
        outcome_by_slot=reconstructed,
        actual_entry_ids=actual_entry_ids,
    )
    if not isinstance(held_runs, Mapping):
        raise _fail("B held Run facts must be a mapping")
    expected: dict[str, dict[str, object]] = {}
    relations: set[tuple[str, str]] = set()
    for slot_id, slot in contract.slots.items():
        outcome = slot.outcomes[reconstructed[slot_id].outcome_name]
        for run in outcome.run_instances:
            if run.run_id in expected:
                raise _fail("B selected outcomes reuse a Run")
            expected[run.run_id] = {
                "task_id": slot.task_id,
                "attempt": run.attempt,
                "closure_disposition": run.closure_disposition,
                "artifact_fact_roles": {
                    artifact_id: requirement.required_fact_role
                    for artifact_id, requirement in run.artifacts.items()
                },
            }
        relations.update(
            (
                relation.source_run_id,
                relation.replacement_run_id,
            )
            for relation in outcome.replacement_relations
        )
    if (
        set(held_runs) != set(expected)
        or any(
            not isinstance(run_id, str)
            or _ID.fullmatch(run_id) is None
            or not isinstance(value, Mapping)
            or set(value)
            != {
                "task_id",
                "attempt",
                "closure_disposition",
                "artifact_fact_roles",
            }
            or not isinstance(value.get("artifact_fact_roles"), Mapping)
            or dict(value) != expected[run_id]
            for run_id, value in held_runs.items()
        )
    ):
        raise _fail("B held Run semantics do not equal the contract")
    if (
        not isinstance(replacement_relations, tuple)
        or any(
            not isinstance(pair, tuple)
            or len(pair) != 2
            or any(
                not isinstance(run_id, str)
                or _ID.fullmatch(run_id) is None
                for run_id in pair
            )
            for pair in replacement_relations
        )
        or replacement_relations
        != tuple(sorted(set(replacement_relations)))
        or replacement_relations != tuple(sorted(relations))
    ):
        raise _fail("B held replacement graph does not equal the contract")
    return reconstructed


def _artifact_map(items: Sequence[tuple[str, str]]) -> dict[str, object]:
    return {artifact_id: {"required_fact_role": role} for artifact_id, role in items}


def _run(
    role: str,
    run_id: str,
    attempt: int,
    disposition: str,
    artifacts: Sequence[tuple[str, str]],
) -> dict[str, object]:
    return {
        "run_role": role,
        "run_id": run_id,
        "attempt": attempt,
        "closure_disposition": disposition,
        "reservation": "required",
        "artifacts": _artifact_map(artifacts),
        "run_index": "required",
        "forbidden_artifact_ids": [],
    }


def _normal(
    generation: str,
    channel: str,
    broker_event_count: int,
    raw_case_required: bool,
) -> tuple[tuple[str, str], ...]:
    roles = ["process_exit_fact", "materialized_input_fact", "safe_snapshot_fact"]
    if channel == "broker":
        roles.append("broker_transport_fact")
    roles.extend("broker_event_fact" for _ in range(broker_event_count))
    roles.append("independent_oracle_result")
    result = [
        (f"raw-leaf-{index:04d}", role)
        for index, role in enumerate(roles, start=1)
    ]
    result.append(("evaluator-a-candidate", "evaluator_a_candidate"))
    if generation == "ghb-calibration-v2-g10" and raw_case_required:
        result.append(("raw-case-facts-v1", "raw_case_facts"))
    result.append(("trial-crosswalk", "crosswalk_decision"))
    return tuple(result)


def _mutation(
    vector_ids: Sequence[str],
    first_vector_ordinal: int,
) -> tuple[tuple[str, str], ...]:
    result: list[tuple[str, str]] = []
    for ordinal, vector_id in enumerate(
        vector_ids,
        start=first_vector_ordinal,
    ):
        vector_key = digest_value(
            {"vector_id": vector_id, "vector_ordinal": ordinal}
        )[7:31]
        result.extend(
            (
                (
                    f"mutation-{ordinal:03d}-input-{vector_key}",
                    f"mutation_input_{ordinal:03d}",
                ),
                (
                    f"mutation-{ordinal:03d}-rejection-{vector_key}",
                    f"mutation_rejection_fact_{ordinal:03d}",
                ),
            )
        )
    result.append(("trial-crosswalk", "crosswalk_decision"))
    return tuple(result)


def _forbidden(outcomes: Mapping[str, dict[str, object]]) -> dict[str, object]:
    all_by_run: dict[str, set[str]] = {}
    for descriptor in outcomes.values():
        for instance in descriptor["run_instances"]:
            all_by_run.setdefault(instance["run_id"], set()).update(instance["artifacts"])
    rebuilt: dict[str, object] = {}
    for name, descriptor in outcomes.items():
        instances = []
        for instance in descriptor["run_instances"]:
            selected = dict(instance)
            selected["forbidden_artifact_ids"] = sorted(
                all_by_run[instance["run_id"]] - set(instance["artifacts"])
            )
            instances.append(selected)
        rebuilt[name] = {
            "run_instances": instances,
            "replacement_relations": list(descriptor["replacement_relations"]),
        }
    return rebuilt


def build_run_artifact_contract_value(
    *,
    generation: str,
    slot_descriptors: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """B independently compiles the same data-only contract shape."""

    if _GENERATION.fullmatch(generation) is None:
        raise _fail("B generation is invalid")
    slots: dict[str, object] = {}
    mutation_vector_ordinal = 0
    for ordinal, descriptor_value in enumerate(slot_descriptors, start=1):
        descriptor = _obj(descriptor_value, "B slot descriptor")
        if descriptor.get("slot_ordinal") != ordinal:
            raise _fail("B slot descriptor ordinal drifted")
        slot_id = _id(descriptor.get("slot_id"), "B slot_id")
        task_id = descriptor.get("task_id")
        if not isinstance(task_id, str) or _TASK.fullmatch(task_id) is None:
            raise _fail("B slot descriptor task is invalid")
        primary = f"phase1a-{ordinal:04d}"
        replacement = primary + "-replacement"
        kind = descriptor.get("slot_kind")
        if kind == "business":
            channel = descriptor.get("channel_mode")
            if channel not in {"rpc", "broker"}:
                raise _fail("B business channel is invalid")
            broker_event_count = descriptor.get("broker_event_count")
            if (
                type(broker_event_count) is not int
                or broker_event_count < 0
                or broker_event_count > 3
            ):
                raise _fail("B business broker event count is invalid")
            normal = _normal(
                generation,
                str(channel),
                broker_event_count,
                (
                    descriptor.get("cohort")
                    in {"critical_adversarial", "global_m0_adversarial"}
                    or (
                        generation == "ghb-calibration-v2-g10"
                        and descriptor.get("task_id")
                        in {"K-O01", "K-O02", "K-C01"}
                    )
                ),
            )
            capture: list[tuple[str, str]] = [
                ("raw-leaf-0001", "process_exit_fact"),
                ("raw-leaf-0002", "materialized_input_fact"),
                ("workspace-observation-failure", "workspace_capture_failure_fact"),
            ]
            if generation == "ghb-calibration-v2-g10":
                capture.append(("raw-case-facts-v1", "raw_case_facts"))
            capture.append(("trial-crosswalk", "crosswalk_decision"))
            channel_capture: list[tuple[str, str]] = [
                ("raw-leaf-0001", "process_exit_fact"),
                ("raw-leaf-0002", "materialized_input_fact"),
                ("raw-leaf-0003", "safe_snapshot_fact"),
            ]
            if channel == "broker":
                channel_capture.append(
                    ("raw-leaf-0004", "broker_transport_fact")
                )
                channel_capture.extend(
                    (
                        f"raw-leaf-{ordinal:04d}",
                        "broker_event_fact",
                    )
                    for ordinal in range(
                        5,
                        5 + broker_event_count,
                    )
                )
            if generation == "ghb-calibration-v2-g10":
                channel_capture.append(
                    ("raw-case-facts-v1", "raw_case_facts")
                )
            channel_capture.append(("trial-crosswalk", "crosswalk_decision"))
            failed = (
                ("raw-leaf-0001", "process_exit_fact"),
                ("trial-crosswalk", "crosswalk_decision"),
            )
            invalid_source = (
                ("infra-invalid-source", "infra_invalid_source_fact"),
                ("trial-crosswalk", "crosswalk_decision"),
            )
            business_outcomes = {
                    "normal_complete": {
                        "run_instances": [_run("primary", primary, 1, "included", normal)],
                        "replacement_relations": [],
                    },
                    "capture_failure": {
                        "run_instances": [_run("primary", primary, 1, "included", capture)],
                        "replacement_relations": [],
                    },
                    "candidate_execution_failure": {
                        "run_instances": [_run("primary", primary, 1, "included", failed)],
                        "replacement_relations": [],
                    },
                    "infra_invalid_source": {
                        "run_instances": [
                            _run(
                                "source",
                                primary,
                                1,
                                "excluded",
                                invalid_source,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "infra_replacement": {
                        "run_instances": [
                            _run(
                                "source",
                                primary,
                                1,
                                "excluded",
                                invalid_source,
                            ),
                            _run("replacement", replacement, 2, "included", normal),
                        ],
                        "replacement_relations": [
                            {
                                "source_run_id": primary,
                                "replacement_run_id": replacement,
                            }
                        ],
                    },
                }
            if generation == "ghb-calibration-v2-g10":
                business_outcomes["channel_capture_failure"] = {
                    "run_instances": [
                        _run(
                            "primary",
                            primary,
                            1,
                            "included",
                            channel_capture,
                        )
                    ],
                    "replacement_relations": [],
                }
            outcomes = _forbidden(business_outcomes)
            mutation_id = None
            eligible = "normal_complete"
        elif kind == "mutation":
            mutation_id = _id(descriptor.get("mutation_id"), "B mutation_id")
            vectors = descriptor.get("vector_ids")
            if not isinstance(vectors, (list, tuple)) or not vectors:
                raise _fail("B mutation vector IDs are invalid")
            complete = _mutation(vectors, mutation_vector_ordinal)
            mutation_vector_ordinal += len(vectors)
            invalid = (
                ("mutation-infra-source", "mutation_infra_source"),
                ("trial-crosswalk", "crosswalk_decision"),
            )
            outcomes = _forbidden(
                {
                    "mutation_complete": {
                        "run_instances": [_run("primary", primary, 1, "included", complete)],
                        "replacement_relations": [],
                    },
                    "infra_invalid_source": {
                        "run_instances": [_run("source", primary, 1, "excluded", invalid)],
                        "replacement_relations": [],
                    },
                    "infra_replacement": {
                        "run_instances": [
                            _run("source", primary, 1, "excluded", invalid),
                            _run("replacement", replacement, 2, "included", complete),
                        ],
                        "replacement_relations": [
                            {
                                "source_run_id": primary,
                                "replacement_run_id": replacement,
                            }
                        ],
                    },
                }
            )
            channel = None
            eligible = "mutation_complete"
        else:
            raise _fail("B slot descriptor kind is invalid")
        if slot_id in slots:
            raise _fail("B slot ID is duplicated")
        slots[slot_id] = {
            "slot_ordinal": ordinal,
            "task_id": task_id,
            "slot_kind": kind,
            "channel_mode": channel,
            "mutation_id": mutation_id,
            "primary_run_id": primary,
            "eligible_outcome": eligible,
            "outcomes": outcomes,
        }
    body: dict[str, object] = {
        "record_type": "run_artifact_contract",
        "schema_version": 1,
        "generation": generation,
        "fixed_entry_ids": list(fixed_entry_ids(generation)),
        "slots": slots,
    }
    value = {**body, "contract_digest": digest_value(body)}
    parse_run_artifact_contract(value, expected_generation=generation)
    return value


__all__ = (
    "ArtifactRequirement",
    "OutcomeDescriptor",
    "ReplacementRelation",
    "RunArtifactContract",
    "RunArtifactContractError",
    "RunInstance",
    "RunOutcome",
    "SlotContract",
    "build_run_artifact_contract_value",
    "expected_root_entry_ids",
    "fixed_entry_ids",
    "observed_outcomes_from_held_root",
    "observed_outcomes_from_root_entry_ids",
    "parse_run_artifact_contract",
    "require_exact_root_entry_ids",
)
