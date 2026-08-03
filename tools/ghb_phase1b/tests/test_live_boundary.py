from __future__ import annotations

import unittest

from tools.ghb_phase1b.authorization import AuthorizationError
from tools.ghb_phase1b.frozen_inputs import FrozenInputs
from tools.ghb_phase1b.live_boundary import LiveBoundaryError, validate_live_boundary
from tools.ghb_phase1b.manifest import build_stage_d_manifest


def _digest(letter: str) -> str:
    return "sha256:" + letter * 64


def _frozen() -> FrozenInputs:
    return FrozenInputs(
        generation="ghb-calibration-v2-g10",
        implementation_commit="0" * 40,
        handoff_archive_digest=_digest("a"),
        review_digest=_digest("b"),
        result_digest=_digest("c"),
        attestation_digest=_digest("d"),
    )


def _packet() -> dict[str, object]:
    return {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
        "approved_executable": "/usr/bin/false",
        "approved_argv": ["/usr/bin/false", "--fixed"],
        "requested_model": "requested-model",
        "accepted_model": "accepted-model",
        "endpoint": "approved-endpoint",
        "provider_epoch": "provider-epoch",
        "model_digest": _digest("e"),
        "endpoint_digest": _digest("f"),
        "configuration_digest": _digest("0"),
        "resource_contract_digest": _digest("1"),
        "token_accounting": "unavailable",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "authorization_id": "approval-1",
        "user_authorized": True,
    }


def _manifest(packet: dict[str, object]) -> dict[str, object]:
    return build_stage_d_manifest(
        frozen=_frozen(),
        model_digest=str(packet["model_digest"]),
        endpoint_digest=str(packet["endpoint_digest"]),
        configuration_digest=str(packet["configuration_digest"]),
        provider_epoch=str(packet["provider_epoch"]),
        resource_contract_digest=str(packet["resource_contract_digest"]),
    )


class LiveBoundaryTests(unittest.TestCase):
    def test_valid_packet_manifest_and_argv_are_bound(self) -> None:
        packet = _packet()
        result = validate_live_boundary(
            manifest=_manifest(packet),
            authorization_packet=packet,
            adapter_argv=("/usr/bin/false", "--fixed"),
        )
        self.assertEqual(result["authorization_id"], "approval-1")
        self.assertEqual(result["trial_cap"], 120)

    def test_manifest_digest_drift_is_rejected(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        manifest["model_digest"] = _digest("9")
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=("/usr/bin/false", "--fixed"),
            )

    def test_adapter_argv_drift_is_rejected(self) -> None:
        packet = _packet()
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=_manifest(packet),
                authorization_packet=packet,
                adapter_argv=("/usr/bin/true", "--fixed"),
            )

    def test_missing_packet_is_fail_closed(self) -> None:
        packet = _packet()
        with self.assertRaises((LiveBoundaryError, AuthorizationError)):
            validate_live_boundary(
                manifest=_manifest(packet),
                authorization_packet=None,
                adapter_argv=("/usr/bin/false", "--fixed"),
            )


if __name__ == "__main__":
    unittest.main()
