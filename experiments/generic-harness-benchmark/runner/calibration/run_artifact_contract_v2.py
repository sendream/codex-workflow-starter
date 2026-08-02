"""Generation-bound exact Formal root entry contracts for Producer A."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Sequence

from shared.canonical import digest_value


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_GENERATION = re.compile(r"^ghb-calibration-v2-g(?:9|10)$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_ENTRY_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,254}$")
_TASK_ID = re.compile(r"^K-[OC][0-9]{2}$")
_OUTCOMES = frozenset(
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
    """A declarative Run/Artifact contract is incomplete or inconsistent."""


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
            self.outcome_name not in _OUTCOMES
            or type(self.observed_fact_roles) is not frozenset
            or any(
                not isinstance(role, str) or not role
                for role in self.observed_fact_roles
            )
            or type(self.observed_run_ids) is not tuple
            or any(
                not isinstance(run_id, str)
                or _IDENTIFIER.fullmatch(run_id) is None
                for run_id in self.observed_run_ids
            )
        ):
            raise RunArtifactContractError("observed Run outcome is invalid")


def _fail(message: str) -> RunArtifactContractError:
    return RunArtifactContractError(message)


def _object(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(
        type(key) is not str for key in value
    ):
        raise _fail(f"{label} must be a string-keyed object")
    return value


def _exact(
    value: Mapping[str, object],
    fields: frozenset[str],
    label: str,
) -> None:
    if frozenset(value) != fields:
        raise _fail(f"{label} keys are not exact")


def _identifier(value: object, label: str) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise _fail(f"{label} is not a normalized identifier")
    return value


def _identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _reservation_name(run_id: str) -> str:
    return f"run--{_identifier_key(run_id)}--reservation.json"


def _artifact_name(run_id: str, artifact_id: str) -> str:
    return (
        f"run--{_identifier_key(run_id)}--artifact--"
        f"{_identifier_key(artifact_id)}.json"
    )


def _run_index_name(run_id: str) -> str:
    return f"run--{_identifier_key(run_id)}--index.json"


def _suite_name(generation: str) -> str:
    return f"suite--{_identifier_key(generation)}.json"


def _generation_name(generation: str) -> str:
    return f"generation--{_identifier_key(generation)}--index.json"


def fixed_entry_ids(generation: str) -> tuple[str, ...]:
    if _GENERATION.fullmatch(generation) is None:
        raise _fail("generation is invalid")
    return tuple(
        sorted(
            (
                "formal-root.lock",
                _generation_name(generation),
                _suite_name(generation),
            )
        )
    )


def _parse_artifacts(
    value: object,
    *,
    label: str,
) -> Mapping[str, ArtifactRequirement]:
    raw = _object(value, label)
    if not raw:
        raise _fail(f"{label} must not be empty")
    artifacts: dict[str, ArtifactRequirement] = {}
    for artifact_id, item in raw.items():
        _identifier(artifact_id, f"{label} artifact_id")
        descriptor = _object(item, f"{label}.{artifact_id}")
        _exact(
            descriptor,
            frozenset({"required_fact_role"}),
            f"{label}.{artifact_id}",
        )
        role = _identifier(
            descriptor["required_fact_role"],
            f"{label}.{artifact_id}.required_fact_role",
        )
        artifacts[artifact_id] = ArtifactRequirement(artifact_id, role)
    return MappingProxyType(artifacts)


def _parse_run_instance(
    value: object,
    *,
    label: str,
) -> RunInstance:
    raw = _object(value, label)
    _exact(
        raw,
        frozenset(
            {
                "run_role",
                "run_id",
                "attempt",
                "closure_disposition",
                "reservation",
                "artifacts",
                "run_index",
                "forbidden_artifact_ids",
            }
        ),
        label,
    )
    role = raw["run_role"]
    if role not in {"primary", "source", "replacement"}:
        raise _fail(f"{label}.run_role is invalid")
    run_id = _identifier(raw["run_id"], f"{label}.run_id")
    attempt = raw["attempt"]
    if type(attempt) is not int or attempt not in {1, 2}:
        raise _fail(f"{label}.attempt is invalid")
    disposition = raw["closure_disposition"]
    if disposition not in {"included", "excluded"}:
        raise _fail(f"{label}.closure_disposition is invalid")
    if raw["reservation"] != "required" or raw["run_index"] != "required":
        raise _fail(f"{label} reservation/index contract is invalid")
    artifacts = _parse_artifacts(raw["artifacts"], label=f"{label}.artifacts")
    forbidden = raw["forbidden_artifact_ids"]
    if (
        not isinstance(forbidden, list)
        or any(
            not isinstance(item, str)
            or _IDENTIFIER.fullmatch(item) is None
            for item in forbidden
        )
        or forbidden != sorted(forbidden)
        or len(forbidden) != len(set(forbidden))
        or set(forbidden) & set(artifacts)
    ):
        raise _fail(f"{label}.forbidden_artifact_ids is invalid")
    return RunInstance(
        run_role=str(role),
        run_id=run_id,
        attempt=attempt,
        closure_disposition=str(disposition),
        reservation="required",
        artifacts=artifacts,
        run_index="required",
        forbidden_artifact_ids=tuple(forbidden),
    )


def _parse_outcome(
    name: str,
    value: object,
    *,
    label: str,
) -> OutcomeDescriptor:
    if name not in _OUTCOMES:
        raise _fail(f"{label} outcome name is invalid")
    raw = _object(value, label)
    _exact(
        raw,
        frozenset({"run_instances", "replacement_relations"}),
        label,
    )
    instances_value = raw["run_instances"]
    if not isinstance(instances_value, list) or not instances_value:
        raise _fail(f"{label}.run_instances must not be empty")
    instances = tuple(
        _parse_run_instance(item, label=f"{label}.run_instances[{index}]")
        for index, item in enumerate(instances_value)
    )
    run_ids = tuple(instance.run_id for instance in instances)
    if len(run_ids) != len(set(run_ids)):
        raise _fail(f"{label} repeats a Run ID")
    relations_value = raw["replacement_relations"]
    if not isinstance(relations_value, list):
        raise _fail(f"{label}.replacement_relations must be an array")
    relations: list[ReplacementRelation] = []
    for index, item in enumerate(relations_value):
        relation = _object(item, f"{label}.replacement_relations[{index}]")
        _exact(
            relation,
            frozenset({"source_run_id", "replacement_run_id"}),
            f"{label}.replacement_relations[{index}]",
        )
        relations.append(
            ReplacementRelation(
                source_run_id=_identifier(
                    relation["source_run_id"],
                    "replacement source_run_id",
                ),
                replacement_run_id=_identifier(
                    relation["replacement_run_id"],
                    "replacement replacement_run_id",
                ),
            )
        )
    if name == "infra_replacement":
        if (
            len(instances) != 2
            or tuple(instance.run_role for instance in instances)
            != ("source", "replacement")
            or tuple(instance.attempt for instance in instances) != (1, 2)
            or tuple(instance.closure_disposition for instance in instances)
            != ("excluded", "included")
            or len(relations) != 1
            or relations[0].source_run_id != instances[0].run_id
            or relations[0].replacement_run_id != instances[1].run_id
        ):
            raise _fail(f"{label} replacement pair is invalid")
    elif len(instances) != 1 or relations:
        raise _fail(f"{label} must contain one unpaired Run")
    return OutcomeDescriptor(name, instances, tuple(relations))


def _parse_slot(
    slot_id: str,
    value: object,
    *,
    expected_generation: str,
) -> SlotContract:
    _identifier(slot_id, "slot_id")
    raw = _object(value, f"slot {slot_id}")
    _exact(
        raw,
        frozenset(
            {
                "slot_ordinal",
                "task_id",
                "slot_kind",
                "channel_mode",
                "mutation_id",
                "primary_run_id",
                "eligible_outcome",
                "outcomes",
            }
        ),
        f"slot {slot_id}",
    )
    ordinal = raw["slot_ordinal"]
    if type(ordinal) is not int or ordinal < 1:
        raise _fail(f"slot {slot_id} ordinal is invalid")
    task_id = raw["task_id"]
    if not isinstance(task_id, str) or _TASK_ID.fullmatch(task_id) is None:
        raise _fail(f"slot {slot_id} task_id is invalid")
    kind = raw["slot_kind"]
    channel = raw["channel_mode"]
    mutation_id = raw["mutation_id"]
    if kind == "business":
        if channel not in {"rpc", "broker"} or mutation_id is not None:
            raise _fail(f"slot {slot_id} business discriminator is invalid")
        expected_outcomes = {
            "normal_complete",
            "capture_failure",
            "candidate_execution_failure",
            "infra_invalid_source",
            "infra_replacement",
        }
        if expected_generation == "ghb-calibration-v2-g10":
            expected_outcomes.add("channel_capture_failure")
        expected_eligible = "normal_complete"
    elif kind == "mutation":
        if (
            channel is not None
            or not isinstance(mutation_id, str)
            or _IDENTIFIER.fullmatch(mutation_id) is None
        ):
            raise _fail(f"slot {slot_id} mutation discriminator is invalid")
        expected_outcomes = {
            "mutation_complete",
            "infra_invalid_source",
            "infra_replacement",
        }
        expected_eligible = "mutation_complete"
    else:
        raise _fail(f"slot {slot_id} kind is invalid")
    primary = _identifier(raw["primary_run_id"], "primary_run_id")
    if primary != f"phase1a-{ordinal:04d}":
        raise _fail(f"slot {slot_id} primary Run ID contradicts its ordinal")
    eligible = raw["eligible_outcome"]
    outcomes_value = _object(raw["outcomes"], f"slot {slot_id}.outcomes")
    if set(outcomes_value) != expected_outcomes or eligible != expected_eligible:
        raise _fail(f"slot {slot_id} outcome union is invalid")
    outcomes = {
        name: _parse_outcome(
            name,
            item,
            label=f"slot {slot_id}.outcomes.{name}",
        )
        for name, item in outcomes_value.items()
    }
    allowed_ids = {primary, primary + "-replacement"}
    if any(
        instance.run_id not in allowed_ids
        for outcome in outcomes.values()
        for instance in outcome.run_instances
    ):
        raise _fail(f"slot {slot_id} contains a non-Authority Run ID")
    for name, outcome in outcomes.items():
        if name == "infra_replacement":
            if tuple(instance.run_id for instance in outcome.run_instances) != (
                primary,
                primary + "-replacement",
            ):
                raise _fail(f"slot {slot_id} replacement Run IDs drifted")
        elif outcome.run_instances[0].run_id != primary:
            raise _fail(f"slot {slot_id} primary Run ID drifted")
    return SlotContract(
        slot_id=slot_id,
        slot_ordinal=ordinal,
        task_id=task_id,
        slot_kind=str(kind),
        channel_mode=None if channel is None else str(channel),
        mutation_id=None if mutation_id is None else str(mutation_id),
        primary_run_id=primary,
        eligible_outcome=str(eligible),
        outcomes=MappingProxyType(outcomes),
    )


def parse_run_artifact_contract(
    value: object,
    *,
    expected_generation: str,
) -> RunArtifactContract:
    raw = _object(value, "RunArtifactContract")
    _exact(
        raw,
        frozenset(
            {
                "record_type",
                "schema_version",
                "generation",
                "fixed_entry_ids",
                "slots",
                "contract_digest",
            }
        ),
        "RunArtifactContract",
    )
    if (
        raw["record_type"] != "run_artifact_contract"
        or raw["schema_version"] != 1
        or raw["generation"] != expected_generation
        or not isinstance(expected_generation, str)
        or _GENERATION.fullmatch(expected_generation) is None
    ):
        raise _fail("RunArtifactContract identity is invalid")
    digest = raw["contract_digest"]
    if not isinstance(digest, str) or _DIGEST.fullmatch(digest) is None:
        raise _fail("RunArtifactContract digest is invalid")
    body = {key: item for key, item in raw.items() if key != "contract_digest"}
    if digest_value(body) != digest:
        raise _fail("RunArtifactContract digest mismatch")
    fixed = raw["fixed_entry_ids"]
    if (
        not isinstance(fixed, list)
        or any(
            not isinstance(item, str)
            or _ENTRY_NAME.fullmatch(item) is None
            for item in fixed
        )
        or fixed != sorted(fixed)
        or len(fixed) != len(set(fixed))
        or tuple(fixed) != fixed_entry_ids(expected_generation)
    ):
        raise _fail("RunArtifactContract fixed entry IDs are invalid")
    slots_value = _object(raw["slots"], "RunArtifactContract.slots")
    if not slots_value:
        raise _fail("RunArtifactContract slots must not be empty")
    slots = {
        slot_id: _parse_slot(
            slot_id,
            item,
            expected_generation=expected_generation,
        )
        for slot_id, item in slots_value.items()
    }
    ordinals = tuple(slot.slot_ordinal for slot in slots.values())
    if ordinals != tuple(range(1, len(slots) + 1)):
        raise _fail("RunArtifactContract slot ordinals are not contiguous")
    primary_ids = tuple(slot.primary_run_id for slot in slots.values())
    if len(primary_ids) != len(set(primary_ids)):
        raise _fail("RunArtifactContract primary Run IDs are duplicated")
    return RunArtifactContract(
        generation=expected_generation,
        fixed_entry_ids=tuple(fixed),
        slots=MappingProxyType(slots),
        contract_digest=digest,
    )


def expected_root_entry_ids(
    contract: RunArtifactContract,
    *,
    outcome_by_slot: Mapping[str, RunOutcome],
) -> frozenset[str]:
    if not isinstance(contract, RunArtifactContract):
        raise _fail("contract must be a parsed RunArtifactContract")
    if not isinstance(outcome_by_slot, Mapping) or set(outcome_by_slot) != set(
        contract.slots
    ):
        raise _fail("observed outcomes must cover every exact Slot")
    entries = set(contract.fixed_entry_ids)
    for slot_id, slot in contract.slots.items():
        observed = outcome_by_slot[slot_id]
        if not isinstance(observed, RunOutcome):
            raise _fail(f"slot {slot_id} outcome is not a RunOutcome")
        descriptor = slot.outcomes.get(observed.outcome_name)
        if descriptor is None:
            raise _fail(f"slot {slot_id} outcome is not permitted")
        expected_run_ids = tuple(
            instance.run_id for instance in descriptor.run_instances
        )
        required_roles = frozenset(
            artifact.required_fact_role
            for instance in descriptor.run_instances
            for artifact in instance.artifacts.values()
        )
        if (
            observed.observed_run_ids != expected_run_ids
            or observed.observed_fact_roles != required_roles
        ):
            raise _fail(f"slot {slot_id} observed facts or Run IDs drifted")
        for instance in descriptor.run_instances:
            entries.add(_reservation_name(instance.run_id))
            entries.update(
                _artifact_name(instance.run_id, artifact_id)
                for artifact_id in instance.artifacts
            )
            entries.add(_run_index_name(instance.run_id))
    return frozenset(entries)


def require_exact_root_entry_ids(
    contract: RunArtifactContract,
    *,
    outcome_by_slot: Mapping[str, RunOutcome],
    actual_entry_ids: object,
) -> frozenset[str]:
    if (
        not isinstance(actual_entry_ids, (set, frozenset))
        or any(
            not isinstance(item, str)
            or _ENTRY_NAME.fullmatch(item) is None
            for item in actual_entry_ids
        )
    ):
        raise _fail("actual Formal root entry IDs are invalid")
    expected = expected_root_entry_ids(
        contract,
        outcome_by_slot=outcome_by_slot,
    )
    if frozenset(actual_entry_ids) != expected:
        raise _fail("actual Formal root entry IDs do not equal the contract")
    return expected


def observed_outcomes_from_root_entry_ids(
    contract: RunArtifactContract,
    *,
    actual_entry_ids: object,
) -> Mapping[str, RunOutcome]:
    """Derive each observed outcome solely from held Formal entry names."""

    if (
        not isinstance(contract, RunArtifactContract)
        or not isinstance(actual_entry_ids, (set, frozenset))
        or any(
            not isinstance(item, str)
            or _ENTRY_NAME.fullmatch(item) is None
            for item in actual_entry_ids
        )
    ):
        raise _fail("observed Formal root entry IDs are invalid")
    actual = frozenset(actual_entry_ids)
    selected_entries = set(contract.fixed_entry_ids)
    observed: dict[str, RunOutcome] = {}
    for slot_id, slot in contract.slots.items():
        by_outcome: dict[str, frozenset[str]] = {}
        universe: set[str] = set()
        for outcome_name, descriptor in slot.outcomes.items():
            entries: set[str] = set()
            for instance in descriptor.run_instances:
                entries.add(_reservation_name(instance.run_id))
                entries.update(
                    _artifact_name(instance.run_id, artifact_id)
                    for artifact_id in instance.artifacts
                )
                entries.add(_run_index_name(instance.run_id))
            frozen = frozenset(entries)
            by_outcome[outcome_name] = frozen
            universe.update(frozen)
        held = actual & universe
        matches = [
            name
            for name, entries in by_outcome.items()
            if entries == held
        ]
        if len(matches) != 1:
            raise _fail(f"slot {slot_id} held outcome is not unique")
        outcome_name = matches[0]
        descriptor = slot.outcomes[outcome_name]
        selected_entries.update(by_outcome[outcome_name])
        observed[slot_id] = RunOutcome(
            outcome_name=outcome_name,
            observed_fact_roles=frozenset(
                artifact.required_fact_role
                for instance in descriptor.run_instances
                for artifact in instance.artifacts.values()
            ),
            observed_run_ids=tuple(
                instance.run_id for instance in descriptor.run_instances
            ),
        )
    if frozenset(selected_entries) != actual:
        raise _fail("held Formal root contains entries outside the contract")
    return MappingProxyType(observed)


def observed_outcomes_from_held_root(
    contract: RunArtifactContract,
    *,
    actual_entry_ids: object,
    held_runs: object,
    replacement_relations: object,
) -> Mapping[str, RunOutcome]:
    """Bind the selected outcomes to parsed, held Formal Run semantics."""

    outcomes = observed_outcomes_from_root_entry_ids(
        contract,
        actual_entry_ids=actual_entry_ids,
    )
    require_exact_root_entry_ids(
        contract,
        outcome_by_slot=outcomes,
        actual_entry_ids=actual_entry_ids,
    )
    if (
        not isinstance(held_runs, Mapping)
        or any(
            not isinstance(run_id, str)
            or _IDENTIFIER.fullmatch(run_id) is None
            or not isinstance(value, Mapping)
            for run_id, value in held_runs.items()
        )
    ):
        raise _fail("held Formal Run facts are invalid")
    expected_runs: dict[
        str,
        tuple[str, int, str, dict[str, str]],
    ] = {}
    expected_relations: list[tuple[str, str]] = []
    for slot_id, slot in contract.slots.items():
        descriptor = slot.outcomes[outcomes[slot_id].outcome_name]
        for instance in descriptor.run_instances:
            if instance.run_id in expected_runs:
                raise _fail("selected outcomes repeat a Run ID")
            expected_runs[instance.run_id] = (
                slot.task_id,
                instance.attempt,
                instance.closure_disposition,
                {
                    artifact_id: artifact.required_fact_role
                    for artifact_id, artifact in instance.artifacts.items()
                },
            )
        expected_relations.extend(
            (
                relation.source_run_id,
                relation.replacement_run_id,
            )
            for relation in descriptor.replacement_relations
        )
    if set(held_runs) != set(expected_runs):
        raise _fail("held Formal Run set does not equal the contract")
    required_fields = {
        "task_id",
        "attempt",
        "closure_disposition",
        "artifact_fact_roles",
    }
    for run_id, expected in expected_runs.items():
        value = held_runs[run_id]
        assert isinstance(value, Mapping)
        if set(value) != required_fields:
            raise _fail(f"held Run {run_id} facts are not exact")
        artifact_roles = value["artifact_fact_roles"]
        if (
            not isinstance(artifact_roles, Mapping)
            or any(
                not isinstance(artifact_id, str)
                or _IDENTIFIER.fullmatch(artifact_id) is None
                or not isinstance(fact_role, str)
                or _IDENTIFIER.fullmatch(fact_role) is None
                for artifact_id, fact_role in artifact_roles.items()
            )
            or dict(artifact_roles) != expected[3]
            or value["task_id"] != expected[0]
            or value["attempt"] != expected[1]
            or value["closure_disposition"] != expected[2]
        ):
            raise _fail(f"held Run {run_id} semantics drifted")
    if (
        not isinstance(replacement_relations, tuple)
        or any(
            not isinstance(item, tuple)
            or len(item) != 2
            or any(
                not isinstance(run_id, str)
                or _IDENTIFIER.fullmatch(run_id) is None
                for run_id in item
            )
            for item in replacement_relations
        )
        or replacement_relations
        != tuple(sorted(set(replacement_relations)))
        or replacement_relations
        != tuple(sorted(expected_relations))
    ):
        raise _fail("held replacement relations do not equal the contract")
    return outcomes


def _artifact_map(items: Sequence[tuple[str, str]]) -> dict[str, object]:
    return {
        artifact_id: {"required_fact_role": role}
        for artifact_id, role in items
    }


def _instance(
    *,
    run_role: str,
    run_id: str,
    attempt: int,
    disposition: str,
    artifacts: Sequence[tuple[str, str]],
) -> dict[str, object]:
    return {
        "run_role": run_role,
        "run_id": run_id,
        "attempt": attempt,
        "closure_disposition": disposition,
        "reservation": "required",
        "artifacts": _artifact_map(artifacts),
        "run_index": "required",
        "forbidden_artifact_ids": [],
    }


def _business_normal_artifacts(
    *,
    generation: str,
    channel_mode: str,
    broker_event_count: int,
    raw_case_required: bool,
) -> tuple[tuple[str, str], ...]:
    raw_roles = [
        "process_exit_fact",
        "materialized_input_fact",
        "safe_snapshot_fact",
    ]
    if channel_mode == "broker":
        raw_roles.append("broker_transport_fact")
    raw_roles.extend("broker_event_fact" for _ in range(broker_event_count))
    raw_roles.append("independent_oracle_result")
    artifacts = [
        (f"raw-leaf-{index:04d}", role)
        for index, role in enumerate(raw_roles, start=1)
    ]
    artifacts.append(("evaluator-a-candidate", "evaluator_a_candidate"))
    if generation == "ghb-calibration-v2-g10" and raw_case_required:
        artifacts.append(("raw-case-facts-v1", "raw_case_facts"))
    artifacts.append(("trial-crosswalk", "crosswalk_decision"))
    return tuple(artifacts)


def _mutation_artifacts(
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


def _with_forbidden(
    outcomes: Mapping[str, dict[str, object]],
) -> dict[str, dict[str, object]]:
    by_run: dict[str, set[str]] = {}
    for outcome in outcomes.values():
        for instance in outcome["run_instances"]:
            by_run.setdefault(instance["run_id"], set()).update(
                instance["artifacts"]
            )
    result: dict[str, dict[str, object]] = {}
    for name, outcome in outcomes.items():
        copied_instances: list[dict[str, object]] = []
        for instance in outcome["run_instances"]:
            copied = dict(instance)
            copied["forbidden_artifact_ids"] = sorted(
                by_run[instance["run_id"]] - set(instance["artifacts"])
            )
            copied_instances.append(copied)
        result[name] = {
            "run_instances": copied_instances,
            "replacement_relations": list(
                outcome["replacement_relations"]
            ),
        }
    return result


def build_run_artifact_contract_value(
    *,
    generation: str,
    slot_descriptors: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Compile canonical declarative Slot data into the exact contract."""

    if _GENERATION.fullmatch(generation) is None:
        raise _fail("generation is invalid")
    slots: dict[str, object] = {}
    mutation_vector_ordinal = 0
    for expected_ordinal, raw_descriptor in enumerate(
        slot_descriptors,
        start=1,
    ):
        descriptor = _object(raw_descriptor, "slot descriptor")
        slot_id = _identifier(descriptor.get("slot_id"), "slot_id")
        task_id = descriptor.get("task_id")
        if not isinstance(task_id, str) or _TASK_ID.fullmatch(task_id) is None:
            raise _fail("slot descriptor task_id is invalid")
        ordinal = descriptor.get("slot_ordinal")
        if ordinal != expected_ordinal:
            raise _fail("slot descriptor ordinal is not contiguous")
        kind = descriptor.get("slot_kind")
        primary = f"phase1a-{ordinal:04d}"
        replacement = primary + "-replacement"
        if kind == "business":
            channel = descriptor.get("channel_mode")
            if channel not in {"rpc", "broker"}:
                raise _fail("business slot channel is invalid")
            broker_event_count = descriptor.get("broker_event_count")
            if (
                type(broker_event_count) is not int
                or broker_event_count < 0
                or broker_event_count > 3
            ):
                raise _fail("business slot broker event count is invalid")
            normal = _business_normal_artifacts(
                generation=generation,
                channel_mode=str(channel),
                broker_event_count=broker_event_count,
                raw_case_required=(
                    descriptor.get("cohort")
                    in {"critical_adversarial", "global_m0_adversarial"}
                    or (
                        generation == "ghb-calibration-v2-g10"
                        and descriptor.get("task_id")
                        in {"K-O01", "K-O02", "K-C01"}
                    )
                ),
            )
            capture = [
                ("raw-leaf-0001", "process_exit_fact"),
                ("raw-leaf-0002", "materialized_input_fact"),
                (
                    "workspace-observation-failure",
                    "workspace_capture_failure_fact",
                ),
            ]
            if generation == "ghb-calibration-v2-g10":
                capture.append(("raw-case-facts-v1", "raw_case_facts"))
            capture.append(("trial-crosswalk", "crosswalk_decision"))
            channel_capture = [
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
            candidate = (
                ("raw-leaf-0001", "process_exit_fact"),
                ("trial-crosswalk", "crosswalk_decision"),
            )
            invalid_source = (
                ("infra-invalid-source", "infra_invalid_source_fact"),
                ("trial-crosswalk", "crosswalk_decision"),
            )
            business_outcomes = {
                    "normal_complete": {
                        "run_instances": [
                            _instance(
                                run_role="primary",
                                run_id=primary,
                                attempt=1,
                                disposition="included",
                                artifacts=normal,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "capture_failure": {
                        "run_instances": [
                            _instance(
                                run_role="primary",
                                run_id=primary,
                                attempt=1,
                                disposition="included",
                                artifacts=capture,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "candidate_execution_failure": {
                        "run_instances": [
                            _instance(
                                run_role="primary",
                                run_id=primary,
                                attempt=1,
                                disposition="included",
                                artifacts=candidate,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "infra_invalid_source": {
                        "run_instances": [
                            _instance(
                                run_role="source",
                                run_id=primary,
                                attempt=1,
                                disposition="excluded",
                                artifacts=invalid_source,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "infra_replacement": {
                        "run_instances": [
                            _instance(
                                run_role="source",
                                run_id=primary,
                                attempt=1,
                                disposition="excluded",
                                artifacts=invalid_source,
                            ),
                            _instance(
                                run_role="replacement",
                                run_id=replacement,
                                attempt=2,
                                disposition="included",
                                artifacts=normal,
                            ),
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
                        _instance(
                            run_role="primary",
                            run_id=primary,
                            attempt=1,
                            disposition="included",
                            artifacts=channel_capture,
                        )
                    ],
                    "replacement_relations": [],
                }
            outcomes = _with_forbidden(business_outcomes)
            mutation_id = None
            eligible = "normal_complete"
        elif kind == "mutation":
            mutation_id = _identifier(
                descriptor.get("mutation_id"),
                "mutation_id",
            )
            vectors = descriptor.get("vector_ids")
            if (
                not isinstance(vectors, (list, tuple))
                or not vectors
                or any(
                    not isinstance(item, str)
                    or _IDENTIFIER.fullmatch(item) is None
                    for item in vectors
                )
            ):
                raise _fail("mutation vector IDs are invalid")
            complete = _mutation_artifacts(
                vectors,
                mutation_vector_ordinal,
            )
            mutation_vector_ordinal += len(vectors)
            invalid = (
                ("mutation-infra-source", "mutation_infra_source"),
                ("trial-crosswalk", "crosswalk_decision"),
            )
            outcomes = _with_forbidden(
                {
                    "mutation_complete": {
                        "run_instances": [
                            _instance(
                                run_role="primary",
                                run_id=primary,
                                attempt=1,
                                disposition="included",
                                artifacts=complete,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "infra_invalid_source": {
                        "run_instances": [
                            _instance(
                                run_role="source",
                                run_id=primary,
                                attempt=1,
                                disposition="excluded",
                                artifacts=invalid,
                            )
                        ],
                        "replacement_relations": [],
                    },
                    "infra_replacement": {
                        "run_instances": [
                            _instance(
                                run_role="source",
                                run_id=primary,
                                attempt=1,
                                disposition="excluded",
                                artifacts=invalid,
                            ),
                            _instance(
                                run_role="replacement",
                                run_id=replacement,
                                attempt=2,
                                disposition="included",
                                artifacts=complete,
                            ),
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
            raise _fail("slot descriptor kind is invalid")
        if slot_id in slots:
            raise _fail("slot descriptor ID is duplicated")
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
