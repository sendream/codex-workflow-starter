"""Closed Egress Receipt v2 validation and total state derivation.

The receipt is host evidence, not authorization and not a Provider-success
claim.  Structural validation is deliberately completed before counters are
interpreted so malformed evidence can never be promoted to a stronger state.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .generation_contract import E3_SOL_HIGH_GENERATION
from .external_execution_lock import E4_GENERATION


class EgressReceiptError(ValueError):
    """The attempt binding or Receipt v2 contract is invalid."""


EGRESS_RECEIPT_RECORD_TYPE = "stage_d_egress_guard_receipt_v2"
EGRESS_RECEIPT_V3_RECORD_TYPE = "stage_d_egress_guard_receipt_v3"
EGRESS_RECEIPT_GUARD_ID = "stage-d-chatgpt-egress-guard-v2"

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_STATUSES = frozenset(
    {
        "positive",
        "policy_denied",
        "guard_rejected",
        "upstream_failure",
        "no_connection",
        "mixed",
        "invalid",
    }
)
_FIELDS = frozenset(
    {
        "record_type",
        "guard_id",
        "guard_instance_id",
        "experiment_generation",
        "authorization_id",
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "boundary_digest",
        "auth_route_contract_digest",
        "policy_digest",
        "state",
        "limits",
        "counters",
        "self_digest",
    }
)
_FIELDS_V3 = _FIELDS | frozenset(
    {
        "schema_version",
        "authorization_phase",
        "trial_id_digest",
        "call_index",
        "schedule_digest",
        "ledger_attempt_ordinal",
        "evidence_root_digest",
        "reserved_generation_phase_ledger_digest",
    }
)
RECEIPT_LIMIT_FIELDS = frozenset(
    {
        "max_connections",
        "max_concurrent_connections",
        "max_bytes_per_connection",
        "max_total_bytes",
        "max_connection_seconds",
        "shutdown_grace_seconds",
    }
)
RECEIPT_COUNTER_FIELDS = frozenset(
    {
        "connections_admitted",
        "connections_completed",
        "active_connections",
        "peak_active_connections",
        "connections_rejected",
        "total_connection_rejections",
        "concurrency_rejections",
        "total_byte_rejections",
        "shutdown_rejections",
        "requests_denied",
        "tunnels_established",
        "upstream_failures",
        "bytes_client_to_upstream",
        "bytes_upstream_to_client",
        "bytes_total",
        "max_connection_bytes",
        "per_connection_byte_terminations",
        "total_byte_terminations",
        "connection_duration_terminations",
        "shutdown_terminations",
        "workers_alive",
    }
)
_REJECTION_FIELDS = (
    "total_connection_rejections",
    "concurrency_rejections",
    "total_byte_rejections",
    "shutdown_rejections",
)
_TERMINATION_FIELDS = (
    "per_connection_byte_terminations",
    "total_byte_terminations",
    "connection_duration_terminations",
    "shutdown_terminations",
)


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _has_exact_fields(
    value: Mapping[object, object], fields: frozenset[str]
) -> bool:
    return all(type(key) is str for key in value) and set(value) == fields


@dataclass(frozen=True, slots=True)
class EgressAttemptBinding:
    experiment_generation: str
    authorization_id: str
    authorization_scope_digest: str
    single_use_nonce_digest: str
    boundary_digest: str
    auth_route_contract_digest: str

    def __post_init__(self) -> None:
        if (
            type(self.experiment_generation) is not str
            or self.experiment_generation != E3_SOL_HIGH_GENERATION
        ):
            raise EgressReceiptError("attempt binding experiment generation is invalid")
        if type(self.authorization_id) is not str or not self.authorization_id:
            raise EgressReceiptError("attempt binding authorization id is invalid")
        for name in (
            "authorization_scope_digest",
            "single_use_nonce_digest",
            "boundary_digest",
            "auth_route_contract_digest",
        ):
            if not _is_digest(getattr(self, name)):
                raise EgressReceiptError(f"attempt binding {name.replace('_', ' ')} is invalid")


@dataclass(frozen=True, slots=True)
class EgressReceiptValidation:
    status: str
    self_digest: str
    artifact_file_digest: str | None

    def __post_init__(self) -> None:
        if type(self.status) is not str or self.status not in _STATUSES:
            raise EgressReceiptError("receipt validation status is invalid")
        if not _is_digest(self.self_digest):
            raise EgressReceiptError("receipt validation self digest is invalid")
        if self.artifact_file_digest is not None and not _is_digest(
            self.artifact_file_digest
        ):
            raise EgressReceiptError("receipt validation artifact digest is invalid")


@dataclass(frozen=True, slots=True)
class EgressAttemptBindingV3:
    experiment_generation: str
    authorization_id: str
    authorization_scope_digest: str
    single_use_nonce_digest: str
    boundary_digest: str
    auth_route_contract_digest: str
    authorization_phase: str
    trial_id_digest: str
    call_index: int
    schedule_digest: str
    ledger_attempt_ordinal: int
    evidence_root_digest: str
    reserved_generation_phase_ledger_digest: str

    def __post_init__(self) -> None:
        if (
            type(self.experiment_generation) is not str
            or self.experiment_generation != E4_GENERATION
        ):
            raise EgressReceiptError("Receipt v3 experiment generation is invalid")
        if type(self.authorization_id) is not str or not self.authorization_id:
            raise EgressReceiptError("Receipt v3 authorization id is invalid")
        if (
            type(self.authorization_phase) is not str
            or self.authorization_phase not in {"canary", "screen"}
        ):
            raise EgressReceiptError("Receipt v3 authorization phase is invalid")
        if type(self.call_index) is not int or self.call_index < 1:
            raise EgressReceiptError("Receipt v3 call index is invalid")
        if type(self.ledger_attempt_ordinal) is not int or self.ledger_attempt_ordinal < 1:
            raise EgressReceiptError("Receipt v3 ledger attempt ordinal is invalid")
        for name in (
            "authorization_scope_digest",
            "single_use_nonce_digest",
            "boundary_digest",
            "auth_route_contract_digest",
            "trial_id_digest",
            "schedule_digest",
            "evidence_root_digest",
            "reserved_generation_phase_ledger_digest",
        ):
            if not _is_digest(getattr(self, name)):
                raise EgressReceiptError(f"Receipt v3 {name.replace('_', ' ')} is invalid")


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise EgressReceiptError("receipt is not canonical JSON") from error


def egress_receipt_self_digest(value: Mapping[str, object]) -> str:
    if type(value) is not dict:
        raise EgressReceiptError("receipt must be an exact object")
    body = value.copy()
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def open_safe_directory(root: Path) -> tuple[int, tuple[int, int]]:
    """Open an absolute directory by walking from a held root directory FD."""

    current_fd = -1
    try:
        if type(root) is not type(Path()) or not root.is_absolute():
            raise OSError
        parts = root.parts
        if not parts or parts[0] != "/" or any(
            part in {"", ".", ".."} for part in parts[1:]
        ):
            raise OSError
        current_fd = os.open(
            "/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        )
        for part in parts[1:]:
            next_fd = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=current_fd,
            )
            os.close(current_fd)
            current_fd = next_fd
        value = os.fstat(current_fd)
        if not stat.S_ISDIR(value.st_mode):
            raise OSError
        return current_fd, (value.st_dev, value.st_ino)
    except Exception:
        if current_fd >= 0:
            try:
                os.close(current_fd)
            except OSError:
                pass
        raise EgressReceiptError("safe directory open failed") from None


def persist_egress_receipt_v2(
    root: Path, receipt: Mapping[str, object]
) -> tuple[Path, str]:
    """Persist one canonical Receipt v2 through directory-relative syscalls."""

    root_fd = -1
    directory_fd = -1
    file_fd = -1
    temp_name: str | None = None
    published_inode: tuple[int, int] | None = None
    try:
        payload = _canonical(receipt)
        root_fd, _root_identity = open_safe_directory(root)
        try:
            os.mkdir("egress", 0o700, dir_fd=root_fd)
        except FileExistsError:
            pass
        directory_fd = os.open(
            "egress",
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        directory_stat = os.fstat(directory_fd)
        if (
            not stat.S_ISDIR(directory_stat.st_mode)
            or stat.S_IMODE(directory_stat.st_mode) != 0o700
        ):
            raise OSError
        final_name = "guard-receipt-v2.json"
        try:
            os.stat(final_name, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError

        token = secrets.token_hex(16)
        if re.fullmatch(r"[0-9a-f]{32}", token) is None:
            raise OSError
        temp_name = f"guard-receipt-v2.{token}.tmp"
        file_fd = os.open(
            temp_name,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW
            | os.O_CLOEXEC,
            0o600,
            dir_fd=directory_fd,
        )
        offset = 0
        view = memoryview(payload)
        while offset < len(view):
            try:
                written = os.write(file_fd, view[offset:])
            except InterruptedError:
                continue
            if type(written) is not int or written <= 0:
                raise OSError
            offset += written
        os.fsync(file_fd)
        file_stat = os.fstat(file_fd)
        if (
            not stat.S_ISREG(file_stat.st_mode)
            or stat.S_IMODE(file_stat.st_mode) != 0o600
            or file_stat.st_nlink != 1
            or file_stat.st_size != len(payload)
        ):
            raise OSError
        os.close(file_fd)
        file_fd = -1

        os.link(
            temp_name,
            final_name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
            follow_symlinks=False,
        )
        published_inode = (file_stat.st_dev, file_stat.st_ino)
        os.unlink(temp_name, dir_fd=directory_fd)
        temp_name = None
        final_stat = os.stat(
            final_name, dir_fd=directory_fd, follow_symlinks=False
        )
        if (
            not stat.S_ISREG(final_stat.st_mode)
            or final_stat.st_nlink != 1
            or (final_stat.st_dev, final_stat.st_ino)
            != (file_stat.st_dev, file_stat.st_ino)
        ):
            raise OSError
        os.fsync(directory_fd)
        committed_stat = os.stat(
            final_name, dir_fd=directory_fd, follow_symlinks=False
        )
        if (
            not stat.S_ISREG(committed_stat.st_mode)
            or committed_stat.st_nlink != 1
            or (committed_stat.st_dev, committed_stat.st_ino)
            != published_inode
        ):
            raise OSError
        published_inode = None
        return (
            root / "egress" / final_name,
            "sha256:" + hashlib.sha256(payload).hexdigest(),
        )
    except Exception:
        if published_inode is not None and directory_fd >= 0:
            try:
                candidate = os.stat(
                    "guard-receipt-v2.json",
                    dir_fd=directory_fd,
                    follow_symlinks=False,
                )
                if (candidate.st_dev, candidate.st_ino) == published_inode:
                    os.unlink("guard-receipt-v2.json", dir_fd=directory_fd)
            except OSError:
                pass
        if temp_name is not None and directory_fd >= 0:
            try:
                os.unlink(temp_name, dir_fd=directory_fd)
            except OSError:
                pass
        if directory_fd >= 0:
            try:
                os.fsync(directory_fd)
            except OSError:
                pass
        raise EgressReceiptError("receipt persistence failed") from None
    finally:
        for fd in (file_fd, directory_fd, root_fd):
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass


def persist_egress_receipt_v3(
    root: Path, receipt: Mapping[str, object]
) -> tuple[Path, str]:
    """Persist one canonical dormant Receipt v3 without replacing any leaf."""

    root_fd = directory_fd = file_fd = -1
    temp_name: str | None = None
    published_inode: tuple[int, int] | None = None
    final_name = "guard-receipt-v3.json"
    try:
        payload = _canonical(receipt)
        root_fd, _root_identity = open_safe_directory(root)
        root_stat = os.fstat(root_fd)
        if root_stat.st_uid != os.getuid() or stat.S_IMODE(root_stat.st_mode) & 0o077:
            raise OSError
        created_directory = False
        try:
            os.mkdir("egress", 0o700, dir_fd=root_fd)
            created_directory = True
        except FileExistsError:
            pass
        if created_directory:
            os.fsync(root_fd)
        directory_fd = os.open(
            "egress",
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        directory_stat = os.fstat(directory_fd)
        named_directory = os.stat("egress", dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISDIR(directory_stat.st_mode)
            or directory_stat.st_uid != os.getuid()
            or stat.S_IMODE(directory_stat.st_mode) != 0o700
            or (directory_stat.st_dev, directory_stat.st_ino)
            != (named_directory.st_dev, named_directory.st_ino)
        ):
            raise OSError
        try:
            os.stat(final_name, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError
        token = secrets.token_hex(16)
        if re.fullmatch(r"[0-9a-f]{32}", token) is None:
            raise OSError
        temp_name = f"guard-receipt-v3.{token}.tmp"
        file_fd = os.open(
            temp_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=directory_fd,
        )
        offset = 0
        while offset < len(payload):
            written = os.write(file_fd, payload[offset:])
            if type(written) is not int or written <= 0:
                raise OSError
            offset += written
        os.fsync(file_fd)
        file_stat = os.fstat(file_fd)
        if (
            not stat.S_ISREG(file_stat.st_mode)
            or file_stat.st_uid != os.getuid()
            or stat.S_IMODE(file_stat.st_mode) != 0o600
            or file_stat.st_nlink != 1
            or file_stat.st_size != len(payload)
        ):
            raise OSError
        os.close(file_fd)
        file_fd = -1
        os.link(
            temp_name,
            final_name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
            follow_symlinks=False,
        )
        published_inode = (file_stat.st_dev, file_stat.st_ino)
        os.unlink(temp_name, dir_fd=directory_fd)
        temp_name = None
        committed = os.stat(final_name, dir_fd=directory_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(committed.st_mode)
            or committed.st_nlink != 1
            or (committed.st_dev, committed.st_ino) != published_inode
        ):
            raise OSError
        os.fsync(directory_fd)
        published_inode = None
        return root / "egress" / final_name, "sha256:" + hashlib.sha256(payload).hexdigest()
    except Exception:
        if published_inode is not None and directory_fd >= 0:
            try:
                candidate = os.stat(final_name, dir_fd=directory_fd, follow_symlinks=False)
                if (candidate.st_dev, candidate.st_ino) == published_inode:
                    os.unlink(final_name, dir_fd=directory_fd)
            except OSError:
                pass
        if temp_name is not None and directory_fd >= 0:
            try:
                os.unlink(temp_name, dir_fd=directory_fd)
            except OSError:
                pass
        if directory_fd >= 0:
            try:
                os.fsync(directory_fd)
            except OSError:
                pass
        raise EgressReceiptError("Receipt v3 persistence failed") from None
    finally:
        for fd in (file_fd, directory_fd, root_fd):
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass


def _negative_categories(counters: dict[str, int]) -> set[str]:
    negative: set[str] = set()
    if counters["requests_denied"] > 0:
        negative.add("policy_denied")
    if counters["connections_rejected"] > 0 or any(
        counters[field] > 0 for field in _TERMINATION_FIELDS
    ):
        negative.add("guard_rejected")
    if counters["upstream_failures"] > 0:
        negative.add("upstream_failure")
    return negative


def _has_positive_tunnel_or_bytes(counters: dict[str, int]) -> bool:
    return any(
        counters[field] > 0
        for field in (
            "tunnels_established",
            "bytes_client_to_upstream",
            "bytes_upstream_to_client",
            "bytes_total",
            "max_connection_bytes",
        )
    )


def _strict_positive(counters: dict[str, int]) -> bool:
    return (
        counters["connections_admitted"] >= 1
        and counters["connections_completed"] == counters["connections_admitted"]
        and counters["tunnels_established"] >= 1
        and counters["bytes_total"] > 0
        and not _negative_categories(counters)
        and counters["active_connections"] == 0
        and counters["workers_alive"] == 0
    )


def derive_egress_receipt_status(counters: Mapping[str, int]) -> str:
    """Derive exactly one of the ordered seven Receipt v2 states."""

    if type(counters) is not dict or not _has_exact_fields(
        counters, RECEIPT_COUNTER_FIELDS
    ):
        return "invalid"
    snapshot = counters.copy()
    if any(type(value) is not int or value < 0 for value in snapshot.values()):
        return "invalid"
    negative = _negative_categories(snapshot)
    positive_activity = _has_positive_tunnel_or_bytes(snapshot)
    if len(negative) >= 2 or (positive_activity and negative):
        return "mixed"
    if negative == {"policy_denied"}:
        return "policy_denied"
    if negative == {"guard_rejected"}:
        return "guard_rejected"
    if negative == {"upstream_failure"}:
        return "upstream_failure"
    if _strict_positive(snapshot):
        return "positive"
    if all(value == 0 for value in snapshot.values()):
        return "no_connection"
    return "invalid"


def _snapshot_limits(value: object, *, expected: bool) -> dict[str, int]:
    prefix = "expected receipt" if expected else "receipt"
    if type(value) is not dict:
        raise EgressReceiptError(f"{prefix} limits must be an exact object")
    if not _has_exact_fields(value, RECEIPT_LIMIT_FIELDS):
        raise EgressReceiptError(f"{prefix} limits are not closed")
    snapshot = value.copy()
    if any(type(item) is not int or item < 1 for item in snapshot.values()):
        raise EgressReceiptError(f"{prefix} limit is invalid")
    if snapshot["max_concurrent_connections"] > snapshot["max_connections"]:
        raise EgressReceiptError(f"{prefix} concurrency limit is invalid")
    if snapshot["max_bytes_per_connection"] > snapshot["max_total_bytes"]:
        raise EgressReceiptError(f"{prefix} byte limits are invalid")
    return snapshot


def _snapshot_counters(value: object) -> dict[str, int]:
    if type(value) is not dict:
        raise EgressReceiptError("receipt counters must be an exact object")
    if not _has_exact_fields(value, RECEIPT_COUNTER_FIELDS):
        raise EgressReceiptError("receipt counters are not closed")
    snapshot = value.copy()
    if any(type(item) is not int or item < 0 for item in snapshot.values()):
        raise EgressReceiptError("receipt counter is invalid")
    return snapshot


def _validate_counter_conservation(
    counters: dict[str, int], limits: dict[str, int]
) -> None:
    if counters["connections_admitted"] > limits["max_connections"]:
        raise EgressReceiptError("receipt exceeded the connection limit")
    if (
        counters["connections_completed"] + counters["active_connections"]
        != counters["connections_admitted"]
    ):
        raise EgressReceiptError("receipt connection counters diverged")
    if counters["active_connections"] != 0 or counters["workers_alive"] != 0:
        raise EgressReceiptError("closed receipt still has live work")
    if (
        counters["peak_active_connections"] > limits["max_concurrent_connections"]
        or counters["peak_active_connections"] < counters["active_connections"]
        or counters["peak_active_connections"] > counters["connections_admitted"]
        or (
            counters["connections_admitted"] > 0
            and counters["peak_active_connections"] == 0
        )
    ):
        raise EgressReceiptError("receipt concurrency counters diverged")
    rejection_sum = sum(counters[field] for field in _REJECTION_FIELDS)
    if counters["connections_rejected"] != rejection_sum:
        raise EgressReceiptError("receipt rejection counters diverged")
    if counters["bytes_total"] != (
        counters["bytes_client_to_upstream"]
        + counters["bytes_upstream_to_client"]
    ):
        raise EgressReceiptError("receipt byte counters diverged")
    if counters["bytes_total"] > limits["max_total_bytes"]:
        raise EgressReceiptError("receipt exceeded the total byte limit")
    if (
        counters["max_connection_bytes"] > limits["max_bytes_per_connection"]
        or counters["max_connection_bytes"] > counters["bytes_total"]
    ):
        raise EgressReceiptError("receipt exceeded a connection byte limit")
    if counters["bytes_total"] > (
        counters["connections_admitted"] * counters["max_connection_bytes"]
    ):
        raise EgressReceiptError("receipt connection byte counters diverged")
    if sum(counters[field] for field in _TERMINATION_FIELDS) > counters[
        "connections_admitted"
    ]:
        raise EgressReceiptError("receipt termination counters diverged")
    if (
        counters["requests_denied"]
        + counters["tunnels_established"]
        + counters["upstream_failures"]
        > counters["connections_admitted"]
    ):
        raise EgressReceiptError("receipt outcome counters diverged")


def validate_egress_receipt_v2(
    value: Mapping[str, object],
    *,
    expected_binding: EgressAttemptBinding,
    expected_policy_digest: str,
    expected_limits: Mapping[str, int],
    artifact_bytes: bytes | None = None,
) -> EgressReceiptValidation:
    """Validate all structural facts before mechanically deriving status."""

    if type(expected_binding) is not EgressAttemptBinding:
        raise EgressReceiptError("expected attempt binding is invalid")
    if not _is_digest(expected_policy_digest):
        raise EgressReceiptError("expected policy digest is invalid")
    expected_limits_snapshot = _snapshot_limits(expected_limits, expected=True)
    if artifact_bytes is not None and type(artifact_bytes) is not bytes:
        raise EgressReceiptError("receipt artifact bytes are invalid")

    if type(value) is not dict:
        raise EgressReceiptError("receipt must be an exact object")
    snapshot = value.copy()
    if not _has_exact_fields(snapshot, _FIELDS):
        raise EgressReceiptError("receipt fields are not closed")
    if (
        type(snapshot["record_type"]) is not str
        or snapshot["record_type"] != EGRESS_RECEIPT_RECORD_TYPE
    ):
        raise EgressReceiptError("receipt record type is invalid")
    if (
        type(snapshot["guard_id"]) is not str
        or snapshot["guard_id"] != EGRESS_RECEIPT_GUARD_ID
    ):
        raise EgressReceiptError("receipt guard identity drifted")
    if not _is_digest(snapshot["guard_instance_id"]):
        raise EgressReceiptError("receipt guard instance id is invalid")

    binding_checks = (
        (
            "experiment_generation",
            expected_binding.experiment_generation,
            "receipt experiment generation drifted",
            False,
        ),
        (
            "authorization_id",
            expected_binding.authorization_id,
            "receipt authorization id drifted",
            False,
        ),
        (
            "authorization_scope_digest",
            expected_binding.authorization_scope_digest,
            "receipt authorization scope digest drifted",
            True,
        ),
        (
            "single_use_nonce_digest",
            expected_binding.single_use_nonce_digest,
            "receipt single-use nonce digest drifted",
            True,
        ),
        (
            "boundary_digest",
            expected_binding.boundary_digest,
            "receipt boundary digest drifted",
            True,
        ),
        (
            "auth_route_contract_digest",
            expected_binding.auth_route_contract_digest,
            "receipt Auth Route digest drifted",
            True,
        ),
    )
    for field, expected_value, error_message, digest_required in binding_checks:
        candidate = snapshot[field]
        if type(candidate) is not str or (digest_required and not _is_digest(candidate)):
            raise EgressReceiptError(error_message)
        if candidate != expected_value:
            raise EgressReceiptError(error_message)
    if not _is_digest(snapshot["policy_digest"]):
        raise EgressReceiptError("receipt policy digest is invalid")
    if snapshot["policy_digest"] != expected_policy_digest:
        raise EgressReceiptError("receipt policy digest drifted")
    if type(snapshot["state"]) is not str or snapshot["state"] != "closed":
        raise EgressReceiptError("receipt state is not closed")

    limits = _snapshot_limits(snapshot["limits"], expected=False)
    if limits != expected_limits_snapshot:
        raise EgressReceiptError("receipt limits drifted")
    counters = _snapshot_counters(snapshot["counters"])
    _validate_counter_conservation(counters, limits)

    if not _is_digest(snapshot["self_digest"]):
        raise EgressReceiptError("receipt self digest is invalid")
    if snapshot["self_digest"] != egress_receipt_self_digest(snapshot):
        raise EgressReceiptError("receipt self digest is invalid")

    artifact_file_digest: str | None = None
    if artifact_bytes is not None:
        if artifact_bytes != _canonical(snapshot):
            raise EgressReceiptError("receipt artifact bytes are invalid")
        artifact_file_digest = "sha256:" + hashlib.sha256(artifact_bytes).hexdigest()

    status = derive_egress_receipt_status(counters)
    return EgressReceiptValidation(
        status=status,
        self_digest=str(snapshot["self_digest"]),
        artifact_file_digest=artifact_file_digest,
    )


def validate_egress_receipt_v3(
    value: Mapping[str, object],
    *,
    expected_binding: EgressAttemptBindingV3,
    expected_policy_digest: str,
    expected_limits: Mapping[str, int],
    artifact_bytes: bytes | None = None,
) -> EgressReceiptValidation:
    """Parse dormant v3 evidence without admitting it to live execution."""

    if type(expected_binding) is not EgressAttemptBindingV3:
        raise EgressReceiptError("expected Receipt v3 binding is invalid")
    if not _is_digest(expected_policy_digest):
        raise EgressReceiptError("expected policy digest is invalid")
    expected_limits_snapshot = _snapshot_limits(expected_limits, expected=True)
    if artifact_bytes is not None and type(artifact_bytes) is not bytes:
        raise EgressReceiptError("receipt artifact bytes are invalid")
    if type(value) is not dict:
        raise EgressReceiptError("receipt must be an exact object")
    snapshot = value.copy()
    if not _has_exact_fields(snapshot, _FIELDS_V3):
        raise EgressReceiptError("Receipt v3 fields are not closed")
    if (
        type(snapshot["record_type"]) is not str
        or snapshot["record_type"] != EGRESS_RECEIPT_V3_RECORD_TYPE
    ):
        raise EgressReceiptError("Receipt v3 record type is invalid")
    if type(snapshot["schema_version"]) is not int or snapshot["schema_version"] != 3:
        raise EgressReceiptError("Receipt v3 schema version is invalid")
    if (
        type(snapshot["guard_id"]) is not str
        or snapshot["guard_id"] != EGRESS_RECEIPT_GUARD_ID
    ):
        raise EgressReceiptError("receipt guard identity drifted")
    if not _is_digest(snapshot["guard_instance_id"]):
        raise EgressReceiptError("receipt guard instance id is invalid")
    binding_checks = (
        ("experiment_generation", expected_binding.experiment_generation, False),
        ("authorization_id", expected_binding.authorization_id, False),
        ("authorization_scope_digest", expected_binding.authorization_scope_digest, True),
        ("single_use_nonce_digest", expected_binding.single_use_nonce_digest, True),
        ("boundary_digest", expected_binding.boundary_digest, True),
        ("auth_route_contract_digest", expected_binding.auth_route_contract_digest, True),
        ("authorization_phase", expected_binding.authorization_phase, False),
        ("trial_id_digest", expected_binding.trial_id_digest, True),
        ("call_index", expected_binding.call_index, False),
        ("schedule_digest", expected_binding.schedule_digest, True),
        ("ledger_attempt_ordinal", expected_binding.ledger_attempt_ordinal, False),
        ("evidence_root_digest", expected_binding.evidence_root_digest, True),
        (
            "reserved_generation_phase_ledger_digest",
            expected_binding.reserved_generation_phase_ledger_digest,
            True,
        ),
    )
    for field, expected, digest_required in binding_checks:
        candidate = snapshot[field]
        if (
            type(candidate) is not type(expected)
            or (digest_required and not _is_digest(candidate))
            or candidate != expected
        ):
            raise EgressReceiptError(f"Receipt v3 {field.replace('_', ' ')} drifted")
    if not _is_digest(snapshot["policy_digest"]) or snapshot["policy_digest"] != expected_policy_digest:
        raise EgressReceiptError("receipt policy digest drifted")
    if type(snapshot["state"]) is not str or snapshot["state"] != "closed":
        raise EgressReceiptError("receipt state is not closed")
    limits = _snapshot_limits(snapshot["limits"], expected=False)
    if limits != expected_limits_snapshot:
        raise EgressReceiptError("receipt limits drifted")
    counters = _snapshot_counters(snapshot["counters"])
    _validate_counter_conservation(counters, limits)
    if not _is_digest(snapshot["self_digest"]) or snapshot["self_digest"] != egress_receipt_self_digest(snapshot):
        raise EgressReceiptError("receipt self digest is invalid")
    artifact_file_digest: str | None = None
    if artifact_bytes is not None:
        if artifact_bytes != _canonical(snapshot):
            raise EgressReceiptError("receipt artifact bytes are invalid")
        artifact_file_digest = "sha256:" + hashlib.sha256(artifact_bytes).hexdigest()
    return EgressReceiptValidation(
        status=derive_egress_receipt_status(counters),
        self_digest=str(snapshot["self_digest"]),
        artifact_file_digest=artifact_file_digest,
    )


def validate_e4_egress_receipt_v3(**values: object) -> EgressReceiptValidation:
    """Validate the explicit e4 Receipt v3 candidate."""

    return validate_egress_receipt_v3(**values)


__all__ = [
    "EGRESS_RECEIPT_RECORD_TYPE",
    "EGRESS_RECEIPT_V3_RECORD_TYPE",
    "EgressAttemptBinding",
    "EgressAttemptBindingV3",
    "EgressReceiptError",
    "EgressReceiptValidation",
    "RECEIPT_COUNTER_FIELDS",
    "RECEIPT_LIMIT_FIELDS",
    "derive_egress_receipt_status",
    "egress_receipt_self_digest",
    "open_safe_directory",
    "persist_egress_receipt_v2",
    "persist_egress_receipt_v3",
    "validate_egress_receipt_v2",
    "validate_egress_receipt_v3",
    "validate_e4_egress_receipt_v3",
]
