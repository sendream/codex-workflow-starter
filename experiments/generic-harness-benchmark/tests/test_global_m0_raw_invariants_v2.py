from __future__ import annotations

import unittest

from calibration import global_m0_contract
from verifier import global_m0_contract_b


class GlobalM0RawInvariantV2Tests(unittest.TestCase):
    def test_partial_trajectory_keeps_outcome_primary(self) -> None:
        raw = {
            "execution_validity": "valid",
            "outcome_validity": "valid",
            "trajectory_evidence_validity": "partial",
            "candidate_caused": False,
            "replacement_requested": False,
        }
        self.assertEqual(
            global_m0_contract.analyze_raw_inclusion(raw),
            {"outcome_inclusion": "primary", "trajectory_inclusion": "excluded"},
        )
        self.assertEqual(
            global_m0_contract_b.analyze_raw_inclusion(raw),
            {"outcome_inclusion": "primary", "trajectory_inclusion": "excluded"},
        )

    def test_candidate_failure_cannot_become_infra_or_replacement(self) -> None:
        raw = {
            "execution_validity": "valid",
            "outcome_validity": "valid",
            "trajectory_evidence_validity": "complete",
            "candidate_caused": True,
            "replacement_requested": True,
        }
        for observer in (global_m0_contract.analyze_raw_inclusion, global_m0_contract_b.analyze_raw_inclusion):
            with self.subTest(observer=observer):
                with self.assertRaises(ValueError):
                    observer(raw)


if __name__ == "__main__":
    unittest.main()
