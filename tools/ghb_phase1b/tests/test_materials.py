from __future__ import annotations

import json
import math
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.materials import (
    MaterialsError,
    canonical_material_bytes,
    canonical_material_digest,
    load_materials_template,
    validate_materials_draft,
    validate_dormant_e4_materials,
    validate_e4_materials_v3,
)
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.network_policy import network_policy_digest, network_policy_record
from tools.ghb_phase1b.egress_guard import egress_guard_digest, egress_guard_record
from tools.ghb_phase1b.tests.test_authorization_packet import _dormant_packet_case


TEMPLATE = Path(__file__).parents[3] / "docs/evidence/20260804-ghb-stage-d-canary-materials-template.json"
CONFIG_EXAMPLE = Path(__file__).parents[1] / "config.example.json"
E3_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
AUTH_ROUTE_DIGEST = (
    "sha256:637201adbc77e768b0b3843d7f08278be5fb5443c4294665bba5f0e600351759"
)


def _route_digest(value: dict[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return canonical_material_digest(body)


def _valid_e3_materials() -> dict[str, object]:
    value = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    value["identity"]["experiment_generation"] = E3_GENERATION
    value["identity"]["stage_d_source_digest"] = stage_d_source_digest(Path.cwd())
    route = {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": E3_GENERATION,
        "provider_id": "openai",
        "endpoint_contract_digest": value["contracts"]["endpoint"]["digest"],
        "auth_mode": "chatgpt",
        "auth_metadata_digest": AUTH_METADATA_DIGEST,
        "provider_home_digest": value["runtime"]["codex_home_digest"],
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": AUTH_ROUTE_DIGEST,
    }
    value["contracts"]["auth_route"] = {
        "artifact": route,
        "digest": AUTH_ROUTE_DIGEST,
    }
    configuration = value["contracts"]["configuration"]["artifact"]
    configuration["experiment_generation"] = E3_GENERATION
    configuration["auth_route_contract_digest"] = AUTH_ROUTE_DIGEST
    policy = network_policy_record(auth_route_contract=route)
    guard = egress_guard_record(auth_route_contract=route)
    configuration["network_policy"] = policy
    configuration["network_policy_digest"] = network_policy_digest(policy)
    configuration["egress_guard"] = guard
    configuration["egress_guard_digest"] = egress_guard_digest(guard)
    value["contracts"]["configuration"]["digest"] = canonical_material_digest(configuration)
    value["runtime"]["approved_argv"].extend(
        [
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
    )
    return value


def _rebind_auth_route(value: dict[str, object]) -> None:
    route = value["contracts"]["auth_route"]["artifact"]
    route["endpoint_contract_digest"] = value["contracts"]["endpoint"]["digest"]
    route["provider_home_digest"] = value["runtime"]["codex_home_digest"]
    route["self_digest"] = _route_digest(route)
    value["contracts"]["auth_route"]["digest"] = route["self_digest"]
    configuration = value["contracts"]["configuration"]["artifact"]
    configuration["auth_route_contract_digest"] = route["self_digest"]
    policy = network_policy_record(auth_route_contract=route)
    guard = egress_guard_record(auth_route_contract=route)
    configuration["network_policy"] = policy
    configuration["network_policy_digest"] = network_policy_digest(policy)
    configuration["egress_guard"] = guard
    configuration["egress_guard_digest"] = egress_guard_digest(guard)
    value["contracts"]["configuration"]["digest"] = canonical_material_digest(configuration)
    argv = value["runtime"]["approved_argv"]
    argv[argv.index("--endpoint-contract-digest") + 1] = route["endpoint_contract_digest"]
    argv[argv.index("--provider-home-digest") + 1] = route["provider_home_digest"]
    argv[argv.index("--auth-route-contract-digest") + 1] = route["self_digest"]


class MaterialsTests(unittest.TestCase):
    def test_historical_materials_ignore_public_route_validator_poison(self) -> None:
        from tools.ghb_phase1b import materials as materials_module

        with mock.patch.object(
            materials_module,
            "validate_auth_route_contract",
            side_effect=AssertionError("historical materials called mutable public route validator"),
            create=True,
        ):
            result = validate_materials_draft(_valid_e3_materials())
        self.assertEqual(result["identity"]["experiment_generation"], E3_GENERATION)

    def test_historical_e3_v1_materials_do_not_follow_a_future_live_alias(self) -> None:
        with mock.patch.dict(
            validate_materials_draft.__globals__,
            {
                "_EXPECTED_EXPERIMENT_GENERATION": (
                    "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
                )
            },
        ):
            try:
                result = validate_materials_draft(_valid_e3_materials())
            except MaterialsError:
                result = None
        self.assertEqual(
            (
                result["identity"]["experiment_generation"]
                if type(result) is dict
                else None
            ),
            "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        )

    def test_config_example_adds_only_locked_non_secret_e4_placeholders(self) -> None:
        config = json.loads(CONFIG_EXAMPLE.read_text(encoding="utf-8"))
        draft = config["dormant_e4_runtime_draft"]
        self.assertEqual(draft["status"], "prepared-not-authorized")
        self.assertIs(draft["execution_locked"], True)
        self.assertEqual(draft["provider_calls"], 0)
        serialized = json.dumps(draft, sort_keys=True).lower()
        for forbidden in (
            "sk-",
            "bearer ",
            "current_pass",
            "freshness",
            "backend",
            "backend_identity",
            "backend identity",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, serialized)

    def test_dormant_e4_materials_cross_bind_readiness_risk_and_decisions_without_secrets(self) -> None:
        from tools.ghb_phase1b.tests.test_readiness_manifest import (
            _bind_packet_to_readiness_manifest,
            _e4_manifest,
        )
        from tools.ghb_phase1b.tests.test_route_readiness import _e4_readiness

        packet, context, scope = _dormant_packet_case("screen")
        route = _e4_readiness()
        phase_manifest = context["manifest"]
        route["auth_route_contract_digest"] = phase_manifest["auth_route_contract_digest"]
        route["network_policy_digest"] = phase_manifest["network_policy_digest"]
        route["egress_guard_digest"] = phase_manifest["egress_guard_digest"]
        body = {key: item for key, item in route.items() if key != "digest"}
        route["digest"] = canonical_material_digest(body)
        readiness = _e4_manifest()
        readiness.update(
            {
                "source_digest": phase_manifest["source_digest"],
                "route_readiness_digest": route["digest"],
                "auth_route_contract_digest": phase_manifest["auth_route_contract_digest"],
                "network_policy_digest": phase_manifest["network_policy_digest"],
                "egress_guard_digest": phase_manifest["egress_guard_digest"],
            }
        )
        readiness["digest"] = canonical_material_digest(
            {key: item for key, item in readiness.items() if key != "digest"}
        )
        packet, context, scope = _bind_packet_to_readiness_manifest(
            packet, context, str(readiness["digest"])
        )
        value = {
            "authorization_packet": packet,
            "validation_context": context,
            "route_readiness": route,
            "readiness_manifest": readiness,
        }
        result = validate_e4_materials_v3(
            value,
            expected_authorization_scope_digest=scope,
            verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
        )
        self.assertEqual(result["status"], "prepared-not-authorized")
        self.assertIs(result["execution_locked"], True)
        self.assertEqual(result["operator_risk_acceptance_digest"], packet["operator_risk_acceptance_digest"])
        self.assertEqual(result["decision_contracts_digest"], packet["decision_contracts_digest"])
        self.assertNotIn("provider_freshness", result)
        self.assertNotIn("backend_identity", result)

        secret = json.loads(json.dumps(value))
        secret["validation_context"]["credential"] = "sk-task7-secret-corpus"
        with self.assertRaises(MaterialsError):
            validate_dormant_e4_materials(
                secret,
                expected_authorization_scope_digest=scope,
                verification_time_utc=datetime(2026, 8, 9, 0, 8, tzinfo=timezone.utc),
            )

    def setUp(self) -> None:
        source_digest = stage_d_source_digest(Path.cwd())
        fixture_head = json.loads(TEMPLATE.read_text(encoding="utf-8"))["identity"][
            "runtime_implementation_head"
        ]
        self._source_at_commit = mock.patch(
            "tools.ghb_phase1b.materials._stage_d_source_digest_at_commit",
            side_effect=lambda commit: (
                source_digest if commit == fixture_head else "sha256:" + "0" * 64
            ),
        )
        self._source_at_commit.start()

    def tearDown(self) -> None:
        self._source_at_commit.stop()

    def test_draft_validation_is_credential_free(self) -> None:
        with mock.patch(
            "tools.ghb_phase1b.materials.digest_codex_home",
            side_effect=AssertionError("draft validation must not read Home bytes"),
        ):
            value = validate_materials_draft(_valid_e3_materials())
            self.assertEqual(value["status"], "prepared-not-authorized")

    def test_materials_reject_behavior_bearing_json_subclasses_before_callbacks(self) -> None:
        class _BehaviorDict(dict[str, object]):
            marker = "attacker-material-mapping-callback-must-not-leak"

            def __init__(self, value: dict[str, object]) -> None:
                super().__init__(value)
                self.callback_count = 0

            def __iter__(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__iter__()

            def items(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().items()

            def __getitem__(self, key):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__getitem__(key)

        class _BehaviorList(list[object]):
            marker = "attacker-material-list-callback-must-not-leak"

            def __init__(self, value: list[object]) -> None:
                super().__init__(value)
                self.callback_count = 0

            def __iter__(self):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__iter__()

            def __getitem__(self, key):  # type: ignore[no-untyped-def]
                self.callback_count += 1
                return super().__getitem__(key)

        class _BehaviorString(str):
            marker = "attacker-material-scalar-callback-must-not-leak"

            def __new__(cls, value: str):  # type: ignore[no-untyped-def]
                result = super().__new__(cls, value)
                result.callback_count = 0
                return result

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

            def __ne__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__ne__(other)

            def lower(self) -> str:
                self.callback_count += 1
                return super().lower()

            __hash__ = str.__hash__

        root_mapping = _BehaviorDict(_valid_e3_materials())
        nested_mapping_value = _valid_e3_materials()
        nested_mapping = _BehaviorDict(nested_mapping_value["contracts"])
        nested_mapping_value["contracts"] = nested_mapping
        nested_list_value = _valid_e3_materials()
        nested_list = _BehaviorList(nested_list_value["runtime"]["approved_argv"])
        nested_list_value["runtime"]["approved_argv"] = nested_list
        nested_scalar_value = _valid_e3_materials()
        nested_scalar = _BehaviorString("gpt-5.6-sol")
        nested_scalar_value["identity"]["model"] = nested_scalar
        attacks = (
            ("root-mapping", root_mapping, root_mapping),
            ("nested-mapping", nested_mapping_value, nested_mapping),
            ("nested-list", nested_list_value, nested_list),
            ("nested-scalar", nested_scalar_value, nested_scalar),
        )
        for name, value, hostile in attacks:
            with self.subTest(name=name):
                captured: MaterialsError | None = None
                try:
                    validate_materials_draft(value)
                except MaterialsError as error:
                    captured = error
                self.assertEqual(hostile.callback_count, 0)
                self.assertIsNotNone(captured)
                self.assertEqual(
                    str(captured),
                    "materials input is not exact built-in JSON",
                )
                self.assertNotIn(hostile.marker, str(captured))

    def test_canonical_material_digest_is_deterministic_and_rejects_nan(self) -> None:
        first = {"b": 2, "a": ["x", 1]}
        second = {"a": ["x", 1], "b": 2}
        self.assertEqual(canonical_material_bytes(first), canonical_material_bytes(second))
        self.assertEqual(canonical_material_digest(first), canonical_material_digest(second))
        with self.assertRaises(MaterialsError):
            canonical_material_bytes({"value": math.nan})

    def test_valid_e3_materials_are_a_non_authorizing_draft(self) -> None:
        value = _valid_e3_materials()
        result = validate_materials_draft(value)
        self.assertEqual(result["status"], "prepared-not-authorized")
        self.assertEqual(result["identity"]["stage_d_source_digest"], stage_d_source_digest(Path.cwd()))
        self.assertEqual(
            result["contracts"]["configuration"]["artifact"]["auth_route_contract_digest"],
            result["contracts"]["auth_route"]["artifact"]["self_digest"],
        )
        self.assertFalse(result["authorization_drafts"]["canary"]["user_authorized"])
        self.assertIsNone(result["authorization_drafts"]["canary"]["authorization_scope_digest"])

    def test_materials_reject_semantic_argv_route_drift_with_a_rebuilt_digest(self) -> None:
        value = _valid_e3_materials()
        argv = value["runtime"]["approved_argv"]
        route = dict(value["contracts"]["auth_route"]["artifact"])
        route["connect_host"] = "api.openai.com"
        route["self_digest"] = _route_digest(route)
        argv[argv.index("--connect-host") + 1] = "api.openai.com"
        argv[argv.index("--auth-route-contract-digest") + 1] = route["self_digest"]

        with self.assertRaisesRegex(MaterialsError, "approved argv Auth Route"):
            validate_materials_draft(value)

    def test_missing_fourth_contract_is_rejected(self) -> None:
        value = _valid_e3_materials()
        del value["contracts"]["auth_route"]
        with self.assertRaisesRegex(MaterialsError, "endpoint/configuration/resource/auth_route"):
            validate_materials_draft(value)

    def test_configuration_auth_route_digest_mismatch_is_rejected(self) -> None:
        value = _valid_e3_materials()
        configuration = value["contracts"]["configuration"]["artifact"]
        configuration["auth_route_contract_digest"] = "sha256:" + "f" * 64
        value["contracts"]["configuration"]["digest"] = canonical_material_digest(configuration)
        with self.assertRaisesRegex(MaterialsError, "configuration auth route digest"):
            validate_materials_draft(value)

    def test_e2_auth_route_object_is_rejected_after_digest_recomputation(self) -> None:
        value = _valid_e3_materials()
        route = value["contracts"]["auth_route"]["artifact"]
        route["experiment_generation"] = "ghb-stage-d-g10-gpt-5p6-sol-high-e2"
        route["self_digest"] = _route_digest(route)
        value["contracts"]["auth_route"]["digest"] = route["self_digest"]
        configuration = value["contracts"]["configuration"]["artifact"]
        configuration["auth_route_contract_digest"] = route["self_digest"]
        value["contracts"]["configuration"]["digest"] = canonical_material_digest(configuration)
        with self.assertRaisesRegex(MaterialsError, "auth route contract is invalid"):
            validate_materials_draft(value)

    def test_contract_digest_drift_is_rejected(self) -> None:
        value = _valid_e3_materials()
        value["contracts"]["configuration"]["artifact"] = {
            "record_type": "stage_d_configuration_contract_v1",
            "model": "gpt-5.6-sol",
        }
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_contract_semantics_reject_secret_like_and_wrong_shape_artifacts(self) -> None:
        value = _valid_e3_materials()
        value["contracts"]["endpoint"]["artifact"] = {"client_secret": "opaque"}
        value["contracts"]["endpoint"]["digest"] = canonical_material_digest(
            value["contracts"]["endpoint"]["artifact"]
        )
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_conditional_provider_observation_is_explicit(self) -> None:
        value = _valid_e3_materials()
        endpoint = {
            "record_type": "stage_d_endpoint_contract_v2",
            "endpoint": "openai-public-api-v1",
            "protocol": "stage-d-bridge-v1",
            "provider_id": "openai",
            "provider_observation": {
                "provider_epoch": {
                    "availability": "unavailable",
                    "value": None,
                    "source": "openai-public-surface-does-not-expose-immutable-epoch",
                },
                "catalog_snapshot": {
                    "availability": "operator_observed",
                    "id": None,
                    "digest": "sha256:" + "0" * 64,
                    "observed_at_utc": "2026-08-04T09:26:57.138116Z",
                    "source": "operator-observed",
                },
            },
            "profile_validity": {
                "valid_from_utc": "2026-08-04T14:00:00Z",
                "expires_at_utc": "2027-08-04T14:00:00Z",
                "semantics": "local-profile-administrative-window",
            },
            "credential_material": "excluded",
        }
        value["contracts"]["endpoint"]["artifact"] = endpoint
        value["contracts"]["endpoint"]["digest"] = canonical_material_digest(endpoint)
        value["contracts"]["configuration"]["artifact"]["endpoint_contract_digest"] = value[
            "contracts"
        ]["endpoint"]["digest"]
        _rebind_auth_route(value)
        result = validate_materials_draft(value)
        self.assertEqual(
            result["contracts"]["endpoint"]["artifact"]["provider_observation"]["provider_epoch"]["availability"],
            "unavailable",
        )

    def test_provider_epoch_literal_placeholder_is_rejected(self) -> None:
        value = _valid_e3_materials()
        endpoint = {
            "record_type": "stage_d_endpoint_contract_v2",
            "endpoint": "openai-public-api-v1",
            "protocol": "stage-d-bridge-v1",
            "provider_id": "openai",
            "provider_observation": {
                "provider_epoch": "unavailable",
                "catalog_snapshot": {
                    "availability": "unavailable",
                    "id": None,
                    "digest": None,
                    "observed_at_utc": None,
                },
            },
            "profile_validity": {
                "valid_from_utc": "2026-08-04T14:00:00Z",
                "expires_at_utc": "2027-08-04T14:00:00Z",
                "semantics": "local-profile-administrative-window",
            },
            "credential_material": "excluded",
        }
        value["contracts"]["endpoint"]["artifact"] = endpoint
        value["contracts"]["endpoint"]["digest"] = canonical_material_digest(endpoint)
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["contracts"]["endpoint"]["artifact"] = {
            "record_type": "unexpected",
            "endpoint": "logical-endpoint",
        }
        value["contracts"]["endpoint"]["digest"] = canonical_material_digest(
            value["contracts"]["endpoint"]["artifact"]
        )
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_token_accounting_does_not_allow_estimation_or_wall_time(self) -> None:
        value = _valid_e3_materials()
        value["runtime"]["token_accounting"] = {
            "mode": "unavailable",
            "source": "wall-time-estimate",
            "estimation_allowed": False,
            "missing_usage_action": "record-unavailable",
        }
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["runtime"]["token_accounting"] = {
            "mode": "measured",
            "source": "provider-explicit-usage-channel",
            "estimation_allowed": True,
            "missing_usage_action": "stop",
        }
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_fixed_generation_schedule_and_hard_stops_are_closed(self) -> None:
        value = _valid_e3_materials()
        value["identity"]["experiment_generation"] = "wrong-generation"
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_populated_argv_is_closed_and_bound_to_runtime_digests(self) -> None:
        mutations = (
            (0, "/bin/sh"),
            (7, "sha256:" + "0" * 64),
            (9, "sha256:" + "0" * 64),
            (11, "900"),
            (13, "latest"),
            (15, "max"),
        )
        for index, replacement in mutations:
            value = _valid_e3_materials()
            value["runtime"]["approved_argv"][index] = replacement
            with self.subTest(index=index):
                with self.assertRaises(MaterialsError):
                    validate_materials_draft(value)

        value = _valid_e3_materials()
        value["runtime"]["provider_home"]["digest"] = "sha256:" + "0" * 64
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["runtime"]["outer_executable_digest"] = "sha256:" + "0" * 64
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_populated_argv_rejects_unresolved_cli_or_home_paths(self) -> None:
        for index, replacement in ((3, "/bin/sh"), (5, "/")):
            value = _valid_e3_materials()
            value["runtime"]["approved_argv"][index] = replacement
            with self.subTest(index=index):
                with self.assertRaises(MaterialsError):
                    validate_materials_draft(value)

    def test_runtime_route_cannot_be_unpopulated(self) -> None:
        mutations = {
            "approved_argv": None,
            "outer_executable_digest": None,
            "codex_binary_digest": None,
            "codex_home_digest": None,
        }
        for field, replacement in mutations.items():
            value = _valid_e3_materials()
            value["runtime"][field] = replacement
            with self.subTest(field=field):
                with self.assertRaises(MaterialsError):
                    validate_materials_draft(value)

        value = _valid_e3_materials()
        value["runtime"]["provider_home"]["digest"] = None
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_draft_route_paths_must_be_structurally_safe(self) -> None:
        mutations = (
            (1, "relative/codex_bridge.py"),
            (1, str(Path.cwd() / "tools/ghb_phase1b" / ".." / "codex_bridge.py")),
            (3, "relative/codex.js"),
            (5, "/"),
        )
        for index, replacement in mutations:
            value = _valid_e3_materials()
            value["runtime"]["approved_argv"][index] = replacement
            with self.subTest(index=index):
                with self.assertRaises(MaterialsError):
                    validate_materials_draft(value)

    def test_hard_stops_explicitly_require_external_authority_deployment(self) -> None:
        value = _valid_e3_materials()
        self.assertIn(
            "missing external Completion Authority deployment evidence and cross-UID/GID probe/prepare/commit/verify/abort/restart/reject matrix",
            value["hard_stops"],
        )

        value = _valid_e3_materials()
        value["runtime"]["schedule_digests"]["extra"] = value["runtime"]["schedule_digests"]["screen"]
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["hard_stops"] = value["hard_stops"][:-1]
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_materials_draft_keeps_authorization_id_empty(self) -> None:
        value = _valid_e3_materials()
        value["authorization_drafts"]["canary"]["authorization_id"] = "draft-id"
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_identity_and_schedule_digests_are_bound(self) -> None:
        value = _valid_e3_materials()
        value["identity"]["runtime_implementation_head"] = "0" * 40
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["identity"]["runtime_implementation_head"] = "31b4e9cdaf368c38615dc8a818350b59ac6ea64b"
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["identity"]["stage_d_source_digest"] = "sha256:" + "0" * 64
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["runtime"]["schedule_digests"]["screen"] = "sha256:" + "0" * 64
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_authorization_or_secret_material_is_rejected(self) -> None:
        value = _valid_e3_materials()
        value["authorization_drafts"]["canary"]["user_authorized"] = True
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

        value = _valid_e3_materials()
        value["runtime"]["provider_home"]["api_key"] = "sk-test"
        with self.assertRaises(MaterialsError):
            validate_materials_draft(value)

    def test_loader_rejects_non_object_json(self) -> None:
        path = TEMPLATE.with_name(".materials-invalid-test.json")
        path.write_text(json.dumps(["not-an-object"]), encoding="utf-8")
        try:
            with self.assertRaises(MaterialsError):
                load_materials_template(path)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
