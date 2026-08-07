#!/usr/bin/python3
"""Create one fresh, source-bound Authority package without invoking a Provider."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path


SOURCE_ROOT = Path(
    "/opt/ghb-stage-d/live-source/bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
)
EVIDENCE_ROOT = Path("/var/lib/ghb-stage-d/e2h25")
EXPECTED_SOURCE = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
EXPECTED_RUNTIME = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
OUTPUT_PARENT = Path("/var/lib/ghb-stage-d/client-state/997/pre-canary")

sys.path.insert(0, str(SOURCE_ROOT))

from tools.ghb_phase1b.authority_deployment import (  # noqa: E402
    AuthorityDeploymentContract,
    attach_external_attestation,
    verify_authority_deployment_evidence,
)
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest  # noqa: E402


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical(value)).hexdigest()


def load(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} is not a JSON object")
    return value


def validate_output(path: Path) -> None:
    if path.parent.parent != OUTPUT_PARENT or path.name != "authority-refresh-package.json":
        raise ValueError("output path is outside the frozen pre-canary layout")
    root = os.lstat(OUTPUT_PARENT)
    if (
        not stat.S_ISDIR(root.st_mode)
        or (root.st_uid, root.st_gid) != (997, 988)
        or stat.S_IMODE(root.st_mode) != 0o700
        or OUTPUT_PARENT.is_symlink()
    ):
        raise ValueError("pre-canary parent identity drifted")
    parent = path.parent
    info = os.lstat(parent)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 997 or info.st_gid != 988:
        raise ValueError("output directory identity drifted")
    if stat.S_IMODE(info.st_mode) != 0o700 or parent.is_symlink():
        raise ValueError("output directory mode drifted")
    if path.exists() or path.is_symlink():
        raise ValueError("output path already exists")


def write_exclusive(path: Path, value: object) -> None:
    validate_output(path)
    payload = canonical(value) + b"\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(fd)
    dir_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if os.getuid() != 997 or os.getgid() != 988 or os.getgroups() != []:
        raise ValueError("Authority refresh requires exact client identity 997:988 with no groups")
    if stage_d_source_digest(SOURCE_ROOT) != EXPECTED_SOURCE:
        raise ValueError("deployed Stage-D source digest drifted")

    contract_value = load(EVIDENCE_ROOT / "authority-deployment-contract.json")
    old_evidence = load(EVIDENCE_ROOT / "authority-deployment-evidence.json")
    contract = AuthorityDeploymentContract.from_mapping(contract_value)
    base = dict(old_evidence)
    base["operator_attestation"] = None
    base["digest"] = digest({key: value for key, value in base.items() if key != "digest"})
    verify_authority_deployment_evidence(base, contract=contract)

    refreshed = attach_external_attestation(
        base,
        contract=contract,
        source_digest=EXPECTED_SOURCE,
        runtime_commit=EXPECTED_RUNTIME,
    )
    attestation = refreshed["operator_attestation"]
    package = {
        "record_type": "stage-d-authority-refresh-package-v1",
        "contract": contract.as_mapping(),
        "evidence": refreshed,
        "source_digest": EXPECTED_SOURCE,
        "runtime_commit": EXPECTED_RUNTIME,
        "provider_calls": 0,
        "credentials_read": False,
    }
    package["digest"] = digest(package)
    write_exclusive(args.output, package)
    print(
        json.dumps(
            {
                "status": "pass",
                "package_digest": package["digest"],
                "attestation_expires_at_utc": attestation["expires_at_utc"],
                "provider_calls": 0,
                "credentials_read": False,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
