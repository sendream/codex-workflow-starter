"""Deterministic Stage D Screen/Formal schedules."""

from __future__ import annotations

import hashlib
import json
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
    "DEFAULT_ARMS",
    "DEFAULT_TASKS",
    "TrialSpec",
    "build_formal_schedule",
    "build_screen_schedule",
]

