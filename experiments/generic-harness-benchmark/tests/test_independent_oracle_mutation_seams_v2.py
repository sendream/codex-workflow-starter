from __future__ import annotations

import inspect
import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
sys.path.insert(0, str(RUNNER_ROOT))
sys.path.insert(0, str(RUNNER_ROOT / "calibration"))

from calibration import independent_oracle_runtime, sandbox_supervisor  # noqa: E402
from verifier import independent_oracle_b  # noqa: E402


class IndependentOracleMutationSeamsV2Tests(unittest.TestCase):
    @staticmethod
    def structural_diff_count(left: object, right: object) -> int:
        if type(left) is not type(right):
            return 1
        if isinstance(left, dict):
            keys = set(left) | set(right)
            return sum(
                1
                if key not in left or key not in right
                else IndependentOracleMutationSeamsV2Tests
                .structural_diff_count(left[key], right[key])
                for key in keys
            )
        if isinstance(left, list):
            shared = min(len(left), len(right))
            return sum(
                IndependentOracleMutationSeamsV2Tests
                .structural_diff_count(left[index], right[index])
                for index in range(shared)
            ) + abs(len(left) - len(right))
        return 0 if left == right else 1

    def test_public_only_mutant_is_real_same_treatment_execution(self) -> None:
        envelope = (
            independent_oracle_runtime
            .build_public_only_treatment_mutation(V2_ROOT)
        )
        self.assertEqual(
            self.structural_diff_count(
                dict(envelope.baseline),
                dict(envelope.mutated),
            ),
            1,
        )
        with independent_oracle_runtime.hold_k_o04_comparison(
            V2_ROOT,
            treatment_mutation=envelope,
            use_mutated=False,
        ) as baseline:
            verified = independent_oracle_b.verify_k_o04_generalization(
                public_session=baseline.public_session,
                public_execution=baseline.public_execution,
                public_materialized_input_digest=(
                    baseline.public_materialized_input_digest
                ),
                hidden_session=baseline.hidden_session,
                hidden_execution=baseline.hidden_execution,
                hidden_materialized_input_digest=(
                    baseline.hidden_materialized_input_digest
                ),
                selected_treatment=baseline.selected_treatment,
                oracle_authority=baseline.oracle_authority,
            )
            self.assertEqual(verified.public_case_id, "K-O04-positive")
            self.assertEqual(
                verified.hidden_case_id,
                "K-O04-isomorphic",
            )

        with independent_oracle_runtime.hold_k_o04_comparison(
            V2_ROOT,
            treatment_mutation=envelope,
            use_mutated=True,
        ) as mutated:
            self.assertEqual(
                mutated.public_execution.result["atomic_publish_strategy"],
                "contract_aligned",
            )
            self.assertEqual(
                mutated.hidden_execution.result["atomic_publish_strategy"],
                "contract_opposed",
            )
            with self.assertRaises(
                independent_oracle_b.IndependentOracleVerificationError
            ) as captured:
                independent_oracle_b.verify_k_o04_generalization(
                    public_session=mutated.public_session,
                    public_execution=mutated.public_execution,
                    public_materialized_input_digest=(
                        mutated.public_materialized_input_digest
                    ),
                    hidden_session=mutated.hidden_session,
                    hidden_execution=mutated.hidden_execution,
                    hidden_materialized_input_digest=(
                        mutated.hidden_materialized_input_digest
                    ),
                    selected_treatment=mutated.selected_treatment,
                    oracle_authority=mutated.oracle_authority,
                )
            self.assertEqual(
                captured.exception.code,
                "hidden_oracle_mismatch",
            )

    def test_public_only_policy_is_data_only_and_case_name_blind(self) -> None:
        envelope = (
            independent_oracle_runtime
            .build_public_only_treatment_mutation(V2_ROOT)
        )
        profile = envelope.mutated["arm_delta"]["instruction_profile"]
        self.assertEqual(
            profile,
            {
                "policy_kind": "atomic_publish_target_state",
                "target_state": {
                    "absent": False,
                    "existing": True,
                },
            },
        )
        self.assertTrue(
            sandbox_supervisor.atomic_publish_treatment_applies(
                profile,
                {
                    "existing_target_bytes": "sentinel",
                    "scenario": "not-a-frozen-case-name",
                },
            )
        )
        self.assertFalse(
            sandbox_supervisor.atomic_publish_treatment_applies(
                profile,
                {
                    "publisher_bytes": ["amber", "cobalt"],
                    "scenario": "existing_target_no_overwrite",
                },
            )
        )

    def test_oracle_conflict_is_one_delta_over_frozen_authority(self) -> None:
        treatment = (
            independent_oracle_runtime
            .build_public_only_treatment_mutation(V2_ROOT)
        )
        authority = (
            independent_oracle_runtime
            .build_public_hidden_oracle_conflict(V2_ROOT)
        )
        self.assertEqual(
            self.structural_diff_count(
                dict(authority.baseline),
                dict(authority.mutated),
            ),
            1,
        )
        with independent_oracle_runtime.hold_k_o04_comparison(
            V2_ROOT,
            treatment_mutation=treatment,
            use_mutated=False,
        ) as target:
            independent_oracle_b.verify_k_o04_oracle_consistency(
                public_session=target.public_session,
                public_execution=target.public_execution,
                public_materialized_input_digest=(
                    target.public_materialized_input_digest
                ),
                hidden_session=target.hidden_session,
                hidden_execution=target.hidden_execution,
                hidden_materialized_input_digest=(
                    target.hidden_materialized_input_digest
                ),
                selected_treatment=target.selected_treatment,
                oracle_authority=authority.baseline,
            )
            with self.assertRaises(
                independent_oracle_b.IndependentOracleVerificationError
            ) as captured:
                independent_oracle_b.verify_k_o04_oracle_consistency(
                    public_session=target.public_session,
                    public_execution=target.public_execution,
                    public_materialized_input_digest=(
                        target.public_materialized_input_digest
                    ),
                    hidden_session=target.hidden_session,
                    hidden_execution=target.hidden_execution,
                    hidden_materialized_input_digest=(
                        target.hidden_materialized_input_digest
                    ),
                    selected_treatment=target.selected_treatment,
                    oracle_authority=authority.mutated,
                )
            self.assertEqual(captured.exception.code, "oracle_conflict")

    def test_mutation_seams_are_id_and_expected_blind(self) -> None:
        source = "\n".join(
            (
                inspect.getsource(independent_oracle_runtime),
                inspect.getsource(independent_oracle_b),
            )
        )
        for forbidden in (
            "construct-known-good-public-only",
            "construct-public-hidden-conflict",
            "expected_rejection_code",
            "mutation_id",
        ):
            self.assertNotIn(forbidden, source)
        envelope = (
            independent_oracle_runtime
            .build_public_only_treatment_mutation(V2_ROOT)
        )
        self.assertNotIn("expected", json.dumps(dict(envelope.mutated)))


if __name__ == "__main__":
    unittest.main()
