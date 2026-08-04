"""Canonical Stage D manifest builder."""

from __future__ import annotations

import re
from typing import Mapping

from .frozen_inputs import FrozenInputs


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")
_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})


class ManifestError(ValueError):
    """Stage D manifest input is invalid."""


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
    provider_epoch: str,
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
    if _GENERATION.fullmatch(experiment_generation) is None:
        raise ManifestError("experiment_generation is invalid")
    if _MODEL.fullmatch(model) is None or "latest" in model.lower():
        raise ManifestError("model route is invalid")
    if not isinstance(provider_epoch, str) or not provider_epoch:
        raise ManifestError("provider_epoch is required")
    if reasoning_effort not in _EFFORTS:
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
        "provider_epoch": provider_epoch,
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
        "endpoint_digest", "configuration_digest", "provider_epoch",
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
    if _GENERATION.fullmatch(str(value["experiment_generation"])) is None:
        raise ManifestError("manifest.experiment_generation is invalid")
    if _MODEL.fullmatch(str(value["model"])) is None or "latest" in str(value["model"]).lower():
        raise ManifestError("manifest.model is invalid")
    if value["reasoning_effort"] not in _EFFORTS:
        raise ManifestError("Stage D reasoning effort is invalid")
    for field in (
        "review_digest", "attestation_digest", "verified_result_digest",
        "model_digest", "endpoint_digest", "configuration_digest",
        "resource_contract_digest",
        "codex_binary_digest", "codex_home_digest", "stage_d_source_digest",
        "stage_d_prelive_review_digest",
    ):
        _require_digest(value[field], f"manifest.{field}")
    if not isinstance(value["provider_epoch"], str) or not value["provider_epoch"]:
        raise ManifestError("manifest.provider_epoch is invalid")


__all__ = ["ManifestError", "build_stage_d_manifest", "validate_manifest"]
