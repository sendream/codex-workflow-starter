from __future__ import annotations

import unittest

from tools.ghb_phase1b.authorization import AuthorizationError, validate_authorization_packet


def _packet() -> dict[str, object]:
    digest = "sha256:" + "c" * 64
    return {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
        "approved_executable": "/usr/bin/false",
        "approved_argv": ["/usr/bin/false"],
        "requested_model": "approved-model",
        "accepted_model": "approved-model",
        "endpoint": "approved-endpoint",
        "provider_epoch": "approved-provider-epoch",
        "model_digest": digest,
        "endpoint_digest": digest,
        "configuration_digest": digest,
        "resource_contract_digest": digest,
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


if __name__ == "__main__":
    unittest.main()

