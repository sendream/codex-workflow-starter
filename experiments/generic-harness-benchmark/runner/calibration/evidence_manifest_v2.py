"""Canonical handoff-evidence manifest for one frozen Phase 1A generation."""

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path, PurePosixPath
from typing import Mapping, Sequence

from shared.canonical import (
    CanonicalContractError,
    digest_file_at,
    digest_value,
    write_once_json,
)


_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_GENERATION = re.compile(r"^ghb-calibration-v2-g[1-9][0-9]*$")
_RESULT_SUFFIXES = frozenset({".json", ".jsonl", ".log"})
_PURPOSES = frozenset(
    {
        "full_aggregate",
        "campaign",
        "verifier",
        "phase1a_report",
    }
)
_ARTIFACT_FIELDS = frozenset(
    {
        "artifact_path",
        "artifact_digest",
        "command",
        "exit_code",
        "status",
        "purpose",
        "implementation_commit",
        "suite_generation",
    }
)


class EvidenceManifestError(ValueError):
    """The handoff evidence set is incomplete, ambiguous or drifted."""


def _fail(message: str) -> EvidenceManifestError:
    return EvidenceManifestError(message)


def _relative(value: object) -> str:
    if type(value) is not str:
        raise _fail("evidence path is invalid")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or len(path.parts) != 1
        or str(path) in {"", "."}
        or str(path) != value
        or "/" in value
        or "\\" in value
    ):
        raise _fail("evidence path must be one component")
    return value


def _directory_flags() -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    return flags


def _root_identity(metadata: os.stat_result) -> tuple[int, int, int, int, int]:
    if not stat.S_ISDIR(metadata.st_mode):
        raise _fail("evidence root is not a directory")
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
    )


def _open_evidence_root(
    path: Path,
) -> tuple[int, tuple[int, int, int, int, int]]:
    try:
        before = os.stat(path, follow_symlinks=False)
        expected = _root_identity(before)
    except (OSError, EvidenceManifestError) as error:
        raise _fail("evidence root is not a safe directory") from error
    try:
        descriptor = os.open(path, _directory_flags())
    except OSError as error:
        raise _fail("evidence root is not a safe directory") from error
    try:
        if _root_identity(os.fstat(descriptor)) != expected:
            raise _fail("evidence root changed while opening")
    except Exception:
        os.close(descriptor)
        raise
    return descriptor, expected


def _verify_evidence_root(
    path: Path,
    directory_fd: int,
    expected: tuple[int, int, int, int, int],
) -> None:
    try:
        opened = _root_identity(os.fstat(directory_fd))
        bound = _root_identity(os.stat(path, follow_symlinks=False))
    except (OSError, EvidenceManifestError) as error:
        raise _fail("evidence root changed while reading") from error
    if opened != expected or bound != expected:
        raise _fail("evidence root changed while reading")


def _result_inventory(directory_fd: int) -> set[str]:
    try:
        names = os.listdir(directory_fd)
    except OSError as error:
        raise _fail("evidence inventory is unavailable") from error
    discovered: set[str] = set()
    for name in names:
        try:
            metadata = os.stat(
                name,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )
        except OSError as error:
            raise _fail("evidence inventory changed while reading") from error
        if stat.S_ISDIR(metadata.st_mode):
            raise _fail("evidence root must be flat")
        if not stat.S_ISREG(metadata.st_mode):
            raise _fail("evidence inventory contains an unsafe entry")
        if (
            name != "evidence-manifest.json"
            and PurePosixPath(name).suffix in _RESULT_SUFFIXES
        ):
            discovered.add(name)
    return discovered


def build_evidence_manifest(
    *,
    evidence_root: Path,
    implementation_commit: str,
    suite_generation: str,
    artifacts: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Validate every evidence byte and return one canonical manifest."""

    root = Path(evidence_root)
    if not _COMMIT.fullmatch(implementation_commit):
        raise _fail("implementation commit is invalid")
    if not _GENERATION.fullmatch(suite_generation):
        raise _fail("suite generation is invalid")
    directory_fd, root_identity = _open_evidence_root(root)
    try:
        rows: list[dict[str, object]] = []
        paths: set[str] = set()
        authoritative_purposes: dict[str, int] = {
            purpose: 0
            for purpose in _PURPOSES
        }
        for artifact in artifacts:
            if set(artifact) != _ARTIFACT_FIELDS:
                raise _fail("evidence artifact fields are not exact")
            path = _relative(artifact["artifact_path"])
            if path in paths or path in {
                "evidence-manifest.json",
                "handoff.tar",
                "handoff.tar.gz",
            }:
                raise _fail(
                    "evidence artifact path is duplicated or reserved"
                )
            status = artifact["status"]
            purpose = artifact["purpose"]
            command = artifact["command"]
            exit_code = artifact["exit_code"]
            if (
                status not in {"authoritative", "superseded"}
                or purpose not in _PURPOSES
                or type(command) is not list
                or not command
                or any(
                    type(argument) is not str
                    or not argument
                    or argument.strip() != argument
                    for argument in command
                )
                or type(exit_code) is not int
                or type(artifact["artifact_digest"]) is not str
                or artifact["implementation_commit"]
                != implementation_commit
                or artifact["suite_generation"] != suite_generation
            ):
                raise _fail("evidence artifact metadata is invalid")
            try:
                actual = digest_file_at(directory_fd, path)
            except CanonicalContractError as error:
                raise _fail(
                    "evidence artifact is not a safe regular file"
                ) from error
            if artifact["artifact_digest"] != actual:
                raise _fail("evidence artifact digest drifted")
            if status == "authoritative":
                if exit_code != 0:
                    raise _fail(
                        "authoritative evidence command did not succeed"
                    )
                authoritative_purposes[str(purpose)] += 1
            rows.append(
                {
                    "artifact_digest": actual,
                    "artifact_path": path,
                    "command": list(command),
                    "exit_code": exit_code,
                    "implementation_commit": implementation_commit,
                    "purpose": purpose,
                    "status": status,
                    "suite_generation": suite_generation,
                }
            )
            paths.add(path)
        if any(count != 1 for count in authoritative_purposes.values()):
            raise _fail(
                "exactly one authoritative artifact is required per purpose"
            )
        if _result_inventory(directory_fd) != paths:
            raise _fail("evidence result/report/log inventory is not exact")
        _verify_evidence_root(root, directory_fd, root_identity)
    finally:
        os.close(directory_fd)
    rows.sort(key=lambda row: str(row["artifact_path"]))
    manifest = {
        "artifacts": rows,
        "implementation_commit": implementation_commit,
        "manifest_version": 2,
        "suite_generation": suite_generation,
    }
    return {
        **manifest,
        "manifest_content_digest": digest_value(manifest),
    }


def load_manifest_spec(path: Path) -> Mapping[str, object]:
    try:
        value = json.loads(Path(path).read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise _fail("evidence manifest spec is unreadable") from error
    if not isinstance(value, Mapping):
        raise _fail("evidence manifest spec is not an object")
    return value


def write_evidence_manifest(path: Path, manifest: Mapping[str, object]) -> None:
    try:
        write_once_json(Path(path), dict(manifest))
    except CanonicalContractError as error:
        raise _fail("evidence manifest output is unsafe") from error


__all__ = [
    "EvidenceManifestError",
    "build_evidence_manifest",
    "load_manifest_spec",
    "write_evidence_manifest",
]
