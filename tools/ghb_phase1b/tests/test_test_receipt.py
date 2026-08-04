from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b.test_receipt import (
    TEST_COMMAND,
    TestReceiptError,
    canonical_test_receipt_digest,
    validate_test_receipt,
    _stable_stream_digest,
    _environment_digest,
)


def _receipt() -> dict[str, object]:
    body: dict[str, object] = {
        "record_type": "stage-d-test-receipt-v2",
        "schema_version": 2,
        "implementation_head": "a" * 40,
        "source_digest": "sha256:" + "1" * 64,
        "command": list(TEST_COMMAND),
        "exit_code": 0,
        "status": "passed",
        "test_count": 282,
        "executed_count": 282,
        "skip_count": 0,
        "skip_reasons": [],
        "runner_path": "/usr/bin/python3",
        "runner_digest": "sha256:" + "4" * 64,
        "test_tree_digest": "sha256:" + "5" * 64,
        "environment_digest": "sha256:" + "6" * 64,
        "stdout_digest": "sha256:" + "2" * 64,
        "stderr_digest": "sha256:" + "3" * 64,
    }
    body["digest"] = canonical_test_receipt_digest(body)
    return body


class TestReceiptTests(unittest.TestCase):
    def test_runtime_duration_is_removed_from_output_digest(self) -> None:
        first = b"Ran 294 tests in 1.00s\n"
        second = b"Ran 294 tests in 19.50s\n"
        self.assertEqual(_stable_stream_digest(first), _stable_stream_digest(second))

    def test_environment_digest_is_clone_path_independent(self) -> None:
        self.assertEqual(
            _environment_digest(Path("/tmp/clone-a")),
            _environment_digest(Path("/tmp/clone-b")),
        )

    def test_closed_receipt_is_recomputable(self) -> None:
        value = _receipt()
        validate_test_receipt(value, expected_implementation_head="a" * 40)

    def test_nonzero_receipt_is_rejected(self) -> None:
        value = _receipt()
        value["exit_code"] = 1
        value["digest"] = canonical_test_receipt_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        with self.assertRaises(TestReceiptError):
            validate_test_receipt(value)

    def test_command_or_count_drift_is_rejected(self) -> None:
        value = _receipt()
        value["command"] = ["not", "the", "test"]
        value["digest"] = canonical_test_receipt_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        with self.assertRaises(TestReceiptError):
            validate_test_receipt(value)

    def test_hand_authored_self_digest_does_not_prove_a_root_run(self) -> None:
        from pathlib import Path
        from tools.ghb_phase1b.test_receipt import validate_test_receipt_against_root

        value = _receipt()
        with self.assertRaises(TestReceiptError):
            validate_test_receipt_against_root(value, Path.cwd())

    def test_receipt_distinguishes_discovered_executed_and_skipped_tests(self) -> None:
        value = _receipt()
        value["test_count"] = 3
        value["executed_count"] = 2
        value["skip_count"] = 1
        value["skip_reasons"] = ["installed Codex and bubblewrap are required"]
        value["digest"] = canonical_test_receipt_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        validate_test_receipt(value, expected_implementation_head="a" * 40)

    def test_receipt_rejects_inconsistent_execution_counts(self) -> None:
        value = _receipt()
        value["test_count"] = 2
        value["executed_count"] = 2
        value["skip_count"] = 1
        value["digest"] = canonical_test_receipt_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        with self.assertRaises(TestReceiptError):
            validate_test_receipt(value)


if __name__ == "__main__":
    unittest.main()
