"""Held-FD, locking, stable-read and direct-final I/O kernel."""

from __future__ import annotations

import errno
import fcntl
import hashlib
import os
import secrets
import stat
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from calibration import _formal_records as records
from calibration.generation import FormalNamespaceLimits, SuiteManifest
from calibration.generation_execution_profile_v2 import G9
from shared.canonical import CanonicalContractError, canonical_bytes


_RUN_LEASE_TOKEN = object()
_RUN_LEASE_BINDING_TOKEN = object()
_PROCESS_MUTEX_REGISTRY_PID = os.getpid()
_PROCESS_MUTEX_REGISTRY_LOCK = threading.Lock()
_PROCESS_MUTEX_REGISTRY: dict[tuple[int, int], threading.RLock] = {}


def _mode(metadata: os.stat_result) -> int:
    return stat.S_IMODE(metadata.st_mode)


def _directory_flags() -> int:
    flags = os.O_RDONLY
    flags |= getattr(os, "O_DIRECTORY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    return flags


def _lock_flags(*, create: bool) -> int:
    flags = os.O_RDWR
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    if create:
        flags |= os.O_CREAT | os.O_EXCL
    return flags


def _read_flags() -> int:
    flags = os.O_RDONLY
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    return flags


def _write_flags() -> int:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    return flags


def _fd_has_cloexec(descriptor: int) -> bool:
    return bool(fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC)


class RunLease:
    """Unforgeable process/session-bound capability for one reserved Run."""

    __slots__ = (
        "_issuer_pid",
        "_session_nonce",
        "_generation",
        "_run_id",
        "_run_key",
        "_reservation",
        "_reservation_entry",
        "_artifact_entries",
        "_artifact_values",
        "_revoked",
    )

    def __init__(
        self,
        token: object = None,
        *,
        issuer_pid: int = 0,
        session_nonce: str = "",
        generation: str = "",
        run_id: str = "",
        reservation: records.RunReservation | None = None,
        reservation_entry: records.PublishedFormalEntry | None = None,
    ) -> None:
        if token is not _RUN_LEASE_TOKEN:
            raise TypeError("RunLease has no public constructor")
        if reservation is None or reservation_entry is None:
            raise AssertionError("internal RunLease construction is incomplete")
        self._issuer_pid = issuer_pid
        self._session_nonce = session_nonce
        self._generation = generation
        self._run_id = run_id
        self._run_key = records._identifier_key(run_id)
        self._reservation = reservation
        self._reservation_entry = reservation_entry
        self._artifact_entries: dict[
            str,
            records.PublishedFormalEntry,
        ] = {}
        self._artifact_values: dict[str, object] = {}
        self._revoked = False

    @property
    def generation(self) -> str:
        return self._generation

    @property
    def run_id(self) -> str:
        return self._run_id

    def __reduce__(self) -> object:
        raise TypeError("RunLease is not serializable")


@dataclass(frozen=True, slots=True, init=False)
class RunLeaseBindingReceipt:
    """Read-only identity binding; deliberately carries no write capability."""

    generation: str
    run_id: str
    task_id: str
    arm: str
    attempt: int
    trial_descriptor_digest: str
    instrument_policy_digest: str
    binding_digest: str

    def __init__(
        self,
        token: object = None,
        *,
        generation: str = "",
        run_id: str = "",
        task_id: str = "",
        arm: str = "",
        attempt: int = 0,
        trial_descriptor_digest: str = "",
        instrument_policy_digest: str = "",
        binding_digest: str = "",
    ) -> None:
        if token is not _RUN_LEASE_BINDING_TOKEN:
            raise TypeError("RunLeaseBindingReceipt has no public constructor")
        object.__setattr__(self, "generation", generation)
        object.__setattr__(self, "run_id", run_id)
        object.__setattr__(self, "task_id", task_id)
        object.__setattr__(self, "arm", arm)
        object.__setattr__(self, "attempt", attempt)
        object.__setattr__(
            self,
            "trial_descriptor_digest",
            trial_descriptor_digest,
        )
        object.__setattr__(
            self,
            "instrument_policy_digest",
            instrument_policy_digest,
        )
        object.__setattr__(self, "binding_digest", binding_digest)


class FormalRootHandle:
    """Held root/lock capability and process-local RunLease registry."""

    def __init__(
        self,
        *,
        root_fd: int,
        lock_fd: int,
        root_identity: tuple[int, int],
        lock_identity: tuple[int, int],
        report_path: Path,
        owner_uid: int,
        name_max: int,
        process_mutex: threading.RLock,
    ) -> None:
        self.root_fd = root_fd
        self.lock_fd = lock_fd
        self.root_identity = root_identity
        self.lock_identity = lock_identity
        self.report_path = report_path
        self.owner_uid = owner_uid
        self.name_max = name_max
        self.process_mutex = process_mutex
        self._issuer_pid = os.getpid()
        self.session_nonce = secrets.token_hex(32)
        self._active_leases: dict[str, RunLease] = {}
        self._manifest: SuiteManifest | None = None
        self._suite_entry: records.PublishedFormalEntry | None = None
        self._generation_sealed = False
        self._invalid = False
        self._closed = False

    @property
    def manifest(self) -> SuiteManifest | None:
        return self._manifest

    def _close_owned_descriptors(self) -> None:
        if self._closed:
            return
        self._closed = True
        for lease in self._active_leases.values():
            lease._revoked = True
        self._active_leases.clear()
        for descriptor in (self.lock_fd, self.root_fd):
            try:
                os.close(descriptor)
            except OSError:
                pass

    def close(self) -> None:
        if self._issuer_pid != os.getpid():
            self._invalid = True
            self._close_owned_descriptors()
            return
        with self.process_mutex:
            self._close_owned_descriptors()

    def __enter__(self) -> FormalRootHandle:
        return self

    def __exit__(
        self,
        exception_type: object,
        exception: object,
        traceback: object,
    ) -> None:
        self.close()


@dataclass(frozen=True)
class _RootUsage:
    entry_count: int
    business_bytes: int


@dataclass(frozen=True)
class _StableEntry:
    published: records.PublishedFormalEntry
    encoded: bytes


def _reset_process_mutex_registry() -> None:
    global _PROCESS_MUTEX_REGISTRY_PID
    global _PROCESS_MUTEX_REGISTRY_LOCK
    global _PROCESS_MUTEX_REGISTRY

    _PROCESS_MUTEX_REGISTRY_PID = os.getpid()
    _PROCESS_MUTEX_REGISTRY_LOCK = threading.Lock()
    _PROCESS_MUTEX_REGISTRY = {}


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_reset_process_mutex_registry)


def _shared_process_mutex(identity: tuple[int, int]) -> threading.RLock:
    if _PROCESS_MUTEX_REGISTRY_PID != os.getpid():
        _reset_process_mutex_registry()
    with _PROCESS_MUTEX_REGISTRY_LOCK:
        mutex = _PROCESS_MUTEX_REGISTRY.get(identity)
        if mutex is None:
            mutex = threading.RLock()
            _PROCESS_MUTEX_REGISTRY[identity] = mutex
        return mutex


def _validate_root_metadata(
    metadata: os.stat_result,
    owner_uid: int,
) -> None:
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != owner_uid
        or _mode(metadata) != 0o700
    ):
        raise records._formal_error(
            "invalid_formal_root",
            "formal root must be Host-owned directory mode 0700",
        )


def _validate_lock_metadata(
    metadata: os.stat_result,
    owner_uid: int,
) -> None:
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != owner_uid
        or _mode(metadata) != 0o600
        or metadata.st_nlink != 1
    ):
        raise records._formal_error(
            "invalid_formal_lock",
            "formal lock must be Host-owned regular mode 0600 single-link",
        )


def _validated_name_max(root_fd: int) -> int:
    try:
        name_max = os.fpathconf(root_fd, "PC_NAME_MAX")
    except (OSError, ValueError) as error:
        raise records._formal_error(
            "name_max_unavailable",
            "formal root name_max is unavailable",
        ) from error
    if (
        type(name_max) is not int
        or name_max < records._LONGEST_FORMAL_NAME_BYTES
    ):
        raise records._formal_error(
            "name_max_too_small",
            "formal root cannot hold the 150-byte Artifact template",
        )
    return name_max


def _open_bound_root(
    report_path: Path,
) -> tuple[int, tuple[int, int], int]:
    owner_uid = os.getuid()
    try:
        root_fd = os.open(report_path, _directory_flags())
    except OSError as error:
        raise records._formal_error(
            "invalid_formal_root",
            "formal root is unavailable or unsafe",
        ) from error
    try:
        opened = os.fstat(root_fd)
        bound = os.stat(report_path, follow_symlinks=False)
        _validate_root_metadata(opened, owner_uid)
        _validate_root_metadata(bound, owner_uid)
        identity = (opened.st_dev, opened.st_ino)
        if (
            (bound.st_dev, bound.st_ino) != identity
            or not _fd_has_cloexec(root_fd)
        ):
            raise records._formal_error(
                "invalid_formal_root",
                "formal root binding or CLOEXEC contract failed",
            )
        return root_fd, identity, owner_uid
    except Exception:
        os.close(root_fd)
        raise


def _open_bound_lock(
    root_fd: int,
    owner_uid: int,
    *,
    create: bool,
) -> tuple[int, tuple[int, int]]:
    try:
        lock_fd = os.open(
            records._LOCK_NAME,
            _lock_flags(create=create),
            0o600,
            dir_fd=root_fd,
        )
    except OSError as error:
        raise records._formal_error(
            "invalid_formal_lock",
            "formal lock is unavailable or unsafe",
        ) from error
    try:
        if create:
            os.fchmod(lock_fd, 0o600)
        opened = os.fstat(lock_fd)
        bound = os.stat(
            records._LOCK_NAME,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
        _validate_lock_metadata(opened, owner_uid)
        _validate_lock_metadata(bound, owner_uid)
        identity = (opened.st_dev, opened.st_ino)
        if (
            (bound.st_dev, bound.st_ino) != identity
            or not _fd_has_cloexec(lock_fd)
        ):
            raise records._formal_error(
                "invalid_formal_lock",
                "formal lock binding or CLOEXEC contract failed",
            )
        return lock_fd, identity
    except Exception:
        os.close(lock_fd)
        raise


def _new_handle(report_path: Path, *, create_lock: bool) -> FormalRootHandle:
    root_fd: int | None = None
    lock_fd: int | None = None
    try:
        root_fd, root_identity, owner_uid = _open_bound_root(report_path)
        lock_fd, lock_identity = _open_bound_lock(
            root_fd,
            owner_uid,
            create=create_lock,
        )
        if create_lock:
            os.fsync(lock_fd)
            os.fsync(root_fd)
        handle = FormalRootHandle(
            root_fd=root_fd,
            lock_fd=lock_fd,
            root_identity=root_identity,
            lock_identity=lock_identity,
            report_path=report_path,
            owner_uid=owner_uid,
            name_max=_validated_name_max(root_fd),
            process_mutex=_shared_process_mutex(root_identity),
        )
        root_fd = None
        lock_fd = None
        return handle
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
        if root_fd is not None:
            os.close(root_fd)


def provision_formal_root(report_path: Path) -> FormalRootHandle:
    """Provision one empty Host-owned campaign root and held lock capability."""

    if not isinstance(report_path, Path):
        raise records._formal_error(
            "invalid_formal_root",
            "report_path must be a Path",
        )
    try:
        os.mkdir(report_path, 0o700)
    except OSError as error:
        raise records._formal_error(
            "invalid_formal_root",
            "campaign root must be newly provisioned",
        ) from error
    handle = _new_handle(report_path, create_lock=True)
    try:
        if _list_root_names(handle) != {records._LOCK_NAME}:
            raise records._formal_error(
                "invalid_formal_root",
                "new campaign root must contain only formal-root.lock",
            )
        return handle
    except Exception:
        handle.close()
        raise


def _open_recovery_handle(report_path: Path) -> FormalRootHandle:
    return _new_handle(report_path, create_lock=False)


def _invalidate_handle(handle: FormalRootHandle, message: str) -> None:
    handle._invalid = True
    raise records._formal_error("campaign_invalid", message)


def _validate_process_identity(handle: FormalRootHandle) -> None:
    if handle._issuer_pid != os.getpid():
        handle._invalid = True
        raise records._formal_error(
            "process_identity_mismatch",
            "inherited FormalRootHandle must be recovered in this process",
        )


def _validate_handle_binding(handle: FormalRootHandle) -> None:
    if handle._closed:
        raise records._formal_error(
            "handle_closed",
            "FormalRootHandle is closed",
        )
    if handle._invalid:
        raise records._formal_error(
            "campaign_invalid",
            "formal campaign is invalid",
        )
    try:
        root_opened = os.fstat(handle.root_fd)
        root_bound = os.stat(handle.report_path, follow_symlinks=False)
        lock_opened = os.fstat(handle.lock_fd)
        lock_bound = os.stat(
            records._LOCK_NAME,
            dir_fd=handle.root_fd,
            follow_symlinks=False,
        )
        _validate_root_metadata(root_opened, handle.owner_uid)
        _validate_root_metadata(root_bound, handle.owner_uid)
        _validate_lock_metadata(lock_opened, handle.owner_uid)
        _validate_lock_metadata(lock_bound, handle.owner_uid)
        if (
            (root_opened.st_dev, root_opened.st_ino) != handle.root_identity
            or (root_bound.st_dev, root_bound.st_ino) != handle.root_identity
            or (lock_opened.st_dev, lock_opened.st_ino)
            != handle.lock_identity
            or (lock_bound.st_dev, lock_bound.st_ino) != handle.lock_identity
            or not _fd_has_cloexec(handle.root_fd)
            or not _fd_has_cloexec(handle.lock_fd)
        ):
            _invalidate_handle(handle, "formal root or lock binding drifted")
    except records.FormalGenerationError:
        handle._invalid = True
        raise records._formal_error(
            "campaign_invalid",
            "formal root or lock binding drifted",
        ) from None
    except OSError:
        _invalidate_handle(handle, "formal root or lock became unavailable")


@contextmanager
def _exclusive_handle(handle: FormalRootHandle) -> Iterator[None]:
    if not isinstance(handle, FormalRootHandle):
        raise records._formal_error(
            "invalid_formal_handle",
            "handle must be a FormalRootHandle",
        )
    _validate_process_identity(handle)
    with handle.process_mutex:
        if handle._closed:
            raise records._formal_error(
                "handle_closed",
                "FormalRootHandle is closed",
            )
        if handle._invalid:
            raise records._formal_error(
                "campaign_invalid",
                "formal campaign is invalid",
            )
        try:
            fcntl.flock(handle.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in {errno.EACCES, errno.EAGAIN}:
                raise records._formal_error(
                    "formal_root_busy",
                    "formal root lock is busy",
                ) from error
            _invalidate_handle(handle, "formal lock acquisition failed")
        try:
            operation_failed = False
            _validate_handle_binding(handle)
            yield
        except BaseException:
            operation_failed = True
            raise
        finally:
            try:
                fcntl.flock(handle.lock_fd, fcntl.LOCK_UN)
            except OSError as error:
                handle._invalid = True
                if not operation_failed:
                    raise records._formal_error(
                        "campaign_invalid",
                        "formal lock release failed",
                    ) from error


def _list_root_names(handle: FormalRootHandle) -> set[str]:
    try:
        return set(os.listdir(handle.root_fd))
    except OSError as error:
        _invalidate_handle(handle, "formal root cannot be listed")
        raise AssertionError from error


def _generation_index_exists(handle: FormalRootHandle) -> bool:
    if handle._manifest is None:
        return handle._generation_sealed
    expected = records._generation_index_name(handle._manifest.generation)
    generation_names = {
        name
        for name in _list_root_names(handle)
        if records._GENERATION_INDEX_NAME_PATTERN.fullmatch(name)
    }
    foreign = generation_names - {expected}
    if foreign:
        _invalidate_handle(
            handle,
            "foreign generation index name entered the campaign",
        )
    return expected in generation_names


def _require_unsealed(handle: FormalRootHandle) -> None:
    if handle._generation_sealed or _generation_index_exists(handle):
        handle._generation_sealed = True
        raise records._formal_error(
            "generation_sealed",
            "generation index already exists",
        )


def _namespace_limits_for_generation(
    generation: str,
) -> FormalNamespaceLimits:
    return FormalNamespaceLimits.for_generation(generation)


def _selected_generation(
    handle: FormalRootHandle,
    fallback: str = G9,
) -> str:
    return (
        handle._manifest.generation
        if handle._manifest is not None
        else fallback
    )


def _validate_business_size(
    role: str,
    size: int,
    *,
    generation: str = G9,
) -> None:
    if role not in records._BUSINESS_ROLES:
        raise records._formal_error(
            "invalid_formal_role",
            "unknown business role",
        )
    if type(size) is not int or size < 0:
        raise records._formal_error(
            "invalid_formal_size",
            "invalid business size",
        )
    if (
        size
        > _namespace_limits_for_generation(
            generation
        ).max_single_artifact_bytes
    ):
        raise records._formal_error(
            "single_file_limit_exceeded",
            f"{role} exceeds max_single_artifact_bytes",
        )


def _entry_metadata(
    handle: FormalRootHandle,
    name: str,
    role: str,
) -> os.stat_result:
    try:
        metadata = os.stat(
            name,
            dir_fd=handle.root_fd,
            follow_symlinks=False,
        )
    except OSError as error:
        raise records._formal_error(
            "formal_entry_unavailable",
            f"formal entry is unavailable: {name}",
        ) from error
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != handle.owner_uid
        or _mode(metadata) != 0o600
        or metadata.st_nlink != 1
    ):
        raise records._formal_error(
            "invalid_formal_entry",
            f"formal entry metadata is invalid: {name}",
        )
    _validate_business_size(
        role,
        metadata.st_size,
        generation=_selected_generation(handle),
    )
    return metadata


def _root_usage(handle: FormalRootHandle) -> _RootUsage:
    _validate_handle_binding(handle)
    names = _list_root_names(handle)
    if records._LOCK_NAME not in names:
        _invalidate_handle(handle, "formal lock name disappeared")
    business_bytes = 0
    for name in names:
        if name == records._LOCK_NAME:
            continue
        role = records._role_for_name(name)
        business_bytes += _entry_metadata(handle, name, role).st_size
    return _RootUsage(len(names), business_bytes)


def _enforce_root_limits(
    handle: FormalRootHandle,
    usage: _RootUsage,
    *,
    prospective_size: int = 0,
    prospective_entries: int = 0,
    prospective_generation: str | None = None,
) -> None:
    limits = _namespace_limits_for_generation(
        _selected_generation(
            handle,
            G9 if prospective_generation is None else prospective_generation,
        )
    )
    if usage.entry_count + prospective_entries > limits.max_root_entries:
        raise records._formal_error(
            "root_entry_limit_exceeded",
            "formal root entry limit exceeded",
        )
    if usage.business_bytes + prospective_size > limits.max_total_bytes:
        raise records._formal_error(
            "root_total_bytes_exceeded",
            "formal root total byte limit exceeded",
        )


def _metadata_snapshot(metadata: os.stat_result) -> tuple[int, ...]:
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_nlink,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _read_exact_bytes(descriptor: int) -> bytes:
    chunks: list[bytes] = []
    while True:
        chunk = os.read(descriptor, 1024 * 1024)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def _read_stable_entry(
    handle: FormalRootHandle,
    name: str,
    role: str,
) -> _StableEntry:
    before = _entry_metadata(handle, name, role)
    try:
        descriptor = os.open(
            name,
            _read_flags(),
            dir_fd=handle.root_fd,
        )
    except OSError as error:
        raise records._formal_error(
            "formal_entry_unavailable",
            f"formal entry cannot be opened: {name}",
        ) from error
    try:
        try:
            opened = os.fstat(descriptor)
            if _metadata_snapshot(opened) != _metadata_snapshot(before):
                raise records._formal_error(
                    "formal_binding_drift",
                    f"formal entry changed while opening: {name}",
                )
            encoded = _read_exact_bytes(descriptor)
            after = os.fstat(descriptor)
            bound = os.stat(
                name,
                dir_fd=handle.root_fd,
                follow_symlinks=False,
            )
            if (
                _metadata_snapshot(after) != _metadata_snapshot(opened)
                or _metadata_snapshot(bound) != _metadata_snapshot(opened)
            ):
                raise records._formal_error(
                    "formal_binding_drift",
                    f"formal entry changed while reading: {name}",
                )
        except OSError as error:
            raise records._formal_error(
                "formal_entry_unavailable",
                f"formal entry changed or became unavailable: {name}",
            ) from error
    finally:
        os.close(descriptor)
    entry = records.PublishedFormalEntry(
        name=name,
        digest="sha256:" + hashlib.sha256(encoded).hexdigest(),
        size=len(encoded),
        role=role,
        device=before.st_dev,
        inode=before.st_ino,
    )
    return _StableEntry(entry, encoded)


def _publication_name_matches_limit(
    handle: FormalRootHandle,
    name: str,
) -> None:
    if len(name.encode("utf-8")) > handle.name_max:
        raise records._formal_error(
            "name_max_too_small",
            "synthesized Formal name exceeds name_max",
        )


def _write_all(descriptor: int, encoded: bytes) -> None:
    offset = 0
    while offset < len(encoded):
        written = os.write(descriptor, encoded[offset:])
        if written <= 0:
            raise OSError(errno.EIO, "short formal write")
        offset += written


def _validate_created_binding(
    handle: FormalRootHandle,
    descriptor: int,
    name: str,
) -> os.stat_result:
    opened = os.fstat(descriptor)
    bound = os.stat(
        name,
        dir_fd=handle.root_fd,
        follow_symlinks=False,
    )
    if (
        not stat.S_ISREG(opened.st_mode)
        or opened.st_uid != handle.owner_uid
        or _mode(opened) != 0o600
        or opened.st_nlink != 1
        or (opened.st_dev, opened.st_ino) != (bound.st_dev, bound.st_ino)
        or _metadata_snapshot(opened) != _metadata_snapshot(bound)
    ):
        raise records._formal_error(
            "formal_binding_drift",
            f"created FD and final name diverged: {name}",
        )
    return opened


def _publish_direct_final_locked(
    handle: FormalRootHandle,
    intent: records._PublicationIntent,
) -> records.PublishedFormalEntry:
    if intent.role not in records._BUSINESS_ROLES:
        raise records._formal_error(
            "invalid_formal_role",
            "unknown publication role",
        )
    name = intent.name
    _publication_name_matches_limit(handle, name)
    try:
        encoded = canonical_bytes(intent.value)
    except CanonicalContractError as error:
        raise records._formal_error(
            "invalid_formal_value",
            "formal value is not canonical JSON",
        ) from error
    _validate_business_size(
        intent.role,
        len(encoded),
        generation=intent.generation,
    )
    usage = _root_usage(handle)
    _enforce_root_limits(
        handle,
        usage,
        prospective_size=len(encoded),
        prospective_entries=1,
        prospective_generation=intent.generation,
    )

    descriptor: int | None = None
    created = False
    try:
        try:
            descriptor = os.open(
                name,
                _write_flags(),
                0o600,
                dir_fd=handle.root_fd,
            )
            created = True
        except FileExistsError as error:
            raise records._formal_error(
                "formal_name_exists",
                f"formal name already exists: {name}",
            ) from error
        except OSError as error:
            raise records._formal_error(
                "formal_publication_failed",
                f"cannot create final formal name: {name}",
            ) from error
        os.fchmod(descriptor, 0o600)
        _write_all(descriptor, encoded)
        os.fsync(descriptor)
        opened = _validate_created_binding(handle, descriptor, name)
        os.fsync(handle.root_fd)
        stable = _read_stable_entry(handle, name, intent.role)
        if (
            stable.encoded != encoded
            or stable.published.digest
            != "sha256:" + hashlib.sha256(encoded).hexdigest()
            or stable.published.size != len(encoded)
            or (stable.published.device, stable.published.inode)
            != (opened.st_dev, opened.st_ino)
        ):
            raise records._formal_error(
                "formal_binding_drift",
                f"published formal entry did not reopen exactly: {name}",
            )
        _validate_handle_binding(handle)
        post_usage = _root_usage(handle)
        _enforce_root_limits(
            handle,
            post_usage,
            prospective_generation=intent.generation,
        )
        return stable.published
    except records.FormalGenerationError:
        if created:
            handle._invalid = True
        raise
    except OSError as error:
        if created:
            handle._invalid = True
        raise records._formal_error(
            "formal_publication_failed",
            f"formal publication failed after final-name creation: {name}",
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _verify_published_entry(
    handle: FormalRootHandle,
    expected: records.PublishedFormalEntry,
) -> _StableEntry:
    stable = _read_stable_entry(
        handle,
        expected.name,
        expected.role,
    )
    actual = stable.published
    if (
        actual.name != expected.name
        or actual.digest != expected.digest
        or actual.size != expected.size
        or actual.role != expected.role
        or actual.device != expected.device
        or actual.inode != expected.inode
    ):
        raise records._formal_error(
            "formal_entry_drift",
            f"formal entry no longer matches its publication: {expected.name}",
        )
    return stable


def _run_prefix_names(handle: FormalRootHandle, run_key: str) -> set[str]:
    prefix = f"run--{run_key}--"
    return {
        name
        for name in _list_root_names(handle)
        if name.startswith(prefix)
    }


def _issue_run_lease(
    handle: FormalRootHandle,
    generation: str,
    run_id: str,
    reservation: records.RunReservation,
    reservation_entry: records.PublishedFormalEntry,
) -> RunLease:
    return RunLease(
        _RUN_LEASE_TOKEN,
        issuer_pid=handle._issuer_pid,
        session_nonce=handle.session_nonce,
        generation=generation,
        run_id=run_id,
        reservation=reservation,
        reservation_entry=reservation_entry,
    )


def _require_active_lease(
    handle: FormalRootHandle,
    lease: RunLease,
) -> RunLease:
    if not isinstance(lease, RunLease):
        raise records._formal_error(
            "invalid_run_lease",
            "lease must be a RunLease",
        )
    if (
        handle._issuer_pid != os.getpid()
        or lease._issuer_pid != os.getpid()
    ):
        handle._invalid = True
        raise records._formal_error(
            "process_identity_mismatch",
            "inherited FormalRootHandle or RunLease is invalid",
        )
    active = handle._active_leases.get(lease._run_key)
    if (
        active is not lease
        or lease._revoked
        or lease._session_nonce != handle.session_nonce
    ):
        raise records._formal_error(
            "invalid_run_lease",
            "RunLease is not active in this handle session",
        )
    return lease


def inspect_run_lease_binding(
    handle: FormalRootHandle,
    lease: RunLease,
) -> RunLeaseBindingReceipt:
    """Issue a narrow snapshot of an active lease's reservation binding."""

    with _exclusive_handle(handle):
        selected = _require_active_lease(handle, lease)
        reservation = selected._reservation
        body = {
            "generation": selected._generation,
            "run_id": selected._run_id,
            "task_id": reservation.task_id,
            "arm": reservation.arm,
            "attempt": reservation.attempt,
            "trial_descriptor_digest": reservation.trial_descriptor_digest,
            "instrument_policy_digest": (
                handle._manifest.authority_digests[
                    "instrument_policy_digest"
                ]
                if handle._manifest is not None
                else None
            ),
            "suite_manifest_digest": (
                handle._manifest.digest if handle._manifest is not None else None
            ),
            "reservation_entry_digest": (
                selected._reservation_entry.digest
            ),
            "session_nonce": handle.session_nonce,
        }
        binding_digest = "sha256:" + hashlib.sha256(
            canonical_bytes(body)
        ).hexdigest()
        return RunLeaseBindingReceipt(
            _RUN_LEASE_BINDING_TOKEN,
            generation=selected._generation,
            run_id=selected._run_id,
            task_id=reservation.task_id,
            arm=reservation.arm,
            attempt=reservation.attempt,
            trial_descriptor_digest=reservation.trial_descriptor_digest,
            instrument_policy_digest=(
                handle._manifest.authority_digests[
                    "instrument_policy_digest"
                ]
            ),
            binding_digest=binding_digest,
        )
