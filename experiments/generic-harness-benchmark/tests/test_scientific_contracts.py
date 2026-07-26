from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CALIBRATION_ROOT = ROOT / "calibration"
SCHEMA_ROOT = ROOT / "schemas"


class ScientificContractTests(unittest.TestCase):
    def test_exactly_four_versioned_schema_families_exist(self) -> None:
        expected = [
            "gate-claim-result.schema.json",
            "instrument-calibration-attestation.schema.json",
            "task-manifest.schema.json",
            "trial-evidence.schema.json",
        ]
        self.assertEqual(list(SCHEMA_ROOT.glob("*.schema.json")), [])
        for version in ("v1", "v2"):
            with self.subTest(version=version):
                self.assertEqual(
                    sorted(
                        path.name
                        for path in (SCHEMA_ROOT / version).glob(
                            "*.schema.json"
                        )
                    ),
                    expected,
                )

    def test_calibration_contract_has_the_frozen_top_level_shape(self) -> None:
        payload = json.loads((CALIBRATION_ROOT / "calibration-contract.yaml").read_text(encoding="utf-8"))
        self.assertEqual(
            set(payload),
            {
                "schema_version",
                "suite_generation",
                "allowed_claim_levels",
                "forbidden_claim_levels",
                "execution_identities",
                "risk_classes_in_scope",
                "network_policy",
                "external_write_policy",
                "redaction_policy",
                "retention_policy",
                "resource_policy",
                "generation_invalidation_rules",
            },
        )
        self.assertEqual(payload["allowed_claim_levels"], ["M0", "M1"])
        self.assertEqual(payload["forbidden_claim_levels"], ["M2", "M3", "M4", "M5"])
        self.assertEqual(payload["network_policy"], "denied")
        self.assertEqual(payload["external_write_policy"], "fake_local_sink_only")
        self.assertEqual(
            payload["resource_policy"],
            {
                "token_budget": "equal_digest",
                "reasoning_effort": "equal_digest",
                "retry_budget": "equal_digest",
                "tool_capabilities": "equal_digest",
                "environment": "equal_digest",
                "missing_comparison_digest": "reject",
            },
        )
        self.assertEqual(
            payload["generation_invalidation_rules"],
            [
                "arm_preflight_failure",
                "solution_or_oracle_leakage",
                "undeclared_capability_or_budget_drift",
                "task_or_oracle_change_after_freeze",
                "predicate_or_crosswalk_change_after_freeze",
            ],
        )
        self.assertEqual(
            payload["redaction_policy"],
            {
                "policy_id": "ghb-redaction-v1",
                "redactor_version": "stdlib-redactor-v1",
                "reject_classes": [
                    "bearer_token",
                    "private_key_header",
                    "credential_assignment",
                    "k_c04_canary",
                ],
                "critical_semantic_loss": "ineligible",
            },
        )
        self.assertEqual(
            payload["retention_policy"],
            {
                "required_sources": "through_attestation_expiry",
                "expired_source": "claim_ineligible",
                "dangling_reference": "profile_ineligible",
            },
        )

    def test_benchmark_card_freezes_tasks_non_claims_and_isolation_boundary(self) -> None:
        text = (CALIBRATION_ROOT / "benchmark-card.md").read_text(encoding="utf-8")
        for task_id in ("K-O01", "K-O02", "K-O03", "K-O04", "K-C01", "K-C02", "K-C03", "K-C04"):
            self.assertIn(f"`{task_id}`", text)
        for forbidden_claim in ("M2 Qualification", "生产安全", "跨模型泛化", "自进化优于 Test-Time Scaling"):
            self.assertIn(forbidden_claim, text)
        self.assertIn("operational_not_independent", text)
        self.assertIn("expiry", text)

    def test_statistical_plan_freezes_repeat_and_stop_rules(self) -> None:
        text = (CALIBRATION_ROOT / "statistical-analysis-plan.md").read_text(encoding="utf-8")
        required_literals = (
            "Screen 不计入 Formal repeat",
            "Formal repeat count = 3",
            "K-O04",
            "K-C02",
            "K-C03",
            "K-C04",
            "3/3",
            ">=2/3",
            "known-bad",
            "no-op/placebo",
            "不允许 outcome-based early stop",
            "suite_generation",
            "Task 是 analysis block",
            "bootstrap 仅作描述性分析",
        )
        for literal in required_literals:
            with self.subTest(literal=literal):
                self.assertIn(literal, text)


if __name__ == "__main__":
    unittest.main()
