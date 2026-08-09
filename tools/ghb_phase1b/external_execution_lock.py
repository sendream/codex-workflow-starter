"""Authority-owned global lock for every Stage-D external execution seam."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path
from typing import Mapping

from .generation_termination import authority_root


E3_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
E4_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
EXTERNAL_EXECUTION_LOCK_RECORD_TYPE = "stage_d_external_execution_lock_v1"
EXTERNAL_EXECUTION_LOCK_DENIAL = "generation-execution-locked"

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "locked_generations",
        "permanently_locked_generations",
        "source_digest",
        "runtime_digest",
        "dormant_only",
        "external_monotonic_head_digest",
        "external_anchor_authority_uid",
        "revision",
        "self_digest",
    }
)
_RECORD_NAME = "external-execution-lock.json"
_MUTEX_NAME = ".external-execution-lock.lock"


class ExternalExecutionLockError(ValueError):
    """External execution is locked or the authority record is unsafe."""


def callback_free_generation(value: object) -> str | None:
    """Read generation only from inert built-in JSON-object structure."""

    if type(value) is not dict:
        return None
    if any(type(key) is not str for key in value):
        return None
    generation = dict.get(value, "experiment_generation")
    return generation if type(generation) is str else None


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
        raise ExternalExecutionLockError("external execution lock is invalid") from error


def external_execution_lock_self_digest(value: Mapping[str, object]) -> str:
    if type(value) is not dict:
        raise ExternalExecutionLockError("external execution lock is invalid")
    body = value.copy()
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def _open_private_root(root: Path) -> int:
    root = Path(root)
    if not root.is_absolute() or not hasattr(os, "O_NOFOLLOW"):
        raise ExternalExecutionLockError("external execution lock root is unsafe")
    try:
        fd = os.open(
            root,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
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
        raise ExternalExecutionLockError("external execution lock root is unsafe") from error


def _open_mutex(root_fd: int) -> int:
    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        fd = os.open(_MUTEX_NAME, flags, 0o600, dir_fd=root_fd)
        info = os.fstat(fd)
        named = os.stat(_MUTEX_NAME, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
            or (info.st_dev, info.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        fcntl.flock(fd, fcntl.LOCK_EX)
        locked = os.fstat(fd)
        locked_name = os.stat(_MUTEX_NAME, dir_fd=root_fd, follow_symlinks=False)
        if (locked.st_dev, locked.st_ino) != (locked_name.st_dev, locked_name.st_ino):
            raise OSError
        return fd
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        raise ExternalExecutionLockError("external execution lock mutex is unsafe") from error


def _validate_record(value: object) -> dict[str, object]:
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise ExternalExecutionLockError("external execution lock is invalid")
    record = value.copy()
    if set(record) != _FIELDS:
        raise ExternalExecutionLockError("external execution lock is invalid")
    dormant = (
        record["locked_generations"] == [E3_GENERATION, E4_GENERATION]
        and record["dormant_only"] is True
        and record["external_monotonic_head_digest"] is None
        and record["external_anchor_authority_uid"] is None
    )
    active = (
        record["locked_generations"] == [E3_GENERATION]
        and record["dormant_only"] is False
        and type(record["external_monotonic_head_digest"]) is str
        and _DIGEST.fullmatch(record["external_monotonic_head_digest"]) is not None
        and type(record["external_anchor_authority_uid"]) is int
        and record["external_anchor_authority_uid"] >= 0
        and record["external_anchor_authority_uid"] != os.getuid()
    )
    if (
        record["record_type"] != EXTERNAL_EXECUTION_LOCK_RECORD_TYPE
        or record["schema_version"] != 1
        or record["permanently_locked_generations"] != [E3_GENERATION]
        or not (dormant or active)
        or type(record["revision"]) is not int
        or record["revision"] < 1
    ):
        raise ExternalExecutionLockError("external execution lock is invalid")
    for field in ("source_digest", "runtime_digest", "self_digest"):
        if type(record[field]) is not str or _DIGEST.fullmatch(record[field]) is None:
            raise ExternalExecutionLockError("external execution lock is invalid")
    if record["self_digest"] != external_execution_lock_self_digest(record):
        raise ExternalExecutionLockError("external execution lock is invalid")
    return record


def _read_record(root_fd: int) -> dict[str, object]:
    fd = -1
    try:
        fd = os.open(
            _RECORD_NAME,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        held = os.fstat(fd)
        named = os.stat(_RECORD_NAME, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or held.st_size > 16384
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        payload = os.read(fd, 16385)
        after = os.fstat(fd)
        if len(payload) > 16384 or (
            held.st_dev,
            held.st_ino,
            held.st_size,
        ) != (after.st_dev, after.st_ino, after.st_size):
            raise OSError
        decoded = json.loads(payload.decode("utf-8"))
        if _canonical(decoded) != payload:
            raise ExternalExecutionLockError("external execution lock is invalid")
        return _validate_record(decoded)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ExternalExecutionLockError("external execution lock is invalid") from error
    finally:
        if fd >= 0:
            os.close(fd)


def create_external_execution_lock(
    *, source_digest: str, runtime_digest: str, root: Path | None = None
) -> dict[str, object]:
    """Atomically create the Task 1 e3/e4 lock; it cannot overwrite state."""

    if type(source_digest) is not str or _DIGEST.fullmatch(source_digest) is None:
        raise ExternalExecutionLockError("external execution lock source digest is invalid")
    if type(runtime_digest) is not str or _DIGEST.fullmatch(runtime_digest) is None:
        raise ExternalExecutionLockError("external execution lock runtime digest is invalid")
    selected_root = authority_root() if root is None else Path(root)
    root_fd = _open_private_root(selected_root)
    mutex_fd = -1
    temp_name: str | None = None
    try:
        mutex_fd = _open_mutex(root_fd)
        try:
            os.stat(_RECORD_NAME, dir_fd=root_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise ExternalExecutionLockError("external execution lock already exists")
        record: dict[str, object] = {
            "record_type": EXTERNAL_EXECUTION_LOCK_RECORD_TYPE,
            "schema_version": 1,
            "locked_generations": [E3_GENERATION, E4_GENERATION],
            "permanently_locked_generations": [E3_GENERATION],
            "source_digest": source_digest,
            "runtime_digest": runtime_digest,
            "dormant_only": True,
            "external_monotonic_head_digest": None,
            "external_anchor_authority_uid": None,
            "revision": 1,
            "self_digest": "",
        }
        record["self_digest"] = external_execution_lock_self_digest(record)
        payload = _canonical(record)
        temp_name = f".{_RECORD_NAME}.{secrets.token_hex(16)}.tmp"
        fd = os.open(
            temp_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=root_fd,
        )
        try:
            offset = 0
            while offset < len(payload):
                offset += os.write(fd, payload[offset:])
            os.fsync(fd)
            written = os.fstat(fd)
            if (
                not stat.S_ISREG(written.st_mode)
                or written.st_uid != os.getuid()
                or stat.S_IMODE(written.st_mode) != 0o600
                or written.st_nlink != 1
                or written.st_size != len(payload)
            ):
                raise OSError
        finally:
            os.close(fd)
        os.replace(temp_name, _RECORD_NAME, src_dir_fd=root_fd, dst_dir_fd=root_fd)
        temp_name = None
        os.fsync(root_fd)
        return _read_record(root_fd)
    except OSError as error:
        raise ExternalExecutionLockError("external execution lock persistence failed") from error
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name, dir_fd=root_fd)
            except OSError:
                pass
        if mutex_fd >= 0:
            os.close(mutex_fd)
        os.close(root_fd)


def load_external_execution_lock(*, root: Path | None = None) -> dict[str, object]:
    selected_root = authority_root() if root is None else Path(root)
    root_fd = _open_private_root(selected_root)
    mutex_fd = -1
    try:
        mutex_fd = _open_mutex(root_fd)
        return _read_record(root_fd)
    finally:
        if mutex_fd >= 0:
            os.close(mutex_fd)
        os.close(root_fd)


def assert_generation_execution_allowed(
    generation: str, *, root: Path | None = None
) -> None:
    """Use the fixed authority record and expose one exact deny to callers."""

    if type(generation) is not str or generation in {E3_GENERATION, E4_GENERATION}:
        try:
            record = load_external_execution_lock(root=root)
            if type(generation) is str and generation not in record["locked_generations"]:
                return
        except (ExternalExecutionLockError, OSError, TypeError, ValueError):
            pass
        raise ExternalExecutionLockError(EXTERNAL_EXECUTION_LOCK_DENIAL)
    try:
        record = load_external_execution_lock(root=root)
    except (ExternalExecutionLockError, OSError, TypeError, ValueError):
        raise ExternalExecutionLockError(EXTERNAL_EXECUTION_LOCK_DENIAL) from None
    if generation in record["locked_generations"]:
        raise ExternalExecutionLockError(EXTERNAL_EXECUTION_LOCK_DENIAL)


def assert_external_monotonic_authority_release_prerequisite(
    *,
    external_monotonic_head_digest: str | None,
    completion_authority_uid: int | None,
) -> None:
    """Pure authority-state release prerequisite; it never changes source eligibility."""

    if (
        type(external_monotonic_head_digest) is not str
        or _DIGEST.fullmatch(external_monotonic_head_digest) is None
        or type(completion_authority_uid) is not int
        or completion_authority_uid < 0
        or completion_authority_uid == os.getuid()
    ):
        raise ExternalExecutionLockError("external-monotonic-authority-release-prerequisite-missing")


__all__ = [
    "E3_GENERATION",
    "E4_GENERATION",
    "EXTERNAL_EXECUTION_LOCK_DENIAL",
    "EXTERNAL_EXECUTION_LOCK_RECORD_TYPE",
    "ExternalExecutionLockError",
    "assert_generation_execution_allowed",
    "assert_external_monotonic_authority_release_prerequisite",
    "callback_free_generation",
    "create_external_execution_lock",
    "external_execution_lock_self_digest",
    "load_external_execution_lock",
]
