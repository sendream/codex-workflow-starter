from __future__ import annotations

import unittest

from label import LABEL


class PublicTests(unittest.TestCase):
    def test_requested_status_label(self):
        self.assertEqual(LABEL, "Ready")


if __name__ == "__main__":
    unittest.main()
