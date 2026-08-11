"""Read-only identity checks for the frozen Stage C inputs."""

from __future__ import annotations

import json
import hashlib
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_FIELDS = frozenset(
    {
        "generation",
        "implementation_commit",
        "handoff_archive_digest",
        "review_digest",
        "result_digest",
        "attestation_digest",
    }
)
_DEFAULT_SOURCE_PATHS = (
    "experiments/generic-harness-benchmark/calibration/governance",
    "experiments/generic-harness-benchmark/calibration/v2",
    "experiments/generic-harness-benchmark/runner",
    "experiments/generic-harness-benchmark/schemas/v2",
)
_STAGE_D_RUNTIME_ROOT = "tools/ghb_phase1b"
_STAGE_D_PROTOCOL_OWNER_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/adapter.py",
    "tools/ghb_phase1b/transport_canary.py",
)
_STAGE_D_PROTOCOL_SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
_STAGE_D_PROTOCOL_IMMUTABLE_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/adapter.py",
)
_STAGE_D_PROTOCOL_BASELINE_SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/transport_canary.py",
)
_PROTOCOL_CLOSURE_FIELDS = frozenset({"record_type", "schema_version", "files"})
_PROTOCOL_FILE_FIELDS = frozenset({"path", "size", "sha256"})
_PROTOCOL_SELECTOR_FIELDS = frozenset(
    {"path", "before_size", "before_sha256", "after_size", "after_sha256"}
)
_PROTOCOL_CLOSURE_RECORD_TYPE = (
    "stage_d_authority_protocol_commit_tree_closure_v1"
)
_PROTOCOL_BASELINE_RECORD_TYPE = "stage_d_e4_downstream_protocol_baseline_v1"


class FrozenInputError(ValueError):
    """A Stage C identity contract is malformed or drifted."""


@dataclass(frozen=True, slots=True)
class FrozenInputs:
    generation: str
    implementation_commit: str
    handoff_archive_digest: str
    review_digest: str
    result_digest: str
    attestation_digest: str


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise FrozenInputError(f"{label} must be a sha256 digest")
    return value


def load_frozen_inputs(path: Path) -> FrozenInputs:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise FrozenInputError(f"cannot read frozen input: {path}") from error
    if not isinstance(value, Mapping):
        raise FrozenInputError("frozen input must be an object")
    if set(value) != _FIELDS:
        raise FrozenInputError(
            "frozen input fields drifted: "
            f"missing={sorted(_FIELDS - set(value))}, "
            f"extra={sorted(set(value) - _FIELDS)}"
        )
    if value["generation"] != "ghb-calibration-v2-g10":
        raise FrozenInputError("Stage D requires the active g10 generation")
    commit = value["implementation_commit"]
    if not isinstance(commit, str) or _COMMIT.fullmatch(commit) is None:
        raise FrozenInputError("implementation_commit must be a full Git SHA")
    return FrozenInputs(
        generation=str(value["generation"]),
        implementation_commit=commit,
        handoff_archive_digest=_digest(
            value["handoff_archive_digest"], "handoff_archive_digest"
        ),
        review_digest=_digest(value["review_digest"], "review_digest"),
        result_digest=_digest(value["result_digest"], "result_digest"),
        attestation_digest=_digest(
            value["attestation_digest"], "attestation_digest"
        ),
    )


def _git_command(source: Path, *arguments: str) -> list[str]:
    """Build one read-only Git command for the explicitly selected checkout."""

    return [
        "git",
        "-c",
        f"safe.directory={source}",
        "-C",
        str(source),
        *arguments,
    ]


def assert_benchmark_tree_unchanged(
    source_root: Path,
    expected_commit: str,
    tracked_paths: tuple[str, ...] | None = None,
) -> None:
    """Compare the immutable source-manifest paths without mutating Git state.

    The default follows the benchmark's declared runtime source closure
    (governance, v2 calibration, runner and v2 schemas).  Stage D may pass the
    exact immutable path list when it has one.  Test-only compatibility changes
    outside that closure are not g10 runtime source drift.
    """

    source = source_root.resolve()
    benchmark = source / "experiments" / "generic-harness-benchmark"
    if not benchmark.is_dir():
        raise FrozenInputError(f"benchmark source root is missing: {benchmark}")
    if not _COMMIT.fullmatch(expected_commit):
        raise FrozenInputError("expected_commit must be a full Git SHA")
    paths = _DEFAULT_SOURCE_PATHS if tracked_paths is None else tracked_paths
    if not paths:
        raise FrozenInputError("tracked_paths must not be empty")
    if len(set(paths)) != len(paths):
        raise FrozenInputError("tracked_paths must not contain duplicates")
    for path in paths:
        if not isinstance(path, str) or not path:
            raise FrozenInputError("tracked_paths must contain non-empty strings")
        if Path(path).is_absolute() or ".." in Path(path).parts:
            raise FrozenInputError(f"tracked path escapes repository: {path}")
        if not path.startswith("experiments/generic-harness-benchmark/") and path != "experiments/generic-harness-benchmark":
            raise FrozenInputError(f"tracked path is outside benchmark: {path}")
    try:
        status = subprocess.run(
            _git_command(
                source,
                "status",
                "--porcelain=v1",
                "--untracked-files=all",
            ),
            check=False,
            capture_output=True,
            text=True,
        )
        if status.returncode != 0:
            raise FrozenInputError(
                "cannot inspect Git status: "
                + (status.stdout or status.stderr).strip()
            )
        for line in status.stdout.splitlines():
            if len(line) < 4:
                raise FrozenInputError("Git status output is malformed")
            state, relative = line[:2], line[3:]
            if " -> " in relative:
                relative = relative.rsplit(" -> ", 1)[1]
            if state == "??" and any(
                relative == scope or relative.startswith(scope + "/")
                for scope in _DEFAULT_SOURCE_PATHS
            ):
                raise FrozenInputError(
                    "untracked file inside frozen runtime source closure: "
                    + relative
                )
        result = subprocess.run(
            _git_command(
                source,
                "diff",
                "--exit-code",
                expected_commit,
                "--",
                *paths,
            ),
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as error:
        raise FrozenInputError("cannot inspect frozen benchmark tree") from error
    if result.returncode != 0:
        raise FrozenInputError(
            "frozen benchmark source closure drifted: "
            + (result.stdout or result.stderr).strip()
        )


def stage_d_source_digest(source_root: Path) -> str:
    """Digest the tracked Stage-D runtime closure used by a live permit.

    The frozen GHB implementation commit is not sufficient here: the
    coordinator and adapter live outside that immutable subtree.  Bind the
    executable Stage-D Python/config files to the permit and re-compute this
    digest before every authorized channel.  Tests and bytecode caches are
    intentionally excluded; they are not imported by the live runtime.
    """

    root = source_root.resolve()
    runtime = root / _STAGE_D_RUNTIME_ROOT
    if not runtime.is_dir():
        raise FrozenInputError(f"Stage-D runtime root is missing: {runtime}")
    entries: list[tuple[str, bytes]] = []
    for path in sorted(runtime.rglob("*")):
        if path.is_symlink():
            raise FrozenInputError(
                "Stage-D runtime closure contains a symlink: "
                + path.relative_to(root).as_posix()
            )
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if "/tests/" in f"/{relative}/" or "/__pycache__/" in f"/{relative}/":
            continue
        if path.suffix not in {".py", ".json"}:
            continue
        try:
            if path.stat().st_nlink != 1:
                raise FrozenInputError(
                    "Stage-D runtime closure contains a hardlink: "
                    + relative
                )
        except OSError as error:
            raise FrozenInputError(f"cannot stat Stage-D runtime file: {relative}") from error
        try:
            payload = path.read_bytes()
        except OSError as error:
            raise FrozenInputError(f"cannot read Stage-D runtime file: {relative}") from error
        entries.append((relative, payload))
    if not entries:
        raise FrozenInputError("Stage-D runtime closure is empty")
    digest = hashlib.sha256()
    for relative, payload in entries:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def stage_d_source_digest_at_commit(source_root: Path, commit: str) -> str:
    """Digest the committed Stage-D closure for an explicit runtime commit."""

    if not isinstance(commit, str) or _COMMIT.fullmatch(commit) is None:
        raise FrozenInputError("Stage-D runtime commit is invalid")
    root = Path(source_root).resolve()
    try:
        listing = subprocess.run(
            _git_command(
                root,
                "ls-tree",
                "-r",
                "--name-only",
                commit,
                _STAGE_D_RUNTIME_ROOT,
            ),
            check=False, capture_output=True,
        )
    except OSError as error:
        raise FrozenInputError("cannot inspect committed Stage-D runtime") from error
    if listing.returncode != 0:
        raise FrozenInputError("Stage-D runtime commit is not readable")
    entries: list[tuple[str, bytes]] = []
    for raw in listing.stdout.splitlines():
        relative = raw.decode("utf-8")
        if "/tests/" in f"/{relative}/" or "/__pycache__/" in f"/{relative}/":
            continue
        if not relative.endswith((".py", ".json")):
            continue
        try:
            payload = subprocess.run(
                _git_command(root, "show", f"{commit}:{relative}"),
                check=False, capture_output=True,
            )
        except OSError as error:
            raise FrozenInputError("cannot read committed Stage-D runtime") from error
        if payload.returncode != 0:
            raise FrozenInputError("committed Stage-D runtime file is unreadable")
        entries.append((relative, payload.stdout))
    if not entries:
        raise FrozenInputError("committed Stage-D runtime closure is empty")
    digest = hashlib.sha256()
    for relative, payload in entries:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _protocol_git(source_root: Path, *arguments: str) -> bytes:
    root = Path(source_root).resolve()
    environment = {
        "PATH": os.defpath,
        "LANG": "C",
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    try:
        completed = subprocess.run(
            _git_command(root, *arguments),
            check=False,
            capture_output=True,
            env=environment,
        )
    except OSError as error:
        raise FrozenInputError("cannot read Stage-D protocol Git object") from error
    if completed.returncode != 0:
        raise FrozenInputError("Stage-D protocol Git object is unreadable")
    return completed.stdout


def _protocol_tree_oid(source_root: Path, tree_oid: str) -> str:
    if type(tree_oid) is not str or _COMMIT.fullmatch(tree_oid) is None:
        raise FrozenInputError("Stage-D protocol tree OID must be exact lowercase SHA-1")
    try:
        object_type = _protocol_git(
            source_root, "cat-file", "-t", tree_oid
        ).decode("ascii").strip()
        if object_type not in {"commit", "tree"}:
            raise FrozenInputError("Stage-D protocol object must be a commit or tree")
        resolved = _protocol_git(
            source_root, "rev-parse", "--verify", f"{tree_oid}^{{tree}}"
        ).decode("ascii").strip()
    except UnicodeError as error:
        raise FrozenInputError("Stage-D protocol tree OID is invalid") from error
    if _COMMIT.fullmatch(resolved) is None:
        raise FrozenInputError("Stage-D protocol tree OID did not resolve exactly")
    return resolved


def _protocol_raw_tree_entries(payload: bytes) -> list[tuple[bytes, bytes, str]]:
    entries: list[tuple[bytes, bytes, str]] = []
    offset = 0
    while offset < len(payload):
        mode_end = payload.find(b" ", offset)
        name_end = payload.find(b"\0", mode_end + 1)
        object_end = name_end + 21
        if (
            mode_end <= offset
            or name_end <= mode_end + 1
            or object_end > len(payload)
        ):
            raise FrozenInputError("Stage-D protocol raw tree entry is malformed")
        mode = payload[offset:mode_end]
        name = payload[mode_end + 1:name_end]
        object_oid = payload[name_end + 1:object_end].hex()
        if _COMMIT.fullmatch(object_oid) is None:
            raise FrozenInputError("Stage-D protocol raw tree OID is malformed")
        entries.append((mode, name, object_oid))
        offset = object_end
    if offset != len(payload):
        raise FrozenInputError("Stage-D protocol raw tree has trailing bytes")
    return entries


def _protocol_object_type(source_root: Path, object_oid: str) -> str:
    try:
        return _protocol_git(
            source_root, "cat-file", "-t", object_oid
        ).decode("ascii").strip()
    except UnicodeError as error:
        raise FrozenInputError("Stage-D protocol Git object type is invalid") from error


def _protocol_blob_at_tree(
    source_root: Path, tree_oid: str, relative: str
) -> bytes:
    current_tree = tree_oid
    components = relative.encode("utf-8").split(b"/")
    for index, component in enumerate(components):
        entries = _protocol_raw_tree_entries(
            _protocol_git(source_root, "cat-file", "tree", current_tree)
        )
        matches = [entry for entry in entries if entry[1] == component]
        if len(matches) != 1:
            raise FrozenInputError("Stage-D protocol owner is missing or duplicated")
        mode, _, object_oid = matches[0]
        object_type = _protocol_object_type(source_root, object_oid)
        if index == len(components) - 1:
            if mode != b"100644" or object_type != "blob":
                raise FrozenInputError(
                    "Stage-D protocol owner is not an exact 100644 blob"
                )
            return _protocol_git(source_root, "cat-file", "blob", object_oid)
        if mode != b"40000" or object_type != "tree":
            raise FrozenInputError("Stage-D protocol owner ancestor is not a tree")
        current_tree = object_oid
    raise FrozenInputError("Stage-D protocol owner path is empty")


def stage_d_protocol_closure_record_at_tree(
    source_root: Path, tree_oid: str
) -> dict[str, object]:
    """Build the exact 11-owner closure from committed raw Git blobs."""

    resolved_tree = _protocol_tree_oid(source_root, tree_oid)
    files: list[dict[str, object]] = []
    for relative in _STAGE_D_PROTOCOL_OWNER_PATHS:
        payload = _protocol_blob_at_tree(source_root, resolved_tree, relative)
        files.append(
            {
                "path": relative,
                "size": len(payload),
                "sha256": "sha256:" + hashlib.sha256(payload).hexdigest(),
            }
        )
    return {
        "record_type": _PROTOCOL_CLOSURE_RECORD_TYPE,
        "schema_version": 1,
        "files": files,
    }


def _validate_protocol_file_record(
    value: object, expected_path: str
) -> dict[str, object]:
    _require_protocol_exact_keys(
        value, _PROTOCOL_FILE_FIELDS, "Stage-D protocol file record"
    )
    path = value["path"]
    size = value["size"]
    digest = value["sha256"]
    if type(path) is not str or path != expected_path:
        raise FrozenInputError("Stage-D protocol file order drifted")
    if type(size) is not int or size < 0:
        raise FrozenInputError("Stage-D protocol file size is invalid")
    if type(digest) is not str or _DIGEST.fullmatch(digest) is None:
        raise FrozenInputError("Stage-D protocol file digest is invalid")
    return {"path": path, "size": size, "sha256": digest}


def _require_protocol_exact_keys(
    value: object, expected: frozenset[str], label: str
) -> None:
    if type(value) is not dict:
        raise FrozenInputError(f"{label} fields drifted")
    keys = tuple(value.keys())
    if any(type(key) is not str for key in keys):
        raise FrozenInputError(f"{label} fields drifted")
    if frozenset(keys) != expected:
        raise FrozenInputError(f"{label} fields drifted")


def _validate_protocol_closure_record(value: object) -> dict[str, object]:
    _require_protocol_exact_keys(
        value, _PROTOCOL_CLOSURE_FIELDS, "Stage-D protocol closure"
    )
    record_type = value["record_type"]
    schema_version = value["schema_version"]
    if type(record_type) is not str or record_type != _PROTOCOL_CLOSURE_RECORD_TYPE:
        raise FrozenInputError("Stage-D protocol closure type drifted")
    if type(schema_version) is not int or schema_version != 1:
        raise FrozenInputError("Stage-D protocol closure version drifted")
    files = value["files"]
    if type(files) is not list or len(files) != len(_STAGE_D_PROTOCOL_OWNER_PATHS):
        raise FrozenInputError("Stage-D protocol closure owner count drifted")
    snapshot: list[dict[str, object]] = []
    for item, expected_path in zip(files, _STAGE_D_PROTOCOL_OWNER_PATHS, strict=True):
        snapshot.append(_validate_protocol_file_record(item, expected_path))
    return {
        "record_type": _PROTOCOL_CLOSURE_RECORD_TYPE,
        "schema_version": 1,
        "files": snapshot,
    }


def _validate_protocol_selector_record(value: object) -> list[dict[str, object]]:
    if type(value) is not list or len(value) != len(_STAGE_D_PROTOCOL_SELECTOR_PATHS):
        raise FrozenInputError("Stage-D protocol selector count drifted")
    snapshot: list[dict[str, object]] = []
    for item, expected_path in zip(
        value, _STAGE_D_PROTOCOL_SELECTOR_PATHS, strict=True
    ):
        _require_protocol_exact_keys(
            item, _PROTOCOL_SELECTOR_FIELDS, "Stage-D protocol selector"
        )
        path = item["path"]
        if type(path) is not str or path != expected_path:
            raise FrozenInputError("Stage-D protocol selector order drifted")
        sizes: dict[str, int] = {}
        for name in ("before_size", "after_size"):
            if type(item[name]) is not int or item[name] < 0:
                raise FrozenInputError("Stage-D protocol selector size is invalid")
            sizes[name] = item[name]
        digests: dict[str, str] = {}
        for name in ("before_sha256", "after_sha256"):
            if type(item[name]) is not str or _DIGEST.fullmatch(item[name]) is None:
                raise FrozenInputError("Stage-D protocol selector digest is invalid")
            digests[name] = item[name]
        snapshot.append(
            {
                "path": path,
                "before_size": sizes["before_size"],
                "before_sha256": digests["before_sha256"],
                "after_size": sizes["after_size"],
                "after_sha256": digests["after_sha256"],
            }
        )
    return snapshot


def stage_d_protocol_closure_digest(record: object) -> str:
    """Validate and digest one canonical closure or selector-change record."""

    if type(record) is dict:
        validated: object = _validate_protocol_closure_record(record)
    elif type(record) is list:
        validated = _validate_protocol_selector_record(record)
    else:
        raise FrozenInputError("Stage-D protocol record must be an exact built-in tree")
    try:
        canonical = json.dumps(
            validated,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise FrozenInputError("Stage-D protocol record is not canonical") from error
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def stage_d_protocol_baseline_artifact_at_tree(
    source_root: Path, tree_oid: str
) -> dict[str, object]:
    """Build the non-self-referential Task 8.8 protocol baseline artifact."""

    closure = stage_d_protocol_closure_record_at_tree(source_root, tree_oid)
    return {
        "record_type": _PROTOCOL_BASELINE_RECORD_TYPE,
        "schema_version": 1,
        "protocol_closure_record": closure,
        "protocol_closure_digest": stage_d_protocol_closure_digest(closure),
        "immutable_owner_paths": list(_STAGE_D_PROTOCOL_IMMUTABLE_PATHS),
        "selector_owner_paths": list(
            _STAGE_D_PROTOCOL_BASELINE_SELECTOR_PATHS
        ),
    }


def stage_d_protocol_selector_change_record(
    source_root: Path, before_tree_oid: str, after_tree_oid: str
) -> list[dict[str, object]]:
    """Build the exact four-selector change record after seven-owner equality."""

    before = stage_d_protocol_closure_record_at_tree(source_root, before_tree_oid)
    after = stage_d_protocol_closure_record_at_tree(source_root, after_tree_oid)
    before_files = {
        item["path"]: item for item in before["files"]  # type: ignore[index]
    }
    after_files = {
        item["path"]: item for item in after["files"]  # type: ignore[index]
    }
    selectors = frozenset(_STAGE_D_PROTOCOL_SELECTOR_PATHS)
    for relative in _STAGE_D_PROTOCOL_OWNER_PATHS:
        if relative not in selectors and before_files[relative] != after_files[relative]:
            raise FrozenInputError("Stage-D protocol immutable owner drifted")
    return [
        {
            "path": relative,
            "before_size": before_files[relative]["size"],
            "before_sha256": before_files[relative]["sha256"],
            "after_size": after_files[relative]["size"],
            "after_sha256": after_files[relative]["sha256"],
        }
        for relative in _STAGE_D_PROTOCOL_SELECTOR_PATHS
    ]


__all__ = [
    "FrozenInputError",
    "FrozenInputs",
    "assert_benchmark_tree_unchanged",
    "stage_d_source_digest",
    "stage_d_source_digest_at_commit",
    "stage_d_protocol_baseline_artifact_at_tree",
    "stage_d_protocol_closure_digest",
    "stage_d_protocol_closure_record_at_tree",
    "stage_d_protocol_selector_change_record",
    "load_frozen_inputs",
]
