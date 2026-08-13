"""Validation for the explicit Stage D live-run authorization packet."""

from __future__ import annotations

import re
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping

from .auth_metadata import AUTH_CONTRACT_ID, AUTH_METADATA_RECORD_TYPE
from .auth_route import AuthRouteError, build_historical_e3_auth_route_contract_v1
from .codex_bridge import (
    BRIDGE_MODEL,
    BRIDGE_REASONING_EFFORT,
    BridgeError,
    validate_live_bridge_argv,
)
from .generation_contract import (
    E3_SOL_HIGH_GENERATION,
    SOL_HIGH_MODEL,
    SOL_HIGH_REASONING_EFFORT,
    validate_generation_name,
)
from .authority_deployment import (
    AuthorityDeploymentError,
    E4PhasePermit,
    _TestCompletionAuthority,
    _issue_e4_phase_permit_for_test,
    _validate_task12_release_inputs,
    _verify_current_e4_external_execution_anchor_for_test,
    _verify_e4_phase_permit_for_test,
    issue_e4_phase_permit,
    verify_current_e4_external_execution_anchor,
    verify_e4_phase_permit,
)
from .generation_termination import (
    GenerationTerminationError,
    _configured_e4_fixed_root_for_test,
    configured_e4_fixed_root,
)
from .external_execution_lock import (
    assert_generation_execution_allowed,
    callback_free_generation,
)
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


def validate_historical_e3_authorization_packet_v1(value: object) -> dict[str, object]:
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
        validate_generation_name(value["experiment_generation"])
    except (TypeError, ValueError) as error:
        raise AuthorizationError(str(error)) from error
    if value["experiment_generation"] != E3_SOL_HIGH_GENERATION:
        raise AuthorizationError("authorization packet must target historical e3 Sol/high")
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
        auth_route = build_historical_e3_auth_route_contract_v1(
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

    assert_generation_execution_allowed(callback_free_generation(value))  # type: ignore[arg-type]
    return validate_historical_e3_authorization_packet_v1(value)


_DORMANT_E4_PACKET_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "suite_generation",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "authorization_phase",
        "authorization_id",
        "authorization_scope_digest",
        "model_digest",
        "model_digest_kind",
        "manifest_digest",
        "nonce_domain",
        "single_use_nonce_digest",
        "replay_registry_digest",
        "call_cap",
        "predecessor_receipt_digest",
        "predecessor_review_digest",
        "operator_risk_acceptance_digest",
        "operator_risk_review_digest",
        "schedule_digest",
        "decision_contracts_digest",
        "ledger_header_digest",
        "packet_status",
        "execution_locked",
        "self_digest",
    }
)
_DORMANT_E4_CONTEXT_FIELDS = frozenset(
    {
        "manifest",
        "route_contract",
        "ledger_header",
        "predecessor",
        "predecessor_review_digest",
        "operator_risk_acceptance",
        "operator_risk_review",
        "schedule",
        "replay_registry",
    }
)
_DORMANT_E4_RISK_REVIEW_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "authorization_phase",
        "reviewed_risk_subject_digest",
        "collector_identity_digest",
        "operator_identity_digest",
        "reviewer_identity_digest",
        "review_verdict",
        "independence",
        "self_digest",
    }
)
_DORMANT_E4_LEDGER_HEADER_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "authorization_phase",
        "schedule_slots",
        "schedule_digest",
        "phase_model_call_cap",
        "generation_model_call_cap",
        "generation_call_count_before_phase",
        "attempt_record_cap",
        "per_slot_replacement_cap",
        "dormant_only",
        "self_digest",
    }
)
_DORMANT_E4_REPLAY_ENTRY_FIELDS = frozenset(
    {"authorization_phase", "single_use_nonce_digest"}
)
_DORMANT_E4_FORMAL_PREDECESSOR_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "screen_report_digest",
        "screen_review_digest",
        "review_verdict",
    }
)
_DORMANT_E4_PACKET_ERROR = "dormant e4 phase packet is invalid"
_DORMANT_E4_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


class _InvalidDormantE4Packet(Exception):
    pass


class _DuplicateDormantE4PacketKey(Exception):
    pass


def _dormant_e4_exact_json_snapshot(value: object) -> object:
    """Copy exact JSON built-ins without invoking caller-defined behavior."""

    if type(value) is dict:
        snapshot: dict[str, object] = {}
        for key, child in dict.items(value):
            if type(key) is not str:
                raise _InvalidDormantE4Packet
            snapshot[key] = _dormant_e4_exact_json_snapshot(child)
        return snapshot
    if type(value) is list:
        return [
            _dormant_e4_exact_json_snapshot(child)
            for child in list.__iter__(value)
        ]
    if value is None or type(value) in {str, int, bool}:
        return value
    raise _InvalidDormantE4Packet


def _dormant_e4_exact_json_equal(left: object, right: object) -> bool:
    """Compare sanitized JSON recursively without bool/int coercion."""

    if type(left) is not type(right):
        return False
    if type(left) is dict:
        if set(left) != set(right):
            return False
        return all(
            _dormant_e4_exact_json_equal(left[key], right[key]) for key in left
        )
    if type(left) is list:
        if len(left) != len(right):
            return False
        return all(
            _dormant_e4_exact_json_equal(left_item, right_item)
            for left_item, right_item in zip(left, right, strict=True)
        )
    return left == right


def _dormant_e4_canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (RecursionError, TypeError, UnicodeError, ValueError):
        raise AuthorizationError(_DORMANT_E4_PACKET_ERROR) from None


def _dormant_e4_digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_dormant_e4_canonical(value)).hexdigest()


def dormant_e4_authorization_scope_digest(value: object) -> str:
    """Digest all packet authority fields except the digest envelopes."""

    try:
        snapshot = _dormant_e4_exact_json_snapshot(value)
        if type(snapshot) is not dict:
            raise _InvalidDormantE4Packet
        body = snapshot.copy()
        body.pop("authorization_scope_digest", None)
        body.pop("self_digest", None)
        return _dormant_e4_digest(body)
    except AuthorizationError:
        raise
    except Exception:
        raise AuthorizationError(_DORMANT_E4_PACKET_ERROR) from None


def dormant_e4_packet_self_digest(value: object) -> str:
    """Digest one inert e4 packet; this does not issue a capability."""

    try:
        snapshot = _dormant_e4_exact_json_snapshot(value)
        if type(snapshot) is not dict or "self_digest" not in snapshot:
            raise _InvalidDormantE4Packet
        body = snapshot.copy()
        body.pop("self_digest")
        return _dormant_e4_digest(body)
    except AuthorizationError:
        raise
    except Exception:
        raise AuthorizationError(_DORMANT_E4_PACKET_ERROR) from None


def _validate_dormant_e4_ledger_header(
    value: object,
    *,
    phase: str,
    schedule: dict[str, object] | None,
) -> dict[str, object]:
    if type(value) is not dict or set(value) != _DORMANT_E4_LEDGER_HEADER_FIELDS:
        raise _InvalidDormantE4Packet
    header = value
    if phase == "canary":
        expected_slots = [f"{_DORMANT_E4_GENERATION}/canary/1"]
        expected_schedule_digest = _dormant_e4_digest(
            {
                "authorization_phase": "canary",
                "schedule_slots": expected_slots,
            }
        )
        fixed = (1, 0, 1, 0)
    else:
        if type(schedule) is not dict:
            raise _InvalidDormantE4Packet
        expected_slots = [slot["slot_id"] for slot in schedule["slots"]]
        expected_schedule_digest = schedule["schedule_digest"]
        fixed = (40, 1, 80, 1)
    phase_cap, prior_count, attempt_cap, replacement_cap = fixed
    expected: dict[str, object] = {
        "record_type": "stage_d_generation_phase_execution_ledger_header_v1",
        "schema_version": 1,
        "experiment_generation": _DORMANT_E4_GENERATION,
        "authorization_phase": phase,
        "phase_model_call_cap": phase_cap,
        "generation_model_call_cap": 41,
        "generation_call_count_before_phase": prior_count,
        "attempt_record_cap": attempt_cap,
        "per_slot_replacement_cap": replacement_cap,
        "dormant_only": True,
    }
    if any(
        type(header[field]) is not type(expected_value)
        or header[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise _InvalidDormantE4Packet
    if (
        not _dormant_e4_exact_json_equal(header["schedule_slots"], expected_slots)
        or type(header["schedule_digest"]) is not str
        or _DIGEST.fullmatch(header["schedule_digest"]) is None
        or header["schedule_digest"] != expected_schedule_digest
        or type(header["self_digest"]) is not str
        or _DIGEST.fullmatch(header["self_digest"]) is None
    ):
        raise _InvalidDormantE4Packet
    body = header.copy()
    supplied = body.pop("self_digest")
    if supplied != _dormant_e4_digest(body):
        raise _InvalidDormantE4Packet
    return header


def _validate_dormant_e4_risk_review(
    value: object,
    *,
    risk: dict[str, object],
    phase: str,
) -> dict[str, object]:
    if type(value) is not dict or set(value) != _DORMANT_E4_RISK_REVIEW_FIELDS:
        raise _InvalidDormantE4Packet
    review = value
    expected: dict[str, object] = {
        "record_type": "stage_d_operator_risk_review_v1",
        "schema_version": 1,
        "experiment_generation": _DORMANT_E4_GENERATION,
        "authorization_phase": phase,
        "collector_identity_digest": risk["collector_identity_digest"],
        "operator_identity_digest": risk["operator_identity_digest"],
        "reviewer_identity_digest": risk["reviewer_identity_digest"],
        "review_verdict": "accept-risk",
        "independence": True,
    }
    if any(
        type(review[field]) is not type(expected_value)
        or review[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise _InvalidDormantE4Packet
    risk_subject = {
        key: item
        for key, item in risk.items()
        if key
        not in {"review_record_digest", "predecessor_review_digest", "self_digest"}
    }
    if (
        type(review["reviewed_risk_subject_digest"]) is not str
        or review["reviewed_risk_subject_digest"] != _dormant_e4_digest(risk_subject)
        or type(review["self_digest"]) is not str
        or _DIGEST.fullmatch(review["self_digest"]) is None
    ):
        raise _InvalidDormantE4Packet
    body = review.copy()
    supplied = body.pop("self_digest")
    if supplied != _dormant_e4_digest(body):
        raise _InvalidDormantE4Packet
    return review


def _validate_dormant_e4_replay_registry(
    value: object, *, nonce_digest: str
) -> list[dict[str, object]]:
    if type(value) is not list:
        raise _InvalidDormantE4Packet
    entries: list[dict[str, object]] = []
    for entry in value:
        if type(entry) is not dict or set(entry) != _DORMANT_E4_REPLAY_ENTRY_FIELDS:
            raise _InvalidDormantE4Packet
        if (
            type(entry["authorization_phase"]) is not str
            or entry["authorization_phase"] not in {"canary", "screen", "formal"}
            or type(entry["single_use_nonce_digest"]) is not str
            or _DIGEST.fullmatch(entry["single_use_nonce_digest"]) is None
        ):
            raise _InvalidDormantE4Packet
        if entry["single_use_nonce_digest"] == nonce_digest:
            raise _InvalidDormantE4Packet
        entries.append(entry)
    return entries


def validate_dormant_e4_packet(
    value: object,
    *,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Purely validate e4 Canary/Screen/Formal packet bindings.

    The returned record is always execution-locked.  This function does not
    consult or mutate a permit registry, execution ledger, or live boundary.
    """

    try:
        if (
            type(expected_authorization_scope_digest) is not str
            or _DIGEST.fullmatch(expected_authorization_scope_digest) is None
            or type(verification_time_utc) is not datetime
            or verification_time_utc.tzinfo is not timezone.utc
        ):
            raise _InvalidDormantE4Packet
        packet_snapshot = _dormant_e4_exact_json_snapshot(value)
        context_snapshot = _dormant_e4_exact_json_snapshot(validation_context)
        if (
            type(packet_snapshot) is not dict
            or set(packet_snapshot) != _DORMANT_E4_PACKET_FIELDS
            or type(context_snapshot) is not dict
            or set(context_snapshot) != _DORMANT_E4_CONTEXT_FIELDS
        ):
            raise _InvalidDormantE4Packet
        packet = packet_snapshot
        context = context_snapshot
        fixed: dict[str, object] = {
            "record_type": "stage_d_dormant_e4_phase_packet_v1",
            "schema_version": 1,
            "suite_generation": "ghb-calibration-v2-g10",
            "experiment_generation": _DORMANT_E4_GENERATION,
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "packet_status": "dormant-validation-only",
            "execution_locked": True,
        }
        if any(
            type(packet[field]) is not type(expected)
            or packet[field] != expected
            for field, expected in fixed.items()
        ):
            raise _InvalidDormantE4Packet
        phase = packet["authorization_phase"]
        if type(phase) is not str or phase not in {"canary", "screen", "formal"}:
            raise _InvalidDormantE4Packet
        if (
            type(packet["authorization_id"]) is not str
            or not packet["authorization_id"]
            or type(packet["nonce_domain"]) is not str
            or packet["nonce_domain"] != f"stage-d-e4/{phase}"
        ):
            raise _InvalidDormantE4Packet
        for field in (
            "authorization_scope_digest",
            "model_digest",
            "manifest_digest",
            "single_use_nonce_digest",
            "replay_registry_digest",
            "self_digest",
        ):
            if type(packet[field]) is not str or _DIGEST.fullmatch(packet[field]) is None:
                raise _InvalidDormantE4Packet
        for field in (
            "predecessor_receipt_digest",
            "predecessor_review_digest",
            "operator_risk_acceptance_digest",
            "operator_risk_review_digest",
            "schedule_digest",
            "decision_contracts_digest",
            "ledger_header_digest",
        ):
            item = packet[field]
            if item is not None and (
                type(item) is not str or _DIGEST.fullmatch(item) is None
            ):
                raise _InvalidDormantE4Packet
        if (
            packet["authorization_scope_digest"]
            != expected_authorization_scope_digest
            or packet["authorization_scope_digest"]
            != dormant_e4_authorization_scope_digest(packet)
        ):
            raise _InvalidDormantE4Packet
        if packet["self_digest"] != dormant_e4_packet_self_digest(packet):
            raise _InvalidDormantE4Packet

        from .auth_route import validate_dormant_e4_auth_route_contract
        from .manifest import validate_dormant_e4_manifest

        manifest = validate_dormant_e4_manifest(context["manifest"])
        route_contract = validate_dormant_e4_auth_route_contract(
            context["route_contract"]
        )
        if (
            manifest["self_digest"] != packet["manifest_digest"]
            or manifest["authorization_phase"] != phase
            or manifest["experiment_generation"] != packet["experiment_generation"]
            or manifest["model"] != packet["model"]
            or manifest["reasoning_effort"] != packet["reasoning_effort"]
            or manifest["schedule_digest"] != packet["schedule_digest"]
            or manifest["decision_contracts_digest"] != packet["decision_contracts_digest"]
            or manifest["ledger_header_digest"] != packet["ledger_header_digest"]
            or route_contract["experiment_generation"]
            != packet["experiment_generation"]
            or route_contract["endpoint_contract_digest"]
            != manifest["endpoint_contract_digest"]
            or route_contract["provider_home_digest"]
            != manifest["provider_home_digest"]
            or route_contract["self_digest"]
            != manifest["auth_route_contract_digest"]
        ):
            raise _InvalidDormantE4Packet

        replay_registry = _validate_dormant_e4_replay_registry(
            context["replay_registry"],
            nonce_digest=packet["single_use_nonce_digest"],
        )
        if packet["replay_registry_digest"] != _dormant_e4_digest(replay_registry):
            raise _InvalidDormantE4Packet
        schedule: dict[str, object] | None = None
        if phase != "canary":
            from .schedule import validate_candidate_screen_schedule

            schedule = validate_candidate_screen_schedule(context["schedule"])
            decisions_digest = _dormant_e4_digest(
                [slot["decision_contract"] for slot in schedule["slots"]]
            )
            if (
                schedule["generation"] != _DORMANT_E4_GENERATION
                or schedule["schedule_digest"] != packet["schedule_digest"]
                or decisions_digest != packet["decision_contracts_digest"]
            ):
                raise _InvalidDormantE4Packet
        elif context["schedule"] is not None:
            raise _InvalidDormantE4Packet

        if phase == "formal":
            if context["ledger_header"] is not None or packet["ledger_header_digest"] is not None:
                raise _InvalidDormantE4Packet
        else:
            header = _validate_dormant_e4_ledger_header(
                context["ledger_header"], phase=phase, schedule=schedule
            )
            if header["self_digest"] != packet["ledger_header_digest"]:
                raise _InvalidDormantE4Packet

        expected_call_cap = {"canary": 1, "screen": 40, "formal": 0}[phase]
        if type(packet["call_cap"]) is not int or packet["call_cap"] != expected_call_cap:
            raise _InvalidDormantE4Packet
        if phase == "canary":
            if (
                packet["model_digest_kind"] != "route-contract"
                or any(
                    packet[field] is not None
                    for field in (
                        "predecessor_receipt_digest",
                        "predecessor_review_digest",
                        "operator_risk_acceptance_digest",
                        "operator_risk_review_digest",
                        "schedule_digest",
                        "decision_contracts_digest",
                    )
                )
                or context["predecessor"] is not None
                or context["predecessor_review_digest"] is not None
                or context["operator_risk_acceptance"] is not None
                or context["operator_risk_review"] is not None
                or packet["model_digest"] != route_contract["self_digest"]
            ):
                raise _InvalidDormantE4Packet
        else:
            if packet["model_digest_kind"] != "operator-risk-acceptance":
                raise _InvalidDormantE4Packet
            if phase == "screen":
                from .transport_canary import validate_dormant_e4_transport_canary_receipt

                predecessor = validate_dormant_e4_transport_canary_receipt(
                    context["predecessor"]
                )
                if (
                    predecessor["passed"] is not True
                    or predecessor["attempt_count"] != 1
                    or predecessor["model_call_count"] != 1
                    or predecessor["receipt_digest"]
                    != packet["predecessor_receipt_digest"]
                    or predecessor["auth_route_contract_digest"]
                    != manifest["auth_route_contract_digest"]
                    or packet["predecessor_review_digest"] is not None
                    or context["predecessor_review_digest"] is not None
                ):
                    raise _InvalidDormantE4Packet
                risk_predecessor_review = packet["operator_risk_review_digest"]
            else:
                predecessor = context["predecessor"]
                if (
                    type(predecessor) is not dict
                    or set(predecessor) != _DORMANT_E4_FORMAL_PREDECESSOR_FIELDS
                ):
                    raise _InvalidDormantE4Packet
                expected_predecessor: dict[str, object] = {
                    "record_type": "stage_d_screen_report_digest_binding_v1",
                    "schema_version": 1,
                    "experiment_generation": _DORMANT_E4_GENERATION,
                    "screen_report_digest": packet["predecessor_receipt_digest"],
                    "screen_review_digest": packet["predecessor_review_digest"],
                    "review_verdict": "PASS",
                }
                if not _dormant_e4_exact_json_equal(predecessor, expected_predecessor):
                    raise _InvalidDormantE4Packet
                if context["predecessor_review_digest"] != packet["predecessor_review_digest"]:
                    raise _InvalidDormantE4Packet
                risk_predecessor_review = packet["predecessor_review_digest"]

            from .operator_risk_acceptance import verify_operator_risk_acceptance

            risk_review = context["operator_risk_review"]
            if type(risk_review) is not dict:
                raise _InvalidDormantE4Packet
            risk_review_digest = risk_review["self_digest"]
            if (
                type(risk_review_digest) is not str
                or _DIGEST.fullmatch(risk_review_digest) is None
                or risk_review_digest != packet["operator_risk_review_digest"]
            ):
                raise _InvalidDormantE4Packet
            risk_bindings = {
                "source_digest": manifest["source_digest"],
                "runtime_digest": manifest["runtime_digest"],
                "manifest_digest": manifest["self_digest"],
                "endpoint_contract_digest": manifest["endpoint_contract_digest"],
                "configuration_digest": manifest["configuration_digest"],
                "resource_digest": manifest["resource_digest"],
                "provider_home_digest": manifest["provider_home_digest"],
                "auth_route_contract_digest": manifest["auth_route_contract_digest"],
                "network_policy_digest": manifest["network_policy_digest"],
                "egress_guard_digest": manifest["egress_guard_digest"],
                "host_evidence_digest": manifest["host_evidence_digest"],
                "predecessor_receipt_digest": packet["predecessor_receipt_digest"],
                "predecessor_review_digest": risk_predecessor_review,
            }
            risk = verify_operator_risk_acceptance(
                context["operator_risk_acceptance"],
                now_utc=verification_time_utc,
                expected_authorization_phase=phase,
                expected_bindings=risk_bindings,
            )
            if (
                risk["self_digest"] != packet["operator_risk_acceptance_digest"]
                or risk["review_record_digest"] != risk_review_digest
                or packet["model_digest"] != risk["self_digest"]
            ):
                raise _InvalidDormantE4Packet
            validated_risk_review = _validate_dormant_e4_risk_review(
                risk_review,
                risk=risk,
                phase=phase,
            )
            if validated_risk_review["self_digest"] != risk_review_digest:
                raise _InvalidDormantE4Packet
        return packet
    except AuthorizationError:
        raise
    except Exception:
        raise AuthorizationError(_DORMANT_E4_PACKET_ERROR) from None


def dormant_e4_packet_canonical_bytes(
    value: object,
    *,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> bytes:
    """Return canonical bytes only after pure phase validation succeeds."""

    return _dormant_e4_canonical(
        validate_dormant_e4_packet(
            value,
            validation_context=validation_context,
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
    )


def _closed_dormant_e4_packet_object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, item in pairs:
        if type(key) is not str or key in result:
            raise _DuplicateDormantE4PacketKey
        result[key] = item
    return result


def parse_dormant_e4_packet(
    payload: bytes,
    *,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Parse one canonical dormant packet without issuing or consuming it."""

    try:
        if type(payload) is not bytes or not payload or len(payload) > 65536:
            raise _InvalidDormantE4Packet
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_closed_dormant_e4_packet_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                _InvalidDormantE4Packet()
            ),
        )
        snapshot = _dormant_e4_exact_json_snapshot(decoded)
        if type(snapshot) is not dict or _dormant_e4_canonical(snapshot) != payload:
            raise _InvalidDormantE4Packet
        return validate_dormant_e4_packet(
            snapshot,
            validation_context=validation_context,
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
    except AuthorizationError:
        raise
    except Exception:
        raise AuthorizationError(_DORMANT_E4_PACKET_ERROR) from None


def validate_e4_authorization_packet_v2(
    value: object,
    *,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Validate the explicit e4/v2 packet candidate only."""

    return validate_dormant_e4_packet(
        value,
        validation_context=validation_context,
        expected_authorization_scope_digest=expected_authorization_scope_digest,
        verification_time_utc=verification_time_utc,
    )


def parse_e4_authorization_packet_v2(
    payload: bytes,
    *,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Parse canonical bytes for the explicit e4/v2 packet candidate."""

    return parse_dormant_e4_packet(
        payload,
        validation_context=validation_context,
        expected_authorization_scope_digest=expected_authorization_scope_digest,
        verification_time_utc=verification_time_utc,
    )


def validate_e4_first_reservation_permit(value: object) -> object:
    """Admit only the fixed wrapper's sealed permit into the reservation chain."""

    from .authority_deployment import E4PhasePermit

    if type(value) is not E4PhasePermit:
        raise AuthorizationError("e4 first reservation requires an exact sealed phase permit")
    return value


def _e4_first_reservation_issue_core(
    *,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
    fixed_root: Path,
    now_utc: datetime,
    authority: _TestCompletionAuthority | None,
) -> E4PhasePermit:
    packet = validate_dormant_e4_packet(
        authorization_packet,
        validation_context=validation_context,
        expected_authorization_scope_digest=dormant_e4_authorization_scope_digest(
            authorization_packet
        ),
        verification_time_utc=now_utc,
    )
    try:
        if authority is None:
            verification = verify_current_e4_external_execution_anchor(
                fixed_root=fixed_root
            )
        else:
            verification = _verify_current_e4_external_execution_anchor_for_test(
                fixed_root=fixed_root,
                authority=authority,
                allow_test_seam=True,
            )
        release = _validate_task12_release_inputs(fixed_root)
        task12_packet = release["packet"]
        ledger_header = validation_context["ledger_header"]
        if type(task12_packet) is not dict or type(ledger_header) is not dict:
            raise AuthorityDeploymentError("e4 permit fixed bindings are invalid")
        expires = (now_utc + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
        values = {
            "authority_contract_digest": str(task12_packet["authority_contract_digest"]),
            "authority_current_head": str(
                verification["current_external_monotonic_head"]
            ),
            "authorization_phase": str(packet["authorization_phase"]),
            "authorization_record_digest": str(packet["self_digest"]),
            "expires_at_utc": expires,
            "experiment_generation": str(packet["experiment_generation"]),
            "host_binding_digest": str(task12_packet["host_binding_digest"]),
            "ledger_header_digest": str(packet["ledger_header_digest"]),
            "schedule_digest": str(ledger_header["schedule_digest"]),
        }
        if authority is None:
            issued = issue_e4_phase_permit(**values)
            verified = verify_e4_phase_permit(
                canonical_envelope=issued._canonical_envelope_bytes
            )
        else:
            issued = _issue_e4_phase_permit_for_test(
                **values, authority=authority, allow_test_seam=True
            )
            verified = _verify_e4_phase_permit_for_test(
                canonical_envelope=issued._canonical_envelope_bytes,
                authority=authority,
                allow_test_seam=True,
            )
        if (
            type(verified) is not E4PhasePermit
            or verified._permit_digest != issued._permit_digest
        ):
            raise AuthorityDeploymentError("e4 phase permit verification drifted")
        return verified
    except (AuthorityDeploymentError, GenerationTerminationError, KeyError, OSError) as error:
        raise AuthorizationError("e4 current anchor or permit issuance is invalid") from error


def issue_e4_first_reservation_permit(
    *,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
) -> E4PhasePermit:
    """Issue one first-reservation permit only from the current fixed anchor."""

    assert_generation_execution_allowed(
        callback_free_generation(authorization_packet)  # type: ignore[arg-type]
    )
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    validate_dormant_e4_packet(
        authorization_packet,
        validation_context=validation_context,
        expected_authorization_scope_digest=dormant_e4_authorization_scope_digest(
            authorization_packet
        ),
        verification_time_utc=now_utc,
    )
    try:
        fixed_root = configured_e4_fixed_root()
    except GenerationTerminationError as error:
        raise AuthorizationError("configured e4 fixed root is unavailable") from error
    return _e4_first_reservation_issue_core(
        authorization_packet=authorization_packet,
        validation_context=validation_context,
        fixed_root=fixed_root,
        now_utc=now_utc,
        authority=None,
    )


def _issue_e4_first_reservation_permit_for_test(
    *,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
    fixed_root: Path,
    authority: _TestCompletionAuthority,
    now_utc: datetime,
    allow_test_seam: object,
) -> E4PhasePermit:
    if (
        allow_test_seam is not True
        or type(authority) is not _TestCompletionAuthority
        or type(now_utc) is not datetime
        or now_utc.tzinfo is not timezone.utc
    ):
        raise AuthorizationError("e4 authorization test seam is invalid")
    validate_dormant_e4_packet(
        authorization_packet,
        validation_context=validation_context,
        expected_authorization_scope_digest=dormant_e4_authorization_scope_digest(
            authorization_packet
        ),
        verification_time_utc=now_utc,
    )
    try:
        root = _configured_e4_fixed_root_for_test(
            fixed_root=fixed_root, allow_test_seam=True
        )
    except GenerationTerminationError as error:
        raise AuthorizationError("e4 authorization test root is invalid") from error
    return _e4_first_reservation_issue_core(
        authorization_packet=authorization_packet,
        validation_context=validation_context,
        fixed_root=root,
        now_utc=now_utc,
        authority=authority,
    )


# Current public selector remains historical until Task9.
validate_authorization_packet = validate_historical_e3_authorization_packet_v1


__all__ = [
    "AuthorizationError",
    "authorization_scope_digest",
    "dormant_e4_authorization_scope_digest",
    "dormant_e4_packet_canonical_bytes",
    "dormant_e4_packet_self_digest",
    "issue_authorization_packet",
    "issue_e4_first_reservation_permit",
    "parse_dormant_e4_packet",
    "parse_e4_authorization_packet_v2",
    "route_contract_digest",
    "validate_authorization_packet",
    "validate_dormant_e4_packet",
    "validate_e4_authorization_packet_v2",
    "validate_e4_first_reservation_permit",
    "validate_historical_e3_authorization_packet_v1",
]
