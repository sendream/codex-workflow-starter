from __future__ import annotations

import json
import os
import signal
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.codex_bridge import (
    BRIDGE_MODEL,
    BRIDGE_REASONING_EFFORT,
    BridgeError,
    build_codex_argv,
    canonical_candidate_output,
    derive_channel_mode,
    digest_codex_binary,
    digest_codex_home,
    prepare_codex_home_snapshot,
    run_codex_bridge,
    _terminate_child_group,
    validate_live_bridge_argv,
    validate_codex_exec_argv,
)
from tools.ghb_phase1b.adapter import AgentRequest, CommandAdapter


def _bundle(channel: str = "rpc") -> bytes:
    return json.dumps(
        {
            "protocol_version": "stage-d-task-bundle-v1",
            "cases": [
                {
                    "channel_mode": channel,
                    "case_input": {"payload": {"case": index}},
                    "policy_document": {"policy": "bounded"},
                }
                for index in range(4)
            ],
        },
        separators=(",", ":"),
    ).encode("utf-8")


def _candidate() -> bytes:
    return json.dumps(
        {
            "protocol_version": "stage-d-candidate-output-v1",
            "cases": [
                {"result": {"requests": [{"request_kind": "permanent_error_probe", "arguments": {}}]}}
                for _ in range(4)
            ],
        },
        separators=(",", ":"),
    ).encode("utf-8")


FAKE_CODEX = r'''
import os
import pathlib
import sys

args = sys.argv[1:]
output = pathlib.Path(args[args.index("--output-last-message") + 1])
prompt = sys.stdin.buffer.read()
if prompt == b"bad":
    output.write_text("not-json", encoding="utf-8")
else:
    output.write_bytes(
        (pathlib.Path(os.environ["CODEX_HOME"]) / "auth.json").read_bytes()
    )
'''


class CodexBridgeTests(unittest.TestCase):
    def test_live_bridge_forwards_only_the_closed_runtime_environment(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "runtime"
            node_bin = runtime / "bin"
            codex_bin = runtime / "lib" / "node_modules" / "@openai" / "codex" / "bin"
            node_bin.mkdir(parents=True)
            codex_bin.mkdir(parents=True)
            node = node_bin / "node"
            node.write_text("#!/bin/sh\nexec /usr/bin/python3 \"$@\"\n", encoding="utf-8")
            node.chmod(0o755)
            executable = codex_bin / "codex.js"
            marker = root / "codex-started"
            expected_path = (
                f"{node_bin}:"
                "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
            )
            expected_proxy = "http://127.0.0.1:18080"
            executable.write_text(
                "#!/usr/bin/env node\n"
                "import os, pathlib, sys\n"
                f"pathlib.Path({str(marker)!r}).write_text('started', encoding='utf-8')\n"
                f"assert os.environ['PATH'] == {expected_path!r}\n"
                f"assert os.environ['HTTP_PROXY'] == {expected_proxy!r}\n"
                f"assert os.environ['HTTPS_PROXY'] == {expected_proxy!r}\n"
                f"assert os.environ['ALL_PROXY'] == {expected_proxy!r}\n"
                "assert os.environ['NO_PROXY'] == ''\n"
                "out = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "out.write_bytes((pathlib.Path(os.environ['CODEX_HOME']) / 'auth.json').read_bytes())\n",
                encoding="utf-8",
            )
            executable.chmod(0o755)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(0o600)
            outer_environment = {
                "PATH": expected_path,
                "HTTP_PROXY": expected_proxy,
                "HTTPS_PROXY": expected_proxy,
                "ALL_PROXY": expected_proxy,
                "NO_PROXY": "",
            }

            with mock.patch.dict(os.environ, outer_environment, clear=True):
                result = run_codex_bridge(
                    _bundle(),
                    codex_executable=str(executable),
                    codex_home=home,
                    codex_binary_digest=digest_codex_binary(executable),
                    codex_home_digest=digest_codex_home(home),
                    timeout_seconds=2,
                )

            self.assertEqual(
                result,
                canonical_candidate_output(_candidate(), channel_mode="rpc"),
            )
            self.assertEqual(marker.read_text(encoding="utf-8"), "started")

    def test_live_bridge_rejects_host_environment_drift_before_codex_starts(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "runtime"
            node_bin = runtime / "bin"
            codex_bin = runtime / "lib" / "node_modules" / "@openai" / "codex" / "bin"
            node_bin.mkdir(parents=True)
            codex_bin.mkdir(parents=True)
            node = node_bin / "node"
            node.write_text("#!/bin/sh\nexec /usr/bin/python3 \"$@\"\n", encoding="utf-8")
            node.chmod(0o755)
            marker = root / "codex-started"
            executable = codex_bin / "codex.js"
            executable.write_text(
                "#!/usr/bin/env node\n"
                "import os, pathlib, sys\n"
                f"pathlib.Path({str(marker)!r}).write_text('started', encoding='utf-8')\n"
                "out = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "out.write_bytes((pathlib.Path(os.environ['CODEX_HOME']) / 'auth.json').read_bytes())\n",
                encoding="utf-8",
            )
            executable.chmod(0o755)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(0o600)
            hostile_environment = {
                "PATH": "/tmp/attacker-bin",
                "HTTP_PROXY": "http://attacker.invalid:9999",
                "HTTPS_PROXY": "http://attacker.invalid:9999",
                "ALL_PROXY": "http://attacker.invalid:9999",
                "NO_PROXY": "*",
            }

            with mock.patch.dict(os.environ, hostile_environment, clear=True):
                with self.assertRaises(BridgeError):
                    run_codex_bridge(
                        _bundle(),
                        codex_executable=str(executable),
                        codex_home=home,
                        codex_binary_digest=digest_codex_binary(executable),
                        codex_home_digest=digest_codex_home(home),
                        timeout_seconds=2,
                    )

            self.assertFalse(marker.exists())

    def test_model_route_is_explicit_and_not_latest_floating(self) -> None:
        self.assertEqual(BRIDGE_MODEL, "gpt-5.6-sol")
        self.assertEqual(BRIDGE_REASONING_EFFORT, "high")

    def test_codex_home_digest_is_stable_across_sandbox_mount_paths(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            first = root / "first"
            second = root / "second"
            first.mkdir()
            second.mkdir()
            for home in (first, second):
                auth = home / "auth.json"
                auth.write_text("auth", encoding="utf-8")
                auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            self.assertEqual(digest_codex_home(first), digest_codex_home(second))

    def test_provider_home_snapshot_ignores_unbounded_history_and_copies_allowlist(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "source"
            source.mkdir()
            (source / "auth.json").write_text("auth", encoding="utf-8")
            (source / "config.toml").write_text("model = 'fixed'\n", encoding="utf-8")
            sessions = source / "sessions"
            sessions.mkdir()
            with (sessions / "large.jsonl").open("wb") as stream:
                stream.truncate(65 * 1024 * 1024)
            (source / "history.jsonl").write_text("must not be copied", encoding="utf-8")
            destination = root / "prepared"

            prepared = prepare_codex_home_snapshot(source, destination)

            self.assertEqual(prepared, destination)
            self.assertEqual(
                sorted(path.relative_to(destination).as_posix() for path in destination.rglob("*")),
                ["auth.json", "config.toml"],
            )
            self.assertRegex(digest_codex_home(destination), r"^sha256:[0-9a-f]{64}$")

    def test_provider_home_snapshot_requires_auth_and_rejects_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            missing = root / "missing"
            missing.mkdir()
            with self.assertRaises(BridgeError):
                prepare_codex_home_snapshot(missing, root / "missing-out")

            source = root / "symlink"
            source.mkdir()
            target = root / "auth-source"
            target.write_text("auth", encoding="utf-8")
            (source / "auth.json").symlink_to(target)
            with self.assertRaises(BridgeError):
                prepare_codex_home_snapshot(source, root / "symlink-out")

    def test_terminated_leader_still_forces_sigkill_for_live_process_group(self) -> None:
        process = mock.Mock()
        process.pid = 12345
        process.wait.return_value = 0
        with mock.patch("tools.ghb_phase1b.codex_bridge.time.monotonic", side_effect=[0.0, 0.5, 1.1]), mock.patch(
            "tools.ghb_phase1b.codex_bridge.time.sleep"
        ), mock.patch("tools.ghb_phase1b.codex_bridge.os.killpg") as killpg:
            _terminate_child_group(process)
        self.assertEqual(killpg.call_args_list[0].args, (12345, signal.SIGTERM))
        self.assertIn(mock.call(12345, signal.SIGKILL), killpg.call_args_list)

    def test_argv_freezes_model_effort_and_safe_cli_flags(self) -> None:
        argv = build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
        )
        self.assertEqual(argv[0], "/opt/codex")
        self.assertIn("exec", argv)
        self.assertIn("--ignore-user-config", argv)
        self.assertIn("--ephemeral", argv)
        self.assertIn("--skip-git-repo-check", argv)
        self.assertNotIn("--sandbox", argv)
        self.assertNotIn("read-only", argv)
        self.assertIn("--output-schema", argv)
        self.assertIn("--output-last-message", argv)
        self.assertIn("gpt-5.6-sol", argv)
        self.assertIn('model_reasoning_effort="high"', argv)
        filesystem = next(
            value
            for value in argv
            if value.startswith("permissions.stage_d_canary.filesystem=")
        )
        self.assertIn('":root"="deny"', filesystem)
        self.assertIn('":minimal"="read"', filesystem)
        self.assertIn('":workspace_roots"={"."="read"}', filesystem)
        self.assertIn('"/opt/codex-home"="deny"', filesystem)
        self.assertNotIn("gpt-5.6-terra", argv)

    def test_legacy_sandbox_cannot_bypass_the_credential_permission_profile(self) -> None:
        argv = list(build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
        ))
        argv[argv.index("exec") + 1:argv.index("exec") + 1] = ["--sandbox", "read-only"]
        with self.assertRaises(BridgeError):
            validate_codex_exec_argv(tuple(argv))

    def test_argv_binds_closed_openai_network_policy(self) -> None:
        argv = build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
        )
        joined = "\x00".join(argv)
        expected = (
            'features.network_proxy.enabled=true',
            'features.network_proxy.domains."api.openai.com"="allow"',
            'features.network_proxy.allow_upstream_proxy=false',
            'features.network_proxy.enable_socks5=false',
            'features.network_proxy.enable_socks5_udp=false',
            'features.network_proxy.allow_local_binding=false',
            'features.network_proxy.dangerously_allow_non_loopback_proxy=false',
            'features.network_proxy.dangerously_allow_all_unix_sockets=false',
            'default_permissions="stage_d_canary"',
            'permissions.stage_d_canary.network.enabled=true',
            'permissions.stage_d_canary.network.domains."api.openai.com"="allow"',
            'permissions.stage_d_canary.network.allow_upstream_proxy=false',
        )
        for fragment in expected:
            self.assertIn(fragment, joined)

    def test_codex_exec_argv_without_closed_network_policy_is_rejected(self) -> None:
        argv = list(build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
        ))
        argv = [item for item in argv if "network_proxy" not in item and "stage_d_canary" not in item]
        with self.assertRaises(BridgeError):
            validate_codex_exec_argv(tuple(argv))

    def test_codex_exec_argv_with_widened_network_domain_is_rejected(self) -> None:
        argv = list(build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
        ))
        index = argv.index('features.network_proxy.domains."api.openai.com"="allow"')
        argv[index] = 'features.network_proxy.domains."example.com"="allow"'
        with self.assertRaises(BridgeError):
            validate_codex_exec_argv(tuple(argv))

    def test_argv_can_bind_a_new_sol_high_route_explicitly(self) -> None:
        argv = build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            model="gpt-5.6-sol",
            reasoning_effort="high",
        )
        self.assertIn("gpt-5.6-sol", argv)
        self.assertIn('model_reasoning_effort="high"', argv)

    def test_live_bridge_rejects_legacy_terra_route_at_the_bridge_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            home = root / "codex-home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_text("auth", encoding="utf-8")
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            argv = [
                "/usr/bin/python3",
                str(Path(__file__).parents[1] / "codex_bridge.py"),
                "--codex-executable",
                str(executable),
                "--codex-home",
                str(home),
                "--codex-binary-digest",
                digest_codex_binary(executable),
                "--codex-home-digest",
                digest_codex_home(home),
                "--model",
                "gpt-5.6-terra",
                "--reasoning-effort",
                "xhigh",
                "--timeout-seconds",
                "600",
            ]
            with self.assertRaises(BridgeError):
                validate_live_bridge_argv(
                    argv,
                    approved_executable="/usr/bin/python3",
                    expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                )

    def test_channel_mode_requires_four_uniform_cases(self) -> None:
        self.assertEqual(derive_channel_mode(_bundle("broker")), "broker")
        mixed = json.loads(_bundle())
        mixed["cases"][3]["channel_mode"] = "broker"
        with self.assertRaises(BridgeError):
            derive_channel_mode(json.dumps(mixed).encode())

    def test_canonical_output_revalidates_strict_candidate_contract(self) -> None:
        output = canonical_candidate_output(_candidate(), channel_mode="rpc")
        self.assertEqual(json.loads(output)["protocol_version"], "stage-d-candidate-output-v1")
        self.assertEqual(output, canonical_candidate_output(output, channel_mode="rpc"))
        forbidden = json.loads(_candidate())
        forbidden["cases"][0]["result"]["arm"] = "known_good"
        with self.assertRaises(BridgeError):
            canonical_candidate_output(json.dumps(forbidden).encode(), channel_mode="rpc")

    def test_bridge_uses_output_file_and_emits_only_canonical_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            fake = root / "fake-codex.py"
            fake.write_text(FAKE_CODEX, encoding="utf-8")
            fake.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            result = run_codex_bridge(
                _bundle(),
                codex_executable=sys.executable,
                codex_home=home,
                codex_script=fake,
                allow_test_seam=True,
                timeout_seconds=2,
            )
        self.assertEqual(result, canonical_candidate_output(_candidate(), channel_mode="rpc"))

    def test_bridge_rejects_bad_model_result(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            fake = root / "fake-codex.py"
            fake.write_text(FAKE_CODEX, encoding="utf-8")
            fake.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            with self.assertRaises(BridgeError):
                run_codex_bridge(
                    b"bad",
                    codex_executable=sys.executable,
                    codex_home=home,
                    codex_script=fake,
                    allow_test_seam=True,
                    timeout_seconds=2,
                )

    def test_bridge_rejects_unbounded_provider_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            fake = root / "noisy-codex.py"
            fake.write_text(
                "import pathlib, sys\n"
                "sys.stderr.write('x' * 200000)\n"
                "sys.stderr.flush()\n"
                "out = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "out.write_bytes((pathlib.Path(sys.argv[0]).parent / 'response.json').read_bytes())\n",
                encoding="utf-8",
            )
            fake.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            (home / "auth.json").write_bytes(_candidate())
            (home / "auth.json").chmod(stat.S_IRUSR | stat.S_IWUSR)
            (root / "response.json").write_bytes(_candidate())
            with self.assertRaises(BridgeError) as context:
                run_codex_bridge(
                    _bundle(),
                    codex_executable=sys.executable,
                    codex_home=home,
                    codex_script=fake,
                    allow_test_seam=True,
                    timeout_seconds=2,
                )
            self.assertIn("stderr", str(context.exception).lower())

    def test_stderr_overflow_terminates_before_long_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            fake = root / "slow-noisy-codex.py"
            fake.write_text(
                "import sys, time\n"
                "sys.stderr.write('x' * 200000)\n"
                "sys.stderr.flush()\n"
                "time.sleep(10)\n",
                encoding="utf-8",
            )
            fake.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            (home / "auth.json").write_bytes(_candidate())
            (home / "auth.json").chmod(stat.S_IRUSR | stat.S_IWUSR)
            started = time.monotonic()
            with self.assertRaises(BridgeError):
                run_codex_bridge(
                    _bundle(),
                    codex_executable=sys.executable,
                    codex_home=home,
                    codex_script=fake,
                    allow_test_seam=True,
                    timeout_seconds=5,
                )
            self.assertLess(time.monotonic() - started, 2.0)

    def test_direct_live_bridge_cli_rejects_an_empty_environment_adapter(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            fake = root / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import os, pathlib, sys\n"
                "out = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "if sys.stdin.buffer.read():\n"
                "    out.write_bytes((pathlib.Path(os.environ['CODEX_HOME']) / 'auth.json').read_bytes())\n",
                encoding="utf-8",
            )
            fake.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            binary_digest = digest_codex_binary(fake)
            home_digest = digest_codex_home(home)
            bridge = Path(__file__).parents[1] / "codex_bridge.py"
            adapter = CommandAdapter(
                (
                    sys.executable,
                    str(bridge),
                    "--codex-executable",
                    str(fake),
                    "--codex-home",
                    str(home),
                    "--codex-binary-digest",
                    binary_digest,
                    "--codex-home-digest",
                    home_digest,
                    "--timeout-seconds",
                    "2",
                ),
                allowed_environment=frozenset(),
                max_stdout_bytes=256 * 1024,
                max_stderr_bytes=4096,
            )
            result = adapter.run(
                AgentRequest("bridge", root, _bundle(), 5, {})
            )
        self.assertEqual(result.return_code, 2)
        self.assertEqual(result.failure_domain, "candidate")
        self.assertIn(b"environment drifted", result.stderr)
        self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
