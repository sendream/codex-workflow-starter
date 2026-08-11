"""Fail-closed validation for the tracked, non-authorizing Stage-D readiness bundle."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from pathlib import PurePosixPath
from typing import Mapping

from .generation_contract import E3_SOL_HIGH_GENERATION, LIVE_SOL_HIGH_GENERATION
from .route_readiness import ROUTE_READINESS_CHECKS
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
HISTORICAL_READINESS_MANIFEST_FIELDS = frozenset(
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
READINESS_MANIFEST_FIELDS = HISTORICAL_READINESS_MANIFEST_FIELDS | frozenset(
    {
        "experiment_generation",
        "auth_metadata_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "model_call_count",
    }
)
_E4_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
_ROUTE_READINESS_FIELDS = frozenset(
    {
        "record_type",
        "experiment_generation",
        "model",
        "reasoning_effort",
        "auth_metadata_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "passed",
        "checks",
        "failure_code",
        "model_call_count",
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


def _validate_runtime_binding(
    root: Path, value: Mapping[str, object], *, require_current: bool
) -> None:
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
    if require_current and value["source_digest"] != current_source:
        raise ReadinessManifestError("readiness source digest is stale for current HEAD")


def _validate_live_route_readiness(value: object) -> dict[str, object]:
    if type(value) is not dict or set(value) != _ROUTE_READINESS_FIELDS:
        raise ReadinessManifestError("route readiness artifact fields are not closed")
    route = dict(value)
    if route["record_type"] != "stage-d-route-readiness-v2":
        raise ReadinessManifestError("route readiness artifact type is not live e3")
    if route["experiment_generation"] != E3_SOL_HIGH_GENERATION:
        raise ReadinessManifestError("route readiness generation is not historical e3")
    if route["model"] != "gpt-5.6-sol" or route["reasoning_effort"] != "high":
        raise ReadinessManifestError("route readiness model route drifted")
    for field in (
        "auth_metadata_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "digest",
    ):
        _digest(route[field], f"route readiness {field}")
    checks = route["checks"]
    if (
        type(checks) is not dict
        or set(checks) != ROUTE_READINESS_CHECKS
        or any(value is not True for value in checks.values())
    ):
        raise ReadinessManifestError("route readiness checks are not complete")
    if (
        route["passed"] is not True
        or route["failure_code"] is not None
        or route["model_call_count"] != 0
    ):
        raise ReadinessManifestError("route readiness is not a zero-model pass")
    body = dict(route)
    supplied = body.pop("digest")
    if canonical_readiness_manifest_digest(body) != supplied:
        raise ReadinessManifestError("route readiness artifact body digest is invalid")
    return route


def _validate_readiness_manifest(
    value: object,
    *,
    root: Path | None = None,
    expected_implementation_head: str | None = None,
    expected_runtime_commit: str | None = None,
    expected_source_digest: str | None = None,
    expected_experiment_generation: str | None = None,
    expected_auth_metadata_digest: str | None = None,
    expected_auth_route_contract_digest: str | None = None,
    expected_network_policy_digest: str | None = None,
    expected_egress_guard_digest: str | None = None,
    _verify_test_receipt: bool = True,
    _historical: bool = False,
) -> dict[str, object]:
    """Validate one closed, non-authorizing readiness manifest."""

    if type(value) is not dict:
        raise ReadinessManifestError("readiness manifest must be an object")
    fields = (
        HISTORICAL_READINESS_MANIFEST_FIELDS
        if _historical
        else READINESS_MANIFEST_FIELDS
    )
    if set(value) != fields:
        raise ReadinessManifestError("readiness manifest fields are not closed")
    expected_type = (
        "stage-d-readiness-manifest-v1"
        if _historical
        else "stage-d-readiness-manifest-v2"
    )
    expected_version = 1 if _historical else 2
    if value["record_type"] != expected_type or value["schema_version"] != expected_version:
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
    if not _historical:
        if value["experiment_generation"] != E3_SOL_HIGH_GENERATION:
            raise ReadinessManifestError("readiness manifest generation is not historical e3")
        for field in (
            "auth_metadata_digest",
            "auth_route_contract_digest",
            "network_policy_digest",
            "egress_guard_digest",
        ):
            _digest(value[field], f"readiness manifest {field}")
        if value["model_call_count"] != 0:
            raise ReadinessManifestError("readiness manifest is not zero-model")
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
    for expected, field in (
        (expected_experiment_generation, "experiment_generation"),
        (expected_auth_metadata_digest, "auth_metadata_digest"),
        (expected_auth_route_contract_digest, "auth_route_contract_digest"),
        (expected_network_policy_digest, "network_policy_digest"),
        (expected_egress_guard_digest, "egress_guard_digest"),
    ):
        if not _historical and expected is not None and value[field] != expected:
            raise ReadinessManifestError(f"readiness manifest {field} drifted")
    body = {key: item for key, item in value.items() if key != "digest"}
    if canonical_readiness_manifest_digest(body) != value["digest"]:
        raise ReadinessManifestError("readiness manifest digest is not self-consistent")
    if root is not None:
        base = Path(root).resolve()
        _validate_runtime_binding(base, value, require_current=not _historical)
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
        if not _historical:
            route = _validate_live_route_readiness(route)
            for field in (
                "experiment_generation",
                "auth_metadata_digest",
                "auth_route_contract_digest",
                "network_policy_digest",
                "egress_guard_digest",
                "model_call_count",
            ):
                if route[field] != value[field]:
                    raise ReadinessManifestError(
                        f"route readiness and manifest drifted at {field}"
                    )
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


def _validate_pure_current_shape_readiness_manifest(
    value: object,
    *,
    record_type: str,
    schema_version: int,
    generation: str,
) -> dict[str, object]:
    """Validate a v2/v3 manifest record without filesystem or Git access."""

    if type(value) is not dict or set(value) != READINESS_MANIFEST_FIELDS:
        raise ReadinessManifestError("readiness manifest fields are not closed")
    result = dict(value)
    expected: dict[str, object] = {
        "record_type": record_type,
        "schema_version": schema_version,
        "experiment_generation": generation,
        "credential_boundary": True,
        "status": "prepared-not-authorized",
        "provider_calls": 0,
        "credentials_read": False,
        "canary_authorized": False,
        "screen_authorized": False,
        "formal_authorized": False,
        "model_call_count": 0,
    }
    if any(
        type(result[field]) is not type(expected_value)
        or result[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise ReadinessManifestError("readiness manifest type or fixed value is invalid")
    for field in ("implementation_head", "runtime_commit"):
        if type(result[field]) is not str or _COMMIT.fullmatch(result[field]) is None:
            raise ReadinessManifestError(f"readiness manifest {field} is invalid")
    for field in (
        "source_digest",
        "test_receipt_digest",
        "route_readiness_digest",
        "run_manifest_digest",
        "authority_deployment_digest",
        "auth_metadata_digest",
        "auth_route_contract_digest",
        "network_policy_digest",
        "egress_guard_digest",
        "digest",
    ):
        if type(result[field]) is not str:
            raise ReadinessManifestError(f"readiness manifest {field} is invalid")
        _digest(result[field], f"readiness manifest {field}")
    for field in (
        "test_receipt_path",
        "route_readiness_path",
        "run_manifest_path",
        "authority_deployment_path",
    ):
        if type(result[field]) is not str:
            raise ReadinessManifestError(f"readiness manifest {field} is invalid")
        _path(result[field], field)
    for field in ("test_count", "executed_count", "skip_count"):
        if type(result[field]) is not int or result[field] < 0:
            raise ReadinessManifestError(f"readiness manifest {field} is invalid")
    if (
        result["test_count"] < 1
        or result["executed_count"] + result["skip_count"] != result["test_count"]
        or type(result["test_command"]) is not str
        or not result["test_command"]
    ):
        raise ReadinessManifestError("readiness manifest test closure is invalid")
    body = dict(result)
    supplied = body.pop("digest")
    if canonical_readiness_manifest_digest(body) != supplied:
        raise ReadinessManifestError("readiness manifest digest is not self-consistent")
    return result


def validate_dormant_e4_readiness_manifest(value: object) -> dict[str, object]:
    """Validate dormant e4 readiness manifest v3 without live admission."""

    return _validate_pure_current_shape_readiness_manifest(
        value,
        record_type="stage-d-readiness-manifest-v3",
        schema_version=3,
        generation=_E4_SOL_HIGH_GENERATION,
    )


def validate_e4_readiness_manifest_v3(value: object) -> dict[str, object]:
    """Validate only the explicit e4 readiness-manifest v3 candidate."""

    return validate_dormant_e4_readiness_manifest(value)


def validate_dormant_e4_readiness_bundle(
    *,
    route_readiness: object,
    readiness_manifest: object,
    authorization_packet: object,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
) -> dict[str, object]:
    """Cross-bind v3 readiness only after complete dormant boundary validation."""

    try:
        def exact_snapshot(candidate: object) -> object:
            if type(candidate) is dict:
                copied: dict[str, object] = {}
                for key, item in dict.items(candidate):
                    if type(key) is not str:
                        raise ReadinessManifestError(
                            "dormant e4 readiness bundle is not exact JSON"
                        )
                    copied[key] = exact_snapshot(item)
                return copied
            if type(candidate) is list:
                return [exact_snapshot(item) for item in list.__iter__(candidate)]
            if candidate is None or type(candidate) in {str, int, bool}:
                return candidate
            raise ReadinessManifestError(
                "dormant e4 readiness bundle is not exact JSON"
            )

        route_readiness = exact_snapshot(route_readiness)
        readiness_manifest = exact_snapshot(readiness_manifest)
        authorization_packet = exact_snapshot(authorization_packet)
        validation_context = exact_snapshot(validation_context)
        from .live_boundary import validate_dormant_e4_boundary
        from .manifest import validate_dormant_e4_manifest
        from .route_readiness import validate_dormant_e4_route_readiness_runtime

        boundary = validate_dormant_e4_boundary(
            authorization_packet=authorization_packet,
            validation_context=validation_context,
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
        if (
            boundary["execution_locked"] is not True
            or boundary["permit_issued"] is not False
            or type(validation_context) is not dict
        ):
            raise ReadinessManifestError(
                "dormant e4 readiness boundary is not locked"
            )
        manifest = validate_dormant_e4_manifest(validation_context["manifest"])
        readiness = validate_dormant_e4_readiness_manifest(readiness_manifest)
        route = validate_dormant_e4_route_readiness_runtime(
            route_readiness,
            expected_auth_route_contract_digest=manifest[
                "auth_route_contract_digest"
            ],
            expected_network_policy_digest=manifest["network_policy_digest"],
            expected_egress_guard_digest=manifest["egress_guard_digest"],
        )
        if type(authorization_packet) is not dict:
            raise ReadinessManifestError("dormant e4 phase packet is invalid")
        packet = dict(authorization_packet)
        if (
            readiness["experiment_generation"] != manifest["experiment_generation"]
            or readiness["source_digest"] != manifest["source_digest"]
            or readiness["digest"] != manifest["readiness_manifest_digest"]
            or readiness["route_readiness_digest"] != route["digest"]
            or readiness["auth_route_contract_digest"]
            != route["auth_route_contract_digest"]
            or readiness["network_policy_digest"] != route["network_policy_digest"]
            or readiness["egress_guard_digest"] != route["egress_guard_digest"]
            or packet.get("experiment_generation") != manifest["experiment_generation"]
            or packet.get("authorization_phase") != manifest["authorization_phase"]
            or packet.get("manifest_digest") != manifest["self_digest"]
            or packet.get("schedule_digest") != manifest["schedule_digest"]
            or packet.get("decision_contracts_digest")
            != manifest["decision_contracts_digest"]
            or packet.get("ledger_header_digest")
            != manifest["ledger_header_digest"]
            or packet.get("execution_locked") is not True
        ):
            raise ReadinessManifestError("dormant e4 readiness bundle drifted")
        for field in (
            "operator_risk_acceptance_digest",
            "operator_risk_review_digest",
        ):
            value = packet.get(field)
            if value is not None and (
                type(value) is not str or _DIGEST.fullmatch(value) is None
            ):
                raise ReadinessManifestError("dormant e4 risk digest is invalid")
        return {
            "record_type": "stage_d_dormant_e4_readiness_bundle_v1",
            "schema_version": 1,
            "experiment_generation": manifest["experiment_generation"],
            "authorization_phase": manifest["authorization_phase"],
            "route_readiness_digest": route["digest"],
            "readiness_manifest_digest": readiness["digest"],
            "phase_manifest_digest": manifest["self_digest"],
            "phase_packet_digest": packet["self_digest"],
            "operator_risk_acceptance_digest": packet[
                "operator_risk_acceptance_digest"
            ],
            "operator_risk_review_digest": packet["operator_risk_review_digest"],
            "schedule_digest": packet["schedule_digest"],
            "decision_contracts_digest": packet["decision_contracts_digest"],
            "ledger_header_digest": packet["ledger_header_digest"],
            "status": "prepared-not-authorized",
            "execution_locked": True,
            "model_call_count": 0,
        }
    except ReadinessManifestError:
        raise
    except Exception:
        raise ReadinessManifestError("dormant e4 readiness bundle is invalid") from None


def parse_historical_readiness_manifest(value: object) -> dict[str, object]:
    """Parse superseded e3 readiness manifest v2 for audit use only."""

    return _validate_pure_current_shape_readiness_manifest(
        value,
        record_type="stage-d-readiness-manifest-v2",
        schema_version=2,
        generation=E3_SOL_HIGH_GENERATION,
    )


def validate_readiness_manifest(
    value: object,
    *,
    root: Path | None = None,
    expected_implementation_head: str | None = None,
    expected_runtime_commit: str | None = None,
    expected_source_digest: str | None = None,
    expected_experiment_generation: str | None = None,
    expected_auth_metadata_digest: str | None = None,
    expected_auth_route_contract_digest: str | None = None,
    expected_network_policy_digest: str | None = None,
    expected_egress_guard_digest: str | None = None,
    _verify_test_receipt: bool = True,
) -> dict[str, object]:
    """Validate only the current non-authorizing e3 readiness manifest."""

    if expected_experiment_generation is None:
        expected_experiment_generation = E3_SOL_HIGH_GENERATION

    return _validate_readiness_manifest(
        value,
        root=root,
        expected_implementation_head=expected_implementation_head,
        expected_runtime_commit=expected_runtime_commit,
        expected_source_digest=expected_source_digest,
        expected_experiment_generation=expected_experiment_generation,
        expected_auth_metadata_digest=expected_auth_metadata_digest,
        expected_auth_route_contract_digest=expected_auth_route_contract_digest,
        expected_network_policy_digest=expected_network_policy_digest,
        expected_egress_guard_digest=expected_egress_guard_digest,
        _verify_test_receipt=_verify_test_receipt,
        _historical=False,
    )


def validate_historical_readiness_manifest(
    value: object,
    *,
    root: Path | None = None,
    expected_implementation_head: str | None = None,
    expected_runtime_commit: str | None = None,
    expected_source_digest: str | None = None,
    _verify_test_receipt: bool = True,
) -> dict[str, object]:
    """Parse and close a v1 readiness artifact without reopening live admission."""

    return _validate_readiness_manifest(
        value,
        root=root,
        expected_implementation_head=expected_implementation_head,
        expected_runtime_commit=expected_runtime_commit,
        expected_source_digest=expected_source_digest,
        _verify_test_receipt=_verify_test_receipt,
        _historical=True,
    )


__all__ = [
    "HISTORICAL_READINESS_MANIFEST_FIELDS",
    "READINESS_MANIFEST_FIELDS",
    "ReadinessManifestError",
    "canonical_readiness_manifest_digest",
    "parse_historical_readiness_manifest",
    "validate_dormant_e4_readiness_manifest",
    "validate_dormant_e4_readiness_bundle",
    "validate_e4_readiness_manifest_v3",
    "validate_historical_readiness_manifest",
    "validate_readiness_manifest",
]
