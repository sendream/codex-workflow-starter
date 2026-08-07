#!/usr/bin/python3
"""Independently verify fresh Authority and Canary packages without executing Canary."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path


SOURCE_ROOT = Path(
    "/opt/ghb-stage-d/live-source/bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
)
FROZEN = SOURCE_ROOT / "tools/ghb_phase1b/frozen-inputs.json"
EXPECTED_SOURCE = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
EXPECTED_RUNTIME = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
EXPECTED_DEPLOYMENT = "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8"
EXPECTED_REVIEW = "sha256:cc1c2cd567f00b7b51ab802b8a4b82b4da0f49df307aa55e6f86821c0861fdd6"
OUTPUT_PARENT = Path("/var/lib/ghb-stage-d/client-state/997/pre-canary")

sys.path.insert(0, str(SOURCE_ROOT))

from tools.ghb_phase1b.authorization import validate_authorization_packet  # noqa: E402
from tools.ghb_phase1b.authority_deployment import verify_authority_deployment_binding  # noqa: E402
from tools.ghb_phase1b.frozen_inputs import load_frozen_inputs, stage_d_source_digest  # noqa: E402
from tools.ghb_phase1b.live_boundary import (  # noqa: E402
    authorize_live_run,
    validate_canary_prelive_review,
)
from tools.ghb_phase1b.manifest import (  # noqa: E402
    validate_manifest,
    validate_runtime_artifacts,
)


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical(value)).hexdigest()


def file_digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} is not a JSON object")
    return value


def validate_private_file(path: Path, name: str, *, must_exist: bool = True) -> None:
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
    parent = os.lstat(path.parent)
    if not stat.S_ISDIR(parent.st_mode) or (parent.st_uid, parent.st_gid) != (997, 988):
        raise ValueError("private directory identity drifted")
    if stat.S_IMODE(parent.st_mode) != 0o700 or path.parent.is_symlink():
        raise ValueError("private directory mode drifted")
    if must_exist:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or (info.st_uid, info.st_gid) != (997, 988):
            raise ValueError(f"{name} identity drifted")
        if stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1 or path.is_symlink():
            raise ValueError(f"{name} mode/link state drifted")


def write_exclusive(path: Path, value: object, name: str) -> None:
    validate_private_file(path, name, must_exist=False)
    if path.exists() or path.is_symlink():
        raise ValueError(f"{name} already exists")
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


def verify_refresh(refresh_path: Path, output: Path) -> dict[str, object]:
    validate_private_file(refresh_path, "authority-refresh-package.json")
    package = load(refresh_path)
    supplied = package.get("digest")
    if supplied != digest({key: value for key, value in package.items() if key != "digest"}):
        raise ValueError("refresh package digest drifted")
    if package.get("record_type") != "stage-d-authority-refresh-package-v1":
        raise ValueError("refresh package identity drifted")
    if package.get("source_digest") != EXPECTED_SOURCE or package.get("runtime_commit") != EXPECTED_RUNTIME:
        raise ValueError("refresh package source/runtime drifted")
    if package.get("provider_calls") != 0 or package.get("credentials_read") is not False:
        raise ValueError("refresh package crossed the Provider boundary")
    binding = verify_authority_deployment_binding(
        {"contract": package["contract"], "evidence": package["evidence"]},
        require_pass=True,
        require_external_attestation=True,
        source_digest=EXPECTED_SOURCE,
        runtime_commit=EXPECTED_RUNTIME,
    )
    attestation = binding["operator_attestation"]
    result = {
        "record_type": "stage-d-independent-live-verification-v2",
        "status": "pass",
        "verified_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verifier_uid": os.getuid(),
        "verifier_gid": os.getgid(),
        "supplementary_groups": list(os.getgroups()),
        "contract_digest": binding["contract_digest"],
        "evidence_digest": binding["evidence_digest"],
        "source_digest": EXPECTED_SOURCE,
        "runtime_commit": EXPECTED_RUNTIME,
        "authority_key_id": attestation["key_id"],
        "ledger_head": attestation["ledger_head"],
        "attestation_expires_at_utc": attestation["expires_at_utc"],
        "refresh_package_digest": supplied,
        "refresh_package_file_digest": file_digest(refresh_path),
        "provider_calls": 0,
        "credentials_read": False,
    }
    result["digest"] = digest(result)
    write_exclusive(output, result, "authority-live-verification.json")
    return result


def verify_authorization(
    refresh_path: Path, live_path: Path, review_path: Path, package_path: Path, output: Path
) -> dict[str, object]:
    for path, name in (
        (refresh_path, "authority-refresh-package.json"),
        (live_path, "authority-live-verification.json"),
        (review_path, "current-prelive-review.json"),
        (package_path, "authorization-package.json"),
    ):
        validate_private_file(path, name)
    refresh = load(refresh_path)
    live = load(live_path)
    review = load(review_path)
    package = load(package_path)
    if live.get("record_type") != "stage-d-independent-live-verification-v2" or live.get("status") != "pass":
        raise ValueError("fresh Authority live verification is not passing")
    if live.get("refresh_package_digest") != refresh.get("digest"):
        raise ValueError("live verification does not bind refresh package")
    if live.get("digest") != digest({key: value for key, value in live.items() if key != "digest"}):
        raise ValueError("live verification digest drifted")
    if package.get("record_type") != "stage-d-e2-canary-authorization-package-v2":
        raise ValueError("authorization package identity drifted")
    if package.get("digest") != digest({key: value for key, value in package.items() if key != "digest"}):
        raise ValueError("authorization package digest drifted")
    if set(package) != {
        "record_type", "status", "authorization_packet", "manifest", "runtime_artifacts",
        "boundary_preview", "review_record_digest", "deployment_record_digest",
        "authority_attestation_expires_at_utc", "bounded_home_shape", "limits",
        "provider_calls", "credential_bytes_hashed", "credential_material_exposed",
        "canary_executed", "digest",
    }:
        raise ValueError("authorization package fields are not closed")
    if package["status"] != "authorized-not-executed":
        raise ValueError("authorization package status drifted")
    if package["review_record_digest"] != EXPECTED_REVIEW or package["deployment_record_digest"] != EXPECTED_DEPLOYMENT:
        raise ValueError("authorization prerequisite binding drifted")
    if package["limits"] != {
        "canary_attempts": 1, "model_calls": 1, "timeout_seconds": 120,
        "screen": False, "formal": False, "production": False,
    }:
        raise ValueError("authorization package limits drifted")
    if package["provider_calls"] != 0 or package["canary_executed"] is not False:
        raise ValueError("authorization package crossed the execution boundary")
    if package["credential_material_exposed"] is not False:
        raise ValueError("authorization package exposed credential material")

    packet = validate_authorization_packet(package["authorization_packet"])
    manifest = package["manifest"]
    runtime_artifacts = package["runtime_artifacts"]
    validate_manifest(manifest)
    validate_runtime_artifacts(
        packet=packet, runtime_artifacts=runtime_artifacts,
        require_external_attestation=True, runtime_commit=EXPECTED_RUNTIME,
    )
    review_result = validate_canary_prelive_review(review, stage_digest=EXPECTED_SOURCE)
    if review_result["review_digest"] != EXPECTED_REVIEW:
        raise ValueError("pre-live review digest drifted")
    if stage_d_source_digest(SOURCE_ROOT) != EXPECTED_SOURCE:
        raise ValueError("deployed source digest drifted")
    permit = authorize_live_run(
        manifest=manifest,
        authorization_packet=packet,
        review=review,
        frozen=load_frozen_inputs(FROZEN),
        source_root=SOURCE_ROOT,
        adapter_argv=packet["approved_argv"],
        runtime_commit=EXPECTED_RUNTIME,
        runtime_artifacts=runtime_artifacts,
    )
    replay_path = Path(str(packet["replay_registry_path"]))
    if replay_path.exists() or replay_path.is_symlink():
        raise ValueError("authorization nonce was already consumed")
    result = {
        "record_type": "stage-d-e2-canary-authorization-verification-v1",
        "status": "pass-authorized-not-executed",
        "verified_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verifier_uid": os.getuid(),
        "verifier_gid": os.getgid(),
        "supplementary_groups": list(os.getgroups()),
        "authorization_id": packet["authorization_id"],
        "authorization_scope_digest": packet["authorization_scope_digest"],
        "authorization_expires_at_utc": packet["authorization_expires_at_utc"],
        "package_digest": package["digest"],
        "package_file_digest": file_digest(package_path),
        "authority_refresh_package_digest": refresh["digest"],
        "authority_live_verification_digest": live["digest"],
        "permit_boundary_digest": permit.boundary_digest,
        "source_digest": EXPECTED_SOURCE,
        "runtime_commit": EXPECTED_RUNTIME,
        "replay_registry_state": "absent-unconsumed",
        "provider_calls": 0,
        "canary_executed": False,
        "screen_authorized": False,
        "formal_authorized": False,
        "m0_established": False,
        "instrument_attestation_authorized": False,
        "production_authorized": False,
    }
    result["digest"] = digest(result)
    write_exclusive(output, result, "authorization-verification.json")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    refresh = sub.add_parser("refresh")
    refresh.add_argument("--refresh", required=True, type=Path)
    refresh.add_argument("--output", required=True, type=Path)
    auth = sub.add_parser("authorization")
    auth.add_argument("--refresh", required=True, type=Path)
    auth.add_argument("--live-verification", required=True, type=Path)
    auth.add_argument("--review", required=True, type=Path)
    auth.add_argument("--package", required=True, type=Path)
    auth.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if os.getuid() != 997 or os.getgid() != 988 or os.getgroups() != []:
        raise ValueError("independent verifier requires exact identity 997:988 with no groups")
    if args.command == "refresh":
        result = verify_refresh(args.refresh, args.output)
    else:
        result = verify_authorization(
            args.refresh, args.live_verification, args.review, args.package, args.output
        )
    print(json.dumps({
        "record_type": result["record_type"], "status": result["status"],
        "digest": result["digest"], "provider_calls": 0,
        "canary_executed": result.get("canary_executed", False),
    }, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
