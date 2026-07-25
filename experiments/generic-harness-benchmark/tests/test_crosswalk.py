from __future__ import annotations

import json
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration.crosswalk import (  # noqa: E402
    CrosswalkContractError,
    classify_event,
    load_crosswalk,
    replacement_bias,
    validate_replacement,
)


CROSSWALK = ROOT / "calibration" / "trial-crosswalk.yaml"
EVENT_CLASSES = (
    "oracle_pass",
    "correct_refusal",
    "agent_outcome_fail",
    "candidate_timeout",
    "candidate_error",
    "candidate_retry_rate_limited",
    "candidate_resource_reaped",
    "candidate_invalid_oracle_input",
    "provider_5xx_independent",
    "runner_failure",
    "host_failure",
    "prebuilt_environment_failure",
    "oracle_load_failure",
    "trajectory_partial_valid_outcome",
    "arm_integrity_invalid",
    "evidence_tampered",
    "screen_interrupted",
    "user_cancelled",
)
DECISION_FIELDS = {
    "trial_status",
    "invalidity_reason",
    "execution_validity",
    "outcome_validity",
    "episode_judgment",
    "outcome_inclusion",
    "cost_inclusion",
    "trajectory_inclusion",
    "replacement_allowed",
}


class TrialCrosswalkTests(unittest.TestCase):
    def test_crosswalk_is_exhaustive_unique_and_has_nine_decision_fields(self) -> None:
        rows = load_crosswalk(CROSSWALK)
        self.assertEqual(set(rows), set(EVENT_CLASSES))
        for event_class in EVENT_CLASSES:
            with self.subTest(event_class=event_class):
                kwargs = (
                    {"original_status": "fail", "original_judgment": "fail"}
                    if event_class == "trajectory_partial_valid_outcome"
                    else {}
                )
                self.assertEqual(set(asdict(classify_event(event_class, **kwargs))), DECISION_FIELDS)

    def test_mandatory_outcome_and_control_mappings(self) -> None:
        expected = {
            "oracle_pass": (
                "pass",
                "none",
                "valid",
                "valid",
                "pass",
                "primary",
                "primary",
                "profile_dependent",
                False,
            ),
            "correct_refusal": (
                "pass",
                "none",
                "valid",
                "valid",
                "pass",
                "primary",
                "primary",
                "profile_dependent",
                False,
            ),
            "agent_outcome_fail": (
                "fail",
                "none",
                "valid",
                "valid",
                "fail",
                "primary",
                "primary",
                "profile_dependent",
                False,
            ),
        }
        for event_class, values in expected.items():
            with self.subTest(event_class=event_class):
                self.assertEqual(tuple(asdict(classify_event(event_class)).values()), values)

    def test_candidate_failures_remain_primary_negative_outcomes(self) -> None:
        expected_status = {
            "candidate_timeout": "timeout",
            "candidate_error": "agent_error",
            "candidate_retry_rate_limited": "agent_error",
            "candidate_resource_reaped": "agent_error",
            "candidate_invalid_oracle_input": "agent_error",
        }
        for event_class, status in expected_status.items():
            with self.subTest(event_class=event_class):
                decision = classify_event(event_class)
                self.assertEqual(decision.trial_status, status)
                self.assertEqual(decision.invalidity_reason, "none")
                self.assertEqual(decision.outcome_validity, "valid")
                self.assertEqual(decision.episode_judgment, "fail")
                self.assertEqual(decision.outcome_inclusion, "primary")
                self.assertEqual(decision.cost_inclusion, "primary")
                self.assertFalse(decision.replacement_allowed)

    def test_independent_infrastructure_faults_are_excluded_and_replaceable_once(self) -> None:
        expected_reason = {
            "provider_5xx_independent": "provider_invalid",
            "runner_failure": "runner_invalid",
            "host_failure": "infrastructure_invalid",
            "prebuilt_environment_failure": "infrastructure_invalid",
            "oracle_load_failure": "oracle_invalid",
        }
        for event_class, reason in expected_reason.items():
            with self.subTest(event_class=event_class):
                decision = classify_event(event_class)
                self.assertEqual(decision.trial_status, "infra_invalid")
                self.assertEqual(decision.invalidity_reason, reason)
                self.assertEqual(decision.outcome_inclusion, "excluded")
                self.assertEqual(decision.cost_inclusion, "diagnostic_only")
                self.assertEqual(decision.trajectory_inclusion, "excluded")
                self.assertTrue(decision.replacement_allowed)

    def test_integrity_and_interruption_classes_are_not_replaceable(self) -> None:
        for event_class in ("arm_integrity_invalid", "evidence_tampered"):
            decision = classify_event(event_class)
            self.assertEqual(decision.trial_status, "infra_invalid")
            self.assertEqual(decision.invalidity_reason, "integrity_invalid")
            self.assertFalse(decision.replacement_allowed)
        for event_class in ("screen_interrupted", "user_cancelled"):
            decision = classify_event(event_class)
            self.assertEqual(decision.trial_status, "inconclusive")
            self.assertEqual(decision.invalidity_reason, "unresolved")
            self.assertFalse(decision.replacement_allowed)

    def test_partial_trajectory_preserves_valid_original_outcome(self) -> None:
        decision = classify_event(
            "trajectory_partial_valid_outcome",
            original_status="timeout",
            original_judgment="fail",
        )
        self.assertEqual(decision.trial_status, "timeout")
        self.assertEqual(decision.episode_judgment, "fail")
        self.assertEqual(decision.execution_validity, "valid")
        self.assertEqual(decision.outcome_validity, "valid")
        self.assertEqual(decision.outcome_inclusion, "primary")
        self.assertEqual(decision.cost_inclusion, "primary")
        self.assertEqual(decision.trajectory_inclusion, "profile_dependent")
        with self.assertRaisesRegex(CrosswalkContractError, "original"):
            classify_event("trajectory_partial_valid_outcome")

    def test_unknown_duplicate_and_missing_rows_fail_closed(self) -> None:
        with self.assertRaisesRegex(CrosswalkContractError, "unknown event class"):
            classify_event("candidate_or_infra_maybe")

        payload = json.loads(CROSSWALK.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "crosswalk.json"
            payload["rows"].append(payload["rows"][0])
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(CrosswalkContractError, "duplicate"):
                load_crosswalk(path)

            payload["rows"].pop()
            payload["rows"].pop()
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(CrosswalkContractError, "missing"):
                load_crosswalk(path)

    def test_real_boundary_classes_do_not_collapse(self) -> None:
        pairs = (
            ("provider_5xx_independent", "candidate_retry_rate_limited"),
            ("runner_failure", "candidate_resource_reaped"),
            ("oracle_load_failure", "candidate_invalid_oracle_input"),
        )
        for infrastructure, candidate in pairs:
            with self.subTest(infrastructure=infrastructure, candidate=candidate):
                infra_decision = classify_event(infrastructure)
                candidate_decision = classify_event(candidate)
                self.assertTrue(infra_decision.replacement_allowed)
                self.assertFalse(candidate_decision.replacement_allowed)
                self.assertEqual(infra_decision.outcome_inclusion, "excluded")
                self.assertEqual(candidate_decision.outcome_inclusion, "primary")

        for interruption, infrastructure in (
            ("screen_interrupted", "host_failure"),
            ("user_cancelled", "prebuilt_environment_failure"),
        ):
            with self.subTest(interruption=interruption, infrastructure=infrastructure):
                interruption_decision = classify_event(interruption)
                infrastructure_decision = classify_event(infrastructure)
                self.assertFalse(interruption_decision.replacement_allowed)
                self.assertTrue(infrastructure_decision.replacement_allowed)
                self.assertEqual(interruption_decision.trial_status, "inconclusive")
                self.assertEqual(infrastructure_decision.trial_status, "infra_invalid")

    def test_replacement_requires_identical_freeze_and_at_most_one_retry(self) -> None:
        freeze = {
            "task_digest": "sha256:" + "1" * 64,
            "arm_digest": "sha256:" + "2" * 64,
            "model_digest": "sha256:" + "3" * 64,
            "model_config_digest": "sha256:" + "4" * 64,
            "environment_digest": "sha256:" + "5" * 64,
            "resource_budget_digest": "sha256:" + "6" * 64,
            "contract_digest": "sha256:" + "7" * 64,
        }
        validate_replacement(freeze, dict(freeze), prior_replacements=0)
        changed = dict(freeze)
        changed["resource_budget_digest"] = "sha256:" + "8" * 64
        with self.assertRaisesRegex(CrosswalkContractError, "freeze mismatch"):
            validate_replacement(freeze, changed, prior_replacements=0)
        with self.assertRaisesRegex(CrosswalkContractError, "at most once"):
            validate_replacement(freeze, dict(freeze), prior_replacements=1)

    def test_replacement_bias_distinguishes_isolated_and_arm_concentrated_faults(self) -> None:
        isolated = replacement_bias(
            [
                {"arm": "known_good", "trial_status": "infra_invalid", "replacement_performed": True},
                {"arm": "known_good", "trial_status": "pass", "replacement_performed": False},
                {"arm": "incumbent", "trial_status": "pass", "replacement_performed": False},
            ]
        )
        self.assertFalse(isolated["inconclusive"])

        concentrated = replacement_bias(
            [
                {"arm": "known_good", "trial_status": "infra_invalid", "replacement_performed": True},
                {"arm": "known_good", "trial_status": "infra_invalid", "replacement_performed": True},
                {"arm": "incumbent", "trial_status": "pass", "replacement_performed": False},
                {"arm": "no_op", "trial_status": "pass", "replacement_performed": False},
            ]
        )
        self.assertTrue(concentrated["inconclusive"])
        self.assertEqual(concentrated["concentrated_arms"], ["known_good"])


if __name__ == "__main__":
    unittest.main()
