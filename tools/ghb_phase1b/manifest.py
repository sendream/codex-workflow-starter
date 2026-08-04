"""Canonical Stage D manifest builder."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Mapping

from .frozen_inputs import FrozenInputs
from .generation_contract import SOL_HIGH_GENERATION, SOL_HIGH_MODEL, SOL_HIGH_REASONING_EFFORT, validate_generation_name
from .provider_evidence import ProviderEvidenceError, validate_provider_observation


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")
_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})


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
) -> dict[str, object]:
    """Recompute endpoint/config/resource digests from supplied artifacts."""

    if not isinstance(runtime_artifacts, Mapping):
        raise ManifestError("runtime artifacts are required for live authorization")
    if set(runtime_artifacts) != {"endpoint", "configuration", "resource"}:
        raise ManifestError("runtime artifact fields are not closed")
    for name in ("endpoint", "configuration", "resource"):
        value = runtime_artifacts[name]
        if not isinstance(value, Mapping) or not value:
            raise ManifestError(f"runtime {name} contract must be a non-empty object")
    endpoint = runtime_artifacts["endpoint"]
    if endpoint.get("endpoint") != packet.get("endpoint"):
        raise ManifestError("endpoint runtime artifact does not match authorization")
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
    return result


def _require_digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ManifestError(f"{label} must be a sha256 digest")
    return value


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
    codex_binary_digest: str,
    codex_home_digest: str,
    stage_d_source_digest: str,
    stage_d_prelive_review_digest: str,
    trial_cap: int = 120,
) -> dict[str, object]:
    if trial_cap != 120:
        raise ManifestError("Stage D trial_cap is fixed at 120")
    try:
        validate_generation_name(experiment_generation)
    except (TypeError, ValueError) as error:
        raise ManifestError(str(error)) from error
    if experiment_generation != SOL_HIGH_GENERATION:
        raise ManifestError("manifest must target the active Sol/high generation")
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
    for label, value in (
        ("model_digest", model_digest),
        ("endpoint_digest", endpoint_digest),
        ("configuration_digest", configuration_digest),
        ("resource_contract_digest", resource_contract_digest),
        ("codex_binary_digest", codex_binary_digest),
        ("codex_home_digest", codex_home_digest),
        ("stage_d_source_digest", stage_d_source_digest),
        ("stage_d_prelive_review_digest", stage_d_prelive_review_digest),
    ):
        _require_digest(value, label)
    return {
        "record_type": "phase1b-experiment-manifest",
        "manifest_version": 1,
        "suite_generation": frozen.generation,
        "experiment_generation": experiment_generation,
        "review_digest": frozen.review_digest,
        "attestation_digest": frozen.attestation_digest,
        "verified_result_digest": frozen.result_digest,
        "model": model,
        "model_digest": model_digest,
        "endpoint_digest": endpoint_digest,
        "configuration_digest": configuration_digest,
        "provider_observation": provider_observation,
        "resource_contract_digest": resource_contract_digest,
        "reasoning_effort": reasoning_effort,
        "codex_binary_digest": codex_binary_digest,
        "codex_home_digest": codex_home_digest,
        "stage_d_source_digest": stage_d_source_digest,
        "stage_d_prelive_review_digest": stage_d_prelive_review_digest,
        "trial_cap": 120,
    }


def validate_manifest(value: Mapping[str, object]) -> None:
    expected = {
        "record_type", "manifest_version", "suite_generation", "experiment_generation", "review_digest",
        "attestation_digest", "verified_result_digest", "model", "model_digest",
        "endpoint_digest", "configuration_digest", "provider_observation",
        "resource_contract_digest", "trial_cap",
        "reasoning_effort", "codex_binary_digest", "codex_home_digest",
        "stage_d_source_digest", "stage_d_prelive_review_digest",
    }
    if set(value) != expected:
        raise ManifestError("Stage D manifest fields are not closed")
    if value["record_type"] != "phase1b-experiment-manifest" or value["manifest_version"] != 1:
        raise ManifestError("Stage D manifest identity is invalid")
    if value["suite_generation"] != "ghb-calibration-v2-g10":
        raise ManifestError("Stage D manifest generation is invalid")
    if value["trial_cap"] != 120:
        raise ManifestError("Stage D trial_cap is invalid")
    try:
        validate_generation_name(str(value["experiment_generation"]))
    except (TypeError, ValueError) as error:
        raise ManifestError(str(error)) from error
    if value["experiment_generation"] != SOL_HIGH_GENERATION:
        raise ManifestError("manifest.experiment_generation is not the active Sol/high generation")
    if _MODEL.fullmatch(str(value["model"])) is None or "latest" in str(value["model"]).lower() or value["model"] != SOL_HIGH_MODEL:
        raise ManifestError("manifest.model is invalid")
    if value["reasoning_effort"] not in _EFFORTS or value["reasoning_effort"] != SOL_HIGH_REASONING_EFFORT:
        raise ManifestError("Stage D reasoning effort is invalid")
    for field in (
        "review_digest", "attestation_digest", "verified_result_digest",
        "model_digest", "endpoint_digest", "configuration_digest",
        "resource_contract_digest",
        "codex_binary_digest", "codex_home_digest", "stage_d_source_digest",
        "stage_d_prelive_review_digest",
    ):
        _require_digest(value[field], f"manifest.{field}")
    try:
        validate_provider_observation(
            value["provider_observation"],
            "manifest.provider_observation",
        )
    except ProviderEvidenceError as error:
        raise ManifestError(str(error)) from error


__all__ = [
    "ManifestError",
    "build_stage_d_manifest",
    "canonical_runtime_artifact_digest",
    "validate_manifest",
    "validate_runtime_artifacts",
]
