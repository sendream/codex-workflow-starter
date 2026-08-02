"""Deterministic, source-complete Stage C review handoff.

The archive stores long logical names only in a canonical manifest.  Archive
members use a closed USTAR layout containing that manifest and short
content-addressed objects.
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
from .evidence_manifest_v2 import (
    EvidenceManifestError,
    validate_evidence_manifest_binding,
)


ARCHIVE_NAME = "ghb-calibration-v2-g10-stage-c-handoff.tar.gz"
_ARCHIVE_ROOT = "ghb-calibration-v2-g10-stage-c-handoff"
_GENERATION = "ghb-calibration-v2-g10"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_OBJECT_ID = re.compile(r"^[0-9a-f]{40}$")
_GENERATION_INDEX = re.compile(
    r"^formal/state/generation--[0-9a-f]{64}--index\.json$"
)
_REF = re.compile(r"^refs/(?:heads|tags)/[A-Za-z0-9][A-Za-z0-9._/-]*$")
_LOGICAL_MODES = frozenset(
    {"0400", "0444", "0500", "0555", "0600", "0640", "0644", "0700", "0750", "0755"}
)
_ROOTS = (
    "formal/evidence",
    "formal/report",
    "formal/runtime-bundle",
    "formal/state",
    "results",
    "review",
    "source",
)
_FIXED_LOGICAL_PATHS = frozenset(
    {
        "source/source.git.bundle",
        "source/source-manifest.json",
        "results/pre-i2-global-m0-result.json",
        "review/global-m0-review-profile.json",
        "review/global-m0-review-instructions.md",
    }
)
_MANIFEST_FIELDS = frozenset(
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
_ROW_FIELDS = frozenset(
    {"byte_count", "logical_mode", "object_digest", "path"}
)
_BINDING_PATH_FIELDS = frozenset(
    {
        "evidence_manifest",
        "generation_index",
        "phase1a_report",
        "pre_i2_result",
        "source_bundle",
    }
)
_REVIEW_BINDING_FIELDS = frozenset(
    {
        "evidence_manifest_digest",
        "generation_index_digest",
        "phase1a_report_digest",
        "pre_i2_result_digest",
        "source_bundle_digest",
        "verified_closure_digest",
    }
)
_SOURCE_FIELDS = frozenset(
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
_SOURCE_REF_FIELDS = frozenset({"commit", "name"})
_SOURCE_TRACKED_FIELDS = frozenset({"blob_id", "mode", "path"})
_MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
_DIRECTORY_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_DIRECTORY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_FILE_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_ISSUED_HANDOFFS: dict[
    int,
    tuple[weakref.ReferenceType[object], tuple[object, ...]],
] = {}


class StageCHandoffError(ValueError):
    """The Stage C handoff violates its closed archive or source contract."""

    def __init__(self, message: str, *, code: str = "stage_c_handoff_invalid"):
        super().__init__(message)
        self.code = code


def _fail(message: str, code: str) -> StageCHandoffError:
    return StageCHandoffError(message, code=code)


def _sha256(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _strict_object(raw: bytes, label: str) -> dict[str, object]:
    def reject_duplicate(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise _fail(f"{label} contains a duplicate JSON key", "handoff_manifest_invalid")
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise _fail(f"{label} contains a non-standard constant", "handoff_manifest_invalid")

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate,
            parse_constant=reject_constant,
        )
    except StageCHandoffError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as error:
        raise _fail(f"{label} is not strict JSON", "handoff_manifest_invalid") from error
    if not isinstance(value, dict):
        raise _fail(f"{label} must be an object", "handoff_manifest_invalid")
    try:
        rebuilt = canonical_bytes(value)
    except CanonicalContractError as error:
        raise _fail(f"{label} is not canonical JSON", "handoff_manifest_invalid") from error
    if rebuilt != raw:
        raise _fail(f"{label} bytes are not canonical", "handoff_manifest_invalid")
    return value


def _logical_path(value: object) -> str:
    if type(value) is not str or not value or "\\" in value or "\x00" in value:
        raise _fail("logical path is invalid", "logical_path_invalid")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise _fail("logical path is not UTF-8", "logical_path_invalid") from error
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or str(path) != value
        or any(part in {"", ".", ".."} for part in path.parts)
        or not encoded
    ):
        raise _fail("logical path escapes its root", "logical_path_invalid")
    return value


def _archive_path(value: str) -> str:
    if not value or "\\" in value or "\x00" in value:
        raise _fail("archive path is invalid", "archive_path_invalid")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise _fail("archive path is not UTF-8", "archive_path_invalid") from error
    selected = PurePosixPath(value)
    if (
        selected.is_absolute()
        or str(selected) != value
        or any(part in {"", ".", ".."} for part in selected.parts)
        or not encoded
    ):
        raise _fail("archive path escapes its root", "archive_path_invalid")
    return value


class _DescriptorBindingError(Exception):
    """One descriptor-relative pathname binding changed or was unsafe."""


class _DescriptorSizeError(Exception):
    """One descriptor-owned file exceeded its closed read bound."""


def _same_metadata(left: os.stat_result, right: os.stat_result) -> bool:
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


def _same_directory_identity(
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


class _HeldDescriptorBindings:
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
            raise _DescriptorBindingError("path root is not a directory")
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
        self.parents.append((parent_fd, name, descriptor, metadata))

    def retain_directory(
        self,
        parent_fd: int,
        name: str,
        descriptor: int,
        metadata: os.stat_result,
    ) -> None:
        self.descriptors.append(descriptor)
        self.directories.append((parent_fd, name, descriptor, metadata))

    def retain_leaf(
        self,
        parent_fd: int,
        name: str,
        descriptor: int,
        metadata: os.stat_result,
    ) -> None:
        self.descriptors.append(descriptor)
        self.leaves.append((parent_fd, name, descriptor, metadata))

    def verify(self) -> None:
        for parent_fd, name, descriptor, opened in reversed(self.leaves):
            current_fd = os.fstat(descriptor)
            current_path = os.stat(
                name,
                dir_fd=parent_fd,
                follow_symlinks=False,
            )
            if (
                not _same_metadata(opened, current_fd)
                or not _same_metadata(current_fd, current_path)
            ):
                raise _DescriptorBindingError("leaf binding changed")
        for parent_fd, name, descriptor, opened in reversed(
            self.directories
        ):
            current_fd = os.fstat(descriptor)
            current_path = os.stat(
                name,
                dir_fd=parent_fd,
                follow_symlinks=False,
            )
            if (
                not _same_metadata(opened, current_fd)
                or not _same_metadata(current_fd, current_path)
            ):
                raise _DescriptorBindingError("directory binding changed")
        for parent_fd, name, descriptor, opened in reversed(
            self.parents
        ):
            current_fd = os.fstat(descriptor)
            current_path = os.stat(
                name,
                dir_fd=parent_fd,
                follow_symlinks=False,
            )
            if (
                not _same_directory_identity(opened, current_fd)
                or not _same_directory_identity(
                    current_fd,
                    current_path,
                )
            ):
                raise _DescriptorBindingError(
                    "path parent binding changed"
                )
        for descriptor, opened in reversed(self.roots):
            if not _same_directory_identity(
                opened,
                os.fstat(descriptor),
            ):
                raise _DescriptorBindingError("path root changed")

    def close(self) -> None:
        for descriptor in reversed(self.descriptors):
            try:
                os.close(descriptor)
            except OSError:
                pass
        self.descriptors.clear()


def _host_path_components(
    path: Path | str,
) -> tuple[bool, tuple[str, ...]]:
    try:
        raw = os.fspath(path)
    except TypeError as error:
        raise _DescriptorBindingError(
            "host path is not path-like"
        ) from error
    if type(raw) is not str or not raw or "\x00" in raw:
        raise _DescriptorBindingError("host path is invalid")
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
        raise _DescriptorBindingError(
            "host path is not lexically canonical"
        )
    return absolute, tuple(components)


def _held_parent(
    path: Path | str,
    bindings: _HeldDescriptorBindings,
) -> tuple[int, str]:
    absolute, parts = _host_path_components(path)
    root_fd = os.open(
        os.sep if absolute else ".",
        _DIRECTORY_FLAGS,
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
            raise _DescriptorBindingError("path parent is not a directory")
        child_fd = os.open(
            component,
            _DIRECTORY_FLAGS,
            dir_fd=current_fd,
        )
        opened = os.fstat(child_fd)
        if not _same_metadata(before, opened):
            os.close(child_fd)
            raise _DescriptorBindingError("path parent changed while opening")
        bindings.retain_parent(
            current_fd,
            component,
            child_fd,
            opened,
        )
        current_fd = child_fd
    return current_fd, parts[-1]


def _held_directory(
    path: Path | str,
    bindings: _HeldDescriptorBindings,
) -> int:
    parent_fd, name = _held_parent(path, bindings)
    before = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    if not stat.S_ISDIR(before.st_mode):
        raise _DescriptorBindingError("tree root is not a directory")
    descriptor = os.open(name, _DIRECTORY_FLAGS, dir_fd=parent_fd)
    opened = os.fstat(descriptor)
    if not _same_metadata(before, opened):
        os.close(descriptor)
        raise _DescriptorBindingError("tree root changed while opening")
    bindings.retain_directory(parent_fd, name, descriptor, opened)
    return descriptor


def _held_regular(
    path: Path | str,
    bindings: _HeldDescriptorBindings,
) -> tuple[int, os.stat_result]:
    parent_fd, name = _held_parent(path, bindings)
    before = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise _DescriptorBindingError("leaf is not a single-link file")
    descriptor = os.open(name, _FILE_FLAGS, dir_fd=parent_fd)
    opened = os.fstat(descriptor)
    if not _same_metadata(before, opened):
        os.close(descriptor)
        raise _DescriptorBindingError("leaf changed while opening")
    bindings.retain_leaf(parent_fd, name, descriptor, opened)
    return descriptor, opened


def _read_descriptor(
    descriptor: int,
    opened: os.stat_result,
    *,
    maximum: int,
) -> bytes:
    if opened.st_size > maximum:
        raise _DescriptorSizeError("file exceeds its closed read bound")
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
            raise _DescriptorSizeError("file exceeds its closed read bound")
    raw = b"".join(chunks)
    if len(raw) != opened.st_size or not _same_metadata(
        opened,
        os.fstat(descriptor),
    ):
        raise _DescriptorBindingError("leaf changed during read")
    return raw


def _read_input(
    path: Path | str,
    bindings: _HeldDescriptorBindings,
) -> tuple[bytes, str]:
    descriptor, opened = _held_regular(path, bindings)
    raw = _read_descriptor(
        descriptor,
        opened,
        maximum=_MAX_ARCHIVE_BYTES,
    )
    encoded_mode = f"{stat.S_IMODE(opened.st_mode):04o}"
    if encoded_mode not in _LOGICAL_MODES:
        raise _fail(
            f"input mode is outside the closed set: {path}",
            "logical_mode_invalid",
        )
    return raw, encoded_mode


def _scan_directory(
    directory_fd: int,
    relative: PurePosixPath,
    logical_root: str,
    bindings: _HeldDescriptorBindings,
    rows: list[tuple[str, bytes, str]],
) -> None:
    opened_directory = os.fstat(directory_fd)
    if not stat.S_ISDIR(opened_directory.st_mode):
        raise _DescriptorBindingError("tree descriptor is not a directory")
    names = sorted(
        os.listdir(directory_fd),
        key=lambda name: name.encode("utf-8"),
    )
    for name in names:
        if (
            not isinstance(name, str)
            or name in {"", ".", ".."}
            or "/" in name
            or "\x00" in name
        ):
            raise _DescriptorBindingError("tree entry name is unsafe")
        entry = relative / name
        before = os.stat(
            name,
            dir_fd=directory_fd,
            follow_symlinks=False,
        )
        if stat.S_ISDIR(before.st_mode):
            child_fd = os.open(
                name,
                _DIRECTORY_FLAGS,
                dir_fd=directory_fd,
            )
            opened = os.fstat(child_fd)
            if not _same_metadata(before, opened):
                os.close(child_fd)
                raise _DescriptorBindingError(
                    "tree directory changed while opening"
                )
            bindings.retain_directory(
                directory_fd,
                name,
                child_fd,
                opened,
            )
            _scan_directory(
                child_fd,
                entry,
                logical_root,
                bindings,
                rows,
            )
        elif stat.S_ISREG(before.st_mode) and before.st_nlink == 1:
            descriptor = os.open(
                name,
                _FILE_FLAGS,
                dir_fd=directory_fd,
            )
            opened = os.fstat(descriptor)
            if not _same_metadata(before, opened):
                os.close(descriptor)
                raise _DescriptorBindingError(
                    "tree leaf changed while opening"
                )
            bindings.retain_leaf(
                directory_fd,
                name,
                descriptor,
                opened,
            )
            raw = _read_descriptor(
                descriptor,
                opened,
                maximum=_MAX_ARCHIVE_BYTES,
            )
            mode = f"{stat.S_IMODE(opened.st_mode):04o}"
            if mode not in _LOGICAL_MODES:
                raise _fail(
                    "input mode is outside the closed set",
                    "logical_mode_invalid",
                )
            rows.append(
                (
                    _logical_path(
                        f"{logical_root}/{entry.as_posix()}"
                    ),
                    raw,
                    mode,
                )
            )
        else:
            raise _DescriptorBindingError(
                "tree contains a forbidden entry"
            )
    if not _same_metadata(opened_directory, os.fstat(directory_fd)):
        raise _DescriptorBindingError("tree changed during enumeration")


def _scan_tree(
    root: Path | str,
    logical_root: str,
    bindings: _HeldDescriptorBindings,
) -> list[tuple[str, bytes, str]]:
    rows: list[tuple[str, bytes, str]] = []
    directory_fd = _held_directory(root, bindings)
    _scan_directory(
        directory_fd,
        PurePosixPath(),
        logical_root,
        bindings,
        rows,
    )
    return rows


@dataclass(frozen=True, slots=True)
class StageCHandoffInputs:
    evidence_root: Path
    generation: str
    pre_i2_result: Path
    report_root: Path
    review_instructions: Path
    review_profile: Path
    runtime_bundle_root: Path
    source_bundle: Path
    source_manifest: Path
    state_root: Path
    verified_closure_digest: str


@dataclass(frozen=True, slots=True)
class HandoffBuildResult:
    archive_digest: str
    manifest_digest: str
    review_digests: Mapping[str, str]


def _root_for_path(path: str) -> str:
    matches = [
        root
        for root in _ROOTS
        if path == root or path.startswith(root + "/")
    ]
    if len(matches) != 1:
        raise _fail("logical path is outside the closed roots", "logical_path_invalid")
    return matches[0]


def _object_path(digest: str) -> str:
    encoded = digest.removeprefix("sha256:")
    return f"{_ARCHIVE_ROOT}/objects/sha256/{encoded[:2]}/{encoded[2:]}"


def _logical_rows(
    inputs: StageCHandoffInputs,
) -> tuple[list[dict[str, object]], dict[str, bytes], dict[str, str], dict[str, str]]:
    if not isinstance(inputs, StageCHandoffInputs):
        raise _fail("inputs must be StageCHandoffInputs", "input_unsafe")
    if inputs.generation != _GENERATION:
        raise _fail("handoff generation is not the Stage C successor", "handoff_manifest_invalid")
    if not isinstance(inputs.verified_closure_digest, str) or _DIGEST.fullmatch(
        inputs.verified_closure_digest
    ) is None:
        raise _fail("verified closure digest is invalid", "handoff_manifest_invalid")

    selected: list[tuple[str, bytes, str]] = []
    bindings = _HeldDescriptorBindings()
    try:
        for logical, path in (
            ("source/source.git.bundle", inputs.source_bundle),
            ("source/source-manifest.json", inputs.source_manifest),
            ("results/pre-i2-global-m0-result.json", inputs.pre_i2_result),
            ("review/global-m0-review-profile.json", inputs.review_profile),
            ("review/global-m0-review-instructions.md", inputs.review_instructions),
        ):
            raw, mode = _read_input(path, bindings)
            selected.append((logical, raw, mode))
        selected.extend(
            _scan_tree(inputs.state_root, "formal/state", bindings)
        )
        selected.extend(
            _scan_tree(inputs.report_root, "formal/report", bindings)
        )
        selected.extend(
            _scan_tree(
                inputs.runtime_bundle_root,
                "formal/runtime-bundle",
                bindings,
            )
        )
        selected.extend(
            _scan_tree(
                inputs.evidence_root,
                "formal/evidence",
                bindings,
            )
        )
        bindings.verify()
    except StageCHandoffError:
        raise
    except (
        _DescriptorBindingError,
        _DescriptorSizeError,
        OSError,
        UnicodeEncodeError,
    ) as error:
        raise _fail(
            "input bindings are unsafe or changed during observation",
            "input_unsafe",
        ) from error
    finally:
        bindings.close()
    selected.sort(key=lambda row: row[0].encode("utf-8"))

    logical_names = [row[0] for row in selected]
    if len(logical_names) != len(set(logical_names)):
        raise _fail("logical path is duplicated", "logical_path_duplicate")
    generation_indices = [
        path for path in logical_names if _GENERATION_INDEX.fullmatch(path)
    ]
    phase_reports = [
        path
        for path in logical_names
        if path == "formal/report/phase1a-hardening-report.json"
    ]
    evidence_manifests = [
        path
        for path in logical_names
        if path.startswith("formal/evidence/")
        and path.endswith("/evidence-manifest.json")
    ]
    if len(generation_indices) != 1 or len(phase_reports) != 1 or len(evidence_manifests) != 1:
        raise _fail(
            "bound handoff artifacts are incomplete or ambiguous",
            "handoff_manifest_invalid",
        )
    evidence_bytes = next(
        raw
        for logical, raw, _mode in selected
        if logical == evidence_manifests[0]
    )
    try:
        validate_evidence_manifest_binding(
            evidence_bytes,
            expected_generation=inputs.generation,
        )
    except EvidenceManifestError as error:
        raise _fail(
            "Evidence Manifest binding is invalid",
            "handoff_manifest_invalid",
        ) from error

    objects: dict[str, bytes] = {}
    rows: list[dict[str, object]] = []
    digest_by_path: dict[str, str] = {}
    for logical, raw, mode in selected:
        digest = _sha256(raw)
        prior = objects.setdefault(digest, raw)
        if prior != raw:
            raise AssertionError("SHA-256 collision")
        rows.append(
            {
                "byte_count": len(raw),
                "logical_mode": mode,
                "object_digest": digest,
                "path": logical,
            }
        )
        digest_by_path[logical] = digest
    binding_paths = {
        "evidence_manifest": evidence_manifests[0],
        "generation_index": generation_indices[0],
        "phase1a_report": phase_reports[0],
        "pre_i2_result": "results/pre-i2-global-m0-result.json",
        "source_bundle": "source/source.git.bundle",
    }
    review_bindings = {
        "evidence_manifest_digest": digest_by_path[
            binding_paths["evidence_manifest"]
        ],
        "generation_index_digest": digest_by_path[
            binding_paths["generation_index"]
        ],
        "phase1a_report_digest": digest_by_path[
            binding_paths["phase1a_report"]
        ],
        "pre_i2_result_digest": digest_by_path[
            binding_paths["pre_i2_result"]
        ],
        "source_bundle_digest": digest_by_path[binding_paths["source_bundle"]],
        "verified_closure_digest": inputs.verified_closure_digest,
    }
    return rows, objects, binding_paths, review_bindings


def _manifest_bytes(inputs: StageCHandoffInputs) -> tuple[bytes, dict[str, bytes]]:
    rows, objects, binding_paths, review_bindings = _logical_rows(inputs)
    grouped = {root: [] for root in _ROOTS}
    for row in rows:
        grouped[_root_for_path(str(row["path"]))].append(row)
    value = {
        "binding_paths": binding_paths,
        "generation": inputs.generation,
        "logical_files": rows,
        "logical_root_digests": {
            root: digest_value(grouped[root]) for root in _ROOTS
        },
        "manifest_version": 1,
        "record_type": "stage_c_handoff",
        "review_bindings": review_bindings,
    }
    return canonical_bytes(value), objects


def _tar_stream(manifest_raw: bytes, objects: Mapping[str, bytes]) -> bytes:
    files = {
        f"{_ARCHIVE_ROOT}/handoff-manifest.json": manifest_raw,
        **{_object_path(digest): raw for digest, raw in objects.items()},
    }
    directories = {_ARCHIVE_ROOT}
    for name in files:
        parts = name.split("/")
        for ordinal in range(1, len(parts)):
            directories.add("/".join(parts[:ordinal]))
    entry_names = sorted(
        [*directories, *files],
        key=lambda value: value.encode("utf-8"),
    )
    target = io.BytesIO()
    with tarfile.open(fileobj=target, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name in entry_names:
            member = tarfile.TarInfo(name)
            member.uid = 0
            member.gid = 0
            member.uname = ""
            member.gname = ""
            member.mtime = 0
            member.linkname = ""
            if name in directories:
                member.type = tarfile.DIRTYPE
                member.mode = 0o755
                member.size = 0
                archive.addfile(member)
            else:
                raw = files[name]
                member.type = tarfile.REGTYPE
                member.mode = 0o644
                member.size = len(raw)
                archive.addfile(member, io.BytesIO(raw))
    return target.getvalue()


def _archive_bytes(manifest_raw: bytes, objects: Mapping[str, bytes]) -> bytes:
    target = io.BytesIO()
    with gzip.GzipFile(
        filename="",
        mode="wb",
        fileobj=target,
        compresslevel=9,
        mtime=0,
    ) as compressed:
        compressed.write(_tar_stream(manifest_raw, objects))
    encoded = bytearray(target.getvalue())
    if len(encoded) < 10:
        raise AssertionError("gzip encoder returned a truncated stream")
    encoded[9] = 255
    return bytes(encoded)


def _write_archive(path: Path, raw: bytes) -> None:
    selected = Path(path)
    if selected.name != ARCHIVE_NAME:
        raise _fail(f"archive name must be {ARCHIVE_NAME}", "archive_name_invalid")
    try:
        selected.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            selected,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
    except OSError as error:
        raise _fail(
            "archive output is not an empty safe target",
            "archive_output_invalid",
        ) from error
    try:
        remaining = memoryview(raw)
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                raise _fail("archive output write failed", "archive_output_invalid")
            remaining = remaining[written:]
        os.fsync(descriptor)
    except Exception:
        try:
            selected.unlink()
        except OSError:
            pass
        raise
    finally:
        os.close(descriptor)


def _read_archive(path: Path | str) -> bytes:
    try:
        _absolute, components = _host_path_components(path)
    except _DescriptorBindingError as error:
        raise _fail(
            "archive path is not lexically canonical",
            "archive_unavailable",
        ) from error
    if components[-1] != ARCHIVE_NAME:
        raise _fail(
            f"archive name must be {ARCHIVE_NAME}",
            "archive_name_invalid",
        )
    bindings = _HeldDescriptorBindings()
    try:
        descriptor, opened = _held_regular(path, bindings)
        raw = _read_descriptor(
            descriptor,
            opened,
            maximum=_MAX_ARCHIVE_BYTES,
        )
        bindings.verify()
        return raw
    except _DescriptorSizeError as error:
        raise _fail(
            "archive exceeds its closed size bound",
            "archive_size_invalid",
        ) from error
    except (_DescriptorBindingError, OSError) as error:
        raise _fail("archive cannot be read", "archive_unavailable") from error
    finally:
        bindings.close()


def _octal(field: bytes, label: str) -> int:
    if not field or field[-1:] != b"\0":
        raise _fail(f"{label} is not canonical octal", "ustar_header_invalid")
    digits = field[:-1]
    if not digits or any(byte not in b"01234567" for byte in digits):
        raise _fail(f"{label} is not canonical octal", "ustar_header_invalid")
    return int(digits, 8)


def _cstring(field: bytes, label: str) -> bytes:
    try:
        end = field.index(0)
    except ValueError:
        return field
    if any(field[end + 1 :]):
        raise _fail(f"{label} has nonzero padding", "ustar_header_invalid")
    return field[:end]


@dataclass(frozen=True, slots=True)
class _ArchiveEntry:
    data: bytes
    mode: int
    name: str
    typeflag: bytes


def _inflate(raw: bytes) -> bytes:
    if raw[:10] != b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff":
        raise _fail("gzip header is not the frozen Stage C header", "gzip_header_invalid")
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    chunks: list[bytes] = []
    total = 0
    offset = 0
    pending = b""
    try:
        while not decoder.eof:
            if not pending:
                if offset >= len(raw):
                    break
                pending = raw[offset : offset + 65536]
                offset += len(pending)
            allowance = _MAX_ARCHIVE_BYTES + 1 - total
            if allowance <= 0:
                raise _fail(
                    "inflated archive exceeds its bound",
                    "archive_size_invalid",
                )
            produced = decoder.decompress(pending, allowance)
            tail = decoder.unconsumed_tail
            consumed = len(pending) - len(tail)
            pending = tail
            if produced:
                chunks.append(produced)
                total += len(produced)
                if total > _MAX_ARCHIVE_BYTES:
                    raise _fail(
                        "inflated archive exceeds its bound",
                        "archive_size_invalid",
                    )
            if consumed == 0 and not produced and not decoder.eof:
                raise _fail(
                    "gzip stream made no bounded progress",
                    "gzip_stream_invalid",
                )
    except zlib.error as error:
        raise _fail("gzip stream is invalid", "gzip_stream_invalid") from error
    if (
        not decoder.eof
        or decoder.unused_data
        or decoder.unconsumed_tail
        or pending
        or offset != len(raw)
    ):
        raise _fail("gzip stream has trailing or concatenated data", "gzip_stream_invalid")
    return b"".join(chunks)


def _parse_ustar(raw: bytes) -> list[_ArchiveEntry]:
    if len(raw) % 512 != 0 or len(raw) < 1024:
        raise _fail("USTAR stream length is invalid", "ustar_header_invalid")
    entries: list[_ArchiveEntry] = []
    names: set[str] = set()
    offset = 0
    saw_end = False
    while offset + 512 <= len(raw):
        header = raw[offset : offset + 512]
        if header == b"\0" * 512:
            if raw[offset:] != b"\0" * (len(raw) - offset):
                raise _fail("USTAR stream has data after its terminator", "ustar_header_invalid")
            saw_end = True
            break
        stored_checksum_field = header[148:156]
        if (
            stored_checksum_field[-2:] != b"\0 "
            or any(byte not in b"01234567" for byte in stored_checksum_field[:6])
        ):
            raise _fail("USTAR checksum field is not canonical", "ustar_header_invalid")
        stored_checksum = int(stored_checksum_field[:6], 8)
        calculated = sum(header[:148]) + (8 * 32) + sum(header[156:])
        if stored_checksum != calculated:
            raise _fail("USTAR checksum mismatch", "ustar_header_invalid")
        if header[257:263] != b"ustar\0" or header[263:265] != b"00":
            raise _fail("USTAR magic or version changed", "ustar_header_invalid")
        typeflag = header[156:157]
        if typeflag not in {b"0", b"5"}:
            raise _fail("USTAR entry type is forbidden", "archive_entry_type_forbidden")
        if (
            _octal(header[108:116], "uid") != 0
            or _octal(header[116:124], "gid") != 0
            or _octal(header[136:148], "mtime") != 0
            or header[265:329] != b"\0" * 64
            or header[329:345] != b"\0" * 16
            or header[500:512] != b"\0" * 12
        ):
            raise _fail("USTAR fixed header values changed", "ustar_header_invalid")
        name_raw = _cstring(header[:100], "name")
        prefix_raw = _cstring(header[345:500], "prefix")
        try:
            name = b"/".join(part for part in (prefix_raw, name_raw) if part).decode("utf-8")
        except UnicodeDecodeError as error:
            raise _fail("USTAR path is not UTF-8", "archive_path_invalid") from error
        if typeflag == b"5":
            if not name.endswith("/"):
                raise _fail(
                    "USTAR directory name lacks its canonical slash",
                    "ustar_header_invalid",
                )
            name = name[:-1]
        elif name.endswith("/"):
            raise _fail(
                "USTAR regular name has a directory slash",
                "ustar_header_invalid",
            )
        name = _archive_path(name)
        if name in names:
            raise _fail("USTAR path is duplicated", "archive_entry_duplicate")
        names.add(name)
        mode = _octal(header[100:108], "mode")
        size = _octal(header[124:136], "size")
        if header[157:257] != b"\0" * 100:
            raise _fail("USTAR link target is forbidden", "archive_entry_type_forbidden")
        if typeflag == b"5":
            if mode != 0o755 or size != 0:
                raise _fail("USTAR directory mode changed", "archive_mode_invalid")
        elif mode != 0o644:
            raise _fail("USTAR regular mode changed", "archive_mode_invalid")
        data_start = offset + 512
        data_end = data_start + size
        padded_end = data_start + ((size + 511) // 512) * 512
        if data_end > len(raw) or padded_end > len(raw):
            raise _fail("USTAR entry is truncated", "ustar_header_invalid")
        if raw[data_end:padded_end] != b"\0" * (padded_end - data_end):
            raise _fail("USTAR padding is not zero", "ustar_header_invalid")
        entries.append(
            _ArchiveEntry(
                data=raw[data_start:data_end],
                mode=mode,
                name=name,
                typeflag=typeflag,
            )
        )
        offset = padded_end
    if not saw_end or len(raw) - offset < 1024:
        raise _fail("USTAR terminator is incomplete", "ustar_header_invalid")
    ordered = [entry.name for entry in entries]
    if ordered != sorted(ordered, key=lambda value: value.encode("utf-8")):
        raise _fail("USTAR entries are not sorted", "archive_order_invalid")
    return entries


def _validate_archive_inventory(
    entries: Sequence[_ArchiveEntry],
) -> tuple[bytes, dict[str, bytes]]:
    if not entries or entries[0].name != _ARCHIVE_ROOT or entries[0].typeflag != b"5":
        raise _fail(
            "archive does not have its one frozen top-level root",
            "archive_inventory_invalid",
        )
    files = {entry.name: entry.data for entry in entries if entry.typeflag == b"0"}
    manifest_name = f"{_ARCHIVE_ROOT}/handoff-manifest.json"
    if manifest_name not in files:
        raise _fail("handoff manifest is missing", "handoff_manifest_invalid")
    objects: dict[str, bytes] = {}
    for name, data in files.items():
        if name == manifest_name:
            continue
        match = re.fullmatch(
            re.escape(_ARCHIVE_ROOT)
            + r"/objects/sha256/([0-9a-f]{2})/([0-9a-f]{62})",
            name,
        )
        if match is None:
            raise _fail("archive contains a non-object regular file", "archive_inventory_invalid")
        digest = "sha256:" + match.group(1) + match.group(2)
        if _sha256(data) != digest:
            raise _fail("content-addressed object bytes drifted", "object_digest_mismatch")
        objects[digest] = data
    expected_directories = {_ARCHIVE_ROOT}
    for name in files:
        parts = name.split("/")
        for ordinal in range(1, len(parts)):
            expected_directories.add("/".join(parts[:ordinal]))
    actual_directories = {
        entry.name for entry in entries if entry.typeflag == b"5"
    }
    if actual_directories != expected_directories:
        raise _fail("archive directory inventory is not exact", "archive_inventory_invalid")
    return files[manifest_name], objects


def _validate_evidence_manifest(raw: bytes) -> None:
    try:
        validate_evidence_manifest_binding(
            raw,
            expected_generation=_GENERATION,
        )
    except EvidenceManifestError as error:
        raise _fail(
            "Evidence Manifest binding drifted",
            "handoff_manifest_invalid",
        ) from error


def _validate_manifest(
    manifest_raw: bytes,
    objects: Mapping[str, bytes],
) -> tuple[dict[str, object], tuple[dict[str, object], ...]]:
    value = _strict_object(manifest_raw, "handoff manifest")
    if set(value) != _MANIFEST_FIELDS:
        raise _fail("handoff manifest fields are not exact", "handoff_manifest_invalid")
    if (
        type(value["manifest_version"]) is not int
        or value["manifest_version"] != 1
        or value["record_type"] != "stage_c_handoff"
        or value["generation"] != _GENERATION
    ):
        raise _fail("handoff manifest identity is invalid", "handoff_manifest_invalid")
    raw_rows = value["logical_files"]
    if not isinstance(raw_rows, list) or not raw_rows:
        raise _fail("logical file rows are unavailable", "handoff_manifest_invalid")
    rows: list[dict[str, object]] = []
    paths: set[str] = set()
    referenced: set[str] = set()
    for raw_row in raw_rows:
        if not isinstance(raw_row, dict) or set(raw_row) != _ROW_FIELDS:
            raise _fail("logical file row fields are not exact", "handoff_manifest_invalid")
        path = _logical_path(raw_row["path"])
        if path in paths:
            raise _fail("logical path is duplicated", "logical_path_duplicate")
        paths.add(path)
        root = _root_for_path(path)
        if root in {"source", "results", "review"} and path not in _FIXED_LOGICAL_PATHS:
            raise _fail("fixed logical root contains an unknown path", "logical_path_invalid")
        mode = raw_row["logical_mode"]
        if type(mode) is not str or mode not in _LOGICAL_MODES:
            raise _fail("logical file mode is invalid", "logical_mode_invalid")
        digest = raw_row["object_digest"]
        if type(digest) is not str or _DIGEST.fullmatch(digest) is None:
            raise _fail("logical object digest is invalid", "handoff_manifest_invalid")
        byte_count = raw_row["byte_count"]
        if type(byte_count) is not int or byte_count < 0:
            raise _fail("logical byte count is invalid", "handoff_manifest_invalid")
        raw_object = objects.get(digest)
        if raw_object is None:
            raise _fail("logical object is missing", "object_missing")
        if _sha256(raw_object) != digest or len(raw_object) != byte_count:
            raise _fail("logical object digest or size drifted", "object_digest_mismatch")
        referenced.add(digest)
        rows.append(dict(raw_row))
    if [row["path"] for row in rows] != sorted(
        (str(row["path"]) for row in rows),
        key=lambda item: item.encode("utf-8"),
    ):
        raise _fail("logical rows are not sorted", "handoff_manifest_invalid")
    if set(objects) != referenced:
        missing = referenced - set(objects)
        if missing:
            raise _fail("logical object is missing", "object_missing")
        raise _fail("object inventory contains unreferenced bytes", "object_inventory_invalid")

    grouped = {root: [] for root in _ROOTS}
    for row in rows:
        grouped[_root_for_path(str(row["path"]))].append(row)
    root_digests = value["logical_root_digests"]
    expected_root_digests = {
        root: digest_value(grouped[root]) for root in _ROOTS
    }
    if not isinstance(root_digests, dict) or root_digests != expected_root_digests:
        raise _fail("logical root digest drifted", "handoff_manifest_invalid")

    binding_paths = value["binding_paths"]
    if not isinstance(binding_paths, dict) or set(binding_paths) != _BINDING_PATH_FIELDS:
        raise _fail("handoff binding paths are not exact", "handoff_manifest_invalid")
    if (
        binding_paths.get("source_bundle") != "source/source.git.bundle"
        or binding_paths.get("pre_i2_result")
        != "results/pre-i2-global-m0-result.json"
        or binding_paths.get("phase1a_report")
        != "formal/report/phase1a-hardening-report.json"
        or not isinstance(binding_paths.get("generation_index"), str)
        or _GENERATION_INDEX.fullmatch(str(binding_paths["generation_index"])) is None
        or not isinstance(binding_paths.get("evidence_manifest"), str)
        or not str(binding_paths["evidence_manifest"]).startswith("formal/evidence/")
        or not str(binding_paths["evidence_manifest"]).endswith("/evidence-manifest.json")
    ):
        raise _fail("handoff binding path drifted", "handoff_manifest_invalid")
    semantic_candidates = {
        "generation_index": [
            path
            for path in paths
            if _GENERATION_INDEX.fullmatch(path)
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
        or candidates[0] != binding_paths[field]
        for field, candidates in semantic_candidates.items()
    ):
        raise _fail(
            "bound handoff artifacts are ambiguous",
            "handoff_manifest_invalid",
        )
    row_by_path = {str(row["path"]): row for row in rows}
    if any(path not in row_by_path for path in binding_paths.values()):
        raise _fail("handoff bound artifact is missing", "handoff_manifest_invalid")

    bindings = value["review_bindings"]
    if not isinstance(bindings, dict) or set(bindings) != _REVIEW_BINDING_FIELDS:
        raise _fail("review binding fields are not exact", "handoff_manifest_invalid")
    expected_bindings = {
        "evidence_manifest_digest": row_by_path[
            str(binding_paths["evidence_manifest"])
        ]["object_digest"],
        "generation_index_digest": row_by_path[
            str(binding_paths["generation_index"])
        ]["object_digest"],
        "phase1a_report_digest": row_by_path[
            str(binding_paths["phase1a_report"])
        ]["object_digest"],
        "pre_i2_result_digest": row_by_path[
            str(binding_paths["pre_i2_result"])
        ]["object_digest"],
        "source_bundle_digest": row_by_path[
            str(binding_paths["source_bundle"])
        ]["object_digest"],
    }
    for field, expected in expected_bindings.items():
        if bindings.get(field) != expected:
            raise _fail("review binding digest drifted", "handoff_manifest_invalid")
    if (
        not isinstance(bindings.get("verified_closure_digest"), str)
        or _DIGEST.fullmatch(str(bindings["verified_closure_digest"])) is None
    ):
        raise _fail("verified closure digest is invalid", "handoff_manifest_invalid")
    evidence_row = row_by_path[str(binding_paths["evidence_manifest"])]
    _validate_evidence_manifest(objects[str(evidence_row["object_digest"])])
    return value, tuple(rows)


def _git_environment(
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


def _run_git(
    arguments: Sequence[str],
    *,
    cwd: Path | None = None,
    discovery_ceiling: Path | None = None,
) -> bytes:
    try:
        completed = subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            env=_git_environment(discovery_ceiling),
            check=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as error:
        raise _fail(
            "Git is unavailable for source reconstruction",
            "source_bundle_invalid",
        ) from error
    if completed.returncode != 0:
        raise _fail(
            "source Git operation failed: " + completed.stderr.decode("utf-8", "replace").strip(),
            "source_bundle_invalid",
        )
    return completed.stdout


def _source_path(value: object) -> str:
    path = _logical_path(value)
    if path.startswith(".git/") or "/.git/" in f"/{path}/":
        raise _fail("source path enters Git metadata", "source_manifest_invalid")
    return path


def _validate_source_manifest(raw: bytes, generation: str) -> dict[str, object]:
    value = _strict_object(raw, "source manifest")
    if set(value) != _SOURCE_FIELDS:
        raise _fail("source manifest fields are not exact", "source_manifest_invalid")
    if (
        type(value["manifest_version"]) is not int
        or value["manifest_version"] != 1
        or value["object_format"] != "sha1"
        or value["suite_generation"] != generation
    ):
        raise _fail("source manifest identity is invalid", "source_manifest_invalid")
    base = value["benchmark_base_commit"]
    head = value["implementation_commit"]
    if (
        not isinstance(base, str)
        or _COMMIT.fullmatch(base) is None
        or not isinstance(head, str)
        or _COMMIT.fullmatch(head) is None
        or base == head
    ):
        raise _fail("source commit binding is invalid", "source_manifest_invalid")
    commits = value["required_commits"]
    if (
        not isinstance(commits, list)
        or len(commits) < 2
        or commits[:2] != [base, head]
        or any(not isinstance(item, str) or _COMMIT.fullmatch(item) is None for item in commits)
        or len(commits) != len(set(commits))
    ):
        raise _fail("required source commits are invalid", "source_manifest_invalid")
    refs = value["required_refs"]
    if not isinstance(refs, list) or not refs:
        raise _fail("required source refs are invalid", "source_manifest_invalid")
    normalized_refs: list[dict[str, str]] = []
    for row in refs:
        if not isinstance(row, dict) or set(row) != _SOURCE_REF_FIELDS:
            raise _fail("source ref row fields are invalid", "source_manifest_invalid")
        name = row["name"]
        commit = row["commit"]
        if (
            not isinstance(name, str)
            or _REF.fullmatch(name) is None
            or not isinstance(commit, str)
            or _COMMIT.fullmatch(commit) is None
            or commit not in commits
        ):
            raise _fail("source ref row is invalid", "source_manifest_invalid")
        normalized_refs.append({"commit": commit, "name": name})
    if normalized_refs != sorted(normalized_refs, key=lambda row: row["name"].encode("utf-8")):
        raise _fail("source refs are not sorted", "source_manifest_invalid")
    if len({row["name"] for row in normalized_refs}) != len(normalized_refs):
        raise _fail("source ref is duplicated", "source_manifest_invalid")

    tracked = value["tracked_paths"]
    if not isinstance(tracked, list) or not tracked:
        raise _fail("tracked source paths are unavailable", "source_manifest_invalid")
    normalized_tracked: list[dict[str, str]] = []
    for row in tracked:
        if not isinstance(row, dict) or set(row) != _SOURCE_TRACKED_FIELDS:
            raise _fail("tracked source row fields are invalid", "source_manifest_invalid")
        path = _source_path(row["path"])
        mode = row["mode"]
        blob = row["blob_id"]
        if mode not in {"100644", "100755"}:
            raise _fail("tracked source mode is invalid", "source_manifest_invalid")
        if not isinstance(blob, str) or _OBJECT_ID.fullmatch(blob) is None:
            raise _fail("tracked source blob is invalid", "source_manifest_invalid")
        normalized_tracked.append({"blob_id": blob, "mode": mode, "path": path})
    if normalized_tracked != sorted(
        normalized_tracked,
        key=lambda row: row["path"].encode("utf-8"),
    ):
        raise _fail("tracked source paths are not sorted", "source_manifest_invalid")
    if len({row["path"] for row in normalized_tracked}) != len(normalized_tracked):
        raise _fail("tracked source path is duplicated", "source_manifest_invalid")
    return value


def _reconstruct_source(logical_root: Path, checkout: Path, generation: str) -> None:
    source_manifest_path = logical_root / "source" / "source-manifest.json"
    bundle = logical_root / "source" / "source.git.bundle"
    source = _validate_source_manifest(source_manifest_path.read_bytes(), generation)
    git_control = logical_root.parent / "git-control"
    try:
        git_control.mkdir(mode=0o700)
        git_control.chmod(0o700)
    except OSError as error:
        raise _fail(
            "private Git control directory cannot be created",
            "source_bundle_invalid",
        ) from error
    listed = _run_git(
        ["bundle", "list-heads", str(bundle)],
        cwd=git_control,
        discovery_ceiling=git_control,
    ).decode("utf-8")
    observed_refs: dict[str, str] = {}
    for line in listed.splitlines():
        try:
            object_id, name = line.split(" ", 1)
        except ValueError as error:
            raise _fail("bundle ref inventory is malformed", "source_bundle_invalid") from error
        if _COMMIT.fullmatch(object_id) is None or _REF.fullmatch(name) is None:
            raise _fail("bundle ref inventory is invalid", "source_bundle_invalid")
        observed_refs[name] = object_id
    expected_refs = {
        str(row["name"]): str(row["commit"])
        for row in source["required_refs"]  # type: ignore[union-attr]
    }
    if observed_refs != expected_refs:
        raise _fail("bundle refs do not match the source manifest", "source_bundle_invalid")
    _run_git(
        [
            "-c",
            "core.autocrlf=false",
            "clone",
            "-q",
            "--no-checkout",
            str(bundle),
            str(checkout),
        ],
        cwd=git_control,
        discovery_ceiling=git_control,
    )
    if (checkout / ".git" / "objects" / "info" / "alternates").exists():
        raise _fail("source checkout depends on an external object store", "source_bundle_invalid")
    head = str(source["implementation_commit"])
    base = str(source["benchmark_base_commit"])
    for commit in source["required_commits"]:  # type: ignore[union-attr]
        completed = subprocess.run(
            ["git", "cat-file", "-e", f"{commit}^{{commit}}"],
            cwd=checkout,
            env=_git_environment(),
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if completed.returncode != 0:
            raise _fail("required source Git object is missing", "source_git_object_missing")
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", base, head],
        cwd=checkout,
        env=_git_environment(),
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if ancestor.returncode != 0:
        raise _fail(
            "benchmark base is not an ancestor of the implementation",
            "source_git_object_missing",
        )
    tree = _run_git(["ls-tree", "-r", "-z", head], cwd=checkout)
    observed_tracked: list[dict[str, str]] = []
    for record in (item for item in tree.split(b"\0") if item):
        try:
            metadata, encoded_path = record.split(b"\t", 1)
            mode, object_type, blob = metadata.decode("ascii").split(" ")
            path = encoded_path.decode("utf-8")
        except (UnicodeDecodeError, ValueError) as error:
            raise _fail(
                "source Git tree inventory is malformed",
                "source_git_inventory_mismatch",
            ) from error
        if object_type != "blob":
            raise _fail(
                "source Git tree contains an unbound object type",
                "source_git_inventory_mismatch",
            )
        observed_tracked.append(
            {"blob_id": blob, "mode": mode, "path": path}
        )
    observed_paths = [row["path"] for row in observed_tracked]
    expected_paths = [
        row["path"]
        for row in source["tracked_paths"]  # type: ignore[union-attr]
    ]
    if observed_paths != expected_paths:
        raise _fail(
            "source Git tree inventory does not match its manifest",
            "source_git_inventory_mismatch",
        )
    _run_git(["checkout", "-q", "--detach", head], cwd=checkout)
    for row in source["tracked_paths"]:  # type: ignore[union-attr]
        path = str(row["path"])
        tree = _run_git(["ls-tree", "-z", head, "--", path], cwd=checkout)
        records = [item for item in tree.split(b"\0") if item]
        if len(records) != 1:
            raise _fail(
                "tracked source path is absent from the Git tree",
                "source_git_blob_mismatch",
            )
        try:
            metadata, encoded_path = records[0].split(b"\t", 1)
            mode, object_type, blob = metadata.decode("ascii").split(" ")
            observed_path = encoded_path.decode("utf-8")
        except (UnicodeDecodeError, ValueError) as error:
            raise _fail("tracked Git tree row is malformed", "source_git_blob_mismatch") from error
        if mode != row["mode"]:
            raise _fail("tracked Git tree mode drifted", "source_git_mode_mismatch")
        if object_type != "blob" or blob != row["blob_id"] or observed_path != path:
            raise _fail("tracked Git blob drifted", "source_git_blob_mismatch")
        object_check = subprocess.run(
            ["git", "cat-file", "-e", f"{blob}^{{blob}}"],
            cwd=checkout,
            env=_git_environment(),
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if object_check.returncode != 0:
            raise _fail("tracked Git blob object is missing", "source_git_object_missing")
        materialized = checkout.joinpath(*PurePosixPath(path).parts)
        try:
            metadata = os.stat(materialized, follow_symlinks=False)
        except OSError as error:
            raise _fail("tracked checkout path is missing", "source_git_blob_mismatch") from error
        expected_mode = 0o755 if row["mode"] == "100755" else 0o644
        if not stat.S_ISREG(metadata.st_mode):
            raise _fail("tracked checkout mode drifted", "source_git_mode_mismatch")
        try:
            os.chmod(materialized, expected_mode, follow_symlinks=False)
            metadata = os.stat(materialized, follow_symlinks=False)
        except OSError as error:
            raise _fail(
                "tracked checkout mode cannot be normalized",
                "source_git_mode_mismatch",
            ) from error
        if not stat.S_ISREG(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) != expected_mode:
            raise _fail("tracked checkout mode drifted", "source_git_mode_mismatch")
        expected_bytes = _run_git(["cat-file", "blob", blob], cwd=checkout)
        if materialized.read_bytes() != expected_bytes:
            raise _fail("tracked checkout bytes drifted", "source_git_blob_mismatch")


def _expected_materialized_inventory(
    rows: Sequence[Mapping[str, object]],
) -> dict[tuple[str, ...], dict[str, str]]:
    expected: dict[tuple[str, ...], dict[str, str]] = {(): {}}
    for row in rows:
        parts = PurePosixPath(str(row["path"])).parts
        if not parts:
            raise _DescriptorBindingError(
                "logical materialization path is empty"
            )
        for ordinal, component in enumerate(parts[:-1]):
            parent = tuple(parts[:ordinal])
            child = tuple(parts[: ordinal + 1])
            prior = expected[parent].setdefault(
                component,
                "directory",
            )
            if prior != "directory":
                raise _DescriptorBindingError(
                    "logical materialization type conflicts"
                )
            expected.setdefault(child, {})
        parent = tuple(parts[:-1])
        if parts[-1] in expected[parent]:
            raise _DescriptorBindingError(
                "logical materialization path conflicts"
            )
        expected[parent][parts[-1]] = "regular"
    return expected


def _create_held_materialized_directory(
    parent_fd: int,
    name: str,
    bindings: _HeldDescriptorBindings,
) -> tuple[int, os.stat_result]:
    os.mkdir(name, mode=0o755, dir_fd=parent_fd)
    created = os.stat(
        name,
        dir_fd=parent_fd,
        follow_symlinks=False,
    )
    if not stat.S_ISDIR(created.st_mode):
        raise _DescriptorBindingError(
            "materialized directory creation changed type"
        )
    descriptor = os.open(
        name,
        _DIRECTORY_FLAGS,
        dir_fd=parent_fd,
    )
    retained = False
    try:
        opened = os.fstat(descriptor)
        if not _same_metadata(created, opened):
            raise _DescriptorBindingError(
                "materialized directory changed while opening"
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
            or not _same_metadata(baseline, current)
        ):
            raise _DescriptorBindingError(
                "materialized directory baseline drifted"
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


def _seal_materialized_inventory(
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
    bindings: _HeldDescriptorBindings,
) -> None:
    if set(directory_by_parts) != set(expected):
        raise _DescriptorBindingError(
            "materialized directory inventory is incomplete"
        )
    created_by_parts = {
        parts: (parent, name, descriptor, baseline)
        for parts, parent, name, descriptor, baseline
        in created_directories
    }
    if set(created_by_parts) != set(expected):
        raise _DescriptorBindingError(
            "materialized directory bindings are incomplete"
        )
    for parts in sorted(expected):
        descriptor = directory_by_parts[parts]
        parent, name, bound_fd, baseline = created_by_parts[parts]
        if descriptor != bound_fd:
            raise _DescriptorBindingError(
                "materialized directory descriptor drifted"
            )
        before = os.fstat(descriptor)
        if (
            not _same_directory_identity(baseline, before)
            or not stat.S_ISDIR(before.st_mode)
            or stat.S_IMODE(before.st_mode) != 0o755
        ):
            raise _DescriptorBindingError(
                "materialized directory identity drifted"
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
                raise _DescriptorBindingError(
                    "materialized child name is unsafe"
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
                raise _DescriptorBindingError(
                    "materialized child type is unsafe"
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
            not _same_metadata(before, after)
            or not _same_metadata(after, current)
            or any(
                not isinstance(child_name, str)
                for child_name in final_names
            )
            or set(final_names) != set(observed)
            or observed != expected[parts]
        ):
            raise _DescriptorBindingError(
                "materialized directory closure drifted"
            )
        bindings.directories.append(
            (parent, name, descriptor, after)
        )


def _materialize(
    rows: Sequence[Mapping[str, object]],
    objects: Mapping[str, bytes],
    root: Path,
) -> None:
    bindings = _HeldDescriptorBindings()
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
        expected_inventory = _expected_materialized_inventory(rows)
        parent_fd, root_name = _held_parent(Path(root), bindings)
        root_fd, root_baseline = _create_held_materialized_directory(
            parent_fd,
            root_name,
            bindings,
        )
        created_directories.append(
            ((), parent_fd, root_name, root_fd, root_baseline)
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
                    _create_held_materialized_directory(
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

            raw = objects[str(row["object_digest"])]
            expected_mode = int(str(row["logical_mode"]), 8)
            descriptor = os.open(
                parts[-1],
                os.O_RDWR
                | os.O_CREAT
                | os.O_EXCL
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0),
                expected_mode,
                dir_fd=current_fd,
            )
            bindings.descriptors.append(descriptor)
            remaining = memoryview(raw)
            while remaining:
                written = os.write(descriptor, remaining)
                if written <= 0:
                    raise _DescriptorBindingError(
                        "logical materialization write failed"
                    )
                remaining = remaining[written:]
            os.fchmod(descriptor, expected_mode)
            os.fsync(descriptor)
            os.lseek(descriptor, 0, os.SEEK_SET)
            sealed = os.fstat(descriptor)
            if (
                not stat.S_ISREG(sealed.st_mode)
                or sealed.st_nlink != 1
                or stat.S_IMODE(sealed.st_mode) != expected_mode
                or sealed.st_size != len(raw)
                or _read_descriptor(
                    descriptor,
                    sealed,
                    maximum=len(raw),
                )
                != raw
            ):
                raise _DescriptorBindingError(
                    "logical materialization drifted"
                )
            current = os.stat(
                parts[-1],
                dir_fd=current_fd,
                follow_symlinks=False,
            )
            if not _same_metadata(sealed, current):
                raise _DescriptorBindingError(
                    "logical materialization binding drifted"
                )
            bindings.leaves.append(
                (current_fd, parts[-1], descriptor, sealed)
            )

        _seal_materialized_inventory(
            expected_inventory,
            directory_by_parts,
            created_directories,
            bindings,
        )
        bindings.verify()
    except StageCHandoffError:
        raise
    except (
        _DescriptorBindingError,
        _DescriptorSizeError,
        OSError,
    ) as error:
        raise _fail(
            "logical materialization target or binding is unsafe",
            "materialization_drift",
        ) from error
    finally:
        bindings.close()


def _freeze_json(value: object) -> object:
    if isinstance(value, dict):
        return MappingProxyType(
            {key: _freeze_json(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


@dataclass(frozen=True, slots=True, init=False, weakref_slot=True)
class HeldStageCHandoff:
    """One validated archive with fresh logical and source materializations."""

    _temporary: tempfile.TemporaryDirectory[str]
    _manifest_raw: bytes
    _objects: Mapping[str, bytes]
    _archive_digest: str
    _manifest: Mapping[str, object]
    _manifest_digest: str
    _logical_root: Path
    _source_checkout: Path
    _review_digests: Mapping[str, str]
    _rows: tuple[Mapping[str, object], ...]
    _closed: bool

    def __new__(
        cls,
        *args: object,
        **kwargs: object,
    ) -> HeldStageCHandoff:
        del args, kwargs
        raise _fail(
            "HeldStageCHandoff instances are parser-issued",
            "handoff_not_held",
        )

    @property
    def archive_digest(self) -> str:
        return self._archive_digest

    @property
    def manifest(self) -> Mapping[str, object]:
        return self._manifest

    @property
    def manifest_digest(self) -> str:
        return self._manifest_digest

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
            _ISSUED_HANDOFFS.pop(id(self), None)
            object.__setattr__(self, "_closed", True)
            self._temporary.cleanup()

    def __enter__(self) -> HeldStageCHandoff:
        _require_live_handoff(self)
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def repack(self, output_archive: Path) -> HandoffBuildResult:
        _require_live_handoff(self)
        raw = _archive_bytes(self._manifest_raw, self._objects)
        _write_archive(Path(output_archive), raw)
        return HandoffBuildResult(
            archive_digest=_sha256(raw),
            manifest_digest=self.manifest_digest,
            review_digests=self.review_digests,
        )


def _handoff_snapshot(handoff: HeldStageCHandoff) -> tuple[object, ...]:
    return (
        id(handoff._temporary),
        id(handoff._manifest_raw),
        _sha256(handoff._manifest_raw),
        id(handoff._objects),
        tuple(
            (
                digest,
                id(raw),
                len(raw),
                _sha256(raw),
            )
            for digest, raw in sorted(handoff._objects.items())
        ),
        handoff._archive_digest,
        id(handoff._manifest),
        handoff._manifest_digest,
        handoff._logical_root,
        handoff._source_checkout,
        id(handoff._review_digests),
        tuple(sorted(handoff._review_digests.items())),
        id(handoff._rows),
    )


def _held_handoff_status(value: object) -> str | None:
    if type(value) is not HeldStageCHandoff:
        return "handoff_not_held"
    handoff = value
    try:
        if handoff._closed:
            return "handoff_released"
        issued = _ISSUED_HANDOFFS.get(id(handoff))
        if (
            issued is None
            or issued[0]() is not handoff
            or issued[1] != _handoff_snapshot(handoff)
        ):
            return "handoff_not_held"
    except (AttributeError, TypeError, ValueError):
        return "handoff_not_held"
    return None


def _require_live_handoff(handoff: object) -> None:
    status = _held_handoff_status(handoff)
    if status is not None:
        raise _fail(
            "handoff is not an intact parser-issued object",
            status,
        )


def _issue_handoff(
    *,
    archive_digest: str,
    manifest: dict[str, object],
    manifest_raw: bytes,
    objects: Mapping[str, bytes],
    rows: Sequence[Mapping[str, object]],
    temporary: tempfile.TemporaryDirectory[str],
) -> HeldStageCHandoff:
    bindings = manifest["review_bindings"]
    if not isinstance(bindings, dict):
        raise AssertionError("validated review bindings changed type")
    manifest_digest = _sha256(manifest_raw)
    handoff = object.__new__(HeldStageCHandoff)
    object.__setattr__(handoff, "_temporary", temporary)
    object.__setattr__(handoff, "_manifest_raw", manifest_raw)
    object.__setattr__(
        handoff,
        "_objects",
        MappingProxyType(dict(objects)),
    )
    object.__setattr__(handoff, "_archive_digest", archive_digest)
    object.__setattr__(handoff, "_manifest", _freeze_json(manifest))
    object.__setattr__(handoff, "_manifest_digest", manifest_digest)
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
    object.__setattr__(
        handoff,
        "_rows",
        tuple(MappingProxyType(dict(row)) for row in rows),
    )
    object.__setattr__(handoff, "_closed", False)
    key = id(handoff)

    def revoke(reference: weakref.ReferenceType[object]) -> None:
        issued = _ISSUED_HANDOFFS.get(key)
        if issued is not None and issued[0] is reference:
            _ISSUED_HANDOFFS.pop(key, None)

    reference = weakref.ref(handoff, revoke)
    _ISSUED_HANDOFFS[key] = (
        reference,
        _handoff_snapshot(handoff),
    )
    return handoff


def open_stage_c_handoff(archive: Path) -> HeldStageCHandoff:
    """Validate exact archive bytes and materialize a fresh held review root."""

    archive_raw = _read_archive(archive)
    inflated = _inflate(archive_raw)
    entries = _parse_ustar(inflated)
    manifest_raw, objects = _validate_archive_inventory(entries)
    manifest, rows = _validate_manifest(manifest_raw, objects)
    if _archive_bytes(manifest_raw, objects) != archive_raw:
        raise _fail("archive is not the one deterministic encoding", "archive_repack_mismatch")
    temporary: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(
        prefix="ghb-stage-c-handoff-a-"
    )
    try:
        logical_root = Path(temporary.name) / "logical"
        _materialize(rows, objects, logical_root)
        checkout = Path(temporary.name) / "source-checkout"
        _reconstruct_source(logical_root, checkout, str(manifest["generation"]))
        return _issue_handoff(
            archive_digest=_sha256(archive_raw),
            manifest=manifest,
            manifest_raw=manifest_raw,
            objects=objects,
            rows=rows,
            temporary=temporary,
        )
    except Exception:
        temporary.cleanup()
        raise


def build_stage_c_handoff(
    inputs: StageCHandoffInputs,
    output_archive: Path,
) -> HandoffBuildResult:
    """Build and re-open one deterministic source-complete Stage C archive."""

    manifest_raw, objects = _manifest_bytes(inputs)
    archive_raw = _archive_bytes(manifest_raw, objects)
    selected_output = Path(output_archive)
    _write_archive(selected_output, archive_raw)
    try:
        with open_stage_c_handoff(selected_output) as held:
            return HandoffBuildResult(
                archive_digest=held.archive_digest,
                manifest_digest=held.manifest_digest,
                review_digests=held.review_digests,
            )
    except Exception:
        try:
            selected_output.unlink()
        except OSError:
            pass
        raise


__all__ = (
    "ARCHIVE_NAME",
    "HandoffBuildResult",
    "HeldStageCHandoff",
    "StageCHandoffError",
    "StageCHandoffInputs",
    "build_stage_c_handoff",
    "open_stage_c_handoff",
)
