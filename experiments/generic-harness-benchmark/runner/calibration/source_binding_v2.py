"""Bind a calibration Suite to observed, committed implementation bytes."""

from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable

from shared.canonical import digest_value


class SourceBindingError(ValueError):
    """The benchmark source cannot be bound to one clean Git commit."""


@dataclass(frozen=True, slots=True)
class ObservedSourceBinding:
    head_commit: str
    implementation_tree_digest: str
    tracked_paths: tuple[str, ...]
    unrelated_untracked_paths: tuple[str, ...]


def _git(root: Path, *arguments: str) -> bytes:
    try:
        result = subprocess.run(
            ("git", *arguments),
            cwd=root,
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise SourceBindingError("Git source binding failed") from error
    return result.stdout


def _relative_path(value: str | Path) -> str:
    path = PurePosixPath(Path(value).as_posix())
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise SourceBindingError("tracked source path is invalid")
    return path.as_posix()


def _status_entries(root: Path) -> tuple[tuple[str, str], ...]:
    text = _git(
        root,
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    ).decode("utf-8")
    entries: list[tuple[str, str]] = []
    for line in text.splitlines():
        if len(line) < 4:
            raise SourceBindingError("Git status output is invalid")
        status = line[:2]
        path = line[3:]
        if " -> " in path:
            path = path.rsplit(" -> ", 1)[1]
        entries.append((status, path))
    return tuple(entries)


def _inside_bound_tree(path: str, bound_paths: tuple[str, ...]) -> bool:
    parents = {
        PurePosixPath(value).parent.as_posix() for value in bound_paths
    }
    selected = PurePosixPath(path)
    return any(
        parent != "."
        and (
            selected.as_posix() == parent
            or parent in (ancestor.as_posix() for ancestor in selected.parents)
        )
        for parent in parents
    )


def observe_clean_source_binding(
    repo_root: Path,
    tracked_paths: Iterable[str | Path],
) -> ObservedSourceBinding:
    """Observe HEAD and prove selected implementation bytes equal that commit."""

    root = Path(repo_root).resolve()
    paths = tuple(_relative_path(value) for value in tracked_paths)
    if not paths or len(paths) != len(set(paths)):
        raise SourceBindingError("tracked source paths must be unique")

    observed_root = Path(
        _git(root, "rev-parse", "--show-toplevel").decode().strip()
    ).resolve()
    if observed_root != root:
        raise SourceBindingError("repository root does not match Git")
    head = _git(
        root,
        "log",
        "-1",
        "--format=%H",
        "--",
        *paths,
    ).decode().strip()
    if len(head) != 40 or any(character not in "0123456789abcdef" for character in head):
        raise SourceBindingError("Git HEAD is not a full lowercase commit")

    unrelated_untracked: list[str] = []
    bound = set(paths)
    for status, path in _status_entries(root):
        if status == "??":
            if path in bound or _inside_bound_tree(path, paths):
                raise SourceBindingError(f"untracked source: {path}")
            unrelated_untracked.append(path)
        elif path in bound:
            raise SourceBindingError(f"tracked source drift: {path}")

    rows: list[dict[str, str]] = []
    for relative in paths:
        working_path = root / relative
        try:
            working_bytes = working_path.read_bytes()
        except OSError as error:
            raise SourceBindingError(
                f"tracked source drift: {relative}"
            ) from error
        committed_bytes = _git(root, "show", f"{head}:{relative}")
        if working_bytes != committed_bytes:
            raise SourceBindingError(f"tracked source drift: {relative}")
        rows.append(
            {
                "path": relative,
                "content_digest": (
                    "sha256:" + hashlib.sha256(working_bytes).hexdigest()
                ),
            }
        )

    return ObservedSourceBinding(
        head_commit=head,
        implementation_tree_digest=digest_value(rows),
        tracked_paths=paths,
        unrelated_untracked_paths=tuple(sorted(unrelated_untracked)),
    )


def observe_benchmark_source_binding(
    repo_root: Path,
    benchmark_root: Path,
) -> ObservedSourceBinding:
    """Bind the complete tracked runner, v2 Authority and v2 Schema closure."""

    root = Path(repo_root).resolve()
    benchmark = Path(benchmark_root).resolve()
    try:
        relative_root = benchmark.relative_to(root).as_posix()
    except ValueError as error:
        raise SourceBindingError(
            "benchmark root is outside the repository"
        ) from error
    prefixes = (
        f"{relative_root}/calibration/governance",
        f"{relative_root}/calibration/v2",
        f"{relative_root}/runner",
        f"{relative_root}/schemas/v2",
    )
    output = _git(root, "ls-files", "--", *prefixes).decode("utf-8")
    paths = tuple(sorted(line for line in output.splitlines() if line))
    if not paths:
        raise SourceBindingError("benchmark implementation closure is empty")
    return observe_clean_source_binding(root, paths)


__all__ = [
    "ObservedSourceBinding",
    "SourceBindingError",
    "observe_benchmark_source_binding",
    "observe_clean_source_binding",
]
