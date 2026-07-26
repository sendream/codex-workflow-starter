"""Direct-final regular-file namespace for one formal calibration campaign."""

from __future__ import annotations

import errno
import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Iterator, Literal, Mapping

from calibration.generation import (
    FormalGenerationError,
    FormalNamespaceLimits,
    SuiteManifest,
)
from shared.canonical import CanonicalContractError, canonical_bytes


_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_GENERATION_PATTERN = re.compile(r"^ghb-calibration-v[1-9][0-9]*$")
_TASK_PATTERN = re.compile(r"^K-[OC][0-9]{2}$")
_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMPLETION_REASON_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_KEY_PATTERN = r"[0-9a-f]{64}"
_SUITE_NAME_PATTERN = re.compile(rf"^suite--({_KEY_PATTERN})\.json$")
_RESERVATION_NAME_PATTERN = re.compile(
    rf"^run--({_KEY_PATTERN})--reservation\.json$"
)
_ARTIFACT_NAME_PATTERN = re.compile(
    rf"^run--({_KEY_PATTERN})--artifact--({_KEY_PATTERN})\.json$"
)
_RUN_INDEX_NAME_PATTERN = re.compile(
    rf"^run--({_KEY_PATTERN})--index\.json$"
)
_GENERATION_INDEX_NAME_PATTERN = re.compile(
    rf"^generation--({_KEY_PATTERN})--index\.json$"
)

_LOCK_NAME = "formal-root.lock"
_LONGEST_FORMAL_NAME_BYTES = 150
_BUSINESS_ROLES = frozenset(
    {
        "suite_manifest",
        "run_reservation",
        "run_artifact",
        "crosswalk_decision",
        "run_index",
        "generation_index",
    }
)
_ARTIFACT_ROLES = frozenset({"run_artifact", "crosswalk_decision"})
_ARMS = frozenset(
    {"incumbent", "known_good", "known_bad", "no_op", "placebo"}
)
_VALIDITY_VALUES = frozenset({"valid", "invalid", "inconclusive"})
_TRAJECTORY_VALUES = frozenset(
    {"complete", "partial", "conflicted", "tampered", "unavailable"}
)
_ENTRY_REF_FIELDS = frozenset({"name", "digest", "size", "role"})
_RESERVATION_PAYLOAD_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "suite_manifest_digest",
        "reservation",
    }
)
_RESERVATION_FIELDS = frozenset(
    {"task_id", "arm", "attempt", "trial_descriptor_digest"}
)
_ARTIFACT_PAYLOAD_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "artifact_id",
        "artifact_key",
        "artifact_role",
        "suite_manifest_digest",
        "value",
    }
)
_RUN_INDEX_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "suite_manifest_digest",
        "reservation",
        "artifacts",
        "validity",
        "completion_reason",
    }
)
_VALIDITY_FIELDS = frozenset(
    {
        "execution_validity",
        "outcome_validity",
        "trajectory_evidence_validity",
    }
)
_GENERATION_INDEX_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "suite_manifest_digest",
        "formal_namespace_limits",
        "included_run_ids",
        "excluded_run_ids",
        "completed_run_indices",
        "poisoned_runs",
        "orphaned_poisoned_entries",
        "crosswalk_decision_entries",
        "replacements",
        "closure_entries",
        "closure_names",
    }
)
_POISONED_RUN_FIELDS = frozenset({"run_id", "run_key", "entries"})
_REPLACEMENT_FIELDS = frozenset(
    {"source_run_id", "replacement_run_id"}
)
_CROSSWALK_DECISION_FIELDS = frozenset(
    {
        "trial_status",
        "invalidity_reason",
        "execution_validity",
        "outcome_validity",
        "episode_judgment",
        "outcome_inclusion",
        "cost_inclusion",
        "trajectory_inclusion",
        "replacement_allowed",
    }
)
_CROSSWALK_TRIAL_STATUSES = frozenset(
    {"pass", "fail", "timeout", "agent_error", "infra_invalid", "inconclusive"}
)
_CROSSWALK_INVALIDITY_REASONS = frozenset(
    {
        "none",
        "task_fixture_invalid",
        "oracle_invalid",
        "grader_invalid",
        "runner_invalid",
        "provider_invalid",
        "infrastructure_invalid",
        "integrity_invalid",
        "unresolved",
    }
)
_CROSSWALK_JUDGMENTS = frozenset(
    {"pass", "fail", "infra_invalid", "inconclusive"}
)
_CROSSWALK_INCLUSIONS = frozenset(
    {"primary", "diagnostic_only", "excluded", "profile_dependent"}
)

_RUN_LEASE_TOKEN = object()
_PROCESS_MUTEX_REGISTRY_LOCK = threading.Lock()
_PROCESS_MUTEX_REGISTRY: dict[tuple[int, int], threading.RLock] = {}


def _formal_error(code: str, message: str) -> FormalGenerationError:
    return FormalGenerationError(message, code=code)


def _require_exact_keys(
    value: Mapping[object, object],
    fields: frozenset[str],
    label: str,
) -> None:
    supplied = set(value)
    if any(not isinstance(key, str) for key in supplied):
        raise _formal_error("invalid_formal_record", f"{label} keys must be strings")
    missing = sorted(fields - supplied)
    unknown = sorted(supplied - fields)
    if missing or unknown:
        details: list[str] = []
        if missing:
            details.append("missing=" + ",".join(missing))
        if unknown:
            details.append("unknown=" + ",".join(unknown))
        raise _formal_error(
            "invalid_formal_record",
            f"{label} must have exact keys: " + "; ".join(details),
        )


def _require_identifier(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or value in {".", ".."}
        or _IDENTIFIER_PATTERN.fullmatch(value) is None
    ):
        raise _formal_error(
            "invalid_identifier",
            f"{label} must be a normalized formal identifier",
        )
    return value


def _require_generation(value: object) -> str:
    selected = _require_identifier(value, "generation")
    if _GENERATION_PATTERN.fullmatch(selected) is None:
        raise _formal_error(
            "invalid_generation",
            "generation must be a calibration generation identifier",
        )
    return selected


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST_PATTERN.fullmatch(value) is None:
        raise _formal_error(
            "invalid_digest",
            f"{label} must be a sha256 digest",
        )
    return value


def _identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _suite_name(generation: str) -> str:
    return f"suite--{_identifier_key(generation)}.json"


def _reservation_name(run_id: str) -> str:
    return f"run--{_identifier_key(run_id)}--reservation.json"


def _artifact_name(run_id: str, artifact_id: str) -> str:
    return (
        f"run--{_identifier_key(run_id)}--artifact--"
        f"{_identifier_key(artifact_id)}.json"
    )


def _run_index_name(run_id: str) -> str:
    return f"run--{_identifier_key(run_id)}--index.json"


def _generation_index_name(generation: str) -> str:
    return f"generation--{_identifier_key(generation)}--index.json"


def _mode(metadata: os.stat_result) -> int:
    return stat.S_IMODE(metadata.st_mode)


def _directory_flags() -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    return flags


def _lock_flags(*, create: bool) -> int:
    flags = os.O_RDWR
    if create:
        flags |= os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    return flags


def _read_flags() -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    return flags


def _write_flags() -> int:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    return flags


def _fd_has_cloexec(descriptor: int) -> bool:
    return bool(fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC)


@dataclass(frozen=True)
class PublishedFormalEntry:
    name: str
    digest: str
    size: int
    role: str
    device: int
    inode: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.name, str)
            or not self.name
            or "/" in self.name
            or self.name in {".", ".."}
        ):
            raise _formal_error("invalid_formal_entry", "invalid entry name")
        _require_digest(self.digest, "PublishedFormalEntry.digest")
        if type(self.size) is not int or self.size < 0:
            raise _formal_error("invalid_formal_entry", "invalid entry size")
        if self.role not in _BUSINESS_ROLES:
            raise _formal_error("invalid_formal_entry", "invalid entry role")
        if (
            type(self.device) is not int
            or self.device < 0
            or type(self.inode) is not int
            or self.inode <= 0
        ):
            raise _formal_error("invalid_formal_entry", "invalid entry identity")


@dataclass(frozen=True)
class RunReservation:
    task_id: str
    arm: str
    attempt: int
    trial_descriptor_digest: str

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or _TASK_PATTERN.fullmatch(
            self.task_id
        ) is None:
            raise _formal_error(
                "invalid_run_reservation",
                "task_id must match the frozen Task ID contract",
            )
        if self.arm not in _ARMS:
            raise _formal_error(
                "invalid_run_reservation",
                "arm is not a frozen treatment",
            )
        if type(self.attempt) is not int or not 1 <= self.attempt <= 999:
            raise _formal_error(
                "invalid_run_reservation",
                "attempt must be an integer from 1 through 999",
            )
        _require_digest(
            self.trial_descriptor_digest,
            "trial_descriptor_digest",
        )

    @classmethod
    def from_json(cls, value: Mapping[str, object]) -> RunReservation:
        if not isinstance(value, Mapping):
            raise _formal_error(
                "invalid_run_reservation",
                "reservation must be an object",
            )
        _require_exact_keys(value, _RESERVATION_FIELDS, "reservation")
        return cls(
            task_id=value["task_id"],  # type: ignore[arg-type]
            arm=value["arm"],  # type: ignore[arg-type]
            attempt=value["attempt"],  # type: ignore[arg-type]
            trial_descriptor_digest=value["trial_descriptor_digest"],  # type: ignore[arg-type]
        )

    def to_json(self) -> dict[str, object]:
        return {
            "task_id": self.task_id,
            "arm": self.arm,
            "attempt": self.attempt,
            "trial_descriptor_digest": self.trial_descriptor_digest,
        }


@dataclass(frozen=True)
class RunValidity:
    execution_validity: str
    outcome_validity: str
    trajectory_evidence_validity: str

    def __post_init__(self) -> None:
        if self.execution_validity not in _VALIDITY_VALUES:
            raise _formal_error(
                "invalid_run_validity",
                "execution_validity is invalid",
            )
        if self.outcome_validity not in _VALIDITY_VALUES:
            raise _formal_error(
                "invalid_run_validity",
                "outcome_validity is invalid",
            )
        if self.trajectory_evidence_validity not in _TRAJECTORY_VALUES:
            raise _formal_error(
                "invalid_run_validity",
                "trajectory_evidence_validity is invalid",
            )

    @classmethod
    def from_json(cls, value: Mapping[str, object]) -> RunValidity:
        if not isinstance(value, Mapping):
            raise _formal_error(
                "invalid_run_validity",
                "validity must be an object",
            )
        _require_exact_keys(value, _VALIDITY_FIELDS, "validity")
        return cls(
            execution_validity=value["execution_validity"],  # type: ignore[arg-type]
            outcome_validity=value["outcome_validity"],  # type: ignore[arg-type]
            trajectory_evidence_validity=value[  # type: ignore[arg-type]
                "trajectory_evidence_validity"
            ],
        )

    def to_json(self) -> dict[str, str]:
        return {
            "execution_validity": self.execution_validity,
            "outcome_validity": self.outcome_validity,
            "trajectory_evidence_validity": (
                self.trajectory_evidence_validity
            ),
        }


@dataclass(frozen=True)
class GenerationClosurePlan:
    included_run_ids: tuple[str, ...]
    excluded_run_ids: tuple[str, ...]
    crosswalk_decision_entries: tuple[PublishedFormalEntry, ...]
    replacements: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        for label, values in (
            ("included_run_ids", self.included_run_ids),
            ("excluded_run_ids", self.excluded_run_ids),
        ):
            if not isinstance(values, tuple):
                raise _formal_error(
                    "invalid_closure_plan",
                    f"{label} must be a tuple",
                )
            for value in values:
                _require_identifier(value, label)
            if values != tuple(sorted(set(values))):
                raise _formal_error(
                    "invalid_closure_plan",
                    f"{label} must be sorted and unique",
                )
        if set(self.included_run_ids) & set(self.excluded_run_ids):
            raise _formal_error(
                "invalid_closure_plan",
                "included and excluded Run IDs must be disjoint",
            )
        if not isinstance(self.crosswalk_decision_entries, tuple):
            raise _formal_error(
                "invalid_closure_plan",
                "crosswalk_decision_entries must be a tuple",
            )
        if any(
            not isinstance(entry, PublishedFormalEntry)
            or entry.role != "crosswalk_decision"
            for entry in self.crosswalk_decision_entries
        ):
            raise _formal_error(
                "invalid_closure_plan",
                "crosswalk entries must have crosswalk_decision role",
            )
        if not isinstance(self.replacements, tuple):
            raise _formal_error(
                "invalid_closure_plan",
                "replacements must be a tuple",
            )
        normalized: list[tuple[str, str]] = []
        for replacement in self.replacements:
            if (
                not isinstance(replacement, tuple)
                or len(replacement) != 2
            ):
                raise _formal_error(
                    "invalid_closure_plan",
                    "replacement must be a pair",
                )
            source = _require_identifier(replacement[0], "replacement source")
            target = _require_identifier(replacement[1], "replacement target")
            if source == target:
                raise _formal_error(
                    "invalid_closure_plan",
                    "replacement source and target must differ",
                )
            normalized.append((source, target))
        if tuple(normalized) != tuple(sorted(set(normalized))):
            raise _formal_error(
                "invalid_closure_plan",
                "replacements must be sorted and unique",
            )


class RunLease:
    """An unforgeable, non-serializable capability tied to one handle session."""

    __slots__ = (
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
        session_nonce: str = "",
        generation: str = "",
        run_id: str = "",
        reservation: RunReservation | None = None,
        reservation_entry: PublishedFormalEntry | None = None,
    ) -> None:
        if token is not _RUN_LEASE_TOKEN:
            raise TypeError("RunLease has no public constructor")
        if reservation is None or reservation_entry is None:
            raise AssertionError("internal RunLease construction is incomplete")
        self._session_nonce = session_nonce
        self._generation = generation
        self._run_id = run_id
        self._run_key = _identifier_key(run_id)
        self._reservation = reservation
        self._reservation_entry = reservation_entry
        self._artifact_entries: dict[str, PublishedFormalEntry] = {}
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


class FormalRootHandle:
    """Held root/lock capability and session-local RunLease registry."""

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
        self.session_nonce = secrets.token_hex(32)
        self._active_leases: dict[str, RunLease] = {}
        self._manifest: SuiteManifest | None = None
        self._suite_entry: PublishedFormalEntry | None = None
        self._generation_sealed = False
        self._invalid = False
        self._closed = False

    @property
    def manifest(self) -> SuiteManifest | None:
        return self._manifest

    def close(self) -> None:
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
    published: PublishedFormalEntry
    encoded: bytes
    value: object | None


@dataclass(frozen=True)
class _PublicationIntent:
    role: str
    generation: str
    value: object
    run_id: str | None = None
    artifact_id: str | None = None

    @property
    def name(self) -> str:
        if self.role == "suite_manifest":
            return _suite_name(self.generation)
        if self.role == "run_reservation" and self.run_id is not None:
            return _reservation_name(self.run_id)
        if (
            self.role in _ARTIFACT_ROLES
            and self.run_id is not None
            and self.artifact_id is not None
        ):
            return _artifact_name(self.run_id, self.artifact_id)
        if self.role == "run_index" and self.run_id is not None:
            return _run_index_name(self.run_id)
        if self.role == "generation_index":
            return _generation_index_name(self.generation)
        raise AssertionError("invalid publication intent")


@dataclass
class _ClosureAnalysis:
    entries: dict[str, PublishedFormalEntry]
    completed_run_indices: dict[str, PublishedFormalEntry]
    poisoned_runs: dict[str, tuple[PublishedFormalEntry, ...]]
    orphaned_entries: tuple[PublishedFormalEntry, ...]
    crosswalk_values: dict[str, tuple[str, Mapping[str, object]]]


def _shared_process_mutex(identity: tuple[int, int]) -> threading.RLock:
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
        raise _formal_error(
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
        raise _formal_error(
            "invalid_formal_lock",
            "formal lock must be Host-owned regular mode 0600 single-link",
        )


def _validated_name_max(root_fd: int) -> int:
    try:
        name_max = os.fpathconf(root_fd, "PC_NAME_MAX")
    except (OSError, ValueError) as error:
        raise _formal_error(
            "name_max_unavailable",
            "formal root name_max is unavailable",
        ) from error
    if type(name_max) is not int or name_max < _LONGEST_FORMAL_NAME_BYTES:
        raise _formal_error(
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
        raise _formal_error(
            "invalid_formal_root",
            "formal root is unavailable or unsafe",
        ) from error
    try:
        opened = os.fstat(root_fd)
        bound = os.stat(report_path, follow_symlinks=False)
        _validate_root_metadata(opened, owner_uid)
        _validate_root_metadata(bound, owner_uid)
        identity = (opened.st_dev, opened.st_ino)
        if (bound.st_dev, bound.st_ino) != identity or not _fd_has_cloexec(
            root_fd
        ):
            raise _formal_error(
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
            _LOCK_NAME,
            _lock_flags(create=create),
            0o600,
            dir_fd=root_fd,
        )
    except OSError as error:
        raise _formal_error(
            "invalid_formal_lock",
            "formal lock is unavailable or unsafe",
        ) from error
    try:
        if create:
            os.fchmod(lock_fd, 0o600)
        opened = os.fstat(lock_fd)
        bound = os.stat(
            _LOCK_NAME,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
        _validate_lock_metadata(opened, owner_uid)
        _validate_lock_metadata(bound, owner_uid)
        identity = (opened.st_dev, opened.st_ino)
        if (bound.st_dev, bound.st_ino) != identity or not _fd_has_cloexec(
            lock_fd
        ):
            raise _formal_error(
                "invalid_formal_lock",
                "formal lock binding or CLOEXEC contract failed",
            )
        return lock_fd, identity
    except Exception:
        os.close(lock_fd)
        raise


def provision_formal_root(report_path: Path) -> FormalRootHandle:
    """Provision one empty Host-owned campaign root and held lock capability."""

    if not isinstance(report_path, Path):
        raise _formal_error(
            "invalid_formal_root",
            "report_path must be a Path",
        )
    try:
        os.mkdir(report_path, 0o700)
    except OSError as error:
        raise _formal_error(
            "invalid_formal_root",
            "campaign root must be newly provisioned",
        ) from error
    root_fd: int | None = None
    lock_fd: int | None = None
    try:
        root_fd, root_identity, owner_uid = _open_bound_root(report_path)
        lock_fd, lock_identity = _open_bound_lock(
            root_fd,
            owner_uid,
            create=True,
        )
        os.fsync(lock_fd)
        os.fsync(root_fd)
        name_max = _validated_name_max(root_fd)
        if set(os.listdir(root_fd)) != {_LOCK_NAME}:
            raise _formal_error(
                "invalid_formal_root",
                "new campaign root must contain only formal-root.lock",
            )
        handle = FormalRootHandle(
            root_fd=root_fd,
            lock_fd=lock_fd,
            root_identity=root_identity,
            lock_identity=lock_identity,
            report_path=report_path,
            owner_uid=owner_uid,
            name_max=name_max,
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


def _invalidate_handle(handle: FormalRootHandle, message: str) -> None:
    handle._invalid = True
    raise _formal_error("campaign_invalid", message)


def _validate_handle_binding(handle: FormalRootHandle) -> None:
    if handle._closed:
        raise _formal_error("handle_closed", "FormalRootHandle is closed")
    if handle._invalid:
        raise _formal_error("campaign_invalid", "formal campaign is invalid")
    try:
        root_opened = os.fstat(handle.root_fd)
        root_bound = os.stat(handle.report_path, follow_symlinks=False)
        lock_opened = os.fstat(handle.lock_fd)
        lock_bound = os.stat(
            _LOCK_NAME,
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
            or (lock_opened.st_dev, lock_opened.st_ino) != handle.lock_identity
            or (lock_bound.st_dev, lock_bound.st_ino) != handle.lock_identity
            or not _fd_has_cloexec(handle.root_fd)
            or not _fd_has_cloexec(handle.lock_fd)
        ):
            _invalidate_handle(handle, "formal root or lock binding drifted")
    except FormalGenerationError:
        handle._invalid = True
        raise _formal_error(
            "campaign_invalid",
            "formal root or lock binding drifted",
        ) from None
    except OSError:
        _invalidate_handle(handle, "formal root or lock became unavailable")


@contextmanager
def _exclusive_handle(
    handle: FormalRootHandle,
) -> Iterator[None]:
    if not isinstance(handle, FormalRootHandle):
        raise _formal_error(
            "invalid_formal_handle",
            "handle must be a FormalRootHandle",
        )
    with handle.process_mutex:
        if handle._closed:
            raise _formal_error("handle_closed", "FormalRootHandle is closed")
        if handle._invalid:
            raise _formal_error(
                "campaign_invalid",
                "formal campaign is invalid",
            )
        try:
            fcntl.flock(handle.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in {errno.EACCES, errno.EAGAIN}:
                raise _formal_error(
                    "formal_root_busy",
                    "formal root lock is busy",
                ) from error
            _invalidate_handle(handle, "formal lock acquisition failed")
        try:
            _validate_handle_binding(handle)
            yield
        finally:
            try:
                fcntl.flock(handle.lock_fd, fcntl.LOCK_UN)
            except OSError:
                handle._invalid = True


def _generation_index_exists(handle: FormalRootHandle) -> bool:
    if handle._manifest is not None:
        name = _generation_index_name(handle._manifest.generation)
        try:
            generation_names = {
                entry
                for entry in os.listdir(handle.root_fd)
                if _GENERATION_INDEX_NAME_PATTERN.fullmatch(entry)
            }
        except OSError:
            _invalidate_handle(
                handle,
                "generation index state cannot be inspected",
            )
        foreign = generation_names - {name}
        if foreign:
            _invalidate_handle(
                handle,
                "foreign generation index name entered the campaign",
            )
        return name in generation_names
    return handle._generation_sealed


def _require_unsealed(handle: FormalRootHandle) -> None:
    if handle._generation_sealed or _generation_index_exists(handle):
        handle._generation_sealed = True
        raise _formal_error(
            "generation_sealed",
            "generation index already exists",
        )


def _role_for_name(name: str) -> str:
    if _SUITE_NAME_PATTERN.fullmatch(name):
        return "suite_manifest"
    if _RESERVATION_NAME_PATTERN.fullmatch(name):
        return "run_reservation"
    if _ARTIFACT_NAME_PATTERN.fullmatch(name):
        return "run_artifact"
    if _RUN_INDEX_NAME_PATTERN.fullmatch(name):
        return "run_index"
    if _GENERATION_INDEX_NAME_PATTERN.fullmatch(name):
        return "generation_index"
    raise _formal_error(
        "unknown_formal_name",
        f"unknown Formal Namespace entry: {name}",
    )


def _validate_business_size(role: str, size: int) -> None:
    if role not in _BUSINESS_ROLES:
        raise _formal_error("invalid_formal_role", "unknown business role")
    if type(size) is not int or size < 0:
        raise _formal_error("invalid_formal_size", "invalid business size")
    if size > FormalNamespaceLimits().max_single_artifact_bytes:
        raise _formal_error(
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
        raise _formal_error(
            "formal_entry_unavailable",
            f"formal entry is unavailable: {name}",
        ) from error
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != handle.owner_uid
        or _mode(metadata) != 0o600
        or metadata.st_nlink != 1
    ):
        raise _formal_error(
            "invalid_formal_entry",
            f"formal entry metadata is invalid: {name}",
        )
    _validate_business_size(role, metadata.st_size)
    return metadata


def _root_usage(handle: FormalRootHandle) -> _RootUsage:
    _validate_handle_binding(handle)
    try:
        names = os.listdir(handle.root_fd)
    except OSError as error:
        _invalidate_handle(handle, "formal root cannot be listed")
        raise AssertionError from error
    if _LOCK_NAME not in names:
        _invalidate_handle(handle, "formal lock name disappeared")
    business_bytes = 0
    for name in names:
        if name == _LOCK_NAME:
            continue
        role = _role_for_name(name)
        business_bytes += _entry_metadata(handle, name, role).st_size
    return _RootUsage(len(names), business_bytes)


def _enforce_root_limits(
    handle: FormalRootHandle,
    usage: _RootUsage,
    *,
    prospective_size: int = 0,
    prospective_entries: int = 0,
) -> None:
    limits = FormalNamespaceLimits()
    if usage.entry_count + prospective_entries > limits.max_root_entries:
        raise _formal_error(
            "root_entry_limit_exceeded",
            "formal root entry limit exceeded",
        )
    if usage.business_bytes + prospective_size > limits.max_total_bytes:
        raise _formal_error(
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


def _decode_canonical_object(encoded: bytes, label: str) -> Mapping[str, object]:
    try:
        decoded = encoded.decode("utf-8")
        value = json.loads(decoded)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _formal_error(
            "partial_formal_entry",
            f"{label} is not canonical JSON",
        ) from error
    if not isinstance(value, Mapping):
        raise _formal_error(
            "partial_formal_entry",
            f"{label} must be a JSON object",
        )
    try:
        rebuilt = canonical_bytes(value)
    except CanonicalContractError as error:
        raise _formal_error(
            "partial_formal_entry",
            f"{label} is not canonical JSON",
        ) from error
    if rebuilt != encoded:
        raise _formal_error(
            "partial_formal_entry",
            f"{label} bytes are not canonical",
        )
    return value


def _read_stable_entry(
    handle: FormalRootHandle,
    name: str,
    role: str,
    *,
    parse_json: bool,
) -> _StableEntry:
    before = _entry_metadata(handle, name, role)
    try:
        descriptor = os.open(
            name,
            _read_flags(),
            dir_fd=handle.root_fd,
        )
    except OSError as error:
        raise _formal_error(
            "formal_entry_unavailable",
            f"formal entry cannot be opened: {name}",
        ) from error
    try:
        opened = os.fstat(descriptor)
        if _metadata_snapshot(opened) != _metadata_snapshot(before):
            raise _formal_error(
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
            raise _formal_error(
                "formal_binding_drift",
                f"formal entry changed while reading: {name}",
            )
    finally:
        os.close(descriptor)
    entry = PublishedFormalEntry(
        name=name,
        digest="sha256:" + hashlib.sha256(encoded).hexdigest(),
        size=len(encoded),
        role=role,
        device=before.st_dev,
        inode=before.st_ino,
    )
    value: object | None = None
    if parse_json:
        value = _decode_canonical_object(encoded, name)
    return _StableEntry(entry, encoded, value)


def _entry_reference(entry: PublishedFormalEntry) -> dict[str, object]:
    return {
        "name": entry.name,
        "digest": entry.digest,
        "size": entry.size,
        "role": entry.role,
    }


def _parse_entry_reference(
    value: object,
    label: str,
) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_formal_record",
            f"{label} must be an object",
        )
    _require_exact_keys(value, _ENTRY_REF_FIELDS, label)
    name = value["name"]
    digest = value["digest"]
    size = value["size"]
    role = value["role"]
    if not isinstance(name, str) or not name or "/" in name:
        raise _formal_error("invalid_formal_record", f"{label}.name is invalid")
    _require_digest(digest, f"{label}.digest")
    if type(size) is not int or size < 0:
        raise _formal_error("invalid_formal_record", f"{label}.size is invalid")
    if role not in _BUSINESS_ROLES:
        raise _formal_error("invalid_formal_record", f"{label}.role is invalid")
    return dict(value)


def _publication_name_matches_limit(
    handle: FormalRootHandle,
    name: str,
) -> None:
    if len(name.encode("utf-8")) > handle.name_max:
        raise _formal_error(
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
        raise _formal_error(
            "formal_binding_drift",
            f"created FD and final name diverged: {name}",
        )
    return opened


def _publish_direct_final_locked(
    handle: FormalRootHandle,
    intent: _PublicationIntent,
) -> PublishedFormalEntry:
    if intent.role not in _BUSINESS_ROLES:
        raise _formal_error("invalid_formal_role", "unknown publication role")
    name = intent.name
    _publication_name_matches_limit(handle, name)
    try:
        encoded = canonical_bytes(intent.value)
    except CanonicalContractError as error:
        raise _formal_error(
            "invalid_formal_value",
            "formal value is not canonical JSON",
        ) from error
    _validate_business_size(intent.role, len(encoded))
    usage = _root_usage(handle)
    _enforce_root_limits(
        handle,
        usage,
        prospective_size=len(encoded),
        prospective_entries=1,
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
            raise _formal_error(
                "formal_name_exists",
                f"formal name already exists: {name}",
            ) from error
        except OSError as error:
            raise _formal_error(
                "formal_publication_failed",
                f"cannot create final formal name: {name}",
            ) from error
        os.fchmod(descriptor, 0o600)
        _write_all(descriptor, encoded)
        os.fsync(descriptor)
        opened = _validate_created_binding(handle, descriptor, name)
        os.fsync(handle.root_fd)
        stable = _read_stable_entry(
            handle,
            name,
            intent.role,
            parse_json=False,
        )
        if (
            stable.encoded != encoded
            or stable.published.digest
            != "sha256:" + hashlib.sha256(encoded).hexdigest()
            or stable.published.size != len(encoded)
            or (stable.published.device, stable.published.inode)
            != (opened.st_dev, opened.st_ino)
        ):
            raise _formal_error(
                "formal_binding_drift",
                f"published formal entry did not reopen exactly: {name}",
            )
        _validate_handle_binding(handle)
        post_usage = _root_usage(handle)
        _enforce_root_limits(handle, post_usage)
        return stable.published
    except FormalGenerationError:
        if created:
            handle._invalid = True
        raise
    except OSError as error:
        if created:
            handle._invalid = True
        raise _formal_error(
            "formal_publication_failed",
            f"formal publication failed after final-name creation: {name}",
        ) from error
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _verify_published_entry(
    handle: FormalRootHandle,
    expected: PublishedFormalEntry,
) -> _StableEntry:
    stable = _read_stable_entry(
        handle,
        expected.name,
        expected.role,
        parse_json=True,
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
        raise _formal_error(
            "formal_entry_drift",
            f"formal entry no longer matches its publication: {expected.name}",
        )
    return stable


def _verify_suite_locked(handle: FormalRootHandle) -> None:
    if handle._manifest is None or handle._suite_entry is None:
        raise _formal_error(
            "suite_not_published",
            "Suite Manifest must be published first",
        )
    stable = _verify_published_entry(handle, handle._suite_entry)
    try:
        manifest = SuiteManifest.from_json(stable.value)  # type: ignore[arg-type]
    except FormalGenerationError as error:
        raise _formal_error(
            "invalid_suite_manifest",
            "published Suite Manifest is invalid",
        ) from error
    if (
        manifest.to_json() != handle._manifest.to_json()
        or manifest.digest != handle._manifest.digest
    ):
        raise _formal_error(
            "suite_manifest_drift",
            "published Suite Manifest drifted",
        )


def publish_suite_manifest(
    handle: FormalRootHandle,
    manifest: SuiteManifest,
) -> PublishedFormalEntry:
    if not isinstance(manifest, SuiteManifest):
        raise _formal_error(
            "invalid_suite_manifest",
            "manifest must be a SuiteManifest",
        )
    with _exclusive_handle(handle):
        _require_unsealed(handle)
        if handle._manifest is None:
            usage = _root_usage(handle)
            if usage.entry_count != 1:
                raise _formal_error(
                    "suite_not_first",
                    "Suite Manifest must be the first business entry",
                )
        elif handle._manifest.digest != manifest.digest:
            raise _formal_error(
                "suite_already_published",
                "a different Suite Manifest is already published",
            )
        intent = _PublicationIntent(
            role="suite_manifest",
            generation=manifest.generation,
            value=manifest.to_json(),
        )
        entry = _publish_direct_final_locked(handle, intent)
        handle._manifest = manifest
        handle._suite_entry = entry
        return entry


def _reservation_payload(
    manifest: SuiteManifest,
    generation: str,
    run_id: str,
    value: RunReservation,
) -> dict[str, object]:
    return {
        "record_type": "run_reservation",
        "generation": generation,
        "generation_key": _identifier_key(generation),
        "run_id": run_id,
        "run_key": _identifier_key(run_id),
        "suite_manifest_digest": manifest.digest,
        "reservation": value.to_json(),
    }


def _run_prefix_names(handle: FormalRootHandle, run_key: str) -> set[str]:
    prefix = f"run--{run_key}--"
    return {
        name
        for name in os.listdir(handle.root_fd)
        if name.startswith(prefix)
    }


def reserve_run(
    handle: FormalRootHandle,
    generation: str,
    run_id: str,
    reservation: RunReservation,
) -> RunLease:
    selected_generation = _require_generation(generation)
    selected_run = _require_identifier(run_id, "run_id")
    if not isinstance(reservation, RunReservation):
        raise _formal_error(
            "invalid_run_reservation",
            "reservation must be a RunReservation",
        )
    with _exclusive_handle(handle):
        _require_unsealed(handle)
        _verify_suite_locked(handle)
        manifest = handle._manifest
        assert manifest is not None
        if selected_generation != manifest.generation:
            raise _formal_error(
                "generation_mismatch",
                "reservation generation does not match Suite",
            )
        run_key = _identifier_key(selected_run)
        existing = _run_prefix_names(handle, run_key)
        reservation_filename = _reservation_name(selected_run)
        if reservation_filename in existing:
            raise _formal_error(
                "formal_name_exists",
                "Run reservation final name already exists",
            )
        if existing:
            raise _formal_error(
                "run_poisoned",
                "Run prefix already contains partial state",
            )
        intent = _PublicationIntent(
            role="run_reservation",
            generation=selected_generation,
            run_id=selected_run,
            value=_reservation_payload(
                manifest,
                selected_generation,
                selected_run,
                reservation,
            ),
        )
        entry = _publish_direct_final_locked(handle, intent)
        lease = RunLease(
            _RUN_LEASE_TOKEN,
            session_nonce=handle.session_nonce,
            generation=selected_generation,
            run_id=selected_run,
            reservation=reservation,
            reservation_entry=entry,
        )
        handle._active_leases[run_key] = lease
        return lease


def _require_active_lease(
    handle: FormalRootHandle,
    lease: RunLease,
) -> RunLease:
    if not isinstance(lease, RunLease):
        raise _formal_error(
            "invalid_run_lease",
            "lease must be a RunLease",
        )
    active = handle._active_leases.get(lease._run_key)
    if (
        active is not lease
        or lease._revoked
        or lease._session_nonce != handle.session_nonce
    ):
        raise _formal_error(
            "invalid_run_lease",
            "RunLease is not active in this handle session",
        )
    return lease


def _artifact_payload(
    manifest: SuiteManifest,
    lease: RunLease,
    artifact_id: str,
    artifact_role: str,
    value: object,
) -> dict[str, object]:
    return {
        "record_type": "run_artifact",
        "generation": lease._generation,
        "generation_key": _identifier_key(lease._generation),
        "run_id": lease._run_id,
        "run_key": lease._run_key,
        "artifact_id": artifact_id,
        "artifact_key": _identifier_key(artifact_id),
        "artifact_role": artifact_role,
        "suite_manifest_digest": manifest.digest,
        "value": value,
    }


def _validate_crosswalk_decision(
    value: object,
) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision must be an object",
        )
    _require_exact_keys(
        value,
        _CROSSWALK_DECISION_FIELDS,
        "CrosswalkDecision",
    )
    if value["trial_status"] not in _CROSSWALK_TRIAL_STATUSES:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.trial_status is invalid",
        )
    if value["invalidity_reason"] not in _CROSSWALK_INVALIDITY_REASONS:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.invalidity_reason is invalid",
        )
    for field in ("execution_validity", "outcome_validity"):
        if value[field] not in _VALIDITY_VALUES:
            raise _formal_error(
                "invalid_crosswalk_decision",
                f"CrosswalkDecision.{field} is invalid",
            )
    if value["episode_judgment"] not in _CROSSWALK_JUDGMENTS:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.episode_judgment is invalid",
        )
    for field in (
        "outcome_inclusion",
        "cost_inclusion",
        "trajectory_inclusion",
    ):
        if value[field] not in _CROSSWALK_INCLUSIONS:
            raise _formal_error(
                "invalid_crosswalk_decision",
                f"CrosswalkDecision.{field} is invalid",
            )
    replacement_allowed = value["replacement_allowed"]
    if type(replacement_allowed) is not bool:
        raise _formal_error(
            "invalid_crosswalk_decision",
            "CrosswalkDecision.replacement_allowed must be boolean",
        )
    if replacement_allowed and (
        value["trial_status"] != "infra_invalid"
        or value["outcome_inclusion"] != "excluded"
        or value["cost_inclusion"] != "diagnostic_only"
    ):
        raise _formal_error(
            "invalid_crosswalk_decision",
            "replacement-eligible CrosswalkDecision is contradictory",
        )
    return value


def publish_run_artifact(
    handle: FormalRootHandle,
    lease: RunLease,
    artifact_id: str,
    artifact_role: Literal["run_artifact", "crosswalk_decision"],
    value: object,
) -> PublishedFormalEntry:
    selected_artifact = _require_identifier(artifact_id, "artifact_id")
    if artifact_role not in _ARTIFACT_ROLES:
        raise _formal_error(
            "invalid_artifact_role",
            "artifact_role must be run_artifact or crosswalk_decision",
        )
    if artifact_role == "crosswalk_decision":
        _validate_crosswalk_decision(value)
    with _exclusive_handle(handle):
        _require_unsealed(handle)
        _verify_suite_locked(handle)
        selected_lease = _require_active_lease(handle, lease)
        manifest = handle._manifest
        assert manifest is not None
        artifact_key = _identifier_key(selected_artifact)
        if artifact_key in selected_lease._artifact_entries:
            raise _formal_error(
                "formal_name_exists",
                "Artifact final name already exists",
            )
        expected_names = {
            selected_lease._reservation_entry.name,
            *(
                entry.name
                for entry in selected_lease._artifact_entries.values()
            ),
        }
        if _run_prefix_names(handle, selected_lease._run_key) != expected_names:
            raise _formal_error(
                "run_poisoned",
                "Run prefix contains state outside the active ledger",
            )
        intent = _PublicationIntent(
            role=artifact_role,
            generation=selected_lease._generation,
            run_id=selected_lease._run_id,
            artifact_id=selected_artifact,
            value=_artifact_payload(
                manifest,
                selected_lease,
                selected_artifact,
                artifact_role,
                value,
            ),
        )
        entry = _publish_direct_final_locked(handle, intent)
        selected_lease._artifact_entries[artifact_key] = entry
        selected_lease._artifact_values[artifact_key] = value
        return entry


def _run_index_payload(
    manifest: SuiteManifest,
    lease: RunLease,
    validity: RunValidity,
    completion_reason: str,
) -> dict[str, object]:
    artifacts = [
        _entry_reference(entry)
        for entry in sorted(
            lease._artifact_entries.values(),
            key=lambda item: item.name,
        )
    ]
    return {
        "record_type": "run_index",
        "generation": lease._generation,
        "generation_key": _identifier_key(lease._generation),
        "run_id": lease._run_id,
        "run_key": lease._run_key,
        "suite_manifest_digest": manifest.digest,
        "reservation": _entry_reference(lease._reservation_entry),
        "artifacts": artifacts,
        "validity": validity.to_json(),
        "completion_reason": completion_reason,
    }


def seal_run(
    handle: FormalRootHandle,
    lease: RunLease,
    validity: RunValidity,
    completion_reason: str,
) -> PublishedFormalEntry:
    if not isinstance(validity, RunValidity):
        raise _formal_error(
            "invalid_run_validity",
            "validity must be RunValidity",
        )
    if (
        not isinstance(completion_reason, str)
        or _COMPLETION_REASON_PATTERN.fullmatch(completion_reason) is None
    ):
        raise _formal_error(
            "invalid_completion_reason",
            "completion_reason is not normalized",
        )
    with _exclusive_handle(handle):
        _require_unsealed(handle)
        _verify_suite_locked(handle)
        selected_lease = _require_active_lease(handle, lease)
        expected_names = {
            selected_lease._reservation_entry.name,
            *(
                entry.name
                for entry in selected_lease._artifact_entries.values()
            ),
        }
        if _run_prefix_names(handle, selected_lease._run_key) != expected_names:
            raise _formal_error(
                "run_artifact_set_mismatch",
                "Run root names do not match the active publication ledger",
            )
        _verify_published_entry(handle, selected_lease._reservation_entry)
        for entry in selected_lease._artifact_entries.values():
            _verify_published_entry(handle, entry)
        manifest = handle._manifest
        assert manifest is not None
        intent = _PublicationIntent(
            role="run_index",
            generation=selected_lease._generation,
            run_id=selected_lease._run_id,
            value=_run_index_payload(
                manifest,
                selected_lease,
                validity,
                completion_reason,
            ),
        )
        entry = _publish_direct_final_locked(handle, intent)
        selected_lease._revoked = True
        del handle._active_leases[selected_lease._run_key]
        return entry


def _parse_reservation_payload(
    value: object,
    manifest: SuiteManifest,
    run_key: str,
) -> tuple[str, RunReservation]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_run_reservation",
            "reservation payload must be an object",
        )
    _require_exact_keys(
        value,
        _RESERVATION_PAYLOAD_FIELDS,
        "reservation payload",
    )
    run_id = _require_identifier(value["run_id"], "reservation.run_id")
    if (
        value["record_type"] != "run_reservation"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["suite_manifest_digest"] != manifest.digest
    ):
        raise _formal_error(
            "invalid_run_reservation",
            "reservation payload binding mismatch",
        )
    parsed = RunReservation.from_json(value["reservation"])  # type: ignore[arg-type]
    return run_id, parsed


def _parse_artifact_payload(
    value: object,
    manifest: SuiteManifest,
    run_key: str,
    artifact_key: str,
) -> tuple[str, str, object]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_run_artifact",
            "Artifact payload must be an object",
        )
    _require_exact_keys(value, _ARTIFACT_PAYLOAD_FIELDS, "Artifact payload")
    run_id = _require_identifier(value["run_id"], "Artifact.run_id")
    artifact_id = _require_identifier(
        value["artifact_id"],
        "Artifact.artifact_id",
    )
    artifact_role = value["artifact_role"]
    if artifact_role not in _ARTIFACT_ROLES:
        raise _formal_error(
            "invalid_artifact_role",
            "stored Artifact role is invalid",
        )
    if (
        value["record_type"] != "run_artifact"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["artifact_key"] != artifact_key
        or _identifier_key(artifact_id) != artifact_key
        or value["suite_manifest_digest"] != manifest.digest
    ):
        raise _formal_error(
            "invalid_run_artifact",
            "Artifact payload binding mismatch",
        )
    artifact_value = value["value"]
    if artifact_role == "crosswalk_decision":
        artifact_value = _validate_crosswalk_decision(artifact_value)
    return run_id, artifact_role, artifact_value


def _parse_run_index_payload(
    value: object,
    manifest: SuiteManifest,
    run_key: str,
) -> tuple[str, dict[str, object], tuple[dict[str, object], ...]]:
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_run_index",
            "run index must be an object",
        )
    _require_exact_keys(value, _RUN_INDEX_FIELDS, "run index")
    run_id = _require_identifier(value["run_id"], "run index run_id")
    if (
        value["record_type"] != "run_index"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["suite_manifest_digest"] != manifest.digest
    ):
        raise _formal_error(
            "invalid_run_index",
            "run index binding mismatch",
        )
    reservation_ref = _parse_entry_reference(
        value["reservation"],
        "run index reservation",
    )
    artifacts_value = value["artifacts"]
    if not isinstance(artifacts_value, list):
        raise _formal_error(
            "invalid_run_index",
            "run index artifacts must be a list",
        )
    artifact_refs = tuple(
        _parse_entry_reference(item, "run index Artifact")
        for item in artifacts_value
    )
    if [item["name"] for item in artifact_refs] != sorted(
        item["name"] for item in artifact_refs
    ) or len({item["name"] for item in artifact_refs}) != len(artifact_refs):
        raise _formal_error(
            "invalid_run_index",
            "run index Artifact refs must be sorted and unique",
        )
    RunValidity.from_json(value["validity"])  # type: ignore[arg-type]
    reason = value["completion_reason"]
    if (
        not isinstance(reason, str)
        or _COMPLETION_REASON_PATTERN.fullmatch(reason) is None
    ):
        raise _formal_error(
            "invalid_run_index",
            "run index completion reason is invalid",
        )
    return run_id, reservation_ref, artifact_refs


def _reference_matches(
    reference: Mapping[str, object],
    entry: PublishedFormalEntry,
) -> bool:
    return dict(reference) == _entry_reference(entry)


def _analyze_closure_locked(
    handle: FormalRootHandle,
) -> _ClosureAnalysis:
    _verify_suite_locked(handle)
    manifest = handle._manifest
    suite_entry = handle._suite_entry
    assert manifest is not None and suite_entry is not None
    usage = _root_usage(handle)
    _enforce_root_limits(handle, usage)
    generation_name = _generation_index_name(manifest.generation)
    names = set(os.listdir(handle.root_fd))
    names.discard(_LOCK_NAME)
    names.discard(generation_name)
    expected_suite_name = _suite_name(manifest.generation)
    if expected_suite_name not in names:
        raise _formal_error(
            "invalid_suite_manifest",
            "Suite Manifest is absent from Closure",
        )

    entries: dict[str, PublishedFormalEntry] = {
        suite_entry.name: suite_entry
    }
    run_groups: dict[str, list[str]] = {}
    for name in sorted(names):
        role = _role_for_name(name)
        if role == "suite_manifest":
            if name != expected_suite_name:
                raise _formal_error(
                    "unknown_formal_name",
                    "Closure contains another Suite name",
                )
            continue
        if role == "generation_index":
            raise _formal_error(
                "generation_index_self_reference",
                "generation index cannot enter Closure",
            )
        match = (
            _RESERVATION_NAME_PATTERN.fullmatch(name)
            or _ARTIFACT_NAME_PATTERN.fullmatch(name)
            or _RUN_INDEX_NAME_PATTERN.fullmatch(name)
        )
        if match is None:
            raise _formal_error(
                "unknown_formal_name",
                f"unknown Closure name: {name}",
            )
        run_groups.setdefault(match.group(1), []).append(name)

    completed: dict[str, PublishedFormalEntry] = {}
    poisoned: dict[str, tuple[PublishedFormalEntry, ...]] = {}
    orphaned: list[PublishedFormalEntry] = []
    crosswalk_values: dict[str, tuple[str, Mapping[str, object]]] = {}

    for run_key, group_names in sorted(run_groups.items()):
        group_entries: dict[str, PublishedFormalEntry] = {}
        reservation_result: tuple[str, RunReservation] | None = None
        artifact_results: dict[
            str,
            tuple[PublishedFormalEntry, str, object],
        ] = {}
        run_index_result: tuple[
            PublishedFormalEntry,
            str,
            dict[str, object],
            tuple[dict[str, object], ...],
        ] | None = None
        parse_failed = False

        for name in sorted(group_names):
            role = _role_for_name(name)
            try:
                stable = _read_stable_entry(
                    handle,
                    name,
                    role,
                    parse_json=True,
                )
                value = stable.value
                entry = stable.published
                if role == "run_reservation":
                    reservation_result = _parse_reservation_payload(
                        value,
                        manifest,
                        run_key,
                    )
                elif role == "run_artifact":
                    match = _ARTIFACT_NAME_PATTERN.fullmatch(name)
                    assert match is not None
                    run_id, artifact_role, artifact_value = (
                        _parse_artifact_payload(
                            value,
                            manifest,
                            run_key,
                            match.group(2),
                        )
                    )
                    entry = PublishedFormalEntry(
                        name=entry.name,
                        digest=entry.digest,
                        size=entry.size,
                        role=artifact_role,
                        device=entry.device,
                        inode=entry.inode,
                    )
                    artifact_results[name] = (
                        entry,
                        run_id,
                        artifact_value,
                    )
                    if artifact_role == "crosswalk_decision":
                        assert isinstance(artifact_value, Mapping)
                        crosswalk_values[name] = (
                            run_id,
                            artifact_value,
                        )
                else:
                    run_id, reservation_ref, artifact_refs = (
                        _parse_run_index_payload(value, manifest, run_key)
                    )
                    run_index_result = (
                        entry,
                        run_id,
                        reservation_ref,
                        artifact_refs,
                    )
                group_entries[name] = entry
            except FormalGenerationError:
                stable = _read_stable_entry(
                    handle,
                    name,
                    role,
                    parse_json=False,
                )
                group_entries[name] = stable.published
                parse_failed = True

        entries.update(group_entries)
        run_id = reservation_result[0] if reservation_result is not None else None
        valid_completed = (
            not parse_failed
            and run_id is not None
            and run_index_result is not None
            and all(
                artifact_run_id == run_id
                for _, artifact_run_id, _ in artifact_results.values()
            )
        )
        if valid_completed:
            (
                index_entry,
                index_run_id,
                reservation_ref,
                artifact_refs,
            ) = run_index_result
            reservation_entry = group_entries.get(
                _reservation_name(run_id)
            )
            artifact_entries = {
                name: item[0]
                for name, item in artifact_results.items()
            }
            expected_group_names = {
                _reservation_name(run_id),
                _run_index_name(run_id),
                *artifact_entries,
            }
            valid_completed = (
                index_run_id == run_id
                and reservation_entry is not None
                and _reference_matches(reservation_ref, reservation_entry)
                and {
                    item["name"]: item
                    for item in artifact_refs
                }
                == {
                    name: _entry_reference(entry)
                    for name, entry in artifact_entries.items()
                }
                and set(group_names) == expected_group_names
            )
            if valid_completed:
                completed[run_id] = index_entry
        if not valid_completed:
            ordered_entries = tuple(
                group_entries[name]
                for name in sorted(group_entries)
            )
            if run_id is None:
                orphaned.extend(ordered_entries)
            else:
                poisoned[run_id] = ordered_entries

    return _ClosureAnalysis(
        entries=entries,
        completed_run_indices=completed,
        poisoned_runs=poisoned,
        orphaned_entries=tuple(sorted(orphaned, key=lambda item: item.name)),
        crosswalk_values=crosswalk_values,
    )


def _validate_replacement_graph(
    replacements: tuple[tuple[str, str], ...],
) -> None:
    edges = dict(replacements)
    for start in edges:
        seen: set[str] = set()
        current = start
        while current in edges:
            if current in seen:
                raise _formal_error(
                    "invalid_closure_plan",
                    "replacement graph contains a cycle",
                )
            seen.add(current)
            current = edges[current]


def _validate_closure_plan(
    handle: FormalRootHandle,
    plan: GenerationClosurePlan,
    analysis: _ClosureAnalysis,
) -> None:
    completed_ids = set(analysis.completed_run_indices)
    included = set(plan.included_run_ids)
    excluded = set(plan.excluded_run_ids)
    if included | excluded != completed_ids:
        raise _formal_error(
            "invalid_closure_plan",
            "included/excluded Run IDs must exactly cover completed Runs",
        )
    if (included | excluded) & set(analysis.poisoned_runs):
        raise _formal_error(
            "invalid_closure_plan",
            "poisoned Runs cannot be completed or excluded",
        )
    actual_entries = analysis.entries
    declared_crosswalk_names: set[str] = set()
    decisions_by_run: dict[str, Mapping[str, object]] = {}
    for declared in plan.crosswalk_decision_entries:
        actual = actual_entries.get(declared.name)
        if (
            actual is None
            or actual.role != "crosswalk_decision"
            or actual != declared
            or declared.name in declared_crosswalk_names
        ):
            raise _formal_error(
                "invalid_closure_plan",
                "Crosswalk decision entry no longer matches root state",
            )
        declared_crosswalk_names.add(declared.name)
        binding = analysis.crosswalk_values.get(declared.name)
        if binding is None:
            raise _formal_error(
                "invalid_closure_plan",
                "Crosswalk decision payload is unavailable",
            )
        run_id, decision = binding
        if run_id in decisions_by_run:
            raise _formal_error(
                "invalid_closure_plan",
                "one Run cannot contribute multiple Crosswalk decisions",
            )
        decisions_by_run[run_id] = decision
    if not excluded <= set(decisions_by_run):
        raise _formal_error(
            "invalid_closure_plan",
            "excluded Runs lack Crosswalk binding",
        )
    if any(
        decisions_by_run[run_id]["outcome_inclusion"] != "excluded"
        for run_id in excluded
    ):
        raise _formal_error(
            "invalid_closure_plan",
            "excluded Run has a non-excluded Crosswalk decision",
        )
    existing = (
        completed_ids
        | set(analysis.poisoned_runs)
    )
    for source, target in plan.replacements:
        if (
            source in included
            or source not in existing
            or target not in existing
            or source not in decisions_by_run
            or target not in decisions_by_run
            or decisions_by_run[source]["replacement_allowed"] is not True
        ):
            raise _formal_error(
                "invalid_closure_plan",
                "replacement lacks valid existing Run/Crosswalk bindings",
            )
    _validate_replacement_graph(plan.replacements)


def _generation_index_payload(
    manifest: SuiteManifest,
    plan: GenerationClosurePlan,
    analysis: _ClosureAnalysis,
) -> dict[str, object]:
    closure_entries = [
        _entry_reference(entry)
        for entry in sorted(
            analysis.entries.values(),
            key=lambda item: item.name,
        )
    ]
    return {
        "record_type": "generation_index",
        "generation": manifest.generation,
        "generation_key": _identifier_key(manifest.generation),
        "suite_manifest_digest": manifest.digest,
        "formal_namespace_limits": (
            manifest.formal_namespace_limits.to_json()
        ),
        "included_run_ids": list(plan.included_run_ids),
        "excluded_run_ids": list(plan.excluded_run_ids),
        "completed_run_indices": [
            _entry_reference(entry)
            for entry in sorted(
                analysis.completed_run_indices.values(),
                key=lambda item: item.name,
            )
        ],
        "poisoned_runs": [
            {
                "run_id": run_id,
                "run_key": _identifier_key(run_id),
                "entries": [
                    _entry_reference(entry)
                    for entry in analysis.poisoned_runs[run_id]
                ],
            }
            for run_id in sorted(analysis.poisoned_runs)
        ],
        "orphaned_poisoned_entries": [
            _entry_reference(entry)
            for entry in analysis.orphaned_entries
        ],
        "crosswalk_decision_entries": [
            _entry_reference(entry)
            for entry in sorted(
                plan.crosswalk_decision_entries,
                key=lambda item: item.name,
            )
        ],
        "replacements": [
            {
                "source_run_id": source,
                "replacement_run_id": target,
            }
            for source, target in plan.replacements
        ],
        "closure_entries": closure_entries,
        "closure_names": [
            item["name"]
            for item in closure_entries
        ],
    }


def seal_generation_index(
    handle: FormalRootHandle,
    closure_plan: GenerationClosurePlan,
) -> PublishedFormalEntry:
    if not isinstance(closure_plan, GenerationClosurePlan):
        raise _formal_error(
            "invalid_closure_plan",
            "closure_plan must be a GenerationClosurePlan",
        )
    with _exclusive_handle(handle):
        _require_unsealed(handle)
        _verify_suite_locked(handle)
        analysis = _analyze_closure_locked(handle)
        _validate_closure_plan(handle, closure_plan, analysis)
        manifest = handle._manifest
        assert manifest is not None
        intent = _PublicationIntent(
            role="generation_index",
            generation=manifest.generation,
            value=_generation_index_payload(
                manifest,
                closure_plan,
                analysis,
            ),
        )
        entry = _publish_direct_final_locked(handle, intent)
        handle._generation_sealed = True
        for lease in handle._active_leases.values():
            lease._revoked = True
        handle._active_leases.clear()
        return entry


def _sorted_unique_identifiers(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise _formal_error("invalid_generation_index", f"{label} must be a list")
    identifiers = tuple(
        _require_identifier(item, label)
        for item in value
    )
    if identifiers != tuple(sorted(set(identifiers))):
        raise _formal_error(
            "invalid_generation_index",
            f"{label} must be sorted and unique",
        )
    return identifiers


def _parse_reference_list(
    value: object,
    label: str,
) -> tuple[dict[str, object], ...]:
    if not isinstance(value, list):
        raise _formal_error("invalid_generation_index", f"{label} must be a list")
    references = tuple(
        _parse_entry_reference(item, label)
        for item in value
    )
    names = tuple(item["name"] for item in references)
    if names != tuple(sorted(set(names))):
        raise _formal_error(
            "invalid_generation_index",
            f"{label} must be sorted and unique",
        )
    return references


def _validate_generation_index_payload(
    handle: FormalRootHandle,
    value: object,
    analysis: _ClosureAnalysis,
) -> None:
    manifest = handle._manifest
    assert manifest is not None
    if not isinstance(value, Mapping):
        raise _formal_error(
            "invalid_generation_index",
            "generation index must be an object",
        )
    _require_exact_keys(value, _GENERATION_INDEX_FIELDS, "generation index")
    if (
        value["record_type"] != "generation_index"
        or value["generation"] != manifest.generation
        or value["generation_key"] != _identifier_key(manifest.generation)
        or value["suite_manifest_digest"] != manifest.digest
        or value["formal_namespace_limits"]
        != manifest.formal_namespace_limits.to_json()
    ):
        raise _formal_error(
            "invalid_generation_index",
            "generation index Suite binding mismatch",
        )
    included = _sorted_unique_identifiers(
        value["included_run_ids"],
        "included_run_ids",
    )
    excluded = _sorted_unique_identifiers(
        value["excluded_run_ids"],
        "excluded_run_ids",
    )
    if set(included) & set(excluded):
        raise _formal_error(
            "invalid_generation_index",
            "included and excluded Runs overlap",
        )
    completed_refs = _parse_reference_list(
        value["completed_run_indices"],
        "completed_run_indices",
    )
    expected_completed = tuple(
        _entry_reference(entry)
        for entry in sorted(
            analysis.completed_run_indices.values(),
            key=lambda item: item.name,
        )
    )
    if completed_refs != expected_completed:
        raise _formal_error(
            "invalid_generation_index",
            "completed Run index relation mismatch",
        )
    if set(included) | set(excluded) != set(analysis.completed_run_indices):
        raise _formal_error(
            "invalid_generation_index",
            "Run coverage relation mismatch",
        )

    poisoned_value = value["poisoned_runs"]
    if not isinstance(poisoned_value, list):
        raise _formal_error(
            "invalid_generation_index",
            "poisoned_runs must be a list",
        )
    expected_poisoned = [
        {
            "run_id": run_id,
            "run_key": _identifier_key(run_id),
            "entries": [
                _entry_reference(entry)
                for entry in analysis.poisoned_runs[run_id]
            ],
        }
        for run_id in sorted(analysis.poisoned_runs)
    ]
    for item in poisoned_value:
        if not isinstance(item, Mapping):
            raise _formal_error(
                "invalid_generation_index",
                "poisoned Run must be an object",
            )
        _require_exact_keys(item, _POISONED_RUN_FIELDS, "poisoned Run")
    if poisoned_value != expected_poisoned:
        raise _formal_error(
            "invalid_generation_index",
            "poisoned Run relation mismatch",
        )
    orphaned_refs = _parse_reference_list(
        value["orphaned_poisoned_entries"],
        "orphaned_poisoned_entries",
    )
    expected_orphaned = tuple(
        _entry_reference(entry)
        for entry in analysis.orphaned_entries
    )
    if orphaned_refs != expected_orphaned:
        raise _formal_error(
            "invalid_generation_index",
            "orphaned poisoned relation mismatch",
        )
    crosswalk_refs = _parse_reference_list(
        value["crosswalk_decision_entries"],
        "crosswalk_decision_entries",
    )
    if any(item["role"] != "crosswalk_decision" for item in crosswalk_refs):
        raise _formal_error(
            "invalid_generation_index",
            "Crosswalk relation has a non-Crosswalk role",
        )
    crosswalk_entries: list[PublishedFormalEntry] = []
    for reference in crosswalk_refs:
        actual = analysis.entries.get(reference["name"])  # type: ignore[arg-type]
        if (
            actual is None
            or actual.role != "crosswalk_decision"
            or not _reference_matches(reference, actual)
        ):
            raise _formal_error(
                "invalid_generation_index",
                "Crosswalk relation does not match Closure state",
            )
        crosswalk_entries.append(actual)
    replacements_value = value["replacements"]
    if not isinstance(replacements_value, list):
        raise _formal_error(
            "invalid_generation_index",
            "replacements must be a list",
        )
    replacements: list[tuple[str, str]] = []
    for item in replacements_value:
        if not isinstance(item, Mapping):
            raise _formal_error(
                "invalid_generation_index",
                "replacement must be an object",
            )
        _require_exact_keys(item, _REPLACEMENT_FIELDS, "replacement")
        replacements.append(
            (
                _require_identifier(
                    item["source_run_id"],
                    "replacement source",
                ),
                _require_identifier(
                    item["replacement_run_id"],
                    "replacement target",
                ),
            )
        )
    if tuple(replacements) != tuple(sorted(set(replacements))):
        raise _formal_error(
            "invalid_generation_index",
            "replacement relation is not sorted and unique",
        )
    _validate_replacement_graph(tuple(replacements))
    recovered_plan = GenerationClosurePlan(
        included_run_ids=included,
        excluded_run_ids=excluded,
        crosswalk_decision_entries=tuple(crosswalk_entries),
        replacements=tuple(replacements),
    )
    _validate_closure_plan(handle, recovered_plan, analysis)

    closure_refs = _parse_reference_list(
        value["closure_entries"],
        "closure_entries",
    )
    closure_names_value = value["closure_names"]
    if not isinstance(closure_names_value, list) or any(
        not isinstance(name, str)
        for name in closure_names_value
    ):
        raise _formal_error(
            "invalid_generation_index",
            "closure_names must be a string list",
        )
    closure_names = tuple(closure_names_value)
    generation_name = _generation_index_name(manifest.generation)
    if (
        closure_names != tuple(sorted(set(closure_names)))
        or _LOCK_NAME in closure_names
        or generation_name in closure_names
        or closure_names != tuple(item["name"] for item in closure_refs)
    ):
        raise _formal_error(
            "invalid_generation_index",
            "Closure names are missing, extra, or self-referential",
        )
    expected_closure = tuple(
        _entry_reference(entry)
        for entry in sorted(
            analysis.entries.values(),
            key=lambda item: item.name,
        )
    )
    if closure_refs != expected_closure:
        raise _formal_error(
            "invalid_generation_index",
            "Closure entry relation mismatch",
        )
    actual_names = set(os.listdir(handle.root_fd))
    if actual_names != {
        _LOCK_NAME,
        generation_name,
        *closure_names,
    }:
        raise _formal_error(
            "invalid_generation_index",
            "actual root names do not equal frozen Closure",
        )


def _recover_state_locked(
    handle: FormalRootHandle,
    expected_generation: str,
    expected_suite_digest: str,
) -> None:
    usage = _root_usage(handle)
    _enforce_root_limits(handle, usage)
    names = set(os.listdir(handle.root_fd))
    suite_filename = _suite_name(expected_generation)
    generation_filename = _generation_index_name(expected_generation)
    foreign_suites = {
        name
        for name in names
        if _SUITE_NAME_PATTERN.fullmatch(name) and name != suite_filename
    }
    foreign_generation_indices = {
        name
        for name in names
        if _GENERATION_INDEX_NAME_PATTERN.fullmatch(name)
        and name != generation_filename
    }
    if foreign_suites or foreign_generation_indices:
        raise _formal_error(
            "unknown_formal_name",
            "campaign contains a foreign Suite or generation index name",
        )
    if suite_filename not in names:
        raise _formal_error(
            "invalid_suite_manifest",
            "expected Suite Manifest is missing",
        )
    suite_stable = _read_stable_entry(
        handle,
        suite_filename,
        "suite_manifest",
        parse_json=True,
    )
    try:
        manifest = SuiteManifest.from_json(suite_stable.value)  # type: ignore[arg-type]
    except FormalGenerationError as error:
        raise _formal_error(
            "invalid_suite_manifest",
            "published Suite Manifest is partial or invalid",
        ) from error
    if (
        manifest.generation != expected_generation
        or manifest.digest != expected_suite_digest
    ):
        raise _formal_error(
            "suite_manifest_mismatch",
            "recovered Suite does not match expected generation/digest",
        )
    handle._manifest = manifest
    handle._suite_entry = suite_stable.published
    if generation_filename in names:
        generation_stable = _read_stable_entry(
            handle,
            generation_filename,
            "generation_index",
            parse_json=True,
        )
        analysis = _analyze_closure_locked(handle)
        _validate_generation_index_payload(
            handle,
            generation_stable.value,
            analysis,
        )
        handle._generation_sealed = True


def recover_formal_root(
    report_path: Path,
    expected_generation: str,
    expected_suite_digest: str,
) -> FormalRootHandle:
    """Open a campaign, verify its Suite/Closure and start with no RunLease."""

    if not isinstance(report_path, Path):
        raise _formal_error(
            "invalid_formal_root",
            "report_path must be a Path",
        )
    selected_generation = _require_generation(expected_generation)
    selected_digest = _require_digest(
        expected_suite_digest,
        "expected_suite_digest",
    )
    root_fd: int | None = None
    lock_fd: int | None = None
    handle: FormalRootHandle | None = None
    try:
        root_fd, root_identity, owner_uid = _open_bound_root(report_path)
        lock_fd, lock_identity = _open_bound_lock(
            root_fd,
            owner_uid,
            create=False,
        )
        name_max = _validated_name_max(root_fd)
        handle = FormalRootHandle(
            root_fd=root_fd,
            lock_fd=lock_fd,
            root_identity=root_identity,
            lock_identity=lock_identity,
            report_path=report_path,
            owner_uid=owner_uid,
            name_max=name_max,
            process_mutex=_shared_process_mutex(root_identity),
        )
        root_fd = None
        lock_fd = None
        with _exclusive_handle(handle):
            _recover_state_locked(
                handle,
                selected_generation,
                selected_digest,
            )
        return handle
    except Exception:
        if handle is not None:
            handle.close()
        raise
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
        if root_fd is not None:
            os.close(root_fd)
