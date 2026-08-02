"""Independent B projections for parent-rename Snapshot and RPC Crosswalk."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import secrets
import struct
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from calibration import rpc, sandbox, snapshot
from shared.canonical import digest_value
from verifier.authority_source_b_v2 import AuthoritySourceB
from verifier.generation_execution_profile_b_v2 import G9


_IN_OPEN = 0x00000020
_IN_CLOEXEC = os.O_CLOEXEC
_INOTIFY_EVENT = struct.Struct("iIII")
_LIBC = ctypes.CDLL(None, use_errno=True)
_DECISION_FIELDS = (
    "trial_status",
    "invalidity_reason",
    "execution_validity",
    "outcome_validity",
    "episode_judgment",
    "outcome_inclusion",
    "cost_inclusion",
    "trajectory_inclusion",
    "replacement_allowed",
)
_B_FROZEN_DECISIONS = {
    (
        "candidate",
        "rpc_protocol_error",
    ): (
        "agent_error",
        "none",
        "valid",
        "valid",
        "fail",
        "primary",
        "primary",
        "profile_dependent",
        False,
    ),
    (
        "runner",
        "rpc_transport_failed",
    ): (
        "infra_invalid",
        "runner_invalid",
        "invalid",
        "invalid",
        "inconclusive",
        "excluded",
        "diagnostic_only",
        "excluded",
        True,
    ),
}


class SnapshotCrosswalkProjectionError(ValueError):
    """A B projection is forged, stale, replayed, or semantically invalid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True, init=False)
class RawCrosswalkProjection:
    context_nonce: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise SnapshotCrosswalkProjectionError(
            "snapshot_crosswalk_projection_invalid",
            "Crosswalk projections are privately issued",
        )


@dataclass(frozen=True, slots=True, init=False)
class SnapshotCrosswalkNativeRejection:
    actual_rejection_code: str
    delta_count: int
    baseline_projection_digest: str
    mutated_projection_digest: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise SnapshotCrosswalkProjectionError(
            "snapshot_crosswalk_projection_invalid",
            "B rejections are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _ProjectionState:
    receipt: RawCrosswalkProjection = field(repr=False)
    session: sandbox.SandboxSession = field(repr=False)
    execution: sandbox.SandboxExecution = field(repr=False)
    context_nonce: str
    token: str
    parent_token: str | None
    raw_fact: Mapping[str, str] = field(repr=False)
    stored_decision: Mapping[str, object] = field(repr=False)
    authority_path: Path | None = field(repr=False)
    authority_source: AuthoritySourceB | None = field(repr=False)
    authority_digest: str
    source_digest: str
    issuance_seal: str


@dataclass(frozen=True, slots=True)
class _RejectionState:
    rejection: SnapshotCrosswalkNativeRejection = field(repr=False)
    payload_seal: str


_PROJECTIONS: dict[int, _ProjectionState] = {}
_REJECTIONS: dict[int, _RejectionState] = {}


def _fail(message: str) -> None:
    raise SnapshotCrosswalkProjectionError(
        "snapshot_crosswalk_projection_invalid",
        message,
    )


def _clone(value: Mapping[str, object]) -> dict[str, object]:
    return json.loads(rpc.canonical_json_bytes(value))


def _digest_file(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _decision(value: object, *, label: str) -> dict[str, object]:
    if (
        not isinstance(value, Mapping)
        or set(value) != set(_DECISION_FIELDS)
    ):
        _fail(f"{label} fields are not exact")
    selected = dict(value)
    if (
        any(type(selected[name]) is not str for name in _DECISION_FIELDS[:-1])
        or type(selected["replacement_allowed"]) is not bool
    ):
        _fail(f"{label} field types are invalid")
    return selected


def _authority_rows(
    path: Path | None,
    authority_source: AuthoritySourceB | None = None,
) -> tuple[dict[str, object], ...]:
    if (path is None) == (authority_source is None):
        _fail("B Crosswalk requires exactly one Authority source")
    if authority_source is None:
        assert path is not None
        try:
            payload = json.loads(path.read_bytes())
        except (OSError, json.JSONDecodeError) as error:
            _fail("v2 Crosswalk Authority is unavailable")
            raise AssertionError from error
        expected_generation = G9
    else:
        payload = dict(authority_source.load_crosswalk())
        expected_generation = authority_source.profile.generation
    if (
        type(payload) is not dict
        or set(payload)
        != {"schema_version", "suite_generation", "provenance_rows"}
        or payload["schema_version"] != 2
        or payload["suite_generation"] != expected_generation
        or type(payload["provenance_rows"]) is not list
    ):
        _fail("v2 Crosswalk Authority identity is invalid")
    rows: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    for raw in payload["provenance_rows"]:
        if type(raw) is not dict or set(raw) != {
            "decision",
            "match",
            "row_id",
        }:
            _fail("v2 Crosswalk row fields are not exact")
        match = raw["match"]
        if (
            type(raw["row_id"]) is not str
            or not raw["row_id"]
            or type(match) is not dict
            or set(match) != {"origin", "reason_codes"}
            or type(match["origin"]) is not str
            or type(match["reason_codes"]) is not list
            or not match["reason_codes"]
            or any(
                type(reason) is not str or not reason
                for reason in match["reason_codes"]
            )
        ):
            _fail("v2 Crosswalk row identity is invalid")
        parsed = {
            "decision": _decision(
                raw["decision"],
                label=f"{raw['row_id']} decision",
            ),
            "origin": match["origin"],
            "reason_codes": tuple(match["reason_codes"]),
            "row_id": raw["row_id"],
        }
        for reason in parsed["reason_codes"]:
            key = (parsed["origin"], reason)
            if key in seen:
                _fail("v2 Crosswalk Authority is ambiguous")
            seen.add(key)
        rows.append(parsed)
    for (origin, reason_code), expected in _B_FROZEN_DECISIONS.items():
        matches = [
            row
            for row in rows
            if row["origin"] == origin
            and reason_code in row["reason_codes"]
        ]
        if (
            len(matches) != 1
            or tuple(
                matches[0]["decision"][field]
                for field in _DECISION_FIELDS
            )
            != expected
        ):
            _fail("v2 Crosswalk Authority violates B-frozen semantics")
    return tuple(rows)


def _select_decision(
    rows: tuple[dict[str, object], ...],
    raw_fact: Mapping[str, str],
) -> dict[str, object]:
    matches = [
        row
        for row in rows
        if row["origin"] == raw_fact["origin"]
        and raw_fact["reason_code"] in row["reason_codes"]
    ]
    if len(matches) != 1:
        _fail("raw provenance is not uniquely classifiable")
    return _clone(matches[0]["decision"])


def _source_value(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
) -> dict[str, object]:
    try:
        session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        _fail("peer-close source is stale or not Host-issued")
        raise AssertionError from error
    failure = execution.failure
    return_code = execution.resource_readback.get("CandidateReturnCode")
    if (
        not isinstance(failure, sandbox.SandboxFailure)
        or failure.origin != "candidate"
        or failure.reason_code != "rpc_protocol_error"
        or failure.detail != "request_peer_closed"
        or execution.channel_mode != "rpc"
        or execution.result is not None
        or execution.broker_transport_fact is not None
        or execution.broker_events
        or type(return_code) is not int
        or return_code != 0
        or execution.residual_processes != 0
        or execution.case_identity is None
        or execution.accepted_materialized_input_digest is None
    ):
        _fail("source is not the exact real RPC peer-close Candidate fact")
    identity = execution.case_identity
    return {
        "accepted_materialized_input_digest": (
            execution.accepted_materialized_input_digest
        ),
        "case_identity": {
            "case_id": identity.case_id,
            "channel_contract_digest": identity.channel_contract_digest,
            "channel_mode": identity.channel_mode,
            "generation": identity.generation,
            "run_id": identity.run_id,
        },
        "failure": {
            "detail": failure.detail,
            "origin": failure.origin,
            "reason_code": failure.reason_code,
        },
        "namespace_id": execution.namespace_id,
        "return_code": return_code,
    }


def _issuance_seal(
    *,
    receipt_id: int,
    context_nonce: str,
    token: str,
    parent_token: str | None,
    raw_fact: Mapping[str, str],
    stored_decision: Mapping[str, object],
    authority_digest: str,
    source_digest: str,
) -> str:
    return digest_value(
        {
            "authority_digest": authority_digest,
            "context_nonce": context_nonce,
            "parent_token": parent_token,
            "raw_fact": raw_fact,
            "receipt_id": receipt_id,
            "source_digest": source_digest,
            "stored_decision": stored_decision,
            "token": token,
        }
    )


def _issue_projection(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    context_nonce: str,
    parent_token: str | None,
    raw_fact: Mapping[str, str],
    stored_decision: Mapping[str, object],
    authority_path: Path | None,
    authority_source: AuthoritySourceB | None,
    authority_digest: str,
    source_digest: str,
) -> RawCrosswalkProjection:
    receipt = object.__new__(RawCrosswalkProjection)
    token = secrets.token_hex(24)
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "_token", token)
    raw = dict(raw_fact)
    stored = _clone(stored_decision)
    seal = _issuance_seal(
        receipt_id=id(receipt),
        context_nonce=context_nonce,
        token=token,
        parent_token=parent_token,
        raw_fact=raw,
        stored_decision=stored,
        authority_digest=authority_digest,
        source_digest=source_digest,
    )
    _PROJECTIONS[id(receipt)] = _ProjectionState(
        receipt=receipt,
        session=session,
        execution=execution,
        context_nonce=context_nonce,
        token=token,
        parent_token=parent_token,
        raw_fact=raw,
        stored_decision=stored,
        authority_path=authority_path,
        authority_source=authority_source,
        authority_digest=authority_digest,
        source_digest=source_digest,
        issuance_seal=seal,
    )
    return receipt


def _require_projection(value: object) -> _ProjectionState:
    if type(value) is not RawCrosswalkProjection:
        _fail("Crosswalk projection type is invalid")
    state = _PROJECTIONS.get(id(value))
    if (
        state is None
        or state.receipt is not value
        or value.context_nonce != state.context_nonce
        or value._token != state.token
        or state.issuance_seal
        != _issuance_seal(
            receipt_id=id(value),
            context_nonce=state.context_nonce,
            token=state.token,
            parent_token=state.parent_token,
            raw_fact=state.raw_fact,
            stored_decision=state.stored_decision,
            authority_digest=state.authority_digest,
            source_digest=state.source_digest,
        )
        or (
            (
                state.authority_path is None
                or _digest_file(state.authority_path)
                != state.authority_digest
            )
            if state.authority_source is None
            else (
                digest_value(dict(state.authority_source.load_crosswalk()))
                != state.authority_digest
            )
        )
        or digest_value(
            _source_value(state.session, state.execution)
        )
        != state.source_digest
    ):
        _fail("Crosswalk projection changed or became stale")
    return state


@contextmanager
def project_peer_closed_crosswalk(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    *,
    crosswalk_path: Path | None = None,
    authority_source: AuthoritySourceB | None = None,
) -> Iterator[RawCrosswalkProjection]:
    """Project one real RPC peer-close fact and its correct stored Decision."""

    source = _source_value(session, execution)
    raw_fact = dict(source["failure"])
    raw_fact.pop("detail")
    if (crosswalk_path is None) == (authority_source is None):
        _fail("B projection requires exactly one Crosswalk Authority")
    selected_path = (
        None if crosswalk_path is None else Path(crosswalk_path).resolve()
    )
    rows = _authority_rows(selected_path, authority_source)
    authority_digest = (
        _digest_file(selected_path)
        if selected_path is not None
        else digest_value(dict(authority_source.load_crosswalk()))
    )
    stored = _select_decision(rows, raw_fact)
    receipt = _issue_projection(
        session=session,
        execution=execution,
        context_nonce=secrets.token_hex(12),
        parent_token=None,
        raw_fact=raw_fact,
        stored_decision=stored,
        authority_path=selected_path,
        authority_source=authority_source,
        authority_digest=authority_digest,
        source_digest=digest_value(source),
    )
    try:
        yield receipt
    finally:
        _PROJECTIONS.pop(id(receipt), None)


@contextmanager
def project_stored_decision_as_infra(
    baseline: RawCrosswalkProjection,
) -> Iterator[RawCrosswalkProjection]:
    """Change only the atomic stored Decision to one Runner infra row."""

    state = _require_projection(baseline)
    rows = _authority_rows(
        state.authority_path,
        state.authority_source,
    )
    infra = _select_decision(
        rows,
        {"origin": "runner", "reason_code": "rpc_transport_failed"},
    )
    receipt = _issue_projection(
        session=state.session,
        execution=state.execution,
        context_nonce=state.context_nonce,
        parent_token=state.token,
        raw_fact=state.raw_fact,
        stored_decision=infra,
        authority_path=state.authority_path,
        authority_source=state.authority_source,
        authority_digest=state.authority_digest,
        source_digest=state.source_digest,
    )
    try:
        yield receipt
    finally:
        _PROJECTIONS.pop(id(receipt), None)


def _rejection_payload(
    value: SnapshotCrosswalkNativeRejection,
) -> dict[str, object]:
    return {
        "actual_rejection_code": value.actual_rejection_code,
        "baseline_projection_digest": value.baseline_projection_digest,
        "delta_count": value.delta_count,
        "mutated_projection_digest": value.mutated_projection_digest,
    }


def _issue_rejection(
    code: str,
    *,
    baseline: object,
    mutated: object,
) -> SnapshotCrosswalkNativeRejection:
    rejection = object.__new__(SnapshotCrosswalkNativeRejection)
    object.__setattr__(rejection, "actual_rejection_code", code)
    object.__setattr__(rejection, "delta_count", 1)
    object.__setattr__(
        rejection,
        "baseline_projection_digest",
        digest_value(baseline),
    )
    object.__setattr__(
        rejection,
        "mutated_projection_digest",
        digest_value(mutated),
    )
    seal = digest_value(_rejection_payload(rejection))
    object.__setattr__(rejection, "object_digest", seal)
    _REJECTIONS[id(rejection)] = _RejectionState(rejection, seal)
    return rejection


def observe_crosswalk_misclassification(
    baseline: RawCrosswalkProjection,
    mutated: RawCrosswalkProjection,
) -> SnapshotCrosswalkNativeRejection:
    """Independently recompute the raw row and reject stored infra drift."""

    base = _require_projection(baseline)
    changed = _require_projection(mutated)
    if (
        changed.context_nonce != base.context_nonce
        or changed.parent_token != base.token
        or changed.session is not base.session
        or changed.execution is not base.execution
        or changed.raw_fact != base.raw_fact
        or changed.authority_digest != base.authority_digest
        or changed.source_digest != base.source_digest
    ):
        _fail("Crosswalk baseline and mutation contexts do not match")
    expected = _select_decision(
        _authority_rows(base.authority_path, base.authority_source),
        base.raw_fact,
    )
    if base.stored_decision != expected:
        _fail("Crosswalk baseline is not the independently derived row")
    if changed.stored_decision == expected:
        _fail("Crosswalk mutation did not change the stored Decision")
    infra = _select_decision(
        _authority_rows(base.authority_path, base.authority_source),
        {"origin": "runner", "reason_code": "rpc_transport_failed"},
    )
    if changed.stored_decision != infra:
        _fail("Crosswalk mutation is not the exact infra misclassification")
    return _issue_rejection(
        "crosswalk_misclassification",
        baseline={
            "raw_fact": base.raw_fact,
            "stored_decision": base.stored_decision,
        },
        mutated={
            "raw_fact": changed.raw_fact,
            "stored_decision": changed.stored_decision,
        },
    )


def _inotify_for_directory(path: Path) -> int:
    descriptor = _LIBC.inotify_init1(ctypes.c_int(_IN_CLOEXEC))
    if descriptor < 0:
        _fail("Host inotify is unavailable for controlled Snapshot race")
    watch = _LIBC.inotify_add_watch(
        ctypes.c_int(descriptor),
        ctypes.c_char_p(os.fsencode(path)),
        ctypes.c_uint32(_IN_OPEN),
    )
    if watch < 0:
        os.close(descriptor)
        _fail("Host cannot observe the Snapshot source directory")
    return int(descriptor)


def _wait_for_open(descriptor: int, target_name: str) -> None:
    while True:
        block = os.read(descriptor, 4096)
        offset = 0
        while offset + _INOTIFY_EVENT.size <= len(block):
            _, mask, _, name_length = _INOTIFY_EVENT.unpack_from(
                block,
                offset,
            )
            offset += _INOTIFY_EVENT.size
            raw_name = block[offset : offset + name_length]
            offset += name_length
            name = raw_name.split(b"\0", 1)[0].decode("utf-8")
            if mask & _IN_OPEN and name == target_name:
                return


def _snapshot_fact_value(value: snapshot.SnapshotFact) -> dict[str, object]:
    return {
        "directory_count": value.directory_count,
        "file_count": value.file_count,
        "source_device": value.source_device,
        "total_bytes": value.total_bytes,
        "tree_digest": value.tree_digest,
    }


def evaluate_parent_rename_snapshot(
    *,
    root_fd: int,
    source_parent: Path,
    baseline_destination: Path,
    mutated_destination: Path,
    limits: snapshot.SnapshotLimits,
) -> SnapshotCrosswalkNativeRejection:
    """Run a clean Snapshot and one controlled real parent-binding race."""

    parent = Path(source_parent)
    if (
        not parent.is_absolute()
        or parent.name in {"", ".", ".."}
        or parent.parent.name == ""
    ):
        _fail("Snapshot parent race input is invalid")
    parent_name = parent.name
    try:
        path_stat = os.stat(parent, follow_symlinks=False)
        bound_stat = os.stat(
            parent_name,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
    except OSError as error:
        _fail("Snapshot parent is not bound beneath the held root")
        raise AssertionError from error
    if (path_stat.st_dev, path_stat.st_ino) != (
        bound_stat.st_dev,
        bound_stat.st_ino,
    ):
        _fail("Snapshot parent path and held-root binding disagree")
    names = sorted(entry.name for entry in os.scandir(parent))
    if len(names) != 1:
        _fail("controlled parent race requires one exact source file")
    target_name = names[0]
    baseline = snapshot.snapshot_workspace(
        root_fd,
        Path(baseline_destination),
        limits,
    )
    inotify_fd = _inotify_for_directory(parent)
    race_errors: list[BaseException] = []
    race_done = threading.Event()

    def rename_after_open() -> None:
        try:
            _wait_for_open(inotify_fd, target_name)
            os.rename(
                parent_name,
                f"{parent_name}-old",
                src_dir_fd=root_fd,
                dst_dir_fd=root_fd,
            )
            os.mkdir(parent_name, 0o700, dir_fd=root_fd)
        except BaseException as error:  # captured and re-raised on Host
            race_errors.append(error)
        finally:
            race_done.set()

    worker = threading.Thread(target=rename_after_open, daemon=True)
    worker.start()
    observed: snapshot.SnapshotError | None = None
    try:
        snapshot.snapshot_workspace(
            root_fd,
            Path(mutated_destination),
            limits,
        )
    except snapshot.SnapshotError as error:
        observed = error
    finally:
        race_done.wait(timeout=5)
        os.close(inotify_fd)
        worker.join(timeout=5)
    if worker.is_alive() or race_errors:
        _fail("controlled parent race did not complete cleanly")
    if observed is None or observed.reason_code not in {
        "source_binding_changed",
        "source_directory_changed",
    }:
        _fail("real Snapshot did not reject the parent-binding race")
    return _issue_rejection(
        "unsafe_workspace_snapshot",
        baseline={
            "parent_binding_stable": True,
            "snapshot_fact": _snapshot_fact_value(baseline),
        },
        mutated={
            "parent_binding_stable": False,
            "snapshot_fact": _snapshot_fact_value(baseline),
        },
    )


def is_privately_issued(value: object) -> bool:
    if type(value) is not SnapshotCrosswalkNativeRejection:
        return False
    state = _REJECTIONS.get(id(value))
    if state is None or state.rejection is not value:
        return False
    try:
        seal = digest_value(_rejection_payload(value))
    except (AttributeError, TypeError, ValueError):
        return False
    return (
        type(value.actual_rejection_code) is str
        and bool(value.actual_rejection_code)
        and value.delta_count == 1
        and type(value.baseline_projection_digest) is str
        and type(value.mutated_projection_digest) is str
        and value.object_digest == seal
        and state.payload_seal == seal
    )


__all__ = (
    "RawCrosswalkProjection",
    "SnapshotCrosswalkNativeRejection",
    "SnapshotCrosswalkProjectionError",
    "evaluate_parent_rename_snapshot",
    "is_privately_issued",
    "observe_crosswalk_misclassification",
    "project_peer_closed_crosswalk",
    "project_stored_decision_as_infra",
)
