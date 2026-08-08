"""Closed, redacted Bridge v2 failure diagnostics."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Mapping, NoReturn

from .failure_taxonomy import FailureEvidence, validate_failure_tuple


BRIDGE_FAILURE_PREFIX = b"stage-d-codex-bridge-v2:"
_RECORD_TYPE = "stage_d_bridge_failure_envelope_v2"
_FAILURE_SCHEMA = "stage-d-failure-v1"
_MAX_WIRE_BYTES = 4096
_MAX_CODEX_STDERR_BYTES = 64 * 1024
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_FIELDS = frozenset(
    {
        "record_type",
        "failure_schema",
        "stage",
        "code",
        "retryable",
        "bridge_exit_code",
        "codex_process_return_code",
        "codex_stderr_byte_count",
        "codex_stderr_raw_digest",
        "diagnostic_digest",
    }
)
_REASON_CODES = frozenset(
    {
        "non_diagnostic_stderr",
        "multiple_diagnostics",
        "diagnostic_too_large",
        "diagnostic_truncated",
        "diagnostic_noncanonical",
        "diagnostic_schema_invalid",
        "diagnostic_digest_invalid",
    }
)


class DiagnosticEnvelopeError(ValueError):
    """A fixed parser rejection that never retains input or decoder text."""

    def __init__(self, reason_code: str) -> None:
        if type(reason_code) is not str or reason_code not in _REASON_CODES:
            reason_code = "diagnostic_schema_invalid"
        self.reason_code = reason_code
        super().__init__(reason_code)


class _DuplicateKeyError(Exception):
    pass


class _NonFiniteNumberError(Exception):
    pass


def _digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid") from None


def _pairs_without_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise _DuplicateKeyError
        value[key] = item
    return value


def _reject_nonfinite(_: str) -> object:
    raise _NonFiniteNumberError


def _validated_envelope(
    envelope: Mapping[str, object], *, verify_digest: bool
) -> dict[str, object]:
    if type(envelope) is not dict:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    value: dict[str, object] = {}
    for key, item in dict.items(envelope):
        if type(key) is not str:
            raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
        value[key] = item
    if set(value) != _FIELDS:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    if type(value["record_type"]) is not str or value["record_type"] != _RECORD_TYPE:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    if type(value["failure_schema"]) is not str or value["failure_schema"] != _FAILURE_SCHEMA:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    stage = value["stage"]
    code = value["code"]
    retryable = value["retryable"]
    try:
        validate_failure_tuple(stage, code, retryable)  # type: ignore[arg-type]
    except ValueError as error:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid") from None
    if type(value["bridge_exit_code"]) is not int or value["bridge_exit_code"] != 2:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    child_return_code = value["codex_process_return_code"]
    if child_return_code is not None and type(child_return_code) is not int:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    byte_count = value["codex_stderr_byte_count"]
    if (
        type(byte_count) is not int
        or byte_count < 0
        or byte_count > _MAX_CODEX_STDERR_BYTES
    ):
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    raw_digest = value["codex_stderr_raw_digest"]
    diagnostic_digest = value["diagnostic_digest"]
    if (
        type(raw_digest) is not str
        or _DIGEST.fullmatch(raw_digest) is None
        or type(diagnostic_digest) is not str
        or _DIGEST.fullmatch(diagnostic_digest) is None
    ):
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    if verify_digest:
        body = dict(value)
        supplied = body.pop("diagnostic_digest")
        if _digest(_canonical(body)) != supplied:
            raise DiagnosticEnvelopeError("diagnostic_digest_invalid")
    return value


def build_bridge_failure_envelope(evidence: FailureEvidence) -> dict[str, object]:
    """Build one exact envelope from already bounded child stderr facts."""

    if type(evidence) is not FailureEvidence or evidence.byte_count > _MAX_CODEX_STDERR_BYTES:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    try:
        validate_failure_tuple(evidence.stage, evidence.code, evidence.retryable)
    except ValueError as error:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid") from None
    body: dict[str, object] = {
        "record_type": _RECORD_TYPE,
        "failure_schema": _FAILURE_SCHEMA,
        "stage": evidence.stage,
        "code": evidence.code,
        "retryable": evidence.retryable,
        "bridge_exit_code": 2,
        "codex_process_return_code": evidence.return_code,
        "codex_stderr_byte_count": evidence.byte_count,
        "codex_stderr_raw_digest": evidence.raw_digest,
    }
    body["diagnostic_digest"] = _digest(_canonical(body))
    return _validated_envelope(body, verify_digest=True)


def serialize_bridge_failure_envelope(envelope: Mapping[str, object]) -> bytes:
    """Serialize one envelope as prefix + canonical JSON + newline + EOF."""

    value = _validated_envelope(envelope, verify_digest=True)
    raw = BRIDGE_FAILURE_PREFIX + _canonical(value) + b"\n"
    if len(raw) > _MAX_WIRE_BYTES:
        raise DiagnosticEnvelopeError("diagnostic_too_large")
    return raw


def _parse_bridge_failure_stderr(raw: object) -> dict[str, object] | str:
    """Parse while retaining raw only in a frame that always returns normally."""

    if type(raw) is not bytes:
        return "non_diagnostic_stderr"
    if len(raw) > _MAX_WIRE_BYTES:
        return "diagnostic_too_large"
    if not raw.startswith(BRIDGE_FAILURE_PREFIX):
        return "non_diagnostic_stderr"
    framed = raw[len(BRIDGE_FAILURE_PREFIX) :]
    if framed.count(BRIDGE_FAILURE_PREFIX) or framed.count(b"\n") > 1:
        return "multiple_diagnostics"
    if not framed.endswith(b"\n") or not framed[:-1]:
        return "diagnostic_truncated"
    payload = framed[:-1]
    try:
        text = payload.decode("utf-8")
        value = json.loads(
            text,
            object_pairs_hook=_pairs_without_duplicates,
            parse_constant=_reject_nonfinite,
        )
    except (_DuplicateKeyError, _NonFiniteNumberError):
        return "diagnostic_noncanonical"
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        if isinstance(error, json.JSONDecodeError) and error.msg == "Extra data":
            return "multiple_diagnostics"
        return "diagnostic_truncated"
    if type(value) is not dict:
        return "diagnostic_schema_invalid"
    try:
        validated = _validated_envelope(value, verify_digest=False)
    except DiagnosticEnvelopeError as error:
        return error.reason_code
    if _canonical(validated) != payload:
        return "diagnostic_noncanonical"
    try:
        return _validated_envelope(validated, verify_digest=True)
    except DiagnosticEnvelopeError as error:
        return error.reason_code


def _raise_diagnostic_envelope_error(reason_code: str) -> NoReturn:
    raise DiagnosticEnvelopeError(reason_code)


def parse_bridge_failure_stderr(raw: bytes) -> dict[str, object]:
    """Parse complete Bridge stderr without retaining rejected input."""

    result = _parse_bridge_failure_stderr(raw)
    if type(result) is str:
        reason_code = result
        del result
        del raw
        _raise_diagnostic_envelope_error(reason_code)
    return result


__all__ = [
    "BRIDGE_FAILURE_PREFIX",
    "DiagnosticEnvelopeError",
    "build_bridge_failure_envelope",
    "parse_bridge_failure_stderr",
    "serialize_bridge_failure_envelope",
]
