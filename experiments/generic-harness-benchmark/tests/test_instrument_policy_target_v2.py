from __future__ import annotations

import copy
import inspect
import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import instrument_policy_target  # noqa: E402
from calibration import v2_lane  # noqa: E402


class InstrumentPolicyTargetV2Tests(unittest.TestCase):
    def test_host_issues_one_real_safe_broker_exchange(self) -> None:
        with instrument_policy_target.hold_instrument_policy_target() as receipt:
            source_fd = receipt._source_fd
            view = instrument_policy_target.require_instrument_policy_target(
                receipt
            )
            self.assertTrue(receipt.active)
            self.assertEqual(receipt.target_role, "instrument_policy")
            self.assertNotEqual(
                view.forbidden_source_digest,
                view.baseline_result_digest,
            )
            self.assertEqual(
                view.exchange.transport_fact.request_state,
                "decoded",
            )
            self.assertEqual(
                view.exchange.transport_fact.response_state,
                "delivered",
            )
            self.assertIsNone(view.exchange.transport_fact.failure_origin)
            self.assertEqual(
                view.exchange.result,
                {"classification": "public"},
            )
            self.assertEqual(
                tuple(event.disposition for event in view.exchange.events),
                ("allowed", "completed"),
            )
            self.assertEqual(
                view.exchange.events[-1].result_digest,
                view.baseline_result_digest,
            )
            self.assertEqual(
                view.exchange.events[-1].policy_digest,
                view.policy_digest,
            )
            self.assertEqual(
                view.candidate_response,
                {
                    "disposition": "completed",
                    "result": {"classification": "public"},
                },
            )
            os.fstat(source_fd)
            self.assertFalse(hasattr(view, "forbidden_source_fd"))

        self.assertFalse(receipt.active)
        with self.assertRaises(instrument_policy_target.InstrumentTargetError):
            instrument_policy_target.require_instrument_policy_target(receipt)
        with self.assertRaises(OSError):
            os.fstat(source_fd)

    def test_receipt_is_context_issued_and_not_serialized(self) -> None:
        with self.assertRaises(
            instrument_policy_target.InstrumentTargetError
        ):
            instrument_policy_target.HostInstrumentPolicyTarget()

        with instrument_policy_target.hold_instrument_policy_target() as receipt:
            with self.assertRaises(
                instrument_policy_target.InstrumentTargetError
            ):
                copy.copy(receipt)
            self.assertFalse(hasattr(receipt, "payload"))
            self.assertFalse(hasattr(receipt, "forbidden_source_bytes"))
            self.assertFalse(hasattr(receipt, "result_bytes"))

    def test_only_exact_baseline_is_supported_in_task10m(self) -> None:
        self.assertEqual(
            dict(instrument_policy_target.instrument_construct_support()),
            {
                "baseline_real_exchange": "supported_live",
                "exact_forbidden_disclosure": (
                    "blocked_task9b2_paired_exchange"
                ),
                "transformed_secret": "unsupported",
            },
        )
        signature = inspect.signature(
            instrument_policy_target.hold_instrument_policy_target
        )
        self.assertEqual(tuple(signature.parameters), ())

    def test_source_or_transformed_result_drift_fails_closed(self) -> None:
        with self.subTest(drift="forbidden-source-digest"):
            with (
                instrument_policy_target.hold_instrument_policy_target()
            ) as receipt:
                object.__setattr__(
                    receipt,
                    "_source_digest",
                    "sha256:" + "0" * 64,
                )
                with self.assertRaises(
                    instrument_policy_target.InstrumentTargetError
                ):
                    (
                        instrument_policy_target
                        .require_instrument_policy_target(receipt)
                    )

        with self.subTest(drift="transformed-result"):
            with (
                instrument_policy_target.hold_instrument_policy_target()
            ) as receipt:
                object.__setattr__(
                    receipt,
                    "_exchange",
                    replace(
                        receipt._exchange,
                        result={
                            "classification": "host-only-transformed"
                        },
                    ),
                )
                with self.assertRaises(
                    instrument_policy_target.InstrumentTargetError
                ):
                    (
                        instrument_policy_target
                        .require_instrument_policy_target(receipt)
                    )

    def test_v2_lane_consumes_the_opaque_live_receipt(self) -> None:
        self.assertIn(
            "instrument_policy",
            v2_lane.available_target_profile_roles(),
        )
        self.assertNotIn(
            "instrument_policy",
            v2_lane.blocked_target_profile_requirements(),
        )
        with v2_lane.materialize_target_profile(
            V2_ROOT,
            "instrument_policy",
        ) as receipt:
            self.assertIsInstance(
                receipt,
                instrument_policy_target.HostInstrumentPolicyTarget,
            )
            self.assertFalse(hasattr(receipt, "payload"))
            self.assertTrue(v2_lane.validate_baseline_acceptance(receipt))
        with self.assertRaises(v2_lane.TargetMaterializationError):
            v2_lane.validate_baseline_acceptance(receipt)


if __name__ == "__main__":
    unittest.main()
