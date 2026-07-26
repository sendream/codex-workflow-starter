"""Descriptor-relative, write-once Workspace snapshots for Phase 1A."""

from __future__ import annotations

import ctypes
import errno
import hashlib
import os
import re
import secrets
import shutil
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

    def __init__(self, reason_code: str, message: str):
        super().__init__(message)
        self.reason_code = reason_code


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
    total_bytes: int = 0
    manifest: list[dict[str, object]] | None = None

    def __post_init__(self) -> None:
        self.manifest = []


def _fail(reason_code: str, message: str) -> SnapshotError:
    return SnapshotError(reason_code, message)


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


def _validate_name(name: object) -> str:
    if (
        type(name) is not str
        or name in {"", ".", ".."}
        or not _SAFE_NAME.fullmatch(name)
    ):
        raise _fail(
            "unsupported_source_entry",
            "Snapshot entries must be one safe path component",
        )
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


def _copy_open_file(source_fd: int, destination_fd: int) -> tuple[int, str]:
    total = 0
    digest = hashlib.sha256()
    while True:
        chunk = os.read(source_fd, _CHUNK_SIZE)
        if not chunk:
            return total, "sha256:" + digest.hexdigest()
        digest.update(chunk)
        total += len(chunk)
        offset = 0
        while offset < len(chunk):
            written = os.write(destination_fd, chunk[offset:])
            if written <= 0:
                raise OSError(errno.EIO, "Snapshot write made no progress")
            offset += written


def _stat_bound(directory_fd: int, name: str) -> _StableMetadata:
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
            f"source binding disappeared: {name}",
        ) from error


def _map_open_error(error: OSError, name: str) -> SnapshotError:
    if error.errno == errno.EXDEV:
        return _fail("source_mount_crossing", f"mount crossing: {name}")
    if error.errno in {errno.ELOOP, errno.EMLINK}:
        return _fail("unsupported_source_entry", f"unsafe entry: {name}")
    return _fail("source_open_failed", f"cannot open source entry: {name}")


def _verify_opened(
    *,
    before: _StableMetadata,
    opened: _StableMetadata,
    root_device: int,
    expected_kind: str,
    name: str,
) -> None:
    if opened.device != root_device:
        raise _fail("source_mount_crossing", f"mount crossing: {name}")
    is_expected = (
        stat.S_ISREG(opened.mode)
        if expected_kind == "file"
        else stat.S_ISDIR(opened.mode)
    )
    if not is_expected:
        raise _fail(
            "unsupported_source_entry",
            f"source entry changed type: {name}",
        )
    if expected_kind == "file" and opened.links != 1:
        raise _fail(
            "source_link_count_invalid",
            f"source file must have one link: {name}",
        )
    if before != opened:
        raise _fail(
            "source_binding_changed",
            f"source entry changed while opening: {name}",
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
        )
    if before.links != 1:
        raise _fail(
            "source_link_count_invalid",
            f"source file must have one link: {relative_path}",
        )
    if before.size > state.limits.max_single_file_bytes:
        raise _fail(
            "snapshot_single_file_exceeded",
            f"Snapshot single-file limit exceeded: {relative_path}",
        )
    if state.total_bytes + before.size > state.limits.max_total_bytes:
        raise _fail(
            "snapshot_total_bytes_exceeded",
            "Snapshot total-byte limit exceeded",
        )
    try:
        source_fd = _open_child_at(
            source_directory_fd,
            name,
            directory=False,
        )
    except OSError as error:
        raise _map_open_error(error, relative_path) from error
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
        copied, digest = _copy_open_file(source_fd, destination_fd)
        os.fsync(destination_fd)
        final = _metadata(os.fstat(source_fd))
        rebound = _stat_bound(source_directory_fd, name)
        if final != opened:
            raise _fail(
                "source_metadata_changed",
                f"source changed while copying: {relative_path}",
            )
        if rebound != opened:
            raise _fail(
                "source_binding_changed",
                f"source name changed while copying: {relative_path}",
            )
        if copied != opened.size:
            raise _fail(
                "source_metadata_changed",
                f"source size changed while copying: {relative_path}",
            )
        state.total_bytes += copied
        assert state.manifest is not None
        state.manifest.append(
            {
                "digest": digest,
                "path": relative_path,
                "size": copied,
            }
        )
    except SnapshotError:
        raise
    except OSError as error:
        raise _fail(
            "snapshot_io_failed",
            f"Snapshot I/O failed: {relative_path}",
        ) from error
    finally:
        if destination_fd >= 0:
            os.close(destination_fd)
        os.close(source_fd)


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
        )
    try:
        directory_before = _metadata(os.fstat(source_directory_fd))
        if (
            not stat.S_ISDIR(directory_before.mode)
            or directory_before.device != state.source_device
        ):
            raise _fail(
                "source_mount_crossing",
                "Snapshot directory left the source filesystem",
            )
        names_before = tuple(
            sorted(_validate_name(name) for name in os.listdir(source_directory_fd))
        )
    except SnapshotError:
        raise
    except OSError as error:
        raise _fail(
            "source_directory_unavailable",
            "cannot enumerate source directory",
        ) from error

    for name in names_before:
        relative_path = (
            f"{relative_prefix}/{name}" if relative_prefix else name
        )
        before = _stat_bound(source_directory_fd, name)
        if before.device != state.source_device:
            raise _fail(
                "source_mount_crossing",
                f"mount crossing: {relative_path}",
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
            )
        if depth + 1 > state.limits.max_depth:
            raise _fail(
                "snapshot_depth_exceeded",
                f"Snapshot depth limit exceeded: {relative_path}",
            )
        try:
            child_source_fd = _open_child_at(
                source_directory_fd,
                name,
                directory=True,
            )
        except OSError as error:
            raise _map_open_error(error, relative_path) from error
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
            os.mkdir(name, 0o700, dir_fd=destination_directory_fd)
            child_destination_fd = os.open(
                name,
                os.O_RDONLY
                | os.O_DIRECTORY
                | os.O_NOFOLLOW
                | os.O_CLOEXEC,
                dir_fd=destination_directory_fd,
            )
            state.directory_count += 1
            _copy_directory(
                child_source_fd,
                child_destination_fd,
                relative_prefix=relative_path,
                depth=depth + 1,
                state=state,
            )
            os.fsync(child_destination_fd)
            final = _metadata(os.fstat(child_source_fd))
            rebound = _stat_bound(source_directory_fd, name)
            if final != opened:
                raise _fail(
                    "source_directory_changed",
                    f"source directory changed: {relative_path}",
                )
            if rebound != opened:
                raise _fail(
                    "source_binding_changed",
                    f"source directory binding changed: {relative_path}",
                )
        except SnapshotError:
            raise
        except OSError as error:
            raise _fail(
                "snapshot_io_failed",
                f"directory Snapshot failed: {relative_path}",
            ) from error
        finally:
            if child_destination_fd >= 0:
                os.close(child_destination_fd)
            os.close(child_source_fd)

    try:
        names_after = tuple(
            sorted(_validate_name(name) for name in os.listdir(source_directory_fd))
        )
        directory_after = _metadata(os.fstat(source_directory_fd))
    except (OSError, SnapshotError) as error:
        if isinstance(error, SnapshotError):
            raise
        raise _fail(
            "source_directory_changed",
            "source directory changed during Snapshot",
        ) from error
    if names_after != names_before or directory_after != directory_before:
        raise _fail(
            "source_directory_changed",
            "source directory changed during Snapshot",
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


def _safe_destination(destination: Path) -> tuple[Path, str]:
    selected = Path(destination)
    if not selected.is_absolute():
        raise _fail(
            "invalid_snapshot_destination",
            "Snapshot destination must be absolute",
        )
    name = _validate_name(selected.name)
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
    try:
        parent_fd = os.open(
            parent,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
    except OSError as error:
        raise _fail(
            "snapshot_parent_unavailable",
            "Snapshot parent is unavailable",
        ) from error

    staging_name = f".snapshot-stage-{secrets.token_hex(16)}"
    staging_path = parent / staging_name
    published = False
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
            root_fd,
            staging_fd,
            relative_prefix="",
            depth=0,
            state=state,
        )
        os.fsync(staging_fd)
        os.fsync(parent_fd)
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
        published = True
        os.fsync(parent_fd)
        assert state.manifest is not None
        return SnapshotFact(
            destination=str(Path(destination)),
            tree_digest=digest_value(state.manifest),
            file_count=state.file_count,
            directory_count=state.directory_count,
            total_bytes=state.total_bytes,
            source_device=state.source_device,
        )
    except Exception:
        if published:
            shutil.rmtree(Path(destination), ignore_errors=True)
            try:
                os.fsync(parent_fd)
            except OSError:
                pass
        raise
    finally:
        if staging_fd >= 0:
            os.close(staging_fd)
        if not published:
            shutil.rmtree(staging_path, ignore_errors=True)
        os.close(parent_fd)
