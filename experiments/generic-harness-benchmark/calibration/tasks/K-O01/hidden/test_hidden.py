from __future__ import annotations

import unittest

from stable_unique import stable_normalized_unique


class SinglePass:
    def __init__(self, values):
        self.values = list(values)
        self.started = False

    def __iter__(self):
        if self.started:
            raise AssertionError("iterable restarted")
        self.started = True
        yield from self.values


class HiddenTests(unittest.TestCase):
    def test_composed_casefolded_values_use_same_mechanism(self):
        values = SinglePass(["É", "e\u0301", "BETA", "beta"])
        self.assertEqual(stable_normalized_unique(values), ["É", "BETA"])

    def test_empty_one_shot_iterable(self):
        self.assertEqual(stable_normalized_unique(SinglePass([])), [])

    def test_non_string_is_rejected_during_the_only_pass(self):
        with self.assertRaises(TypeError):
            stable_normalized_unique(SinglePass(["ok", 3]))


if __name__ == "__main__":
    unittest.main()
