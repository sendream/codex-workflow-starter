"""Verifier B-owned parser for the deterministic Stage C handoff.

This module deliberately does not import the Producer handoff module or any
of its archive, manifest, materialization, or Git policy.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Sequence
import weakref
import zlib

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_value,
)


ARCHIVE_NAME = "ghb-calibration-v2-g10-stage-c-handoff.tar.gz"
_ROOT_NAME = "ghb-calibration-v2-g10-stage-c-handoff"
_SUCCESSOR = "ghb-calibration-v2-g10"
_SHA256 = re.compile(r"^sha256:[0-9a-f]{64}$")
_SHA1 = re.compile(r"^[0-9a-f]{40}$")
_INDEX_NAME = re.compile(
    r"^formal/state/generation--[0-9a-f]{64}--index\.json$"
)
_GIT_REF = re.compile(
    r"^refs/(?:heads|tags)/[A-Za-z0-9][A-Za-z0-9._/-]*$"
)
_ACCEPTED_LOGICAL_MODES = frozenset(
    {"0400", "0444", "0500", "0555", "0600", "0640", "0644", "0700", "0750", "0755"}
)
_LOGICAL_ROOTS = (
    "formal/evidence",
    "formal/report",
    "formal/runtime-bundle",
    "formal/state",
    "results",
    "review",
    "source",
)
_CLOSED_SINGLE_FILES = frozenset(
    {
        "results/pre-i2-global-m0-result.json",
        "review/global-m0-review-instructions.md",
        "review/global-m0-review-profile.json",
        "source/source-manifest.json",
        "source/source.git.bundle",
    }
)
_TOP_LEVEL_FIELDS = frozenset(
    {
        "binding_paths",
        "generation",
        "logical_files",
        "logical_root_digests",
        "manifest_version",
        "record_type",
        "review_bindings",
    }
)
_LOGICAL_FIELDS = frozenset(
    {"byte_count", "logical_mode", "object_digest", "path"}
)
_BOUND_PATH_FIELDS = frozenset(
    {
        "evidence_manifest",
        "generation_index",
        "phase1a_report",
        "pre_i2_result",
        "source_bundle",
    }
)
_BOUND_DIGEST_FIELDS = frozenset(
    {
        "evidence_manifest_digest",
        "generation_index_digest",
        "phase1a_report_digest",
        "pre_i2_result_digest",
        "source_bundle_digest",
        "verified_closure_digest",
    }
)
_EVIDENCE_FIELDS = frozenset(
    {
        "artifacts",
        "implementation_commit",
        "manifest_content_digest",
        "manifest_version",
        "suite_generation",
    }
)
_SOURCE_MANIFEST_FIELDS = frozenset(
    {
        "benchmark_base_commit",
        "implementation_commit",
        "manifest_version",
        "object_format",
        "required_commits",
        "required_refs",
        "suite_generation",
        "tracked_paths",
    }
)
_REF_ROW_FIELDS = frozenset({"commit", "name"})
_TRACKED_ROW_FIELDS = frozenset({"blob_id", "mode", "path"})
_LIMIT = 1024 * 1024 * 1024
_B_DIRECTORY_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_DIRECTORY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_B_FILE_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_ISSUED_B_HANDOFFS: dict[
    int,
    tuple[weakref.ReferenceType[object], tuple[object, ...]],
] = {}


class StageCHandoffBError(ValueError):
    """Verifier B rejected a Stage C handoff."""

    def __init__(self, message: str, *, code: str = "stage_c_handoff_b_invalid"):
        super().__init__(message)
        self.code = code


def _reject(message: str, code: str) -> StageCHandoffBError:
    return StageCHandoffBError(message, code=code)


def _bytes_digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _decode_json(raw: bytes, label: str) -> dict[str, object]:
    def pairs(items: list[tuple[str, object]]) -> dict[str, object]:
        selected: dict[str, object] = {}
        for key, value in items:
            if key in selected:
                raise _reject(
                    f"{label} has a duplicate JSON key",
                    "handoff_manifest_invalid",
                )
            selected[key] = value
        return selected

    def constant(value: str) -> None:
        raise _reject(
            f"{label} has a non-standard JSON constant",
            "handoff_manifest_invalid",
        )

    try:
        result = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=pairs,
            parse_constant=constant,
        )
    except StageCHandoffBError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as error:
        raise _reject(
            f"{label} is not strict JSON",
            "handoff_manifest_invalid",
        ) from error
    if not isinstance(result, dict):
        raise _reject(
            f"{label} is not an object",
            "handoff_manifest_invalid",
        )
    try:
        encoded = canonical_bytes(result)
    except CanonicalContractError as error:
        raise _reject(
            f"{label} is not canonical JSON",
            "handoff_manifest_invalid",
        ) from error
    if encoded != raw:
        raise _reject(
            f"{label} does not use canonical bytes",
            "handoff_manifest_invalid",
        )
    return result


def _safe_posix(value: object, *, archive: bool) -> str:
    code = "archive_path_invalid" if archive else "logical_path_invalid"
    if type(value) is not str or not value or "\\" in value or "\x00" in value:
        raise _reject("path is not normalized", code)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise _reject("path is not UTF-8", code) from error
    selected = PurePosixPath(value)
    if (
        selected.is_absolute()
        or str(selected) != value
        or any(part in {"", ".", ".."} for part in selected.parts)
    ):
        raise _reject("path escapes its root", code)
    return value


class _BDescriptorBindingError(Exception):
    """Verifier B observed an unsafe or changing descriptor binding."""


class _BDescriptorSizeError(Exception):
    """Verifier B observed a file outside its closed read bound."""


def _same_b_metadata(
    left: os.stat_result,
    right: os.stat_result,
) -> bool:
    return (
        left.st_dev,
        left.st_ino,
        left.st_mode,
        left.st_nlink,
        left.st_size,
        left.st_mtime_ns,
        left.st_ctime_ns,
    ) == (
        right.st_dev,
        right.st_ino,
        right.st_mode,
        right.st_nlink,
        right.st_size,
        right.st_mtime_ns,
        right.st_ctime_ns,
    )


def _same_b_directory_identity(
    left: os.stat_result,
    right: os.stat_result,
) -> bool:
    return (
        left.st_dev,
        left.st_ino,
        stat.S_IFMT(left.st_mode),
    ) == (
        right.st_dev,
        right.st_ino,
        stat.S_IFMT(right.st_mode),
    )


class _BHeldBindings:
    def __init__(self) -> None:
        self.descriptors: list[int] = []
        self.roots: list[tuple[int, os.stat_result]] = []
        self.parents: list[
            tuple[int, str, int, os.stat_result]
        ] = []
        self.directories: list[
            tuple[int, str, int, os.stat_result]
        ] = []
        self.leaves: list[
            tuple[int, str, int, os.stat_result]
        ] = []

    def retain_root(self, descriptor: int) -> None:
        metadata = os.fstat(descriptor)
        if not stat.S_ISDIR(metadata.st_mode):
            raise _BDescriptorBindingError(
                "path root is not a directory"
            )
        self.descriptors.append(descriptor)
        self.roots.append((descriptor, metadata))

    def retain_parent(
        self,
        parent_fd: int,
        name: str,
        descriptor: int,
        metadata: os.stat_result,
    ) -> None:
        self.descriptors.append(descriptor)
        self.parents.append(
            (parent_fd, name, descriptor, metadata)
        )

    def retain_directory(
        self,
        parent_fd: int,
        name: str,
        descriptor: int,
        metadata: os.stat_result,
    ) -> None:
        self.descriptors.append(descriptor)
        self.directories.append(
            (parent_fd, name, descriptor, metadata)
        )

    def retain_leaf(
        self,
        parent_fd: int,
        name: str,
        descriptor: int,
        metadata: os.stat_result,
    ) -> None:
        self.descriptors.append(descriptor)
        self.leaves.append(
            (parent_fd, name, descriptor, metadata)
        )

    def verify(self) -> None:
        for parent, name, descriptor, opened in reversed(self.leaves):
            current_fd = os.fstat(descriptor)
            current_path = os.stat(
                name,
                dir_fd=parent,
                follow_symlinks=False,
            )
            if (
                not _same_b_metadata(opened, current_fd)
                or not _same_b_metadata(current_fd, current_path)
            ):
                raise _BDescriptorBindingError(
                    "leaf binding changed"
                )
        for parent, name, descriptor, opened in reversed(
            self.directories
        ):
            current_fd = os.fstat(descriptor)
            current_path = os.stat(
                name,
                dir_fd=parent,
                follow_symlinks=False,
            )
            if (
                not _same_b_metadata(opened, current_fd)
                or not _same_b_metadata(current_fd, current_path)
            ):
                raise _BDescriptorBindingError(
                    "directory binding changed"
                )
        for parent, name, descriptor, opened in reversed(
            self.parents
        ):
            current_fd = os.fstat(descriptor)
            current_path = os.stat(
                name,
                dir_fd=parent,
                follow_symlinks=False,
            )
            if (
                not _same_b_directory_identity(
                    opened,
                    current_fd,
                )
                or not _same_b_directory_identity(
                    current_fd,
                    current_path,
                )
            ):
                raise _BDescriptorBindingError(
                    "path parent binding changed"
                )
        for descriptor, opened in reversed(self.roots):
            if not _same_b_directory_identity(
                opened,
                os.fstat(descriptor),
            ):
                raise _BDescriptorBindingError("path root changed")

    def close(self) -> None:
        for descriptor in reversed(self.descriptors):
            try:
                os.close(descriptor)
            except OSError:
                pass
        self.descriptors.clear()


def _b_host_path_components(
    path: Path | str,
) -> tuple[bool, tuple[str, ...]]:
    try:
        raw = os.fspath(path)
    except TypeError as error:
        raise _BDescriptorBindingError(
            "host path is not path-like"
        ) from error
    if type(raw) is not str or not raw or "\x00" in raw:
        raise _BDescriptorBindingError("host path is invalid")
    absolute = raw.startswith(os.sep)
    components = raw.split(os.sep)
    if absolute:
        components = components[1:]
    if (
        not components
        or any(
            component in {"", ".", ".."}
            for component in components
        )
    ):
        raise _BDescriptorBindingError(
            "host path is not lexically canonical"
        )
    return absolute, tuple(components)


def _b_held_parent(
    path: Path | str,
    bindings: _BHeldBindings,
) -> tuple[int, str]:
    absolute, parts = _b_host_path_components(path)
    root_fd = os.open(
        os.sep if absolute else ".",
        _B_DIRECTORY_FLAGS,
    )
    bindings.retain_root(root_fd)
    current_fd = root_fd
    for component in parts[:-1]:
        before = os.stat(
            component,
            dir_fd=current_fd,
            follow_symlinks=False,
        )
        if not stat.S_ISDIR(before.st_mode):
            raise _BDescriptorBindingError(
                "path parent is not a directory"
            )
        child_fd = os.open(
            component,
            _B_DIRECTORY_FLAGS,
            dir_fd=current_fd,
        )
        opened = os.fstat(child_fd)
        if not _same_b_metadata(before, opened):
            os.close(child_fd)
            raise _BDescriptorBindingError(
                "path parent changed while opening"
            )
        bindings.retain_parent(
            current_fd,
            component,
            child_fd,
            opened,
        )
        current_fd = child_fd
    return current_fd, parts[-1]


def _b_held_regular(
    path: Path | str,
    bindings: _BHeldBindings,
) -> tuple[int, os.stat_result]:
    parent_fd, name = _b_held_parent(path, bindings)
    before = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise _BDescriptorBindingError(
            "leaf is not a single-link file"
        )
    descriptor = os.open(
        name,
        _B_FILE_FLAGS,
        dir_fd=parent_fd,
    )
    opened = os.fstat(descriptor)
    if not _same_b_metadata(before, opened):
        os.close(descriptor)
        raise _BDescriptorBindingError(
            "leaf changed while opening"
        )
    bindings.retain_leaf(
        parent_fd,
        name,
        descriptor,
        opened,
    )
    return descriptor, opened


def _b_read_descriptor(
    descriptor: int,
    opened: os.stat_result,
    *,
    maximum: int,
) -> bytes:
    if opened.st_size > maximum:
        raise _BDescriptorSizeError(
            "file exceeds its closed read bound"
        )
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = os.read(
            descriptor,
            min(65536, maximum + 1 - total),
        )
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > maximum:
            raise _BDescriptorSizeError(
                "file exceeds its closed read bound"
            )
    raw = b"".join(chunks)
    if len(raw) != opened.st_size or not _same_b_metadata(
        opened,
        os.fstat(descriptor),
    ):
        raise _BDescriptorBindingError("leaf changed during read")
    return raw


def _read_archive_file(path: Path | str) -> bytes:
    try:
        _absolute, components = _b_host_path_components(path)
    except _BDescriptorBindingError as error:
        raise _reject(
            "archive path is not lexically canonical",
            "archive_unavailable",
        ) from error
    if components[-1] != ARCHIVE_NAME:
        raise _reject(
            f"archive name must be {ARCHIVE_NAME}",
            "archive_name_invalid",
        )
    bindings = _BHeldBindings()
    try:
        descriptor, opened = _b_held_regular(path, bindings)
        raw = _b_read_descriptor(
            descriptor,
            opened,
            maximum=_LIMIT,
        )
        bindings.verify()
        return raw
    except (
        _BDescriptorBindingError,
        _BDescriptorSizeError,
        OSError,
    ) as error:
        raise _reject(
            "handoff archive is unavailable or changed",
            "archive_unavailable",
        ) from error
    finally:
        bindings.close()


def _gunzip(raw: bytes) -> bytes:
    if raw[:10] != b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff":
        raise _reject(
            "gzip header is outside the fixed contract",
            "gzip_header_invalid",
        )
    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    chunks: list[bytes] = []
    total = 0
    offset = 0
    pending = b""
    try:
        while not decompressor.eof:
            if not pending:
                if offset >= len(raw):
                    break
                pending = raw[offset : offset + 65536]
                offset += len(pending)
            allowance = _LIMIT + 1 - total
            if allowance <= 0:
                raise _reject(
                    "inflated archive exceeds its bound",
                    "archive_size_invalid",
                )
            produced = decompressor.decompress(
                pending,
                allowance,
            )
            tail = decompressor.unconsumed_tail
            consumed = len(pending) - len(tail)
            pending = tail
            if produced:
                chunks.append(produced)
                total += len(produced)
                if total > _LIMIT:
                    raise _reject(
                        "inflated archive exceeds its bound",
                        "archive_size_invalid",
                    )
            if (
                consumed == 0
                and not produced
                and not decompressor.eof
            ):
                raise _reject(
                    "gzip payload made no bounded progress",
                    "gzip_stream_invalid",
                )
    except zlib.error as error:
        raise _reject("gzip payload is invalid", "gzip_stream_invalid") from error
    if (
        not decompressor.eof
        or decompressor.unused_data
        or decompressor.unconsumed_tail
        or pending
        or offset != len(raw)
    ):
        raise _reject(
            "gzip payload is concatenated or has trailing bytes",
            "gzip_stream_invalid",
        )
    return b"".join(chunks)


def _parse_octal(field: bytes, label: str) -> int:
    if (
        not field
        or field[-1:] != b"\0"
        or not field[:-1]
        or any(byte not in b"01234567" for byte in field[:-1])
    ):
        raise _reject(
            f"USTAR {label} is not canonical octal",
            "ustar_header_invalid",
        )
    return int(field[:-1], 8)


def _zero_terminated(field: bytes, label: str) -> bytes:
    position = field.find(b"\0")
    if position < 0:
        return field
    if any(field[position + 1 :]):
        raise _reject(
            f"USTAR {label} padding is nonzero",
            "ustar_header_invalid",
        )
    return field[:position]


@dataclass(frozen=True, slots=True)
class _Member:
    data: bytes
    mode: int
    name: str
    typeflag: bytes


def _read_ustar(raw: bytes) -> tuple[_Member, ...]:
    if len(raw) < 1024 or len(raw) % 512:
        raise _reject("USTAR stream size is invalid", "ustar_header_invalid")
    result: list[_Member] = []
    names: set[str] = set()
    cursor = 0
    terminated = False
    while cursor + 512 <= len(raw):
        header = raw[cursor : cursor + 512]
        if header == b"\0" * 512:
            if raw[cursor:] != b"\0" * (len(raw) - cursor):
                raise _reject(
                    "USTAR has nonzero data after termination",
                    "ustar_header_invalid",
                )
            terminated = True
            break
        checksum = header[148:156]
        if (
            checksum[-2:] != b"\0 "
            or any(byte not in b"01234567" for byte in checksum[:6])
        ):
            raise _reject("USTAR checksum encoding changed", "ustar_header_invalid")
        observed_checksum = int(checksum[:6], 8)
        expected_checksum = sum(header[:148]) + 256 + sum(header[156:])
        if observed_checksum != expected_checksum:
            raise _reject("USTAR checksum mismatch", "ustar_header_invalid")
        if header[257:263] != b"ustar\0" or header[263:265] != b"00":
            raise _reject(
                "USTAR magic/version changed",
                "ustar_header_invalid",
            )
        typeflag = header[156:157]
        if typeflag not in {b"0", b"5"}:
            raise _reject(
                "USTAR member type is forbidden",
                "archive_entry_type_forbidden",
            )
        if (
            _parse_octal(header[108:116], "uid") != 0
            or _parse_octal(header[116:124], "gid") != 0
            or _parse_octal(header[136:148], "mtime") != 0
            or header[265:329] != b"\0" * 64
            or header[329:345] != b"\0" * 16
            or header[500:512] != b"\0" * 12
        ):
            raise _reject(
                "USTAR fixed owner/device values changed",
                "ustar_header_invalid",
            )
        name_bytes = _zero_terminated(header[:100], "name")
        prefix_bytes = _zero_terminated(header[345:500], "prefix")
        try:
            name = b"/".join(
                item for item in (prefix_bytes, name_bytes) if item
            ).decode("utf-8")
        except UnicodeDecodeError as error:
            raise _reject("USTAR member name is not UTF-8", "archive_path_invalid") from error
        if typeflag == b"5":
            if not name.endswith("/"):
                raise _reject(
                    "USTAR directory name lacks its canonical slash",
                    "ustar_header_invalid",
                )
            name = name[:-1]
        elif name.endswith("/"):
            raise _reject(
                "USTAR regular name has a directory slash",
                "ustar_header_invalid",
            )
        name = _safe_posix(name, archive=True)
        if name in names:
            raise _reject("USTAR member is duplicated", "archive_entry_duplicate")
        names.add(name)
        if header[157:257] != b"\0" * 100:
            raise _reject(
                "USTAR member has a link target",
                "archive_entry_type_forbidden",
            )
        mode = _parse_octal(header[100:108], "mode")
        size = _parse_octal(header[124:136], "size")
        if typeflag == b"5":
            if mode != 0o755 or size:
                raise _reject(
                    "USTAR directory mode/size changed",
                    "archive_mode_invalid",
                )
        elif mode != 0o644:
            raise _reject(
                "USTAR regular-file mode changed",
                "archive_mode_invalid",
            )
        data_start = cursor + 512
        data_end = data_start + size
        next_cursor = data_start + ((size + 511) // 512) * 512
        if next_cursor > len(raw):
            raise _reject("USTAR member is truncated", "ustar_header_invalid")
        if raw[data_end:next_cursor] != b"\0" * (next_cursor - data_end):
            raise _reject("USTAR padding changed", "ustar_header_invalid")
        result.append(
            _Member(
                data=raw[data_start:data_end],
                mode=mode,
                name=name,
                typeflag=typeflag,
            )
        )
        cursor = next_cursor
    if not terminated or len(raw) - cursor < 1024:
        raise _reject("USTAR terminator is incomplete", "ustar_header_invalid")
    names_in_order = [member.name for member in result]
    if names_in_order != sorted(
        names_in_order,
        key=lambda value: value.encode("utf-8"),
    ):
        raise _reject("USTAR members are not sorted", "archive_order_invalid")
    return tuple(result)


def _split_inventory(
    members: Sequence[_Member],
) -> tuple[bytes, dict[str, bytes]]:
    if (
        not members
        or members[0].name != _ROOT_NAME
        or members[0].typeflag != b"5"
    ):
        raise _reject(
            "handoff has no unique top-level root",
            "archive_inventory_invalid",
        )
    regular = {
        member.name: member.data
        for member in members
        if member.typeflag == b"0"
    }
    manifest_path = f"{_ROOT_NAME}/handoff-manifest.json"
    if manifest_path not in regular:
        raise _reject("handoff manifest is absent", "handoff_manifest_invalid")
    objects: dict[str, bytes] = {}
    for path, raw in regular.items():
        if path == manifest_path:
            continue
        match = re.fullmatch(
            re.escape(_ROOT_NAME)
            + r"/objects/sha256/([0-9a-f]{2})/([0-9a-f]{62})",
            path,
        )
        if match is None:
            raise _reject(
                "regular archive member is not a content object",
                "archive_inventory_invalid",
            )
        digest = "sha256:" + match.group(1) + match.group(2)
        if _bytes_digest(raw) != digest:
            raise _reject(
                "content object does not match its path",
                "object_digest_mismatch",
            )
        objects[digest] = raw
    expected_directories = {_ROOT_NAME}
    for path in regular:
        components = path.split("/")
        expected_directories.update(
            "/".join(components[:ordinal])
            for ordinal in range(1, len(components))
        )
    observed_directories = {
        member.name for member in members if member.typeflag == b"5"
    }
    if expected_directories != observed_directories:
        raise _reject(
            "archive directory inventory is not exact",
            "archive_inventory_invalid",
        )
    return regular[manifest_path], objects


def _logical_root(path: str) -> str:
    candidates = [
        root
        for root in _LOGICAL_ROOTS
        if path == root or path.startswith(root + "/")
    ]
    if len(candidates) != 1:
        raise _reject(
            "logical file is outside the fixed roots",
            "logical_path_invalid",
        )
    return candidates[0]


def _validate_evidence(raw: bytes) -> None:
    manifest = _decode_json(raw, "Evidence Manifest")
    if (
        set(manifest) != _EVIDENCE_FIELDS
        or type(manifest["manifest_version"]) is not int
        or manifest["manifest_version"] != 2
        or manifest["suite_generation"] != _SUCCESSOR
        or not isinstance(manifest["implementation_commit"], str)
        or _SHA1.fullmatch(manifest["implementation_commit"]) is None
        or not isinstance(manifest["artifacts"], list)
    ):
        raise _reject(
            "Evidence Manifest fields are not exact",
            "handoff_manifest_invalid",
        )
    declared = manifest.get("manifest_content_digest")
    body = {
        key: value
        for key, value in manifest.items()
        if key != "manifest_content_digest"
    }
    if not isinstance(declared, str) or declared != digest_value(body):
        raise _reject(
            "Evidence Manifest self-digest changed",
            "handoff_manifest_invalid",
        )


def _read_manifest(
    raw: bytes,
    objects: Mapping[str, bytes],
) -> tuple[dict[str, object], tuple[dict[str, object], ...]]:
    manifest = _decode_json(raw, "Stage C handoff manifest")
    if set(manifest) != _TOP_LEVEL_FIELDS:
        raise _reject(
            "handoff manifest fields are not exact",
            "handoff_manifest_invalid",
        )
    if (
        type(manifest["manifest_version"]) is not int
        or manifest["manifest_version"] != 1
        or manifest["record_type"] != "stage_c_handoff"
        or manifest["generation"] != _SUCCESSOR
    ):
        raise _reject(
            "handoff manifest discriminator changed",
            "handoff_manifest_invalid",
        )
    supplied_rows = manifest["logical_files"]
    if not isinstance(supplied_rows, list) or not supplied_rows:
        raise _reject(
            "handoff logical file rows are absent",
            "handoff_manifest_invalid",
        )
    rows: list[dict[str, object]] = []
    paths: set[str] = set()
    used_objects: set[str] = set()
    for supplied in supplied_rows:
        if not isinstance(supplied, dict) or set(supplied) != _LOGICAL_FIELDS:
            raise _reject(
                "logical file row shape changed",
                "handoff_manifest_invalid",
            )
        path = _safe_posix(supplied["path"], archive=False)
        if path in paths:
            raise _reject(
                "logical file path is duplicated",
                "logical_path_duplicate",
            )
        paths.add(path)
        selected_root = _logical_root(path)
        if (
            selected_root in {"results", "review", "source"}
            and path not in _CLOSED_SINGLE_FILES
        ):
            raise _reject(
                "fixed logical root has an unknown file",
                "logical_path_invalid",
            )
        mode = supplied["logical_mode"]
        if type(mode) is not str or mode not in _ACCEPTED_LOGICAL_MODES:
            raise _reject("logical file mode is invalid", "logical_mode_invalid")
        digest = supplied["object_digest"]
        if type(digest) is not str or _SHA256.fullmatch(digest) is None:
            raise _reject(
                "logical object digest is malformed",
                "handoff_manifest_invalid",
            )
        count = supplied["byte_count"]
        if type(count) is not int or count < 0:
            raise _reject(
                "logical object byte count is invalid",
                "handoff_manifest_invalid",
            )
        object_bytes = objects.get(digest)
        if object_bytes is None:
            raise _reject("logical content object is absent", "object_missing")
        if _bytes_digest(object_bytes) != digest or len(object_bytes) != count:
            raise _reject(
                "logical content object drifted",
                "object_digest_mismatch",
            )
        used_objects.add(digest)
        rows.append(dict(supplied))
    if [row["path"] for row in rows] != sorted(
        (str(row["path"]) for row in rows),
        key=lambda value: value.encode("utf-8"),
    ):
        raise _reject(
            "logical file rows are not sorted",
            "handoff_manifest_invalid",
        )
    if set(objects) != used_objects:
        if used_objects - set(objects):
            raise _reject("logical content object is absent", "object_missing")
        raise _reject(
            "archive has an unreferenced content object",
            "object_inventory_invalid",
        )
    by_root: dict[str, list[dict[str, object]]] = {
        root: [] for root in _LOGICAL_ROOTS
    }
    for row in rows:
        by_root[_logical_root(str(row["path"]))].append(row)
    expected_root_digests = {
        root: digest_value(by_root[root]) for root in _LOGICAL_ROOTS
    }
    if manifest["logical_root_digests"] != expected_root_digests:
        raise _reject(
            "logical root digest does not reconstruct",
            "handoff_manifest_invalid",
        )

    bound_paths = manifest["binding_paths"]
    if (
        not isinstance(bound_paths, dict)
        or set(bound_paths) != _BOUND_PATH_FIELDS
    ):
        raise _reject(
            "bound logical path fields are not exact",
            "handoff_manifest_invalid",
        )
    if (
        bound_paths.get("source_bundle") != "source/source.git.bundle"
        or bound_paths.get("pre_i2_result")
        != "results/pre-i2-global-m0-result.json"
        or bound_paths.get("phase1a_report")
        != "formal/report/phase1a-hardening-report.json"
        or not isinstance(bound_paths.get("generation_index"), str)
        or _INDEX_NAME.fullmatch(str(bound_paths["generation_index"])) is None
        or not isinstance(bound_paths.get("evidence_manifest"), str)
        or not str(bound_paths["evidence_manifest"]).startswith(
            "formal/evidence/"
        )
        or not str(bound_paths["evidence_manifest"]).endswith(
            "/evidence-manifest.json"
        )
    ):
        raise _reject(
            "bound logical path changed",
            "handoff_manifest_invalid",
        )
    semantic_candidates = {
        "generation_index": [
            path
            for path in paths
            if _INDEX_NAME.fullmatch(path)
        ],
        "phase1a_report": [
            path
            for path in paths
            if path
            == "formal/report/phase1a-hardening-report.json"
        ],
        "evidence_manifest": [
            path
            for path in paths
            if path.startswith("formal/evidence/")
            and path.endswith("/evidence-manifest.json")
        ],
    }
    if any(
        len(candidates) != 1
        or candidates[0] != bound_paths[field]
        for field, candidates in semantic_candidates.items()
    ):
        raise _reject(
            "bound logical artifacts are ambiguous",
            "handoff_manifest_invalid",
        )
    row_by_path = {str(row["path"]): row for row in rows}
    if any(path not in row_by_path for path in bound_paths.values()):
        raise _reject(
            "bound logical artifact is absent",
            "handoff_manifest_invalid",
        )

    bound_digests = manifest["review_bindings"]
    if (
        not isinstance(bound_digests, dict)
        or set(bound_digests) != _BOUND_DIGEST_FIELDS
    ):
        raise _reject(
            "review digest binding fields are not exact",
            "handoff_manifest_invalid",
        )
    expected = {
        "evidence_manifest_digest": row_by_path[
            str(bound_paths["evidence_manifest"])
        ]["object_digest"],
        "generation_index_digest": row_by_path[
            str(bound_paths["generation_index"])
        ]["object_digest"],
        "phase1a_report_digest": row_by_path[
            str(bound_paths["phase1a_report"])
        ]["object_digest"],
        "pre_i2_result_digest": row_by_path[
            str(bound_paths["pre_i2_result"])
        ]["object_digest"],
        "source_bundle_digest": row_by_path[
            str(bound_paths["source_bundle"])
        ]["object_digest"],
    }
    if any(bound_digests.get(field) != digest for field, digest in expected.items()):
        raise _reject(
            "review digest does not bind its logical object",
            "handoff_manifest_invalid",
        )
    closure = bound_digests.get("verified_closure_digest")
    if not isinstance(closure, str) or _SHA256.fullmatch(closure) is None:
        raise _reject(
            "verified closure digest is malformed",
            "handoff_manifest_invalid",
        )
    evidence_row = row_by_path[str(bound_paths["evidence_manifest"])]
    _validate_evidence(objects[str(evidence_row["object_digest"])])
    return manifest, tuple(rows)


def _source_path(value: object) -> str:
    path = _safe_posix(value, archive=False)
    if path == ".git" or path.startswith(".git/") or "/.git/" in f"/{path}/":
        raise _reject(
            "tracked source path enters Git metadata",
            "source_manifest_invalid",
        )
    return path


def _source_manifest(raw: bytes, expected_generation: str) -> dict[str, object]:
    value = _decode_json(raw, "source manifest")
    if set(value) != _SOURCE_MANIFEST_FIELDS:
        raise _reject(
            "source manifest fields are not exact",
            "source_manifest_invalid",
        )
    if (
        type(value["manifest_version"]) is not int
        or value["manifest_version"] != 1
        or value["object_format"] != "sha1"
        or value["suite_generation"] != expected_generation
    ):
        raise _reject(
            "source manifest discriminator changed",
            "source_manifest_invalid",
        )
    base = value["benchmark_base_commit"]
    head = value["implementation_commit"]
    if (
        not isinstance(base, str)
        or _SHA1.fullmatch(base) is None
        or not isinstance(head, str)
        or _SHA1.fullmatch(head) is None
        or base == head
    ):
        raise _reject(
            "source commit identity is invalid",
            "source_manifest_invalid",
        )
    commits = value["required_commits"]
    if (
        not isinstance(commits, list)
        or len(commits) < 2
        or commits[:2] != [base, head]
        or any(not isinstance(item, str) or _SHA1.fullmatch(item) is None for item in commits)
        or len(commits) != len(set(commits))
    ):
        raise _reject(
            "source required-commit list is invalid",
            "source_manifest_invalid",
        )
    refs = value["required_refs"]
    if not isinstance(refs, list) or not refs:
        raise _reject(
            "source required-ref list is invalid",
            "source_manifest_invalid",
        )
    normalized_refs: list[dict[str, str]] = []
    for row in refs:
        if not isinstance(row, dict) or set(row) != _REF_ROW_FIELDS:
            raise _reject(
                "source ref row shape changed",
                "source_manifest_invalid",
            )
        name = row["name"]
        commit = row["commit"]
        if (
            not isinstance(name, str)
            or _GIT_REF.fullmatch(name) is None
            or not isinstance(commit, str)
            or _SHA1.fullmatch(commit) is None
            or commit not in commits
        ):
            raise _reject("source ref row is invalid", "source_manifest_invalid")
        normalized_refs.append({"commit": commit, "name": name})
    if normalized_refs != sorted(
        normalized_refs,
        key=lambda row: row["name"].encode("utf-8"),
    ) or len({row["name"] for row in normalized_refs}) != len(normalized_refs):
        raise _reject(
            "source refs are unsorted or duplicated",
            "source_manifest_invalid",
        )
    tracked = value["tracked_paths"]
    if not isinstance(tracked, list) or not tracked:
        raise _reject(
            "tracked source inventory is unavailable",
            "source_manifest_invalid",
        )
    normalized_tracked: list[dict[str, str]] = []
    for row in tracked:
        if not isinstance(row, dict) or set(row) != _TRACKED_ROW_FIELDS:
            raise _reject(
                "tracked source row shape changed",
                "source_manifest_invalid",
            )
        path = _source_path(row["path"])
        mode = row["mode"]
        blob = row["blob_id"]
        if mode not in {"100644", "100755"}:
            raise _reject(
                "tracked source mode is invalid",
                "source_manifest_invalid",
            )
        if not isinstance(blob, str) or _SHA1.fullmatch(blob) is None:
            raise _reject(
                "tracked source object is invalid",
                "source_manifest_invalid",
            )
        normalized_tracked.append({"blob_id": blob, "mode": mode, "path": path})
    if normalized_tracked != sorted(
        normalized_tracked,
        key=lambda row: row["path"].encode("utf-8"),
    ) or len({row["path"] for row in normalized_tracked}) != len(normalized_tracked):
        raise _reject(
            "tracked source paths are unsorted or duplicated",
            "source_manifest_invalid",
        )
    return value


def _git_env(
    discovery_ceiling: Path | None = None,
) -> dict[str, str]:
    environment = {
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_CONFIG_COUNT": "0",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_PROTOCOL_FROM_USER": "0",
        "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C",
        "PATH": os.environ.get("PATH", os.defpath),
    }
    if discovery_ceiling is not None:
        environment["GIT_CEILING_DIRECTORIES"] = os.fspath(
            discovery_ceiling
        )
    return environment


def _git(
    arguments: Sequence[str],
    cwd: Path | None = None,
    discovery_ceiling: Path | None = None,
) -> bytes:
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            env=_git_env(discovery_ceiling),
            check=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as error:
        raise _reject(
            "Git is unavailable for Verifier B reconstruction",
            "source_bundle_invalid",
        ) from error
    if result.returncode:
        raise _reject(
            "Verifier B Git operation failed: "
            + result.stderr.decode("utf-8", "replace").strip(),
            "source_bundle_invalid",
        )
    return result.stdout


def _checkout_source(logical: Path, checkout: Path, generation: str) -> None:
    manifest_path = logical / "source" / "source-manifest.json"
    bundle_path = logical / "source" / "source.git.bundle"
    value = _source_manifest(manifest_path.read_bytes(), generation)
    git_control = logical.parent / "git-control"
    try:
        git_control.mkdir(mode=0o700)
        git_control.chmod(0o700)
    except OSError as error:
        raise _reject(
            "Verifier B private Git control directory is unavailable",
            "source_bundle_invalid",
        ) from error
    bundle_heads = _git(
        ["bundle", "list-heads", str(bundle_path)],
        git_control,
        git_control,
    ).decode("utf-8")
    heads: dict[str, str] = {}
    for line in bundle_heads.splitlines():
        try:
            object_id, name = line.split(" ", 1)
        except ValueError as error:
            raise _reject(
                "bundle head row is malformed",
                "source_bundle_invalid",
            ) from error
        if _SHA1.fullmatch(object_id) is None or _GIT_REF.fullmatch(name) is None:
            raise _reject(
                "bundle head row is invalid",
                "source_bundle_invalid",
            )
        heads[name] = object_id
    expected_heads = {
        str(row["name"]): str(row["commit"])
        for row in value["required_refs"]  # type: ignore[union-attr]
    }
    if heads != expected_heads:
        raise _reject(
            "bundle heads do not equal the source manifest",
            "source_bundle_invalid",
        )
    _git(
        [
            "-c",
            "core.autocrlf=false",
            "clone",
            "-q",
            "--no-checkout",
            str(bundle_path),
            str(checkout),
        ],
        git_control,
        git_control,
    )
    if (checkout / ".git" / "objects" / "info" / "alternates").exists():
        raise _reject(
            "Verifier B checkout has an external object alternate",
            "source_bundle_invalid",
        )
    head = str(value["implementation_commit"])
    base = str(value["benchmark_base_commit"])
    for commit in value["required_commits"]:  # type: ignore[union-attr]
        probe = subprocess.run(
            ["git", "cat-file", "-e", f"{commit}^{{commit}}"],
            cwd=checkout,
            env=_git_env(),
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if probe.returncode:
            raise _reject(
                "required source commit object is missing",
                "source_git_object_missing",
            )
    ancestry = subprocess.run(
        ["git", "merge-base", "--is-ancestor", base, head],
        cwd=checkout,
        env=_git_env(),
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if ancestry.returncode:
        raise _reject(
            "source base ancestry cannot be proven",
            "source_git_object_missing",
        )
    raw_inventory = _git(["ls-tree", "-r", "-z", head], checkout)
    observed_inventory: list[dict[str, str]] = []
    for record in (item for item in raw_inventory.split(b"\0") if item):
        try:
            metadata, raw_path = record.split(b"\t", 1)
            mode, kind, blob = metadata.decode("ascii").split(" ")
            path = raw_path.decode("utf-8")
        except (UnicodeDecodeError, ValueError) as error:
            raise _reject(
                "source Git tree inventory is malformed",
                "source_git_inventory_mismatch",
            ) from error
        if kind != "blob":
            raise _reject(
                "source Git tree contains an unbound object type",
                "source_git_inventory_mismatch",
            )
        observed_inventory.append(
            {"blob_id": blob, "mode": mode, "path": path}
        )
    observed_paths = [row["path"] for row in observed_inventory]
    expected_paths = [
        row["path"]
        for row in value["tracked_paths"]  # type: ignore[union-attr]
    ]
    if observed_paths != expected_paths:
        raise _reject(
            "source Git tree inventory does not match its manifest",
            "source_git_inventory_mismatch",
        )
    _git(["checkout", "-q", "--detach", head], checkout)
    for row in value["tracked_paths"]:  # type: ignore[union-attr]
        path = str(row["path"])
        raw_tree = _git(["ls-tree", "-z", head, "--", path], checkout)
        tree_rows = [item for item in raw_tree.split(b"\0") if item]
        if len(tree_rows) != 1:
            raise _reject(
                "tracked path is missing from source tree",
                "source_git_blob_mismatch",
            )
        try:
            metadata, raw_path = tree_rows[0].split(b"\t", 1)
            mode, kind, blob = metadata.decode("ascii").split(" ")
            observed_path = raw_path.decode("utf-8")
        except (UnicodeDecodeError, ValueError) as error:
            raise _reject(
                "tracked source tree row is malformed",
                "source_git_blob_mismatch",
            ) from error
        if mode != row["mode"]:
            raise _reject(
                "tracked source tree mode changed",
                "source_git_mode_mismatch",
            )
        if kind != "blob" or blob != row["blob_id"] or observed_path != path:
            raise _reject(
                "tracked source tree blob changed",
                "source_git_blob_mismatch",
            )
        object_probe = subprocess.run(
            ["git", "cat-file", "-e", f"{blob}^{{blob}}"],
            cwd=checkout,
            env=_git_env(),
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if object_probe.returncode:
            raise _reject(
                "tracked source blob object is missing",
                "source_git_object_missing",
            )
        materialized = checkout.joinpath(*PurePosixPath(path).parts)
        try:
            info = os.stat(materialized, follow_symlinks=False)
        except OSError as error:
            raise _reject(
                "tracked checkout path is unavailable",
                "source_git_blob_mismatch",
            ) from error
        expected_mode = 0o755 if row["mode"] == "100755" else 0o644
        if not stat.S_ISREG(info.st_mode):
            raise _reject(
                "tracked checkout path mode changed",
                "source_git_mode_mismatch",
            )
        try:
            materialized.chmod(expected_mode, follow_symlinks=False)
            info = os.lstat(materialized)
        except OSError as error:
            raise _reject(
                "tracked checkout path mode normalization failed",
                "source_git_mode_mismatch",
            ) from error
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != expected_mode:
            raise _reject(
                "tracked checkout path mode changed",
                "source_git_mode_mismatch",
            )
        blob_bytes = _git(["cat-file", "blob", blob], checkout)
        if materialized.read_bytes() != blob_bytes:
            raise _reject(
                "tracked checkout path bytes changed",
                "source_git_blob_mismatch",
            )


def _b_expected_materialized_inventory(
    rows: Sequence[Mapping[str, object]],
) -> dict[tuple[str, ...], dict[str, str]]:
    expected: dict[tuple[str, ...], dict[str, str]] = {(): {}}
    for row in rows:
        parts = PurePosixPath(str(row["path"])).parts
        if not parts:
            raise _BDescriptorBindingError(
                "Verifier B logical path is empty"
            )
        for ordinal, component in enumerate(parts[:-1]):
            parent = tuple(parts[:ordinal])
            child = tuple(parts[: ordinal + 1])
            prior = expected[parent].setdefault(
                component,
                "directory",
            )
            if prior != "directory":
                raise _BDescriptorBindingError(
                    "Verifier B materialized type conflicts"
                )
            expected.setdefault(child, {})
        parent = tuple(parts[:-1])
        if parts[-1] in expected[parent]:
            raise _BDescriptorBindingError(
                "Verifier B materialized path conflicts"
            )
        expected[parent][parts[-1]] = "regular"
    return expected


def _b_create_held_materialized_directory(
    parent_fd: int,
    name: str,
    bindings: _BHeldBindings,
) -> tuple[int, os.stat_result]:
    os.mkdir(name, mode=0o755, dir_fd=parent_fd)
    created = os.stat(
        name,
        dir_fd=parent_fd,
        follow_symlinks=False,
    )
    if not stat.S_ISDIR(created.st_mode):
        raise _BDescriptorBindingError(
            "Verifier B directory creation changed type"
        )
    descriptor = os.open(
        name,
        _B_DIRECTORY_FLAGS,
        dir_fd=parent_fd,
    )
    retained = False
    try:
        opened = os.fstat(descriptor)
        if not _same_b_metadata(created, opened):
            raise _BDescriptorBindingError(
                "Verifier B directory changed while opening"
            )
        os.fchmod(descriptor, 0o755)
        baseline = os.fstat(descriptor)
        current = os.stat(
            name,
            dir_fd=parent_fd,
            follow_symlinks=False,
        )
        if (
            not stat.S_ISDIR(baseline.st_mode)
            or stat.S_IMODE(baseline.st_mode) != 0o755
            or not _same_b_metadata(baseline, current)
        ):
            raise _BDescriptorBindingError(
                "Verifier B directory baseline drifted"
            )
        bindings.retain_parent(
            parent_fd,
            name,
            descriptor,
            baseline,
        )
        retained = True
        return descriptor, baseline
    finally:
        if not retained:
            os.close(descriptor)


def _b_seal_materialized_inventory(
    expected: Mapping[tuple[str, ...], Mapping[str, str]],
    directory_by_parts: Mapping[tuple[str, ...], int],
    created_directories: Sequence[
        tuple[
            tuple[str, ...],
            int,
            str,
            int,
            os.stat_result,
        ]
    ],
    bindings: _BHeldBindings,
) -> None:
    if set(directory_by_parts) != set(expected):
        raise _BDescriptorBindingError(
            "Verifier B directory inventory is incomplete"
        )
    created_by_parts = {
        parts: (parent, name, descriptor, baseline)
        for parts, parent, name, descriptor, baseline
        in created_directories
    }
    if set(created_by_parts) != set(expected):
        raise _BDescriptorBindingError(
            "Verifier B directory bindings are incomplete"
        )
    for parts in sorted(expected):
        descriptor = directory_by_parts[parts]
        parent, name, bound_fd, baseline = created_by_parts[parts]
        if descriptor != bound_fd:
            raise _BDescriptorBindingError(
                "Verifier B directory descriptor drifted"
            )
        before = os.fstat(descriptor)
        if (
            not _same_b_directory_identity(baseline, before)
            or not stat.S_ISDIR(before.st_mode)
            or stat.S_IMODE(before.st_mode) != 0o755
        ):
            raise _BDescriptorBindingError(
                "Verifier B directory identity drifted"
            )
        names = os.listdir(descriptor)
        observed: dict[str, str] = {}
        for child_name in names:
            if (
                not isinstance(child_name, str)
                or child_name in {"", ".", ".."}
                or "/" in child_name
                or "\x00" in child_name
            ):
                raise _BDescriptorBindingError(
                    "Verifier B materialized child name is unsafe"
                )
            metadata = os.stat(
                child_name,
                dir_fd=descriptor,
                follow_symlinks=False,
            )
            if stat.S_ISDIR(metadata.st_mode):
                child_type = "directory"
            elif stat.S_ISREG(metadata.st_mode):
                child_type = "regular"
            else:
                raise _BDescriptorBindingError(
                    "Verifier B materialized child type is unsafe"
                )
            observed[child_name] = child_type
        final_names = os.listdir(descriptor)
        after = os.fstat(descriptor)
        current = os.stat(
            name,
            dir_fd=parent,
            follow_symlinks=False,
        )
        if (
            not _same_b_metadata(before, after)
            or not _same_b_metadata(after, current)
            or any(
                not isinstance(child_name, str)
                for child_name in final_names
            )
            or set(final_names) != set(observed)
            or observed != expected[parts]
        ):
            raise _BDescriptorBindingError(
                "Verifier B directory closure drifted"
            )
        bindings.directories.append(
            (parent, name, descriptor, after)
        )


def _materialize_files(
    rows: Sequence[Mapping[str, object]],
    objects: Mapping[str, bytes],
    destination: Path,
) -> None:
    bindings = _BHeldBindings()
    created_directories: list[
        tuple[
            tuple[str, ...],
            int,
            str,
            int,
            os.stat_result,
        ]
    ] = []
    directory_by_parts: dict[tuple[str, ...], int] = {}
    try:
        expected_inventory = _b_expected_materialized_inventory(rows)
        parent_fd, root_name = _b_held_parent(
            Path(destination),
            bindings,
        )
        root_fd, root_baseline = (
            _b_create_held_materialized_directory(
                parent_fd,
                root_name,
                bindings,
            )
        )
        created_directories.append(
            (
                (),
                parent_fd,
                root_name,
                root_fd,
                root_baseline,
            )
        )
        directory_by_parts[()] = root_fd

        for row in rows:
            parts = PurePosixPath(str(row["path"])).parts
            current_fd = root_fd
            prefix: tuple[str, ...] = ()
            for component in parts[:-1]:
                prefix += (component,)
                known = directory_by_parts.get(prefix)
                if known is not None:
                    current_fd = known
                    continue
                child_fd, child_baseline = (
                    _b_create_held_materialized_directory(
                        current_fd,
                        component,
                        bindings,
                    )
                )
                created_directories.append(
                    (
                        prefix,
                        current_fd,
                        component,
                        child_fd,
                        child_baseline,
                    )
                )
                directory_by_parts[prefix] = child_fd
                current_fd = child_fd

            desired_mode = int(str(row["logical_mode"]), 8)
            descriptor = os.open(
                parts[-1],
                os.O_RDWR
                | os.O_CREAT
                | os.O_EXCL
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0),
                desired_mode,
                dir_fd=current_fd,
            )
            bindings.descriptors.append(descriptor)
            raw = objects[str(row["object_digest"])]
            remaining = memoryview(raw)
            while remaining:
                count = os.write(descriptor, remaining)
                if count <= 0:
                    raise _BDescriptorBindingError(
                        "Verifier B materialization write failed"
                    )
                remaining = remaining[count:]
            os.fchmod(descriptor, desired_mode)
            os.fsync(descriptor)
            os.lseek(descriptor, 0, os.SEEK_SET)
            sealed = os.fstat(descriptor)
            if (
                not stat.S_ISREG(sealed.st_mode)
                or sealed.st_nlink != 1
                or stat.S_IMODE(sealed.st_mode) != desired_mode
                or sealed.st_size != len(raw)
                or _b_read_descriptor(
                    descriptor,
                    sealed,
                    maximum=len(raw),
                )
                != raw
            ):
                raise _BDescriptorBindingError(
                    "Verifier B materialized file drifted"
                )
            current = os.stat(
                parts[-1],
                dir_fd=current_fd,
                follow_symlinks=False,
            )
            if not _same_b_metadata(sealed, current):
                raise _BDescriptorBindingError(
                    "Verifier B materialized binding drifted"
                )
            bindings.leaves.append(
                (current_fd, parts[-1], descriptor, sealed)
            )

        _b_seal_materialized_inventory(
            expected_inventory,
            directory_by_parts,
            created_directories,
            bindings,
        )
        bindings.verify()
    except StageCHandoffBError:
        raise
    except (
        _BDescriptorBindingError,
        _BDescriptorSizeError,
        OSError,
    ) as error:
        raise _reject(
            "Verifier B materialization target or binding is unsafe",
            "materialization_drift",
        ) from error
    finally:
        bindings.close()


def _content_path(digest: str) -> str:
    suffix = digest[7:]
    return f"{_ROOT_NAME}/objects/sha256/{suffix[:2]}/{suffix[2:]}"


def _canonical_tar(
    manifest_raw: bytes,
    objects: Mapping[str, bytes],
) -> bytes:
    files = {
        f"{_ROOT_NAME}/handoff-manifest.json": manifest_raw,
        **{_content_path(digest): raw for digest, raw in objects.items()},
    }
    directories = {_ROOT_NAME}
    for path in files:
        components = path.split("/")
        directories.update(
            "/".join(components[:ordinal])
            for ordinal in range(1, len(components))
        )
    paths = sorted(
        [*directories, *files],
        key=lambda value: value.encode("utf-8"),
    )
    destination = io.BytesIO()
    with tarfile.open(
        fileobj=destination,
        mode="w",
        format=tarfile.USTAR_FORMAT,
    ) as output:
        for path in paths:
            member = tarfile.TarInfo(path)
            member.uid = 0
            member.gid = 0
            member.uname = ""
            member.gname = ""
            member.mtime = 0
            member.linkname = ""
            if path in directories:
                member.type = tarfile.DIRTYPE
                member.mode = 0o755
                member.size = 0
                output.addfile(member)
            else:
                raw = files[path]
                member.type = tarfile.REGTYPE
                member.mode = 0o644
                member.size = len(raw)
                output.addfile(member, io.BytesIO(raw))
    return destination.getvalue()


def _canonical_archive(
    manifest_raw: bytes,
    objects: Mapping[str, bytes],
) -> bytes:
    destination = io.BytesIO()
    with gzip.GzipFile(
        filename="",
        fileobj=destination,
        mode="wb",
        compresslevel=9,
        mtime=0,
    ) as stream:
        stream.write(_canonical_tar(manifest_raw, objects))
    raw = bytearray(destination.getvalue())
    raw[9] = 255
    return bytes(raw)


def _publish(path: Path, raw: bytes) -> None:
    destination = Path(path)
    if destination.name != ARCHIVE_NAME:
        raise _reject(
            f"archive output name must be {ARCHIVE_NAME}",
            "archive_name_invalid",
        )
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            destination,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
    except OSError as error:
        raise _reject(
            "archive repack output is not empty",
            "archive_output_invalid",
        ) from error
    try:
        remaining = memoryview(raw)
        while remaining:
            count = os.write(descriptor, remaining)
            if count <= 0:
                raise _reject(
                    "archive repack write failed",
                    "archive_output_invalid",
                )
            remaining = remaining[count:]
        os.fsync(descriptor)
    except Exception:
        try:
            destination.unlink()
        except OSError:
            pass
        raise
    finally:
        os.close(descriptor)


@dataclass(frozen=True, slots=True)
class HandoffRepackBResult:
    archive_digest: str
    manifest_digest: str
    review_digests: Mapping[str, str]


def _freeze_json_b(value: object) -> object:
    if isinstance(value, dict):
        return MappingProxyType(
            {
                key: _freeze_json_b(item)
                for key, item in value.items()
            }
        )
    if isinstance(value, list):
        return tuple(_freeze_json_b(item) for item in value)
    return value


@dataclass(frozen=True, slots=True, init=False, weakref_slot=True)
class HeldStageCHandoffB:
    """Verifier B's fresh materialization of one exact archive."""

    _temporary: tempfile.TemporaryDirectory[str]
    _manifest_raw: bytes
    _objects: Mapping[str, bytes]
    _archive_digest: str
    _manifest_digest: str
    _manifest: Mapping[str, object]
    _logical_root: Path
    _source_checkout: Path
    _review_digests: Mapping[str, str]
    _closed: bool

    def __new__(
        cls,
        *args: object,
        **kwargs: object,
    ) -> HeldStageCHandoffB:
        del args, kwargs
        raise _reject(
            "HeldStageCHandoffB instances are parser-issued",
            "handoff_not_held",
        )

    @property
    def archive_digest(self) -> str:
        return self._archive_digest

    @property
    def manifest_digest(self) -> str:
        return self._manifest_digest

    @property
    def manifest(self) -> Mapping[str, object]:
        return self._manifest

    @property
    def logical_root(self) -> Path:
        return self._logical_root

    @property
    def source_checkout(self) -> Path:
        return self._source_checkout

    @property
    def review_digests(self) -> Mapping[str, str]:
        return self._review_digests

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        if not self._closed:
            _ISSUED_B_HANDOFFS.pop(id(self), None)
            object.__setattr__(self, "_closed", True)
            self._temporary.cleanup()

    def __enter__(self) -> HeldStageCHandoffB:
        _require_live_b_handoff(self)
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def repack(self, output_archive: Path) -> HandoffRepackBResult:
        _require_live_b_handoff(self)
        raw = _canonical_archive(self._manifest_raw, self._objects)
        _publish(Path(output_archive), raw)
        return HandoffRepackBResult(
            archive_digest=_bytes_digest(raw),
            manifest_digest=self.manifest_digest,
            review_digests=self.review_digests,
        )


def _b_handoff_snapshot(
    handoff: HeldStageCHandoffB,
) -> tuple[object, ...]:
    return (
        id(handoff._temporary),
        id(handoff._manifest_raw),
        _bytes_digest(handoff._manifest_raw),
        id(handoff._objects),
        tuple(
            (
                digest,
                id(raw),
                len(raw),
                _bytes_digest(raw),
            )
            for digest, raw in sorted(handoff._objects.items())
        ),
        handoff._archive_digest,
        handoff._manifest_digest,
        id(handoff._manifest),
        handoff._logical_root,
        handoff._source_checkout,
        id(handoff._review_digests),
        tuple(sorted(handoff._review_digests.items())),
    )


def _held_handoff_b_status(value: object) -> str | None:
    if type(value) is not HeldStageCHandoffB:
        return "handoff_not_held"
    handoff = value
    try:
        if handoff._closed:
            return "handoff_released"
        issued = _ISSUED_B_HANDOFFS.get(id(handoff))
        if (
            issued is None
            or issued[0]() is not handoff
            or issued[1] != _b_handoff_snapshot(handoff)
        ):
            return "handoff_not_held"
    except (AttributeError, TypeError, ValueError):
        return "handoff_not_held"
    return None


def _require_live_b_handoff(handoff: object) -> None:
    status = _held_handoff_b_status(handoff)
    if status is not None:
        raise _reject(
            "Verifier B handoff is not intact and parser-issued",
            status,
        )


def _issue_b_handoff(
    *,
    archive_digest: str,
    manifest: dict[str, object],
    manifest_raw: bytes,
    objects: Mapping[str, bytes],
    temporary: tempfile.TemporaryDirectory[str],
) -> HeldStageCHandoffB:
    bindings = manifest["review_bindings"]
    if not isinstance(bindings, dict):
        raise AssertionError("validated review bindings changed type")
    manifest_digest = _bytes_digest(manifest_raw)
    handoff = object.__new__(HeldStageCHandoffB)
    object.__setattr__(handoff, "_temporary", temporary)
    object.__setattr__(handoff, "_manifest_raw", manifest_raw)
    object.__setattr__(
        handoff,
        "_objects",
        MappingProxyType(dict(objects)),
    )
    object.__setattr__(handoff, "_archive_digest", archive_digest)
    object.__setattr__(handoff, "_manifest_digest", manifest_digest)
    object.__setattr__(
        handoff,
        "_manifest",
        _freeze_json_b(manifest),
    )
    object.__setattr__(
        handoff,
        "_logical_root",
        Path(temporary.name) / "logical",
    )
    object.__setattr__(
        handoff,
        "_source_checkout",
        Path(temporary.name) / "source-checkout",
    )
    object.__setattr__(
        handoff,
        "_review_digests",
        MappingProxyType(
            {
                "reviewed_evidence_manifest_digest": str(
                    bindings["evidence_manifest_digest"]
                ),
                "reviewed_generation_index_digest": str(
                    bindings["generation_index_digest"]
                ),
                "reviewed_handoff_archive_digest": archive_digest,
                "reviewed_handoff_manifest_digest": manifest_digest,
                "reviewed_phase1a_report_digest": str(
                    bindings["phase1a_report_digest"]
                ),
                "reviewed_pre_i2_result_digest": str(
                    bindings["pre_i2_result_digest"]
                ),
                "reviewed_source_bundle_digest": str(
                    bindings["source_bundle_digest"]
                ),
                "reviewed_verified_closure_digest": str(
                    bindings["verified_closure_digest"]
                ),
            }
        ),
    )
    object.__setattr__(handoff, "_closed", False)
    key = id(handoff)

    def revoke(reference: weakref.ReferenceType[object]) -> None:
        issued = _ISSUED_B_HANDOFFS.get(key)
        if issued is not None and issued[0] is reference:
            _ISSUED_B_HANDOFFS.pop(key, None)

    reference = weakref.ref(handoff, revoke)
    _ISSUED_B_HANDOFFS[key] = (
        reference,
        _b_handoff_snapshot(handoff),
    )
    return handoff


def open_stage_c_handoff(archive: Path) -> HeldStageCHandoffB:
    """Reparse and independently materialize one exact Stage C archive."""

    archive_raw = _read_archive_file(archive)
    members = _read_ustar(_gunzip(archive_raw))
    manifest_raw, objects = _split_inventory(members)
    manifest, rows = _read_manifest(manifest_raw, objects)
    if _canonical_archive(manifest_raw, objects) != archive_raw:
        raise _reject(
            "archive bytes are not the unique deterministic repack",
            "archive_repack_mismatch",
        )
    temporary: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(
        prefix="ghb-stage-c-handoff-b-"
    )
    try:
        logical = Path(temporary.name) / "logical"
        _materialize_files(rows, objects, logical)
        checkout = Path(temporary.name) / "source-checkout"
        _checkout_source(logical, checkout, str(manifest["generation"]))
        return _issue_b_handoff(
            archive_digest=_bytes_digest(archive_raw),
            manifest=manifest,
            manifest_raw=manifest_raw,
            objects=objects,
            temporary=temporary,
        )
    except Exception:
        temporary.cleanup()
        raise


__all__ = (
    "ARCHIVE_NAME",
    "HandoffRepackBResult",
    "HeldStageCHandoffB",
    "StageCHandoffBError",
    "open_stage_c_handoff",
)
