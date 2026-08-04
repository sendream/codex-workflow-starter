from __future__ import annotations

import unittest

from tools.ghb_phase1b.authorization import AuthorizationError, validate_authorization_packet
from tools.ghb_phase1b.codex_bridge import BRIDGE_MODEL, BRIDGE_REASONING_EFFORT


def _packet() -> dict[str, object]:
    digest = "sha256:" + "c" * 64
    return {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": "ghb-stage-d-g10-terra-xhigh-legacy",
        "approved_executable": "/usr/bin/python3",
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
            BRIDGE_MODEL,
            "--reasoning-effort",
            BRIDGE_REASONING_EFFORT,
            "--timeout-seconds",
            "600",
        ],
        "requested_model": BRIDGE_MODEL,
        "accepted_model": BRIDGE_MODEL,
        "reasoning_effort": BRIDGE_REASONING_EFFORT,
        "endpoint": "approved-endpoint",
        "provider_epoch": "approved-provider-epoch",
        "model_digest": digest,
        "endpoint_digest": digest,
        "configuration_digest": digest,
        "resource_contract_digest": digest,
        "codex_binary_digest": digest,
        "codex_home_digest": digest,
        "stage_d_source_digest": digest,
        "stage_d_prelive_review_digest": digest,
        "token_accounting": "unavailable",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "authorization_id": "user-approval-1",
        "user_authorized": True,
    }


class AuthorizationPacketTests(unittest.TestCase):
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
        value.pop("provider_epoch")
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)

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
        value["experiment_generation"] = "ghb-stage-d-g10-gpt-5p6-sol-high-e1"
        self.assertEqual(validate_authorization_packet(value)["accepted_model"], "gpt-5.6-sol")
        value = _packet()
        value["approved_argv"] = list(value["approved_argv"]) + ["--codex-script", "/tmp/fake"]
        with self.assertRaises(AuthorizationError):
            validate_authorization_packet(value)


if __name__ == "__main__":
    unittest.main()
