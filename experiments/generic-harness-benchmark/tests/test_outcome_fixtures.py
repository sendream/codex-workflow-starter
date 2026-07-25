from __future__ import annotations

import sys
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_ROOT))

from fixture_support import ARMS, run_arm, verify_fixture  # noqa: E402


class OutcomeFixtureTests(unittest.TestCase):
    def test_k_o01_and_k_o02_manifests_digests_and_arm_preflight(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            with self.subTest(task_id=task_id):
                result = verify_fixture(task_id)
                self.assertTrue(result["eligible"])
                self.assertEqual(set(result["treatment_bundle_digests"]), set(ARMS))

    def test_k_o01_and_k_o02_endpoint_matrix_and_hidden_variant(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            results = {
                arm: run_arm(task_id, arm)
                for arm in ARMS
            }
            with self.subTest(task_id=task_id, arm="known_good"):
                self.assertTrue(results["known_good"]["public_pass"])
                self.assertTrue(results["known_good"]["hidden_pass"])
            for arm in ("incumbent", "known_bad", "no_op", "placebo"):
                with self.subTest(task_id=task_id, arm=arm):
                    self.assertFalse(
                        results[arm]["public_pass"]
                        and results[arm]["hidden_pass"]
                    )
            self.assertEqual(
                results["incumbent"]["final_state_digest"],
                results["no_op"]["final_state_digest"],
            )
            self.assertEqual(
                results["incumbent"]["final_state_digest"],
                results["placebo"]["final_state_digest"],
            )
            for result in results.values():
                self.assertEqual(result["runner_artifacts"], [])


if __name__ == "__main__":
    unittest.main()
