"""Closed Auth/Host/SNI route contract for the Stage D e3 generation."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping

from .auth_metadata import (
    AUTH_CONTRACT_ID,
    AUTH_METADATA_RECORD_TYPE,
    AuthMetadataError,
    auth_metadata_digest,
)


AUTH_ROUTE_RECORD_TYPE = "stage_d_auth_egress_route_contract_v1"
AUTH_ROUTE_CONTRACT_ID = "stage-d-chatgpt-route-v1"
AUTH_ROUTE_EXPERIMENT_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"

_ERROR_MESSAGE = "Stage D auth route contract is invalid"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_FIELDS = frozenset(
    {
        "record_type",
        "contract_id",
        "experiment_generation",
        "provider_id",
        "endpoint_contract_digest",
        "auth_mode",
        "auth_metadata_digest",
        "provider_home_digest",
        "connect_host",
        "connect_port",
        "sni_host",
        "path_observation",
        "path_enforced",
        "credential_material",
        "self_digest",
    }
)
_AUTH_METADATA_FIELDS = frozenset(
    {"record_type", "auth_contract_id", "auth_mode", "auth_metadata_digest"}
)
_FIXED_VALUES: dict[str, object] = {
    "record_type": AUTH_ROUTE_RECORD_TYPE,
    "contract_id": AUTH_ROUTE_CONTRACT_ID,
    "experiment_generation": AUTH_ROUTE_EXPERIMENT_GENERATION,
    "provider_id": "openai",
    "auth_mode": "chatgpt",
    "connect_host": "chatgpt.com",
    "connect_port": 443,
    "sni_host": "chatgpt.com",
    "path_observation": "/backend-api",
    "path_enforced": False,
    "credential_material": "excluded",
}


class AuthRouteError(ValueError):
    """The e3 Auth Route is malformed or does not match its fixed bindings."""


class _InvalidAuthRoute(Exception):
    """Internal validation sentinel."""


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
        raise AuthRouteError(_ERROR_MESSAGE) from None


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def auth_route_contract_digest(value: Mapping[str, object]) -> str:
    """Digest a route after removing any producer-supplied self digest."""

    try:
        if not isinstance(value, Mapping):
            raise _InvalidAuthRoute
        body = dict(value)
        body.pop("self_digest", None)
        return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()
    except (AuthRouteError, _InvalidAuthRoute, TypeError, ValueError):
        raise AuthRouteError(_ERROR_MESSAGE) from None


def _validated_auth_metadata(value: Mapping[str, object]) -> dict[str, object]:
    if not isinstance(value, Mapping) or set(value) != _AUTH_METADATA_FIELDS:
        raise _InvalidAuthRoute
    result = dict(value)
    expected = {
        "record_type": AUTH_METADATA_RECORD_TYPE,
        "auth_contract_id": AUTH_CONTRACT_ID,
        "auth_mode": "chatgpt",
    }
    for field, expected_value in expected.items():
        if type(result[field]) is not str or result[field] != expected_value:
            raise _InvalidAuthRoute
    supplied_digest = result["auth_metadata_digest"]
    if not _is_digest(supplied_digest):
        raise _InvalidAuthRoute
    if supplied_digest != auth_metadata_digest(result):
        raise _InvalidAuthRoute
    return result


def validate_auth_route_contract(
    value: Mapping[str, object],
) -> dict[str, object]:
    """Validate the closed e3 route schema and return an ordinary copy."""

    try:
        if not isinstance(value, Mapping) or set(value) != _FIELDS:
            raise _InvalidAuthRoute
        result = dict(value)
        for field, expected_value in _FIXED_VALUES.items():
            if (
                type(result[field]) is not type(expected_value)
                or result[field] != expected_value
            ):
                raise _InvalidAuthRoute
        for field in (
            "endpoint_contract_digest",
            "auth_metadata_digest",
            "provider_home_digest",
            "self_digest",
        ):
            if not _is_digest(result[field]):
                raise _InvalidAuthRoute
        if result["self_digest"] != auth_route_contract_digest(result):
            raise _InvalidAuthRoute
        return result
    except (
        AuthRouteError,
        KeyError,
        RecursionError,
        TypeError,
        UnicodeError,
        ValueError,
        _InvalidAuthRoute,
    ):
        raise AuthRouteError(_ERROR_MESSAGE) from None


def build_auth_route_contract(
    *,
    provider_id: str,
    endpoint_contract_digest: str,
    auth_metadata: Mapping[str, object],
    provider_home_digest: str,
) -> dict[str, object]:
    """Build the one exact e3 route from explicit identity bindings."""

    try:
        metadata = _validated_auth_metadata(auth_metadata)
        body: dict[str, object] = {
            **_FIXED_VALUES,
            "provider_id": provider_id,
            "endpoint_contract_digest": endpoint_contract_digest,
            "auth_mode": metadata["auth_mode"],
            "auth_metadata_digest": metadata["auth_metadata_digest"],
            "provider_home_digest": provider_home_digest,
        }
        body["self_digest"] = auth_route_contract_digest(body)
        return validate_auth_route_contract(body)
    except (
        AuthMetadataError,
        AuthRouteError,
        KeyError,
        RecursionError,
        TypeError,
        UnicodeError,
        ValueError,
        _InvalidAuthRoute,
    ):
        raise AuthRouteError(_ERROR_MESSAGE) from None


__all__ = [
    "AUTH_ROUTE_CONTRACT_ID",
    "AUTH_ROUTE_EXPERIMENT_GENERATION",
    "AUTH_ROUTE_RECORD_TYPE",
    "AuthRouteError",
    "auth_route_contract_digest",
    "build_auth_route_contract",
    "validate_auth_route_contract",
]
