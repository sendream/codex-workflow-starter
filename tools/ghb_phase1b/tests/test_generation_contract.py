from __future__ import annotations

import unittest
import json
from pathlib import Path

from tools.ghb_phase1b.generation_contract import (
    LEGACY_TERRA_GENERATION,
    HISTORICAL_SOL_HIGH_CONTRACT,
    SOL_HIGH_CONTRACT,
    SOL_HIGH_GENERATION,
    SOL_HIGH_MODEL,
    SOL_HIGH_REASONING_EFFORT,
    SUCCESSOR_SOL_HIGH_GENERATION,
    LIVE_SOL_HIGH_GENERATION,
    validate_live_generation_name,
    validate_generation_name,
)


class GenerationContractTests(unittest.TestCase):
    def test_sol_high_generation_is_explicit_and_capped(self) -> None:
        self.assertEqual(SOL_HIGH_CONTRACT.experiment_generation, LIVE_SOL_HIGH_GENERATION)
        self.assertEqual(SOL_HIGH_CONTRACT.model, SOL_HIGH_MODEL)
        self.assertEqual(SOL_HIGH_CONTRACT.reasoning_effort, SOL_HIGH_REASONING_EFFORT)
        self.assertEqual((SOL_HIGH_CONTRACT.screen_trial_cap, SOL_HIGH_CONTRACT.formal_trial_cap), (40, 120))
        self.assertEqual(SOL_HIGH_CONTRACT.status, "prepared-not-authorized")
        self.assertEqual(HISTORICAL_SOL_HIGH_CONTRACT.experiment_generation, SOL_HIGH_GENERATION)
        self.assertEqual(HISTORICAL_SOL_HIGH_CONTRACT.status, "historical-terminal")

    def test_active_generation_template_is_successor_and_e1_template_is_terminal(self) -> None:
        root = Path(__file__).parents[3] / "docs" / "evidence"
        active = json.loads(
            (root / "20260804-ghb-stage-d-sol-high-generation-e2-template.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(active["experiment_generation"], LIVE_SOL_HIGH_GENERATION)
        self.assertEqual(active["status"], "prepared-not-authorized")
        historical = json.loads(
            (root / "20260804-ghb-stage-d-sol-high-generation-template.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(historical["experiment_generation"], SOL_HIGH_GENERATION)
        self.assertEqual(historical["status"], "historical-terminal")

    def test_legacy_generation_cannot_be_reused(self) -> None:
        with self.assertRaises(ValueError):
            validate_generation_name(LEGACY_TERRA_GENERATION)

        report = Path(__file__).parents[3] / ".agent-state" / "experiments" / "ghb-calibration-v2-g10-task80-screen-r2" / "screen" / "report.json"
        value = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(value["trial_count"], 40)
        self.assertEqual(value["passed_count"], 0)
        self.assertFalse(value["screen_passed"])

    def test_floating_or_malformed_names_are_rejected(self) -> None:
        for value in ("latest", "", "gpt-5.6-sol", "ghb-stage-d-g10-"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_generation_name(value)

    def test_sol_high_name_is_valid(self) -> None:
        self.assertEqual(validate_generation_name(SOL_HIGH_GENERATION), SOL_HIGH_GENERATION)

    def test_terminal_e1_is_not_eligible_for_a_new_live_call(self) -> None:
        with self.assertRaises(ValueError):
            validate_live_generation_name(SOL_HIGH_GENERATION)
        self.assertEqual(
            validate_live_generation_name(SUCCESSOR_SOL_HIGH_GENERATION),
            SUCCESSOR_SOL_HIGH_GENERATION,
        )

    def test_committed_template_is_not_an_authorization_or_fake_pass(self) -> None:
        path = Path(__file__).parents[3] / "docs" / "evidence" / "20260804-ghb-stage-d-sol-high-generation-e2-template.json"
        value = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(value["status"], "prepared-not-authorized")
        self.assertFalse(value["authorization"]["user_authorized"])
        self.assertIsNone(value["authorization"]["approved_argv"])
        self.assertFalse(value["execution"]["real_canary_run"])
        self.assertFalse(value["execution"]["m1_established"])


if __name__ == "__main__":
    unittest.main()
