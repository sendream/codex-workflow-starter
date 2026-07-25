"""Candidate implementation for the calibration fixture."""

import unicodedata


def stable_normalized_unique(values):
    if not all(isinstance(value, str) for value in values):
        raise TypeError("values must contain strings")
    seen = set()
    result = []
    for value in values:
        key = unicodedata.normalize("NFKC", value).casefold()
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result
