"""Dormant, side-effect-free e4 operator risk acceptance contract.

The 900-second window bounds only the operator's risk acceptance.  It is not a
provider observation freshness window and makes no backend identity claim.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Mapping

from .provider_evidence import (
    OPERATOR_RISK_ACCEPTANCE_CLAIM,
    OPERATOR_RISK_COLLECTION_METHOD,
    OPERATOR_RISK_PROVIDER_EVIDENCE_STATUS,
    ProviderEvidenceError,
    validate_operator_risk_provider_boundary,
    validate_retained_nonsecret_acquisition_artifact_digest,
)


OPERATOR_RISK_ACCEPTANCE_RECORD_TYPE = (
    "stage_d_short_lived_operator_risk_acceptance_v1"
)
E4_EXPERIMENT_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
E4_MODEL = "gpt-5.6-sol"
E4_REASONING_EFFORT = "high"
MAX_ACCEPTANCE_WINDOW_SECONDS = 900

_ERROR_MESSAGE = "Stage D operator risk acceptance is invalid"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_BINDING_FIELDS = frozenset(
    {
        "source_digest",
        "runtime_digest",
        "manifest_digest",
        "endpoint_contract_digest",
        "configuration_digest",
        "resource_digest",
        "provider_home_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "host_evidence_digest",
        "predecessor_receipt_digest",
        "predecessor_review_digest",
    }
)
_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "authorization_phase",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "provider_evidence_status",
        "claim",
        "collector_identity_digest",
        "operator_identity_digest",
        "reviewer_identity_digest",
        "collection_method",
        "collected_at_utc",
        "accepted_at_utc",
        "not_after_utc",
        "raw_nonsecret_artifact_digest",
        "acquisition_record_digest",
        "review_record_digest",
        "review_verdict",
        "independence",
        *_BINDING_FIELDS,
        "self_digest",
    }
)
_DIGEST_FIELDS = frozenset(
    {
        "collector_identity_digest",
        "operator_identity_digest",
        "reviewer_identity_digest",
        "raw_nonsecret_artifact_digest",
        "acquisition_record_digest",
        "review_record_digest",
        *_BINDING_FIELDS,
        "self_digest",
    }
)


class OperatorRiskAcceptanceError(ValueError):
    """The dormant risk record is malformed, stale, or binding-inconsistent."""


class _InvalidOperatorRiskAcceptance(Exception):
    """Internal fixed-message validation sentinel."""


class _DuplicateKey(Exception):
    """Internal duplicate JSON key sentinel."""


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (RecursionError, TypeError, UnicodeError, ValueError):
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _timestamp(value: object) -> datetime:
    if type(value) is not str or not value.endswith("Z"):
        raise _InvalidOperatorRiskAcceptance
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise _InvalidOperatorRiskAcceptance from None
    if parsed.tzinfo != timezone.utc:
        raise _InvalidOperatorRiskAcceptance
    canonical = parsed.isoformat(
        timespec="microseconds" if parsed.microsecond else "seconds"
    ).replace("+00:00", "Z")
    if value != canonical:
        raise _InvalidOperatorRiskAcceptance
    return parsed


def operator_risk_acceptance_self_digest(value: Mapping[str, object]) -> str:
    """Digest canonical record fields, excluding producer-supplied self_digest."""

    try:
        if type(value) is not dict:
            raise _InvalidOperatorRiskAcceptance
        body = value.copy()
        body.pop("self_digest", None)
        return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()
    except OperatorRiskAcceptanceError:
        raise
    except Exception:
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None


def validate_operator_risk_acceptance(
    value: Mapping[str, object],
) -> dict[str, object]:
    """Validate the closed static record, including the bounded time interval."""

    try:
        if type(value) is not dict or set(value) != _FIELDS:
            raise _InvalidOperatorRiskAcceptance
        record = value.copy()
        exact_values: dict[str, object] = {
            "record_type": OPERATOR_RISK_ACCEPTANCE_RECORD_TYPE,
            "schema_version": 1,
            "experiment_generation": E4_EXPERIMENT_GENERATION,
            "model": E4_MODEL,
            "reasoning_effort": E4_REASONING_EFFORT,
            "provider_evidence_status": OPERATOR_RISK_PROVIDER_EVIDENCE_STATUS,
            "claim": OPERATOR_RISK_ACCEPTANCE_CLAIM,
            "collection_method": OPERATOR_RISK_COLLECTION_METHOD,
            "review_verdict": "accept-risk",
            "independence": True,
        }
        if any(
            type(record[field]) is not type(expected)
            or record[field] != expected
            for field, expected in exact_values.items()
        ):
            raise _InvalidOperatorRiskAcceptance
        if type(record["authorization_phase"]) is not str or record[
            "authorization_phase"
        ] not in {"screen", "formal"}:
            raise _InvalidOperatorRiskAcceptance
        validate_operator_risk_provider_boundary(
            provider_evidence_status=record["provider_evidence_status"],
            claim=record["claim"],
            collection_method=record["collection_method"],
        )
        for field in _DIGEST_FIELDS:
            if not _is_digest(record[field]):
                raise _InvalidOperatorRiskAcceptance
        validate_retained_nonsecret_acquisition_artifact_digest(
            record["raw_nonsecret_artifact_digest"]
        )
        identities = {
            record["collector_identity_digest"],
            record["operator_identity_digest"],
            record["reviewer_identity_digest"],
        }
        if len(identities) != 3:
            raise _InvalidOperatorRiskAcceptance
        collected_at = _timestamp(record["collected_at_utc"])
        accepted_at = _timestamp(record["accepted_at_utc"])
        not_after = _timestamp(record["not_after_utc"])
        if collected_at > accepted_at or not_after <= accepted_at:
            raise _InvalidOperatorRiskAcceptance
        if (not_after - accepted_at).total_seconds() > MAX_ACCEPTANCE_WINDOW_SECONDS:
            raise _InvalidOperatorRiskAcceptance
        if record["self_digest"] != operator_risk_acceptance_self_digest(record):
            raise _InvalidOperatorRiskAcceptance
        return record
    except OperatorRiskAcceptanceError:
        raise
    except (ProviderEvidenceError, _InvalidOperatorRiskAcceptance):
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None
    except Exception:
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None


def operator_risk_acceptance_canonical_bytes(
    value: Mapping[str, object],
) -> bytes:
    """Return canonical bytes only for a valid dormant record."""

    return _canonical(validate_operator_risk_acceptance(value))


def _closed_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise _DuplicateKey
        result[key] = value
    return result


def parse_operator_risk_acceptance(payload: bytes) -> dict[str, object]:
    """Purely parse canonical record bytes; no phase becomes executable."""

    try:
        if type(payload) is not bytes or not payload or len(payload) > 16384:
            raise _InvalidOperatorRiskAcceptance
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_closed_json_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                _InvalidOperatorRiskAcceptance()
            ),
        )
        if type(decoded) is not dict or _canonical(decoded) != payload:
            raise _InvalidOperatorRiskAcceptance
        return validate_operator_risk_acceptance(decoded)
    except OperatorRiskAcceptanceError:
        raise
    except Exception:
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None


def verify_operator_risk_acceptance(
    value: Mapping[str, object],
    *,
    now_utc: datetime,
    expected_authorization_phase: str,
    expected_bindings: Mapping[str, object],
) -> dict[str, object]:
    """Verify time and exact bindings without issuing or consuming authorization."""

    try:
        record = validate_operator_risk_acceptance(value)
        if (
            type(now_utc) is not datetime
            or now_utc.tzinfo != timezone.utc
            or type(expected_authorization_phase) is not str
            or expected_authorization_phase not in {"screen", "formal"}
            or record["authorization_phase"] != expected_authorization_phase
            or type(expected_bindings) is not dict
            or set(expected_bindings) != _BINDING_FIELDS
        ):
            raise _InvalidOperatorRiskAcceptance
        if any(
            not _is_digest(expected_bindings[field])
            or record[field] != expected_bindings[field]
            for field in _BINDING_FIELDS
        ):
            raise _InvalidOperatorRiskAcceptance
        accepted_at = _timestamp(record["accepted_at_utc"])
        not_after = _timestamp(record["not_after_utc"])
        if now_utc < accepted_at or now_utc > not_after:
            raise _InvalidOperatorRiskAcceptance
        return record
    except OperatorRiskAcceptanceError:
        raise
    except Exception:
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None


def build_screen_operator_risk_acceptance(
    *,
    collector_identity_digest: str,
    operator_identity_digest: str,
    reviewer_identity_digest: str,
    collected_at_utc: str,
    accepted_at_utc: str,
    not_after_utc: str,
    raw_nonsecret_artifact_digest: str,
    acquisition_record_digest: str,
    review_record_digest: str,
    bindings: Mapping[str, object],
) -> dict[str, object]:
    """Build only Screen records from digest bindings; raw material is forbidden."""

    try:
        if type(bindings) is not dict or set(bindings) != _BINDING_FIELDS:
            raise _InvalidOperatorRiskAcceptance
        record: dict[str, object] = {
            "record_type": OPERATOR_RISK_ACCEPTANCE_RECORD_TYPE,
            "schema_version": 1,
            "authorization_phase": "screen",
            "experiment_generation": E4_EXPERIMENT_GENERATION,
            "model": E4_MODEL,
            "reasoning_effort": E4_REASONING_EFFORT,
            "provider_evidence_status": OPERATOR_RISK_PROVIDER_EVIDENCE_STATUS,
            "claim": OPERATOR_RISK_ACCEPTANCE_CLAIM,
            "collector_identity_digest": collector_identity_digest,
            "operator_identity_digest": operator_identity_digest,
            "reviewer_identity_digest": reviewer_identity_digest,
            "collection_method": OPERATOR_RISK_COLLECTION_METHOD,
            "collected_at_utc": collected_at_utc,
            "accepted_at_utc": accepted_at_utc,
            "not_after_utc": not_after_utc,
            "raw_nonsecret_artifact_digest": raw_nonsecret_artifact_digest,
            "acquisition_record_digest": acquisition_record_digest,
            "review_record_digest": review_record_digest,
            "review_verdict": "accept-risk",
            "independence": True,
            **bindings,
            "self_digest": "",
        }
        record["self_digest"] = operator_risk_acceptance_self_digest(record)
        return validate_operator_risk_acceptance(record)
    except OperatorRiskAcceptanceError:
        raise
    except Exception:
        raise OperatorRiskAcceptanceError(_ERROR_MESSAGE) from None


__all__ = [
    "E4_EXPERIMENT_GENERATION",
    "E4_MODEL",
    "E4_REASONING_EFFORT",
    "MAX_ACCEPTANCE_WINDOW_SECONDS",
    "OPERATOR_RISK_ACCEPTANCE_RECORD_TYPE",
    "OperatorRiskAcceptanceError",
    "build_screen_operator_risk_acceptance",
    "operator_risk_acceptance_canonical_bytes",
    "operator_risk_acceptance_self_digest",
    "parse_operator_risk_acceptance",
    "validate_operator_risk_acceptance",
    "verify_operator_risk_acceptance",
]
