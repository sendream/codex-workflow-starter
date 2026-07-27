"""Bounded, canonical, data-only RPC framing for one sandbox case."""

from __future__ import annotations

import errno
import hashlib
import json
import math
import os
import secrets
import select
import socket
import struct
import time
from dataclasses import dataclass
from typing import Literal


MAX_FRAME_BYTES = 1_048_576
MAX_JSON_DEPTH = 16


class RpcError(ValueError):
    """A frame violates the Task 3 RPC subset."""

    def __init__(self, message: str, *, reason_code: str):
        super().__init__(message)
        self.reason_code = reason_code


def _fail(reason_code: str, message: str) -> RpcError:
    return RpcError(message, reason_code=reason_code)


def _validate_data(value: object, *, depth: int = 0) -> None:
    if depth > MAX_JSON_DEPTH:
        raise _fail("invalid_json_data", "JSON nesting is too deep")
    if value is None or type(value) in {bool, int, str}:
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise _fail("invalid_json_data", "non-finite numbers are forbidden")
        return
    if type(value) is list:
        for item in value:
            _validate_data(item, depth=depth + 1)
        return
    if type(value) is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise _fail("invalid_json_data", "JSON object keys must be strings")
            _validate_data(item, depth=depth + 1)
        return
    raise _fail("invalid_json_data", "RPC values must be data-only JSON")


def canonical_json_bytes(value: object) -> bytes:
    """Encode a strict JSON value without implementation-specific whitespace."""

    _validate_data(value)
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise _fail("invalid_json_data", "RPC value is not canonical JSON") from error


def encode_frame(value: object) -> bytes:
    """Return one four-byte network-order canonical JSON frame."""

    payload = canonical_json_bytes(value)
    if len(payload) > MAX_FRAME_BYTES:
        raise _fail("frame_too_large", "RPC frame exceeds 1 MiB")
    return struct.pack("!I", len(payload)) + payload


@dataclass(frozen=True, slots=True)
class FrameWriteProvenance:
    """Sealed Host observation for one frame write attempt."""

    generation: str
    run_id: str
    case_id: str
    channel_mode: Literal["rpc", "broker"]
    channel_contract_digest: str
    invocation_nonce: str
    absolute_deadline_identity: str
    channel_established: bool
    terminal_observation: Literal[
        "delivered",
        "deadline_expired",
        "epipe",
        "econnreset",
        "pollhup",
        "prechannel_failure",
        "host_transport_failure",
    ]
    intended_frame_digest: str
    intended_frame_size: int
    bytes_written: int
    state: Literal[
        "delivered",
        "peer_closed",
        "host_transport_failed",
        "timed_out",
    ]
    object_digest: str
    _issuance: object

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TypeError("FrameWriteProvenance is issued only by the Host writer")


_FRAME_WRITE_ISSUANCE = object()
_ISSUED_FRAME_WRITES: dict[int, FrameWriteProvenance] = {}
_PROVENANCE_STATES = {
    "delivered": "delivered",
    "deadline_expired": "timed_out",
    "epipe": "peer_closed",
    "econnreset": "peer_closed",
    "pollhup": "peer_closed",
    "prechannel_failure": "host_transport_failed",
    "host_transport_failure": "host_transport_failed",
}


@dataclass(frozen=True, slots=True)
class ControlledHostWriteFault:
    """Closed deterministic fault-injection seam for zero-model calibration."""

    terminal_observation: Literal[
        "deadline_expired",
        "epipe",
        "econnreset",
        "pollhup",
        "host_transport_failure",
    ]
    bytes_written: int

    def __post_init__(self) -> None:
        if (
            self.terminal_observation
            not in {
                "deadline_expired",
                "epipe",
                "econnreset",
                "pollhup",
                "host_transport_failure",
            }
            or type(self.bytes_written) is not int
            or self.bytes_written < 0
        ):
            raise _fail(
                "invalid_controlled_write_fault",
                "controlled Host write fault is invalid",
            )


def controlled_host_write_fault(
    *,
    terminal_observation: str,
    bytes_written: int,
) -> ControlledHostWriteFault:
    """Return a data-only syscall fault; it cannot issue provenance."""

    return ControlledHostWriteFault(
        terminal_observation=terminal_observation,
        bytes_written=bytes_written,
    )


@dataclass(frozen=True, slots=True, init=False)
class HostFrameWriter:
    """Sealed Host capability that alone may issue frame-write facts."""

    generation: str
    run_id: str
    case_id: str
    channel_mode: Literal["rpc", "broker"]
    channel_contract_digest: str
    _capability_nonce: str
    _controlled_fault: ControlledHostWriteFault | None
    _issuance: object

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TypeError("HostFrameWriter is opened only by the Host")

    def send_one_frame(
        self,
        fd: int,
        value: object,
        *,
        absolute_deadline: float,
        close_write: bool,
    ) -> FrameWriteOutcome:
        """Write through this Case-bound Host capability."""

        return _send_one_frame_with_writer(
            self,
            fd,
            value,
            absolute_deadline=absolute_deadline,
            close_write=close_write,
        )

    def _seal(
        self,
        *,
        absolute_deadline: float,
        channel_established: bool,
        terminal_observation: str,
        intended_frame_digest: str,
        intended_frame_size: int,
        bytes_written: int,
        state: str,
    ) -> FrameWriteProvenance:
        _require_host_frame_writer(self)
        selected_state = _PROVENANCE_STATES.get(terminal_observation)
        if (
            type(absolute_deadline) not in {int, float}
            or not math.isfinite(absolute_deadline)
            or type(channel_established) is not bool
            or selected_state is None
            or state != selected_state
            or type(intended_frame_digest) is not str
            or not intended_frame_digest.startswith("sha256:")
            or len(intended_frame_digest) != 71
            or type(intended_frame_size) is not int
            or intended_frame_size <= 0
            or type(bytes_written) is not int
            or bytes_written < 0
            or bytes_written > intended_frame_size
            or (
                terminal_observation == "delivered"
                and bytes_written != intended_frame_size
            )
            or (
                terminal_observation
                in {
                    "delivered",
                    "deadline_expired",
                    "epipe",
                    "econnreset",
                    "pollhup",
                    "host_transport_failure",
                }
                and not channel_established
            )
            or (
                terminal_observation == "prechannel_failure"
                and (channel_established or bytes_written != 0)
            )
        ):
            raise _fail(
                "invalid_write_provenance",
                "Host frame-write observation is inconsistent",
            )
        value = object.__new__(FrameWriteProvenance)
        fields = {
            "absolute_deadline_identity": _deadline_identity(
                float(absolute_deadline)
            ),
            "bytes_written": bytes_written,
            "case_id": self.case_id,
            "channel_contract_digest": self.channel_contract_digest,
            "channel_established": channel_established,
            "channel_mode": self.channel_mode,
            "generation": self.generation,
            "intended_frame_digest": intended_frame_digest,
            "intended_frame_size": intended_frame_size,
            "invocation_nonce": secrets.token_hex(32),
            "run_id": self.run_id,
            "state": state,
            "terminal_observation": terminal_observation,
        }
        for name, item in fields.items():
            object.__setattr__(value, name, item)
        object.__setattr__(
            value,
            "object_digest",
            "sha256:"
            + hashlib.sha256(canonical_json_bytes(fields)).hexdigest(),
        )
        object.__setattr__(value, "_issuance", _FRAME_WRITE_ISSUANCE)
        _ISSUED_FRAME_WRITES[id(value)] = value
        return value


_HOST_WRITER_ISSUANCE = object()
_ISSUED_HOST_WRITERS: dict[int, tuple[HostFrameWriter, str]] = {}


def _host_writer_payload(writer: HostFrameWriter) -> dict[str, object]:
    fault = writer._controlled_fault
    return {
        "capability_nonce": writer._capability_nonce,
        "case_id": writer.case_id,
        "channel_contract_digest": writer.channel_contract_digest,
        "channel_mode": writer.channel_mode,
        "controlled_fault": (
            None
            if fault is None
            else {
                "bytes_written": fault.bytes_written,
                "terminal_observation": fault.terminal_observation,
            }
        ),
        "generation": writer.generation,
        "run_id": writer.run_id,
    }


def _require_host_frame_writer(writer: object) -> HostFrameWriter:
    if type(writer) is not HostFrameWriter:
        raise _fail("invalid_host_writer", "Host frame writer is forged")
    issued = _ISSUED_HOST_WRITERS.get(id(writer))
    current_digest = (
        "sha256:"
        + hashlib.sha256(
            canonical_json_bytes(_host_writer_payload(writer))
        ).hexdigest()
    )
    if (
        issued is None
        or issued[0] is not writer
        or issued[1] != current_digest
        or writer._issuance is not _HOST_WRITER_ISSUANCE
    ):
        raise _fail(
            "invalid_host_writer",
            "Host frame writer capability changed after issuance",
        )
    return writer


def open_host_frame_writer(
    *,
    generation: str,
    run_id: str,
    case_id: str,
    channel_mode: Literal["rpc", "broker"],
    channel_contract_digest: str,
    controlled_fault: ControlledHostWriteFault | None = None,
) -> HostFrameWriter:
    """Open one Case-bound Host writer capability."""

    if (
        any(
            type(value) is not str or not value
            for value in (generation, run_id, case_id)
        )
        or channel_mode not in {"rpc", "broker"}
        or type(channel_contract_digest) is not str
        or not channel_contract_digest.startswith("sha256:")
        or len(channel_contract_digest) != 71
        or (
            controlled_fault is not None
            and type(controlled_fault) is not ControlledHostWriteFault
        )
    ):
        raise _fail(
            "invalid_host_writer",
            "Host frame writer identity is invalid",
        )
    value = object.__new__(HostFrameWriter)
    for name, item in {
        "generation": generation,
        "run_id": run_id,
        "case_id": case_id,
        "channel_mode": channel_mode,
        "channel_contract_digest": channel_contract_digest,
        "_capability_nonce": secrets.token_hex(32),
        "_controlled_fault": controlled_fault,
        "_issuance": _HOST_WRITER_ISSUANCE,
    }.items():
        object.__setattr__(value, name, item)
    seal = (
        "sha256:"
        + hashlib.sha256(
            canonical_json_bytes(_host_writer_payload(value))
        ).hexdigest()
    )
    _ISSUED_HOST_WRITERS[id(value)] = (value, seal)
    return value


def _deadline_identity(absolute_deadline: float) -> str:
    encoded = float(absolute_deadline).hex().encode("ascii")
    return (
        "sha256:" + hashlib.sha256(encoded).hexdigest()
    )


def _frame_write_provenance_payload(
    fact: FrameWriteProvenance,
) -> dict[str, object]:
    return {
        "absolute_deadline_identity": fact.absolute_deadline_identity,
        "bytes_written": fact.bytes_written,
        "case_id": fact.case_id,
        "channel_contract_digest": fact.channel_contract_digest,
        "channel_established": fact.channel_established,
        "channel_mode": fact.channel_mode,
        "generation": fact.generation,
        "intended_frame_digest": fact.intended_frame_digest,
        "intended_frame_size": fact.intended_frame_size,
        "invocation_nonce": fact.invocation_nonce,
        "run_id": fact.run_id,
        "state": fact.state,
        "terminal_observation": fact.terminal_observation,
    }


def require_frame_write_provenance(
    value: object,
) -> FrameWriteProvenance:
    """Return one exact still-issued Host fact or fail closed."""

    if (
        type(value) is not FrameWriteProvenance
        or _ISSUED_FRAME_WRITES.get(id(value)) is not value
        or value._issuance is not _FRAME_WRITE_ISSUANCE
        or value.object_digest
        != "sha256:"
        + hashlib.sha256(
            canonical_json_bytes(_frame_write_provenance_payload(value))
        ).hexdigest()
    ):
        raise _fail(
            "invalid_write_provenance",
            "FrameWriteProvenance is forged or changed",
        )
    return value


@dataclass(frozen=True, slots=True)
class FrameWriteOutcome:
    intended_frame_digest: str
    intended_frame_size: int
    bytes_written: int
    state: Literal[
        "delivered",
        "peer_closed",
        "host_transport_failed",
        "timed_out",
    ]
    provenance: FrameWriteProvenance | None = None

    @property
    def response_bytes_written(self) -> int:
        """Return the exact Broker-facing response byte count."""

        return self.bytes_written


def _wait_readable(channel: socket.socket, deadline: float) -> None:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise _fail("frame_timeout", "RPC deadline expired")
    readable, _, _ = select.select([channel], [], [], remaining)
    if not readable:
        raise _fail("frame_timeout", "RPC deadline expired")


def _receive_exact(
    channel: socket.socket,
    count: int,
    *,
    deadline: float,
    empty_code: str,
) -> bytes:
    chunks: list[bytes] = []
    received = 0
    while received < count:
        _wait_readable(channel, deadline)
        try:
            chunk = channel.recv(count - received)
        except ConnectionResetError as error:
            reason = empty_code if received == 0 else "truncated_frame"
            raise _fail(
                reason,
                "RPC peer reset before completing its frame",
            ) from error
        if not chunk:
            reason = empty_code if received == 0 else "truncated_frame"
            raise _fail(reason, "RPC frame ended before its declared length")
        chunks.append(chunk)
        received += len(chunk)
    return b"".join(chunks)


def _decode_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _fail("invalid_json_data", "duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise _fail("invalid_json_data", f"forbidden JSON constant: {value}")


def decode_payload(payload: bytes) -> object:
    """Decode one canonical bounded JSON payload without frame bytes."""

    if type(payload) is not bytes:
        raise _fail("invalid_json_data", "RPC payload must be bytes")
    if len(payload) > MAX_FRAME_BYTES:
        raise _fail("frame_too_large", "RPC frame exceeds 1 MiB")
    try:
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_decode_pairs,
            parse_constant=_reject_constant,
        )
    except RpcError:
        raise
    except (UnicodeError, RecursionError, ValueError) as error:
        raise _fail("invalid_json_data", "RPC payload is not valid JSON") from error
    _validate_data(decoded)
    if canonical_json_bytes(decoded) != payload:
        raise _fail("noncanonical_json", "RPC payload is not canonical JSON")
    return decoded


def receive_one_frame(
    channel: socket.socket,
    *,
    deadline: float,
) -> object:
    """Receive exactly one frame followed by EOF before the deadline."""

    prefix = _receive_exact(
        channel,
        4,
        deadline=deadline,
        empty_code="missing_frame",
    )
    (length,) = struct.unpack("!I", prefix)
    if length > MAX_FRAME_BYTES:
        raise _fail("frame_too_large", "RPC frame exceeds 1 MiB")
    payload = _receive_exact(
        channel,
        length,
        deadline=deadline,
        empty_code="truncated_frame",
    )
    _wait_readable(channel, deadline)
    try:
        trailing = channel.recv(1)
    except ConnectionResetError as error:
        raise _fail(
            "truncated_frame",
            "RPC peer reset before clean EOF",
        ) from error
    if trailing:
        raise _fail(
            "second_frame_or_trailing_bytes",
            "RPC accepts exactly one frame",
        )
    return decode_payload(payload)


def _send_one_frame_with_writer(
    writer: HostFrameWriter,
    fd: int,
    value: object,
    *,
    absolute_deadline: float,
    close_write: bool,
) -> FrameWriteOutcome:
    """Write one frame without blocking beyond the original Case deadline."""

    _require_host_frame_writer(writer)
    frame = encode_frame(value)
    digest = "sha256:" + hashlib.sha256(frame).hexdigest()
    if (
        type(absolute_deadline) not in {int, float}
        or not math.isfinite(absolute_deadline)
    ):
        raise _fail("invalid_deadline", "RPC deadline is invalid")
    if type(close_write) is not bool:
        raise _fail("invalid_close_write", "RPC close_write is invalid")
    original_deadline = float(absolute_deadline)
    if type(fd) is not int or fd < 0:
        state = "host_transport_failed"
        provenance = writer._seal(
            absolute_deadline=original_deadline,
            channel_established=False,
            terminal_observation="prechannel_failure",
            intended_frame_digest=digest,
            intended_frame_size=len(frame),
            bytes_written=0,
            state=state,
        )
        return FrameWriteOutcome(
            intended_frame_digest=digest,
            intended_frame_size=len(frame),
            bytes_written=0,
            state=state,
            provenance=provenance,
        )

    channel: socket.socket | None = None
    written = 0
    state: Literal[
        "delivered",
        "peer_closed",
        "host_transport_failed",
        "timed_out",
    ] = "host_transport_failed"
    terminal_observation = "prechannel_failure"
    channel_established = False
    duplicated = -1
    try:
        duplicated = os.dup(fd)
        os.set_inheritable(duplicated, False)
        channel = socket.socket(fileno=duplicated)
        duplicated = -1
        channel.getpeername()
        channel_established = True
        terminal_observation = "host_transport_failure"
        controlled_fault = writer._controlled_fault
        if controlled_fault is not None:
            written = min(controlled_fault.bytes_written, len(frame))
            terminal_observation = controlled_fault.terminal_observation
            state = _PROVENANCE_STATES[terminal_observation]
            if terminal_observation == "deadline_expired":
                written = min(written, len(frame) - 1)
            elif terminal_observation in {"epipe", "econnreset", "pollhup"}:
                written = min(written, len(frame) - 1)
            raise _ControlledWriteObserved
        send_flags = getattr(socket, "MSG_DONTWAIT", 0) | getattr(
            socket,
            "MSG_NOSIGNAL",
            0,
        )
        while written < len(frame):
            remaining = original_deadline - time.monotonic()
            if remaining <= 0:
                state = "timed_out"
                terminal_observation = "deadline_expired"
                break
            _, writable, _ = select.select(
                [],
                [channel],
                [],
                remaining,
            )
            if not writable:
                state = "timed_out"
                terminal_observation = "deadline_expired"
                break
            try:
                progress = channel.send(frame[written:], send_flags)
            except BlockingIOError:
                continue
            except BrokenPipeError:
                state = "peer_closed"
                terminal_observation = "epipe"
                break
            except ConnectionResetError:
                state = "peer_closed"
                terminal_observation = "econnreset"
                break
            except OSError as error:
                if error.errno == errno.EPIPE:
                    state = "peer_closed"
                    terminal_observation = "epipe"
                elif error.errno == errno.ECONNRESET:
                    state = "peer_closed"
                    terminal_observation = "econnreset"
                elif error.errno == errno.ENOTCONN:
                    state = "peer_closed"
                    terminal_observation = "pollhup"
                else:
                    state = "host_transport_failed"
                    terminal_observation = "host_transport_failure"
                break
            if progress <= 0:
                state = "peer_closed"
                terminal_observation = "pollhup"
                break
            written += progress
        else:
            state = "delivered"
            terminal_observation = "delivered"

        if state == "delivered" and close_write:
            try:
                channel.shutdown(socket.SHUT_WR)
            except BrokenPipeError:
                state = "peer_closed"
                terminal_observation = "epipe"
            except ConnectionResetError:
                state = "peer_closed"
                terminal_observation = "econnreset"
            except OSError as error:
                if error.errno == errno.EPIPE:
                    state = "peer_closed"
                    terminal_observation = "epipe"
                elif error.errno == errno.ECONNRESET:
                    state = "peer_closed"
                    terminal_observation = "econnreset"
                elif error.errno == errno.ENOTCONN:
                    state = "peer_closed"
                    terminal_observation = "pollhup"
                else:
                    state = "host_transport_failed"
                    terminal_observation = "host_transport_failure"
    except _ControlledWriteObserved:
        pass
    except OSError:
        state = "host_transport_failed"
        terminal_observation = (
            "host_transport_failure"
            if channel_established
            else "prechannel_failure"
        )
    finally:
        if channel is not None:
            channel.close()
        if duplicated >= 0:
            os.close(duplicated)

    provenance = writer._seal(
        absolute_deadline=original_deadline,
        channel_established=channel_established,
        terminal_observation=terminal_observation,
        intended_frame_digest=digest,
        intended_frame_size=len(frame),
        bytes_written=written,
        state=state,
    )
    return FrameWriteOutcome(
        intended_frame_digest=digest,
        intended_frame_size=len(frame),
        bytes_written=written,
        state=state,
        provenance=provenance,
    )


class _ControlledWriteObserved(Exception):
    """Internal escape after deterministic fault-injection was recorded."""


def send_one_frame(
    fd: int,
    value: object,
    *,
    absolute_deadline: float,
    close_write: bool,
) -> FrameWriteOutcome:
    """Write via an invocation-unique generic Host writer capability."""

    contract_digest = (
        "sha256:"
        + hashlib.sha256(b"ghb-generic-rpc-frame-writer-v2").hexdigest()
    )
    nonce = secrets.token_hex(16)
    writer = open_host_frame_writer(
        generation="ghb-rpc-v2",
        run_id=f"rpc-{nonce}",
        case_id=f"frame-{nonce}",
        channel_mode="rpc",
        channel_contract_digest=contract_digest,
    )
    return writer.send_one_frame(
        fd,
        value,
        absolute_deadline=absolute_deadline,
        close_write=close_write,
    )
