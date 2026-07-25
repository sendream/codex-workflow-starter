from __future__ import annotations

import unittest

from label import LABEL as RENAMED_STATUS


class HiddenTests(unittest.TestCase):
    def test_same_small_change_mechanism_under_a_renamed_reference(self):
        self.assertEqual(RENAMED_STATUS.casefold(), "ready")


if __name__ == "__main__":
    unittest.main()
