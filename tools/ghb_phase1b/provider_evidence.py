"""Structured provider observations used by Stage-D phase contracts.

Provider observations are evidence about what the public provider surface made
available at intake time.  They are deliberately separate from local
authorization and never contain credentials.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Mapping


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
_ENDPOINT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,127}$")
PROVIDER_EPOCH_UNAVAILABLE_SOURCE = (
    "openai-public-surface-does-not-expose-immutable-epoch"
)
CATALOG_UNAVAILABLE_SOURCE = "openai-public-surface-does-not-expose-catalog-id"
CATALOG_OPERATOR_OBSERVED_SOURCE = "operator-observed"
OPERATOR_RISK_PROVIDER_EVIDENCE_STATUS = "backend-and-epoch-unavailable"
OPERATOR_RISK_ACCEPTANCE_CLAIM = (
    "short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity"
)
OPERATOR_RISK_COLLECTION_METHOD = (
    "same-frozen-route-nonsecret-host-operator-facts-v1"
)


class ProviderEvidenceError(ValueError):
    """Provider observation evidence is malformed or semantically unsafe."""


def validate_endpoint_identifier(value: object, label: str = "endpoint") -> str:
    """Validate a logical endpoint identifier, never a URL or secret-bearing value."""

    if (
        not isinstance(value, str)
        or _ENDPOINT_ID.fullmatch(value) is None
        or any(char.isspace() for char in value)
        or value.lower() in {"unavailable", "unknown", "none", "null"}
    ):
        raise ProviderEvidenceError(
            f"{label} must be a non-secret logical endpoint identifier"
        )
    return value


def _closed(value: Mapping[str, object], expected: set[str], label: str) -> None:
    if set(value) != expected:
        raise ProviderEvidenceError(f"{label} fields are not closed")


def _utc_timestamp(value: object, label: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or _UTC.fullmatch(value) is None:
        raise ProviderEvidenceError(f"{label} must be an RFC3339 UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ProviderEvidenceError(f"{label} is not a valid timestamp") from error
    if parsed.tzinfo != timezone.utc:
        raise ProviderEvidenceError(f"{label} must use UTC")


def _digest(value: object, label: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ProviderEvidenceError(f"{label} must be a sha256 digest")


def _text(value: object, label: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or not value or value.startswith("<"):
        raise ProviderEvidenceError(f"{label} must be a concrete non-empty string")


def validate_provider_observation(value: object, label: str = "provider_observation") -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise ProviderEvidenceError(f"{label} must be an object")
    _closed(value, {"provider_epoch", "catalog_snapshot"}, label)

    epoch = value["provider_epoch"]
    if not isinstance(epoch, Mapping):
        raise ProviderEvidenceError(f"{label}.provider_epoch must be an object")
    _closed(epoch, {"availability", "value", "source"}, f"{label}.provider_epoch")
    if epoch["availability"] not in {"available", "unavailable"}:
        raise ProviderEvidenceError(f"{label}.provider_epoch.availability is invalid")
    if epoch["availability"] == "available":
        _text(epoch["value"], f"{label}.provider_epoch.value")
        _text(epoch["source"], f"{label}.provider_epoch.source")
        if str(epoch["value"]).lower() in {"unavailable", "unknown", "none", "null", "n/a"}:
            raise ProviderEvidenceError(
                f"{label}.provider_epoch.available value cannot be an unavailable sentinel"
            )
        if str(epoch["source"]).lower() in {"self-asserted", "unverified", "unknown"}:
            raise ProviderEvidenceError(
                f"{label}.provider_epoch.available source is not independently verifiable"
            )
    else:
        if epoch["value"] is not None:
            raise ProviderEvidenceError(f"{label}.provider_epoch.value must be null when unavailable")
        if epoch["source"] != PROVIDER_EPOCH_UNAVAILABLE_SOURCE:
            raise ProviderEvidenceError(f"{label}.provider_epoch.source is not the approved unavailable source")

    catalog = value["catalog_snapshot"]
    if not isinstance(catalog, Mapping):
        raise ProviderEvidenceError(f"{label}.catalog_snapshot must be an object")
    _closed(
        catalog,
        {"availability", "id", "digest", "observed_at_utc", "source"},
        f"{label}.catalog_snapshot",
    )
    availability = catalog["availability"]
    if availability not in {"provider_issued", "operator_observed", "unavailable"}:
        raise ProviderEvidenceError(f"{label}.catalog_snapshot.availability is invalid")
    if availability == "unavailable":
        if any(catalog[field] is not None for field in ("id", "digest", "observed_at_utc")):
            raise ProviderEvidenceError(f"{label}.catalog_snapshot unavailable values must be null")
        if catalog["source"] != CATALOG_UNAVAILABLE_SOURCE:
            raise ProviderEvidenceError(f"{label}.catalog_snapshot.source is not the approved unavailable source")
    else:
        _text(catalog["id"], f"{label}.catalog_snapshot.id", nullable=True)
        _digest(catalog["digest"], f"{label}.catalog_snapshot.digest", nullable=True)
        if catalog["id"] is None and catalog["digest"] is None:
            raise ProviderEvidenceError(f"{label}.catalog_snapshot needs an id or digest")
        _utc_timestamp(catalog["observed_at_utc"], f"{label}.catalog_snapshot.observed_at_utc")
        if availability == "operator_observed" and catalog["source"] != CATALOG_OPERATOR_OBSERVED_SOURCE:
            raise ProviderEvidenceError(f"{label}.catalog_snapshot.source is not operator-observed")
        _text(catalog["source"], f"{label}.catalog_snapshot.source")
    return {
        "provider_epoch": dict(epoch),
        "catalog_snapshot": dict(catalog),
    }


def validate_profile_validity(value: object, label: str = "profile_validity") -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise ProviderEvidenceError(f"{label} must be an object")
    _closed(value, {"valid_from_utc", "expires_at_utc", "semantics"}, label)
    _utc_timestamp(value["valid_from_utc"], f"{label}.valid_from_utc")
    _utc_timestamp(value["expires_at_utc"], f"{label}.expires_at_utc")
    start = datetime.fromisoformat(str(value["valid_from_utc"]).replace("Z", "+00:00"))
    end = datetime.fromisoformat(str(value["expires_at_utc"]).replace("Z", "+00:00"))
    if end <= start:
        raise ProviderEvidenceError(f"{label}.expires_at_utc must be after valid_from_utc")
    if value["semantics"] != "local-profile-administrative-window":
        raise ProviderEvidenceError(f"{label}.semantics must describe local profile validity")
    return dict(value)


def validate_operator_risk_provider_boundary(
    *,
    provider_evidence_status: object,
    claim: object,
    collection_method: object,
) -> dict[str, str]:
    """Close the e4 risk claim without asserting provider freshness or identity."""

    expected = {
        "provider_evidence_status": OPERATOR_RISK_PROVIDER_EVIDENCE_STATUS,
        "claim": OPERATOR_RISK_ACCEPTANCE_CLAIM,
        "collection_method": OPERATOR_RISK_COLLECTION_METHOD,
    }
    supplied = {
        "provider_evidence_status": provider_evidence_status,
        "claim": claim,
        "collection_method": collection_method,
    }
    if any(
        type(supplied[field]) is not str or supplied[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise ProviderEvidenceError("operator risk provider boundary is invalid")
    return expected


def validate_retained_nonsecret_acquisition_artifact_digest(value: object) -> str:
    """Accept only the digest binding, never raw acquisition or credential bytes."""

    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise ProviderEvidenceError(
            "retained non-secret acquisition artifact must be bound by sha256 digest"
        )
    return value


__all__ = [
    "CATALOG_OPERATOR_OBSERVED_SOURCE",
    "CATALOG_UNAVAILABLE_SOURCE",
    "OPERATOR_RISK_ACCEPTANCE_CLAIM",
    "OPERATOR_RISK_COLLECTION_METHOD",
    "OPERATOR_RISK_PROVIDER_EVIDENCE_STATUS",
    "PROVIDER_EPOCH_UNAVAILABLE_SOURCE",
    "ProviderEvidenceError",
    "validate_endpoint_identifier",
    "validate_operator_risk_provider_boundary",
    "validate_profile_validity",
    "validate_provider_observation",
    "validate_retained_nonsecret_acquisition_artifact_digest",
]
