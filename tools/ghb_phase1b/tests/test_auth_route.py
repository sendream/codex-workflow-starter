from __future__ import annotations

import hashlib
import json
import unittest
from collections.abc import Callable, Iterator, Mapping
from unittest import mock

from tools.ghb_phase1b.auth_route import (
    AuthRouteError,
    auth_route_contract_digest,
    build_historical_e3_auth_route_contract_v1 as build_auth_route_contract,
    build_e4_auth_route_contract_v2,
    parse_historical_e3_auth_route_contract_v1,
    parse_historical_auth_route_contract,
    validate_e4_auth_route_contract_v2,
    validate_dormant_e4_auth_route_contract,
    validate_historical_e3_auth_route_contract_v1 as validate_auth_route_contract,
)


_AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
_ENDPOINT_DIGEST = "sha256:" + "1" * 64
_PROVIDER_HOME_DIGEST = "sha256:" + "2" * 64
_ROUTE_DIGEST = (
    "sha256:8389165bc6585e33cb03d3428c67c077a35583b65e12b105877888ecd1833f8a"
)


def _valid_auth_metadata() -> dict[str, object]:
    return {
        "record_type": "stage_d_codex_auth_metadata_v1",
        "auth_contract_id": "codex-cli-0.146.0-chatgpt",
        "auth_mode": "chatgpt",
        "auth_metadata_digest": _AUTH_METADATA_DIGEST,
    }


def _valid_contract() -> dict[str, object]:
    return {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "provider_id": "openai",
        "endpoint_contract_digest": _ENDPOINT_DIGEST,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": _AUTH_METADATA_DIGEST,
        "provider_home_digest": _PROVIDER_HOME_DIGEST,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": _ROUTE_DIGEST,
    }


def _valid_e4_contract() -> dict[str, object]:
    value = _valid_contract()
    value.update(
        {
            "record_type": "stage_d_auth_egress_route_contract_v2",
            "contract_id": "stage-d-chatgpt-route-v2",
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        }
    )
    return _replace_self_digest(value)


def _replace_self_digest(value: dict[str, object]) -> dict[str, object]:
    body = dict(value)
    body.pop("self_digest", None)
    encoded = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    value["self_digest"] = "sha256:" + hashlib.sha256(encoded).hexdigest()
    return value


def _replace_auth_metadata_digest(value: dict[str, object]) -> dict[str, object]:
    projection = {
        field: value[field]
        for field in ("record_type", "auth_contract_id", "auth_mode")
    }
    encoded = json.dumps(
        projection,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    value["auth_metadata_digest"] = "sha256:" + hashlib.sha256(encoded).hexdigest()
    return value


class _LookupFailureMapping(Mapping[str, object]):
    def __init__(self, keys: tuple[str, ...]) -> None:
        self._keys = keys

    def __getitem__(self, key: str) -> object:
        raise RuntimeError("controlled-sensitive-callback-text")

    def __iter__(self) -> Iterator[str]:
        return iter(self._keys)

    def __len__(self) -> int:
        return len(self._keys)


class AuthRouteTests(unittest.TestCase):
    def test_reopened_historical_apis_keep_exact_signatures_and_future_selector_split(self) -> None:
        import inspect
        from tools.ghb_phase1b import auth_route as route_module
        from tools.ghb_phase1b import authorization as authorization_module
        from tools.ghb_phase1b import coordinator as coordinator_module
        from tools.ghb_phase1b import generation_contract as generation_module
        from tools.ghb_phase1b import live_boundary as boundary_module
        from tools.ghb_phase1b import manifest as manifest_module
        from tools.ghb_phase1b import transport_canary as transport_module
        from tools.ghb_phase1b.tests import (
            test_stage_d_security_regressions as security_regression_module,
        )

        self.assertEqual(
            (
                route_module.AUTH_ROUTE_RECORD_TYPE,
                route_module.AUTH_ROUTE_CONTRACT_ID,
                route_module.AUTH_ROUTE_EXPERIMENT_GENERATION,
            ),
            (
                "stage_d_auth_egress_route_contract_v1",
                "stage-d-chatgpt-route-v1",
                generation_module.E3_SOL_HIGH_GENERATION,
            ),
        )
        self.assertIs(
            route_module.build_auth_route_contract,
            route_module.build_historical_e3_auth_route_contract_v1,
        )
        self.assertIs(
            route_module.validate_auth_route_contract,
            route_module.validate_historical_e3_auth_route_contract_v1,
        )
        self.assertIs(
            authorization_module.validate_authorization_packet,
            authorization_module.validate_historical_e3_authorization_packet_v1,
        )
        self.assertIs(
            manifest_module.validate_manifest,
            manifest_module.validate_historical_e3_manifest_v1,
        )
        self.assertIs(
            boundary_module.validate_live_boundary,
            boundary_module.validate_historical_e3_live_boundary_v1,
        )
        self.assertIs(
            coordinator_module.run_screen,
            coordinator_module.run_historical_e3_screen_locked_v1,
        )
        self.assertIs(
            transport_module.run_transport_canary,
            transport_module.run_historical_e3_transport_canary_v2,
        )

        symbols = (
            (
                route_module,
                "build_historical_e3_auth_route_contract_v1",
                ("provider_id", "endpoint_contract_digest", "auth_metadata", "provider_home_digest"),
                0,
            ),
            (route_module, "validate_historical_e3_auth_route_contract_v1", ("value",), 0),
            (authorization_module, "validate_historical_e3_authorization_packet_v1", ("value",), 0),
            (manifest_module, "validate_historical_e3_manifest_v1", ("value",), 0),
            (
                boundary_module,
                "validate_historical_e3_live_boundary_v1",
                ("manifest", "authorization_packet", "adapter_argv"),
                0,
            ),
            (
                coordinator_module,
                "run_historical_e3_screen_locked_v1",
                (
                    "manifest",
                    "adapter",
                    "output_root",
                    "projection_factory",
                    "evaluation_factory",
                    "live_permit",
                    "source_root",
                    "transport_canary_report",
                ),
                5,
            ),
        )
        resolved: dict[str, Callable[..., object] | None] = {}
        for owner, name, expected_names, default_count in symbols:
            historical = getattr(owner, name, None)
            resolved[name] = historical
            with self.subTest(symbol=name):
                self.assertTrue(callable(historical), f"missing exact historical API: {name}")
                if not callable(historical):
                    continue
                parameters = tuple(inspect.signature(historical).parameters.values())
                self.assertEqual(tuple(parameter.name for parameter in parameters), expected_names)
                self.assertTrue(
                    all(parameter.kind is inspect.Parameter.KEYWORD_ONLY for parameter in parameters)
                    if len(parameters) != 1
                    else parameters[0].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
                )
                self.assertEqual(
                    sum(parameter.default is not inspect.Parameter.empty for parameter in parameters),
                    default_count,
                )

        if not all(callable(value) for value in resolved.values()):
            return

        historical_builder = resolved["build_historical_e3_auth_route_contract_v1"]
        historical_validator = resolved["validate_historical_e3_auth_route_contract_v1"]
        assert callable(historical_builder) and callable(historical_validator)
        e3 = historical_builder(
            provider_id="openai",
            endpoint_contract_digest=_ENDPOINT_DIGEST,
            auth_metadata=_valid_auth_metadata(),
            provider_home_digest=_PROVIDER_HOME_DIGEST,
        )
        e4 = build_e4_auth_route_contract_v2(
            provider_id="openai",
            endpoint_contract_digest=_ENDPOINT_DIGEST,
            auth_metadata=_valid_auth_metadata(),
            provider_home_digest=_PROVIDER_HOME_DIGEST,
        )
        exact_future_mapping = {
            "AUTH_ROUTE_RECORD_TYPE": route_module._DORMANT_E4_AUTH_ROUTE_RECORD_TYPE,
            "AUTH_ROUTE_CONTRACT_ID": route_module._DORMANT_E4_AUTH_ROUTE_CONTRACT_ID,
            "AUTH_ROUTE_EXPERIMENT_GENERATION": route_module._DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION,
            "build_auth_route_contract": route_module.build_e4_auth_route_contract_v2,
            "validate_auth_route_contract": route_module.validate_e4_auth_route_contract_v2,
        }
        with mock.patch.multiple(route_module, **exact_future_mapping):
            self.assertEqual(historical_validator(e3), e3)
            self.assertEqual(route_module.validate_auth_route_contract(e4), e4)
            with self.assertRaises(AuthRouteError):
                historical_validator(e4)
            with self.assertRaises(AuthRouteError):
                route_module.validate_auth_route_contract(e3)
            self.assertEqual(
                historical_builder(
                    provider_id="openai",
                    endpoint_contract_digest=_ENDPOINT_DIGEST,
                    auth_metadata=_valid_auth_metadata(),
                    provider_home_digest=_PROVIDER_HOME_DIGEST,
                ),
                e3,
            )

            caller_targets = (
                "tools.ghb_phase1b.tests.test_auth_route.AuthRouteTests.test_historical_network_policy_ignores_public_route_validator_poison",
                "tools.ghb_phase1b.tests.test_authorization_packet.AuthorizationPacketTests.test_historical_packet_validator_ignores_live_and_public_route_aliases",
                "tools.ghb_phase1b.tests.test_manifest.ManifestTests.test_historical_manifest_validator_ignores_live_and_public_route_aliases",
                "tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_historical_boundary_ignores_all_public_aliases_and_rejects_e4_schema",
                "tools.ghb_phase1b.tests.test_coordinator.CoordinatorTests.test_historical_screen_runner_remains_locked_when_public_runner_moves",
                "tools.ghb_phase1b.tests.test_adapter.AdapterTests.test_historical_adapter_fixture_ignores_public_route_builder_poison",
                "tools.ghb_phase1b.tests.test_codex_bridge.CodexBridgeTests.test_live_bridge_rebuild_uses_exact_historical_builder_not_public_alias",
                "tools.ghb_phase1b.tests.test_e4_phase_security_mutations.E4PhaseSecurityMutationTests.test_historical_issuer_uses_exact_validator_under_public_alias_poison",
                "tools.ghb_phase1b.tests.test_egress_guard.EgressGuardTests.test_historical_guard_ignores_public_route_validator_poison",
                "tools.ghb_phase1b.tests.test_external_execution_lock.ExternalExecutionLockTests.test_issuer_lock_precedes_exact_historical_validator_after_public_alias_moves",
                "tools.ghb_phase1b.tests.test_formal_hard_deny.FormalHardDenyTests.test_formal_deny_precedes_exact_historical_boundary_after_public_alias_moves",
                "tools.ghb_phase1b.tests.test_materials.MaterialsTests.test_historical_materials_ignore_public_route_validator_poison",
                "tools.ghb_phase1b.tests.test_readiness_manifest.ReadinessManifestTests.test_current_v2_validation_is_literal_e3_when_live_selector_moves",
                "tools.ghb_phase1b.tests.test_route_readiness.RouteReadinessTests.test_historical_readiness_builder_ignores_live_and_public_route_aliases",
                "tools.ghb_phase1b.tests.test_stage_d_security_regressions.StageDSecurityRegressionTests.test_complete_e3_route_flows_from_materials_through_the_bridge_validator_without_spawn",
            )
            import io

            with mock.patch.object(
                generation_module,
                "LIVE_SOL_HIGH_GENERATION",
                generation_module.E4_SOL_HIGH_GENERATION,
            ), mock.patch.object(
                authorization_module,
                "validate_authorization_packet",
                authorization_module.validate_e4_authorization_packet_v2,
            ), mock.patch.object(
                manifest_module,
                "validate_manifest",
                manifest_module.validate_e4_manifest_v2,
            ), mock.patch.object(
                boundary_module,
                "validate_live_boundary",
                boundary_module.validate_e4_boundary_candidate_v2,
            ), mock.patch.object(
                coordinator_module,
                "run_screen",
                coordinator_module.run_e4_downstream_candidate_v3,
            ), mock.patch.multiple(
                security_regression_module,
                build_auth_route_contract=route_module.build_e4_auth_route_contract_v2,
                validate_authorization_packet=authorization_module.validate_e4_authorization_packet_v2,
                validate_manifest=manifest_module.validate_e4_manifest_v2,
                validate_live_boundary=boundary_module.validate_e4_boundary_candidate_v2,
                create=True,
            ):
                stream = io.StringIO()
                result = unittest.TextTestRunner(stream=stream, verbosity=0).run(
                    unittest.defaultTestLoader.loadTestsFromNames(caller_targets)
                )
            self.assertTrue(result.wasSuccessful(), stream.getvalue())

    def test_historical_network_policy_ignores_public_route_validator_poison(self) -> None:
        from tools.ghb_phase1b import network_policy as network_policy_module

        with mock.patch.object(
            network_policy_module,
            "validate_auth_route_contract",
            side_effect=AssertionError("historical network policy called mutable public route validator"),
            create=True,
        ):
            try:
                policy = network_policy_module.network_policy_record(
                    auth_route_contract=_valid_contract()
                )
            except network_policy_module.NetworkPolicyError:
                policy = None
        self.assertIsNotNone(policy)
        assert policy is not None
        self.assertEqual(policy["auth_route_contract_digest"], _ROUTE_DIGEST)

    def test_public_route_call_graph_stays_split_when_live_selector_moves(self) -> None:
        from tools.ghb_phase1b import adapter as adapter_module
        from tools.ghb_phase1b import codex_bridge as codex_bridge_module
        from tools.ghb_phase1b import coordinator as coordinator_module
        from tools.ghb_phase1b import network_policy as network_policy_module
        from tools.ghb_phase1b import transport_canary as transport_canary_module
        from tools.ghb_phase1b.network_policy import (
            NetworkPolicyError,
            e4_network_policy_record_v3,
            network_policy_record,
        )
        from tools.ghb_phase1b.route_readiness import (
            parse_historical_route_readiness,
        )
        from tools.ghb_phase1b.tests.test_route_readiness import (
            _historical_e3_readiness,
        )

        e3 = _valid_contract()
        e4 = _valid_e4_contract()
        try:
            historical_contract = parse_historical_e3_auth_route_contract_v1(e3)
        except AuthRouteError:
            historical_contract = None
        self.assertEqual(historical_contract, e3)
        self.assertEqual(validate_e4_auth_route_contract_v2(e4), e4)
        with self.assertRaises(AuthRouteError):
            parse_historical_e3_auth_route_contract_v1(e4)
        with self.assertRaises(AuthRouteError):
            validate_e4_auth_route_contract_v2(e3)
        with mock.patch.object(
            network_policy_module,
            "validate_historical_e3_auth_route_contract_v1",
            wraps=validate_auth_route_contract,
        ) as historical_route, mock.patch(
            "tools.ghb_phase1b.auth_route.validate_e4_auth_route_contract_v2",
            wraps=validate_e4_auth_route_contract_v2,
        ) as current_route:
            historical_policy = network_policy_record(auth_route_contract=e3)
            try:
                current_policy = e4_network_policy_record_v3(
                    auth_route_contract=e4
                )
            except NetworkPolicyError:
                current_policy = None
        self.assertEqual(
            historical_policy["auth_route_contract_digest"], e3["self_digest"]
        )
        self.assertEqual(
            (
                current_policy["auth_route_contract_digest"]
                if type(current_policy) is dict
                else None
            ),
            e4["self_digest"],
        )
        self.assertEqual(historical_route.call_count, 1)
        self.assertEqual(current_route.call_count, 1)

        parser_globals = parse_historical_route_readiness.__globals__
        historical_readiness = _historical_e3_readiness()
        with mock.patch.object(
            adapter_module,
            "run_e4_locked_adapter_v3",
            side_effect=AssertionError("selector simulation called Adapter"),
        ) as adapter, mock.patch.object(
            codex_bridge_module,
            "run_codex_bridge",
            side_effect=AssertionError("selector simulation called Provider/API/model"),
        ) as provider, mock.patch.object(
            transport_canary_module,
            "run_transport_canary",
            side_effect=AssertionError("selector simulation called Canary"),
        ) as canary, mock.patch.object(
            coordinator_module,
            "run_screen",
            side_effect=AssertionError("selector simulation called Screen"),
        ) as screen, mock.patch.dict(
            parser_globals,
            {
                "LIVE_SOL_HIGH_GENERATION": (
                    "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
                )
            },
        ):
            try:
                parsed = parse_historical_route_readiness(historical_readiness)
            except ValueError:
                parsed = None
        self.assertEqual(parsed, historical_readiness)
        self.assertEqual(adapter.call_count, 0)
        self.assertEqual(provider.call_count, 0)
        self.assertEqual(canary.call_count, 0)
        self.assertEqual(screen.call_count, 0)

    def test_explicit_e3_history_and_e4_candidate_entrypoints_do_not_reinterpret_live(self) -> None:
        e4 = _valid_e4_contract()
        e3 = _valid_contract()
        self.assertEqual(validate_e4_auth_route_contract_v2(e4), e4)
        self.assertEqual(parse_historical_e3_auth_route_contract_v1(e3), e3)
        with self.assertRaises(AuthRouteError):
            validate_e4_auth_route_contract_v2(e3)
        with self.assertRaises(AuthRouteError):
            parse_historical_e3_auth_route_contract_v1(e4)
        built = build_e4_auth_route_contract_v2(
            provider_id="openai",
            endpoint_contract_digest=_ENDPOINT_DIGEST,
            auth_metadata=_valid_auth_metadata(),
            provider_home_digest=_PROVIDER_HOME_DIGEST,
        )
        self.assertEqual(built, e4)

    def test_e4_route_v2_is_dormant_and_e3_route_v1_is_historical(self) -> None:
        e4 = _valid_e4_contract()
        historical = _valid_contract()

        self.assertEqual(validate_dormant_e4_auth_route_contract(e4), e4)
        self.assertEqual(parse_historical_auth_route_contract(historical), historical)
        with self.assertRaises(AuthRouteError):
            validate_dormant_e4_auth_route_contract(historical)
        with self.assertRaises(AuthRouteError):
            parse_historical_auth_route_contract(e4)
        with self.assertRaises(AuthRouteError):
            validate_auth_route_contract(e4)

    def test_dormant_and_historical_routes_are_closed_and_canonical(self) -> None:
        for validator, baseline in (
            (validate_dormant_e4_auth_route_contract, _valid_e4_contract()),
            (parse_historical_auth_route_contract, _valid_contract()),
        ):
            with self.subTest(validator=validator.__name__, mutation="extra"):
                candidate = dict(baseline)
                candidate["execution_allowed"] = True
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validator(candidate)
            with self.subTest(validator=validator.__name__, mutation="digest"):
                candidate = dict(baseline)
                candidate["self_digest"] = "sha256:" + "0" * 64
                with self.assertRaises(AuthRouteError):
                    validator(candidate)

    def test_new_route_boundaries_reject_mapping_callbacks(self) -> None:
        hostile = _LookupFailureMapping(tuple(_valid_contract()))
        for validator in (
            validate_dormant_e4_auth_route_contract,
            parse_historical_auth_route_contract,
        ):
            with self.subTest(validator=validator.__name__):
                self._assert_callback_failure_is_normalized(lambda: validator(hostile))

    def _assert_callback_failure_is_normalized(
        self, callback: Callable[[], object]
    ) -> None:
        try:
            callback()
        except AuthRouteError as error:
            if str(error) != "Stage D auth route contract is invalid":
                raise self.failureException(
                    "public Mapping failure did not use the fixed error"
                ) from None
            if "controlled-sensitive-callback-text" in str(error):
                raise self.failureException(
                    "public Mapping failure disclosed callback text"
                ) from None
            return
        except Exception:
            raise self.failureException(
                "public Mapping callback failure was not normalized"
            ) from None
        self.fail("public Mapping callback failure was accepted")

    def test_builds_the_hand_checked_exact_e3_route(self) -> None:
        contract = build_auth_route_contract(
            provider_id="openai",
            endpoint_contract_digest=_ENDPOINT_DIGEST,
            auth_metadata=_valid_auth_metadata(),
            provider_home_digest=_PROVIDER_HOME_DIGEST,
        )

        self.assertEqual(contract, _valid_contract())
        self.assertEqual(contract["connect_host"], "chatgpt.com")
        self.assertIs(contract["path_enforced"], False)
        self.assertEqual(validate_auth_route_contract(contract), contract)

    def test_digest_matches_the_hand_checked_canonical_fixture(self) -> None:
        contract = _valid_contract()

        self.assertEqual(auth_route_contract_digest(contract), _ROUTE_DIGEST)
        contract["self_digest"] = "producer-supplied-value-is-not-trusted"
        self.assertEqual(auth_route_contract_digest(contract), _ROUTE_DIGEST)

    def test_missing_or_extra_fields_are_rejected(self) -> None:
        valid = _valid_contract()
        for field in tuple(valid):
            with self.subTest(missing=field):
                candidate = dict(valid)
                del candidate[field]
                if field != "self_digest":
                    _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

        candidate = _valid_contract()
        candidate["allowed_connect_hosts"] = ["chatgpt.com"]
        _replace_self_digest(candidate)
        with self.assertRaises(AuthRouteError):
            validate_auth_route_contract(candidate)

    def test_every_fixed_route_value_fails_closed_when_drifted(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("record_type", "stage_d_auth_egress_route_contract_v2"),
            ("contract_id", "stage-d-chatgpt-route-v2"),
            ("experiment_generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e2"),
            ("provider_id", "other-provider"),
            ("auth_mode", "api_key"),
            ("connect_host", "other.example"),
            ("connect_port", 8443),
            ("sni_host", "other.example"),
            ("path_observation", "/v1/responses"),
            ("path_enforced", True),
            ("credential_material", "included"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                candidate = _valid_contract()
                candidate[field] = wrong_value
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_fixed_scalar_types_are_exact(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("connect_port", 443.0),
            ("path_enforced", 0),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                candidate = _valid_contract()
                candidate[field] = wrong_value
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_wildcard_and_second_host_are_rejected(self) -> None:
        candidates: tuple[object, ...] = (
            "*.openai.com",
            ["chatgpt.com", "api.openai.com"],
        )
        for connect_host in candidates:
            with self.subTest(connect_host=connect_host):
                candidate = _valid_contract()
                candidate["connect_host"] = connect_host
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_chatgpt_auth_cannot_be_combined_with_api_host(self) -> None:
        candidate = _valid_contract()
        candidate["connect_host"] = "api.openai.com"
        candidate["sni_host"] = "api.openai.com"
        _replace_self_digest(candidate)

        with self.assertRaises(AuthRouteError):
            validate_auth_route_contract(candidate)

    def test_binding_digests_must_be_lowercase_sha256_values(self) -> None:
        invalid_digests = (
            ("endpoint_contract_digest", "sha256:" + "1" * 63),
            ("auth_metadata_digest", "sha256:" + "G" * 64),
            ("provider_home_digest", "2" * 64),
        )
        for field, wrong_value in invalid_digests:
            with self.subTest(field=field):
                candidate = _valid_contract()
                candidate[field] = wrong_value
                _replace_self_digest(candidate)
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_invalid_self_digest_is_rejected(self) -> None:
        for wrong_value in ("not-a-digest", "sha256:" + "0" * 64):
            with self.subTest(wrong_value=wrong_value):
                candidate = _valid_contract()
                candidate["self_digest"] = wrong_value
                with self.assertRaises(AuthRouteError):
                    validate_auth_route_contract(candidate)

    def test_builder_rejects_self_consistent_wrong_auth_metadata_identity(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("record_type", "stage_d_codex_auth_metadata_v2"),
            ("auth_contract_id", "another-auth-contract"),
            ("auth_mode", "api_key"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                metadata = _valid_auth_metadata()
                metadata[field] = wrong_value
                _replace_auth_metadata_digest(metadata)
                with self.assertRaises(AuthRouteError):
                    build_auth_route_contract(
                        provider_id="openai",
                        endpoint_contract_digest=_ENDPOINT_DIGEST,
                        auth_metadata=metadata,
                        provider_home_digest=_PROVIDER_HOME_DIGEST,
                    )

    def test_builder_rejects_auth_metadata_digest_mismatch_or_extra_field(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("auth_metadata_digest", "sha256:" + "0" * 64),
            ("unexpected", "field"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                metadata = _valid_auth_metadata()
                metadata[field] = wrong_value
                with self.assertRaises(AuthRouteError):
                    build_auth_route_contract(
                        provider_id="openai",
                        endpoint_contract_digest=_ENDPOINT_DIGEST,
                        auth_metadata=metadata,
                        provider_home_digest=_PROVIDER_HOME_DIGEST,
                    )

    def test_builder_rejects_invalid_explicit_bindings(self) -> None:
        arguments = {
            "provider_id": "openai",
            "endpoint_contract_digest": _ENDPOINT_DIGEST,
            "auth_metadata": _valid_auth_metadata(),
            "provider_home_digest": _PROVIDER_HOME_DIGEST,
        }
        mutations = (
            ("provider_id", "other-provider"),
            ("endpoint_contract_digest", "invalid"),
            ("provider_home_digest", "invalid"),
        )
        for field, wrong_value in mutations:
            with self.subTest(field=field):
                candidate = dict(arguments)
                candidate[field] = wrong_value
                with self.assertRaises(AuthRouteError):
                    build_auth_route_contract(**candidate)

    def test_non_canonical_json_values_are_rejected(self) -> None:
        candidate = _valid_contract()
        candidate["connect_port"] = float("nan")

        with self.assertRaises(AuthRouteError):
            auth_route_contract_digest(candidate)

    def test_public_mapping_callback_failures_use_the_fixed_error(self) -> None:
        self._assert_callback_failure_is_normalized(
            lambda: auth_route_contract_digest(
                _LookupFailureMapping(("record_type",))
            )
        )
        self._assert_callback_failure_is_normalized(
            lambda: validate_auth_route_contract(
                _LookupFailureMapping(tuple(_valid_contract()))
            )
        )
        self._assert_callback_failure_is_normalized(
            lambda: build_auth_route_contract(
                provider_id="openai",
                endpoint_contract_digest=_ENDPOINT_DIGEST,
                auth_metadata=_LookupFailureMapping(tuple(_valid_auth_metadata())),
                provider_home_digest=_PROVIDER_HOME_DIGEST,
            )
        )


if __name__ == "__main__":
    unittest.main()
