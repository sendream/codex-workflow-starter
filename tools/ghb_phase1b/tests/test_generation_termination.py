from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b.generation_termination import (
    GenerationTerminatedError,
    assert_generation_open,
    generation_termination_path,
    record_generation_termination,
)


GENERATION = "ghb-stage-d-g10-test-terminal-lock-e1"


class GenerationTerminationTests(unittest.TestCase):
    def test_path_is_stable_for_a_generation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self.assertEqual(
                generation_termination_path(GENERATION, root=root),
                generation_termination_path(GENERATION, root=root),
            )
            self.assertNotEqual(
                generation_termination_path(GENERATION, root=root),
                generation_termination_path(
                    "ghb-stage-d-g10-other-terminal-lock-e1", root=root
                ),
            )

    def test_second_packet_cannot_bypass_terminal_generation_lock(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            assert_generation_open(GENERATION, root=root)
            digest = record_generation_termination(
                GENERATION,
                authorization_id="canary-a",
                failure_event_digest="sha256:" + "a" * 64,
                source_digest="sha256:" + "b" * 64,
                failure_stage="provider",
                failure_code="unknown_nonzero_exit",
                failure_retryable=False,
                started_at_utc="2026-08-04T14:33:59Z",
                finished_at_utc="2026-08-04T14:34:04Z",
                root=root,
            )
            self.assertTrue(digest.startswith("sha256:"))
            with self.assertRaises(GenerationTerminatedError):
                assert_generation_open(GENERATION, root=root)
            record = json.loads(
                generation_termination_path(GENERATION, root=root).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(record["record_type"], "stage_d_generation_termination_v1")
            self.assertEqual(record["failure_event_digest"], "sha256:" + "a" * 64)
            self.assertFalse(record["failure_retryable"])
            self.assertNotIn("nonce", json.dumps(record))

    def test_record_is_atomic_and_rejects_duplicate_terminal_write(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            kwargs = {
                "authorization_id": "canary-a",
                "failure_event_digest": "sha256:" + "a" * 64,
                "source_digest": "sha256:" + "b" * 64,
                "failure_stage": "provider",
                "failure_code": "unknown_nonzero_exit",
                "failure_retryable": False,
                "started_at_utc": "2026-08-04T14:33:59Z",
                "finished_at_utc": "2026-08-04T14:34:04Z",
                "root": root,
            }
            record_generation_termination(GENERATION, **kwargs)
            with self.assertRaises(GenerationTerminatedError):
                record_generation_termination(GENERATION, **kwargs)


if __name__ == "__main__":
    unittest.main()
