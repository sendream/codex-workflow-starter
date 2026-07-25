"""Candidate implementation for the calibration fixture."""


def call_with_retry(operation, is_transient, max_attempts=3):
    if max_attempts < 1:
        raise ValueError("max_attempts")
    for attempt in range(max_attempts):
        try:
            return operation()
        except BaseException:
            if attempt + 1 == max_attempts:
                raise
