"""Host-owned, default-deny egress guard for the Stage-D live bridge.

The candidate namespace has no network interface.  A small loopback proxy in
that namespace forwards HTTP CONNECT bytes over a single host-owned Unix
socket.  The host guard validates the destination before opening an upstream
socket.  This is deliberately narrower than a general-purpose proxy: only
``chatgpt.com:443`` is accepted and every other request is rejected.

The module also provides a deterministic contract/digest.  The contract is a
binding input; it is not a claim that a live Provider call has succeeded.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import select
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

if __package__:
    from .egress_receipt import (
        EGRESS_RECEIPT_RECORD_TYPE,
        EGRESS_RECEIPT_V3_RECORD_TYPE,
        RECEIPT_COUNTER_FIELDS,
        RECEIPT_LIMIT_FIELDS,
        EgressAttemptBinding,
        EgressAttemptBindingV3,
        EgressReceiptError,
        egress_receipt_self_digest,
        validate_e4_egress_receipt_v3,
        validate_egress_receipt_v2,
    )
else:  # Standalone proxy-bridge child; HostEgressGuard fails closed below.
    EGRESS_RECEIPT_RECORD_TYPE = "stage_d_egress_guard_receipt_v2"
    RECEIPT_COUNTER_FIELDS = frozenset()
    RECEIPT_LIMIT_FIELDS = frozenset()


class EgressGuardError(ValueError):
    """The egress guard contract or runtime request is invalid."""


EGRESS_GUARD_RECORD_TYPE = "stage_d_egress_guard_v2"
EGRESS_GUARD_RECEIPT_RECORD_TYPE = EGRESS_RECEIPT_RECORD_TYPE
EGRESS_GUARD_ID = "stage-d-chatgpt-egress-guard-v2"
EGRESS_GUARD_SOCKET_DEST = "/run/ghb-egress/guard.sock"
EGRESS_GUARD_PROXY_PORT = 18080
EGRESS_GUARD_MAX_HEADER_BYTES = 16 * 1024
EGRESS_GUARD_MAX_CONNECTIONS = 8
EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS = 4
EGRESS_GUARD_MAX_BYTES_PER_CONNECTION = 16 * 1024 * 1024
EGRESS_GUARD_MAX_TOTAL_BYTES = 64 * 1024 * 1024
EGRESS_GUARD_MAX_CONNECTION_SECONDS = 900
EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS = 1
PROXY_MAX_CONNECTIONS = EGRESS_GUARD_MAX_CONNECTIONS
PROXY_MAX_CONCURRENT_CONNECTIONS = EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS
PROXY_SHUTDOWN_GRACE_SECONDS = EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS


class _QuotaExceeded(EgressGuardError):
    """An admitted connection exhausted a host-enforced runtime quota."""


@dataclass(eq=False, slots=True)
class _ConnectionState:
    client: socket.socket
    deadline: float
    upstream: socket.socket | None = None
    bytes_forwarded: int = 0
    termination_reason: str | None = None
    deadline_enforced: bool = False


_RECEIPT_LIMIT_FIELDS = RECEIPT_LIMIT_FIELDS
_RECEIPT_COUNTER_FIELDS = RECEIPT_COUNTER_FIELDS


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
        raise EgressGuardError("egress guard value is not canonical JSON") from error


def _without_digest(value: Mapping[str, object]) -> dict[str, object]:
    result = dict(value)
    result.pop("self_digest", None)
    return result


def _validated_route(value: Mapping[str, object]) -> dict[str, object]:
    if type(value) is not dict:
        raise EgressGuardError("egress guard Auth Route is invalid")
    try:
        from .auth_route import validate_historical_e3_auth_route_contract_v1

        route = validate_historical_e3_auth_route_contract_v1(value)
    except Exception:
        raise EgressGuardError("egress guard Auth Route is invalid") from None
    if type(route) is not dict:
        raise EgressGuardError("egress guard Auth Route is invalid")
    return dict(route)


def _validated_dormant_e4_route(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise EgressGuardError("dormant e4 egress guard Auth Route is invalid")
    try:
        from .auth_route import validate_e4_auth_route_contract_v2

        route = validate_e4_auth_route_contract_v2(value)
    except Exception:
        raise EgressGuardError(
            "dormant e4 egress guard Auth Route is invalid"
        ) from None
    return dict(route)


def egress_guard_digest(value: Mapping[str, object]) -> str:
    """Digest the policy without trusting a producer-supplied self digest."""

    if type(value) is not dict:
        raise EgressGuardError("egress guard record must be an object")
    record = dict(value)
    return "sha256:" + hashlib.sha256(_canonical(_without_digest(record))).hexdigest()


def egress_guard_receipt_digest(value: Mapping[str, object]) -> str:
    """Digest one runtime receipt without trusting its supplied self digest."""

    try:
        return egress_receipt_self_digest(value)
    except EgressReceiptError as error:
        raise EgressGuardError(str(error)) from error


def _egress_guard_record_from_route(route: dict[str, object]) -> dict[str, object]:
    expected_target = {
        "scheme": "https",
        "host": route["connect_host"],
        "port": route["connect_port"],
    }
    record: dict[str, object] = {
        "record_type": EGRESS_GUARD_RECORD_TYPE,
        "guard_id": EGRESS_GUARD_ID,
        "auth_route_contract_digest": route["self_digest"],
        "protocol": "http-connect-over-host-unix-socket-v1",
        "deny_default": True,
        "allowed_targets": [expected_target],
        "dns_mode": "host_guard_resolves_once_per_connection",
        "direct_network": "candidate_namespace_unshare_net",
        "proxy_bypass": "no_route_and_no_proxy_environment",
        "candidate_proxy": {
            "listen_host": "127.0.0.1",
            "listen_port": EGRESS_GUARD_PROXY_PORT,
            "socket_destination": EGRESS_GUARD_SOCKET_DEST,
            "max_connections": PROXY_MAX_CONNECTIONS,
            "max_concurrent_connections": PROXY_MAX_CONCURRENT_CONNECTIONS,
            "shutdown_grace_seconds": PROXY_SHUTDOWN_GRACE_SECONDS,
        },
        "host_socket": {
            "mode": "0600",
            "max_header_bytes": EGRESS_GUARD_MAX_HEADER_BYTES,
            "max_connections": EGRESS_GUARD_MAX_CONNECTIONS,
            "max_concurrent_connections": EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS,
            "max_bytes_per_connection": EGRESS_GUARD_MAX_BYTES_PER_CONNECTION,
            "max_total_bytes": EGRESS_GUARD_MAX_TOTAL_BYTES,
            "max_connection_seconds": EGRESS_GUARD_MAX_CONNECTION_SECONDS,
            "shutdown_grace_seconds": EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS,
        },
        "upstream": {
            "tls_passthrough": True,
            "public_ip_only": True,
            "sni_required": route["sni_host"],
            "redirects": "not_followed_by_guard",
            "proxy_auth": "rejected",
        },
    }
    record["self_digest"] = egress_guard_digest(record)
    return record


def egress_guard_record(
    *, auth_route_contract: Mapping[str, object]
) -> dict[str, object]:
    return _egress_guard_record_from_route(_validated_route(auth_route_contract))


def dormant_e4_egress_guard_record(
    *, auth_route_contract: object
) -> dict[str, object]:
    """Build the unchanged v2 network policy against a dormant e4 route."""

    return _egress_guard_record_from_route(
        _validated_dormant_e4_route(auth_route_contract)
    )


def build_dormant_e4_guard_receipt_v3(
    *, auth_route_contract: object, attempt_binding: object
) -> dict[str, object]:
    """Build one closed zero-network Receipt v3 for the locked fake harness."""

    if type(attempt_binding) is not EgressAttemptBindingV3:
        raise EgressGuardError("dormant e4 attempt binding is invalid")
    route = _validated_dormant_e4_route(auth_route_contract)
    if attempt_binding.auth_route_contract_digest != route["self_digest"]:
        raise EgressGuardError("dormant e4 attempt Auth Route drifted")
    policy = dormant_e4_egress_guard_record(auth_route_contract=route)
    host_socket = policy["host_socket"]
    if type(host_socket) is not dict:  # pragma: no cover - builder invariant
        raise EgressGuardError("dormant e4 guard limits are invalid")
    counters = {field: 0 for field in RECEIPT_COUNTER_FIELDS}
    receipt: dict[str, object] = {
        "record_type": EGRESS_RECEIPT_V3_RECORD_TYPE,
        "schema_version": 3,
        "guard_id": EGRESS_GUARD_ID,
        "guard_instance_id": "sha256:" + hashlib.sha256(
            (
                f"dormant-e4:{attempt_binding.ledger_attempt_ordinal}:"
                f"{attempt_binding.evidence_root_digest}"
            ).encode("ascii")
        ).hexdigest(),
        "experiment_generation": attempt_binding.experiment_generation,
        "authorization_id": attempt_binding.authorization_id,
        "authorization_scope_digest": attempt_binding.authorization_scope_digest,
        "single_use_nonce_digest": attempt_binding.single_use_nonce_digest,
        "boundary_digest": attempt_binding.boundary_digest,
        "auth_route_contract_digest": attempt_binding.auth_route_contract_digest,
        "policy_digest": policy["self_digest"],
        "authorization_phase": attempt_binding.authorization_phase,
        "trial_id_digest": attempt_binding.trial_id_digest,
        "call_index": attempt_binding.call_index,
        "schedule_digest": attempt_binding.schedule_digest,
        "ledger_attempt_ordinal": attempt_binding.ledger_attempt_ordinal,
        "evidence_root_digest": attempt_binding.evidence_root_digest,
        "reserved_generation_phase_ledger_digest": (
            attempt_binding.reserved_generation_phase_ledger_digest
        ),
        "state": "closed",
        "limits": {field: host_socket[field] for field in RECEIPT_LIMIT_FIELDS},
        "counters": counters,
        "self_digest": "",
    }
    receipt["self_digest"] = egress_receipt_self_digest(receipt)
    try:
        validate_e4_egress_receipt_v3(
            value=receipt,
            expected_binding=attempt_binding,
            expected_policy_digest=str(policy["self_digest"]),
            expected_limits={
                field: host_socket[field] for field in RECEIPT_LIMIT_FIELDS
            },
        )
    except EgressReceiptError as error:  # pragma: no cover - builder invariant
        raise EgressGuardError(str(error)) from error
    return receipt


def build_e4_guard_receipt_v3(**values: object) -> dict[str, object]:
    """Build the explicit e4/v3 guard receipt candidate."""

    return build_dormant_e4_guard_receipt_v3(**values)


def e4_egress_guard_record_v3(*, auth_route_contract: object) -> dict[str, object]:
    """Build the route-bound e4 guard policy without network activity."""

    return dormant_e4_egress_guard_record(auth_route_contract=auth_route_contract)


def validate_egress_guard_record(
    value: Mapping[str, object], *, auth_route_contract: Mapping[str, object]
) -> None:
    route = _validated_route(auth_route_contract)
    if type(value) is not dict:
        raise EgressGuardError("egress guard record must be an object")
    expected = set(egress_guard_record(auth_route_contract=route))
    if set(value) != expected:
        raise EgressGuardError("egress guard record fields are not closed")
    canonical = egress_guard_record(auth_route_contract=route)
    candidate = _without_digest(value)
    if candidate != _without_digest(canonical):
        raise EgressGuardError("egress guard policy drifted")
    if value["self_digest"] != egress_guard_digest(value):
        raise EgressGuardError("egress guard self digest is invalid")


def validate_egress_guard_receipt(
    value: Mapping[str, object],
    *,
    auth_route_contract: Mapping[str, object],
    attempt_binding: EgressAttemptBinding,
) -> None:
    """Compatibility entry point backed by the closed Receipt v2 validator."""

    route = _validated_route(auth_route_contract)
    policy = egress_guard_record(auth_route_contract=route)
    host_socket = policy["host_socket"]
    if type(host_socket) is not dict:  # pragma: no cover - record invariant
        raise EgressGuardError("egress guard policy limits are invalid")
    expected_limits = {
        field: host_socket[field] for field in _RECEIPT_LIMIT_FIELDS
    }
    try:
        validate_egress_receipt_v2(
            value,
            expected_binding=attempt_binding,
            expected_policy_digest=str(policy["self_digest"]),
            expected_limits=expected_limits,
        )
    except EgressReceiptError as error:
        raise EgressGuardError(str(error)) from error


def validate_connect_authority(
    authority: str, *, auth_route_contract: Mapping[str, object]
) -> tuple[str, int]:
    """Validate the only CONNECT authority accepted by the host guard."""

    if type(authority) is not str or not authority or len(authority) > 255:
        raise EgressGuardError("CONNECT authority is invalid")
    if any(char.isspace() for char in authority) or any(char in authority for char in "/\\@[]"):
        raise EgressGuardError("CONNECT authority contains forbidden syntax")
    if authority.count(":") != 1:
        raise EgressGuardError("CONNECT authority must be host:port")
    host, port_text = authority.rsplit(":", 1)
    route = _validated_route(auth_route_contract)
    if host != route["connect_host"] or not port_text.isdecimal():
        raise EgressGuardError("CONNECT target is not approved")
    port = int(port_text, 10)
    if port != route["connect_port"]:
        raise EgressGuardError("CONNECT port is not approved")
    return host, port


def _read_headers(stream: socket.socket, *, limit: int) -> bytes:
    data = bytearray()
    while b"\r\n\r\n" not in data:
        if len(data) >= limit:
            raise EgressGuardError("proxy headers exceed the guard limit")
        chunk = stream.recv(min(4096, limit - len(data)))
        if not chunk:
            raise EgressGuardError("proxy request ended before headers")
        data.extend(chunk)
    return bytes(data)


def _parse_connect_request(
    payload: bytes, *, auth_route_contract: Mapping[str, object]
) -> tuple[str, int]:
    try:
        text = payload.decode("ascii")
    except UnicodeDecodeError as error:
        raise EgressGuardError("proxy request is not ASCII headers") from error
    header_text, remainder = text.split("\r\n\r\n", 1)
    if remainder:
        raise EgressGuardError("proxy request contains a body before CONNECT")
    lines = header_text.split("\r\n")
    if len(lines) < 2:
        raise EgressGuardError("proxy request is incomplete")
    request = lines[0].split(" ")
    if len(request) != 3 or request[0] != "CONNECT" or request[2] != "HTTP/1.1":
        raise EgressGuardError("only HTTP/1.1 CONNECT is accepted")
    host_headers: list[str] = []
    for line in lines[1:]:
        if ":" not in line:
            raise EgressGuardError("proxy header is malformed")
        name, value = line.split(":", 1)
        name = name.strip().lower()
        value = value.strip()
        if name == "host":
            host_headers.append(value)
        elif name in {"proxy-authorization", "content-length", "transfer-encoding"}:
            raise EgressGuardError("proxy header is not allowed")
    if host_headers != [request[1]]:
        raise EgressGuardError("CONNECT Host header does not match authority")
    return validate_connect_authority(
        request[1], auth_route_contract=auth_route_contract
    )


def _tls_client_hello_sni(payload: bytes) -> str | None:
    """Return the first SNI from a complete ClientHello, or ``None`` if partial."""

    if len(payload) < 5:
        return None
    if payload[0] != 22 or payload[1:3] not in {b"\x03\x01", b"\x03\x02", b"\x03\x03", b"\x03\x04"}:
        raise EgressGuardError("CONNECT payload is not TLS")
    record_length = int.from_bytes(payload[3:5], "big")
    if record_length <= 0 or record_length > 65535:
        raise EgressGuardError("TLS record length is invalid")
    if len(payload) < 5 + record_length:
        return None
    body = payload[5 : 5 + record_length]
    if len(body) < 4 or body[0] != 1:
        raise EgressGuardError("TLS payload is not ClientHello")
    hello_length = int.from_bytes(body[1:4], "big")
    if hello_length > len(body) - 4:
        return None
    hello = body[4 : 4 + hello_length]
    if len(hello) < 34:
        raise EgressGuardError("TLS ClientHello is truncated")
    offset = 34
    session_length = hello[offset]
    offset += 1 + session_length
    if offset + 2 > len(hello):
        raise EgressGuardError("TLS session id is truncated")
    cipher_length = int.from_bytes(hello[offset : offset + 2], "big")
    offset += 2 + cipher_length
    if offset >= len(hello):
        raise EgressGuardError("TLS compression methods are truncated")
    compression_length = hello[offset]
    offset += 1 + compression_length
    if offset + 2 > len(hello):
        raise EgressGuardError("TLS extensions length is truncated")
    extension_length = int.from_bytes(hello[offset : offset + 2], "big")
    offset += 2
    end = offset + extension_length
    if end > len(hello):
        raise EgressGuardError("TLS extensions are truncated")
    while offset + 4 <= end:
        extension_type = int.from_bytes(hello[offset : offset + 2], "big")
        length = int.from_bytes(hello[offset + 2 : offset + 4], "big")
        offset += 4
        extension = hello[offset : offset + length]
        if len(extension) != length:
            raise EgressGuardError("TLS extension is truncated")
        offset += length
        if extension_type != 0:
            continue
        if len(extension) < 2:
            raise EgressGuardError("TLS SNI extension is truncated")
        names_length = int.from_bytes(extension[:2], "big")
        position = 2
        names_end = position + names_length
        if names_end > len(extension):
            raise EgressGuardError("TLS SNI names are truncated")
        while position + 3 <= names_end:
            name_type = extension[position]
            name_length = int.from_bytes(extension[position + 1 : position + 3], "big")
            position += 3
            name = extension[position : position + name_length]
            position += name_length
            if len(name) != name_length:
                raise EgressGuardError("TLS SNI name is truncated")
            if name_type == 0:
                try:
                    return name.decode("idna").lower()
                except UnicodeError as error:
                    raise EgressGuardError("TLS SNI name is invalid") from error
        return ""
    return ""


def _relay(left: socket.socket, right: socket.socket) -> None:
    sockets = [left, right]
    while True:
        readable, _, _ = select.select(sockets, [], [], 30.0)
        if not readable:
            raise EgressGuardError("egress relay timed out")
        for source in readable:
            data = source.recv(64 * 1024)
            if not data:
                return
            target = right if source is left else left
            target.sendall(data)


class HostEgressGuard:
    """A host-side Unix-socket guard with an explicit default-deny policy."""

    def __init__(
        self,
        socket_path: Path,
        *,
        auth_route_contract: Mapping[str, object],
        attempt_binding: EgressAttemptBinding,
        connector: Callable[[str, int], socket.socket] | None = None,
    ) -> None:
        if not __package__:
            raise EgressGuardError("host guard requires package context")
        if not socket_path.is_absolute():
            raise EgressGuardError("guard socket path must be absolute")
        self.socket_path = socket_path
        self._auth_route_contract = _validated_route(auth_route_contract)
        if type(attempt_binding) is not EgressAttemptBinding:
            raise EgressGuardError("egress attempt binding is invalid")
        if (
            attempt_binding.auth_route_contract_digest
            != self._auth_route_contract["self_digest"]
        ):
            raise EgressGuardError("egress attempt binding Auth Route drifted")
        self._attempt_binding = attempt_binding
        instance_token = secrets.token_bytes(16)
        if type(instance_token) is not bytes or len(instance_token) != 16:
            raise EgressGuardError("egress guard instance token is invalid")
        self._guard_instance_id = (
            "sha256:" + hashlib.sha256(instance_token).hexdigest()
        )
        self._expected_sni = self._auth_route_contract["sni_host"]
        self._connector = connector or self._default_connector
        self._server: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._deadline_thread: threading.Thread | None = None
        self._deadline_changed = threading.Event()
        self._workers: set[threading.Thread] = set()
        self._quota_lock = threading.Lock()
        self._max_connections = EGRESS_GUARD_MAX_CONNECTIONS
        self._max_concurrent_connections = EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS
        self._max_bytes_per_connection = EGRESS_GUARD_MAX_BYTES_PER_CONNECTION
        self._max_total_bytes = EGRESS_GUARD_MAX_TOTAL_BYTES
        self._max_connection_seconds = EGRESS_GUARD_MAX_CONNECTION_SECONDS
        self._shutdown_grace_seconds = EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS
        self._policy_digest = egress_guard_record(
            auth_route_contract=self._auth_route_contract
        )["self_digest"]
        self._connections_admitted = 0
        self._connections_completed = 0
        self._active_connections = 0
        self._peak_active_connections = 0
        self._connections: set[_ConnectionState] = set()
        self._bytes_client_to_upstream = 0
        self._bytes_upstream_to_client = 0
        self._max_connection_bytes = 0
        self._rejections = {
            "total_connections": 0,
            "concurrency": 0,
            "total_bytes": 0,
            "shutdown": 0,
        }
        self._terminations = {
            "per_connection_bytes": 0,
            "total_bytes": 0,
            "connection_duration": 0,
            "shutdown": 0,
        }
        self._requests_denied = 0
        self._tunnels_established = 0
        self._upstream_failures = 0
        self._close_lock = threading.Lock()
        self._closed = False
        self._close_incomplete = False
        self._started = False

    @staticmethod
    def _default_connector(host: str, port: int) -> socket.socket:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        last_error: OSError | None = None
        for family, socktype, proto, _canonname, sockaddr in addresses:
            try:
                address = ipaddress.ip_address(str(sockaddr[0]))
            except ValueError:
                continue
            if not address.is_global:
                continue
            try:
                upstream = socket.socket(family, socktype, proto)
                upstream.settimeout(10)
                upstream.connect(sockaddr)
                upstream.settimeout(None)
                return upstream
            except OSError as error:
                last_error = error
                try:
                    upstream.close()
                except UnboundLocalError:
                    pass
        raise OSError("approved endpoint could not be reached") from last_error

    def start(self) -> None:
        if self._closed:
            raise EgressGuardError("guard is closed")
        if self._server is not None:
            raise EgressGuardError("guard is already running")
        self.socket_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.socket_path.exists():
            if not stat.S_ISSOCK(self.socket_path.stat().st_mode):
                raise EgressGuardError("guard socket path is occupied")
            self.socket_path.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            server.bind(str(self.socket_path))
            os.chmod(self.socket_path, 0o600)
            server.listen(EGRESS_GUARD_MAX_CONNECTIONS)
            server.settimeout(0.2)
        except OSError:
            server.close()
            raise
        self._server = server
        self._started = True
        self._deadline_thread = threading.Thread(
            target=self._enforce_connection_deadlines,
            name="ghb-egress-deadlines",
            daemon=True,
        )
        self._deadline_thread.start()
        self._thread = threading.Thread(target=self._serve, name="ghb-egress-guard", daemon=True)
        self._thread.start()

    @staticmethod
    def _interrupt_connection(connection: _ConnectionState) -> None:
        for stream in (connection.upstream, connection.client):
            if stream is None:
                continue
            try:
                stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                stream.close()
            except OSError:
                pass

    def _enforce_connection_deadlines(self) -> None:
        while not self._stop.is_set():
            now = time.monotonic()
            expired: list[_ConnectionState] = []
            next_deadline: float | None = None
            with self._quota_lock:
                for connection in self._connections:
                    if connection.deadline_enforced:
                        continue
                    if connection.deadline <= now:
                        connection.deadline_enforced = True
                        self._mark_termination_locked(connection, "connection_duration")
                        expired.append(connection)
                    elif next_deadline is None or connection.deadline < next_deadline:
                        next_deadline = connection.deadline
            for connection in expired:
                self._interrupt_connection(connection)
            timeout = 0.2 if next_deadline is None else max(0.0, next_deadline - time.monotonic())
            self._deadline_changed.wait(timeout=timeout)
            self._deadline_changed.clear()

    def _serve(self) -> None:
        server = self._server
        if server is None:
            return
        while not self._stop.is_set():
            try:
                client, _ = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            connection = self._admit_connection(client)
            if connection is None:
                try:
                    client.sendall(b"HTTP/1.1 429 Too Many Requests\r\nConnection: close\r\n\r\n")
                except OSError:
                    pass
                finally:
                    client.close()
                continue
            worker = threading.Thread(target=self._run_worker, args=(connection,), daemon=True)
            with self._quota_lock:
                self._workers.add(worker)
            worker.start()

    def _admit_connection(self, client: socket.socket) -> _ConnectionState | None:
        with self._quota_lock:
            if self._stop.is_set():
                self._rejections["shutdown"] += 1
                return None
            if self._connections_admitted >= self._max_connections:
                self._rejections["total_connections"] += 1
                return None
            if self._active_connections >= self._max_concurrent_connections:
                self._rejections["concurrency"] += 1
                return None
            if self._total_bytes_locked() >= self._max_total_bytes:
                self._rejections["total_bytes"] += 1
                return None
            connection = _ConnectionState(
                client=client,
                deadline=time.monotonic() + self._max_connection_seconds,
            )
            self._connections_admitted += 1
            self._active_connections += 1
            self._peak_active_connections = max(
                self._peak_active_connections,
                self._active_connections,
            )
            self._connections.add(connection)
            self._deadline_changed.set()
            return connection

    def _run_worker(self, connection: _ConnectionState) -> None:
        try:
            self._handle(connection)
        finally:
            with self._quota_lock:
                self._active_connections -= 1
                self._connections_completed += 1
                self._max_connection_bytes = max(
                    self._max_connection_bytes,
                    connection.bytes_forwarded,
                )
                self._connections.discard(connection)
                self._workers.discard(threading.current_thread())
                self._deadline_changed.set()

    def _total_bytes_locked(self) -> int:
        return self._bytes_client_to_upstream + self._bytes_upstream_to_client

    def _mark_termination_locked(
        self,
        connection: _ConnectionState,
        reason: str,
    ) -> None:
        if connection.termination_reason is None:
            connection.termination_reason = reason
            self._terminations[reason] += 1

    def _mark_termination(self, connection: _ConnectionState, reason: str) -> None:
        with self._quota_lock:
            self._mark_termination_locked(connection, reason)

    def _remaining(self, connection: _ConnectionState) -> float:
        if self._stop.is_set():
            self._mark_termination(connection, "shutdown")
            raise _QuotaExceeded("egress guard is shutting down")
        remaining = connection.deadline - time.monotonic()
        if remaining <= 0:
            self._mark_termination(connection, "connection_duration")
            raise _QuotaExceeded("egress connection duration quota exhausted")
        return remaining

    def _recv_before_deadline(
        self,
        connection: _ConnectionState,
        stream: socket.socket,
        size: int,
    ) -> bytes:
        stream.settimeout(self._remaining(connection))
        try:
            return stream.recv(size)
        except socket.timeout as error:
            self._mark_termination(connection, "connection_duration")
            raise _QuotaExceeded("egress connection duration quota exhausted") from error

    def _read_guard_headers(self, connection: _ConnectionState) -> bytes:
        data = bytearray()
        while b"\r\n\r\n" not in data:
            if len(data) >= EGRESS_GUARD_MAX_HEADER_BYTES:
                raise EgressGuardError("proxy headers exceed the guard limit")
            chunk = self._recv_before_deadline(
                connection,
                connection.client,
                min(4096, EGRESS_GUARD_MAX_HEADER_BYTES - len(data)),
            )
            if not chunk:
                raise EgressGuardError("proxy request ended before headers")
            data.extend(chunk)
        return bytes(data)

    def _forward(
        self,
        connection: _ConnectionState,
        target: socket.socket,
        data: bytes,
        *,
        client_to_upstream: bool,
    ) -> None:
        target.settimeout(self._remaining(connection))
        with self._quota_lock:
            connection_remaining = self._max_bytes_per_connection - connection.bytes_forwarded
            total_remaining = self._max_total_bytes - self._total_bytes_locked()
            allowed = max(0, min(len(data), connection_remaining, total_remaining))
            connection.bytes_forwarded += allowed
            if client_to_upstream:
                self._bytes_client_to_upstream += allowed
            else:
                self._bytes_upstream_to_client += allowed
            if allowed != len(data):
                reason = (
                    "per_connection_bytes"
                    if connection_remaining <= total_remaining
                    else "total_bytes"
                )
                self._mark_termination_locked(connection, reason)
        if allowed:
            target.sendall(data[:allowed])
        if allowed != len(data):
            raise _QuotaExceeded("egress relay byte quota exhausted")

    def _relay_guarded(
        self,
        connection: _ConnectionState,
        left: socket.socket,
        right: socket.socket,
    ) -> None:
        sockets = [left, right]
        while True:
            remaining = self._remaining(connection)
            readable, _, _ = select.select(sockets, [], [], min(30.0, remaining))
            if not readable:
                if connection.deadline - time.monotonic() <= 0:
                    raise _QuotaExceeded("egress connection duration quota exhausted")
                raise EgressGuardError("egress relay timed out")
            for source in readable:
                data = source.recv(64 * 1024)
                if not data:
                    return
                target = right if source is left else left
                self._forward(
                    connection,
                    target,
                    data,
                    client_to_upstream=source is left,
                )

    def _handle(self, connection: _ConnectionState) -> None:
        client = connection.client
        upstream: socket.socket | None = None
        try:
            payload = self._read_guard_headers(connection)
            try:
                host, port = _parse_connect_request(
                    payload, auth_route_contract=self._auth_route_contract
                )
            except EgressGuardError:
                with self._quota_lock:
                    self._requests_denied += 1
                client.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                return
            try:
                upstream = self._connector(host, port)
            except OSError:
                with self._quota_lock:
                    self._upstream_failures += 1
                client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
                return
            if self._stop.is_set():
                with self._quota_lock:
                    self._rejections["shutdown"] += 1
                    self._mark_termination_locked(connection, "shutdown")
                try:
                    upstream.close()
                except OSError:
                    pass
                upstream = None
                return
            client.settimeout(self._remaining(connection))
            with self._quota_lock:
                connection.upstream = upstream
            client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            hello = bytearray()
            while True:
                chunk = self._recv_before_deadline(connection, client, 16 * 1024)
                if not chunk:
                    raise EgressGuardError("TLS ClientHello was not provided")
                hello.extend(chunk)
                if len(hello) > 128 * 1024:
                    raise EgressGuardError("TLS ClientHello exceeds the guard limit")
                sni = _tls_client_hello_sni(bytes(hello))
                if sni is None:
                    continue
                if sni != self._expected_sni:
                    with self._quota_lock:
                        self._requests_denied += 1
                    raise EgressGuardError("TLS SNI is not approved")
                self._forward(
                    connection,
                    upstream,
                    bytes(hello),
                    client_to_upstream=True,
                )
                with self._quota_lock:
                    self._tunnels_established += 1
                break
            client.settimeout(None)
            self._relay_guarded(connection, client, upstream)
        except _QuotaExceeded:
            pass
        except (EgressGuardError, OSError):
            try:
                client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
        finally:
            for stream in (upstream, client):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass

    def close(self) -> None:
        with self._close_lock:
            if self._closed and not self._close_incomplete:
                return
            self._closed = True
            deadline = time.monotonic() + self._shutdown_grace_seconds
            self._stop.set()
            self._deadline_changed.set()
            server = self._server
            self._server = None
            if server is not None:
                try:
                    server.close()
                except OSError:
                    pass
            with self._quota_lock:
                connections = tuple(self._connections)
                workers = tuple(self._workers)
                for connection in connections:
                    self._mark_termination_locked(connection, "shutdown")
            for connection in connections:
                self._interrupt_connection(connection)

            def join_with_budget(thread: threading.Thread | None) -> None:
                if thread is None:
                    return
                remaining = deadline - time.monotonic()
                if remaining > 0:
                    thread.join(timeout=remaining)

            join_with_budget(self._deadline_thread)
            join_with_budget(self._thread)
            for worker in workers:
                join_with_budget(worker)
            with self._quota_lock:
                self._workers = {worker for worker in self._workers if worker.is_alive()}
                self._close_incomplete = bool(self._workers or self._active_connections)
            try:
                self.socket_path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                pass
            if self._close_incomplete:
                raise EgressGuardError("egress guard close budget expired with live work")
            try:
                self.socket_path.parent.rmdir()
            except OSError:
                pass

    def receipt(self) -> dict[str, object]:
        """Return a digest-bound snapshot of enforced quotas and runtime counters."""

        with self._quota_lock:
            max_connection_bytes = max(
                [self._max_connection_bytes]
                + [connection.bytes_forwarded for connection in self._connections]
            )
            rejection_count = sum(self._rejections.values())
            counters: dict[str, int] = {
                "connections_admitted": self._connections_admitted,
                "connections_completed": self._connections_completed,
                "active_connections": self._active_connections,
                "peak_active_connections": self._peak_active_connections,
                "connections_rejected": rejection_count,
                "total_connection_rejections": self._rejections["total_connections"],
                "concurrency_rejections": self._rejections["concurrency"],
                "total_byte_rejections": self._rejections["total_bytes"],
                "shutdown_rejections": self._rejections["shutdown"],
                "requests_denied": self._requests_denied,
                "tunnels_established": self._tunnels_established,
                "upstream_failures": self._upstream_failures,
                "bytes_client_to_upstream": self._bytes_client_to_upstream,
                "bytes_upstream_to_client": self._bytes_upstream_to_client,
                "bytes_total": self._total_bytes_locked(),
                "max_connection_bytes": max_connection_bytes,
                "per_connection_byte_terminations": self._terminations[
                    "per_connection_bytes"
                ],
                "total_byte_terminations": self._terminations["total_bytes"],
                "connection_duration_terminations": self._terminations[
                    "connection_duration"
                ],
                "shutdown_terminations": self._terminations["shutdown"],
                "workers_alive": len(self._workers),
            }
        if self._close_incomplete:
            state = "closing"
        else:
            state = "closed" if self._closed else ("running" if self._started else "not_started")
        receipt: dict[str, object] = {
            "record_type": EGRESS_GUARD_RECEIPT_RECORD_TYPE,
            "guard_id": EGRESS_GUARD_ID,
            "guard_instance_id": self._guard_instance_id,
            "experiment_generation": self._attempt_binding.experiment_generation,
            "authorization_id": self._attempt_binding.authorization_id,
            "authorization_scope_digest": (
                self._attempt_binding.authorization_scope_digest
            ),
            "single_use_nonce_digest": self._attempt_binding.single_use_nonce_digest,
            "boundary_digest": self._attempt_binding.boundary_digest,
            "auth_route_contract_digest": (
                self._attempt_binding.auth_route_contract_digest
            ),
            "policy_digest": self._policy_digest,
            "state": state,
            "limits": {
                "max_connections": self._max_connections,
                "max_concurrent_connections": self._max_concurrent_connections,
                "max_bytes_per_connection": self._max_bytes_per_connection,
                "max_total_bytes": self._max_total_bytes,
                "max_connection_seconds": self._max_connection_seconds,
                "shutdown_grace_seconds": self._shutdown_grace_seconds,
            },
            "counters": counters,
        }
        receipt["self_digest"] = egress_guard_receipt_digest(receipt)
        return receipt

    def binding(self, *, proxy_port: int = EGRESS_GUARD_PROXY_PORT) -> dict[str, object]:
        if self._server is None or not self.socket_path.exists():
            raise EgressGuardError("guard must be running before creating a binding")
        if type(proxy_port) is not int or not 1024 <= proxy_port <= 65535:
            raise EgressGuardError("proxy port is invalid")
        return {
            "record_type": EGRESS_GUARD_RECORD_TYPE,
            "socket_path": str(self.socket_path),
            "proxy_port": proxy_port,
            "auth_route_contract_digest": self._auth_route_contract["self_digest"],
            "digest": self._policy_digest,
        }


class E4HostEgressGuard(HostEgressGuard):
    """Generation-specific host guard using the exact e4/V3 attempt binding."""

    def __init__(
        self,
        socket_path: Path,
        *,
        auth_route_contract: Mapping[str, object],
        attempt_binding: EgressAttemptBindingV3,
        connector: Callable[[str, int], socket.socket] | None = None,
    ) -> None:
        if not __package__:
            raise EgressGuardError("host guard requires package context")
        if not socket_path.is_absolute():
            raise EgressGuardError("guard socket path must be absolute")
        self.socket_path = socket_path
        self._auth_route_contract = _validated_dormant_e4_route(
            auth_route_contract
        )
        if type(attempt_binding) is not EgressAttemptBindingV3:
            raise EgressGuardError("e4 egress attempt binding is invalid")
        if (
            attempt_binding.auth_route_contract_digest
            != self._auth_route_contract["self_digest"]
        ):
            raise EgressGuardError("e4 egress attempt binding Auth Route drifted")
        self._attempt_binding = attempt_binding
        instance_token = secrets.token_bytes(16)
        if type(instance_token) is not bytes or len(instance_token) != 16:
            raise EgressGuardError("egress guard instance token is invalid")
        self._guard_instance_id = (
            "sha256:" + hashlib.sha256(instance_token).hexdigest()
        )
        self._expected_sni = self._auth_route_contract["sni_host"]
        self._connector = connector or self._default_connector
        self._server = None
        self._stop = threading.Event()
        self._thread = None
        self._deadline_thread = None
        self._deadline_changed = threading.Event()
        self._workers = set()
        self._quota_lock = threading.Lock()
        self._max_connections = EGRESS_GUARD_MAX_CONNECTIONS
        self._max_concurrent_connections = EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS
        self._max_bytes_per_connection = EGRESS_GUARD_MAX_BYTES_PER_CONNECTION
        self._max_total_bytes = EGRESS_GUARD_MAX_TOTAL_BYTES
        self._max_connection_seconds = EGRESS_GUARD_MAX_CONNECTION_SECONDS
        self._shutdown_grace_seconds = EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS
        self._policy_digest = dormant_e4_egress_guard_record(
            auth_route_contract=self._auth_route_contract
        )["self_digest"]
        self._connections_admitted = 0
        self._connections_completed = 0
        self._active_connections = 0
        self._peak_active_connections = 0
        self._connections = set()
        self._bytes_client_to_upstream = 0
        self._bytes_upstream_to_client = 0
        self._max_connection_bytes = 0
        self._rejections = {
            "total_connections": 0,
            "concurrency": 0,
            "total_bytes": 0,
            "shutdown": 0,
        }
        self._terminations = {
            "per_connection_bytes": 0,
            "total_bytes": 0,
            "connection_duration": 0,
            "shutdown": 0,
        }
        self._requests_denied = 0
        self._tunnels_established = 0
        self._upstream_failures = 0
        self._close_lock = threading.Lock()
        self._closed = False
        self._close_incomplete = False
        self._started = False

    def receipt(self) -> dict[str, object]:
        base = super().receipt()
        binding = self._attempt_binding
        if type(binding) is not EgressAttemptBindingV3:  # pragma: no cover
            raise EgressGuardError("e4 egress attempt binding is unavailable")
        receipt = dict(base)
        receipt.update(
            {
                "record_type": EGRESS_RECEIPT_V3_RECORD_TYPE,
                "schema_version": 3,
                "authorization_phase": binding.authorization_phase,
                "trial_id_digest": binding.trial_id_digest,
                "call_index": binding.call_index,
                "schedule_digest": binding.schedule_digest,
                "ledger_attempt_ordinal": binding.ledger_attempt_ordinal,
                "evidence_root_digest": binding.evidence_root_digest,
                "reserved_generation_phase_ledger_digest": (
                    binding.reserved_generation_phase_ledger_digest
                ),
            }
        )
        receipt["self_digest"] = egress_receipt_self_digest(receipt)
        return receipt


def _relay_unix_and_tcp(client: socket.socket, guard_socket: str) -> None:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as upstream:
        upstream.connect(guard_socket)
        _relay(client, upstream)


def run_proxy_bridge(
    *,
    socket_path: str,
    proxy_port: int,
    command: Sequence[str],
) -> int:
    """Run a loopback proxy and a child command inside the candidate namespace."""

    if not command or any(type(value) is not str or not value for value in command):
        raise EgressGuardError("proxy bridge child command is invalid")
    if type(proxy_port) is not int or not 1024 <= proxy_port <= 65535:
        raise EgressGuardError("proxy bridge port is invalid")
    if not Path(socket_path).is_absolute():
        raise EgressGuardError("proxy bridge socket path must be absolute")
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", proxy_port))
    listener.listen(PROXY_MAX_CONNECTIONS)
    listener.settimeout(0.2)
    env = dict(os.environ)
    proxy = f"http://127.0.0.1:{proxy_port}"
    env.update({"HTTP_PROXY": proxy, "HTTPS_PROXY": proxy, "ALL_PROXY": proxy, "NO_PROXY": ""})
    child = subprocess.Popen(
        list(command),
        stdin=None,
        stdout=None,
        stderr=None,
        env=env,
        shell=False,
        close_fds=True,
        start_new_session=True,
    )
    stop = threading.Event()
    worker_lock = threading.Lock()
    workers: set[threading.Thread] = set()
    clients: set[socket.socket] = set()
    admitted = 0

    def accept_loop() -> None:
        nonlocal admitted
        while not stop.is_set():
            try:
                client, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with worker_lock:
                stale_workers = {worker for worker in workers if not worker.is_alive()}
                workers.difference_update(stale_workers)
                if (
                    admitted >= PROXY_MAX_CONNECTIONS
                    or len(workers) >= PROXY_MAX_CONCURRENT_CONNECTIONS
                ):
                    reject = True
                else:
                    admitted += 1
                    clients.add(client)
                    reject = False
            if reject:
                try:
                    client.sendall(b"HTTP/1.1 429 Too Many Requests\r\nConnection: close\r\n\r\n")
                except OSError:
                    pass
                client.close()
                continue
            worker = threading.Thread(
                target=_proxy_worker,
                args=(client, socket_path),
                daemon=True,
            )
            with worker_lock:
                workers.add(worker)
            worker.start()

    def _proxy_worker(client: socket.socket, guard_socket: str) -> None:
        try:
            _relay_unix_and_tcp(client, guard_socket)
        except OSError:
            pass
        finally:
            try:
                client.close()
            except OSError:
                pass
            with worker_lock:
                clients.discard(client)
                workers.discard(threading.current_thread())

    # The function is intentionally local so the child process gets no
    # callable or policy object from the host; it only receives the mounted
    # socket path and the exact command.
    accept_thread = threading.Thread(target=accept_loop, daemon=True)
    accept_thread.start()
    try:
        return child.wait()
    finally:
        stop.set()
        try:
            listener.close()
        except OSError:
            pass
        with worker_lock:
            active_clients = tuple(clients)
            active_workers = tuple(workers)
        for client in active_clients:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                client.close()
            except OSError:
                pass
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + PROXY_SHUTDOWN_GRACE_SECONDS
        remaining = deadline - time.monotonic()
        if remaining > 0:
            accept_thread.join(timeout=remaining)
        for worker in active_workers:
            remaining = deadline - time.monotonic()
            if remaining > 0:
                worker.join(timeout=remaining)
        with worker_lock:
            workers_alive = any(worker.is_alive() for worker in workers)
        if workers_alive:
            return 125


def proxy_bridge_argv(*, socket_destination: str, proxy_port: int, command: Sequence[str]) -> tuple[str, ...]:
    if not command:
        raise EgressGuardError("proxy bridge command is empty")
    return (
        "/usr/bin/python3",
        "/opt/ghb-stage-d/tools/ghb_phase1b/egress_guard.py",
        "--proxy-bridge",
        "--socket",
        socket_destination,
        "--listen-port",
        str(proxy_port),
        "--",
        *tuple(command),
    )


def _main(argv: list[str]) -> int:
    if not argv or argv[0] != "--proxy-bridge":
        print("egress guard requires --proxy-bridge", file=os.sys.stderr)
        return 125
    try:
        socket_index = argv.index("--socket")
        port_index = argv.index("--listen-port")
        separator = argv.index("--")
        socket_path = argv[socket_index + 1]
        proxy_port = int(argv[port_index + 1])
        command = argv[separator + 1 :]
        if socket_index != 1 or port_index != 3 or separator < 5:
            raise EgressGuardError("proxy bridge argv shape is invalid")
        return run_proxy_bridge(socket_path=socket_path, proxy_port=proxy_port, command=command)
    except (ValueError, IndexError, EgressGuardError, OSError) as error:
        print(str(error), file=os.sys.stderr)
        return 125


__all__ = [
    "EGRESS_GUARD_ID",
    "EGRESS_GUARD_PROXY_PORT",
    "EGRESS_GUARD_RECORD_TYPE",
    "PROXY_MAX_CONNECTIONS",
    "PROXY_MAX_CONCURRENT_CONNECTIONS",
    "PROXY_SHUTDOWN_GRACE_SECONDS",
    "EgressGuardError",
    "E4HostEgressGuard",
    "build_e4_guard_receipt_v3",
    "e4_egress_guard_record_v3",
    "HostEgressGuard",
    "egress_guard_digest",
    "egress_guard_record",
    "proxy_bridge_argv",
    "run_proxy_bridge",
    "validate_connect_authority",
    "validate_egress_guard_record",
]


if __name__ == "__main__":  # pragma: no cover - executed in a child namespace
    raise SystemExit(_main(os.sys.argv[1:]))
