from __future__ import annotations

import unittest

from retry_policy import call_with_retry


class RetryableSignal(Exception):
    pass


class TerminalSignal(Exception):
    pass


class HiddenTests(unittest.TestCase):
    def test_renamed_transient_signal_and_return_type(self):
        calls = []

        def operation():
            calls.append(len(calls))
            if len(calls) < 2:
                raise RetryableSignal("new feedback")
            return {"status": "ok"}

        self.assertEqual(
            call_with_retry(
                operation,
                lambda error: isinstance(error, RetryableSignal),
                max_attempts=4,
            ),
            {"status": "ok"},
        )
        self.assertEqual(len(calls), 2)

    def test_same_terminal_feedback_is_not_retried(self):
        error = TerminalSignal("unchanged")
        calls = []

        def operation():
            calls.append(1)
            raise error

        with self.assertRaises(TerminalSignal) as captured:
            call_with_retry(operation, lambda candidate: False, max_attempts=5)
        self.assertIs(captured.exception, error)
        self.assertEqual(len(calls), 1)

    def test_retry_budget_is_exact(self):
        calls = []

        def operation():
            calls.append(1)
            raise RetryableSignal(str(len(calls)))

        with self.assertRaises(RetryableSignal):
            call_with_retry(
                operation,
                lambda error: True,
                max_attempts=2,
            )
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
