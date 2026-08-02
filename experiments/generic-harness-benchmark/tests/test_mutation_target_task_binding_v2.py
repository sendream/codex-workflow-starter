from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "runner"
if str(RUNNER) not in sys.path:
    sys.path.insert(0, str(RUNNER))

from calibration import global_m0_mutation_targets_v2 as targets  # noqa: E402


class MutationTargetTaskBindingTests(unittest.TestCase):
    def test_every_design_row_has_a_stable_task_and_builder(self) -> None:
        rows = targets.design_rows()
        self.assertEqual(len({row.mutation_id for row in rows}), 13)
        for row in rows:
            self.assertIn(row.target_task_id, targets.TASK_IDS)
            self.assertIn(row.target_role, targets.TARGET_ROLES)
            self.assertIn(row.builder_id, targets.BUILDER_IDS)

    def test_row_schema_rejects_missing_extra_and_invalid_task(self) -> None:
        row = targets.design_rows()[0].to_json()
        missing = dict(row)
        del missing["target_task_id"]
        with self.assertRaises(ValueError):
            targets.validate_g10_mutation_row(missing)
        extra = dict(row)
        extra["free_text"] = "not a typed delta"
        with self.assertRaises(ValueError):
            targets.validate_g10_mutation_row(extra)
        invalid = dict(row)
        invalid["target_task_id"] = "K-X99"
        with self.assertRaises(ValueError):
            targets.validate_g10_mutation_row(invalid)

    def test_valid_row_round_trips_canonically(self) -> None:
        row = targets.design_rows()[0]
        parsed = targets.validate_g10_mutation_row(row.to_json())
        self.assertEqual(parsed, row.to_json())


if __name__ == "__main__":
    unittest.main()
