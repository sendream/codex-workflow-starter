from __future__ import annotations

import copy
import hashlib
import unittest

from calibration import global_m0_contract
from verifier import global_m0_contract_b


def _d(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def _review() -> dict[str, object]:
    profile = global_m0_contract.build_review_profile()
    value = {
        "record_type": "calibration_i2_review",
        "suite_generation": global_m0_contract.G10,
        "review_scope": "global_m0",
        "global_m0_review_profile_digest": global_m0_contract.review_profile_digest(),
        "covered_task_ids": list(profile["required_task_ids"]),
        "covered_component_ids": list(profile["required_component_ids"]),
        "instrument_policy_digest": _d("a"),
        "verdict": "pass",
        "unresolved_findings": [],
        "suite_manifest_digest": _d("b"),
        "reviewed_source_bundle_digest": _d("c"),
        "reviewed_generation_index_digest": _d("d"),
        "reviewed_verified_closure_digest": _d("e"),
        "reviewed_pre_i2_result_digest": _d("f"),
        "reviewed_phase1a_report_digest": _d("g"),
        "reviewed_evidence_manifest_digest": _d("h"),
        "reviewed_handoff_manifest_digest": _d("i"),
        "reviewed_handoff_archive_digest": _d("j"),
    }
    value["record_digest"] = global_m0_contract.digest_without_record(value)
    return value


class GlobalM0ReviewV2Tests(unittest.TestCase):
    def test_profile_is_exact_and_a_b_agree(self) -> None:
        profile = global_m0_contract.build_review_profile()
        self.assertEqual(len(profile["required_task_ids"]), 8)
        self.assertEqual(len(profile["required_component_ids"]), 17)
        self.assertEqual(
            global_m0_contract.review_profile_digest(),
            global_m0_contract_b.review_profile_digest(),
        )
        self.assertTrue(global_m0_contract.validate_review_record(_review()))
        self.assertTrue(global_m0_contract_b.validate_review_record(_review()))

    def test_bounded_g9_or_relabelled_review_fails(self) -> None:
        record = _review()
        for mutate in (
            lambda value: value.__setitem__("review_scope", "bounded_critical"),
            lambda value: value.__setitem__("covered_task_ids", ["K-O04", "K-C02", "K-C03", "K-C04"]),
            lambda value: value.__setitem__("covered_component_ids", list(global_m0_contract.build_review_profile()["required_component_ids"][:-1])),
            lambda value: value.__setitem__("verdict", "inconclusive"),
        ):
            changed = copy.deepcopy(record)
            changed.pop("record_digest")
            mutate(changed)
            changed["record_digest"] = global_m0_contract.digest_without_record(changed)
            with self.assertRaises(ValueError):
                global_m0_contract.validate_review_record(changed)
            with self.assertRaises(ValueError):
                global_m0_contract_b.validate_review_record(changed)

    def test_g10_result_forbids_legacy_alias_and_requires_global_fields(self) -> None:
        valid = global_m0_contract.build_g10_result(
            local_required_gates_passed=True,
            global_m0_independent_established=False,
            attestation_allowed=False,
            phase1b_ready=False,
            review_digest=None,
        )
        self.assertTrue(global_m0_contract.validate_g10_result(valid))
        invalid = dict(valid)
        invalid["m0_independent_established"] = False
        with self.assertRaises(ValueError):
            global_m0_contract.validate_g10_result(invalid)
        invalid = dict(valid)
        invalid.pop("global_m0_independent_established")
        with self.assertRaises(ValueError):
            global_m0_contract_b.validate_g10_result(invalid)

    def test_gate_conjunction_only_turns_positive_with_exact_capacity(self) -> None:
        pre = global_m0_contract.build_g10_result(
            local_required_gates_passed=True,
            global_m0_independent_established=False,
            attestation_allowed=False,
            phase1b_ready=False,
            review_digest=None,
        )
        review = _review()
        producer = global_m0_contract.evaluate_global_m0_gate(
            pre_i2_result=pre,
            review_record=review,
            total_slots=167,
            mutation_vectors=95,
            candidate_negative_replacement_count=0,
        )
        verifier = global_m0_contract_b.evaluate_global_m0_gate(
            pre_i2_result=pre,
            review_record=review,
            total_slots=167,
            mutation_vectors=95,
            candidate_negative_replacement_count=0,
        )
        self.assertEqual(producer, verifier)
        self.assertTrue(producer["global_m0_independent_established"])
        blocked = global_m0_contract.evaluate_global_m0_gate(
            pre_i2_result=pre,
            review_record=review,
            total_slots=167,
            mutation_vectors=94,
            candidate_negative_replacement_count=0,
        )
        self.assertFalse(blocked["global_m0_independent_established"])

    def test_pre_i2_result_cannot_grant_attestation_or_phase1b(self) -> None:
        invalid = global_m0_contract.build_g10_result(
            local_required_gates_passed=True,
            global_m0_independent_established=False,
            attestation_allowed=True,
            phase1b_ready=False,
            review_digest=None,
        )
        with self.assertRaises(ValueError):
            global_m0_contract.validate_g10_result(invalid)
        with self.assertRaises(ValueError):
            global_m0_contract_b.validate_g10_result(invalid)


if __name__ == "__main__":
    unittest.main()
