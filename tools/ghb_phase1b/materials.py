"""Non-authorizing material contracts for a Stage-D live Canary.

This module intentionally stops before authorization.  It validates a tracked
materials *draft* containing non-secret identity, contract placeholders and
preflight facts.  A validated draft cannot be used as a live permit: every
phase remains explicitly unauthorised and its scope digest is null.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Mapping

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
from .codex_bridge import (
    BridgeError,
    digest_codex_binary,
    digest_codex_home,
    validate_live_bridge_argv,
    validate_provider_home_shape,
)
from .auth_route import AuthRouteError, validate_auth_route_contract
from .generation_contract import LIVE_SOL_HIGH_GENERATION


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
        "runtime_implementation_head",
        "stage_d_source_digest",
        "suite_generation",
        "experiment_generation",
        "model",
        "model_digest_kind",
        "reasoning_effort",
        "frozen_benchmark_commit",
    }
)
_CONTRACT_FIELDS = frozenset({"artifact", "digest"})
_CONTRACT_NAMES = ("endpoint", "configuration", "resource", "auth_route")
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
_SCHEDULE_FIELDS = frozenset({"screen", "formal"})
_ENDPOINT_ARTIFACT_FIELDS = frozenset(
    {
        "record_type",
        "endpoint",
        "protocol",
        "provider_id",
        "provider_observation",
        "profile_validity",
        "credential_material",
    }
)
_CONFIGURATION_ARTIFACT_FIELDS = frozenset(
    {
        "record_type",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "endpoint_contract_digest",
        "auth_route_contract_digest",
        "argv_mode",
        "codex_exec",
        "outer_sandbox",
        "environment_allowlist",
        "provider_home_policy",
        "network_policy",
        "network_policy_digest",
        "egress_guard",
        "egress_guard_digest",
    }
)
_CODEX_EXEC_FIELDS = frozenset(
    {"ignore_user_config", "ephemeral", "skip_git_repo_check", "sandbox", "approval_policy"}
)
_PROVIDER_HOME_POLICY_FIELDS = frozenset({"allowed_files", "content_status"})
_RESOURCE_ARTIFACT_FIELDS = frozenset(
    {
        "record_type",
        "canary_attempt_cap",
        "canary_model_call_cap",
        "canary_timeout_seconds",
        "screen_trial_cap",
        "formal_trial_cap",
        "trial_timeout_seconds",
        "adapter_stdout_max_bytes",
        "adapter_stderr_max_bytes",
        "provider_stderr_max_bytes",
        "prompt_max_bytes",
        "response_max_bytes",
        "provider_home_file_max_bytes",
        "provider_home_total_max_bytes",
        "retry_same_permit",
        "token_accounting",
    }
)

_EXPECTED_SUITE_GENERATION = "ghb-calibration-v2-g10"
_EXPECTED_EXPERIMENT_GENERATION = LIVE_SOL_HIGH_GENERATION
_EXPECTED_MODEL = "gpt-5.6-sol"
_EXPECTED_REASONING_EFFORT = "high"
_EXPECTED_FROZEN_BENCHMARK = "021ed4e0196d7149084f905453fae443510cf14e"
_EXPECTED_OUTER_EXECUTABLE = "/usr/bin/python3.12"
_EXPECTED_OUTER_EXECUTABLE_DIGEST = (
    "sha256:1643dacd9feaedc58f3cc581e4d22577dfe25c09b10282936186ccf0f2e61118"
)
_EXPECTED_CODEX_EXECUTABLE_SUFFIX = "/lib/node_modules/@openai/codex/bin/codex.js"
_EXPECTED_CODEX_BINARY_DIGEST = (
    "sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477"
)
_EXPECTED_CODEX_HOME_DIGEST = (
    "sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23"
)
_EXPECTED_CANARY_TIMEOUT = "120"
_EXPECTED_SCHEDULE_DIGESTS = {
    "screen": "sha256:7738e201044f9462be848e3ef64aeb432d3c37134077ba0eab0d08521b226b22",
    "formal": "sha256:79d648ac1c837f0e6c784f0771d48b1aae9b497b22c19f35ceba4f8ec68a9507",
}
_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_EXPECTED_HARD_STOPS = (
    "missing external endpoint/provider evidence or runtime contract",
    "missing external Completion Authority deployment evidence and cross-UID/GID probe/prepare/commit/verify/abort/restart/reject matrix",
    "source, manifest, argv, runtime or provider-home digest drift",
    "missing independent source-bound pre-live review",
    "user_authorized is not explicit for the exact phase scope",
    "any credential, session, cache, log or raw provider output enters the material bundle",
    "Canary failure, timeout, zero-call or receipt mismatch",
    "Screen is not exactly 40 passing unique trials",
    "Formal is not separately authorized after independent Screen review",
)

_FORBIDDEN_KEYS = frozenset(
    {
        "api_key",
        "api_token",
        "access_token",
        "auth",
        "authorization",
        "password",
        "private_key",
        "client_secret",
        "secret",
        "secret_value",
        "session",
        "cookie",
        "cookies",
        "credential",
        "credentials",
        "headers",
        "query",
        "token",
        "tokens",
    }
)
_FORBIDDEN_VALUE = re.compile(
    r"(?i)(?:bearer\s+|(?<![a-z0-9])sk-[a-z0-9]|-----begin|api[_-]?key\s*[:=]|access[_-]?token\s*[:=])"
)


class MaterialsError(ValueError):
    """A non-secret materials draft is malformed or unsafe."""


FORMAL_EXECUTION_DENIAL = "formal-disabled-this-round"


def _snapshot_exact_material_json(value: object) -> object:
    if type(value) is dict:
        snapshot: dict[str, object] = {}
        for key, child in dict.items(value):
            if type(key) is not str:
                raise MaterialsError("materials input is not exact built-in JSON")
            snapshot[key] = _snapshot_exact_material_json(child)
        return snapshot
    if type(value) is list:
        return [_snapshot_exact_material_json(child) for child in list.__iter__(value)]
    if value is None or type(value) in {str, int, bool}:
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise MaterialsError("materials input is not exact built-in JSON")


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


def _validate_runtime_implementation_head(value: object) -> str:
    if not isinstance(value, str) or _HEAD.fullmatch(value) is None:
        raise MaterialsError("identity.runtime_implementation_head must be a full git SHA")
    try:
        exists = subprocess.run(
            ["git", "-C", str(_REPOSITORY_ROOT), "cat-file", "-e", f"{value}^{{commit}}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode == 0
        ancestor = subprocess.run(
            ["git", "-C", str(_REPOSITORY_ROOT), "merge-base", "--is-ancestor", value, "HEAD"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode == 0
    except OSError as error:
        raise MaterialsError("cannot verify runtime implementation head") from error
    if not exists or not ancestor:
        raise MaterialsError("runtime implementation head is not a current repository ancestor")
    return value


def _stage_d_source_digest_at_commit(commit: str) -> str:
    """Recompute the Stage-D closure digest from a committed tree, not the worktree."""

    try:
        listing = subprocess.run(
            ["git", "-C", str(_REPOSITORY_ROOT), "ls-tree", "-r", "--name-only", commit, "tools/ghb_phase1b"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as error:
        raise MaterialsError("cannot list runtime implementation tree") from error
    if listing.returncode != 0:
        raise MaterialsError("cannot list runtime implementation tree")
    entries: list[tuple[str, bytes]] = []
    for raw in listing.stdout.splitlines():
        relative = raw.decode("utf-8")
        if "/tests/" in f"/{relative}/" or "/__pycache__/" in f"/{relative}/":
            continue
        if not relative.endswith((".py", ".json")):
            continue
        try:
            payload = subprocess.run(
                ["git", "-C", str(_REPOSITORY_ROOT), "show", f"{commit}:{relative}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
        except OSError as error:
            raise MaterialsError("cannot read runtime implementation file") from error
        if payload.returncode != 0:
            raise MaterialsError("cannot read runtime implementation file")
        entries.append((relative, payload.stdout))
    if not entries:
        raise MaterialsError("runtime implementation tree is empty")
    digest = hashlib.sha256()
    for relative, payload in entries:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _current_stage_d_source_digest() -> str:
    try:
        from .frozen_inputs import stage_d_source_digest

        return stage_d_source_digest(_REPOSITORY_ROOT)
    except (ImportError, OSError, ValueError) as error:
        raise MaterialsError("cannot recompute Stage-D source digest") from error


def _require_text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or value.startswith("<"):
        raise MaterialsError(f"{label} must be a concrete non-empty string")
    return value


def _validate_endpoint_artifact(value: object) -> None:
    artifact = _require_mapping(value, "contracts.endpoint.artifact")
    _closed(artifact, _ENDPOINT_ARTIFACT_FIELDS, "contracts.endpoint.artifact")
    if artifact["record_type"] != "stage_d_endpoint_contract_v2":
        raise MaterialsError("endpoint artifact record_type is invalid")
    try:
        validate_endpoint_identifier(
            artifact["endpoint"], "contracts.endpoint.artifact.endpoint"
        )
    except ProviderEvidenceError as error:
        raise MaterialsError(str(error)) from error
    for field in ("protocol", "provider_id"):
        _require_text(artifact[field], f"contracts.endpoint.artifact.{field}")
    if artifact["protocol"] != "stage-d-bridge-v1":
        raise MaterialsError("endpoint protocol is not the approved bridge protocol")
    if artifact["provider_id"] != "openai":
        raise MaterialsError("endpoint provider is not the approved provider")
    try:
        validate_provider_observation(
            artifact["provider_observation"],
            "contracts.endpoint.artifact.provider_observation",
        )
        validate_profile_validity(
            artifact["profile_validity"],
            "contracts.endpoint.artifact.profile_validity",
        )
    except ProviderEvidenceError as error:
        raise MaterialsError(str(error)) from error
    if artifact["credential_material"] != "excluded":
        raise MaterialsError("endpoint credential_material must be excluded")


def _validate_configuration_artifact(
    value: object,
    endpoint_contract: Mapping[str, object],
    auth_route_contract: Mapping[str, object],
) -> None:
    artifact = _require_mapping(value, "contracts.configuration.artifact")
    _closed(artifact, _CONFIGURATION_ARTIFACT_FIELDS, "contracts.configuration.artifact")
    if artifact["record_type"] != "stage_d_configuration_contract_v1":
        raise MaterialsError("configuration artifact record_type is invalid")
    if artifact["experiment_generation"] != _EXPECTED_EXPERIMENT_GENERATION:
        raise MaterialsError("configuration experiment generation drifted")
    if artifact["model"] != _EXPECTED_MODEL or artifact["reasoning_effort"] != _EXPECTED_REASONING_EFFORT:
        raise MaterialsError("configuration model route drifted")
    endpoint_artifact = endpoint_contract["artifact"]
    endpoint_digest = endpoint_contract["digest"]
    if endpoint_artifact is None or endpoint_digest is None:
        raise MaterialsError("configuration requires an endpoint contract")
    if artifact["endpoint_contract_digest"] != endpoint_digest:
        raise MaterialsError("configuration endpoint digest is not bound")
    if artifact["argv_mode"] != "closed" or artifact["outer_sandbox"] != "bubblewrap-read-scope-v1":
        raise MaterialsError("configuration execution boundary drifted")
    if artifact["environment_allowlist"] != []:
        raise MaterialsError("configuration environment allowlist must be empty")
    codex_exec = _require_mapping(artifact["codex_exec"], "configuration.codex_exec")
    _closed(codex_exec, _CODEX_EXEC_FIELDS, "configuration.codex_exec")
    if codex_exec != {
        "ignore_user_config": True,
        "ephemeral": True,
        "skip_git_repo_check": True,
        "sandbox": "read-only",
        "approval_policy": "never",
    }:
        raise MaterialsError("configuration Codex execution contract drifted")
    home_policy = _require_mapping(artifact["provider_home_policy"], "configuration.provider_home_policy")
    _closed(home_policy, _PROVIDER_HOME_POLICY_FIELDS, "configuration.provider_home_policy")
    if home_policy != {"allowed_files": ["auth.json", "config.toml"], "content_status": "excluded"}:
        raise MaterialsError("configuration Provider Home policy drifted")
    try:
        validate_network_policy_record(
            artifact["network_policy"],
            auth_route_contract=auth_route_contract,
        )
    except (TypeError, ValueError) as error:
        raise MaterialsError(str(error)) from error
    if artifact["network_policy_digest"] != network_policy_digest(artifact["network_policy"]):
        raise MaterialsError("configuration network policy digest drifted")
    try:
        validate_egress_guard_record(
            artifact["egress_guard"],
            auth_route_contract=auth_route_contract,
        )
    except (TypeError, ValueError) as error:
        raise MaterialsError(str(error)) from error
    if artifact["egress_guard_digest"] != egress_guard_digest(artifact["egress_guard"]):
        raise MaterialsError("configuration egress guard digest drifted")


def _validate_resource_artifact(value: object) -> None:
    artifact = _require_mapping(value, "contracts.resource.artifact")
    _closed(artifact, _RESOURCE_ARTIFACT_FIELDS, "contracts.resource.artifact")
    if artifact["record_type"] != "stage_d_resource_contract_v1":
        raise MaterialsError("resource artifact record_type is invalid")
    expected = {
        "canary_attempt_cap": 1,
        "canary_model_call_cap": 1,
        "canary_timeout_seconds": 120,
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "trial_timeout_seconds": 900,
        "adapter_stdout_max_bytes": 1048576,
        "adapter_stderr_max_bytes": 1048576,
        "provider_stderr_max_bytes": 65536,
        "prompt_max_bytes": 4194304,
        "response_max_bytes": 262144,
        "provider_home_file_max_bytes": 67108864,
        "provider_home_total_max_bytes": 134217728,
        "retry_same_permit": False,
    }
    for field, expected_value in expected.items():
        if artifact[field] != expected_value:
            raise MaterialsError(f"resource.{field} drifted")
    _validate_token_accounting(artifact["token_accounting"], "contracts.resource.artifact.token_accounting")


def _validate_auth_route_artifact(
    value: object,
    *,
    endpoint_contract: Mapping[str, object],
    configuration_contract: Mapping[str, object],
    identity: Mapping[str, object],
    runtime: Mapping[str, object],
) -> None:
    try:
        route = validate_auth_route_contract(_require_mapping(value, "contracts.auth_route.artifact"))
    except (AuthRouteError, MaterialsError) as error:
        raise MaterialsError("auth route contract is invalid") from error
    endpoint = _require_mapping(endpoint_contract["artifact"], "contracts.endpoint.artifact")
    configuration = _require_mapping(
        configuration_contract["artifact"], "contracts.configuration.artifact"
    )
    provider_home = _require_mapping(runtime["provider_home"], "runtime.provider_home")
    if route["experiment_generation"] != identity["experiment_generation"]:
        raise MaterialsError("auth route generation drifted from identity")
    if route["experiment_generation"] != configuration["experiment_generation"]:
        raise MaterialsError("auth route generation drifted from configuration")
    if route["provider_id"] != endpoint["provider_id"]:
        raise MaterialsError("auth route provider drifted from endpoint")
    if route["endpoint_contract_digest"] != endpoint_contract["digest"]:
        raise MaterialsError("auth route endpoint digest drifted")
    if route["endpoint_contract_digest"] != configuration["endpoint_contract_digest"]:
        raise MaterialsError("auth route endpoint configuration binding drifted")
    if configuration["auth_route_contract_digest"] != route["self_digest"]:
        raise MaterialsError("configuration auth route digest is not bound")
    if route["provider_home_digest"] != runtime["codex_home_digest"]:
        raise MaterialsError("auth route Home digest drifted from runtime")
    if route["provider_home_digest"] != provider_home["digest"]:
        raise MaterialsError("auth route Provider Home digest drifted")


def _validate_contracts(
    value: object,
    *,
    identity: Mapping[str, object],
    runtime: Mapping[str, object],
) -> None:
    contracts = _require_mapping(value, "contracts")
    if set(contracts) != set(_CONTRACT_NAMES):
        raise MaterialsError("contracts must contain endpoint/configuration/resource/auth_route")
    auth_route_contract = _require_mapping(
        contracts["auth_route"], "contracts.auth_route"
    )
    auth_route_artifact = auth_route_contract.get("artifact")
    if auth_route_artifact is None:
        raise MaterialsError("auth route contract is required")
    try:
        normalized_route = validate_auth_route_contract(auth_route_artifact)
    except (AuthRouteError, TypeError, ValueError) as error:
        raise MaterialsError("auth route contract is invalid") from error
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
            if name == "auth_route":
                if digest != _require_mapping(artifact, "contracts.auth_route.artifact").get(
                    "self_digest"
                ):
                    raise MaterialsError("contracts.auth_route.digest does not match route self_digest")
            elif digest != canonical_material_digest(artifact):
                raise MaterialsError(f"contracts.{name}.digest does not match artifact")
            if name == "endpoint":
                _validate_endpoint_artifact(artifact)
            elif name == "configuration":
                _validate_configuration_artifact(
                    artifact,
                    contracts["endpoint"],
                    normalized_route,
                )
            elif name == "resource":
                _validate_resource_artifact(artifact)
    _validate_auth_route_artifact(
        normalized_route,
        endpoint_contract=contracts["endpoint"],
        configuration_contract=contracts["configuration"],
        identity=identity,
        runtime=runtime,
    )


def _validate_identity(value: object) -> None:
    identity = _require_mapping(value, "identity")
    _closed(identity, _IDENTITY_FIELDS, "identity")
    runtime_head = _validate_runtime_implementation_head(identity["runtime_implementation_head"])
    _validate_digest(identity["stage_d_source_digest"], "identity.stage_d_source_digest")
    if identity["stage_d_source_digest"] != _current_stage_d_source_digest():
        raise MaterialsError("identity.stage_d_source_digest is not bound to this checkout")
    if identity["stage_d_source_digest"] != _stage_d_source_digest_at_commit(runtime_head):
        raise MaterialsError("runtime implementation head does not match the declared source digest")
    if identity["reasoning_effort"] != _EXPECTED_REASONING_EFFORT or identity["model"] != _EXPECTED_MODEL:
        raise MaterialsError("identity must target gpt-5.6-sol/high")
    if identity["model_digest_kind"] not in {"immutable-artifact", "route-contract"}:
        raise MaterialsError("identity.model_digest_kind is invalid")
    if identity["suite_generation"] != _EXPECTED_SUITE_GENERATION:
        raise MaterialsError("identity.suite_generation drifted")
    if identity["experiment_generation"] != _EXPECTED_EXPERIMENT_GENERATION:
        raise MaterialsError("identity.experiment_generation drifted")
    if identity["frozen_benchmark_commit"] != _EXPECTED_FROZEN_BENCHMARK:
        raise MaterialsError("identity.frozen_benchmark_commit drifted")


def _validate_token_accounting(value: object, label: str) -> None:
    token = _require_mapping(value, label)
    _closed(token, _TOKEN_FIELDS, label)
    mode = token["mode"]
    if mode == "unavailable":
        if token != {
            "mode": "unavailable",
            "source": "provider-explicit-only",
            "estimation_allowed": False,
            "missing_usage_action": "record-unavailable",
        }:
            raise MaterialsError("unavailable token accounting must not estimate")
        return
    if mode == "measured":
        if token != {
            "mode": "measured",
            "source": "provider-explicit-usage-channel",
            "estimation_allowed": False,
            "missing_usage_action": "stop",
        }:
            raise MaterialsError("measured token accounting requires an explicit usage channel")
        return
    raise MaterialsError("token accounting mode is invalid")


def _validate_approved_argv(
    runtime: Mapping[str, object],
    *,
    auth_route: Mapping[str, object],
    verify_host_artifacts: bool = False,
) -> None:
    """Validate the closed, non-authorizing Sol/high bridge route.

    Draft validation is deliberately credential-free and clone-portable: it
    checks the closed argv shape, route, digest values, and safe path syntax,
    but never opens a host executable or Provider Home.  The live boundary
    must call this function with ``verify_host_artifacts=True`` before any
    external execution; that mode adds strict resolved-path, entity, and
    content-digest checks.
    """

    argv = runtime["approved_argv"]
    if type(argv) is not list or len(argv) != 42:
        raise MaterialsError("runtime.approved_argv must use the closed bridge shape")
    if any(type(item) is not str or not item for item in argv):
        raise MaterialsError("runtime.approved_argv contains an invalid item")
    try:
        route = validate_auth_route_contract(auth_route)
        bridge_runtime = validate_live_bridge_argv(
            argv,
            approved_executable=_EXPECTED_OUTER_EXECUTABLE,
            expected_entrypoint=(
                _REPOSITORY_ROOT / "tools" / "ghb_phase1b" / "codex_bridge.py"
                if verify_host_artifacts
                else Path(argv[1])
            ),
            strict_route=True,
        )
    except (AuthRouteError, BridgeError) as error:
        raise MaterialsError("runtime approved argv Auth Route is invalid") from error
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
    if any(argv_route[field] != route[field] for field in argv_route):
        raise MaterialsError("runtime approved argv Auth Route does not match materials")
    if argv[0] != _EXPECTED_OUTER_EXECUTABLE:
        raise MaterialsError("runtime.approved_argv outer executable drifted")
    bridge = Path(argv[1])
    if (
        not bridge.is_absolute()
        or ".." in bridge.parts
        or not bridge.as_posix().endswith("/tools/ghb_phase1b/codex_bridge.py")
    ):
        raise MaterialsError("runtime.approved_argv bridge path is not structurally source-bound")
    if verify_host_artifacts:
        try:
            bridge_resolved = bridge.resolve(strict=True)
        except OSError as error:
            raise MaterialsError("runtime.approved_argv bridge path cannot be resolved") from error
        if bridge.is_symlink() or bridge_resolved != (
            _REPOSITORY_ROOT / "tools" / "ghb_phase1b" / "codex_bridge.py"
        ).resolve():
            raise MaterialsError("runtime.approved_argv bridge path is not source-bound")
    if argv[2] != "--codex-executable" or not Path(argv[3]).is_absolute():
        raise MaterialsError("runtime.approved_argv Codex executable binding is invalid")
    if not argv[3].endswith(_EXPECTED_CODEX_EXECUTABLE_SUFFIX):
        raise MaterialsError("runtime.approved_argv Codex executable is not the resolved CLI")
    codex_executable = Path(argv[3])
    if ".." in codex_executable.parts:
        raise MaterialsError("runtime.approved_argv Codex executable path is unsafe")
    if verify_host_artifacts and (codex_executable.is_symlink() or not codex_executable.is_file()):
        raise MaterialsError("runtime.approved_argv Codex executable is not a regular file")
    if argv[4] != "--codex-home" or not Path(argv[5]).is_absolute():
        raise MaterialsError("runtime.approved_argv Codex Home binding is invalid")
    codex_home = Path(argv[5])
    if ".." in codex_home.parts:
        raise MaterialsError("runtime.approved_argv Codex Home path is unsafe")
    if codex_home == Path("/"):
        raise MaterialsError("runtime.approved_argv Codex Home is unbounded")
    if verify_host_artifacts:
        if codex_home.is_symlink() or not codex_home.is_dir():
            raise MaterialsError("runtime.approved_argv Codex Home is not a regular directory")
        if codex_home.resolve() == _REPOSITORY_ROOT.resolve():
            raise MaterialsError("runtime.approved_argv Codex Home is unbounded")
    if argv[6] != "--codex-binary-digest" or argv[7] != runtime["codex_binary_digest"]:
        raise MaterialsError("runtime.approved_argv binary digest is not bound")
    if argv[8] != "--codex-home-digest" or argv[9] != runtime["codex_home_digest"]:
        raise MaterialsError("runtime.approved_argv Home digest is not bound")
    if argv[10] != "--timeout-seconds" or argv[11] != _EXPECTED_CANARY_TIMEOUT:
        raise MaterialsError("runtime.approved_argv timeout is not the Canary cap")
    if argv[12] != "--model" or argv[13] != _EXPECTED_MODEL:
        raise MaterialsError("runtime.approved_argv model route drifted")
    if argv[14] != "--reasoning-effort" or argv[15] != _EXPECTED_REASONING_EFFORT:
        raise MaterialsError("runtime.approved_argv reasoning route drifted")
    if runtime["outer_executable_digest"] != _EXPECTED_OUTER_EXECUTABLE_DIGEST:
        raise MaterialsError("runtime outer executable digest drifted")
    if runtime["codex_binary_digest"] != _EXPECTED_CODEX_BINARY_DIGEST:
        raise MaterialsError("runtime Codex binary digest drifted")
    if runtime["codex_home_digest"] != _EXPECTED_CODEX_HOME_DIGEST:
        raise MaterialsError("runtime bounded Home digest drifted")
    provider_home = _require_mapping(runtime["provider_home"], "runtime.provider_home")
    if provider_home["digest"] != runtime["codex_home_digest"]:
        raise MaterialsError("runtime Provider Home digest is not bound to argv")
    if verify_host_artifacts:
        try:
            if digest_codex_binary(Path(argv[3])) != runtime["codex_binary_digest"]:
                raise MaterialsError("runtime Codex executable content digest drifted")
            home_shape = validate_provider_home_shape(codex_home)
            actual_home_files = tuple(home_shape["allowed_files"])
            declared_home_files = tuple(provider_home["allowed_files"])
            if not actual_home_files or any(name not in declared_home_files for name in actual_home_files):
                raise MaterialsError("runtime Provider Home allowlist is not bound to argv")
            if digest_codex_home(codex_home) != runtime["codex_home_digest"]:
                raise MaterialsError("runtime Provider Home content digest drifted")
        except BridgeError as error:
            raise MaterialsError(str(error)) from error
        try:
            digest = digest_codex_binary(Path(argv[0]))
        except BridgeError as error:
            raise MaterialsError(str(error)) from error
        if digest != runtime["outer_executable_digest"]:
            raise MaterialsError("runtime outer executable content digest drifted")


def _validate_runtime(
    value: object,
    *,
    auth_route: Mapping[str, object],
    verify_host_artifacts: bool = False,
) -> None:
    runtime = _require_mapping(value, "runtime")
    _closed(runtime, _RUNTIME_FIELDS, "runtime")
    if runtime["screen_trial_cap"] != 40 or runtime["formal_trial_cap"] != 120:
        raise MaterialsError("Stage-D trial caps drifted")
    if not isinstance(runtime["schedule_digests"], Mapping):
        raise MaterialsError("runtime.schedule_digests must be an object")
    if set(runtime["schedule_digests"]) != _SCHEDULE_FIELDS:
        raise MaterialsError("runtime.schedule_digests fields are not closed")
    for name in ("screen", "formal"):
        _validate_digest(runtime["schedule_digests"].get(name), f"runtime.schedule_digests.{name}")
        if runtime["schedule_digests"][name] != _EXPECTED_SCHEDULE_DIGESTS[name]:
            raise MaterialsError(f"runtime.schedule_digests.{name} is not bound to the frozen schedule")
    for name in ("outer_executable_digest", "codex_binary_digest", "codex_home_digest"):
        _validate_digest(runtime[name], f"runtime.{name}")
    home = _require_mapping(runtime["provider_home"], "runtime.provider_home")
    _closed(home, _PROVIDER_HOME_FIELDS, "runtime.provider_home")
    if home["allowed_files"] != ["auth.json", "config.toml"]:
        raise MaterialsError("runtime.provider_home.allowed_files drifted")
    if home["content_status"] != "excluded":
        raise MaterialsError("Provider Home content must remain excluded")
    _validate_digest(home["digest"], "runtime.provider_home.digest")
    _validate_approved_argv(
        runtime,
        auth_route=auth_route,
        verify_host_artifacts=verify_host_artifacts,
    )
    _validate_token_accounting(runtime["token_accounting"], "runtime.token_accounting")


def _validate_authorization_drafts(value: object) -> None:
    drafts = _require_mapping(value, "authorization_drafts")
    if set(drafts) != set(_AUTH_PHASES):
        raise MaterialsError("authorization_drafts must contain all three phases")
    for phase in _AUTH_PHASES:
        draft = _require_mapping(drafts[phase], f"authorization_drafts.{phase}")
        _closed(draft, _AUTH_FIELDS, f"authorization_drafts.{phase}")
        if draft["authorization_id"] is not None:
            raise MaterialsError("materials draft authorization_id must remain null")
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


def _validate_materials(value: object, *, verify_host_artifacts: bool) -> dict[str, object]:
    """Validate materials, optionally checking host runtime entities."""

    if type(value) is not dict:
        raise MaterialsError("materials input is not exact built-in JSON")
    root = _require_mapping(_snapshot_exact_material_json(value), "materials")
    _closed(root, _TOP_LEVEL_FIELDS, "materials")
    if root["record_type"] != MATERIALS_RECORD_TYPE or root["schema_version"] != MATERIALS_SCHEMA_VERSION:
        raise MaterialsError("materials record type or schema version is invalid")
    if root["status"] != MATERIALS_STATUS:
        raise MaterialsError("materials draft must remain prepared-not-authorized")
    _scan_non_secret(root)
    _validate_identity(root["identity"])
    _validate_contracts(
        root["contracts"],
        identity=_require_mapping(root["identity"], "identity"),
        runtime=_require_mapping(root["runtime"], "runtime"),
    )
    contracts = _require_mapping(root["contracts"], "contracts")
    auth_route_contract = _require_mapping(contracts["auth_route"], "contracts.auth_route")
    auth_route = _require_mapping(
        auth_route_contract["artifact"], "contracts.auth_route.artifact"
    )
    _validate_runtime(
        root["runtime"],
        auth_route=auth_route,
        verify_host_artifacts=verify_host_artifacts,
    )
    _validate_authorization_drafts(root["authorization_drafts"])
    preflight = _require_mapping(root["preflight"], "preflight")
    _closed(preflight, _PREFLIGHT_FIELDS, "preflight")
    if preflight["zero_model_calls"] != 0 or preflight["status"] != "local-only":
        raise MaterialsError("preflight must remain zero-model local-only")
    if not isinstance(preflight["stage_d_tests"], int) or preflight["stage_d_tests"] < 0:
        raise MaterialsError("preflight.stage_d_tests must be a non-negative integer")
    if not isinstance(root["hard_stops"], list) or not root["hard_stops"]:
        raise MaterialsError("hard_stops must be a non-empty list")
    if tuple(root["hard_stops"]) != _EXPECTED_HARD_STOPS:
        raise MaterialsError("hard_stops are not the frozen Stage-D set")
    if any(not isinstance(item, str) or not item for item in root["hard_stops"]):
        raise MaterialsError("hard_stops contains an invalid item")
    return json.loads(canonical_material_bytes(dict(root)).decode("utf-8"))


def validate_materials_draft(value: object) -> dict[str, object]:
    """Validate a non-authorizing, credential-free materials draft."""

    return _validate_materials(value, verify_host_artifacts=False)


def validate_dormant_e4_materials(
    value: object,
    *,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Validate one credential-free e4 runtime draft without host or live reads."""

    try:
        snapshot = _snapshot_exact_material_json(value)
        if type(snapshot) is not dict or set(snapshot) != {
            "authorization_packet",
            "validation_context",
            "route_readiness",
            "readiness_manifest",
        }:
            raise MaterialsError("dormant e4 materials fields are not closed")
        _scan_non_secret(snapshot)
        from .live_boundary import validate_dormant_e4_boundary
        from .readiness_manifest import validate_dormant_e4_readiness_bundle

        boundary = validate_dormant_e4_boundary(
            authorization_packet=snapshot["authorization_packet"],
            validation_context=snapshot["validation_context"],
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
        context = snapshot["validation_context"]
        if type(context) is not dict:
            raise MaterialsError("dormant e4 validation context is invalid")
        bundle = validate_dormant_e4_readiness_bundle(
            route_readiness=snapshot["route_readiness"],
            readiness_manifest=snapshot["readiness_manifest"],
            phase_manifest=context["manifest"],
            authorization_packet=snapshot["authorization_packet"],
        )
        if boundary["execution_locked"] is not True or boundary["permit_issued"] is not False:
            raise MaterialsError("dormant e4 materials unexpectedly authorize execution")
        result = dict(bundle)
        result.update(
            {
                "record_type": "stage_d_dormant_e4_runtime_materials_v1",
                "credential_material": "excluded",
                "provider_evidence_status": "backend-and-epoch-unavailable",
                "claim": "short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity",
                "provider_calls": 0,
                "credentials_read": False,
                "current_pass": False,
                "status": "prepared-not-authorized",
                "execution_locked": True,
            }
        )
        result["self_digest"] = canonical_material_digest(result)
        return result
    except MaterialsError:
        raise
    except Exception:
        raise MaterialsError("dormant e4 materials are invalid") from None


def validate_materials_runtime(value: object) -> dict[str, object]:
    """Validate materials against the current host before live execution.

    This function is intentionally separate from the tracked draft validator.
    Callers must explicitly opt into host executable/Home reads at the live
    boundary; test receipts and independent source reviews must not call it.
    """

    return _validate_materials(value, verify_host_artifacts=True)


def validate_operator_materials(
    value: object, *, authorization_phase: str
) -> dict[str, object]:
    """Validate host materials for an enabled operator execution phase."""

    if type(authorization_phase) is str and authorization_phase == "formal":
        raise MaterialsError(FORMAL_EXECUTION_DENIAL)
    if type(authorization_phase) is not str or authorization_phase not in {
        "canary",
        "screen",
    }:
        raise MaterialsError("operator authorization phase is invalid")
    return _validate_materials(value, verify_host_artifacts=True)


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
    "validate_dormant_e4_materials",
    "validate_operator_materials",
    "validate_materials_runtime",
]
