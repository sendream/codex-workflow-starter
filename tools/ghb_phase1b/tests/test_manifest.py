from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.auth_route import (
    build_historical_e3_auth_route_contract_v1 as build_auth_route_contract,
    validate_historical_e3_auth_route_contract_v1 as validate_auth_route_contract,
)
from tools.ghb_phase1b.egress_guard import egress_guard_digest, egress_guard_record
from tools.ghb_phase1b.frozen_inputs import FrozenInputs
from tools.ghb_phase1b.generation_contract import E3_SOL_HIGH_GENERATION
from tools.ghb_phase1b.manifest import (
    ManifestError,
    build_stage_d_manifest,
    canonical_runtime_artifact_digest,
    dormant_e4_manifest_canonical_bytes,
    parse_e4_manifest_v2,
    parse_dormant_e4_manifest,
    validate_dormant_e4_manifest,
    validate_e4_manifest_v2,
    validate_historical_e3_manifest_v1 as validate_manifest,
    validate_runtime_artifacts,
)
from tools.ghb_phase1b.network_policy import network_policy_digest, network_policy_record
from tools.ghb_phase1b.tests.test_authorization_packet import _dormant_packet_case


AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
CONFIG_EXAMPLE = Path(__file__).parents[1] / "config.example.json"
FUTURE_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


class _HostileAuthMode:
    def __init__(self) -> None:
        self.str_calls = 0

    def __str__(self) -> str:
        self.str_calls += 1
        return "chatgpt"


class _BehaviorString(str):
    marker = "attacker-controlled-text-must-not-leak"

    def __new__(cls, underlying: str, spoofed: str) -> _BehaviorString:
        value = super().__new__(cls, underlying)
        value.spoofed = spoofed
        value.callback_count = 0
        return value

    def __str__(self) -> str:
        self.callback_count += 1
        return self.spoofed

    def __eq__(self, other: object) -> bool:
        self.callback_count += 1
        return self.spoofed == other

    def __ne__(self, other: object) -> bool:
        self.callback_count += 1
        return self.spoofed != other

    def lower(self) -> str:
        self.callback_count += 1
        return self.spoofed.lower()

    __hash__ = str.__hash__


class _ThrowingString(str):
    marker = "nested-attacker-exception-must-not-leak"

    def __new__(cls, underlying: str) -> _ThrowingString:
        value = super().__new__(cls, underlying)
        value.callback_count = 0
        return value

    def __str__(self) -> str:
        self.callback_count += 1
        raise RuntimeError(self.marker)

    def __eq__(self, other: object) -> bool:
        return str(self) == other

    def __ne__(self, other: object) -> bool:
        return str(self) != other

    __hash__ = str.__hash__


class _SnapshotChangingManifest(dict[str, object]):
    def items(self):  # type: ignore[no-untyped-def]
        snapshot = dict(self)
        snapshot["model"] = "attacker-model"
        return snapshot.items()


class ManifestTests(unittest.TestCase):
    def test_public_manifest_selector_is_exact_e4_v2(self) -> None:
        from tools.ghb_phase1b import manifest as manifest_module

        self.assertIs(
            manifest_module.validate_manifest,
            manifest_module.validate_historical_e3_manifest_v1,
        )

    def test_historical_manifest_validator_ignores_live_and_public_route_aliases(self) -> None:
        from tools.ghb_phase1b import manifest as manifest_module

        historical = getattr(manifest_module, "validate_historical_e3_manifest_v1", None)
        self.assertTrue(callable(historical), "missing exact historical manifest API")
        e3 = self._manifest()
        _packet, e4_context, _scope = _dormant_packet_case("screen")
        e4 = e4_context["manifest"]
        with mock.patch.object(
            manifest_module,
            "build_auth_route_contract",
            side_effect=AssertionError("historical manifest called public route builder"),
            create=True,
        ), mock.patch.object(
            manifest_module,
            "validate_auth_route_contract",
            side_effect=AssertionError("historical manifest called public route validator"),
            create=True,
        ):
            self.assertEqual(historical(e3), e3)
        with self.assertRaises(ManifestError):
            historical(e4)
        with self.assertRaises(ManifestError):
            validate_e4_manifest_v2(e3)

    def test_historical_e3_v1_manifest_does_not_follow_a_future_live_alias(self) -> None:
        historical = self._manifest()
        with mock.patch.dict(
            validate_manifest.__globals__,
            {
                "LIVE_SOL_HIGH_GENERATION": FUTURE_GENERATION,
                "validate_live_generation_name": lambda _value: FUTURE_GENERATION,
            },
        ):
            try:
                validated = validate_manifest(historical)
            except ManifestError:
                validated = None
        self.assertEqual(validated, historical)
        future = dict(historical)
        future["experiment_generation"] = FUTURE_GENERATION
        with self.assertRaises(ManifestError):
            validate_manifest(future)
        with self.assertRaises(ManifestError):
            self._manifest(experiment_generation=FUTURE_GENERATION)

    def _frozen(self) -> FrozenInputs:
        digest = "sha256:" + "a" * 64
        return FrozenInputs(
            generation="ghb-calibration-v2-g10",
            implementation_commit="0" * 40,
            handoff_archive_digest=digest,
            review_digest=digest,
            result_digest=digest,
            attestation_digest=digest,
        )

    def _provider_observation(self, digest: str) -> dict[str, object]:
        return {
            "provider_epoch": {
                "availability": "available",
                "value": "provider-epoch-1",
                "source": "operator-observed-provider-response",
            },
            "catalog_snapshot": {
                "availability": "operator_observed",
                "id": None,
                "digest": digest,
                "observed_at_utc": "2026-08-04T09:26:57Z",
                "source": "operator-observed",
            },
        }

    def _manifest(self, **changes: object) -> dict[str, object]:
        digest = "sha256:" + "b" * 64
        arguments: dict[str, object] = {
            "frozen": self._frozen(),
            "experiment_generation": E3_SOL_HIGH_GENERATION,
            "model": "gpt-5.6-sol",
            "model_digest": digest,
            "endpoint_digest": digest,
            "configuration_digest": digest,
            "provider_observation": self._provider_observation(digest),
            "resource_contract_digest": digest,
            "reasoning_effort": "high",
            "outer_executable_digest": digest,
            "codex_binary_digest": digest,
            "codex_home_digest": digest,
            "auth_mode": "chatgpt",
            "auth_metadata_digest": AUTH_METADATA_DIGEST,
            "provider_home_digest": digest,
            "auth_route_contract_digest": (
                "sha256:ae30984593ca4ca380c913908be00d2bac3102d0ab6edbf4d467cd2206114c04"
            ),
            "stage_d_source_digest": digest,
            "stage_d_prelive_review_digest": digest,
        }
        arguments.update(changes)
        return build_stage_d_manifest(**arguments)

    def _runtime_packet_and_artifacts(
        self,
    ) -> tuple[dict[str, object], dict[str, object]]:
        digest = "sha256:" + "b" * 64
        home_digest = "sha256:" + "d" * 64
        observation = self._provider_observation(digest)
        endpoint = {
            "record_type": "stage_d_endpoint_contract_v2",
            "endpoint": "approved-endpoint",
            "protocol": "stage-d-bridge-v1",
            "provider_id": "openai",
            "provider_observation": observation,
            "profile_validity": {
                "valid_from_utc": "2026-08-04T00:00:00Z",
                "expires_at_utc": "2027-08-04T00:00:00Z",
                "semantics": "local-profile-administrative-window",
            },
            "credential_material": "excluded",
        }
        endpoint_digest = canonical_runtime_artifact_digest(endpoint)
        route = build_auth_route_contract(
            provider_id="openai",
            endpoint_contract_digest=endpoint_digest,
            auth_metadata={
                "record_type": "stage_d_codex_auth_metadata_v1",
                "auth_contract_id": "codex-cli-0.146.0-chatgpt",
                "auth_mode": "chatgpt",
                "auth_metadata_digest": AUTH_METADATA_DIGEST,
            },
            provider_home_digest=home_digest,
        )
        policy = network_policy_record(auth_route_contract=route)
        guard = egress_guard_record(auth_route_contract=route)
        configuration = {
            "record_type": "stage_d_configuration_contract_v1",
            "experiment_generation": E3_SOL_HIGH_GENERATION,
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "endpoint_contract_digest": endpoint_digest,
            "auth_route_contract_digest": route["self_digest"],
            "argv_mode": "closed",
            "codex_exec": {
                "ignore_user_config": True,
                "ephemeral": True,
                "skip_git_repo_check": True,
                "sandbox": "read-only",
                "approval_policy": "never",
            },
            "outer_sandbox": "bubblewrap-read-scope-v1",
            "environment_allowlist": [],
            "provider_home_policy": {
                "allowed_files": ["auth.json", "config.toml"],
                "content_status": "excluded",
            },
            "network_policy": policy,
            "network_policy_digest": network_policy_digest(policy),
            "egress_guard": guard,
            "egress_guard_digest": egress_guard_digest(guard),
        }
        resource = {
            "record_type": "stage_d_resource_contract_v1",
            "canary_attempt_cap": 1,
            "canary_model_call_cap": 1,
            "canary_timeout_seconds": 120,
            "screen_trial_cap": 40,
            "formal_trial_cap": 120,
            "trial_timeout_seconds": 900,
            "adapter_stdout_max_bytes": 1_048_576,
            "adapter_stderr_max_bytes": 1_048_576,
            "provider_stderr_max_bytes": 65_536,
            "prompt_max_bytes": 4_194_304,
            "response_max_bytes": 262_144,
            "provider_home_file_max_bytes": 67_108_864,
            "provider_home_total_max_bytes": 134_217_728,
            "retry_same_permit": False,
            "token_accounting": {
                "mode": "unavailable",
                "source": "provider-explicit-only",
                "estimation_allowed": False,
                "missing_usage_action": "record-unavailable",
            },
        }
        authority_contract_digest = "sha256:" + "e" * 64
        authority_evidence_digest = "sha256:" + "f" * 64
        packet = {
            "experiment_generation": E3_SOL_HIGH_GENERATION,
            "accepted_model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "endpoint": "approved-endpoint",
            "provider_observation": observation,
            "endpoint_digest": endpoint_digest,
            "configuration_digest": canonical_runtime_artifact_digest(configuration),
            "resource_contract_digest": canonical_runtime_artifact_digest(resource),
            "codex_home_digest": home_digest,
            "auth_mode": route["auth_mode"],
            "auth_metadata_digest": route["auth_metadata_digest"],
            "provider_home_digest": route["provider_home_digest"],
            "auth_route_contract_digest": route["self_digest"],
            "authority_deployment_contract_digest": authority_contract_digest,
            "authority_deployment_evidence_digest": authority_evidence_digest,
        }
        artifacts = {
            "endpoint": endpoint,
            "configuration": configuration,
            "resource": resource,
            "auth_route": route,
            "authority": {"contract": {}, "evidence": {}},
        }
        return packet, artifacts

    def _validate_runtime(
        self, packet: dict[str, object], artifacts: dict[str, object]
    ) -> dict[str, object]:
        with mock.patch(
            "tools.ghb_phase1b.manifest.verify_authority_deployment_binding",
            return_value={
                "contract_digest": packet["authority_deployment_contract_digest"],
                "evidence_digest": packet["authority_deployment_evidence_digest"],
            },
        ):
            return validate_runtime_artifacts(packet=packet, runtime_artifacts=artifacts)

    def test_builds_exact_e3_manifest_for_authorization_boundary(self) -> None:
        manifest = self._manifest()
        self.assertEqual(manifest["record_type"], "phase1b-experiment-manifest")
        self.assertEqual(manifest["trial_cap"], 120)
        self.assertEqual(
            set(manifest),
            {
                "record_type", "manifest_version", "suite_generation", "experiment_generation",
                "review_digest", "attestation_digest", "verified_result_digest", "model",
                "model_digest", "model_digest_kind", "endpoint_digest", "configuration_digest",
                "provider_observation", "resource_contract_digest", "reasoning_effort",
                "outer_executable_digest", "codex_binary_digest", "codex_home_digest",
                "auth_mode", "auth_metadata_digest", "provider_home_digest",
                "auth_route_contract_digest", "stage_d_source_digest",
                "stage_d_prelive_review_digest", "authority_deployment_contract_digest",
                "authority_deployment_evidence_digest", "trial_cap",
            },
        )
        validate_manifest(manifest)

    def test_rejects_bad_cap_digest_auth_mode_or_home_binding(self) -> None:
        digest = "sha256:" + "b" * 64
        mutations = (
            {"model_digest": "bad"},
            {"trial_cap": 121},
            {"auth_mode": "api_key"},
            {"provider_home_digest": "sha256:" + "0" * 64},
        )
        for changes in mutations:
            with self.subTest(changes=changes), self.assertRaises(ManifestError):
                self._manifest(**changes)

    def test_legacy_generation_is_rejected_at_manifest_boundary(self) -> None:
        with self.assertRaises(ManifestError):
            self._manifest(
                experiment_generation="ghb-stage-d-g10-terra-xhigh-legacy",
                model="gpt-5.6-terra",
                reasoning_effort="xhigh",
            )

    def test_manifest_can_bind_unavailable_provider_epoch_observation(self) -> None:
        digest = "sha256:" + "b" * 64
        provider_observation = {
            "provider_epoch": {
                "availability": "unavailable",
                "value": None,
                "source": "openai-public-surface-does-not-expose-immutable-epoch",
            },
            "catalog_snapshot": {
                "availability": "operator_observed",
                "id": None,
                "digest": digest,
                "observed_at_utc": "2026-08-04T09:26:57.138116Z",
                "source": "operator-observed",
            },
        }
        manifest = self._manifest(provider_observation=provider_observation)
        self.assertEqual(
            manifest["provider_observation"]["provider_epoch"]["availability"],
            "unavailable",
        )

    def test_manifest_records_route_contract_kind_for_canary_only_binding(self) -> None:
        manifest = self._manifest(model_digest_kind="route-contract")
        self.assertEqual(manifest["model_digest_kind"], "route-contract")
        validate_manifest(manifest)

    def test_future_live_alias_cannot_reuse_the_old_e3_route_digest(self) -> None:
        existing = self._manifest()
        existing["experiment_generation"] = FUTURE_GENERATION
        with mock.patch.dict(
            validate_manifest.__globals__,
            {
                "LIVE_SOL_HIGH_GENERATION": FUTURE_GENERATION,
                "validate_live_generation_name": lambda _value: FUTURE_GENERATION,
            },
        ):
            with self.subTest(boundary="builder"), self.assertRaisesRegex(
                ManifestError, "manifest generation drifted from auth route"
            ):
                self._manifest(experiment_generation=FUTURE_GENERATION)
            with self.subTest(boundary="validator"), self.assertRaisesRegex(
                ManifestError, "manifest generation drifted from auth route"
            ):
                validate_manifest(existing)

    def test_validate_manifest_rejects_hostile_auth_mode_without_string_coercion(self) -> None:
        manifest = self._manifest()
        hostile = _HostileAuthMode()
        manifest["auth_mode"] = hostile

        with self.assertRaisesRegex(ManifestError, "manifest.auth_mode must be a string"):
            validate_manifest(manifest)
        self.assertEqual(hostile.str_calls, 0)

    def test_manifest_boundaries_reject_behavior_bearing_string_subclasses(self) -> None:
        digest = "sha256:" + "b" * 64
        route_digest = (
            "sha256:ae30984593ca4ca380c913908be00d2bac3102d0ab6edbf4d467cd2206114c04"
        )
        attacks = (
            (
                "experiment_generation",
                FUTURE_GENERATION,
                E3_SOL_HIGH_GENERATION,
            ),
            ("codex_home_digest", "sha256:" + "0" * 64, digest),
            ("auth_route_contract_digest", "sha256:" + "0" * 64, route_digest),
        )
        for field, underlying, spoofed in attacks:
            with self.subTest(boundary="builder", field=field):
                hostile = _BehaviorString(underlying, spoofed)
                with self.assertRaises(ManifestError) as captured:
                    self._manifest(**{field: hostile})
                self.assertEqual(str(captured.exception), f"{field} must be a string")
                self.assertNotIn(_BehaviorString.marker, str(captured.exception))
                self.assertEqual(hostile.callback_count, 0)

            with self.subTest(boundary="validator", field=field):
                manifest = self._manifest()
                hostile = _BehaviorString(underlying, spoofed)
                manifest[field] = hostile
                with self.assertRaises(ManifestError) as captured:
                    validate_manifest(manifest)
                self.assertEqual(
                    str(captured.exception), f"manifest.{field} must be a string"
                )
                self.assertNotIn(_BehaviorString.marker, str(captured.exception))
                self.assertEqual(hostile.callback_count, 0)

    def test_builder_canonicalizes_nested_validated_strings_to_builtins(self) -> None:
        digest = "sha256:" + "b" * 64
        observation = self._provider_observation(digest)
        nested = _BehaviorString("provider-epoch-1", "provider-epoch-1")
        observation["provider_epoch"]["value"] = nested

        manifest = self._manifest(provider_observation=observation)

        projected = manifest["provider_observation"]["provider_epoch"]["value"]
        self.assertIs(type(projected), str)
        self.assertEqual(projected, "provider-epoch-1")

    def test_validate_manifest_returns_a_deep_builtin_snapshot(self) -> None:
        manifest = self._manifest()

        validated = validate_manifest(manifest)

        self.assertEqual(validated, manifest)
        self.assertIsNot(validated, manifest)
        self.assertIs(type(validated), dict)
        self.assertIs(type(validated["provider_observation"]), dict)
        self.assertIs(
            type(validated["provider_observation"]["catalog_snapshot"]),
            dict,
        )

    def test_validate_manifest_validates_the_returned_snapshot(self) -> None:
        manifest = _SnapshotChangingManifest(self._manifest())

        with self.assertRaisesRegex(ManifestError, "manifest.model is invalid"):
            validate_manifest(manifest)

    def test_validate_manifest_rejects_nested_behavior_bearing_digest(self) -> None:
        manifest = self._manifest()
        hostile = _BehaviorString(
            "sha256:" + "0" * 64,
            "sha256:" + "b" * 64,
        )
        manifest["provider_observation"]["catalog_snapshot"]["digest"] = hostile

        with self.assertRaises(ManifestError) as captured:
            validate_manifest(manifest)

        self.assertEqual(
            str(captured.exception),
            "Stage D manifest contains a non-JSON scalar",
        )
        self.assertNotIn(_BehaviorString.marker, str(captured.exception))
        self.assertEqual(hostile.callback_count, 0)

    def test_validate_manifest_does_not_invoke_nested_string_conversion(self) -> None:
        manifest = self._manifest()
        hostile = _ThrowingString("sha256:" + "0" * 64)
        manifest["provider_observation"]["catalog_snapshot"]["digest"] = hostile

        with self.assertRaises(ManifestError) as captured:
            validate_manifest(manifest)

        self.assertEqual(
            str(captured.exception),
            "Stage D manifest contains a non-JSON scalar",
        )
        self.assertNotIn(_ThrowingString.marker, str(captured.exception))
        self.assertEqual(hostile.callback_count, 0)

    def test_builder_rejects_independent_auth_route_digest_drift(self) -> None:
        with self.assertRaisesRegex(
            ManifestError, "manifest auth route contract digest drifted"
        ):
            self._manifest(auth_route_contract_digest="sha256:" + "0" * 64)

    def test_validate_manifest_rejects_post_build_auth_route_digest_tamper(self) -> None:
        manifest = self._manifest()
        manifest["auth_route_contract_digest"] = "sha256:" + "0" * 64

        with self.assertRaisesRegex(
            ManifestError, "manifest auth route contract digest drifted"
        ):
            validate_manifest(manifest)

    def test_runtime_artifacts_accept_one_valid_e3_auth_route(self) -> None:
        packet, artifacts = self._runtime_packet_and_artifacts()
        result = self._validate_runtime(packet, artifacts)
        self.assertEqual(
            result["auth_route_contract_digest"],
            packet["auth_route_contract_digest"],
        )

    def test_runtime_auth_mode_metadata_and_home_drift_are_rejected(self) -> None:
        for field, replacement in (
            ("auth_mode", "api_key"),
            ("auth_metadata_digest", "sha256:" + "0" * 64),
            ("provider_home_digest", "sha256:" + "0" * 64),
        ):
            packet, artifacts = self._runtime_packet_and_artifacts()
            packet[field] = replacement
            with self.subTest(field=field), self.assertRaisesRegex(
                ManifestError, f"runtime auth route {field} drifted"
            ):
                self._validate_runtime(packet, artifacts)

    def test_runtime_configuration_route_digest_cross_binding_is_rejected(self) -> None:
        packet, artifacts = self._runtime_packet_and_artifacts()
        artifacts["configuration"]["auth_route_contract_digest"] = "sha256:" + "0" * 64
        packet["configuration_digest"] = canonical_runtime_artifact_digest(
            artifacts["configuration"]
        )
        with self.assertRaisesRegex(ManifestError, "configuration auth route binding drifted"):
            self._validate_runtime(packet, artifacts)

    def test_config_example_contains_one_secret_free_exact_e3_route(self) -> None:
        config = json.loads(CONFIG_EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(config["e4_downstream_candidate_schema_version"], 3)
        route = validate_auth_route_contract(config["auth_route_contract"])
        self.assertEqual(config["credential_material"], "excluded")
        self.assertEqual(config["auth_metadata_digest"], route["auth_metadata_digest"])
        self.assertEqual(config["provider_home_digest"], route["provider_home_digest"])
        self.assertEqual(config["auth_route_contract_digest"], route["self_digest"])
        serialized = json.dumps(config, sort_keys=True).lower()
        for token_shape in ("bearer ", "sk-", "access_token", "refresh_token", "id_token"):
            with self.subTest(token_shape=token_shape):
                self.assertNotIn(token_shape, serialized)


class DormantE4ManifestTests(unittest.TestCase):
    def test_explicit_e4_v2_manifest_entrypoints_are_generation_closed(self) -> None:
        _packet, context, _expected_scope = _dormant_packet_case("screen")
        candidate = context["manifest"]
        self.assertEqual(validate_e4_manifest_v2(candidate), candidate)
        self.assertEqual(
            parse_e4_manifest_v2(dormant_e4_manifest_canonical_bytes(candidate)),
            candidate,
        )
        historical = dict(candidate, experiment_generation=E3_SOL_HIGH_GENERATION)
        with self.assertRaises(ManifestError):
            validate_e4_manifest_v2(historical)

    def test_each_phase_manifest_is_closed_and_execution_locked(self) -> None:
        for phase in ("canary", "screen", "formal"):
            _packet, context, _expected_scope = _dormant_packet_case(phase)
            result = validate_dormant_e4_manifest(context["manifest"])
            with self.subTest(phase=phase):
                self.assertEqual(result["authorization_phase"], phase)
                self.assertIs(result["execution_locked"], True)
                if phase == "canary":
                    self.assertIsNone(result["schedule_digest"])
                elif phase == "formal":
                    self.assertIsNone(result["ledger_header_digest"])
                else:
                    self.assertIsNotNone(result["schedule_digest"])
                    self.assertIsNotNone(result["ledger_header_digest"])

    def test_manifest_rejects_e3_phase_and_type_drift_even_when_resigned(self) -> None:
        _packet, context, _expected_scope = _dormant_packet_case("screen")
        manifest = dict(context["manifest"])
        mutations = (
            ("experiment_generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e3"),
            ("authorization_phase", "canary"),
            ("schema_version", True),
            ("execution_locked", 1),
            ("schedule_digest", None),
            ("ledger_header_digest", None),
        )
        for field, replacement in mutations:
            candidate = dict(manifest)
            candidate[field] = replacement
            body = {
                key: item for key, item in candidate.items() if key != "self_digest"
            }
            candidate["self_digest"] = "sha256:" + hashlib.sha256(
                json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            with self.subTest(field=field), self.assertRaises(ManifestError):
                validate_dormant_e4_manifest(candidate)

    def test_manifest_canonical_parser_round_trips_and_rejects_duplicate_json(self) -> None:
        _packet, context, _expected_scope = _dormant_packet_case("screen")
        manifest = context["manifest"]
        canonical = dormant_e4_manifest_canonical_bytes(manifest)
        self.assertEqual(parse_dormant_e4_manifest(canonical), manifest)
        duplicate = canonical.replace(
            b'"schema_version":1', b'"schema_version":1,"schema_version":1', 1
        )
        noncanonical = canonical.replace(
            b'"schema_version":1', b'"schema_version": 1', 1
        )
        for payload in (duplicate, noncanonical):
            with self.subTest(payload=payload[:80]), self.assertRaises(ManifestError):
                parse_dormant_e4_manifest(payload)

    def test_manifest_rejects_behavior_bearing_values_without_callbacks(self) -> None:
        _packet, context, _expected_scope = _dormant_packet_case("screen")
        manifest = dict(context["manifest"])
        hostile = _BehaviorString(
            "sha256:" + "0" * 64, str(manifest["source_digest"])
        )
        manifest["source_digest"] = hostile
        with self.assertRaises(ManifestError):
            validate_dormant_e4_manifest(manifest)
        self.assertEqual(hostile.callback_count, 0)


if __name__ == "__main__":
    unittest.main()
