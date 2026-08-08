"""Persistent dormant generation/phase execution ledger for Stage-D e4."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path
from typing import Callable, Mapping

from .external_execution_lock import E4_GENERATION
from .generation_termination import authority_root


EXECUTION_LEDGER_RECORD_TYPE = "stage_d_generation_phase_execution_ledger_v1"
SCREEN_MODEL_CALL_CAP = 40
GENERATION_MODEL_CALL_CAP = 41
SCREEN_ATTEMPT_RECORD_CAP = 80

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

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,255}$")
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
        "revision",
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
    }
)


class ExecutionLedgerError(ValueError):
    """Ledger state is unsafe, inconsistent, exhausted, or closed."""


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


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


def _namespace(experiment_generation: str, authorization_phase: str) -> str:
    if experiment_generation != E4_GENERATION:
        raise ExecutionLedgerError("execution ledger generation is invalid")
    if authorization_phase not in {"canary", "screen"}:
        raise ExecutionLedgerError("execution ledger phase is invalid")
    digest = hashlib.sha256(
        f"{experiment_generation}\0{authorization_phase}".encode("utf-8")
    ).hexdigest()
    return digest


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
        or _IDENTIFIER.fullmatch(attempt["slot_id"]) is None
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
    if attempt["state"] == "reserved":
        if any(attempt[field] is not None for field in ("popen_attempted", "outcome", "failure_stage", "proof_digest", "receipt_digest", "diagnostic_digest")):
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
            ):
                raise ExecutionLedgerError("committed pre-Popen failure is invalid")
        elif attempt["popen_attempted"] is not True:
            raise ExecutionLedgerError("committed started attempt is invalid")
        elif attempt["outcome"] == "success":
            if (
                attempt["failure_stage"] is not None
                or attempt["proof_digest"] is not None
                or not _is_digest(attempt["receipt_digest"])
            ):
                raise ExecutionLedgerError("committed success is invalid")
        elif attempt["outcome"] == "crash_orphan_failure":
            if (
                attempt["failure_stage"] != "crash-orphan"
                or attempt["proof_digest"] is not None
                or attempt["receipt_digest"] is not None
            ):
                raise ExecutionLedgerError("committed orphan recovery is invalid")
        elif attempt["outcome"] not in _STARTED_FAILURES or attempt["failure_stage"] is None:
            raise ExecutionLedgerError("committed started failure is invalid")
    return attempt


def _validate_state(value: object) -> dict[str, object]:
    if type(value) is not dict or set(value) != _FIELDS:
        raise ExecutionLedgerError("execution ledger fields are not closed")
    state = value.copy()
    if (
        state["record_type"] != EXECUTION_LEDGER_RECORD_TYPE
        or state["schema_version"] != 1
        or state["experiment_generation"] != E4_GENERATION
        or state["authorization_phase"] not in {"canary", "screen"}
        or state["phase_state"] not in {"unopened", "open", "closed"}
        or type(state["schedule_slots"]) is not list
        or not state["schedule_slots"]
        or len(set(state["schedule_slots"])) != len(state["schedule_slots"])
        or any(type(slot) is not str or _IDENTIFIER.fullmatch(slot) is None for slot in state["schedule_slots"])
        or not _is_digest(state["schedule_digest"])
        or not _is_digest(state["permit_digest"])
        or type(state["generation_call_count_before_phase"]) is not int
        or state["generation_call_count_before_phase"]
        != (0 if state["authorization_phase"] == "canary" else 1)
        or type(state["revision"]) is not int
        or state["revision"] < 1
        or not _is_digest(state["self_digest"])
    ):
        raise ExecutionLedgerError("execution ledger is invalid")
    if state["self_digest"] != _self_digest(state):
        raise ExecutionLedgerError("execution ledger self digest is invalid")
    if type(state["attempts"]) is not list:
        raise ExecutionLedgerError("execution ledger attempts are invalid")
    attempts = [_validate_attempt(item, index) for index, item in enumerate(state["attempts"], 1)]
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


def _read_state(root_fd: int, name: str) -> dict[str, object]:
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
        return _validate_state(decoded)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ExecutionLedgerError("execution ledger cannot be read safely") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _write_state(root_fd: int, name: str, state: Mapping[str, object], *, create: bool) -> dict[str, object]:
    value = dict(state)
    value["self_digest"] = _self_digest(value)
    value = _validate_state(value)
    payload = _canonical(value)
    if create:
        try:
            os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise ExecutionLedgerError("execution ledger namespace already exists")
    temp_name = f".{name}.{secrets.token_hex(16)}.tmp"
    fd = -1
    try:
        fd = os.open(
            temp_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=root_fd,
        )
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError
            offset += written
        os.fsync(fd)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1 or info.st_size != len(payload):
            raise OSError
        os.close(fd)
        fd = -1
        os.replace(temp_name, name, src_dir_fd=root_fd, dst_dir_fd=root_fd)
        temp_name = ""
        os.fsync(root_fd)
        return _read_state(root_fd, name)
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
    permit_digest: str,
    generation_call_count_before_phase: int,
) -> dict[str, object]:
    if type(schedule_slots) is not tuple or not schedule_slots or len(set(schedule_slots)) != len(schedule_slots):
        raise ExecutionLedgerError("execution ledger schedule is invalid")
    if any(type(slot) is not str or _IDENTIFIER.fullmatch(slot) is None for slot in schedule_slots):
        raise ExecutionLedgerError("execution ledger schedule is invalid")
    if not _is_digest(schedule_digest) or not _is_digest(permit_digest):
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
            "schema_version": 1,
            "experiment_generation": experiment_generation,
            "authorization_phase": authorization_phase,
            "phase_state": "unopened",
            "schedule_slots": list(schedule_slots),
            "schedule_digest": schedule_digest,
            "permit_digest": permit_digest,
            "generation_call_count_before_phase": generation_call_count_before_phase,
            "attempt_record_count": 0,
            "conservative_model_call_count": 0,
            "generation_conservative_model_call_count": generation_call_count_before_phase,
            "next_attempt_ordinal": 1,
            "attempts": [],
            "revision": 1,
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
) -> dict[str, object]:
    def action(root_fd: int, name: str) -> dict[str, object]:
        state = _read_state(root_fd, name)
        mutate(state)
        state["revision"] = int(state["revision"]) + 1
        return _write_state(root_fd, name, state, create=False)

    return _locked(root, experiment_generation, authorization_phase, action)  # type: ignore[return-value]


def open_execution_phase(*, root: Path | None, experiment_generation: str, authorization_phase: str) -> dict[str, object]:
    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "unopened":
            raise ExecutionLedgerError("execution phase cannot be opened")
        state["phase_state"] = "open"

    return _transition(root=root, experiment_generation=experiment_generation, authorization_phase=authorization_phase, mutate=mutate)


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
    reserved: dict[str, object] = {}

    def mutate(state: dict[str, object]) -> None:
        nonlocal reserved
        if state["phase_state"] != "open":
            raise ExecutionLedgerError("execution phase is not open")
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
        }
        state["attempts"].append(reserved)
        state["attempt_record_count"] = len(state["attempts"])
        state["next_attempt_ordinal"] = ordinal + 1

    _transition(root=root, experiment_generation=experiment_generation, authorization_phase=authorization_phase, mutate=mutate)
    return reserved.copy()


def mark_invocation_started(*, root: Path | None, experiment_generation: str, authorization_phase: str, attempt_ordinal: int) -> dict[str, object]:
    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open":
            raise ExecutionLedgerError("execution phase is not open")
        if type(attempt_ordinal) is not int or not 1 <= attempt_ordinal <= len(state["attempts"]):
            raise ExecutionLedgerError("execution attempt ordinal is invalid")
        attempt = state["attempts"][attempt_ordinal - 1]
        if attempt["state"] != "reserved" or attempt["invocation_started"] is not None:
            raise ExecutionLedgerError("execution attempt cannot start")
        phase_cap = 1 if authorization_phase == "canary" else SCREEN_MODEL_CALL_CAP
        if state["conservative_model_call_count"] >= phase_cap or state["generation_conservative_model_call_count"] >= GENERATION_MODEL_CALL_CAP:
            raise ExecutionLedgerError("execution ledger model call cap exhausted")
        attempt["invocation_started"] = True
        state["conservative_model_call_count"] = int(state["conservative_model_call_count"]) + 1
        state["generation_conservative_model_call_count"] = int(state["generation_conservative_model_call_count"]) + 1

    return _transition(root=root, experiment_generation=experiment_generation, authorization_phase=authorization_phase, mutate=mutate)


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
    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open" or type(attempt_ordinal) is not int or not 1 <= attempt_ordinal <= len(state["attempts"]):
            raise ExecutionLedgerError("execution attempt cannot be committed")
        attempt = state["attempts"][attempt_ordinal - 1]
        if attempt["state"] != "reserved" or type(invocation_started) is not bool or type(popen_attempted) is not bool:
            raise ExecutionLedgerError("execution attempt cannot be committed")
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

    return _transition(root=root, experiment_generation=experiment_generation, authorization_phase=authorization_phase, mutate=mutate)


def recover_orphan_attempts(*, root: Path | None, experiment_generation: str, authorization_phase: str) -> tuple[int, ...]:
    recovered: list[int] = []

    def mutate(state: dict[str, object]) -> None:
        phase_cap = 1 if authorization_phase == "canary" else SCREEN_MODEL_CALL_CAP
        for attempt in state["attempts"]:
            if attempt["state"] != "reserved":
                continue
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
                }
            )
            recovered.append(int(attempt["attempt_ordinal"]))

    _transition(root=root, experiment_generation=experiment_generation, authorization_phase=authorization_phase, mutate=mutate)
    return tuple(recovered)


def close_execution_phase(*, root: Path | None, experiment_generation: str, authorization_phase: str) -> dict[str, object]:
    def mutate(state: dict[str, object]) -> None:
        if state["phase_state"] != "open" or any(item["state"] != "committed" for item in state["attempts"]):
            raise ExecutionLedgerError("execution phase cannot be closed")
        state["phase_state"] = "closed"

    return _transition(root=root, experiment_generation=experiment_generation, authorization_phase=authorization_phase, mutate=mutate)


__all__ = [
    "EXECUTION_LEDGER_RECORD_TYPE",
    "ExecutionLedgerError",
    "GENERATION_MODEL_CALL_CAP",
    "SCREEN_ATTEMPT_RECORD_CAP",
    "SCREEN_MODEL_CALL_CAP",
    "close_execution_phase",
    "commit_attempt",
    "create_execution_ledger",
    "load_execution_ledger",
    "mark_invocation_started",
    "open_execution_phase",
    "recover_orphan_attempts",
    "reserve_attempt",
]
