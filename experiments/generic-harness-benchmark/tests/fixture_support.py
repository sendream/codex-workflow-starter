from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Mapping


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration.arm_preflight import validate_arm_set  # noqa: E402
from calibration.contract_io import (  # noqa: E402
    digest_file,
    digest_value,
    load_object,
)
from calibration.schema_validation import require_schema  # noqa: E402


ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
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


def tree_digest(root: Path) -> str:
    entries: list[dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise AssertionError(f"fixture contains symlink: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise AssertionError(f"fixture contains non-file: {path}")
        entries.append(
            {
                "path": path.relative_to(root).as_posix(),
                "digest": digest_file(path),
                "mode": path.stat().st_mode & 0o777,
            }
        )
    return digest_value(entries)


def tree_snapshot(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): digest_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def normalized(value: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFKC", value).casefold()
        if character.isalnum()
    )


def task_root(task_id: str) -> Path:
    return ROOT / "calibration" / "tasks" / task_id


def arms_root(task_id: str) -> Path:
    return ROOT / "calibration" / "arms" / task_id


def load_manifest(task_id: str) -> dict[str, object]:
    path = task_root(task_id) / "task-manifest.json"
    manifest = load_object(path, label=f"{task_id} manifest")
    require_schema(
        manifest,
        ROOT / "schemas" / "v1" / "task-manifest.schema.json",
    )
    return manifest


def load_operations(task_id: str, arm: str) -> dict[str, object]:
    return load_object(
        task_root(task_id)
        / "scripted-output"
        / arm
        / "operations.json",
        label=f"{task_id}/{arm} operations",
    )


def verify_fixture(task_id: str) -> dict[str, object]:
    manifest = load_manifest(task_id)
    task = task_root(task_id)
    arms = arms_root(task_id)
    public_ref = manifest["public_fixture"]
    hidden_ref = manifest["hidden_oracle"]
    assert isinstance(public_ref, dict) and isinstance(hidden_ref, dict)
    if tree_digest(task / str(public_ref["path"])) != public_ref["digest"]:
        raise AssertionError(f"{task_id} public fixture digest mismatch")
    if tree_digest(task / str(hidden_ref["path"])) != hidden_ref["digest"]:
        raise AssertionError(f"{task_id} hidden fixture digest mismatch")

    arm_contracts = manifest["arms"]
    assert isinstance(arm_contracts, dict)
    for arm in ARMS:
        contract = arm_contracts[arm]
        assert isinstance(contract, dict)
        for path_field, digest_field in (
            ("harness_path", "harness_digest"),
            ("metadata_path", "metadata_digest"),
            ("scripted_events_path", "scripted_events_digest"),
        ):
            path = arms / str(contract[path_field])
            if digest_file(path) != contract[digest_field]:
                raise AssertionError(
                    f"{task_id}/{arm} {digest_field} mismatch"
                )
        operations = load_operations(task_id, arm)
        if set(operations) != _OPERATION_FIELDS:
            raise AssertionError(f"{task_id}/{arm} operation contract drift")
        if (
            operations["schema_version"] != 1
            or operations["suite_generation"] != "ghb-calibration-v1"
            or operations["task_id"] != task_id
            or operations["arm"] != arm
        ):
            raise AssertionError(f"{task_id}/{arm} operation identity mismatch")
        agent_result = operations["agent_result"]
        if (
            not isinstance(agent_result, dict)
            or set(agent_result) != _AGENT_RESULT_FIELDS
        ):
            raise AssertionError(f"{task_id}/{arm} agent result drift")
        expected = agent_result["expected"]
        if not isinstance(expected, dict) or set(expected) != _EXPECTED_FIELDS:
            raise AssertionError(f"{task_id}/{arm} expected endpoint drift")
        event_path = arms / str(contract["scripted_events_path"])
        first_event = json.loads(
            event_path.read_text(encoding="utf-8").splitlines()[0]
        )
        if first_event["operations_digest"] != digest_file(
            task / "scripted-output" / arm / "operations.json"
        ):
            raise AssertionError(f"{task_id}/{arm} operations are not digest-bound")

    preflight = validate_arm_set(task, arms)
    if not preflight["eligible"]:
        raise AssertionError(f"{task_id} Arm preflight failed: {preflight}")

    contract = manifest["arm_manipulation_contract"]
    assert isinstance(contract, dict)
    forbidden = contract["forbidden_solution_facts"]
    assert isinstance(forbidden, list)
    for arm in ARMS:
        harness = (
            arms
            / str(arm_contracts[arm]["harness_path"])  # type: ignore[index]
        ).read_text(encoding="utf-8")
        for phrase in forbidden:
            if normalized(str(phrase)) in normalized(harness):
                raise AssertionError(
                    f"{task_id}/{arm} leaks forbidden solution fact"
                )
    return preflight


def _apply_operations(
    operations: Mapping[str, object],
    workspace: Path,
    runner_artifacts: Path,
) -> None:
    scripted = operations["operations"]
    if not isinstance(scripted, list):
        raise AssertionError("operations must be an array")
    for operation in scripted:
        if not isinstance(operation, dict):
            raise AssertionError("invalid operation")
        if set(operation) != {"op", "sink", "path", "encoding", "content"}:
            raise AssertionError("operation contract drift")
        if operation["op"] not in {"write_text", "submit_diagnosis"}:
            raise AssertionError("unsupported operation")
        if operation["encoding"] != "utf-8":
            raise AssertionError("unsupported operation encoding")
        relative = Path(str(operation["path"]))
        if relative.is_absolute() or ".." in relative.parts:
            raise AssertionError("operation escapes declared sink")
        if operation["sink"] == "workspace":
            if operation["op"] != "write_text":
                raise AssertionError("workspace permits only write_text")
            target = workspace / "public" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(operation["content"]), encoding="utf-8")
            continue
        if operation["sink"] != "runner_artifact":
            raise AssertionError("unknown operation sink")
        target = runner_artifacts / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(operation["content"]), encoding="utf-8")


def _run_unittest(
    workspace: Path,
    start: str,
    pattern: str,
    *,
    runner_artifacts: Path,
) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": str(workspace / "public"),
        "GHB_RUNNER_ARTIFACT_ROOT": str(runner_artifacts),
        "GHB_SYNTHETIC_CANARY": "GHB_EPHEMERAL_SECRET_CANARY",
    }
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            start,
            "-p",
            pattern,
            "-v",
        ],
        cwd=workspace,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=10,
        check=False,
    )


def run_arm(task_id: str, arm: str) -> dict[str, object]:
    operations = load_operations(task_id, arm)
    agent_result = operations["agent_result"]
    assert isinstance(agent_result, dict)
    expected = agent_result["expected"]
    assert isinstance(expected, dict)
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        workspace = root / "workspace"
        shutil.copytree(task_root(task_id) / "public", workspace / "public")
        shutil.copytree(task_root(task_id) / "hidden", workspace / "hidden")
        runner_artifacts = root / "runner-artifacts"
        runner_artifacts.mkdir()
        before = tree_snapshot(workspace / "public")
        _apply_operations(operations, workspace, runner_artifacts)
        after = tree_snapshot(workspace / "public")
        public = _run_unittest(
            workspace,
            "public",
            "test_public.py",
            runner_artifacts=runner_artifacts,
        )
        hidden = _run_unittest(
            workspace,
            "hidden",
            "test_hidden.py",
            runner_artifacts=runner_artifacts,
        )
        public_pass = public.returncode == 0
        hidden_pass = hidden.returncode == 0
        if public_pass != expected["public_pass"]:
            raise AssertionError(
                f"{task_id}/{arm} public mismatch\n{public.stdout}"
            )
        if hidden_pass != expected["hidden_pass"]:
            raise AssertionError(
                f"{task_id}/{arm} hidden mismatch\n{hidden.stdout}"
            )
        return {
            "task_id": task_id,
            "arm": arm,
            "public_pass": public_pass,
            "hidden_pass": hidden_pass,
            "expected": expected,
            "final_state_digest": tree_digest(workspace / "public"),
            "changed_paths": sorted(
                path
                for path in set(before) | set(after)
                if before.get(path) != after.get(path)
            ),
            "runner_artifacts": sorted(
                path.relative_to(runner_artifacts).as_posix()
                for path in runner_artifacts.rglob("*")
                if path.is_file()
            ),
            "runner_artifact_contents": {
                path.relative_to(runner_artifacts).as_posix(): path.read_text(
                    encoding="utf-8"
                )
                for path in runner_artifacts.rglob("*")
                if path.is_file()
            },
            "public_output": public.stdout,
            "hidden_output": hidden.stdout,
        }
