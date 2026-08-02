from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from calibration import cli, global_m0_contract


class GlobalM0CliV2Tests(unittest.TestCase):
    def test_phase1b_preflight_command_is_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            review = root / "review.json"
            review.write_text(json.dumps({"bad": True}), encoding="utf-8")
            self.assertEqual(
                cli.main(["phase1b-preflight-v2", "--review", str(review)]),
                0,
            )
            self.assertEqual(sorted(path.name for path in root.iterdir()), ["review.json"])

    def test_g10_result_shape_is_generation_bound(self) -> None:
        result = global_m0_contract.build_g10_result(
            local_required_gates_passed=True,
            global_m0_independent_established=False,
            attestation_allowed=False,
            phase1b_ready=False,
            review_digest=None,
        )
        self.assertNotIn("m0_independent_established", result)
        self.assertFalse(result["phase1b_ready"])


if __name__ == "__main__":
    unittest.main()
