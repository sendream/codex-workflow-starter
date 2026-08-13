"""Canonical Stage D manifest builder."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Mapping

from .frozen_inputs import FrozenInputs
from .generation_contract import (
    E3_SOL_HIGH_GENERATION,
    SOL_HIGH_MODEL,
    SOL_HIGH_REASONING_EFFORT,
    validate_generation_name,
)
from .provider_evidence import (
    ProviderEvidenceError,
    validate_endpoint_identifier,
    validate_profile_validity,
    validate_provider_observation,
)
from .network_policy import (
    network_policy_digest,
    validate_network_policy_record,
)
from .egress_guard import (
    egress_guard_digest,
    validate_egress_guard_record,
)
from .authority_deployment import (
    AuthorityDeploymentError,
    verify_authority_deployment_binding,
)
from .auth_metadata import AUTH_CONTRACT_ID, AUTH_METADATA_RECORD_TYPE
from .auth_route import (
    AuthRouteError,
    build_historical_e3_auth_route_contract_v1,
    validate_historical_e3_auth_route_contract_v1,
)


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")
_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})
_MODEL_DIGEST_KINDS = frozenset({"immutable-artifact", "route-contract"})


class ManifestError(ValueError):
    """Stage D manifest input is invalid."""


def canonical_runtime_artifact_digest(value: object) -> str:
    """Digest one JSON-safe runtime contract from its actual canonical bytes."""

    try:
        payload = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ManifestError("runtime contract is not canonical JSON") from error
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def validate_runtime_artifacts(
    *,
    packet: Mapping[str, object],
    runtime_artifacts: Mapping[str, object] | None,
    require_external_attestation: bool = False,
    runtime_commit: str | None = None,
) -> dict[str, object]:
    """Recompute endpoint/config/resource digests from supplied artifacts."""

    if not isinstance(runtime_artifacts, Mapping):
        raise ManifestError("runtime artifacts are required for live authorization")
    if require_external_attestation:
        if not isinstance(runtime_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", runtime_commit):
            raise ManifestError("external authority attestation requires a pinned runtime commit")
        if not isinstance(packet.get("stage_d_source_digest"), str):
            raise ManifestError("external authority attestation requires a pinned source digest")
    if set(runtime_artifacts) != {
        "endpoint", "configuration", "resource", "auth_route", "authority"
    }:
        raise ManifestError("runtime artifact fields are not closed")
    for name in ("endpoint", "configuration", "resource", "auth_route"):
        value = runtime_artifacts[name]
        if not isinstance(value, Mapping) or not value:
            raise ManifestError(f"runtime {name} contract must be a non-empty object")
    endpoint = runtime_artifacts["endpoint"]
    _validate_endpoint_runtime_artifact(endpoint, packet)
    route = _validate_auth_route_runtime_artifact(
        runtime_artifacts["auth_route"],
        packet=packet,
        endpoint=endpoint,
        configuration=runtime_artifacts["configuration"],
    )
    _validate_configuration_runtime_artifact(
        runtime_artifacts["configuration"], packet, route
    )
    _validate_resource_runtime_artifact(runtime_artifacts["resource"])
    authority = runtime_artifacts["authority"]
    if not isinstance(authority, Mapping) or set(authority) != {"contract", "evidence"}:
        raise ManifestError("runtime authority artifact fields are not closed")
    try:
        binding = verify_authority_deployment_binding(
            authority,
            require_pass=True,
            require_external_attestation=require_external_attestation,
            source_digest=packet.get("stage_d_source_digest") if require_external_attestation else None,
            runtime_commit=runtime_commit if require_external_attestation else None,
        )
    except (AuthorityDeploymentError, TypeError, ValueError) as error:
        raise ManifestError("runtime authority evidence is invalid") from error
    if binding["contract_digest"] != packet.get("authority_deployment_contract_digest"):
        raise ManifestError("authority deployment contract digest drifted")
    evidence_digest = binding["evidence_digest"]
    if evidence_digest != packet.get("authority_deployment_evidence_digest"):
        raise ManifestError("authority deployment evidence digest drifted")
    fields = {
        "endpoint": "endpoint_digest",
        "configuration": "configuration_digest",
        "resource": "resource_contract_digest",
    }
    result: dict[str, object] = {}
    for name, field in fields.items():
        digest = canonical_runtime_artifact_digest(runtime_artifacts[name])
        if digest != packet.get(field):
            raise ManifestError(f"{name} runtime artifact digest drifted")
        result[f"{name}_digest"] = digest
    result["authority_deployment_contract_digest"] = str(binding["contract_digest"])
    result["authority_deployment_evidence_digest"] = str(evidence_digest)
    result["auth_route_contract_digest"] = str(route["self_digest"])
    return result


def _closed(value: Mapping[str, object], expected: set[str], label: str) -> None:
    if set(value) != expected:
        raise ManifestError(f"{label} fields are not closed")


def _validate_endpoint_runtime_artifact(
    value: object, packet: Mapping[str, object]
) -> None:
    if not isinstance(value, Mapping):
        raise ManifestError("runtime endpoint contract must be an object")
    expected = {
        "record_type", "endpoint", "protocol", "provider_id",
        "provider_observation", "profile_validity", "credential_material",
    }
    _closed(value, expected, "runtime.endpoint")
    if value["record_type"] != "stage_d_endpoint_contract_v2":
        raise ManifestError("runtime endpoint record_type is invalid")
    try:
        validate_endpoint_identifier(value["endpoint"], "runtime.endpoint.endpoint")
        validate_provider_observation(value["provider_observation"], "runtime.endpoint.provider_observation")
        validate_profile_validity(value["profile_validity"], "runtime.endpoint.profile_validity")
    except ProviderEvidenceError as error:
        raise ManifestError(str(error)) from error
    if value["endpoint"] != packet.get("endpoint"):
        raise ManifestError("endpoint runtime artifact does not match authorization")
    if value["protocol"] != "stage-d-bridge-v1":
        raise ManifestError("runtime endpoint protocol is not the approved bridge protocol")
    if value["provider_id"] != "openai":
        raise ManifestError("runtime endpoint provider is not the approved provider")
    if value["provider_observation"] != packet.get("provider_observation"):
        raise ManifestError("runtime provider observation does not match authorization")
    if value["credential_material"] != "excluded":
        raise ManifestError("runtime endpoint credential material must be excluded")


def _validate_configuration_runtime_artifact(
    value: object,
    packet: Mapping[str, object],
    auth_route_contract: Mapping[str, object],
) -> None:
    if not isinstance(value, Mapping):
        raise ManifestError("runtime configuration contract must be an object")
    expected = {
        "record_type", "experiment_generation", "model", "reasoning_effort",
        "endpoint_contract_digest", "auth_route_contract_digest", "argv_mode", "codex_exec", "outer_sandbox",
        "environment_allowlist", "provider_home_policy", "network_policy",
        "network_policy_digest", "egress_guard", "egress_guard_digest",
    }
    _closed(value, expected, "runtime.configuration")
    if value["record_type"] != "stage_d_configuration_contract_v1":
        raise ManifestError("runtime configuration record_type is invalid")
    if value["experiment_generation"] != packet.get("experiment_generation"):
        raise ManifestError("runtime configuration generation drifted")
    if value["model"] != packet.get("accepted_model") or value["reasoning_effort"] != packet.get("reasoning_effort"):
        raise ManifestError("runtime configuration route drifted")
    if value["endpoint_contract_digest"] != packet.get("endpoint_digest"):
        raise ManifestError("runtime configuration endpoint binding drifted")
    if value["auth_route_contract_digest"] != packet.get("auth_route_contract_digest"):
        raise ManifestError("runtime configuration auth route binding drifted")
    if value["argv_mode"] != "closed" or value["outer_sandbox"] != "bubblewrap-read-scope-v1":
        raise ManifestError("runtime configuration execution boundary drifted")
    if value["environment_allowlist"] != []:
        raise ManifestError("runtime configuration environment allowlist must be empty")
    if value["codex_exec"] != {
        "ignore_user_config": True,
        "ephemeral": True,
        "skip_git_repo_check": True,
        "sandbox": "read-only",
        "approval_policy": "never",
    }:
        raise ManifestError("runtime Codex execution contract drifted")
    if value["provider_home_policy"] != {
        "allowed_files": ["auth.json", "config.toml"],
        "content_status": "excluded",
    }:
        raise ManifestError("runtime Provider Home policy drifted")
    try:
        validate_network_policy_record(
            value["network_policy"],
            auth_route_contract=auth_route_contract,
        )
    except (TypeError, ValueError) as error:
        raise ManifestError(str(error)) from error
    if value["network_policy_digest"] != network_policy_digest(value["network_policy"]):
        raise ManifestError("runtime network policy digest drifted")
    try:
        validate_egress_guard_record(
            value["egress_guard"],
            auth_route_contract=auth_route_contract,
        )
    except (TypeError, ValueError) as error:
        raise ManifestError(str(error)) from error
    if value["egress_guard_digest"] != egress_guard_digest(value["egress_guard"]):
        raise ManifestError("runtime egress guard digest drifted")


def _validate_resource_runtime_artifact(value: object) -> None:
    if not isinstance(value, Mapping):
        raise ManifestError("runtime resource contract must be an object")
    expected = {
        "record_type", "canary_attempt_cap", "canary_model_call_cap",
        "canary_timeout_seconds", "screen_trial_cap", "formal_trial_cap",
        "trial_timeout_seconds", "adapter_stdout_max_bytes", "adapter_stderr_max_bytes",
        "provider_stderr_max_bytes", "prompt_max_bytes", "response_max_bytes",
        "provider_home_file_max_bytes", "provider_home_total_max_bytes",
        "retry_same_permit", "token_accounting",
    }
    _closed(value, expected, "runtime.resource")
    expected_values = {
        "record_type": "stage_d_resource_contract_v1",
        "canary_attempt_cap": 1,
        "canary_model_call_cap": 1,
        "canary_timeout_seconds": 120,
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "trial_timeout_seconds": 900,
        "adapter_stdout_max_bytes": 1_048_576,
        "adapter_stderr_max_bytes": 1_048_576,
        "provider_stderr_max_bytes": 65_536,
        "prompt_max_bytes": 4_194_304,
        "response_max_bytes": 262_144,
        "provider_home_file_max_bytes": 67_108_864,
        "provider_home_total_max_bytes": 134_217_728,
        "retry_same_permit": False,
    }
    for field, expected_value in expected_values.items():
        if value[field] != expected_value:
            raise ManifestError(f"runtime resource {field} drifted")
    if value["token_accounting"] != {
        "mode": "unavailable",
        "source": "provider-explicit-only",
        "estimation_allowed": False,
        "missing_usage_action": "record-unavailable",
    }:
        raise ManifestError("runtime token accounting contract drifted")


def _validate_auth_route_runtime_artifact(
    value: object,
    *,
    packet: Mapping[str, object],
    endpoint: Mapping[str, object],
    configuration: Mapping[str, object],
) -> dict[str, object]:
    try:
        route = validate_historical_e3_auth_route_contract_v1(value)
    except (AuthRouteError, TypeError, ValueError) as error:
        raise ManifestError("runtime auth route contract is invalid") from error
    comparisons = {
        "experiment_generation": packet.get("experiment_generation"),
        "auth_mode": packet.get("auth_mode"),
        "auth_metadata_digest": packet.get("auth_metadata_digest"),
        "provider_home_digest": packet.get("provider_home_digest"),
    }
    for field, expected in comparisons.items():
        if route[field] != expected:
            raise ManifestError(f"runtime auth route {field} drifted")
    if route["provider_id"] != endpoint.get("provider_id"):
        raise ManifestError("runtime auth route provider drifted")
    if route["endpoint_contract_digest"] != packet.get("endpoint_digest"):
        raise ManifestError("runtime auth route endpoint digest drifted")
    if route["endpoint_contract_digest"] != configuration.get("endpoint_contract_digest"):
        raise ManifestError("runtime auth route endpoint configuration binding drifted")
    if route["provider_home_digest"] != packet.get("codex_home_digest"):
        raise ManifestError("runtime auth route Home digest drifted")
    if route["self_digest"] != packet.get("auth_route_contract_digest"):
        raise ManifestError("runtime auth route digest drifted")
    if route["self_digest"] != configuration.get("auth_route_contract_digest"):
        raise ManifestError("runtime configuration auth route binding drifted")
    return route


def _require_digest(value: object, label: str) -> str:
    if type(value) is not str:
        raise ManifestError(f"{label} must be a string")
    if _DIGEST.fullmatch(value) is None:
        raise ManifestError(f"{label} must be a sha256 digest")
    return value


def _require_string(value: object, label: str) -> str:
    if type(value) is not str:
        raise ManifestError(f"{label} must be a string")
    return value


def _normalized_manifest_snapshot(value: Mapping[str, object]) -> dict[str, object]:
    """Copy one manifest into inert built-in JSON values."""

    def normalize(item: object) -> object:
        if isinstance(item, Mapping):
            result: dict[str, object] = {}
            for key, child in item.items():
                if type(key) is not str:
                    raise ManifestError("Stage D manifest contains a non-JSON object key")
                result[key] = normalize(child)
            return result
        if isinstance(item, (list, tuple)):
            return [normalize(child) for child in item]
        if item is None or type(item) in {str, int, float, bool}:
            return item
        raise ManifestError("Stage D manifest contains a non-JSON scalar")

    try:
        normalized = normalize(value)
        payload = json.dumps(
            normalized,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        snapshot = json.loads(payload)
    except ManifestError:
        raise
    except Exception:
        raise ManifestError("Stage D manifest is not canonical JSON") from None
    if type(snapshot) is not dict:
        raise ManifestError("Stage D manifest must be an object")
    return snapshot


def _validate_manifest_auth_route_bindings(
    *,
    experiment_generation: str,
    endpoint_digest: str,
    codex_home_digest: str,
    auth_mode: str,
    auth_metadata_digest: str,
    provider_home_digest: str,
    auth_route_contract_digest: str,
) -> None:
    if provider_home_digest != codex_home_digest:
        raise ManifestError("provider_home_digest must equal codex_home_digest")
    try:
        route = build_historical_e3_auth_route_contract_v1(
            provider_id="openai",
            endpoint_contract_digest=endpoint_digest,
            auth_metadata={
                "record_type": AUTH_METADATA_RECORD_TYPE,
                "auth_contract_id": AUTH_CONTRACT_ID,
                "auth_mode": auth_mode,
                "auth_metadata_digest": auth_metadata_digest,
            },
            provider_home_digest=provider_home_digest,
        )
        route = validate_historical_e3_auth_route_contract_v1(route)
    except AuthRouteError as error:
        raise ManifestError("manifest auth route bindings are invalid") from error
    if route["experiment_generation"] != experiment_generation:
        raise ManifestError("manifest generation drifted from auth route")
    if route["self_digest"] != auth_route_contract_digest:
        raise ManifestError("manifest auth route contract digest drifted")


def build_stage_d_manifest(
    *,
    frozen: FrozenInputs,
    experiment_generation: str,
    model: str,
    model_digest: str,
    endpoint_digest: str,
    configuration_digest: str,
    provider_observation: Mapping[str, object],
    resource_contract_digest: str,
    reasoning_effort: str,
    outer_executable_digest: str,
    codex_binary_digest: str,
    codex_home_digest: str,
    auth_mode: str,
    auth_metadata_digest: str,
    provider_home_digest: str,
    auth_route_contract_digest: str,
    stage_d_source_digest: str,
    stage_d_prelive_review_digest: str,
    authority_deployment_contract_digest: str = "sha256:" + "0" * 64,
    authority_deployment_evidence_digest: str = "sha256:" + "0" * 64,
    trial_cap: int = 120,
    model_digest_kind: str = "immutable-artifact",
) -> dict[str, object]:
    for label, value in (
        ("experiment_generation", experiment_generation),
        ("model", model),
        ("reasoning_effort", reasoning_effort),
        ("auth_mode", auth_mode),
        ("model_digest_kind", model_digest_kind),
        ("frozen.generation", frozen.generation),
    ):
        _require_string(value, label)
    if type(trial_cap) is not int or trial_cap != 120:
        raise ManifestError("Stage D trial_cap is fixed at 120")
    try:
        validate_generation_name(experiment_generation)
    except (TypeError, ValueError) as error:
        raise ManifestError(str(error)) from error
    if _MODEL.fullmatch(model) is None or "latest" in model.lower() or model != SOL_HIGH_MODEL:
        raise ManifestError("model route is invalid")
    try:
        provider_observation = validate_provider_observation(
            provider_observation,
            "manifest.provider_observation",
        )
    except ProviderEvidenceError as error:
        raise ManifestError(str(error)) from error
    if reasoning_effort not in _EFFORTS or reasoning_effort != SOL_HIGH_REASONING_EFFORT:
        raise ManifestError("reasoning_effort is invalid")
    if model_digest_kind not in _MODEL_DIGEST_KINDS:
        raise ManifestError("model_digest_kind is invalid")
    for label, value in (
        ("model_digest", model_digest),
        ("endpoint_digest", endpoint_digest),
        ("configuration_digest", configuration_digest),
        ("resource_contract_digest", resource_contract_digest),
        ("outer_executable_digest", outer_executable_digest),
        ("codex_binary_digest", codex_binary_digest),
        ("codex_home_digest", codex_home_digest),
        ("auth_metadata_digest", auth_metadata_digest),
        ("provider_home_digest", provider_home_digest),
        ("auth_route_contract_digest", auth_route_contract_digest),
        ("stage_d_source_digest", stage_d_source_digest),
        ("stage_d_prelive_review_digest", stage_d_prelive_review_digest),
        ("authority_deployment_contract_digest", authority_deployment_contract_digest),
        ("authority_deployment_evidence_digest", authority_deployment_evidence_digest),
        ("frozen.review_digest", frozen.review_digest),
        ("frozen.result_digest", frozen.result_digest),
        ("frozen.attestation_digest", frozen.attestation_digest),
    ):
        _require_digest(value, label)
    _validate_manifest_auth_route_bindings(
        experiment_generation=experiment_generation,
        endpoint_digest=endpoint_digest,
        codex_home_digest=codex_home_digest,
        auth_mode=auth_mode,
        auth_metadata_digest=auth_metadata_digest,
        provider_home_digest=provider_home_digest,
        auth_route_contract_digest=auth_route_contract_digest,
    )
    manifest = {
        "record_type": "phase1b-experiment-manifest",
        "manifest_version": 1,
        "suite_generation": frozen.generation,
        "experiment_generation": experiment_generation,
        "review_digest": frozen.review_digest,
        "attestation_digest": frozen.attestation_digest,
        "verified_result_digest": frozen.result_digest,
        "model": model,
        "model_digest": model_digest,
        "model_digest_kind": model_digest_kind,
        "endpoint_digest": endpoint_digest,
        "configuration_digest": configuration_digest,
        "provider_observation": provider_observation,
        "resource_contract_digest": resource_contract_digest,
        "reasoning_effort": reasoning_effort,
        "outer_executable_digest": outer_executable_digest,
        "codex_binary_digest": codex_binary_digest,
        "codex_home_digest": codex_home_digest,
        "auth_mode": auth_mode,
        "auth_metadata_digest": auth_metadata_digest,
        "provider_home_digest": provider_home_digest,
        "auth_route_contract_digest": auth_route_contract_digest,
        "stage_d_source_digest": stage_d_source_digest,
        "stage_d_prelive_review_digest": stage_d_prelive_review_digest,
        "authority_deployment_contract_digest": authority_deployment_contract_digest,
        "authority_deployment_evidence_digest": authority_deployment_evidence_digest,
        "trial_cap": 120,
    }
    return json.loads(
        json.dumps(
            manifest,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    )


def validate_historical_e3_manifest_v1(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise ManifestError("Stage D manifest must be an object")
    expected = {
        "record_type", "manifest_version", "suite_generation", "experiment_generation", "review_digest",
        "attestation_digest", "verified_result_digest", "model", "model_digest", "model_digest_kind",
        "endpoint_digest", "configuration_digest", "provider_observation",
        "resource_contract_digest", "trial_cap",
        "reasoning_effort", "outer_executable_digest", "codex_binary_digest", "codex_home_digest",
        "auth_mode", "auth_metadata_digest", "provider_home_digest", "auth_route_contract_digest",
        "stage_d_source_digest", "stage_d_prelive_review_digest",
        "authority_deployment_contract_digest", "authority_deployment_evidence_digest",
    }
    digest_fields = (
        "review_digest", "attestation_digest", "verified_result_digest",
        "model_digest", "endpoint_digest", "configuration_digest",
        "resource_contract_digest",
        "outer_executable_digest", "codex_binary_digest", "codex_home_digest", "stage_d_source_digest",
        "auth_metadata_digest", "provider_home_digest", "auth_route_contract_digest",
        "stage_d_prelive_review_digest",
        "authority_deployment_contract_digest", "authority_deployment_evidence_digest",
    )

    def require_shape(candidate: Mapping[str, object]) -> None:
        try:
            if set(candidate) != expected:
                raise ManifestError("Stage D manifest fields are not closed")
            for field in (
                "record_type",
                "suite_generation",
                "experiment_generation",
                "model",
                "model_digest_kind",
                "reasoning_effort",
                "auth_mode",
            ):
                _require_string(candidate[field], f"manifest.{field}")
            if type(candidate["manifest_version"]) is not int:
                raise ManifestError("manifest.manifest_version must be an integer")
            if type(candidate["trial_cap"]) is not int:
                raise ManifestError("manifest.trial_cap must be an integer")
            for field in digest_fields:
                _require_digest(candidate[field], f"manifest.{field}")
        except ManifestError:
            raise
        except Exception:
            raise ManifestError("Stage D manifest structure is invalid") from None

    require_shape(value)
    value = _normalized_manifest_snapshot(value)
    require_shape(value)
    if value["record_type"] != "phase1b-experiment-manifest" or value["manifest_version"] != 1:
        raise ManifestError("Stage D manifest identity is invalid")
    if value["suite_generation"] != "ghb-calibration-v2-g10":
        raise ManifestError("Stage D manifest generation is invalid")
    if value["trial_cap"] != 120:
        raise ManifestError("Stage D trial_cap is invalid")
    try:
        validate_generation_name(value["experiment_generation"])
    except (TypeError, ValueError) as error:
        raise ManifestError(str(error)) from error
    if value["experiment_generation"] != E3_SOL_HIGH_GENERATION:
        raise ManifestError("manifest generation drifted from auth route")
    if _MODEL.fullmatch(value["model"]) is None or "latest" in value["model"].lower() or value["model"] != SOL_HIGH_MODEL:
        raise ManifestError("manifest.model is invalid")
    if value["reasoning_effort"] not in _EFFORTS or value["reasoning_effort"] != SOL_HIGH_REASONING_EFFORT:
        raise ManifestError("Stage D reasoning effort is invalid")
    if value["model_digest_kind"] not in _MODEL_DIGEST_KINDS:
        raise ManifestError("manifest.model_digest_kind is invalid")
    auth_mode = value["auth_mode"]
    _validate_manifest_auth_route_bindings(
        experiment_generation=value["experiment_generation"],
        endpoint_digest=value["endpoint_digest"],
        codex_home_digest=value["codex_home_digest"],
        auth_mode=auth_mode,
        auth_metadata_digest=value["auth_metadata_digest"],
        provider_home_digest=value["provider_home_digest"],
        auth_route_contract_digest=value["auth_route_contract_digest"],
    )
    try:
        validate_provider_observation(
            value["provider_observation"],
            "manifest.provider_observation",
        )
    except ProviderEvidenceError as error:
        raise ManifestError(str(error)) from error
    return value


_DORMANT_E4_MANIFEST_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "suite_generation",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "authorization_phase",
        "source_digest",
        "runtime_digest",
        "readiness_manifest_digest",
        "endpoint_contract_digest",
        "configuration_digest",
        "resource_digest",
        "provider_home_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "host_evidence_digest",
        "authority_attestation_digest",
        "schedule_digest",
        "decision_contracts_digest",
        "ledger_header_digest",
        "execution_locked",
        "self_digest",
    }
)
_DORMANT_E4_MANIFEST_DIGEST_FIELDS = frozenset(
    {
        "source_digest",
        "runtime_digest",
        "readiness_manifest_digest",
        "endpoint_contract_digest",
        "configuration_digest",
        "resource_digest",
        "provider_home_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "host_evidence_digest",
        "authority_attestation_digest",
        "self_digest",
    }
)
_DORMANT_E4_MANIFEST_ERROR = "dormant e4 phase manifest is invalid"


class _InvalidDormantE4Manifest(Exception):
    pass


class _DuplicateDormantE4ManifestKey(Exception):
    pass


def _dormant_e4_exact_json_snapshot(value: object) -> object:
    """Copy only exact built-in JSON without dispatching caller callbacks."""

    if type(value) is dict:
        snapshot: dict[str, object] = {}
        for key, child in dict.items(value):
            if type(key) is not str:
                raise _InvalidDormantE4Manifest
            snapshot[key] = _dormant_e4_exact_json_snapshot(child)
        return snapshot
    if type(value) is list:
        return [
            _dormant_e4_exact_json_snapshot(child)
            for child in list.__iter__(value)
        ]
    if value is None or type(value) in {str, int, bool}:
        return value
    raise _InvalidDormantE4Manifest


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
        raise ManifestError(_DORMANT_E4_MANIFEST_ERROR) from None


def dormant_e4_manifest_self_digest(value: object) -> str:
    """Digest an inert manifest projection without granting live admission."""

    try:
        snapshot = _dormant_e4_exact_json_snapshot(value)
        if type(snapshot) is not dict or "self_digest" not in snapshot:
            raise _InvalidDormantE4Manifest
        body = snapshot.copy()
        body.pop("self_digest")
        return "sha256:" + hashlib.sha256(_dormant_e4_canonical(body)).hexdigest()
    except ManifestError:
        raise
    except Exception:
        raise ManifestError(_DORMANT_E4_MANIFEST_ERROR) from None


def validate_dormant_e4_manifest(value: object) -> dict[str, object]:
    """Validate the closed e4 phase manifest without admitting execution."""

    try:
        snapshot = _dormant_e4_exact_json_snapshot(value)
        if type(snapshot) is not dict or set(snapshot) != _DORMANT_E4_MANIFEST_FIELDS:
            raise _InvalidDormantE4Manifest
        manifest = snapshot
        fixed: dict[str, object] = {
            "record_type": "stage_d_dormant_e4_phase_manifest_v1",
            "schema_version": 1,
            "suite_generation": "ghb-calibration-v2-g10",
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "execution_locked": True,
        }
        if any(
            type(manifest[field]) is not type(expected)
            or manifest[field] != expected
            for field, expected in fixed.items()
        ):
            raise _InvalidDormantE4Manifest
        phase = manifest["authorization_phase"]
        if type(phase) is not str or phase not in {"canary", "screen", "formal"}:
            raise _InvalidDormantE4Manifest
        if any(
            type(manifest[field]) is not str
            or _DIGEST.fullmatch(manifest[field]) is None
            for field in _DORMANT_E4_MANIFEST_DIGEST_FIELDS
        ):
            raise _InvalidDormantE4Manifest
        for field in (
            "schedule_digest",
            "decision_contracts_digest",
            "ledger_header_digest",
        ):
            item = manifest[field]
            if item is not None and (
                type(item) is not str or _DIGEST.fullmatch(item) is None
            ):
                raise _InvalidDormantE4Manifest
        if phase == "canary":
            if (
                manifest["schedule_digest"] is not None
                or manifest["decision_contracts_digest"] is not None
                or manifest["ledger_header_digest"] is None
            ):
                raise _InvalidDormantE4Manifest
        elif phase == "screen":
            if any(
                manifest[field] is None
                for field in (
                    "schedule_digest",
                    "decision_contracts_digest",
                    "ledger_header_digest",
                )
            ):
                raise _InvalidDormantE4Manifest
        elif (
            manifest["schedule_digest"] is None
            or manifest["decision_contracts_digest"] is None
            or manifest["ledger_header_digest"] is not None
        ):
            raise _InvalidDormantE4Manifest
        if manifest["self_digest"] != dormant_e4_manifest_self_digest(manifest):
            raise _InvalidDormantE4Manifest
        return manifest
    except ManifestError:
        raise
    except Exception:
        raise ManifestError(_DORMANT_E4_MANIFEST_ERROR) from None


def dormant_e4_manifest_canonical_bytes(value: object) -> bytes:
    """Return canonical bytes only for a validated dormant manifest."""

    return _dormant_e4_canonical(validate_dormant_e4_manifest(value))


def _closed_dormant_e4_manifest_object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, item in pairs:
        if type(key) is not str or key in result:
            raise _DuplicateDormantE4ManifestKey
        result[key] = item
    return result


def parse_dormant_e4_manifest(payload: bytes) -> dict[str, object]:
    """Parse exact canonical dormant manifest bytes without side effects."""

    try:
        if type(payload) is not bytes or not payload or len(payload) > 65536:
            raise _InvalidDormantE4Manifest
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_closed_dormant_e4_manifest_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                _InvalidDormantE4Manifest()
            ),
        )
        snapshot = _dormant_e4_exact_json_snapshot(decoded)
        if type(snapshot) is not dict or _dormant_e4_canonical(snapshot) != payload:
            raise _InvalidDormantE4Manifest
        return validate_dormant_e4_manifest(snapshot)
    except ManifestError:
        raise
    except Exception:
        raise ManifestError(_DORMANT_E4_MANIFEST_ERROR) from None


def validate_e4_manifest_v2(value: object) -> dict[str, object]:
    """Validate only the explicit e4/v2 manifest candidate."""

    return validate_dormant_e4_manifest(value)


def parse_e4_manifest_v2(payload: bytes) -> dict[str, object]:
    """Parse only canonical e4/v2 manifest candidate bytes."""

    return parse_dormant_e4_manifest(payload)


# Current public selector remains historical until Task9.
validate_manifest = validate_historical_e3_manifest_v1


__all__ = [
    "ManifestError",
    "build_stage_d_manifest",
    "canonical_runtime_artifact_digest",
    "dormant_e4_manifest_canonical_bytes",
    "dormant_e4_manifest_self_digest",
    "parse_dormant_e4_manifest",
    "parse_e4_manifest_v2",
    "validate_dormant_e4_manifest",
    "validate_e4_manifest_v2",
    "validate_historical_e3_manifest_v1",
    "validate_manifest",
    "validate_runtime_artifacts",
]
