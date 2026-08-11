from __future__ import annotations

import unittest
import hashlib
import json
from pathlib import Path

from tools.ghb_phase1b.generation_contract import (
    E3_SOL_HIGH_GENERATION,
    E4_SOL_HIGH_GENERATION,
    LEGACY_TERRA_GENERATION,
    HISTORICAL_SOL_HIGH_CONTRACT,
    SOL_HIGH_CONTRACT,
    SOL_HIGH_GENERATION,
    SOL_HIGH_MODEL,
    SOL_HIGH_REASONING_EFFORT,
    SUCCESSOR_SOL_HIGH_GENERATION,
    LIVE_SOL_HIGH_GENERATION,
    parse_historical_generation_contract,
    validate_dormant_e4_generation_contract,
    validate_live_generation_name,
    validate_generation_name,
)


def _generation_digest(value: dict[str, object]) -> str:
    body = {key: item for key, item in value.items() if key != "self_digest"}
    payload = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _e4_generation_contract() -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage_d_generation_contract_v2",
        "schema_version": 2,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "status": "dormant-execution-locked",
        "admission_mode": "dormant-validate-only",
    }
    value["self_digest"] = _generation_digest(value)
    return value


def _historical_e3_generation_contract() -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage_d_generation_contract_v1",
        "schema_version": 1,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "status": "superseded-before-live",
        "admission_mode": "historical-parse-only",
    }
    value["self_digest"] = _generation_digest(value)
    return value


class _BehaviorGeneration(dict[str, object]):
    def __init__(self, value: dict[str, object]) -> None:
        super().__init__(value)
        self.callback_count = 0

    def __iter__(self):
        self.callback_count += 1
        raise RuntimeError("generation mapping callback must not run")


class GenerationContractTests(unittest.TestCase):
    def test_e4_generation_contract_is_canonical_live_named_and_execution_locked(self) -> None:
        value = _e4_generation_contract()

        self.assertEqual(E4_SOL_HIGH_GENERATION, value["experiment_generation"])
        self.assertEqual(validate_dormant_e4_generation_contract(value), value)
        self.assertEqual(
            validate_live_generation_name(E4_SOL_HIGH_GENERATION),
            E4_SOL_HIGH_GENERATION,
        )

    def test_e3_generation_contract_is_historical_parse_only(self) -> None:
        historical = _historical_e3_generation_contract()

        self.assertEqual(parse_historical_generation_contract(historical), historical)
        with self.assertRaises(ValueError):
            validate_dormant_e4_generation_contract(historical)

    def test_generation_parsers_reject_open_or_noncanonical_records(self) -> None:
        for parser, baseline in (
            (validate_dormant_e4_generation_contract, _e4_generation_contract()),
            (parse_historical_generation_contract, _historical_e3_generation_contract()),
        ):
            with self.subTest(parser=parser.__name__, mutation="extra"):
                extra = dict(baseline)
                extra["execution_allowed"] = True
                extra["self_digest"] = _generation_digest(extra)
                with self.assertRaises(ValueError):
                    parser(extra)
            with self.subTest(parser=parser.__name__, mutation="digest"):
                drifted = dict(baseline)
                drifted["self_digest"] = "sha256:" + "0" * 64
                with self.assertRaises(ValueError):
                    parser(drifted)
            hostile = _BehaviorGeneration(baseline)
            with self.subTest(parser=parser.__name__, mutation="callback"):
                with self.assertRaises(ValueError):
                    parser(hostile)
                self.assertEqual(hostile.callback_count, 0)

    def test_e4_is_the_only_live_sol_high_generation(self) -> None:
        self.assertEqual(LIVE_SOL_HIGH_GENERATION, E4_SOL_HIGH_GENERATION)
        self.assertEqual(
            LIVE_SOL_HIGH_GENERATION,
            "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        )
        self.assertEqual(
            validate_live_generation_name(LIVE_SOL_HIGH_GENERATION),
            LIVE_SOL_HIGH_GENERATION,
        )
        with self.assertRaises(ValueError):
            validate_live_generation_name(E3_SOL_HIGH_GENERATION)

    def test_sol_high_generation_is_explicit_and_capped(self) -> None:
        self.assertEqual(SOL_HIGH_CONTRACT.experiment_generation, LIVE_SOL_HIGH_GENERATION)
        self.assertEqual(SOL_HIGH_CONTRACT.model, SOL_HIGH_MODEL)
        self.assertEqual(SOL_HIGH_CONTRACT.reasoning_effort, SOL_HIGH_REASONING_EFFORT)
        self.assertEqual((SOL_HIGH_CONTRACT.screen_trial_cap, SOL_HIGH_CONTRACT.formal_trial_cap), (40, 120))
        self.assertEqual(SOL_HIGH_CONTRACT.status, "prepared-not-authorized")
        self.assertEqual(HISTORICAL_SOL_HIGH_CONTRACT.experiment_generation, SOL_HIGH_GENERATION)
        self.assertEqual(HISTORICAL_SOL_HIGH_CONTRACT.status, "historical-terminal")

    def test_e2_template_remains_successor_evidence_and_e1_template_is_terminal(self) -> None:
        root = Path(__file__).parents[3] / "docs" / "evidence"
        successor = json.loads(
            (root / "20260804-ghb-stage-d-sol-high-generation-e2-template.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            successor["experiment_generation"], SUCCESSOR_SOL_HIGH_GENERATION
        )
        self.assertEqual(successor["status"], "prepared-not-authorized")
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

        report = Path(__file__).parent / "fixtures" / "historical_screen_r2_report.json"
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
