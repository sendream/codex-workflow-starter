from __future__ import annotations

import json
import hashlib
import unittest

from tools.ghb_phase1b.failure_taxonomy import (
    FAILURE_TUPLE_REGISTRY,
    FailureEvidence,
    classify_process_failure,
    diagnostic_bytes,
    validate_failure_tuple,
)


class FailureTaxonomyTests(unittest.TestCase):
    def test_closed_failure_tuple_registry_has_one_exact_retryability_per_pair(self) -> None:
        expected = frozenset(
            {
                ("launch", "process_launch_failed", False),
                ("cli_argument", "invalid_cli_argument", False),
                ("protocol", "timeout", True),
                ("protocol", "output_limit_exceeded", False),
                ("model_route", "model_unavailable", False),
                ("authentication", "authentication_rejected", False),
                ("provider", "provider_rate_limited", True),
                ("output_schema", "output_schema_rejected", False),
                ("candidate_output", "candidate_output_invalid", False),
                ("authority", "completion_authority_commit_failed", False),
                ("launch", "receipt_persistence_failed", False),
                ("provider", "unknown_nonzero_exit", False),
            }
        )
        self.assertEqual(FAILURE_TUPLE_REGISTRY, expected)
        for item in expected:
            with self.subTest(item=item):
                self.assertIsNone(validate_failure_tuple(*item))

    def test_failure_tuple_validation_rejects_unknown_pair_and_retryability_drift(self) -> None:
        cases = (
            ("provider", "invented_failure", False),
            ("launch", "unknown_nonzero_exit", False),
            ("provider", "provider_rate_limited", False),
        )
        for item in cases:
            with self.subTest(item=item), self.assertRaises(ValueError):
                validate_failure_tuple(*item)

    def test_failure_tuple_validation_rejects_exact_type_subclasses_without_callbacks(self) -> None:
        class HostileString(str):
            def __new__(cls, value: str):  # type: ignore[no-untyped-def]
                result = super().__new__(cls, value)
                result.callbacks = 0
                return result

            def __hash__(self) -> int:
                self.callbacks += 1
                return super().__hash__()

            def __eq__(self, other: object) -> bool:
                self.callbacks += 1
                return super().__eq__(other)

        hostile_stage = HostileString("provider")
        hostile_code = HostileString("unknown_nonzero_exit")
        for item, hostile in (
            ((hostile_stage, "unknown_nonzero_exit", False), hostile_stage),
            (("provider", hostile_code, False), hostile_code),
            (("provider", "unknown_nonzero_exit", 0), None),
        ):
            with self.subTest(item=item), self.assertRaises(ValueError):
                validate_failure_tuple(*item)  # type: ignore[arg-type]
            if hostile is not None:
                self.assertEqual(hostile.callbacks, 0)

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
