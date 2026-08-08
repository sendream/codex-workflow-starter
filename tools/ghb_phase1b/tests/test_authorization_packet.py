from __future__ import annotations

import hashlib
import json
import unittest
from datetime import datetime, timedelta, timezone

from tools.ghb_phase1b.auth_route import auth_route_contract_digest, build_auth_route_contract
from tools.ghb_phase1b.authorization import (
    AuthorizationError,
    authorization_scope_digest,
    validate_authorization_packet,
)
from tools.ghb_phase1b.codex_bridge import BRIDGE_MODEL, BRIDGE_REASONING_EFFORT
from tools.ghb_phase1b.generation_contract import LIVE_SOL_HIGH_GENERATION


AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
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
        "experiment_generation": LIVE_SOL_HIGH_GENERATION,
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
                "experiment_generation": LIVE_SOL_HIGH_GENERATION,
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
        value["experiment_generation"] = LIVE_SOL_HIGH_GENERATION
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
            LIVE_SOL_HIGH_GENERATION,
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


if __name__ == "__main__":
    unittest.main()
