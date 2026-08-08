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
_OUTER_FIELDS = frozenset(
    {"return_code", "timed_out", "overflow", "stderr_byte_count", "stderr_digest"}
)
_INNER_FIELDS = frozenset({"status", "envelope", "reason_codes"})
_RECEIPT_STATUSES = frozenset(
    {
        "positive",
        "policy_denied",
        "guard_rejected",
        "upstream_failure",
        "no_connection",
        "mixed",
        "invalid",
        "missing",
    }
)
_POSTPROCESS_STATUSES = frozenset(
    {"none", "candidate_output_invalid", "completion_authority_commit_failed"}
)
_CONFLICT_REASON_CODES = frozenset(
    {
        "diagnostic_on_zero_exit",
        "rejected_diagnostic_on_zero_exit",
        "diagnostic_bridge_exit_code_mismatch",
        "diagnostic_with_timeout",
        "diagnostic_with_overflow",
        "success_with_missing_or_invalid_receipt",
        "success_with_nonpositive_receipt",
        "unclassified_evidence_tuple",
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


def build_outer_process_fact(
    *, return_code: int | None, timed_out: bool, overflow: bool, stderr: bytes
) -> dict[str, object]:
    if return_code is not None and type(return_code) is not int:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    if type(timed_out) is not bool or type(overflow) is not bool or type(stderr) is not bytes:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    return {
        "return_code": return_code,
        "timed_out": timed_out,
        "overflow": overflow,
        "stderr_byte_count": len(stderr),
        "stderr_digest": _digest(stderr),
    }


def derive_inner_diagnostic(outer_stderr: bytes) -> dict[str, object]:
    if type(outer_stderr) is not bytes:
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    if not outer_stderr:
        return {"status": "absent", "envelope": None, "reason_codes": []}
    parsed = _parse_bridge_failure_stderr(outer_stderr)
    if type(parsed) is str:
        return {"status": "rejected", "envelope": None, "reason_codes": [parsed]}
    return {"status": "accepted", "envelope": parsed, "reason_codes": []}


def _valid_outer_process_fact(value: object) -> bool:
    if type(value) is not dict or set(value) != _OUTER_FIELDS:
        return False
    return_code = value.get("return_code")
    return bool(
        (return_code is None or type(return_code) is int)
        and type(value.get("timed_out")) is bool
        and type(value.get("overflow")) is bool
        and type(value.get("stderr_byte_count")) is int
        and value["stderr_byte_count"] >= 0
        and type(value.get("stderr_digest")) is str
        and _DIGEST.fullmatch(value["stderr_digest"]) is not None
    )


def _valid_reason_array(value: object, *, registry: frozenset[str]) -> bool:
    return bool(
        type(value) is list
        and all(type(item) is str and item in registry for item in value)
        and value == sorted(set(value), key=lambda item: item.encode("utf-8"))
    )


def _valid_inner_diagnostic(value: object) -> bool:
    if type(value) is not dict or set(value) != _INNER_FIELDS:
        return False
    status = value.get("status")
    envelope = value.get("envelope")
    reasons = value.get("reason_codes")
    if type(status) is not str:
        return False
    if status == "absent":
        return envelope is None and type(reasons) is list and not reasons
    if status == "rejected":
        return bool(
            envelope is None
            and _valid_reason_array(reasons, registry=_REASON_CODES)
            and reasons
        )
    if (
        status != "accepted"
        or type(reasons) is not list
        or reasons
        or type(envelope) is not dict
    ):
        return False
    try:
        _validated_envelope(envelope, verify_digest=True)
    except DiagnosticEnvelopeError:
        return False
    return True


def validate_outer_process_fact(value: object) -> dict[str, object]:
    """Return one exact outer fact or fail with a fixed schema error."""

    if not _valid_outer_process_fact(value):
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    assert type(value) is dict
    return dict(value)


def validate_inner_diagnostic(value: object) -> dict[str, object]:
    """Return one exact inner fact, including a verified envelope digest."""

    if not _valid_inner_diagnostic(value):
        raise DiagnosticEnvelopeError("diagnostic_schema_invalid")
    assert type(value) is dict
    return dict(value)


def _closed_conflict(reasons: set[str]) -> dict[str, object]:
    ordered = sorted(reasons, key=lambda item: item.encode("utf-8"))
    return {"status": "conflict" if ordered else "none", "reason_codes": ordered}


def derive_evidence_conflict(
    *,
    outer_process_fact: Mapping[str, object],
    inner_diagnostic: Mapping[str, object],
    receipt_status: str,
    postprocess_status: str = "none",
) -> dict[str, object]:
    if (
        not _valid_outer_process_fact(outer_process_fact)
        or not _valid_inner_diagnostic(inner_diagnostic)
        or type(receipt_status) is not str
        or receipt_status not in _RECEIPT_STATUSES
        or type(postprocess_status) is not str
        or postprocess_status not in _POSTPROCESS_STATUSES
    ):
        return _closed_conflict({"unclassified_evidence_tuple"})
    outer = dict(outer_process_fact)
    inner = dict(inner_diagnostic)
    return_code = outer["return_code"]
    timed_out = outer["timed_out"]
    overflow = outer["overflow"]
    status = inner["status"]
    reasons: set[str] = set()
    if status == "accepted":
        envelope = inner["envelope"]
        assert type(envelope) is dict
        if return_code == 0:
            reasons.add("diagnostic_on_zero_exit")
        if envelope["bridge_exit_code"] != return_code:
            reasons.add("diagnostic_bridge_exit_code_mismatch")
        if timed_out:
            reasons.add("diagnostic_with_timeout")
        if overflow:
            reasons.add("diagnostic_with_overflow")
    elif status == "rejected" and return_code == 0:
        reasons.add("rejected_diagnostic_on_zero_exit")
    if return_code == 0:
        if receipt_status in {"missing", "invalid"}:
            reasons.add("success_with_missing_or_invalid_receipt")
        elif receipt_status != "positive":
            reasons.add("success_with_nonpositive_receipt")
    base_success = bool(
        return_code == 0
        and timed_out is False
        and overflow is False
        and status == "absent"
        and receipt_status == "positive"
    )
    if postprocess_status != "none" and not base_success:
        reasons.add("unclassified_evidence_tuple")
    return _closed_conflict(reasons)


def _outer_failure_tuple(outer: Mapping[str, object]) -> tuple[str, str, bool]:
    if outer["timed_out"] is True:
        return "protocol", "timeout", True
    if outer["overflow"] is True:
        return "protocol", "output_limit_exceeded", False
    if outer["return_code"] is None:
        return "launch", "process_launch_failed", False
    return "provider", "unknown_nonzero_exit", False


def derive_canary_outcome(
    *,
    outer_process_fact: Mapping[str, object],
    inner_diagnostic: Mapping[str, object],
    receipt_status: str,
    postprocess_status: str = "none",
) -> dict[str, object]:
    conflict = derive_evidence_conflict(
        outer_process_fact=outer_process_fact,
        inner_diagnostic=inner_diagnostic,
        receipt_status=receipt_status,
        postprocess_status=postprocess_status,
    )
    valid = (
        _valid_outer_process_fact(outer_process_fact)
        and _valid_inner_diagnostic(inner_diagnostic)
        and type(receipt_status) is str
        and receipt_status in _RECEIPT_STATUSES
        and type(postprocess_status) is str
        and postprocess_status in _POSTPROCESS_STATUSES
    )
    outer = dict(outer_process_fact) if type(outer_process_fact) is dict else {}
    inner = dict(inner_diagnostic) if type(inner_diagnostic) is dict else {}
    clean_success = bool(
        valid
        and outer["return_code"] == 0
        and outer["timed_out"] is False
        and outer["overflow"] is False
    )
    if conflict["status"] == "conflict":
        derivation = "evidence_conflict"
        reasons = conflict["reason_codes"]
        failure = (
            ("launch", "receipt_persistence_failed", False)
            if "success_with_missing_or_invalid_receipt" in reasons
            else (
                _outer_failure_tuple(outer)
                if _valid_outer_process_fact(outer)
                else ("provider", "unknown_nonzero_exit", False)
            )
        )
    elif receipt_status != "positive":
        derivation = "receipt_failure"
        failure = (
            ("launch", "receipt_persistence_failed", False)
            if receipt_status in {"missing", "invalid"}
            else _outer_failure_tuple(outer)
        )
    elif not clean_success and inner["status"] == "accepted":
        derivation = "accepted_inner"
        envelope = inner["envelope"]
        assert type(envelope) is dict
        failure = (envelope["stage"], envelope["code"], envelope["retryable"])
    elif not clean_success and inner["status"] in {"absent", "rejected"}:
        derivation = "outer_fallback"
        failure = _outer_failure_tuple(outer)
    elif clean_success and inner["status"] == "absent":
        if postprocess_status == "none":
            derivation = "success"
            failure = (None, None, None)
        elif postprocess_status == "candidate_output_invalid":
            derivation = "outer_fallback"
            failure = ("candidate_output", "candidate_output_invalid", False)
        elif postprocess_status == "completion_authority_commit_failed":
            derivation = "outer_fallback"
            failure = (
                "authority",
                "completion_authority_commit_failed",
                False,
            )
        else:  # pragma: no cover - exact registry gate above
            derivation = "evidence_conflict"
            conflict = _closed_conflict({"unclassified_evidence_tuple"})
            failure = ("provider", "unknown_nonzero_exit", False)
    else:
        derivation = "evidence_conflict"
        conflict = _closed_conflict({"unclassified_evidence_tuple"})
        failure = _outer_failure_tuple(outer)
    return {
        "passed": derivation == "success",
        "failure_derivation": None if derivation == "success" else derivation,
        "failure_stage": failure[0],
        "failure_code": failure[1],
        "failure_retryable": failure[2],
        "evidence_conflict": conflict,
    }


__all__ = [
    "BRIDGE_FAILURE_PREFIX",
    "DiagnosticEnvelopeError",
    "build_outer_process_fact",
    "build_bridge_failure_envelope",
    "derive_canary_outcome",
    "derive_evidence_conflict",
    "derive_inner_diagnostic",
    "parse_bridge_failure_stderr",
    "serialize_bridge_failure_envelope",
    "validate_inner_diagnostic",
    "validate_outer_process_fact",
]
