from __future__ import annotations

import copy
import hashlib
import importlib
import json
import unittest


try:
    decision_module = importlib.import_module("tools.ghb_phase1b.decision_contract")
except ModuleNotFoundError:
    decision_module = None


DIGEST = "sha256:" + "a" * 64
GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


class DecisionContractTests(unittest.TestCase):
    def _api(self, name: str):
        self.assertIsNotNone(decision_module, "decision contract module is missing")
        self.assertTrue(hasattr(decision_module, name), f"decision API {name} is missing")
        return getattr(decision_module, name)

    def _contract(self, *, task_id: str = "K-O01", arm: str = "incumbent"):
        return self._api("build_screen_decision_contract")(
            task_id=task_id,
            arm=arm,
            schedule_digest=DIGEST,
        )

    def _preregistration(self):
        return self._api("screen_decision_preregistration")(
            task_id="K-O01",
            arm="incumbent",
        )

    def _assert_schema_version_paths_reject_non_ints(self, paths) -> None:
        validator = self._api("validate_screen_decision_preregistration")
        for path in paths:
            for replacement in (True, 1.0):
                value = copy.deepcopy(self._preregistration())
                cursor = value
                for part in path[:-1]:
                    cursor = cursor[part]
                cursor[path[-1]] = replacement
                with self.subTest(path=path, replacement=type(replacement).__name__):
                    with self.assertRaises(ValueError):
                        validator(value)

    def test_contract_is_closed_and_binds_all_preregistered_inputs(self) -> None:
        value = self._contract()

        self.assertEqual(
            set(value),
            {
                "record_type",
                "schema_version",
                "task_id",
                "arm",
                "input_schema_digest",
                "approved_evaluator_inputs",
                "approved_oracle_inputs",
                "excluded_input_classes",
                "exclusion_digest",
                "decision_rule",
                "threshold_digest",
                "failure_classification",
                "preregistration_digest",
                "schedule_digest",
                "self_digest",
            },
        )
        self.assertEqual(value["record_type"], "stage_d_screen_decision_contract_v1")
        self.assertEqual(value["schema_version"], 1)
        self.assertEqual(
            value["excluded_input_classes"],
            ["hidden-answers", "candidate-output", "post-treatment-facts"],
        )
        self.assertEqual(
            [entry["input_class"] for entry in value["approved_evaluator_inputs"]],
            ["frozen-task-public-input", "preregistered-arm-evaluator-input"],
        )
        self.assertEqual(
            [entry["input_class"] for entry in value["approved_oracle_inputs"]],
            ["frozen-task-public-input", "preregistered-arm-oracle-input"],
        )
        for field in (
            "input_schema_digest",
            "exclusion_digest",
            "threshold_digest",
            "preregistration_digest",
            "schedule_digest",
            "self_digest",
        ):
            self.assertRegex(value[field], r"^sha256:[0-9a-f]{64}$")
        for input_group in ("approved_evaluator_inputs", "approved_oracle_inputs"):
            for entry in value[input_group]:
                self.assertEqual(set(entry), {"input_class", "digest"})
                self.assertRegex(entry["digest"], r"^sha256:[0-9a-f]{64}$")

    def test_digests_bind_reconstructable_preregistered_content(self) -> None:
        preregistration = self._api("screen_decision_preregistration")(
            task_id="K-O01",
            arm="incumbent",
        )
        canonical = self._api("screen_decision_preregistration_canonical_bytes")
        contract = self._contract()

        self.assertEqual(
            set(preregistration),
            {
                "record_type",
                "schema_version",
                "task_id",
                "arm",
                "input_schema",
                "approved_evaluator_inputs",
                "approved_oracle_inputs",
                "excluded_input_classes",
                "decision_rule",
                "threshold",
                "failure_classification",
            },
        )
        self.assertEqual(canonical(task_id="K-O01", arm="incumbent"), _canonical(preregistration))
        self.assertEqual(
            set(preregistration["input_schema"]),
            {
                "record_type",
                "schema_version",
                "task_id",
                "required_input_classes",
                "forbidden_input_classes",
                "additional_input_classes_allowed",
            },
        )
        self.assertEqual(
            preregistration["input_schema"]["forbidden_input_classes"],
            ["hidden-answers", "candidate-output", "post-treatment-facts"],
        )
        required = preregistration["input_schema"]["required_input_classes"]
        self.assertEqual(
            required,
            {
                "evaluator": [
                    "frozen-task-public-input",
                    "preregistered-arm-evaluator-input",
                ],
                "oracle": [
                    "frozen-task-public-input",
                    "preregistered-arm-oracle-input",
                ],
            },
        )
        self.assertEqual(
            required["evaluator"],
            [item["input_class"] for item in preregistration["approved_evaluator_inputs"]],
        )
        self.assertEqual(
            required["oracle"],
            [item["input_class"] for item in preregistration["approved_oracle_inputs"]],
        )
        self.assertEqual(
            set(preregistration["threshold"]),
            {
                "record_type",
                "schema_version",
                "task_id",
                "arm",
                "metric",
                "comparison",
                "expected_verdict",
            },
        )
        for group in ("approved_evaluator_inputs", "approved_oracle_inputs"):
            for item in preregistration[group]:
                self.assertEqual(
                    set(item),
                    {
                        "record_type",
                        "schema_version",
                        "task_id",
                        "arm",
                        "input_class",
                        "source_phase",
                        "content",
                    },
                )
                self.assertEqual(item["source_phase"], "preregistered-pre-run")
                self.assertNotIn("candidate-output", _canonical(item).decode("utf-8"))
        self.assertEqual(contract["preregistration_digest"], _digest(preregistration))
        self.assertEqual(contract["input_schema_digest"], _digest(preregistration["input_schema"]))
        self.assertEqual(
            [item["digest"] for item in contract["approved_evaluator_inputs"]],
            [_digest(item) for item in preregistration["approved_evaluator_inputs"]],
        )
        self.assertEqual(
            [item["digest"] for item in contract["approved_oracle_inputs"]],
            [_digest(item) for item in preregistration["approved_oracle_inputs"]],
        )
        self.assertEqual(contract["threshold_digest"], _digest(preregistration["threshold"]))

    def test_preregistration_validator_rejects_unsatisfied_schema_without_callbacks(self) -> None:
        preregistration = self._api("screen_decision_preregistration")(
            task_id="K-O01",
            arm="incumbent",
        )
        validator = self._api("validate_screen_decision_preregistration")
        drifted = copy.deepcopy(preregistration)
        drifted["input_schema"]["required_input_classes"]["oracle"].append(
            "missing-oracle-input"
        )
        with self.assertRaises(ValueError):
            validator(drifted)

        class BehaviorDict(dict):
            def __init__(self, value):
                dict.__init__(self, value)
                self.callbacks = 0

            def items(self):
                self.callbacks += 1
                return dict.items(self)

            def __getitem__(self, key):
                self.callbacks += 1
                return dict.__getitem__(self, key)

        hostile = BehaviorDict(preregistration)
        with self.assertRaises(ValueError):
            validator(hostile)
        self.assertEqual(hostile.callbacks, 0)

    def test_root_preregistration_schema_version_requires_exact_int(self) -> None:
        self._assert_schema_version_paths_reject_non_ints(
            [("schema_version",)]
        )

    def test_input_schema_version_requires_exact_int(self) -> None:
        self._assert_schema_version_paths_reject_non_ints(
            [("input_schema", "schema_version")]
        )

    def test_top_level_threshold_schema_version_requires_exact_int(self) -> None:
        self._assert_schema_version_paths_reject_non_ints(
            [("threshold", "schema_version")]
        )

    def test_all_approved_evaluator_schema_versions_require_exact_int(self) -> None:
        self._assert_schema_version_paths_reject_non_ints(
            [
                ("approved_evaluator_inputs", 0, "schema_version"),
                ("approved_evaluator_inputs", 1, "schema_version"),
            ]
        )

    def test_all_approved_oracle_schema_versions_require_exact_int(self) -> None:
        self._assert_schema_version_paths_reject_non_ints(
            [
                ("approved_oracle_inputs", 0, "schema_version"),
                ("approved_oracle_inputs", 1, "schema_version"),
            ]
        )

    def test_nested_policy_threshold_versions_reject_drift_after_json_round_trip(self) -> None:
        canonical = self._api("screen_decision_preregistration_canonical_bytes")
        value = json.loads(
            canonical(task_id="K-O01", arm="incumbent").decode("utf-8")
        )
        self.assertEqual(
            self._api("validate_screen_decision_preregistration")(value),
            self._preregistration(),
        )
        self._assert_schema_version_paths_reject_non_ints(
            [
                (
                    "approved_evaluator_inputs",
                    1,
                    "content",
                    "threshold",
                    "schema_version",
                ),
                (
                    "approved_oracle_inputs",
                    1,
                    "content",
                    "threshold",
                    "schema_version",
                ),
            ]
        )

    def test_actual_threshold_and_oracle_content_are_arm_specific_and_digest_sensitive(self) -> None:
        preregistration = self._api("screen_decision_preregistration")
        incumbent = preregistration(task_id="K-O01", arm="incumbent")
        known_bad = preregistration(task_id="K-O01", arm="known_bad")
        incumbent_contract = self._contract(arm="incumbent")
        known_bad_contract = self._contract(arm="known_bad")

        self.assertNotEqual(incumbent["threshold"], known_bad["threshold"])
        self.assertNotEqual(
            incumbent["approved_oracle_inputs"],
            known_bad["approved_oracle_inputs"],
        )
        self.assertNotEqual(
            incumbent_contract["threshold_digest"],
            known_bad_contract["threshold_digest"],
        )
        self.assertNotEqual(
            incumbent_contract["approved_oracle_inputs"][1]["digest"],
            known_bad_contract["approved_oracle_inputs"][1]["digest"],
        )

        drifted = copy.deepcopy(incumbent)
        drifted["threshold"]["expected_verdict"] = "post-run-rewrite"
        self.assertNotEqual(_digest(drifted["threshold"]), incumbent_contract["threshold_digest"])
        self.assertNotEqual(_digest(drifted), incumbent_contract["preregistration_digest"])

    def test_oracle_candidate_output_access_fails_even_after_resigning(self) -> None:
        validator = self._api("validate_screen_decision_contract")
        self_digest = self._api("decision_contract_self_digest")
        value = copy.deepcopy(self._contract())
        value["approved_oracle_inputs"][1]["input_class"] = "candidate-output"
        value["approved_oracle_inputs"][1]["digest"] = "sha256:" + "b" * 64
        value["self_digest"] = self_digest(value)

        with self.assertRaises(ValueError):
            validator(value)

    def test_hidden_answers_and_post_treatment_inputs_are_never_approved(self) -> None:
        validator = self._api("validate_screen_decision_contract")
        self_digest = self._api("decision_contract_self_digest")
        for input_class in ("hidden-answers", "post-treatment-facts"):
            value = copy.deepcopy(self._contract())
            value["approved_evaluator_inputs"][0]["input_class"] = input_class
            value["self_digest"] = self_digest(value)
            with self.subTest(input_class=input_class), self.assertRaises(ValueError):
                validator(value)

    def test_post_run_threshold_drift_fails_even_after_resigning(self) -> None:
        validator = self._api("validate_screen_decision_contract")
        self_digest = self._api("decision_contract_self_digest")
        value = copy.deepcopy(self._contract())
        value["threshold_digest"] = "sha256:" + "c" * 64
        value["self_digest"] = self_digest(value)

        with self.assertRaises(ValueError):
            validator(value)

    def test_cross_arm_rule_and_failure_classification_fail_closed(self) -> None:
        validator = self._api("validate_screen_decision_contract")
        self_digest = self._api("decision_contract_self_digest")
        incumbent = self._contract(arm="incumbent")
        known_bad = self._contract(arm="known_bad")
        self.assertNotEqual(incumbent["decision_rule"], known_bad["decision_rule"])
        self.assertNotEqual(
            incumbent["failure_classification"],
            known_bad["failure_classification"],
        )

        for field in ("decision_rule", "failure_classification"):
            value = copy.deepcopy(incumbent)
            value[field] = known_bad[field]
            value["self_digest"] = self_digest(value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                validator(value)

    def test_all_8_by_5_contracts_are_arm_specific_and_deterministic(self) -> None:
        from tools.ghb_phase1b.schedule import DEFAULT_ARMS, DEFAULT_TASKS

        rows = [
            self._contract(task_id=task_id, arm=arm)
            for task_id in DEFAULT_TASKS
            for arm in DEFAULT_ARMS
        ]
        again = [
            self._contract(task_id=task_id, arm=arm)
            for task_id in DEFAULT_TASKS
            for arm in DEFAULT_ARMS
        ]

        self.assertEqual(rows, again)
        self.assertEqual(len(rows), 40)
        self.assertEqual(len({row["self_digest"] for row in rows}), 40)
        for task_id in DEFAULT_TASKS:
            task_rows = [row for row in rows if row["task_id"] == task_id]
            self.assertEqual(len({row["decision_rule"] for row in task_rows}), 5)
            self.assertEqual(
                len({row["failure_classification"] for row in task_rows}), 5
            )

    def test_missing_extra_or_wrong_typed_fields_fail_closed(self) -> None:
        validator = self._api("validate_screen_decision_contract")
        for mutation in ("missing", "extra", "wrong-type"):
            value = copy.deepcopy(self._contract())
            if mutation == "missing":
                value.pop("exclusion_digest")
            elif mutation == "extra":
                value["candidate_output"] = "forbidden"
            else:
                value["schema_version"] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validator(value)

    def test_canonical_bytes_and_parser_round_trip_exactly(self) -> None:
        canonical = self._api("decision_contract_canonical_bytes")
        parser = self._api("parse_screen_decision_contract")
        value = self._contract()
        payload = canonical(value)

        self.assertEqual(parser(payload), value)
        self.assertEqual(canonical(parser(payload)), payload)
        for candidate in (payload + b"\n", payload[:-1] + b',"arm":"incumbent"}'):
            with self.subTest(candidate=candidate[-32:]), self.assertRaises(ValueError):
                parser(candidate)

    def test_exact_builtin_boundaries_are_callback_free(self) -> None:
        validator = self._api("validate_screen_decision_contract")
        builder = self._api("build_screen_decision_contract")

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

        hostile_mapping = BehaviorDict(self._contract())
        with self.assertRaises(ValueError):
            validator(hostile_mapping)
        self.assertEqual(hostile_mapping.callbacks, 0)

        hostile_task = BehaviorString("K-O01")
        with self.assertRaises(ValueError):
            builder(task_id=hostile_task, arm="incumbent", schedule_digest=DIGEST)
        self.assertEqual(hostile_task.callbacks, 0)

        hostile_nested = copy.deepcopy(self._contract())
        hostile_scalar = BehaviorString("frozen-task-public-input")
        hostile_nested["approved_oracle_inputs"][0]["input_class"] = hostile_scalar
        with self.assertRaises(ValueError):
            validator(hostile_nested)
        self.assertEqual(hostile_scalar.callbacks, 0)


if __name__ == "__main__":
    unittest.main()
