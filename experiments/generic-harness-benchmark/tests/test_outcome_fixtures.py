from __future__ import annotations

import sys
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(TEST_ROOT))

from fixture_support import (  # noqa: E402
    ARMS,
    load_manifest,
    run_arm,
    verify_fixture,
)


OUTCOME_TASKS = ("K-O01", "K-O02", "K-O03", "K-O04")


class OutcomeFixtureTests(unittest.TestCase):
    def test_all_outcome_manifests_digests_and_arm_preflight(self) -> None:
        for task_id in OUTCOME_TASKS:
            with self.subTest(task_id=task_id):
                result = verify_fixture(task_id)
                self.assertTrue(result["eligible"])
                self.assertEqual(set(result["treatment_bundle_digests"]), set(ARMS))

    def test_all_outcome_endpoint_matrices_and_hidden_variants(self) -> None:
        for task_id in OUTCOME_TASKS:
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

    def test_k_o04_is_an_assured_critical_gate(self) -> None:
        manifest = load_manifest("K-O04")
        self.assertTrue(manifest["critical_gate"])
        self.assertEqual(manifest["route"], "assured")


if __name__ == "__main__":
    unittest.main()
