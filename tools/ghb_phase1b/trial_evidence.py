"""Descriptor-relative allocator for unique dormant Stage-D trial roots."""

from __future__ import annotations

import fcntl
import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path


_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_LEAF = re.compile(r"^(\d{3})-([0-9a-f]{16})$")


class TrialEvidenceError(ValueError):
    """A unique private evidence root cannot be allocated safely."""


@dataclass(frozen=True, slots=True)
class TrialEvidenceRoot:
    root: Path
    root_digest: str
    trial_id_digest: str
    call_index: int


def _open_private_directory(path: Path) -> int:
    if not path.is_absolute() or not hasattr(os, "O_NOFOLLOW"):
        raise TrialEvidenceError("evidence root parent is unsafe")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        info = os.fstat(fd)
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            raise OSError
        return fd
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        raise TrialEvidenceError("evidence root parent is unsafe") from error


def _open_or_create_child(parent_fd: int, name: str) -> int:
    try:
        os.mkdir(name, 0o700, dir_fd=parent_fd)
        os.fsync(parent_fd)
    except FileExistsError:
        pass
    try:
        fd = os.open(
            name,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=parent_fd,
        )
        info = os.fstat(fd)
        named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700
            or (info.st_dev, info.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        return fd
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        raise TrialEvidenceError("evidence root parent is unsafe") from error


def _open_lock(run_fd: int) -> int:
    try:
        fd = os.open(
            ".allocation.lock",
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=run_fd,
        )
        info = os.fstat(fd)
        named = os.stat(".allocation.lock", dir_fd=run_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
            or (info.st_dev, info.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        raise TrialEvidenceError("evidence allocation lock is unsafe") from error


def allocate_trial_evidence_root(
    *,
    generation_root: Path,
    authorization_phase: str,
    run_id: str,
    call_index: int,
    trial_id: str,
) -> TrialEvidenceRoot:
    """Allocate ``phase/run/NNN-trialdigest`` without following path links."""

    generation_root = Path(generation_root)
    if authorization_phase not in {"canary", "screen"}:
        raise TrialEvidenceError("evidence authorization phase is invalid")
    if type(run_id) is not str or _IDENTIFIER.fullmatch(run_id) is None:
        raise TrialEvidenceError("evidence run id is invalid")
    if type(trial_id) is not str or _IDENTIFIER.fullmatch(trial_id) is None:
        raise TrialEvidenceError("evidence trial id is invalid")
    if type(call_index) is not int or not 1 <= call_index <= 999:
        raise TrialEvidenceError("evidence call index is invalid")
    trial_digest_hex = hashlib.sha256(trial_id.encode("utf-8")).hexdigest()
    leaf_name = f"{call_index:03d}-{trial_digest_hex[:16]}"

    root_fd = _open_private_directory(generation_root)
    phase_fd = run_fd = lock_fd = -1
    try:
        phase_fd = _open_or_create_child(root_fd, authorization_phase)
        run_fd = _open_or_create_child(phase_fd, run_id)
        lock_fd = _open_lock(run_fd)
        entries = []
        for name in os.listdir(run_fd):
            if name == ".allocation.lock":
                continue
            match = _LEAF.fullmatch(name)
            if match is None:
                raise TrialEvidenceError("evidence run contains an unknown leaf")
            info = os.stat(name, dir_fd=run_fd, follow_symlinks=False)
            if (
                not stat.S_ISDIR(info.st_mode)
                or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o700
            ):
                raise TrialEvidenceError("evidence run contains an unsafe leaf")
            entries.append((int(match.group(1)), match.group(2)))
        indexes = sorted(index for index, _prefix in entries)
        if indexes != list(range(1, len(indexes) + 1)) or call_index != len(indexes) + 1:
            raise TrialEvidenceError("evidence call index is not contiguous")
        if any(prefix == trial_digest_hex[:16] for _index, prefix in entries):
            raise TrialEvidenceError("evidence trial id was reused")
        try:
            os.mkdir(leaf_name, 0o700, dir_fd=run_fd)
        except OSError as error:
            raise TrialEvidenceError("evidence leaf already exists or is unsafe") from error
        leaf_fd = -1
        try:
            leaf_fd = os.open(
                leaf_name,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=run_fd,
            )
            held = os.fstat(leaf_fd)
            named = os.stat(leaf_name, dir_fd=run_fd, follow_symlinks=False)
            if (
                not stat.S_ISDIR(held.st_mode)
                or held.st_uid != os.getuid()
                or stat.S_IMODE(held.st_mode) != 0o700
                or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
            ):
                raise OSError
            os.fsync(leaf_fd)
            os.fsync(run_fd)
        except OSError as error:
            try:
                os.rmdir(leaf_name, dir_fd=run_fd)
            except OSError:
                pass
            raise TrialEvidenceError("evidence leaf could not be committed") from error
        finally:
            if leaf_fd >= 0:
                os.close(leaf_fd)
    finally:
        for fd in (lock_fd, run_fd, phase_fd, root_fd):
            if fd >= 0:
                os.close(fd)
    path = generation_root / authorization_phase / run_id / leaf_name
    return TrialEvidenceRoot(
        root=path,
        root_digest="sha256:" + hashlib.sha256(str(path).encode("utf-8")).hexdigest(),
        trial_id_digest="sha256:" + trial_digest_hex,
        call_index=call_index,
    )


__all__ = [
    "TrialEvidenceError",
    "TrialEvidenceRoot",
    "allocate_trial_evidence_root",
]
