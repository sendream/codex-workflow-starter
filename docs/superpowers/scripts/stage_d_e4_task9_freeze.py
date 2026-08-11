#!/usr/bin/env python3
"""Build Task9 local-only source, schedule, and ledger-header freeze artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


TASK8_8_REVIEWED_COMMIT = "a403161c9a8275b8202a2bbca39edc70711b1736"
TASK8_8_REVIEWED_TREE = "dee41ecd3896bd82226e2d969b1f9fe2fddc1eb3"
TASK8_8_ARTIFACT = Path(
    "docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json"
)
SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
ARTIFACT_NAMES = (
    "stage-d-e4-task9-source-freeze.json",
    "stage-d-e4-task9-screen-schedule-freeze.json",
    "stage-d-e4-task9-canary-ledger-header.json",
    "stage-d-e4-task9-screen-ledger-header.json",
)


class Task9FreezeError(RuntimeError):
    """The local Task9 freeze inputs are not the exact reviewed candidate."""


def _load_project_dependencies() -> dict[str, object]:
    original_path = list(sys.path)
    try:
        if str(_REPOSITORY_ROOT) not in sys.path:
            sys.path.insert(0, str(_REPOSITORY_ROOT))
        from tools.ghb_phase1b.authorization import (
            _validate_dormant_e4_ledger_header,
        )
        from tools.ghb_phase1b.frozen_inputs import (
            stage_d_protocol_closure_digest,
            stage_d_protocol_closure_record_at_tree,
            stage_d_protocol_selector_change_record,
        )
        from tools.ghb_phase1b.generation_contract import E4_SOL_HIGH_GENERATION
        from tools.ghb_phase1b.schedule import (
            DEFAULT_ARMS,
            DEFAULT_TASKS,
            build_candidate_screen_schedule,
            validate_candidate_screen_schedule,
        )
    finally:
        sys.path[:] = original_path
    return {
        "closure_digest": stage_d_protocol_closure_digest,
        "closure_record_at_tree": stage_d_protocol_closure_record_at_tree,
        "selector_change_record": stage_d_protocol_selector_change_record,
        "generation": E4_SOL_HIGH_GENERATION,
        "default_arms": DEFAULT_ARMS,
        "default_tasks": DEFAULT_TASKS,
        "build_schedule": build_candidate_screen_schedule,
        "validate_schedule": validate_candidate_screen_schedule,
        "validate_header": _validate_dormant_e4_ledger_header,
    }


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise Task9FreezeError("Task9 freeze value is not canonical JSON") from error


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _git(root: Path, *arguments: str) -> str:
    environment = os.environ.copy()
    environment["GIT_NO_REPLACE_OBJECTS"] = "1"
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *arguments],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
        )
        return completed.stdout.decode("ascii").strip()
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        raise Task9FreezeError("Task9 freeze Git object check failed") from error


def _load_exact_json(path: Path) -> object:
    try:
        return json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError, UnicodeError) as error:
        raise Task9FreezeError("Task9 freeze prerequisite artifact is invalid") from error


def _self_bound(record: dict[str, object]) -> dict[str, object]:
    body = {key: value for key, value in record.items() if key != "self_digest"}
    return {**record, "self_digest": _digest(body)}


def _ledger_header(
    *, phase: str, schedule: dict[str, object] | None, dependencies: dict[str, object]
) -> dict[str, object]:
    generation = dependencies["generation"]
    assert type(generation) is str
    if phase == "canary":
        schedule_slots = [f"{generation}/canary/1"]
        schedule_digest = _digest(
            {
                "authorization_phase": "canary",
                "schedule_slots": schedule_slots,
            }
        )
        phase_cap, prior_calls, attempt_cap, replacement_cap = (1, 0, 1, 0)
    elif phase == "screen" and type(schedule) is dict:
        raw_slots = schedule.get("slots")
        if type(raw_slots) is not list:
            raise Task9FreezeError("Task9 Screen schedule has no exact slots")
        schedule_slots = [slot["slot_id"] for slot in raw_slots]
        schedule_digest = schedule["schedule_digest"]
        phase_cap, prior_calls, attempt_cap, replacement_cap = (40, 1, 80, 1)
    else:
        raise Task9FreezeError("Task9 ledger phase is invalid")
    header: dict[str, object] = {
        "record_type": "stage_d_generation_phase_execution_ledger_header_v1",
        "schema_version": 1,
        "experiment_generation": generation,
        "authorization_phase": phase,
        "schedule_slots": schedule_slots,
        "schedule_digest": schedule_digest,
        "phase_model_call_cap": phase_cap,
        "generation_model_call_cap": 41,
        "generation_call_count_before_phase": prior_calls,
        "attempt_record_cap": attempt_cap,
        "per_slot_replacement_cap": replacement_cap,
        "dormant_only": True,
        "self_digest": "",
    }
    header["self_digest"] = _digest(
        {key: value for key, value in header.items() if key != "self_digest"}
    )
    validate_header = dependencies["validate_header"]
    if not callable(validate_header):
        raise Task9FreezeError("Task9 header validator is unavailable")
    return validate_header(header, phase=phase, schedule=schedule)


def _ledger_freeze(
    *, phase: str, phase_id: str, header: dict[str, object]
) -> dict[str, object]:
    return _self_bound(
        {
            "record_type": "stage_d_e4_task9_ledger_header_freeze_v1",
            "schema_version": 1,
            "authorization_phase": phase,
            "phase_id": phase_id,
            "phase_state": "unopened",
            "ledger_header": header,
            "ledger_header_digest": header["self_digest"],
            "permit_digest": None,
            "issue_event_digest": None,
            "first_reservation_intent_digest": None,
            "permit_consume_marker_self_digest": None,
            "self_digest": "",
        }
    )


def _schedule_freeze(
    dependencies: dict[str, object],
) -> tuple[dict[str, object], dict[str, object]]:
    build_schedule = dependencies["build_schedule"]
    validate_schedule = dependencies["validate_schedule"]
    generation = dependencies["generation"]
    if not callable(build_schedule) or not callable(validate_schedule) or type(generation) is not str:
        raise Task9FreezeError("Task9 schedule dependencies are unavailable")
    first = validate_schedule(
        build_schedule(
            generation=generation,
            tasks=dependencies["default_tasks"],
            arms=dependencies["default_arms"],
        )
    )
    second = validate_schedule(
        build_schedule(
            generation=generation,
            tasks=dependencies["default_tasks"],
            arms=dependencies["default_arms"],
        )
    )
    if _canonical(first) != _canonical(second):
        raise Task9FreezeError("Task9 Screen schedule fresh rebuild drifted")
    outer = _self_bound(
        {
            "record_type": "stage_d_e4_task9_screen_schedule_freeze_v1",
            "schema_version": 1,
            "authorization_phase": "screen",
            "experiment_generation": generation,
            "slot_count": 40,
            "candidate_schedule": first,
            "candidate_schedule_record_digest": _digest(first),
            "schedule_digest": first["schedule_digest"],
            "self_digest": "",
        }
    )
    return first, outer


def build_artifacts(
    *, source_root: Path, task8_8_commit: str, task8_8_tree: str
) -> dict[str, dict[str, object]]:
    dependencies = _load_project_dependencies()
    root = source_root.resolve(strict=True)
    if task8_8_commit != TASK8_8_REVIEWED_COMMIT or task8_8_tree != TASK8_8_REVIEWED_TREE:
        raise Task9FreezeError("Task9 baseline is not the exact reviewed Task8.8")
    if _git(root, "rev-parse", "--verify", f"{task8_8_commit}^{{commit}}") != task8_8_commit:
        raise Task9FreezeError("Task9 Task8.8 commit is not exact")
    if _git(root, "rev-parse", f"{task8_8_commit}^{{tree}}") != task8_8_tree:
        raise Task9FreezeError("Task9 Task8.8 commit/tree mismatch")
    if _git(root, "diff", "--name-only", "--", *SELECTOR_PATHS):
        raise Task9FreezeError("Task9 selector worktree differs from the staged candidate")
    staged_selectors = tuple(
        line
        for line in _git(
            root, "diff", "--cached", "--name-only", task8_8_commit, "--", *SELECTOR_PATHS
        ).splitlines()
        if line
    )
    if staged_selectors != SELECTOR_PATHS:
        raise Task9FreezeError("Task9 staged selector set is not exact")
    staged_tree = _git(root, "write-tree")

    baseline_artifact = _load_exact_json(root / TASK8_8_ARTIFACT)
    closure_record_at_tree = dependencies["closure_record_at_tree"]
    closure_digest = dependencies["closure_digest"]
    selector_change_record = dependencies["selector_change_record"]
    if not callable(closure_record_at_tree) or not callable(closure_digest) or not callable(selector_change_record):
        raise Task9FreezeError("Task9 closure dependencies are unavailable")
    baseline_closure = closure_record_at_tree(root, task8_8_tree)
    baseline_digest = closure_digest(baseline_closure)
    if type(baseline_artifact) is not dict or (
        baseline_artifact.get("protocol_closure_record") != baseline_closure
        or baseline_artifact.get("protocol_closure_digest") != baseline_digest
    ):
        raise Task9FreezeError("Task9 baseline artifact does not bind reviewed Task8.8")
    selector_record = selector_change_record(root, task8_8_tree, staged_tree)
    post_switch_closure = closure_record_at_tree(root, staged_tree)
    source_freeze = {
        "task8_8_baseline_commit_oid": task8_8_commit,
        "task8_8_baseline_tree_oid": task8_8_tree,
        "task8_8_baseline_protocol_closure_record": baseline_closure,
        "task8_8_baseline_protocol_closure_digest": baseline_digest,
        "task9_selector_change_record": selector_record,
        "task9_selector_change_digest": closure_digest(selector_record),
        "task9_post_switch_protocol_closure_record": post_switch_closure,
        "task9_post_switch_protocol_closure_digest": (
            closure_digest(post_switch_closure)
        ),
    }

    schedule, schedule_freeze = _schedule_freeze(dependencies)
    canary_header = _ledger_header(
        phase="canary", schedule=None, dependencies=dependencies
    )
    screen_header = _ledger_header(
        phase="screen", schedule=schedule, dependencies=dependencies
    )
    generation = dependencies["generation"]
    assert type(generation) is str
    return {
        ARTIFACT_NAMES[0]: source_freeze,
        ARTIFACT_NAMES[1]: schedule_freeze,
        ARTIFACT_NAMES[2]: _ledger_freeze(
            phase="canary",
            phase_id=f"{generation}/canary",
            header=canary_header,
        ),
        ARTIFACT_NAMES[3]: _ledger_freeze(
            phase="screen",
            phase_id=f"{generation}/screen",
            header=screen_header,
        ),
    }


def _publish_atomic(directory: Path, name: str, value: object) -> None:
    payload = _canonical(value)
    destination = directory / name
    if destination.exists():
        if destination.is_file() and not destination.is_symlink() and destination.read_bytes() == payload:
            return
        raise Task9FreezeError(f"Task9 artifact already exists with different bytes: {name}")
    temporary = directory / f".{name}.{uuid.uuid4().hex}.tmp"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=True) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        directory_descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_descriptor)
        finally:
            os.close(directory_descriptor)
    finally:
        if temporary.exists():
            temporary.unlink()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--task8-8-commit", required=True)
    parser.add_argument("--task8-8-tree", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    arguments = parser.parse_args()
    output = arguments.output_dir.resolve(strict=True)
    if not output.is_dir() or output.is_symlink():
        raise Task9FreezeError("Task9 output directory must be an existing directory")
    artifacts = build_artifacts(
        source_root=arguments.source_root,
        task8_8_commit=arguments.task8_8_commit,
        task8_8_tree=arguments.task8_8_tree,
    )
    for name in ARTIFACT_NAMES:
        _publish_atomic(output, name, artifacts[name])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
