from __future__ import annotations

import socket
import shutil
import subprocess
import tempfile
import threading
import textwrap
import unittest
import inspect
from pathlib import Path

from tools.ghb_phase1b.egress_guard import (
    PROXY_MAX_CONCURRENT_CONNECTIONS,
    HostEgressGuard,
    run_proxy_bridge,
)
from tools.ghb_phase1b.egress_receipt import EgressAttemptBinding
from tools.ghb_phase1b.sandbox_runtime import build_sandbox_argv
import tools.ghb_phase1b.transport_canary as transport_canary_module


def _valid_auth_route() -> dict[str, object]:
    return {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "provider_id": "openai",
        "endpoint_contract_digest": "sha256:" + "1" * 64,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87",
        "provider_home_digest": "sha256:" + "2" * 64,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": "sha256:8389165bc6585e33cb03d3428c67c077a35583b65e12b105877888ecd1833f8a",
    }


def _attempt_binding() -> EgressAttemptBinding:
    return EgressAttemptBinding(
        experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        authorization_id="user-approval-1",
        authorization_scope_digest="sha256:" + "4" * 64,
        single_use_nonce_digest="sha256:" + "5" * 64,
        boundary_digest="sha256:" + "6" * 64,
        auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
    )


def _live_command(bridge: Path, executable: Path, home: Path) -> tuple[str, ...]:
    route = _valid_auth_route()
    return (
        "/usr/bin/python3", str(bridge),
        "--codex-executable", str(executable),
        "--codex-home", str(home),
        "--codex-binary-digest", "sha256:" + "0" * 64,
        "--codex-home-digest", "sha256:" + "2" * 64,
        "--timeout-seconds", "120",
        "--model", "gpt-5.6-sol",
        "--reasoning-effort", "high",
        "--experiment-generation", str(route["experiment_generation"]),
        "--provider-id", str(route["provider_id"]),
        "--endpoint-contract-digest", str(route["endpoint_contract_digest"]),
        "--auth-mode", str(route["auth_mode"]),
        "--auth-metadata-digest", str(route["auth_metadata_digest"]),
        "--provider-home-digest", str(route["provider_home_digest"]),
        "--connect-host", str(route["connect_host"]),
        "--connect-port", str(route["connect_port"]),
        "--sni-host", str(route["sni_host"]),
        "--path-observation", str(route["path_observation"]),
        "--path-enforced", "false",
        "--credential-material", str(route["credential_material"]),
        "--auth-route-contract-digest", str(route["self_digest"]),
    )


class ZeroModelEgressIntegrationTests(unittest.TestCase):
    def test_e4_transport_runner_is_explicit_but_not_the_live_selector_yet(self) -> None:
        self.assertIs(
            transport_canary_module.run_transport_canary,
            transport_canary_module.run_historical_e3_transport_canary_v2,
        )
        self.assertIsNot(
            transport_canary_module.run_transport_canary,
            transport_canary_module.run_e4_transport_canary_v3,
        )
        self.assertEqual(
            tuple(
                inspect.signature(
                    transport_canary_module.run_e4_transport_canary_v3
                ).parameters
            ),
            (
                "adapter",
                "phase_permit",
                "authorization_packet",
                "validation_context",
                "verification_time_utc",
                "lock_root",
                "ledger_root",
                "evidence_root",
                "source_root",
            ),
        )

    def test_live_integration_generation_remains_e3_while_e4_is_candidate_only(self) -> None:
        from tools.ghb_phase1b.generation_contract import (
            E3_SOL_HIGH_GENERATION,
            E4_SOL_HIGH_GENERATION,
            LIVE_SOL_HIGH_GENERATION,
        )
        self.assertEqual(LIVE_SOL_HIGH_GENERATION, E3_SOL_HIGH_GENERATION)
        self.assertNotEqual(LIVE_SOL_HIGH_GENERATION, E4_SOL_HIGH_GENERATION)

    @staticmethod
    def _upstream_worker(listener: socket.socket, received: list[bytes]) -> None:
        listener.settimeout(10)
        try:
            connection, _ = listener.accept()
        except (OSError, TimeoutError):
            return
        with connection:
            connection.settimeout(10)
            header = connection.recv(5)
            if len(header) != 5:
                return
            record_length = int.from_bytes(header[3:5], "big")
            payload = bytearray(header)
            while len(payload) < 5 + record_length:
                chunk = connection.recv(5 + record_length - len(payload))
                if not chunk:
                    return
                payload.extend(chunk)
            received.append(bytes(payload))
            connection.settimeout(2)
            body = connection.recv(4)
            if body == b"ping":
                connection.sendall(b"PONG")

    @staticmethod
    def _fake_bridge_source(sni_host: str = "chatgpt.com") -> str:
        return textwrap.dedent(
            r'''
            import socket

            def hello(host):
                name = host.encode("ascii")
                server_name = b"\x00" + len(name).to_bytes(2, "big") + name
                server_names = len(server_name).to_bytes(2, "big") + server_name
                extension = b"\x00\x00" + len(server_names).to_bytes(2, "big") + server_names
                extensions = len(extension).to_bytes(2, "big") + extension
                body = (
                    b"\x03\x03" + b"x" * 32 + b"\x00"
                    + b"\x00\x02\x13\x01" + b"\x01\x00" + extensions
                )
                handshake = b"\x01" + len(body).to_bytes(3, "big") + body
                return b"\x16\x03\x03" + len(handshake).to_bytes(2, "big") + handshake

            with socket.create_connection(("127.0.0.1", 18080), timeout=5) as client:
                client.sendall(
                    b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                    b"Host: chatgpt.com:443\r\n\r\n"
                )
                response = client.recv(128)
                if not response.startswith(b"HTTP/1.1 200"):
                    raise SystemExit(10)
                client.sendall(hello("%s"))
                client.sendall(b"ping")
                if client.recv(4) != b"PONG":
                    raise SystemExit(11)
            print("zero-model-egress-ok", flush=True)
            ''' % sni_host).strip() + "\n"

    def test_proxy_worker_count_is_bounded_and_closes_with_one_budget(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-proxy-limit-") as raw:
            root = Path(raw)
            guard_socket = root / "guard.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(guard_socket))
            server.listen(PROXY_MAX_CONCURRENT_CONNECTIONS + 2)
            accepted: list[socket.socket] = []
            stop = threading.Event()

            def hold_guard_connections() -> None:
                server.settimeout(0.1)
                while not stop.is_set():
                    try:
                        connection, _ = server.accept()
                    except socket.timeout:
                        continue
                    except OSError:
                        if stop.is_set():
                            return
                        raise
                    accepted.append(connection)

            accept_thread = threading.Thread(target=hold_guard_connections, daemon=True)
            accept_thread.start()
            proxy_port = 18181
            child = root / "child.py"
            child.write_text(
                "import socket, time\n"
                "sockets=[]\n"
                f"for _ in range({PROXY_MAX_CONCURRENT_CONNECTIONS + 3}):\n"
                "    try:\n"
                f"        s=socket.create_connection(('127.0.0.1', {proxy_port}), timeout=1)\n"
                "        sockets.append(s)\n"
                "    except OSError:\n"
                "        pass\n"
                "time.sleep(0.2)\n"
                "[s.close() for s in sockets]\n",
                encoding="utf-8",
            )
            try:
                result = run_proxy_bridge(
                    socket_path=str(guard_socket),
                    proxy_port=proxy_port,
                    command=("/usr/bin/python3", str(child)),
                )
            finally:
                stop.set()
                server.close()
                for connection in accepted:
                    connection.close()
                accept_thread.join(timeout=1)
            self.assertEqual(result, 0)
            self.assertLessEqual(len(accepted), PROXY_MAX_CONCURRENT_CONNECTIONS)

    def test_bwrap_proxy_guard_fake_upstream_round_trip_without_provider(self) -> None:
        received: list[bytes] = []
        with tempfile.TemporaryDirectory(prefix="ghb-egress-e2e-") as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir(mode=0o700)
            (home / "auth.json").write_text("{}", encoding="utf-8")
            (home / "auth.json").chmod(0o600)
            bridge_root = root / "bridge"
            bridge_root.mkdir()
            bridge = bridge_root / "codex_bridge.py"
            bridge.write_text(self._fake_bridge_source(), encoding="utf-8")
            bridge.chmod(0o700)
            shutil.copy2(Path(__file__).parents[1] / "egress_guard.py", bridge_root / "egress_guard.py")
            executable = root / "fake-codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o700)

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as upstream:
                upstream.bind(("127.0.0.1", 0))
                upstream.listen(1)
                upstream_port = upstream.getsockname()[1]
                thread = threading.Thread(
                    target=self._upstream_worker,
                    args=(upstream, received),
                    daemon=True,
                )
                thread.start()

                def connector(_host: str, _port: int) -> socket.socket:
                    return socket.create_connection(("127.0.0.1", upstream_port), timeout=5)

                guard = HostEgressGuard(root / "guard" / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
                guard.start()
                try:
                    command = _live_command(bridge, executable, home)
                    argv = build_sandbox_argv(
                        command,
                        workspace=workspace,
                        egress_guard=guard.binding(),
                    )
                    result = subprocess.run(
                        argv,
                        cwd=workspace,
                        capture_output=True,
                        timeout=15,
                        check=False,
                    )
                finally:
                    guard.close()
                thread.join(timeout=2)

        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertIn(b"zero-model-egress-ok", result.stdout)
        self.assertEqual(len(received), 1)
        self.assertTrue(received[0].startswith(b"\x16\x03\x03"))

    def test_bwrap_proxy_guard_rejects_wrong_sni_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-sni-") as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir(mode=0o700)
            (home / "auth.json").write_text("{}", encoding="utf-8")
            (home / "auth.json").chmod(0o600)
            bridge_root = root / "bridge"
            bridge_root.mkdir()
            bridge = bridge_root / "codex_bridge.py"
            wrong_sni_source = self._fake_bridge_source("not-openai.example").replace(
                '    client.sendall(b"ping")\n'
                '    if client.recv(4) != b"PONG":\n'
                '        raise SystemExit(11)\n',
                '    response = client.recv(128)\n'
                '    if not response.startswith(b"HTTP/1.1 400"):\n'
                '        raise SystemExit(11)\n',
            )
            bridge.write_text(
                wrong_sni_source,
                encoding="utf-8",
            )
            bridge.chmod(0o700)
            shutil.copy2(Path(__file__).parents[1] / "egress_guard.py", bridge_root / "egress_guard.py")
            executable = root / "fake-codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o700)
            upstream_called = threading.Event()

            def connector(_host: str, _port: int) -> socket.socket:
                upstream_called.set()
                left, right = socket.socketpair()
                left.close()
                return right

            guard = HostEgressGuard(root / "guard" / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
            guard.start()
            try:
                command = _live_command(bridge, executable, home)
                argv = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=guard.binding(),
                )
                result = subprocess.run(argv, cwd=workspace, capture_output=True, timeout=15, check=False)
            finally:
                guard.close()
            receipt = guard.receipt()

        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertTrue(upstream_called.is_set())
        self.assertEqual(receipt["counters"]["tunnels_established"], 0)
        self.assertEqual(receipt["counters"]["requests_denied"], 1)

    def test_bwrap_unshared_network_rejects_direct_host_bypass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-bypass-") as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir(mode=0o700)
            (home / "auth.json").write_text("{}", encoding="utf-8")
            (home / "auth.json").chmod(0o600)
            host_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            host_listener.bind(("127.0.0.1", 0))
            host_listener.listen(1)
            host_listener.settimeout(0.2)
            host_port = host_listener.getsockname()[1]
            host_reached = threading.Event()

            def observe_host_bypass() -> None:
                try:
                    connection, _ = host_listener.accept()
                except (socket.timeout, OSError):
                    return
                host_reached.set()
                connection.close()

            host_thread = threading.Thread(target=observe_host_bypass, daemon=True)
            host_thread.start()
            bridge_root = root / "bridge"
            bridge_root.mkdir()
            bridge = bridge_root / "codex_bridge.py"
            bridge.write_text(
                f"import socket\n"
                "try:\n"
                f"    socket.create_connection(('127.0.0.1', {host_port}), timeout=1)\n"
                "except OSError:\n"
                "    print('direct-bypass-blocked', flush=True)\n"
                "    raise SystemExit(0)\n"
                "raise SystemExit(20)\n",
                encoding="utf-8",
            )
            bridge.chmod(0o700)
            shutil.copy2(Path(__file__).parents[1] / "egress_guard.py", bridge_root / "egress_guard.py")
            executable = root / "fake-codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o700)

            guard = HostEgressGuard(root / "guard" / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=lambda *_: self.fail("proxy was not expected"))
            guard.start()
            try:
                command = _live_command(bridge, executable, home)
                argv = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=guard.binding(),
                )
                result = subprocess.run(argv, cwd=workspace, capture_output=True, timeout=15, check=False)
            finally:
                guard.close()
                host_listener.close()
                host_thread.join(timeout=1)

        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertIn(b"direct-bypass-blocked", result.stdout)
        self.assertFalse(host_reached.is_set())

    def test_bwrap_unshared_network_rejects_ipv4_ipv6_udp_dns_and_unix_bypass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-bypass-matrix-") as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir(mode=0o700)
            (home / "auth.json").write_text("{}", encoding="utf-8")
            (home / "auth.json").chmod(0o600)
            tcp4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            tcp4.bind(("127.0.0.1", 0))
            tcp4.listen(1)
            tcp4.settimeout(0.2)
            tcp4_port = tcp4.getsockname()[1]
            try:
                tcp6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
                tcp6.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                tcp6.bind(("::1", 0))
                tcp6.listen(1)
                tcp6.settimeout(0.2)
            except OSError as error:
                tcp4.close()
                self.skipTest(f"IPv6 loopback is unavailable: {error}")
            tcp6_port = tcp6.getsockname()[1]
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.bind(("127.0.0.1", 0))
            udp.settimeout(0.2)
            udp_port = udp.getsockname()[1]
            dns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            dns.bind(("127.0.0.53", 0))
            dns.settimeout(0.2)
            dns_port = dns.getsockname()[1]
            unix_path = root / "host-bypass.sock"
            unix_listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            unix_listener.bind(str(unix_path))
            unix_listener.listen(1)
            unix_listener.settimeout(0.2)
            reached = {
                key: threading.Event()
                for key in ("tcp4", "tcp6", "udp", "dns", "unix")
            }

            def observe_tcp(listener: socket.socket, key: str) -> None:
                try:
                    connection, _ = listener.accept()
                except (socket.timeout, OSError):
                    return
                reached[key].set()
                connection.close()

            def observe_datagram(listener: socket.socket, key: str) -> None:
                try:
                    _payload, address = listener.recvfrom(128)
                except (socket.timeout, OSError):
                    return
                reached[key].set()
                try:
                    listener.sendto(b"unexpected-host-response", address)
                except OSError:
                    pass

            def observe_unix() -> None:
                try:
                    connection, _ = unix_listener.accept()
                except (socket.timeout, OSError):
                    return
                reached["unix"].set()
                connection.close()

            threads = [
                threading.Thread(target=observe_tcp, args=(tcp4, "tcp4"), daemon=True),
                threading.Thread(target=observe_tcp, args=(tcp6, "tcp6"), daemon=True),
                threading.Thread(target=observe_datagram, args=(udp, "udp"), daemon=True),
                threading.Thread(target=observe_datagram, args=(dns, "dns"), daemon=True),
                threading.Thread(target=observe_unix, daemon=True),
            ]
            for thread in threads:
                thread.start()
            bridge_root = root / "bridge"
            bridge_root.mkdir()
            bridge = bridge_root / "codex_bridge.py"
            bridge.write_text(
                "import socket\n"
                "blocked=[]\n"
                f"try:\n    socket.create_connection(('127.0.0.1', {tcp4_port}), timeout=1)\n"
                "except OSError:\n    blocked.append('tcp4')\n"
                f"try:\n    socket.create_connection(('::1', {tcp6_port}), timeout=1)\n"
                "except OSError:\n    blocked.append('tcp6')\n"
                "try:\n"
                f"    udp=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); udp.settimeout(.3); udp.sendto(b'x', ('127.0.0.1', {udp_port})); udp.recvfrom(128)\n"
                "except OSError:\n    blocked.append('udp')\n"
                "try:\n"
                f"    dns=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); dns.settimeout(.3); dns.sendto(b'x', ('127.0.0.53', {dns_port})); dns.recvfrom(128)\n"
                "except OSError:\n    blocked.append('dns')\n"
                "try:\n"
                f"    unix=socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); unix.settimeout(.3); unix.connect({str(unix_path)!r})\n"
                "except OSError:\n    blocked.append('unix')\n"
                "if len(blocked) == 5:\n    print('direct-matrix-blocked', flush=True); raise SystemExit(0)\n"
                "raise SystemExit(24)\n",
                encoding="utf-8",
            )
            bridge.chmod(0o700)
            shutil.copy2(Path(__file__).parents[1] / "egress_guard.py", bridge_root / "egress_guard.py")
            executable = root / "fake-codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o700)
            guard = HostEgressGuard(
                root / "guard" / "guard.sock",
                auth_route_contract=_valid_auth_route(),
                attempt_binding=_attempt_binding(),
                connector=lambda *_: self.fail("proxy was not expected"),
            )
            guard.start()
            try:
                command = _live_command(bridge, executable, home)
                argv = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=guard.binding(),
                )
                result = subprocess.run(argv, cwd=workspace, capture_output=True, timeout=15, check=False)
            finally:
                guard.close()
                tcp4.close()
                tcp6.close()
                udp.close()
                dns.close()
                unix_listener.close()
                for thread in threads:
                    thread.join(timeout=1)

        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertIn(b"direct-matrix-blocked", result.stdout)
        self.assertFalse(any(event.is_set() for event in reached.values()))

    def test_bwrap_proxy_guard_rejects_wrong_connect_authority(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-deny-") as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir(mode=0o700)
            (home / "auth.json").write_text("{}", encoding="utf-8")
            (home / "auth.json").chmod(0o600)
            bridge_root = root / "bridge"
            bridge_root.mkdir()
            bridge = bridge_root / "codex_bridge.py"
            bridge.write_text(
                "import socket\n"
                "with socket.create_connection(('127.0.0.1', 18080), timeout=5) as client:\n"
                "    client.sendall(b'CONNECT example.com:443 HTTP/1.1\\r\\nHost: example.com:443\\r\\n\\r\\n')\n"
                "    response = client.recv(128)\n"
                "    print(response.split(b' ', 2)[1].decode(), flush=True)\n"
                "    raise SystemExit(0 if response.startswith(b'HTTP/1.1 403') else 21)\n",
                encoding="utf-8",
            )
            bridge.chmod(0o700)
            shutil.copy2(Path(__file__).parents[1] / "egress_guard.py", bridge_root / "egress_guard.py")
            executable = root / "fake-codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o700)

            guard = HostEgressGuard(root / "guard" / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=lambda *_: self.fail("denied target connected"))
            guard.start()
            try:
                command = _live_command(bridge, executable, home)
                argv = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=guard.binding(),
                )
                result = subprocess.run(argv, cwd=workspace, capture_output=True, timeout=15, check=False)
            finally:
                guard.close()

        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertIn(b"403", result.stdout)


if __name__ == "__main__":
    unittest.main()
