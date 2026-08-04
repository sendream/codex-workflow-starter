from __future__ import annotations

import json
import hashlib
import unittest

from tools.ghb_phase1b.failure_taxonomy import (
    FailureEvidence,
    classify_process_failure,
    diagnostic_bytes,
)


class FailureTaxonomyTests(unittest.TestCase):
    def test_model_route_error_is_typed_and_redacted(self) -> None:
        raw = b"model gpt-5.6-sol is not available; credential=SECRET"
        evidence = classify_process_failure(stderr=raw, return_code=2, timed_out=False)
        self.assertEqual(evidence.stage, "model_route")
        self.assertEqual(evidence.code, "model_unavailable")
        self.assertFalse(evidence.retryable)
        payload = json.loads(diagnostic_bytes(evidence))
        self.assertEqual(payload["schema"], "stage-d-failure-v1")
        self.assertNotIn("SECRET", diagnostic_bytes(evidence).decode())
        self.assertNotIn("model gpt", diagnostic_bytes(evidence).decode())

    def test_timeout_is_protocol_failure_and_retryable(self) -> None:
        evidence = classify_process_failure(stderr=b"provider detail", return_code=None, timed_out=True)
        self.assertEqual((evidence.stage, evidence.code), ("protocol", "timeout"))
        self.assertTrue(evidence.retryable)

    def test_launch_and_output_limit_are_not_provider_failures(self) -> None:
        launch = classify_process_failure(stderr=b"No such file", return_code=None, timed_out=False, launch_error=True)
        overflow = classify_process_failure(stderr=b"x" * 10, return_code=2, timed_out=False, overflow=True)
        self.assertEqual((launch.stage, launch.code), ("launch", "process_launch_failed"))
        self.assertEqual((overflow.stage, overflow.code), ("protocol", "output_limit_exceeded"))
        self.assertFalse(launch.retryable)
        self.assertFalse(overflow.retryable)

    def test_known_error_families_and_unknown_exit(self) -> None:
        cases = [
            (b"unknown option --reasoning-effort", "cli_argument", "invalid_cli_argument"),
            (b"401 unauthorized api key", "authentication", "authentication_rejected"),
            (b"429 rate limit exceeded", "provider", "provider_rate_limited"),
            (b"stage-d output violates candidate output contract", "candidate_output", "candidate_output_invalid"),
            (b"opaque provider failure", "provider", "unknown_nonzero_exit"),
        ]
        for raw, stage, code in cases:
            with self.subTest(raw=raw):
                evidence = classify_process_failure(stderr=raw, return_code=2, timed_out=False)
                self.assertEqual((evidence.stage, evidence.code), (stage, code))

    def test_success_has_explicit_none_stage(self) -> None:
        evidence = classify_process_failure(stderr=b"", return_code=0, timed_out=False)
        self.assertEqual(
            evidence,
            FailureEvidence(
                "none",
                "success",
                False,
                0,
                0,
                "sha256:" + hashlib.sha256(b"").hexdigest(),
            ),
        )


if __name__ == "__main__":
    unittest.main()
