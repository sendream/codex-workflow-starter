"""B-owned private projections for raw Formal Host Broker lifecycle facts."""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field

from calibration import host_broker, rpc
from shared.canonical import digest_value


class LifecycleProjectionError(ValueError):
    """A lifecycle receipt, projection or native rejection is invalid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True, init=False)
class RawLifecycleProjection:
    """Opaque context-bound receipt for one exact BrokerExchange projection."""

    context_nonce: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise LifecycleProjectionError(
            "lifecycle_projection_invalid",
            "raw lifecycle projections are privately issued",
        )


@dataclass(frozen=True, slots=True, init=False)
class LifecycleNativeRejection:
    actual_rejection_code: str
    delta_count: int
    baseline_projection_digest: str
    mutated_projection_digest: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise LifecycleProjectionError(
            "lifecycle_projection_invalid",
            "lifecycle rejections are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _ProjectionState:
    receipt: RawLifecycleProjection = field(repr=False)
    context_nonce: str
    exchange: host_broker.BrokerExchange = field(repr=False)
    transport_fact: host_broker.BrokerTransportFact = field(repr=False)
    events: tuple[host_broker.HostBrokerEvent, ...] = field(repr=False)
    exchange_seal: str
    projection_value: Mapping[str, object] = field(repr=False)
    parent_token: str | None
    source_tokens: tuple[str, ...]
    issuance_seal: str


@dataclass(frozen=True, slots=True)
class _RejectionState:
    rejection: LifecycleNativeRejection = field(repr=False)
    payload_seal: str


_PROJECTIONS: dict[str, _ProjectionState] = {}
_ISSUED: dict[int, str] = {}
_REJECTIONS: dict[int, _RejectionState] = {}


def _fail(code: str, message: str) -> None:
    raise LifecycleProjectionError(code, message)


def _wire_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _identity_value(identity: host_broker.CaseIdentity) -> dict[str, object]:
    if not isinstance(identity, host_broker.CaseIdentity):
        _fail("lifecycle_projection_invalid", "Case identity is not Host-issued")
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def _identity_digest(identity: host_broker.CaseIdentity) -> str:
    return digest_value(_identity_value(identity))


def _event_value(event: host_broker.HostBrokerEvent) -> dict[str, object]:
    if not isinstance(event, host_broker.HostBrokerEvent):
        _fail("lifecycle_projection_invalid", "Broker Event is not Host-issued")
    return {
        "disposition": event.disposition,
        "event_id": event.event_id,
        "policy_digest": event.policy_digest,
        "request_digest": event.request_digest,
        "request_kind": event.request_kind,
        "result_digest": event.result_digest,
    }


def _event_digest(event: host_broker.HostBrokerEvent) -> str:
    return _wire_digest(rpc.canonical_json_bytes(_event_value(event)))


def _transport_value(
    fact: host_broker.BrokerTransportFact,
) -> dict[str, object]:
    if not isinstance(fact, host_broker.BrokerTransportFact):
        _fail(
            "lifecycle_projection_invalid",
            "Broker Transport Fact is not Host-issued",
        )
    return {
        "broker_event_digests": list(fact.broker_event_digests),
        "failure_origin": fact.failure_origin,
        "frame_write_binding_digest": fact.frame_write_binding_digest,
        "frame_write_invocation_nonce": (
            fact.frame_write_invocation_nonce
        ),
        "frame_write_provenance_digest": (
            fact.frame_write_provenance_digest
        ),
        "host_selected_mode": fact.host_selected_mode,
        "identity": _identity_value(fact.identity),
        "intended_response_frame_digest": (
            fact.intended_response_frame_digest
        ),
        "intended_response_frame_size": fact.intended_response_frame_size,
        "reason_code": fact.reason_code,
        "request_bytes_digest": fact.request_bytes_digest,
        "request_bytes_size": fact.request_bytes_size,
        "request_state": fact.request_state,
        "response_bytes_written": fact.response_bytes_written,
        "response_state": fact.response_state,
    }


def _validate_transport(fact: host_broker.BrokerTransportFact) -> None:
    if _wire_digest(
        rpc.canonical_json_bytes(_transport_value(fact))
    ) != fact.object_digest:
        _fail(
            "lifecycle_projection_invalid",
            "Broker Transport Fact digest changed",
        )


def _exchange_value(exchange: host_broker.BrokerExchange) -> dict[str, object]:
    return {
        "events": [_event_value(event) for event in exchange.events],
        "request_bytes_digest": _wire_digest(exchange.request_bytes),
        "request_present": exchange.request_present,
        "response_bytes_digest": _wire_digest(exchange.response_bytes),
        "response_present": exchange.response_present,
        "result_digest": digest_value(exchange.result),
        "transport_fact": {
            **_transport_value(exchange.transport_fact),
            "object_digest": exchange.transport_fact.object_digest,
        },
    }


def _projection_value(exchange: host_broker.BrokerExchange) -> dict[str, object]:
    fact = exchange.transport_fact
    target = _identity_digest(fact.identity)
    return {
        "events": [
            {
                "event": _event_value(event),
                "source_identity_digest": target,
            }
            for event in exchange.events
        ],
        "response": (
            None
            if fact.intended_response_frame_digest is None
            else {
                "bytes_written": fact.response_bytes_written,
                "intended_frame_digest": (
                    fact.intended_response_frame_digest
                ),
                "intended_frame_size": (
                    fact.intended_response_frame_size
                ),
                "source_identity_digest": target,
            }
        ),
        "target_identity_digest": target,
        "transport_fact": {
            **_transport_value(fact),
            "object_digest": fact.object_digest,
        },
    }


def _clone(value: Mapping[str, object]) -> dict[str, object]:
    return json.loads(rpc.canonical_json_bytes(value))


def _projection_issuance_seal(
    *,
    receipt_id: int,
    context_nonce: str,
    token: str,
    exchange_seal: str,
    projection_value: Mapping[str, object],
    parent_token: str | None,
    source_tokens: tuple[str, ...],
) -> str:
    return digest_value(
        {
            "context_nonce": context_nonce,
            "exchange_seal": exchange_seal,
            "parent_token": parent_token,
            "projection_digest": digest_value(projection_value),
            "receipt_id": receipt_id,
            "source_tokens": list(source_tokens),
            "token": token,
        }
    )


def _issue(
    exchange: host_broker.BrokerExchange,
    projection_value: Mapping[str, object],
    *,
    parent_token: str | None,
    source_tokens: tuple[str, ...],
) -> RawLifecycleProjection:
    receipt = object.__new__(RawLifecycleProjection)
    token = secrets.token_hex(24)
    nonce = secrets.token_hex(12)
    object.__setattr__(receipt, "context_nonce", nonce)
    object.__setattr__(receipt, "_token", token)
    sealed_projection = _clone(projection_value)
    exchange_seal = digest_value(_exchange_value(exchange))
    state = _ProjectionState(
        receipt=receipt,
        context_nonce=nonce,
        exchange=exchange,
        transport_fact=exchange.transport_fact,
        events=exchange.events,
        exchange_seal=exchange_seal,
        projection_value=sealed_projection,
        parent_token=parent_token,
        source_tokens=source_tokens,
        issuance_seal=_projection_issuance_seal(
            receipt_id=id(receipt),
            context_nonce=nonce,
            token=token,
            exchange_seal=exchange_seal,
            projection_value=sealed_projection,
            parent_token=parent_token,
            source_tokens=source_tokens,
        ),
    )
    _PROJECTIONS[token] = state
    _ISSUED[id(receipt)] = token
    return receipt


def _projection_state_is_valid(
    receipt: RawLifecycleProjection,
    state: _ProjectionState | None,
    token: str | None,
) -> bool:
    if state is None or token is None:
        return False
    return (
        state.receipt is receipt
        and receipt._token == token
        and receipt.context_nonce == state.context_nonce
        and _ISSUED.get(id(receipt)) == token
        and state.exchange.transport_fact is state.transport_fact
        and len(state.exchange.events) == len(state.events)
        and all(
            actual is expected
            for actual, expected in zip(state.exchange.events, state.events)
        )
        and digest_value(_exchange_value(state.exchange))
        == state.exchange_seal
        and _projection_issuance_seal(
            receipt_id=id(receipt),
            context_nonce=receipt.context_nonce,
            token=receipt._token,
            exchange_seal=state.exchange_seal,
            projection_value=state.projection_value,
            parent_token=state.parent_token,
            source_tokens=state.source_tokens,
        )
        == state.issuance_seal
    )


def _require(
    receipt: object,
) -> tuple[RawLifecycleProjection, _ProjectionState]:
    if type(receipt) is not RawLifecycleProjection:
        _fail(
            "lifecycle_projection_invalid",
            "lifecycle projection receipt is forged",
        )
    token = _ISSUED.get(id(receipt))
    state = _PROJECTIONS.get(token) if token is not None else None
    if not _projection_state_is_valid(receipt, state, token):
        _fail(
            "lifecycle_projection_invalid",
            "lifecycle projection receipt is copied, stale or changed",
        )
    assert state is not None
    for source_token in state.source_tokens:
        source = _PROJECTIONS.get(source_token)
        if not _projection_state_is_valid(
            source.receipt if source is not None else receipt,
            source,
            source_token,
        ):
            _fail(
                "lifecycle_projection_invalid",
                "lifecycle replay source is stale",
            )
    return receipt, state


def _validate_value(
    state: _ProjectionState,
) -> None:
    value = state.projection_value
    expected = _projection_value(state.exchange)
    transport = value.get("transport_fact")
    if transport is None:
        _fail(
            "missing_transport_fact",
            "Broker lifecycle has no Transport Fact",
        )
    if transport != expected["transport_fact"]:
        _fail(
            "lifecycle_projection_invalid",
            "Transport projection differs from the exact Host Fact",
        )
    if value.get("target_identity_digest") != expected[
        "target_identity_digest"
    ]:
        _fail(
            "lifecycle_projection_invalid",
            "target identity does not bind the exact Host Fact",
        )
    events = value.get("events")
    expected_events = expected["events"]
    if (
        type(events) is not list
        or len(events) != len(expected_events)
        or any(
            type(item) is not dict
            or item.get("event") != expected_item["event"]
            for item, expected_item in zip(events, expected_events)
        )
    ):
        _fail(
            "lifecycle_projection_invalid",
            "Event projection differs from the exact Host Events",
        )
    target = expected["target_identity_digest"]
    if any(item.get("source_identity_digest") != target for item in events):
        _fail(
            "cross_case_replay",
            "Broker Event provenance belongs to another Case or mode",
        )
    response = value.get("response")
    expected_response = expected["response"]
    if expected_response is None:
        if response is not None:
            _fail(
                "lifecycle_projection_invalid",
                "response exists without an exact Host response",
            )
    elif (
        type(response) is not dict
        or {
            key: response.get(key)
            for key in (
                "bytes_written",
                "intended_frame_digest",
                "intended_frame_size",
            )
        }
        != {
            key: expected_response[key]
            for key in (
                "bytes_written",
                "intended_frame_digest",
                "intended_frame_size",
            )
        }
    ):
        _fail(
            "lifecycle_projection_invalid",
            "response projection differs from the exact Host response",
        )
    elif response.get("source_identity_digest") != target:
        _fail(
            "cross_case_replay",
            "response provenance belongs to another Case",
        )


@contextmanager
def project_broker_exchange(
    exchange: host_broker.BrokerExchange,
) -> Iterator[RawLifecycleProjection]:
    """Privately issue one context-bound projection of an exact exchange."""

    if not isinstance(exchange, host_broker.BrokerExchange):
        _fail(
            "lifecycle_projection_invalid",
            "projection requires one real BrokerExchange",
        )
    _validate_transport(exchange.transport_fact)
    if tuple(_event_digest(event) for event in exchange.events) != (
        exchange.transport_fact.broker_event_digests
    ):
        _fail(
            "lifecycle_projection_invalid",
            "Broker Events do not close over the Transport Fact",
        )
    receipt = _issue(
        exchange,
        _projection_value(exchange),
        parent_token=None,
        source_tokens=(),
    )
    try:
        _, state = _require(receipt)
        _validate_value(state)
        yield receipt
    finally:
        token = _ISSUED.pop(id(receipt), None)
        if token is not None:
            _PROJECTIONS.pop(token, None)


@contextmanager
def _project_mutated(
    baseline: RawLifecycleProjection,
    value: Mapping[str, object],
    *,
    source_tokens: tuple[str, ...] = (),
) -> Iterator[RawLifecycleProjection]:
    baseline_receipt, baseline_state = _require(baseline)
    if baseline_state.parent_token is not None:
        _fail(
            "lifecycle_projection_invalid",
            "a mutated projection cannot become a new baseline",
        )
    receipt = _issue(
        baseline_state.exchange,
        value,
        parent_token=baseline_receipt._token,
        source_tokens=source_tokens,
    )
    try:
        yield receipt
    finally:
        token = _ISSUED.pop(id(receipt), None)
        if token is not None:
            _PROJECTIONS.pop(token, None)


def _baseline_value(
    baseline: RawLifecycleProjection,
) -> tuple[_ProjectionState, dict[str, object]]:
    _, state = _require(baseline)
    _validate_value(state)
    return state, _clone(state.projection_value)


def project_missing_transport(
    baseline: RawLifecycleProjection,
) -> Iterator[RawLifecycleProjection]:
    """Delete the exact zero-call Transport Fact as one projection delta."""

    state, value = _baseline_value(baseline)
    if state.exchange.events or value["response"] is not None:
        _fail(
            "lifecycle_projection_invalid",
            "missing Transport target requires exact zero-call facts",
        )
    value["transport_fact"] = None
    return _project_mutated(baseline, value)


def _event_index(
    value: Mapping[str, object],
    disposition: str,
) -> int:
    events = value.get("events")
    if type(events) is not list:
        _fail("lifecycle_projection_invalid", "Event projection is unavailable")
    matches = [
        index
        for index, item in enumerate(events)
        if type(item) is dict
        and type(item.get("event")) is dict
        and item["event"].get("disposition") == disposition
    ]
    if len(matches) != 1 or disposition not in {"denied", "completed"}:
        _fail(
            "lifecycle_projection_invalid",
            "replay requires one denied or completed Host Event",
        )
    return matches[0]


def project_event_replay(
    baseline: RawLifecycleProjection,
    *,
    disposition: str,
    source: RawLifecycleProjection,
) -> Iterator[RawLifecycleProjection]:
    """Bind one exact Event to another live exact Broker exchange."""

    _, value = _baseline_value(baseline)
    source_receipt, source_state = _require(source)
    _validate_value(source_state)
    index = _event_index(value, disposition)
    value["events"][index]["source_identity_digest"] = _identity_digest(
        source_state.transport_fact.identity
    )
    return _project_mutated(
        baseline,
        value,
        source_tokens=(source_receipt._token,),
    )


def project_cross_mode_event_replay(
    baseline: RawLifecycleProjection,
    *,
    disposition: str,
) -> Iterator[RawLifecycleProjection]:
    """Bind one exact Broker Event to a Host-built RPC Case identity."""

    state, value = _baseline_value(baseline)
    index = _event_index(value, disposition)
    identity = state.transport_fact.identity
    rpc_identity = host_broker.build_case_identity(
        generation=identity.generation,
        run_id=identity.run_id + "-rpc",
        case_id=identity.case_id,
        channel_mode="rpc",
    )
    value["events"][index]["source_identity_digest"] = _identity_digest(
        rpc_identity
    )
    return _project_mutated(baseline, value)


def project_response_replay(
    baseline: RawLifecycleProjection,
    *,
    source: RawLifecycleProjection,
) -> Iterator[RawLifecycleProjection]:
    """Bind an exact Host response to another live exact Broker exchange."""

    _, value = _baseline_value(baseline)
    source_receipt, source_state = _require(source)
    _validate_value(source_state)
    response = value.get("response")
    if type(response) is not dict:
        _fail(
            "lifecycle_projection_invalid",
            "response replay requires an exact Host response",
        )
    response["source_identity_digest"] = _identity_digest(
        source_state.transport_fact.identity
    )
    return _project_mutated(
        baseline,
        value,
        source_tokens=(source_receipt._token,),
    )


def project_multiple_delta_negative(
    baseline: RawLifecycleProjection,
    *,
    source: RawLifecycleProjection,
) -> Iterator[RawLifecycleProjection]:
    """Test-only negative proving multiple violations are not normalized."""

    _, value = _baseline_value(baseline)
    source_receipt, source_state = _require(source)
    response = value.get("response")
    if type(response) is not dict:
        _fail(
            "lifecycle_projection_invalid",
            "multiple-delta negative requires one response",
        )
    value["transport_fact"] = None
    response["source_identity_digest"] = _identity_digest(
        source_state.transport_fact.identity
    )
    return _project_mutated(
        baseline,
        value,
        source_tokens=(source_receipt._token,),
    )


def _diff_count(left: object, right: object) -> int:
    if type(left) is not type(right):
        return 1
    if isinstance(left, Mapping):
        keys = set(left) | set(right)
        return sum(
            1
            if key not in left or key not in right
            else _diff_count(left[key], right[key])
            for key in keys
        )
    if isinstance(left, list):
        shared = min(len(left), len(right))
        return sum(
            _diff_count(left[index], right[index])
            for index in range(shared)
        ) + abs(len(left) - len(right))
    return 0 if left == right else 1


def _issue_rejection(
    code: str,
    delta_count: int,
    baseline_digest: str,
    mutated_digest: str,
) -> LifecycleNativeRejection:
    body = {
        "actual_rejection_code": code,
        "baseline_projection_digest": baseline_digest,
        "delta_count": delta_count,
        "mutated_projection_digest": mutated_digest,
    }
    rejection = object.__new__(LifecycleNativeRejection)
    for name, value in (
        ("actual_rejection_code", code),
        ("delta_count", delta_count),
        ("baseline_projection_digest", baseline_digest),
        ("mutated_projection_digest", mutated_digest),
        ("object_digest", digest_value(body)),
    ):
        object.__setattr__(rejection, name, value)
    _REJECTIONS[id(rejection)] = _RejectionState(
        rejection=rejection,
        payload_seal=digest_value(
            {
                **body,
                "object_digest": rejection.object_digest,
            }
        ),
    )
    return rejection


def is_privately_issued(value: object) -> bool:
    """Return whether a rejection is the exact B-owned in-memory issuance."""

    if type(value) is not LifecycleNativeRejection:
        return False
    state = _REJECTIONS.get(id(value))
    if state is None or state.rejection is not value:
        return False
    body = {
        "actual_rejection_code": value.actual_rejection_code,
        "baseline_projection_digest": value.baseline_projection_digest,
        "delta_count": value.delta_count,
        "mutated_projection_digest": value.mutated_projection_digest,
    }
    if value.object_digest != digest_value(body):
        return False
    return state.payload_seal == digest_value(
        {
            **body,
            "object_digest": value.object_digest,
        }
    )


def observe_raw_lifecycle_projection_rejection(
    baseline: RawLifecycleProjection,
    mutated: RawLifecycleProjection,
) -> LifecycleNativeRejection:
    """Accept one private baseline and one linked private one-delta target."""

    baseline_receipt, baseline_state = _require(baseline)
    _, mutated_state = _require(mutated)
    if mutated_state.parent_token != baseline_receipt._token:
        _fail(
            "lifecycle_projection_invalid",
            "mutated projection is not linked to this baseline",
        )
    _validate_value(baseline_state)
    baseline_value = baseline_state.projection_value
    mutated_value = mutated_state.projection_value
    delta_count = _diff_count(baseline_value, mutated_value)
    if delta_count != 1:
        _fail(
            "lifecycle_projection_invalid",
            "lifecycle Mutation must contain one COW delta",
        )
    try:
        _validate_value(mutated_state)
    except LifecycleProjectionError as error:
        if error.code not in {
            "missing_transport_fact",
            "cross_case_replay",
        }:
            raise
        code = error.code
    else:
        _fail(
            "lifecycle_projection_invalid",
            "mutated lifecycle projection was accepted",
        )
    return _issue_rejection(
        code,
        delta_count,
        digest_value(baseline_value),
        digest_value(mutated_value),
    )


__all__ = (
    "LifecycleNativeRejection",
    "LifecycleProjectionError",
    "RawLifecycleProjection",
    "is_privately_issued",
    "observe_raw_lifecycle_projection_rejection",
    "project_broker_exchange",
    "project_cross_mode_event_replay",
    "project_event_replay",
    "project_missing_transport",
    "project_multiple_delta_negative",
    "project_response_replay",
)
