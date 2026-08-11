"""Persistent dormant generation/phase execution ledger for Stage-D e4."""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Mapping

from .external_execution_lock import E4_GENERATION
from .generation_termination import authority_root
from .authority_deployment import E4PhasePermit


EXECUTION_LEDGER_RECORD_TYPE = "stage_d_generation_phase_execution_ledger_v1"
EXECUTION_LEDGER_HEAD_RECORD_TYPE = "stage_d_generation_phase_execution_ledger_head_v1"
SCREEN_MODEL_CALL_CAP = 40
GENERATION_MODEL_CALL_CAP = 41
SCREEN_ATTEMPT_RECORD_CAP = 80
_FIRST_E4_RESERVATION_CAPABILITY = object()


def _e4_first_reservation_failpoint(_label: str) -> None:
    """Private crash-test seam; production execution is a no-op."""


class _FixedE4FirstReservationAuthority:
    """Non-injectable adapter over the pinned production Authority operations."""

    def prepare_e4_first_reservation(self, **values: object) -> dict[str, object]:
        from .authority_deployment import _prepare_e4_first_reservation

        return _prepare_e4_first_reservation(**values)  # type: ignore[arg-type]

    def commit_e4_first_reservation(self, **values: object) -> dict[str, object]:
        from .authority_deployment import _commit_e4_first_reservation

        return _commit_e4_first_reservation(**values)  # type: ignore[arg-type]

    def verify_e4_first_reservation_history(self, request: dict[str, object]) -> dict[str, object]:
        from .authority_deployment import verify_e4_first_reservation_history

        return verify_e4_first_reservation_history(
            canonical_candidate=base64.b64decode(str(request["canonical_candidate"]), validate=True),
            canonical_envelope=base64.b64decode(str(request["canonical_envelope"]), validate=True),
            canonical_journal=base64.b64decode(str(request["canonical_journal"]), validate=True),
        )

_TERMINAL_OUTCOMES = frozenset(
    {
        "success",
        "validation_failure",
        "infrastructure_failure",
        "provider_failure",
        "crash_orphan_failure",
    }
)
_PRE_POPEN_FAILURES = frozenset({"validation_failure", "infrastructure_failure"})
_STARTED_FAILURES = frozenset(
    {"validation_failure", "infrastructure_failure", "provider_failure"}
)
_WORKER_LEASE_FIELDS = (
    "worker_session_digest",
    "worker_boot_digest",
    "worker_pid",
    "worker_start_ticks",
)
_RECOVERY_EPOCH_FIELDS = frozenset(
    {
        "recovery_epoch_digest",
        "worker_session_digest",
        "worker_boot_digest",
        "worker_pid",
        "worker_start_ticks",
    }
)

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,255}$")
_BOOT_ID = re.compile(rb"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\n?$")
_PROC_STAT_INTEGER = re.compile(rb"^-?[0-9]+$")
_PROC_STAT_POSITIVE_INTEGER = re.compile(rb"^[0-9]+$")
_PROC_STATES = frozenset(b"RSDZTtXxKWPI")
_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "authorization_phase",
        "phase_state",
        "schedule_slots",
        "schedule_digest",
        "permit_digest",
        "generation_call_count_before_phase",
        "attempt_record_count",
        "conservative_model_call_count",
        "generation_conservative_model_call_count",
        "next_attempt_ordinal",
        "attempts",
        "recovery_epochs",
        "dormant_only",
        "external_monotonic_head_digest",
        "revision",
        "previous_revision_digest",
        "self_digest",
    }
)
_HEAD_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "authorization_phase",
        "revision",
        "ledger_self_digest",
        "history_file_digest",
        "self_digest",
    }
)
_ATTEMPT_FIELDS = frozenset(
    {
        "attempt_ordinal",
        "slot_id",
        "permit_digest",
        "evidence_root_digest",
        "replacement_of",
        "state",
        "invocation_started",
        "popen_attempted",
        "outcome",
        "failure_stage",
        "proof_digest",
        "receipt_digest",
        "diagnostic_digest",
        "worker_session_digest",
        "worker_boot_digest",
        "worker_pid",
        "worker_start_ticks",
        "recovery_epoch",
    }
)


class ExecutionLedgerError(ValueError):
    """Ledger state is unsafe, inconsistent, exhausted, or closed."""


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _is_schedule_slot(value: object) -> bool:
    """Accept legacy IDs and Task 4's canonical slash-separated slot IDs."""

    if type(value) is not str or not 1 <= len(value) <= 512:
        return False
    parts = str.split(value, "/")
    return (
        "/".join(parts) == value
        and all(part not in {"", ".", ".."} for part in parts)
        and all(_IDENTIFIER.fullmatch(part) is not None for part in parts)
    )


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
        raise ExecutionLedgerError("execution ledger is not canonical JSON") from error


def _self_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def _head_self_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def _namespace(experiment_generation: str, authorization_phase: str) -> str:
    if experiment_generation != E4_GENERATION:
        raise ExecutionLedgerError("execution ledger generation is invalid")
    if authorization_phase not in {"canary", "screen"}:
        raise ExecutionLedgerError("execution ledger phase is invalid")
    digest = hashlib.sha256(
        f"{experiment_generation}\0{authorization_phase}".encode("utf-8")
    ).hexdigest()
    return digest


def _read_bounded_proc_file(fd: int, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        try:
            chunk = os.read(fd, min(4096, max_bytes + 1 - total))
        except InterruptedError:
            continue
        if not chunk:
            return b"".join(chunks)
        total += len(chunk)
        if total > max_bytes:
            raise OSError
        chunks.append(chunk)


def _read_boot_digest() -> str:
    fd = -1
    try:
        fd = os.open(
            "/proc/sys/kernel/random/boot_id",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        payload = _read_bounded_proc_file(fd, 64)
        if _BOOT_ID.fullmatch(payload) is None:
            raise OSError
        value = payload[:-1] if payload.endswith(b"\n") else payload
        return "sha256:" + hashlib.sha256(value).hexdigest()
    except OSError as error:
        raise ExecutionLedgerError("worker boot identity is unavailable") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _read_process_start_ticks(pid: int) -> int | None:
    fd = -1
    try:
        fd = os.open(
            f"/proc/{pid}/stat",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        payload = _read_bounded_proc_file(fd, 4096)
        if not payload.endswith(b"\n") or b"\n" in payload[:-1] or b"\r" in payload:
            raise OSError
        body = payload[:-1]
        prefix = f"{pid} (".encode("ascii")
        if not body.startswith(prefix):
            raise OSError
        end = body.rfind(b") ")
        if end < len(prefix):
            raise OSError
        fields = body[end + 2 :].split(b" ")
        if (
            len(fields) < 20
            or any(not field for field in fields)
            or len(fields[0]) != 1
            or fields[0][0] not in _PROC_STATES
            or any(_PROC_STAT_INTEGER.fullmatch(field) is None for field in fields[1:])
            or _PROC_STAT_POSITIVE_INTEGER.fullmatch(fields[19]) is None
        ):
            raise OSError
        start_ticks = int(fields[19])
        if start_ticks < 1:
            raise OSError
        return start_ticks
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise ExecutionLedgerError("worker process identity is unavailable") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _current_worker_lease() -> dict[str, object]:
    boot_digest = _read_boot_digest()
    pid = os.getpid()
    start_ticks = _read_process_start_ticks(pid)
    if start_ticks is None:
        raise ExecutionLedgerError("worker process identity is unavailable")
    session_digest = "sha256:" + hashlib.sha256(
        f"{boot_digest}\0{pid}\0{start_ticks}".encode("ascii")
    ).hexdigest()
    return {
        "worker_session_digest": session_digest,
        "worker_boot_digest": boot_digest,
        "worker_pid": pid,
        "worker_start_ticks": start_ticks,
    }


def _recovery_epoch_from_prior(
    state: Mapping[str, object], *, attempt_ordinal: int
) -> dict[str, object]:
    """Derive the sole recovery epoch from the committed selected state."""

    if (
        type(state) is not dict
        or type(attempt_ordinal) is not int
        or not 1 <= attempt_ordinal <= len(state.get("attempts", []))
        or not _is_digest(state.get("self_digest"))
    ):
        raise ExecutionLedgerError("recovery epoch predecessor is invalid")
    attempt = state["attempts"][attempt_ordinal - 1]
    if type(attempt) is not dict:
        raise ExecutionLedgerError("recovery epoch predecessor is invalid")
    worker_binding = {
        "attempt_ordinal": attempt_ordinal,
        "prior_selected_state_self_digest": state["self_digest"],
        "record_type": "stage_d_e4_recovery_worker_binding_v1",
        "schema_version": 1,
        "source_worker_boot_digest": attempt.get("worker_boot_digest"),
        "source_worker_pid": attempt.get("worker_pid"),
        "source_worker_session_digest": attempt.get("worker_session_digest"),
        "source_worker_start_ticks": attempt.get("worker_start_ticks"),
        "transition_kind": "recover_orphan_attempt",
    }
    if (
        not _is_digest(worker_binding["source_worker_boot_digest"])
        or not _is_digest(worker_binding["source_worker_session_digest"])
        or type(worker_binding["source_worker_pid"]) is not int
        or worker_binding["source_worker_pid"] < 1
        or type(worker_binding["source_worker_start_ticks"]) is not int
        or worker_binding["source_worker_start_ticks"] < 1
    ):
        raise ExecutionLedgerError("recovery epoch predecessor is invalid")
    epoch = {
        "worker_boot_digest": worker_binding["source_worker_boot_digest"],
        "worker_pid": worker_binding["source_worker_pid"],
        "worker_session_digest": "sha256:" + hashlib.sha256(
            _canonical(worker_binding)
        ).hexdigest(),
        "worker_start_ticks": worker_binding["source_worker_start_ticks"],
    }
    return {
        "recovery_epoch_digest": "sha256:" + hashlib.sha256(
            _canonical(epoch)
        ).hexdigest(),
        **epoch,
    }


def _validate_recovery_epoch(value: object) -> dict[str, object]:
    if type(value) is not dict or set(value) != _RECOVERY_EPOCH_FIELDS:
        raise ExecutionLedgerError("execution ledger recovery epoch is invalid")
    epoch = value.copy()
    if (
        not _is_digest(epoch["recovery_epoch_digest"])
        or not _is_digest(epoch["worker_session_digest"])
        or not _is_digest(epoch["worker_boot_digest"])
        or type(epoch["worker_pid"]) is not int
        or epoch["worker_pid"] < 1
        or type(epoch["worker_start_ticks"]) is not int
        or epoch["worker_start_ticks"] < 1
        or epoch["recovery_epoch_digest"] != "sha256:" + hashlib.sha256(
            _canonical({
                field: item
                for field, item in epoch.items()
                if field != "recovery_epoch_digest"
            })
        ).hexdigest()
    ):
        raise ExecutionLedgerError("execution ledger recovery epoch is invalid")
    return epoch


def _worker_may_be_active(attempt: Mapping[str, object]) -> bool:
    try:
        if attempt["worker_boot_digest"] != _read_boot_digest():
            return False
        start_ticks = _read_process_start_ticks(int(attempt["worker_pid"]))
    except ExecutionLedgerError:
        return True
    return start_ticks is not None and start_ticks == attempt["worker_start_ticks"]


def _worker_lease_matches(
    attempt: Mapping[str, object], worker_lease: Mapping[str, object]
) -> bool:
    return all(attempt[field] == worker_lease[field] for field in _WORKER_LEASE_FIELDS)


def _selected_root(root: Path | None) -> Path:
    return authority_root() / "execution-ledgers" if root is None else Path(root)


def _open_private_root(root: Path) -> int:
    if not root.is_absolute() or not hasattr(os, "O_NOFOLLOW"):
        raise ExecutionLedgerError("execution ledger root is unsafe")
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        info = os.fstat(fd)
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            raise OSError
        return fd
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        raise ExecutionLedgerError("execution ledger root is unsafe") from error


def _open_mutex(root_fd: int, name: str) -> int:
    try:
        fd = os.open(
            name,
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=root_fd,
        )
        held = os.fstat(fd)
        named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        fcntl.flock(fd, fcntl.LOCK_EX)
        locked = os.fstat(fd)
        locked_name = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (locked.st_dev, locked.st_ino) != (locked_name.st_dev, locked_name.st_ino):
            raise OSError
        return fd
    except OSError as error:
        try:
            os.close(fd)
        except (OSError, UnboundLocalError):
            pass
        raise ExecutionLedgerError("execution ledger mutex is unsafe") from error


def _validate_attempt(value: object, expected_ordinal: int) -> dict[str, object]:
    if type(value) is not dict or set(value) != _ATTEMPT_FIELDS:
        raise ExecutionLedgerError("execution ledger attempt is invalid")
    attempt = value.copy()
    if (
        attempt["attempt_ordinal"] != expected_ordinal
        or type(attempt["slot_id"]) is not str
        or not _is_schedule_slot(attempt["slot_id"])
        or not _is_digest(attempt["permit_digest"])
        or not _is_digest(attempt["evidence_root_digest"])
        or attempt["state"] not in {"reserved", "committed"}
        or attempt["invocation_started"] not in {None, False, True}
        or attempt["popen_attempted"] not in {None, False, True}
    ):
        raise ExecutionLedgerError("execution ledger attempt is invalid")
    replacement = attempt["replacement_of"]
    if replacement is not None and (type(replacement) is not int or replacement < 1 or replacement >= expected_ordinal):
        raise ExecutionLedgerError("execution ledger replacement is invalid")
    for field in ("proof_digest", "receipt_digest", "diagnostic_digest"):
        if attempt[field] is not None and not _is_digest(attempt[field]):
            raise ExecutionLedgerError("execution ledger attempt digest is invalid")
    for field in ("outcome", "failure_stage"):
        if attempt[field] is not None and (type(attempt[field]) is not str or not attempt[field]):
            raise ExecutionLedgerError("execution ledger attempt outcome is invalid")
    if (
        not _is_digest(attempt["worker_session_digest"])
        or not _is_digest(attempt["worker_boot_digest"])
        or type(attempt["worker_pid"]) is not int
        or attempt["worker_pid"] < 1
        or type(attempt["worker_start_ticks"]) is not int
        or attempt["worker_start_ticks"] < 1
        or (
            attempt["recovery_epoch"] is not None
            and not _is_digest(attempt["recovery_epoch"])
        )
    ):
        raise ExecutionLedgerError("execution ledger worker lease is invalid")
    if attempt["state"] == "reserved":
        if any(attempt[field] is not None for field in ("popen_attempted", "outcome", "failure_stage", "proof_digest", "receipt_digest", "diagnostic_digest", "recovery_epoch")):
            raise ExecutionLedgerError("reserved execution attempt contains terminal facts")
        if attempt["invocation_started"] not in {None, True}:
            raise ExecutionLedgerError("reserved execution attempt start fact is invalid")
    else:
        if type(attempt["invocation_started"]) is not bool or type(attempt["popen_attempted"]) is not bool:
            raise ExecutionLedgerError("committed execution attempt is incomplete")
        if attempt["outcome"] not in _TERMINAL_OUTCOMES or attempt["diagnostic_digest"] is None:
            raise ExecutionLedgerError("committed execution attempt is incomplete")
        if attempt["invocation_started"] is False:
            if (
                attempt["popen_attempted"] is not False
                or attempt["outcome"] not in _PRE_POPEN_FAILURES
                or attempt["failure_stage"] != "pre-popen"
                or not _is_digest(attempt["proof_digest"])
                or attempt["receipt_digest"] is not None
                or attempt["recovery_epoch"] is not None
            ):
                raise ExecutionLedgerError("committed pre-Popen failure is invalid")
        elif attempt["popen_attempted"] is not True:
            raise ExecutionLedgerError("committed started attempt is invalid")
        elif attempt["outcome"] == "success":
            if (
                attempt["failure_stage"] is not None
                or attempt["proof_digest"] is not None
                or not _is_digest(attempt["receipt_digest"])
                or attempt["recovery_epoch"] is not None
            ):
                raise ExecutionLedgerError("committed success is invalid")
        elif attempt["outcome"] == "crash_orphan_failure":
            if (
                attempt["failure_stage"] != "crash-orphan"
                or attempt["proof_digest"] is not None
                or attempt["receipt_digest"] is not None
                or attempt["recovery_epoch"] is None
            ):
                raise ExecutionLedgerError("committed orphan recovery is invalid")
        elif (
            attempt["outcome"] not in _STARTED_FAILURES
            or attempt["failure_stage"] is None
            or attempt["recovery_epoch"] is not None
        ):
            raise ExecutionLedgerError("committed started failure is invalid")
    return attempt


def _validate_state(value: object) -> dict[str, object]:
    if type(value) is not dict or set(value) != _FIELDS:
        raise ExecutionLedgerError("execution ledger fields are not closed")
    state = value.copy()
    dormant_anchor = (
        state["dormant_only"] is True
        and state["external_monotonic_head_digest"] is None
    )
    active_anchor = (
        state["dormant_only"] is False
        and type(state["external_monotonic_head_digest"]) is str
        and _DIGEST.fullmatch(state["external_monotonic_head_digest"]) is not None
    )
    if (
        state["record_type"] != EXECUTION_LEDGER_RECORD_TYPE
        or state["schema_version"] not in {1, 2}
        or state["experiment_generation"] != E4_GENERATION
        or state["authorization_phase"] not in {"canary", "screen"}
        or state["phase_state"] not in {"unopened", "open", "closed"}
        or not (dormant_anchor or active_anchor)
        or type(state["schedule_slots"]) is not list
        or not state["schedule_slots"]
        or len(set(state["schedule_slots"])) != len(state["schedule_slots"])
        or any(not _is_schedule_slot(slot) for slot in state["schedule_slots"])
        or not _is_digest(state["schedule_digest"])
        or not (
            _is_digest(state["permit_digest"])
            or (
                state["permit_digest"] is None
                and state["schema_version"] == 2
                and state["phase_state"] in {"unopened", "open"}
                and not state["attempts"]
            )
        )
        or type(state["generation_call_count_before_phase"]) is not int
        or state["generation_call_count_before_phase"]
        != (0 if state["authorization_phase"] == "canary" else 1)
        or type(state["revision"]) is not int
        or state["revision"] < 1
        or not _is_digest(state["self_digest"])
    ):
        raise ExecutionLedgerError("execution ledger is invalid")
    if type(state["recovery_epochs"]) is not list:
        raise ExecutionLedgerError("execution ledger recovery epochs are invalid")
    recovery_epochs = [_validate_recovery_epoch(epoch) for epoch in state["recovery_epochs"]]
    recovery_epoch_digests = [epoch["recovery_epoch_digest"] for epoch in recovery_epochs]
    if len(set(recovery_epoch_digests)) != len(recovery_epoch_digests):
        raise ExecutionLedgerError("execution ledger recovery epochs are invalid")
    state["recovery_epochs"] = recovery_epochs
    if state["revision"] == 1:
        if state["previous_revision_digest"] is not None:
            raise ExecutionLedgerError("execution ledger revision chain is invalid")
    elif not _is_digest(state["previous_revision_digest"]):
        raise ExecutionLedgerError("execution ledger revision chain is invalid")
    if state["self_digest"] != _self_digest(state):
        raise ExecutionLedgerError("execution ledger self digest is invalid")
    if type(state["attempts"]) is not list:
        raise ExecutionLedgerError("execution ledger attempts are invalid")
    attempts = [_validate_attempt(item, index) for index, item in enumerate(state["attempts"], 1)]
    if any(
        attempt["recovery_epoch"] is not None
        and attempt["recovery_epoch"] not in recovery_epoch_digests
        for attempt in attempts
    ):
        raise ExecutionLedgerError("execution ledger recovery binding is invalid")
    counted = sum(attempt["invocation_started"] is True for attempt in attempts)
    if (
        state["attempt_record_count"] != len(attempts)
        or state["conservative_model_call_count"] != counted
        or state["generation_conservative_model_call_count"]
        != state["generation_call_count_before_phase"] + counted
        or state["next_attempt_ordinal"] != len(attempts) + 1
    ):
        raise ExecutionLedgerError("execution ledger counters diverged")
    if counted > (1 if state["authorization_phase"] == "canary" else SCREEN_MODEL_CALL_CAP):
        raise ExecutionLedgerError("execution ledger phase call cap exceeded")
    if state["generation_conservative_model_call_count"] > GENERATION_MODEL_CALL_CAP:
        raise ExecutionLedgerError("execution ledger generation call cap exceeded")
    if state["authorization_phase"] == "screen" and len(attempts) > SCREEN_ATTEMPT_RECORD_CAP:
        raise ExecutionLedgerError("execution ledger attempt cap exceeded")
    seen_roots: set[str] = set()
    by_slot: dict[str, list[dict[str, object]]] = {}
    for attempt in attempts:
        if attempt["slot_id"] not in state["schedule_slots"] or attempt["permit_digest"] != state["permit_digest"]:
            raise ExecutionLedgerError("execution ledger attempt binding drifted")
        root_digest = str(attempt["evidence_root_digest"])
        if root_digest in seen_roots:
            raise ExecutionLedgerError("execution ledger evidence root was reused")
        seen_roots.add(root_digest)
        by_slot.setdefault(str(attempt["slot_id"]), []).append(attempt)
    for slot_attempts in by_slot.values():
        if (
            (state["authorization_phase"] == "canary" and len(slot_attempts) > 1)
            or len(slot_attempts) > 2
            or sum(item["replacement_of"] is not None for item in slot_attempts) > 1
        ):
            raise ExecutionLedgerError("execution ledger per-slot attempt cap exceeded")
    state["attempts"] = attempts
    return state


def _read_canonical_file(root_fd: int, name: str) -> tuple[object, bytes]:
    fd = -1
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=root_fd)
        held = os.fstat(fd)
        named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or held.st_size > 1_048_576
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        payload = os.read(fd, 1_048_577)
        after = os.fstat(fd)
        if len(payload) > 1_048_576 or (held.st_dev, held.st_ino, held.st_size) != (after.st_dev, after.st_ino, after.st_size):
            raise OSError
        decoded = json.loads(payload.decode("utf-8"))
        if _canonical(decoded) != payload:
            raise ExecutionLedgerError("execution ledger is not canonical JSON")
        return decoded, payload
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ExecutionLedgerError("execution ledger cannot be read safely") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _validate_head(value: object) -> dict[str, object]:
    if type(value) is not dict or set(value) != _HEAD_FIELDS:
        raise ExecutionLedgerError("execution ledger head is invalid")
    head = value.copy()
    if (
        head["record_type"] != EXECUTION_LEDGER_HEAD_RECORD_TYPE
        or head["schema_version"] != 1
        or head["experiment_generation"] != E4_GENERATION
        or head["authorization_phase"] not in {"canary", "screen"}
        or type(head["revision"]) is not int
        or head["revision"] < 1
        or not _is_digest(head["ledger_self_digest"])
        or not _is_digest(head["history_file_digest"])
        or not _is_digest(head["self_digest"])
        or head["self_digest"] != _head_self_digest(head)
    ):
        raise ExecutionLedgerError("execution ledger head is invalid")
    return head


def _artifact_names(name: str) -> tuple[str, str, re.Pattern[str]]:
    namespace = name.removesuffix(".json")
    return (
        f"{namespace}.head.json",
        namespace,
        re.compile(rf"^{re.escape(namespace)}\.revision-(\d{{20}})\.json$"),
    )


def _read_state(root_fd: int, name: str) -> dict[str, object]:
    head_name, _namespace_name, history_pattern = _artifact_names(name)
    decoded, _snapshot_payload = _read_canonical_file(root_fd, name)
    snapshot = _validate_state(decoded)
    head_decoded, _head_payload = _read_canonical_file(root_fd, head_name)
    head = _validate_head(head_decoded)
    history_entries: list[tuple[int, str]] = []
    for candidate in os.listdir(root_fd):
        match = history_pattern.fullmatch(candidate)
        if match is not None:
            history_entries.append((int(match.group(1)), candidate))
    history_entries.sort()
    expected_revisions = list(range(1, int(head["revision"]) + 1))
    if [revision for revision, _candidate in history_entries] != expected_revisions:
        raise ExecutionLedgerError("execution ledger history is not contiguous")
    previous_digest: str | None = None
    latest: dict[str, object] | None = None
    latest_payload = b""
    for revision, candidate in history_entries:
        history_decoded, history_payload = _read_canonical_file(root_fd, candidate)
        history = _validate_state(history_decoded)
        if (
            history["revision"] != revision
            or history["experiment_generation"] != snapshot["experiment_generation"]
            or history["authorization_phase"] != snapshot["authorization_phase"]
            or history["previous_revision_digest"] != previous_digest
        ):
            raise ExecutionLedgerError("execution ledger revision chain is invalid")
        previous_digest = str(history["self_digest"])
        latest = history
        latest_payload = history_payload
    if (
        latest is None
        or snapshot != latest
        or head["revision"] != snapshot["revision"]
        or head["experiment_generation"] != snapshot["experiment_generation"]
        or head["authorization_phase"] != snapshot["authorization_phase"]
        or head["ledger_self_digest"] != snapshot["self_digest"]
        or head["history_file_digest"]
        != "sha256:" + hashlib.sha256(latest_payload).hexdigest()
    ):
        raise ExecutionLedgerError("execution ledger snapshot/head/history diverged")
    return snapshot


def _publish_payload(
    root_fd: int, name: str, payload: bytes, *, replace: bool,
    durable_prefix: Callable[[str], None] | None = None,
) -> None:
    temp_name = f".{name}.{secrets.token_hex(16)}.tmp"
    fd = -1
    try:
        fd = os.open(
            temp_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=root_fd,
        )
        if durable_prefix is not None:
            durable_prefix("marker-temp-created")
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError
            offset += written
        os.fsync(fd)
        if durable_prefix is not None:
            durable_prefix("marker-bytes-fsynced")
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1 or info.st_size != len(payload):
            raise OSError
        os.close(fd)
        fd = -1
        if replace:
            os.replace(temp_name, name, src_dir_fd=root_fd, dst_dir_fd=root_fd)
        else:
            os.link(
                temp_name,
                name,
                src_dir_fd=root_fd,
                dst_dir_fd=root_fd,
                follow_symlinks=False,
            )
            os.unlink(temp_name, dir_fd=root_fd)
            if durable_prefix is not None:
                durable_prefix("marker-linked")
        temp_name = ""
        os.fsync(root_fd)
        if durable_prefix is not None:
            durable_prefix("marker-directory-fsynced")
    except OSError as error:
        raise ExecutionLedgerError("execution ledger persistence failed") from error
    finally:
        if fd >= 0:
            os.close(fd)
        if temp_name:
            try:
                os.unlink(temp_name, dir_fd=root_fd)
            except OSError:
                pass


def _write_state(root_fd: int, name: str, state: Mapping[str, object], *, create: bool) -> dict[str, object]:
    value = dict(state)
    value["self_digest"] = _self_digest(value)
    value = _validate_state(value)
    history_name, payload, head_name, head_payload = _state_artifact_payloads(name, value)
    head_name, namespace, history_pattern = _artifact_names(name)
    if create and any(
        candidate in {name, head_name} or history_pattern.fullmatch(candidate) is not None
        for candidate in os.listdir(root_fd)
    ):
        raise ExecutionLedgerError("execution ledger namespace already exists")
    _publish_payload(root_fd, history_name, payload, replace=False)
    _publish_payload(root_fd, name, payload, replace=not create)
    _publish_payload(root_fd, head_name, head_payload, replace=not create)
    return _read_state(root_fd, name)


def _state_artifact_payloads(
    name: str, state: Mapping[str, object]
) -> tuple[str, bytes, str, bytes]:
    value = dict(state)
    value["self_digest"] = _self_digest(value)
    value = _validate_state(value)
    payload = _canonical(value)
    head_name, namespace, _history_pattern = _artifact_names(name)
    history_name = f"{namespace}.revision-{int(value['revision']):020d}.json"
    head: dict[str, object] = {
        "record_type": EXECUTION_LEDGER_HEAD_RECORD_TYPE,
        "schema_version": 1,
        "experiment_generation": value["experiment_generation"],
        "authorization_phase": value["authorization_phase"],
        "revision": value["revision"],
        "ledger_self_digest": value["self_digest"],
        "history_file_digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        "self_digest": "",
    }
    head["self_digest"] = _head_self_digest(head)
    return history_name, payload, head_name, _canonical(head)


def _dormant_e4_state_from_header(
    header: Mapping[str, object], *, authorization_phase: str
) -> dict[str, object]:
    if (
        type(header) is not dict
        or set(header) != {
            "experiment_generation", "authorization_phase", "schedule_slots",
            "schedule_digest",
        }
        or header["experiment_generation"] != E4_GENERATION
        or header["authorization_phase"] != authorization_phase
        or type(header["schedule_slots"]) is not list
        or not header["schedule_slots"]
        or any(not _is_schedule_slot(slot) for slot in header["schedule_slots"])
        or len(set(header["schedule_slots"])) != len(header["schedule_slots"])
        or not _is_digest(header["schedule_digest"])
    ):
        raise ExecutionLedgerError("e4 ledger header is invalid")
    state: dict[str, object] = {
        "record_type": EXECUTION_LEDGER_RECORD_TYPE,
        "schema_version": 2,
        "experiment_generation": E4_GENERATION,
        "authorization_phase": authorization_phase,
        "phase_state": "unopened",
        "schedule_slots": list(header["schedule_slots"]),
        "schedule_digest": header["schedule_digest"],
        "permit_digest": None,
        "generation_call_count_before_phase": 0 if authorization_phase == "canary" else 1,
        "attempt_record_count": 0,
        "conservative_model_call_count": 0,
        "generation_conservative_model_call_count": 0 if authorization_phase == "canary" else 1,
        "next_attempt_ordinal": 1,
        "attempts": [],
        "recovery_epochs": [],
        "dormant_only": True,
        "external_monotonic_head_digest": None,
        "revision": 1,
        "previous_revision_digest": None,
        "self_digest": "",
    }
    state["self_digest"] = _self_digest(state)
    return _validate_state(state)


def _ledger_image(
    header: Mapping[str, object], state: Mapping[str, object]
) -> dict[str, object]:
    phase = str(state["authorization_phase"])
    name = f"{_namespace(E4_GENERATION, phase)}.json"
    history_name, snapshot_bytes, head_name, head_bytes = _state_artifact_payloads(name, state)
    return {
        f"{phase}_header": dict(header),
        f"{phase}_header_raw_bytes": _canonical(header),
        f"{phase}_state": dict(state),
        f"{phase}_history_name": history_name,
        f"{phase}_history_raw_bytes": snapshot_bytes,
        f"{phase}_raw_bytes": snapshot_bytes,
        f"{phase}_head_name": head_name,
        f"{phase}_head_raw_bytes": head_bytes,
    }


def _build_dormant_e4_dual_ledgers(
    *, canary_header: Mapping[str, object], screen_header: Mapping[str, object]
) -> dict[str, object]:
    """Purely construct the exact dormant Canary/Screen ledger pair."""

    canary = _dormant_e4_state_from_header(
        canary_header, authorization_phase="canary"
    )
    screen = _dormant_e4_state_from_header(
        screen_header, authorization_phase="screen"
    )
    return {
        **_ledger_image(canary_header, canary),
        **_ledger_image(screen_header, screen),
    }


def _derive_e4_dual_ledger_after_images(
    *, before: Mapping[str, object], transition_kind: str
) -> dict[str, object]:
    """Purely derive the initial-release pair without publication or Authority use."""

    if type(before) is not dict or transition_kind != "initial-release":
        raise ExecutionLedgerError("e4 dual-ledger transition is invalid")
    required = {
        "canary_header", "canary_header_raw_bytes", "canary_state",
        "canary_history_name", "canary_history_raw_bytes", "canary_raw_bytes",
        "canary_head_name", "canary_head_raw_bytes", "screen_header",
        "screen_header_raw_bytes", "screen_state", "screen_history_name",
        "screen_history_raw_bytes", "screen_raw_bytes", "screen_head_name",
        "screen_head_raw_bytes",
    }
    if set(before) != required:
        raise ExecutionLedgerError("e4 dual-ledger before image is invalid")
    canary_before = _validate_state(before["canary_state"])
    screen_before = _validate_state(before["screen_state"])
    if (
        canary_before["authorization_phase"] != "canary"
        or screen_before["authorization_phase"] != "screen"
        or canary_before["phase_state"] != "unopened"
        or screen_before["phase_state"] != "unopened"
    ):
        raise ExecutionLedgerError("e4 dual-ledger initial state is invalid")
    canary_after = dict(canary_before)
    canary_after.update(
        phase_state="open",
        revision=int(canary_before["revision"]) + 1,
        previous_revision_digest=canary_before["self_digest"],
        self_digest="",
    )
    canary_after["self_digest"] = _self_digest(canary_after)
    canary_after = _validate_state(canary_after)
    return {
        **_ledger_image(before["canary_header"], canary_after),
        "screen_header": before["screen_header"],
        "screen_header_raw_bytes": before["screen_header_raw_bytes"],
        "screen_state": before["screen_state"],
        "screen_history_name": before["screen_history_name"],
        "screen_history_raw_bytes": before["screen_history_raw_bytes"],
        "screen_raw_bytes": before["screen_raw_bytes"],
        "screen_head_name": before["screen_head_name"],
        "screen_head_raw_bytes": before["screen_head_raw_bytes"],
    }


def _validate_state_artifact_payloads(
    name: str, history_payload: bytes, snapshot_payload: bytes, head_payload: bytes
) -> dict[str, object]:
    if history_payload != snapshot_payload:
        raise ExecutionLedgerError("execution ledger final history/snapshot bytes diverged")
    try:
        state_raw = json.loads(snapshot_payload.decode("utf-8"))
        head_raw = json.loads(head_payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ExecutionLedgerError("execution ledger final artifacts are invalid") from error
    state = _validate_state(state_raw)
    head = _validate_head(head_raw)
    _history_name, expected_snapshot, _head_name, expected_head = _state_artifact_payloads(name, state)
    if snapshot_payload != expected_snapshot or head_payload != expected_head:
        raise ExecutionLedgerError("execution ledger final artifacts drifted")
    return state


def _read_named_payload(root_fd: int, name: str) -> bytes | None:
    if name not in os.listdir(root_fd):
        return None
    _decoded, payload = _read_canonical_file(root_fd, name)
    return payload


def _publish_journaled_state_artifacts(
    root_fd: int,
    name: str,
    *,
    history_payload: bytes,
    snapshot_payload: bytes,
    head_payload: bytes,
    before_state: Mapping[str, object],
) -> dict[str, object]:
    final_state = _validate_state_artifact_payloads(name, history_payload, snapshot_payload, head_payload)
    history_name, _snapshot, head_name, _head = _state_artifact_payloads(name, final_state)
    _before_history_name, before_snapshot, _before_head_name, before_head = _state_artifact_payloads(name, before_state)
    existing_history = _read_named_payload(root_fd, history_name)
    if existing_history is None:
        _publish_payload(root_fd, history_name, history_payload, replace=False)
    elif existing_history != history_payload:
        raise ExecutionLedgerError("execution ledger final history conflicts")
    for artifact_name, final_payload, allowed_before in (
        (name, snapshot_payload, before_snapshot),
        (head_name, head_payload, before_head),
    ):
        existing = _read_named_payload(root_fd, artifact_name)
        if existing == final_payload:
            continue
        if existing != allowed_before:
            raise ExecutionLedgerError("execution ledger partial publication drifted")
        _publish_payload(root_fd, artifact_name, final_payload, replace=True)
    return _read_state(root_fd, name)


def _publish_new_journaled_state_artifacts(
    root_fd: int,
    name: str,
    *,
    history_payload: bytes,
    snapshot_payload: bytes,
    head_payload: bytes,
) -> dict[str, object]:
    """Idempotently publish a journal-validated brand-new ledger namespace."""

    final_state = _validate_state_artifact_payloads(
        name, history_payload, snapshot_payload, head_payload
    )
    history_name, _snapshot, head_name, _head = _state_artifact_payloads(
        name, final_state
    )
    for artifact_name, final_payload in (
        (history_name, history_payload),
        (name, snapshot_payload),
        (head_name, head_payload),
    ):
        existing = _read_named_payload(root_fd, artifact_name)
        if existing == final_payload:
            continue
        if existing is not None:
            raise ExecutionLedgerError("new execution ledger publication conflicts")
        _publish_payload(root_fd, artifact_name, final_payload, replace=False)
    return _read_state(root_fd, name)


def _locked(
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    action: Callable[[int, str], dict[str, object] | tuple[int, ...]],
) -> dict[str, object] | tuple[int, ...]:
    namespace = _namespace(experiment_generation, authorization_phase)
    root_fd = _open_private_root(_selected_root(root))
    mutex_fd = -1
    try:
        mutex_fd = _open_mutex(root_fd, f".{namespace}.lock")
        return action(root_fd, f"{namespace}.json")
    finally:
        if mutex_fd >= 0:
            os.close(mutex_fd)
        os.close(root_fd)


def create_execution_ledger(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    schedule_slots: tuple[str, ...],
    schedule_digest: str,
    permit_digest: str | None,
    generation_call_count_before_phase: int,
) -> dict[str, object]:
    if type(schedule_slots) is not tuple or not schedule_slots:
        raise ExecutionLedgerError("execution ledger schedule is invalid")
    if any(not _is_schedule_slot(slot) for slot in schedule_slots) or len(
        set(schedule_slots)
    ) != len(schedule_slots):
        raise ExecutionLedgerError("execution ledger schedule is invalid")
    if not _is_digest(schedule_digest) or not (
        _is_digest(permit_digest) or permit_digest is None
    ):
        raise ExecutionLedgerError("execution ledger binding digest is invalid")
    if (
        type(generation_call_count_before_phase) is not int
        or generation_call_count_before_phase
        != (0 if authorization_phase == "canary" else 1)
    ):
        raise ExecutionLedgerError("execution ledger prior call count is invalid")

    def action(root_fd: int, name: str) -> dict[str, object]:
        state: dict[str, object] = {
            "record_type": EXECUTION_LEDGER_RECORD_TYPE,
            "schema_version": 2,
            "experiment_generation": experiment_generation,
            "authorization_phase": authorization_phase,
            "phase_state": "unopened",
            "schedule_slots": list(schedule_slots),
            "schedule_digest": schedule_digest,
            "permit_digest": None,
            "generation_call_count_before_phase": generation_call_count_before_phase,
            "attempt_record_count": 0,
            "conservative_model_call_count": 0,
            "generation_conservative_model_call_count": generation_call_count_before_phase,
            "next_attempt_ordinal": 1,
            "attempts": [],
            "recovery_epochs": [],
            "dormant_only": True,
            "external_monotonic_head_digest": None,
            "revision": 1,
            "previous_revision_digest": None,
            "self_digest": "",
        }
        return _write_state(root_fd, name, state, create=True)

    return _locked(root, experiment_generation, authorization_phase, action)  # type: ignore[return-value]


def load_execution_ledger(*, root: Path | None, experiment_generation: str, authorization_phase: str) -> dict[str, object]:
    return _locked(root, experiment_generation, authorization_phase, lambda root_fd, name: _read_state(root_fd, name))  # type: ignore[return-value]


def _transition(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    mutate: Callable[[dict[str, object]], None],
    authority_transition_kind: str | None = None,
    authority_attempt_ordinal: int | None = None,
    authority_permit_digest: str | None = None,
    authority_evidence_root_digest: str | None = None,
    authority_receipt_digest: str | None = None,
) -> dict[str, object]:
    selected_root = _selected_root(root)
    current = load_execution_ledger(
        root=selected_root,
        experiment_generation=experiment_generation,
        authorization_phase=authorization_phase,
    )
    if current["dormant_only"] is False:
        if authority_transition_kind is None:
            raise ExecutionLedgerError("active execution ledger requires an Authority transaction")
        try:
            from .authority_deployment import _commit_authority_ledger_transition

            return _commit_authority_ledger_transition(
                lock_root=selected_root,
                ledger_root=selected_root,
                experiment_generation=experiment_generation,
                authorization_phase=authorization_phase,
                transition_kind=authority_transition_kind,
                mutate=mutate,
                attempt_ordinal=authority_attempt_ordinal,
                permit_digest=authority_permit_digest,
                evidence_root_digest=authority_evidence_root_digest,
                receipt_digest=authority_receipt_digest,
            )
        except (OSError, TypeError, ValueError) as error:
            raise ExecutionLedgerError("active execution ledger Authority transaction failed") from error

    def action(root_fd: int, name: str) -> dict[str, object]:
        state = _read_state(root_fd, name)
        previous_revision_digest = state["self_digest"]
        mutate(state)
        state["revision"] = int(state["revision"]) + 1
        state["previous_revision_digest"] = previous_revision_digest
        return _write_state(root_fd, name, state, create=False)

    return _locked(root, experiment_generation, authorization_phase, action)  # type: ignore[return-value]


def open_execution_phase(*, root: Path | None, experiment_generation: str, authorization_phase: str) -> dict[str, object]:
    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "unopened" or (
            not _is_digest(state["permit_digest"])
            and not (state["schema_version"] == 2 and state["permit_digest"] is None)
        ):
            raise ExecutionLedgerError("execution phase cannot be opened")
        state["phase_state"] = "open"

    return _transition(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase, mutate=mutate,
        authority_transition_kind="open_execution_phase",
    )


def bind_execution_phase_permit(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    permit_digest: str,
) -> dict[str, object]:
    """Bind one permit to an eligible e4 ledger exactly once."""

    def mutate(state: dict[str, object]) -> None:
        if (
            state["phase_state"] not in {"unopened", "open"}
            or state["schema_version"] != 2
            or state["permit_digest"] is not None
            or not _is_digest(permit_digest)
            or state["attempts"]
        ):
            raise ExecutionLedgerError("execution phase permit cannot be bound")
        state["permit_digest"] = permit_digest

    return _transition(
        root=root,
        experiment_generation=experiment_generation,
        authorization_phase=authorization_phase,
        mutate=mutate,
    )


def _reserve_attempt(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    slot_id: str,
    permit_digest: str,
    evidence_root_digest: str,
    replacement_of: int | None = None,
    _first_reservation_capability: object | None = None,
) -> dict[str, object]:
    reserved: dict[str, object] = {}
    worker_lease = _current_worker_lease()

    def mutate(state: dict[str, object]) -> None:
        nonlocal reserved
        if state["phase_state"] != "open":
            raise ExecutionLedgerError("execution phase is not open")
        if not state["attempts"] and _first_reservation_capability is not _FIRST_E4_RESERVATION_CAPABILITY:
            raise ExecutionLedgerError("first e4 reservation requires a sealed phase permit")
        if type(slot_id) is not str or slot_id not in state["schedule_slots"]:
            raise ExecutionLedgerError("execution ledger slot is not scheduled")
        if permit_digest != state["permit_digest"]:
            raise ExecutionLedgerError("execution ledger permit drifted")
        if not _is_digest(evidence_root_digest) or any(
            item["evidence_root_digest"] == evidence_root_digest for item in state["attempts"]
        ):
            raise ExecutionLedgerError("execution ledger evidence root was reused")
        phase_cap = 1 if authorization_phase == "canary" else SCREEN_MODEL_CALL_CAP
        uncounted_reservations = sum(
            item["state"] == "reserved" and item["invocation_started"] is None
            for item in state["attempts"]
        )
        if (
            state["conservative_model_call_count"] + uncounted_reservations >= phase_cap
            or state["generation_conservative_model_call_count"]
            + uncounted_reservations
            >= GENERATION_MODEL_CALL_CAP
        ):
            raise ExecutionLedgerError("execution ledger model call cap exhausted")
        attempts = [item for item in state["attempts"] if item["slot_id"] == slot_id]
        if authorization_phase == "canary" and attempts:
            raise ExecutionLedgerError("Canary execution ledger permits exactly one attempt")
        if len(attempts) >= 2:
            raise ExecutionLedgerError("execution ledger per-slot attempt cap exhausted")
        if not attempts:
            if replacement_of is not None:
                raise ExecutionLedgerError("execution ledger replacement has no original")
        else:
            if replacement_of is None or any(item["replacement_of"] is not None for item in attempts):
                raise ExecutionLedgerError("execution ledger replacement cap exhausted")
            original = attempts[0]
            if (
                original["attempt_ordinal"] != replacement_of
                or original["replacement_of"] is not None
                or original["state"] != "committed"
                or original["outcome"] != "infrastructure_failure"
                or original["invocation_started"] is not False
                or original["popen_attempted"] is not False
                or original["failure_stage"] != "pre-popen"
                or not _is_digest(original["proof_digest"])
                or not _worker_lease_matches(original, worker_lease)
            ):
                raise ExecutionLedgerError("execution ledger replacement proof is invalid")
        ordinal = int(state["next_attempt_ordinal"])
        reserved = {
            "attempt_ordinal": ordinal,
            "slot_id": slot_id,
            "permit_digest": permit_digest,
            "evidence_root_digest": evidence_root_digest,
            "replacement_of": replacement_of,
            "state": "reserved",
            "invocation_started": None,
            "popen_attempted": None,
            "outcome": None,
            "failure_stage": None,
            "proof_digest": None,
            "receipt_digest": None,
            "diagnostic_digest": None,
            **worker_lease,
            "recovery_epoch": None,
        }
        state["attempts"].append(reserved)
        state["attempt_record_count"] = len(state["attempts"])
        state["next_attempt_ordinal"] = ordinal + 1

    _transition(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase, mutate=mutate,
        authority_transition_kind="reserve_attempt",
        authority_attempt_ordinal=int(reserved["attempt_ordinal"]) if reserved else None,
        authority_permit_digest=permit_digest,
        authority_evidence_root_digest=evidence_root_digest,
    )
    return reserved.copy()


def mark_invocation_started(*, root: Path | None, experiment_generation: str, authorization_phase: str, attempt_ordinal: int) -> dict[str, object]:
    worker_lease = _current_worker_lease()

    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open":
            raise ExecutionLedgerError("execution phase is not open")
        if type(attempt_ordinal) is not int or not 1 <= attempt_ordinal <= len(state["attempts"]):
            raise ExecutionLedgerError("execution attempt ordinal is invalid")
        attempt = state["attempts"][attempt_ordinal - 1]
        if attempt["state"] != "reserved" or attempt["invocation_started"] is not None:
            raise ExecutionLedgerError("execution attempt cannot start")
        if not _worker_lease_matches(attempt, worker_lease):
            raise ExecutionLedgerError("execution attempt worker lease drifted")
        phase_cap = 1 if authorization_phase == "canary" else SCREEN_MODEL_CALL_CAP
        if state["conservative_model_call_count"] >= phase_cap or state["generation_conservative_model_call_count"] >= GENERATION_MODEL_CALL_CAP:
            raise ExecutionLedgerError("execution ledger model call cap exhausted")
        attempt["invocation_started"] = True
        state["conservative_model_call_count"] = int(state["conservative_model_call_count"]) + 1
        state["generation_conservative_model_call_count"] = int(state["generation_conservative_model_call_count"]) + 1

    return _transition(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase, mutate=mutate,
        authority_transition_kind="mark_invocation_started",
        authority_attempt_ordinal=attempt_ordinal,
    )


def reserve_attempt(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    slot_id: str,
    permit_digest: str,
    evidence_root_digest: str,
    replacement_of: int | None = None,
) -> dict[str, object]:
    """Historical/dormant generic reservation; ordinal-one e4 is sealed elsewhere."""

    return _reserve_attempt(
        root=root,
        experiment_generation=experiment_generation,
        authorization_phase=authorization_phase,
        slot_id=slot_id,
        permit_digest=permit_digest,
        evidence_root_digest=evidence_root_digest,
        replacement_of=replacement_of,
    )


def _reserve_attempt_for_test(
    *, root: Path, experiment_generation: str, authorization_phase: str,
    slot_id: str, permit_digest: str, evidence_root_digest: str,
    replacement_of: int | None = None, allow_test_seam: object,
) -> dict[str, object]:
    if (
        allow_test_seam is not True
        or type(root) is not type(Path("."))
        or not root.is_absolute()
        or root.is_symlink()
        or not root.is_dir()
        or root.stat().st_uid != os.getuid()
        or stat.S_IMODE(root.stat().st_mode) != 0o700
    ):
        raise ExecutionLedgerError("first reservation test seam is disabled")
    current = load_execution_ledger(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase,
    )
    if current["permit_digest"] is None:
        bind_execution_phase_permit(
            root=root, experiment_generation=experiment_generation,
            authorization_phase=authorization_phase, permit_digest=permit_digest,
        )
    return _reserve_attempt(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase, slot_id=slot_id,
        permit_digest=permit_digest, evidence_root_digest=evidence_root_digest,
        replacement_of=replacement_of,
        _first_reservation_capability=_FIRST_E4_RESERVATION_CAPABILITY,
    )


def commit_attempt(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    attempt_ordinal: int,
    outcome: str,
    invocation_started: bool,
    popen_attempted: bool,
    failure_stage: str | None,
    proof_digest: str | None,
    receipt_digest: str | None,
    diagnostic_digest: str,
) -> dict[str, object]:
    worker_lease = _current_worker_lease()

    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open" or type(attempt_ordinal) is not int or not 1 <= attempt_ordinal <= len(state["attempts"]):
            raise ExecutionLedgerError("execution attempt cannot be committed")
        attempt = state["attempts"][attempt_ordinal - 1]
        if attempt["state"] != "reserved" or type(invocation_started) is not bool or type(popen_attempted) is not bool:
            raise ExecutionLedgerError("execution attempt cannot be committed")
        if not _worker_lease_matches(attempt, worker_lease):
            raise ExecutionLedgerError("execution attempt worker lease drifted")
        if attempt["invocation_started"] is True and invocation_started is not True:
            raise ExecutionLedgerError("invocation_started cannot be reverted")
        if attempt["invocation_started"] is None and invocation_started is True:
            raise ExecutionLedgerError("invocation start must be persisted before Popen")
        if outcome not in _TERMINAL_OUTCOMES or not _is_digest(diagnostic_digest):
            raise ExecutionLedgerError("execution attempt terminal facts are invalid")
        if invocation_started is False:
            if popen_attempted is not False or outcome not in _PRE_POPEN_FAILURES or failure_stage != "pre-popen" or not _is_digest(proof_digest) or receipt_digest is not None:
                raise ExecutionLedgerError("pre-Popen failure proof is invalid")
        else:
            if popen_attempted is not True:
                raise ExecutionLedgerError("started invocation must record Popen")
            if outcome == "success":
                if failure_stage is not None or proof_digest is not None or not _is_digest(receipt_digest):
                    raise ExecutionLedgerError("successful execution attempt is invalid")
            elif outcome not in _STARTED_FAILURES or type(failure_stage) is not str or not failure_stage:
                raise ExecutionLedgerError("failed execution attempt is untyped")
        attempt.update(
            {
                "state": "committed",
                "invocation_started": invocation_started,
                "popen_attempted": popen_attempted,
                "outcome": outcome,
                "failure_stage": failure_stage,
                "proof_digest": proof_digest,
                "receipt_digest": receipt_digest,
                "diagnostic_digest": diagnostic_digest,
            }
        )

    return _transition(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase, mutate=mutate,
        authority_transition_kind="commit_attempt",
        authority_attempt_ordinal=attempt_ordinal,
        authority_receipt_digest=receipt_digest,
    )


def recover_orphan_attempt(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
    attempt_ordinal: int,
) -> dict[str, object]:
    recovered: dict[str, object] = {}

    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open":
            raise ExecutionLedgerError("execution phase is not open")
        if (
            type(attempt_ordinal) is not int
            or not 1 <= attempt_ordinal <= len(state["attempts"])
        ):
            raise ExecutionLedgerError("orphan execution attempt ordinal is invalid")
        recovery_epoch = _recovery_epoch_from_prior(
            state, attempt_ordinal=attempt_ordinal
        )
        recovery_epoch_digest = str(recovery_epoch["recovery_epoch_digest"])
        if any(
            epoch["recovery_epoch_digest"] == recovery_epoch_digest
            for epoch in state["recovery_epochs"]
        ):
            raise ExecutionLedgerError("recovery epoch was already used")
        attempt = state["attempts"][attempt_ordinal - 1]
        if attempt["state"] != "reserved":
            raise ExecutionLedgerError("named execution attempt is not an orphan")
        if _worker_may_be_active(attempt):
            raise ExecutionLedgerError("orphan worker may still be active")
        state["recovery_epochs"].append(recovery_epoch)
        phase_cap = 1 if authorization_phase == "canary" else SCREEN_MODEL_CALL_CAP
        if attempt["invocation_started"] is None:
            if state["conservative_model_call_count"] >= phase_cap or state["generation_conservative_model_call_count"] >= GENERATION_MODEL_CALL_CAP:
                raise ExecutionLedgerError("orphan recovery would exceed model call cap")
            attempt["invocation_started"] = True
            state["conservative_model_call_count"] = int(state["conservative_model_call_count"]) + 1
            state["generation_conservative_model_call_count"] = int(state["generation_conservative_model_call_count"]) + 1
        attempt.update(
            {
                "state": "committed",
                "popen_attempted": True,
                "outcome": "crash_orphan_failure",
                "failure_stage": "crash-orphan",
                "proof_digest": None,
                "receipt_digest": None,
                "diagnostic_digest": "sha256:" + hashlib.sha256(
                    f"orphan:{attempt['attempt_ordinal']}".encode("ascii")
                ).hexdigest(),
                "recovery_epoch": recovery_epoch_digest,
            }
        )
        recovered.update(attempt)

    _transition(
        root=root,
        experiment_generation=experiment_generation,
        authorization_phase=authorization_phase,
        mutate=mutate,
        authority_transition_kind="recover_orphan_attempt",
        authority_attempt_ordinal=attempt_ordinal,
    )
    return recovered.copy()


def recover_orphan_attempts(
    *,
    root: Path | None,
    experiment_generation: str,
    authorization_phase: str,
) -> tuple[int, ...]:
    """Enumerate orphan ordinals and recover each through the singular operation."""

    state = load_execution_ledger(
        root=root,
        experiment_generation=experiment_generation,
        authorization_phase=authorization_phase,
    )
    ordinals = tuple(
        int(attempt["attempt_ordinal"])
        for attempt in state["attempts"]
        if attempt["state"] == "reserved"
    )
    if not ordinals:
        raise ExecutionLedgerError("no orphan execution attempts exist")
    for ordinal in ordinals:
        recover_orphan_attempt(
            root=root,
            experiment_generation=experiment_generation,
            authorization_phase=authorization_phase,
            attempt_ordinal=ordinal,
        )
    return ordinals


def handoff_canary_to_screen(
    *,
    root: Path | None,
    experiment_generation: str,
    screen_schedule_slots: tuple[str, ...],
    screen_schedule_digest: str,
) -> dict[str, dict[str, object]]:
    """Finalize Canary and publish Screen in one fixed Authority transaction."""

    selected_root = _selected_root(root)
    canary_before = load_execution_ledger(
        root=selected_root,
        experiment_generation=experiment_generation,
        authorization_phase="canary",
    )
    try:
        active_value = json.loads(
            (selected_root / "authority-execution-state.json").read_text(
                encoding="utf-8"
            )
        )
    except (OSError, UnicodeError, json.JSONDecodeError):
        active_value = None
    if (
        type(active_value) is dict
        and active_value.get("record_type") == "stage_d_authority_execution_state_v2"
    ):
        from . import authority_deployment

        if (
            canary_before["phase_state"] != "closed"
            or any(item["state"] != "committed" for item in canary_before["attempts"])
        ):
            raise ExecutionLedgerError("Canary cannot hand off to Screen")
        active_binding = {
            key: active_value[key]
            for key in authority_deployment._E4_EXECUTION_STATE_V2_BINDING_FIELDS
            if key in active_value
        }
        try:
            active = authority_deployment.validate_e4_authority_execution_state_v2(
                active_value, expected_binding=active_binding
            )
        except ValueError as error:
            raise ExecutionLedgerError("Canary-to-Screen active v2 is invalid") from error
        if active["selected_phase"] != "canary":
            raise ExecutionLedgerError("Canary-to-Screen active v2 phase drifted")
        screen_before = load_execution_ledger(
            root=selected_root,
            experiment_generation=experiment_generation,
            authorization_phase="screen",
        )
        if (
            screen_before["phase_state"] != "unopened"
            or tuple(screen_before["schedule_slots"]) != screen_schedule_slots
            or screen_before["schedule_digest"] != screen_schedule_digest
        ):
            raise ExecutionLedgerError("Screen handoff ledger binding drifted")
        proposed_screen = json.loads(json.dumps(screen_before))
        proposed_screen.update(
            dormant_only=False,
            external_monotonic_head_digest=active[
                "current_external_monotonic_head"
            ],
            previous_revision_digest=screen_before["self_digest"],
            revision=int(screen_before["revision"]) + 1,
            self_digest="",
        )
        proposed_screen["self_digest"] = _self_digest(proposed_screen)
        proposed_screen = _validate_state(proposed_screen)
        business = {
            field: active[field]
            for field in authority_deployment._E4_DUAL_BUSINESS_FIELDS
        }
        business.update(
            attempt_ordinal=None,
            canary_finalized=True,
            evidence_root_digest=None,
            first_reservation_intent_digest=None,
            generation_call_count_before_phase=canary_before[
                "conservative_model_call_count"
            ],
            issue_event_digest=None,
            lock_after_revision=int(active["lock_after_revision"]) + 1,
            permit_consume_marker_self_digest=None,
            permit_digest=None,
            receipt_digest=None,
            screen_conservative_model_call_count=proposed_screen[
                "conservative_model_call_count"
            ],
            screen_ledger_revision=proposed_screen["revision"],
            screen_phase_state=proposed_screen["phase_state"],
            selected_phase="screen",
            state_revision=int(active["state_revision"]) + 1,
            transition_kind="handoff_canary_to_screen",
        )
        token = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
            {"phase": "screen", "state": proposed_screen}
        )
        try:
            authority_deployment._commit_e4_dual_ledger_transition(
                fixed_root=selected_root,
                transition_kind="handoff_canary_to_screen",
                proposed_after_business=business,
                first_reservation_intent_bytes=None,
                permit_envelope_bytes=None,
                permit_marker_bytes=None,
            )
        except (OSError, TypeError, ValueError) as error:
            raise ExecutionLedgerError(
                "Canary-to-Screen handoff failed closed"
            ) from error
        finally:
            authority_deployment._E4_PENDING_LEDGER_AFTER.reset(token)
        return {
            "canary": load_execution_ledger(
                root=selected_root,
                experiment_generation=experiment_generation,
                authorization_phase="canary",
            ),
            "screen": load_execution_ledger(
                root=selected_root,
                experiment_generation=experiment_generation,
                authorization_phase="screen",
            ),
        }
    raise ExecutionLedgerError(
        "current e4 Canary-to-Screen handoff requires active full-v2 state"
    )

    # Historical pre-v2 handoff implementation retained below for source
    # archaeology only. Current e4 dispatch cannot reach it.
    if canary_before["phase_state"] not in {"open", "closed"} or any(
        item["state"] != "committed" for item in canary_before["attempts"]
    ):
        raise ExecutionLedgerError("Canary cannot hand off to Screen")
    if canary_before["phase_state"] == "closed" and not (
        selected_root / ".e4-dual-ledger-handoff"
    ).is_dir():
        raise ExecutionLedgerError("Canary handoff is already committed or ambiguous")
    canary_header_binding = {
        "authorization_phase": "canary",
        "experiment_generation": experiment_generation,
        "schedule_digest": canary_before["schedule_digest"],
        "schedule_slots": canary_before["schedule_slots"],
    }
    screen_header_binding = {
        "authorization_phase": "screen",
        "experiment_generation": experiment_generation,
        "schedule_digest": screen_schedule_digest,
        "schedule_slots": list(screen_schedule_slots),
    }
    try:
        from .authority_deployment import _fixed_handoff_canary_to_screen

        result = _fixed_handoff_canary_to_screen(
            root=selected_root,
            experiment_generation=experiment_generation,
            screen_schedule_slots=screen_schedule_slots,
            screen_schedule_digest=screen_schedule_digest,
            canary_ledger_header_digest="sha256:"
            + hashlib.sha256(_canonical(canary_header_binding)).hexdigest(),
            screen_ledger_header_digest="sha256:"
            + hashlib.sha256(_canonical(screen_header_binding)).hexdigest(),
        )
    except Exception as error:
        raise ExecutionLedgerError("Canary-to-Screen handoff failed closed") from error
    if type(result) is not dict or set(result) != {
        "authority_current_head", "canary", "candidate_digest", "screen"
    }:
        raise ExecutionLedgerError("Canary-to-Screen handoff result is invalid")
    return {"canary": result["canary"], "screen": result["screen"]}  # type: ignore[return-value]


def close_execution_phase(*, root: Path | None, experiment_generation: str, authorization_phase: str) -> dict[str, object]:
    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open" or any(item["state"] != "committed" for item in state["attempts"]):
            raise ExecutionLedgerError("execution phase cannot be closed")
        state["phase_state"] = "closed"

    return _transition(
        root=root, experiment_generation=experiment_generation,
        authorization_phase=authorization_phase, mutate=mutate,
        authority_transition_kind="close_execution_phase",
    )


def _reserve_first_e4_attempt_full_v2(
    *,
    phase_permit: E4PhasePermit,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
    intent_payload: bytes,
    authority: object | None,
    test_seam: bool,
) -> dict[str, object]:
    from . import authority_deployment

    try:
        active_raw = json.loads(
            (lock_root / "authority-execution-state.json").read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ExecutionLedgerError("first e4 reservation active v2 is unavailable") from error
    if type(active_raw) is not dict:
        raise ExecutionLedgerError("first e4 reservation active v2 is invalid")
    binding = {
        key: active_raw[key]
        for key in authority_deployment._E4_EXECUTION_STATE_V2_BINDING_FIELDS
        if key in active_raw
    }
    try:
        active = authority_deployment.validate_e4_authority_execution_state_v2(
            active_raw, expected_binding=binding
        )
    except ValueError as error:
        raise ExecutionLedgerError("first e4 reservation active v2 is invalid") from error
    snapshot = phase_permit._snapshot
    envelope = dict(snapshot["envelope"])
    body = dict(envelope["signed_body"])
    phase = str(body["authorization_phase"])
    if (
        phase != active["selected_phase"]
        or body["authority_current_head"] != active["current_external_monotonic_head"]
    ):
        raise ExecutionLedgerError("first e4 reservation active v2 binding drifted")
    before = load_execution_ledger(
        root=ledger_root,
        experiment_generation=str(body["experiment_generation"]),
        authorization_phase=phase,
    )
    if before["permit_digest"] is not None or before["attempts"]:
        raise ExecutionLedgerError("first e4 reservation active v2 is already consumed")
    proposed = json.loads(json.dumps(before))
    proposed["permit_digest"] = phase_permit._permit_digest
    proposed["attempts"].append(
        {
            "attempt_ordinal": 1,
            "slot_id": slot_id,
            "permit_digest": phase_permit._permit_digest,
            "evidence_root_digest": evidence_root_digest,
            "replacement_of": None,
            "state": "reserved",
            "invocation_started": None,
            "popen_attempted": None,
            "outcome": None,
            "failure_stage": None,
            "proof_digest": None,
            "receipt_digest": None,
            "diagnostic_digest": None,
            **_current_worker_lease(),
            "recovery_epoch": None,
        }
    )
    proposed["attempt_record_count"] = 1
    proposed["next_attempt_ordinal"] = 2
    proposed["revision"] = int(before["revision"]) + 1
    proposed["previous_revision_digest"] = before["self_digest"]
    proposed["self_digest"] = ""
    proposed["self_digest"] = _self_digest(proposed)
    proposed = _validate_state(proposed)
    intent_digest = "sha256:" + hashlib.sha256(intent_payload).hexdigest()
    business = {
        field: active[field] for field in authority_deployment._E4_DUAL_BUSINESS_FIELDS
    }
    business.update(
        transition_kind="reserve_first_e4_attempt",
        state_revision=int(active["state_revision"]) + 1,
        lock_after_revision=int(active["lock_after_revision"]) + 1,
        attempt_ordinal=1,
        evidence_root_digest=evidence_root_digest,
        first_reservation_intent_digest=intent_digest,
        issue_event_digest=envelope["issue_event_digest"],
        permit_consume_marker_self_digest=None,
        permit_digest=phase_permit._permit_digest,
        receipt_digest=None,
        **{
            f"{phase}_ledger_revision": proposed["revision"],
            f"{phase}_conservative_model_call_count": proposed[
                "conservative_model_call_count"
            ],
            f"{phase}_phase_state": proposed["phase_state"],
        },
    )
    pending = authority_deployment._E4_PENDING_LEDGER_AFTER.set(
        {"phase": phase, "state": proposed}
    )
    try:
        if test_seam:
            result = authority_deployment._commit_e4_dual_ledger_transition_for_test(
                fixed_root=lock_root,
                transition_kind="reserve_first_e4_attempt",
                proposed_after_business=business,
                first_reservation_intent_bytes=intent_payload,
                permit_envelope_bytes=phase_permit._canonical_envelope_bytes,
                permit_marker_bytes=None,
                authority=authority,
                allow_test_seam=True,
            )
        else:
            result = authority_deployment._commit_e4_dual_ledger_transition(
                fixed_root=lock_root,
                transition_kind="reserve_first_e4_attempt",
                proposed_after_business=business,
                first_reservation_intent_bytes=intent_payload,
                permit_envelope_bytes=phase_permit._canonical_envelope_bytes,
                permit_marker_bytes=None,
            )
    except (OSError, TypeError, ValueError) as error:
        raise ExecutionLedgerError("first e4 reservation dual owner failed") from error
    finally:
        authority_deployment._E4_PENDING_LEDGER_AFTER.reset(pending)
    final = load_execution_ledger(
        root=ledger_root,
        experiment_generation=str(body["experiment_generation"]),
        authorization_phase=phase,
    )
    reserved = dict(final["attempts"][0])
    reserved["history_proof_digest"] = result["transition_core_digest"]
    return reserved


def _reserve_first_e4_attempt(
    *,
    phase_permit: E4PhasePermit,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
    test_seam: bool,
    test_authority: object | None,
) -> dict[str, object]:
    if (
        type(phase_permit) is not E4PhasePermit
        or type(lock_root) is not type(Path("."))
        or type(ledger_root) is not type(Path("."))
        or not lock_root.is_absolute()
        or not ledger_root.is_absolute()
        or not _is_digest(evidence_root_digest)
        or type(slot_id) is not str
        or not _is_schedule_slot(slot_id)
    ):
        raise ExecutionLedgerError("first e4 reservation input is invalid")
    snapshot = phase_permit._snapshot
    proxy_type = type(MappingProxyType({}))
    if type(snapshot.get("envelope")) is not proxy_type or type(snapshot.get("response")) is not proxy_type:
        raise ExecutionLedgerError("sealed e4 phase permit snapshot is invalid")
    envelope = dict(snapshot["envelope"])
    response = dict(snapshot["response"])
    body_value = envelope.get("signed_body")
    body = dict(body_value) if type(body_value) is proxy_type else None
    if (
        type(body) is not dict
        or body.get("experiment_generation") != E4_GENERATION
        or body.get("authorization_phase") not in {"canary", "screen"}
        or body.get("test_only") is not False
        or envelope.get("issue_event_digest") != response.get("issue_event_digest")
        or phase_permit._permit_digest != "sha256:" + hashlib.sha256(phase_permit._canonical_envelope_bytes).hexdigest()
    ):
        raise ExecutionLedgerError("sealed e4 phase permit binding is invalid")
    generation = str(body["experiment_generation"])
    phase = str(body["authorization_phase"])
    root_fd = _open_private_root(ledger_root)
    try:
        name = f"{_namespace(generation, phase)}.json"
        state, ledger_before_bytes = _read_canonical_file(root_fd, name)
        state = _validate_state(state)
        if (
            state["schema_version"] != 2
            or state["phase_state"] != "open"
            or state["permit_digest"] not in {None, phase_permit._permit_digest}
            or len(state["attempts"]) > 1
            or state["schedule_digest"] != body.get("schedule_digest")
            or slot_id not in state["schedule_slots"]
        ):
            raise ExecutionLedgerError("first e4 reservation ledger is not eligible")
        namespace = _namespace(generation, phase)
        permit_name = f"{namespace}.first-reservation-permit.v1.json"
        intent_name = f"{namespace}.first-reservation-intent.v1.json"
        existing_permit = _read_named_payload(root_fd, permit_name)
        existing_intent = _read_named_payload(root_fd, intent_name)
        if (existing_permit is None) != (existing_intent is None):
            raise ExecutionLedgerError("first e4 reservation intent publication is incomplete")
        lock_path = lock_root / "external-execution-lock.json"
        active_path = lock_root / "authority-execution-state.json"
        if test_seam:
            lock_before_bytes = lock_path.read_bytes() if lock_path.is_file() and not lock_path.is_symlink() else b'{"test_only":true}'
            active_before_bytes = active_path.read_bytes() if active_path.is_file() and not active_path.is_symlink() else b'{"test_only":true}'
            runtime_commit = "0" * 40
            runtime_digest = "sha256:" + hashlib.sha256(b"").hexdigest()
            source_digest = runtime_digest
        else:
            if any(path.is_symlink() or not path.is_file() for path in (lock_path, active_path)):
                raise ExecutionLedgerError("first e4 reservation active state is unavailable")
            lock_before_bytes = lock_path.read_bytes()
            active_before_bytes = active_path.read_bytes()
            try:
                active = json.loads(active_before_bytes.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise ExecutionLedgerError("first e4 reservation active state is invalid") from error
            runtime_commit = active.get("runtime_commit")
            runtime_digest = active.get("runtime_digest")
            source_digest = active.get("source_digest")
            if (
                type(runtime_commit) is not str
                or re.fullmatch(r"[0-9a-f]{40}", runtime_commit) is None
                or not _is_digest(runtime_digest)
                or not _is_digest(source_digest)
                or active.get("current_external_monotonic_head") != body.get("authority_current_head")
            ):
                raise ExecutionLedgerError("first e4 reservation active binding drifted")
        proposed_intent: dict[str, object] = {
            "active_state_before_bytes_digest": "sha256:" + hashlib.sha256(active_before_bytes).hexdigest(),
            "attempt_ordinal": 1,
            "authority_contract_digest": body["authority_contract_digest"],
            "authorization_phase": phase,
            "authorization_record_digest": body["authorization_record_digest"],
            "evidence_root_digest": evidence_root_digest,
            "experiment_generation": generation,
            "host_binding_digest": body["host_binding_digest"],
            "issue_event_digest": envelope["issue_event_digest"],
            "ledger_before_bytes_digest": "sha256:" + hashlib.sha256(ledger_before_bytes).hexdigest(),
            "ledger_header_digest": body["ledger_header_digest"],
            "lock_before_bytes_digest": "sha256:" + hashlib.sha256(lock_before_bytes).hexdigest(),
            "permit_digest": phase_permit._permit_digest,
            "permit_envelope_bytes_digest": "sha256:" + hashlib.sha256(phase_permit._canonical_envelope_bytes).hexdigest(),
            "record_type": "stage_d_e4_first_reservation_intent_v1",
            "runtime_commit": runtime_commit,
            "runtime_digest": runtime_digest,
            "schedule_digest": body["schedule_digest"],
            "schema_version": 1,
            "single_use_nonce_digest": "sha256:" + hashlib.sha256(str(body["single_use_nonce"]).encode("utf-8")).hexdigest(),
            "slot_id": slot_id,
            "source_digest": source_digest,
            "transition_kind": "reserve_first_e4_attempt",
        }
        permit_payload = phase_permit._canonical_envelope_bytes
        if existing_intent is None:
            intent = proposed_intent
            intent_payload = _canonical(intent)
            _publish_payload(root_fd, permit_name, permit_payload, replace=False)
            _publish_payload(root_fd, intent_name, intent_payload, replace=False)
        else:
            if existing_permit != permit_payload:
                raise ExecutionLedgerError("first e4 reservation permit replay drifted")
            try:
                intent = json.loads(existing_intent.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise ExecutionLedgerError("first e4 reservation intent is invalid") from error
            if (
                type(intent) is not dict
                or _canonical(intent) != existing_intent
                or set(intent) != set(proposed_intent)
                or any(intent.get(field) != proposed_intent[field] for field in (
                    "attempt_ordinal", "authorization_phase", "evidence_root_digest",
                    "experiment_generation", "issue_event_digest", "ledger_header_digest",
                    "permit_digest", "permit_envelope_bytes_digest", "record_type",
                    "schedule_digest", "schema_version", "single_use_nonce_digest", "slot_id",
                    "transition_kind",
                ))
            ):
                raise ExecutionLedgerError("first e4 reservation intent replay drifted")
            intent_payload = existing_intent
    finally:
        os.close(root_fd)
    _e4_first_reservation_failpoint("intent-persisted")
    try:
        active_value = json.loads(
            (lock_root / "authority-execution-state.json").read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError):
        active_value = None
    if (
        type(active_value) is dict
        and active_value.get("record_type") == "stage_d_authority_execution_state_v2"
    ):
        return _reserve_first_e4_attempt_full_v2(
            phase_permit=phase_permit,
            lock_root=lock_root,
            ledger_root=ledger_root,
            slot_id=slot_id,
            evidence_root_digest=evidence_root_digest,
            intent_payload=intent_payload,
            authority=test_authority,
            test_seam=test_seam,
        )
    authority = test_authority if test_seam else _FixedE4FirstReservationAuthority()
    candidate_payload: bytes | None = None
    journal_payload: bytes | None = None
    if authority is not None:
        intent_digest = "sha256:" + hashlib.sha256(intent_payload).hexdigest()
        core = {
            "evidence_root_digest": evidence_root_digest,
            "first_reservation_intent_digest": intent_digest,
            "permit_digest": phase_permit._permit_digest,
            "record_type": "stage_d_e4_first_reservation_core_v1",
            "schema_version": 1,
            "slot_id": slot_id,
            "transition_kind": "reserve_first_e4_attempt",
        }
        core_digest = "sha256:" + hashlib.sha256(_canonical(core)).hexdigest()
        prepared = authority.prepare_e4_first_reservation(
            canonical_envelope=phase_permit._canonical_envelope_bytes,
            first_reservation_intent_digest=intent_digest,
            core_digest=core_digest,
        )
        _e4_first_reservation_failpoint("authority-prepared")
        marker = {
            "authority_expected_previous_head": body["authority_current_head"],
            "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
            "authority_reserved_next_head": prepared["reserved_next_head"],
            "core_digest": core_digest,
            "first_reservation_intent_digest": intent_digest,
            "issue_event_digest": envelope["issue_event_digest"],
            "permit_digest": phase_permit._permit_digest,
            "permit_envelope_bytes_digest": "sha256:" + hashlib.sha256(phase_permit._canonical_envelope_bytes).hexdigest(),
            "record_type": "stage_d_e4_phase_permit_consume_marker_v1",
            "schema_version": 1,
            "self_digest": "",
            "single_use_nonce_digest": intent["single_use_nonce_digest"],
            "status": "consumed-before-authority-commit",
        }
        marker_body = dict(marker)
        marker_body.pop("self_digest")
        marker["self_digest"] = "sha256:" + hashlib.sha256(_canonical(marker_body)).hexdigest()
        marker_payload = _canonical(marker)
        predicted_state = json.loads(json.dumps(state))
        if predicted_state["permit_digest"] is None:
            previous_digest = predicted_state["self_digest"]
            predicted_state["permit_digest"] = phase_permit._permit_digest
            predicted_state["revision"] = int(predicted_state["revision"]) + 1
            predicted_state["previous_revision_digest"] = previous_digest
            predicted_state["self_digest"] = _self_digest(predicted_state)
        if not predicted_state["attempts"]:
            worker_lease = _current_worker_lease()
            predicted_reserved = {
                "attempt_ordinal": 1,
                "slot_id": slot_id,
                "permit_digest": phase_permit._permit_digest,
                "evidence_root_digest": evidence_root_digest,
                "replacement_of": None,
                "state": "reserved",
                "invocation_started": None,
                "popen_attempted": None,
                "outcome": None,
                "failure_stage": None,
                "proof_digest": None,
                "receipt_digest": None,
                "diagnostic_digest": None,
                **worker_lease,
                "recovery_epoch": None,
            }
            previous_digest = predicted_state["self_digest"]
            predicted_state["attempts"].append(predicted_reserved)
            predicted_state["attempt_record_count"] = 1
            predicted_state["next_attempt_ordinal"] = 2
            predicted_state["revision"] = int(predicted_state["revision"]) + 1
            predicted_state["previous_revision_digest"] = previous_digest
            predicted_state["self_digest"] = _self_digest(predicted_state)
        (
            _predicted_history_name, predicted_snapshot, _predicted_head_name,
            predicted_head,
        ) = _state_artifact_payloads(name, predicted_state)
        candidate = {
            "active_state_before_bytes_digest": intent["active_state_before_bytes_digest"],
            "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
            "candidate_digest": "",
            "core_digest": core_digest,
            "expected_previous_head": body["authority_current_head"],
            "final_active_state_bytes_digest": intent["active_state_before_bytes_digest"],
            "final_ledger_head_bytes_digest": "sha256:" + hashlib.sha256(predicted_head).hexdigest(),
            "final_ledger_history_bytes_digest": "sha256:" + hashlib.sha256(predicted_snapshot).hexdigest(),
            "final_ledger_snapshot_bytes_digest": "sha256:" + hashlib.sha256(predicted_snapshot).hexdigest(),
            "final_lock_bytes_digest": intent["lock_before_bytes_digest"],
            "first_reservation_intent_digest": intent_digest,
            "issue_event_digest": envelope["issue_event_digest"],
            "ledger_before_bytes_digest": intent["ledger_before_bytes_digest"],
            "lock_before_bytes_digest": intent["lock_before_bytes_digest"],
            "permit_consume_marker_bytes_digest": "sha256:" + hashlib.sha256(marker_payload).hexdigest(),
            "permit_consume_marker_self_digest": marker["self_digest"],
            "permit_digest": phase_permit._permit_digest,
            "permit_envelope_bytes_digest": intent["permit_envelope_bytes_digest"],
            "prepare_token_digest": prepared["prepare_token_digest"],
            "reserved_next_head": prepared["reserved_next_head"],
            "single_use_nonce_digest": intent["single_use_nonce_digest"],
        }
        candidate_body = dict(candidate)
        candidate_body.pop("candidate_digest")
        candidate["candidate_digest"] = "sha256:" + hashlib.sha256(_canonical(candidate_body)).hexdigest()
        candidate_payload = _canonical(candidate)
        journal = {
            "active_state_before_bytes_digest": intent["active_state_before_bytes_digest"],
            "authority_expected_previous_head": body["authority_current_head"],
            "authority_prepare_record_digest": prepared["authority_prepare_record_digest"],
            "authority_prepare_token_digest": prepared["prepare_token_digest"],
            "authority_reserved_next_head": prepared["reserved_next_head"],
            "candidate_digest": candidate["candidate_digest"],
            "commit_event_digest": None,
            "committed_at_utc": None,
            "core_digest": core_digest,
            "final_active_state_bytes_digest": intent["active_state_before_bytes_digest"],
            "final_ledger_head_bytes_digest": candidate["final_ledger_head_bytes_digest"],
            "final_ledger_history_bytes_digest": candidate["final_ledger_history_bytes_digest"],
            "final_ledger_snapshot_bytes_digest": candidate["final_ledger_snapshot_bytes_digest"],
            "final_lock_bytes_digest": intent["lock_before_bytes_digest"],
            "first_reservation_intent_digest": intent_digest,
            "issue_event_digest": envelope["issue_event_digest"],
            "journal_state": "prepared",
            "ledger_before_bytes_digest": intent["ledger_before_bytes_digest"],
            "lock_before_bytes_digest": intent["lock_before_bytes_digest"],
            "permit_consume_marker_bytes_digest": "sha256:" + hashlib.sha256(marker_payload).hexdigest(),
            "permit_consume_marker_self_digest": marker["self_digest"],
            "permit_digest": phase_permit._permit_digest,
            "permit_envelope_bytes_digest": intent["permit_envelope_bytes_digest"],
            "publication_bitmap": {},
            "record_type": "stage_d_e4_first_reservation_journal_v1",
            "schema_version": 1,
            "self_digest": "",
            "single_use_nonce_digest": intent["single_use_nonce_digest"],
        }
        journal_body = dict(journal)
        journal_body.pop("self_digest")
        journal["self_digest"] = "sha256:" + hashlib.sha256(_canonical(journal_body)).hexdigest()
        journal_payload = _canonical(journal)
        root_fd = _open_private_root(ledger_root)
        try:
            journal_name = f"{namespace}.first-reservation-journal.v1.json"
            marker_name = f"{namespace}.phase-permit-consume-marker.v1.json"
            existing_journal = _read_named_payload(root_fd, journal_name)
            if existing_journal is None:
                _publish_payload(root_fd, journal_name, journal_payload, replace=False)
            else:
                try:
                    recovered_journal = json.loads(existing_journal.decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError) as error:
                    raise ExecutionLedgerError("first e4 reservation journal is invalid") from error
                if (
                    type(recovered_journal) is not dict
                    or _canonical(recovered_journal) != existing_journal
                    or set(recovered_journal) != set(journal)
                    or any(recovered_journal.get(field) != journal[field] for field in (
                        "authority_expected_previous_head", "authority_prepare_record_digest",
                        "authority_prepare_token_digest", "authority_reserved_next_head",
                        "candidate_digest", "core_digest", "first_reservation_intent_digest",
                        "issue_event_digest", "permit_consume_marker_bytes_digest",
                        "permit_consume_marker_self_digest", "permit_digest",
                        "permit_envelope_bytes_digest", "record_type", "schema_version",
                        "single_use_nonce_digest",
                    ))
                ):
                    raise ExecutionLedgerError("first e4 reservation journal replay drifted")
                journal = recovered_journal
                journal_payload = existing_journal
            _e4_first_reservation_failpoint("journal-prepared")
            journal_states = (
                "prepared", "marker-planned", "marker-temp-created",
                "marker-bytes-fsynced", "marker-linked", "marker-directory-fsynced",
                "permit-consumed", "authority-committed", "publishing", "finalized",
            )

            def persist_journal_state(state: str) -> None:
                nonlocal journal_payload
                if state not in journal_states or journal.get("journal_state") not in journal_states:
                    raise ExecutionLedgerError("first e4 reservation journal state is invalid")
                if journal_states.index(str(journal["journal_state"])) < journal_states.index(state):
                    journal.update(journal_state=state, self_digest="")
                    journal_body = dict(journal)
                    journal_body.pop("self_digest")
                    journal["self_digest"] = "sha256:" + hashlib.sha256(
                        _canonical(journal_body)
                    ).hexdigest()
                    journal_payload = _canonical(journal)
                    _publish_payload(root_fd, journal_name, journal_payload, replace=True)
                _e4_first_reservation_failpoint(state)

            persist_journal_state("marker-planned")
            existing_marker = _read_named_payload(root_fd, marker_name)
            if existing_marker is None:
                _publish_payload(
                    root_fd, marker_name, marker_payload, replace=False,
                    durable_prefix=persist_journal_state,
                )
            elif existing_marker != marker_payload:
                raise ExecutionLedgerError("first e4 reservation consume marker drifted")
            else:
                for state_name in (
                    "marker-temp-created", "marker-bytes-fsynced", "marker-linked",
                    "marker-directory-fsynced",
                ):
                    persist_journal_state(state_name)
            persist_journal_state("permit-consumed")
        finally:
            os.close(root_fd)
        committed = authority.commit_e4_first_reservation(
            prepare_token=prepared["prepare_token"], candidate=candidate
        )
        root_fd = _open_private_root(ledger_root)
        try:
            journal.update(
                commit_event_digest=committed["commit_event_digest"],
                committed_at_utc=committed["committed_at_utc"],
            )
            persist_journal_state("authority-committed")
        finally:
            os.close(root_fd)
        root_fd = _open_private_root(ledger_root)
        try:
            persist_journal_state("publishing")
        finally:
            os.close(root_fd)
    current = load_execution_ledger(
        root=ledger_root, experiment_generation=generation, authorization_phase=phase
    )
    if current["permit_digest"] is None:
        bind_execution_phase_permit(
            root=ledger_root,
            experiment_generation=generation,
            authorization_phase=phase,
            permit_digest=phase_permit._permit_digest,
        )
        current = load_execution_ledger(
            root=ledger_root, experiment_generation=generation, authorization_phase=phase
        )
    if current["permit_digest"] != phase_permit._permit_digest:
        raise ExecutionLedgerError("first e4 reservation bound permit drifted")
    if not current["attempts"]:
        reserved = _reserve_attempt(
            root=ledger_root,
            experiment_generation=generation,
            authorization_phase=phase,
            slot_id=slot_id,
            permit_digest=phase_permit._permit_digest,
            evidence_root_digest=evidence_root_digest,
            _first_reservation_capability=_FIRST_E4_RESERVATION_CAPABILITY,
        )
    else:
        reserved = dict(current["attempts"][0])
        if (
            reserved.get("slot_id") != slot_id
            or reserved.get("permit_digest") != phase_permit._permit_digest
            or reserved.get("evidence_root_digest") != evidence_root_digest
        ):
            raise ExecutionLedgerError("first e4 reservation local replay drifted")
    _e4_first_reservation_failpoint("local-published")
    if authority is not None and candidate_payload is not None and journal_payload is not None:
        root_fd = _open_private_root(ledger_root)
        try:
            name = f"{namespace}.json"
            final_state, final_snapshot = _read_canonical_file(root_fd, name)
            history_name, _snapshot, head_name, head_payload = _state_artifact_payloads(name, final_state)
            history_payload = _read_named_payload(root_fd, history_name) or b""
            journal = json.loads(journal_payload.decode("utf-8"))
            actual_final_digests = {
                "final_ledger_head_bytes_digest": "sha256:" + hashlib.sha256(head_payload).hexdigest(),
                "final_ledger_history_bytes_digest": "sha256:" + hashlib.sha256(history_payload).hexdigest(),
                "final_ledger_snapshot_bytes_digest": "sha256:" + hashlib.sha256(final_snapshot).hexdigest(),
            }
            if any(candidate[field] != value for field, value in actual_final_digests.items()):
                raise ExecutionLedgerError("first e4 reservation final artifacts escaped candidate")
            journal.update(
                commit_event_digest=committed["commit_event_digest"],
                committed_at_utc=committed["committed_at_utc"],
                **actual_final_digests,
                journal_state="finalized",
                publication_bitmap={
                    "active_state": True,
                    "ledger_head": True,
                    "ledger_history": True,
                    "ledger_snapshot": True,
                    "lock": True,
                    "permit_marker": True,
                },
                self_digest="",
            )
            journal_body = dict(journal)
            journal_body.pop("self_digest")
            journal["self_digest"] = "sha256:" + hashlib.sha256(_canonical(journal_body)).hexdigest()
            journal_payload = _canonical(journal)
            _publish_payload(root_fd, f"{namespace}.first-reservation-journal.v1.json", journal_payload, replace=True)
        finally:
            os.close(root_fd)
        _e4_first_reservation_failpoint("journal-finalized")
        history_journal = dict(journal)
        history_journal["publication_bitmap"] = {
            "active_state": True,
            "ledger_head": True,
            "ledger_history": True,
            "ledger_snapshot": True,
            "lock": True,
            "marker": True,
        }
        history_journal["self_digest"] = ""
        history_body = dict(history_journal)
        history_body.pop("self_digest")
        history_journal["self_digest"] = "sha256:" + hashlib.sha256(
            _canonical(history_body)
        ).hexdigest()
        history = authority.verify_e4_first_reservation_history({
            "canonical_candidate": base64.b64encode(candidate_payload).decode("ascii"),
            "canonical_envelope": base64.b64encode(phase_permit._canonical_envelope_bytes).decode("ascii"),
            "canonical_journal": base64.b64encode(_canonical(history_journal)).decode("ascii"),
            "operation": "verify_e4_first_reservation_history",
            "protocol": "stage-d-e4-phase-permit-wire-v1",
        })
        reserved = {**reserved, "history_proof_digest": history["history_proof_digest"]}
    return reserved


def reserve_first_e4_attempt(
    *,
    phase_permit: E4PhasePermit,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
) -> dict[str, object]:
    """Fresh-verify and consume one sealed permit for ordinal 1 only."""

    if type(phase_permit) is not E4PhasePermit:
        raise ExecutionLedgerError("first e4 reservation requires an exact sealed permit")
    try:
        from .authority_deployment import verify_e4_phase_permit

        verified = verify_e4_phase_permit(
            canonical_envelope=phase_permit._canonical_envelope_bytes
        )
    except Exception as error:
        raise ExecutionLedgerError("first e4 reservation permit verification failed") from error
    if type(verified) is not E4PhasePermit or verified._permit_digest != phase_permit._permit_digest:
        raise ExecutionLedgerError("first e4 reservation permit verification drifted")
    return _reserve_first_e4_attempt(
        phase_permit=verified,
        lock_root=lock_root,
        ledger_root=ledger_root,
        slot_id=slot_id,
        evidence_root_digest=evidence_root_digest,
        test_seam=False,
        test_authority=None,
    )


def _reserve_first_e4_attempt_for_test(
    *,
    phase_permit: E4PhasePermit,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
    authority: object,
    allow_test_seam: object,
) -> dict[str, object]:
    from .authority_deployment import _TestCompletionAuthority

    if allow_test_seam is not True or type(authority) is not _TestCompletionAuthority:
        raise ExecutionLedgerError("first e4 reservation test seam is disabled")
    return _reserve_first_e4_attempt(
        phase_permit=phase_permit,
        lock_root=lock_root,
        ledger_root=ledger_root,
        slot_id=slot_id,
        evidence_root_digest=evidence_root_digest,
        test_seam=True,
        test_authority=authority,
    )


def reserve_bound_e4_attempt(
    *,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
    replacement_of: int | None = None,
) -> dict[str, object]:
    """Reserve a later ordinal using only the permit already bound in the ledger."""

    if type(lock_root) is not type(Path(".")) or type(ledger_root) is not type(Path(".")):
        raise ExecutionLedgerError("bound e4 reservation roots are invalid")
    candidates: list[dict[str, object]] = []
    root_fd = _open_private_root(ledger_root)
    try:
        for candidate in os.listdir(root_fd):
            if re.fullmatch(r"[0-9a-f]{64}\.json", candidate) is None:
                continue
            try:
                state = _read_state(root_fd, candidate)
            except ExecutionLedgerError:
                continue
            if (
                state["schema_version"] == 2
                and state["phase_state"] == "open"
                and state["attempts"]
                and _is_digest(state["permit_digest"])
            ):
                candidates.append(state)
    finally:
        os.close(root_fd)
    if len(candidates) != 1:
        raise ExecutionLedgerError("bound e4 reservation ledger is ambiguous")
    state = candidates[0]
    return reserve_attempt(
        root=ledger_root,
        experiment_generation=str(state["experiment_generation"]),
        authorization_phase=str(state["authorization_phase"]),
        slot_id=slot_id,
        permit_digest=str(state["permit_digest"]),
        evidence_root_digest=evidence_root_digest,
        replacement_of=replacement_of,
    )


__all__ = [
    "EXECUTION_LEDGER_RECORD_TYPE",
    "ExecutionLedgerError",
    "GENERATION_MODEL_CALL_CAP",
    "SCREEN_ATTEMPT_RECORD_CAP",
    "SCREEN_MODEL_CALL_CAP",
    "close_execution_phase",
    "bind_execution_phase_permit",
    "commit_attempt",
    "create_execution_ledger",
    "load_execution_ledger",
    "mark_invocation_started",
    "open_execution_phase",
    "handoff_canary_to_screen",
    "recover_orphan_attempt",
    "recover_orphan_attempts",
    "reserve_bound_e4_attempt",
    "reserve_first_e4_attempt",
    "reserve_attempt",
]
