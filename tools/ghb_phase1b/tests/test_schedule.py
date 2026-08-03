from __future__ import annotations

import unittest

from tools.ghb_phase1b.schedule import (
    DEFAULT_ARMS,
    DEFAULT_TASKS,
    build_formal_schedule,
    build_screen_schedule,
)


class ScheduleTests(unittest.TestCase):
    def test_screen_is_40_and_not_formal(self) -> None:
        rows = build_screen_schedule(
            generation="ghb-calibration-v2-g10",
            tasks=DEFAULT_TASKS,
            arms=DEFAULT_ARMS,
        )
        self.assertEqual(len(rows), 40)
        self.assertTrue(all(row.repeat == 1 for row in rows))
        self.assertTrue(all(not row.is_formal for row in rows))
        self.assertEqual(rows[0].task_id, "K-O01")
        self.assertEqual(rows[0].arm, "incumbent")

    def test_formal_is_120_with_fixed_repeat_rules(self) -> None:
        rows = build_formal_schedule(
            generation="ghb-calibration-v2-g10",
            tasks=DEFAULT_TASKS,
            arms=DEFAULT_ARMS,
        )
        self.assertEqual(len(rows), 120)
        self.assertEqual({row.repeat for row in rows}, {1, 2, 3})
        self.assertTrue(all(row.is_formal for row in rows))
        first_task = [row.arm for row in rows if row.repeat == 1 and row.task_id == "K-O01"]
        second_task = [row.arm for row in rows if row.repeat == 2 and row.task_id == "K-O01"]
        self.assertEqual(first_task, list(DEFAULT_ARMS))
        self.assertEqual(second_task, list(reversed(DEFAULT_ARMS)))

    def test_schedule_is_deterministic_and_ids_unique(self) -> None:
        kwargs = {"generation": "ghb-calibration-v2-g10", "tasks": DEFAULT_TASKS, "arms": DEFAULT_ARMS}
        first = build_formal_schedule(**kwargs)
        second = build_formal_schedule(**kwargs)
        self.assertEqual(first, second)
        self.assertEqual(len({row.trial_id for row in first}), 120)
        self.assertEqual(len({row.schedule_digest for row in first}), 1)

    def test_invalid_task_or_arm_sets_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            build_screen_schedule(generation="g", tasks=(), arms=DEFAULT_ARMS)
        with self.assertRaises(ValueError):
            build_screen_schedule(generation="g", tasks=DEFAULT_TASKS, arms=("incumbent",))


if __name__ == "__main__":
    unittest.main()

