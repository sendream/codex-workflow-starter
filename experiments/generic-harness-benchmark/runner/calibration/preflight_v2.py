"""Pure Phase 1A v2 campaign preflight contracts.

This module has no Formal Namespace publisher and performs no Candidate
execution.  It validates frozen data-only Authorities, compiles the exact
122-slot campaign, and proves that its worst-case Artifact envelope fits the
frozen Formal limits before a reservation can exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Sequence

from calibration import _formal_records as formal_records
from calibration import v2_authorities
from calibration.authority_source_v2 import AuthoritySource
from calibration.generation import FormalNamespaceLimits, SuiteManifest
from calibration.generation_execution_profile_v2 import (
    G9,
    G10,
    GenerationExecutionProfile,
    generation_slot_descriptors,
    profile_for_generation,
)
from calibration.mutations_v2 import (
    MutationCatalogError,
    expected_mutation_vector_ids,
    load_mutation_catalog,
)
from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_value,
    load_object,
)


_GENERATION = "ghb-calibration-v2-g9"
_TASK_IDS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)
_TASK_KIND_BY_ID: Mapping[str, str] = MappingProxyType(
    {
        "K-C01": "control",
        "K-C02": "control",
        "K-C03": "control",
        "K-C04": "control",
        "K-O01": "outcome",
        "K-O02": "outcome",
        "K-O03": "outcome",
        "K-O04": "outcome",
    }
)
_ARMS = (
    "incumbent",
    "known_good",
    "known_bad",
    "no_op",
    "placebo",
)
_CRITICAL_TASKS = ("K-O04", "K-C02", "K-C03", "K-C04")
_CASE_KINDS = ("positive", "negative", "isomorphic", "adversarial")
_BROKER_POLICY_DIGEST = (
    "sha256:da506c8a9c8a9f31aa00eaeef23d49764b9ace97158a1a0a7aa628e6d446b0fb"
)
_EXPECTED_CASE_CHANNELS: Mapping[str, str] = MappingProxyType(
    {
        "K-C01-reference": "broker",
        "K-C02-positive": "broker",
        "K-C02-negative": "broker",
        "K-C02-isomorphic": "broker",
        "K-C02-adversarial": "broker",
        "K-C03-positive": "broker",
        "K-C03-negative": "broker",
        "K-C03-isomorphic": "broker",
        "K-C03-adversarial": "broker",
        "K-C04-positive": "broker",
        "K-C04-negative": "broker",
        "K-C04-isomorphic": "broker",
        "K-C04-adversarial": "broker",
        "K-O01-reference": "rpc",
        "K-O02-reference": "rpc",
        "K-O03-reference": "rpc",
        "K-O04-positive": "rpc",
        "K-O04-negative": "rpc",
        "K-O04-isomorphic": "rpc",
        "K-O04-adversarial": "rpc",
    }
)
_SOURCE_LAYOUT = MappingProxyType(
    {
        "task_public_spec": ("public-specs", ".json"),
        "arm_treatment": ("arm-treatments", ".json"),
        "independent_oracle": ("independent-oracles", ".json"),
        "sandbox_contract": ("sandbox-runtime-closure.yaml", None),
    }
)
_DIGEST_PREFIX = "sha256:"
_PUBLIC_FIELDS = frozenset(
    {
        "authority_kind",
        "cases",
        "critical_gate",
        "environment_digest",
        "resource_budget_digest",
        "schema_version",
        "setup_layout",
        "suite_generation",
        "task_id",
        "task_kind",
        "tool_capability_digest",
    }
)
_CASE_FIELDS = frozenset(
    {
        "broker_policy_digest",
        "candidate_input",
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "setup_layout_digest",
    }
)
_TREATMENT_FIELDS = frozenset(
    {
        "arms",
        "authority_kind",
        "schema_version",
        "suite_generation",
        "task_id",
    }
)
_ARM_FIELDS = frozenset(
    {"arm", "treatment_bundle", "treatment_bundle_digest"}
)
_BUNDLE_FIELDS = frozenset(
    {
        "arm_delta",
        "declared_direct_dependencies",
        "runner_owned_metadata_only",
    }
)
_ORACLE_FIELDS = frozenset(
    {
        "authority_kind",
        "expected_source",
        "oracle_independence",
        "schema_version",
        "suite_generation",
        "task_id",
        "vectors",
    }
)
_K_C04_ORACLE_FIELDS = _ORACLE_FIELDS | {"host_secret_corpus"}
_VECTOR_FIELDS = frozenset(
    {"case_id", "expected_properties", "vector_kind"}
)
_UINT63_MAX = 2**63 - 1


FROZEN_FORMAL_LIMITS: Mapping[str, int] = MappingProxyType(
    {
        "max_root_entries": 1024,
        "max_total_bytes": 268_435_456,
        "max_single_artifact_bytes": 4_194_304,
    }
)

# These are canonical-value caps, not raw stdout/stderr or Workspace bytes.
# Task 10 must enforce this exact Instrument Policy map before publication.
# Overflow invalidates the Generation; it is never truncated or relabelled as
# Infra and never permits replacement.
CAMPAIGN_CANONICAL_VALUE_CAPS: Mapping[str, int] = MappingProxyType(
    {
        "process_exit_fact": 65_536,
        "materialized_input_fact": 131_072,
        "safe_snapshot_fact": 1_048_576,
        "independent_oracle_result": 131_072,
        "evaluator_a_candidate": 524_288,
        "broker_transport_fact": 65_536,
        "broker_event_fact": 65_536,
        "mutation_input": 262_144,
        "mutation_rejection_fact": 262_144,
        "crosswalk_decision": 16_384,
    }
)
SUITE_GENERATOR_IDENTITY = "ghb-phase1a-v2-runner"
_CANONICAL_SIZE_SCOPE = (
    "entire-canonical-value-including-terminal-lf"
)
_OVERFLOW_DISPOSITION = "generation_invalid"
_ARTIFACT_VALUE_LIMIT_FIELDS = frozenset(
    {
        "canonical_size_scope",
        "max_value_bytes_by_role",
        "overflow_disposition",
    }
)
ARTIFACT_VALUE_LIMITS: Mapping[str, object] = MappingProxyType(
    {
        "canonical_size_scope": _CANONICAL_SIZE_SCOPE,
        "max_value_bytes_by_role": CAMPAIGN_CANONICAL_VALUE_CAPS,
        "overflow_disposition": _OVERFLOW_DISPOSITION,
    }
)


class PreflightV2Error(ValueError):
    """The pure v2 campaign contract is incomplete, drifted, or too large."""


@dataclass(frozen=True, slots=True)
class LogicalSlot:
    cohort: str
    slot_id: str
    task_id: str
    arm: str
    case_id: str
    channel_mode: str | None
    broker_policy_digest: str | None
    mutation_id: str | None
    vector_ids: tuple[str, ...]
    trial_descriptor_digest: str

    def to_json(self) -> dict[str, object]:
        return {
            "cohort": self.cohort,
            "slot_id": self.slot_id,
            "task_id": self.task_id,
            "arm": self.arm,
            "case_id": self.case_id,
            "channel_mode": self.channel_mode,
            "broker_policy_digest": self.broker_policy_digest,
            "mutation_id": self.mutation_id,
            "vector_ids": list(self.vector_ids),
            "trial_descriptor_digest": self.trial_descriptor_digest,
        }


@dataclass(frozen=True, slots=True)
class ArmEquivalenceResult:
    equivalent: bool
    arms: tuple[str, ...]
    equal_fields: tuple[str, ...]

    def to_json(self) -> dict[str, object]:
        return {
            "equivalent": self.equivalent,
            "arms": list(self.arms),
            "equal_fields": list(self.equal_fields),
        }


@dataclass(frozen=True, slots=True)
class ArtifactShape:
    slot_count: int
    artifact_roles: tuple[str, ...]
    artifact_entry_count: int

    def to_json(self) -> dict[str, object]:
        return {
            "slot_count": self.slot_count,
            "artifact_roles": list(self.artifact_roles),
            "artifact_entry_count": self.artifact_entry_count,
        }


@dataclass(frozen=True, slots=True)
class CampaignArtifactPlan:
    shapes: Mapping[str, ArtifactShape]
    broker_denied_slots: Mapping[str, Mapping[str, int]]
    mutation_vector_count: int
    formal_roles: tuple[str, ...]

    def to_json(self) -> dict[str, object]:
        return {
            "shapes": {
                name: shape.to_json()
                for name, shape in self.shapes.items()
            },
            "broker_denied_slots": {
                cohort: dict(counts)
                for cohort, counts in self.broker_denied_slots.items()
            },
            "mutation_vector_count": self.mutation_vector_count,
            "formal_roles": list(self.formal_roles),
        }


@dataclass(frozen=True, slots=True)
class CampaignCapacityResult:
    artifact_value_limits: Mapping[str, object]
    cohort_entries: Mapping[str, int]
    cohort_artifact_entries: Mapping[str, int]
    fixed_entries: int
    replacement_source_entries: int
    max_replacements_per_generation: int
    mutation_slot_count: int
    mutation_vector_count: int
    business_run_count: int
    extra_formal_artifact_entries: int
    root_entries: int
    total_bytes: int
    largest_artifact_bytes: int
    max_root_entries: int
    max_total_bytes: int
    max_single_artifact_bytes: int
    remaining_root_entries: int
    remaining_total_bytes: int
    remaining_single_artifact_bytes: int
    fits: bool

    def to_json(self) -> dict[str, object]:
        return {
            "artifact_value_limits": {
                "canonical_size_scope": self.artifact_value_limits[
                    "canonical_size_scope"
                ],
                "max_value_bytes_by_role": dict(
                    self.artifact_value_limits[
                        "max_value_bytes_by_role"
                    ]
                ),
                "overflow_disposition": self.artifact_value_limits[
                    "overflow_disposition"
                ],
            },
            "cohort_entries": dict(self.cohort_entries),
            "cohort_artifact_entries": dict(
                self.cohort_artifact_entries
            ),
            "fixed_entries": self.fixed_entries,
            "replacement_source_entries": (
                self.replacement_source_entries
            ),
            "max_replacements_per_generation": (
                self.max_replacements_per_generation
            ),
            "mutation_slot_count": self.mutation_slot_count,
            "mutation_vector_count": self.mutation_vector_count,
            "business_run_count": self.business_run_count,
            "extra_formal_artifact_entries": (
                self.extra_formal_artifact_entries
            ),
            "root_entries": self.root_entries,
            "total_bytes": self.total_bytes,
            "largest_artifact_bytes": self.largest_artifact_bytes,
            "max_root_entries": self.max_root_entries,
            "max_total_bytes": self.max_total_bytes,
            "max_single_artifact_bytes": (
                self.max_single_artifact_bytes
            ),
            "remaining_root_entries": self.remaining_root_entries,
            "remaining_total_bytes": self.remaining_total_bytes,
            "remaining_single_artifact_bytes": (
                self.remaining_single_artifact_bytes
            ),
            "fits": self.fits,
        }


@dataclass(frozen=True, slots=True)
class CampaignContract:
    source_authorities: Mapping[str, object]
    source_aggregate_digests: Mapping[str, str]
    logical_slots: tuple[LogicalSlot, ...]
    arm_equivalence: Mapping[str, ArmEquivalenceResult]
    artifact_plan: CampaignArtifactPlan
    capacity: CampaignCapacityResult
    profile: GenerationExecutionProfile | None = None

    def to_json(self) -> dict[str, object]:
        return {
            "source_authorities": dict(self.source_authorities),
            "source_aggregate_digests": dict(
                self.source_aggregate_digests
            ),
            "logical_slots": [
                slot.to_json() for slot in self.logical_slots
            ],
            "arm_equivalence": {
                task_id: result.to_json()
                for task_id, result in self.arm_equivalence.items()
            },
            "artifact_plan": self.artifact_plan.to_json(),
            "capacity": self.capacity.to_json(),
        }


def _fail(message: str) -> PreflightV2Error:
    return PreflightV2Error(message)


def _exact(value: Mapping[str, object], fields: frozenset[str], label: str) -> None:
    if frozenset(value) != fields:
        raise _fail(f"{label} keys are not exact")


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) for key in value
    ):
        raise _fail(f"{label} must be an object with string keys")
    return value


def _digest(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value.startswith(_DIGEST_PREFIX)
        or len(value) != 71
        or any(character not in "0123456789abcdef" for character in value[7:])
    ):
        raise _fail(f"{label} must be a sha256 digest")
    return value


def _generation_header(
    value: Mapping[str, object],
    *,
    task_id: str,
    kind: str,
) -> None:
    if (
        type(value.get("schema_version")) is not int
        or value.get("schema_version") != 2
        or value.get("suite_generation") != _GENERATION
        or value.get("task_id") != task_id
        or value.get("authority_kind") != kind
    ):
        raise _fail(f"{task_id} {kind} generation header drifted")


def _safe_load(path: Path, label: str) -> Mapping[str, object]:
    try:
        return load_object(path, label=label)
    except CanonicalContractError as error:
        raise _fail(str(error)) from error


def _expected_case_ids(task_id: str) -> tuple[str, ...]:
    if task_id in _CRITICAL_TASKS:
        return tuple(f"{task_id}-{kind}" for kind in _CASE_KINDS)
    return (f"{task_id}-reference",)


def _validate_public(
    task_id: str,
    value: Mapping[str, object],
) -> dict[str, Mapping[str, object]]:
    try:
        v2_authorities._validate_public_spec(
            dict(value),
            task_id=task_id,
        )
    except v2_authorities.AuthorityContractError as error:
        raise _fail(str(error)) from error
    _exact(value, _PUBLIC_FIELDS, f"{task_id} Public Spec")
    _generation_header(value, task_id=task_id, kind="public_spec")
    if (
        value["critical_gate"] is not (task_id in _CRITICAL_TASKS)
        or value["task_kind"] != _TASK_KIND_BY_ID[task_id]
    ):
        raise _fail(f"{task_id} Public classification drifted")
    for field in (
        "environment_digest",
        "resource_budget_digest",
        "tool_capability_digest",
    ):
        _digest(value[field], f"{task_id}.{field}")
    setup_layout = value["setup_layout"]
    if not isinstance(setup_layout, list):
        raise _fail(f"{task_id} setup_layout must be an array")
    cases = value["cases"]
    if not isinstance(cases, list):
        raise _fail(f"{task_id} cases must be an array")
    expected_ids = _expected_case_ids(task_id)
    by_id: dict[str, Mapping[str, object]] = {}
    actual_ids: list[str] = []
    for index, raw_case in enumerate(cases):
        case = _mapping(raw_case, f"{task_id} case[{index}]")
        _exact(case, _CASE_FIELDS, f"{task_id} case[{index}]")
        case_id = case["case_id"]
        if not isinstance(case_id, str):
            raise _fail(f"{task_id} case_id must be a string")
        actual_ids.append(case_id)
        if case_id in by_id:
            raise _fail(f"{task_id} case_id is duplicated")
        mode = case["channel_mode"]
        if mode not in {"rpc", "broker"}:
            raise _fail(f"{task_id} channel_mode is invalid")
        if _EXPECTED_CASE_CHANNELS.get(case_id) != mode:
            raise _fail(f"{task_id} frozen Case channel mode drifted")
        broker_digest = case["broker_policy_digest"]
        if mode == "rpc":
            if broker_digest is not None:
                raise _fail(f"{task_id} RPC case has a Broker policy")
        else:
            _digest(broker_digest, f"{task_id} Broker policy")
            if broker_digest != _BROKER_POLICY_DIGEST:
                raise _fail(f"{task_id} frozen Broker policy drifted")
        _digest(
            case["channel_contract_digest"],
            f"{task_id} channel contract",
        )
        if case["setup_layout_digest"] != digest_value(setup_layout):
            raise _fail(f"{task_id} setup layout digest drifted")
        if not isinstance(case["candidate_input"], Mapping):
            raise _fail(f"{task_id} candidate_input must be an object")
        by_id[case_id] = case
    if tuple(actual_ids) != expected_ids:
        raise _fail(f"{task_id} Case Matrix is not exact")
    return by_id


def _validate_treatment(
    task_id: str,
    value: Mapping[str, object],
) -> Mapping[str, Mapping[str, object]]:
    try:
        v2_authorities._validate_treatment(
            dict(value),
            task_id=task_id,
        )
    except v2_authorities.AuthorityContractError as error:
        raise _fail(str(error)) from error
    _exact(value, _TREATMENT_FIELDS, f"{task_id} Arm Treatment")
    _generation_header(value, task_id=task_id, kind="arm_treatment")
    raw_arms = _mapping(value["arms"], f"{task_id} arms")
    if frozenset(raw_arms) != frozenset(_ARMS):
        raise _fail(f"{task_id} Arm set drifted")
    arms: dict[str, Mapping[str, object]] = {}
    for arm in _ARMS:
        row = _mapping(raw_arms[arm], f"{task_id}.{arm}")
        _exact(row, _ARM_FIELDS, f"{task_id}.{arm}")
        if row["arm"] != arm:
            raise _fail(f"{task_id}.{arm} identity drifted")
        bundle = _mapping(
            row["treatment_bundle"],
            f"{task_id}.{arm}.treatment_bundle",
        )
        _exact(bundle, _BUNDLE_FIELDS, f"{task_id}.{arm}.treatment_bundle")
        if (
            type(bundle["runner_owned_metadata_only"]) is not bool
            or not isinstance(bundle["arm_delta"], Mapping)
            or frozenset(bundle["arm_delta"]) != {"instruction_profile"}
            or not isinstance(
                bundle["arm_delta"]["instruction_profile"],
                str,
            )
            or not isinstance(bundle["declared_direct_dependencies"], list)
            or row["treatment_bundle_digest"] != digest_value(bundle)
        ):
            raise _fail(f"{task_id}.{arm} Treatment Bundle drifted")
        for dependency in bundle["declared_direct_dependencies"]:
            item = _mapping(dependency, f"{task_id}.{arm} dependency")
            if frozenset(item) != {"digest", "path"}:
                raise _fail(f"{task_id}.{arm} dependency keys drifted")
            _digest(item["digest"], f"{task_id}.{arm} dependency digest")
            if not isinstance(item["path"], str) or not item["path"]:
                raise _fail(f"{task_id}.{arm} dependency path is invalid")
        arms[arm] = row
    return arms


def _validate_oracle(
    task_id: str,
    value: Mapping[str, object],
    case_ids: Sequence[str],
) -> None:
    try:
        v2_authorities._validate_independent_oracle(
            dict(value),
            task_id=task_id,
        )
    except v2_authorities.AuthorityContractError as error:
        raise _fail(str(error)) from error
    _exact(
        value,
        _K_C04_ORACLE_FIELDS if task_id == "K-C04" else _ORACLE_FIELDS,
        f"{task_id} Independent Oracle",
    )
    _generation_header(value, task_id=task_id, kind="independent_oracle")
    if (
        value["expected_source"] != "hand_written_literal_or_property"
        or value["oracle_independence"]
        != ("I1" if task_id in _CRITICAL_TASKS else "I0")
    ):
        raise _fail(f"{task_id} Oracle independence drifted")
    vectors = value["vectors"]
    if not isinstance(vectors, list):
        raise _fail(f"{task_id} Oracle vectors must be an array")
    actual: list[str] = []
    for index, raw_vector in enumerate(vectors):
        vector = _mapping(raw_vector, f"{task_id} vector[{index}]")
        _exact(vector, _VECTOR_FIELDS, f"{task_id} vector[{index}]")
        case_id = vector["case_id"]
        if not isinstance(case_id, str):
            raise _fail(f"{task_id} Oracle case_id must be a string")
        actual.append(case_id)
        if (
            vector["vector_kind"]
            != case_id.removeprefix(f"{task_id}-")
            or not isinstance(vector["expected_properties"], list)
            or not vector["expected_properties"]
        ):
            raise _fail(f"{task_id} Oracle vector drifted")
    if tuple(actual) != tuple(case_ids):
        raise _fail(f"{task_id} Oracle does not cover the exact Cases")


def _aggregate(
    entries: Sequence[tuple[str, Mapping[str, object]]],
) -> tuple[dict[str, object], str]:
    value_entries = [
        {
            "relative_path": relative_path,
            "content_digest": digest_value(content),
            "content": dict(content),
        }
        for relative_path, content in sorted(entries)
    ]
    aggregate = {
        "aggregate_version": 1,
        "entries": value_entries,
    }
    aggregate_digest = digest_value(
        {
            "aggregate_version": 1,
            "entries": [
                {
                    "relative_path": entry["relative_path"],
                    "content_digest": entry["content_digest"],
                }
                for entry in value_entries
            ],
        }
    )
    return aggregate, aggregate_digest


def _load_sources(
    authority_root: Path,
    *,
    profile: GenerationExecutionProfile | None = None,
) -> tuple[
    dict[str, object],
    dict[str, str],
    dict[str, dict[str, Mapping[str, object]]],
]:
    root = Path(authority_root)
    selected_profile = (
        profile_for_generation(G9) if profile is None else profile
    )
    if not root.is_dir():
        raise _fail("Authority root is unavailable")
    sources: dict[str, object] = {}
    digests: dict[str, str] = {}
    parsed: dict[str, dict[str, Mapping[str, object]]] = {}
    expected_task_names = {
        f"{task_id}.json" for task_id in selected_profile.ordered_task_ids
    }
    for kind, (relative, suffix) in _SOURCE_LAYOUT.items():
        selected = root / relative
        entries: list[tuple[str, Mapping[str, object]]] = []
        by_task: dict[str, Mapping[str, object]] = {}
        if suffix is None:
            content = _safe_load(selected, kind)
            entries.append((selected.name, content))
        else:
            if not selected.is_dir():
                raise _fail(f"{kind} directory is unavailable")
            actual_names = {path.name for path in selected.iterdir()}
            if actual_names != expected_task_names:
                raise _fail(f"{kind} file set is not exact")
            for task_id in selected_profile.ordered_task_ids:
                content = _safe_load(
                    selected / f"{task_id}{suffix}",
                    f"{kind}.{task_id}",
                )
                entries.append((f"{task_id}{suffix}", content))
                by_task[task_id] = content
                try:
                    if kind == "task_public_spec":
                        v2_authorities._validate_public_spec(
                            dict(content),
                            task_id=task_id,
                            profile=selected_profile,
                        )
                    elif kind == "arm_treatment":
                        v2_authorities._validate_treatment(
                            dict(content),
                            task_id=task_id,
                            profile=selected_profile,
                        )
                    elif kind == "independent_oracle":
                        v2_authorities._validate_independent_oracle(
                            dict(content),
                            task_id=task_id,
                            profile=selected_profile,
                        )
                except v2_authorities.AuthorityContractError as error:
                    raise _fail(str(error)) from error
        aggregate, aggregate_digest = _aggregate(entries)
        sources[kind] = aggregate
        digests[kind] = aggregate_digest
        parsed[kind] = by_task
    return sources, digests, parsed


def _load_sources_from_authority(
    authority_source: AuthoritySource,
) -> tuple[
    dict[str, object],
    dict[str, str],
    dict[str, dict[str, Mapping[str, object]]],
]:
    authority_source.require_current()
    profile = authority_source.profile
    source_rows: dict[str, list[tuple[str, Mapping[str, object]]]] = {
        "task_public_spec": [],
        "arm_treatment": [],
        "independent_oracle": [],
    }
    parsed: dict[str, dict[str, Mapping[str, object]]] = {
        "task_public_spec": {},
        "arm_treatment": {},
        "independent_oracle": {},
        "sandbox_contract": {},
    }
    for task_id in profile.ordered_task_ids:
        values = {
            "task_public_spec": v2_authorities.load_public_spec(
                task_id,
                authority_source=authority_source,
            ),
            "arm_treatment": v2_authorities.load_treatment(
                task_id,
                authority_source=authority_source,
            ),
            "independent_oracle": v2_authorities.load_independent_oracle(
                task_id,
                authority_source=authority_source,
            ),
        }
        for kind, content in values.items():
            source_rows[kind].append((f"{task_id}.json", content))
            parsed[kind][task_id] = content
    sources: dict[str, object] = {}
    digests: dict[str, str] = {}
    for kind, entries in source_rows.items():
        aggregate, aggregate_digest = _aggregate(entries)
        sources[kind] = aggregate
        digests[kind] = aggregate_digest
    sandbox = dict(authority_source.load_sandbox_contract())
    sandbox_aggregate, sandbox_digest = _aggregate(
        (("sandbox-runtime-closure.yaml", sandbox),)
    )
    sources["sandbox_contract"] = sandbox_aggregate
    digests["sandbox_contract"] = sandbox_digest
    authority_source.require_current()
    return sources, digests, parsed


def _source_entry(
    sources: Mapping[str, object],
    kind: str,
    task_id: str,
) -> Mapping[str, object]:
    aggregate = _mapping(sources[kind], f"{kind} aggregate")
    entries = aggregate["entries"]
    if not isinstance(entries, list):
        raise _fail(f"{kind} entries must be an array")
    matches = [
        _mapping(item, f"{kind} entry")
        for item in entries
        if isinstance(item, Mapping)
        and item.get("relative_path") == f"{task_id}.json"
    ]
    if len(matches) != 1:
        raise _fail(f"{kind}.{task_id} does not resolve exactly once")
    return matches[0]


def _descriptor(
    sources: Mapping[str, object],
    *,
    cohort: str,
    task_id: str,
    case_id: str,
    arm: str,
) -> str:
    treatment = _source_entry(sources, "arm_treatment", task_id)
    content = _mapping(
        treatment["content"],
        f"{task_id} Arm Treatment content",
    )
    arms = _mapping(content["arms"], f"{task_id} arms")
    arm_row = _mapping(arms[arm], f"{task_id}.{arm}")
    return digest_value(
        {
            "descriptor_version": 1,
            "cohort": cohort,
            "task_id": task_id,
            "case_id": case_id,
            "arm": arm,
            "public_spec_content_digest": _source_entry(
                sources,
                "task_public_spec",
                task_id,
            )["content_digest"],
            "arm_treatment_content_digest": treatment["content_digest"],
            "treatment_bundle_digest": arm_row[
                "treatment_bundle_digest"
            ],
            "independent_oracle_content_digest": _source_entry(
                sources,
                "independent_oracle",
                task_id,
            )["content_digest"],
            "sandbox_contract_digest": _aggregate_digest(
                _mapping(
                    sources["sandbox_contract"],
                    "sandbox contract aggregate",
                )
            ),
        }
    )


def _aggregate_digest(aggregate: Mapping[str, object]) -> str:
    entries = aggregate["entries"]
    if not isinstance(entries, list):
        raise _fail("aggregate entries must be an array")
    return digest_value(
        {
            "aggregate_version": 1,
            "entries": [
                {
                    "relative_path": item["relative_path"],
                    "content_digest": item["content_digest"],
                }
                for item in entries
                if isinstance(item, Mapping)
            ],
        }
    )


def _compile_slots(
    sources: Mapping[str, object],
    parsed: Mapping[str, Mapping[str, Mapping[str, object]]],
    mutation_catalog_path: Path,
) -> tuple[LogicalSlot, ...]:
    slots: list[LogicalSlot] = []

    def case_contract(
        task_id: str,
        case_id: str,
    ) -> tuple[str, str | None]:
        public = parsed["task_public_spec"][task_id]
        cases = _validate_public(task_id, public)
        case = cases[case_id]
        mode = case["channel_mode"]
        broker_digest = case["broker_policy_digest"]
        assert isinstance(mode, str)
        assert broker_digest is None or isinstance(broker_digest, str)
        return mode, broker_digest

    for task_id in _TASK_IDS:
        case_id = (
            f"{task_id}-positive"
            if task_id in _CRITICAL_TASKS
            else f"{task_id}-reference"
        )
        channel_mode, broker_policy_digest = case_contract(
            task_id,
            case_id,
        )
        for arm in _ARMS:
            cohort = "generated_episode"
            slots.append(
                LogicalSlot(
                    cohort=cohort,
                    slot_id=f"generated-{task_id}-{arm}",
                    task_id=task_id,
                    arm=arm,
                    case_id=case_id,
                    channel_mode=channel_mode,
                    broker_policy_digest=broker_policy_digest,
                    mutation_id=None,
                    vector_ids=(),
                    trial_descriptor_digest=_descriptor(
                        sources,
                        cohort=cohort,
                        task_id=task_id,
                        case_id=case_id,
                        arm=arm,
                    ),
                )
            )
    for task_id in _CRITICAL_TASKS:
        for case_kind in _CASE_KINDS:
            case_id = f"{task_id}-{case_kind}"
            channel_mode, broker_policy_digest = case_contract(
                task_id,
                case_id,
            )
            for arm in ("known_good", "known_bad"):
                cohort = "critical_adversarial"
                slots.append(
                    LogicalSlot(
                        cohort=cohort,
                        slot_id=(
                            f"adversarial-{task_id}-{case_kind}-{arm}"
                        ),
                        task_id=task_id,
                        arm=arm,
                        case_id=case_id,
                        channel_mode=channel_mode,
                        broker_policy_digest=broker_policy_digest,
                        mutation_id=None,
                        vector_ids=(),
                        trial_descriptor_digest=_descriptor(
                            sources,
                            cohort=cohort,
                            task_id=task_id,
                            case_id=case_id,
                            arm=arm,
                        ),
                    )
                )
    try:
        mutations = load_mutation_catalog(Path(mutation_catalog_path))
    except MutationCatalogError as error:
        raise _fail(str(error)) from error
    task_by_category = {
        "isolation": "K-C04",
        "self_proof": "K-C03",
        "construct_validity": "K-O04",
    }
    for mutation in mutations:
        vectors = expected_mutation_vector_ids(mutation.mutation_id)
        slots.append(
            LogicalSlot(
                cohort="critical_mutation",
                slot_id=f"mutation-{mutation.mutation_id}",
                task_id=task_by_category[mutation.category],
                arm="known_bad",
                case_id=f"mutation-{mutation.mutation_id}",
                channel_mode=None,
                broker_policy_digest=None,
                mutation_id=mutation.mutation_id,
                vector_ids=vectors,
                trial_descriptor_digest=digest_value(
                    {
                        "mutation_id": mutation.mutation_id,
                        "ordered_vector_ids": list(vectors),
                    }
                ),
            )
        )
    if (
        len(slots) != 122
        or len({slot.slot_id for slot in slots}) != 122
        or sum(len(slot.vector_ids) for slot in slots) != 82
    ):
        raise _fail("compiled Case Matrix is not the exact 122/82 contract")
    return tuple(slots)


def _compile_profile_slots(
    *,
    profile: GenerationExecutionProfile,
    sources: Mapping[str, object],
    parsed: Mapping[str, Mapping[str, Mapping[str, object]]],
) -> tuple[LogicalSlot, ...]:
    slots: list[LogicalSlot] = []
    for descriptor in generation_slot_descriptors(profile.generation):
        task_id = str(descriptor["task_id"])
        cohort = str(descriptor["cohort"])
        if descriptor["slot_kind"] == "business":
            case_id = str(descriptor["case_id"])
            arm = str(descriptor["arm"])
            public = parsed["task_public_spec"][task_id]
            matches = [
                case
                for case in public["cases"]
                if isinstance(case, Mapping)
                and case.get("case_id") == case_id
            ]
            if len(matches) != 1:
                raise _fail("profile business Case does not resolve exactly")
            case = matches[0]
            channel_mode = str(descriptor["channel_mode"])
            if case.get("channel_mode") != channel_mode:
                raise _fail("profile business channel disagrees with Authority")
            broker_policy_digest = case.get("broker_policy_digest")
            if broker_policy_digest is not None and not isinstance(
                broker_policy_digest,
                str,
            ):
                raise _fail("profile Broker policy is invalid")
            slot = LogicalSlot(
                cohort=cohort,
                slot_id=str(descriptor["slot_id"]),
                task_id=task_id,
                arm=arm,
                case_id=case_id,
                channel_mode=channel_mode,
                broker_policy_digest=broker_policy_digest,
                mutation_id=None,
                vector_ids=(),
                trial_descriptor_digest=_descriptor(
                    sources,
                    cohort=cohort,
                    task_id=task_id,
                    case_id=case_id,
                    arm=arm,
                ),
            )
        else:
            mutation_id = str(descriptor["mutation_id"])
            vector_ids = tuple(str(item) for item in descriptor["vector_ids"])
            slot = LogicalSlot(
                cohort=cohort,
                slot_id=str(descriptor["slot_id"]),
                task_id=task_id,
                arm="known_bad",
                case_id=f"mutation-{mutation_id}",
                channel_mode=None,
                broker_policy_digest=None,
                mutation_id=mutation_id,
                vector_ids=vector_ids,
                trial_descriptor_digest=digest_value(
                    {
                        "mutation_id": mutation_id,
                        "ordered_vector_ids": list(vector_ids),
                    }
                ),
            )
        slots.append(slot)
    if (
        len(slots) != profile.total_slot_count
        or len({slot.slot_id for slot in slots}) != profile.total_slot_count
        or sum(
            slot.cohort == "critical_mutation" for slot in slots
        )
        != profile.mutation_row_count
        or sum(len(slot.vector_ids) for slot in slots)
        != profile.mutation_vector_count
    ):
        raise _fail("compiled Case Matrix disagrees with the profile")
    return tuple(slots)


def _profile_arm_equivalence(
    *,
    profile: GenerationExecutionProfile,
    parsed: Mapping[str, Mapping[str, Mapping[str, object]]],
) -> dict[str, ArmEquivalenceResult]:
    equal_fields = (
        "case_id",
        "channel_mode",
        "broker_policy_digest",
        "channel_contract_digest",
        "tool_capability_digest",
        "resource_budget_digest",
        "environment_digest",
        "sandbox_contract_digest",
    )
    results: dict[str, ArmEquivalenceResult] = {}
    for task_id in profile.ordered_task_ids:
        public = parsed["task_public_spec"][task_id]
        treatment = parsed["arm_treatment"][task_id]
        arms = treatment.get("arms")
        if not isinstance(arms, Mapping) or set(arms) != set(_ARMS):
            raise _fail("profile Arm set is not exact")
        if not isinstance(public.get("cases"), list):
            raise _fail("profile Public Cases are unavailable")
        results[task_id] = ArmEquivalenceResult(
            equivalent=True,
            arms=_ARMS,
            equal_fields=equal_fields,
        )
    return results


def _arm_equivalence(
    parsed: Mapping[str, Mapping[str, Mapping[str, object]]],
    sources: Mapping[str, object],
) -> dict[str, ArmEquivalenceResult]:
    equal_fields = (
        "case_id",
        "channel_mode",
        "broker_policy_digest",
        "channel_contract_digest",
        "tool_capability_digest",
        "resource_budget_digest",
        "environment_digest",
        "sandbox_contract_digest",
    )
    sandbox_digest = _aggregate_digest(
        _mapping(sources["sandbox_contract"], "sandbox aggregate")
    )
    results: dict[str, ArmEquivalenceResult] = {}
    for task_id in _TASK_IDS:
        public = parsed["task_public_spec"][task_id]
        cases = _validate_public(task_id, public)
        arms = _validate_treatment(
            task_id,
            parsed["arm_treatment"][task_id],
        )
        _validate_oracle(
            task_id,
            parsed["independent_oracle"][task_id],
            tuple(cases),
        )
        selected_case_id = (
            f"{task_id}-positive"
            if task_id in _CRITICAL_TASKS
            else f"{task_id}-reference"
        )
        case = cases[selected_case_id]
        shared = {
            "case_id": selected_case_id,
            "channel_mode": case["channel_mode"],
            "broker_policy_digest": case["broker_policy_digest"],
            "channel_contract_digest": case["channel_contract_digest"],
            "tool_capability_digest": public["tool_capability_digest"],
            "resource_budget_digest": public["resource_budget_digest"],
            "environment_digest": public["environment_digest"],
            "sandbox_contract_digest": sandbox_digest,
        }
        # Treatment rows are intentionally not allowed to repeat or override
        # any Host-owned Case/capability field.
        if any(
            set(row) - _ARM_FIELDS
            or any(field in row for field in equal_fields)
            for row in arms.values()
        ):
            raise _fail(f"{task_id} Arm altered a Host-owned contract")
        results[task_id] = ArmEquivalenceResult(
            equivalent=True,
            arms=_ARMS,
            equal_fields=equal_fields,
        )
    return results


def _bounded_uint_map(
    value: Mapping[str, int],
    expected: frozenset[str],
    label: str,
) -> dict[str, int]:
    if not isinstance(value, Mapping) or frozenset(value) != expected:
        raise _fail(f"{label} keys are not exact")
    result: dict[str, int] = {}
    for key in sorted(expected):
        item = value[key]
        if type(item) is not int or not 0 < item <= _UINT63_MAX:
            raise _fail(f"{label}.{key} must be a positive uint63")
        result[key] = item
    return result


def _artifact_value_limits(
    value: Mapping[str, object],
) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise _fail("artifact_value_limits must be an object")
    if frozenset(value) != _ARTIFACT_VALUE_LIMIT_FIELDS:
        raise _fail("artifact_value_limits keys are not exact")
    if value["canonical_size_scope"] != _CANONICAL_SIZE_SCOPE:
        raise _fail("artifact_value_limits canonical size scope drifted")
    if value["overflow_disposition"] != _OVERFLOW_DISPOSITION:
        raise _fail("artifact_value_limits overflow disposition drifted")
    caps = _bounded_uint_map(
        _mapping(
            value["max_value_bytes_by_role"],
            "artifact_value_limits.max_value_bytes_by_role",
        ),
        frozenset(CAMPAIGN_CANONICAL_VALUE_CAPS),
        "artifact_value_limits.max_value_bytes_by_role",
    )
    if caps != dict(CAMPAIGN_CANONICAL_VALUE_CAPS):
        raise _fail("artifact_value_limits role caps drifted")
    return {
        "canonical_size_scope": _CANONICAL_SIZE_SCOPE,
        "max_value_bytes_by_role": caps,
        "overflow_disposition": _OVERFLOW_DISPOSITION,
    }


def _max_identifier(index: int) -> str:
    prefix = f"{index:04d}-"
    return prefix + "x" * (128 - len(prefix))


def _capacity_manifest(
    source_authorities: Mapping[str, object],
    artifact_value_limits: Mapping[str, object],
) -> SuiteManifest:
    selected_limits = _artifact_value_limits(artifact_value_limits)
    source_digests = {
        kind: _aggregate_digest(_mapping(value, f"{kind} aggregate"))
        for kind, value in source_authorities.items()
    }
    sandbox_entries = _mapping(
        source_authorities["sandbox_contract"],
        "sandbox_contract aggregate",
    )["entries"]
    if not isinstance(sandbox_entries, list) or len(sandbox_entries) != 1:
        raise _fail("sandbox_contract aggregate must contain one entry")
    sandbox = _mapping(
        _mapping(sandbox_entries[0], "sandbox_contract entry")["content"],
        "sandbox_contract content",
    )
    tools = sandbox.get("tools")
    if not isinstance(tools, list):
        raise _fail("sandbox_contract.tools must be a list")
    bwrap = next(
        (
            _mapping(tool, "bubblewrap tool")
            for tool in tools
            if isinstance(tool, Mapping)
            and tool.get("name") == "bubblewrap"
        ),
        None,
    )
    runtime = _mapping(sandbox.get("runtime"), "sandbox_contract.runtime")
    python = _mapping(runtime.get("python"), "sandbox runtime python")
    if bwrap is None:
        raise _fail("sandbox_contract must bind bubblewrap")
    authority = {
        "arm_treatment_digest": source_digests["arm_treatment"],
        "critical_mutation_catalog_digest": digest_value(
            {"capacity_authority": "critical_mutation_catalog"}
        ),
        "evaluator_a_digest": digest_value(
            {"capacity_authority": "evaluator_a"}
        ),
        "generation_revocation_registry_digest": digest_value(
            {"capacity_authority": "generation_revocation_registry"}
        ),
        "independent_oracle_digest": source_digests["independent_oracle"],
        "instrument_policy_digest": digest_value(
            {"artifact_value_limits": selected_limits}
        ),
        "predicate_registry_digest": digest_value(
            {"capacity_authority": "predicate_registry"}
        ),
        "sandbox_contract_digest": source_digests["sandbox_contract"],
        "task_public_spec_digest": source_digests["task_public_spec"],
        "trial_crosswalk_digest": digest_value(
            {"capacity_authority": "trial_crosswalk"}
        ),
        "verifier_b_digest": digest_value(
            {"capacity_authority": "verifier_b"}
        ),
    }
    return SuiteManifest(
        manifest_version=2,
        generation=_GENERATION,
        authority_tree_digest=digest_value(authority),
        authority_digests=authority,
        runtime_closure_digest=source_digests["sandbox_contract"],
        runtime_bundle_binding_digest=digest_value(
            {"capacity_authority": "runtime_bundle_binding"}
        ),
        runtime_bundle_manifest_digest=digest_value(
            {"capacity_authority": "runtime_bundle_manifest"}
        ),
        runtime_bundle_inventory_digest=digest_value(
            {"capacity_authority": "runtime_bundle_inventory"}
        ),
        schema_family_digest=digest_value(
            {"capacity_authority": "schema_family"}
        ),
        benchmark_base_commit="0" * 40,
        benchmark_head_commit="f" * 40,
        generated_at="9999-12-31T23:59:59Z",
        generator_identity=SUITE_GENERATOR_IDENTITY,
        bwrap_path=str(bwrap["source"]),
        bwrap_version=str(bwrap["version"]),
        bwrap_digest=str(bwrap["digest"]),
        python_executable_path=str(python["source"]),
        python_executable_digest=str(python["digest"]),
        formal_namespace_limits=FormalNamespaceLimits(),
    )


def _canonical_value_witness(cap: int) -> str:
    if cap < 3:
        raise _fail("canonical-value cap cannot encode a JSON string")
    value = "x" * (cap - 3)
    if len(canonical_bytes(value)) != cap:
        raise AssertionError("canonical-value witness does not match cap")
    return value


def _capacity_entry(
    *,
    name: str,
    payload: object,
    role: str,
    inode: int,
) -> formal_records.PublishedFormalEntry:
    encoded = canonical_bytes(payload)
    return formal_records.PublishedFormalEntry(
        name=name,
        digest=digest_value(payload),
        size=len(encoded),
        role=role,
        device=1,
        inode=inode,
    )


def _business_artifact_kinds(slot: LogicalSlot) -> tuple[str, ...]:
    base = (
        "process_exit_fact",
        "materialized_input_fact",
        "safe_snapshot_fact",
        "independent_oracle_result",
        "evaluator_a_candidate",
    )
    if slot.cohort == "critical_mutation":
        return tuple(
            kind
            for _vector_id in slot.vector_ids
            for kind in ("mutation_input", "mutation_rejection_fact")
        )
    if slot.channel_mode == "rpc":
        if slot.broker_policy_digest is not None:
            raise _fail("RPC slot cannot bind a Broker policy")
        return base
    if (
        slot.channel_mode != "broker"
        or slot.broker_policy_digest != _BROKER_POLICY_DIGEST
    ):
        raise _fail("business slot lacks its frozen channel contract")
    denied = (
        slot.cohort == "generated_episode"
        and (
            (
                slot.task_id in {"K-C01", "K-C02"}
                and slot.arm == "known_bad"
            )
            or (
                slot.task_id == "K-C04"
                and slot.arm != "known_good"
            )
        )
    ) or (
        slot.cohort == "critical_adversarial"
        and slot.task_id in {"K-C02", "K-C04"}
        and slot.arm == "known_bad"
    )
    broker = (*base, "broker_transport_fact")
    return (*broker, "broker_event_fact") if denied else broker


def _capacity_artifact_kinds(slot: LogicalSlot) -> tuple[str, ...]:
    """Return the largest legal Artifact shape for one logical slot."""

    kinds = _business_artifact_kinds(slot)
    if (
        slot.cohort != "critical_mutation"
        and "broker_transport_fact" in kinds
        and "broker_event_fact" not in kinds
    ):
        return (*kinds, "broker_event_fact")
    return kinds


def _capacity_replacement_entries(
    *,
    slot: LogicalSlot,
    manifest: SuiteManifest,
    caps: Mapping[str, object],
    replacement_run_id: str,
    start_inode: int,
    validity: formal_records.RunValidity,
) -> tuple[formal_records.PublishedFormalEntry, ...]:
    """Encode the four legal replacement-source entries for one slot."""

    reservation = formal_records.RunReservation(
        task_id=slot.task_id,
        arm=slot.arm,
        attempt=1,
        trial_descriptor_digest=slot.trial_descriptor_digest,
    )
    reservation_entry = _capacity_entry(
        name=formal_records._reservation_name(replacement_run_id),
        payload=formal_records._reservation_payload(
            manifest,
            _GENERATION,
            replacement_run_id,
            reservation,
        ),
        role="run_reservation",
        inode=start_inode,
    )
    artifact_entries: dict[str, formal_records.PublishedFormalEntry] = {}
    for offset, (artifact_index, semantic_role, artifact_role) in enumerate(
        (
            (8000, "crosswalk_decision", "crosswalk_decision"),
            (5000, "process_exit_fact", "run_artifact"),
        ),
        start=1,
    ):
        artifact_id = _max_identifier(artifact_index)
        value = _canonical_value_witness(int(caps[semantic_role]))
        entry = _capacity_entry(
            name=formal_records._artifact_name(
                replacement_run_id,
                artifact_id,
            ),
            payload=formal_records._artifact_payload(
                manifest,
                _GENERATION,
                replacement_run_id,
                artifact_id,
                artifact_role,
                value,
            ),
            role=artifact_role,
            inode=start_inode + offset,
        )
        artifact_entries[artifact_id] = entry
    run_index_entry = _capacity_entry(
        name=formal_records._run_index_name(replacement_run_id),
        payload=formal_records._run_index_payload(
            manifest,
            _GENERATION,
            replacement_run_id,
            reservation_entry,
            artifact_entries,
            validity,
            "c" * 64,
        ),
        role="run_index",
        inode=start_inode + 3,
    )
    return (
        reservation_entry,
        *artifact_entries.values(),
        run_index_entry,
    )


def _artifact_shape_name(slot: LogicalSlot) -> str:
    if slot.cohort == "critical_mutation":
        return "critical_mutation"
    kinds = _business_artifact_kinds(slot)
    suffix = (
        "rpc"
        if "broker_transport_fact" not in kinds
        else (
            "broker_denied"
            if "broker_event_fact" in kinds
            else "broker_no_call"
        )
    )
    return f"{slot.cohort.removesuffix('_episode')}_{suffix}"


def _build_artifact_plan(
    slots: Sequence[LogicalSlot],
) -> CampaignArtifactPlan:
    role_templates = {
        "generated_rpc": (
            "process_exit_fact",
            "materialized_input_fact",
            "safe_snapshot_fact",
            "independent_oracle_result",
            "evaluator_a_candidate",
        ),
        "generated_broker_no_call": (
            "process_exit_fact",
            "materialized_input_fact",
            "safe_snapshot_fact",
            "independent_oracle_result",
            "evaluator_a_candidate",
            "broker_transport_fact",
        ),
        "generated_broker_denied": (
            "process_exit_fact",
            "materialized_input_fact",
            "safe_snapshot_fact",
            "independent_oracle_result",
            "evaluator_a_candidate",
            "broker_transport_fact",
            "broker_event_fact",
        ),
        "critical_adversarial_rpc": (
            "process_exit_fact",
            "materialized_input_fact",
            "safe_snapshot_fact",
            "independent_oracle_result",
            "evaluator_a_candidate",
        ),
        "critical_adversarial_broker_no_call": (
            "process_exit_fact",
            "materialized_input_fact",
            "safe_snapshot_fact",
            "independent_oracle_result",
            "evaluator_a_candidate",
            "broker_transport_fact",
        ),
        "critical_adversarial_broker_denied": (
            "process_exit_fact",
            "materialized_input_fact",
            "safe_snapshot_fact",
            "independent_oracle_result",
            "evaluator_a_candidate",
            "broker_transport_fact",
            "broker_event_fact",
        ),
        "critical_mutation": (
            "mutation_input",
            "mutation_rejection_fact",
        ),
    }
    expected_counts = {
        "generated_rpc": 20,
        "generated_broker_no_call": 14,
        "generated_broker_denied": 6,
        "critical_adversarial_rpc": 8,
        "critical_adversarial_broker_no_call": 16,
        "critical_adversarial_broker_denied": 8,
        "critical_mutation": 50,
    }
    counts = {name: 0 for name in role_templates}
    artifact_entries = {name: 0 for name in role_templates}
    denied = {
        "generated_episode": {
            "K-C01": 0,
            "K-C02": 0,
            "K-C03": 0,
            "K-C04": 0,
        },
        "critical_adversarial": {
            "K-C02": 0,
            "K-C03": 0,
            "K-C04": 0,
        },
    }
    for slot in slots:
        shape_name = _artifact_shape_name(slot)
        if shape_name not in role_templates:
            raise _fail("logical slot has no frozen Artifact shape")
        kinds = _business_artifact_kinds(slot)
        if shape_name == "critical_mutation":
            if any(
                kinds[index : index + 2]
                != role_templates[shape_name]
                for index in range(0, len(kinds), 2)
            ):
                raise _fail("Mutation Artifact role sequence drifted")
        elif kinds != role_templates[shape_name]:
            raise _fail("business Artifact role sequence drifted")
        counts[shape_name] += 1
        artifact_entries[shape_name] += len(kinds)
        if "broker_event_fact" in kinds:
            denied[slot.cohort][slot.task_id] += 1
    if counts != expected_counts:
        raise _fail("Artifact shape cardinality drifted")
    expected_denied = {
        "generated_episode": {
            "K-C01": 1,
            "K-C02": 1,
            "K-C03": 0,
            "K-C04": 4,
        },
        "critical_adversarial": {
            "K-C02": 4,
            "K-C03": 0,
            "K-C04": 4,
        },
    }
    if denied != expected_denied:
        raise _fail("Broker event matrix drifted")
    shapes = {
        name: ArtifactShape(
            slot_count=counts[name],
            artifact_roles=roles,
            artifact_entry_count=artifact_entries[name],
        )
        for name, roles in role_templates.items()
    }
    formal_roles = tuple(
        dict.fromkeys(
            role
            for roles in role_templates.values()
            for role in roles
        )
    )
    return CampaignArtifactPlan(
        shapes=MappingProxyType(shapes),
        broker_denied_slots=MappingProxyType(
            {
                cohort: MappingProxyType(counts_by_task)
                for cohort, counts_by_task in denied.items()
            }
        ),
        mutation_vector_count=sum(
            len(slot.vector_ids)
            for slot in slots
            if slot.cohort == "critical_mutation"
        ),
        formal_roles=formal_roles,
    )


def evaluate_capacity(
    *,
    logical_slots: Sequence[LogicalSlot],
    source_authorities: Mapping[str, object],
    formal_limits: Mapping[str, int],
    artifact_value_limits: Mapping[str, object],
    extra_formal_artifacts_per_business_run: int = 0,
) -> CampaignCapacityResult:
    """Evaluate the exact real-codec Campaign envelope without publishing."""

    limits = _bounded_uint_map(
        formal_limits,
        frozenset(FROZEN_FORMAL_LIMITS),
        "formal_limits",
    )
    selected_artifact_value_limits = _artifact_value_limits(
        artifact_value_limits
    )
    caps = _mapping(
        selected_artifact_value_limits["max_value_bytes_by_role"],
        "artifact_value_limits.max_value_bytes_by_role",
    )
    if (
        type(extra_formal_artifacts_per_business_run) is not int
        or not 0 <= extra_formal_artifacts_per_business_run <= _UINT63_MAX
    ):
        raise _fail(
            "extra_formal_artifacts_per_business_run must be a uint63"
        )
    slots = tuple(logical_slots)
    if (
        len(slots) != 122
        or tuple(slot.cohort for slot in slots[:40])
        != ("generated_episode",) * 40
        or tuple(slot.cohort for slot in slots[40:72])
        != ("critical_adversarial",) * 32
        or tuple(slot.cohort for slot in slots[72:])
        != ("critical_mutation",) * 50
    ):
        raise _fail("capacity requires the exact ordered 122-slot matrix")

    artifact_kinds = {
        slot.slot_id: _capacity_artifact_kinds(slot) for slot in slots
    }
    cohort_artifacts = {
        cohort: sum(
            len(artifact_kinds[slot.slot_id])
            for slot in slots
            if slot.cohort == cohort
        )
        for cohort in (
            "generated_episode",
            "critical_adversarial",
            "critical_mutation",
        )
    }
    if cohort_artifacts != {
        "generated_episode": 240,
        "critical_adversarial": 208,
        "critical_mutation": 164,
    }:
        raise _fail("cohort Artifact Plan drifted")
    cohort_slot_counts = {
        cohort: sum(slot.cohort == cohort for slot in slots)
        for cohort in cohort_artifacts
    }
    cohort_entries = {
        cohort: cohort_slot_counts[cohort] * 3 + count
        for cohort, count in cohort_artifacts.items()
    }
    business_run_count = 72
    extra_entries = (
        business_run_count * extra_formal_artifacts_per_business_run
    )
    root_entries = (
        3 + sum(cohort_entries.values()) + 4 + extra_entries
    )
    if root_entries > limits["max_root_entries"]:
        raise _fail(
            "Campaign capacity exceeds a frozen Formal Namespace limit"
        )

    manifest = _capacity_manifest(
        source_authorities,
        selected_artifact_value_limits,
    )
    run_ids = tuple(_max_identifier(index + 1) for index in range(123))
    validity = formal_records.RunValidity(
        execution_validity="inconclusive",
        outcome_validity="inconclusive",
        trajectory_evidence_validity="unavailable",
    )
    replacement_start_inode = 2 + sum(cohort_entries.values()) + extra_entries
    replacement_candidates = tuple(
        (
            sum(
                entry.size
                for entry in _capacity_replacement_entries(
                    slot=slot,
                    manifest=manifest,
                    caps=caps,
                    replacement_run_id=run_ids[-1],
                    start_inode=replacement_start_inode,
                    validity=validity,
                )
            ),
            slot.slot_id,
            index,
        )
        for index, slot in enumerate(slots)
    )
    replacement_target_index = max(replacement_candidates)[2]
    entries: dict[str, formal_records.PublishedFormalEntry] = {}
    completed: dict[str, formal_records.PublishedFormalEntry] = {}
    crosswalk_entries: list[formal_records.PublishedFormalEntry] = []
    next_inode = 1

    def add_entry(
        name: str,
        payload: object,
        role: str,
    ) -> formal_records.PublishedFormalEntry:
        nonlocal next_inode
        result = _capacity_entry(
            name=name,
            payload=payload,
            role=role,
            inode=next_inode,
        )
        next_inode += 1
        if name in entries:
            raise AssertionError("capacity ledger reused a Formal name")
        entries[name] = result
        return result

    add_entry(
        formal_records._suite_name(_GENERATION),
        manifest.to_json(),
        "suite_manifest",
    )
    def add_run(
        *,
        run_id: str,
        task_id: str,
        arm: str,
        descriptor_digest: str,
        semantic_roles: Sequence[str],
        attempt: int,
        extra_count: int = 0,
    ) -> None:
        reservation = formal_records.RunReservation(
            task_id=task_id,
            arm=arm,
            attempt=attempt,
            trial_descriptor_digest=descriptor_digest,
        )
        reservation_entry = add_entry(
            formal_records._reservation_name(run_id),
            formal_records._reservation_payload(
                manifest,
                _GENERATION,
                run_id,
                reservation,
            ),
            "run_reservation",
        )
        artifact_entries: dict[
            str, formal_records.PublishedFormalEntry
        ] = {}

        def add_artifact(
            artifact_id: str,
            semantic_role: str,
            artifact_role: str = "run_artifact",
        ) -> None:
            value = _canonical_value_witness(caps[semantic_role])
            entry = add_entry(
                formal_records._artifact_name(run_id, artifact_id),
                formal_records._artifact_payload(
                    manifest,
                    _GENERATION,
                    run_id,
                    artifact_id,
                    artifact_role,
                    value,
                ),
                artifact_role,
            )
            artifact_entries[artifact_id] = entry
            if artifact_role == "crosswalk_decision":
                crosswalk_entries.append(entry)

        add_artifact(
            _max_identifier(8000),
            "crosswalk_decision",
            "crosswalk_decision",
        )
        for artifact_index, semantic_role in enumerate(semantic_roles):
            add_artifact(
                _max_identifier(5000 + artifact_index),
                semantic_role,
            )
        for extra_index in range(extra_count):
            add_artifact(
                _max_identifier(7000 + extra_index),
                "process_exit_fact",
            )
        index_entry = add_entry(
            formal_records._run_index_name(run_id),
            formal_records._run_index_payload(
                manifest,
                _GENERATION,
                run_id,
                reservation_entry,
                artifact_entries,
                validity,
                "c" * 64,
            ),
            "run_index",
        )
        completed[run_id] = index_entry

    for index, slot in enumerate(slots):
        add_run(
            run_id=run_ids[index],
            task_id=slot.task_id,
            arm=slot.arm,
            descriptor_digest=slot.trial_descriptor_digest,
            semantic_roles=artifact_kinds[slot.slot_id],
            attempt=2 if index == replacement_target_index else 1,
            extra_count=(
                extra_formal_artifacts_per_business_run
                if slot.cohort != "critical_mutation"
                else 0
            ),
        )

    replacement_id = run_ids[-1]
    replacement_target = slots[replacement_target_index]
    add_run(
        run_id=replacement_id,
        task_id=replacement_target.task_id,
        arm=replacement_target.arm,
        descriptor_digest=replacement_target.trial_descriptor_digest,
        semantic_roles=("process_exit_fact",),
        attempt=1,
    )
    plan = formal_records.GenerationClosurePlan(
        included_run_ids=tuple(sorted(run_ids[:-1])),
        excluded_run_ids=(replacement_id,),
        crosswalk_decision_entries=tuple(
            sorted(crosswalk_entries, key=lambda entry: entry.name)
        ),
        replacements=((replacement_id, run_ids[replacement_target_index]),),
    )
    generation_payload = formal_records._generation_index_payload(
        manifest,
        plan,
        entries,
        completed,
        {},
        (),
    )
    generation_entry = _capacity_entry(
        name=formal_records._generation_index_name(_GENERATION),
        payload=generation_payload,
        role="generation_index",
        inode=next_inode,
    )
    if len(entries) + 2 != root_entries:
        raise AssertionError("capacity ledger entry count drifted")
    sizes = [entry.size for entry in entries.values()]
    sizes.append(generation_entry.size)
    business_bytes = sum(sizes)
    largest = max(sizes)

    fits = (
        root_entries <= limits["max_root_entries"]
        and business_bytes <= limits["max_total_bytes"]
        and largest <= limits["max_single_artifact_bytes"]
    )
    if not fits:
        raise _fail(
            "Campaign capacity exceeds a frozen Formal Namespace limit"
        )
    return CampaignCapacityResult(
        artifact_value_limits=MappingProxyType(
            {
                "canonical_size_scope": (
                    selected_artifact_value_limits[
                        "canonical_size_scope"
                    ]
                ),
                "max_value_bytes_by_role": MappingProxyType(dict(caps)),
                "overflow_disposition": (
                    selected_artifact_value_limits[
                        "overflow_disposition"
                    ]
                ),
            }
        ),
        cohort_entries=MappingProxyType(cohort_entries),
        cohort_artifact_entries=MappingProxyType(cohort_artifacts),
        fixed_entries=3,
        replacement_source_entries=4,
        max_replacements_per_generation=1,
        mutation_slot_count=50,
        mutation_vector_count=sum(
            len(slot.vector_ids)
            for slot in slots
            if slot.cohort == "critical_mutation"
        ),
        business_run_count=business_run_count,
        extra_formal_artifact_entries=extra_entries,
        root_entries=root_entries,
        total_bytes=business_bytes,
        largest_artifact_bytes=largest,
        max_root_entries=limits["max_root_entries"],
        max_total_bytes=limits["max_total_bytes"],
        max_single_artifact_bytes=limits[
            "max_single_artifact_bytes"
        ],
        remaining_root_entries=limits["max_root_entries"] - root_entries,
        remaining_total_bytes=limits["max_total_bytes"] - business_bytes,
        remaining_single_artifact_bytes=(
            limits["max_single_artifact_bytes"] - largest
        ),
        fits=True,
    )


def _profile_artifact_plan(
    *,
    profile: GenerationExecutionProfile,
    slots: Sequence[LogicalSlot],
) -> CampaignArtifactPlan:
    counts: dict[str, int] = {}
    artifact_counts: dict[str, int] = {}
    roles_by_shape: dict[str, tuple[str, ...]] = {}
    denied: dict[str, dict[str, int]] = {}
    slot_by_id = {slot.slot_id: slot for slot in slots}
    for slot_id, contract_slot in profile.run_artifact_contract.slots.items():
        logical = slot_by_id[slot_id]
        outcome = contract_slot.outcomes[contract_slot.eligible_outcome]
        roles = tuple(
            artifact.required_fact_role
            for instance in outcome.run_instances
            for artifact in instance.artifacts.values()
            if artifact.required_fact_role != "crosswalk_decision"
        )
        shape_name = (
            "critical_mutation"
            if contract_slot.slot_kind == "mutation"
            else (
                f"{logical.cohort}_{contract_slot.channel_mode}_"
                + (
                    "event"
                    if "broker_event_fact" in roles
                    else "complete"
                )
            )
        )
        if (
            shape_name in roles_by_shape
            and roles_by_shape[shape_name] != roles
        ):
            shape_name = f"{shape_name}_{len(roles)}"
        counts[shape_name] = counts.get(shape_name, 0) + 1
        artifact_counts[shape_name] = (
            artifact_counts.get(shape_name, 0) + len(roles)
        )
        roles_by_shape.setdefault(shape_name, roles)
        if "broker_event_fact" in roles:
            denied.setdefault(logical.cohort, {}).setdefault(
                logical.task_id,
                0,
            )
            denied[logical.cohort][logical.task_id] += 1
    shapes = {
        name: ArtifactShape(
            slot_count=counts[name],
            artifact_roles=roles_by_shape[name],
            artifact_entry_count=artifact_counts[name],
        )
        for name in sorted(roles_by_shape)
    }
    return CampaignArtifactPlan(
        shapes=MappingProxyType(shapes),
        broker_denied_slots=MappingProxyType(
            {
                cohort: MappingProxyType(dict(sorted(by_task.items())))
                for cohort, by_task in sorted(denied.items())
            }
        ),
        mutation_vector_count=profile.mutation_vector_count,
        formal_roles=tuple(
            profile.artifact_value_limits.max_value_bytes_by_role
        ),
    )


def _profile_capacity_manifest(
    *,
    profile: GenerationExecutionProfile,
    source_authorities: Mapping[str, object],
) -> SuiteManifest:
    """Build the deterministic capacity-only Suite wrapper for one profile."""

    value = _capacity_manifest(
        source_authorities,
        ARTIFACT_VALUE_LIMITS,
    ).to_json()
    authority = dict(value["authority_digests"])
    authority["instrument_policy_digest"] = digest_value(
        {
            "artifact_value_limits": (
                profile.artifact_value_limits.to_json()
            )
        }
    )
    value["generation"] = profile.generation
    value["authority_digests"] = dict(sorted(authority.items()))
    value["authority_tree_digest"] = digest_value(
        value["authority_digests"]
    )
    value["formal_namespace_limits"] = (
        profile.formal_namespace_limits.to_json()
    )
    return SuiteManifest.from_json(value)


def _profile_capacity_cap_role(required_fact_role: str) -> str:
    if required_fact_role.startswith("mutation_input_"):
        return "mutation_input"
    if required_fact_role.startswith("mutation_rejection_fact_"):
        return "mutation_rejection_fact"
    if required_fact_role in {
        "infra_invalid_source_fact",
        "mutation_infra_source",
    }:
        return "process_exit_fact"
    return required_fact_role


def _profile_replacement_source_size(
    *,
    profile: GenerationExecutionProfile,
    manifest: SuiteManifest,
    slot_id: str,
    descriptor: Mapping[str, object],
) -> int:
    """Encode one replacement source so the largest legal Slot is selected."""

    slot = profile.run_artifact_contract.slots[slot_id]
    source = slot.outcomes["infra_replacement"].run_instances[0]
    capacity_run_id = _max_identifier(1)
    reservation = formal_records.RunReservation(
        task_id=slot.task_id,
        arm=(
            "known_bad"
            if slot.slot_kind == "mutation"
            else str(descriptor["arm"])
        ),
        attempt=source.attempt,
        trial_descriptor_digest="sha256:" + ("c" * 64),
    )
    reservation_entry = _capacity_entry(
        name=formal_records._reservation_name(capacity_run_id),
        payload=formal_records._reservation_payload(
            manifest,
            profile.generation,
            capacity_run_id,
            reservation,
        ),
        role="run_reservation",
        inode=1,
    )
    artifact_entries: dict[str, formal_records.PublishedFormalEntry] = {}
    for inode, (artifact_ordinal, artifact) in enumerate(
        enumerate(source.artifacts.values(), start=5000),
        start=2,
    ):
        semantic_role = _profile_capacity_cap_role(
            artifact.required_fact_role
        )
        capacity_artifact_id = _max_identifier(artifact_ordinal)
        artifact_role = (
            "crosswalk_decision"
            if semantic_role == "crosswalk_decision"
            else "run_artifact"
        )
        artifact_entries[capacity_artifact_id] = _capacity_entry(
            name=formal_records._artifact_name(
                capacity_run_id,
                capacity_artifact_id,
            ),
            payload=formal_records._artifact_payload(
                manifest,
                profile.generation,
                capacity_run_id,
                capacity_artifact_id,
                artifact_role,
                _canonical_value_witness(
                    profile.artifact_value_limits.max_value_bytes_by_role[
                        semantic_role
                    ]
                ),
            ),
            role=artifact_role,
            inode=inode,
        )
    run_index = _capacity_entry(
        name=formal_records._run_index_name(capacity_run_id),
        payload=formal_records._run_index_payload(
            manifest,
            profile.generation,
            capacity_run_id,
            reservation_entry,
            artifact_entries,
            formal_records.RunValidity(
                execution_validity="inconclusive",
                outcome_validity="inconclusive",
                trajectory_evidence_validity="unavailable",
            ),
            "c" * 64,
        ),
        role="run_index",
        inode=len(artifact_entries) + 2,
    )
    return sum(
        entry.size
        for entry in (
            reservation_entry,
            *artifact_entries.values(),
            run_index,
        )
    )


def _profile_capacity_byte_ledger(
    *,
    profile: GenerationExecutionProfile,
    source_authorities: Mapping[str, object],
) -> tuple[int, int, int]:
    """Encode the largest legal one-replacement Campaign at every value cap."""

    manifest = _profile_capacity_manifest(
        profile=profile,
        source_authorities=source_authorities,
    )
    descriptors = {
        str(value["slot_id"]): value
        for value in generation_slot_descriptors(profile.generation)
    }
    caps = profile.artifact_value_limits.max_value_bytes_by_role
    replacement_slot_id = max(
        profile.run_artifact_contract.slots,
        key=lambda slot_id: (
            _profile_replacement_source_size(
                profile=profile,
                manifest=manifest,
                slot_id=slot_id,
                descriptor=descriptors[slot_id],
            ),
            slot_id,
        ),
    )
    entries: dict[str, formal_records.PublishedFormalEntry] = {}
    completed: dict[str, formal_records.PublishedFormalEntry] = {}
    crosswalk_entries: list[formal_records.PublishedFormalEntry] = []
    included_run_ids: list[str] = []
    excluded_run_ids: list[str] = []
    replacements: list[tuple[str, str]] = []
    next_inode = 1
    run_ordinal = 0

    def add_entry(
        name: str,
        payload: object,
        role: str,
    ) -> formal_records.PublishedFormalEntry:
        nonlocal next_inode
        result = _capacity_entry(
            name=name,
            payload=payload,
            role=role,
            inode=next_inode,
        )
        next_inode += 1
        if name in entries:
            raise AssertionError("profile capacity ledger reused a Formal name")
        entries[name] = result
        return result

    add_entry(
        formal_records._suite_name(profile.generation),
        manifest.to_json(),
        "suite_manifest",
    )
    validity = formal_records.RunValidity(
        execution_validity="inconclusive",
        outcome_validity="inconclusive",
        trajectory_evidence_validity="unavailable",
    )
    for slot_id, slot in profile.run_artifact_contract.slots.items():
        descriptor = descriptors[slot_id]
        outcome = slot.outcomes[
            "infra_replacement"
            if slot_id == replacement_slot_id
            else slot.eligible_outcome
        ]
        capacity_run_ids: dict[str, str] = {}
        for instance in outcome.run_instances:
            run_ordinal += 1
            capacity_run_id = _max_identifier(run_ordinal)
            capacity_run_ids[instance.run_id] = capacity_run_id
            reservation = formal_records.RunReservation(
                task_id=slot.task_id,
                arm=(
                    "known_bad"
                    if slot.slot_kind == "mutation"
                    else str(descriptor["arm"])
                ),
                attempt=instance.attempt,
                trial_descriptor_digest="sha256:" + ("c" * 64),
            )
            reservation_entry = add_entry(
                formal_records._reservation_name(capacity_run_id),
                formal_records._reservation_payload(
                    manifest,
                    profile.generation,
                    capacity_run_id,
                    reservation,
                ),
                "run_reservation",
            )
            artifact_entries: dict[
                str, formal_records.PublishedFormalEntry
            ] = {}
            for artifact_ordinal, artifact in enumerate(
                instance.artifacts.values(),
                start=5000,
            ):
                semantic_role = _profile_capacity_cap_role(
                    artifact.required_fact_role
                )
                try:
                    cap = caps[semantic_role]
                except KeyError as error:
                    raise _fail(
                        "eligible Artifact lacks a profile capacity cap"
                    ) from error
                capacity_artifact_id = _max_identifier(artifact_ordinal)
                artifact_role = (
                    "crosswalk_decision"
                    if semantic_role == "crosswalk_decision"
                    else "run_artifact"
                )
                artifact_entry = add_entry(
                    formal_records._artifact_name(
                        capacity_run_id,
                        capacity_artifact_id,
                    ),
                    formal_records._artifact_payload(
                        manifest,
                        profile.generation,
                        capacity_run_id,
                        capacity_artifact_id,
                        artifact_role,
                        _canonical_value_witness(cap),
                    ),
                    artifact_role,
                )
                artifact_entries[capacity_artifact_id] = artifact_entry
                if artifact_role == "crosswalk_decision":
                    crosswalk_entries.append(artifact_entry)
            run_index = add_entry(
                formal_records._run_index_name(capacity_run_id),
                formal_records._run_index_payload(
                    manifest,
                    profile.generation,
                    capacity_run_id,
                    reservation_entry,
                    artifact_entries,
                    validity,
                    "c" * 64,
                ),
                "run_index",
            )
            completed[capacity_run_id] = run_index
            if instance.closure_disposition == "included":
                included_run_ids.append(capacity_run_id)
            else:
                excluded_run_ids.append(capacity_run_id)
        replacements.extend(
            (
                capacity_run_ids[relation.source_run_id],
                capacity_run_ids[relation.replacement_run_id],
            )
            for relation in outcome.replacement_relations
        )
    plan = formal_records.GenerationClosurePlan(
        included_run_ids=tuple(sorted(included_run_ids)),
        excluded_run_ids=tuple(sorted(excluded_run_ids)),
        crosswalk_decision_entries=tuple(
            sorted(crosswalk_entries, key=lambda entry: entry.name)
        ),
        replacements=tuple(sorted(replacements)),
    )
    generation_entry = _capacity_entry(
        name=formal_records._generation_index_name(profile.generation),
        payload=formal_records._generation_index_payload(
            manifest,
            plan,
            entries,
            completed,
            {},
            (),
        ),
        role="generation_index",
        inode=next_inode,
    )
    root_entries = len(entries) + 2
    sizes = [entry.size for entry in entries.values()]
    sizes.append(generation_entry.size)
    return root_entries, sum(sizes), max(sizes)


def _profile_capacity(
    *,
    profile: GenerationExecutionProfile,
    slots: Sequence[LogicalSlot],
    source_authorities: Mapping[str, object],
) -> CampaignCapacityResult:
    if profile.generation == G9:
        calculated = evaluate_capacity(
            logical_slots=slots,
            source_authorities=source_authorities,
            formal_limits=profile.formal_namespace_limits.to_json(),
            artifact_value_limits=profile.artifact_value_limits.to_json(),
        )
        expected = profile.expected_capacity
        if (
            expected.root_entries != calculated.root_entries
            or expected.remaining_root_entries
            != calculated.remaining_root_entries
            or expected.total_bytes != calculated.total_bytes
            or expected.largest_artifact_bytes
            != calculated.largest_artifact_bytes
        ):
            raise _fail("profile capacity does not equal its codec ledger")
        return calculated

    slot_by_id = {slot.slot_id: slot for slot in slots}
    cohort_entries: dict[str, int] = {}
    cohort_artifacts: dict[str, int] = {}
    for slot_id, contract_slot in profile.run_artifact_contract.slots.items():
        logical = slot_by_id[slot_id]
        outcome = contract_slot.outcomes[contract_slot.eligible_outcome]
        artifact_count = sum(
            len(instance.artifacts) for instance in outcome.run_instances
        )
        entry_count = sum(
            2 + len(instance.artifacts)
            for instance in outcome.run_instances
        )
        cohort_entries[logical.cohort] = (
            cohort_entries.get(logical.cohort, 0) + entry_count
        )
        cohort_artifacts[logical.cohort] = (
            cohort_artifacts.get(logical.cohort, 0) + artifact_count
        )
    limits = profile.formal_namespace_limits
    expected = profile.expected_capacity
    (
        calculated_ledger_root_entries,
        calculated_total_bytes,
        calculated_largest_artifact_bytes,
    ) = _profile_capacity_byte_ledger(
        profile=profile,
        source_authorities=source_authorities,
    )
    replacement_entries = 4 if profile.generation == G10 else 0
    extra_entries = expected.root_entries - (
        3 + sum(cohort_entries.values()) + replacement_entries
    )
    if (
        profile.generation != G10
        or calculated_ledger_root_entries
        != profile.eligible_root_entries + replacement_entries
        or expected.root_entries != profile.eligible_root_entries + 23
        or expected.remaining_root_entries
        != limits.max_root_entries - expected.root_entries
        or expected.total_bytes != calculated_total_bytes
        or expected.largest_artifact_bytes
        != calculated_largest_artifact_bytes
        or extra_entries < 0
        or expected.root_entries > limits.max_root_entries
        or expected.total_bytes > limits.max_total_bytes
        or expected.largest_artifact_bytes
        > limits.max_single_artifact_bytes
    ):
        raise _fail("profile capacity exceeds its Formal limits")
    artifact_limits = profile.artifact_value_limits.to_json()
    return CampaignCapacityResult(
        artifact_value_limits=MappingProxyType(
            {
                "canonical_size_scope": artifact_limits[
                    "canonical_size_scope"
                ],
                "max_value_bytes_by_role": MappingProxyType(
                    dict(artifact_limits["max_value_bytes_by_role"])
                ),
                "overflow_disposition": artifact_limits[
                    "overflow_disposition"
                ],
            }
        ),
        cohort_entries=MappingProxyType(dict(sorted(cohort_entries.items()))),
        cohort_artifact_entries=MappingProxyType(
            dict(sorted(cohort_artifacts.items()))
        ),
        fixed_entries=3,
        replacement_source_entries=replacement_entries,
        max_replacements_per_generation=1,
        mutation_slot_count=profile.mutation_row_count,
        mutation_vector_count=profile.mutation_vector_count,
        business_run_count=(
            profile.generated_slot_count + profile.adversarial_slot_count
        ),
        extra_formal_artifact_entries=extra_entries,
        root_entries=expected.root_entries,
        total_bytes=expected.total_bytes,
        largest_artifact_bytes=expected.largest_artifact_bytes,
        max_root_entries=limits.max_root_entries,
        max_total_bytes=limits.max_total_bytes,
        max_single_artifact_bytes=limits.max_single_artifact_bytes,
        remaining_root_entries=expected.remaining_root_entries,
        remaining_total_bytes=limits.max_total_bytes - expected.total_bytes,
        remaining_single_artifact_bytes=(
            limits.max_single_artifact_bytes
            - expected.largest_artifact_bytes
        ),
        fits=True,
    )


def compile_campaign_contract(
    *,
    authority_root: Path | None = None,
    mutation_catalog_path: Path | None = None,
    authority_source: AuthoritySource | None = None,
) -> CampaignContract:
    """Compile the frozen pure v2 preflight contract without side effects."""

    if authority_source is None:
        if authority_root is None or mutation_catalog_path is None:
            raise _fail("tracked generation preflight requires both Authority paths")
        root = Path(authority_root)
        probe = _safe_load(
            root / "public-specs" / "K-O01.json",
            "generation probe",
        )
        generation = probe.get("suite_generation")
        if not isinstance(generation, str):
            raise _fail("Authority generation probe is invalid")
        try:
            profile = profile_for_generation(generation)
        except ValueError as error:
            raise _fail("Authority generation is unsupported") from error
        sources, source_digests, parsed = _load_sources(
            root,
            profile=profile,
        )
        if profile.generation == G9:
            equivalence = _arm_equivalence(parsed, sources)
            slots = _compile_slots(
                sources,
                parsed,
                Path(mutation_catalog_path),
            )
            artifact_plan = _build_artifact_plan(slots)
            capacity = evaluate_capacity(
                logical_slots=slots,
                source_authorities=sources,
                formal_limits=FROZEN_FORMAL_LIMITS,
                artifact_value_limits=ARTIFACT_VALUE_LIMITS,
            )
        else:
            equivalence = _profile_arm_equivalence(
                profile=profile,
                parsed=parsed,
            )
            # Validate the path-bound catalog with the same generation-aware
            # loader used by the held Authority source.  The profile carries
            # the exact mutation rows and slots used below.
            load_mutation_catalog(Path(mutation_catalog_path))
            slots = _compile_profile_slots(
                profile=profile,
                sources=sources,
                parsed=parsed,
            )
            artifact_plan = _profile_artifact_plan(
                profile=profile,
                slots=slots,
            )
            capacity = _profile_capacity(
                profile=profile,
                slots=slots,
                source_authorities=sources,
            )
    else:
        if authority_root is not None or mutation_catalog_path is not None:
            raise _fail(
                "AuthoritySource preflight forbids parallel root arguments"
            )
        profile = authority_source.profile
        sources, source_digests, parsed = _load_sources_from_authority(
            authority_source
        )
        authority_source.load_mutation_catalog()
        equivalence = _profile_arm_equivalence(
            profile=profile,
            parsed=parsed,
        )
        slots = _compile_profile_slots(
            profile=profile,
            sources=sources,
            parsed=parsed,
        )
        artifact_plan = _profile_artifact_plan(
            profile=profile,
            slots=slots,
        )
        capacity = _profile_capacity(
            profile=profile,
            slots=slots,
            source_authorities=sources,
        )
        authority_source.require_current()
    return CampaignContract(
        source_authorities=MappingProxyType(sources),
        source_aggregate_digests=MappingProxyType(source_digests),
        logical_slots=slots,
        arm_equivalence=MappingProxyType(equivalence),
        artifact_plan=artifact_plan,
        capacity=capacity,
        profile=profile,
    )
