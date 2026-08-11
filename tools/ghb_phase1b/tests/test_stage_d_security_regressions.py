from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import MappingProxyType
from unittest import mock

from tools.ghb_phase1b.authorization import (
    AuthorizationError,
    authorization_scope_digest,
    validate_historical_e3_authorization_packet_v1,
)
from tools.ghb_phase1b.codex_bridge import BridgeError, validate_live_bridge_argv
from tools.ghb_phase1b.codex_bridge import digest_codex_home
from tools.ghb_phase1b.auth_metadata import read_auth_metadata
from tools.ghb_phase1b.auth_route import build_historical_e3_auth_route_contract_v1
from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentContract,
    verify_authority_deployment_evidence,
)
from tools.ghb_phase1b.manifest import (
    ManifestError,
    canonical_runtime_artifact_digest,
    validate_historical_e3_manifest_v1,
    validate_runtime_artifacts,
)
from tools.ghb_phase1b.generation_contract import SUCCESSOR_SOL_HIGH_GENERATION
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.generation_termination import (
    validate_generation_termination_record,
)
from tools.ghb_phase1b.live_boundary import (
    LiveBoundaryError,
    LiveRunPermit,
    consume_live_permit,
    validate_historical_e3_live_boundary_v1,
    _PERMIT_SEAL,
    _canonical_digest,
)
from tools.ghb_phase1b.coordinator import run_authorized_screen
from tools.ghb_phase1b.sandbox_runtime import ReadScopeProbeResult
from tools.ghb_phase1b.materials import MaterialsError, validate_materials_draft
from tools.ghb_phase1b.network_policy import (
    NetworkPolicyError,
    network_policy_digest,
    network_policy_record,
    validate_network_policy_record,
)
from tools.ghb_phase1b.egress_guard import (
    EgressGuardError,
    egress_guard_digest,
    egress_guard_record,
    validate_egress_guard_record,
)
from tools.ghb_phase1b.egress_receipt import (
    EgressAttemptBinding,
    EgressReceiptError,
    validate_egress_receipt_v2,
)
from tools.ghb_phase1b.external_execution_lock import ExternalExecutionLockError
from tools.ghb_phase1b.transport_canary import (
    validate_historical_canary_evidence,
    validate_historical_persisted_transport_canary_report,
    validate_persisted_transport_canary_report,
)
from tools.ghb_phase1b.tests.test_authorization_packet import _packet
from tools.ghb_phase1b.tests.test_live_boundary import (
    _digest,
    _frozen,
    _authority_bundle,
    _manifest,
    _packet as _live_packet,
    _review,
    _runtime_commit,
    _runtime_artifacts,
)
from tools.ghb_phase1b.tests.test_materials import _valid_e3_materials
from tools.ghb_phase1b.tests.test_egress_receipt_v2 import (
    _binding as _receipt_binding,
    _limits as _receipt_limits,
    _receipt as _receipt_v2,
)


class _ModelInvocationCounter:
    def __init__(self) -> None:
        self.count = 0

    def __call__(self, *_args: object, **_kwargs: object) -> bytes:
        self.count += 1
        raise AssertionError("model invocation boundary must remain unreachable")


class StageDSecurityRegressionTests(unittest.TestCase):
    def test_e4_permit_work_leaves_live_generation_on_e3(self) -> None:
        from tools.ghb_phase1b import generation_contract

        self.assertEqual(
            generation_contract.LIVE_SOL_HIGH_GENERATION,
            generation_contract.E3_SOL_HIGH_GENERATION,
        )
        self.assertNotEqual(
            generation_contract.LIVE_SOL_HIGH_GENERATION,
            generation_contract.E4_SOL_HIGH_GENERATION,
        )

    def test_single_layer_mutations_fail_at_real_runtime_admission_with_closed_codes(self) -> None:
        def mutate_manifest(value: dict[str, object]) -> None:
            value["manifest"]["record_type"] = "stage_d_manifest_wrong"

        def mutate_authorization(value: dict[str, object]) -> None:
            packet = value["authorization_packet"]
            packet["user_authorized"] = False
            packet["authorization_scope_digest"] = authorization_scope_digest(packet)

        def mutate_boundary(value: dict[str, object]) -> None:
            value["adapter_argv"] = tuple(value["adapter_argv"]) + ("--extra",)

        def mutate_bridge_route(value: dict[str, object]) -> None:
            packet = value["authorization_packet"]
            argv = packet["approved_argv"]
            argv[1] = "/tmp/task11-drift/tools/ghb_phase1b/codex_bridge.py"
            value["adapter_argv"] = tuple(argv)
            packet["authorization_scope_digest"] = authorization_scope_digest(packet)

        def mutate_boundary_binding(value: dict[str, object]) -> None:
            drifted = copy.deepcopy(value["authorization_packet"])
            drifted["provider_observation"]["catalog_snapshot"]["digest"] = (
                "sha256:" + "1" * 64
            )
            value["manifest"] = _manifest(drifted)

        def mutate_materials(value: dict[str, object]) -> None:
            value["runtime_artifacts"]["configuration"]["argv_mode"] = "unbounded"

        def mutate_auth_route(value: dict[str, object]) -> None:
            value["runtime_artifacts"]["auth_route"]["path_enforced"] = True

        def mutate_network_policy(value: dict[str, object]) -> None:
            value["runtime_artifacts"]["configuration"]["network_policy"][
                "allowed_domains"
            ].append("auth.chatgpt.com")

        def mutate_guard(value: dict[str, object]) -> None:
            value["runtime_artifacts"]["configuration"]["egress_guard"][
                "allowed_targets"
            ].append({"scheme": "https", "host": "auth.chatgpt.com", "port": 443})

        def mutate_receipt(value: dict[str, object]) -> None:
            value["runtime_artifacts"]["authority"]["evidence"]["digest"] = (
                "sha256:" + "0" * 64
            )

        cases = (
            ("manifest", "manifest_invalid", mutate_manifest),
            ("authorization", "authorization_invalid", mutate_authorization),
            ("boundary", "boundary_binding_invalid", mutate_boundary_binding),
            ("approved_argv", "approved_argv_invalid", mutate_boundary),
            ("bridge_route", "bridge_route_invalid", mutate_bridge_route),
            ("materials", "runtime_materials_invalid", mutate_materials),
            ("auth_route", "auth_route_invalid", mutate_auth_route),
            ("network_policy", "network_policy_invalid", mutate_network_policy),
            ("egress_guard", "egress_guard_invalid", mutate_guard),
            ("authority_receipt", "authority_receipt_invalid", mutate_receipt),
        )
        for layer, expected_code, mutate in cases:
            packet = _live_packet()
            adapter_popen = mock.Mock(
                name="outer_adapter_popen",
                side_effect=AssertionError("outer adapter spawn must remain unreachable"),
            )
            bridge_popen = mock.Mock(
                name="bridge_model_popen",
                side_effect=AssertionError("bridge child spawn must remain unreachable"),
            )
            model_counter = _ModelInvocationCounter()
            adapter_subprocess = mock.Mock(wraps=subprocess)
            bridge_subprocess = mock.Mock(wraps=subprocess)
            adapter_subprocess.Popen = adapter_popen
            bridge_subprocess.Popen = bridge_popen
            inputs: dict[str, object] = {
                "manifest": _manifest(packet),
                "authorization_packet": packet,
                "review": _review(),
                "frozen": _frozen(),
                "source_root": Path.cwd(),
                "adapter_argv": tuple(packet["approved_argv"]),
                "output_root": Path(tempfile.mkdtemp(prefix="task11-admission-")),
                "projection_factory": lambda *_args: b"unreachable",
                "evaluation_factory": lambda *_args: None,
                "runtime_commit": _runtime_commit(),
                "runtime_artifacts": copy.deepcopy(_runtime_artifacts()),
            }
            mutate(inputs)
            with self.subTest(layer=layer, code=expected_code), mock.patch(
                "tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.stage_d_source_digest_at_commit",
                return_value=packet["stage_d_source_digest"],
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.digest_codex_binary",
                side_effect=(
                    packet["outer_executable_digest"],
                    packet["codex_binary_digest"],
                ),
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.digest_codex_home",
                return_value=packet["codex_home_digest"],
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.validate_provider_home_shape"
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.read_auth_metadata",
                return_value={
                    "record_type": "stage_d_codex_auth_metadata_v1",
                    "auth_contract_id": "codex-cli-0.146.0-chatgpt",
                    "auth_mode": "chatgpt",
                    "auth_metadata_digest": packet["auth_metadata_digest"],
                },
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.run_read_scope_probe",
                return_value=ReadScopeProbeResult(
                    passed=True,
                    digest=_digest("7"),
                    observations={},
                ),
            ), mock.patch(
                "tools.ghb_phase1b.live_boundary.run_read_only_preflight",
                return_value={"authorized": True, "decision": "authorized"},
            ), mock.patch(
                "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority"
            ) as authority, mock.patch(
                "tools.ghb_phase1b.adapter.subprocess", adapter_subprocess
            ), mock.patch(
                "tools.ghb_phase1b.codex_bridge.subprocess", bridge_subprocess
            ), mock.patch(
                "tools.ghb_phase1b.codex_bridge.run_codex_bridge",
                side_effect=model_counter,
            ) as model_invocation, self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                authority.return_value.verify_attestation.return_value = {
                    "attestation_ledger_head": _digest("a")
                }
                run_authorized_screen(**inputs)
            adapter_popen.assert_not_called()
            bridge_popen.assert_not_called()
            model_invocation.assert_not_called()
            self.assertEqual(model_counter.count, 0)

    def test_real_bounded_home_metadata_mutation_fails_at_live_admission(self) -> None:
        marker = "task11-real-home-secret-marker"
        home = Path(tempfile.mkdtemp(prefix="task11-live-home-"))
        auth_path = home / "auth.json"
        valid_auth = {
            "OPENAI_API_KEY": None,
            "auth_mode": "chatgpt",
            "last_refresh": "2026-08-08T00:00:00Z",
            "tokens": {
                "access_token": marker,
                "account_id": "task11-account",
                "id_token": "task11-id-token",
                "refresh_token": "task11-refresh-token",
            },
        }
        auth_path.write_text(
            json.dumps(valid_auth, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        auth_path.chmod(0o600)
        original_home_digest = digest_codex_home(home)
        original_metadata = read_auth_metadata(
            home,
            provider_home_digest=original_home_digest,
            codex_home_digest=original_home_digest,
        )

        mutated_auth = copy.deepcopy(valid_auth)
        mutated_auth["auth_mode"] = "api_key"
        mutated_auth["OPENAI_API_KEY"] = "not-projected-api-key"
        auth_path.write_text(
            json.dumps(mutated_auth, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        auth_path.chmod(0o600)
        mutated_home_digest = digest_codex_home(home)
        self.assertNotEqual(original_home_digest, mutated_home_digest)

        packet = _live_packet()
        route = build_historical_e3_auth_route_contract_v1(
            provider_id="openai",
            endpoint_contract_digest=str(packet["endpoint_digest"]),
            auth_metadata=original_metadata,
            provider_home_digest=mutated_home_digest,
        )
        argv = packet["approved_argv"]
        replacements = {
            "--codex-home": str(home),
            "--codex-home-digest": mutated_home_digest,
            "--provider-home-digest": mutated_home_digest,
            "--auth-metadata-digest": str(original_metadata["auth_metadata_digest"]),
            "--auth-route-contract-digest": str(route["self_digest"]),
        }
        for flag, replacement in replacements.items():
            argv[argv.index(flag) + 1] = replacement
        packet.update(
            {
                "codex_home_digest": mutated_home_digest,
                "provider_home_digest": mutated_home_digest,
                "auth_metadata_digest": original_metadata["auth_metadata_digest"],
                "auth_route_contract_digest": route["self_digest"],
            }
        )
        artifacts = copy.deepcopy(_runtime_artifacts())
        artifacts["auth_route"] = route
        configuration = artifacts["configuration"]
        configuration["auth_route_contract_digest"] = route["self_digest"]
        policy = network_policy_record(auth_route_contract=route)
        guard = egress_guard_record(auth_route_contract=route)
        configuration["network_policy"] = policy
        configuration["network_policy_digest"] = network_policy_digest(policy)
        configuration["egress_guard"] = guard
        configuration["egress_guard_digest"] = egress_guard_digest(guard)
        packet["configuration_digest"] = canonical_runtime_artifact_digest(
            configuration
        )
        packet["authorization_scope_digest"] = authorization_scope_digest(packet)
        runtime_commit = _runtime_commit()
        adapter_popen = mock.Mock(
            name="outer_adapter_popen",
            side_effect=AssertionError("outer adapter spawn must remain unreachable"),
        )
        bridge_popen = mock.Mock(
            name="bridge_model_popen",
            side_effect=AssertionError("bridge child spawn must remain unreachable"),
        )
        model_counter = _ModelInvocationCounter()
        adapter_subprocess = mock.Mock(wraps=subprocess)
        bridge_subprocess = mock.Mock(wraps=subprocess)
        adapter_subprocess.Popen = adapter_popen
        bridge_subprocess.Popen = bridge_popen

        with mock.patch(
            "tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.stage_d_source_digest_at_commit",
            return_value=packet["stage_d_source_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_binary",
            side_effect=(
                packet["outer_executable_digest"],
                packet["codex_binary_digest"],
            ),
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.run_read_scope_probe",
            return_value=ReadScopeProbeResult(
                passed=True,
                digest=_digest("7"),
                observations={},
            ),
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.run_read_only_preflight",
            return_value={"authorized": True, "decision": "authorized"},
        ), mock.patch(
            "tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority"
        ) as authority, mock.patch(
            "tools.ghb_phase1b.adapter.subprocess", adapter_subprocess
        ), mock.patch(
            "tools.ghb_phase1b.codex_bridge.subprocess", bridge_subprocess
        ), mock.patch(
            "tools.ghb_phase1b.codex_bridge.run_codex_bridge",
            side_effect=model_counter,
        ) as model_invocation, self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ) as captured:
            authority.return_value.verify_attestation.return_value = {
                "attestation_ledger_head": _digest("a")
            }
            run_authorized_screen(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                output_root=Path(tempfile.mkdtemp(prefix="task11-home-admission-")),
                projection_factory=lambda *_args: b"unreachable",
                evaluation_factory=lambda *_args: None,
                runtime_commit=runtime_commit,
                runtime_artifacts=artifacts,
            )
        self.assertNotIn(marker, str(captured.exception))
        adapter_popen.assert_not_called()
        bridge_popen.assert_not_called()
        model_invocation.assert_not_called()
        self.assertEqual(model_counter.count, 0)

    def test_complete_e3_route_flows_from_materials_through_the_bridge_validator_without_spawn(self) -> None:
        with mock.patch(
            "tools.ghb_phase1b.materials._stage_d_source_digest_at_commit",
            return_value=stage_d_source_digest(Path.cwd()),
        ):
            materials = validate_materials_draft(_valid_e3_materials())
        runtime_materials = materials["runtime"]
        contracts = materials["contracts"]
        route = contracts["auth_route"]["artifact"]
        packet = _packet()
        packet.update(
            {
                "experiment_generation": route["experiment_generation"],
                "approved_executable": runtime_materials["approved_argv"][0],
                "approved_argv": list(runtime_materials["approved_argv"]),
                "outer_executable_digest": runtime_materials["outer_executable_digest"],
                "codex_binary_digest": runtime_materials["codex_binary_digest"],
                "codex_home_digest": runtime_materials["codex_home_digest"],
                "endpoint_digest": route["endpoint_contract_digest"],
                "configuration_digest": contracts["configuration"]["digest"],
                "resource_contract_digest": contracts["resource"]["digest"],
                "auth_mode": route["auth_mode"],
                "auth_metadata_digest": route["auth_metadata_digest"],
                "provider_home_digest": route["provider_home_digest"],
                "auth_route_contract_digest": route["self_digest"],
            }
        )
        packet["authorization_scope_digest"] = authorization_scope_digest(packet)

        with mock.patch("tools.ghb_phase1b.codex_bridge.subprocess.Popen") as popen:
            manifest = validate_historical_e3_manifest_v1(_manifest(packet))
            authorized = validate_historical_e3_authorization_packet_v1(packet)
            boundary = validate_historical_e3_live_boundary_v1(
                manifest=manifest,
                authorization_packet=authorized,
                adapter_argv=tuple(authorized["approved_argv"]),
            )
            bridge_runtime = validate_live_bridge_argv(
                authorized["approved_argv"],
                approved_executable=str(authorized["approved_executable"]),
                expected_entrypoint=Path(authorized["approved_argv"][1]),
            )

        self.assertEqual(boundary["auth_route_contract_digest"], route["self_digest"])
        self.assertEqual(bridge_runtime.auth_route_contract_digest, route["self_digest"])
        popen.assert_not_called()

    @staticmethod
    def _json_digest(value: object) -> str:
        payload = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return "sha256:" + hashlib.sha256(payload).hexdigest()

    def _historical_e2_chain(self) -> tuple[dict[str, object], dict[str, object]]:
        report = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        termination = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-generation-termination.json"
            ).read_text(encoding="utf-8")
        )
        source_record = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-source-record.json"
            ).read_text(encoding="utf-8")
        )
        report["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        source_record["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        report["source_report_digest"] = self._json_digest(source_record)
        pretermination = dict(report)
        pretermination.pop("report_digest")
        pretermination["generation_termination_digest"] = None
        termination.update(
            {
                "experiment_generation": SUCCESSOR_SOL_HIGH_GENERATION,
                "source_report_digest": report["source_report_digest"],
                "failure_event_digest": self._json_digest(pretermination),
            }
        )
        termination_body = dict(termination)
        termination_body.pop("record_digest")
        termination["record_digest"] = self._json_digest(termination_body)
        report["generation_termination_digest"] = termination["record_digest"]
        report_body = dict(report)
        report_body.pop("report_digest")
        report["report_digest"] = self._json_digest(report_body)
        return report, termination

    def _validate_historical_e2_chain(
        self, report: dict[str, object], termination: dict[str, object]
    ) -> None:
        validate_historical_persisted_transport_canary_report(
            report,
            expected_source_digest=report["stage_d_source_digest"],
            expected_verification_source_digest=report["verification_source_digest"],
            expected_source_record_digest=report["source_report_digest"],
        )
        with self.assertRaises(ValueError):
            validate_persisted_transport_canary_report(
                report,
                artifact_root=Path.cwd(),
                expected_source_digest=report["stage_d_source_digest"],
                expected_verification_source_digest=report[
                    "verification_source_digest"
                ],
                expected_source_record_digest=report["source_report_digest"],
            )
        validate_generation_termination_record(termination)
        validate_historical_canary_evidence(
            report,
            termination,
            expected_verification_source_digest=report["verification_source_digest"],
            expected_source_record_digest=report["source_report_digest"],
        )

    def test_cross_layer_route_mutations_fail_before_provider_spawn(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        route = {
            "record_type": "stage_d_auth_egress_route_contract_v1",
            "contract_id": "stage-d-chatgpt-route-v1",
            "experiment_generation": packet["experiment_generation"],
            "provider_id": "openai",
            "endpoint_contract_digest": packet["endpoint_digest"],
            "auth_mode": packet["auth_mode"],
            "auth_metadata_digest": packet["auth_metadata_digest"],
            "provider_home_digest": packet["provider_home_digest"],
            "connect_host": "chatgpt.com",
            "connect_port": 443,
            "sni_host": "chatgpt.com",
            "path_observation": "/backend-api",
            "path_enforced": False,
            "credential_material": "excluded",
            "self_digest": packet["auth_route_contract_digest"],
        }
        policy = network_policy_record(auth_route_contract=route)
        guard = egress_guard_record(auth_route_contract=route)

        def materials_mutation() -> None:
            value = _valid_e3_materials()
            value["contracts"]["auth_route"]["artifact"]["path_enforced"] = True
            with mock.patch(
                "tools.ghb_phase1b.materials._stage_d_source_digest_at_commit",
                return_value=stage_d_source_digest(Path.cwd()),
            ):
                validate_materials_draft(value)

        def manifest_mutation() -> None:
            value = dict(manifest)
            value["auth_route_contract_digest"] = "sha256:" + "0" * 64
            validate_historical_e3_manifest_v1(value)

        def authorization_mutation() -> None:
            value = json.loads(json.dumps(packet))
            value["auth_route_contract_digest"] = "sha256:" + "0" * 64
            value["authorization_scope_digest"] = authorization_scope_digest(value)
            validate_historical_e3_authorization_packet_v1(value)

        def boundary_mutation() -> None:
            argv = list(packet["approved_argv"])
            argv[argv.index("--path-enforced") + 1] = "true"
            validate_historical_e3_live_boundary_v1(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=argv,
            )

        def bridge_mutation() -> None:
            argv = list(packet["approved_argv"])
            argv[argv.index("--connect-host") + 1] = "auth.chatgpt.com"
            validate_live_bridge_argv(
                argv,
                approved_executable=str(packet["approved_executable"]),
                expected_entrypoint=Path(argv[1]),
            )

        def policy_mutation() -> None:
            value = json.loads(json.dumps(policy))
            value["allowed_domains"] = ["chatgpt.com", "auth.chatgpt.com"]
            validate_network_policy_record(value, auth_route_contract=route)

        def guard_mutation() -> None:
            value = json.loads(json.dumps(guard))
            value["allowed_targets"].append(
                {"scheme": "https", "host": "auth.chatgpt.com", "port": 443}
            )
            validate_egress_guard_record(value, auth_route_contract=route)

        def receipt_mutation() -> None:
            value = _receipt_v2()
            expected = _receipt_binding()
            drifted = EgressAttemptBinding(
                experiment_generation=expected.experiment_generation,
                authorization_id=expected.authorization_id,
                authorization_scope_digest=expected.authorization_scope_digest,
                single_use_nonce_digest=expected.single_use_nonce_digest,
                boundary_digest=expected.boundary_digest,
                auth_route_contract_digest="sha256:" + "0" * 64,
            )
            validate_egress_receipt_v2(
                value,
                expected_binding=drifted,
                expected_policy_digest=str(value["policy_digest"]),
                expected_limits=_receipt_limits(),
            )

        cases = (
            ("materials_invalid", materials_mutation, MaterialsError),
            ("manifest_invalid", manifest_mutation, ManifestError),
            ("authorization_invalid", authorization_mutation, AuthorizationError),
            ("boundary_invalid", boundary_mutation, LiveBoundaryError),
            ("approved_argv_invalid", bridge_mutation, BridgeError),
            ("network_policy_invalid", policy_mutation, NetworkPolicyError),
            ("egress_guard_invalid", guard_mutation, EgressGuardError),
            ("receipt_binding_invalid", receipt_mutation, EgressReceiptError),
        )
        with mock.patch(
            "tools.ghb_phase1b.adapter.CommandAdapter.run"
        ) as adapter_run, mock.patch(
            "tools.ghb_phase1b.codex_bridge.run_codex_bridge"
        ) as provider:
            for failure_code, operation, error_type in cases:
                with self.subTest(failure_code=failure_code), self.assertRaises(
                    error_type
                ):
                    operation()
            provider.assert_not_called()
            adapter_run.assert_not_called()

    def test_route_claim_is_observational_and_credential_free_across_layers(self) -> None:
        secret = "task11-raw-credential-sentinel"
        home = Path(tempfile.mkdtemp(prefix="task11-auth-projection-"))
        auth_document = {
            "OPENAI_API_KEY": None,
            "auth_mode": "chatgpt",
            "last_refresh": "2026-08-08T00:00:00Z",
            "tokens": {
                "access_token": secret,
                "account_id": "task11-account",
                "id_token": "task11-id-token",
                "refresh_token": "task11-refresh-token",
            },
        }
        auth_path = home / "auth.json"
        auth_path.write_text(
            json.dumps(auth_document, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        auth_path.chmod(0o600)
        home_digest = digest_codex_home(home)
        auth_metadata = read_auth_metadata(
            home,
            provider_home_digest=home_digest,
            codex_home_digest=home_digest,
        )
        self.assertIn(secret, auth_path.read_text(encoding="utf-8"))
        with mock.patch(
            "tools.ghb_phase1b.materials._stage_d_source_digest_at_commit",
            return_value=stage_d_source_digest(Path.cwd()),
        ):
            materials = validate_materials_draft(_valid_e3_materials())
        packet = _packet()
        manifest = validate_historical_e3_manifest_v1(_manifest(packet))
        boundary = validate_historical_e3_live_boundary_v1(
            manifest=manifest,
            authorization_packet=packet,
            adapter_argv=tuple(packet["approved_argv"]),
        )
        route = materials["contracts"]["auth_route"]["artifact"]
        self.assertEqual(route["path_observation"], "/backend-api")
        self.assertIs(route["path_enforced"], False)
        serialized = json.dumps(
            {
                "materials": materials,
                "manifest": manifest,
                "authorization": validate_historical_e3_authorization_packet_v1(packet),
                "boundary": boundary,
                "auth_metadata": auth_metadata,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        self.assertNotIn(secret, serialized)
        for credential_key in (
            "access_token",
            "refresh_token",
            "id_token",
            "OPENAI_API_KEY",
        ):
            self.assertNotIn(credential_key, serialized)

    def _historical_e2_authority_evidence(
        self, *, source_digest: str
    ) -> dict[str, object]:
        contract_value, raw_evidence = _authority_bundle()
        evidence = json.loads(json.dumps(raw_evidence))
        attestation = evidence["operator_attestation"]
        attestation["source_digest"] = source_digest
        evidence_body = dict(evidence)
        evidence_body.pop("digest")
        evidence["digest"] = self._json_digest(evidence_body)
        contract = AuthorityDeploymentContract.from_mapping(contract_value)
        return verify_authority_deployment_evidence(evidence, contract=contract)

    def test_expired_canary_authorization_is_rejected(self) -> None:
        value = _packet()
        value["authorization_valid_from_utc"] = "2020-01-01T00:00:00Z"
        value["authorization_expires_at_utc"] = "2020-01-02T00:00:00Z"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_historical_e3_authorization_packet_v1(value)

    def test_future_canary_authorization_is_rejected(self) -> None:
        value = _packet()
        value["authorization_valid_from_utc"] = "2099-01-01T00:00:00Z"
        value["authorization_expires_at_utc"] = "2099-01-02T00:00:00Z"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_historical_e3_authorization_packet_v1(value)

    def test_endpoint_url_or_token_shape_is_rejected(self) -> None:
        value = _packet()
        value["endpoint"] = "https://api.example.test/v1?api_key=secret"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_historical_e3_authorization_packet_v1(value)

    def test_available_epoch_cannot_use_unavailable_sentinel(self) -> None:
        value = _packet()
        value["provider_observation"]["provider_epoch"] = {
            "availability": "available",
            "value": "unavailable",
            "source": "operator-observed",
        }
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_historical_e3_authorization_packet_v1(value)

    def test_authorization_requires_outer_executable_digest(self) -> None:
        value = _packet()
        value.pop("outer_executable_digest")
        with self.assertRaises(AuthorizationError):
            validate_historical_e3_authorization_packet_v1(value)

    def test_runtime_artifact_protocol_is_authoritative(self) -> None:
        value = _packet()
        artifacts = _runtime_artifacts()
        artifacts["endpoint"]["protocol"] = "wrong-protocol"
        value["endpoint_digest"] = canonical_runtime_artifact_digest(artifacts["endpoint"])
        value["configuration_digest"] = canonical_runtime_artifact_digest(artifacts["configuration"])
        value["resource_contract_digest"] = canonical_runtime_artifact_digest(artifacts["resource"])
        with self.assertRaises(ManifestError):
            validate_runtime_artifacts(packet=value, runtime_artifacts=artifacts)

    def test_runtime_artifact_rejects_secret_fields(self) -> None:
        value = _packet()
        artifacts = _runtime_artifacts()
        artifacts["configuration"]["client_secret"] = "must-not-be-accepted"
        value["endpoint_digest"] = canonical_runtime_artifact_digest(artifacts["endpoint"])
        value["configuration_digest"] = canonical_runtime_artifact_digest(artifacts["configuration"])
        value["resource_contract_digest"] = canonical_runtime_artifact_digest(artifacts["resource"])
        with self.assertRaises(ManifestError):
            validate_runtime_artifacts(packet=value, runtime_artifacts=artifacts)

    def test_runtime_artifact_rejects_network_policy_widening(self) -> None:
        value = _packet()
        artifacts = _runtime_artifacts()
        policy = dict(artifacts["configuration"]["network_policy"])
        policy["allowed_domains"] = ["api.openai.com", "example.com"]
        artifacts["configuration"]["network_policy"] = policy
        value["configuration_digest"] = canonical_runtime_artifact_digest(
            artifacts["configuration"]
        )
        with self.assertRaises(ManifestError):
            validate_runtime_artifacts(packet=value, runtime_artifacts=artifacts)

    def test_terminal_e2_gate_is_independent_of_route_and_fresh_evidence(self) -> None:
        report, _termination = self._historical_e2_chain()
        evidence = self._historical_e2_authority_evidence(
            source_digest=str(report["stage_d_source_digest"])
        )
        value = _packet()
        value["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        value["single_use_nonce"] = "fresh-e3-shaped-nonce-for-revoked-e2"
        value["replay_registry_path"] = "/tmp/moved-e2-replay-root/fresh.used"
        value["authority_deployment_evidence_digest"] = evidence["digest"]
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        compatible_route = {
            "experiment_generation": SUCCESSOR_SOL_HIGH_GENERATION,
            "self_digest": value["auth_route_contract_digest"],
        }
        with mock.patch(
            "tools.ghb_phase1b.authorization.build_historical_e3_auth_route_contract_v1",
            return_value=compatible_route,
        ) as route_builder, self.assertRaisesRegex(
            AuthorizationError,
            "^authorization packet must target historical e3 Sol/high$",
        ):
            validate_historical_e3_authorization_packet_v1(value)
        route_builder.assert_not_called()

    def test_historical_e2_receipt_alone_cannot_be_an_e3_predecessor(self) -> None:
        report, termination = self._historical_e2_chain()
        self._validate_historical_e2_chain(report, termination)
        value = _packet()
        value["predecessor_receipt_digest"] = report["report_digest"]
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaisesRegex(
            AuthorizationError, "^Canary authorization cannot have predecessor evidence$"
        ):
            validate_historical_e3_authorization_packet_v1(value)

    def test_historical_e2_attestation_alone_cannot_be_an_e3_predecessor(self) -> None:
        report, _termination = self._historical_e2_chain()
        evidence = self._historical_e2_authority_evidence(
            source_digest=str(report["stage_d_source_digest"])
        )
        attestation_digest = self._json_digest(evidence["operator_attestation"])
        value = _packet()
        value["predecessor_review_digest"] = attestation_digest
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaisesRegex(
            AuthorizationError, "^Canary authorization cannot have predecessor evidence$"
        ):
            validate_historical_e3_authorization_packet_v1(value)

    def test_historical_e2_report_parses_but_live_authorization_denies_e2(self) -> None:
        report, termination = self._historical_e2_chain()
        self._validate_historical_e2_chain(report, termination)

        live_packet = _packet()
        live_packet["experiment_generation"] = SUCCESSOR_SOL_HIGH_GENERATION
        live_packet["single_use_nonce"] = "new-nonce-does-not-reopen-historical-e2"
        live_packet["replay_registry_path"] = "/tmp/new-e2-root/replay.used"
        live_packet["authorization_scope_digest"] = authorization_scope_digest(live_packet)
        with self.assertRaises(AuthorizationError):
            validate_historical_e3_authorization_packet_v1(live_packet)

    def test_live_nonce_replay_is_rejected_after_in_process_state_is_lost(self) -> None:
        import tools.ghb_phase1b.live_boundary as live_boundary
        import tools.ghb_phase1b.generation_termination as generation_termination

        with tempfile.TemporaryDirectory() as raw:
            with mock.patch.object(generation_termination, "authority_root", return_value=Path(raw)):
                boundary = MappingProxyType({
                "implementation_commit": "0" * 40,
                "stage_d_source_digest": "sha256:" + "a" * 64,
                "experiment_generation": "ghb-stage-d-g10-test-security-e1",
                "authorization_phase": "canary",
                "authorization_id": "security-regression",
                "authorization_valid_from_utc": "2020-01-01T00:00:00Z",
                "authorization_expires_at_utc": "2099-01-01T00:00:00Z",
                "single_use_nonce": "nonce-persistent-regression-1234",
                "replay_registry_path": str(Path(raw) / "nonce.used"),
                "runtime_commit": "0" * 40,
            })
                permit = LiveRunPermit(
                    boundary=boundary,
                    boundary_digest=_canonical_digest(dict(boundary)),
                    manifest_digest="sha256:" + "b" * 64,
                    source_commit="0" * 40,
                    stage_d_source_digest="sha256:" + "a" * 64,
                    preflight_digest="sha256:" + "c" * 64,
                    _seal=_PERMIT_SEAL,
                )
                live_boundary._CONSUMED_NONCES.clear()
                consume_live_permit(permit, phase="canary")
                live_boundary._CONSUMED_NONCES.clear()
                with self.assertRaises(Exception):
                    consume_live_permit(permit, phase="canary")

    def test_live_permit_expiry_is_rechecked_at_consumption(self) -> None:
        from tools.ghb_phase1b.live_boundary import LiveBoundaryError

        with tempfile.TemporaryDirectory() as raw:
            boundary = MappingProxyType({
                "implementation_commit": "0" * 40,
                "stage_d_source_digest": "sha256:" + "a" * 64,
                "experiment_generation": "ghb-stage-d-g10-test-security-e1",
                "authorization_phase": "canary",
                "authorization_id": "security-regression",
                "authorization_valid_from_utc": "2020-01-01T00:00:00Z",
                "authorization_expires_at_utc": "2020-01-02T00:00:00Z",
                "single_use_nonce": "nonce-expiry-regression-1234",
                "replay_registry_path": str(Path(raw) / "nonce.used"),
                "runtime_commit": "0" * 40,
            })
            permit = LiveRunPermit(
                boundary=boundary,
                boundary_digest=_canonical_digest(dict(boundary)),
                manifest_digest="sha256:" + "b" * 64,
                source_commit="0" * 40,
                stage_d_source_digest="sha256:" + "a" * 64,
                preflight_digest="sha256:" + "c" * 64,
                _seal=_PERMIT_SEAL,
            )
            with self.assertRaises(LiveBoundaryError):
                consume_live_permit(permit, phase="canary")


if __name__ == "__main__":
    unittest.main()
