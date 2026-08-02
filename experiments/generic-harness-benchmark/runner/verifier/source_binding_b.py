"""Independent Verifier-B recomputation of the benchmark source closure."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path, PurePosixPath
from typing import Mapping

from shared.canonical import digest_value


class SourceBindingVerificationError(ValueError):
    """The policy source binding does not match independently observed Git."""


def _git(repository: Path, *arguments: str) -> bytes:
    try:
        completed = subprocess.run(
            ("git", *arguments),
            cwd=repository,
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise SourceBindingVerificationError(
            "independent Git source observation failed"
        ) from error
    return completed.stdout


def _repository_relative(
    repository: Path,
    benchmark: Path,
) -> str:
    try:
        relative = benchmark.relative_to(repository)
    except ValueError as error:
        raise SourceBindingVerificationError(
            "benchmark root is outside repository"
        ) from error
    value = PurePosixPath(relative.as_posix())
    if not value.parts or value.is_absolute() or ".." in value.parts:
        raise SourceBindingVerificationError(
            "benchmark source root is invalid"
        )
    return value.as_posix()


def _status_rows(repository: Path) -> tuple[tuple[str, str], ...]:
    raw = _git(
        repository,
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    ).decode("utf-8")
    rows: list[tuple[str, str]] = []
    for line in raw.splitlines():
        if len(line) < 4:
            raise SourceBindingVerificationError(
                "independent Git status is malformed"
            )
        status = line[:2]
        path = line[3:]
        if " -> " in path:
            path = path.rsplit(" -> ", 1)[1]
        rows.append((status, path))
    return tuple(rows)


def _under_prefix(path: str, prefixes: tuple[str, ...]) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in prefixes)


def recompute_benchmark_source_binding(
    repo_root: Path,
    benchmark_root: Path,
) -> dict[str, object]:
    """Recompute the complete frozen implementation binding from Git bytes."""

    repository = Path(repo_root).resolve()
    benchmark = Path(benchmark_root).resolve()
    git_root = Path(
        _git(repository, "rev-parse", "--show-toplevel")
        .decode("utf-8")
        .strip()
    ).resolve()
    if git_root != repository:
        raise SourceBindingVerificationError(
            "repository root does not match Git"
        )

    relative = _repository_relative(repository, benchmark)
    prefixes = (
        f"{relative}/calibration/governance",
        f"{relative}/calibration/v2",
        f"{relative}/runner",
        f"{relative}/schemas/v2",
    )
    listed = _git(repository, "ls-files", "--", *prefixes).decode("utf-8")
    tracked = tuple(sorted(row for row in listed.splitlines() if row))
    if not tracked:
        raise SourceBindingVerificationError(
            "independent implementation closure is empty"
        )
    head = (
        _git(
            repository,
            "log",
            "-1",
            "--format=%H",
            "--",
            *tracked,
        )
        .decode("utf-8")
        .strip()
    )
    if len(head) != 40 or any(
        character not in "0123456789abcdef" for character in head
    ):
        raise SourceBindingVerificationError(
            "Git implementation commit is not a full lowercase commit"
        )

    tracked_set = set(tracked)
    for status, path in _status_rows(repository):
        if status == "??":
            if _under_prefix(path, prefixes):
                raise SourceBindingVerificationError(
                    f"untracked benchmark source: {path}"
                )
            raise SourceBindingVerificationError(
                f"untracked repository state: {path}"
            )
        elif path in tracked_set:
            raise SourceBindingVerificationError(
                f"tracked benchmark source drift: {path}"
            )

    content_rows: list[dict[str, str]] = []
    for relative_path in tracked:
        try:
            working = (repository / relative_path).read_bytes()
        except OSError as error:
            raise SourceBindingVerificationError(
                f"tracked benchmark source drift: {relative_path}"
            ) from error
        committed = _git(repository, "show", f"{head}:{relative_path}")
        if working != committed:
            raise SourceBindingVerificationError(
                f"tracked benchmark source drift: {relative_path}"
            )
        content_rows.append(
            {
                "path": relative_path,
                "content_digest": (
                    "sha256:" + hashlib.sha256(working).hexdigest()
                ),
            }
        )

    return {
        "head_commit": head,
        "implementation_tree_digest": digest_value(content_rows),
        "tracked_paths": list(tracked),
        "unrelated_untracked_paths": [],
    }


def verify_policy_source_binding(
    repo_root: Path,
    benchmark_root: Path,
    policy_binding: Mapping[str, object],
) -> dict[str, object]:
    """Reject unless policy bytes equal Verifier B's fresh observation."""

    if not isinstance(policy_binding, Mapping):
        raise SourceBindingVerificationError(
            "policy source binding is invalid"
        )
    observed = recompute_benchmark_source_binding(
        repo_root,
        benchmark_root,
    )
    supplied = dict(policy_binding)
    if supplied != observed:
        raise SourceBindingVerificationError(
            "policy source binding does not match independent observation"
        )
    return observed


__all__ = [
    "SourceBindingVerificationError",
    "recompute_benchmark_source_binding",
    "verify_policy_source_binding",
]
