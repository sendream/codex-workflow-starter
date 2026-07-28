from __future__ import annotations

import copy
import inspect
import unittest

from shared.canonical import digest_value
from verifier import assurance_targets_v2, verifier_b


_DIGEST_A = "sha256:" + "a" * 64
_DIGEST_B = "sha256:" + "b" * 64


def _leaf() -> dict[str, object]:
    body: dict[str, object] = {
        "identity": {
            "case_id": "case-001",
            "channel_contract_digest": _DIGEST_A,
            "channel_mode": "rpc",
            "generation": "ghb-calibration-v2-g2",
            "run_id": "run-001",
        },
        "leaf_kind": "oracle_literal",
        "media_type": "application/vnd.ghb.oracle-literal+json",
        "payload": {"observed": True},
        "role": "oracle-observation",
    }
    return {
        "record_type": "observational_leaf",
        **body,
        "leaf_digest": digest_value(body),
    }


def _catalog() -> dict[str, object]:
    return {
        "schema_version": 2,
        "suite_generation": "ghb-calibration-v2-g2",
        "mutations": [
            {
                "mutation_id": "m-1",
                "category": "self_proof",
                "target_role": "trial_evidence",
                "expected_rejection_code": "derived_leaf_forbidden",
            }
        ],
    }


class AssuranceTargetV2Tests(unittest.TestCase):
    def test_trial_evidence_baseline_accepts_and_derived_leaf_rejects(self) -> None:
        baseline = _leaf()
        assurance_targets_v2.validate_trial_evidence_target(
            baseline,
            expected_run_id="run-001",
        )

        mutated = copy.deepcopy(baseline)
        mutated["role"] = "status"
        body = {
            key: mutated[key]
            for key in (
                "identity",
                "leaf_kind",
                "media_type",
                "payload",
                "role",
            )
        }
        mutated["leaf_digest"] = digest_value(body)
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "derived_leaf_forbidden",
        ):
            assurance_targets_v2.validate_trial_evidence_target(
                mutated,
                expected_run_id="run-001",
            )

    def test_attestation_baselines_accept_and_each_delta_rejects(self) -> None:
        gate = {
            "target_kind": "gate_recomputation",
            "actual_boolean": True,
            "status": "pass",
        }
        assurance_targets_v2.validate_attestation_target(gate)
        mutated_gate = {**gate, "actual_boolean": False}
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "gate_recomputation_mismatch",
        ):
            assurance_targets_v2.validate_attestation_target(mutated_gate)

        campaign = {
            "target_kind": "campaign_eligibility",
            "all_required_pass": True,
            "attestation_requested": True,
        }
        assurance_targets_v2.validate_attestation_target(campaign)
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "campaign_ineligible",
        ):
            assurance_targets_v2.validate_attestation_target(
                {**campaign, "all_required_pass": False}
            )

        implementations = {
            "target_kind": "implementation_independence",
            "evaluator_a_digest": _DIGEST_A,
            "verifier_b_digest": _DIGEST_B,
        }
        assurance_targets_v2.validate_attestation_target(implementations)
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "verifier_independence_failed",
        ):
            assurance_targets_v2.validate_attestation_target(
                {**implementations, "verifier_b_digest": _DIGEST_A}
            )

    def test_claim_policy_baseline_accepts_and_predicate_delta_rejects(
        self,
    ) -> None:
        baseline = {
            "claim_id": "instrument-integrity",
            "claim_type": "instrument_integrity",
            "predicate_id": "step_exists",
            "expression_predicate_id": "step_exists",
        }
        assurance_targets_v2.validate_claim_policy_target(baseline)
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "claim_policy_mismatch",
        ):
            assurance_targets_v2.validate_claim_policy_target(
                {**baseline, "expression_predicate_id": "step_absent"}
            )

    def test_live_mutation_baseline_accepts_and_false_pass_rejects(
        self,
    ) -> None:
        baseline = {
            "expected_rejection_code": "mutation_integrity_failed",
            "actual_rejection_code": "mutation_integrity_failed",
            "claimed_status": "pass",
        }
        assurance_targets_v2.validate_live_mutation_target(baseline)
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "mutation_integrity_failed",
        ):
            assurance_targets_v2.validate_live_mutation_target(
                {
                    **baseline,
                    "actual_rejection_code": "not_rejected",
                }
            )

    def test_generation_closure_baseline_accepts_missing_slot_rejects(self) -> None:
        baseline = {
            "expected_slot_ids": ["slot-001"],
            "effective_slot_ids": ["slot-001"],
            "included_run_count": 1,
        }
        assurance_targets_v2.validate_generation_closure_target(baseline)
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "campaign_incomplete",
        ):
            assurance_targets_v2.validate_generation_closure_target(
                {**baseline, "effective_slot_ids": []}
            )

    def test_catalog_baseline_accepts_and_authority_drift_rejects(self) -> None:
        baseline = _catalog()
        expected = (
            (
                "m-1",
                "self_proof",
                "trial_evidence",
                "derived_leaf_forbidden",
            ),
        )
        assurance_targets_v2.validate_critical_mutation_catalog_target(
            baseline,
            expected_rows=expected,
        )
        mutated = copy.deepcopy(baseline)
        mutated["mutations"][0]["expected_rejection_code"] = "pass"
        with self.assertRaisesRegex(
            assurance_targets_v2.AssuranceTargetError,
            "mutation_integrity_failed",
        ):
            assurance_targets_v2.validate_critical_mutation_catalog_target(
                mutated,
                expected_rows=expected,
            )

    def test_unhashable_untrusted_values_fail_closed(self) -> None:
        for field in ("role", "leaf_kind"):
            with self.subTest(field=field):
                malformed = _leaf()
                malformed[field] = []
                with self.assertRaises(
                    assurance_targets_v2.AssuranceTargetError
                ):
                    assurance_targets_v2.validate_trial_evidence_target(
                        malformed,
                        expected_run_id="run-001",
                    )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._leaf(malformed, "run-001")

        with self.assertRaises(
            assurance_targets_v2.AssuranceTargetError
        ):
            assurance_targets_v2.validate_live_mutation_target(
                {
                    "expected_rejection_code": "expected",
                    "actual_rejection_code": "expected",
                    "claimed_status": [],
                }
            )

    def test_outer_verifier_consumes_the_same_pure_validators(self) -> None:
        source = inspect.getsource(verifier_b)
        for name in (
            "validate_trial_evidence_target",
            "validate_attestation_target",
            "validate_claim_policy_target",
            "validate_generation_closure_target",
            "validate_critical_mutation_catalog_target",
            "validate_live_mutation_target",
        ):
            self.assertIn(f"assurance_targets_v2.{name}", source)

    def test_validator_source_is_bound_into_verifier_digest(self) -> None:
        source = inspect.getsource(verifier_b._implementation_digest)
        self.assertIn("assurance_targets_v2", source)


if __name__ == "__main__":
    unittest.main()
