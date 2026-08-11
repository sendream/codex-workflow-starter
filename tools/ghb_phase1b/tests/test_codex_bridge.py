from __future__ import annotations

import io
import hashlib
import json
import os
import signal
import shutil
import stat
import subprocess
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
    main as bridge_main,
    prepare_codex_home_snapshot,
    run_codex_bridge,
    _terminate_child_group,
    validate_live_bridge_argv,
    validate_codex_exec_argv,
    validate_e4_bridge_candidate_v3,
)
from tools.ghb_phase1b.auth_route import (
    auth_route_contract_digest,
    build_historical_e3_auth_route_contract_v1,
)
from tools.ghb_phase1b.diagnostic_envelope import parse_bridge_failure_stderr
from tools.ghb_phase1b.failure_taxonomy import FailureEvidence


_AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
_ENDPOINT_DIGEST = "sha256:" + "1" * 64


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


def _route_contract(provider_home_digest: str) -> dict[str, object]:
    return build_historical_e3_auth_route_contract_v1(
        provider_id="openai",
        endpoint_contract_digest=_ENDPOINT_DIGEST,
        auth_metadata={
            "record_type": "stage_d_codex_auth_metadata_v1",
            "auth_contract_id": "codex-cli-0.146.0-chatgpt",
            "auth_mode": "chatgpt",
            "auth_metadata_digest": _AUTH_METADATA_DIGEST,
        },
        provider_home_digest=provider_home_digest,
    )


def _live_bridge_argv(
    *, codex_executable: str, codex_home: str, provider_home_digest: str
) -> list[str]:
    route = _route_contract(provider_home_digest)
    return [
        sys.executable,
        str(Path(__file__).parents[1] / "codex_bridge.py"),
        "--codex-executable",
        codex_executable,
        "--codex-home",
        codex_home,
        "--codex-binary-digest",
        digest_codex_binary(Path(codex_executable)),
        "--codex-home-digest",
        provider_home_digest,
        "--timeout-seconds",
        "120",
        "--model",
        "gpt-5.6-sol",
        "--reasoning-effort",
        "high",
        "--experiment-generation",
        str(route["experiment_generation"]),
        "--provider-id",
        str(route["provider_id"]),
        "--endpoint-contract-digest",
        str(route["endpoint_contract_digest"]),
        "--auth-mode",
        str(route["auth_mode"]),
        "--auth-metadata-digest",
        str(route["auth_metadata_digest"]),
        "--provider-home-digest",
        str(route["provider_home_digest"]),
        "--connect-host",
        str(route["connect_host"]),
        "--connect-port",
        str(route["connect_port"]),
        "--sni-host",
        str(route["sni_host"]),
        "--path-observation",
        str(route["path_observation"]),
        "--path-enforced",
        "false",
        "--credential-material",
        str(route["credential_material"]),
        "--auth-route-contract-digest",
        str(route["self_digest"]),
    ]


def _bridge_route_kwargs(codex_home: Path) -> dict[str, object]:
    return {
        "route_contract": _route_contract(digest_codex_home(codex_home)),
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
    }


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
    def test_live_bridge_rebuild_uses_exact_historical_builder_not_public_alias(self) -> None:
        from tools.ghb_phase1b import codex_bridge as bridge_module

        argv, _ = self._closed_live_argv()
        with mock.patch.object(
            bridge_module,
            "build_auth_route_contract",
            side_effect=AssertionError(
                "production live bridge called mutable public route builder"
            ),
            create=True,
        ) as public_builder, mock.patch.object(
            bridge_module,
            "build_historical_e3_auth_route_contract_v1",
            wraps=build_historical_e3_auth_route_contract_v1,
        ) as historical_builder:
            runtime = bridge_module.validate_live_bridge_argv(
                argv,
                approved_executable=str(argv[0]),
                expected_entrypoint=Path(argv[1]),
            )

        self.assertEqual(
            runtime.experiment_generation,
            "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        )
        public_builder.assert_not_called()
        self.assertEqual(historical_builder.call_count, 1)

    def test_e4_bridge_candidate_is_validation_only(self) -> None:
        route = _route_contract("sha256:" + "2" * 64)
        route.update(
            record_type="stage_d_auth_egress_route_contract_v2",
            contract_id="stage-d-chatgpt-route-v2",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        )
        route["self_digest"] = auth_route_contract_digest(route)
        self.assertEqual(
            validate_e4_bridge_candidate_v3(auth_route_contract=route),
            {"experiment_generation": route["experiment_generation"], "execution_locked": True},
        )

    def _closed_live_argv(self) -> tuple[list[str], Path]:
        root = Path(tempfile.mkdtemp(prefix="ghb-live-bridge-argv-test-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        executable = root / "codex"
        executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        home = root / "codex-home"
        home.mkdir()
        auth = home / "auth.json"
        auth.write_text("auth", encoding="utf-8")
        auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
        home_digest = digest_codex_home(home)
        return (
            _live_bridge_argv(
                codex_executable=str(executable),
                codex_home=str(home),
                provider_home_digest=home_digest,
            ),
            root,
        )

    def test_live_bridge_argv_reconstructs_the_complete_e3_route(self) -> None:
        argv, _ = self._closed_live_argv()

        runtime = validate_live_bridge_argv(
            argv,
            approved_executable=sys.executable,
            expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
        )

        self.assertEqual(runtime.experiment_generation, "ghb-stage-d-g10-gpt-5p6-sol-high-e3")
        self.assertEqual(runtime.provider_id, "openai")
        self.assertEqual(runtime.connect_host, "chatgpt.com")
        self.assertEqual(runtime.connect_port, 443)
        self.assertEqual(runtime.sni_host, "chatgpt.com")
        self.assertEqual(runtime.path_observation, "/backend-api")
        self.assertIs(runtime.path_enforced, False)
        self.assertEqual(runtime.credential_material, "excluded")
        self.assertEqual(runtime.timeout_seconds, 120.0)

    def test_main_rejects_explicit_argv_subclasses_before_copy_or_spawn(self) -> None:
        class _BehaviorList(list[str]):
            marker = "attacker-main-list-callback-must-not-leak"

            def __init__(self, values: list[str]) -> None:
                super().__init__(values)
                self.callback_count = 0

            def __iter__(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__iter__()

            def __len__(self) -> int:
                self.callback_count += 1
                return super().__len__()

            def __getitem__(self, key):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__getitem__(key)

        class _BehaviorTuple(tuple[str, ...]):
            marker = "attacker-main-tuple-callback-must-not-leak"

            def __new__(cls, values: tuple[str, ...]):  # type: ignore[no-untyped-def]
                result = super().__new__(cls, values)
                result.callback_count = 0
                return result

            def __iter__(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__iter__()

            def __len__(self) -> int:
                self.callback_count += 1
                return super().__len__()

            def __getitem__(self, key):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__getitem__(key)

        class _BehaviorString(str):
            marker = "attacker-main-scalar-callback-must-not-leak"

            def __new__(cls, value: str):  # type: ignore[no-untyped-def]
                result = super().__new__(cls, value)
                result.callback_count = 0
                return result

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

            __hash__ = str.__hash__

        list_scalar = _BehaviorString("--model")
        tuple_scalar = _BehaviorString("--model")
        hostile_list = _BehaviorList(["--model", "gpt-5.6-sol"])
        hostile_tuple = _BehaviorTuple(("--model", "gpt-5.6-sol"))
        attacks = (
            ("list-subclass", hostile_list, hostile_list),
            ("tuple-subclass", hostile_tuple, hostile_tuple),
            ("list-scalar-subclass", [list_scalar, "gpt-5.6-sol"], list_scalar),
            ("tuple-scalar-subclass", (tuple_scalar, "gpt-5.6-sol"), tuple_scalar),
        )
        for name, explicit_argv, hostile in attacks:
            with self.subTest(attack=name):
                stderr = mock.Mock(buffer=io.BytesIO())
                with mock.patch("sys.stderr", stderr), mock.patch(
                    "tools.ghb_phase1b.codex_bridge.subprocess.Popen",
                    side_effect=BridgeError("unexpected spawn"),
                ) as popen:
                    return_code = bridge_main(explicit_argv)
                self.assertEqual(return_code, 2)
                self.assertEqual(hostile.callback_count, 0)
                diagnostic = parse_bridge_failure_stderr(stderr.buffer.getvalue())
                self.assertEqual(
                    (diagnostic["stage"], diagnostic["code"], diagnostic["retryable"]),
                    ("launch", "process_launch_failed", False),
                )
                self.assertIsNone(diagnostic["codex_process_return_code"])
                self.assertEqual(diagnostic["codex_stderr_byte_count"], 0)
                self.assertNotIn(hostile.marker.encode(), stderr.buffer.getvalue())
                popen.assert_not_called()

    def test_main_emits_only_v2_for_structured_child_failure_without_raw_text(self) -> None:
        argv, _ = self._closed_live_argv()
        raw_stderr = b"provider secret=DO_NOT_LEAK"
        evidence = FailureEvidence(
            "provider",
            "provider_rate_limited",
            True,
            17,
            len(raw_stderr),
            "sha256:" + hashlib.sha256(raw_stderr).hexdigest(),
        )
        stderr = mock.Mock(buffer=io.BytesIO())
        stdin = mock.Mock(buffer=io.BytesIO(_bundle()))
        stdout = mock.Mock(buffer=io.BytesIO())
        with mock.patch("sys.stderr", stderr), mock.patch("sys.stdin", stdin), mock.patch(
            "sys.stdout", stdout
        ), mock.patch(
            "tools.ghb_phase1b.codex_bridge.run_codex_bridge",
            side_effect=BridgeError("secret=DO_NOT_LEAK", evidence=evidence),
        ):
            return_code = bridge_main(argv[2:])
        self.assertEqual(return_code, 2)
        diagnostic = parse_bridge_failure_stderr(stderr.buffer.getvalue())
        self.assertEqual(diagnostic["codex_process_return_code"], 17)
        self.assertEqual(diagnostic["codex_stderr_byte_count"], len(raw_stderr))
        self.assertNotIn(b"DO_NOT_LEAK", stderr.buffer.getvalue())
        self.assertEqual(stdout.buffer.getvalue(), b"")

    def test_live_e3_argv_accepts_only_the_exact_120_second_timeout_before_spawn(self) -> None:
        for timeout in ("600", "119", "121", "900"):
            argv, _ = self._closed_live_argv()
            argv[argv.index("--timeout-seconds") + 1] = timeout
            with self.subTest(timeout=timeout), mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
            ) as popen, self.assertRaisesRegex(
                BridgeError, "^live bridge timeout must be exactly 120 seconds$"
            ):
                validate_live_bridge_argv(
                    argv,
                    approved_executable=sys.executable,
                    expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                )
            popen.assert_not_called()

    def test_live_run_rejects_non_120_timeouts_at_the_last_pre_spawn_gate(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            for timeout in (600, 119, 121, 900):
                with self.subTest(timeout=timeout), mock.patch(
                    "tools.ghb_phase1b.codex_bridge.subprocess.Popen",
                    side_effect=BridgeError("unexpected spawn"),
                ) as popen, self.assertRaisesRegex(
                    BridgeError, "^live bridge timeout must be exactly 120 seconds$"
                ):
                    run_codex_bridge(
                        _bundle(),
                        codex_executable=sys.executable,
                        codex_home=home,
                        route_contract=_route_contract(digest_codex_home(home)),
                        model="gpt-5.6-sol",
                        reasoning_effort="high",
                        timeout_seconds=timeout,
                    )
                popen.assert_not_called()

    def test_behavior_bearing_argv_sequence_is_rejected_without_callbacks(self) -> None:
        class _BehaviorSequence(list[str]):
            def __init__(self, values: list[str]) -> None:
                super().__init__(values)
                self.callback_count = 0

            def __len__(self) -> int:
                self.callback_count += 1
                return super().__len__()

            def __iter__(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__iter__()

            def __getitem__(self, index):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__getitem__(index)

        argv, _ = self._closed_live_argv()
        hostile = _BehaviorSequence(argv)
        with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
            with self.assertRaisesRegex(
                BridgeError, "^live bridge argv must be an exact list or tuple$"
            ):
                validate_live_bridge_argv(
                    hostile,
                    approved_executable=sys.executable,
                    expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                )
        self.assertEqual(hostile.callback_count, 0)
        popen.assert_not_called()

    def test_live_bridge_argv_rejects_behavior_bearing_scalar_subclasses_before_spawn(self) -> None:
        class _BehaviorString(str):
            pass

        argv, _ = self._closed_live_argv()
        argv[argv.index("--connect-host") + 1] = _BehaviorString("chatgpt.com")
        with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
            with self.assertRaises(BridgeError):
                validate_live_bridge_argv(
                    argv,
                    approved_executable=sys.executable,
                    expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                )
        popen.assert_not_called()

    def test_every_required_e3_route_flag_rejects_missing_duplicate_and_changed_values_before_spawn(self) -> None:
        route_mutations = {
            "--experiment-generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
            "--provider-id": "other-provider",
            "--endpoint-contract-digest": "sha256:" + "2" * 64,
            "--auth-mode": "api_key",
            "--auth-metadata-digest": "sha256:" + "3" * 64,
            "--provider-home-digest": "sha256:" + "4" * 64,
            "--connect-host": "api.openai.com",
            "--connect-port": "8443",
            "--sni-host": "api.openai.com",
            "--path-observation": "/v1/responses",
            "--path-enforced": "true",
            "--credential-material": "included",
            "--auth-route-contract-digest": "sha256:" + "5" * 64,
        }
        for flag, changed_value in route_mutations.items():
            for mutation in ("missing", "duplicate", "changed"):
                with self.subTest(flag=flag, mutation=mutation):
                    argv, _ = self._closed_live_argv()
                    index = argv.index(flag)
                    if mutation == "missing":
                        del argv[index:index + 2]
                    elif mutation == "duplicate":
                        argv[index:index] = [flag, argv[index + 1]]
                    else:
                        argv[index + 1] = changed_value
                    with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
                        with self.assertRaises(BridgeError):
                            validate_live_bridge_argv(
                                argv,
                                approved_executable=sys.executable,
                                expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                            )
                    popen.assert_not_called()

    def test_explicit_e3_route_drift_cases_fail_before_spawn(self) -> None:
        cases = (
            ("short-generation", "--experiment-generation", "e3"),
            ("path-enforced", "--path-enforced", "true"),
            ("api-connect-host", "--connect-host", "api.openai.com"),
            ("api-sni-host", "--sni-host", "api.openai.com"),
            ("historical-e2", "--experiment-generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e2"),
        )
        for name, flag, value in cases:
            with self.subTest(name=name):
                argv, _ = self._closed_live_argv()
                argv[argv.index(flag) + 1] = value
                with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
                    with self.assertRaises(BridgeError):
                        validate_live_bridge_argv(
                            argv,
                            approved_executable=sys.executable,
                            expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                        )
                popen.assert_not_called()

    def test_extra_live_bridge_flag_fails_before_spawn(self) -> None:
        argv, _ = self._closed_live_argv()
        argv.extend(("--unexpected", "value"))
        with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
            with self.assertRaises(BridgeError):
                validate_live_bridge_argv(
                    argv,
                    approved_executable=sys.executable,
                    expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                )
        popen.assert_not_called()

    def test_historical_e2_bridge_argv_shape_fails_before_spawn(self) -> None:
        argv, _ = self._closed_live_argv()
        historical_argv = argv[:16]
        with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
            with self.assertRaises(BridgeError):
                validate_live_bridge_argv(
                    historical_argv,
                    approved_executable=sys.executable,
                    expected_entrypoint=Path(__file__).parents[1] / "codex_bridge.py",
                )
        popen.assert_not_called()

    def test_run_rejects_auth_route_drift_before_spawn(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            route = _route_contract(digest_codex_home(home))
            route["connect_host"] = "api.openai.com"
            route["self_digest"] = auth_route_contract_digest(route)
            with mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen",
                side_effect=BridgeError("unexpected spawn"),
            ) as popen:
                with self.assertRaises(BridgeError):
                    run_codex_bridge(
                        _bundle(),
                        codex_executable=str(executable),
                        codex_home=home,
                        route_contract=route,
                        codex_binary_digest=digest_codex_binary(executable),
                        codex_home_digest=digest_codex_home(home),
                        model="gpt-5.6-sol",
                        reasoning_effort="high",
                        timeout_seconds=2,
                    )
            popen.assert_not_called()

    def test_run_rejects_behavior_bearing_route_mapping_without_callbacks_or_leakage(self) -> None:
        class _BehaviorMapping(dict[str, object]):
            marker = "attacker-route-callback-must-not-run"

            def __init__(self, value: dict[str, object]) -> None:
                super().__init__(value)
                self.callback_count = 0

            def __iter__(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__iter__()

            def __getitem__(self, key):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__getitem__(key)

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            fake = root / "fake-codex.py"
            fake.write_text(FAKE_CODEX, encoding="utf-8")
            hostile = _BehaviorMapping(_route_contract(digest_codex_home(home)))
            with mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen",
                side_effect=BridgeError("unexpected spawn"),
            ) as popen:
                with self.assertRaises(BridgeError) as captured:
                    run_codex_bridge(
                        _bundle(),
                        codex_executable=sys.executable,
                        codex_home=home,
                        route_contract=hostile,
                        codex_script=fake,
                        allow_test_seam=True,
                        model="gpt-5.6-sol",
                        reasoning_effort="high",
                        timeout_seconds=2,
                    )
            self.assertEqual(str(captured.exception), "live bridge Route input is invalid")
            self.assertNotIn(_BehaviorMapping.marker, str(captured.exception))
            self.assertEqual(hostile.callback_count, 0)
            popen.assert_not_called()

    def test_run_rejects_behavior_bearing_route_scalar_without_callbacks_or_leakage(self) -> None:
        class _BehaviorString(str):
            marker = "attacker-route-scalar-callback-must-not-run"

            def __new__(cls, value: str):  # type: ignore[no-untyped-def]
                result = super().__new__(cls, value)
                result.callback_count = 0
                return result

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

            __hash__ = str.__hash__

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            fake = root / "fake-codex.py"
            fake.write_text(FAKE_CODEX, encoding="utf-8")
            route = _route_contract(digest_codex_home(home))
            hostile = _BehaviorString("openai")
            route["provider_id"] = hostile
            with mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen",
                side_effect=BridgeError("unexpected spawn"),
            ) as popen:
                with self.assertRaises(BridgeError) as captured:
                    run_codex_bridge(
                        _bundle(),
                        codex_executable=sys.executable,
                        codex_home=home,
                        route_contract=route,
                        codex_script=fake,
                        allow_test_seam=True,
                        model="gpt-5.6-sol",
                        reasoning_effort="high",
                        timeout_seconds=2,
                    )
            self.assertEqual(str(captured.exception), "live bridge Route input is invalid")
            self.assertNotIn(_BehaviorString.marker, str(captured.exception))
            self.assertEqual(hostile.callback_count, 0)
            popen.assert_not_called()

    def test_run_rejects_behavior_bearing_direct_route_scalars_at_the_last_pre_spawn_gate(self) -> None:
        class _BehaviorString(str):
            marker = "attacker-model-callback-must-not-run"

            def __new__(cls, value: str):  # type: ignore[no-untyped-def]
                result = super().__new__(cls, value)
                result.callback_count = 0
                return result

            def lower(self) -> str:
                self.callback_count += 1
                return super().lower()

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

            __hash__ = str.__hash__

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            fake = root / "fake-codex.py"
            fake.write_text(FAKE_CODEX, encoding="utf-8")
            attacks = (
                ("codex_executable", _BehaviorString(sys.executable)),
                ("model", _BehaviorString("gpt-5.6-sol")),
                ("reasoning_effort", _BehaviorString("high")),
            )
            for field, hostile in attacks:
                with self.subTest(field=field):
                    kwargs = {
                        "codex_executable": sys.executable,
                        "codex_home": home,
                        "route_contract": _route_contract(digest_codex_home(home)),
                        "codex_script": fake,
                        "allow_test_seam": True,
                        "model": "gpt-5.6-sol",
                        "reasoning_effort": "high",
                        "timeout_seconds": 2,
                    }
                    kwargs[field] = hostile
                    with mock.patch(
                        "tools.ghb_phase1b.codex_bridge.subprocess.Popen",
                        side_effect=BridgeError("unexpected spawn"),
                    ) as popen:
                        with self.assertRaisesRegex(
                            BridgeError, "^live bridge direct scalar inputs are invalid$"
                        ):
                            run_codex_bridge(_bundle(), **kwargs)
                    self.assertEqual(hostile.callback_count, 0)
                    popen.assert_not_called()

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
                    timeout_seconds=120,
                    **_bridge_route_kwargs(home),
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
                        timeout_seconds=120,
                        **_bridge_route_kwargs(home),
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
        route = _route_contract("sha256:" + "2" * 64)
        argv = build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            auth_route_contract=route,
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
        route = _route_contract("sha256:" + "2" * 64)
        argv = list(build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            auth_route_contract=route,
        ))
        argv[argv.index("exec") + 1:argv.index("exec") + 1] = ["--sandbox", "read-only"]
        with self.assertRaises(BridgeError):
            validate_codex_exec_argv(tuple(argv), auth_route_contract=route)

    def test_argv_binds_closed_chatgpt_network_policy(self) -> None:
        route = _route_contract("sha256:" + "2" * 64)
        argv = build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            auth_route_contract=route,
        )
        joined = "\x00".join(argv)
        expected = (
            'features.network_proxy.enabled=true',
            'features.network_proxy.domains."chatgpt.com"="allow"',
            'features.network_proxy.allow_upstream_proxy=false',
            'features.network_proxy.enable_socks5=false',
            'features.network_proxy.enable_socks5_udp=false',
            'features.network_proxy.allow_local_binding=false',
            'features.network_proxy.dangerously_allow_non_loopback_proxy=false',
            'features.network_proxy.dangerously_allow_all_unix_sockets=false',
            'default_permissions="stage_d_canary"',
            'permissions.stage_d_canary.network.enabled=true',
            'permissions.stage_d_canary.network.domains."chatgpt.com"="allow"',
            'permissions.stage_d_canary.network.allow_upstream_proxy=false',
        )
        for fragment in expected:
            self.assertIn(fragment, joined)

    def test_codex_exec_argv_without_closed_network_policy_is_rejected(self) -> None:
        route = _route_contract("sha256:" + "2" * 64)
        argv = list(build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            auth_route_contract=route,
        ))
        argv = [item for item in argv if "network_proxy" not in item and "stage_d_canary" not in item]
        with self.assertRaises(BridgeError):
            validate_codex_exec_argv(tuple(argv), auth_route_contract=route)

    def test_codex_exec_argv_with_widened_network_domain_is_rejected(self) -> None:
        route = _route_contract("sha256:" + "2" * 64)
        argv = list(build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            auth_route_contract=route,
        ))
        index = argv.index('features.network_proxy.domains."chatgpt.com"="allow"')
        argv[index] = 'features.network_proxy.domains."example.com"="allow"'
        with self.assertRaises(BridgeError):
            validate_codex_exec_argv(tuple(argv), auth_route_contract=route)

    def test_codex_argv_rejects_missing_or_drifted_auth_route(self) -> None:
        route = _route_contract("sha256:" + "2" * 64)
        with self.assertRaises(TypeError):
            build_codex_argv(
                codex_executable="/opt/codex",
                codex_home="/opt/codex-home",
                schema_path="/tmp/schema.json",
                output_path="/tmp/result.json",
            )
        drifted = dict(route)
        drifted["self_digest"] = "sha256:" + "0" * 64
        with self.assertRaises(BridgeError):
            build_codex_argv(
                codex_executable="/opt/codex",
                codex_home="/opt/codex-home",
                schema_path="/tmp/schema.json",
                output_path="/tmp/result.json",
                auth_route_contract=drifted,
            )

    def test_argv_can_bind_a_new_sol_high_route_explicitly(self) -> None:
        argv = build_codex_argv(
            codex_executable="/opt/codex",
            codex_home="/opt/codex-home",
            schema_path="/tmp/schema.json",
            output_path="/tmp/result.json",
            model="gpt-5.6-sol",
            reasoning_effort="high",
            auth_route_contract=_route_contract("sha256:" + "2" * 64),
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
                **_bridge_route_kwargs(home),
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
            auth = home / "auth.json"
            auth.write_bytes(_candidate())
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            with self.assertRaises(BridgeError):
                run_codex_bridge(
                    b"bad",
                    codex_executable=sys.executable,
                    codex_home=home,
                    codex_script=fake,
                    allow_test_seam=True,
                    timeout_seconds=2,
                    **_bridge_route_kwargs(home),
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
                    **_bridge_route_kwargs(home),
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
            with self.assertRaises(BridgeError) as captured:
                run_codex_bridge(
                    _bundle(),
                    codex_executable=sys.executable,
                    codex_home=home,
                    codex_script=fake,
                    allow_test_seam=True,
                    timeout_seconds=5,
                    **_bridge_route_kwargs(home),
                )
            self.assertLess(time.monotonic() - started, 2.0)
            self.assertIsNotNone(captured.exception.evidence)
            self.assertIs(type(captured.exception.evidence.return_code), int)

    def test_timeout_preserves_child_status_observed_during_termination(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            fake = root / "sleeping-codex.py"
            fake.write_text(
                "import time\n"
                "time.sleep(10)\n",
                encoding="utf-8",
            )
            fake.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            (home / "auth.json").write_bytes(_candidate())
            (home / "auth.json").chmod(stat.S_IRUSR | stat.S_IWUSR)
            with self.assertRaises(BridgeError) as captured:
                run_codex_bridge(
                    _bundle(),
                    codex_executable=sys.executable,
                    codex_home=home,
                    codex_script=fake,
                    allow_test_seam=True,
                    timeout_seconds=0.05,
                    **_bridge_route_kwargs(home),
                )
        evidence = captured.exception.evidence
        self.assertIsNotNone(evidence)
        self.assertEqual((evidence.stage, evidence.code), ("protocol", "timeout"))
        self.assertIs(type(evidence.return_code), int)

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
            home_digest = digest_codex_home(home)
            live_argv = _live_bridge_argv(
                codex_executable=str(fake),
                codex_home=str(home),
                provider_home_digest=home_digest,
            )
            result = subprocess.run(
                live_argv,
                input=_bundle(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={},
                check=False,
                timeout=5,
            )
        self.assertEqual(result.returncode, 2)
        diagnostic = parse_bridge_failure_stderr(result.stderr)
        self.assertEqual(
            (diagnostic["stage"], diagnostic["code"], diagnostic["retryable"]),
            ("launch", "process_launch_failed", False),
        )
        self.assertIsNone(diagnostic["codex_process_return_code"])
        self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
