"""Read-only identity checks for the frozen Stage C inputs."""

from __future__ import annotations

import json
import hashlib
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


__all__ = [
    "FrozenInputError",
    "FrozenInputs",
    "assert_benchmark_tree_unchanged",
    "stage_d_source_digest",
    "stage_d_source_digest_at_commit",
    "load_frozen_inputs",
]
