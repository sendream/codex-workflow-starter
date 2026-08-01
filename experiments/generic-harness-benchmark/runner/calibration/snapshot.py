"""Descriptor-relative, write-once Workspace snapshots for Phase 1A."""

from __future__ import annotations

import ctypes
import errno
import hashlib
import os
import re
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path

from shared.canonical import digest_value


_OPENAT2_SYSCALL = 437
_RENAMEAT2_SYSCALL = 316
_RENAME_NOREPLACE = 1
_RESOLVE_NO_XDEV = 0x01
_RESOLVE_NO_MAGICLINKS = 0x02
_RESOLVE_NO_SYMLINKS = 0x04
_RESOLVE_BENEATH = 0x08
_RESOLVE_FLAGS = (
    _RESOLVE_NO_XDEV
    | _RESOLVE_NO_MAGICLINKS
    | _RESOLVE_NO_SYMLINKS
    | _RESOLVE_BENEATH
)
_CHUNK_SIZE = 1024 * 1024
_SAFE_NAME = re.compile(r"^[^/\x00]+$")
_LIBC = ctypes.CDLL(None, use_errno=True)


class _OpenHow(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint64),
        ("mode", ctypes.c_uint64),
        ("resolve", ctypes.c_uint64),
    ]


class SnapshotError(RuntimeError):
    """A source or publication violates the safe Snapshot contract."""

    def __init__(
        self,
        reason_code: str,
        message: str,
        *,
        fault_domain: str | None = None,
        offending_path: bytes | None = None,
        object_kind: str | None = None,
    ):
        super().__init__(message)
        self.reason_code = reason_code
        self.fault_domain = fault_domain or "host"
        self.offending_path = offending_path
        self.object_kind = object_kind


@dataclass(frozen=True, slots=True)
class SnapshotLimits:
    max_depth: int = 32
    max_files: int = 4096
    max_total_bytes: int = 64 * 1024 * 1024
    max_single_file_bytes: int = 4 * 1024 * 1024

    def __post_init__(self) -> None:
        for name in (
            "max_depth",
            "max_files",
            "max_total_bytes",
            "max_single_file_bytes",
        ):
            value = getattr(self, name)
            minimum = 0 if name == "max_depth" else 1
            if type(value) is not int or value < minimum:
                raise SnapshotError(
                    "invalid_snapshot_limits",
                    f"{name} violates the Snapshot limit contract",
                    fault_domain="host",
                )


@dataclass(frozen=True, slots=True)
class SnapshotFact:
    destination: str
    tree_digest: str
    file_count: int
    directory_count: int
    total_bytes: int
    source_device: int


@dataclass(frozen=True, slots=True)
class _StableMetadata:
    device: int
    inode: int
    mode: int
    links: int
    size: int
    uid: int
    gid: int
    modified_ns: int
    changed_ns: int


@dataclass(slots=True)
class _SnapshotState:
    limits: SnapshotLimits
    source_device: int
    file_count: int = 0
    directory_count: int = 0
    entry_count: int = 0
    total_bytes: int = 0
    manifest: list[dict[str, object]] | None = None

    def __post_init__(self) -> None:
        self.manifest = []


def _fail(
    reason_code: str,
    message: str,
    *,
    fault_domain: str | None = None,
    offending_path: str | bytes | None = None,
    object_kind: str | None = None,
) -> SnapshotError:
    source_reasons = {
        "snapshot_depth_exceeded",
        "snapshot_entry_count_exceeded",
        "snapshot_file_count_exceeded",
        "snapshot_single_file_exceeded",
        "snapshot_total_bytes_exceeded",
        "source_binding_changed",
        "source_directory_changed",
        "source_directory_unavailable",
        "source_link_count_invalid",
        "source_metadata_changed",
        "source_mount_crossing",
        "source_name_not_utf8",
        "source_open_failed",
        "unsupported_source_entry",
    }
    host_reasons = {
        "invalid_snapshot_destination",
        "invalid_snapshot_limits",
        "invalid_workspace_fd",
        "snapshot_cleanup_failed",
        "snapshot_destination_exists",
        "snapshot_destination_unavailable",
        "snapshot_fact_failed",
        "snapshot_parent_unavailable",
        "snapshot_publish_durability_failed",
        "snapshot_publish_failed",
        "snapshot_publish_unavailable",
        "snapshot_staging_failed",
    }
    if fault_domain is None:
        if reason_code in source_reasons:
            fault_domain = "source"
        elif reason_code in host_reasons:
            fault_domain = "host"
        else:
            raise ValueError(
                f"Snapshot reason needs an explicit fault domain: {reason_code}"
            )
    elif fault_domain not in {"host", "source"}:
        raise ValueError("Snapshot fault domain is invalid")
    raw_path = (
        offending_path.encode("utf-8", errors="surrogateescape")
        if isinstance(offending_path, str)
        else offending_path
    )
    if fault_domain == "source" and (
        not isinstance(raw_path, bytes)
        or not raw_path
        or object_kind
        not in {
            "regular",
            "directory",
            "symlink",
            "hardlink",
            "fifo",
            "socket",
            "device",
            "mount_escape",
            "other",
        }
    ):
        raise ValueError(
            "source Snapshot failures require exact path bytes and object kind"
        )
    return SnapshotError(
        reason_code,
        message,
        fault_domain=fault_domain,
        offending_path=raw_path,
        object_kind=object_kind,
    )


def _metadata(value: os.stat_result) -> _StableMetadata:
    return _StableMetadata(
        device=value.st_dev,
        inode=value.st_ino,
        mode=value.st_mode,
        links=value.st_nlink,
        size=value.st_size,
        uid=value.st_uid,
        gid=value.st_gid,
        modified_ns=value.st_mtime_ns,
        changed_ns=value.st_ctime_ns,
    )


def _same_inode(left: _StableMetadata, right: _StableMetadata) -> bool:
    return (
        left.device == right.device
        and left.inode == right.inode
        and stat.S_IFMT(left.mode) == stat.S_IFMT(right.mode)
    )


def _object_kind(value: _StableMetadata, root_device: int) -> str:
    if value.device != root_device:
        return "mount_escape"
    if stat.S_ISLNK(value.mode):
        return "symlink"
    if stat.S_ISREG(value.mode):
        return "regular" if value.links == 1 else "hardlink"
    if stat.S_ISDIR(value.mode):
        return "directory"
    if stat.S_ISFIFO(value.mode):
        return "fifo"
    if stat.S_ISSOCK(value.mode):
        return "socket"
    if stat.S_ISCHR(value.mode) or stat.S_ISBLK(value.mode):
        return "device"
    return "other"


def _validate_name(
    name: object,
    *,
    relative_prefix: str = "",
    object_kind: str = "other",
) -> str:
    path = (
        f"{relative_prefix}/{name}"
        if relative_prefix and isinstance(name, str)
        else str(name)
    )
    if (
        type(name) is not str
        or name in {"", ".", ".."}
        or not _SAFE_NAME.fullmatch(name)
    ):
        raise _fail(
            "unsupported_source_entry",
            "Snapshot entries must be one safe path component",
            offending_path=path,
            object_kind=object_kind,
        )
    try:
        name.encode("utf-8", errors="strict")
    except UnicodeEncodeError as error:
        raise _fail(
            "source_name_not_utf8",
            "Snapshot entry names must be valid UTF-8",
            offending_path=path,
            object_kind=object_kind,
        ) from error
    return name


def _validate_destination_name(name: object) -> str:
    """Validate a Host-owned destination without assigning source blame."""

    if (
        type(name) is not str
        or name in {"", ".", ".."}
        or not _SAFE_NAME.fullmatch(name)
    ):
        raise _fail(
            "invalid_snapshot_destination",
            "Snapshot destination name is invalid",
        )
    try:
        name.encode("utf-8", errors="strict")
    except UnicodeEncodeError as error:
        raise _fail(
            "invalid_snapshot_destination",
            "Snapshot destination name is not valid UTF-8",
        ) from error
    return name


def _child_flags(*, directory: bool) -> int:
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    if directory:
        flags |= os.O_DIRECTORY
    return flags


def _openat2_child(
    directory_fd: int,
    name: str,
    *,
    directory: bool,
) -> int:
    selected = _validate_name(name)
    how = _OpenHow(
        flags=_child_flags(directory=directory),
        mode=0,
        resolve=_RESOLVE_FLAGS,
    )
    result = _LIBC.syscall(
        ctypes.c_long(_OPENAT2_SYSCALL),
        ctypes.c_int(directory_fd),
        ctypes.c_char_p(os.fsencode(selected)),
        ctypes.byref(how),
        ctypes.c_size_t(ctypes.sizeof(how)),
    )
    if result < 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number), selected)
    return int(result)


def _fallback_open_child_at(
    directory_fd: int,
    name: str,
    *,
    directory: bool,
) -> int:
    selected = _validate_name(name)
    return os.open(
        selected,
        _child_flags(directory=directory),
        dir_fd=directory_fd,
    )


def _open_child_at(
    directory_fd: int,
    name: str,
    *,
    directory: bool,
) -> int:
    try:
        return _openat2_child(directory_fd, name, directory=directory)
    except OSError as error:
        if error.errno != errno.ENOSYS:
            raise
    return _fallback_open_child_at(
        directory_fd,
        name,
        directory=directory,
    )


def _open_root_for_read(root_fd: int) -> int:
    """Open the held O_PATH root as an enumerable descriptor."""

    flags = _child_flags(directory=True)
    how = _OpenHow(flags=flags, mode=0, resolve=_RESOLVE_FLAGS)
    result = _LIBC.syscall(
        ctypes.c_long(_OPENAT2_SYSCALL),
        ctypes.c_int(root_fd),
        ctypes.c_char_p(b"."),
        ctypes.byref(how),
        ctypes.c_size_t(ctypes.sizeof(how)),
    )
    if result >= 0:
        return int(result)
    error_number = ctypes.get_errno()
    if error_number != errno.ENOSYS:
        raise OSError(error_number, os.strerror(error_number), ".")
    return os.open(".", flags, dir_fd=root_fd)


def _copy_open_file(
    source_fd: int,
    destination_fd: int,
    *,
    max_bytes: int,
    limit_reason: str,
    relative_path: str,
) -> tuple[int, str]:
    total = 0
    digest = hashlib.sha256()
    while True:
        remaining = max_bytes - total
        try:
            chunk = os.read(source_fd, min(_CHUNK_SIZE, remaining + 1))
        except OSError as error:
            raise _fail(
                "snapshot_io_failed",
                f"cannot read Snapshot source: {relative_path}",
                fault_domain="source",
                offending_path=relative_path,
                object_kind="regular",
            ) from error
        if not chunk:
            return total, "sha256:" + digest.hexdigest()
        if len(chunk) > remaining:
            raise _fail(
                limit_reason,
                "Snapshot byte limit exceeded while copying",
                offending_path=relative_path,
                object_kind="regular",
            )
        digest.update(chunk)
        total += len(chunk)
        offset = 0
        while offset < len(chunk):
            try:
                written = os.write(destination_fd, chunk[offset:])
            except OSError as error:
                raise _fail(
                    "snapshot_staging_failed",
                    f"cannot write Snapshot staging: {relative_path}",
                ) from error
            if written <= 0:
                raise _fail(
                    "snapshot_staging_failed",
                    f"Snapshot write made no progress: {relative_path}",
                )
            offset += written


def _digest_open_file(
    source_fd: int,
    *,
    max_bytes: int,
    limit_reason: str,
    relative_path: str,
) -> tuple[int, str]:
    """Re-read one opened source to detect same-metadata content races."""

    try:
        os.lseek(source_fd, 0, os.SEEK_SET)
    except OSError as error:
        raise _fail(
            "snapshot_io_failed",
            f"cannot rewind Snapshot source: {relative_path}",
            fault_domain="source",
            offending_path=relative_path,
            object_kind="regular",
        ) from error
    total = 0
    digest = hashlib.sha256()
    while True:
        remaining = max_bytes - total
        try:
            chunk = os.read(source_fd, min(_CHUNK_SIZE, remaining + 1))
        except OSError as error:
            raise _fail(
                "snapshot_io_failed",
                f"cannot verify Snapshot source: {relative_path}",
                fault_domain="source",
                offending_path=relative_path,
                object_kind="regular",
            ) from error
        if not chunk:
            return total, "sha256:" + digest.hexdigest()
        if len(chunk) > remaining:
            raise _fail(
                limit_reason,
                "Snapshot byte limit exceeded while verifying",
                offending_path=relative_path,
                object_kind="regular",
            )
        digest.update(chunk)
        total += len(chunk)


def _stat_bound(
    directory_fd: int,
    name: str,
    *,
    relative_path: str | None = None,
) -> _StableMetadata:
    selected_path = name if relative_path is None else relative_path
    try:
        return _metadata(
            os.stat(
                name,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )
        )
    except OSError as error:
        raise _fail(
            "source_binding_changed",
            f"source binding disappeared: {selected_path}",
            offending_path=selected_path,
            object_kind="other",
        ) from error


def _map_open_error(
    error: OSError,
    name: str,
    *,
    object_kind: str,
) -> SnapshotError:
    if error.errno == errno.EXDEV:
        return _fail(
            "source_mount_crossing",
            f"mount crossing: {name}",
            offending_path=name,
            object_kind="mount_escape",
        )
    if error.errno in {errno.ELOOP, errno.EMLINK}:
        return _fail(
            "unsupported_source_entry",
            f"unsafe entry: {name}",
            offending_path=name,
            object_kind=object_kind,
        )
    return _fail(
        "source_open_failed",
        f"cannot open source entry: {name}",
        offending_path=name,
        object_kind=object_kind,
    )


def _verify_opened(
    *,
    before: _StableMetadata,
    opened: _StableMetadata,
    root_device: int,
    expected_kind: str,
    name: str,
) -> None:
    if opened.device != root_device:
        raise _fail(
            "source_mount_crossing",
            f"mount crossing: {name}",
            offending_path=name,
            object_kind="mount_escape",
        )
    is_expected = (
        stat.S_ISREG(opened.mode)
        if expected_kind == "file"
        else stat.S_ISDIR(opened.mode)
    )
    if not is_expected:
        raise _fail(
            "unsupported_source_entry",
            f"source entry changed type: {name}",
            offending_path=name,
            object_kind=_object_kind(opened, root_device),
        )
    if expected_kind == "file" and opened.links != 1:
        raise _fail(
            "source_link_count_invalid",
            f"source file must have one link: {name}",
            offending_path=name,
            object_kind="hardlink",
        )
    if before != opened:
        raise _fail(
            "source_binding_changed",
            f"source entry changed while opening: {name}",
            offending_path=name,
            object_kind=(
                "regular" if expected_kind == "file" else "directory"
            ),
        )


def _copy_regular_entry(
    source_directory_fd: int,
    destination_directory_fd: int,
    name: str,
    relative_path: str,
    before: _StableMetadata,
    state: _SnapshotState,
) -> None:
    state.file_count += 1
    if state.file_count > state.limits.max_files:
        raise _fail(
            "snapshot_file_count_exceeded",
            "Snapshot file-count limit exceeded",
            offending_path=relative_path,
            object_kind=_object_kind(before, state.source_device),
        )
    if before.links != 1:
        raise _fail(
            "source_link_count_invalid",
            f"source file must have one link: {relative_path}",
            offending_path=relative_path,
            object_kind="hardlink",
        )
    if before.size > state.limits.max_single_file_bytes:
        raise _fail(
            "snapshot_single_file_exceeded",
            f"Snapshot single-file limit exceeded: {relative_path}",
            offending_path=relative_path,
            object_kind="regular",
        )
    if state.total_bytes + before.size > state.limits.max_total_bytes:
        raise _fail(
            "snapshot_total_bytes_exceeded",
            "Snapshot total-byte limit exceeded",
            offending_path=relative_path,
            object_kind="regular",
        )
    try:
        source_fd = _open_child_at(
            source_directory_fd,
            name,
            directory=False,
        )
    except OSError as error:
        raise _map_open_error(
            error,
            relative_path,
            object_kind=_object_kind(before, state.source_device),
        ) from error
    destination_fd = -1
    try:
        opened = _metadata(os.fstat(source_fd))
        _verify_opened(
            before=before,
            opened=opened,
            root_device=state.source_device,
            expected_kind="file",
            name=relative_path,
        )
        try:
            destination_fd = os.open(
                name,
                os.O_RDWR
                | os.O_CREAT
                | os.O_EXCL
                | os.O_NOFOLLOW
                | os.O_CLOEXEC,
                0o600,
                dir_fd=destination_directory_fd,
            )
        except OSError as error:
            raise _fail(
                "snapshot_staging_failed",
                f"cannot create Snapshot entry: {relative_path}",
            ) from error
        single_remaining = state.limits.max_single_file_bytes
        total_remaining = state.limits.max_total_bytes - state.total_bytes
        if single_remaining <= total_remaining:
            copy_limit = single_remaining
            limit_reason = "snapshot_single_file_exceeded"
        else:
            copy_limit = total_remaining
            limit_reason = "snapshot_total_bytes_exceeded"
        copied, digest = _copy_open_file(
            source_fd,
            destination_fd,
            max_bytes=copy_limit,
            limit_reason=limit_reason,
            relative_path=relative_path,
        )
        try:
            os.fsync(destination_fd)
        except OSError as error:
            raise _fail(
                "snapshot_staging_failed",
                f"cannot sync Snapshot staging: {relative_path}",
            ) from error
        final = _metadata(os.fstat(source_fd))
        rebound = _stat_bound(
            source_directory_fd,
            name,
            relative_path=relative_path,
        )
        if final != opened:
            raise _fail(
                "source_metadata_changed",
                f"source changed while copying: {relative_path}",
                offending_path=relative_path,
                object_kind="regular",
            )
        if rebound != opened:
            raise _fail(
                "source_binding_changed",
                f"source name changed while copying: {relative_path}",
                offending_path=relative_path,
                object_kind="regular",
            )
        if copied != opened.size:
            raise _fail(
                "source_metadata_changed",
                f"source size changed while copying: {relative_path}",
                offending_path=relative_path,
                object_kind="regular",
            )
        verified_size, verified_digest = _digest_open_file(
            source_fd,
            max_bytes=copy_limit,
            limit_reason=limit_reason,
            relative_path=relative_path,
        )
        verified_final = _metadata(os.fstat(source_fd))
        verified_rebound = _stat_bound(
            source_directory_fd,
            name,
            relative_path=relative_path,
        )
        if (
            verified_size != copied
            or verified_digest != digest
            or verified_final != opened
        ):
            raise _fail(
                "source_metadata_changed",
                f"source content changed while copying: {relative_path}",
                offending_path=relative_path,
                object_kind="regular",
            )
        if verified_rebound != opened:
            raise _fail(
                "source_binding_changed",
                f"source name changed while verifying: {relative_path}",
                offending_path=relative_path,
                object_kind="regular",
            )
        state.total_bytes += copied
        assert state.manifest is not None
        state.manifest.append(
            {
                "digest": digest,
                "mode": stat.S_IMODE(opened.mode),
                "path": relative_path,
                "size": copied,
                "type": "file",
            }
        )
    except SnapshotError:
        raise
    except OSError as error:
        raise _fail(
            "snapshot_io_failed",
            f"Snapshot I/O failed: {relative_path}",
            fault_domain="source",
            offending_path=relative_path,
            object_kind="regular",
        ) from error
    finally:
        if destination_fd >= 0:
            os.close(destination_fd)
        os.close(source_fd)


def _bounded_names(
    directory_fd: int,
    *,
    limit: int,
    overflow_reason: str,
    unavailable_reason: str = "source_directory_unavailable",
    relative_prefix: str = "",
    root_device: int | None = None,
) -> tuple[str, ...]:
    """Enumerate at most ``limit`` safe names without materializing overflow."""

    names: list[str] = []
    try:
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                try:
                    metadata = _metadata(entry.stat(follow_symlinks=False))
                except OSError:
                    observed_kind = "other"
                else:
                    observed_kind = (
                        _object_kind(metadata, root_device)
                        if root_device is not None
                        else "other"
                    )
                if len(names) >= limit:
                    offending_path = (
                        f"{relative_prefix}/{entry.name}"
                        if relative_prefix
                        else entry.name
                    )
                    raise _fail(
                        overflow_reason,
                        "Snapshot directory entry limit exceeded",
                        offending_path=offending_path,
                        object_kind=observed_kind,
                    )
                names.append(
                    _validate_name(
                        entry.name,
                        relative_prefix=relative_prefix,
                        object_kind=observed_kind,
                    )
                )
    except SnapshotError:
        raise
    except OSError as error:
        raise _fail(
            unavailable_reason,
            "cannot enumerate Snapshot directory",
            offending_path=relative_prefix or ".",
            object_kind="directory",
        ) from error
    return tuple(sorted(names))


def _copy_directory(
    source_directory_fd: int,
    destination_directory_fd: int,
    *,
    relative_prefix: str,
    depth: int,
    state: _SnapshotState,
) -> None:
    if depth > state.limits.max_depth:
        raise _fail(
            "snapshot_depth_exceeded",
            "Snapshot depth limit exceeded",
            offending_path=relative_prefix or ".",
            object_kind="directory",
        )
    try:
        directory_before = _metadata(os.fstat(source_directory_fd))
        if directory_before.device != state.source_device:
            raise _fail(
                "source_mount_crossing",
                "Snapshot directory left the source filesystem",
                offending_path=relative_prefix or ".",
                object_kind="mount_escape",
            )
        if not stat.S_ISDIR(directory_before.mode):
            raise _fail(
                "source_binding_changed",
                "Snapshot directory changed object kind",
                offending_path=relative_prefix or ".",
                object_kind=_object_kind(
                    directory_before,
                    state.source_device,
                ),
            )
        names_before = _bounded_names(
            source_directory_fd,
            limit=state.limits.max_files - state.entry_count,
            overflow_reason="snapshot_entry_count_exceeded",
            relative_prefix=relative_prefix,
            root_device=state.source_device,
        )
    except SnapshotError:
        raise
    except OSError as error:
        raise _fail(
            "source_directory_unavailable",
            "cannot enumerate source directory",
            offending_path=relative_prefix or ".",
            object_kind="directory",
        ) from error

    state.entry_count += len(names_before)

    for name in names_before:
        relative_path = (
            f"{relative_prefix}/{name}" if relative_prefix else name
        )
        before = _stat_bound(
            source_directory_fd,
            name,
            relative_path=relative_path,
        )
        if before.device != state.source_device:
            raise _fail(
                "source_mount_crossing",
                f"mount crossing: {relative_path}",
                offending_path=relative_path,
                object_kind=(
                    _object_kind(before, state.source_device)
                ),
            )
        if stat.S_ISREG(before.mode):
            _copy_regular_entry(
                source_directory_fd,
                destination_directory_fd,
                name,
                relative_path,
                before,
                state,
            )
            continue
        if not stat.S_ISDIR(before.mode):
            raise _fail(
                "unsupported_source_entry",
                f"unsupported source entry: {relative_path}",
                offending_path=relative_path,
                object_kind=_object_kind(before, state.source_device),
            )
        if depth + 1 > state.limits.max_depth:
            raise _fail(
                "snapshot_depth_exceeded",
                f"Snapshot depth limit exceeded: {relative_path}",
                offending_path=relative_path,
                object_kind="directory",
            )
        try:
            child_source_fd = _open_child_at(
                source_directory_fd,
                name,
                directory=True,
            )
        except OSError as error:
            raise _map_open_error(
                error,
                relative_path,
                object_kind=_object_kind(before, state.source_device),
            ) from error
        child_destination_fd = -1
        try:
            opened = _metadata(os.fstat(child_source_fd))
            _verify_opened(
                before=before,
                opened=opened,
                root_device=state.source_device,
                expected_kind="directory",
                name=relative_path,
            )
            try:
                os.mkdir(name, 0o700, dir_fd=destination_directory_fd)
                child_destination_fd = os.open(
                    name,
                    os.O_RDONLY
                    | os.O_DIRECTORY
                    | os.O_NOFOLLOW
                    | os.O_CLOEXEC,
                    dir_fd=destination_directory_fd,
                )
            except OSError as error:
                raise _fail(
                    "snapshot_staging_failed",
                    f"cannot create Snapshot directory: {relative_path}",
                ) from error
            state.directory_count += 1
            assert state.manifest is not None
            state.manifest.append(
                {
                    "path": relative_path,
                    "type": "directory",
                }
            )
            _copy_directory(
                child_source_fd,
                child_destination_fd,
                relative_prefix=relative_path,
                depth=depth + 1,
                state=state,
            )
            try:
                os.fsync(child_destination_fd)
            except OSError as error:
                raise _fail(
                    "snapshot_staging_failed",
                    f"cannot sync Snapshot directory: {relative_path}",
                ) from error
            final = _metadata(os.fstat(child_source_fd))
            rebound = _stat_bound(
                source_directory_fd,
                name,
                relative_path=relative_path,
            )
            if final != opened:
                raise _fail(
                    "source_directory_changed",
                    f"source directory changed: {relative_path}",
                    offending_path=relative_path,
                    object_kind="directory",
                )
            if rebound != opened:
                raise _fail(
                    "source_binding_changed",
                    f"source directory binding changed: {relative_path}",
                    offending_path=relative_path,
                    object_kind="directory",
                )
        except SnapshotError:
            raise
        except OSError as error:
            raise _fail(
                "snapshot_io_failed",
                f"directory Snapshot failed: {relative_path}",
                fault_domain="source",
                offending_path=relative_path,
                object_kind="directory",
            ) from error
        finally:
            if child_destination_fd >= 0:
                os.close(child_destination_fd)
            os.close(child_source_fd)

    try:
        names_after = _bounded_names(
            source_directory_fd,
            limit=len(names_before),
            overflow_reason="source_directory_changed",
            relative_prefix=relative_prefix,
            root_device=state.source_device,
        )
        directory_after = _metadata(os.fstat(source_directory_fd))
    except (OSError, SnapshotError) as error:
        if isinstance(error, SnapshotError):
            raise
        raise _fail(
            "source_directory_changed",
            "source directory changed during Snapshot",
            offending_path=relative_prefix or ".",
            object_kind="directory",
        ) from error
    if names_after != names_before or directory_after != directory_before:
        raise _fail(
            "source_directory_changed",
            "source directory changed during Snapshot",
            offending_path=relative_prefix or ".",
            object_kind="directory",
        )


def _rename_noreplace(
    parent_fd: int,
    staging_name: str,
    destination_name: str,
) -> None:
    result = _LIBC.syscall(
        ctypes.c_long(_RENAMEAT2_SYSCALL),
        ctypes.c_int(parent_fd),
        ctypes.c_char_p(os.fsencode(staging_name)),
        ctypes.c_int(parent_fd),
        ctypes.c_char_p(os.fsencode(destination_name)),
        ctypes.c_uint(_RENAME_NOREPLACE),
    )
    if result < 0:
        error_number = ctypes.get_errno()
        raise OSError(
            error_number,
            os.strerror(error_number),
            destination_name,
        )


def _fsync_parent_after_publish(parent_fd: int) -> None:
    """Durably publish a completed rename."""

    os.fsync(parent_fd)


def _remove_directory_contents(directory_fd: int) -> None:
    """Remove one Host-created regular-file tree without following links."""

    names = _bounded_names(
        directory_fd,
        limit=1_000_000,
        overflow_reason="snapshot_cleanup_failed",
        unavailable_reason="snapshot_cleanup_failed",
    )
    for name in names:
        before = _metadata(
            os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        )
        if stat.S_ISREG(before.mode):
            opened_fd = _open_child_at(
                directory_fd,
                name,
                directory=False,
            )
            try:
                if _metadata(os.fstat(opened_fd)) != before:
                    raise _fail(
                        "snapshot_cleanup_failed",
                        "published file binding changed before cleanup",
                    )
            finally:
                os.close(opened_fd)
            if _metadata(
                os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            ) != before:
                raise _fail(
                    "snapshot_cleanup_failed",
                    "published file binding changed during cleanup",
                )
            os.unlink(name, dir_fd=directory_fd)
            continue
        if not stat.S_ISDIR(before.mode):
            raise _fail(
                "snapshot_cleanup_failed",
                "published tree contains an unsupported cleanup entry",
            )
        child_fd = _open_child_at(directory_fd, name, directory=True)
        try:
            if _metadata(os.fstat(child_fd)) != before:
                raise _fail(
                    "snapshot_cleanup_failed",
                    "published directory binding changed before cleanup",
                )
            _remove_directory_contents(child_fd)
        finally:
            os.close(child_fd)
        if not _same_inode(
            _metadata(
                os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            ),
            before,
        ):
            raise _fail(
                "snapshot_cleanup_failed",
                "published directory binding changed during cleanup",
            )
        os.rmdir(name, dir_fd=directory_fd)
    os.fsync(directory_fd)


def _remove_exact_tree(
    parent_fd: int,
    name: str,
    expected: _StableMetadata,
) -> None:
    """Remove only the exact directory inode published by this call."""

    selected = _validate_name(name)
    current = _metadata(
        os.stat(selected, dir_fd=parent_fd, follow_symlinks=False)
    )
    if not _same_inode(current, expected) or not stat.S_ISDIR(current.mode):
        raise _fail(
            "snapshot_cleanup_failed",
            "published destination no longer names the expected inode",
        )
    directory_fd = _open_child_at(parent_fd, selected, directory=True)
    try:
        if not _same_inode(_metadata(os.fstat(directory_fd)), expected):
            raise _fail(
                "snapshot_cleanup_failed",
                "published destination changed while opening for cleanup",
            )
        _remove_directory_contents(directory_fd)
    finally:
        os.close(directory_fd)
    rebound = _metadata(
        os.stat(selected, dir_fd=parent_fd, follow_symlinks=False)
    )
    if not _same_inode(rebound, expected):
        raise _fail(
            "snapshot_cleanup_failed",
            "published destination changed before final cleanup",
        )
    os.rmdir(selected, dir_fd=parent_fd)
    try:
        os.stat(selected, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        raise _fail(
            "snapshot_cleanup_failed",
            "published destination remains after cleanup",
        )
    os.fsync(parent_fd)


def _safe_destination(destination: Path) -> tuple[Path, str]:
    selected = Path(destination)
    if not selected.is_absolute():
        raise _fail(
            "invalid_snapshot_destination",
            "Snapshot destination must be absolute",
        )
    name = _validate_destination_name(selected.name)
    if selected.parent == selected:
        raise _fail(
            "invalid_snapshot_destination",
            "Snapshot destination needs a parent",
        )
    return selected.parent, name


def snapshot_workspace(
    root_fd: int,
    destination: Path,
    limits: SnapshotLimits,
) -> SnapshotFact:
    """Copy one stable Workspace tree and publish it exactly once."""

    if type(root_fd) is not int or root_fd < 0:
        raise _fail("invalid_workspace_fd", "Workspace root FD is invalid")
    if type(limits) is not SnapshotLimits:
        raise _fail("invalid_snapshot_limits", "Snapshot limits are required")
    try:
        root_metadata = _metadata(os.fstat(root_fd))
    except OSError as error:
        raise _fail(
            "invalid_workspace_fd",
            "Workspace root FD is unavailable",
        ) from error
    if not stat.S_ISDIR(root_metadata.mode):
        raise _fail(
            "invalid_workspace_fd",
            "Workspace root FD is not a directory",
        )

    parent, destination_name = _safe_destination(Path(destination))
    readable_root_fd = -1
    try:
        readable_root_fd = _open_root_for_read(root_fd)
        readable_root_metadata = _metadata(os.fstat(readable_root_fd))
    except OSError as error:
        raise _fail(
            "invalid_workspace_fd",
            "Workspace root FD cannot be opened for enumeration",
        ) from error
    if readable_root_metadata != root_metadata:
        os.close(readable_root_fd)
        raise _fail(
            "source_binding_changed",
            "Workspace root changed while opening for enumeration",
            offending_path=".",
            object_kind="directory",
        )

    try:
        parent_fd = os.open(
            parent,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
    except OSError as error:
        os.close(readable_root_fd)
        raise _fail(
            "snapshot_parent_unavailable",
            "Snapshot parent is unavailable",
        ) from error

    staging_name = f".snapshot-stage-{secrets.token_hex(16)}"
    staging_bound = False
    staging_metadata: _StableMetadata | None = None
    staging_fd = -1
    try:
        try:
            os.stat(
                destination_name,
                dir_fd=parent_fd,
                follow_symlinks=False,
            )
        except FileNotFoundError:
            pass
        except OSError as error:
            raise _fail(
                "snapshot_destination_unavailable",
                "cannot inspect Snapshot destination",
            ) from error
        else:
            raise _fail(
                "snapshot_destination_exists",
                "Snapshot destination already exists",
            )

        try:
            os.mkdir(staging_name, 0o700, dir_fd=parent_fd)
            staging_bound = True
            staging_metadata = _metadata(
                os.stat(
                    staging_name,
                    dir_fd=parent_fd,
                    follow_symlinks=False,
                )
            )
            staging_fd = os.open(
                staging_name,
                os.O_RDONLY
                | os.O_DIRECTORY
                | os.O_NOFOLLOW
                | os.O_CLOEXEC,
                dir_fd=parent_fd,
            )
        except OSError as error:
            raise _fail(
                "snapshot_staging_failed",
                "cannot create Host Snapshot staging",
            ) from error

        state = _SnapshotState(
            limits=limits,
            source_device=root_metadata.device,
        )
        _copy_directory(
            readable_root_fd,
            staging_fd,
            relative_prefix="",
            depth=0,
            state=state,
        )
        try:
            os.fsync(staging_fd)
            os.fsync(parent_fd)
        except OSError as error:
            raise _fail(
                "snapshot_staging_failed",
                "cannot make the staged Snapshot durable",
            ) from error
        assert state.manifest is not None
        try:
            fact = SnapshotFact(
                destination=str(Path(destination)),
                tree_digest=digest_value(state.manifest),
                file_count=state.file_count,
                directory_count=state.directory_count,
                total_bytes=state.total_bytes,
                source_device=state.source_device,
            )
        except Exception as error:
            raise _fail(
                "snapshot_fact_failed",
                "cannot construct the canonical Snapshot fact",
            ) from error
        staging_metadata = _metadata(os.fstat(staging_fd))
        try:
            _rename_noreplace(
                parent_fd,
                staging_name,
                destination_name,
            )
        except OSError as error:
            if error.errno in {errno.EEXIST, errno.ENOTEMPTY}:
                raise _fail(
                    "snapshot_destination_exists",
                    "Snapshot destination already exists",
                ) from error
            if error.errno == errno.ENOSYS:
                raise _fail(
                    "snapshot_publish_unavailable",
                    "write-once rename is unavailable",
                ) from error
            raise _fail(
                "snapshot_publish_failed",
                "cannot publish Snapshot",
            ) from error
        staging_bound = False
        try:
            _fsync_parent_after_publish(parent_fd)
        except BaseException as error:
            try:
                _remove_exact_tree(
                    parent_fd,
                    destination_name,
                    staging_metadata,
                )
            except Exception as cleanup_error:
                raise _fail(
                    "snapshot_cleanup_failed",
                    "published Snapshot could not be removed exactly",
                ) from cleanup_error
            if isinstance(error, OSError):
                raise _fail(
                    "snapshot_publish_durability_failed",
                    "published Snapshot could not be made durable",
                ) from error
            raise
        return fact
    except BaseException as error:
        if staging_bound and staging_metadata is not None:
            try:
                if staging_fd >= 0:
                    staging_metadata = _metadata(os.fstat(staging_fd))
                _remove_exact_tree(
                    parent_fd,
                    staging_name,
                    staging_metadata,
                )
            except Exception as cleanup_error:
                raise _fail(
                    "snapshot_cleanup_failed",
                    "Snapshot staging could not be removed exactly",
                ) from cleanup_error
        raise
    finally:
        if staging_fd >= 0:
            os.close(staging_fd)
        os.close(readable_root_fd)
        os.close(parent_fd)
