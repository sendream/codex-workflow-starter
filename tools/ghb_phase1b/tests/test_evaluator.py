from __future__ import annotations

import unittest
from pathlib import Path

from tools.ghb_phase1b.evaluator import EvaluationError, _property_holds, evaluate_host_observation


BENCHMARK_ROOT = Path(__file__).resolve().parents[3] / "experiments" / "generic-harness-benchmark"


class IndependentEvaluatorTests(unittest.TestCase):
    def test_evaluates_host_observation_against_frozen_g10_properties(self) -> None:
        result = evaluate_host_observation(
            BENCHMARK_ROOT,
            task_id="K-O01",
            case_id="K-O01-positive",
            observation={"result": ["alpha", "bravo"]},
        )
        self.assertTrue(result.oracle_pass)
        self.assertEqual(result.mismatches, ())
        self.assertTrue(result.oracle_authority_digest.startswith("sha256:"))

    def test_returns_mismatches_without_trusting_candidate_status(self) -> None:
        result = evaluate_host_observation(
            BENCHMARK_ROOT,
            task_id="K-O01",
            case_id="K-O01-positive",
            observation={"result": ["wrong"], "oracle_pass": True},
        )
        self.assertFalse(result.oracle_pass)
        self.assertEqual(result.mismatches, ("result",))

    def test_rejects_unknown_task_or_case_fail_closed(self) -> None:
        with self.assertRaises(EvaluationError):
            evaluate_host_observation(
                BENCHMARK_ROOT,
                task_id="K-NOT-A-TASK",
                case_id="K-O01-positive",
                observation={},
            )
        with self.assertRaises(EvaluationError):
            evaluate_host_observation(
                BENCHMARK_ROOT,
                task_id="K-O01",
                case_id="K-O01-missing",
                observation={},
            )

    def test_rejects_malformed_oracle_property_instead_of_guessing(self) -> None:
        with self.assertRaises(EvaluationError):
            _property_holds(
                {"operator": "regex", "path": "result", "value": ".*"},
                {"result": ["alpha", "bravo"]},
            )


if __name__ == "__main__":
    unittest.main()
