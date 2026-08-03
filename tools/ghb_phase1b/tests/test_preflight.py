from __future__ import annotations

import unittest
from unittest import mock

from tools.ghb_phase1b.preflight import run_read_only_preflight


class PreflightTests(unittest.TestCase):
    @mock.patch("tools.ghb_phase1b.preflight.subprocess.run")
    def test_missing_manifest_is_fail_closed_without_side_effects(self, run: mock.Mock) -> None:
        run.return_value = mock.Mock(
            returncode=0,
            stdout='{"authorized":false,"decision":"phase1b_not_authorized","reason_code":"phase1b_not_authorized"}\n',
            stderr="",
        )
        result = run_read_only_preflight({"record_type": "invalid"}, None)
        self.assertFalse(result["authorized"])
        command = run.call_args.args[0]
        self.assertIn("phase1b-preflight-v2", command)
        self.assertNotIn("phase1b-experiment-manifest.json", " ".join(command))


if __name__ == "__main__":
    unittest.main()

