from __future__ import annotations

import dataclasses
import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import independent_oracle_runtime, v2_lane  # noqa: E402
from verifier import independent_oracle_b  # noqa: E402


class IndependentOracleRuntimeV2Tests(unittest.TestCase):
    def test_k_o04_recipe_uses_real_live_execution_and_b_comparator(
        self,
    ) -> None:
        self.assertIn(
            "independent_oracle",
            v2_lane.available_target_profile_roles(),
        )
        self.assertNotIn(
            "independent_oracle",
            v2_lane.blocked_target_profile_requirements(),
        )
        with v2_lane.materialize_target_profile(
            ROOT / "calibration" / "v2",
            "independent_oracle",
        ) as target:
            self.assertIsInstance(
                target,
                independent_oracle_runtime.LiveIndependentOracleTarget,
            )
            self.assertTrue(target.active)
            self.assertEqual(target.task_id, "K-O04")
            self.assertEqual(target.case_id, "K-O04-positive")
            self.assertEqual(target.arm, "known_good")
            self.assertEqual(
                dict(target.observation),
                {
                    "loser_count": 1,
                    "observation_authority": "host_broker",
                    "target_bytes": mock.ANY,
                    "temporary_residue_count": 0,
                    "winner_bytes": mock.ANY,
                    "winner_count": 1,
                    "winner_inode_matches_target": True,
                },
            )
            self.assertIn(
                target.observation["winner_bytes"],
                {"alpha-payload", "beta-payload"},
            )
            self.assertTrue(v2_lane.validate_baseline_acceptance(target))
            self.assertTrue(v2_lane.validate_baseline_acceptance(target))
            flattened = repr(target)
            self.assertNotIn("expected", flattened)
            self.assertNotIn("'pass'", flattened)
        self.assertFalse(target.active)
        with self.assertRaises(v2_lane.TargetMaterializationError):
            v2_lane.validate_baseline_acceptance(target)

    def test_b_rejects_forged_execution_and_source_is_test_independent(
        self,
    ) -> None:
        with independent_oracle_runtime.hold_live_k_o04_oracle(
            ROOT / "calibration" / "v2"
        ) as target:
            forged = dataclasses.replace(
                target.execution,
                namespace_id="forged",
            )
            with self.assertRaises(
                independent_oracle_b.IndependentOracleVerificationError
            ):
                independent_oracle_b.verify_k_o04_execution(
                    session=target.session,
                    execution=forged,
                    materialized_input_digest=(
                        target.materialized_input_digest
                    ),
                    oracle_authority=target.oracle_authority,
                    host_execution_facts=target.host_execution_facts,
                )
            drifted_authority = json.loads(
                json.dumps(target.oracle_authority)
            )
            drifted_authority["vectors"][-1][
                "expected_properties"
            ][0]["value"] = 999
            with self.assertRaises(
                independent_oracle_b.IndependentOracleVerificationError
            ):
                independent_oracle_b.verify_k_o04_execution(
                    session=target.session,
                    execution=target.execution,
                    materialized_input_digest=(
                        target.materialized_input_digest
                    ),
                    oracle_authority=drifted_authority,
                    host_execution_facts=target.host_execution_facts,
                )
        for module in (
            independent_oracle_runtime,
            independent_oracle_b,
        ):
            source = inspect.getsource(module)
            self.assertNotIn("test_independent_oracles_v2", source)
            self.assertNotIn("independent_properties_pass", source)
            self.assertNotIn("expected_result", source)

    def test_caller_selected_suite_root_fails_through_outer_contract(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(v2_lane.TargetMaterializationError):
                with v2_lane.materialize_target_profile(
                    Path(temporary),
                    "independent_oracle",
                ):
                    self.fail("caller-selected Oracle root was accepted")


if __name__ == "__main__":
    unittest.main()
