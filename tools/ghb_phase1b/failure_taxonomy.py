"""Closed, redacted failure evidence for Stage-D process boundaries."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Literal


FailureStage = Literal[
    "launch",
    "cli_argument",
    "model_route",
    "authentication",
    "provider",
    "output_schema",
    "protocol",
    "candidate_output",
    "authority",
    "none",
]

_STAGES = frozenset(
    {
        "launch",
        "cli_argument",
        "model_route",
        "authentication",
        "provider",
        "output_schema",
        "protocol",
        "candidate_output",
        "authority",
        "none",
    }
)
_CODE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")

FAILURE_TUPLE_REGISTRY: frozenset[tuple[str, str, bool]] = frozenset(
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


def validate_failure_tuple(stage: str, code: str, retryable: bool) -> None:
    if type(stage) is not str or type(code) is not str or type(retryable) is not bool:
        raise ValueError("failure tuple must use exact built-in types")
    if (stage, code, retryable) not in FAILURE_TUPLE_REGISTRY:
        raise ValueError("failure tuple is not registered")


@dataclass(frozen=True, slots=True)
class FailureEvidence:
    stage: str
    code: str
    retryable: bool
    return_code: int | None
    byte_count: int
    raw_digest: str

    def __post_init__(self) -> None:
        if type(self.stage) is not str or self.stage not in _STAGES:
            raise ValueError("failure stage is outside the closed registry")
        if type(self.code) is not str or _CODE.fullmatch(self.code) is None:
            raise ValueError("failure code is not canonical")
        if type(self.retryable) is not bool:
            raise ValueError("failure retryable flag must be boolean")
        if (self.stage, self.code) == ("none", "success"):
            if self.retryable is not False:
                raise ValueError("success cannot be retryable")
        else:
            validate_failure_tuple(self.stage, self.code, self.retryable)
        if self.return_code is not None and type(self.return_code) is not int:
            raise ValueError("failure return code must be an integer or null")
        if type(self.byte_count) is not int or self.byte_count < 0:
            raise ValueError("failure byte count must be a non-negative integer")
        if type(self.raw_digest) is not str or _DIGEST.fullmatch(self.raw_digest) is None:
            raise ValueError("failure raw digest is invalid")


def _raw_digest(stderr: bytes) -> str:
    return "sha256:" + hashlib.sha256(stderr).hexdigest()


def _text(stderr: bytes) -> str:
    # Classification uses bounded bytes already captured by the adapter.  The
    # original bytes never leave this function.
    return stderr[:65536].decode("utf-8", errors="replace").lower()


def classify_process_failure(
    *,
    stderr: bytes,
    return_code: int | None,
    timed_out: bool,
    overflow: bool = False,
    launch_error: bool = False,
) -> FailureEvidence:
    """Map a process result to a stable, non-secret failure category."""

    if not isinstance(stderr, bytes):
        raise TypeError("stderr must be bytes")
    raw_digest = _raw_digest(stderr)
    byte_count = len(stderr)
    if launch_error:
        return FailureEvidence("launch", "process_launch_failed", False, return_code, byte_count, raw_digest)
    if timed_out:
        return FailureEvidence("protocol", "timeout", True, return_code, byte_count, raw_digest)
    if overflow:
        return FailureEvidence("protocol", "output_limit_exceeded", False, return_code, byte_count, raw_digest)
    if return_code == 0:
        return FailureEvidence("none", "success", False, 0, byte_count, raw_digest)

    text = _text(stderr)
    if any(token in text for token in ("unknown option", "unrecognized option", "invalid argument", "unexpected argument")):
        return FailureEvidence("cli_argument", "invalid_cli_argument", False, return_code, byte_count, raw_digest)
    if any(token in text for token in ("timed out", "timeout", "deadline exceeded")):
        return FailureEvidence("protocol", "timeout", True, return_code, byte_count, raw_digest)
    if (
        ("model" in text and any(token in text for token in ("not available", "unavailable", "not found", "invalid")))
        or "unknown model" in text
    ):
        return FailureEvidence("model_route", "model_unavailable", False, return_code, byte_count, raw_digest)
    if any(token in text for token in ("unauthorized", "authentication", "api key", "credential", "401")):
        return FailureEvidence("authentication", "authentication_rejected", False, return_code, byte_count, raw_digest)
    if any(token in text for token in ("rate limit", "429", "too many requests", "overloaded", "service unavailable", " 5xx")):
        return FailureEvidence("provider", "provider_rate_limited", True, return_code, byte_count, raw_digest)
    if any(token in text for token in ("output schema", "output-schema", "schema validation")):
        return FailureEvidence("output_schema", "output_schema_rejected", False, return_code, byte_count, raw_digest)
    if any(token in text for token in ("candidate output", "stage-d-candidate-output", "violates candidate")):
        return FailureEvidence("candidate_output", "candidate_output_invalid", False, return_code, byte_count, raw_digest)
    return FailureEvidence("provider", "unknown_nonzero_exit", False, return_code, byte_count, raw_digest)


def diagnostic_bytes(evidence: FailureEvidence) -> bytes:
    """Return the only diagnostic payload allowed across the process boundary."""

    payload = {
        "schema": "stage-d-failure-v1",
        "stage": evidence.stage,
        "code": evidence.code,
        "retryable": evidence.retryable,
        "return_code": evidence.return_code,
        "byte_count": evidence.byte_count,
        "raw_digest": evidence.raw_digest,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def summary_digest(evidence: FailureEvidence) -> str:
    return "sha256:" + hashlib.sha256(diagnostic_bytes(evidence)).hexdigest()


__all__ = [
    "FailureEvidence",
    "FailureStage",
    "FAILURE_TUPLE_REGISTRY",
    "classify_process_failure",
    "diagnostic_bytes",
    "summary_digest",
    "validate_failure_tuple",
]
