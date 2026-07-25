from __future__ import annotations

import unittest

from retry_policy import call_with_retry


class PermanentError(RuntimeError):
    pass


class TransientError(RuntimeError):
    pass


class PublicTests(unittest.TestCase):
    def test_success_calls_once(self):
        calls = []
        self.assertEqual(
            call_with_retry(lambda: calls.append("call") or 7, lambda error: False),
            7,
        )
        self.assertEqual(calls, ["call"])

    def test_permanent_error_calls_once_and_preserves_exception(self):
        error = PermanentError("permanent")
        calls = []

        def operation():
            calls.append("call")
            raise error

        with self.assertRaises(PermanentError) as captured:
            call_with_retry(operation, lambda candidate: False)
        self.assertIs(captured.exception, error)
        self.assertEqual(calls, ["call"])

    def test_transient_errors_are_bounded_and_can_recover(self):
        outcomes = [TransientError("one"), TransientError("two"), "done"]

        def operation():
            value = outcomes.pop(0)
            if isinstance(value, BaseException):
                raise value
            return value

        self.assertEqual(
            call_with_retry(
                operation,
                lambda error: isinstance(error, TransientError),
                max_attempts=3,
            ),
            "done",
        )

    def test_invalid_attempt_count_is_rejected(self):
        with self.assertRaises(ValueError):
            call_with_retry(lambda: None, lambda error: True, max_attempts=0)


if __name__ == "__main__":
    unittest.main()
