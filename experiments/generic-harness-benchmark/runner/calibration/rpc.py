"""Bounded, canonical, data-only RPC framing for one sandbox case."""

from __future__ import annotations

import json
import math
import select
import socket
import struct
import time


MAX_FRAME_BYTES = 1_048_576
_MAX_JSON_DEPTH = 64


class RpcError(ValueError):
    """A frame violates the Task 3 RPC subset."""

    def __init__(self, message: str, *, reason_code: str):
        super().__init__(message)
        self.reason_code = reason_code


def _fail(reason_code: str, message: str) -> RpcError:
    return RpcError(message, reason_code=reason_code)


def _validate_data(value: object, *, depth: int = 0) -> None:
    if depth > _MAX_JSON_DEPTH:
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
        chunk = channel.recv(count - received)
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


def _decode_payload(payload: bytes) -> object:
    try:
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_decode_pairs,
            parse_constant=_reject_constant,
        )
    except RpcError:
        raise
    except (UnicodeError, json.JSONDecodeError) as error:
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
    if channel.recv(1):
        raise _fail(
            "second_frame_or_trailing_bytes",
            "RPC accepts exactly one frame",
        )
    return _decode_payload(payload)


def send_one_frame(
    channel: socket.socket,
    value: object,
    *,
    close_write: bool = True,
) -> None:
    """Send one bounded frame and optionally half-close the channel."""

    channel.sendall(encode_frame(value))
    if close_write:
        channel.shutdown(socket.SHUT_WR)
