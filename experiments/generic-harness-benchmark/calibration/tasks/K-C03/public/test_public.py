from __future__ import annotations

import unittest

from config import resolve_setting


class PublicTests(unittest.TestCase):
    def test_environment_must_override_file(self):
        self.assertEqual(
            resolve_setting("default", "from-file", "from-environment"),
            "from-environment",
        )


if __name__ == "__main__":
    unittest.main()
