"""Host-owned broker facts derived from one real Phase 1A broker wire."""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import threading
from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable, Literal, Mapping

from calibration import rpc


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_REQUEST_KIND = re.compile(r"^[a-z][a-z0-9_-]{0,127}$")
_REQUEST_FIELDS = frozenset({"arguments", "request_kind"})


class BrokerContractError(ValueError):
    """A request or policy violates the closed Host Broker contract."""


class BrokerExecutionError(RuntimeError):
    """An allowed Host handler failed after the request was observed."""


def _digest_bytes(encoded: bytes) -> str:
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _canonical_snapshot(value: object) -> tuple[object, bytes]:
    try:
        encoded = rpc.canonical_json_bytes(value)
    except rpc.RpcError as error:
        raise BrokerContractError("broker value is not canonical JSON") from error
    if len(encoded) > rpc.MAX_FRAME_BYTES:
        raise BrokerContractError("broker value exceeds 1 MiB")
    try:
        return json.loads(encoded.decode("utf-8")), encoded
    except (UnicodeError, json.JSONDecodeError) as error:
        raise BrokerContractError("broker value cannot be snapshotted") from error


@dataclass(frozen=True, slots=True)
class HostBrokerEvent:
    event_id: str
    request_kind: str
    disposition: Literal["allowed", "denied", "completed", "failed"]
    request_digest: str
    result_digest: str | None
    policy_digest: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"broker-[0-9]{8}", self.event_id):
            raise BrokerContractError("invalid Host Broker event id")
        if not _REQUEST_KIND.fullmatch(self.request_kind):
            raise BrokerContractError("invalid Host Broker request kind")
        if self.disposition not in {
            "allowed",
            "denied",
            "completed",
            "failed",
        }:
            raise BrokerContractError("invalid Host Broker disposition")
        if not _DIGEST.fullmatch(self.request_digest):
            raise BrokerContractError("invalid Host Broker request digest")
        if (
            self.result_digest is not None
            and not _DIGEST.fullmatch(self.result_digest)
        ):
            raise BrokerContractError("invalid Host Broker result digest")
        if self.disposition == "completed" and self.result_digest is None:
            raise BrokerContractError(
                "a completed Host event must bind a result"
            )
        if self.disposition != "completed" and self.result_digest is not None:
            raise BrokerContractError(
                "only a completed Host event may bind a result"
            )
        if not _DIGEST.fullmatch(self.policy_digest):
            raise BrokerContractError("invalid Host Broker policy digest")


class HostBroker:
    """Consume one real broker frame and retain immutable Host observations."""

    def __init__(
        self,
        *,
        declared_fd: int,
        policy_digest: str,
        handlers: Mapping[str, Callable[[Mapping[str, object]], object]],
    ) -> None:
        if type(declared_fd) is not int or declared_fd < 3:
            raise BrokerContractError("declared broker FD must be an integer")
        if not _DIGEST.fullmatch(policy_digest):
            raise BrokerContractError("invalid Host Broker policy digest")
        if type(handlers) is not dict:
            raise BrokerContractError("Host Broker handlers must be a dict")
        selected: dict[
            str,
            Callable[[Mapping[str, object]], object],
        ] = {}
        for request_kind, handler in handlers.items():
            if (
                type(request_kind) is not str
                or not _REQUEST_KIND.fullmatch(request_kind)
                or not callable(handler)
            ):
                raise BrokerContractError("invalid Host Broker handler")
            selected[request_kind] = handler
        duplicated_fd = -1
        channel: socket.socket | None = None
        try:
            duplicated_fd = os.dup(declared_fd)
            os.set_inheritable(duplicated_fd, False)
            channel = socket.socket(fileno=duplicated_fd)
            duplicated_fd = -1
            if (
                channel.family != socket.AF_UNIX
                or channel.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE)
                != socket.SOCK_STREAM
            ):
                raise BrokerContractError(
                    "declared broker FD must be a Unix stream socket"
                )
            channel.getpeername()
        except BrokerContractError:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise
        except (OSError, ValueError) as error:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise BrokerContractError(
                "declared broker FD is unavailable"
            ) from error

        self._channel = channel
        self._policy_digest = policy_digest
        self._handlers = MappingProxyType(selected)
        self._events: list[HostBrokerEvent] = []
        self._next_event = 1
        self._event_lock = threading.Lock()
        self._serve_lock = threading.Lock()
        self._served = False
        self._closed = False

    @property
    def events(self) -> tuple[HostBrokerEvent, ...]:
        with self._event_lock:
            return tuple(self._events)

    def close(self) -> None:
        """Close the duplicated Host endpoint; safe to call repeatedly."""

        with self._serve_lock:
            if self._closed:
                return
            self._closed = True
            self._channel.close()

    def _record_event(
        self,
        *,
        event_id: str,
        request_kind: str,
        disposition: Literal["allowed", "denied", "completed", "failed"],
        request_digest: str,
        result_digest: str | None = None,
    ) -> None:
        with self._event_lock:
            self._events.append(
                HostBrokerEvent(
                    event_id=event_id,
                    request_kind=request_kind,
                    disposition=disposition,
                    request_digest=request_digest,
                    result_digest=result_digest,
                    policy_digest=self._policy_digest,
                )
            )

    def _process_observed_request(
        self,
        request: Mapping[str, object],
    ) -> tuple[Literal["completed", "denied"], object | None]:
        """Apply policy to the request already consumed from the real wire."""

        snapshotted, encoded = _canonical_snapshot(request)
        if type(snapshotted) is not dict:
            raise BrokerContractError("broker request must be an object")
        if set(snapshotted) != _REQUEST_FIELDS:
            raise BrokerContractError("broker request fields are not exact")
        request_kind = snapshotted["request_kind"]
        arguments = snapshotted["arguments"]
        if (
            type(request_kind) is not str
            or not _REQUEST_KIND.fullmatch(request_kind)
            or type(arguments) is not dict
        ):
            raise BrokerContractError("invalid broker request")
        request_digest = _digest_bytes(encoded)

        with self._event_lock:
            event_id = f"broker-{self._next_event:08d}"
            self._next_event += 1
            handler = self._handlers.get(request_kind)

        if handler is None:
            self._record_event(
                event_id=event_id,
                request_kind=request_kind,
                disposition="denied",
                request_digest=request_digest,
            )
            return "denied", None

        self._record_event(
            event_id=event_id,
            request_kind=request_kind,
            disposition="allowed",
            request_digest=request_digest,
        )

        try:
            result = handler(MappingProxyType(arguments))
            result_snapshot, result_bytes = _canonical_snapshot(result)
        except BaseException as error:
            self._record_event(
                event_id=event_id,
                request_kind=request_kind,
                disposition="failed",
                request_digest=request_digest,
            )
            if not isinstance(error, Exception):
                raise
            raise BrokerExecutionError("Host Broker handler failed") from error

        self._record_event(
            event_id=event_id,
            request_kind=request_kind,
            disposition="completed",
            request_digest=request_digest,
            result_digest=_digest_bytes(result_bytes),
        )
        return "completed", result_snapshot

    def _send_response(self, value: object) -> None:
        try:
            rpc.send_one_frame(self._channel, value)
        except (OSError, rpc.RpcError) as error:
            raise BrokerContractError(
                "Host Broker response transport failed"
            ) from error

    def serve_one(self, *, deadline: float) -> object | None:
        """Consume exactly one canonical request from the duplicated socket."""

        if type(deadline) not in {float, int}:
            raise BrokerContractError("Host Broker deadline is invalid")
        with self._serve_lock:
            if self._closed:
                raise BrokerContractError("Host Broker is closed")
            if self._served:
                raise BrokerContractError("Host Broker is single-use")
            self._served = True
            try:
                request = rpc.receive_one_frame(
                    self._channel,
                    deadline=float(deadline),
                )
            except (OSError, rpc.RpcError) as error:
                raise BrokerContractError(
                    "Host Broker request transport failed"
                ) from error
            if type(request) is not dict:
                raise BrokerContractError("broker request must be an object")

            disposition, result = self._process_observed_request(request)
            self._send_response(
                {
                    "disposition": disposition,
                    "result": result,
                }
            )
            return result
