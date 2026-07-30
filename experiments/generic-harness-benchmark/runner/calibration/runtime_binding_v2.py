"""Generation-specific provenance for a generation-neutral runtime payload."""

from __future__ import annotations

import hashlib
import re
import stat
from pathlib import Path
from typing import Mapping

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_file,
    digest_value,
    load_object,
    write_once_json,
)


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_GENERATION = re.compile(r"^ghb-calibration-v2-g[1-9][0-9]*$")
_FIELDS = frozenset(
    {
        "artifact_role",
        "binding_type",
        "binding_version",
        "implementation_commit",
        "runtime_bundle_inventory_digest",
        "runtime_bundle_manifest_digest",
        "runtime_closure_digest",
        "suite_generation",
    }
)


class RuntimeBindingError(ValueError):
    """The runtime payload provenance is absent, unsafe or inconsistent."""


def _fail(message: str) -> RuntimeBindingError:
    return RuntimeBindingError(message)


def _require_digest(value: object, *, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise _fail(f"{label} is not a SHA-256 digest")
    return value


def _require_generation(value: object) -> str:
    if not isinstance(value, str) or _GENERATION.fullmatch(value) is None:
        raise _fail("suite generation is invalid")
    return value


def _require_commit(value: object) -> str:
    if not isinstance(value, str) or _COMMIT.fullmatch(value) is None:
        raise _fail("implementation commit is invalid")
    return value


def build_runtime_binding(
    *,
    suite_generation: str,
    implementation_commit: str,
    runtime_closure_digest: str,
    runtime_bundle_manifest_digest: str,
    runtime_bundle_inventory_digest: str,
) -> dict[str, object]:
    """Build the exact provenance envelope for one frozen runtime payload."""

    return {
        "artifact_role": "phase1a_runtime_bundle",
        "binding_type": "ghb_runtime_bundle_binding",
        "binding_version": 1,
        "implementation_commit": _require_commit(implementation_commit),
        "runtime_bundle_inventory_digest": _require_digest(
            runtime_bundle_inventory_digest,
            label="runtime bundle inventory digest",
        ),
        "runtime_bundle_manifest_digest": _require_digest(
            runtime_bundle_manifest_digest,
            label="runtime bundle manifest digest",
        ),
        "runtime_closure_digest": _require_digest(
            runtime_closure_digest,
            label="runtime closure digest",
        ),
        "suite_generation": _require_generation(suite_generation),
    }


def _validated_binding(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != _FIELDS:
        raise _fail("runtime binding fields are not exact")
    expected = build_runtime_binding(
        suite_generation=value.get("suite_generation"),  # type: ignore[arg-type]
        implementation_commit=value.get(  # type: ignore[arg-type]
            "implementation_commit"
        ),
        runtime_closure_digest=value.get(  # type: ignore[arg-type]
            "runtime_closure_digest"
        ),
        runtime_bundle_manifest_digest=value.get(  # type: ignore[arg-type]
            "runtime_bundle_manifest_digest"
        ),
        runtime_bundle_inventory_digest=value.get(  # type: ignore[arg-type]
            "runtime_bundle_inventory_digest"
        ),
    )
    if (
        value.get("artifact_role") != expected["artifact_role"]
        or value.get("binding_type") != expected["binding_type"]
        or value.get("binding_version") != expected["binding_version"]
    ):
        raise _fail("runtime binding header is invalid")
    return expected


def runtime_binding_identity(binding: object) -> dict[str, str]:
    """Return the Suite-facing identity of one exact binding value."""

    selected = _validated_binding(binding)
    return {
        "runtime_bundle_binding_digest": digest_value(selected),
        "runtime_bundle_inventory_digest": str(
            selected["runtime_bundle_inventory_digest"]
        ),
        "runtime_bundle_manifest_digest": str(
            selected["runtime_bundle_manifest_digest"]
        ),
        "runtime_closure_digest": str(selected["runtime_closure_digest"]),
    }


def _safe_bundle_root(bundle_root: Path) -> Path:
    root = Path(bundle_root)
    try:
        metadata = root.lstat()
    except OSError as error:
        raise _fail("runtime bundle root is unavailable") from error
    if not stat.S_ISDIR(metadata.st_mode):
        raise _fail("runtime bundle root is not a safe directory")
    return root


def write_runtime_binding(
    bundle_root: Path,
    binding: Mapping[str, object],
) -> None:
    """Publish one canonical write-once binding next to the payload."""

    root = _safe_bundle_root(bundle_root)
    selected = _validated_binding(dict(binding))
    try:
        write_once_json(root / "binding.json", selected)
    except CanonicalContractError as error:
        raise _fail("runtime binding could not be published") from error


def verify_runtime_binding(
    *,
    bundle_root: Path,
    expected_generation: str,
    expected_implementation_commit: str,
    expected_runtime_closure_digest: str,
    expected_manifest_digest: str,
    expected_inventory_digest: str,
) -> dict[str, str]:
    """Verify raw canonical provenance and every caller-owned expectation."""

    root = _safe_bundle_root(bundle_root)
    path = root / "binding.json"
    try:
        binding = load_object(path, label="runtime bundle binding")
        raw_digest = digest_file(path)
    except CanonicalContractError as error:
        raise _fail("runtime binding is unavailable or unsafe") from error
    selected = _validated_binding(binding)
    canonical_digest = (
        "sha256:" + hashlib.sha256(canonical_bytes(selected)).hexdigest()
    )
    if raw_digest != canonical_digest:
        raise _fail("runtime binding is not canonical")
    expectations = {
        "suite_generation": _require_generation(expected_generation),
        "implementation_commit": _require_commit(
            expected_implementation_commit
        ),
        "runtime_closure_digest": _require_digest(
            expected_runtime_closure_digest,
            label="expected runtime closure digest",
        ),
        "runtime_bundle_manifest_digest": _require_digest(
            expected_manifest_digest,
            label="expected runtime bundle manifest digest",
        ),
        "runtime_bundle_inventory_digest": _require_digest(
            expected_inventory_digest,
            label="expected runtime bundle inventory digest",
        ),
    }
    for field, expected in expectations.items():
        if selected[field] != expected:
            label = field.replace("_", " ")
            raise _fail(f"runtime binding {label} mismatch")
    return runtime_binding_identity(selected)


__all__ = [
    "RuntimeBindingError",
    "build_runtime_binding",
    "runtime_binding_identity",
    "verify_runtime_binding",
    "write_runtime_binding",
]
