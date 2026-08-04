"""Fail-closed validation for the tracked, non-authorizing Stage-D readiness bundle."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from pathlib import PurePosixPath
from typing import Mapping

from .test_receipt import (
    TestReceiptError,
    validate_test_receipt,
    validate_test_receipt_against_root,
)
from .authority_deployment import (
    AuthorityDeploymentError,
    verify_authority_deployment_evidence,
)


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
        "executed_count",
        "skip_count",
        "test_command",
        "test_receipt_path",
        "test_receipt_digest",
        "route_readiness_path",
        "route_readiness_digest",
        "run_manifest_path",
        "run_manifest_digest",
        "authority_deployment_path",
        "authority_deployment_digest",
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


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as error:
        raise ReadinessManifestError("cannot inspect Git source binding") from error


def _source_digest_at_commit(root: Path, commit: str) -> str:
    listing = _git(root, "ls-tree", "-r", "--name-only", commit, "tools/ghb_phase1b")
    if listing.returncode != 0:
        raise ReadinessManifestError("runtime commit is not readable")
    entries: list[tuple[str, bytes]] = []
    for raw in listing.stdout.splitlines():
        relative = raw.decode("utf-8")
        if "/tests/" in f"/{relative}/" or "/__pycache__/" in f"/{relative}/":
            continue
        if not relative.endswith((".py", ".json")):
            continue
        payload = _git(root, "show", f"{commit}:{relative}")
        if payload.returncode != 0:
            raise ReadinessManifestError("runtime commit contains an unreadable file")
        entries.append((relative, payload.stdout))
    if not entries:
        raise ReadinessManifestError("runtime commit source closure is empty")
    digest = hashlib.sha256()
    for relative, payload in entries:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(payload).digest())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _validate_runtime_binding(root: Path, value: Mapping[str, object]) -> None:
    implementation = str(value["implementation_head"])
    runtime = str(value["runtime_commit"])
    if implementation != runtime:
        raise ReadinessManifestError("implementation and runtime commit drifted")
    exists = _git(root, "cat-file", "-e", f"{runtime}^{{commit}}")
    if exists.returncode != 0:
        raise ReadinessManifestError("readiness runtime commit is not present")
    current = _git(root, "rev-parse", "HEAD")
    if current.returncode != 0:
        raise ReadinessManifestError("cannot resolve current Git HEAD")
    try:
        current_head = current.stdout.decode("ascii").strip()
    except UnicodeDecodeError as error:
        raise ReadinessManifestError("current Git HEAD is not valid ASCII") from error
    runtime_source = _source_digest_at_commit(root, runtime)
    current_source = _source_digest_at_commit(root, current_head)
    if value["source_digest"] != runtime_source:
        raise ReadinessManifestError("readiness source digest is not bound to runtime commit")
    if value["source_digest"] != current_source:
        raise ReadinessManifestError("readiness source digest is stale for current HEAD")


def validate_readiness_manifest(
    value: object,
    *,
    root: Path | None = None,
    expected_implementation_head: str | None = None,
    expected_runtime_commit: str | None = None,
    expected_source_digest: str | None = None,
    _verify_test_receipt: bool = True,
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
    _path(value["authority_deployment_path"], "authority_deployment_path")
    _path(value["test_receipt_path"], "test_receipt_path")
    _digest(value["test_receipt_digest"], "test_receipt_digest")
    _digest(value["authority_deployment_digest"], "authority_deployment_digest")
    if type(value["test_count"]) is not int or value["test_count"] < 1:
        raise ReadinessManifestError("readiness manifest test_count is invalid")
    if type(value["executed_count"]) is not int or value["executed_count"] < 0:
        raise ReadinessManifestError("readiness manifest executed_count is invalid")
    if type(value["skip_count"]) is not int or value["skip_count"] < 0:
        raise ReadinessManifestError("readiness manifest skip_count is invalid")
    if value["executed_count"] + value["skip_count"] != value["test_count"]:
        raise ReadinessManifestError("readiness manifest test counts are inconsistent")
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
        _validate_runtime_binding(base, value)
        for field in ("route_readiness_path", "run_manifest_path", "test_receipt_path"):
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
        route_body = dict(route)
        route_supplied = route_body.pop("digest", None)
        route_actual = canonical_readiness_manifest_digest(route_body)
        if route_supplied != route_actual or route_actual != value["route_readiness_digest"]:
            raise ReadinessManifestError("route readiness artifact body digest is invalid")
        test_receipt_path = base / str(value["test_receipt_path"])
        test_receipt = json.loads(test_receipt_path.read_text(encoding="utf-8"))
        try:
            validate_test_receipt(
                test_receipt,
                expected_implementation_head=str(value["implementation_head"]),
                expected_source_digest=str(value["source_digest"]),
                expected_test_count=int(value["test_count"]),
            )
            if test_receipt["executed_count"] != value["executed_count"]:
                raise ReadinessManifestError("readiness manifest executed count drifted")
            if test_receipt["skip_count"] != value["skip_count"]:
                raise ReadinessManifestError("readiness manifest skip count drifted")
            # The tracked readiness assertion is part of the frozen test
            # command.  That test invokes this function with the explicit
            # private flag below so the replay does not recurse.  We do not
            # trust an environment variable to disable this machine check.
            if _verify_test_receipt:
                validate_test_receipt_against_root(test_receipt, base)
        except TestReceiptError as error:
            raise ReadinessManifestError(str(error)) from error
        if test_receipt.get("digest") != value["test_receipt_digest"]:
            raise ReadinessManifestError("test receipt artifact digest drifted")
        run_path = base / str(value["run_manifest_path"])
        run = json.loads(run_path.read_text(encoding="utf-8"))
        if not isinstance(run, Mapping) or not isinstance(run.get("sha256"), str):
            raise ReadinessManifestError("run manifest lacks canonical sha256")
        run_body = dict(run)
        supplied = run_body.pop("sha256")
        actual = "sha256:" + hashlib.sha256(_canonical_bytes(run_body)).hexdigest()
        if supplied != actual[7:] or actual != value["run_manifest_digest"]:
            raise ReadinessManifestError("run manifest artifact digest drifted")
        authority_path = base / str(value["authority_deployment_path"])
        if authority_path.is_symlink() or not authority_path.is_file():
            raise ReadinessManifestError("authority deployment evidence is missing or unsafe")
        authority = json.loads(authority_path.read_text(encoding="utf-8"))
        if not isinstance(authority, Mapping):
            raise ReadinessManifestError("authority deployment evidence is not an object")
        authority_body = dict(authority)
        authority_supplied = authority_body.pop("digest", None)
        authority_actual = "sha256:" + hashlib.sha256(_canonical_bytes(authority_body)).hexdigest()
        if authority_supplied != authority_actual or authority_actual != value["authority_deployment_digest"]:
            raise ReadinessManifestError("authority deployment evidence digest drifted")
        try:
            verify_authority_deployment_evidence(authority)
        except AuthorityDeploymentError as error:
            raise ReadinessManifestError(str(error)) from error
        if authority.get("record_type") != "stage-d-authority-deployment-evidence-v1":
            raise ReadinessManifestError("authority deployment evidence record type is invalid")
        if authority.get("status") not in {"blocked", "pass"}:
            raise ReadinessManifestError("authority deployment evidence status is invalid")
        if authority.get("provider_calls") != 0 or authority.get("credentials_read") is not False:
            raise ReadinessManifestError("authority deployment evidence records external activity")
    return dict(value)


__all__ = [
    "READINESS_MANIFEST_FIELDS",
    "ReadinessManifestError",
    "canonical_readiness_manifest_digest",
    "validate_readiness_manifest",
]
