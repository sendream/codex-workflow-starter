"""Fail-closed validation for the tracked, non-authorizing Stage-D readiness bundle."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from pathlib import PurePosixPath
from typing import Mapping


class ReadinessManifestError(ValueError):
    """A canonical readiness manifest is missing or inconsistent."""


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_RELATIVE_PATH = re.compile(r"^[^/].*$")
READINESS_MANIFEST_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "implementation_head",
        "runtime_commit",
        "source_digest",
        "test_count",
        "test_command",
        "route_readiness_path",
        "route_readiness_digest",
        "run_manifest_path",
        "run_manifest_digest",
        "credential_boundary",
        "status",
        "provider_calls",
        "credentials_read",
        "canary_authorized",
        "screen_authorized",
        "formal_authorized",
        "digest",
    }
)


def _canonical_bytes(value: Mapping[str, object]) -> bytes:
    try:
        return json.dumps(
            dict(value),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ReadinessManifestError("readiness manifest is not canonical JSON") from error


def canonical_readiness_manifest_digest(value: Mapping[str, object]) -> str:
    """Digest the manifest body without its self-referential ``digest`` field."""

    if "digest" in value:
        raise ReadinessManifestError("readiness manifest digest input must omit digest")
    return "sha256:" + hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _digest(value: object, label: str) -> None:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ReadinessManifestError(f"{label} is not a sha256 digest")


def _path(value: object, label: str) -> None:
    if (
        not isinstance(value, str)
        or _RELATIVE_PATH.fullmatch(value) is None
        or "\\" in value
        or ".." in PurePosixPath(value).parts
    ):
        raise ReadinessManifestError(f"{label} must be a safe relative path")


def validate_readiness_manifest(
    value: object,
    *,
    root: Path | None = None,
    expected_implementation_head: str | None = None,
    expected_runtime_commit: str | None = None,
    expected_source_digest: str | None = None,
) -> dict[str, object]:
    """Validate one closed, non-authorizing readiness manifest."""

    if not isinstance(value, Mapping):
        raise ReadinessManifestError("readiness manifest must be an object")
    if set(value) != READINESS_MANIFEST_FIELDS:
        raise ReadinessManifestError("readiness manifest fields are not closed")
    if value["record_type"] != "stage-d-readiness-manifest-v1" or value["schema_version"] != 1:
        raise ReadinessManifestError("readiness manifest type or version is invalid")
    for field in ("implementation_head", "runtime_commit"):
        if not isinstance(value[field], str) or _COMMIT.fullmatch(value[field]) is None:
            raise ReadinessManifestError(f"readiness manifest {field} is invalid")
    for field in (
        "source_digest",
        "route_readiness_digest",
        "run_manifest_digest",
        "digest",
    ):
        _digest(value[field], f"readiness manifest {field}")
    _path(value["route_readiness_path"], "route_readiness_path")
    _path(value["run_manifest_path"], "run_manifest_path")
    if type(value["test_count"]) is not int or value["test_count"] < 1:
        raise ReadinessManifestError("readiness manifest test_count is invalid")
    if not isinstance(value["test_command"], str) or not value["test_command"]:
        raise ReadinessManifestError("readiness manifest test_command is invalid")
    if value["status"] != "prepared-not-authorized":
        raise ReadinessManifestError("readiness manifest status is not fail-closed")
    if value["credential_boundary"] is not True:
        raise ReadinessManifestError("readiness manifest credential boundary is not proven")
    if value["provider_calls"] != 0 or value["credentials_read"] is not False:
        raise ReadinessManifestError("readiness manifest records external activity")
    for field in ("canary_authorized", "screen_authorized", "formal_authorized"):
        if value[field] is not False:
            raise ReadinessManifestError(f"readiness manifest {field} must remain false")
    if expected_implementation_head is not None and value["implementation_head"] != expected_implementation_head:
        raise ReadinessManifestError("readiness manifest implementation head drifted")
    if expected_runtime_commit is not None and value["runtime_commit"] != expected_runtime_commit:
        raise ReadinessManifestError("readiness manifest runtime commit drifted")
    if expected_source_digest is not None and value["source_digest"] != expected_source_digest:
        raise ReadinessManifestError("readiness manifest source digest drifted")
    body = {key: item for key, item in value.items() if key != "digest"}
    if canonical_readiness_manifest_digest(body) != value["digest"]:
        raise ReadinessManifestError("readiness manifest digest is not self-consistent")
    if root is not None:
        base = Path(root).resolve()
        for field in ("route_readiness_path", "run_manifest_path"):
            candidate = base / str(value[field])
            if candidate.is_symlink() or not candidate.is_file():
                raise ReadinessManifestError(f"{field} is missing or unsafe")
            artifact = candidate.resolve()
            try:
                artifact.relative_to(base)
            except ValueError as error:
                raise ReadinessManifestError(f"{field} escapes manifest root") from error
            if not artifact.is_file():
                raise ReadinessManifestError(f"{field} is missing or unsafe")
        route = json.loads((base / str(value["route_readiness_path"])).read_text(encoding="utf-8"))
        if not isinstance(route, Mapping) or route.get("digest") != value["route_readiness_digest"]:
            raise ReadinessManifestError("route readiness artifact digest drifted")
        run_path = base / str(value["run_manifest_path"])
        run = json.loads(run_path.read_text(encoding="utf-8"))
        if not isinstance(run, Mapping) or not isinstance(run.get("sha256"), str):
            raise ReadinessManifestError("run manifest lacks canonical sha256")
        run_body = dict(run)
        supplied = run_body.pop("sha256")
        actual = "sha256:" + hashlib.sha256(_canonical_bytes(run_body)).hexdigest()
        if supplied != actual[7:] or actual != value["run_manifest_digest"]:
            raise ReadinessManifestError("run manifest artifact digest drifted")
    return dict(value)


__all__ = [
    "READINESS_MANIFEST_FIELDS",
    "ReadinessManifestError",
    "canonical_readiness_manifest_digest",
    "validate_readiness_manifest",
]
