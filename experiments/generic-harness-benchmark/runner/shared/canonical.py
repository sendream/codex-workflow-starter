"""Strict canonical JSON and SHA-256 primitives.

This module intentionally has no calibration-runner dependencies so the
independent evaluator and verifier can share bytes and digests without sharing
business semantics.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any


_CHUNK_SIZE = 1024 * 1024


class CanonicalContractError(ValueError):
    """A value or file violates the shared canonical contract."""


def _reject_duplicate(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise CanonicalContractError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def _reject_constant(value: str) -> None:
    raise CanonicalContractError(f"non-standard JSON constant: {value}")


def canonical_bytes(value: object) -> bytes:
    """Return the single UTF-8 representation used by formal artifacts."""

    try:
        text = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as error:
        raise CanonicalContractError("value is not canonical JSON") from error
    return (text + "\n").encode("utf-8")


def digest_value(value: object) -> str:
    """Return a prefixed SHA-256 digest of a canonical JSON value."""

    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()


@dataclass(frozen=True)
class _RegularSnapshot:
    device: int
    inode: int
    mode: int
    links: int
    size: int
    uid: int
    gid: int
    modified_ns: int
    changed_ns: int


@dataclass(frozen=True)
class FileDigest:
    digest: str
    device: int
    inode: int

    @property
    def identity(self) -> tuple[int, int]:
        return self.device, self.inode


def _snapshot_regular(
    metadata: os.stat_result,
    *,
    label: str,
) -> _RegularSnapshot:
    if not stat.S_ISREG(metadata.st_mode):
        raise CanonicalContractError(f"{label} is not a regular file")
    if metadata.st_nlink != 1:
        raise CanonicalContractError(
            f"{label} must have exactly one filesystem link"
        )
    return _RegularSnapshot(
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=metadata.st_mode,
        links=metadata.st_nlink,
        size=metadata.st_size,
        uid=metadata.st_uid,
        gid=metadata.st_gid,
        modified_ns=metadata.st_mtime_ns,
        changed_ns=metadata.st_ctime_ns,
    )


def _read_flags() -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    return flags


def _safe_entry_name(name: str) -> str:
    if (
        not isinstance(name, str)
        or not name
        or name in {".", ".."}
        or os.sep in name
        or (os.altsep is not None and os.altsep in name)
    ):
        raise CanonicalContractError("artifact name must be one path component")
    return name


def _open_regular(path: Path) -> tuple[int, _RegularSnapshot]:
    label = f"path {path}"
    try:
        before = os.stat(path, follow_symlinks=False)
    except OSError as error:
        raise CanonicalContractError(
            f"path is not a readable regular file: {path}"
        ) from error
    before_snapshot = _snapshot_regular(before, label=label)

    try:
        descriptor = os.open(path, _read_flags())
    except OSError as error:
        raise CanonicalContractError(
            f"path is not a readable regular file: {path}"
        ) from error
    try:
        opened_snapshot = _snapshot_regular(
            os.fstat(descriptor),
            label=label,
        )
        if opened_snapshot != before_snapshot:
            raise CanonicalContractError(f"path changed while opening: {path}")
    except Exception:
        os.close(descriptor)
        raise
    return descriptor, opened_snapshot


def _open_regular_at(
    directory_fd: int,
    name: str,
) -> tuple[int, _RegularSnapshot]:
    selected_name = _safe_entry_name(name)
    label = f"artifact {selected_name}"
    try:
        before = os.stat(
            selected_name,
            dir_fd=directory_fd,
            follow_symlinks=False,
        )
    except OSError as error:
        raise CanonicalContractError(
            f"artifact is not a readable regular file: {selected_name}"
        ) from error
    before_snapshot = _snapshot_regular(before, label=label)
    try:
        descriptor = os.open(
            selected_name,
            _read_flags(),
            dir_fd=directory_fd,
        )
    except OSError as error:
        raise CanonicalContractError(
            f"artifact is not a readable regular file: {selected_name}"
        ) from error
    try:
        opened_snapshot = _snapshot_regular(
            os.fstat(descriptor),
            label=label,
        )
        if opened_snapshot != before_snapshot:
            raise CanonicalContractError(
                f"artifact changed while opening: {selected_name}"
            )
    except Exception:
        os.close(descriptor)
        raise
    return descriptor, opened_snapshot


def _verify_regular(
    descriptor: int,
    opened_snapshot: _RegularSnapshot,
    *,
    path: Path | None = None,
    directory_fd: int | None = None,
    name: str | None = None,
) -> None:
    if path is not None:
        label = f"path {path}"
    elif directory_fd is not None and name is not None:
        label = f"artifact {name}"
    else:
        raise AssertionError("regular-file binding is missing")

    final_snapshot = _snapshot_regular(os.fstat(descriptor), label=label)
    if final_snapshot != opened_snapshot:
        raise CanonicalContractError(f"{label} changed while being read")
    try:
        if path is not None:
            bound = os.stat(path, follow_symlinks=False)
        else:
            bound = os.stat(
                name,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )
    except OSError as error:
        raise CanonicalContractError(
            f"{label} changed while being read"
        ) from error
    if _snapshot_regular(bound, label=label) != final_snapshot:
        raise CanonicalContractError(f"{label} changed while being read")


def _read_open_regular(
    descriptor: int,
    opened_snapshot: _RegularSnapshot,
    *,
    path: Path | None = None,
    directory_fd: int | None = None,
    name: str | None = None,
) -> bytes:
    chunks: list[bytes] = []
    try:
        while True:
            chunk = os.read(descriptor, _CHUNK_SIZE)
            if not chunk:
                _verify_regular(
                    descriptor,
                    opened_snapshot,
                    path=path,
                    directory_fd=directory_fd,
                    name=name,
                )
                return b"".join(chunks)
            chunks.append(chunk)
    except CanonicalContractError:
        raise
    except OSError as error:
        label = path if path is not None else name
        raise CanonicalContractError(f"failed to read file: {label}") from error


def _read_regular(path: Path) -> bytes:
    descriptor, opened_snapshot = _open_regular(path)
    try:
        return _read_open_regular(
            descriptor,
            opened_snapshot,
            path=path,
        )
    finally:
        os.close(descriptor)


def _read_regular_at(directory_fd: int, name: str) -> bytes:
    descriptor, opened_snapshot = _open_regular_at(directory_fd, name)
    try:
        return _read_open_regular(
            descriptor,
            opened_snapshot,
            directory_fd=directory_fd,
            name=name,
        )
    finally:
        os.close(descriptor)


def _digest_open_regular(
    descriptor: int,
    opened_snapshot: _RegularSnapshot,
    *,
    path: Path | None = None,
    directory_fd: int | None = None,
    name: str | None = None,
) -> str:
    digest = hashlib.sha256()
    try:
        while True:
            chunk = os.read(descriptor, _CHUNK_SIZE)
            if not chunk:
                _verify_regular(
                    descriptor,
                    opened_snapshot,
                    path=path,
                    directory_fd=directory_fd,
                    name=name,
                )
                return "sha256:" + digest.hexdigest()
            digest.update(chunk)
    except CanonicalContractError:
        raise
    except OSError as error:
        label = path if path is not None else name
        raise CanonicalContractError(f"failed to hash file: {label}") from error


def digest_file(path: Path) -> str:
    """Hash exact bytes from a non-symlink regular file."""

    return digest_file_with_identity(path).digest


def digest_file_with_identity(path: Path) -> FileDigest:
    """Hash exact bytes and report identity from the hashed descriptor."""

    descriptor, opened_snapshot = _open_regular(path)
    try:
        digest = _digest_open_regular(
            descriptor,
            opened_snapshot,
            path=path,
        )
        return FileDigest(
            digest=digest,
            device=opened_snapshot.device,
            inode=opened_snapshot.inode,
        )
    finally:
        os.close(descriptor)


def digest_file_at(directory_fd: int, name: str) -> str:
    """Hash one file relative to an already trusted directory descriptor."""

    descriptor, opened_snapshot = _open_regular_at(directory_fd, name)
    try:
        return _digest_open_regular(
            descriptor,
            opened_snapshot,
            directory_fd=directory_fd,
            name=name,
        )
    finally:
        os.close(descriptor)


def _decode_object(
    encoded: bytes,
    *,
    label: str,
    location: str,
) -> dict[str, object]:
    try:
        text = encoded.decode("utf-8")
    except UnicodeDecodeError as error:
        raise CanonicalContractError(
            f"{label} is not valid UTF-8: {location}"
        ) from error
    try:
        value = json.loads(
            text,
            object_pairs_hook=_reject_duplicate,
            parse_constant=_reject_constant,
        )
    except CanonicalContractError:
        raise
    except (json.JSONDecodeError, TypeError, ValueError) as error:
        raise CanonicalContractError(
            f"{label} is not valid JSON: {location}"
        ) from error
    if not isinstance(value, dict):
        raise CanonicalContractError(f"{label} must be an object: {location}")
    return value


def load_object(path: Path, *, label: str) -> dict[str, object]:
    """Load one strict JSON object from a non-symlink regular file."""

    return _decode_object(
        _read_regular(path),
        label=label,
        location=str(path),
    )


def load_object_at(
    directory_fd: int,
    name: str,
    *,
    label: str,
) -> dict[str, object]:
    """Load strict JSON relative to an already trusted directory descriptor."""

    selected_name = _safe_entry_name(name)
    return _decode_object(
        _read_regular_at(directory_fd, selected_name),
        label=label,
        location=selected_name,
    )


def _directory_flags() -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    return flags


def _transient_publication(directory_fd: int, name: str) -> bool:
    try:
        metadata = os.stat(
            name,
            dir_fd=directory_fd,
            follow_symlinks=False,
        )
    except OSError:
        return False
    return stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 2


def _existing_bytes_at(directory_fd: int, name: str) -> bytes | None:
    for attempt in range(32):
        try:
            return _read_regular_at(directory_fd, name)
        except CanonicalContractError:
            try:
                os.stat(
                    name,
                    dir_fd=directory_fd,
                    follow_symlinks=False,
                )
            except FileNotFoundError:
                return None
            if attempt < 31 and _transient_publication(directory_fd, name):
                if hasattr(os, "sched_yield"):
                    os.sched_yield()
                continue
            raise
    raise AssertionError("unreachable publication retry")


def write_once_json_at(
    directory_fd: int,
    name: str,
    value: object,
) -> None:
    """Publish canonical JSON relative to a trusted parent descriptor."""

    selected_name = _safe_entry_name(name)
    desired = canonical_bytes(value)
    existing = _existing_bytes_at(directory_fd, selected_name)
    if existing is not None:
        if existing != desired:
            raise CanonicalContractError(
                "write-once target has different content: "
                f"{selected_name}"
            )
        return

    temporary = f".{selected_name}.{secrets.token_hex(12)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    descriptor: int | None = None
    temporary_exists = False
    try:
        descriptor = os.open(
            temporary,
            flags,
            0o600,
            dir_fd=directory_fd,
        )
        temporary_exists = True
        remaining = memoryview(desired)
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                raise CanonicalContractError(
                    f"failed to write temporary artifact: {temporary}"
                )
            remaining = remaining[written:]
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        try:
            os.link(
                temporary,
                selected_name,
                src_dir_fd=directory_fd,
                dst_dir_fd=directory_fd,
                follow_symlinks=False,
            )
        except FileExistsError:
            pass
    except CanonicalContractError:
        raise
    except OSError as error:
        raise CanonicalContractError(
            f"failed to publish write-once artifact: {selected_name}"
        ) from error
    finally:
        cleanup_error: OSError | None = None
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError as error:
                cleanup_error = error
        if temporary_exists:
            try:
                os.unlink(temporary, dir_fd=directory_fd)
            except FileNotFoundError:
                pass
            except OSError as error:
                cleanup_error = cleanup_error or error
        try:
            os.fsync(directory_fd)
        except OSError as error:
            cleanup_error = cleanup_error or error
        if cleanup_error is not None:
            raise CanonicalContractError(
                f"failed to finalize write-once artifact: {selected_name}"
            ) from cleanup_error

    published = _existing_bytes_at(directory_fd, selected_name)
    if published is None:
        raise CanonicalContractError(
            f"write-once target disappeared: {selected_name}"
        )
    if published != desired:
        raise CanonicalContractError(
            f"write-once target has different content: {selected_name}"
        )


def write_once_json(path: Path, value: object) -> None:
    """Atomically publish canonical JSON without replacing existing bytes."""

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise CanonicalContractError(
            f"cannot create artifact parent: {path.parent}"
        ) from error
    try:
        directory_fd = os.open(path.parent, _directory_flags())
    except OSError as error:
        raise CanonicalContractError(
            f"artifact parent is not a safe directory: {path.parent}"
        ) from error
    try:
        write_once_json_at(directory_fd, path.name, value)
    finally:
        os.close(directory_fd)
