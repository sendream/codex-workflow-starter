"""Strict, canonical and write-once JSON artifact helpers."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
from pathlib import Path
from typing import Any


_CHUNK_SIZE = 1024 * 1024


class ContractError(ValueError):
    """A tracked artifact violates the calibration contract."""


def _reject_duplicate(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ContractError(f"non-standard JSON constant: {value}")


def canonical_bytes(value: object) -> bytes:
    """Serialize a JSON value with one stable byte representation."""

    try:
        text = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as error:
        raise ContractError("value is not canonical JSON") from error
    return (text + "\n").encode("utf-8")


def digest_value(value: object) -> str:
    """Return the prefixed SHA-256 of a canonical JSON value."""

    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()


def _open_regular_file(path: Path) -> int:
    try:
        metadata = path.lstat()
    except OSError as error:
        raise ContractError(f"path is not a readable regular file: {path}") from error
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):
        raise ContractError(f"path is not a regular file: {path}")

    flags = os.O_RDONLY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise ContractError(f"path is not a readable regular file: {path}") from error
    try:
        opened_metadata = os.fstat(descriptor)
        if not stat.S_ISREG(opened_metadata.st_mode):
            raise ContractError(f"path is not a regular file: {path}")
        if (
            opened_metadata.st_dev != metadata.st_dev
            or opened_metadata.st_ino != metadata.st_ino
        ):
            raise ContractError(f"path changed while opening: {path}")
    except Exception:
        os.close(descriptor)
        raise
    return descriptor


def _read_regular_file(path: Path) -> bytes:
    descriptor = _open_regular_file(path)
    chunks: list[bytes] = []
    try:
        while True:
            chunk = os.read(descriptor, _CHUNK_SIZE)
            if not chunk:
                break
            chunks.append(chunk)
    except OSError as error:
        raise ContractError(f"failed to read regular file: {path}") from error
    finally:
        os.close(descriptor)
    return b"".join(chunks)


def digest_file(path: Path) -> str:
    """Hash exact bytes from a non-symlink regular file."""

    descriptor = _open_regular_file(path)
    digest = hashlib.sha256()
    try:
        while True:
            chunk = os.read(descriptor, _CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    except OSError as error:
        raise ContractError(f"failed to read regular file: {path}") from error
    finally:
        os.close(descriptor)
    return "sha256:" + digest.hexdigest()


def load_object(path: Path, *, label: str) -> dict[str, object]:
    """Load one strict JSON object from a non-symlink regular file."""

    raw = _read_regular_file(path)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ContractError(f"{label} is not valid UTF-8: {path}") from error
    try:
        value = json.loads(
            text,
            object_pairs_hook=_reject_duplicate,
            parse_constant=_reject_constant,
        )
    except ContractError:
        raise
    except (json.JSONDecodeError, TypeError, ValueError) as error:
        raise ContractError(f"{label} is not valid JSON: {path}") from error
    if not isinstance(value, dict):
        raise ContractError(f"{label} must be a JSON object: {path}")
    return value


def _existing_bytes(path: Path) -> bytes | None:
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise ContractError(f"cannot inspect target: {path}") from error
    return _read_regular_file(path)


def _fsync_directory(path: Path) -> None:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    descriptor = os.open(path, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_once_json(path: Path, value: object) -> None:
    """Atomically create a canonical JSON file, never replacing content."""

    desired = canonical_bytes(value)
    existing = _existing_bytes(path)
    if existing is not None:
        if existing != desired:
            raise ContractError(f"write-once target has different content: {path}")
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{path.name}.{secrets.token_hex(12)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    descriptor: int | None = None
    try:
        descriptor = os.open(temporary, flags, 0o600)
        view = memoryview(desired)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise ContractError(f"failed to write temporary artifact: {temporary}")
            view = view[written:]
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None

        try:
            os.link(temporary, path, follow_symlinks=False)
            _fsync_directory(path.parent)
        except FileExistsError:
            published = _existing_bytes(path)
            if published != desired:
                raise ContractError(f"write-once target has different content: {path}")
    except ContractError:
        raise
    except OSError as error:
        raise ContractError(f"failed to publish write-once artifact: {path}") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
