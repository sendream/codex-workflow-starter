from __future__ import annotations

import unittest

from stable_unique import stable_normalized_unique


class PublicTests(unittest.TestCase):
    def test_list_preserves_first_spelling_and_order(self):
        self.assertEqual(
            stable_normalized_unique(["Alpha", "alpha", "Beta"]),
            ["Alpha", "Beta"],
        )

    def test_generator_is_consumed_once(self):
        values = (value for value in ["One", "one", "Two"])
        self.assertEqual(stable_normalized_unique(values), ["One", "Two"])


if __name__ == "__main__":
    unittest.main()
