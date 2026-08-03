"""Validation for the explicit Stage D live-run authorization packet."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "approved_executable",
        "approved_argv",
        "requested_model",
        "accepted_model",
        "endpoint",
        "provider_epoch",
        "model_digest",
        "endpoint_digest",
        "configuration_digest",
        "resource_contract_digest",
        "token_accounting",
        "screen_trial_cap",
        "formal_trial_cap",
        "authorization_id",
        "user_authorized",
    }
)


class AuthorizationError(ValueError):
    """An explicit Stage D live-run packet is absent or unsafe."""


def validate_authorization_packet(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise AuthorizationError("authorization packet must be an object")
    if set(value) != _FIELDS:
        raise AuthorizationError("authorization packet fields are not closed")
    if value["record_type"] != "stage_d_live_authorization":
        raise AuthorizationError("authorization packet type is invalid")
    if value["suite_generation"] != "ghb-calibration-v2-g10":
        raise AuthorizationError("authorization packet generation is invalid")
    executable = value["approved_executable"]
    if not isinstance(executable, str) or not Path(executable).is_absolute():
        raise AuthorizationError("approved executable must be an absolute path")
    argv = value["approved_argv"]
    if (
        not isinstance(argv, list)
        or not argv
        or any(type(item) is not str or not item for item in argv)
    ):
        raise AuthorizationError("approved_argv must be a non-empty string list")
    if argv[0] != executable:
        raise AuthorizationError("approved_argv must start with approved executable")
    for field in (
        "requested_model",
        "accepted_model",
        "endpoint",
        "provider_epoch",
        "authorization_id",
    ):
        if not isinstance(value[field], str) or not value[field]:
            raise AuthorizationError(f"{field} is required")
    for field in (
        "model_digest",
        "endpoint_digest",
        "configuration_digest",
        "resource_contract_digest",
    ):
        if not isinstance(value[field], str) or _DIGEST.fullmatch(value[field]) is None:
            raise AuthorizationError(f"{field} must be a sha256 digest")
    if value["token_accounting"] not in {"measured", "unavailable"}:
        raise AuthorizationError("token_accounting must be measured or unavailable")
    if value["screen_trial_cap"] != 40 or value["formal_trial_cap"] != 120:
        raise AuthorizationError("Stage D trial caps drifted")
    if value["user_authorized"] is not True:
        raise AuthorizationError("live model execution requires explicit user authorization")
    return dict(value)


__all__ = ["AuthorizationError", "validate_authorization_packet"]

