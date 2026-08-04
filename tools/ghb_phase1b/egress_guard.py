"""Host-owned, default-deny egress guard for the Stage-D live bridge.

The candidate namespace has no network interface.  A small loopback proxy in
that namespace forwards HTTP CONNECT bytes over a single host-owned Unix
socket.  The host guard validates the destination before opening an upstream
socket.  This is deliberately narrower than a general-purpose proxy: only
``api.openai.com:443`` is accepted and every other request is rejected.

The module also provides a deterministic contract/digest.  The contract is a
binding input; it is not a claim that a live Provider call has succeeded.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import select
import shutil
import signal
import socket
import stat
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable, Mapping, Sequence


class EgressGuardError(ValueError):
    """The egress guard contract or runtime request is invalid."""


EGRESS_GUARD_RECORD_TYPE = "stage_d_egress_guard_v1"
EGRESS_GUARD_ID = "stage-d-openai-connect-guard-v1"
EGRESS_GUARD_SOCKET_DEST = "/run/ghb-egress/guard.sock"
EGRESS_GUARD_PROXY_PORT = 18080
EGRESS_GUARD_MAX_HEADER_BYTES = 16 * 1024
EGRESS_GUARD_MAX_CONNECTIONS = 8
_EXPECTED_TARGET = {"scheme": "https", "host": "api.openai.com", "port": 443}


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


def egress_guard_digest(value: Mapping[str, object] | None = None) -> str:
    """Digest the policy without trusting a producer-supplied self digest."""

    record = egress_guard_record() if value is None else dict(value)
    return "sha256:" + hashlib.sha256(_canonical(_without_digest(record))).hexdigest()


def egress_guard_record() -> dict[str, object]:
    record: dict[str, object] = {
        "record_type": EGRESS_GUARD_RECORD_TYPE,
        "guard_id": EGRESS_GUARD_ID,
        "protocol": "http-connect-over-host-unix-socket-v1",
        "deny_default": True,
        "allowed_targets": [_EXPECTED_TARGET.copy()],
        "dns_mode": "host_guard_resolves_once_per_connection",
        "direct_network": "candidate_namespace_unshare_net",
        "proxy_bypass": "no_route_and_no_proxy_environment",
        "candidate_proxy": {
            "listen_host": "127.0.0.1",
            "listen_port": EGRESS_GUARD_PROXY_PORT,
            "socket_destination": EGRESS_GUARD_SOCKET_DEST,
        },
        "host_socket": {
            "mode": "0600",
            "max_header_bytes": EGRESS_GUARD_MAX_HEADER_BYTES,
            "max_connections": EGRESS_GUARD_MAX_CONNECTIONS,
        },
        "upstream": {
            "tls_passthrough": True,
            "public_ip_only": True,
            "sni_required": "api.openai.com",
            "redirects": "not_followed_by_guard",
            "proxy_auth": "rejected",
        },
    }
    record["self_digest"] = egress_guard_digest(record)
    return record


def validate_egress_guard_record(value: Mapping[str, object]) -> None:
    if not isinstance(value, Mapping):
        raise EgressGuardError("egress guard record must be an object")
    expected = set(egress_guard_record())
    if set(value) != expected:
        raise EgressGuardError("egress guard record fields are not closed")
    canonical = egress_guard_record()
    candidate = _without_digest(value)
    if candidate != _without_digest(canonical):
        raise EgressGuardError("egress guard policy drifted")
    if value["self_digest"] != egress_guard_digest(value):
        raise EgressGuardError("egress guard self digest is invalid")


def validate_connect_authority(authority: str) -> tuple[str, int]:
    """Validate the only CONNECT authority accepted by the host guard."""

    if not isinstance(authority, str) or not authority or len(authority) > 255:
        raise EgressGuardError("CONNECT authority is invalid")
    if any(char.isspace() for char in authority) or any(char in authority for char in "/\\@[]"):
        raise EgressGuardError("CONNECT authority contains forbidden syntax")
    if authority.count(":") != 1:
        raise EgressGuardError("CONNECT authority must be host:port")
    host, port_text = authority.rsplit(":", 1)
    if host != "api.openai.com" or not port_text.isdecimal():
        raise EgressGuardError("CONNECT target is not approved")
    port = int(port_text, 10)
    if port != 443:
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


def _parse_connect_request(payload: bytes) -> tuple[str, int]:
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
    return validate_connect_authority(request[1])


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
        connector: Callable[[str, int], socket.socket] | None = None,
    ) -> None:
        if not socket_path.is_absolute():
            raise EgressGuardError("guard socket path must be absolute")
        self.socket_path = socket_path
        self._connector = connector or self._default_connector
        self._server: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._workers: list[threading.Thread] = []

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
        self._thread = threading.Thread(target=self._serve, name="ghb-egress-guard", daemon=True)
        self._thread.start()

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
            worker = threading.Thread(target=self._handle, args=(client,), daemon=True)
            self._workers.append(worker)
            worker.start()

    def _handle(self, client: socket.socket) -> None:
        upstream: socket.socket | None = None
        try:
            client.settimeout(10)
            payload = _read_headers(client, limit=EGRESS_GUARD_MAX_HEADER_BYTES)
            try:
                host, port = _parse_connect_request(payload)
            except EgressGuardError:
                client.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                return
            try:
                upstream = self._connector(host, port)
            except OSError:
                client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
                return
            client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            client.settimeout(10)
            hello = bytearray()
            while True:
                chunk = client.recv(16 * 1024)
                if not chunk:
                    raise EgressGuardError("TLS ClientHello was not provided")
                hello.extend(chunk)
                if len(hello) > 128 * 1024:
                    raise EgressGuardError("TLS ClientHello exceeds the guard limit")
                sni = _tls_client_hello_sni(bytes(hello))
                if sni is None:
                    continue
                if sni != "api.openai.com":
                    raise EgressGuardError("TLS SNI is not approved")
                upstream.sendall(hello)
                break
            client.settimeout(None)
            _relay(client, upstream)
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
        self._stop.set()
        server = self._server
        self._server = None
        if server is not None:
            try:
                server.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=1)
        for worker in self._workers:
            worker.join(timeout=1)
        self._workers.clear()
        try:
            self.socket_path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass
        try:
            self.socket_path.parent.rmdir()
        except OSError:
            pass

    def binding(self, *, proxy_port: int = EGRESS_GUARD_PROXY_PORT) -> dict[str, object]:
        if self._server is None or not self.socket_path.exists():
            raise EgressGuardError("guard must be running before creating a binding")
        if type(proxy_port) is not int or not 1024 <= proxy_port <= 65535:
            raise EgressGuardError("proxy port is invalid")
        return {
            "record_type": EGRESS_GUARD_RECORD_TYPE,
            "socket_path": str(self.socket_path),
            "proxy_port": proxy_port,
            "digest": egress_guard_digest(),
        }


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
    listener.listen(8)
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
    workers: list[threading.Thread] = []

    def accept_loop() -> None:
        while not stop.is_set():
            try:
                client, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            worker = threading.Thread(
                target=_proxy_worker,
                args=(client, socket_path),
                daemon=True,
            )
            workers.append(worker)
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

    # The function is intentionally local so the child process gets no
    # callable or policy object from the host; it only receives the mounted
    # socket path and the exact command.
    accept_thread = threading.Thread(target=accept_loop, daemon=True)
    accept_thread.start()
    try:
        return child.wait()
    finally:
        stop.set()
        listener.close()
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        for worker in workers:
            worker.join(timeout=1)
        accept_thread.join(timeout=1)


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
    "EgressGuardError",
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
