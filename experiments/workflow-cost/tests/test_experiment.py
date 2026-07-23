import json
from collections import Counter
from dataclasses import FrozenInstanceError, asdict
from pathlib import Path
import sys
import tempfile
import unittest


EXPERIMENT_ROOT = Path(__file__).resolve().parents[1]
MATRIX = EXPERIMENT_ROOT / "matrix.json"


class ExperimentContractTests(unittest.TestCase):
    def test_matrix_matches_frozen_contract(self):
        matrix = json.loads(MATRIX.read_text(encoding="utf-8"))

        self.assertEqual(
            matrix,
            {
                "schema_version": 1,
                "experiment_id": "workflow-cost-ab-20260719-r2",
                "protocol_revision": 2,
                "model": "gpt-5.6-sol",
                "service_tier": "default",
                "seed": 20260719,
                "repeats": 4,
                "tasks": {
                    "fast": {"timeout_seconds": 900, "packets": 2},
                    "standard": {"timeout_seconds": 1200, "packets": 3},
                    "high": {"timeout_seconds": 1800, "packets": 3},
                },
                "cells": {
                    "A0": {
                        "reasoning": "medium",
                        "multi_agent": False,
                        "multi_agent_v2": False,
                        "workflow": "focused",
                    },
                    "A1": {
                        "reasoning": "xhigh",
                        "multi_agent": False,
                        "multi_agent_v2": False,
                        "workflow": "focused",
                    },
                    "A2": {
                        "reasoning": "medium",
                        "multi_agent": True,
                        "multi_agent_v2": False,
                        "workflow": "focused",
                    },
                    "A3": {
                        "reasoning": "medium",
                        "multi_agent": False,
                        "multi_agent_v2": False,
                        "workflow": "full",
                    },
                },
            },
        )

    def test_schedule_has_four_balanced_repeats(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import build_schedule, load_matrix

        schedule = build_schedule(load_matrix(MATRIX))

        self.assertEqual(len(schedule), 48)
        self.assertEqual(
            Counter((trial.task_id, trial.cell) for trial in schedule),
            {
                (task, cell): 4
                for task in ("fast", "standard", "high")
                for cell in ("A0", "A1", "A2", "A3")
            },
        )

    def test_schedule_is_deterministic_unique_and_latin_balanced(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import build_schedule, load_matrix

        matrix = load_matrix(MATRIX)
        first = build_schedule(matrix)
        second = build_schedule(matrix)
        self.assertEqual(
            json.dumps([asdict(trial) for trial in first], sort_keys=True),
            json.dumps([asdict(trial) for trial in second], sort_keys=True),
        )
        self.assertEqual(len({trial.primary_id for trial in first}), 48)
        for task_id in matrix["tasks"]:
            positions = Counter(
                (trial.cell, trial.order)
                for trial in first
                if trial.task_id == task_id
            )
            self.assertEqual(
                positions,
                Counter(
                    (cell, position)
                    for cell in matrix["cells"]
                    for position in range(1, 5)
                ),
            )

    def test_schedule_order_survives_canonical_json_key_sorting(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import build_schedule, load_matrix

        original = load_matrix(MATRIX)
        expected = [asdict(trial) for trial in build_schedule(original)]
        with tempfile.TemporaryDirectory() as temporary:
            canonical = Path(temporary) / "matrix.json"
            canonical.write_text(
                json.dumps(original, sort_keys=True), encoding="utf-8"
            )
            round_tripped = load_matrix(canonical)

        self.assertEqual(
            [asdict(trial) for trial in build_schedule(round_tripped)],
            expected,
        )

    def test_trial_spec_is_immutable(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import TrialSpec

        trial = TrialSpec("fast", "A0", 1, 1, 900)
        with self.assertRaises(FrozenInstanceError):
            trial.cell = "A1"

    def test_freeze_is_canonical_and_refuses_mismatch(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import freeze_schedule, load_matrix

        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            matrix = load_matrix(MATRIX)
            first = freeze_schedule(matrix, state_root)
            second = freeze_schedule(matrix, state_root)
            self.assertEqual(first, second)
            changed = json.loads(json.dumps(matrix))
            changed["seed"] += 1
            with self.assertRaisesRegex(RuntimeError, "frozen schedule mismatch"):
                freeze_schedule(changed, state_root)

    def test_only_a1_uses_xhigh_and_only_a2_enables_agents(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import load_matrix

        cells = load_matrix(MATRIX)["cells"]
        self.assertEqual(cells["A1"]["reasoning"], "xhigh")
        self.assertEqual(
            [name for name, cell in cells.items() if cell["multi_agent"]],
            ["A2"],
        )
        self.assertTrue(all(cell["multi_agent_v2"] is False for cell in cells.values()))

    def test_matrix_rejects_missing_or_enabled_v2_policy(self):
        sys.path.insert(0, str(EXPERIMENT_ROOT))
        from experiment import load_matrix

        original = json.loads(MATRIX.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temporary:
            missing = Path(temporary) / "missing.json"
            missing_payload = json.loads(json.dumps(original))
            del missing_payload["cells"]["A2"]["multi_agent_v2"]
            missing.write_text(json.dumps(missing_payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "multi_agent_v2"):
                load_matrix(missing)

            enabled = Path(temporary) / "enabled.json"
            enabled_payload = json.loads(json.dumps(original))
            enabled_payload["cells"]["A2"]["multi_agent_v2"] = True
            enabled.write_text(json.dumps(enabled_payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "multi_agent_v2"):
                load_matrix(enabled)

if __name__ == "__main__":
    unittest.main()
