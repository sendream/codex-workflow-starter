from __future__ import annotations

import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import egress_guard as egress_guard_module
from tools.ghb_phase1b.auth_route import auth_route_contract_digest
from tools.ghb_phase1b.egress_guard import (
    EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS,
    EGRESS_GUARD_MAX_CONNECTIONS,
    EGRESS_GUARD_RECORD_TYPE,
    EgressGuardError,
    HostEgressGuard,
    _tls_client_hello_sni,
    _RECEIPT_LIMIT_FIELDS,
    build_dormant_e4_guard_receipt_v3,
    build_e4_guard_receipt_v3,
    egress_guard_digest,
    egress_guard_record,
    validate_connect_authority,
)
from tools.ghb_phase1b.egress_receipt import (
    EgressAttemptBinding,
    EgressAttemptBindingV3,
    EgressReceiptError,
    validate_egress_receipt_v2,
    validate_e4_egress_receipt_v3,
)
from tools.ghb_phase1b.tests.test_authorization_packet import _dormant_e4_route_contract
from tools.ghb_phase1b.network_policy import (
    NetworkPolicyError,
    network_policy_cli_overrides,
    network_policy_record,
    validate_codex_exec_argv,
    validate_network_policy_record,
    e4_network_policy_record_v3,
    validate_e4_network_policy_record_v3,
)
from tools.ghb_phase1b.sandbox_runtime import SandboxError, build_sandbox_argv


def _valid_auth_route() -> dict[str, object]:
    return {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "provider_id": "openai",
        "endpoint_contract_digest": "sha256:" + "1" * 64,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": (
            "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
        ),
        "provider_home_digest": "sha256:" + "2" * 64,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": (
            "sha256:8389165bc6585e33cb03d3428c67c077a35583b65e12b105877888ecd1833f8a"
        ),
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


def _validate_receipt(value: dict[str, object]) -> None:
    policy = egress_guard_record(auth_route_contract=_valid_auth_route())
    host_socket = policy["host_socket"]
    assert type(host_socket) is dict
    validate_egress_receipt_v2(
        value,
        expected_binding=_attempt_binding(),
        expected_policy_digest=str(policy["self_digest"]),
        expected_limits={field: host_socket[field] for field in _RECEIPT_LIMIT_FIELDS},
    )


class EgressGuardTests(unittest.TestCase):
    def test_historical_guard_ignores_public_route_validator_poison(self) -> None:
        from tools.ghb_phase1b import auth_route as route_module

        with mock.patch.object(
            route_module,
            "validate_auth_route_contract",
            side_effect=AssertionError("historical guard called mutable public route validator"),
        ):
            try:
                guard = egress_guard_record(auth_route_contract=_valid_auth_route())
            except EgressGuardError:
                guard = None
        self.assertIsNotNone(guard)
        assert guard is not None
        self.assertEqual(
            guard["auth_route_contract_digest"], _valid_auth_route()["self_digest"]
        )

    def test_e4_guard_uses_explicit_v2_route_and_v3_receipt_without_legacy_calls(self) -> None:
        route = _dormant_e4_route_contract()
        digest = "sha256:" + "1" * 64
        binding = EgressAttemptBindingV3(
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            authorization_id="dormant-screen",
            authorization_scope_digest=digest,
            single_use_nonce_digest=digest,
            boundary_digest=digest,
            auth_route_contract_digest=str(route["self_digest"]),
            authorization_phase="screen",
            trial_id_digest=digest,
            call_index=2,
            schedule_digest=digest,
            ledger_attempt_ordinal=3,
            evidence_root_digest=digest,
            reserved_generation_phase_ledger_digest="sha256:" + "7" * 64,
        )
        from tools.ghb_phase1b import auth_route as auth_route_module

        with mock.patch.object(
            auth_route_module,
            "validate_auth_route_contract",
            side_effect=AssertionError("e4 guard called legacy Auth Route v1"),
        ) as legacy_route, mock.patch.object(
            auth_route_module,
            "validate_e4_auth_route_contract_v2",
            wraps=auth_route_module.validate_e4_auth_route_contract_v2,
        ) as current_route, mock.patch.object(
            egress_guard_module,
            "validate_egress_receipt_v2",
            side_effect=AssertionError("e4 guard called legacy Receipt v2"),
        ) as legacy_receipt, mock.patch.object(
            egress_guard_module,
            "validate_e4_egress_receipt_v3",
            create=True,
            wraps=validate_e4_egress_receipt_v3,
        ) as current_receipt, mock.patch.object(
            egress_guard_module.socket,
            "create_connection",
            side_effect=AssertionError("e4 guard builder opened network"),
        ) as network, mock.patch.object(
            egress_guard_module.socket,
            "socket",
            side_effect=AssertionError("e4 guard builder opened a socket"),
        ) as socket:
            receipt = build_e4_guard_receipt_v3(
                auth_route_contract=route,
                attempt_binding=binding,
            )
        self.assertEqual(
            receipt["experiment_generation"],
            "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        )
        self.assertEqual(current_route.call_count, 2)
        self.assertEqual(current_receipt.call_count, 1)
        self.assertEqual(legacy_route.call_count, 0)
        self.assertEqual(legacy_receipt.call_count, 0)
        self.assertEqual(network.call_count, 0)
        self.assertEqual(socket.call_count, 0)

    def test_e4_network_policy_candidate_is_route_bound_and_closed(self) -> None:
        route = _dormant_e4_route_contract()
        policy = e4_network_policy_record_v3(auth_route_contract=route)
        self.assertIsNone(
            validate_e4_network_policy_record_v3(
                policy, auth_route_contract=route
            )
        )
        drifted = dict(policy, allowed_connect_ports=[443, 8443])
        with self.assertRaises(NetworkPolicyError):
            validate_e4_network_policy_record_v3(
                drifted, auth_route_contract=route
            )

    def test_dormant_e4_guard_receipt_is_v3_and_fully_attempt_bound(self) -> None:
        digest = "sha256:" + "1" * 64
        route = _dormant_e4_route_contract()
        binding = EgressAttemptBindingV3(
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            authorization_id="dormant-screen",
            authorization_scope_digest=digest,
            single_use_nonce_digest=digest,
            boundary_digest=digest,
            auth_route_contract_digest=str(route["self_digest"]),
            authorization_phase="screen",
            trial_id_digest=digest,
            call_index=2,
            schedule_digest=digest,
            ledger_attempt_ordinal=3,
            evidence_root_digest=digest,
            reserved_generation_phase_ledger_digest="sha256:" + "7" * 64,
        )
        receipt = build_e4_guard_receipt_v3(
            auth_route_contract=route, attempt_binding=binding
        )
        self.assertEqual(receipt["record_type"], "stage_d_egress_guard_receipt_v3")
        self.assertEqual(receipt["authorization_phase"], "screen")
        self.assertEqual(receipt["call_index"], 2)
        self.assertEqual(receipt["ledger_attempt_ordinal"], 3)
        self.assertEqual(receipt["state"], "closed")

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
            b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
            b"Host: chatgpt.com:443\r\n\r\n"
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
        route = _valid_auth_route()
        record = egress_guard_record(auth_route_contract=route)
        self.assertEqual(record["record_type"], "stage_d_egress_guard_v2")
        self.assertEqual(record["guard_id"], "stage-d-chatgpt-egress-guard-v2")
        self.assertEqual(
            record["auth_route_contract_digest"], auth_route_contract_digest(route)
        )
        self.assertEqual(record["allowed_targets"], [{"scheme": "https", "host": "chatgpt.com", "port": 443}])
        self.assertEqual(record["upstream"]["sni_required"], "chatgpt.com")
        self.assertNotIn("path", record)
        self.assertNotIn("path_observation", record)
        self.assertNotIn("path_enforced", record)
        self.assertTrue(record["deny_default"])
        self.assertEqual(egress_guard_digest(record), record["self_digest"])

        validate_egress_guard_record = egress_guard_module.validate_egress_guard_record
        validate_egress_guard_record(record, auth_route_contract=route)

        for old_field, old_value in (
            ("record_type", "stage_d_egress_guard_v1"),
            ("guard_id", "stage-d-openai-connect-guard-v1"),
        ):
            with self.subTest(old_field=old_field):
                drifted = dict(record)
                drifted[old_field] = old_value
                drifted["self_digest"] = egress_guard_digest(drifted)
                with self.assertRaises(EgressGuardError):
                    validate_egress_guard_record(drifted, auth_route_contract=route)

    def test_network_policy_is_route_bound_v2_with_exact_ordered_overrides(self) -> None:
        route = _valid_auth_route()
        record = network_policy_record(auth_route_contract=route)
        self.assertEqual(record["record_type"], "stage_d_openai_network_policy_v2")
        self.assertEqual(record["policy_id"], "stage-d-canary-chatgpt-endpoint-only-v2")
        self.assertEqual(record["allowed_domains"], ["chatgpt.com"])
        self.assertEqual(record["auth_route_contract_digest"], route["self_digest"])
        validate_network_policy_record(record, auth_route_contract=route)
        overrides = network_policy_cli_overrides(auth_route_contract=route)
        expected = (
            "features.network_proxy.enabled=true",
            'features.network_proxy.domains."chatgpt.com"="allow"',
            "features.network_proxy.allow_upstream_proxy=false",
            "features.network_proxy.enable_socks5=false",
            "features.network_proxy.enable_socks5_udp=false",
            "features.network_proxy.allow_local_binding=false",
            "features.network_proxy.dangerously_allow_non_loopback_proxy=false",
            "features.network_proxy.dangerously_allow_all_unix_sockets=false",
            'default_permissions="stage_d_canary"',
            "permissions.stage_d_canary.network.enabled=true",
            'permissions.stage_d_canary.network.domains."chatgpt.com"="allow"',
            "permissions.stage_d_canary.network.allow_upstream_proxy=false",
            "permissions.stage_d_canary.network.enable_socks5=false",
            "permissions.stage_d_canary.network.enable_socks5_udp=false",
            "permissions.stage_d_canary.network.allow_local_binding=false",
            "permissions.stage_d_canary.network.dangerously_allow_non_loopback_proxy=false",
            "permissions.stage_d_canary.network.dangerously_allow_all_unix_sockets=false",
        )
        self.assertEqual(overrides[1::2], expected)
        validate_codex_exec_argv(overrides, auth_route_contract=route)

        for old_field, old_value in (
            ("record_type", "stage_d_openai_network_policy_v1"),
            ("policy_id", "stage-d-canary-openai-endpoint-only-v1"),
        ):
            with self.subTest(old_field=old_field):
                drifted = dict(record)
                drifted[old_field] = old_value
                with self.assertRaises(NetworkPolicyError):
                    validate_network_policy_record(drifted, auth_route_contract=route)

    def test_record_binds_runtime_connection_byte_time_and_shutdown_quotas(self) -> None:
        quotas = egress_guard_record(auth_route_contract=_valid_auth_route())["host_socket"]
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

    def test_connect_authority_allows_only_chatgpt_tls_endpoint(self) -> None:
        route = _valid_auth_route()
        self.assertEqual(
            validate_connect_authority("chatgpt.com:443", auth_route_contract=route),
            ("chatgpt.com", 443),
        )
        for value in (
            "example.com:443",
            "api.openai.com:443",
            "*.chatgpt.com:443",
            "chatgpt.com,api.openai.com:443",
            "chatgpt.com:80",
            "api.openai.com:80",
            "127.0.0.1:443",
            "[::1]:443",
            "api.openai.com:443/path",
            "api.openai.com",
            "https://api.openai.com:443",
        ):
            with self.subTest(value=value):
                with self.assertRaises(EgressGuardError):
                    validate_connect_authority(value, auth_route_contract=route)

    def test_guard_requires_an_explicit_validated_route_and_rejects_digest_drift(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-route-") as raw:
            with self.assertRaises(TypeError):
                HostEgressGuard(Path(raw) / "missing-route.sock")
            with self.assertRaises(TypeError):
                HostEgressGuard(
                    Path(raw) / "missing-binding.sock",
                    auth_route_contract=_valid_auth_route(),
                )
            drifted = _valid_auth_route()
            drifted["self_digest"] = "sha256:" + "0" * 64
            with self.assertRaises(EgressGuardError):
                HostEgressGuard(
                    Path(raw) / "drifted-route.sock",
                    auth_route_contract=drifted,
                    attempt_binding=_attempt_binding(),
                )

    def test_host_guard_denies_non_allowlisted_target_without_upstream_call(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=lambda *_: self.fail("denied target connected"))
            guard.start()
            try:
                denied_requests = (
                    b"CONNECT api.openai.com:443 HTTP/1.1\r\nHost: api.openai.com:443\r\n\r\n",
                    b"CONNECT *.chatgpt.com:443 HTTP/1.1\r\nHost: *.chatgpt.com:443\r\n\r\n",
                    b"CONNECT chatgpt.com:80 HTTP/1.1\r\nHost: chatgpt.com:80\r\n\r\n",
                    b"CONNECT 127.0.0.1:443 HTTP/1.1\r\nHost: 127.0.0.1:443\r\n\r\n",
                    b"CONNECT [::1]:443 HTTP/1.1\r\nHost: [::1]:443\r\n\r\n",
                    b"CONNECT chatgpt.com:443 HTTP/1.1\r\nHost: chatgpt.com:443\r\nHost: api.openai.com:443\r\n\r\n",
                )
                for request in denied_requests:
                    with self.subTest(request=request), socket.socket(
                        socket.AF_UNIX, socket.SOCK_STREAM
                    ) as client:
                        client.connect(str(guard.socket_path))
                        client.sendall(request)
                        self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 403"))
            finally:
                guard.close()

    def test_default_connector_rejects_non_global_dns_results(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding())
            with mock.patch(
                "socket.getaddrinfo",
                return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))],
            ):
                guard.start()
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.connect(str(guard.socket_path))
                        client.sendall(
                            b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                            b"Host: chatgpt.com:443\r\n\r\n"
                        )
                        self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 502"))
                finally:
                    guard.close()

    def test_host_guard_enforces_lifetime_connection_limit_beyond_listen_backlog(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(
                Path(raw) / "guard.sock",
                auth_route_contract=_valid_auth_route(),
                attempt_binding=_attempt_binding(),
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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
            guard.start()
            try:
                for _ in range(EGRESS_GUARD_MAX_CONCURRENT_CONNECTIONS):
                    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    clients.append(client)
                    client.connect(str(guard.socket_path))
                    client.sendall(
                        b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                        b"Host: chatgpt.com:443\r\n\r\n"
                    )
                    self.assertTrue(client.recv(128).startswith(b"HTTP/1.1 200"))
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as rejected:
                    rejected.connect(str(guard.socket_path))
                    rejected.sendall(
                        b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                        b"Host: chatgpt.com:443\r\n\r\n"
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
        hello = self._client_hello("chatgpt.com")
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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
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
        hello = self._client_hello("chatgpt.com")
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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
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
                        b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                        b"Host: chatgpt.com:443\r\n\r\n"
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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.connect(str(guard.socket_path))
                    client.sendall(
                        b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                        b"Host: chatgpt.com:443\r\n\r\n"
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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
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
        hello = self._client_hello("chatgpt.com")
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            len(hello) + 5,
        ), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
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
        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            len(hello) + 5,
        ):
            _validate_receipt(receipt)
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
        tampered["self_digest"] = egress_guard_module.egress_guard_receipt_digest(tampered)
        with mock.patch(
            "tools.ghb_phase1b.egress_guard.EGRESS_GUARD_MAX_BYTES_PER_CONNECTION",
            len(hello) + 5,
        ):
            with self.assertRaises(EgressReceiptError):
                _validate_receipt(tampered)

    def test_receipt_rejects_policy_digest_drift_even_with_recomputed_self_digest(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding())
            receipt = guard.receipt()
        receipt["policy_digest"] = "sha256:" + "f" * 64
        receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
        with self.assertRaises(EgressReceiptError):
            _validate_receipt(receipt)

    def test_receipt_rejects_limit_drift_even_with_recomputed_self_digest(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding())
            receipt = guard.receipt()
        receipt["limits"] = dict(receipt["limits"])
        receipt["limits"]["max_connections"] += 1
        receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
        with self.assertRaises(EgressReceiptError):
            _validate_receipt(receipt)

    def test_receipt_rejects_every_policy_limit_drift(self) -> None:
        expected = egress_guard_record(auth_route_contract=_valid_auth_route())["host_socket"]
        for field in sorted(_RECEIPT_LIMIT_FIELDS):
            with self.subTest(field=field), tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
                guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding())
                receipt = guard.receipt()
                limits = dict(receipt["limits"])
                original = limits[field]
                limits[field] = original + 1
                receipt["limits"] = limits
                receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
                with self.assertRaises(EgressReceiptError):
                    _validate_receipt(receipt)
                self.assertEqual(expected[field], original)

    def test_receipt_rejects_closed_state_with_live_worker(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding())
            receipt = guard.receipt()
        receipt["state"] = "closed"
        receipt["counters"] = dict(receipt["counters"])
        receipt["counters"]["connections_admitted"] = 1
        receipt["counters"]["active_connections"] = 1
        receipt["counters"]["workers_alive"] = 1
        receipt["self_digest"] = egress_guard_module.egress_guard_receipt_digest(receipt)
        with self.assertRaises(EgressReceiptError):
            _validate_receipt(receipt)

    def test_host_guard_requires_exact_chatgpt_sni_after_connect(self) -> None:
        upstream_peers: list[socket.socket] = []

        def connector(_host: str, _port: int) -> socket.socket:
            left, right = socket.socketpair()
            upstream_peers.append(left)
            return right

        with tempfile.TemporaryDirectory(prefix="ghb-egress-test-") as raw:
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
            guard.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.connect(str(guard.socket_path))
                    client.sendall(b"CONNECT chatgpt.com:443 HTTP/1.1\r\nHost: chatgpt.com:443\r\n\r\n")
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
        _validate_receipt(receipt)

        self.assertEqual(_tls_client_hello_sni(self._client_hello("chatgpt.com")), "chatgpt.com")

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
            guard = HostEgressGuard(Path(raw) / "guard.sock", auth_route_contract=_valid_auth_route(), attempt_binding=_attempt_binding(), connector=connector)
            guard.start()
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                client.connect(str(guard.socket_path))
                client.sendall(
                    b"CONNECT chatgpt.com:443 HTTP/1.1\r\n"
                    b"Host: chatgpt.com:443\r\n\r\n"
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
                _validate_receipt(receipt)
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
                    "--codex-home-digest", "sha256:" + "2" * 64,
                    "--timeout-seconds", "120",
                    "--model", "gpt-5.6-sol",
                    "--reasoning-effort", "high",
                    "--experiment-generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                    "--provider-id", "openai",
                    "--endpoint-contract-digest", "sha256:" + "1" * 64,
                    "--auth-mode", "chatgpt",
                    "--auth-metadata-digest", "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87",
                    "--provider-home-digest", "sha256:" + "2" * 64,
                    "--connect-host", "chatgpt.com",
                    "--connect-port", "443",
                    "--sni-host", "chatgpt.com",
                    "--path-observation", "/backend-api",
                    "--path-enforced", "false",
                    "--credential-material", "excluded",
                    "--auth-route-contract-digest", str(_valid_auth_route()["self_digest"]),
                )
                guard_record = egress_guard_record(
                    auth_route_contract=_valid_auth_route()
                )
                binding = {
                    "record_type": "stage_d_egress_guard_v2",
                    "socket_path": str(socket_path),
                    "proxy_port": 18080,
                    "auth_route_contract_digest": _valid_auth_route()["self_digest"],
                    "digest": egress_guard_digest(guard_record),
                }
                argv = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=binding,
                )
                drifted_binding = dict(binding)
                drifted_binding["auth_route_contract_digest"] = "sha256:" + "0" * 64
                with self.assertRaises(SandboxError):
                    build_sandbox_argv(
                        command,
                        workspace=workspace,
                        egress_guard=drifted_binding,
                    )
            self.assertIn("--unshare-net", argv)
            self.assertNotIn("--share-net", argv)
            self.assertIn(str(socket_path), argv)
            self.assertIn("HTTPS_PROXY", argv)

    def test_live_sandbox_rejects_guard_record_type_before_proxy_launch(self) -> None:
        class _BehaviorStr(str):
            callback_count = 0

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

            def __str__(self) -> str:
                self.callback_count += 1
                return super().__str__()

        with tempfile.TemporaryDirectory(prefix="ghb-egress-record-type-") as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir(mode=0o700)
            auth = home / "auth.json"
            auth.write_text("{}", encoding="utf-8")
            auth.chmod(0o600)
            command = (
                "/usr/bin/python3",
                str(Path(__file__).parents[1] / "codex_bridge.py"),
                "--codex-executable", "/usr/bin/false",
                "--codex-home", str(home),
                "--codex-binary-digest", "sha256:" + "0" * 64,
                "--codex-home-digest", "sha256:" + "2" * 64,
                "--timeout-seconds", "120",
                "--model", "gpt-5.6-sol",
                "--reasoning-effort", "high",
                "--experiment-generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                "--provider-id", "openai",
                "--endpoint-contract-digest", "sha256:" + "1" * 64,
                "--auth-mode", "chatgpt",
                "--auth-metadata-digest", "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87",
                "--provider-home-digest", "sha256:" + "2" * 64,
                "--connect-host", "chatgpt.com",
                "--connect-port", "443",
                "--sni-host", "chatgpt.com",
                "--path-observation", "/backend-api",
                "--path-enforced", "false",
                "--credential-material", "excluded",
                "--auth-route-contract-digest", str(_valid_auth_route()["self_digest"]),
            )
            guard = HostEgressGuard(
                root / "guard.sock",
                auth_route_contract=_valid_auth_route(),
                attempt_binding=_attempt_binding(),
            )
            guard.start()
            try:
                bad_record_types = (
                    EGRESS_GUARD_RECORD_TYPE.removesuffix("v2") + "v1",
                    "arbitrary-guard-record-type",
                    _BehaviorStr(EGRESS_GUARD_RECORD_TYPE),
                )
                for bad_record_type in bad_record_types:
                    with self.subTest(bad_record_type=type(bad_record_type).__name__):
                        binding = guard.binding()
                        binding["record_type"] = bad_record_type
                        proxy_build_calls: list[bool] = []

                        def observe_proxy_build(**kwargs: object) -> tuple[str, ...]:
                            proxy_build_calls.append(True)
                            return tuple(kwargs["command"])  # type: ignore[arg-type]

                        rejected = False
                        with mock.patch(
                            "tools.ghb_phase1b.egress_guard.proxy_bridge_argv",
                            side_effect=observe_proxy_build,
                        ):
                            try:
                                build_sandbox_argv(
                                    command,
                                    workspace=workspace,
                                    egress_guard=binding,
                                )
                            except SandboxError as error:
                                rejected = True
                                self.assertEqual(
                                    str(error),
                                    "live egress guard binding record type is invalid",
                                )
                        self.assertTrue(rejected)
                        self.assertEqual(proxy_build_calls, [])
                        if isinstance(bad_record_type, _BehaviorStr):
                            self.assertEqual(bad_record_type.callback_count, 0)
            finally:
                guard.close()


if __name__ == "__main__":
    unittest.main()
