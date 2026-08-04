from __future__ import annotations

import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import egress_guard as egress_guard_module
from tools.ghb_phase1b.egress_guard import (
    EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS,
    EGRESS_GUARD_MAX_CONNECTIONS,
    EgressGuardError,
    HostEgressGuard,
    _tls_client_hello_sni,
    _RECEIPT_LIMIT_FIELDS,
    egress_guard_digest,
    egress_guard_record,
    validate_connect_authority,
)
from tools.ghb_phase1b.sandbox_runtime import SandboxError, build_sandbox_argv


class EgressGuardTests(unittest.TestCase):
    @staticmethod
    def _recv_until_closed(stream: socket.socket) -> bytes:
        stream.settimeout(2)
        chunks: list[bytes] = []
        while True:
            try:
                chunk = stream.recv(64 * 1024)
            except ConnectionResetError:
                break
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)

    @staticmethod
    def _open_tunnel(client: socket.socket, socket_path: Path) -> None:
        client.connect(str(socket_path))
        client.sendall(
            b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
            b"Host: api.openai.com:443\r\n\r\n"
        )
        response = client.recv(128)
        if not response.startswith(b"HTTP/1.1 200"):
            raise AssertionError(f"CONNECT failed: {response!r}")

    @staticmethod
    def _client_hello(host: str) -> bytes:
        name = host.encode("ascii")
        server_name = b"\x00" + len(name).to_bytes(2, "big") + name
        server_names = len(server_name).to_bytes(2, "big") + server_name
        extension = b"\x00\x00" + len(server_names).to_bytes(2, "big") + server_names
        extensions = len(extension).to_bytes(2, "big") + extension
        hello = (
            b"\x03\x03" + b"x" * 32 + b"\x00"
            + b"\x00\x02\x13\x01"
            + b"\x01\x00"
            + extensions
        )
        handshake = b"\x01" + len(hello).to_bytes(3, "big") + hello
        return b"\x16\x03\x03" + len(handshake).to_bytes(2, "big") + handshake

    def test_record_is_closed_and_digest_bound(self) -> None:
        record = egress_guard_record()
        self.assertEqual(record["record_type"], "stage_d_egress_guard_v1")
        self.assertTrue(record["deny_default"])
        self.assertEqual(egress_guard_digest(record), record["self_digest"])

    def test_record_binds_runtime_connection_byte_time_and_shutdown_quotas(self) -> None:
        quotas = egress_guard_record()["host_socket"]
        self.assertTrue(
            {
                "max_connections",
                "max_concurrent_connections",
                "max_bytes_per_connection",
                "max_total_bytes",
                "max_connection_seconds",
                "shutdown_grace_seconds",
            }.issubset(quotas)
        )
        self.assertGreater(quotas["max_connections"], 0)
        self.assertGreater(quotas["max_concurrent_connections"], 0)
        self.assertLessEqual(
            quotas["max_concurrent_connections"],
            quotas["max_connections"],
        )
        self.assertGreater(quotas["max_bytes_per_connection"], 0)
        self.assertGreaterEqual(
            quotas["max_total_bytes"],
            quotas["max_bytes_per_connection"],
        )
        self.assertGreater(quotas["max_connection_seconds"], 0)
        self.assertGreater(quotas["shutdown_grace_seconds"], 0)

    def test_connect_authority_allows_only_openai_tls_endpoint(self) -> None:
        self.assertEqual(validate_connect_authority("api.openai.com:443"), ("api.openai.com", 443))
        for value in (
            "example.com:443",
            "api.openai.com:80",
            "127.0.0.1:443",
            "[::1]:443",
            "api.openai.com:443/path",
            "api.openai.com",
            "https://api.openai.com:443",
        ):
            with self.subTest(value=value):
                with self.assertRaises(EgressGuardError):
                    validate_connect_authority(value)

    def test_host_guard_denies_non_allowlisted_target_without_upstream_call(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=lambda *_: self.fail("denied target connected"))
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.connect(str(guard.socket_path))
                    client.sendall(b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n")
                    self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 403"))
            finally:
                guard.close()

    def test_default_connector_rejects_non_global_dns_results(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock")
            with mock.patch(
                "socket.getaddrinfo",
                return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))],
            ):
                guard.start()
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.connect(str(guard.socket_path))
                        client.sendall(
                            b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
                            b"Host: api.openai.com:443\r\n\r\n"
                        )
                        self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 502"))
                finally:
                    guard.close()

    def test_host_guard_enforces_lifetime_connection_limit_beyond_listen_backlog(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(
                Path(raw) / "guard.sock",
                connector=lambda *_: self.fail("denied target connected"),
            )
            guard.start()
            try:
                for _ in range(EGRESS_GUARD_MAX_CONNECTIONS):
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.connect(str(guard.socket_path))
                        client.sendall(
                            b"CONNECT example.com:443 HTTP/1.1\r\n"
                            b"Host: example.com:443\r\n\r\n"
                        )
                        self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 403"))
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as rejected:
                    rejected.connect(str(guard.socket_path))
                    rejected.sendall(
                        b"CONNECT example.com:443 HTTP/1.1\r\n"
                        b"Host: example.com:443\r\n\r\n"
                    )
                    self.assertTrue(rejected.recv(128).startswith(b"HTTP/1.1 429"))
            finally:
                guard.close()

    def test_host_guard_enforces_concurrency_before_starting_another_worker(self) -> None:
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        clients: list[socket.socket] = []
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                for _ in range(EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS):
                    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    clients.append(client)
                    client.connect(str(guard.socket_path))
                    client.sendall(
                        b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
                        b"Host: api.openai.com:443\r\n\r\n"
                    )
                    self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 200"))
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as rejected:
                    rejected.connect(str(guard.socket_path))
                    rejected.sendall(
                        b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
                        b"Host: api.openai.com:443\r\n\r\n"
                    )
                    self.assertTrue(rejected.recv(128).startswith(b"HTTP/1.1 429"))
                self.assertEqual(len(upstream_peers), EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS)
            finally:
                for client in clients:
                    client.close()
                guard.close()
                for peer in upstream_peers:
                    peer.close()

    def test_host_guard_enforces_per_connection_bytes_across_both_directions(self) -> None:
        hello = self._client_hello("api.openai.com")
        byte_limit = len(hello) + 5
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            byte_limit,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    self._open_tunnel(client, guard.socket_path)
                    client.sendall(hello)
                    self.assertEqual(upstream_peers[0].recv(len(hello)), hello)
                    upstream_peers[0].sendall(b"0123456789")
                    upstream_peers[0].shutdown(socket.SHUT_WR)
                    self.assertEqual(self._recv_until_closed(client), b"01234")
            finally:
                guard.close()
                for peer in upstream_peers:
                    peer.close()

    def test_host_guard_enforces_total_bytes_across_connections(self) -> None:
        hello = self._client_hello("api.openai.com")
        total_limit = len(hello) * 2 + 3
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_TOTAL_BYTES",
            total_limit,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                forwarded: list[bytes] = []
                for suffix in (b"ab", b"cd"):
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        self._open_tunnel(client, guard.socket_path)
                        client.sendall(hello + suffix)
                        client.shutdown(socket.SHUT_WR)
                        forwarded.append(self._recv_until_closed(upstream_peers[-1]))
                self.assertEqual(forwarded, [hello + b"ab", hello + b"c"])
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as rejected:
                    rejected.connect(str(guard.socket_path))
                    rejected.sendall(
                        b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
                        b"Host: api.openai.com:443\r\n\r\n"
                    )
                    self.assertTrue(rejected.recv(128).startswith(b"HTTP/1.1 429"))
                self.assertEqual(len(upstream_peers), 2)
            finally:
                guard.close()
                for peer in upstream_peers:
                    peer.close()

    def test_host_guard_enforces_connection_wall_clock_duration(self) -> None:
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_CONNECTION_SECONDS",
            0.1,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    self._open_tunnel(client, guard.socket_path)
                    client.settimeout(0.5)
                    started = time.monotonic()
                    closed = False
                    try:
                        while client.recv(128):
                            pass
                        closed = True
                    except (ConnectionResetError, BrokenPipeError):
                        closed = True
                    except socket.timeout:
                        pass
                    self.assertTrue(closed)
                    self.assertLess(time.monotonic() - started, 0.4)
            finally:
                guard.close()
                for peer in upstream_peers:
                    peer.close()

    def test_connection_deadline_closes_client_while_connector_is_blocked(self) -> None:
        connector_started = threading.Event()
        release_connector = threading.Event()
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            connector_started.set()
            release_connector.wait(timeout=1)
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_CONNECTION_SECONDS",
            0.1,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.connect(str(guard.socket_path))
                    client.sendall(
                        b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
                        b"Host: api.openai.com:443\r\n\r\n"
                    )
                    self.assertTrue(connector_started.wait(timeout=0.5))
                    client.settimeout(0.5)
                    started = time.monotonic()
                    try:
                        payload = client.recv(128)
                    except ConnectionResetError:
                        payload = b""
                    except socket.timeout:
                        payload = None
                    self.assertEqual(payload, b"")
                    self.assertLess(time.monotonic() - started, 0.4)
            finally:
                release_connector.set()
                guard.close()
                for peer in upstream_peers:
                    peer.close()

    def test_host_guard_close_uses_one_budget_and_interrupts_active_workers(self) -> None:
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        clients: list[socket.socket] = []
        closed = False
        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS",
            0.1,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                for _ in range(EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS):
                    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    clients.append(client)
                    self._open_tunnel(client, guard.socket_path)
                started = time.monotonic()
                guard.close()
                closed = True
                self.assertLess(time.monotonic() - started, 0.5)
                for client in clients:
                    client.settimeout(0.2)
                    try:
                        payload = client.recv(1)
                    except ConnectionResetError:
                        payload = b""
                    except socket.timeout:
                        payload = None
                    self.assertEqual(payload, b"")
            finally:
                for client in clients:
                    client.close()
                for peer in upstream_peers:
                    peer.close()
                if not closed:
                    guard.close()

    def test_receipt_counters_are_digest_bound_and_cross_validated(self) -> None:
        hello = self._client_hello("api.openai.com")
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            len(hello) + 5,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    self._open_tunnel(client, guard.socket_path)
                    client.sendall(hello)
                    self.assertEqual(upstream_peers[-1].recv(len(hello)), hello)
                    upstream_peers[-1].sendall(b"abc")
                    upstream_peers[-1].shutdown(socket.SHUT_WR)
                    self.assertEqual(self._recv_until_closed(client), b"abc")
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    self._open_tunnel(client, guard.socket_path)
                    client.sendall(hello)
                    self.assertEqual(upstream_peers[-1].recv(len(hello)), hello)
                    upstream_peers[-1].sendall(b"0123456789")
                    upstream_peers[-1].shutdown(socket.SHUT_WR)
                    self.assertEqual(self._recv_until_closed(client), b"01234")
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as denied:
                    denied.connect(str(guard.socket_path))
                    denied.sendall(
                        b"CONNECT example.com:443 HTTP/1.1\r\n"
                        b"Host: example.com:443\r\n\r\n"
                    )
                    self.assertTrue(denied.recv(128).startswith(b"HTTP/1.1 403"))
            finally:
                guard.close()
                for peer in upstream_peers:
                    peer.close()

        receipt_method = getattr(guard, "receipt", lambda: None)
        receipt = receipt_method()
        self.assertIsInstance(receipt, dict)
        validator = getattr(egress_guard_module, "validate_egress_guard_receipt", None)
        self.assertTrue(callable(validator))
        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            len(hello) + 5,
        ):
            validator(receipt)
        counters = receipt["counters"]
        self.assertEqual(receipt["state"], "closed")
        self.assertEqual(counters["connections_admitted"], 3)
        self.assertEqual(counters["connections_completed"], 3)
        self.assertEqual(counters["active_connections"], 0)
        self.assertEqual(counters["requests_denied"], 1)
        self.assertEqual(counters["tunnels_established"], 2)
        self.assertEqual(counters["bytes_client_to_upstream"], len(hello) * 2)
        self.assertEqual(counters["bytes_upstream_to_client"], 8)
        self.assertEqual(counters["bytes_total"], len(hello) * 2 + 8)
        self.assertEqual(counters["max_connection_bytes"], len(hello) + 5)
        self.assertEqual(counters["per_connection_byte_terminations"], 1)
        self.assertEqual(counters["workers_alive"], 0)

        tampered = dict(receipt)
        tampered["counters"] = dict(counters)
        tampered["counters"]["bytes_total"] += 1
        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            len(hello) + 5,
        ):
            with self.assertRaises(EgressGuardError):
                validator(tampered)

    def test_receipt_rejects_policy_digest_drift_even_with_recomputed_self_digest(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock")
            receipt = guard.receipt()
        receipt["policy_digest"] = "sha256:" + "f" * 64
        receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
        with self.assertRaises(EgressGuardError):
            egress_guard_module.validate_egress_guard_receipt(receipt)

    def test_receipt_rejects_limit_drift_even_with_recomputed_self_digest(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock")
            receipt = guard.receipt()
        receipt["limits"] = dict(receipt["limits"])
        receipt["limits"]["max_connections"] += 1
        receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
        with self.assertRaises(EgressGuardError):
            egress_guard_module.validate_egress_guard_receipt(receipt)

    def test_receipt_rejects_every_policy_limit_drift(self) -> None:
        expected = egress_guard_record()["host_socket"]
        for field in sorted(_RECEIPT_LIMIT_FIELDS):
            with self.subTest(field=field), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
                guard = HostEgressGuard(Path(raw) / "guard.sock")
                receipt = guard.receipt()
                limits = dict(receipt["limits"])
                original = limits[field]
                limits[field] = original + 1
                receipt["limits"] = limits
                receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
                with self.assertRaises(EgressGuardError):
                    egress_guard_module.validate_egress_guard_receipt(receipt)
                self.assertEqual(expected[field], original)

    def test_receipt_rejects_closed_state_with_live_worker(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock")
            receipt = guard.receipt()
        receipt["state"] = "closed"
        receipt["counters"] = dict(receipt["counters"])
        receipt["counters"]["connections_admitted"] = 1
        receipt["counters"]["active_connections"] = 1
        receipt["counters"]["workers_alive"] = 1
        receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
        with self.assertRaises(EgressGuardError):
            egress_guard_module.validate_egress_guard_receipt(receipt)

    def test_host_guard_requires_exact_openai_sni_after_connect(self) -> None:
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.connect(str(guard.socket_path))
                    client.sendall(b"CONNECT api.openai.com:443 HTTP/1.1\r\nHost: api.openai.com:443\r\n\r\n")
                    self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 200"))
                    client.sendall(self._client_hello("example.com"))
                    self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 400 Bad Request"))
            finally:
                guard.close()
                for peer in upstream_peers:
                    peer.close()

        receipt = guard.receipt()
        self.assertEqual(receipt["counters"]["tunnels_established"], 0)
        self.assertEqual(receipt["counters"]["requests_denied"], 1)
        egress_guard_module.validate_egress_guard_receipt(receipt)

        self.assertEqual(_tls_client_hello_sni(self._client_hello("api.openai.com")), "api.openai.com")

    def test_close_fails_closed_when_connector_worker_does_not_stop(self) -> None:
        connector_started = threading.Event()
        release_connector = threading.Event()
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            connector_started.set()
            release_connector.wait(timeout=2)
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", connector=connector)
            guard.start()
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                client.connect(str(guard.socket_path))
                client.sendall(
                    b"CONNECT api.openai.com:443 HTTP/1.1\r\n"
                    b"Host: api.openai.com:443\r\n\r\n"
                )
                self.assertTrue(connector_started.wait(timeout=0.5))
                with mock.patch(
                    "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_SHUTDOWN_GRACE_SECONDS",
                    0.05,
                ):
                    with self.assertRaises(EgressGuardError):
                        guard.close()
                receipt = guard.receipt()
                self.assertNotEqual(receipt["state"], "closed")
                self.assertGreater(receipt["counters"]["workers_alive"], 0)
                release_connector.set()
                deadline = time.monotonic() + 1
                while time.monotonic() < deadline and guard.receipt()["counters"]["workers_alive"]:
                    time.sleep(0.01)
                guard.close()
                receipt = guard.receipt()
                self.assertEqual(receipt["state"], "closed")
                self.assertEqual(receipt["counters"]["active_connections"], 0)
                self.assertEqual(receipt["counters"]["tunnels_established"], 0)
                egress_guard_module.validate_egress_guard_receipt(receipt)
            finally:
                release_connector.set()
                client.close()
                try:
                    guard.close()
                except EgressGuardError:
                    pass
                for peer in upstream_peers:
                    peer.close()

    def test_live_sandbox_fails_closed_without_guard(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-workspace-") as raw:
            workspace = Path(raw)
            command = ("/usr/bin/python3", "/tmp/codex_bridge.py")
            with self.assertRaises(SandboxError):
                build_sandbox_argv(command, workspace=workspace)

    def test_live_sandbox_uses_unshare_net_and_binds_guard(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-workspace-") as raw, tempfile.TemporaryDirectory(prefix="ghb-egress-socket-") as sock_raw:
            workspace = Path(raw)
            home = workspace / "home"
            home.mkdir(mode=0o700)
            auth = home / "auth.json"
            auth.write_text("{}", encoding="utf-8")
            auth.chmod(0o600)
            socket_path = Path(sock_raw) / "guard.sock"
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
                listener.bind(str(socket_path))
                command = (
                    "/usr/bin/python3",
                    str(Path(__file__).parents[1] / "codex_bridge.py"),
                    "--codex-executable", "/usr/bin/false",
                    "--codex-home", str(home),
                    "--codex-binary-digest", "sha256:" + "0" * 64,
                    "--codex-home-digest", "sha256:" + "0" * 64,
                    "--timeout-seconds", "1",
                    "--model", "gpt-5.6-sol",
                    "--reasoning-effort", "high",
                )
                argv = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard={"socket_path": socket_path, "proxy_port": 18080, "digest": egress_guard_digest()},
                )
            self.assertIn("--unshare-net", argv)
            self.assertNotIn("--share-net", argv)
            self.assertIn(str(socket_path), argv)
            self.assertIn("HTTPS_PROXY", argv)


if __name__ == "__main__":
    unittest.main()
