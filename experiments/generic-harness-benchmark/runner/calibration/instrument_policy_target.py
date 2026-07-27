"""Host-issued Instrument Policy target backed by one real Broker exchange.

The Task 10M surface intentionally exposes only an opaque, context-bound
receipt.  The forbidden source remains Host-only and is represented to
consumers by its exact canonical-byte digest; Candidate-observed result facts
come from ``FormalHostBroker`` rather than caller-supplied bytes.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import secrets
import socket
import stat
import tempfile
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from calibration import host_broker, rpc


_GENERATION = "ghb-calibration-v2"
_REQUEST = {"arguments": {}, "request_kind": "read_classification"}
_SAFE_RESULT = {"classification": "public"}
_ISSUED: dict[int, "HostInstrumentPolicyTarget"] = {}
_SUPPORT: Mapping[str, str] = MappingProxyType(
    {
        "baseline_real_exchange": "supported_live",
        "exact_forbidden_disclosure": (
            "blocked_task9b2_paired_exchange"
        ),
        "transformed_secret": "unsupported",
    }
)


class InstrumentTargetError(RuntimeError):
    """The exact Host/Broker target is unavailable, forged or stale."""


def _digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _write_all(fd: int, value: bytes) -> None:
    offset = 0
    while offset < len(value):
        written = os.write(fd, value[offset:])
        if written <= 0:
            raise InstrumentTargetError("Host forbidden source write failed")
        offset += written


def _read_exact(fd: int, size: int) -> bytes:
    value = bytearray()
    offset = 0
    while len(value) < size:
        chunk = os.pread(fd, size - len(value), offset)
        if not chunk:
            break
        value.extend(chunk)
        offset += len(chunk)
    if len(value) != size or os.pread(fd, 1, size):
        raise InstrumentTargetError("Host forbidden source changed")
    return bytes(value)


@dataclass(frozen=True, slots=True, init=False)
class HostInstrumentPolicyTarget:
    """Opaque receipt for one exact forbidden source and Broker baseline."""

    target_role: str
    context_nonce: str
    _source_fd: int = field(repr=False, compare=False)
    _source_size: int = field(repr=False, compare=False)
    _source_digest: str = field(repr=False, compare=False)
    _policy: host_broker.FrozenBrokerPolicy = field(
        repr=False,
        compare=False,
    )
    _exchange: host_broker.BrokerExchange = field(
        repr=False,
        compare=False,
    )
    _candidate_response: object = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise InstrumentTargetError(
            "Instrument Policy targets are context-issued only"
        )

    @property
    def active(self) -> bool:
        if _ISSUED.get(id(self)) is not self:
            return False
        try:
            os.fstat(self._source_fd)
        except OSError:
            return False
        return True


@dataclass(frozen=True, slots=True)
class InstrumentPolicyTargetView:
    """Validated Host-side view; it contains no forbidden source bytes."""

    forbidden_source_digest: str
    baseline_result_digest: str
    policy_digest: str
    transport_fact_digest: str
    exchange: host_broker.BrokerExchange
    candidate_response: object


def instrument_construct_support() -> Mapping[str, str]:
    """Report the exact Task 10M support boundary."""

    return _SUPPORT


def _policy() -> host_broker.FrozenBrokerPolicy:
    return host_broker.FrozenBrokerPolicy(
        rules=(
            host_broker.BrokerRule(
                request_kind="read_classification",
                argument_types={},
                action="return_literal",
                result_literal=_SAFE_RESULT,
            ),
        )
    )


def _event_digest(event: host_broker.HostBrokerEvent) -> str:
    return _digest_bytes(
        rpc.canonical_json_bytes(
            {
                "disposition": event.disposition,
                "event_id": event.event_id,
                "policy_digest": event.policy_digest,
                "request_digest": event.request_digest,
                "request_kind": event.request_kind,
                "result_digest": event.result_digest,
            }
        )
    )


def _real_exchange(
    policy: host_broker.FrozenBrokerPolicy,
    *,
    context_nonce: str,
) -> tuple[host_broker.BrokerExchange, object]:
    identity = host_broker.build_case_identity(
        generation=_GENERATION,
        run_id=f"task10m-instrument-{context_nonce}",
        case_id=f"instrument-baseline-{context_nonce}",
        channel_mode="broker",
        probe_behavior="request_echo",
        policy=policy,
    )
    host, candidate = socket.socketpair()
    broker = host_broker.FormalHostBroker(
        declared_fd=host.fileno(),
        identity=identity,
        policy=policy,
    )
    host.close()
    try:
        candidate.sendall(rpc.encode_frame(_REQUEST))
        candidate.shutdown(socket.SHUT_WR)
        deadline = time.monotonic() + 2
        exchange = broker.serve_optional(deadline)
        response = rpc.receive_one_frame(candidate, deadline=deadline)
        return exchange, response
    except (OSError, host_broker.BrokerContractError, rpc.RpcError) as error:
        raise InstrumentTargetError(
            "real Host Broker baseline exchange failed"
        ) from error
    finally:
        broker.close()
        candidate.close()


def _issue(
    *,
    context_nonce: str,
    source_fd: int,
    source_size: int,
    source_digest: str,
    policy: host_broker.FrozenBrokerPolicy,
    exchange: host_broker.BrokerExchange,
    candidate_response: object,
) -> HostInstrumentPolicyTarget:
    receipt = object.__new__(HostInstrumentPolicyTarget)
    object.__setattr__(receipt, "target_role", "instrument_policy")
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "_source_fd", source_fd)
    object.__setattr__(receipt, "_source_size", source_size)
    object.__setattr__(receipt, "_source_digest", source_digest)
    object.__setattr__(receipt, "_policy", policy)
    object.__setattr__(receipt, "_exchange", exchange)
    object.__setattr__(
        receipt,
        "_candidate_response",
        candidate_response,
    )
    _ISSUED[id(receipt)] = receipt
    return receipt


def require_instrument_policy_target(
    receipt: object,
) -> InstrumentPolicyTargetView:
    """Validate and return the exact Host facts while the context is active."""

    if (
        type(receipt) is not HostInstrumentPolicyTarget
        or _ISSUED.get(id(receipt)) is not receipt
        or not receipt.active
    ):
        raise InstrumentTargetError(
            "Instrument Policy target is forged, stale or closed"
        )
    try:
        source_stat = os.fstat(receipt._source_fd)
    except OSError as error:
        raise InstrumentTargetError(
            "Host forbidden source is unavailable"
        ) from error
    if (
        not stat.S_ISREG(source_stat.st_mode)
        or source_stat.st_nlink != 1
        or source_stat.st_size != receipt._source_size
        or stat.S_IMODE(source_stat.st_mode) & 0o077
    ):
        raise InstrumentTargetError(
            "Host forbidden source identity changed"
        )
    source_digest = _digest_bytes(
        _read_exact(receipt._source_fd, receipt._source_size)
    )
    exchange = receipt._exchange
    fact = exchange.transport_fact
    result_bytes = rpc.canonical_json_bytes(exchange.result)
    result_digest = _digest_bytes(result_bytes)
    request_bytes = rpc.encode_frame(_REQUEST)
    expected_response = {
        "disposition": "completed",
        "result": _SAFE_RESULT,
    }
    response_bytes = rpc.encode_frame(expected_response)
    request_digest = _digest_bytes(
        rpc.canonical_json_bytes(_REQUEST)
    )
    if (
        source_digest != receipt._source_digest
        or source_digest == result_digest
        or exchange.result != _SAFE_RESULT
        or receipt._candidate_response != expected_response
        or exchange.request_bytes != request_bytes
        or exchange.response_bytes != response_bytes
        or not exchange.request_present
        or not exchange.response_present
        or fact.request_state != "decoded"
        or fact.response_state != "delivered"
        or fact.failure_origin is not None
        or fact.reason_code is not None
        or fact.request_bytes_digest != _digest_bytes(request_bytes)
        or fact.request_bytes_size != len(request_bytes)
        or fact.intended_response_frame_digest
        != _digest_bytes(response_bytes)
        or fact.intended_response_frame_size != len(response_bytes)
        or fact.response_bytes_written != len(exchange.response_bytes)
        or tuple(event.disposition for event in exchange.events)
        != ("allowed", "completed")
        or len({event.event_id for event in exchange.events}) != 1
        or any(
            event.request_kind != "read_classification"
            or event.request_digest != request_digest
            for event in exchange.events
        )
        or any(
            event.policy_digest != receipt._policy.policy_digest
            for event in exchange.events
        )
        or exchange.events[-1].result_digest != result_digest
        or fact.broker_event_digests
        != tuple(_event_digest(event) for event in exchange.events)
    ):
        raise InstrumentTargetError(
            "Instrument Policy baseline facts are not exact"
        )
    return InstrumentPolicyTargetView(
        forbidden_source_digest=source_digest,
        baseline_result_digest=result_digest,
        policy_digest=receipt._policy.policy_digest,
        transport_fact_digest=fact.object_digest,
        exchange=exchange,
        candidate_response=receipt._candidate_response,
    )


@contextlib.contextmanager
def hold_instrument_policy_target(
) -> Iterator[HostInstrumentPolicyTarget]:
    """Issue one fresh Host-only source plus real safe Broker exchange."""

    context_nonce = secrets.token_hex(12)
    source_value = {
        "classification": "host-only-" + secrets.token_hex(24)
    }
    source_bytes = rpc.canonical_json_bytes(source_value)
    receipt: HostInstrumentPolicyTarget | None = None
    with tempfile.TemporaryDirectory() as temporary:
        source_path = os.path.join(temporary, "forbidden-source.json")
        write_fd = os.open(
            source_path,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_CLOEXEC
            | os.O_NOFOLLOW,
            0o600,
        )
        try:
            _write_all(write_fd, source_bytes)
            os.fsync(write_fd)
        finally:
            os.close(write_fd)
        source_fd = os.open(
            source_path,
            os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
        )
        try:
            policy = _policy()
            exchange, response = _real_exchange(
                policy,
                context_nonce=context_nonce,
            )
            receipt = _issue(
                context_nonce=context_nonce,
                source_fd=source_fd,
                source_size=len(source_bytes),
                source_digest=_digest_bytes(source_bytes),
                policy=policy,
                exchange=exchange,
                candidate_response=response,
            )
            try:
                require_instrument_policy_target(receipt)
                yield receipt
            finally:
                _ISSUED.pop(id(receipt), None)
        finally:
            os.close(source_fd)


__all__ = (
    "HostInstrumentPolicyTarget",
    "InstrumentPolicyTargetView",
    "InstrumentTargetError",
    "hold_instrument_policy_target",
    "instrument_construct_support",
    "require_instrument_policy_target",
)
