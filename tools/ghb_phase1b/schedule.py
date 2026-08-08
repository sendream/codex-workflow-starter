"""Deterministic Stage D Screen/Formal schedules."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Sequence


DEFAULT_TASKS = (
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
)
DEFAULT_ARMS = (
    "incumbent",
    "known_good",
    "known_bad",
    "no_op",
    "placebo",
)

CANDIDATE_SCREEN_SCHEDULE_RECORD_TYPE = "stage_d_screen_candidate_schedule_v1"
_E4_EXPERIMENT_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
_CANDIDATE_FREEZE_STATUS = "candidate-not-finally-frozen"
_CANDIDATE_SCHEDULE_ERROR = "Stage D candidate Screen schedule is invalid"
_ZERO_DIGEST = "sha256:" + "0" * 64
_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "freeze_status",
        "generation",
        "slot_count",
        "slots",
        "schedule_digest",
    }
)
_CANDIDATE_SLOT_FIELDS = frozenset(
    {"slot_id", "task_id", "arm", "repeat", "channel", "decision_contract"}
)


class CandidateScreenScheduleError(ValueError):
    """A dormant candidate schedule is malformed or no longer preregistered."""


class _InvalidCandidateScreenSchedule(Exception):
    """Internal fixed-message validation sentinel."""


class _DuplicateKey(Exception):
    """Internal duplicate JSON key sentinel."""


@dataclass(frozen=True, slots=True)
class TrialSpec:
    trial_id: str
    task_id: str
    arm: str
    repeat: int
    channel: str
    schedule_digest: str
    is_formal: bool


def _validate_inputs(
    generation: str,
    tasks: Sequence[str],
    arms: Sequence[str],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    task_values = tuple(tasks)
    arm_values = tuple(arms)
    if not generation or task_values != DEFAULT_TASKS or arm_values != DEFAULT_ARMS:
        raise ValueError("Stage D schedule requires the frozen g10 task and arm sets")
    return task_values, arm_values


def _hash_key(*parts: object) -> bytes:
    return hashlib.sha256("\0".join(map(str, parts)).encode("utf-8")).digest()


def _permutation(values: Sequence[str], *parts: object) -> tuple[str, ...]:
    return tuple(sorted(values, key=lambda value: (_hash_key(*parts, value), value)))


def _digest_rows(rows: Sequence[dict[str, object]]) -> str:
    payload = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _snapshot_exact_json_tree(value: object) -> object:
    """Copy exact built-in JSON without invoking caller-defined callbacks."""

    if type(value) is dict:
        snapshot: dict[str, object] = {}
        for key, child in dict.items(value):
            if type(key) is not str:
                raise _InvalidCandidateScreenSchedule
            snapshot[key] = _snapshot_exact_json_tree(child)
        return snapshot
    if type(value) is list:
        return [
            _snapshot_exact_json_tree(child) for child in list.__iter__(value)
        ]
    if value is None or type(value) in {str, int, bool}:
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise _InvalidCandidateScreenSchedule


def _candidate_canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (RecursionError, TypeError, UnicodeError, ValueError):
        raise CandidateScreenScheduleError(_CANDIDATE_SCHEDULE_ERROR) from None


def _candidate_projection(schedule: dict[str, object]) -> dict[str, object]:
    slots: list[dict[str, object]] = []
    for raw_slot in schedule["slots"]:
        slot = raw_slot.copy()
        contract = slot["decision_contract"].copy()
        contract.pop("schedule_digest", None)
        contract.pop("self_digest", None)
        slot["decision_contract"] = contract
        slots.append(slot)
    return {
        "record_type": schedule["record_type"],
        "schema_version": schedule["schema_version"],
        "freeze_status": schedule["freeze_status"],
        "generation": schedule["generation"],
        "slot_count": schedule["slot_count"],
        "slots": slots,
    }


def _candidate_projection_digest(schedule: dict[str, object]) -> str:
    return "sha256:" + hashlib.sha256(
        _candidate_canonical(_candidate_projection(schedule))
    ).hexdigest()


def _validate_candidate_builder_inputs(
    generation: object, tasks: object, arms: object
) -> None:
    if (
        type(generation) is not str
        or generation != _E4_EXPERIMENT_GENERATION
        or type(tasks) is not tuple
        or type(arms) is not tuple
        or len(tasks) != len(DEFAULT_TASKS)
        or len(arms) != len(DEFAULT_ARMS)
    ):
        raise _InvalidCandidateScreenSchedule
    task_values = tuple.__iter__(tasks)
    if any(type(value) is not str for value in task_values):
        raise _InvalidCandidateScreenSchedule
    arm_values = tuple.__iter__(arms)
    if any(type(value) is not str for value in arm_values):
        raise _InvalidCandidateScreenSchedule
    if tasks != DEFAULT_TASKS or arms != DEFAULT_ARMS:
        raise _InvalidCandidateScreenSchedule


def build_candidate_screen_schedule(
    *, generation: str, tasks: Sequence[str], arms: Sequence[str]
) -> dict[str, object]:
    """Build the dormant 40-slot candidate; this is not the Task 9 freeze."""

    try:
        from .decision_contract import build_screen_decision_contract

        _validate_candidate_builder_inputs(generation, tasks, arms)
        provisional_slots: list[dict[str, object]] = []
        for task_id in DEFAULT_TASKS:
            for arm in DEFAULT_ARMS:
                provisional_slots.append(
                    {
                        "slot_id": f"{generation}/screen/r1/{task_id}/{arm}",
                        "task_id": task_id,
                        "arm": arm,
                        "repeat": 1,
                        "channel": "screen",
                        "decision_contract": build_screen_decision_contract(
                            task_id=task_id,
                            arm=arm,
                            schedule_digest=_ZERO_DIGEST,
                        ),
                    }
                )
        provisional: dict[str, object] = {
            "record_type": CANDIDATE_SCREEN_SCHEDULE_RECORD_TYPE,
            "schema_version": 1,
            "freeze_status": _CANDIDATE_FREEZE_STATUS,
            "generation": generation,
            "slot_count": 40,
            "slots": provisional_slots,
            "schedule_digest": _ZERO_DIGEST,
        }
        schedule_digest = _candidate_projection_digest(provisional)
        slots: list[dict[str, object]] = []
        for slot in provisional_slots:
            slots.append(
                {
                    **{key: value for key, value in slot.items() if key != "decision_contract"},
                    "decision_contract": build_screen_decision_contract(
                        task_id=slot["task_id"],
                        arm=slot["arm"],
                        schedule_digest=schedule_digest,
                    ),
                }
            )
        record = {**provisional, "slots": slots, "schedule_digest": schedule_digest}
        return validate_candidate_screen_schedule(record)
    except CandidateScreenScheduleError:
        raise
    except Exception:
        raise CandidateScreenScheduleError(_CANDIDATE_SCHEDULE_ERROR) from None


def validate_candidate_screen_schedule(value: object) -> dict[str, object]:
    """Validate exact order, uniqueness, preregistration, and all digests."""

    try:
        from .decision_contract import validate_screen_decision_contract

        snapshot = _snapshot_exact_json_tree(value)
        if type(snapshot) is not dict or set(snapshot) != _CANDIDATE_FIELDS:
            raise _InvalidCandidateScreenSchedule
        schedule = snapshot
        if (
            type(schedule["record_type"]) is not str
            or schedule["record_type"] != CANDIDATE_SCREEN_SCHEDULE_RECORD_TYPE
            or type(schedule["schema_version"]) is not int
            or schedule["schema_version"] != 1
            or type(schedule["freeze_status"]) is not str
            or schedule["freeze_status"] != _CANDIDATE_FREEZE_STATUS
            or type(schedule["generation"]) is not str
            or schedule["generation"] != _E4_EXPERIMENT_GENERATION
            or type(schedule["slot_count"]) is not int
            or schedule["slot_count"] != 40
            or type(schedule["slots"]) is not list
            or len(schedule["slots"]) != 40
            or type(schedule["schedule_digest"]) is not str
        ):
            raise _InvalidCandidateScreenSchedule
        expected_pairs = [
            (task_id, arm) for task_id in DEFAULT_TASKS for arm in DEFAULT_ARMS
        ]
        slot_ids: set[str] = set()
        for index, raw_slot in enumerate(schedule["slots"]):
            if type(raw_slot) is not dict or set(raw_slot) != _CANDIDATE_SLOT_FIELDS:
                raise _InvalidCandidateScreenSchedule
            slot = raw_slot
            task_id, arm = expected_pairs[index]
            expected_slot_id = (
                f"{_E4_EXPERIMENT_GENERATION}/screen/r1/{task_id}/{arm}"
            )
            if (
                type(slot["slot_id"]) is not str
                or slot["slot_id"] != expected_slot_id
                or type(slot["task_id"]) is not str
                or slot["task_id"] != task_id
                or type(slot["arm"]) is not str
                or slot["arm"] != arm
                or type(slot["repeat"]) is not int
                or slot["repeat"] != 1
                or type(slot["channel"]) is not str
                or slot["channel"] != "screen"
                or slot["slot_id"] in slot_ids
            ):
                raise _InvalidCandidateScreenSchedule
            slot_ids.add(slot["slot_id"])
            contract = validate_screen_decision_contract(slot["decision_contract"])
            if (
                contract["task_id"] != task_id
                or contract["arm"] != arm
                or contract["schedule_digest"] != schedule["schedule_digest"]
            ):
                raise _InvalidCandidateScreenSchedule
            slot["decision_contract"] = contract
        if len(slot_ids) != 40:
            raise _InvalidCandidateScreenSchedule
        expected_digest = _candidate_projection_digest(schedule)
        if schedule["schedule_digest"] != expected_digest:
            raise _InvalidCandidateScreenSchedule
        return schedule
    except CandidateScreenScheduleError:
        raise
    except Exception:
        raise CandidateScreenScheduleError(_CANDIDATE_SCHEDULE_ERROR) from None


def candidate_screen_schedule_digest(value: object) -> str:
    """Return the canonical candidate schedule digest after full validation."""

    return str(validate_candidate_screen_schedule(value)["schedule_digest"])


def candidate_screen_schedule_canonical_bytes(value: object) -> bytes:
    """Return canonical JSON only for a fully valid dormant candidate."""

    return _candidate_canonical(validate_candidate_screen_schedule(value))


def _closed_candidate_json_object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise _DuplicateKey
        result[key] = value
    return result


def parse_candidate_screen_schedule(payload: bytes) -> dict[str, object]:
    """Parse exact canonical candidate bytes without freezing or wiring them."""

    try:
        if type(payload) is not bytes or not payload or len(payload) > 262144:
            raise _InvalidCandidateScreenSchedule
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_closed_candidate_json_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                _InvalidCandidateScreenSchedule()
            ),
        )
        snapshot = _snapshot_exact_json_tree(decoded)
        if type(snapshot) is not dict or _candidate_canonical(snapshot) != payload:
            raise _InvalidCandidateScreenSchedule
        return validate_candidate_screen_schedule(snapshot)
    except CandidateScreenScheduleError:
        raise
    except Exception:
        raise CandidateScreenScheduleError(_CANDIDATE_SCHEDULE_ERROR) from None


def _build(
    *, generation: str, tasks: Sequence[str], arms: Sequence[str], formal: bool
) -> tuple[TrialSpec, ...]:
    task_values, arm_values = _validate_inputs(generation, tasks, arms)
    repeats = (1, 2, 3) if formal else (1,)
    rows: list[dict[str, object]] = []
    for repeat in repeats:
        selected_tasks = (
            task_values
            if repeat in {1, 2} and not formal
            else (
                task_values
                if repeat == 1
                else _permutation(task_values, generation, "task", repeat)
            )
        )
        for task_id in selected_tasks:
            selected_arms = (
                arm_values
                if not formal or repeat == 1
                else (
                    tuple(reversed(arm_values))
                    if repeat == 2
                    else _permutation(arm_values, generation, task_id, repeat)
                )
            )
            for arm in selected_arms:
                rows.append(
                    {
                        "task_id": task_id,
                        "arm": arm,
                        "repeat": repeat,
                        "channel": "formal" if formal else "screen",
                    }
                )
    schedule_digest = _digest_rows(rows)
    return tuple(
        TrialSpec(
            trial_id=(
                f"{generation}/{('formal' if formal else 'screen')}/"
                f"r{row['repeat']}/{row['task_id']}/{row['arm']}"
            ),
            task_id=str(row["task_id"]),
            arm=str(row["arm"]),
            repeat=int(row["repeat"]),
            channel=str(row["channel"]),
            schedule_digest=schedule_digest,
            is_formal=formal,
        )
        for row in rows
    )


def build_screen_schedule(
    *, generation: str, tasks: Sequence[str], arms: Sequence[str]
) -> tuple[TrialSpec, ...]:
    return _build(generation=generation, tasks=tasks, arms=arms, formal=False)


def build_formal_schedule(
    *, generation: str, tasks: Sequence[str], arms: Sequence[str]
) -> tuple[TrialSpec, ...]:
    return _build(generation=generation, tasks=tasks, arms=arms, formal=True)


__all__ = [
    "CANDIDATE_SCREEN_SCHEDULE_RECORD_TYPE",
    "CandidateScreenScheduleError",
    "DEFAULT_ARMS",
    "DEFAULT_TASKS",
    "TrialSpec",
    "build_candidate_screen_schedule",
    "build_formal_schedule",
    "build_screen_schedule",
    "candidate_screen_schedule_canonical_bytes",
    "candidate_screen_schedule_digest",
    "parse_candidate_screen_schedule",
    "validate_candidate_screen_schedule",
]
