"""Secret-safe metadata projection for one bounded Codex Home."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Mapping
from pathlib import Path


AUTH_METADATA_RECORD_TYPE = "stage_d_codex_auth_metadata_v1"
AUTH_CONTRACT_ID = "codex-cli-0.146.0-chatgpt"

_AUTH_MODE = "chatgpt"
_MAX_AUTH_BYTES = 1024 * 1024
_ERROR_MESSAGE = "Codex auth metadata is invalid"
_TOP_LEVEL_FIELDS = frozenset(
    {"OPENAI_API_KEY", "auth_mode", "last_refresh", "tokens"}
)
_TOKEN_FIELDS = frozenset(
    {"access_token", "account_id", "id_token", "refresh_token"}
)
_DIGEST_FIELDS = ("record_type", "auth_contract_id", "auth_mode")


class AuthMetadataError(ValueError):
    """The bounded Codex Home does not prove the frozen auth contract."""


class _InvalidAuthMetadata(Exception):
    """Internal sentinel that never carries credential-derived text."""


def _reject_duplicate_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _InvalidAuthMetadata
        result[key] = value
    return result


def auth_metadata_digest(value: Mapping[str, object]) -> str:
    """Digest exactly the three non-secret fields in an auth projection."""

    try:
        projected = {field: value[field] for field in _DIGEST_FIELDS}
        if any(not isinstance(item, str) for item in projected.values()):
            raise _InvalidAuthMetadata
        encoded = json.dumps(
            projected,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (KeyError, TypeError, ValueError, _InvalidAuthMetadata):
        raise AuthMetadataError(_ERROR_MESSAGE) from None
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _read_bounded_auth_file(codex_home: Path) -> bytes:
    if not hasattr(os, "O_NOFOLLOW"):
        raise _InvalidAuthMetadata
    home_fd = os.open(
        codex_home,
        os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
    )
    auth_fd: int | None = None
    try:
        auth_fd = os.open(
            "auth.json",
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
            dir_fd=home_fd,
        )
        before = os.fstat(auth_fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size > _MAX_AUTH_BYTES
        ):
            raise _InvalidAuthMetadata
        chunks: list[bytes] = []
        total = 0
        while total <= _MAX_AUTH_BYTES:
            chunk = os.read(auth_fd, min(64 * 1024, _MAX_AUTH_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > _MAX_AUTH_BYTES:
            raise _InvalidAuthMetadata
        raw = b"".join(chunks)
        after = os.fstat(auth_fd)
        directory_entry = os.stat(
            "auth.json",
            dir_fd=home_fd,
            follow_symlinks=False,
        )
        if (
            before.st_dev,
            before.st_ino,
            before.st_mode,
            before.st_nlink,
            before.st_size,
            before.st_ctime_ns,
            before.st_mtime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_nlink,
            after.st_size,
            after.st_ctime_ns,
            after.st_mtime_ns,
        ) or (
            directory_entry.st_dev,
            directory_entry.st_ino,
            directory_entry.st_mode,
            directory_entry.st_nlink,
            directory_entry.st_size,
            directory_entry.st_ctime_ns,
            directory_entry.st_mtime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_nlink,
            after.st_size,
            after.st_ctime_ns,
            after.st_mtime_ns,
        ) or total != before.st_size:
            raise _InvalidAuthMetadata
        return raw
    finally:
        if auth_fd is not None:
            os.close(auth_fd)
        os.close(home_fd)


def _validate_auth_document(value: object) -> None:
    if not isinstance(value, dict) or set(value) != _TOP_LEVEL_FIELDS:
        raise _InvalidAuthMetadata
    if value["OPENAI_API_KEY"] is not None or value["auth_mode"] != _AUTH_MODE:
        raise _InvalidAuthMetadata
    if not isinstance(value["last_refresh"], str):
        raise _InvalidAuthMetadata
    tokens = value["tokens"]
    if not isinstance(tokens, dict) or set(tokens) != _TOKEN_FIELDS:
        raise _InvalidAuthMetadata
    if any(not isinstance(tokens[field], str) for field in _TOKEN_FIELDS):
        raise _InvalidAuthMetadata


def read_auth_metadata(
    codex_home: Path,
    *,
    provider_home_digest: str,
    codex_home_digest: str,
) -> dict[str, object]:
    """Validate auth material and return only its frozen non-secret metadata."""

    try:
        if provider_home_digest != codex_home_digest:
            raise _InvalidAuthMetadata
        raw = _read_bounded_auth_file(Path(codex_home))
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_pairs,
        )
        _validate_auth_document(value)
        body: dict[str, object] = {
            "record_type": AUTH_METADATA_RECORD_TYPE,
            "auth_contract_id": AUTH_CONTRACT_ID,
            "auth_mode": _AUTH_MODE,
        }
        body["auth_metadata_digest"] = auth_metadata_digest(body)
        return body
    except (
        AuthMetadataError,
        json.JSONDecodeError,
        OSError,
        RecursionError,
        UnicodeDecodeError,
        ValueError,
        _InvalidAuthMetadata,
    ):
        raise AuthMetadataError(_ERROR_MESSAGE) from None


__all__ = [
    "AUTH_CONTRACT_ID",
    "AUTH_METADATA_RECORD_TYPE",
    "AuthMetadataError",
    "auth_metadata_digest",
    "read_auth_metadata",
]
