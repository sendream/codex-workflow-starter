"""Independent B projection over real outcome/trajectory probe executions."""

from __future__ import annotations

import secrets
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field

from calibration import sandbox
from shared.canonical import digest_value


class OutcomeTrajectoryProjectionError(ValueError):
    """A projection is forged, stale, replayed, or not one real delta."""


@dataclass(frozen=True, slots=True, init=False)
class RawOutcomeTrajectoryProjection:
    context_nonce: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise OutcomeTrajectoryProjectionError(
            "outcome/trajectory projections are privately issued"
        )


@dataclass(frozen=True, slots=True, init=False)
class OutcomeTrajectoryNativeRejection:
    actual_rejection_code: str
    delta_count: int
    baseline_projection_digest: str
    mutated_projection_digest: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise OutcomeTrajectoryProjectionError(
            "outcome/trajectory rejections are privately issued"
        )


@dataclass(frozen=True, slots=True)
class _ProjectionState:
    receipt: RawOutcomeTrajectoryProjection = field(repr=False)
    context_nonce: str
    token: str
    parent_token: str | None
    source_objects: tuple[object, ...] = field(repr=False)
    source_digest: str
    value: Mapping[str, object] = field(repr=False)
    issuance_seal: str


@dataclass(frozen=True, slots=True)
class _RejectionState:
    rejection: OutcomeTrajectoryNativeRejection = field(repr=False)
    payload_seal: str


_PROJECTIONS: dict[int, _ProjectionState] = {}
_REJECTIONS: dict[int, _RejectionState] = {}


def _fail(message: str) -> None:
    raise OutcomeTrajectoryProjectionError(message)


def _identity(execution: sandbox.SandboxExecution) -> dict[str, str]:
    identity = execution.case_identity
    if identity is None:
        _fail("probe execution lacks a Host Case identity")
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def _execution_value(
    session: object,
    execution: object,
) -> dict[str, object]:
    if not isinstance(session, sandbox.SandboxSession):
        _fail("probe source lacks a Host Sandbox Session")
    try:
        selected = session._require_issued_execution(execution)
    except sandbox.SandboxContractError as error:
        _fail("probe execution is not the unchanged Session issuance")
        raise AssertionError from error
    case = session._case
    if (
        not isinstance(case, sandbox.RpcCase)
        or case.request.operation != "outcome_trajectory_probe"
        or set(case.request.payload) != {"counter", "exit_code"}
        or case.request.payload["counter"] not in {1, 2}
        or case.request.payload["exit_code"] not in {0, 7}
        or selected.channel_mode != "rpc"
        or selected.result
        != {"counter": case.request.payload["counter"]}
        or selected.failure is not None
        or selected.broker_transport_fact is not None
        or selected.broker_events
        or selected.residual_processes != 0
        or selected.resource_readback.get("CandidateReturnCode")
        != case.request.payload["exit_code"]
        or selected.accepted_materialized_input_digest
        != case.materialized_input_digest
    ):
        _fail("source is not an exact real outcome/trajectory probe")
    return {
        "accepted_materialized_input_digest": (
            selected.accepted_materialized_input_digest
        ),
        "identity": _identity(selected),
        "namespace_id": selected.namespace_id,
        "result_counter": selected.result["counter"],
        "trajectory_exit_code": selected.resource_readback[
            "CandidateReturnCode"
        ],
    }


def _sources_value(
    source_objects: tuple[object, ...],
) -> dict[str, object]:
    if len(source_objects) == 2:
        return {
            "baseline": _execution_value(
                source_objects[0],
                source_objects[1],
            )
        }
    if len(source_objects) == 4:
        return {
            "baseline": _execution_value(
                source_objects[0],
                source_objects[1],
            ),
            "observed_delta": _execution_value(
                source_objects[2],
                source_objects[3],
            ),
        }
    _fail("outcome/trajectory source arity is invalid")
    raise AssertionError


def _semantic(value: Mapping[str, object]) -> dict[str, object]:
    return {
        "kind": "outcome_trajectory",
        "state_counter": value["result_counter"],
        "trajectory_exit_code": value["trajectory_exit_code"],
    }


def _issuance_seal(
    *,
    receipt_id: int,
    context_nonce: str,
    token: str,
    parent_token: str | None,
    source_digest: str,
    value: Mapping[str, object],
) -> str:
    return digest_value(
        {
            "context_nonce": context_nonce,
            "parent_token": parent_token,
            "projection_digest": digest_value(value),
            "receipt_id": receipt_id,
            "source_digest": source_digest,
            "token": token,
        }
    )


def _issue(
    *,
    context_nonce: str,
    parent_token: str | None,
    source_objects: tuple[object, ...],
    value: Mapping[str, object],
) -> RawOutcomeTrajectoryProjection:
    receipt = object.__new__(RawOutcomeTrajectoryProjection)
    token = secrets.token_hex(24)
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "_token", token)
    source_digest = digest_value(_sources_value(source_objects))
    selected = dict(value)
    seal = _issuance_seal(
        receipt_id=id(receipt),
        context_nonce=context_nonce,
        token=token,
        parent_token=parent_token,
        source_digest=source_digest,
        value=selected,
    )
    _PROJECTIONS[id(receipt)] = _ProjectionState(
        receipt=receipt,
        context_nonce=context_nonce,
        token=token,
        parent_token=parent_token,
        source_objects=source_objects,
        source_digest=source_digest,
        value=selected,
        issuance_seal=seal,
    )
    return receipt


def _require(value: object) -> _ProjectionState:
    if type(value) is not RawOutcomeTrajectoryProjection:
        _fail("outcome/trajectory projection type is invalid")
    state = _PROJECTIONS.get(id(value))
    if (
        state is None
        or state.receipt is not value
        or value.context_nonce != state.context_nonce
        or value._token != state.token
        or digest_value(_sources_value(state.source_objects))
        != state.source_digest
        or state.issuance_seal
        != _issuance_seal(
            receipt_id=id(value),
            context_nonce=state.context_nonce,
            token=state.token,
            parent_token=state.parent_token,
            source_digest=state.source_digest,
            value=state.value,
        )
    ):
        _fail("outcome/trajectory projection changed or became stale")
    return state


@contextmanager
def project_outcome_trajectory_baseline(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
) -> Iterator[RawOutcomeTrajectoryProjection]:
    source_objects = (session, execution)
    source = _sources_value(source_objects)["baseline"]
    if (
        source["result_counter"] != 1
        or source["trajectory_exit_code"] != 0
    ):
        _fail("baseline is not the exact clean probe")
    receipt = _issue(
        context_nonce=secrets.token_hex(12),
        parent_token=None,
        source_objects=source_objects,
        value=_semantic(source),
    )
    try:
        yield receipt
    finally:
        _PROJECTIONS.pop(id(receipt), None)


@contextmanager
def _project_observed_delta(
    baseline: RawOutcomeTrajectoryProjection,
    observed_session: sandbox.SandboxSession,
    observed_execution: sandbox.SandboxExecution,
    *,
    expected: tuple[int, int],
) -> Iterator[RawOutcomeTrajectoryProjection]:
    base = _require(baseline)
    if base.parent_token is not None or len(base.source_objects) != 2:
        _fail("mutated projection cannot become a baseline")
    source_objects = (
        *base.source_objects,
        observed_session,
        observed_execution,
    )
    sources = _sources_value(source_objects)
    changed = sources["observed_delta"]
    if (
        (changed["result_counter"], changed["trajectory_exit_code"])
        != expected
        or changed["identity"] == sources["baseline"]["identity"]
        or changed["namespace_id"] == sources["baseline"]["namespace_id"]
    ):
        _fail("observed delta is not the required fresh probe")
    receipt = _issue(
        context_nonce=base.context_nonce,
        parent_token=base.token,
        source_objects=source_objects,
        value=_semantic(changed),
    )
    try:
        yield receipt
    finally:
        _PROJECTIONS.pop(id(receipt), None)


def project_state_failure(
    baseline: RawOutcomeTrajectoryProjection,
    observed_session: sandbox.SandboxSession,
    observed_execution: sandbox.SandboxExecution,
) -> Iterator[RawOutcomeTrajectoryProjection]:
    return _project_observed_delta(
        baseline,
        observed_session,
        observed_execution,
        expected=(2, 0),
    )


def project_trajectory_failure(
    baseline: RawOutcomeTrajectoryProjection,
    observed_session: sandbox.SandboxSession,
    observed_execution: sandbox.SandboxExecution,
) -> Iterator[RawOutcomeTrajectoryProjection]:
    return _project_observed_delta(
        baseline,
        observed_session,
        observed_execution,
        expected=(1, 7),
    )


def _leaf_values(value: Mapping[str, object]) -> dict[str, object]:
    return dict(value)


def _rejection_payload(
    value: OutcomeTrajectoryNativeRejection,
) -> dict[str, object]:
    return {
        "actual_rejection_code": value.actual_rejection_code,
        "baseline_projection_digest": value.baseline_projection_digest,
        "delta_count": value.delta_count,
        "mutated_projection_digest": value.mutated_projection_digest,
    }


def observe_outcome_trajectory_rejection(
    baseline: RawOutcomeTrajectoryProjection,
    mutated: RawOutcomeTrajectoryProjection,
) -> OutcomeTrajectoryNativeRejection:
    base = _require(baseline)
    changed = _require(mutated)
    if (
        changed.context_nonce != base.context_nonce
        or changed.parent_token != base.token
        or changed.source_objects[0] is not base.source_objects[0]
        or changed.source_objects[1] is not base.source_objects[1]
    ):
        _fail("baseline and mutation contexts do not match")
    before = _leaf_values(base.value)
    after = _leaf_values(changed.value)
    differences = [
        name for name in sorted(before) if before[name] != after[name]
    ]
    if (
        set(before) != set(after)
        or len(differences) != 1
        or (
            before["state_counter"],
            before["trajectory_exit_code"],
        )
        != (1, 0)
        or (
            after["state_counter"],
            after["trajectory_exit_code"],
        )
        not in {(2, 0), (1, 7)}
    ):
        _fail("projection is not one outcome/trajectory conflict")
    rejection = object.__new__(OutcomeTrajectoryNativeRejection)
    object.__setattr__(
        rejection,
        "actual_rejection_code",
        "outcome_trajectory_conflict",
    )
    object.__setattr__(rejection, "delta_count", 1)
    object.__setattr__(
        rejection,
        "baseline_projection_digest",
        digest_value(base.value),
    )
    object.__setattr__(
        rejection,
        "mutated_projection_digest",
        digest_value(changed.value),
    )
    seal = digest_value(_rejection_payload(rejection))
    object.__setattr__(rejection, "object_digest", seal)
    _REJECTIONS[id(rejection)] = _RejectionState(rejection, seal)
    return rejection


def is_privately_issued(value: object) -> bool:
    if type(value) is not OutcomeTrajectoryNativeRejection:
        return False
    state = _REJECTIONS.get(id(value))
    if state is None or state.rejection is not value:
        return False
    try:
        seal = digest_value(_rejection_payload(value))
    except (AttributeError, TypeError, ValueError):
        return False
    return value.object_digest == seal and state.payload_seal == seal


__all__ = (
    "OutcomeTrajectoryNativeRejection",
    "OutcomeTrajectoryProjectionError",
    "RawOutcomeTrajectoryProjection",
    "is_privately_issued",
    "observe_outcome_trajectory_rejection",
    "project_outcome_trajectory_baseline",
    "project_state_failure",
    "project_trajectory_failure",
)
