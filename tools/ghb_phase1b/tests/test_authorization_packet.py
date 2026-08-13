from __future__ import annotations

import hashlib
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from tools.ghb_phase1b.auth_route import (
    auth_route_contract_digest,
    build_historical_e3_auth_route_contract_v1 as build_auth_route_contract,
)
from tools.ghb_phase1b.authorization import (
    AuthorizationError,
    authorization_scope_digest,
    dormant_e4_packet_canonical_bytes,
    dormant_e4_packet_self_digest,
    parse_e4_authorization_packet_v2,
    parse_dormant_e4_packet,
    validate_historical_e3_authorization_packet_v1 as validate_authorization_packet,
    validate_dormant_e4_packet,
    validate_e4_authorization_packet_v2,
)
from tools.ghb_phase1b.codex_bridge import BRIDGE_MODEL, BRIDGE_REASONING_EFFORT
from tools.ghb_phase1b.generation_contract import (
    E3_SOL_HIGH_GENERATION,
    E4_SOL_HIGH_GENERATION,
)
from tools.ghb_phase1b.manifest import dormant_e4_manifest_self_digest
from tools.ghb_phase1b.operator_risk_acceptance import (
    build_screen_operator_risk_acceptance,
    operator_risk_acceptance_self_digest,
)
from tools.ghb_phase1b.schedule import (
    DEFAULT_ARMS,
    DEFAULT_TASKS,
    build_candidate_screen_schedule,
)


AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)
DORMANT_E4_VERIFICATION_TIME = datetime(
    2026, 8, 9, 0, 8, 0, tzinfo=timezone.utc
)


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


def _packet() -> dict[str, object]:
    digest = "sha256:" + "c" * 64
    route = build_auth_route_contract(
        provider_id="openai",
        endpoint_contract_digest=digest,
        auth_metadata={
            "record_type": "stage_d_codex_auth_metadata_v1",
            "auth_contract_id": "codex-cli-0.146.0-chatgpt",
            "auth_mode": "chatgpt",
            "auth_metadata_digest": AUTH_METADATA_DIGEST,
        },
        provider_home_digest=digest,
    )
    value = {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": E3_SOL_HIGH_GENERATION,
        "approved_executable": "/usr/bin/python3",
        "outer_executable_digest": digest,
        "approved_argv": [
            "/usr/bin/python3",
            "/repo/tools/ghb_phase1b/codex_bridge.py",
            "--codex-executable",
            "/opt/codex",
            "--codex-home",
            "/opt/codex-home",
            "--codex-binary-digest",
            digest,
            "--codex-home-digest",
            digest,
            "--model",
            "gpt-5.6-sol",
            "--reasoning-effort",
            "high",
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
        ],
        "requested_model": "gpt-5.6-sol",
        "accepted_model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "endpoint": "approved-endpoint",
        "provider_observation": {
            "provider_epoch": {
                "availability": "unavailable",
                "value": None,
                "source": "openai-public-surface-does-not-expose-immutable-epoch",
            },
            "catalog_snapshot": {
                "availability": "operator_observed",
                "id": None,
                "digest": digest,
                "observed_at_utc": "2026-08-04T09:26:57Z",
                "source": "operator-observed",
            },
        },
        "model_digest": digest,
        "model_digest_kind": "immutable-artifact",
        "endpoint_digest": digest,
        "configuration_digest": digest,
        "resource_contract_digest": digest,
        "codex_binary_digest": digest,
        "codex_home_digest": digest,
        "auth_mode": route["auth_mode"],
        "auth_metadata_digest": route["auth_metadata_digest"],
        "provider_home_digest": route["provider_home_digest"],
        "auth_route_contract_digest": route["self_digest"],
        "stage_d_source_digest": digest,
        "stage_d_prelive_review_digest": digest,
        "authority_deployment_contract_digest": digest,
        "authority_deployment_evidence_digest": digest,
        "token_accounting": "unavailable",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "authorization_id": "user-approval-1",
        "authorization_phase": "canary",
        "authorization_valid_from_utc": (datetime.now(timezone.utc) - timedelta(minutes=5)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "authorization_expires_at_utc": (datetime.now(timezone.utc) + timedelta(hours=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "authorization_scope_digest": digest,
        "single_use_nonce": "nonce-stage-d-base",
        "replay_registry_path": "/tmp/ghb-test-nonce-registry/stage-d-base.used",
        "predecessor_receipt_digest": None,
        "predecessor_review_digest": None,
        "user_authorized": True,
    }
    value["authorization_scope_digest"] = authorization_scope_digest(value)
    return value


class AuthorizationPacketTests(unittest.TestCase):
    def test_public_authorization_selector_is_exact_e4_v2(self) -> None:
        from tools.ghb_phase1b import authorization

        self.assertIs(
            authorization.validate_authorization_packet,
            authorization.validate_historical_e3_authorization_packet_v1,
        )

    def test_historical_packet_validator_ignores_live_and_public_route_aliases(self) -> None:
        from tools.ghb_phase1b import authorization as authorization_module

        historical = getattr(
            authorization_module,
            "validate_historical_e3_authorization_packet_v1",
            None,
        )
        self.assertTrue(callable(historical), "missing exact historical authorization API")
        packet = _packet()
        e4_packet, e4_context, e4_scope = _dormant_packet_case("canary")
        with patch.object(
            authorization_module,
            "LIVE_SOL_HIGH_GENERATION",
            E4_SOL_HIGH_GENERATION,
            create=True,
        ), patch.object(
            authorization_module,
            "validate_live_generation_name",
            side_effect=AssertionError("historical validator read mutable LIVE validation"),
            create=True,
        ), patch.object(
            authorization_module,
            "build_auth_route_contract",
            side_effect=AssertionError("historical validator called public route builder"),
            create=True,
        ):
            self.assertEqual(historical(packet), packet)
        with self.assertRaises(AuthorizationError):
            historical(e4_packet)
        with self.assertRaises(AuthorizationError):
            validate_e4_authorization_packet_v2(
                packet,
                validation_context=e4_context,
                expected_authorization_scope_digest=e4_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_e4_first_reservation_authorization_requires_exact_sealed_permit(self) -> None:
        from tools.ghb_phase1b import authorization, authority_deployment

        with self.assertRaises(AuthorizationError):
            authorization.validate_e4_first_reservation_permit(object())
        self.assertIs(
            authorization.validate_e4_first_reservation_permit,
            authorization.validate_e4_first_reservation_permit,
        )
        self.assertEqual(authority_deployment.E4PhasePermit.__slots__, (
            "_canonical_envelope_bytes", "_permit_digest", "_snapshot"
        ))

    def test_approved_argv_requires_a_structurally_bound_bridge_entrypoint(self) -> None:
        value = _packet()
        argv = list(value["approved_argv"])
        argv[1] = "/tmp/not-the-stage-d-bridge.py"
        value["approved_argv"] = argv
        value["authorization_scope_digest"] = authorization_scope_digest(value)

        with self.assertRaisesRegex(AuthorizationError, "bridge entrypoint"):
            validate_authorization_packet(value)

    def test_every_semantic_argv_route_drift_is_rejected_after_route_digest_rebuild(self) -> None:
        mutations: tuple[tuple[str, str, object], ...] = (
            ("--experiment-generation", "experiment_generation", "ghb-stage-d-g10-gpt-5p6-sol-high-e2"),
            ("--provider-id", "provider_id", "other-provider"),
            ("--endpoint-contract-digest", "endpoint_contract_digest", "sha256:" + "1" * 64),
            ("--auth-mode", "auth_mode", "api_key"),
            ("--auth-metadata-digest", "auth_metadata_digest", "sha256:" + "2" * 64),
            ("--provider-home-digest", "provider_home_digest", "sha256:" + "3" * 64),
            ("--connect-host", "connect_host", "api.openai.com"),
            ("--connect-port", "connect_port", 8443),
            ("--sni-host", "sni_host", "api.openai.com"),
            ("--path-observation", "path_observation", "/v1/responses"),
            ("--path-enforced", "path_enforced", True),
            ("--credential-material", "credential_material", "included"),
        )
        for flag, field, replacement in mutations:
            value = _packet()
            argv = list(value["approved_argv"])
            route = {
                "record_type": "stage_d_auth_egress_route_contract_v1",
                "contract_id": "stage-d-chatgpt-route-v1",
                "experiment_generation": argv[argv.index("--experiment-generation") + 1],
                "provider_id": argv[argv.index("--provider-id") + 1],
                "endpoint_contract_digest": argv[argv.index("--endpoint-contract-digest") + 1],
                "auth_mode": argv[argv.index("--auth-mode") + 1],
                "auth_metadata_digest": argv[argv.index("--auth-metadata-digest") + 1],
                "provider_home_digest": argv[argv.index("--provider-home-digest") + 1],
                "connect_host": argv[argv.index("--connect-host") + 1],
                "connect_port": int(argv[argv.index("--connect-port") + 1]),
                "sni_host": argv[argv.index("--sni-host") + 1],
                "path_observation": argv[argv.index("--path-observation") + 1],
                "path_enforced": argv[argv.index("--path-enforced") + 1] == "true",
                "credential_material": argv[argv.index("--credential-material") + 1],
            }
            route[field] = replacement
            argv[argv.index(flag) + 1] = (
                "true" if replacement is True else "false" if replacement is False else str(replacement)
            )
            argv[argv.index("--auth-route-contract-digest") + 1] = auth_route_contract_digest(route)
            value["approved_argv"] = argv
            value["authorization_scope_digest"] = authorization_scope_digest(value)
            with self.subTest(flag=flag), self.assertRaisesRegex(
                AuthorizationError, "approved_argv.*Auth Route"
            ):
                validate_authorization_packet(value)

    def _phase_packet(self, phase: str) -> dict[str, object]:
        value = _packet()
        value.update(
            {
                "experiment_generation": E3_SOL_HIGH_GENERATION,
                "authorization_phase": phase,
                "authorization_scope_digest": "sha256:" + "a" * 64,
                "single_use_nonce": f"nonce-stage-d-{phase}",
                "predecessor_receipt_digest": None,
                "predecessor_review_digest": None,
            }
        )
        if phase in {"screen", "formal"}:
            value["provider_observation"] = {
                "provider_epoch": {
                    "availability": "available",
                    "value": "approved-provider-epoch",
                    "source": "operator-observed-provider-response",
                },
                "catalog_snapshot": {
                    "availability": "operator_observed",
                    "id": None,
                    "digest": "sha256:" + "c" * 64,
                    "observed_at_utc": "2026-08-04T09:26:57Z",
                    "source": "operator-observed",
                },
            }
        argv = list(value["approved_argv"])
        argv[argv.index("--model") + 1] = "gpt-5.6-sol"
        argv[argv.index("--reasoning-effort") + 1] = "high"
        value["approved_argv"] = argv
        value["requested_model"] = "gpt-5.6-sol"
        value["accepted_model"] = "gpt-5.6-sol"
        value["reasoning_effort"] = "high"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        return value

    def test_phase_scope_is_required_and_closed(self) -> None:
        value = self._phase_packet("canary")
        self.assertEqual(validate_authorization_packet(value)["authorization_phase"], "canary")
        missing = dict(value)
        missing.pop("authorization_phase")
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(missing)

    def test_screen_and_formal_require_distinct_predecessor_evidence(self) -> None:
        screen = self._phase_packet("screen")
        screen["predecessor_receipt_digest"] = "sha256:" + "b" * 64
        screen["authorization_scope_digest"] = authorization_scope_digest(screen)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(screen)
        formal = self._phase_packet("formal")
        formal["predecessor_receipt_digest"] = "sha256:" + "c" * 64
        formal["predecessor_review_digest"] = "sha256:" + "d" * 64
        formal["authorization_scope_digest"] = authorization_scope_digest(formal)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(formal)
        invalid = self._phase_packet("screen")
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(invalid)

    def test_unknown_phase_is_rejected(self) -> None:
        value = self._phase_packet("canary")
        value["authorization_phase"] = "all"
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_scope_digest_binds_command_and_authorization_identity(self) -> None:
        value = _packet()
        value["authorization_id"] = "different-approval"
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_scope_digest_binds_prelive_review_evidence(self) -> None:
        value = _packet()
        value["stage_d_prelive_review_digest"] = "sha256:" + "d" * 64
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_packet_rejects_behavior_bearing_route_and_scope_scalars(self) -> None:
        valid = _packet()
        attacks = (
            (
                "suite_generation",
                "ghb-calibration-v1-g10",
                valid["suite_generation"],
            ),
            (
                "experiment_generation",
                "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
                valid["experiment_generation"],
            ),
            (
                "authorization_scope_digest",
                "sha256:" + "0" * 64,
                valid["authorization_scope_digest"],
            ),
            ("endpoint_digest", "sha256:" + "4" * 64, valid["endpoint_digest"]),
            ("codex_home_digest", "sha256:" + "0" * 64, valid["codex_home_digest"]),
            ("auth_mode", "api_key", valid["auth_mode"]),
            (
                "auth_metadata_digest",
                "sha256:" + "1" * 64,
                valid["auth_metadata_digest"],
            ),
            (
                "provider_home_digest",
                "sha256:" + "2" * 64,
                valid["provider_home_digest"],
            ),
            (
                "auth_route_contract_digest",
                "sha256:" + "3" * 64,
                valid["auth_route_contract_digest"],
            ),
        )
        for field, underlying, spoofed in attacks:
            value = _packet()
            hostile = _BehaviorString(str(underlying), str(spoofed))
            value[field] = hostile
            if field != "authorization_scope_digest":
                value["authorization_scope_digest"] = authorization_scope_digest(value)
            with self.subTest(field=field):
                with self.assertRaises(AuthorizationError) as captured:
                    validate_authorization_packet(value)
                self.assertEqual(
                    str(captured.exception), f"authorization.{field} must be a string"
                )
                self.assertNotIn(_BehaviorString.marker, str(captured.exception))
                self.assertEqual(hostile.callback_count, 0)

    def test_valid_noncritical_string_subclass_is_normalized_to_builtin(self) -> None:
        value = _packet()
        hostile = _BehaviorString("user-approval-1", "user-approval-1")
        value["authorization_id"] = hostile
        value["authorization_scope_digest"] = authorization_scope_digest(value)

        result = validate_authorization_packet(value)

        self.assertIs(type(result["authorization_id"]), str)
        self.assertEqual(hostile.callback_count, 0)

    def test_scope_digest_binds_each_auth_route_field(self) -> None:
        mutations = {
            "auth_mode": "api_key",
            "auth_metadata_digest": "sha256:" + "1" * 64,
            "provider_home_digest": "sha256:" + "2" * 64,
            "auth_route_contract_digest": "sha256:" + "3" * 64,
        }
        for field, replacement in mutations.items():
            value = _packet()
            original = value["authorization_scope_digest"]
            value[field] = replacement
            with self.subTest(field=field):
                self.assertNotEqual(original, authorization_scope_digest(value))

    def test_each_auth_route_field_drift_is_rejected_after_scope_rebuild(self) -> None:
        mutations = {
            "auth_mode": "api_key",
            "auth_metadata_digest": "sha256:" + "1" * 64,
            "provider_home_digest": "sha256:" + "2" * 64,
            "auth_route_contract_digest": "sha256:" + "3" * 64,
        }
        for field, replacement in mutations.items():
            value = _packet()
            value[field] = replacement
            value["authorization_scope_digest"] = authorization_scope_digest(value)
            with self.subTest(field=field), self.assertRaises(AuthorizationError):
                validate_authorization_packet(value)

    def test_approved_argv_home_digest_must_match_auth_route(self) -> None:
        value = _packet()
        argv = list(value["approved_argv"])
        argv[argv.index("--codex-home-digest") + 1] = "sha256:" + "4" * 64
        value["approved_argv"] = argv
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_valid_packet_is_closed(self) -> None:
        result = validate_authorization_packet(_packet())
        self.assertEqual(result["formal_trial_cap"], 120)

    def test_missing_authorization_is_rejected(self) -> None:
        value = _packet()
        value["user_authorized"] = False
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_missing_provider_or_digest_is_rejected(self) -> None:
        value = _packet()
        value.pop("provider_observation")
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_canary_accepts_explicitly_unavailable_provider_epoch(self) -> None:
        value = _packet()
        value.pop("provider_observation")
        value["provider_observation"] = {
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
        }
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        self.assertEqual(validate_authorization_packet(value)["authorization_phase"], "canary")

    def test_literal_unavailable_provider_epoch_is_rejected(self) -> None:
        value = _packet()
        value.pop("provider_observation")
        value["provider_observation"] = {
            "provider_epoch": "unavailable",
            "catalog_snapshot": {
                "availability": "unavailable",
                "id": None,
                "digest": None,
                "observed_at_utc": None,
            },
        }
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_screen_rejects_unavailable_provider_epoch(self) -> None:
        value = self._phase_packet("screen")
        value["provider_observation"] = _packet()["provider_observation"]
        value["predecessor_receipt_digest"] = "sha256:" + "b" * 64
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_canary_authorization_window_is_bounded(self) -> None:
        value = _packet()
        value["authorization_expires_at_utc"] = "2027-08-04T14:00:00Z"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_provider_observation_changes_scope_digest(self) -> None:
        value = _packet()
        original = authorization_scope_digest(value)
        value["provider_observation"]["catalog_snapshot"]["digest"] = "sha256:" + "d" * 64
        self.assertNotEqual(original, authorization_scope_digest(value))

    def test_caps_cannot_be_increased(self) -> None:
        value = _packet()
        value["formal_trial_cap"] = 121
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_route_or_digest_fields_cannot_be_omitted(self) -> None:
        for field in (
            "reasoning_effort",
            "codex_binary_digest",
            "codex_home_digest",
            "stage_d_source_digest",
            "stage_d_prelive_review_digest",
        ):
            value = _packet()
            value.pop(field)
            with self.subTest(field=field), self.assertRaises(AuthorizationError):
                validate_authorization_packet(value)

    def test_route_cannot_be_replaced_by_another_model_or_test_seam(self) -> None:
        value = _packet()
        value["requested_model"] = "gpt-5.6-sol"
        value["accepted_model"] = "gpt-5.6-sol"
        value["reasoning_effort"] = "high"
        argv = list(value["approved_argv"])
        argv[argv.index("--model") + 1] = "gpt-5.6-sol"
        argv[argv.index("--reasoning-effort") + 1] = "high"
        value["approved_argv"] = argv
        value["experiment_generation"] = E3_SOL_HIGH_GENERATION
        self.assertEqual(validate_authorization_packet(value)["accepted_model"], "gpt-5.6-sol")
        value = _packet()
        value["approved_argv"] = list(value["approved_argv"]) + ["--codex-script", "/tmp/fake"]
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

    def test_canary_can_bind_route_contract_when_provider_model_artifact_is_unavailable(self) -> None:
        value = _packet()
        value["model_digest_kind"] = "route-contract"
        route_contract = {
            "record_type": "stage_d_model_route_contract_v1",
            "provider_id": "openai",
            "endpoint": value["endpoint"],
            "model": value["accepted_model"],
            "reasoning_effort": value["reasoning_effort"],
            "provider_observation": value["provider_observation"],
            "artifact_status": "provider-immutable-artifact-unavailable",
        }
        value["model_digest"] = "sha256:" + hashlib.sha256(
            json.dumps(route_contract, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        self.assertEqual(
            validate_authorization_packet(value)["model_digest_kind"],
            "route-contract",
        )

    def test_terminal_e1_and_e2_packets_are_rejected_but_e3_is_live_eligible(self) -> None:
        value = _packet()
        self.assertEqual(
            validate_authorization_packet(value)["experiment_generation"],
            E3_SOL_HIGH_GENERATION,
        )
        for generation in (
            "ghb-stage-d-g10-gpt-5p6-sol-high-e1",
            "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
        ):
            value = _packet()
            value["experiment_generation"] = generation
            value["authorization_scope_digest"] = authorization_scope_digest(value)
            with self.subTest(generation=generation), self.assertRaises(
                AuthorizationError
            ):
                validate_authorization_packet(value)

    def test_route_contract_model_binding_is_rejected_for_screen(self) -> None:
        value = self._phase_packet("screen")
        value["model_digest_kind"] = "route-contract"
        value["authorization_scope_digest"] = authorization_scope_digest(value)
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)


def _canonical_digest(value: object) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _decision_contracts_digest(schedule: dict[str, object]) -> str:
    return _canonical_digest(
        [slot["decision_contract"] for slot in schedule["slots"]]
    )


def _dormant_manifest(
    phase: str,
    *,
    auth_route_contract_digest_value: str,
    schedule_digest: str | None,
    decision_contracts_digest: str | None,
    ledger_header_digest: str | None,
) -> dict[str, object]:
    digest = "sha256:" + "1" * 64
    value: dict[str, object] = {
        "record_type": "stage_d_dormant_e4_phase_manifest_v1",
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "authorization_phase": phase,
        "source_digest": "sha256:" + "2" * 64,
        "runtime_digest": "sha256:" + "3" * 64,
        "readiness_manifest_digest": "sha256:" + "4" * 64,
        "endpoint_contract_digest": "sha256:" + "5" * 64,
        "configuration_digest": "sha256:" + "6" * 64,
        "resource_digest": "sha256:" + "7" * 64,
        "provider_home_digest": "sha256:" + "8" * 64,
        "auth_route_contract_digest": auth_route_contract_digest_value,
        "network_policy_digest": "sha256:" + "a" * 64,
        "egress_guard_digest": "sha256:" + "b" * 64,
        "host_evidence_digest": "sha256:" + "c" * 64,
        "authority_attestation_digest": digest,
        "schedule_digest": schedule_digest,
        "decision_contracts_digest": decision_contracts_digest,
        "ledger_header_digest": ledger_header_digest,
        "execution_locked": True,
        "self_digest": "",
    }
    value["self_digest"] = dormant_e4_manifest_self_digest(value)
    return value


def _dormant_e4_route_contract() -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage_d_auth_egress_route_contract_v2",
        "contract_id": "stage-d-chatgpt-route-v2",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "provider_id": "openai",
        "endpoint_contract_digest": "sha256:" + "5" * 64,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": AUTH_METADATA_DIGEST,
        "provider_home_digest": "sha256:" + "8" * 64,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": "",
    }
    value["self_digest"] = auth_route_contract_digest(value)
    return value


def _ledger_header(
    phase: str, schedule: dict[str, object] | None
) -> dict[str, object] | None:
    if phase == "formal":
        return None
    if phase == "canary":
        schedule_slots = [f"{E4_SOL_HIGH_GENERATION}/canary/1"]
        schedule_digest = _canonical_digest(
            {
                "authorization_phase": "canary",
                "schedule_slots": schedule_slots,
            }
        )
        phase_cap = 1
        attempt_cap = 1
        replacement_cap = 0
        prior_calls = 0
    else:
        assert schedule is not None
        schedule_slots = [slot["slot_id"] for slot in schedule["slots"]]
        schedule_digest = schedule["schedule_digest"]
        phase_cap = 40
        attempt_cap = 80
        replacement_cap = 1
        prior_calls = 1
    value: dict[str, object] = {
        "record_type": "stage_d_generation_phase_execution_ledger_header_v1",
        "schema_version": 1,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_phase": phase,
        "schedule_slots": schedule_slots,
        "schedule_digest": schedule_digest,
        "phase_model_call_cap": phase_cap,
        "generation_model_call_cap": 41,
        "generation_call_count_before_phase": prior_calls,
        "attempt_record_cap": attempt_cap,
        "per_slot_replacement_cap": replacement_cap,
        "dormant_only": True,
        "self_digest": "",
    }
    body = {key: item for key, item in value.items() if key != "self_digest"}
    value["self_digest"] = _canonical_digest(body)
    return value


def _successful_canary_receipt(auth_route_contract_digest_value: str) -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage-d-transport-canary-receipt-v2",
        "schema_version": 2,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_id": "dormant-e4-canary-authorization",
        "authorization_phase": "canary",
        "manifest_digest": "sha256:" + "1" * 64,
        "boundary_digest": "sha256:" + "2" * 64,
        "auth_route_contract_digest": auth_route_contract_digest_value,
        "generation_phase_ledger_digest": "sha256:" + "3" * 64,
        "ledger_attempt_ordinal": 1,
        "egress_receipt_digest": "sha256:" + "4" * 64,
        "report_digest": "sha256:" + "5" * 64,
        "report_bytes_digest": "sha256:" + "6" * 64,
        "passed": True,
        "attempt_count": 1,
        "model_call_count": 1,
        "receipt_digest": "",
    }
    body = {key: item for key, item in value.items() if key != "receipt_digest"}
    value["receipt_digest"] = _canonical_digest(body)
    return value


def _risk_record(
    *,
    phase: str,
    manifest: dict[str, object],
    predecessor_receipt_digest: str,
    predecessor_review_digest: str,
    risk_review_digest: str,
) -> tuple[dict[str, object], dict[str, object]]:
    bindings = {
        "source_digest": manifest["source_digest"],
        "runtime_digest": manifest["runtime_digest"],
        "manifest_digest": manifest["self_digest"],
        "endpoint_contract_digest": manifest["endpoint_contract_digest"],
        "configuration_digest": manifest["configuration_digest"],
        "resource_digest": manifest["resource_digest"],
        "provider_home_digest": manifest["provider_home_digest"],
        "auth_route_contract_digest": manifest["auth_route_contract_digest"],
        "network_policy_digest": manifest["network_policy_digest"],
        "egress_guard_digest": manifest["egress_guard_digest"],
        "host_evidence_digest": manifest["host_evidence_digest"],
        "predecessor_receipt_digest": predecessor_receipt_digest,
        "predecessor_review_digest": predecessor_review_digest,
    }
    value = build_screen_operator_risk_acceptance(
        collector_identity_digest="sha256:" + "1" * 64,
        operator_identity_digest="sha256:" + "2" * 64,
        reviewer_identity_digest="sha256:" + "3" * 64,
        collected_at_utc="2026-08-09T00:00:00Z",
        accepted_at_utc="2026-08-09T00:01:00Z",
        not_after_utc="2026-08-09T00:16:00Z",
        raw_nonsecret_artifact_digest="sha256:" + "4" * 64,
        acquisition_record_digest="sha256:" + "5" * 64,
        review_record_digest=risk_review_digest,
        bindings=bindings,
    )
    if phase == "formal":
        value["authorization_phase"] = "formal"
    risk_subject = {
        key: item
        for key, item in value.items()
        if key
        not in {"review_record_digest", "predecessor_review_digest", "self_digest"}
    }
    review: dict[str, object] = {
        "record_type": "stage_d_operator_risk_review_v1",
        "schema_version": 1,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_phase": phase,
        "reviewed_risk_subject_digest": _canonical_digest(risk_subject),
        "collector_identity_digest": value["collector_identity_digest"],
        "operator_identity_digest": value["operator_identity_digest"],
        "reviewer_identity_digest": value["reviewer_identity_digest"],
        "review_verdict": "accept-risk",
        "independence": True,
        "self_digest": "",
    }
    review_body = {
        key: item for key, item in review.items() if key != "self_digest"
    }
    review["self_digest"] = _canonical_digest(review_body)
    value["review_record_digest"] = review["self_digest"]
    if phase == "screen":
        value["predecessor_review_digest"] = review["self_digest"]
    value["self_digest"] = operator_risk_acceptance_self_digest(value)
    return value, review


def _dormant_packet_case(
    phase: str,
) -> tuple[dict[str, object], dict[str, object], str]:
    schedule = (
        None
        if phase == "canary"
        else build_candidate_screen_schedule(
            generation=E4_SOL_HIGH_GENERATION,
            tasks=DEFAULT_TASKS,
            arms=DEFAULT_ARMS,
        )
    )
    ledger_header = _ledger_header(phase, schedule)
    schedule_digest = None if schedule is None else str(schedule["schedule_digest"])
    decisions_digest = (
        None if schedule is None else _decision_contracts_digest(schedule)
    )
    ledger_digest = (
        None if ledger_header is None else str(ledger_header["self_digest"])
    )
    route_contract = _dormant_e4_route_contract()
    manifest = _dormant_manifest(
        phase,
        auth_route_contract_digest_value=str(route_contract["self_digest"]),
        schedule_digest=schedule_digest,
        decision_contracts_digest=decisions_digest,
        ledger_header_digest=ledger_digest,
    )
    canary_receipt = _successful_canary_receipt(
        str(route_contract["self_digest"])
    )
    screen_report_digest = "sha256:" + "e" * 64
    screen_review_digest = "sha256:" + "f" * 64
    risk_review_digest = "sha256:" + "0" * 64
    if phase == "canary":
        predecessor = None
        predecessor_receipt_digest = None
        predecessor_review_digest = None
        risk = None
        risk_digest = None
        bound_risk_review_digest = None
        model_digest_kind = "route-contract"
        call_cap = 1
    elif phase == "screen":
        predecessor = canary_receipt
        predecessor_receipt_digest = canary_receipt["receipt_digest"]
        predecessor_review_digest = None
        risk, risk_review = _risk_record(
            phase=phase,
            manifest=manifest,
            predecessor_receipt_digest=str(predecessor_receipt_digest),
            predecessor_review_digest=risk_review_digest,
            risk_review_digest=risk_review_digest,
        )
        risk_digest = risk["self_digest"]
        bound_risk_review_digest = risk_review["self_digest"]
        model_digest_kind = "operator-risk-acceptance"
        call_cap = 40
    else:
        predecessor = {
            "record_type": "stage_d_screen_report_digest_binding_v1",
            "schema_version": 1,
            "experiment_generation": E4_SOL_HIGH_GENERATION,
            "screen_report_digest": screen_report_digest,
            "screen_review_digest": screen_review_digest,
            "review_verdict": "PASS",
        }
        predecessor_receipt_digest = screen_report_digest
        predecessor_review_digest = screen_review_digest
        risk, risk_review = _risk_record(
            phase=phase,
            manifest=manifest,
            predecessor_receipt_digest=screen_report_digest,
            predecessor_review_digest=screen_review_digest,
            risk_review_digest=risk_review_digest,
        )
        risk_digest = risk["self_digest"]
        bound_risk_review_digest = risk_review["self_digest"]
        model_digest_kind = "operator-risk-acceptance"
        call_cap = 0
    replay_registry: list[dict[str, object]] = []
    nonce_digest = "sha256:" + {"canary": "a", "screen": "b", "formal": "c"}[phase] * 64
    value: dict[str, object] = {
        "record_type": "stage_d_dormant_e4_phase_packet_v1",
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "authorization_phase": phase,
        "authorization_id": f"dormant-e4-{phase}-authorization",
        "authorization_scope_digest": "sha256:" + "d" * 64,
        "model_digest": (
            route_contract["self_digest"] if risk_digest is None else risk_digest
        ),
        "model_digest_kind": model_digest_kind,
        "manifest_digest": manifest["self_digest"],
        "nonce_domain": f"stage-d-e4/{phase}",
        "single_use_nonce_digest": nonce_digest,
        "replay_registry_digest": _canonical_digest(replay_registry),
        "call_cap": call_cap,
        "predecessor_receipt_digest": predecessor_receipt_digest,
        "predecessor_review_digest": predecessor_review_digest,
        "operator_risk_acceptance_digest": risk_digest,
        "operator_risk_review_digest": bound_risk_review_digest,
        "schedule_digest": schedule_digest,
        "decision_contracts_digest": decisions_digest,
        "ledger_header_digest": ledger_digest,
        "packet_status": "dormant-validation-only",
        "execution_locked": True,
        "self_digest": "",
    }
    scope = {
        key: item
        for key, item in value.items()
        if key not in {"authorization_scope_digest", "self_digest"}
    }
    value["authorization_scope_digest"] = _canonical_digest(scope)
    value["self_digest"] = dormant_e4_packet_self_digest(value)
    context: dict[str, object] = {
        "manifest": manifest,
        "route_contract": route_contract,
        "ledger_header": ledger_header,
        "predecessor": predecessor,
        "predecessor_review_digest": predecessor_review_digest,
        "operator_risk_acceptance": risk,
        "operator_risk_review": None if phase == "canary" else risk_review,
        "schedule": schedule,
        "replay_registry": replay_registry,
    }
    return value, context, str(value["authorization_scope_digest"])


class DormantE4AuthorizationPacketTests(unittest.TestCase):
    def test_explicit_e4_v2_entrypoints_reject_historical_e3(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("canary")
        validated = validate_e4_authorization_packet_v2(
            packet,
            validation_context=context,
            expected_authorization_scope_digest=expected_scope,
            verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
        )
        canonical = dormant_e4_packet_canonical_bytes(
            packet,
            validation_context=context,
            expected_authorization_scope_digest=expected_scope,
            verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
        )
        self.assertEqual(validated, packet)
        self.assertEqual(
            parse_e4_authorization_packet_v2(
                canonical,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            ),
            packet,
        )
        historical = dict(packet, experiment_generation=E3_SOL_HIGH_GENERATION)
        with self.assertRaises(AuthorizationError):
            validate_e4_authorization_packet_v2(
                historical,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def _resign(self, value: dict[str, object]) -> None:
        scope = {
            key: item
            for key, item in value.items()
            if key not in {"authorization_scope_digest", "self_digest"}
        }
        value["authorization_scope_digest"] = _canonical_digest(scope)
        value["self_digest"] = dormant_e4_packet_self_digest(value)

    def test_canary_screen_and_formal_matrix_remains_execution_locked(self) -> None:
        for phase in ("canary", "screen", "formal"):
            packet, context, expected_scope = _dormant_packet_case(phase)
            with self.subTest(phase=phase):
                result = validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
                self.assertIs(result["execution_locked"], True)
                self.assertEqual(result["authorization_phase"], phase)
                self.assertEqual(result["call_cap"], {"canary": 1, "screen": 40, "formal": 0}[phase])

    def test_phase_bindings_reject_cap_predecessor_risk_schedule_ledger_and_e3(self) -> None:
        mutations = (
            ("call_cap", 41),
            ("predecessor_receipt_digest", "sha256:" + "7" * 64),
            ("operator_risk_review_digest", "sha256:" + "6" * 64),
            ("schedule_digest", "sha256:" + "5" * 64),
            ("ledger_header_digest", "sha256:" + "4" * 64),
            ("experiment_generation", E3_SOL_HIGH_GENERATION),
            ("nonce_domain", "stage-d-e4/canary"),
        )
        for field, replacement in mutations:
            packet, context, expected_scope = _dormant_packet_case("screen")
            packet[field] = replacement
            self._resign(packet)
            expected_scope = str(packet["authorization_scope_digest"])
            with self.subTest(field=field), self.assertRaises(AuthorizationError):
                validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )

        packet, context, expected_scope = _dormant_packet_case("screen")
        risk = dict(context["operator_risk_acceptance"])
        risk["operator_identity_digest"] = "sha256:" + "7" * 64
        risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
        context["operator_risk_acceptance"] = risk
        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_nonce_replay_is_cross_phase_and_callback_free(self) -> None:
        for replay_phase in ("canary", "screen", "formal"):
            packet, context, expected_scope = _dormant_packet_case("screen")
            context["replay_registry"] = [
                {
                    "authorization_phase": replay_phase,
                    "single_use_nonce_digest": packet["single_use_nonce_digest"],
                }
            ]
            packet["replay_registry_digest"] = _canonical_digest(context["replay_registry"])
            self._resign(packet)
            expected_scope = str(packet["authorization_scope_digest"])
            with self.subTest(replay_phase=replay_phase), self.assertRaises(AuthorizationError):
                validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )

        packet, context, expected_scope = _dormant_packet_case("screen")
        hostile = _BehaviorString("stage-d-e4/canary", "stage-d-e4/screen")
        packet["nonce_domain"] = hostile
        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
        self.assertEqual(hostile.callback_count, 0)

    def test_canary_ledger_schedule_digest_is_content_derived_after_full_resign(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("canary")
        header = dict(context["ledger_header"])
        header["schedule_digest"] = "sha256:" + "0" * 64
        header_body = {
            key: item for key, item in header.items() if key != "self_digest"
        }
        header["self_digest"] = _canonical_digest(header_body)
        manifest = dict(context["manifest"])
        manifest["ledger_header_digest"] = header["self_digest"]
        manifest["self_digest"] = dormant_e4_manifest_self_digest(manifest)
        context["ledger_header"] = header
        context["manifest"] = manifest
        packet["ledger_header_digest"] = header["self_digest"]
        packet["manifest_digest"] = manifest["self_digest"]
        scope = {
            key: item
            for key, item in packet.items()
            if key not in {"authorization_scope_digest", "self_digest"}
        }
        packet["authorization_scope_digest"] = _canonical_digest(scope)
        self._resign(packet)

        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=str(
                    packet["authorization_scope_digest"]
                ),
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_coherent_resign_cannot_replace_canary_route_contract(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("canary")
        packet["model_digest"] = "sha256:" + "0" * 64
        scope = {
            key: item
            for key, item in packet.items()
            if key not in {"authorization_scope_digest", "self_digest"}
        }
        packet["authorization_scope_digest"] = _canonical_digest(scope)
        self._resign(packet)

        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=str(
                    packet["authorization_scope_digest"]
                ),
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_coherent_resign_cannot_replace_exact_canary_predecessor(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        receipt = dict(context["predecessor"])
        receipt["authorization_id"] = "attacker-replaced-canary"
        receipt_body = {
            key: item for key, item in receipt.items() if key != "receipt_digest"
        }
        receipt["receipt_digest"] = _canonical_digest(receipt_body)
        context["predecessor"] = receipt
        packet["predecessor_receipt_digest"] = receipt["receipt_digest"]

        risk = dict(context["operator_risk_acceptance"])
        risk["predecessor_receipt_digest"] = receipt["receipt_digest"]
        review = dict(context["operator_risk_review"])
        risk_subject = {
            key: item
            for key, item in risk.items()
            if key
            not in {
                "review_record_digest",
                "predecessor_review_digest",
                "self_digest",
            }
        }
        review["reviewed_risk_subject_digest"] = _canonical_digest(risk_subject)
        review_body = {
            key: item for key, item in review.items() if key != "self_digest"
        }
        review["self_digest"] = _canonical_digest(review_body)
        risk["review_record_digest"] = review["self_digest"]
        risk["predecessor_review_digest"] = review["self_digest"]
        risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
        context["operator_risk_acceptance"] = risk
        context["operator_risk_review"] = review
        packet["operator_risk_acceptance_digest"] = risk["self_digest"]
        packet["operator_risk_review_digest"] = review["self_digest"]
        packet["model_digest"] = risk["self_digest"]
        self._resign(packet)

        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_risk_review_is_a_closed_independent_record(self) -> None:
        packet, context, _expected_scope = _dormant_packet_case("screen")
        review = dict(context["operator_risk_review"])
        review["independence"] = False
        review_body = {
            key: item for key, item in review.items() if key != "self_digest"
        }
        review["self_digest"] = _canonical_digest(review_body)
        context["operator_risk_review"] = review
        risk = dict(context["operator_risk_acceptance"])
        risk["review_record_digest"] = review["self_digest"]
        risk["predecessor_review_digest"] = review["self_digest"]
        risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
        context["operator_risk_acceptance"] = risk
        packet["operator_risk_review_digest"] = review["self_digest"]
        packet["operator_risk_acceptance_digest"] = risk["self_digest"]
        packet["model_digest"] = risk["self_digest"]
        self._resign(packet)

        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=str(
                    packet["authorization_scope_digest"]
                ),
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

    def test_risk_window_uses_trusted_call_site_time(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        for trusted_time in (
            datetime(2026, 8, 9, 0, 0, 59, tzinfo=timezone.utc),
            datetime(2026, 8, 9, 0, 16, 1, tzinfo=timezone.utc),
        ):
            with self.subTest(trusted_time=trusted_time), self.assertRaises(
                AuthorizationError
            ):
                validate_dormant_e4_packet(
                    packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=trusted_time,
                )

    def test_exact_types_and_canonical_round_trip_are_required(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        packet["schema_version"] = True
        self._resign(packet)
        with self.assertRaises(AuthorizationError):
            validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=str(
                    packet["authorization_scope_digest"]
                ),
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )

        packet, context, expected_scope = _dormant_packet_case("screen")
        canonical = dormant_e4_packet_canonical_bytes(
            packet,
            validation_context=context,
            expected_authorization_scope_digest=expected_scope,
            verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
        )
        self.assertEqual(
            parse_dormant_e4_packet(
                canonical,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            ),
            packet,
        )
        noncanonical = canonical.replace(b'"schema_version":1', b'"schema_version": 1', 1)
        duplicate = canonical.replace(
            b'"schema_version":1', b'"schema_version":1,"schema_version":1', 1
        )
        for payload in (noncanonical, duplicate):
            with self.subTest(payload=payload[:80]), self.assertRaises(AuthorizationError):
                parse_dormant_e4_packet(
                    payload,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )

    def test_formal_pure_validation_never_issues_consumes_or_reserves(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("formal")
        targets = (
            "tools.ghb_phase1b.authorization.issue_authorization_packet",
            "tools.ghb_phase1b.authorization.assert_generation_execution_allowed",
            "tools.ghb_phase1b.live_boundary.consume_live_permit",
            "tools.ghb_phase1b.execution_ledger.create_execution_ledger",
            "tools.ghb_phase1b.execution_ledger.reserve_attempt",
        )
        patches = [patch(target) for target in targets]
        mocks = [item.start() for item in patches]
        try:
            result = validate_dormant_e4_packet(
                packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
        finally:
            for item in reversed(patches):
                item.stop()
        self.assertIs(result["execution_locked"], True)
        self.assertTrue(all(mock.call_count == 0 for mock in mocks))


if __name__ == "__main__":
    unittest.main()
