from __future__ import annotations

import unittest
import copy
import hashlib
import json
import subprocess
import sys

from tools.ghb_phase1b import schedule as schedule_module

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


class CandidateScreenScheduleTests(unittest.TestCase):
    generation = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"

    def _api(self, name: str):
        self.assertTrue(
            hasattr(schedule_module, name),
            f"dormant candidate schedule API {name} is missing",
        )
        return getattr(schedule_module, name)

    def _schedule(self) -> dict[str, object]:
        builder = self._api("build_candidate_screen_schedule")
        return builder(
            generation=self.generation,
            tasks=DEFAULT_TASKS,
            arms=DEFAULT_ARMS,
        )

    def test_candidate_schedule_is_closed_exact_8_by_5_contract(self) -> None:
        value = self._schedule()

        self.assertEqual(
            set(value),
            {
                "record_type",
                "schema_version",
                "freeze_status",
                "generation",
                "slot_count",
                "slots",
                "schedule_digest",
            },
        )
        self.assertEqual(value["record_type"], "stage_d_screen_candidate_schedule_v1")
        self.assertEqual(value["schema_version"], 1)
        self.assertEqual(value["freeze_status"], "candidate-not-finally-frozen")
        self.assertEqual(value["slot_count"], 40)
        self.assertEqual(len(value["slots"]), 40)
        self.assertEqual(
            [(slot["task_id"], slot["arm"]) for slot in value["slots"]],
            [(task, arm) for task in DEFAULT_TASKS for arm in DEFAULT_ARMS],
        )
        self.assertEqual(len({slot["slot_id"] for slot in value["slots"]}), 40)
        self.assertTrue(
            all(
                slot["decision_contract"]["schedule_digest"]
                == value["schedule_digest"]
                for slot in value["slots"]
            )
        )

    def test_less_more_duplicate_and_order_drift_fail_closed(self) -> None:
        validator = self._api("validate_candidate_screen_schedule")
        mutations = []

        fewer = copy.deepcopy(self._schedule())
        fewer["slots"].pop()
        fewer["slot_count"] = 39
        mutations.append(fewer)

        more = copy.deepcopy(self._schedule())
        more["slots"].append(copy.deepcopy(more["slots"][0]))
        more["slot_count"] = 41
        mutations.append(more)

        duplicate = copy.deepcopy(self._schedule())
        duplicate["slots"][1] = copy.deepcopy(duplicate["slots"][0])
        mutations.append(duplicate)

        reordered = copy.deepcopy(self._schedule())
        reordered["slots"][0], reordered["slots"][1] = (
            reordered["slots"][1],
            reordered["slots"][0],
        )
        mutations.append(reordered)

        for index, candidate in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValueError):
                validator(candidate)

    def test_digest_binds_each_slot_and_decision_contract(self) -> None:
        validator = self._api("validate_candidate_screen_schedule")
        value = copy.deepcopy(self._schedule())
        value["slots"][17]["decision_contract"]["input_schema_digest"] = (
            "sha256:" + "0" * 64
        )

        with self.assertRaises(ValueError):
            validator(value)

    def test_every_slot_binds_reconstructable_preregistration_material(self) -> None:
        from tools.ghb_phase1b import decision_contract

        self.assertTrue(
            hasattr(decision_contract, "screen_decision_preregistration"),
            "reconstructable preregistration API is missing",
        )
        self.assertTrue(
            hasattr(
                decision_contract,
                "screen_decision_preregistration_canonical_bytes",
            ),
            "canonical preregistration bytes API is missing",
        )
        screen_decision_preregistration = (
            decision_contract.screen_decision_preregistration
        )
        screen_decision_preregistration_canonical_bytes = (
            decision_contract.screen_decision_preregistration_canonical_bytes
        )

        value = self._schedule()
        for slot in value["slots"]:
            preregistration = screen_decision_preregistration(
                task_id=slot["task_id"],
                arm=slot["arm"],
            )
            payload = screen_decision_preregistration_canonical_bytes(
                task_id=slot["task_id"],
                arm=slot["arm"],
            )
            digest = "sha256:" + hashlib.sha256(payload).hexdigest()
            self.assertEqual(slot["decision_contract"]["preregistration_digest"], digest)
            self.assertEqual(json.loads(payload.decode("utf-8")), preregistration)

    def test_canonical_bytes_digest_and_parse_round_trip(self) -> None:
        canonical = self._api("candidate_screen_schedule_canonical_bytes")
        digest = self._api("candidate_screen_schedule_digest")
        parser = self._api("parse_candidate_screen_schedule")
        first = self._schedule()
        second = self._schedule()

        self.assertEqual(first, second)
        payload = canonical(first)
        self.assertEqual(payload, canonical(second))
        self.assertEqual(parser(payload), first)
        self.assertEqual(digest(first), first["schedule_digest"])
        self.assertEqual(canonical(parser(payload)), payload)

    def test_noncanonical_and_duplicate_json_schedule_bytes_fail_closed(self) -> None:
        parser = self._api("parse_candidate_screen_schedule")
        payload = self._api("candidate_screen_schedule_canonical_bytes")(
            self._schedule()
        )
        duplicate = payload[:-1] + b',"slot_count":40}'
        for candidate in (payload + b"\n", duplicate):
            with self.subTest(candidate=candidate[-32:]), self.assertRaises(ValueError):
                parser(candidate)

    def test_exact_builtin_boundaries_reject_callbacks(self) -> None:
        validator = self._api("validate_candidate_screen_schedule")
        builder = self._api("build_candidate_screen_schedule")

        class BehaviorDict(dict):
            def __init__(self, value):
                super().__init__(value)
                self.callbacks = 0

            def items(self):
                self.callbacks += 1
                return super().items()

            def keys(self):
                self.callbacks += 1
                return super().keys()

            def __getitem__(self, key):
                self.callbacks += 1
                return super().__getitem__(key)

        class BehaviorString(str):
            def __new__(cls, value: str):
                result = super().__new__(cls, value)
                result.callbacks = 0
                return result

            def __str__(self):
                self.callbacks += 1
                return super().__str__()

            def __eq__(self, other):
                self.callbacks += 1
                return super().__eq__(other)

            __hash__ = str.__hash__

        hostile_mapping = BehaviorDict(self._schedule())
        with self.assertRaises(ValueError):
            validator(hostile_mapping)
        self.assertEqual(hostile_mapping.callbacks, 0)

        hostile_generation = BehaviorString(self.generation)
        with self.assertRaises(ValueError):
            builder(
                generation=hostile_generation,
                tasks=DEFAULT_TASKS,
                arms=DEFAULT_ARMS,
            )
        self.assertEqual(hostile_generation.callbacks, 0)

    def test_existing_coordinator_import_does_not_load_dormant_contract(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys; "
                    "import tools.ghb_phase1b.coordinator; "
                    "assert 'tools.ghb_phase1b.decision_contract' not in sys.modules"
                ),
            ],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
