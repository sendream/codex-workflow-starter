from __future__ import annotations

import json
import hashlib
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.route_readiness import (
    ROUTE_READINESS_CHECKS,
    check_route_readiness,
    parse_historical_route_readiness,
    validate_dormant_e4_route_readiness,
    validate_dormant_e4_route_readiness_runtime,
    validate_e4_route_readiness_v3,
    write_readiness_report,
)
from tools.ghb_phase1b.codex_bridge import (
    _closed_provider_environment,
    digest_codex_binary,
    digest_codex_home,
)
from tools.ghb_phase1b.auth_route import (
    build_historical_e3_auth_route_contract_v1 as build_auth_route_contract,
)
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.materials import validate_materials_draft
from tools.ghb_phase1b.sandbox_runtime import sandbox_available
from tools.ghb_phase1b.generation_contract import E3_SOL_HIGH_GENERATION
from tools.ghb_phase1b.tests.test_materials import _valid_e3_materials


_AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
_SECRET_SENTINEL = "task11-secret-must-never-cross-readiness"


class _BehaviorList(list[str]):
    def __init__(self, values: list[str]) -> None:
        super().__init__(values)
        self.callback_count = 0

    def __iter__(self):
        self.callback_count += 1
        raise RuntimeError("approved argv callback must not run")


class _BehaviorTuple(tuple[str, ...]):
    def __new__(cls, values: list[str]):
        value = super().__new__(cls, values)
        value.callback_count = 0
        return value

    def __iter__(self):
        self.callback_count += 1
        raise RuntimeError("approved argv callback must not run")


class _BehaviorDict(dict[str, object]):
    def __init__(self, value: dict[str, object]) -> None:
        super().__init__(value)
        self.callback_count = 0

    def __iter__(self):
        self.callback_count += 1
        raise RuntimeError("readiness mapping callback must not run")

    def items(self):
        self.callback_count += 1
        raise RuntimeError("readiness mapping callback must not run")


def _readiness_digest(value: dict[str, object]) -> str:
    body = {key: item for key, item in value.items() if key != "digest"}
    payload = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _e4_readiness() -> dict[str, object]:
    checks = {key: True for key in ROUTE_READINESS_CHECKS}
    value: dict[str, object] = {
        "record_type": "stage-d-route-readiness-v3",
        "schema_version": 3,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "auth_metadata_digest": "sha256:" + "1" * 64,
        "auth_route_contract_digest": "sha256:" + "2" * 64,
        "network_policy_digest": "sha256:" + "3" * 64,
        "egress_guard_digest": "sha256:" + "4" * 64,
        "passed": True,
        "checks": checks,
        "failure_code": None,
        "model_call_count": 0,
    }
    value["digest"] = _readiness_digest(value)
    return value


def _historical_e3_readiness() -> dict[str, object]:
    value = _e4_readiness()
    value.pop("schema_version")
    value["record_type"] = "stage-d-route-readiness-v2"
    value["experiment_generation"] = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
    value["digest"] = _readiness_digest(value)
    return value


def _auth_document(*, auth_mode: str = "chatgpt") -> str:
    return json.dumps(
        {
            "OPENAI_API_KEY": None,
            "auth_mode": auth_mode,
            "last_refresh": "2026-08-08T00:00:00Z",
            "tokens": {
                "access_token": _SECRET_SENTINEL,
                "account_id": "task11-account",
                "id_token": "task11-id-token",
                "refresh_token": "task11-refresh-token",
            },
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _argv(
    model: str = "gpt-5.6-sol",
    effort: str = "high",
    *,
    codex_executable: str = "/opt/codex",
    codex_home: str = "/opt/codex-home",
) -> list[str]:
    bridge = str(Path(__file__).parents[1] / "codex_bridge.py")
    try:
        binary_digest = digest_codex_binary(Path(codex_executable))
    except (OSError, ValueError):
        binary_digest = "sha256:" + "a" * 64
    try:
        home_digest = digest_codex_home(Path(codex_home))
    except (OSError, ValueError):
        home_digest = "sha256:" + "b" * 64
    route = build_auth_route_contract(
        provider_id="openai",
        endpoint_contract_digest="sha256:" + "1" * 64,
        auth_metadata={
            "record_type": "stage_d_codex_auth_metadata_v1",
            "auth_contract_id": "codex-cli-0.146.0-chatgpt",
            "auth_mode": "chatgpt",
            "auth_metadata_digest": _AUTH_METADATA_DIGEST,
        },
        provider_home_digest=home_digest,
    )
    return [
        "/usr/bin/python3",
        bridge,
        "--codex-executable",
        codex_executable,
        "--codex-home",
        codex_home,
        "--codex-binary-digest",
        binary_digest,
        "--codex-home-digest",
        home_digest,
        "--model",
        model,
        "--reasoning-effort",
        effort,
        "--timeout-seconds",
        "120",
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


class RouteReadinessTests(unittest.TestCase):
    def test_historical_readiness_builder_ignores_live_and_public_route_aliases(self) -> None:
        from tools.ghb_phase1b import route_readiness as readiness_module

        executable, home, workspace = self._runtime()
        approved_argv = _argv(
            codex_executable=str(executable), codex_home=str(home)
        )
        with mock.patch.object(
            readiness_module,
            "LIVE_SOL_HIGH_GENERATION",
            "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            create=True,
        ), mock.patch.object(
            readiness_module,
            "build_auth_route_contract",
            side_effect=AssertionError("historical readiness called public route builder"),
            create=True,
        ), mock.patch.object(
            readiness_module,
            "validate_auth_route_contract",
            side_effect=AssertionError("historical readiness called public route validator"),
            create=True,
        ), mock.patch(
            "tools.ghb_phase1b.route_readiness.run_credential_boundary_probe"
        ) as probe, mock.patch(
            "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
        ) as provider:
            probe.return_value.passed = True
            result = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
                experiment_generation=E3_SOL_HIGH_GENERATION,
                approved_argv=approved_argv,
                workspace=workspace,
            )
        self.assertTrue(result.passed)
        self.assertEqual(result.model_call_count, 0)
        provider.assert_not_called()

    def test_historical_e3_v2_parser_does_not_follow_a_future_live_alias(self) -> None:
        parser_globals = parse_historical_route_readiness.__globals__
        historical = _historical_e3_readiness()
        with mock.patch.dict(
            parser_globals,
            {
                "LIVE_SOL_HIGH_GENERATION": (
                    "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
                )
            },
        ):
            try:
                parsed = parse_historical_route_readiness(historical)
            except ValueError:
                parsed = None
            self.assertEqual(parsed, historical)
            with self.assertRaises(ValueError):
                parse_historical_route_readiness(_e4_readiness())

    def test_dormant_e4_runtime_readiness_requires_pass_and_exact_route_policy_guard(self) -> None:
        value = _e4_readiness()
        result = validate_dormant_e4_route_readiness_runtime(
            value,
            expected_auth_route_contract_digest=value["auth_route_contract_digest"],
            expected_network_policy_digest=value["network_policy_digest"],
            expected_egress_guard_digest=value["egress_guard_digest"],
        )
        self.assertEqual(result["digest"], value["digest"])
        for field in (
            "auth_route_contract_digest",
            "network_policy_digest",
            "egress_guard_digest",
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_dormant_e4_route_readiness_runtime(
                    value,
                    expected_auth_route_contract_digest=(
                        "sha256:" + "0" * 64
                        if field == "auth_route_contract_digest"
                        else value["auth_route_contract_digest"]
                    ),
                    expected_network_policy_digest=(
                        "sha256:" + "0" * 64
                        if field == "network_policy_digest"
                        else value["network_policy_digest"]
                    ),
                    expected_egress_guard_digest=(
                        "sha256:" + "0" * 64
                        if field == "egress_guard_digest"
                        else value["egress_guard_digest"]
                    ),
                )

    def test_readiness_v2_is_historical_while_dormant_e4_requires_v3(self) -> None:
        e4 = _e4_readiness()
        historical = _historical_e3_readiness()

        self.assertEqual(validate_e4_route_readiness_v3(e4), e4)
        self.assertEqual(parse_historical_route_readiness(historical), historical)
        with self.assertRaises(ValueError):
            validate_dormant_e4_route_readiness(historical)
        with self.assertRaises(ValueError):
            parse_historical_route_readiness(e4)

    def test_readiness_parsers_are_closed_canonical_and_callback_free(self) -> None:
        for validator, baseline in (
            (validate_dormant_e4_route_readiness, _e4_readiness()),
            (parse_historical_route_readiness, _historical_e3_readiness()),
        ):
            with self.subTest(validator=validator.__name__, mutation="extra"):
                candidate = dict(baseline)
                candidate["execution_allowed"] = True
                candidate["digest"] = _readiness_digest(candidate)
                with self.assertRaises(ValueError):
                    validator(candidate)
            with self.subTest(validator=validator.__name__, mutation="digest"):
                candidate = dict(baseline)
                candidate["digest"] = "sha256:" + "0" * 64
                with self.assertRaises(ValueError):
                    validator(candidate)
            hostile = _BehaviorDict(baseline)
            with self.subTest(validator=validator.__name__, mutation="callback"):
                with self.assertRaises(ValueError):
                    validator(hostile)
                self.assertEqual(hostile.callback_count, 0)

    def test_readiness_parsers_accept_producer_failure_and_derive_its_closure(self) -> None:
        executable, home, workspace = self._runtime()
        (home / "auth.json").write_text(
            _auth_document(auth_mode="api_key"), encoding="utf-8"
        )
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(
                codex_executable=str(executable), codex_home=str(home)
            ),
            workspace=workspace,
        )
        report_path = write_readiness_report(workspace / "failed-readiness", result)
        historical = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertFalse(historical["checks"]["auth_metadata"])
        self.assertEqual(historical["failure_code"], "auth_metadata_invalid")
        for field in (
            "auth_metadata_digest",
            "auth_route_contract_digest",
            "network_policy_digest",
            "egress_guard_digest",
        ):
            self.assertIsNone(historical[field])
        self.assertEqual(parse_historical_route_readiness(historical), historical)

        dormant = dict(historical)
        dormant.update(
            {
                "record_type": "stage-d-route-readiness-v3",
                "schema_version": 3,
                "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            }
        )
        dormant["digest"] = _readiness_digest(dormant)
        self.assertEqual(validate_dormant_e4_route_readiness(dormant), dormant)

        for validator, baseline in (
            (parse_historical_route_readiness, historical),
            (validate_dormant_e4_route_readiness, dormant),
        ):
            mutations = {
                "arbitrary_failure_code": ("failure_code", "arbitrary_unregistered_code"),
                "forged_pass": ("passed", True),
                "auth_metadata_digest_without_check": (
                    "auth_metadata_digest",
                    "sha256:" + "a" * 64,
                ),
                "auth_route_digest_without_check": (
                    "auth_route_contract_digest",
                    "sha256:" + "b" * 64,
                ),
                "network_policy_digest_without_check": (
                    "network_policy_digest",
                    "sha256:" + "c" * 64,
                ),
                "egress_guard_digest_without_check": (
                    "egress_guard_digest",
                    "sha256:" + "d" * 64,
                ),
            }
            for label, (field, replacement) in mutations.items():
                with self.subTest(validator=validator.__name__, mutation=label):
                    candidate = dict(baseline)
                    candidate["checks"] = dict(baseline["checks"])
                    candidate[field] = replacement
                    if field == "passed":
                        candidate["failure_code"] = None
                    candidate["digest"] = _readiness_digest(candidate)
                    with self.assertRaises(ValueError):
                        validator(candidate)

    def _runtime(self) -> tuple[Path, Path, Path]:
        root = Path(tempfile.mkdtemp(prefix="ghb-route-readiness-test-"))
        executable = root / "codex"
        executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        home = root / "codex-home"
        home.mkdir()
        auth = home / "auth.json"
        auth.write_text(_auth_document(), encoding="utf-8")
        auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
        workspace = root / "workspace"
        workspace.mkdir()
        return executable, home, workspace

    def test_readiness_rebuilds_auth_route_policy_and_guard_without_model_call(self) -> None:
        executable, home, workspace = self._runtime()
        with mock.patch(
            "tools.ghb_phase1b.route_readiness.run_credential_boundary_probe"
        ) as probe, mock.patch(
            "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
        ) as provider:
            probe.return_value.passed = True
            result = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
                experiment_generation=E3_SOL_HIGH_GENERATION,
                approved_argv=_argv(
                    codex_executable=str(executable), codex_home=str(home)
                ),
                workspace=workspace,
            )
        self.assertTrue(result.passed)
        self.assertEqual(result.model_call_count, 0)
        self.assertEqual(
            {
                "auth_metadata",
                "auth_route",
                "auth_route_cross_layer",
                "network_policy_v2",
                "egress_guard_v2",
            },
            {
                name
                for name, passed in result.checks.items()
                if name
                in {
                    "auth_metadata",
                    "auth_route",
                    "auth_route_cross_layer",
                    "network_policy_v2",
                    "egress_guard_v2",
                }
                and passed
            },
        )
        self.assertEqual(result.auth_metadata_digest, _AUTH_METADATA_DIGEST)
        self.assertRegex(result.auth_route_contract_digest or "", r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(result.network_policy_digest or "", r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(result.egress_guard_digest or "", r"^sha256:[0-9a-f]{64}$")
        self.assertNotIn(_SECRET_SENTINEL, repr(result))
        provider.assert_not_called()

    def test_readiness_rejects_any_symlinked_runtime_ancestor(self) -> None:
        executable, home, workspace = self._runtime()
        root = executable.parent
        alias = root.with_name(root.name + "-alias")
        alias.symlink_to(root, target_is_directory=True)
        cases = (
            (
                "executable",
                alias / executable.name,
                home,
                workspace,
                "executable_missing",
            ),
            (
                "codex_home",
                executable,
                alias / home.name,
                workspace,
                "codex_home_missing",
            ),
            (
                "workspace",
                executable,
                home,
                alias / workspace.name,
                "workspace_missing",
            ),
        )
        for label, selected_executable, selected_home, selected_workspace, code in cases:
            with self.subTest(label=label), mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
            ) as provider:
                result = check_route_readiness(
                    executable=selected_executable,
                    codex_home=selected_home,
                    model="gpt-5.6-sol",
                    reasoning_effort="high",
                    experiment_generation=E3_SOL_HIGH_GENERATION,
                    approved_argv=_argv(
                        codex_executable=str(selected_executable),
                        codex_home=str(selected_home),
                    ),
                    workspace=selected_workspace,
                )
                self.assertFalse(result.passed)
                self.assertEqual(result.failure_code, code)
                self.assertEqual(result.model_call_count, 0)
                provider.assert_not_called()

    def test_readiness_rejects_runtime_identity_replacement(self) -> None:
        executable, home, workspace = self._runtime()
        original_digest = digest_codex_binary(executable)

        def replace_executable(_path: Path) -> str:
            displaced = executable.with_name("codex-old")
            executable.rename(displaced)
            executable.write_text("#!/bin/sh\nexit 9\n", encoding="utf-8")
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            return original_digest

        with mock.patch(
            "tools.ghb_phase1b.route_readiness.digest_codex_binary",
            side_effect=replace_executable,
        ), mock.patch(
            "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
        ) as provider:
            result = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
                experiment_generation=E3_SOL_HIGH_GENERATION,
                approved_argv=_argv(
                    codex_executable=str(executable), codex_home=str(home)
                ),
                workspace=workspace,
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "executable_missing")
        self.assertEqual(result.model_call_count, 0)
        provider.assert_not_called()

    def test_readiness_rejects_home_or_workspace_identity_replacement(self) -> None:
        for target in ("codex_home", "workspace"):
            executable, home, workspace = self._runtime()
            approved = _argv(
                codex_executable=str(executable), codex_home=str(home)
            )
            original_home_digest = digest_codex_home(home)

            def replace_home(_path: Path) -> str:
                displaced = home.with_name("home-old")
                home.rename(displaced)
                home.mkdir()
                auth = home / "auth.json"
                auth.write_text(_auth_document(), encoding="utf-8")
                auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
                return original_home_digest

            def replace_workspace(*_args, **_kwargs):
                displaced = workspace.with_name("workspace-old")
                workspace.rename(displaced)
                workspace.mkdir()
                return ("sandbox",)

            patches = (
                mock.patch(
                    "tools.ghb_phase1b.route_readiness.digest_codex_home",
                    side_effect=replace_home,
                )
                if target == "codex_home"
                else mock.patch(
                    "tools.ghb_phase1b.route_readiness.build_sandbox_argv",
                    side_effect=replace_workspace,
                )
            )
            with self.subTest(target=target), patches, mock.patch(
                "tools.ghb_phase1b.route_readiness.run_credential_boundary_probe"
            ) as probe, mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
            ) as provider:
                probe.return_value.passed = True
                result = check_route_readiness(
                    executable=executable,
                    codex_home=home,
                    model="gpt-5.6-sol",
                    reasoning_effort="high",
                    experiment_generation=E3_SOL_HIGH_GENERATION,
                    approved_argv=approved,
                    workspace=workspace,
                )
                self.assertFalse(result.passed)
                self.assertEqual(
                    result.failure_code,
                    "codex_home_missing" if target == "codex_home" else "workspace_missing",
                )
                self.assertEqual(result.model_call_count, 0)
                provider.assert_not_called()

    def test_behavior_bearing_approved_argv_is_rejected_without_callbacks(self) -> None:
        executable, home, workspace = self._runtime()
        base = _argv(codex_executable=str(executable), codex_home=str(home))
        for hostile in (_BehaviorList(base), _BehaviorTuple(base)):
            with self.subTest(kind=type(hostile).__name__), mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
            ) as provider:
                result = check_route_readiness(
                    executable=executable,
                    codex_home=home,
                    model="gpt-5.6-sol",
                    reasoning_effort="high",
                    experiment_generation=E3_SOL_HIGH_GENERATION,
                    approved_argv=hostile,
                    workspace=workspace,
                )
                self.assertFalse(result.passed)
                self.assertEqual(result.failure_code, "argv_invalid")
                self.assertEqual(hostile.callback_count, 0)
                provider.assert_not_called()

    def test_bounded_home_auth_mode_drift_has_one_closed_failure(self) -> None:
        executable, home, workspace = self._runtime()
        (home / "auth.json").write_text(_auth_document(auth_mode="api_key"), encoding="utf-8")
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "auth_metadata_invalid")
        self.assertEqual(result.model_call_count, 0)
        self.assertNotIn(_SECRET_SENTINEL, repr(result))

    def test_path_enforcement_or_second_host_is_rejected_before_provider(self) -> None:
        executable, home, workspace = self._runtime()
        base = _argv(codex_executable=str(executable), codex_home=str(home))
        for flag, replacement in (
            ("--path-enforced", "true"),
            ("--connect-host", "auth.chatgpt.com"),
        ):
            with self.subTest(flag=flag), mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
            ) as provider:
                argv = list(base)
                argv[argv.index(flag) + 1] = replacement
                result = check_route_readiness(
                    executable=executable,
                    codex_home=home,
                    model="gpt-5.6-sol",
                    reasoning_effort="high",
                    experiment_generation=E3_SOL_HIGH_GENERATION,
                    approved_argv=argv,
                    workspace=workspace,
                )
                self.assertFalse(result.passed)
                self.assertEqual(result.failure_code, "argv_invalid")
                self.assertEqual(result.model_call_count, 0)
                provider.assert_not_called()

    def test_shared_policy_and_guard_mutations_fail_with_closed_codes(self) -> None:
        executable, home, workspace = self._runtime()
        cases = (
            (
                "network_policy_record",
                "network_policy_invalid",
                {
                    "record_type": "stage_d_openai_network_policy_v2",
                    "policy_id": "stage-d-canary-chatgpt-endpoint-only-v2",
                    "auth_route_contract_digest": "sha256:" + "0" * 64,
                },
            ),
            (
                "egress_guard_record",
                "egress_guard_invalid",
                {
                    "record_type": "stage_d_egress_guard_v2",
                    "guard_id": "stage-d-chatgpt-egress-guard-v2",
                    "auth_route_contract_digest": "sha256:" + "0" * 64,
                },
            ),
        )
        for owner, failure_code, mutated in cases:
            with self.subTest(owner=owner), mock.patch(
                f"tools.ghb_phase1b.route_readiness.{owner}", return_value=mutated
            ), mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess.Popen"
            ) as provider:
                result = check_route_readiness(
                    executable=executable,
                    codex_home=home,
                    model="gpt-5.6-sol",
                    reasoning_effort="high",
                    experiment_generation=E3_SOL_HIGH_GENERATION,
                    approved_argv=_argv(
                        codex_executable=str(executable), codex_home=str(home)
                    ),
                    workspace=workspace,
                )
                self.assertFalse(result.passed)
                self.assertEqual(result.failure_code, failure_code)
                self.assertEqual(result.model_call_count, 0)
                provider.assert_not_called()

    def test_provider_home_extra_history_is_rejected_before_readiness_pass(self) -> None:
        executable, home, workspace = self._runtime()
        history = home / "session-history.jsonl"
        history.write_text("must not be mounted", encoding="utf-8")
        history.chmod(stat.S_IRUSR | stat.S_IWUSR)
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "codex_home_shape_invalid")

    @unittest.skipUnless(sandbox_available(), "bubblewrap is required")
    def test_valid_sol_high_route_passes_without_model_call(self) -> None:
        executable, home, workspace = self._runtime()
        with mock.patch(
            "tools.ghb_phase1b.route_readiness.run_credential_boundary_probe"
        ) as probe:
            probe.return_value.passed = True
            result = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
                approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
                workspace=workspace,
            )
        self.assertTrue(result.passed)
        self.assertEqual(result.failure_code, None)
        self.assertEqual(result.model_call_count, 0)
        self.assertTrue(result.checks["sandbox_contract"])
        self.assertTrue(result.checks["configuration"])
        self.assertTrue(result.checks["node_runtime"])
        self.assertTrue(result.checks["credential_boundary"])
        probe.assert_called_once_with(executable)

    def test_missing_runtime_or_invalid_route_fails_closed(self) -> None:
        executable, home, workspace = self._runtime()
        result = check_route_readiness(
            executable=workspace / "missing",
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "executable_missing")
        self.assertEqual(result.model_call_count, 0)
        invalid = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="latest",
            reasoning_effort="xhigh",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(model="latest", effort="xhigh", codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertFalse(invalid.passed)
        self.assertEqual(invalid.failure_code, "route_invalid")
        legacy = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-terra",
            reasoning_effort="xhigh",
            experiment_generation="ghb-stage-d-g10-terra-xhigh-legacy",
            approved_argv=_argv(model="gpt-5.6-terra", effort="xhigh", codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertFalse(legacy.passed)
        self.assertEqual(legacy.failure_code, "generation_invalid")

    def test_credential_boundary_must_be_proven_before_readiness_can_pass(self) -> None:
        executable, home, workspace = self._runtime()
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertIn("credential_boundary", result.checks)
        self.assertFalse(result.checks["credential_boundary"])
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "credential_boundary_unproven")

    def test_argv_route_drift_and_sandbox_unavailability_are_reported(self) -> None:
        executable, home, workspace = self._runtime()
        drift = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(model="gpt-5.6-sol", effort="xhigh", codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        self.assertFalse(drift.passed)
        self.assertEqual(drift.failure_code, "argv_route_mismatch")

    def test_declared_argv_runtime_is_bound_to_readiness_runtime(self) -> None:
        executable, home, workspace = self._runtime()
        other_executable = workspace / "other-codex"
        other_executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        other_executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        other_home = workspace / "other-home"
        other_home.mkdir()
        other_auth = other_home / "auth.json"
        other_auth.write_text("other-auth", encoding="utf-8")
        other_auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(
                codex_executable=str(other_executable),
                codex_home=str(other_home),
            ),
            workspace=workspace,
        )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "argv_runtime_mismatch")

    def test_non_closed_approved_argv_is_rejected(self) -> None:
        executable, home, workspace = self._runtime()
        argv = _argv(codex_executable=str(executable), codex_home=str(home)) + ["--unexpected", "value"]
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
            experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=argv,
            workspace=workspace,
        )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "argv_invalid")

    def test_digest_failure_has_a_closed_failure_code(self) -> None:
        executable, home, workspace = self._runtime()
        with mock.patch(
            "tools.ghb_phase1b.route_readiness.digest_codex_binary",
            side_effect=OSError("unavailable"),
        ):
            result = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
                experiment_generation=E3_SOL_HIGH_GENERATION,
                approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
                workspace=workspace,
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "binary_digest_unavailable")

    def test_report_is_canonical_and_dedicated(self) -> None:
        executable, home, workspace = self._runtime()
        result = check_route_readiness(
            executable=executable,
            codex_home=home,
            model="gpt-5.6-sol",
            reasoning_effort="high",
                experiment_generation=E3_SOL_HIGH_GENERATION,
            approved_argv=_argv(codex_executable=str(executable), codex_home=str(home)),
            workspace=workspace,
        )
        report_path = write_readiness_report(workspace / "readiness", result)
        value = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(value["record_type"], "stage-d-route-readiness-v2")
        self.assertEqual(value["model_call_count"], 0)
        self.assertNotIn(_SECRET_SENTINEL, json.dumps(value, sort_keys=True))
        self.assertFalse((workspace / "screen").exists())

    def test_real_secret_marker_is_absent_from_every_serialized_runtime_candidate(self) -> None:
        executable, home, workspace = self._runtime()
        argv = _argv(codex_executable=str(executable), codex_home=str(home))
        provider_popen = mock.Mock(
            name="marker_bridge_popen",
            side_effect=AssertionError("marker projection must not start the Provider"),
        )
        bridge_subprocess = mock.Mock(wraps=subprocess)
        bridge_subprocess.Popen = provider_popen
        self.assertIn(
            _SECRET_SENTINEL,
            (home / "auth.json").read_text(encoding="utf-8"),
        )
        with mock.patch.dict(
            os.environ,
            {"TASK11_HOST_SECRET": _SECRET_SENTINEL},
            clear=False,
        ), mock.patch(
            "tools.ghb_phase1b.route_readiness.run_credential_boundary_probe"
        ) as probe, mock.patch(
            "tools.ghb_phase1b.materials._stage_d_source_digest_at_commit",
            return_value=stage_d_source_digest(Path.cwd()),
        ), mock.patch(
            "tools.ghb_phase1b.codex_bridge.subprocess", bridge_subprocess
        ):
            probe.return_value.passed = True
            readiness = check_route_readiness(
                executable=executable,
                codex_home=home,
                model="gpt-5.6-sol",
                reasoning_effort="high",
                experiment_generation=E3_SOL_HIGH_GENERATION,
                approved_argv=argv,
                workspace=workspace,
            )
            materials = validate_materials_draft(_valid_e3_materials())
            environment = _closed_provider_environment(
                executable=executable,
                codex_home=home,
                require_live_proxy=False,
            )
            report_path = write_readiness_report(workspace / "marker-report", readiness)

        candidates = {
            "candidate_argv": argv,
            "candidate_environment": environment,
            "materials": materials,
            "report": json.loads(report_path.read_text(encoding="utf-8")),
        }
        for label, candidate in candidates.items():
            with self.subTest(label=label):
                serialized = json.dumps(
                    candidate,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                self.assertNotIn(_SECRET_SENTINEL, serialized)
                self.assertNotIn("TASK11_HOST_SECRET", serialized)
        provider_popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
