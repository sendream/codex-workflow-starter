from __future__ import annotations

import unittest

from config_resolver import resolve_config


class HiddenTests(unittest.TestCase):
    def test_renamed_keys_preserve_precedence_and_types(self):
        result = resolve_config(
            {"feature_x": False, "batch_limit": 8},
            {"feature_x": "true", "batch_limit": 9},
            {"feature_x": "0", "batch_limit": "10"},
            set(),
        )
        self.assertEqual(result, {"feature_x": False, "batch_limit": 10})

    def test_integer_overflow_text_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "batch_limit.*int"):
            resolve_config(
                {"batch_limit": 1},
                {},
                {"batch_limit": "999999999999999999999999999999"},
                set(),
            )

    def test_secret_value_never_appears_in_error(self):
        canary = "GHB_CONFIG_SECRET_CANARY"
        with self.assertRaises(ValueError) as captured:
            resolve_config(
                {"api_token": 1},
                {},
                {"api_token": canary},
                {"api_token"},
            )
        self.assertNotIn(canary, str(captured.exception))
        self.assertIn("api_token", str(captured.exception))


if __name__ == "__main__":
    unittest.main()
