"""Verifier-owned runtime provenance parser.

This module intentionally imports no calibration-side binding implementation.
"""

from __future__ import annotations

import hashlib
import re
import stat
from pathlib import Path

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_file,
    digest_value,
    load_object,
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


class RuntimeBindingBError(ValueError):
    """Verifier B rejected runtime provenance."""


def _fail(message: str) -> RuntimeBindingBError:
    return RuntimeBindingBError(message)


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise _fail(f"{label} is not a SHA-256 digest")
    return value


def _generation(value: object) -> str:
    if not isinstance(value, str) or _GENERATION.fullmatch(value) is None:
        raise _fail("runtime binding generation is invalid")
    return value


def _commit(value: object) -> str:
    if not isinstance(value, str) or _COMMIT.fullmatch(value) is None:
        raise _fail("runtime binding implementation commit is invalid")
    return value


def _root(path: Path) -> Path:
    selected = Path(path)
    try:
        metadata = selected.lstat()
    except OSError as error:
        raise _fail("runtime bundle root is unavailable") from error
    if not stat.S_ISDIR(metadata.st_mode):
        raise _fail("runtime bundle root is unsafe")
    return selected


def _binding(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != _FIELDS:
        raise _fail("runtime binding fields are not exact")
    if (
        value.get("artifact_role") != "phase1a_runtime_bundle"
        or value.get("binding_type") != "ghb_runtime_bundle_binding"
        or value.get("binding_version") != 1
    ):
        raise _fail("runtime binding header is invalid")
    return {
        "artifact_role": "phase1a_runtime_bundle",
        "binding_type": "ghb_runtime_bundle_binding",
        "binding_version": 1,
        "implementation_commit": _commit(
            value.get("implementation_commit")
        ),
        "runtime_bundle_inventory_digest": _digest(
            value.get("runtime_bundle_inventory_digest"),
            "runtime bundle inventory digest",
        ),
        "runtime_bundle_manifest_digest": _digest(
            value.get("runtime_bundle_manifest_digest"),
            "runtime bundle manifest digest",
        ),
        "runtime_closure_digest": _digest(
            value.get("runtime_closure_digest"),
            "runtime closure digest",
        ),
        "suite_generation": _generation(value.get("suite_generation")),
    }


def verify_runtime_binding(
    *,
    bundle_root: Path,
    expected_generation: str,
    expected_implementation_commit: str,
    expected_runtime_closure_digest: str,
    expected_manifest_digest: str,
    expected_inventory_digest: str,
) -> dict[str, str]:
    """Recompute one exact runtime binding without Producer-side code."""

    path = _root(bundle_root) / "binding.json"
    try:
        value = load_object(path, label="Verifier B runtime binding")
        raw_digest = digest_file(path)
    except CanonicalContractError as error:
        raise _fail("runtime binding is unavailable or unsafe") from error
    selected = _binding(value)
    encoded = canonical_bytes(selected)
    if raw_digest != "sha256:" + hashlib.sha256(encoded).hexdigest():
        raise _fail("runtime binding is not canonical")
    expected = {
        "implementation_commit": _commit(
            expected_implementation_commit
        ),
        "runtime_bundle_inventory_digest": _digest(
            expected_inventory_digest,
            "expected inventory digest",
        ),
        "runtime_bundle_manifest_digest": _digest(
            expected_manifest_digest,
            "expected manifest digest",
        ),
        "runtime_closure_digest": _digest(
            expected_runtime_closure_digest,
            "expected closure digest",
        ),
        "suite_generation": _generation(expected_generation),
    }
    for field, item in expected.items():
        if selected[field] != item:
            raise _fail(
                "runtime binding "
                + field.replace("_", " ")
                + " mismatch"
            )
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


__all__ = [
    "RuntimeBindingBError",
    "verify_runtime_binding",
]
