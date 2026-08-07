#!/usr/bin/python3
"""Issue one short-lived e2 Canary package; never executes the Canary."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import stat
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path


SOURCE_ROOT = Path(
    "/opt/ghb-stage-d/live-source/bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
)
MATERIALS = SOURCE_ROOT / "docs/evidence/20260804-ghb-stage-d-canary-materials-template.json"
FROZEN = SOURCE_ROOT / "tools/ghb_phase1b/frozen-inputs.json"
DEPLOYMENT = Path(
    "/var/lib/ghb-stage-d/deployment-records/bd619065-20260806T071045Z/deployment-record.json"
)
EXPECTED_DEPLOYMENT = "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8"
EXPECTED_SOURCE = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
EXPECTED_RUNTIME = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
EXPECTED_REVIEW = "sha256:cc1c2cd567f00b7b51ab802b8a4b82b4da0f49df307aa55e6f86821c0861fdd6"
OUTPUT_PARENT = Path("/var/lib/ghb-stage-d/client-state/997/pre-canary")

sys.path.insert(0, str(SOURCE_ROOT))

from tools.ghb_phase1b.authorization import (  # noqa: E402
    authorization_scope_digest,
    route_contract_digest,
    validate_authorization_packet,
)
from tools.ghb_phase1b.codex_bridge import (  # noqa: E402
    digest_codex_binary,
    digest_codex_home,
    validate_provider_home_shape,
)
from tools.ghb_phase1b.frozen_inputs import load_frozen_inputs, stage_d_source_digest  # noqa: E402
from tools.ghb_phase1b.live_boundary import (  # noqa: E402
    validate_canary_prelive_review,
    validate_live_boundary,
)
from tools.ghb_phase1b.manifest import (  # noqa: E402
    build_stage_d_manifest,
    canonical_runtime_artifact_digest,
    validate_manifest,
    validate_runtime_artifacts,
)


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def digest(value: object) -> str:
    return digest_bytes(canonical(value))


def utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def load(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} is not a JSON object")
    return value


def validate_private_file(path: Path, name: str) -> None:
    if path.parent.parent != OUTPUT_PARENT or path.name != name:
        raise ValueError(f"{name} path is outside the frozen pre-canary layout")
    root = os.lstat(OUTPUT_PARENT)
    if (
        not stat.S_ISDIR(root.st_mode)
        or (root.st_uid, root.st_gid) != (997, 988)
        or stat.S_IMODE(root.st_mode) != 0o700
        or OUTPUT_PARENT.is_symlink()
    ):
        raise ValueError("pre-canary parent identity drifted")
    info = os.lstat(path.parent)
    if not stat.S_ISDIR(info.st_mode) or (info.st_uid, info.st_gid) != (997, 988):
        raise ValueError("private output directory identity drifted")
    if stat.S_IMODE(info.st_mode) != 0o700 or path.parent.is_symlink():
        raise ValueError("private output directory mode drifted")


def write_exclusive(path: Path, value: object) -> None:
    validate_private_file(path, "authorization-package.json")
    if path.exists() or path.is_symlink():
        raise ValueError("authorization output already exists")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(canonical(value) + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(fd)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", required=True, type=Path)
    parser.add_argument("--live-verification", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if os.getuid() != 997 or os.getgid() != 988 or os.getgroups() != []:
        raise ValueError("authorization issuer requires exact identity 997:988 with no groups")
    for path, name in (
        (args.refresh, "authority-refresh-package.json"),
        (args.live_verification, "authority-live-verification.json"),
        (args.review, "current-prelive-review.json"),
    ):
        validate_private_file(path, name)

    deployment_bytes = DEPLOYMENT.read_bytes()
    if digest_bytes(deployment_bytes) != EXPECTED_DEPLOYMENT:
        raise ValueError("deployment record bytes drifted")
    deployment = json.loads(deployment_bytes)
    if not isinstance(deployment, dict):
        raise ValueError("deployment record is not an object")
    source = deployment["source"]
    runtime = deployment["runtime"]
    home_record = deployment["provider_home"]
    if source["runtime_commit"] != EXPECTED_RUNTIME or source["stage_d_source_digest"] != EXPECTED_SOURCE:
        raise ValueError("deployment source binding drifted")
    if stage_d_source_digest(SOURCE_ROOT) != EXPECTED_SOURCE:
        raise ValueError("deployed Stage-D source closure drifted")

    review = load(args.review)
    review_result = validate_canary_prelive_review(review, stage_digest=EXPECTED_SOURCE)
    if review_result["review_digest"] != EXPECTED_REVIEW:
        raise ValueError("current pre-live review digest drifted")
    refresh = load(args.refresh)
    live = load(args.live_verification)
    if refresh.get("record_type") != "stage-d-authority-refresh-package-v1":
        raise ValueError("fresh Authority package identity drifted")
    if refresh.get("source_digest") != EXPECTED_SOURCE or refresh.get("runtime_commit") != EXPECTED_RUNTIME:
        raise ValueError("fresh Authority package source/runtime drifted")
    if live.get("record_type") != "stage-d-independent-live-verification-v2":
        raise ValueError("independent live verification identity drifted")
    if live.get("status") != "pass" or live.get("refresh_package_digest") != refresh.get("digest"):
        raise ValueError("independent live verification did not validate this package")
    if live.get("provider_calls") != 0 or live.get("credentials_read") is not False:
        raise ValueError("live verification crossed the Provider boundary")
    if (live.get("verifier_uid"), live.get("verifier_gid"), live.get("supplementary_groups")) != (997, 988, []):
        raise ValueError("live verifier identity drifted")

    contract = refresh["contract"]
    evidence = refresh["evidence"]
    attestation = evidence["operator_attestation"]
    now = datetime.now(timezone.utc)
    expires = datetime.fromisoformat(str(attestation["expires_at_utc"]).replace("Z", "+00:00"))
    if expires - now <= timedelta(minutes=2):
        raise ValueError("Authority attestation has less than two minutes remaining")
    if live.get("contract_digest") != contract.get("digest") or live.get("evidence_digest") != evidence.get("digest"):
        raise ValueError("independent live binding drifted")

    home = Path(str(home_record["path"]))
    outer = Path(str(runtime["outer_executable"]["path"]))
    inner = Path(str(runtime["codex_cli"]["path"]))
    bridge = SOURCE_ROOT / "tools/ghb_phase1b/codex_bridge.py"
    home_shape = validate_provider_home_shape(home)
    outer_digest = digest_codex_binary(outer)
    inner_digest = digest_codex_binary(inner)
    home_digest = digest_codex_home(home)
    if outer_digest != runtime["outer_executable"]["digest"]:
        raise ValueError("outer executable digest drifted")
    if inner_digest != runtime["codex_cli"]["digest"]:
        raise ValueError("Codex CLI digest drifted")
    if home_digest != home_record["digest"] or home_shape["digest"] != home_record["digest"]:
        raise ValueError("bounded Home digest drifted")

    materials = load(MATERIALS)
    provider_observation = deepcopy(materials["contracts"]["endpoint"]["artifact"])[
        "provider_observation"
    ]
    valid_from = now - timedelta(seconds=5)
    valid_until = min(expires - timedelta(seconds=5), now + timedelta(minutes=8))
    if valid_until - now <= timedelta(minutes=1):
        raise ValueError("authorization window is too short")
    endpoint = {
        "record_type": "stage_d_endpoint_contract_v2",
        "endpoint": "openai-public-api-v1",
        "protocol": "stage-d-bridge-v1",
        "provider_id": "openai",
        "provider_observation": provider_observation,
        "profile_validity": {
            "valid_from_utc": utc(valid_from),
            "expires_at_utc": utc(valid_until),
            "semantics": "local-profile-administrative-window",
        },
        "credential_material": "excluded",
    }
    endpoint_digest = canonical_runtime_artifact_digest(endpoint)
    configuration = deepcopy(materials["contracts"]["configuration"]["artifact"])
    configuration["endpoint_contract_digest"] = endpoint_digest
    resource = deepcopy(materials["contracts"]["resource"]["artifact"])
    configuration_digest = canonical_runtime_artifact_digest(configuration)
    resource_digest = canonical_runtime_artifact_digest(resource)
    route_digest = route_contract_digest(
        provider_id="openai",
        endpoint="openai-public-api-v1",
        model="gpt-5.6-sol",
        reasoning_effort="high",
        provider_observation=provider_observation,
    )
    argv = list(deployment["exact_argv"])
    if argv != [
        str(outer), str(bridge), "--codex-executable", str(inner), "--codex-home", str(home),
        "--codex-binary-digest", inner_digest, "--codex-home-digest", home_digest,
        "--timeout-seconds", "120", "--model", "gpt-5.6-sol", "--reasoning-effort", "high",
    ]:
        raise ValueError("exact approved argv drifted")

    nonce = "e2-canary-" + secrets.token_hex(24)
    replay_path = Path("/var/lib/ghb-stage-d/replay/997") / (nonce + ".used")
    if replay_path.exists() or replay_path.is_symlink():
        raise ValueError("fresh replay target already exists")
    packet = {
        "record_type": "stage_d_live_authorization",
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
        "approved_executable": str(outer),
        "outer_executable_digest": outer_digest,
        "approved_argv": argv,
        "requested_model": "gpt-5.6-sol",
        "accepted_model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "endpoint": "openai-public-api-v1",
        "provider_observation": provider_observation,
        "model_digest": route_digest,
        "model_digest_kind": "route-contract",
        "endpoint_digest": endpoint_digest,
        "configuration_digest": configuration_digest,
        "resource_contract_digest": resource_digest,
        "codex_binary_digest": inner_digest,
        "codex_home_digest": home_digest,
        "stage_d_source_digest": EXPECTED_SOURCE,
        "stage_d_prelive_review_digest": EXPECTED_REVIEW,
        "authority_deployment_contract_digest": contract["digest"],
        "authority_deployment_evidence_digest": evidence["digest"],
        "token_accounting": "unavailable",
        "screen_trial_cap": 40,
        "formal_trial_cap": 120,
        "authorization_id": "stage-d-e2-canary-" + now.strftime("%Y%m%dT%H%M%SZ"),
        "authorization_phase": "canary",
        "authorization_valid_from_utc": utc(valid_from),
        "authorization_expires_at_utc": utc(valid_until),
        "authorization_scope_digest": "sha256:" + "0" * 64,
        "single_use_nonce": nonce,
        "replay_registry_path": str(replay_path),
        "predecessor_receipt_digest": None,
        "predecessor_review_digest": None,
        "user_authorized": True,
    }
    packet["authorization_scope_digest"] = authorization_scope_digest(packet)
    validate_authorization_packet(packet)
    frozen = load_frozen_inputs(FROZEN)
    manifest = build_stage_d_manifest(
        frozen=frozen,
        experiment_generation=packet["experiment_generation"], model=packet["accepted_model"],
        model_digest=packet["model_digest"], model_digest_kind=packet["model_digest_kind"],
        endpoint_digest=packet["endpoint_digest"], configuration_digest=packet["configuration_digest"],
        provider_observation=packet["provider_observation"],
        resource_contract_digest=packet["resource_contract_digest"],
        reasoning_effort=packet["reasoning_effort"],
        outer_executable_digest=packet["outer_executable_digest"],
        codex_binary_digest=packet["codex_binary_digest"], codex_home_digest=packet["codex_home_digest"],
        stage_d_source_digest=packet["stage_d_source_digest"],
        stage_d_prelive_review_digest=packet["stage_d_prelive_review_digest"],
        authority_deployment_contract_digest=packet["authority_deployment_contract_digest"],
        authority_deployment_evidence_digest=packet["authority_deployment_evidence_digest"],
    )
    validate_manifest(manifest)
    runtime_artifacts = {
        "endpoint": endpoint,
        "configuration": configuration,
        "resource": resource,
        "authority": {"contract": contract, "evidence": evidence},
    }
    validate_runtime_artifacts(
        packet=packet, runtime_artifacts=runtime_artifacts,
        require_external_attestation=True, runtime_commit=EXPECTED_RUNTIME,
    )
    boundary = validate_live_boundary(manifest=manifest, authorization_packet=packet, adapter_argv=argv)
    result = {
        "record_type": "stage-d-e2-canary-authorization-package-v2",
        "status": "authorized-not-executed",
        "authorization_packet": packet,
        "manifest": manifest,
        "runtime_artifacts": runtime_artifacts,
        "boundary_preview": boundary,
        "review_record_digest": EXPECTED_REVIEW,
        "deployment_record_digest": EXPECTED_DEPLOYMENT,
        "authority_attestation_expires_at_utc": attestation["expires_at_utc"],
        "bounded_home_shape": {
            "allowed_files": list(home_shape["allowed_files"]),
            "file_count": home_shape["file_count"], "total_bytes": home_shape["total_bytes"],
            "digest": home_shape["digest"], "credential_material": "excluded",
        },
        "limits": {
            "canary_attempts": 1, "model_calls": 1, "timeout_seconds": 120,
            "screen": False, "formal": False, "production": False,
        },
        "provider_calls": 0,
        "credential_bytes_hashed": True,
        "credential_material_exposed": False,
        "canary_executed": False,
    }
    result["digest"] = digest(result)
    write_exclusive(args.output, result)
    print(json.dumps({
        "status": "authorized-not-executed",
        "authorization_id": packet["authorization_id"],
        "authorization_scope_digest": packet["authorization_scope_digest"],
        "package_digest": result["digest"],
        "expires_at_utc": packet["authorization_expires_at_utc"],
        "provider_calls": 0,
        "canary_executed": False,
    }, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
