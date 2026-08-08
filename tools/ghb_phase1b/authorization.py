"""Validation for the explicit Stage D live-run authorization packet."""

from __future__ import annotations

import re
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping

from .auth_metadata import AUTH_CONTRACT_ID, AUTH_METADATA_RECORD_TYPE
from .auth_route import AuthRouteError, build_auth_route_contract
from .codex_bridge import (
    BRIDGE_MODEL,
    BRIDGE_REASONING_EFFORT,
    BridgeError,
    validate_live_bridge_argv,
)
from .generation_contract import (
    LIVE_SOL_HIGH_GENERATION,
    SOL_HIGH_MODEL,
    SOL_HIGH_REASONING_EFFORT,
    validate_live_generation_name,
)
from .external_execution_lock import assert_generation_execution_allowed
from .provider_evidence import (
    ProviderEvidenceError,
    validate_endpoint_identifier,
    validate_provider_observation,
)


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")
_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})
_MODEL_DIGEST_KINDS = frozenset({"immutable-artifact", "route-contract"})
_EXACT_PACKET_STRING_FIELDS = (
    "suite_generation",
    "experiment_generation",
    "authorization_scope_digest",
    "endpoint_digest",
    "codex_home_digest",
    "auth_mode",
    "auth_metadata_digest",
    "provider_home_digest",
    "auth_route_contract_digest",
)
_FIELDS = frozenset(
    {
        "record_type",
        "suite_generation",
        "experiment_generation",
        "approved_executable",
        "outer_executable_digest",
        "approved_argv",
        "requested_model",
        "accepted_model",
        "reasoning_effort",
        "endpoint",
        "provider_observation",
        "model_digest",
        "model_digest_kind",
        "endpoint_digest",
        "configuration_digest",
        "resource_contract_digest",
        "codex_binary_digest",
        "codex_home_digest",
        "auth_mode",
        "auth_metadata_digest",
        "provider_home_digest",
        "auth_route_contract_digest",
        "stage_d_source_digest",
        "stage_d_prelive_review_digest",
        "authority_deployment_contract_digest",
        "authority_deployment_evidence_digest",
        "token_accounting",
        "screen_trial_cap",
        "formal_trial_cap",
        "authorization_id",
        "authorization_phase",
        "authorization_valid_from_utc",
        "authorization_expires_at_utc",
        "authorization_scope_digest",
        "single_use_nonce",
        "replay_registry_path",
        "predecessor_receipt_digest",
        "predecessor_review_digest",
        "user_authorized",
    }
)


class AuthorizationError(ValueError):
    """An explicit Stage D live-run packet is absent or unsafe."""


def route_contract_digest(
    *,
    provider_id: str,
    endpoint: str,
    model: str,
    reasoning_effort: str,
    provider_observation: Mapping[str, object],
) -> str:
    """Digest the exact route contract when no provider model artifact exists.

    This is deliberately not a model binary digest. It binds the observed
    provider route, model identifier and effort for a single Canary only.
    Screen/Formal require an immutable-artifact model binding.
    """

    body = {
        "record_type": "stage_d_model_route_contract_v1",
        "provider_id": provider_id,
        "endpoint": endpoint,
        "model": model,
        "reasoning_effort": reasoning_effort,
        "provider_observation": provider_observation,
        "artifact_status": "provider-immutable-artifact-unavailable",
    }
    payload = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


_SCOPE_FIELDS = (
    "suite_generation",
    "experiment_generation",
    "approved_executable",
    "outer_executable_digest",
    "approved_argv",
    "requested_model",
    "accepted_model",
    "reasoning_effort",
    "endpoint",
    "provider_observation",
    "model_digest",
    "model_digest_kind",
    "endpoint_digest",
    "configuration_digest",
    "resource_contract_digest",
    "codex_binary_digest",
    "codex_home_digest",
    "auth_mode",
    "auth_metadata_digest",
    "provider_home_digest",
    "auth_route_contract_digest",
    "stage_d_source_digest",
    "stage_d_prelive_review_digest",
    "authority_deployment_contract_digest",
    "authority_deployment_evidence_digest",
    "authorization_phase",
    "authorization_valid_from_utc",
    "authorization_expires_at_utc",
    "single_use_nonce",
    "replay_registry_path",
    "predecessor_receipt_digest",
    "predecessor_review_digest",
    "screen_trial_cap",
    "formal_trial_cap",
    "authorization_id",
    "token_accounting",
    "user_authorized",
)


def authorization_scope_digest(value: Mapping[str, object]) -> str:
    """Compute the canonical digest of the exact phase-scoped authorization."""

    body = {field: value.get(field) for field in _SCOPE_FIELDS}
    try:
        payload = json.dumps(
            body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise AuthorizationError("authorization scope is not canonical JSON") from error
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _normalized_packet(value: Mapping[str, object]) -> dict[str, object]:
    """Copy validated packet containers and scalars to exact JSON built-ins."""

    try:
        result = json.loads(
            json.dumps(
                dict(value),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        )
    except (RecursionError, TypeError, UnicodeError, ValueError):
        raise AuthorizationError("authorization packet is not canonical JSON") from None
    if type(result) is not dict:
        raise AuthorizationError("authorization packet is not canonical JSON")
    return result


def _validate_authorization_window(value: Mapping[str, object], phase: str) -> None:
    start_text = value["authorization_valid_from_utc"]
    end_text = value["authorization_expires_at_utc"]
    timestamp = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
    if (
        not isinstance(start_text, str)
        or not isinstance(end_text, str)
        or timestamp.fullmatch(start_text) is None
        or timestamp.fullmatch(end_text) is None
    ):
        raise AuthorizationError("authorization validity window must use RFC3339 UTC timestamps")
    try:
        start = datetime.fromisoformat(start_text.replace("Z", "+00:00"))
        end = datetime.fromisoformat(end_text.replace("Z", "+00:00"))
    except ValueError as error:
        raise AuthorizationError("authorization validity window is invalid") from error
    if start.tzinfo != timezone.utc or end.tzinfo != timezone.utc or end <= start:
        raise AuthorizationError("authorization validity window must be an increasing UTC interval")
    if end - start > timedelta(hours=24):
        raise AuthorizationError("authorization window cannot exceed 24 hours")
    now = datetime.now(timezone.utc)
    if now < start:
        raise AuthorizationError("authorization window is not active yet")
    if now >= end:
        raise AuthorizationError("authorization window has expired")


def validate_authorization_packet(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise AuthorizationError("authorization packet must be an object")
    if set(value) != _FIELDS:
        raise AuthorizationError("authorization packet fields are not closed")
    for field in _EXACT_PACKET_STRING_FIELDS:
        if type(value[field]) is not str:
            raise AuthorizationError(f"authorization.{field} must be a string")
    raw_argv = value["approved_argv"]
    if (
        type(raw_argv) is not list
        or not raw_argv
        or any(type(item) is not str or not item for item in raw_argv)
    ):
        raise AuthorizationError("approved_argv must be a non-empty string list")
    value = _normalized_packet(value)
    if value["record_type"] != "stage_d_live_authorization":
        raise AuthorizationError("authorization packet type is invalid")
    if value["suite_generation"] != "ghb-calibration-v2-g10":
        raise AuthorizationError("authorization packet generation is invalid")
    try:
        validate_live_generation_name(value["experiment_generation"])
    except (TypeError, ValueError) as error:
        raise AuthorizationError(str(error)) from error
    if value["experiment_generation"] != LIVE_SOL_HIGH_GENERATION:
        raise AuthorizationError("authorization packet must target the current live Sol/high generation")
    executable = value["approved_executable"]
    if not isinstance(executable, str) or not Path(executable).is_absolute():
        raise AuthorizationError("approved executable must be an absolute path")
    outer_digest = value["outer_executable_digest"]
    if not isinstance(outer_digest, str) or _DIGEST.fullmatch(outer_digest) is None:
        raise AuthorizationError("outer_executable_digest must be a sha256 digest")
    argv = value["approved_argv"]
    if argv[0] != executable:
        raise AuthorizationError("approved_argv must start with approved executable")
    for field in (
        "requested_model",
        "accepted_model",
        "reasoning_effort",
        "endpoint",
        "authorization_id",
    ):
        if not isinstance(value[field], str) or not value[field]:
            raise AuthorizationError(f"{field} is required")
    try:
        validate_endpoint_identifier(value["endpoint"], "authorization.endpoint")
    except ProviderEvidenceError as error:
        raise AuthorizationError(str(error)) from error
    if _GENERATION.fullmatch(value["experiment_generation"]) is None:
        raise AuthorizationError("experiment_generation is invalid")
    if (
        _MODEL.fullmatch(value["requested_model"]) is None
        or _MODEL.fullmatch(value["accepted_model"]) is None
        or "latest" in value["requested_model"].lower()
        or "latest" in value["accepted_model"].lower()
        or value["requested_model"] != value["accepted_model"]
        or value["requested_model"] != SOL_HIGH_MODEL
    ):
        raise AuthorizationError("model route is not an exact non-floating binding")
    if value["reasoning_effort"] not in _EFFORTS:
        raise AuthorizationError("reasoning effort is invalid")
    if value["reasoning_effort"] != SOL_HIGH_REASONING_EFFORT:
        raise AuthorizationError("authorization packet must target the active high reasoning route")
    for field in (
        "model_digest",
        "endpoint_digest",
        "configuration_digest",
        "resource_contract_digest",
        "codex_binary_digest",
        "codex_home_digest",
        "auth_metadata_digest",
        "provider_home_digest",
        "auth_route_contract_digest",
        "stage_d_source_digest",
        "stage_d_prelive_review_digest",
        "authority_deployment_contract_digest",
        "authority_deployment_evidence_digest",
    ):
        if not isinstance(value[field], str) or _DIGEST.fullmatch(value[field]) is None:
            raise AuthorizationError(f"{field} must be a sha256 digest")
    phase = value["authorization_phase"]
    if phase not in {"canary", "screen", "formal"}:
        raise AuthorizationError("authorization_phase is invalid")
    model_digest_kind = value["model_digest_kind"]
    if model_digest_kind not in _MODEL_DIGEST_KINDS:
        raise AuthorizationError("model_digest_kind is invalid")
    if model_digest_kind == "route-contract":
        if phase != "canary":
            raise AuthorizationError(
                "route-contract model binding is restricted to the one-time Canary"
            )
        expected_route_digest = route_contract_digest(
            provider_id="openai",
            endpoint=value["endpoint"],
            model=value["accepted_model"],
            reasoning_effort=value["reasoning_effort"],
            provider_observation=value["provider_observation"],
        )
        if value["model_digest"] != expected_route_digest:
            raise AuthorizationError("route-contract model digest does not match its contract")
    if (
        not isinstance(value["authorization_scope_digest"], str)
        or _DIGEST.fullmatch(value["authorization_scope_digest"]) is None
    ):
        raise AuthorizationError("authorization_scope_digest must be a sha256 digest")
    try:
        provider_observation = validate_provider_observation(
            value["provider_observation"],
            "authorization.provider_observation",
        )
    except ProviderEvidenceError as error:
        raise AuthorizationError(str(error)) from error
    if value["provider_home_digest"] != value["codex_home_digest"]:
        raise AuthorizationError("provider_home_digest must equal codex_home_digest")
    try:
        auth_route = build_auth_route_contract(
            provider_id="openai",
            endpoint_contract_digest=value["endpoint_digest"],
            auth_metadata={
                "record_type": AUTH_METADATA_RECORD_TYPE,
                "auth_contract_id": AUTH_CONTRACT_ID,
                "auth_mode": value["auth_mode"],
                "auth_metadata_digest": value["auth_metadata_digest"],
            },
            provider_home_digest=value["provider_home_digest"],
        )
    except AuthRouteError as error:
        raise AuthorizationError("authorization auth route bindings are invalid") from error
    if auth_route["experiment_generation"] != value["experiment_generation"]:
        raise AuthorizationError("authorization generation drifted from auth route")
    if auth_route["self_digest"] != value["auth_route_contract_digest"]:
        raise AuthorizationError("authorization auth route contract digest drifted")
    _validate_authorization_window(value, phase)
    if phase != "canary":
        raise AuthorizationError(
            "Screen/Formal authorization is blocked until independently verified provider drift evidence is implemented"
        )
    nonce = value["single_use_nonce"]
    if not isinstance(nonce, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{16,256}", nonce):
        raise AuthorizationError("single_use_nonce is invalid")
    registry_path = value["replay_registry_path"]
    if (
        not isinstance(registry_path, str)
        or not Path(registry_path).is_absolute()
        or "\x00" in registry_path
        or Path(registry_path).is_symlink()
    ):
        raise AuthorizationError("replay_registry_path must be an absolute non-symlink path")
    for field in ("predecessor_receipt_digest", "predecessor_review_digest"):
        predecessor = value[field]
        if predecessor is not None and (
            not isinstance(predecessor, str) or _DIGEST.fullmatch(predecessor) is None
        ):
            raise AuthorizationError(f"{field} must be null or a sha256 digest")
    if phase == "canary" and (
        value["predecessor_receipt_digest"] is not None
        or value["predecessor_review_digest"] is not None
    ):
        raise AuthorizationError("Canary authorization cannot have predecessor evidence")
    if phase == "screen" and (
        value["predecessor_receipt_digest"] is None
        or value["predecessor_review_digest"] is not None
    ):
        raise AuthorizationError("Screen authorization must bind one Canary receipt")
    if phase == "formal" and (
        value["predecessor_receipt_digest"] is None
        or value["predecessor_review_digest"] is None
    ):
        raise AuthorizationError("Formal authorization must bind Screen and independent review evidence")
    if value["authorization_scope_digest"] != authorization_scope_digest(value):
        raise AuthorizationError("authorization scope digest drifted")
    if value["token_accounting"] not in {"measured", "unavailable"}:
        raise AuthorizationError("token_accounting must be measured or unavailable")
    bridge_entrypoint = Path(argv[1]) if len(argv) > 1 else Path(".")
    if (
        not bridge_entrypoint.is_absolute()
        or ".." in bridge_entrypoint.parts
        or not bridge_entrypoint.as_posix().endswith(
            "/tools/ghb_phase1b/codex_bridge.py"
        )
    ):
        raise AuthorizationError("approved_argv bridge entrypoint is not structurally bound")
    try:
        bridge_runtime = validate_live_bridge_argv(
            argv,
            approved_executable=executable,
            expected_entrypoint=bridge_entrypoint,
        )
    except BridgeError as error:
        raise AuthorizationError("approved_argv Auth Route is invalid") from error
    if bridge_runtime.model != value["accepted_model"]:
        raise AuthorizationError("approved_argv model does not match packet")
    if bridge_runtime.reasoning_effort != value["reasoning_effort"]:
        raise AuthorizationError("approved_argv reasoning effort does not match packet")
    if bridge_runtime.codex_binary_digest != value["codex_binary_digest"]:
        raise AuthorizationError("approved_argv Codex binary digest does not match packet")
    if bridge_runtime.codex_home_digest != value["provider_home_digest"]:
        raise AuthorizationError("approved_argv Provider Home digest does not match auth route")
    argv_route = {
        "experiment_generation": bridge_runtime.experiment_generation,
        "provider_id": bridge_runtime.provider_id,
        "endpoint_contract_digest": bridge_runtime.endpoint_contract_digest,
        "auth_mode": bridge_runtime.auth_mode,
        "auth_metadata_digest": bridge_runtime.auth_metadata_digest,
        "provider_home_digest": bridge_runtime.provider_home_digest,
        "connect_host": bridge_runtime.connect_host,
        "connect_port": bridge_runtime.connect_port,
        "sni_host": bridge_runtime.sni_host,
        "path_observation": bridge_runtime.path_observation,
        "path_enforced": bridge_runtime.path_enforced,
        "credential_material": bridge_runtime.credential_material,
        "self_digest": bridge_runtime.auth_route_contract_digest,
    }
    if any(argv_route[field] != auth_route[field] for field in argv_route):
        raise AuthorizationError("approved_argv Auth Route does not match authorization")
    if value["screen_trial_cap"] != 40 or value["formal_trial_cap"] != 120:
        raise AuthorizationError("Stage D trial caps drifted")
    if value["user_authorized"] is not True:
        raise AuthorizationError("live model execution requires explicit user authorization")
    return value


def issue_authorization_packet(value: Mapping[str, object]) -> dict[str, object]:
    """Capability-bearing issuance seam; pure packet validation remains unlocked."""

    generation = value.get("experiment_generation") if isinstance(value, Mapping) else None
    assert_generation_execution_allowed(generation)  # type: ignore[arg-type]
    return validate_authorization_packet(value)


__all__ = [
    "AuthorizationError",
    "authorization_scope_digest",
    "issue_authorization_packet",
    "route_contract_digest",
    "validate_authorization_packet",
]
