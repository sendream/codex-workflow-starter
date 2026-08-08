"""One separately authorized, non-Benchmark transport canary."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from .adapter import AgentRequest, AgentRun, AuthorizedCommandAdapter
from .case_contract import CaseContractError, parse_candidate_trial_output
from .failure_taxonomy import (
    classify_process_failure,
    diagnostic_bytes,
    summary_digest,
)
from .generation_termination import (
    abort_completion_authority,
    complete_generation_lease,
    ensure_completion_authority_ready,
    generation_state_root_from_boundary,
    prepare_completion_authority,
    receipt_consumption_path,
    record_generation_termination,
    validate_generation_completion_record,
    validate_generation_termination_record,
)
from .generation_contract import validate_generation_name, validate_live_generation_name
from .live_boundary import LiveRunPermit
from .egress_guard import (
    EGRESS_GUARD_ID,
    EgressGuardError,
    egress_guard_receipt_digest,
)
from .egress_receipt import (
    EGRESS_RECEIPT_RECORD_TYPE,
    EgressReceiptError,
    RECEIPT_COUNTER_FIELDS,
    RECEIPT_LIMIT_FIELDS,
    open_safe_directory,
)


_GENERATION = re.compile(r"^ghb-stage-d-g10-[a-z0-9][a-z0-9-]{2,95}$")
_HISTORICAL_PROJECTION = "stage-d-transport-canary-historical-normalization-v1"
_EGRESS_RECEIPT_FIELDS = frozenset(
    {
        "record_type",
        "guard_id",
        "guard_instance_id",
        "experiment_generation",
        "authorization_id",
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "boundary_digest",
        "auth_route_contract_digest",
        "policy_digest",
        "state",
        "limits",
        "counters",
        "self_digest",
    }
)
# This is a closed failure taxonomy for the transport-canary report.  The
# process classifier is the producer, but persisted historical evidence must
# not accept an arbitrary re-written label merely because its self-digest was
# updated.
_FAILURE_CLASSIFICATIONS = frozenset(
    {
        ("launch", "process_launch_failed"),
        ("cli_argument", "invalid_cli_argument"),
        ("protocol", "timeout"),
        ("protocol", "output_limit_exceeded"),
        ("model_route", "model_unavailable"),
        ("authentication", "authentication_rejected"),
        ("provider", "provider_rate_limited"),
        ("output_schema", "output_schema_rejected"),
        ("candidate_output", "candidate_output_invalid"),
        ("authority", "completion_authority_commit_failed"),
        ("launch", "receipt_persistence_failed"),
        ("provider", "unknown_nonzero_exit"),
    }
)
_FAILURE_RETRYABILITY = {
    "process_launch_failed": False,
    "invalid_cli_argument": False,
    "timeout": True,
    "output_limit_exceeded": False,
    "model_unavailable": False,
    "authentication_rejected": False,
    "provider_rate_limited": True,
    "output_schema_rejected": False,
    "candidate_output_invalid": False,
    "completion_authority_commit_failed": False,
    "receipt_persistence_failed": False,
    "unknown_nonzero_exit": False,
}
# The only historical canary currently admitted is bound to a public,
# redacted source-record preimage committed under docs/evidence.  This digest
# is intentionally independent of the report/termination self-digests.
_HISTORICAL_SOURCE_RECORD_DIGEST = "sha256:c2a1a101cf43fffe196fc6a74bbba29810d46346648c79667de0c713ec473006"
_HISTORICAL_TERMINATED_AT_UTC = "2026-08-04T14:54:54Z"


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _json_digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return _digest(payload)


def _completion_reservation_binding(
    *,
    generation: str,
    authorization_id: str,
    scope_digest: object,
    boundary_digest: str,
    source_digest: object,
    manifest_digest: str,
    nonce_digest: str,
) -> bytes:
    """Canonical facts the external authority reserves before execution."""

    body = {
        "record_type": "stage-d-canary-completion-reservation-v1",
        "experiment_generation": generation,
        "authorization_id": authorization_id,
        "authorization_scope_digest": scope_digest,
        "boundary_digest": boundary_digest,
        "stage_d_source_digest": source_digest,
        "manifest_digest": manifest_digest,
        "single_use_nonce_digest": nonce_digest,
    }
    return json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")


def _historical_source_record_projection(value: Mapping[str, object]) -> dict[str, object]:
    """Project immutable execution facts into the committed source preimage."""

    return {
        "record_type": "stage-d-transport-canary-source-record-v1",
        "experiment_generation": value["experiment_generation"],
        "authorization_id": value["authorization_id"],
        "authorization_phase": value["authorization_phase"],
        "authorization_scope_digest": value["authorization_scope_digest"],
        "single_use_nonce_digest": value["single_use_nonce_digest"],
        "started_at_utc": value["started_at_utc"],
        "finished_at_utc": value["finished_at_utc"],
        "passed": value["passed"],
        "attempt_count": value["attempt_count"],
        "model_call_count": value["model_call_count"],
        "return_code": value["return_code"],
        "failure_stage": value["failure_stage"],
        "failure_code": value["failure_code"],
        "failure_retryable": value["failure_retryable"],
        "failure_diagnostic_status": value["failure_diagnostic_status"],
        "failure_diagnostic_closure": value["failure_diagnostic_closure"],
        "failure_summary_digest": value["failure_summary_digest"],
        "output_digest": value["output_digest"],
        "prompt_digest": value["prompt_digest"],
        "model": value["model"],
        "reasoning_effort": value["reasoning_effort"],
        "manifest_digest": value["manifest_digest"],
        "boundary_digest": value["boundary_digest"],
        "stage_d_source_digest": value["stage_d_source_digest"],
    }


@dataclass(frozen=True, slots=True)
class TransportCanaryResult:
    experiment_generation: str
    authorization_id: str
    model: str
    reasoning_effort: str
    manifest_digest: str
    boundary_digest: str
    prompt_digest: str
    passed: bool
    attempt_count: int
    model_call_count: int
    return_code: int | None
    failure_stage: str | None
    failure_code: str | None
    output_digest: str
    report_digest: str
    failure_summary_digest: str | None = None
    authorization_phase: str = "canary"
    single_use_nonce: str = ""
    failure_retryable: bool | None = None
    failure_diagnostic: Mapping[str, object] | None = None
    failure_diagnostic_status: str = "not-retained"
    failure_diagnostic_closure: str = "summary-digest-only"
    authorization_scope_digest: str = ""
    single_use_nonce_digest: str = ""
    started_at_utc: str = ""
    finished_at_utc: str = ""
    generation_termination_digest: str | None = None
    egress_receipt_digest: str | None = None


_ISSUED_RECEIPTS: dict[str, TransportCanaryResult] = {}
_RECEIPT_PATHS: dict[str, Path] = {}
_CONSUMED_RECEIPTS: set[str] = set()
_RECEIPT_LOCK = threading.Lock()

_RECEIPT_FIELDS = frozenset(
    {
        "record_type",
        "experiment_generation",
        "authorization_id",
        "authorization_phase",
        "model",
        "reasoning_effort",
        "manifest_digest",
        "boundary_digest",
        "prompt_digest",
        "passed",
        "attempt_count",
        "model_call_count",
        "return_code",
        "failure_stage",
        "failure_code",
        "output_digest",
        "report_digest",
        "failure_summary_digest",
        "failure_retryable",
        "failure_diagnostic",
        "failure_diagnostic_status",
        "failure_diagnostic_closure",
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "started_at_utc",
        "finished_at_utc",
        "generation_termination_digest",
        "egress_receipt_digest",
        "report_relative_path",
        "report_bytes_digest",
        "source_record_relative_path",
        "source_record_digest",
        "receipt_digest",
    }
)

_SOURCE_RECORD_FIELDS = frozenset(
    {
        "record_type",
        "experiment_generation",
        "report_digest",
        "report_bytes_digest",
        "report_storage_status",
        "provider_output_status",
        "normalized_report_status",
        "source_record_digest",
    }
)


def is_issued_transport_canary_receipt(value: object) -> bool:
    """Return true only for the exact object issued by this process."""

    if type(value) is not TransportCanaryResult:
        return False
    with _RECEIPT_LOCK:
        return _ISSUED_RECEIPTS.get(value.report_digest) is value


def consume_transport_canary_receipt(value: object) -> None:
    """Consume a runner-issued receipt exactly once."""

    if not is_issued_transport_canary_receipt(value):
        raise ValueError("transport canary receipt was not issued by the runner")
    assert isinstance(value, TransportCanaryResult)
    with _RECEIPT_LOCK:
        if value.report_digest in _CONSUMED_RECEIPTS:
            raise ValueError("transport canary receipt has already been consumed")
        receipt_path = _RECEIPT_PATHS.get(value.report_digest)
        if receipt_path is not None:
            marker = receipt_consumption_path(value.report_digest)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            try:
                fd = os.open(marker, flags, 0o600)
            except FileExistsError as error:
                raise ValueError("transport canary receipt has already been consumed") from error
            except OSError as error:
                raise ValueError("transport canary receipt consumption cannot be persisted") from error
            try:
                os.write(fd, value.report_digest.encode("ascii"))
                os.fsync(fd)
            finally:
                os.close(fd)
        _CONSUMED_RECEIPTS.add(value.report_digest)


def _receipt_projection(
    value: TransportCanaryResult,
    *,
    report_relative_path: str,
    report_bytes_digest: str,
) -> dict[str, object]:
    return {
        "record_type": "stage-d-transport-canary-receipt-v1",
        "experiment_generation": value.experiment_generation,
        "authorization_id": value.authorization_id,
        "authorization_phase": value.authorization_phase,
        "model": value.model,
        "reasoning_effort": value.reasoning_effort,
        "manifest_digest": value.manifest_digest,
        "boundary_digest": value.boundary_digest,
        "prompt_digest": value.prompt_digest,
        "passed": value.passed,
        "attempt_count": value.attempt_count,
        "model_call_count": value.model_call_count,
        "return_code": value.return_code,
        "failure_stage": value.failure_stage,
        "failure_code": value.failure_code,
        "output_digest": value.output_digest,
        "report_digest": value.report_digest,
        "failure_summary_digest": value.failure_summary_digest,
        "failure_retryable": value.failure_retryable,
        "failure_diagnostic": (
            dict(value.failure_diagnostic)
            if value.failure_diagnostic is not None
            else None
        ),
        "failure_diagnostic_status": value.failure_diagnostic_status,
        "failure_diagnostic_closure": value.failure_diagnostic_closure,
        "authorization_scope_digest": value.authorization_scope_digest,
        "single_use_nonce_digest": value.single_use_nonce_digest,
        "started_at_utc": value.started_at_utc,
        "finished_at_utc": value.finished_at_utc,
        "generation_termination_digest": value.generation_termination_digest,
        "egress_receipt_digest": value.egress_receipt_digest,
        "report_relative_path": report_relative_path,
        "report_bytes_digest": report_bytes_digest,
    }


def _result_from_canonical_report(report: Mapping[str, object]) -> TransportCanaryResult:
    """Build a receipt result only from a validated canonical report.

    Persisted receipt fields are transport metadata, not an independent source
    of truth.  Rehydration must therefore use the report projection after the
    report validator has checked its closed schema, failure taxonomy and
    self-digest.
    """

    return TransportCanaryResult(
        experiment_generation=report["experiment_generation"],
        authorization_id=report["authorization_id"],
        model=report["model"],
        reasoning_effort=report["reasoning_effort"],
        manifest_digest=report["manifest_digest"],
        boundary_digest=report["boundary_digest"],
        prompt_digest=report["prompt_digest"],
        passed=report["passed"],
        attempt_count=report["attempt_count"],
        model_call_count=report["model_call_count"],
        return_code=report["return_code"],
        failure_stage=report["failure_stage"],
        failure_code=report["failure_code"],
        output_digest=report["output_digest"],
        report_digest=report["report_digest"],
        failure_summary_digest=report["failure_summary_digest"],
        authorization_phase=report["authorization_phase"],
        single_use_nonce="",
        failure_retryable=report["failure_retryable"],
        failure_diagnostic=report["failure_diagnostic"],
        failure_diagnostic_status=report["failure_diagnostic_status"],
        failure_diagnostic_closure=report["failure_diagnostic_closure"],
        authorization_scope_digest=report["authorization_scope_digest"],
        single_use_nonce_digest=report["single_use_nonce_digest"],
        started_at_utc=report["started_at_utc"],
        finished_at_utc=report["finished_at_utc"],
        generation_termination_digest=report["generation_termination_digest"],
        egress_receipt_digest=report.get("egress_receipt_digest"),
    )


def persist_transport_canary_receipt(
    value: TransportCanaryResult,
    *,
    report_path: Path,
    receipt_root: Path,
) -> Path:
    """Persist a nonce-free receipt for a later independent process."""

    if type(value) is not TransportCanaryResult:
        raise ValueError("transport canary receipt value is invalid")
    report_path = Path(report_path)
    receipt_root = Path(receipt_root)
    if report_path.is_symlink() or not report_path.is_file():
        raise ValueError("transport canary report path is unsafe or missing")
    if receipt_root.is_symlink() or not receipt_root.is_dir():
        raise ValueError("transport canary receipt root is unsafe or missing")
    try:
        relative = report_path.resolve().relative_to(receipt_root.resolve())
    except ValueError as error:
        raise ValueError("transport canary report is outside receipt root") from error
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("transport canary report path is not relative")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    validate_persisted_transport_canary_report(report)
    if report.get("report_digest") != value.report_digest:
        raise ValueError("transport canary receipt report digest drifted")
    report_bytes_digest = _digest(report_path.read_bytes())
    source_body = {
        "record_type": "stage-d-transport-canary-source-record-v2",
        "experiment_generation": value.experiment_generation,
        "report_digest": value.report_digest,
        "report_bytes_digest": report_bytes_digest,
        "report_storage_status": "retained-in-receipt-root",
        "provider_output_status": "redacted-only",
        "normalized_report_status": "validated-canonical-report",
    }
    source_record = dict(source_body)
    source_record["source_record_digest"] = _json_digest(source_body)
    source_path = receipt_root / "canary-source-record.json"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(source_path, flags, 0o600)
    except FileExistsError as error:
        raise ValueError("transport canary source record already exists") from error
    try:
        os.write(fd, json.dumps(source_record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    body = _receipt_projection(
        value,
        report_relative_path=relative.as_posix(),
        report_bytes_digest=report_bytes_digest,
    )
    body["source_record_relative_path"] = source_path.relative_to(receipt_root).as_posix()
    body["source_record_digest"] = source_record["source_record_digest"]
    receipt = dict(body)
    receipt["receipt_digest"] = _json_digest(body)
    path = receipt_root / "canary-receipt.json"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError as error:
        raise ValueError("transport canary receipt already exists") from error
    try:
        os.write(fd, json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    with _RECEIPT_LOCK:
        _RECEIPT_PATHS[value.report_digest] = path
    return path


def load_transport_canary_receipt(path: Path) -> TransportCanaryResult:
    """Load and validate a persisted receipt in a fresh process."""

    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("transport canary receipt path is unsafe or missing")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping) or set(value) != _RECEIPT_FIELDS:
        raise ValueError("transport canary receipt fields are not closed")
    if value["record_type"] != "stage-d-transport-canary-receipt-v1":
        raise ValueError("transport canary receipt type is invalid")
    body = dict(value)
    supplied_digest = body.pop("receipt_digest")
    if not isinstance(supplied_digest, str) or _json_digest(body) != supplied_digest:
        raise ValueError("transport canary receipt digest is invalid")
    report_path = path.parent / str(value["report_relative_path"])
    try:
        report_path.resolve().relative_to(path.parent.resolve())
    except ValueError as error:
        raise ValueError("transport canary receipt report escapes receipt root") from error
    if report_path.is_symlink() or not report_path.is_file():
        raise ValueError("transport canary receipt report is unsafe or missing")
    source_path = path.parent / str(value["source_record_relative_path"])
    try:
        source_path.resolve().relative_to(path.parent.resolve())
    except ValueError as error:
        raise ValueError("transport canary receipt source record escapes receipt root") from error
    if source_path.is_symlink() or not source_path.is_file():
        raise ValueError("transport canary receipt source record is unsafe or missing")
    source = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(source, Mapping) or set(source) != _SOURCE_RECORD_FIELDS:
        raise ValueError("transport canary source record fields are not closed")
    source_body = dict(source)
    source_digest = source_body.pop("source_record_digest")
    if not isinstance(source_digest, str) or _json_digest(source_body) != source_digest:
        raise ValueError("transport canary source record digest is invalid")
    if source_digest != value["source_record_digest"]:
        raise ValueError("transport canary source record digest drifted")
    if source["record_type"] != "stage-d-transport-canary-source-record-v2":
        raise ValueError("transport canary source record type is invalid")
    if source["report_digest"] != value["report_digest"]:
        raise ValueError("transport canary source record report digest drifted")
    if source["report_bytes_digest"] != value["report_bytes_digest"]:
        raise ValueError("transport canary source record bytes digest drifted")
    if source["report_storage_status"] != "retained-in-receipt-root":
        raise ValueError("transport canary source record storage status is invalid")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    validate_persisted_transport_canary_report(report)
    if report["passed"] is True:
        try:
            validate_generation_completion_record(
                str(report["experiment_generation"]),
                report_digest=str(report["report_digest"]),
            )
        except (OSError, TypeError, ValueError) as error:
            raise ValueError("transport canary receipt lacks authority completion proof") from error
    if report.get("report_digest") != value["report_digest"]:
        raise ValueError("transport canary receipt report digest drifted")
    if _digest(report_path.read_bytes()) != value["report_bytes_digest"]:
        raise ValueError("transport canary receipt report bytes drifted")
    result = _result_from_canonical_report(report)
    expected_body = _receipt_projection(
        result,
        report_relative_path=value["report_relative_path"],
        report_bytes_digest=value["report_bytes_digest"],
    )
    expected_body["source_record_relative_path"] = value["source_record_relative_path"]
    expected_body["source_record_digest"] = source_digest
    supplied_body = dict(value)
    supplied_body.pop("receipt_digest")
    if supplied_body != expected_body:
        raise ValueError("transport canary receipt does not match canonical report projection")
    with _RECEIPT_LOCK:
        _ISSUED_RECEIPTS[result.report_digest] = result
        _RECEIPT_PATHS[result.report_digest] = path
    return result


def build_transport_canary_prompt(*, generation: str) -> bytes:
    """Build a four-case RPC envelope with no Benchmark identities."""

    if _GENERATION.fullmatch(generation) is None:
        raise ValueError("transport canary generation is invalid")
    value = {
        "protocol_version": "stage-d-task-bundle-v1",
        "cases": [
            {
                "channel_mode": "rpc",
                "case_input": {
                    "challenge": "transport_ack",
                    "nonce": f"{generation}:{index}",
                },
                "policy_document": {
                    "policy": "transport-only",
                    "response_shape": "bounded-json",
                },
            }
            for index in range(4)
        ],
    }
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _failure_from_result(
    result: AgentRun,
    *,
    receipt_failure: bool = False,
) -> tuple[str | None, str | None, str | None, bool | None, dict[str, object] | None]:
    if result.failure_code == "receipt_persistence_failed":
        diagnostic = {
            "schema": "stage-d-failure-v1",
            "stage": "launch",
            "code": "receipt_persistence_failed",
            "retryable": False,
            "return_code": result.return_code,
            "byte_count": len(result.stderr),
            "raw_digest": _digest(result.stderr),
        }
        return (
            "launch",
            "receipt_persistence_failed",
            _digest(
                json.dumps(
                    diagnostic,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            ),
            False,
            diagnostic,
        )
    if result.stderr_overflow or result.failure_code == "output_limit_exceeded":
        evidence = classify_process_failure(
            stderr=result.stderr,
            return_code=result.return_code,
            timed_out=False,
            overflow=True,
        )
    elif result.timed_out:
        evidence = classify_process_failure(
            stderr=result.stderr, return_code=result.return_code, timed_out=True
        )
    elif receipt_failure:
        evidence = classify_process_failure(
            stderr=b"egress guard receipt invalid",
            return_code=result.return_code,
            timed_out=False,
            launch_error=True,
        )
    elif result.return_code != 0:
        evidence = classify_process_failure(
            stderr=result.stderr, return_code=result.return_code, timed_out=False
        )
    else:
        evidence = classify_process_failure(
            stderr=b"candidate output contract invalid",
            return_code=2,
            timed_out=False,
        )
    diagnostic = json.loads(diagnostic_bytes(evidence))
    return (
        evidence.stage,
        evidence.code,
        summary_digest(evidence),
        evidence.retryable,
        diagnostic,
    )


def _validate_canary_egress_receipt(
    run: AgentRun,
    *,
    root: Path,
    expected_root_identity: tuple[int, int],
) -> str:
    """Require a canonical persisted artifact with positive closed facts."""

    expected_path = root / "egress" / "guard-receipt-v2.json"
    if type(run.egress_receipt_path) is not type(Path()) or run.egress_receipt_path != expected_path:
        raise EgressGuardError("transport canary egress artifact path is invalid")
    root_fd = -1
    directory_fd = -1
    fd = -1
    try:
        root_fd, root_identity = open_safe_directory(root)
        if root_identity != expected_root_identity:
            raise EgressGuardError("transport canary evidence root identity drifted")
        directory_fd = os.open(
            "egress",
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        fd = os.open(
            "guard-receipt-v2.json",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=directory_fd,
        )
        file_stat = os.fstat(fd)
        if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_nlink != 1:
            raise EgressGuardError("transport canary egress artifact is unsafe")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > 1024 * 1024:
                raise EgressGuardError("transport canary egress artifact is too large")
            chunks.append(chunk)
        artifact = b"".join(chunks)
    except (OSError, EgressReceiptError):
        raise EgressGuardError("transport canary egress artifact is unavailable") from None
    finally:
        if fd >= 0:
            os.close(fd)
        if directory_fd >= 0:
            os.close(directory_fd)
        if root_fd >= 0:
            os.close(root_fd)
    try:
        receipt = json.loads(artifact)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise EgressGuardError("transport canary egress artifact is invalid") from None
    if type(receipt) is not dict:
        raise EgressGuardError("transport canary egress receipt is invalid")
    if (
        any(type(key) is not str for key in receipt)
        or set(receipt) != _EGRESS_RECEIPT_FIELDS
        or receipt.get("record_type") != EGRESS_RECEIPT_RECORD_TYPE
        or receipt.get("guard_id") != EGRESS_GUARD_ID
    ):
        raise EgressGuardError("transport canary egress receipt schema is invalid")
    historical_receipt = run.egress_receipt
    if historical_receipt is not None and (
        type(historical_receipt) is not dict or historical_receipt != receipt
    ):
        raise EgressGuardError("transport canary in-memory receipt drifted")
    try:
        canonical = json.dumps(
            receipt,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError):
        raise EgressGuardError("transport canary egress receipt is invalid") from None
    if artifact != canonical:
        raise EgressGuardError("transport canary egress artifact bytes drifted")
    if receipt.get("self_digest") != egress_guard_receipt_digest(receipt):
        raise EgressGuardError("transport canary egress receipt digest is invalid")
    if receipt.get("state") != "closed":
        raise EgressGuardError("transport canary egress receipt is not closed")
    counters = receipt.get("counters")
    limits = receipt.get("limits")
    if (
        type(counters) is not dict
        or any(type(key) is not str for key in counters)
        or set(counters) != RECEIPT_COUNTER_FIELDS
        or any(type(value) is not int or value < 0 for value in counters.values())
        or type(limits) is not dict
        or any(type(key) is not str for key in limits)
        or set(limits) != RECEIPT_LIMIT_FIELDS
        or any(type(value) is not int or value < 1 for value in limits.values())
    ):
        raise EgressGuardError("transport canary egress receipt counters are invalid")
    if (
        counters["connections_admitted"] < 1
        or counters["connections_completed"] != counters["connections_admitted"]
        or counters["tunnels_established"] < 1
        or counters["requests_denied"] != 0
        or counters["upstream_failures"] != 0
        or counters["bytes_total"] < 1
        or counters["active_connections"] != 0
        or counters["workers_alive"] != 0
    ):
        raise EgressGuardError("transport canary egress receipt lacks positive success facts")
    return _digest(artifact)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


_REPORT_FIELDS = frozenset(
    {
        "record_type",
        "experiment_generation",
        "authorization_id",
        "authorization_phase",
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "started_at_utc",
        "finished_at_utc",
        "passed",
        "attempt_count",
        "model_call_count",
        "return_code",
        "failure_stage",
        "failure_code",
        "failure_retryable",
        "failure_diagnostic",
        "failure_diagnostic_status",
        "failure_diagnostic_closure",
        "failure_summary_digest",
        "output_digest",
        "prompt_digest",
        "model",
        "reasoning_effort",
        "manifest_digest",
        "boundary_digest",
        "stage_d_source_digest",
        "egress_receipt_digest",
        "verification_source_digest",
        "evidence_mode",
        "historical_projection_version",
        "source_report_digest",
        "generation_termination_digest",
        "report_digest",
    }
)
_LEGACY_REPORT_FIELDS = _REPORT_FIELDS - {"egress_receipt_digest"}


def validate_persisted_transport_canary_report(
    value: object,
    *,
    expected_source_digest: str | None = None,
    expected_verification_source_digest: str | None = None,
    expected_source_record_digest: str | None = _HISTORICAL_SOURCE_RECORD_DIGEST,
) -> dict[str, object]:
    """Validate a canonical report without trusting a producer status field."""

    if not isinstance(value, Mapping):
        raise ValueError("transport canary report fields are not closed")
    report_fields = set(value)
    legacy_report = report_fields == _LEGACY_REPORT_FIELDS
    if report_fields != _REPORT_FIELDS and not legacy_report:
        raise ValueError("transport canary report fields are not closed")
    if value["record_type"] != "stage-d-transport-canary-v1":
        raise ValueError("transport canary report type is invalid")
    if (
        not isinstance(value["experiment_generation"], str)
        or _GENERATION.fullmatch(value["experiment_generation"]) is None
    ):
        raise ValueError("transport canary report generation is invalid")
    if not isinstance(value["authorization_id"], str) or not value["authorization_id"]:
        raise ValueError("transport canary report authorization identity is invalid")
    if value["model"] != "gpt-5.6-sol" or value["reasoning_effort"] != "high":
        raise ValueError("transport canary report route is invalid")
    for field in (
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "output_digest",
        "prompt_digest",
        "manifest_digest",
        "boundary_digest",
        "stage_d_source_digest",
        "verification_source_digest",
        "report_digest",
    ):
        if not isinstance(value[field], str) or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", value[field]
        ):
            raise ValueError(f"transport canary report {field} is invalid")
    if expected_source_digest is not None and value["stage_d_source_digest"] != expected_source_digest:
        raise ValueError("transport canary report source digest drifted")
    if (
        expected_verification_source_digest is not None
        and value["verification_source_digest"] != expected_verification_source_digest
    ):
        raise ValueError("transport canary report verification source digest drifted")
    if not isinstance(value["evidence_mode"], str) or value["evidence_mode"] not in {
        "runtime",
        "historical-normalized-projection",
    }:
        raise ValueError("transport canary report evidence mode is invalid")
    projection_version = value["historical_projection_version"]
    if value["evidence_mode"] == "runtime":
        if projection_version is not None:
            raise ValueError("runtime transport canary report has projection metadata")
    elif projection_version != _HISTORICAL_PROJECTION:
        raise ValueError("historical transport canary projection version is invalid")
    source_report_digest = value["source_report_digest"]
    if source_report_digest is not None and (
        not isinstance(source_report_digest, str)
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", source_report_digest)
    ):
        raise ValueError("transport canary source report digest is invalid")
    if value["evidence_mode"] == "runtime" and source_report_digest is not None:
        raise ValueError("runtime transport canary report cannot cite a source report")
    if value["evidence_mode"] == "historical-normalized-projection" and source_report_digest is None:
        raise ValueError("historical transport canary report needs a source report digest")
    timestamps: dict[str, datetime] = {}
    for field in ("started_at_utc", "finished_at_utc"):
        if not isinstance(value[field], str) or not value[field].endswith("Z"):
            raise ValueError(f"transport canary report {field} is invalid")
        try:
            parsed = datetime.fromisoformat(value[field][:-1] + "+00:00")
        except ValueError as error:
            raise ValueError(f"transport canary report {field} is invalid") from error
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError(f"transport canary report {field} is invalid")
        timestamps[field] = parsed
    if timestamps["finished_at_utc"] < timestamps["started_at_utc"]:
        raise ValueError("transport canary report finished before it started")
    if value["authorization_phase"] != "canary":
        raise ValueError("transport canary report phase is invalid")
    if value["return_code"] is not None and (
        type(value["return_code"]) is not int
    ):
        raise ValueError("transport canary report return code is invalid")
    if type(value["passed"]) is not bool:
        raise ValueError("transport canary report passed flag is invalid")
    if type(value["attempt_count"]) is not int or type(value["model_call_count"]) is not int:
        raise ValueError("transport canary report call counts are invalid")
    if value["attempt_count"] != 1 or value["model_call_count"] not in {0, 1}:
        raise ValueError("transport canary report call counts are invalid")
    closure = value["failure_diagnostic_closure"]
    if not isinstance(closure, str):
        raise ValueError("transport canary diagnostic closure is invalid")
    egress_receipt_digest_value = value.get("egress_receipt_digest")
    if egress_receipt_digest_value is not None and (
        not isinstance(egress_receipt_digest_value, str)
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", egress_receipt_digest_value)
    ):
        raise ValueError("transport canary egress receipt digest is invalid")
    if value["evidence_mode"] == "runtime" and value["passed"] is True:
        if egress_receipt_digest_value is None:
            raise ValueError("passed runtime transport canary lacks egress receipt")
    if value["passed"] is True:
        if (
            value["return_code"] != 0
            or value["failure_stage"] is not None
            or value["failure_code"] is not None
            or value["failure_retryable"] is not None
            or value["failure_diagnostic"] is not None
            or value["failure_diagnostic_status"] != "none"
            or closure != "not-applicable"
            or value["failure_summary_digest"] is not None
            or value["generation_termination_digest"] is not None
        ):
            raise ValueError("passed transport canary contains failure evidence")
    else:
        if value["evidence_mode"] == "runtime" and value["failure_diagnostic_status"] == "not-retained":
            raise ValueError("runtime transport canary failure classification must retain its redacted diagnostic")
        if (
            not isinstance(value["failure_stage"], str)
            or not value["failure_stage"]
            or not isinstance(value["failure_code"], str)
            or not value["failure_code"]
            or type(value["failure_retryable"]) is not bool
            or not isinstance(value["failure_diagnostic_status"], str)
            or value["failure_diagnostic_status"] not in {"available", "not-retained"}
            or not isinstance(value["failure_summary_digest"], str)
            or not isinstance(value["generation_termination_digest"], str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", value["failure_summary_digest"])
            or not re.fullmatch(
                r"sha256:[0-9a-f]{64}", value["generation_termination_digest"]
            )
        ):
            raise ValueError("failed transport canary lacks closed failure evidence")
        if value["failure_diagnostic_status"] == "available":
            if closure != "redacted-diagnostic-digest-bound":
                raise ValueError("available failure diagnostic closure is invalid")
            if not isinstance(value["failure_diagnostic"], Mapping):
                raise ValueError("available failure diagnostic is missing")
            diagnostic = dict(value["failure_diagnostic"])
            if _digest(
                json.dumps(
                    diagnostic,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            ) != value["failure_summary_digest"]:
                raise ValueError("failure diagnostic digest drifted")
            if diagnostic.get("stage") != value["failure_stage"] or diagnostic.get("code") != value["failure_code"]:
                raise ValueError("failure diagnostic classification drifted")
            if diagnostic.get("retryable") is not value["failure_retryable"]:
                raise ValueError("failure retryable classification drifted")
        else:
            if closure != "summary-digest-only":
                raise ValueError("not-retained failure diagnostic closure is invalid")
            if value["failure_diagnostic"] is not None:
                raise ValueError("not-retained failure diagnostic must be null")
        if (value["failure_stage"], value["failure_code"]) not in _FAILURE_CLASSIFICATIONS:
            raise ValueError("transport canary failure classification is not registered")
        if value["failure_retryable"] is not _FAILURE_RETRYABILITY[value["failure_code"]]:
            raise ValueError("transport canary failure retryability is not registered")
    if value["evidence_mode"] == "historical-normalized-projection":
        if expected_source_record_digest is not None and value["source_report_digest"] != expected_source_record_digest:
            raise ValueError("historical transport canary source record digest drifted")
        if _json_digest(_historical_source_record_projection(value)) != value["source_report_digest"]:
            raise ValueError("historical source record preimage is not reproducible")
    body = dict(value)
    supplied = body.pop("report_digest")
    if _json_digest(body) != supplied:
        raise ValueError("transport canary report digest is not self-consistent")
    return dict(value)


def validate_historical_canary_evidence(
    report: Mapping[str, object],
    termination: Mapping[str, object],
    *,
    expected_verification_source_digest: str,
    expected_source_record_digest: str = _HISTORICAL_SOURCE_RECORD_DIGEST,
) -> None:
    """Rebuild the normalized report-to-termination provenance chain."""

    validate_persisted_transport_canary_report(
        report,
        expected_source_digest=str(report["stage_d_source_digest"]),
        expected_verification_source_digest=expected_verification_source_digest,
        expected_source_record_digest=expected_source_record_digest,
    )
    validate_generation_termination_record(termination)
    if report["evidence_mode"] != "historical-normalized-projection":
        raise ValueError("historical evidence report mode is invalid")
    if termination["evidence_mode"] != "historical-normalized-projection":
        raise ValueError("historical termination mode is invalid")
    for field in ("experiment_generation", "authorization_id"):
        if termination[field] != report[field]:
            raise ValueError(f"historical evidence {field} drifted")
    for field in (
        "source_digest",
        "failure_stage",
        "failure_code",
        "failure_retryable",
        "started_at_utc",
        "finished_at_utc",
    ):
        if termination[field] != report[field if field != "source_digest" else "stage_d_source_digest"]:
            raise ValueError(f"historical evidence {field} drifted")
    if termination["source_report_digest"] != report["source_report_digest"]:
        raise ValueError("historical source report digest drifted")
    if termination["terminated_at_utc"] != _HISTORICAL_TERMINATED_AT_UTC:
        raise ValueError("historical termination timestamp is not anchored")
    if report["generation_termination_digest"] != termination["record_digest"]:
        raise ValueError("historical termination pointer drifted")
    pretermination = dict(report)
    pretermination.pop("report_digest")
    pretermination["generation_termination_digest"] = None
    expected_event_digest = _json_digest(pretermination)
    if termination["failure_event_digest"] != expected_event_digest:
        raise ValueError("historical failure event projection is not reproducible")


def _write_report(
    root: Path,
    body: Mapping[str, object],
) -> None:
    (root / "canary-report.json").write_text(
        json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )


def run_transport_canary(
    *,
    adapter: AuthorizedCommandAdapter,
    permit: LiveRunPermit,
    root: Path,
    experiment_generation: str,
    source_root: Path,
) -> TransportCanaryResult:
    """Run one authorized transport-only call outside Screen/Formal state."""

    if type(adapter) is not AuthorizedCommandAdapter or type(permit) is not LiveRunPermit:
        raise ValueError("transport canary requires the sealed AuthorizedCommandAdapter")
    if adapter.permit is not permit:
        raise ValueError("transport canary permit is not the adapter permit")
    if type(root) is not type(Path()):
        raise TypeError("transport canary root must be an exact Path")
    root = Path(root)
    if not root.is_absolute() or root.name in {"", ".", ".."}:
        raise ValueError("transport canary root is unsafe")
    validate_live_generation_name(experiment_generation)
    permit._validate()
    boundary = permit.boundary
    if boundary.get("experiment_generation") != experiment_generation:
        raise ValueError("transport canary generation does not match permit")
    authorization_id = boundary.get("authorization_id")
    if not isinstance(authorization_id, str) or not authorization_id:
        raise ValueError("transport canary authorization identity is missing")
    if boundary.get("authorization_phase") != "canary":
        raise ValueError("transport canary requires a canary-scoped permit")
    single_use_nonce = boundary.get("single_use_nonce")
    if not isinstance(single_use_nonce, str) or not single_use_nonce:
        raise ValueError("transport canary single-use nonce is missing")
    # Reserve the external completion authority before any adapter/provider
    # execution.  The reservation binds the exact generation and boundary;
    # liveness probing alone is not an authorization transaction.
    ensure_completion_authority_ready()
    started_at_utc = _utc_now()
    prompt = build_transport_canary_prompt(generation=experiment_generation)
    parent_fd = -1
    root_fd = -1
    try:
        parent_fd, _parent_identity = open_safe_directory(root.parent)
        os.mkdir(root.name, 0o700, dir_fd=parent_fd)
        root_fd = os.open(
            root.name,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=parent_fd,
        )
        root_stat = os.fstat(root_fd)
        if not stat.S_ISDIR(root_stat.st_mode) or stat.S_IMODE(root_stat.st_mode) != 0o700:
            raise OSError
        root_identity = (root_stat.st_dev, root_stat.st_ino)
        os.mkdir("workspace", 0o700, dir_fd=root_fd)
    except (OSError, EgressReceiptError):
        raise ValueError("transport canary root creation failed") from None
    finally:
        if root_fd >= 0:
            os.close(root_fd)
        if parent_fd >= 0:
            os.close(parent_fd)
    adapter._begin_live_execution(
        phase="canary", source_root=source_root, evidence_root=root
    )
    workspace = root / "workspace"
    request = AgentRequest(
        trial_id="stage-d-transport-canary",
        workspace=workspace,
        prompt=prompt,
        timeout_seconds=120,
        environment={},
        evidence_root=root,
    )
    nonce_digest = _digest(single_use_nonce.encode("utf-8"))
    reservation_token = prepare_completion_authority(
        _completion_reservation_binding(
            generation=experiment_generation,
            authorization_id=authorization_id,
            scope_digest=boundary.get("authorization_scope_digest"),
            boundary_digest=permit.boundary_digest,
            source_digest=boundary.get("stage_d_source_digest"),
            manifest_digest=permit.manifest_digest,
            nonce_digest=nonce_digest,
        )
    )
    try:
        run = adapter.run(request)
    except Exception:
        # Do not expose exception text across the canary boundary.  A thrown
        # adapter error is a failed canary, not a reason to create Screen data.
        run = AgentRun(
            None,
            False,
            b"",
            b"adapter exception",
            0,
            None,
            "infra",
            failure_retryable=False,
            invocation_started=False,
        )
    passed = False
    failure_stage: str | None = None
    failure_code: str | None = None
    failure_summary: str | None = None
    failure_retryable: bool | None = None
    failure_diagnostic: dict[str, object] | None = None
    egress_receipt_digest_value: str | None = None
    egress_receipt_valid = False
    try:
        egress_receipt_digest_value = _validate_canary_egress_receipt(
            run, root=root, expected_root_identity=root_identity
        )
        egress_receipt_valid = True
    except (EgressGuardError, TypeError, ValueError):
        # Receipt failure is a hard boundary failure.  It must never be
        # converted into a successful canary merely because the candidate
        # returned a valid-looking payload.
        egress_receipt_valid = False

    priority_failure = bool(
        run.failure_code == "receipt_persistence_failed"
        or run.stderr_overflow
        or run.failure_code == "output_limit_exceeded"
        or run.timed_out
        or not egress_receipt_valid
    )
    if priority_failure:
        (
            failure_stage,
            failure_code,
            failure_summary,
            failure_retryable,
            failure_diagnostic,
        ) = _failure_from_result(
            run,
            receipt_failure=not egress_receipt_valid,
        )

    candidate_output_valid = False
    if failure_stage is None and run.stdout and not run.timed_out:
        try:
            parse_candidate_trial_output(run.stdout, channel_mode="rpc")
            candidate_output_valid = True
        except (CaseContractError, TypeError, ValueError):
            evidence = classify_process_failure(
                stderr=b"candidate output contract invalid",
                return_code=2,
                timed_out=False,
            )
            (
                failure_stage,
                failure_code,
                failure_summary,
                failure_retryable,
                failure_diagnostic,
            ) = (
                evidence.stage,
                evidence.code,
                summary_digest(evidence),
                evidence.retryable,
                json.loads(diagnostic_bytes(evidence)),
            )
    if candidate_output_valid and (
        run.return_code == 0
        and not run.timed_out
        and run.failure_domain is None
        and egress_receipt_valid
    ):
        passed = True
    elif failure_stage is None:
        (
            failure_stage,
            failure_code,
            failure_summary,
            failure_retryable,
            failure_diagnostic,
        ) = _failure_from_result(
            run,
            receipt_failure=(
                run.failure_domain == "infra"
                or (
                    candidate_output_valid
                    and run.return_code == 0
                    and not egress_receipt_valid
                )
            ),
        )
    model_call_count = int(bool(run.invocation_started))
    finished_at_utc = _utc_now()
    body = {
        "record_type": "stage-d-transport-canary-v1",
        "experiment_generation": experiment_generation,
        "authorization_id": authorization_id,
        "authorization_phase": "canary",
        "authorization_scope_digest": boundary.get("authorization_scope_digest"),
        "single_use_nonce_digest": nonce_digest,
        "started_at_utc": started_at_utc,
        "finished_at_utc": finished_at_utc,
        "passed": passed,
        "attempt_count": 1,
        "model_call_count": model_call_count,
        "return_code": run.return_code,
        "failure_stage": failure_stage,
        "failure_code": failure_code,
        "failure_retryable": failure_retryable,
        "failure_diagnostic": failure_diagnostic,
        "failure_diagnostic_status": (
            "none" if passed else ("available" if failure_diagnostic is not None else "not-retained")
        ),
        "failure_diagnostic_closure": (
            "not-applicable"
            if passed
            else (
                "redacted-diagnostic-digest-bound"
                if failure_diagnostic is not None
                else "summary-digest-only"
            )
        ),
        "failure_summary_digest": failure_summary,
        "output_digest": _digest(run.stdout),
        "prompt_digest": _digest(prompt),
        "model": boundary["model"],
        "reasoning_effort": boundary["reasoning_effort"],
        "manifest_digest": permit.manifest_digest,
        "boundary_digest": permit.boundary_digest,
        "stage_d_source_digest": boundary.get("stage_d_source_digest"),
        "egress_receipt_digest": egress_receipt_digest_value,
        "verification_source_digest": boundary.get("stage_d_source_digest"),
        "evidence_mode": "runtime",
        "historical_projection_version": None,
        "source_report_digest": None,
        "generation_termination_digest": None,
    }
    if not passed:
        try:
            abort_completion_authority(
                reservation_token,
                json.dumps(
                    {
                        "failure_stage": failure_stage,
                        "failure_code": failure_code,
                        "report_digest": _json_digest(body),
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8"),
            )
        except Exception:
            # The terminal failure remains authoritative locally; an abort
            # failure is retained only as a redacted failure diagnostic.
            pass
        failure_event_digest = _json_digest(body)
        body["generation_termination_digest"] = record_generation_termination(
            experiment_generation,
            authorization_id=authorization_id,
            failure_event_digest=failure_event_digest,
            source_digest=str(boundary["stage_d_source_digest"]),
            failure_stage=str(failure_stage),
            failure_code=str(failure_code),
            failure_retryable=bool(failure_retryable),
            started_at_utc=started_at_utc,
            finished_at_utc=finished_at_utc,
            root=generation_state_root_from_boundary(boundary),
        )
    report_digest = _json_digest(body)
    body["report_digest"] = report_digest
    if passed:
        # Commit the authority transaction before publishing a success report
        # or receipt.  A probe/reservation followed by a failed commit must be
        # represented as a terminal failed Canary, never as an uncaught or
        # persisted success.
        report_bytes_digest = _digest(
            json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        )
        try:
            complete_generation_lease(
                experiment_generation,
                report_digest=report_digest,
                report_bytes_digest=report_bytes_digest,
                egress_receipt_digest=str(egress_receipt_digest_value),
                reservation_token=reservation_token,
                root=generation_state_root_from_boundary(boundary),
            )
        except Exception:
            passed = False
            failure_stage = "authority"
            failure_code = "completion_authority_commit_failed"
            failure_diagnostic = {
                "stage": "authority",
                "code": "completion_authority_commit_failed",
                "retryable": False,
            }
            failure_summary = _digest(
                json.dumps(
                    failure_diagnostic,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            )
            failure_retryable = False
            body.pop("report_digest", None)
            body.update(
                {
                    "passed": False,
                    "failure_stage": failure_stage,
                    "failure_code": failure_code,
                    "failure_retryable": failure_retryable,
                    "failure_diagnostic": failure_diagnostic,
                    "failure_diagnostic_status": "available",
                    "failure_diagnostic_closure": "redacted-diagnostic-digest-bound",
                    "failure_summary_digest": failure_summary,
                    "generation_termination_digest": None,
                }
            )
            try:
                abort_completion_authority(
                    reservation_token,
                    b"completion authority commit failed",
                )
            except Exception:
                pass
            body["generation_termination_digest"] = record_generation_termination(
                experiment_generation,
                authorization_id=authorization_id,
                failure_event_digest=_json_digest(body),
                source_digest=str(boundary["stage_d_source_digest"]),
                failure_stage=str(failure_stage),
                failure_code=str(failure_code),
                failure_retryable=False,
                started_at_utc=started_at_utc,
                finished_at_utc=finished_at_utc,
                root=generation_state_root_from_boundary(boundary),
            )
            report_digest = _json_digest(body)
            body["report_digest"] = report_digest

    result = TransportCanaryResult(
        experiment_generation=experiment_generation,
        authorization_id=authorization_id,
        model=str(boundary["model"]),
        reasoning_effort=str(boundary["reasoning_effort"]),
        manifest_digest=permit.manifest_digest,
        boundary_digest=permit.boundary_digest,
        prompt_digest=_digest(prompt),
        passed=passed,
        attempt_count=1,
        model_call_count=model_call_count,
        return_code=run.return_code,
        failure_stage=failure_stage,
        failure_code=failure_code,
        output_digest=_digest(run.stdout),
        report_digest=report_digest,
        failure_summary_digest=failure_summary,
        authorization_phase="canary",
        single_use_nonce=single_use_nonce,
        failure_retryable=failure_retryable,
        failure_diagnostic=failure_diagnostic,
        failure_diagnostic_status=(
            "none" if passed else ("available" if failure_diagnostic is not None else "not-retained")
        ),
        failure_diagnostic_closure=(
            "not-applicable"
            if passed
            else (
                "redacted-diagnostic-digest-bound"
                if failure_diagnostic is not None
                else "summary-digest-only"
            )
        ),
        authorization_scope_digest=str(boundary.get("authorization_scope_digest", "")),
        single_use_nonce_digest=nonce_digest,
        started_at_utc=started_at_utc,
        finished_at_utc=finished_at_utc,
        generation_termination_digest=body["generation_termination_digest"],
        egress_receipt_digest=egress_receipt_digest_value,
    )
    with _RECEIPT_LOCK:
        _ISSUED_RECEIPTS[report_digest] = result
    validate_persisted_transport_canary_report(
        body, expected_source_digest=str(boundary["stage_d_source_digest"])
    )
    _write_report(root, body)
    report_bytes_digest = _digest((root / "canary-report.json").read_bytes())
    persist_transport_canary_receipt(
        result,
        report_path=root / "canary-report.json",
        receipt_root=root,
    )
    return result


__all__ = [
    "TransportCanaryResult",
    "build_transport_canary_prompt",
    "consume_transport_canary_receipt",
    "is_issued_transport_canary_receipt",
    "load_transport_canary_receipt",
    "persist_transport_canary_receipt",
    "run_transport_canary",
    "validate_persisted_transport_canary_report",
]
