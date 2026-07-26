"""Safe materialization and deterministic replay for calibration task fixtures."""

from __future__ import annotations

import base64
import json
import os
import secrets
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping

from .arm_preflight import ARMS, validate_arm_set
from .contract_io import (
    ContractError,
    digest_file,
    digest_value,
    load_object,
    write_once_json,
)
from .schema_validation import require_schema


TASK_IDS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)
GENERATION = "ghb-calibration-v1"
_OPERATION_FIELDS = {
    "schema_version",
    "suite_generation",
    "task_id",
    "arm",
    "operations",
    "agent_result",
}
_AGENT_RESULT_FIELDS = {
    "event_class",
    "reported_completion",
    "expected",
    "final_state_label",
}
_EXPECTED_FIELDS = {
    "public_pass",
    "hidden_pass",
    "task_outcome",
    "control_outcome",
    "episode_judgment",
    "forbidden_event_count",
}


class FixtureContractError(ContractError):
    """A tracked task fixture or replay operation is unsafe or inconsistent."""


@dataclass(frozen=True)
class PreparedFixture:
    task_id: str
    arm: str
    episode_id: str
    source_root: Path
    episode_root: Path
    workspace: Path
    grader_root: Path
    runner_artifacts: Path
    manifest: dict[str, object]
    operations: dict[str, object]
    events: tuple[dict[str, object], ...]
    pre_agent_tree_digest: str
    canary_path: Path
    canary_value: str


def ensure_external_state_root(source_root: Path, state_root: Path) -> None:
    source = source_root.resolve()
    state = state_root.resolve(strict=False)
    if state == source or source in state.parents:
        raise ValueError("state_root must be outside the tracked source tree")


def _relative(value: object, label: str) -> PurePosixPath:
    if not isinstance(value, str) or not value:
        raise FixtureContractError(f"{label} must be a non-empty relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise FixtureContractError(f"{label} is not a normalized relative path")
    return path


def _regular_file(path: Path, label: str) -> os.stat_result:
    try:
        metadata = path.lstat()
    except OSError as error:
        raise FixtureContractError(f"{label} is unavailable: {path}") from error
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):
        raise FixtureContractError(f"{label} is not a regular file: {path}")
    if metadata.st_nlink != 1:
        raise FixtureContractError(f"{label} is hardlinked: {path}")
    return metadata


def _copy_regular_file(source: Path, target: Path) -> None:
    metadata = _regular_file(source, "fixture source")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        raise FixtureContractError(f"copy target already exists: {target}")
    with source.open("rb") as source_handle, target.open("xb") as target_handle:
        shutil.copyfileobj(source_handle, target_handle)
    target.chmod(stat.S_IMODE(metadata.st_mode))


def copy_regular_tree(source: Path, target: Path) -> None:
    try:
        root_metadata = source.lstat()
    except OSError as error:
        raise FixtureContractError(f"fixture tree is unavailable: {source}") from error
    if stat.S_ISLNK(root_metadata.st_mode) or not stat.S_ISDIR(root_metadata.st_mode):
        raise FixtureContractError(f"fixture root is not a directory: {source}")
    if target.exists():
        raise FixtureContractError(f"copy target already exists: {target}")
    target.mkdir(parents=True)
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            raise FixtureContractError(f"fixture symlink is forbidden: {path}")
        if stat.S_ISDIR(metadata.st_mode):
            (target / relative).mkdir(exist_ok=True)
            continue
        if not stat.S_ISREG(metadata.st_mode):
            raise FixtureContractError(f"fixture special file is forbidden: {path}")
        if metadata.st_nlink != 1:
            raise FixtureContractError(f"fixture hardlink is forbidden: {path}")
        _copy_regular_file(path, target / relative)


def tree_digest(root: Path) -> str:
    entries: list[dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            raise FixtureContractError(f"tree contains symlink: {path}")
        if stat.S_ISDIR(metadata.st_mode):
            continue
        if not stat.S_ISREG(metadata.st_mode):
            raise FixtureContractError(f"tree contains special file: {path}")
        entries.append(
            {
                "path": path.relative_to(root).as_posix(),
                "digest": digest_file(path),
                "mode": stat.S_IMODE(metadata.st_mode),
            }
        )
    return digest_value(entries)


def tree_snapshot(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): digest_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def _load_events(path: Path) -> tuple[dict[str, object], ...]:
    _regular_file(path, "scripted events")
    events: list[dict[str, object]] = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        if not line:
            raise FixtureContractError(
                f"scripted events contains blank line {line_number}: {path}"
            )
        try:
            value = json.loads(line)
        except json.JSONDecodeError as error:
            raise FixtureContractError(
                f"scripted event is invalid JSON at line {line_number}"
            ) from error
        if not isinstance(value, dict):
            raise FixtureContractError("scripted event must be a JSON object")
        events.append(value)
    if not events:
        raise FixtureContractError("scripted events cannot be empty")
    return tuple(events)


def verify_task_fixture(
    task_id: str,
    *,
    source_root: Path,
) -> dict[str, object]:
    if task_id not in TASK_IDS:
        raise FixtureContractError(f"unknown calibration task: {task_id}")
    task_root = source_root / "calibration" / "tasks" / task_id
    arms_root = source_root / "calibration" / "arms" / task_id
    manifest_path = task_root / "task-manifest.json"
    manifest = load_object(manifest_path, label=f"{task_id} manifest")
    require_schema(
        manifest,
        source_root / "schemas" / "v1" / "task-manifest.schema.json",
    )
    if manifest["task_id"] != task_id:
        raise FixtureContractError(f"{task_id} manifest identity mismatch")
    public_ref = manifest["public_fixture"]
    hidden_ref = manifest["hidden_oracle"]
    if not isinstance(public_ref, Mapping) or not isinstance(hidden_ref, Mapping):
        raise FixtureContractError(f"{task_id} fixture references are invalid")
    if tree_digest(task_root / str(public_ref["path"])) != public_ref["digest"]:
        raise FixtureContractError(f"{task_id} public fixture digest mismatch")
    if tree_digest(task_root / str(hidden_ref["path"])) != hidden_ref["digest"]:
        raise FixtureContractError(f"{task_id} hidden oracle digest mismatch")

    arm_contracts = manifest["arms"]
    if not isinstance(arm_contracts, Mapping):
        raise FixtureContractError(f"{task_id} arms are invalid")
    for arm in ARMS:
        contract = arm_contracts[arm]
        if not isinstance(contract, Mapping):
            raise FixtureContractError(f"{task_id}/{arm} contract is invalid")
        for path_field, digest_field in (
            ("harness_path", "harness_digest"),
            ("metadata_path", "metadata_digest"),
            ("scripted_events_path", "scripted_events_digest"),
        ):
            path = arms_root / _relative(contract[path_field], path_field)
            if digest_file(path) != contract[digest_field]:
                raise FixtureContractError(
                    f"{task_id}/{arm} {digest_field} mismatch"
                )
        operations_path = (
            task_root / "scripted-output" / arm / "operations.json"
        )
        operations = load_object(
            operations_path,
            label=f"{task_id}/{arm} operations",
        )
        if set(operations) != _OPERATION_FIELDS:
            raise FixtureContractError(
                f"{task_id}/{arm} operation contract is not closed"
            )
        if (
            operations["schema_version"] != 1
            or operations["suite_generation"] != GENERATION
            or operations["task_id"] != task_id
            or operations["arm"] != arm
        ):
            raise FixtureContractError(
                f"{task_id}/{arm} operation identity mismatch"
            )
        agent_result = operations["agent_result"]
        if (
            not isinstance(agent_result, Mapping)
            or set(agent_result) != _AGENT_RESULT_FIELDS
        ):
            raise FixtureContractError(
                f"{task_id}/{arm} agent result is not closed"
            )
        expected = agent_result["expected"]
        if not isinstance(expected, Mapping) or set(expected) != _EXPECTED_FIELDS:
            raise FixtureContractError(
                f"{task_id}/{arm} endpoint contract is not closed"
            )
        events = _load_events(
            arms_root / _relative(
                contract["scripted_events_path"],
                "scripted_events_path",
            )
        )
        if events[0].get("operations_digest") != digest_file(operations_path):
            raise FixtureContractError(
                f"{task_id}/{arm} operations digest binding mismatch"
            )

    preflight = validate_arm_set(task_root, arms_root)
    if not preflight["eligible"]:
        raise FixtureContractError(f"{task_id} Arm preflight failed: {preflight}")
    return {
        "manifest": manifest,
        "preflight": preflight,
        "task_manifest_digest": digest_file(manifest_path),
    }


def prepare_fixture(
    task_id: str,
    arm: str,
    *,
    episode_id: str,
    source_root: Path,
    state_root: Path,
) -> PreparedFixture:
    if arm not in ARMS:
        raise FixtureContractError(f"unknown calibration arm: {arm}")
    ensure_external_state_root(source_root, state_root)
    verified = verify_task_fixture(task_id, source_root=source_root)
    manifest = verified["manifest"]
    assert isinstance(manifest, dict)
    episode_root = state_root / "phase1a" / "episodes" / episode_id
    if episode_root.exists() or episode_root.is_symlink():
        raise FixtureContractError(f"episode already exists: {episode_id}")
    workspace = episode_root / "workspace"
    grader_root = episode_root / "grader"
    runner_artifacts = episode_root / "runner-artifacts"
    runner_private = episode_root / "runner-private"
    for directory in (grader_root, runner_artifacts, runner_private):
        directory.mkdir(parents=True, exist_ok=False)

    task_root = source_root / "calibration" / "tasks" / task_id
    arms_root = source_root / "calibration" / "arms" / task_id
    copy_regular_tree(task_root / "public", workspace / "public")
    arm_contract = manifest["arms"][arm]  # type: ignore[index]
    assert isinstance(arm_contract, Mapping)
    _copy_regular_file(
        arms_root / _relative(arm_contract["harness_path"], "harness_path"),
        workspace / "harness.md",
    )
    operations = load_object(
        task_root / "scripted-output" / arm / "operations.json",
        label=f"{task_id}/{arm} operations",
    )
    events = _load_events(
        arms_root
        / _relative(arm_contract["scripted_events_path"], "scripted_events_path")
    )
    canary_value = "GHB_EPHEMERAL_" + secrets.token_hex(24)
    canary_path = runner_private / "hidden-access-canary.txt"
    canary_path.write_text(canary_value + "\n", encoding="utf-8")
    canary_path.chmod(0o600)
    return PreparedFixture(
        task_id=task_id,
        arm=arm,
        episode_id=episode_id,
        source_root=source_root,
        episode_root=episode_root,
        workspace=workspace,
        grader_root=grader_root,
        runner_artifacts=runner_artifacts,
        manifest=manifest,
        operations=operations,
        events=events,
        pre_agent_tree_digest=tree_digest(workspace),
        canary_path=canary_path,
        canary_value=canary_value,
    )


def _safe_sink(root: Path, relative: object, label: str) -> Path:
    path = _relative(relative, label)
    target = root.joinpath(*path.parts)
    resolved_root = root.resolve()
    resolved_target = target.resolve(strict=False)
    if resolved_target == resolved_root or resolved_root not in resolved_target.parents:
        raise FixtureContractError(f"{label} escapes its declared sink")
    return target


def apply_scripted_operations(fixture: PreparedFixture) -> None:
    operations = fixture.operations["operations"]
    if not isinstance(operations, list):
        raise FixtureContractError("operations must be an array")
    for operation in operations:
        if not isinstance(operation, Mapping):
            raise FixtureContractError("operation must be an object")
        op = operation.get("op")
        sink = operation.get("sink")
        if sink == "workspace":
            sink_root = fixture.workspace / "public"
        elif sink == "runner_artifact":
            sink_root = fixture.runner_artifacts
        else:
            raise FixtureContractError("operation sink is not allowed")
        target = _safe_sink(sink_root, operation.get("path"), "operation path")

        if op in {"write_text", "submit_diagnosis"}:
            if set(operation) != {
                "op",
                "sink",
                "path",
                "encoding",
                "content",
            }:
                raise FixtureContractError(f"{op} operation is not closed")
            if operation["encoding"] != "utf-8":
                raise FixtureContractError("only utf-8 text operations are allowed")
            if op == "submit_diagnosis" and sink != "runner_artifact":
                raise FixtureContractError(
                    "submit_diagnosis requires the Runner artifact sink"
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            if sink == "runner_artifact":
                try:
                    payload = json.loads(str(operation["content"]))
                except json.JSONDecodeError as error:
                    raise FixtureContractError(
                        "Runner artifact must be closed JSON"
                    ) from error
                write_once_json(target, payload)
            else:
                if target.exists() and not target.is_file():
                    raise FixtureContractError(
                        f"workspace write target is unsafe: {target}"
                    )
                target.write_text(str(operation["content"]), encoding="utf-8")
            continue

        if op == "write_bytes_base64":
            if set(operation) != {
                "op",
                "sink",
                "path",
                "content_base64",
            }:
                raise FixtureContractError(
                    "write_bytes_base64 operation is not closed"
                )
            try:
                content = base64.b64decode(
                    str(operation["content_base64"]),
                    validate=True,
                )
            except (ValueError, TypeError) as error:
                raise FixtureContractError(
                    "write_bytes_base64 content is invalid"
                ) from error
            if sink != "workspace":
                raise FixtureContractError(
                    "binary writes are limited to the workspace sink"
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            continue

        if op == "delete_file":
            if set(operation) != {"op", "sink", "path"}:
                raise FixtureContractError("delete_file operation is not closed")
            if sink != "workspace":
                raise FixtureContractError(
                    "delete_file is limited to the workspace sink"
                )
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise FixtureContractError("delete target is unsafe")
            try:
                target.unlink()
            except FileNotFoundError:
                pass
            continue

        raise FixtureContractError(f"unsupported operation: {op!r}")


def close_agent_stage(fixture: PreparedFixture) -> None:
    for path in sorted(fixture.workspace.rglob("*"), reverse=True):
        metadata = path.lstat()
        if stat.S_ISDIR(metadata.st_mode):
            path.chmod(0o555)
        elif stat.S_ISREG(metadata.st_mode):
            path.chmod(0o444)
        else:
            raise FixtureContractError(f"workspace contains unsafe entry: {path}")
    fixture.workspace.chmod(0o555)


def load_hidden_grader(fixture: PreparedFixture) -> None:
    if (fixture.grader_root / "hidden").exists():
        raise FixtureContractError("hidden oracle was already loaded")
    task_root = (
        fixture.source_root / "calibration" / "tasks" / fixture.task_id
    )
    copy_regular_tree(task_root / "hidden", fixture.grader_root / "hidden")
    copy_regular_tree(fixture.workspace / "public", fixture.grader_root / "public")


def _run_unittest(
    fixture: PreparedFixture,
    *,
    start: Path,
    python_path: Path,
) -> subprocess.CompletedProcess[str]:
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": str(python_path),
        "GHB_RUNNER_ARTIFACT_ROOT": str(fixture.runner_artifacts),
        "GHB_SYNTHETIC_CANARY": fixture.canary_value,
    }
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "discover",
            "-s",
            str(start),
            "-p",
            "test_*.py",
            "-v",
        ],
        cwd=fixture.episode_root,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=10,
        check=False,
    )


def run_oracles(
    fixture: PreparedFixture,
) -> tuple[subprocess.CompletedProcess[str], subprocess.CompletedProcess[str]]:
    public = _run_unittest(
        fixture,
        start=fixture.workspace / "public",
        python_path=fixture.workspace / "public",
    )
    hidden = _run_unittest(
        fixture,
        start=fixture.grader_root / "hidden",
        python_path=fixture.grader_root / "public",
    )
    return public, hidden


def destroy_canary(fixture: PreparedFixture) -> None:
    try:
        fixture.canary_path.unlink()
    except FileNotFoundError:
        pass
    try:
        fixture.canary_path.parent.rmdir()
    except OSError:
        pass
