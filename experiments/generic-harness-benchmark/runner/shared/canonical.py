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


def _open_regular(path: Path) -> int:
    try:
        before = path.lstat()
    except OSError as error:
        raise CanonicalContractError(
            f"path is not a readable regular file: {path}"
        ) from error
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
        raise CanonicalContractError(f"path is not a regular file: {path}")

    flags = os.O_RDONLY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise CanonicalContractError(
            f"path is not a readable regular file: {path}"
        ) from error
    try:
        after = os.fstat(descriptor)
        if (
            not stat.S_ISREG(after.st_mode)
            or after.st_dev != before.st_dev
            or after.st_ino != before.st_ino
        ):
            raise CanonicalContractError(f"path changed while opening: {path}")
    except Exception:
        os.close(descriptor)
        raise
    return descriptor


def _read_regular(path: Path) -> bytes:
    descriptor = _open_regular(path)
    chunks: list[bytes] = []
    try:
        while True:
            chunk = os.read(descriptor, _CHUNK_SIZE)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
    except OSError as error:
        raise CanonicalContractError(f"failed to read file: {path}") from error
    finally:
        os.close(descriptor)


def digest_file(path: Path) -> str:
    """Hash exact bytes from a non-symlink regular file."""

    descriptor = _open_regular(path)
    digest = hashlib.sha256()
    try:
        while True:
            chunk = os.read(descriptor, _CHUNK_SIZE)
            if not chunk:
                return "sha256:" + digest.hexdigest()
            digest.update(chunk)
    except OSError as error:
        raise CanonicalContractError(f"failed to hash file: {path}") from error
    finally:
        os.close(descriptor)


def load_object(path: Path, *, label: str) -> dict[str, object]:
    """Load one strict JSON object from a non-symlink regular file."""

    try:
        text = _read_regular(path).decode("utf-8")
    except UnicodeDecodeError as error:
        raise CanonicalContractError(
            f"{label} is not valid UTF-8: {path}"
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
            f"{label} is not valid JSON: {path}"
        ) from error
    if not isinstance(value, dict):
        raise CanonicalContractError(f"{label} must be an object: {path}")
    return value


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
    """Atomically publish canonical JSON without replacing existing bytes."""

    desired = canonical_bytes(value)
    try:
        existing = _read_regular(path)
    except CanonicalContractError:
        try:
            path.lstat()
        except FileNotFoundError:
            existing = None
        else:
            raise
    if existing is not None:
        if existing != desired:
            raise CanonicalContractError(
                f"write-once target has different content: {path}"
            )
        return

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise CanonicalContractError(
            f"cannot create artifact parent: {path.parent}"
        ) from error
    temporary = path.parent / f".{path.name}.{secrets.token_hex(12)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    descriptor: int | None = None
    try:
        descriptor = os.open(temporary, flags, 0o600)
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
            os.link(temporary, path, follow_symlinks=False)
            _fsync_directory(path.parent)
        except FileExistsError:
            published = _read_regular(path)
            if published != desired:
                raise CanonicalContractError(
                    f"write-once target has different content: {path}"
                )
    except CanonicalContractError:
        raise
    except OSError as error:
        raise CanonicalContractError(
            f"failed to publish write-once artifact: {path}"
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
