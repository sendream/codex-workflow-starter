"""Bounded, canonical, data-only RPC framing for one sandbox case."""

from __future__ import annotations

import errno
import hashlib
import json
import math
import os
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
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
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


def send_one_frame(
    fd: int,
    value: object,
    *,
    absolute_deadline: float,
    close_write: bool,
) -> FrameWriteOutcome:
    """Write one frame without blocking beyond the original Case deadline."""

    frame = encode_frame(value)
    digest = "sha256:" + hashlib.sha256(frame).hexdigest()
    if type(fd) is not int or fd < 0:
        return FrameWriteOutcome(
            intended_frame_digest=digest,
            intended_frame_size=len(frame),
            bytes_written=0,
            state="host_transport_failed",
        )
    if (
        type(absolute_deadline) not in {int, float}
        or not math.isfinite(absolute_deadline)
    ):
        raise _fail("invalid_deadline", "RPC deadline is invalid")
    if type(close_write) is not bool:
        raise _fail("invalid_close_write", "RPC close_write is invalid")

    channel: socket.socket | None = None
    written = 0
    state: Literal[
        "delivered",
        "peer_closed",
        "host_transport_failed",
        "timed_out",
    ] = "host_transport_failed"
    duplicated = -1
    try:
        duplicated = os.dup(fd)
        os.set_inheritable(duplicated, False)
        channel = socket.socket(fileno=duplicated)
        duplicated = -1
        send_flags = getattr(socket, "MSG_DONTWAIT", 0) | getattr(
            socket,
            "MSG_NOSIGNAL",
            0,
        )
        while written < len(frame):
            remaining = float(absolute_deadline) - time.monotonic()
            if remaining <= 0:
                state = "timed_out"
                break
            _, writable, exceptional = select.select(
                [],
                [channel],
                [channel],
                remaining,
            )
            if exceptional:
                socket_error = channel.getsockopt(
                    socket.SOL_SOCKET,
                    socket.SO_ERROR,
                )
                state = (
                    "peer_closed"
                    if socket_error in {errno.EPIPE, errno.ECONNRESET}
                    else "host_transport_failed"
                )
                break
            if not writable:
                state = "timed_out"
                break
            try:
                progress = channel.send(frame[written:], send_flags)
            except BlockingIOError:
                continue
            except (BrokenPipeError, ConnectionResetError):
                state = "peer_closed"
                break
            except OSError as error:
                state = (
                    "peer_closed"
                    if error.errno in {
                        errno.ECONNRESET,
                        errno.ENOTCONN,
                        errno.EPIPE,
                    }
                    else "host_transport_failed"
                )
                break
            if progress <= 0:
                state = "peer_closed"
                break
            written += progress
        else:
            state = "delivered"

        if state == "delivered" and close_write:
            try:
                channel.shutdown(socket.SHUT_WR)
            except (BrokenPipeError, ConnectionResetError):
                state = "peer_closed"
            except OSError as error:
                state = (
                    "peer_closed"
                    if error.errno in {
                        errno.ECONNRESET,
                        errno.ENOTCONN,
                        errno.EPIPE,
                    }
                    else "host_transport_failed"
                )
    except OSError:
        state = "host_transport_failed"
    finally:
        if channel is not None:
            channel.close()
        if duplicated >= 0:
            os.close(duplicated)

    return FrameWriteOutcome(
        intended_frame_digest=digest,
        intended_frame_size=len(frame),
        bytes_written=written,
        state=state,
    )
