"""Exact record and filename codecs for the Formal Namespace."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Mapping

from calibration.generation import FormalGenerationError, SuiteManifest
from shared.canonical import CanonicalContractError, canonical_bytes


_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_GENERATION_PATTERN = re.compile(
    r"^ghb-calibration-v[1-9][0-9]*(?:-g[1-9][0-9]*)?$"
)
_TASK_PATTERN = re.compile(r"^K-[OC][0-9]{2}$")
_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMPLETION_REASON_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_KEY_PATTERN = r"[0-9a-f]{64}"
_SUITE_NAME_PATTERN = re.compile(rf"^suite--({_KEY_PATTERN})\.json$")
_RESERVATION_NAME_PATTERN = re.compile(
    rf"^run--({_KEY_PATTERN})--reservation\.json$"
)
_ARTIFACT_NAME_PATTERN = re.compile(
    rf"^run--({_KEY_PATTERN})--artifact--({_KEY_PATTERN})\.json$"
)
_RUN_INDEX_NAME_PATTERN = re.compile(
    rf"^run--({_KEY_PATTERN})--index\.json$"
)
_GENERATION_INDEX_NAME_PATTERN = re.compile(
    rf"^generation--({_KEY_PATTERN})--index\.json$"
)

_LOCK_NAME = "formal-root.lock"
_LONGEST_FORMAL_NAME_BYTES = 150
_BUSINESS_ROLES = frozenset(
    {
        "suite_manifest",
        "run_reservation",
        "run_artifact",
        "crosswalk_decision",
        "run_index",
        "generation_index",
    }
)
_ARTIFACT_ROLES = frozenset({"run_artifact", "crosswalk_decision"})
_ARMS = frozenset(
    {"incumbent", "known_good", "known_bad", "no_op", "placebo"}
)
_VALIDITY_VALUES = frozenset({"valid", "invalid", "inconclusive"})
_TRAJECTORY_VALUES = frozenset(
    {"complete", "partial", "conflicted", "tampered", "unavailable"}
)
_ENTRY_REF_FIELDS = frozenset({"name", "digest", "size", "role"})
_RESERVATION_PAYLOAD_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "suite_manifest_digest",
        "reservation",
    }
)
_RESERVATION_FIELDS = frozenset(
    {"task_id", "arm", "attempt", "trial_descriptor_digest"}
)
_ARTIFACT_PAYLOAD_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "artifact_id",
        "artifact_key",
        "artifact_role",
        "suite_manifest_digest",
        "value",
    }
)
_RUN_INDEX_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "suite_manifest_digest",
        "reservation",
        "artifacts",
        "validity",
        "completion_reason",
    }
)
_VALIDITY_FIELDS = frozenset(
    {
        "execution_validity",
        "outcome_validity",
        "trajectory_evidence_validity",
    }
)
_GENERATION_INDEX_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "suite_manifest_digest",
        "formal_namespace_limits",
        "included_run_ids",
        "excluded_run_ids",
        "completed_run_indices",
        "poisoned_runs",
        "orphaned_poisoned_entries",
        "crosswalk_decision_entries",
        "replacements",
        "closure_entries",
        "closure_names",
    }
)
_POISONED_RUN_FIELDS = frozenset({"run_id", "run_key", "entries"})
_REPLACEMENT_FIELDS = frozenset(
    {"source_run_id", "replacement_run_id"}
)
_CROSSWALK_DECISION_FIELDS = frozenset(
    {
        "trial_status",
        "invalidity_reason",
        "execution_validity",
        "outcome_validity",
        "episode_judgment",
        "outcome_inclusion",
        "cost_inclusion",
        "trajectory_inclusion",
        "replacement_allowed",
    }
)
_CROSSWALK_TRIAL_STATUSES = frozenset(
    {"pass", "fail", "timeout", "agent_error", "infra_invalid", "inconclusive"}
)
_CROSSWALK_INVALIDITY_REASONS = frozenset(
    {
        "none",
        "task_fixture_invalid",
        "oracle_invalid",
        "grader_invalid",
        "runner_invalid",
        "provider_invalid",
        "infrastructure_invalid",
        "integrity_invalid",
        "unresolved",
    }
)
_CROSSWALK_JUDGMENTS = frozenset(
    {"pass", "fail", "infra_invalid", "inconclusive"}
)
_CROSSWALK_INCLUSIONS = frozenset(
    {"primary", "diagnostic_only", "excluded", "profile_dependent"}
)


def _formal_error(code: str, message: str) -> FormalGenerationError:
    return FormalGenerationError(message, code=code)


def _require_exact_keys(
    value: Mapping[object, object],
    fields: frozenset[str],
    label: str,
) -> None:
    supplied = set(value)
    if any(not isinstance(key, str) for key in supplied):
        raise _formal_error("invalid_formal_record", f"{label} keys must be strings")
    missing = sorted(fields - supplied)
    unknown = sorted(supplied - fields)
    if missing or unknown:
        details: list[str] = []
        if missing:
            details.append("missing=" + ",".join(missing))
        if unknown:
            details.append("unknown=" + ",".join(unknown))
        raise _formal_error(
            "invalid_formal_record",
            f"{label} must have exact keys: " + "; ".join(details),
        )


def _require_identifier(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or value in {".", ".."}
        or _IDENTIFIER_PATTERN.fullmatch(value) is None
    ):
        raise _formal_error(
            "invalid_identifier",
            f"{label} must be a normalized formal identifier",
        )
    return value


def _require_generation(value: object) -> str:
    if (
        not isinstance(value, str)
        or _GENERATION_PATTERN.fullmatch(value) is None
    ):
        raise _formal_error(
            "invalid_generation",
            "generation must be a calibration generation identifier",
        )
    return value


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST_PATTERN.fullmatch(value) is None:
        raise _formal_error(
            "invalid_digest",
            f"{label} must be a sha256 digest",
        )
    return value


def _identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _suite_name(generation: str) -> str:
    return f"suite--{_identifier_key(generation)}.json"


def _reservation_name(run_id: str) -> str:
    return f"run--{_identifier_key(run_id)}--reservation.json"


def _artifact_name(run_id: str, artifact_id: str) -> str:
    return (
        f"run--{_identifier_key(run_id)}--artifact--"
        f"{_identifier_key(artifact_id)}.json"
    )


def _run_index_name(run_id: str) -> str:
    return f"run--{_identifier_key(run_id)}--index.json"


def _generation_index_name(generation: str) -> str:
    return f"generation--{_identifier_key(generation)}--index.json"


def _role_for_name(name: str) -> str:
    if _SUITE_NAME_PATTERN.fullmatch(name):
        return "suite_manifest"
    if _RESERVATION_NAME_PATTERN.fullmatch(name):
        return "run_reservation"
    if _ARTIFACT_NAME_PATTERN.fullmatch(name):
        return "run_artifact"
    if _RUN_INDEX_NAME_PATTERN.fullmatch(name):
        return "run_index"
    if _GENERATION_INDEX_NAME_PATTERN.fullmatch(name):
        return "generation_index"
    raise _formal_error(
        "unknown_formal_name",
        f"unknown Formal Namespace entry: {name}",
    )


@dataclass(frozen=True)
class PublishedFormalEntry:
    name: str
    digest: str
    size: int
    role: str
    device: int
    inode: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.name, str)
            or not self.name
            or "/" in self.name
            or self.name in {".", ".."}
        ):
            raise _formal_error("invalid_formal_entry", "invalid entry name")
        _require_digest(self.digest, "PublishedFormalEntry.digest")
        if type(self.size) is not int or self.size < 0:
            raise _formal_error("invalid_formal_entry", "invalid entry size")
        if self.role not in _BUSINESS_ROLES:
            raise _formal_error("invalid_formal_entry", "invalid entry role")
        if (
            type(self.device) is not int
            or self.device < 0
            or type(self.inode) is not int
            or self.inode <= 0
        ):
            raise _formal_error("invalid_formal_entry", "invalid entry identity")


@dataclass(frozen=True)
class RunReservation:
    task_id: str
    arm: str
    attempt: int
    trial_descriptor_digest: str

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or _TASK_PATTERN.fullmatch(
            self.task_id
        ) is None:
            raise _formal_error(
                "invalid_run_reservation",
                "task_id must match the frozen Task ID contract",
            )
        if self.arm not in _ARMS:
            raise _formal_error(
                "invalid_run_reservation",
                "arm is not a frozen treatment",
            )
        if type(self.attempt) is not int or not 1 <= self.attempt <= 999:
            raise _formal_error(
                "invalid_run_reservation",
                "attempt must be an integer from 1 through 999",
            )
        _require_digest(
            self.trial_descriptor_digest,
            "trial_descriptor_digest",
        )

    @classmethod
    def from_json(cls, value: Mapping[str, object]) -> RunReservation:
        if not isinstance(value, Mapping):
            raise _formal_error(
                "invalid_run_reservation",
                "reservation must be an object",
            )
        _require_exact_keys(value, _RESERVATION_FIELDS, "reservation")
        return cls(
            task_id=value["task_id"],  # type: ignore[arg-type]
            arm=value["arm"],  # type: ignore[arg-type]
            attempt=value["attempt"],  # type: ignore[arg-type]
            trial_descriptor_digest=value["trial_descriptor_digest"],  # type: ignore[arg-type]
        )

    def to_json(self) -> dict[str, object]:
        return {
            "task_id": self.task_id,
            "arm": self.arm,
            "attempt": self.attempt,
            "trial_descriptor_digest": self.trial_descriptor_digest,
        }


@dataclass(frozen=True)
class RunValidity:
    execution_validity: str
    outcome_validity: str
    trajectory_evidence_validity: str

    def __post_init__(self) -> None:
        if self.execution_validity not in _VALIDITY_VALUES:
            raise _formal_error(
                "invalid_run_validity",
                "execution_validity is invalid",
            )
        if self.outcome_validity not in _VALIDITY_VALUES:
            raise _formal_error(
                "invalid_run_validity",
                "outcome_validity is invalid",
            )
        if self.trajectory_evidence_validity not in _TRAJECTORY_VALUES:
            raise _formal_error(
                "invalid_run_validity",
                "trajectory_evidence_validity is invalid",
            )

    @classmethod
    def from_json(cls, value: Mapping[str, object]) -> RunValidity:
        if not isinstance(value, Mapping):
            raise _formal_error(
                "invalid_run_validity",
                "validity must be an object",
            )
        _require_exact_keys(value, _VALIDITY_FIELDS, "validity")
        return cls(
            execution_validity=value["execution_validity"],  # type: ignore[arg-type]
            outcome_validity=value["outcome_validity"],  # type: ignore[arg-type]
            trajectory_evidence_validity=value[  # type: ignore[arg-type]
                "trajectory_evidence_validity"
            ],
        )

    def to_json(self) -> dict[str, str]:
        return {
            "execution_validity": self.execution_validity,
            "outcome_validity": self.outcome_validity,
            "trajectory_evidence_validity": (
                self.trajectory_evidence_validity
            ),
        }


@dataclass(frozen=True)
class GenerationClosurePlan:
    included_run_ids: tuple[str, ...]
    excluded_run_ids: tuple[str, ...]
    crosswalk_decision_entries: tuple[PublishedFormalEntry, ...]
    replacements: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        for label, values in (
            ("included_run_ids", self.included_run_ids),
            ("excluded_run_ids", self.excluded_run_ids),
        ):
            if not isinstance(values, tuple):
                raise _formal_error(
                    "invalid_closure_plan",
                    f"{label} must be a tuple",
                )
            for value in values:
                _require_identifier(value, label)
            if values != tuple(sorted(set(values))):
                raise _formal_error(
                    "invalid_closure_plan",
                    f"{label} must be sorted and unique",
                )
        if set(self.included_run_ids) & set(self.excluded_run_ids):
            raise _formal_error(
                "invalid_closure_plan",
                "included and excluded Run IDs must be disjoint",
            )
        if not isinstance(self.crosswalk_decision_entries, tuple):
            raise _formal_error(
                "invalid_closure_plan",
                "crosswalk_decision_entries must be a tuple",
            )
        if any(
            not isinstance(entry, PublishedFormalEntry)
            or entry.role != "crosswalk_decision"
            for entry in self.crosswalk_decision_entries
        ):
            raise _formal_error(
                "invalid_closure_plan",
                "crosswalk entries must have crosswalk_decision role",
            )
        if not isinstance(self.replacements, tuple):
            raise _formal_error(
                "invalid_closure_plan",
                "replacements must be a tuple",
            )
        normalized: list[tuple[str, str]] = []
        for replacement in self.replacements:
            if not isinstance(replacement, tuple) or len(replacement) != 2:
                raise _formal_error(
                    "invalid_closure_plan",
                    "replacement must be a pair",
                )
            source = _require_identifier(replacement[0], "replacement source")
            target = _require_identifier(replacement[1], "replacement target")
            if source == target:
                raise _formal_error(
                    "invalid_closure_plan",
                    "replacement source and target must differ",
                )
            normalized.append((source, target))
        if tuple(normalized) != tuple(sorted(set(normalized))):
            raise _formal_error(
                "invalid_closure_plan",
                "replacements must be sorted and unique",
            )


@dataclass(frozen=True)
class _PublicationIntent:
    role: str
    generation: str
    value: object
    run_id: str | None = None
    artifact_id: str | None = None

    @property
    def name(self) -> str:
        if self.role == "suite_manifest":
            return _suite_name(self.generation)
        if self.role == "run_reservation" and self.run_id is not None:
            return _reservation_name(self.run_id)
        if (
            self.role in _ARTIFACT_ROLES
            and self.run_id is not None
            and self.artifact_id is not None
        ):
            return _artifact_name(self.run_id, self.artifact_id)
        if self.role == "run_index" and self.run_id is not None:
            return _run_index_name(self.run_id)
        if self.role == "generation_index":
            return _generation_index_name(self.generation)
        raise AssertionError("invalid publication intent")


def _decode_canonical_object(
    encoded: bytes,
    label: str,
) -> Mapping[str, object]:
    try:
        decoded = encoded.decode("utf-8")
        value = json.loads(decoded)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _formal_error(
            "partial_formal_entry",
            f"{label} is not canonical JSON",
        ) from error
    if not isinstance(value, Mapping):
        raise _formal_error(
            "partial_formal_entry",
            f"{label} must be a JSON object",
        )
    try:
        rebuilt = canonical_bytes(value)
    except CanonicalContractError as error:
        raise _formal_error(
            "partial_formal_entry",
            f"{label} is not canonical JSON",
        ) from error
    if rebuilt != encoded:
        raise _formal_error(
            "partial_formal_entry",
            f"{label} bytes are not canonical",
        )
    return value


def _snapshot_crosswalk_decision(value: object) -> Mapping[str, object]:
    try:
        encoded = canonical_bytes(value)
        decoded = json.loads(encoded.decode("utf-8"))
    except (
        CanonicalContractError,
        RuntimeError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as error:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision cannot be snapshotted canonically",
        ) from error
    return _validate_crosswalk_decision(decoded)


def _entry_reference(entry: PublishedFormalEntry) -> dict[str, object]:
    return {
        "name": entry.name,
        "digest": entry.digest,
        "size": entry.size,
        "role": entry.role,
    }


def _parse_entry_reference(
    value: object,
    label: str,
) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_formal_record",
            f"{label} must be an object",
        )
    _require_exact_keys(value, _ENTRY_REF_FIELDS, label)
    name = value["name"]
    digest = value["digest"]
    size = value["size"]
    role = value["role"]
    if not isinstance(name, str) or not name or "/" in name:
        raise _formal_error("invalid_formal_record", f"{label}.name is invalid")
    _require_digest(digest, f"{label}.digest")
    if type(size) is not int or size < 0:
        raise _formal_error("invalid_formal_record", f"{label}.size is invalid")
    if role not in _BUSINESS_ROLES:
        raise _formal_error("invalid_formal_record", f"{label}.role is invalid")
    return dict(value)


def _reservation_payload(
    manifest: SuiteManifest,
    generation: str,
    run_id: str,
    value: RunReservation,
) -> dict[str, object]:
    return {
        "record_type": "run_reservation",
        "generation": generation,
        "generation_key": _identifier_key(generation),
        "run_id": run_id,
        "run_key": _identifier_key(run_id),
        "suite_manifest_digest": manifest.digest,
        "reservation": value.to_json(),
    }


def _artifact_payload(
    manifest: SuiteManifest,
    generation: str,
    run_id: str,
    artifact_id: str,
    artifact_role: str,
    value: object,
) -> dict[str, object]:
    return {
        "record_type": "run_artifact",
        "generation": generation,
        "generation_key": _identifier_key(generation),
        "run_id": run_id,
        "run_key": _identifier_key(run_id),
        "artifact_id": artifact_id,
        "artifact_key": _identifier_key(artifact_id),
        "artifact_role": artifact_role,
        "suite_manifest_digest": manifest.digest,
        "value": value,
    }


def _run_index_payload(
    manifest: SuiteManifest,
    generation: str,
    run_id: str,
    reservation_entry: PublishedFormalEntry,
    artifact_entries: Mapping[str, PublishedFormalEntry],
    validity: RunValidity,
    completion_reason: str,
) -> dict[str, object]:
    return {
        "record_type": "run_index",
        "generation": generation,
        "generation_key": _identifier_key(generation),
        "run_id": run_id,
        "run_key": _identifier_key(run_id),
        "suite_manifest_digest": manifest.digest,
        "reservation": _entry_reference(reservation_entry),
        "artifacts": [
            _entry_reference(entry)
            for entry in sorted(
                artifact_entries.values(),
                key=lambda item: item.name,
            )
        ],
        "validity": validity.to_json(),
        "completion_reason": completion_reason,
    }


def _validate_crosswalk_decision(
    value: object,
) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision must be an object",
        )
    _require_exact_keys(
        value,
        _CROSSWALK_DECISION_FIELDS,
        "CrosswalkDecision",
    )
    if value["trial_status"] not in _CROSSWALK_TRIAL_STATUSES:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.trial_status is invalid",
        )
    if value["invalidity_reason"] not in _CROSSWALK_INVALIDITY_REASONS:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.invalidity_reason is invalid",
        )
    for field in ("execution_validity", "outcome_validity"):
        if value[field] not in _VALIDITY_VALUES:
            raise _formal_error(
                "invalid_crosswalk_decision",
                f"CrosswalkDecision.{field} is invalid",
            )
    if value["episode_judgment"] not in _CROSSWALK_JUDGMENTS:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.episode_judgment is invalid",
        )
    for field in (
        "outcome_inclusion",
        "cost_inclusion",
        "trajectory_inclusion",
    ):
        if value[field] not in _CROSSWALK_INCLUSIONS:
            raise _formal_error(
                "invalid_crosswalk_decision",
                f"CrosswalkDecision.{field} is invalid",
            )
    replacement_allowed = value["replacement_allowed"]
    if type(replacement_allowed) is not bool:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.replacement_allowed must be boolean",
        )
    if replacement_allowed and (
        value["trial_status"] != "infra_invalid"
        or value["outcome_inclusion"] != "excluded"
        or value["cost_inclusion"] != "diagnostic_only"
    ):
        raise _formal_error(
            "invalid_crosswalk_decision",
            "replacement-eligible CrosswalkDecision is contradictory",
        )
    return value


def _parse_reservation_payload(
    value: object,
    manifest: SuiteManifest,
    run_key: str,
) -> tuple[str, RunReservation]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_run_reservation",
            "reservation payload must be an object",
        )
    _require_exact_keys(
        value,
        _RESERVATION_PAYLOAD_FIELDS,
        "reservation payload",
    )
    run_id = _require_identifier(value["run_id"], "reservation.run_id")
    if (
        value["record_type"] != "run_reservation"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["suite_manifest_digest"] != manifest.digest
    ):
        raise _formal_error(
            "invalid_run_reservation",
            "reservation payload binding mismatch",
        )
    parsed = RunReservation.from_json(value["reservation"])  # type: ignore[arg-type]
    return run_id, parsed


def _parse_artifact_payload(
    value: object,
    manifest: SuiteManifest,
    run_key: str,
    artifact_key: str,
) -> tuple[str, str, object]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_run_artifact",
            "Artifact payload must be an object",
        )
    _require_exact_keys(value, _ARTIFACT_PAYLOAD_FIELDS, "Artifact payload")
    run_id = _require_identifier(value["run_id"], "Artifact.run_id")
    artifact_id = _require_identifier(
        value["artifact_id"],
        "Artifact.artifact_id",
    )
    artifact_role = value["artifact_role"]
    if artifact_role not in _ARTIFACT_ROLES:
        raise _formal_error(
            "invalid_artifact_role",
            "stored Artifact role is invalid",
        )
    if (
        value["record_type"] != "run_artifact"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["artifact_key"] != artifact_key
        or _identifier_key(artifact_id) != artifact_key
        or value["suite_manifest_digest"] != manifest.digest
    ):
        raise _formal_error(
            "invalid_run_artifact",
            "Artifact payload binding mismatch",
        )
    artifact_value = value["value"]
    if artifact_role == "crosswalk_decision":
        artifact_value = _validate_crosswalk_decision(artifact_value)
    return run_id, artifact_role, artifact_value


def _parse_run_index_payload(
    value: object,
    manifest: SuiteManifest,
    run_key: str,
) -> tuple[str, dict[str, object], tuple[dict[str, object], ...]]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_run_index",
            "run index must be an object",
        )
    _require_exact_keys(value, _RUN_INDEX_FIELDS, "run index")
    run_id = _require_identifier(value["run_id"], "run index run_id")
    if (
        value["record_type"] != "run_index"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["suite_manifest_digest"] != manifest.digest
    ):
        raise _formal_error(
            "invalid_run_index",
            "run index binding mismatch",
        )
    reservation_ref = _parse_entry_reference(
        value["reservation"],
        "run index reservation",
    )
    artifacts_value = value["artifacts"]
    if not isinstance(artifacts_value, list):
        raise _formal_error(
            "invalid_run_index",
            "run index artifacts must be a list",
        )
    artifact_refs = tuple(
        _parse_entry_reference(item, "run index Artifact")
        for item in artifacts_value
    )
    names = tuple(item["name"] for item in artifact_refs)
    if names != tuple(sorted(set(names))):
        raise _formal_error(
            "invalid_run_index",
            "run index Artifact refs must be sorted and unique",
        )
    RunValidity.from_json(value["validity"])  # type: ignore[arg-type]
    reason = value["completion_reason"]
    if (
        not isinstance(reason, str)
        or _COMPLETION_REASON_PATTERN.fullmatch(reason) is None
    ):
        raise _formal_error(
            "invalid_run_index",
            "run index completion reason is invalid",
        )
    return run_id, reservation_ref, artifact_refs


def _reference_matches(
    reference: Mapping[str, object],
    entry: PublishedFormalEntry,
) -> bool:
    return dict(reference) == _entry_reference(entry)


def _generation_index_payload(
    manifest: SuiteManifest,
    plan: GenerationClosurePlan,
    entries: Mapping[str, PublishedFormalEntry],
    completed_run_indices: Mapping[str, PublishedFormalEntry],
    poisoned_runs: Mapping[str, tuple[PublishedFormalEntry, ...]],
    orphaned_entries: tuple[PublishedFormalEntry, ...],
) -> dict[str, object]:
    closure_entries = [
        _entry_reference(entry)
        for entry in sorted(entries.values(), key=lambda item: item.name)
    ]
    return {
        "record_type": "generation_index",
        "generation": manifest.generation,
        "generation_key": _identifier_key(manifest.generation),
        "suite_manifest_digest": manifest.digest,
        "formal_namespace_limits": (
            manifest.formal_namespace_limits.to_json()
        ),
        "included_run_ids": list(plan.included_run_ids),
        "excluded_run_ids": list(plan.excluded_run_ids),
        "completed_run_indices": [
            _entry_reference(entry)
            for entry in sorted(
                completed_run_indices.values(),
                key=lambda item: item.name,
            )
        ],
        "poisoned_runs": [
            {
                "run_id": run_id,
                "run_key": _identifier_key(run_id),
                "entries": [
                    _entry_reference(entry)
                    for entry in poisoned_runs[run_id]
                ],
            }
            for run_id in sorted(poisoned_runs)
        ],
        "orphaned_poisoned_entries": [
            _entry_reference(entry)
            for entry in orphaned_entries
        ],
        "crosswalk_decision_entries": [
            _entry_reference(entry)
            for entry in sorted(
                plan.crosswalk_decision_entries,
                key=lambda item: item.name,
            )
        ],
        "replacements": [
            {
                "source_run_id": source,
                "replacement_run_id": target,
            }
            for source, target in plan.replacements
        ],
        "closure_entries": closure_entries,
        "closure_names": [item["name"] for item in closure_entries],
    }


def _sorted_unique_identifiers(
    value: object,
    label: str,
) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise _formal_error(
            "invalid_generation_index",
            f"{label} must be a list",
        )
    identifiers = tuple(_require_identifier(item, label) for item in value)
    if identifiers != tuple(sorted(set(identifiers))):
        raise _formal_error(
            "invalid_generation_index",
            f"{label} must be sorted and unique",
        )
    return identifiers


def _parse_reference_list(
    value: object,
    label: str,
) -> tuple[dict[str, object], ...]:
    if not isinstance(value, list):
        raise _formal_error(
            "invalid_generation_index",
            f"{label} must be a list",
        )
    references = tuple(
        _parse_entry_reference(item, label)
        for item in value
    )
    names = tuple(item["name"] for item in references)
    if names != tuple(sorted(set(names))):
        raise _formal_error(
            "invalid_generation_index",
            f"{label} must be sorted and unique",
        )
    return references
