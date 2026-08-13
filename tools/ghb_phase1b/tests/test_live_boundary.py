from __future__ import annotations

import hashlib
import inspect
import json
import subprocess
import tempfile
from functools import lru_cache
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
from pathlib import Path
from typing import Mapping, get_type_hints

from tools.ghb_phase1b.auth_route import (
    build_historical_e3_auth_route_contract_v1 as build_auth_route_contract,
)
from tools.ghb_phase1b.authorization import AuthorizationError, authorization_scope_digest
from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentError,
    AuthorityDeploymentContract,
    E4PhasePermit,
    _TestCompletionAuthority,
    build_authority_probe_result,
    build_observation_leaf,
)
from tools.ghb_phase1b.codex_bridge import BRIDGE_MODEL, BRIDGE_REASONING_EFFORT
from tools.ghb_phase1b.frozen_inputs import FrozenInputs
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.live_boundary import (
    LiveBoundaryError,
    authorize_live_run,
    validate_canary_prelive_review,
    validate_dormant_e4_boundary,
    validate_e4_boundary_candidate_v2,
    validate_historical_e3_live_boundary_v1 as validate_live_boundary,
)
from tools.ghb_phase1b.manifest import build_stage_d_manifest, canonical_runtime_artifact_digest
from tools.ghb_phase1b.sandbox_runtime import ReadScopeProbeResult
from tools.ghb_phase1b.generation_contract import E3_SOL_HIGH_GENERATION
from tools.ghb_phase1b.network_policy import network_policy_digest, network_policy_record
from tools.ghb_phase1b.egress_guard import egress_guard_digest, egress_guard_record
from tools.ghb_phase1b.external_execution_lock import ExternalExecutionLockError
from tools.ghb_phase1b.tests.test_authorization_packet import (
    DORMANT_E4_VERIFICATION_TIME,
    _dormant_packet_case,
)


def _digest(letter: str) -> str:
    return "sha256:" + letter * 64


AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)


class _BehaviorString(str):
    marker = "live-attacker-controlled-text-must-not-leak"

    def __new__(cls, underlying: str, spoofed: str) -> _BehaviorString:
        value = super().__new__(cls, underlying)
        value.spoofed = spoofed
        value.callback_count = 0
        return value

    def __str__(self) -> str:
        self.callback_count += 1
        return self.spoofed

    def __eq__(self, other: object) -> bool:
        self.callback_count += 1
        return self.spoofed == other

    def __ne__(self, other: object) -> bool:
        self.callback_count += 1
        return self.spoofed != other

    __hash__ = str.__hash__


class _ThrowingString(str):
    marker = "nested-live-attacker-exception-must-not-leak"

    def __new__(cls, underlying: str) -> _ThrowingString:
        value = super().__new__(cls, underlying)
        value.callback_count = 0
        return value

    def __str__(self) -> str:
        self.callback_count += 1
        raise RuntimeError(self.marker)

    def __eq__(self, other: object) -> bool:
        return str(self) == other

    def __ne__(self, other: object) -> bool:
        return str(self) != other

    __hash__ = str.__hash__


class _BehaviorMapping(dict[str, object]):
    marker = "nested-mapping-callback-must-not-run"

    def __init__(self, value: dict[str, object]) -> None:
        super().__init__(value)
        self.callback_count = 0

    def __eq__(self, other: object) -> bool:
        self.callback_count += 1
        return True

    def __ne__(self, other: object) -> bool:
        self.callback_count += 1
        return False


def _auth_route(endpoint_digest: str, home_digest: str) -> dict[str, object]:
    return build_auth_route_contract(
        provider_id="openai",
        endpoint_contract_digest=endpoint_digest,
        auth_metadata={
            "record_type": "stage_d_codex_auth_metadata_v1",
            "auth_contract_id": "codex-cli-0.146.0-chatgpt",
            "auth_mode": "chatgpt",
            "auth_metadata_digest": AUTH_METADATA_DIGEST,
        },
        provider_home_digest=home_digest,
    )


def _runtime_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def _fresh_attestation_window() -> tuple[str, str]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return (
        (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        (now + timedelta(minutes=55)).isoformat().replace("+00:00", "Z"),
    )


def _review_record_digest() -> str:
    body = {
        "record_type": "stage_d_prelive_review",
        "suite_generation": "ghb-calibration-v2-g10",
        "verdict": "PASS",
        "unresolved_findings": [],
        "global_m0_independent_established": True,
        "attestation_allowed": True,
        "phase1b_ready": False,
        "review_digest": _digest("b"),
        "attestation_digest": _digest("d"),
        "verified_result_digest": _digest("c"),
        "reviewer_identity": "independent-reviewer",
        "stage_d_source_digest": stage_d_source_digest(Path.cwd()),
    }
    payload = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


@lru_cache(maxsize=1)
def _authority_bundle() -> tuple[dict[str, object], dict[str, object]]:
    digest = _digest("a")
    contract_value = {
        "record_type": "stage-d-authority-deployment-contract-v1",
        "schema_version": 1,
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "socket_path": "/run/ghb-stage-d/completion-authority.sock",
        "ledger_path": "/var/lib/ghb-stage-d/completion-authority/ledger.jsonl",
        "key_id_path": "/etc/ghb-stage-d/completion-authority.key-id",
        "service_uid_path": "/etc/ghb-stage-d/completion-authority.service.uid",
        "service_gid_path": "/etc/ghb-stage-d/completion-authority.service.gid",
        "client_uid_path": "/etc/ghb-stage-d/completion-authority.client.uid",
        "client_gid_path": "/etc/ghb-stage-d/completion-authority.client.gid",
        "socket_gid_path": "/etc/ghb-stage-d/completion-authority.socket-gid",
        "service_uid": 2000,
        "service_gid": 2000,
        "client_uid": 1000,
        "client_gid": 1000,
        "socket_access_gid": 1000,
        "socket_mode": "0660",
        "key_id": digest,
        "ledger_record_type": "ghb-authority-ledger-event-v1",
        "digest": "",
    }
    contract = AuthorityDeploymentContract.from_mapping(contract_value)
    execution_id = "test-authority-0001"
    raw_root = Path(tempfile.mkdtemp(prefix="ghb-authority-facts-"))

    def leaf(
        name: str,
        facts: dict[str, object],
        *,
        rejection: bool = False,
        source: str = "live-authority",
        captured_by: str = "authority-probe-host",
    ) -> dict[str, object]:
        evidence = {
            "kind": f"test-{name}",
            "observed": True,
            "execution_id": execution_id,
            "captured_by": captured_by,
            "fact_record_type": "stage-d-authority-raw-fact-v1",
            "facts": facts,
            "fact_digest": "sha256:" + hashlib.sha256(
                json.dumps(facts, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        }
        raw_body = {
            "record_type": "stage-d-authority-raw-fact-v1",
            "name": name,
            "execution_id": execution_id,
            "captured_by": captured_by,
            "facts": facts,
        }
        raw_digest = "sha256:" + hashlib.sha256(
            json.dumps(raw_body, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        suffix = "-rejection" if rejection else "-step"
        raw_path = raw_root / f"{name}{suffix}.json"
        raw_path.write_text(
            json.dumps({**raw_body, "digest": raw_digest}, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        evidence["raw_fact_path"] = str(raw_path)
        evidence["raw_fact_digest"] = raw_digest
        return build_observation_leaf(
            name=name,
            outcome="pass",
            source=source,
            evidence=evidence,
            rejection=rejection,
        )

    steps = {
        "probe": leaf("probe", {
            "socket_uid": 2000, "socket_gid": 1000, "socket_mode": "0660",
            "peer_uid": 2000, "peer_gid": 2000, "client_uid": 1000,
            "client_gid": 1000, "pid": 1, "exit_code": 0, "request_count": 1,
        }),
        "prepare_commit_verify": leaf("prepare_commit_verify", {
            "prepare_request_digest": digest, "commit_request_digest": digest,
            "verify_request_digest": digest, "ledger_before_digest": digest,
            "ledger_after_digest": digest, "signature_verified": True,
        }),
        "prepare_abort": leaf("prepare_abort", {
            "prepare_request_digest": digest, "abort_request_digest": digest,
            "ledger_before_digest": digest, "ledger_after_digest": digest,
            "aborted": True,
        }),
        "restart_replay": leaf("restart_replay", {
            "restart_instance_id": "authority-restart-1", "ledger_before_digest": digest,
            "ledger_after_digest": digest, "replay_rejected": True, "exit_code": 0,
        }),
    }
    cases = (
        "wrong_service_uid", "wrong_socket_access_gid", "wrong_client_uid",
        "wrong_client_gid", "wrong_key_pin", "writable_pin", "socket_mode_not_0660",
        "replaceable_parent", "ledger_chain_drift", "restart_replay",
    )
    matrix = {
        case: leaf(case, {
            "case": case, "request_digest": digest, "reason_code": "rejected",
            "attempted": True, "accepted": False,
        }, rejection=True, source="operator-observed", captured_by="operator-verifier") for case in cases
    }
    evidence = build_authority_probe_result(
        contract_digest=contract.digest(),
        observed_external_process=True,
        steps=steps,
        rejection_matrix=matrix,
        contract=contract,
        operator_observation_digest=digest,
    )
    evidence_body = {
        key: value for key, value in evidence.items()
        if key not in {"digest", "operator_attestation"}
    }
    issued_at_utc, expires_at_utc = _fresh_attestation_window()
    evidence["operator_attestation"] = {
        "record_type": "stage-d-authority-attestation-v1",
        "schema_version": 1,
        "authority_id": contract.as_mapping()["authority_id"],
        "algorithm": contract.as_mapping()["algorithm"],
        "key_id": contract.key_id,
        "contract_digest": contract.digest(),
        "evidence_body_digest": "sha256:" + hashlib.sha256(
            json.dumps(evidence_body, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "source_digest": stage_d_source_digest(Path.cwd()),
        "runtime_commit": _runtime_commit(),
        "issued_at_utc": issued_at_utc,
        "expires_at_utc": expires_at_utc,
        "ledger_head": digest,
        "challenge": "1" * 64,
        "signature": "f" * 64,
    }
    evidence["digest"] = "sha256:" + hashlib.sha256(
        json.dumps(
            {key: value for key, value in evidence.items() if key != "digest"},
            sort_keys=True, separators=(",", ":"),
        ).encode()
    ).hexdigest()
    return contract.as_mapping(), evidence


def _frozen() -> FrozenInputs:
    return FrozenInputs(
        generation="ghb-calibration-v2-g10",
        implementation_commit="0" * 40,
        handoff_archive_digest=_digest("a"),
        review_digest=_digest("b"),
        result_digest=_digest("c"),
        attestation_digest=_digest("d"),
    )


def _packet() -> dict[str, object]:
    digest = _digest("e")
    authority_contract, authority_evidence = _authority_bundle()
    source_digest = stage_d_source_digest(Path.cwd())
    bridge = str(Path.cwd() / "tools" / "ghb_phase1b" / "codex_bridge.py")
    provider_observation = {
        "provider_epoch": {
            "availability": "unavailable",
            "value": None,
            "source": "openai-public-surface-does-not-expose-immutable-epoch",
        },
        "catalog_snapshot": {
            "availability": "operator_observed",
            "id": None,
            "digest": digest,
            "observed_at_utc": "2026-08-04T09:26:57Z",
            "source": "operator-observed",
        },
    }
    endpoint_artifact = {
        "record_type": "stage_d_endpoint_contract_v2",
        "endpoint": "approved-endpoint",
        "protocol": "stage-d-bridge-v1",
        "provider_id": "openai",
        "provider_observation": provider_observation,
        "profile_validity": {
            "valid_from_utc": "2026-08-04T00:00:00Z",
            "expires_at_utc": "2027-08-04T00:00:00Z",
            "semantics": "local-profile-administrative-window",
        },
        "credential_material": "excluded",
    }
    endpoint_digest = canonical_runtime_artifact_digest(endpoint_artifact)
    home_digest = _digest("f")
    route = _auth_route(endpoint_digest, home_digest)
    policy = network_policy_record(auth_route_contract=route)
    guard = egress_guard_record(auth_route_contract=route)
    configuration_artifact = {
        "record_type": "stage_d_configuration_contract_v1",
        "experiment_generation": E3_SOL_HIGH_GENERATION,
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "endpoint_contract_digest": endpoint_digest,
        "auth_route_contract_digest": route["self_digest"],
        "argv_mode": "closed",
        "codex_exec": {
            "ignore_user_config": True,
            "ephemeral": True,
            "skip_git_repo_check": True,
            "sandbox": "read-only",
            "approval_policy": "never",
        },
        "outer_sandbox": "bubblewrap-read-scope-v1",
        "environment_allowlist": [],
        "provider_home_policy": {
            "allowed_files": ["auth.json", "config.toml"],
            "content_status": "excluded",
        },
        "network_policy": policy,
        "network_policy_digest": network_policy_digest(policy),
        "egress_guard": guard,
        "egress_guard_digest": egress_guard_digest(guard),
    }
    resource_artifact = {
        "record_type": "stage_d_resource_contract_v1",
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
        "token_accounting": {
            "mode": "unavailable",
            "source": "provider-explicit-only",
            "estimation_allowed": False,
            "missing_usage_action": "record-unavailable",
        },
    }
    value = {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
            "experiment_generation": E3_SOL_HIGH_GENERATION,
        "approved_executable": "/usr/bin/python3",
        "outer_executable_digest": digest,
        "approved_argv": [
            "/usr/bin/python3",
            bridge,
            "--codex-executable",
            "/opt/codex",
            "--codex-home",
            "/opt/codex-home",
            "--codex-binary-digest",
            digest,
            "--codex-home-digest",
            home_digest,
            "--model",
            "gpt-5.6-sol",
            "--reasoning-effort",
            "high",
            "--timeout-seconds",
            "120",
            "--experiment-generation",
            str(route["experiment_generation"]),
            "--provider-id",
            str(route["provider_id"]),
            "--endpoint-contract-digest",
            str(route["endpoint_contract_digest"]),
            "--auth-mode",
            str(route["auth_mode"]),
            "--auth-metadata-digest",
            str(route["auth_metadata_digest"]),
            "--provider-home-digest",
            str(route["provider_home_digest"]),
            "--connect-host",
            str(route["connect_host"]),
            "--connect-port",
            str(route["connect_port"]),
            "--sni-host",
            str(route["sni_host"]),
            "--path-observation",
            str(route["path_observation"]),
            "--path-enforced",
            "false",
            "--credential-material",
            str(route["credential_material"]),
            "--auth-route-contract-digest",
            str(route["self_digest"]),
        ],
        "requested_model": "gpt-5.6-sol",
        "accepted_model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "endpoint": "approved-endpoint",
        "provider_observation": provider_observation,
        "model_digest": digest,
        "model_digest_kind": "immutable-artifact",
        "endpoint_digest": endpoint_digest,
        "configuration_digest": canonical_runtime_artifact_digest(configuration_artifact),
        "resource_contract_digest": canonical_runtime_artifact_digest(resource_artifact),
        "codex_binary_digest": digest,
        "codex_home_digest": home_digest,
        "auth_mode": route["auth_mode"],
        "auth_metadata_digest": route["auth_metadata_digest"],
        "provider_home_digest": route["provider_home_digest"],
        "auth_route_contract_digest": route["self_digest"],
        "stage_d_source_digest": source_digest,
        "stage_d_prelive_review_digest": _review_record_digest(),
        "authority_deployment_contract_digest": authority_contract["digest"],
        "authority_deployment_evidence_digest": authority_evidence["digest"],
        "token_accounting": "unavailable",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "authorization_id": "approval-1",
        "authorization_phase": "canary",
        "authorization_valid_from_utc": (datetime.now(timezone.utc) - timedelta(minutes=5)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "authorization_expires_at_utc": (datetime.now(timezone.utc) + timedelta(hours=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "authorization_scope_digest": _digest("9"),
        "single_use_nonce": "nonce-stage-d-live-boundary-1",
        "replay_registry_path": "/tmp/ghb-test-nonce-registry/live-boundary.used",
        "predecessor_receipt_digest": None,
        "predecessor_review_digest": None,
        "user_authorized": True,
    }
    value["authorization_scope_digest"] = authorization_scope_digest(value)
    return value


def _runtime_artifacts() -> dict[str, object]:
    authority_contract, authority_evidence = _authority_bundle()
    packet = _packet()
    route = _auth_route(
        str(packet["endpoint_digest"]), str(packet["codex_home_digest"])
    )
    artifacts = {
        "endpoint": {
            "record_type": "stage_d_endpoint_contract_v2",
            "endpoint": "approved-endpoint",
            "protocol": "stage-d-bridge-v1",
            "provider_id": "openai",
            "provider_observation": packet["provider_observation"],
            "profile_validity": {
                "valid_from_utc": "2026-08-04T00:00:00Z",
                "expires_at_utc": "2027-08-04T00:00:00Z",
                "semantics": "local-profile-administrative-window",
            },
            "credential_material": "excluded",
        },
        "configuration": {
            "record_type": "stage_d_configuration_contract_v1",
            "experiment_generation": E3_SOL_HIGH_GENERATION,
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "endpoint_contract_digest": "placeholder",
            "auth_route_contract_digest": "placeholder",
            "argv_mode": "closed",
            "codex_exec": {
                "ignore_user_config": True,
                "ephemeral": True,
                "skip_git_repo_check": True,
                "sandbox": "read-only",
                "approval_policy": "never",
            },
            "outer_sandbox": "bubblewrap-read-scope-v1",
            "environment_allowlist": [],
            "provider_home_policy": {
                "allowed_files": ["auth.json", "config.toml"],
                "content_status": "excluded",
            },
            "network_policy": network_policy_record(auth_route_contract=route),
            "network_policy_digest": network_policy_digest(
                network_policy_record(auth_route_contract=route)
            ),
            "egress_guard": egress_guard_record(auth_route_contract=route),
            "egress_guard_digest": egress_guard_digest(
                egress_guard_record(auth_route_contract=route)
            ),
        },
        "resource": {
            "record_type": "stage_d_resource_contract_v1",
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
            "token_accounting": {
                "mode": "unavailable",
                "source": "provider-explicit-only",
                "estimation_allowed": False,
                "missing_usage_action": "record-unavailable",
            },
        },
        "auth_route": {},
        "authority": {
            "contract": authority_contract,
            "evidence": authority_evidence,
        },
    }
    artifacts["configuration"]["endpoint_contract_digest"] = canonical_runtime_artifact_digest(artifacts["endpoint"])
    artifacts["auth_route"] = route
    artifacts["configuration"]["auth_route_contract_digest"] = artifacts["auth_route"]["self_digest"]
    return artifacts


def _manifest(packet: dict[str, object]) -> dict[str, object]:
    return build_stage_d_manifest(
        frozen=_frozen(),
        experiment_generation=str(packet["experiment_generation"]),
        model=str(packet["accepted_model"]),
        model_digest=str(packet["model_digest"]),
        endpoint_digest=str(packet["endpoint_digest"]),
        configuration_digest=str(packet["configuration_digest"]),
        provider_observation=packet["provider_observation"],
        resource_contract_digest=str(packet["resource_contract_digest"]),
        reasoning_effort=str(packet["reasoning_effort"]),
        outer_executable_digest=str(packet["outer_executable_digest"]),
        codex_binary_digest=str(packet["codex_binary_digest"]),
        codex_home_digest=str(packet["codex_home_digest"]),
        auth_mode=str(packet["auth_mode"]),
        auth_metadata_digest=str(packet["auth_metadata_digest"]),
        provider_home_digest=str(packet["provider_home_digest"]),
        auth_route_contract_digest=str(packet["auth_route_contract_digest"]),
        stage_d_source_digest=str(packet["stage_d_source_digest"]),
        stage_d_prelive_review_digest=str(packet["stage_d_prelive_review_digest"]),
        authority_deployment_contract_digest=str(packet["authority_deployment_contract_digest"]),
        authority_deployment_evidence_digest=str(packet["authority_deployment_evidence_digest"]),
        model_digest_kind=str(packet["model_digest_kind"]),
    )


def _review() -> dict[str, object]:
    return {
        "record_type": "stage_c_global_m0_review",
        "suite_generation": "ghb-calibration-v2-g10",
        "verdict": "PASS",
        "unresolved_findings": [],
        "global_m0_independent_established": True,
        "attestation_allowed": True,
        "phase1b_ready": False,
        "review_digest": _digest("b"),
        "attestation_digest": _digest("d"),
        "verified_result_digest": _digest("c"),
        "reviewer_identity": "independent-reviewer",
        "record_type": "stage_d_prelive_review",
        "review_record_digest": _review_record_digest(),
        "stage_d_source_digest": stage_d_source_digest(Path.cwd()),
    }


def _composite_review() -> dict[str, object]:
    digest = _digest("d")
    runtime_record = {
        "record_type": "stage_d_source_bound_prelive_review_v1",
        "reviewer_id": "independent-runtime-reviewer",
        "reviewed_head": "a" * 40,
        "runtime_head": "b" * 40,
        "source_digest": _digest("a"),
        "verdict": "PASS",
        "scope": ["stage-d-runtime-closure"],
        "model_calls": 0,
        "credentials_read": False,
        "permit_generated": False,
        "authorization_generated": False,
        "attestation_generated": False,
        "non_authorizing": True,
        "phase1b_readiness": {
            "status": "canary-packet-preparation-only",
            "can_prepare_single_use_canary_packet": True,
            "can_authorize_or_run_canary": False,
            "screen_formal": "hard-blocked",
        },
        "evidence": {
            "template_status": "prepared-not-authorized",
            "template_source_digest_matches": True,
            "zero_model_tests": {"passed": 199, "failed": 0},
        },
        "limitations": ["runtime-only review"],
    }
    runtime_record_digest = "sha256:" + hashlib.sha256(
        json.dumps(runtime_record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    return {
        "record_type": "stage_d_canary_composite_handoff_v1",
        "status": "draft-non-authorizing",
        "suite_generation": "ghb-calibration-v2-g10",
        "handoff_head": "e" * 40,
        "legacy_g10_evidence": {
            "scope": "frozen-g10-task79-only",
            "implementation_commit": "f" * 40,
            "handoff_archive_digest": digest,
            "global_m0_review_digest": digest,
            "verified_result_digest": digest,
            "local_unsigned_attestation_digest": digest,
            "attestation_rebuild_review_file_digest": digest,
            "rebuild_review_verdict": "PASS",
            "phase1b_ready": False,
        },
        "runtime_safety_review": {
            "reviewed_handoff_head": "a" * 40,
            "runtime_head": "b" * 40,
            "source_digest": _digest("a"),
            "review_record_digest": runtime_record_digest,
            "verdict": "PASS",
            "scope": "local-runtime-boundary-only",
        },
        "runtime_safety_review_record": runtime_record,
        "claims": {
            "legacy_g10_m0_inherited": True,
            "new_global_m0_established": False,
            "new_attestation_issued_or_allowed": False,
            "canary_packet_preparation_only": True,
            "canary_authorized": False,
            "screen_authorized": False,
            "formal_authorized": False,
            "production_authorized": False,
        },
        "model_calls": 0,
        "credentials_read": False,
        "permit_generated": False,
        "limitations": ["predecessor evidence is not current M0"],
    }


class LiveBoundaryTests(unittest.TestCase):
    def test_live_boundary_revalidates_current_anchor_before_sealing_permit(self) -> None:
        from tools.ghb_phase1b import live_boundary as boundary_module

        public = getattr(boundary_module, "authorize_e4_first_reservation", None)
        private = getattr(
            boundary_module, "_authorize_e4_first_reservation_for_test", None
        )
        self.assertTrue(callable(public), "missing e4 first-reservation live entry")
        self.assertTrue(callable(private), "missing private e4 live test seam")
        self.assertEqual(
            tuple(inspect.signature(public).parameters),
            ("authorization_packet", "validation_context"),
        )
        self.assertEqual(
            tuple(inspect.signature(private).parameters),
            (
                "authorization_packet",
                "validation_context",
                "fixed_root",
                "authority",
                "now_utc",
                "allow_test_seam",
            ),
        )
        self.assertEqual(
            get_type_hints(public),
            {
                "authorization_packet": Mapping[str, object],
                "validation_context": Mapping[str, object],
                "return": E4PhasePermit,
            },
        )
        self.assertEqual(
            get_type_hints(private),
            {
                "authorization_packet": Mapping[str, object],
                "validation_context": Mapping[str, object],
                "fixed_root": Path,
                "authority": _TestCompletionAuthority,
                "now_utc": datetime,
                "allow_test_seam": object,
                "return": E4PhasePermit,
            },
        )
        packet, context, _scope = _dormant_packet_case("canary")
        for forbidden in (
            "fixed_root", "authority", "now_utc", "head", "digest", "verifier",
            "callback",
        ):
            with self.subTest(forbidden=forbidden), self.assertRaises(TypeError):
                public(
                    authorization_packet=packet,
                    validation_context=context,
                    **{forbidden: object()},
                )
        with tempfile.TemporaryDirectory() as raw:
            fixed_root = Path(raw)
            fixed_root.chmod(0o700)
            authority_root = fixed_root / "authority"
            authority_root.mkdir(mode=0o700)
            fake = _TestCompletionAuthority(authority_root)
            effects = {"verify": 0, "seal": 0, "ledger": 0}

            def unavailable(**_values: object) -> object:
                effects["verify"] += 1
                raise AuthorityDeploymentError("unavailable")

            def forbidden_seal(**_values: object) -> object:
                effects["seal"] += 1
                raise AssertionError("seal ran after unavailable verifier")

            with mock.patch.object(
                boundary_module,
                "_verify_current_e4_external_execution_anchor_for_test",
                side_effect=unavailable,
            ), mock.patch.object(
                boundary_module,
                "_issue_e4_first_reservation_permit_for_test",
                side_effect=forbidden_seal,
            ):
                with self.assertRaises(LiveBoundaryError):
                    private(
                        authorization_packet=packet,
                        validation_context=context,
                        fixed_root=fixed_root,
                        authority=fake,
                        now_utc=DORMANT_E4_VERIFICATION_TIME,
                        allow_test_seam=True,
                    )
            self.assertEqual(effects, {"verify": 1, "seal": 0, "ledger": 0})
        with mock.patch.object(
            boundary_module, "configured_e4_fixed_root"
        ) as root_provider, mock.patch.object(
            boundary_module, "verify_current_e4_external_execution_anchor"
        ) as verifier, mock.patch.object(
            boundary_module, "issue_e4_first_reservation_permit"
        ) as seal:
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                public(authorization_packet=packet, validation_context=context)
            root_provider.assert_not_called()
            verifier.assert_not_called()
            seal.assert_not_called()

    def test_public_live_boundary_selector_is_exact_e4_v2(self) -> None:
        from tools.ghb_phase1b import live_boundary as boundary_module

        self.assertIs(
            boundary_module.validate_live_boundary,
            boundary_module.validate_historical_e3_live_boundary_v1,
        )

    def test_historical_boundary_ignores_all_public_aliases_and_rejects_e4_schema(self) -> None:
        from tools.ghb_phase1b import live_boundary as boundary_module

        historical = getattr(
            boundary_module, "validate_historical_e3_live_boundary_v1", None
        )
        self.assertTrue(callable(historical), "missing exact historical live-boundary API")
        packet = _packet()
        manifest = _manifest(packet)
        poisons = {
            "validate_authorization_packet": mock.Mock(
                side_effect=AssertionError("historical boundary called public packet validator")
            ),
            "validate_manifest": mock.Mock(
                side_effect=AssertionError("historical boundary called public manifest validator")
            ),
            "build_auth_route_contract": mock.Mock(
                side_effect=AssertionError("historical boundary called public route builder")
            ),
            "validate_auth_route_contract": mock.Mock(
                side_effect=AssertionError("historical boundary called public route validator")
            ),
        }
        with mock.patch.multiple(boundary_module, create=True, **poisons):
            result = historical(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )
        self.assertEqual(result["experiment_generation"], E3_SOL_HIGH_GENERATION)
        e4_packet, e4_context, e4_scope = _dormant_packet_case("screen")
        self.assertEqual(
            validate_e4_boundary_candidate_v2(
                authorization_packet=e4_packet,
                validation_context=e4_context,
                expected_authorization_scope_digest=e4_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )["experiment_generation"],
            "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        )
        with self.assertRaises(LiveBoundaryError):
            historical(
                manifest=e4_context["manifest"],
                authorization_packet=e4_packet,
                adapter_argv=(),
            )

    def test_e4_first_reservation_boundary_calls_authorization_first(self) -> None:
        from tools.ghb_phase1b import live_boundary

        permit = object()
        with mock.patch(
            "tools.ghb_phase1b.authorization.validate_e4_first_reservation_permit",
            return_value=permit,
        ) as validate:
            self.assertIs(live_boundary.validate_e4_first_reservation_permit(permit), permit)
        validate.assert_called_once_with(permit)

    def setUp(self) -> None:
        self._auth_metadata_patch = mock.patch(
            "tools.ghb_phase1b.live_boundary.read_auth_metadata",
            return_value={
                "record_type": "stage_d_codex_auth_metadata_v1",
                "auth_contract_id": "codex-cli-0.146.0-chatgpt",
                "auth_mode": "chatgpt",
                "auth_metadata_digest": AUTH_METADATA_DIGEST,
            },
        )
        self._auth_metadata_patch.start()
        self.addCleanup(self._auth_metadata_patch.stop)

    def test_live_admission_failure_code_registry_is_closed_and_message_compatible(self) -> None:
        error = LiveBoundaryError("unchanged message", failure_code="manifest_invalid")
        self.assertEqual(str(error), "unchanged message")
        self.assertEqual(error.failure_code, "manifest_invalid")
        with self.assertRaisesRegex(ValueError, "failure code is not registered"):
            LiveBoundaryError("message", failure_code="invented")

    def test_canary_prelive_review_accepts_runtime_only_pass_without_m0_claim(self) -> None:
        review = {
            "record_type": "stage_d_source_bound_prelive_review_v1",
            "reviewer_id": "independent-reviewer",
            "reviewed_head": "e" * 40,
            "runtime_head": "f" * 40,
            "source_digest": _digest("a"),
            "verdict": "PASS",
            "scope": ["stage-d-runtime-closure"],
            "model_calls": 0,
            "credentials_read": False,
            "permit_generated": False,
            "authorization_generated": False,
            "attestation_generated": False,
            "non_authorizing": True,
            "phase1b_readiness": {
                "status": "canary-packet-preparation-only",
                "can_prepare_single_use_canary_packet": True,
                "can_authorize_or_run_canary": False,
                "screen_formal": "hard-blocked",
            },
            "evidence": {
                "worktree_clean": True,
                "runtime_diff_from_runtime_head": False,
                "template_status": "prepared-not-authorized",
                "template_source_digest_matches": True,
                "zero_model_tests": {"passed": 193, "failed": 0},
            },
            "limitations": [],
        }
        result = validate_canary_prelive_review(review, stage_digest=_digest("a"))
        self.assertEqual(result["record_type"], "stage_d_source_bound_prelive_review_v1")
        self.assertTrue(result["canary_only"])
        self.assertFalse(result["attestation_allowed"])

    def test_canary_composite_handoff_inherits_no_new_m0_or_attestation(self) -> None:
        review = _composite_review()
        result = validate_canary_prelive_review(review, stage_digest=_digest("a"))
        self.assertEqual(result["record_type"], "stage_d_canary_composite_handoff_v1")
        self.assertTrue(result["canary_only"])
        self.assertFalse(result["global_m0_independent_established"])
        self.assertFalse(result["attestation_allowed"])

    def test_canary_composite_claim_drift_is_rejected(self) -> None:
        review = _composite_review()
        review["claims"] = {**review["claims"], "canary_authorized": True}
        with self.assertRaises(LiveBoundaryError):
            validate_canary_prelive_review(review, stage_digest=_digest("a"))

    def test_runtime_only_review_uses_canary_preflight_without_inheriting_stage_c_m0(
        self,
    ) -> None:
        packet = _packet()
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_historical_e3_manifest_v1"
        ) as downstream, self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
            )
        downstream.assert_not_called()

    def test_valid_packet_manifest_and_argv_are_bound(self) -> None:
        packet = _packet()
        result = validate_live_boundary(
            manifest=_manifest(packet),
            authorization_packet=packet,
            adapter_argv=tuple(packet["approved_argv"]),
        )
        self.assertEqual(result["authorization_id"], "approval-1")
        self.assertEqual(result["trial_cap"], 120)
        self.assertEqual(result["experiment_generation"], packet["experiment_generation"])
        self.assertEqual(result["model"], packet["accepted_model"])
        self.assertEqual(result["model_digest_kind"], "immutable-artifact")
        for field in (
            "auth_mode",
            "auth_metadata_digest",
            "provider_home_digest",
            "auth_route_contract_digest",
        ):
            with self.subTest(field=field):
                self.assertEqual(result[field], packet[field])

    def test_packet_manifest_auth_route_field_drift_is_rejected(self) -> None:
        mutations = {
            "auth_mode": "api_key",
            "auth_metadata_digest": _digest("1"),
            "provider_home_digest": _digest("2"),
            "auth_route_contract_digest": _digest("3"),
        }
        packet = _packet()
        for field, replacement in mutations.items():
            manifest = _manifest(packet)
            manifest[field] = replacement
            with self.subTest(field=field), mock.patch(
                "tools.ghb_phase1b.live_boundary.validate_historical_e3_manifest_v1"
            ), self.assertRaises(LiveBoundaryError):
                validate_live_boundary(
                    manifest=manifest,
                    authorization_packet=packet,
                    adapter_argv=tuple(packet["approved_argv"]),
                )

    def test_live_boundary_rejects_behavior_bearing_packet_route_scalars(self) -> None:
        valid = _packet()
        attacks = (
            (
                "experiment_generation",
                "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
                valid["experiment_generation"],
            ),
            ("codex_home_digest", _digest("0"), valid["codex_home_digest"]),
            (
                "auth_route_contract_digest",
                _digest("1"),
                valid["auth_route_contract_digest"],
            ),
        )
        for field, underlying, spoofed in attacks:
            packet = _packet()
            hostile = _BehaviorString(str(underlying), str(spoofed))
            packet[field] = hostile
            packet["authorization_scope_digest"] = authorization_scope_digest(packet)
            with self.subTest(field=field):
                with self.assertRaises(LiveBoundaryError) as captured:
                    validate_live_boundary(
                        manifest=_manifest(valid),
                        authorization_packet=packet,
                        adapter_argv=tuple(packet["approved_argv"]),
                    )
                self.assertEqual(
                    str(captured.exception), f"authorization.{field} must be a string"
                )
                self.assertNotIn(_BehaviorString.marker, str(captured.exception))
                self.assertEqual(hostile.callback_count, 0)

    def test_live_boundary_compares_the_normalized_manifest_snapshot(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        observation = json.loads(json.dumps(manifest["provider_observation"]))
        observation["catalog_snapshot"]["digest"] = _digest("0")
        hostile = _BehaviorMapping(observation)
        manifest["provider_observation"] = hostile

        with self.assertRaises(LiveBoundaryError) as captured:
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )

        self.assertEqual(
            str(captured.exception),
            "authorization and manifest drifted at provider_observation",
        )
        self.assertNotIn(_BehaviorMapping.marker, str(captured.exception))
        self.assertEqual(hostile.callback_count, 0)

    def test_live_boundary_rejects_nested_behavior_bearing_manifest_digests(self) -> None:
        packet = _packet()
        expected = packet["provider_observation"]["catalog_snapshot"]["digest"]
        attacks = (
            _BehaviorString(_digest("0"), expected),
            _ThrowingString(_digest("0")),
        )
        for hostile in attacks:
            manifest = _manifest(packet)
            manifest["provider_observation"]["catalog_snapshot"]["digest"] = hostile

            with self.subTest(kind=type(hostile).__name__), self.assertRaises(
                LiveBoundaryError
            ) as captured:
                validate_live_boundary(
                    manifest=manifest,
                    authorization_packet=packet,
                    adapter_argv=tuple(packet["approved_argv"]),
                )

            self.assertEqual(
                str(captured.exception),
                "Stage D manifest contains a non-JSON scalar",
            )
            self.assertNotIn(type(hostile).marker, str(captured.exception))
            self.assertEqual(hostile.callback_count, 0)

    def test_experiment_generation_and_model_drift_are_rejected(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        manifest["experiment_generation"] = "ghb-stage-d-g10-other-e1"
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )
        manifest = _manifest(packet)
        manifest["model"] = "gpt-5.6-other"
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_manifest_digest_drift_is_rejected(self) -> None:
        packet = _packet()
        manifest = _manifest(packet)
        manifest["model_digest"] = _digest("9")
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=manifest,
                authorization_packet=packet,
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_adapter_argv_drift_is_rejected(self) -> None:
        packet = _packet()
        with self.assertRaises(LiveBoundaryError):
            validate_live_boundary(
                manifest=_manifest(packet),
                authorization_packet=packet,
                adapter_argv=("/usr/bin/true", "--fixed"),
            )

    def test_missing_packet_is_fail_closed(self) -> None:
        packet = _packet()
        with self.assertRaises((LiveBoundaryError, AuthorizationError)):
            validate_live_boundary(
                manifest=_manifest(packet),
                authorization_packet=None,
                adapter_argv=tuple(packet["approved_argv"]),
            )

    def test_runtime_artifacts_are_required_for_live_authorization(self) -> None:
        packet = _packet()
        with self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
            )

    @mock.patch("tools.ghb_phase1b.live_boundary.stage_d_source_digest_at_commit")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_runtime_commit_must_bind_current_stage_source(
        self, _tree_check: mock.Mock, committed_digest: mock.Mock
    ) -> None:
        committed_digest.return_value = _digest("9")
        packet = _packet()
        with self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_commit=_runtime_commit(),
                runtime_artifacts=_runtime_artifacts(),
            )
        committed_digest.assert_not_called()

    def test_live_authorization_requires_external_attestation(self) -> None:
        packet = _packet()
        artifacts = _runtime_artifacts()
        evidence = dict(artifacts["authority"]["evidence"])
        evidence["operator_attestation"] = None
        evidence["digest"] = _digest("a")
        evidence["digest"] = "sha256:" + hashlib.sha256(
            json.dumps(
                {key: value for key, value in evidence.items() if key != "digest"},
                sort_keys=True, separators=(",", ":"),
            ).encode()
        ).hexdigest()
        artifacts["authority"] = {
            "contract": artifacts["authority"]["contract"],
            "evidence": evidence,
        }
        with self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_commit=_runtime_commit(),
                runtime_artifacts=artifacts,
            )

    def test_runtime_artifact_content_drift_is_rejected(self) -> None:
        packet = _packet()
        artifacts = _runtime_artifacts()
        artifacts["configuration"] = {
            **artifacts["configuration"],
            "argv_mode": "unbounded",
        }
        with mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"):
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                authorize_live_run(
                    manifest=_manifest(packet),
                    authorization_packet=packet,
                    review=_review(),
                    frozen=_frozen(),
                    source_root=Path.cwd(),
                    adapter_argv=tuple(packet["approved_argv"]),
                    runtime_commit=_runtime_commit(),
                    runtime_artifacts=artifacts,
                )

    @mock.patch("tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority")
    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorize_rebuilds_bounded_home_auth_metadata_before_permit(
        self,
        _tree_check: mock.Mock,
        preflight: mock.Mock,
        authority_cls: mock.Mock,
    ) -> None:
        authority_cls.return_value.verify_attestation.return_value = {
            "attestation_ledger_head": _digest("a")
        }
        preflight.return_value = {"authorized": True, "decision": "authorized"}
        packet = _packet()
        drifted_metadata = {
            "record_type": "stage_d_codex_auth_metadata_v1",
            "auth_contract_id": "codex-cli-0.146.0-api-key",
            "auth_mode": "api_key",
            "auth_metadata_digest": _digest("1"),
        }
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_binary",
            side_effect=(
                packet["outer_executable_digest"],
                packet["codex_binary_digest"],
            ),
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_home",
            return_value=packet["codex_home_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_provider_home_shape"
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.stage_d_source_digest_at_commit",
            return_value=packet["stage_d_source_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.read_auth_metadata",
            return_value=drifted_metadata,
        ) as auth_reader, self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_commit=_runtime_commit(),
                runtime_artifacts=_runtime_artifacts(),
            )
        auth_reader.assert_not_called()

    def test_authorize_rejects_stale_prelive_review_digest(self) -> None:
        packet = _packet()
        review = _review()
        review["review_record_digest"] = _digest("9")
        with mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"):
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                authorize_live_run(
                    manifest=_manifest(packet),
                    authorization_packet=packet,
                    review=review,
                    frozen=_frozen(),
                    source_root=Path.cwd(),
                    adapter_argv=tuple(packet["approved_argv"]),
                    runtime_commit=_runtime_commit(),
                    runtime_artifacts=_runtime_artifacts(),
                )

    def test_authorize_rejects_bridge_entrypoint_outside_source_root(self) -> None:
        packet = _packet()
        packet["approved_argv"] = list(packet["approved_argv"])
        packet["approved_argv"][1] = "/tmp/codex_bridge.py"
        with mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged"):
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                authorize_live_run(
                    manifest=_manifest(packet),
                    authorization_packet=packet,
                    review=_review(),
                    frozen=_frozen(),
                    source_root=Path.cwd(),
                    adapter_argv=tuple(packet["approved_argv"]),
                    runtime_commit=_runtime_commit(),
                    runtime_artifacts=_runtime_artifacts(),
                )

    @mock.patch("tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority")
    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorize_live_run_requires_preflight_and_source_closure(
        self,
        tree_check: mock.Mock,
        preflight: mock.Mock,
        authority_cls: mock.Mock,
    ) -> None:
        authority_cls.return_value.verify_attestation.return_value = {
            "attestation_ledger_head": _digest("a")
        }
        preflight.return_value = {"authorized": True, "decision": "authorized"}
        packet = _packet()
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_binary",
            return_value=packet["codex_binary_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_home",
            return_value=packet["codex_home_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_provider_home_shape",
            return_value={"digest": packet["codex_home_digest"]},
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.stage_d_source_digest_at_commit",
            return_value=packet["stage_d_source_digest"],
        ), self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_commit=_runtime_commit(),
                runtime_artifacts=_runtime_artifacts(),
            )
        tree_check.assert_not_called()
        preflight.assert_not_called()

    @mock.patch("tools.ghb_phase1b.authority_deployment.ExternalCompletionAuthority")
    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorized_boundary_is_deeply_immutable(
        self,
        _tree_check: mock.Mock,
        preflight: mock.Mock,
        authority_cls: mock.Mock,
    ) -> None:
        authority_cls.return_value.verify_attestation.return_value = {
            "attestation_ledger_head": _digest("a")
        }
        preflight.return_value = {"authorized": True, "decision": "authorized"}
        packet = _packet()
        hostile_authorization_id = _BehaviorString("approval-1", "approval-1")
        packet["authorization_id"] = hostile_authorization_id
        packet["authorization_scope_digest"] = authorization_scope_digest(packet)
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_binary",
            return_value=packet["codex_binary_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.digest_codex_home",
            return_value=packet["codex_home_digest"],
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_provider_home_shape",
            return_value={"digest": packet["codex_home_digest"]},
        ), mock.patch(
            "tools.ghb_phase1b.live_boundary.stage_d_source_digest_at_commit",
            return_value=packet["stage_d_source_digest"],
        ), self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=tuple(packet["approved_argv"]),
                runtime_commit=_runtime_commit(),
                runtime_artifacts=_runtime_artifacts(),
            )
        self.assertEqual(hostile_authorization_id.callback_count, 0)

    @mock.patch("tools.ghb_phase1b.live_boundary.run_read_only_preflight")
    @mock.patch("tools.ghb_phase1b.live_boundary.assert_benchmark_tree_unchanged")
    def test_authorize_live_run_rejects_preflight_not_authorized(
        self,
        _tree_check: mock.Mock,
        preflight: mock.Mock,
    ) -> None:
        preflight.return_value = {
            "authorized": False,
            "decision": "phase1b_not_authorized",
        }
        packet = _packet()
        with self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=_manifest(packet),
                authorization_packet=packet,
                review=_review(),
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=("/usr/bin/false", "--fixed"),
                runtime_commit=_runtime_commit(),
                runtime_artifacts=_runtime_artifacts(),
            )


class DormantE4LiveBoundaryTests(unittest.TestCase):
    def test_pure_boundary_accepts_each_phase_but_never_unlocks_execution(self) -> None:
        for phase in ("canary", "screen", "formal"):
            packet, context, expected_scope = _dormant_packet_case(phase)
            result = validate_e4_boundary_candidate_v2(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
            with self.subTest(phase=phase):
                self.assertEqual(result["authorization_phase"], phase)
                self.assertEqual(result["packet_digest"], packet["self_digest"])
                self.assertEqual(
                    result["manifest_digest"], context["manifest"]["self_digest"]
                )
                self.assertIs(result["execution_locked"], True)
                self.assertIs(result["permit_issued"], False)

    def test_pure_boundary_rejects_manifest_schedule_and_ledger_cross_binding(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        for field in (
            "self_digest",
            "schedule_digest",
            "decision_contracts_digest",
            "ledger_header_digest",
        ):
            candidate_context = dict(context)
            candidate_manifest = dict(context["manifest"])
            candidate_manifest[field] = "sha256:" + "0" * 64
            candidate_context["manifest"] = candidate_manifest
            with self.subTest(field=field), self.assertRaises(LiveBoundaryError):
                validate_dormant_e4_boundary(
                    authorization_packet=packet,
                    validation_context=candidate_context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )

    def test_pure_boundary_has_zero_issuance_consumption_ledger_and_adapter_calls(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("formal")
        targets = (
            "tools.ghb_phase1b.authorization.issue_authorization_packet",
            "tools.ghb_phase1b.live_boundary.consume_live_permit",
            "tools.ghb_phase1b.execution_ledger.create_execution_ledger",
            "tools.ghb_phase1b.execution_ledger.reserve_attempt",
            "tools.ghb_phase1b.adapter.AuthorizedCommandAdapter",
            "subprocess.Popen",
        )
        patches = [mock.patch(target) for target in targets]
        spies = [item.start() for item in patches]
        try:
            result = validate_dormant_e4_boundary(
                authorization_packet=packet,
                validation_context=context,
                expected_authorization_scope_digest=expected_scope,
                verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
            )
        finally:
            for item in reversed(patches):
                item.stop()
        self.assertIs(result["execution_locked"], True)
        self.assertTrue(all(spy.call_count == 0 for spy in spies))

    def test_public_live_authorization_still_denies_dormant_e4_before_validation(self) -> None:
        packet, context, expected_scope = _dormant_packet_case("screen")
        with mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_historical_e3_manifest_v1"
        ) as manifest_spy, mock.patch(
            "tools.ghb_phase1b.live_boundary.validate_historical_e3_live_boundary_v1"
        ) as boundary_spy, self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorize_live_run(
                manifest=context["manifest"],
                authorization_packet=packet,
                review={},
                frozen=_frozen(),
                source_root=Path.cwd(),
                adapter_argv=(),
            )
        manifest_spy.assert_not_called()
        boundary_spy.assert_not_called()


if __name__ == "__main__":
    unittest.main()
