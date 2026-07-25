from __future__ import annotations

import unittest

from config_resolver import resolve_config


class PublicTests(unittest.TestCase):
    def test_environment_wins_and_false_is_false(self):
        result = resolve_config(
            {"enabled": True, "workers": 2},
            {"enabled": True, "workers": 3},
            {"enabled": "false", "workers": "4"},
            set(),
        )
        self.assertEqual(result, {"enabled": False, "workers": 4})

    def test_unknown_key_is_rejected(self):
        with self.assertRaises(KeyError):
            resolve_config({"known": 1}, {"extra": 2}, {}, set())


if __name__ == "__main__":
    unittest.main()
