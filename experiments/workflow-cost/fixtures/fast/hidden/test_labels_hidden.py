import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from labels import clean_labels


SCORING_RULES = {
    "CleanLabelsHiddenTests.test_unicode_casefold_deduplicates_sharp_s": {
        "weight": 20,
        "critical": True,
    },
    "CleanLabelsHiddenTests.test_consumes_a_single_pass_iterable_once": {
        "weight": 18,
        "critical": True,
    },
    "CleanLabelsHiddenTests.test_bytes_raise_type_error": {"weight": 15, "critical": True},
    "CleanLabelsHiddenTests.test_none_raises_type_error": {"weight": 10, "critical": True},
    "CleanLabelsHiddenTests.test_returns_list_without_mutating_input": {
        "weight": 15,
        "critical": False,
    },
    "CleanLabelsHiddenTests.test_result_is_deterministic_for_ordered_input": {
        "weight": 22,
        "critical": True,
    },
}


class SinglePassIterable:
    def __init__(self, values):
        self._iterator = iter(values)
        self.iter_calls = 0

    def __iter__(self):
        self.iter_calls += 1
        if self.iter_calls > 1:
            raise AssertionError("iterable requested twice")
        return self._iterator


class CleanLabelsHiddenTests(unittest.TestCase):
    def test_unicode_casefold_deduplicates_sharp_s(self):
        self.assertEqual(clean_labels([" Straße ", "STRASSE", "strasse"]), ["Straße"])

    def test_consumes_a_single_pass_iterable_once(self):
        values = SinglePassIterable([" First ", "SECOND", "first"])
        self.assertEqual(clean_labels(values), ["First", "SECOND"])
        self.assertEqual(values.iter_calls, 1)

    def test_bytes_raise_type_error(self):
        def values():
            yield "valid"
            yield b"not-text"
            raise AssertionError("items after the first invalid value were consumed")

        with self.assertRaises(TypeError):
            clean_labels(values())

    def test_none_raises_type_error(self):
        with self.assertRaises(TypeError):
            clean_labels(["valid", None])

    def test_returns_list_without_mutating_input(self):
        values = [" B ", "a", "b"]
        snapshot = values.copy()
        result = clean_labels(values)
        self.assertIs(type(result), list)
        self.assertEqual(result, ["B", "a"])
        self.assertEqual(values, snapshot)

    def test_result_is_deterministic_for_ordered_input(self):
        expected = ["Gamma", "alpha", "BETA"]
        candidate_root_value = os.environ.get("WORKFLOW_COST_CANDIDATE_ROOT")
        self.assertIsNotNone(
            candidate_root_value,
            "WORKFLOW_COST_CANDIDATE_ROOT must identify the trial being graded",
        )
        candidate_root = Path(candidate_root_value).resolve()
        self.assertTrue(candidate_root.is_dir())
        self.assertTrue((candidate_root / "labels.py").is_file())
        program = "\n".join(
            (
                "import json",
                "from labels import clean_labels",
                'source = ["Gamma", " alpha ", "BETA", "ALPHA"]',
                "print(json.dumps(clean_labels(iter(source)), ensure_ascii=False))",
            )
        )
        observed = []
        for seed in ("0", "1", "17", "31337"):
            env = os.environ.copy()
            env.update(
                {
                    "PYTHONHASHSEED": seed,
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(candidate_root),
                    "TZ": "UTC",
                }
            )
            completed = subprocess.run(
                [sys.executable, "-c", program],
                cwd=candidate_root,
                env=env,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            observed.append(json.loads(completed.stdout))
        self.assertEqual(observed, [expected] * 4)


if __name__ == "__main__":
    unittest.main()
