from __future__ import annotations

import socket
import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b.egress_guard import (
    EgressGuardError,
    HostEgressGuard,
    egress_guard_digest,
    egress_guard_record,
    validate_connect_authority,
)
from tools.ghb_phase1b.sandbox_runtime import SandboxError, build_sandbox_argv


class EgressGuardTests(unittest.TestCase):
    def test_record_is_closed_and_digest_bound(self) -> None:
        record = egress_guard_record()
        self.assertEqual(record["record_type"], "stage_d_egress_guard_v1")
        self.assertTrue(record["deny_default"])
        self.assertEqual(egress_guard_digest(record), record["self_digest"])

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
