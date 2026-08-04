"""Non-authorizing material contracts for a Stage-D live Canary.

This module intentionally stops before authorization.  It validates a tracked
materials *draft* containing non-secret identity, contract placeholders and
preflight facts.  A validated draft cannot be used as a live permit: every
phase remains explicitly unauthorised and its scope digest is null.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Mapping


MATERIALS_RECORD_TYPE = "stage_d_canary_materials_v1"
MATERIALS_SCHEMA_VERSION = "stage-d-canary-materials-v1"
MATERIALS_STATUS = "prepared-not-authorized"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_HEAD = re.compile(r"^[0-9a-f]{40}$")

_TOP_LEVEL_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "status",
        "identity",
        "contracts",
        "runtime",
        "authorization_drafts",
        "preflight",
        "hard_stops",
    }
)
_IDENTITY_FIELDS = frozenset(
    {
        "head",
        "stage_d_source_digest",
        "suite_generation",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "frozen_benchmark_commit",
    }
)
_CONTRACT_FIELDS = frozenset({"artifact", "digest"})
_CONTRACT_NAMES = ("endpoint", "configuration", "resource")
_AUTH_PHASES = ("canary", "screen", "formal")
_AUTH_FIELDS = frozenset(
    {
        "authorization_id",
        "user_authorized",
        "authorization_scope_digest",
        "single_use_nonce",
        "predecessor_receipt_digest",
        "predecessor_review_digest",
    }
)
_RUNTIME_FIELDS = frozenset(
    {
        "screen_trial_cap",
        "formal_trial_cap",
        "schedule_digests",
        "approved_argv",
        "outer_executable_digest",
        "codex_binary_digest",
        "codex_home_digest",
        "provider_home",
        "token_accounting",
    }
)
_PROVIDER_HOME_FIELDS = frozenset({"allowed_files", "content_status", "digest"})
_TOKEN_FIELDS = frozenset({"mode", "source", "estimation_allowed", "missing_usage_action"})
_PREFLIGHT_FIELDS = frozenset({"stage_d_tests", "zero_model_calls", "status"})

_FORBIDDEN_KEYS = frozenset(
    {
        "api_key",
        "access_token",
        "password",
        "private_key",
        "secret",
        "secret_value",
        "credential",
        "credentials",
        "headers",
        "query",
    }
)
_FORBIDDEN_VALUE = re.compile(
    r"(?i)(?:bearer\s+|sk-[a-z0-9]|-----begin|api[_-]?key\s*[:=]|access[_-]?token\s*[:=])"
)


class MaterialsError(ValueError):
    """A non-secret materials draft is malformed or unsafe."""


def canonical_material_bytes(value: object) -> bytes:
    """Serialize JSON data using the repository's frozen canonical form."""

    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise MaterialsError("material value is not canonical JSON") from error


def canonical_material_digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical_material_bytes(value)).hexdigest()


def _require_mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise MaterialsError(f"{label} must be an object")
    return value


def _closed(value: Mapping[str, object], expected: frozenset[str], label: str) -> None:
    if set(value) != expected:
        raise MaterialsError(f"{label} fields are not closed")


def _scan_non_secret(value: object, path: str = "root") -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if not isinstance(key, str):
                raise MaterialsError(f"{path} contains a non-string key")
            if key.lower() in _FORBIDDEN_KEYS:
                raise MaterialsError(f"{path}.{key} is forbidden secret material")
            _scan_non_secret(child, f"{path}.{key}")
        return
    if isinstance(value, list):
        for index, child in enumerate(value):
            _scan_non_secret(child, f"{path}[{index}]")
        return
    if isinstance(value, str) and _FORBIDDEN_VALUE.search(value):
        raise MaterialsError(f"{path} contains credential-like material")


def _validate_digest(value: object, label: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise MaterialsError(f"{label} must be a sha256 digest")


def _validate_contracts(value: object) -> None:
    contracts = _require_mapping(value, "contracts")
    if set(contracts) != set(_CONTRACT_NAMES):
        raise MaterialsError("contracts must contain endpoint/configuration/resource")
    for name in _CONTRACT_NAMES:
        contract = _require_mapping(contracts[name], f"contracts.{name}")
        _closed(contract, _CONTRACT_FIELDS, f"contracts.{name}")
        artifact = contract["artifact"]
        digest = contract["digest"]
        if artifact is None:
            if digest is not None:
                raise MaterialsError(f"contracts.{name}.digest requires an artifact")
        else:
            canonical_material_bytes(artifact)
            _validate_digest(digest, f"contracts.{name}.digest")
            if digest != canonical_material_digest(artifact):
                raise MaterialsError(f"contracts.{name}.digest does not match artifact")


def _validate_identity(value: object) -> None:
    identity = _require_mapping(value, "identity")
    _closed(identity, _IDENTITY_FIELDS, "identity")
    if not isinstance(identity["head"], str) or _HEAD.fullmatch(identity["head"]) is None:
        raise MaterialsError("identity.head must be a full git SHA")
    _validate_digest(identity["stage_d_source_digest"], "identity.stage_d_source_digest")
    if identity["reasoning_effort"] != "high" or identity["model"] != "gpt-5.6-sol":
        raise MaterialsError("identity must target gpt-5.6-sol/high")
    for field in ("suite_generation", "experiment_generation", "frozen_benchmark_commit"):
        if not isinstance(identity[field], str) or not identity[field]:
            raise MaterialsError(f"identity.{field} is required")


def _validate_runtime(value: object) -> None:
    runtime = _require_mapping(value, "runtime")
    _closed(runtime, _RUNTIME_FIELDS, "runtime")
    if runtime["screen_trial_cap"] != 40 or runtime["formal_trial_cap"] != 120:
        raise MaterialsError("Stage-D trial caps drifted")
    if not isinstance(runtime["schedule_digests"], Mapping):
        raise MaterialsError("runtime.schedule_digests must be an object")
    for name in ("screen", "formal"):
        _validate_digest(runtime["schedule_digests"].get(name), f"runtime.schedule_digests.{name}")
    if runtime["approved_argv"] is not None:
        if not isinstance(runtime["approved_argv"], list) or not runtime["approved_argv"]:
            raise MaterialsError("runtime.approved_argv must be null or a non-empty list")
        if any(type(item) is not str or not item for item in runtime["approved_argv"]):
            raise MaterialsError("runtime.approved_argv contains an invalid item")
    for name in ("outer_executable_digest", "codex_binary_digest", "codex_home_digest"):
        _validate_digest(runtime[name], f"runtime.{name}", nullable=True)
    home = _require_mapping(runtime["provider_home"], "runtime.provider_home")
    _closed(home, _PROVIDER_HOME_FIELDS, "runtime.provider_home")
    if home["allowed_files"] != ["auth.json", "config.toml"]:
        raise MaterialsError("runtime.provider_home.allowed_files drifted")
    if home["content_status"] != "excluded":
        raise MaterialsError("Provider Home content must remain excluded")
    _validate_digest(home["digest"], "runtime.provider_home.digest", nullable=True)
    token = _require_mapping(runtime["token_accounting"], "runtime.token_accounting")
    _closed(token, _TOKEN_FIELDS, "runtime.token_accounting")
    if token["mode"] not in {"unavailable", "measured"}:
        raise MaterialsError("token accounting mode is invalid")
    if token["mode"] == "unavailable" and token["estimation_allowed"] is not False:
        raise MaterialsError("unavailable token accounting cannot allow estimation")


def _validate_authorization_drafts(value: object) -> None:
    drafts = _require_mapping(value, "authorization_drafts")
    if set(drafts) != set(_AUTH_PHASES):
        raise MaterialsError("authorization_drafts must contain all three phases")
    for phase in _AUTH_PHASES:
        draft = _require_mapping(drafts[phase], f"authorization_drafts.{phase}")
        _closed(draft, _AUTH_FIELDS, f"authorization_drafts.{phase}")
        if draft["user_authorized"] is not False:
            raise MaterialsError("materials draft cannot authorize a live phase")
        if draft["authorization_scope_digest"] is not None:
            raise MaterialsError("materials draft scope digest must remain null")
        if draft["single_use_nonce"] is not None:
            raise MaterialsError("materials draft nonce must remain null")
        expected = {
            "canary": (None, None),
            "screen": ("pending-canary-receipt", None),
            "formal": ("pending-screen-receipt", "pending-screen-review"),
        }[phase]
        if (draft["predecessor_receipt_digest"], draft["predecessor_review_digest"]) != expected:
            raise MaterialsError(f"authorization_drafts.{phase} predecessor placeholders drifted")


def validate_materials_draft(value: object) -> dict[str, object]:
    """Validate a non-authorizing materials draft and return a plain copy."""

    root = _require_mapping(value, "materials")
    _closed(root, _TOP_LEVEL_FIELDS, "materials")
    if root["record_type"] != MATERIALS_RECORD_TYPE or root["schema_version"] != MATERIALS_SCHEMA_VERSION:
        raise MaterialsError("materials record type or schema version is invalid")
    if root["status"] != MATERIALS_STATUS:
        raise MaterialsError("materials draft must remain prepared-not-authorized")
    _scan_non_secret(root)
    _validate_identity(root["identity"])
    _validate_contracts(root["contracts"])
    _validate_runtime(root["runtime"])
    _validate_authorization_drafts(root["authorization_drafts"])
    preflight = _require_mapping(root["preflight"], "preflight")
    _closed(preflight, _PREFLIGHT_FIELDS, "preflight")
    if preflight["zero_model_calls"] != 0 or preflight["status"] != "local-only":
        raise MaterialsError("preflight must remain zero-model local-only")
    if not isinstance(preflight["stage_d_tests"], int) or preflight["stage_d_tests"] < 0:
        raise MaterialsError("preflight.stage_d_tests must be a non-negative integer")
    if not isinstance(root["hard_stops"], list) or not root["hard_stops"]:
        raise MaterialsError("hard_stops must be a non-empty list")
    if any(not isinstance(item, str) or not item for item in root["hard_stops"]):
        raise MaterialsError("hard_stops contains an invalid item")
    return json.loads(canonical_material_bytes(dict(root)).decode("utf-8"))


def load_materials_template(path: Path) -> dict[str, object]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError) as error:
        raise MaterialsError("materials template cannot be read as JSON") from error
    return validate_materials_draft(value)


__all__ = [
    "MATERIALS_RECORD_TYPE",
    "MATERIALS_SCHEMA_VERSION",
    "MATERIALS_STATUS",
    "MaterialsError",
    "canonical_material_bytes",
    "canonical_material_digest",
    "load_materials_template",
    "validate_materials_draft",
]
