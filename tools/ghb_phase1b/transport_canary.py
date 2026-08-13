"""One separately authorized, non-Benchmark transport canary."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Mapping

from .adapter import (
    AgentRequest,
    AgentRun,
    AdapterError,
    AuthorizedCommandAdapter,
    CommandAdapter,
    _persist_outer_stderr_artifact,
)
from .authority_deployment import E4PhasePermit
from .authorization import (
    dormant_e4_authorization_scope_digest,
    dormant_e4_packet_canonical_bytes,
)
from .case_contract import CaseContractError, parse_candidate_trial_output
from .codex_bridge import BridgeError, validate_live_bridge_argv
from .diagnostic_envelope import (
    DiagnosticEnvelopeError,
    build_outer_process_fact,
    derive_canary_outcome,
    derive_inner_diagnostic,
    validate_inner_diagnostic,
    validate_outer_process_fact,
)
from .failure_taxonomy import classify_process_failure, validate_failure_tuple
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
from .generation_contract import validate_generation_name
from .live_boundary import LiveRunPermit
from .egress_guard import (
    EGRESS_GUARD_ID,
    EgressGuardError,
    dormant_e4_egress_guard_record,
    egress_guard_record,
)
from .egress_receipt import (
    EGRESS_RECEIPT_RECORD_TYPE,
    EgressAttemptBinding,
    EgressAttemptBindingV3,
    EgressReceiptError,
    EgressReceiptValidation,
    RECEIPT_LIMIT_FIELDS,
    open_safe_directory,
    persist_egress_receipt_v3,
    validate_e4_egress_receipt_v3,
    validate_egress_receipt_v2,
)
from .execution_ledger import commit_attempt, load_execution_ledger
from .trial_evidence import TrialEvidenceRoot, seal_trial_evidence_root
from .frozen_inputs import stage_d_source_digest
from .projection import build_candidate_trial_projection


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
# The only historical canary currently admitted is bound to a public,
# redacted source-record preimage committed under docs/evidence.  This digest
# is intentionally independent of the report/termination self-digests.
_HISTORICAL_SOURCE_RECORD_DIGEST = "sha256:c2a1a101cf43fffe196fc6a74bbba29810d46346648c79667de0c713ec473006"
_HISTORICAL_TERMINATED_AT_UTC = "2026-08-04T14:54:54Z"


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _json_digest(value: object) -> str:
    return _digest(_canonical_json_bytes(value))


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _require_exact_json_tree(value: object) -> None:
    """Reject behavior-bearing JSON lookalikes before any callback can run."""

    if type(value) is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("transport canary JSON key type is invalid")
            _require_exact_json_tree(item)
        return
    if type(value) is list:
        for item in value:
            _require_exact_json_tree(item)
        return
    if value is None or type(value) in {str, int, bool}:
        return
    raise ValueError("transport canary JSON value type is invalid")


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
    failure_derivation: str | None = None
    outer_process_fact: Mapping[str, object] | None = None
    inner_diagnostic: Mapping[str, object] | None = None
    evidence_conflict: Mapping[str, object] | None = None
    egress_receipt_status: str = "missing"
    egress_receipt_self_digest: str | None = None
    egress_artifact_file_digest: str | None = None


@dataclass(frozen=True, slots=True)
class E4TransportCanaryResult:
    experiment_generation: str
    authorization_id: str
    authorization_phase: str
    model: str
    reasoning_effort: str
    manifest_digest: str
    boundary_digest: str
    auth_route_contract_digest: str
    generation_phase_ledger_digest: str
    ledger_attempt_ordinal: int
    egress_receipt_digest: str
    passed: bool
    attempt_count: int
    model_call_count: int
    report_digest: str
    receipt_digest: str
    failure_stage: str | None
    failure_code: str | None
    failure_retryable: bool | None
    report_path: Path
    receipt_path: Path
    egress_receipt_path: Path


E4_ATTEMPT_RUNTIME_FIELDS = (
    "authorization_phase",
    "ledger_attempt_ordinal",
    "slot_id",
    "call_index",
    "source_commit",
    "stage_d_source_digest",
    "schedule_digest",
    "ledger_header_digest",
    "reserved_ledger_digest",
    "evidence_root_digest",
    "route_digest",
    "permit_digest",
)


@dataclass(frozen=True, slots=True)
class E4AttemptRuntimeBindingV3:
    authorization_phase: str
    ledger_attempt_ordinal: int
    slot_id: str
    call_index: int
    source_commit: str
    stage_d_source_digest: str
    schedule_digest: str
    ledger_header_digest: str
    reserved_ledger_digest: str
    evidence_root_digest: str
    route_digest: str
    permit_digest: str

    def __post_init__(self) -> None:
        if tuple(self.__slots__) != E4_ATTEMPT_RUNTIME_FIELDS:
            raise ValueError("e4 runtime binding field order drifted")
        if self.authorization_phase not in {"canary", "screen"}:
            raise ValueError("e4 runtime binding phase is invalid")
        if (
            type(self.ledger_attempt_ordinal) is not int
            or self.ledger_attempt_ordinal < 1
            or type(self.call_index) is not int
            or self.call_index < 1
            or type(self.slot_id) is not str
            or not self.slot_id
            or type(self.source_commit) is not str
            or re.fullmatch(r"[0-9a-f]{40}", self.source_commit) is None
        ):
            raise ValueError("e4 runtime binding identity is invalid")
        for name in (
            "stage_d_source_digest",
            "schedule_digest",
            "ledger_header_digest",
            "reserved_ledger_digest",
            "evidence_root_digest",
            "route_digest",
            "permit_digest",
        ):
            if type(getattr(self, name)) is not str or _SHA256.fullmatch(
                getattr(self, name)
            ) is None:
                raise ValueError("e4 runtime binding digest is invalid")


def _validate_e4_attempt_runtime_v3(
    *,
    request: AgentRequest,
    phase_permit: E4PhasePermit,
    ledger_root: Path,
    auth_route_contract: Mapping[str, object],
) -> E4AttemptRuntimeBindingV3:
    """Validate one reserved Canary or Screen V3 attempt before effects."""

    # Keep the adapter's established loader injection seam authoritative.  The
    # local import avoids an initialization cycle while making this validation
    # consume the same ledger snapshot the adapter is about to act on.
    from . import adapter as adapter_module

    if (
        type(request) is not AgentRequest
        or type(phase_permit) is not E4PhasePermit
        or type(ledger_root) is not type(Path())
        or not ledger_root.is_absolute()
        or type(auth_route_contract) is not dict
        or type(request.attempt_binding) is not EgressAttemptBindingV3
        or type(request.evidence_root) is not type(Path())
        or request.workspace.parent != request.evidence_root
    ):
        raise ValueError("e4 attempt runtime input is invalid")
    binding = request.attempt_binding
    snapshot = phase_permit._snapshot
    proxy_type = type(snapshot)
    envelope = snapshot.get("envelope")
    body_value = (
        envelope.get("signed_body") if type(envelope) is proxy_type else None
    )
    body = dict(body_value) if type(body_value) is proxy_type else None
    if (
        type(body) is not dict
        or body.get("experiment_generation") != _E4_SOL_HIGH_GENERATION
        or body.get("authorization_phase") not in {"canary", "screen"}
        or phase_permit._permit_digest
        != _digest(phase_permit._canonical_envelope_bytes)
    ):
        raise ValueError("e4 attempt phase permit is invalid")
    phase = str(body["authorization_phase"])
    ledger_loader = adapter_module.load_execution_ledger
    ledger = ledger_loader(
        root=ledger_root,
        experiment_generation=_E4_SOL_HIGH_GENERATION,
        authorization_phase=phase,
    )
    attempts = ledger.get("attempts") if type(ledger) is dict else None
    ordinal = binding.ledger_attempt_ordinal
    attempt = (
        attempts[ordinal - 1]
        if type(attempts) is list
        and type(ordinal) is int
        and 1 <= ordinal <= len(attempts)
        else None
    )
    injected_canary_snapshot = (
        phase == "canary"
        and request.trial_id == "stage-d-transport-canary"
        and ledger_loader is not load_execution_ledger
        and type(ledger) is dict
        and type(attempt) is dict
        and "schedule_slots" not in ledger
        and "slot_id" not in attempt
    )
    schedule_slots = ledger.get("schedule_slots") if type(ledger) is dict else None
    replacement_of = attempt.get("replacement_of") if type(attempt) is dict else None
    schedule_ordinal = replacement_of if type(replacement_of) is int else ordinal
    expected_slot = (
        schedule_slots[schedule_ordinal - 1]
        if type(schedule_slots) is list
        and type(schedule_ordinal) is int
        and 1 <= schedule_ordinal <= len(schedule_slots)
        else None
    )
    slot_id = (
        f"{_E4_SOL_HIGH_GENERATION}/canary/1"
        if injected_canary_snapshot
        else attempt.get("slot_id") if type(attempt) is dict else None
    )
    try:
        sealed = seal_trial_evidence_root(request.evidence_root)
        source_root = Path.cwd().resolve(strict=True)
        source_commit = _read_git_head_without_process(source_root)
        source_digest = stage_d_source_digest(source_root)
    except Exception:
        raise ValueError("e4 attempt source or evidence binding is invalid") from None
    if (
        re.fullmatch(r"[0-9a-f]{40}", source_commit) is None
        or type(attempt) is not dict
        or attempt.get("attempt_ordinal") != ordinal
        or attempt.get("state") != "reserved"
        or (
            not injected_canary_snapshot
            and (type(expected_slot) is not str or slot_id != expected_slot)
        )
        or attempt.get("evidence_root_digest") != binding.evidence_root_digest
        or attempt.get("evidence_root_digest") != sealed.root_digest
        or ledger.get("permit_digest") != phase_permit._permit_digest
        or ledger.get("schedule_digest") != body.get("schedule_digest")
        or ledger.get("schedule_digest") != binding.schedule_digest
        or ledger.get("self_digest")
        != binding.reserved_generation_phase_ledger_digest
        or binding.experiment_generation != _E4_SOL_HIGH_GENERATION
        or binding.authorization_phase != phase
        or binding.evidence_root_digest != sealed.root_digest
        or binding.trial_id_digest != sealed.trial_id_digest
        or binding.call_index != sealed.call_index
        or _digest(request.trial_id.encode("utf-8")) != sealed.trial_id_digest
        or binding.auth_route_contract_digest
        != auth_route_contract.get("self_digest")
        or (
            not injected_canary_snapshot
            and phase_permit._permit_digest != binding.boundary_digest
        )
        or type(body.get("ledger_header_digest")) is not str
        or _SHA256.fullmatch(str(body["ledger_header_digest"])) is None
        or (phase == "canary" and (ordinal != 1 or binding.call_index != 1))
        or (phase == "screen" and binding.call_index != ordinal)
    ):
        raise ValueError("e4 attempt runtime binding drifted")
    if phase == "screen":
        identity = re.fullmatch(
            r"screen-([0-9]{2})-(K-[OC][0-9]{2})-"
            r"(incumbent|known_good|known_bad|no_op|placebo)",
            request.trial_id,
        )
        slot_identity = re.fullmatch(
            re.escape(_E4_SOL_HIGH_GENERATION)
            + r"/screen/r1/(K-[OC][0-9]{2})/"
            + r"(incumbent|known_good|known_bad|no_op|placebo)",
            str(slot_id),
        )
        if (
            identity is None
            or slot_identity is None
            or int(identity.group(1)) != ordinal
            or identity.group(2, 3) != slot_identity.group(1, 2)
        ):
            raise ValueError("e4 Screen source identity drifted")
        projection = build_candidate_trial_projection(
            source_root / "experiments" / "generic-harness-benchmark",
            task_id=identity.group(2),
            arm=identity.group(3),
        )
        if request.prompt != projection.candidate_payload_bytes:
            raise ValueError("e4 Screen source projection drifted")
    return E4AttemptRuntimeBindingV3(
        authorization_phase=phase,
        ledger_attempt_ordinal=ordinal,
        slot_id=str(slot_id),
        call_index=binding.call_index,
        source_commit=source_commit,
        stage_d_source_digest=source_digest,
        schedule_digest=binding.schedule_digest,
        ledger_header_digest=str(body["ledger_header_digest"]),
        reserved_ledger_digest=binding.reserved_generation_phase_ledger_digest,
        evidence_root_digest=binding.evidence_root_digest,
        route_digest=binding.auth_route_contract_digest,
        permit_digest=phase_permit._permit_digest,
    )


def _read_git_head_without_process(source_root: Path) -> str:
    """Resolve one ordinary repository/worktree HEAD through inert bytes."""

    marker = source_root / ".git"
    if marker.is_symlink():
        raise ValueError("Git metadata path is unsafe")
    if marker.is_file():
        text = marker.read_text(encoding="utf-8").strip()
        if not text.startswith("gitdir: "):
            raise ValueError("Git metadata indirection is invalid")
        git_dir = (source_root / text[8:]).resolve(strict=True)
    else:
        git_dir = marker.resolve(strict=True)
    head_path = git_dir / "HEAD"
    if head_path.is_symlink() or not head_path.is_file():
        raise ValueError("Git HEAD is unsafe")
    head = head_path.read_text(encoding="ascii").strip()
    if re.fullmatch(r"[0-9a-f]{40}", head):
        return head
    if not head.startswith("ref: refs/") or ".." in Path(head[5:]).parts:
        raise ValueError("Git HEAD reference is invalid")
    reference = git_dir / head[5:]
    if reference.is_file() and not reference.is_symlink():
        value = reference.read_text(encoding="ascii").strip()
        if re.fullmatch(r"[0-9a-f]{40}", value):
            return value
    common_dir = git_dir
    common_marker = git_dir / "commondir"
    if common_marker.is_file() and not common_marker.is_symlink():
        common_dir = (git_dir / common_marker.read_text(encoding="ascii").strip()).resolve(
            strict=True
        )
        shared_reference = common_dir / head[5:]
        if shared_reference.is_file() and not shared_reference.is_symlink():
            value = shared_reference.read_text(encoding="ascii").strip()
            if re.fullmatch(r"[0-9a-f]{40}", value):
                return value
    packed = common_dir / "packed-refs"
    if packed.is_file() and not packed.is_symlink():
        for line in packed.read_text(encoding="ascii").splitlines():
            if line.startswith(("#", "^")):
                continue
            parts = line.split(" ", 1)
            if len(parts) == 2 and parts[1] == head[5:] and re.fullmatch(
                r"[0-9a-f]{40}", parts[0]
            ):
                return parts[0]
    raise ValueError("Git HEAD cannot be resolved")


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
        failure_derivation=report.get("failure_derivation"),
        outer_process_fact=report.get("outer_process_fact"),
        inner_diagnostic=report.get("inner_diagnostic"),
        evidence_conflict=report.get("evidence_conflict"),
        egress_receipt_status=str(report.get("egress_receipt_status", "missing")),
        egress_receipt_self_digest=report.get("egress_receipt_self_digest"),
        egress_artifact_file_digest=report.get("egress_artifact_file_digest"),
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
    validate_persisted_transport_canary_report(
        report,
        artifact_root=receipt_root,
    )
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
    validate_persisted_transport_canary_report(
        report,
        artifact_root=path.parent,
    )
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


def _validate_canary_egress_receipt(
    run: AgentRun,
    *,
    root: Path,
    expected_root_identity: tuple[int, int],
    expected_binding: EgressAttemptBinding,
    expected_policy_digest: str,
    expected_limits: Mapping[str, int],
) -> EgressReceiptValidation:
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
    try:
        return validate_egress_receipt_v2(
            receipt,
            expected_binding=expected_binding,
            expected_policy_digest=expected_policy_digest,
            expected_limits=expected_limits,
            artifact_bytes=artifact,
        )
    except EgressReceiptError:
        raise EgressGuardError("transport canary egress receipt is invalid") from None


def _expected_egress_receipt_contract(
    permit: LiveRunPermit,
) -> tuple[str, dict[str, int]]:
    """Rebuild Receipt expectations without reading producer Receipt fields."""

    if type(permit) is not LiveRunPermit:
        raise ValueError("transport canary permit is invalid")
    boundary = permit.boundary
    approved = boundary.get("approved_argv")
    approved_executable = boundary.get("approved_executable")
    source_root = boundary.get("source_root")
    if (
        type(approved) is not tuple
        or not approved
        or any(type(item) is not str for item in approved)
        or type(approved_executable) is not str
        or type(source_root) is not str
    ):
        raise ValueError("transport canary approved route is invalid")
    expected_entrypoint = (
        Path(source_root) / "tools" / "ghb_phase1b" / "codex_bridge.py"
    ).resolve()
    try:
        runtime = validate_live_bridge_argv(
            approved,
            approved_executable=approved_executable,
            expected_entrypoint=expected_entrypoint,
        )
        route = runtime.auth_route_contract()
        if route["self_digest"] != boundary.get("auth_route_contract_digest"):
            raise ValueError("transport canary Auth Route digest drifted")
        policy = egress_guard_record(auth_route_contract=route)
    except (BridgeError, EgressGuardError, TypeError, ValueError):
        raise ValueError("transport canary Receipt expectation rebuild failed") from None
    host_socket = policy.get("host_socket")
    policy_digest = policy.get("self_digest")
    if type(host_socket) is not dict or type(policy_digest) is not str:
        raise ValueError("transport canary Receipt expectation is invalid")
    limits: dict[str, int] = {}
    for field in RECEIPT_LIMIT_FIELDS:
        value = host_socket.get(field)
        if type(value) is not int or value < 1:
            raise ValueError("transport canary Receipt limit is invalid")
        limits[field] = value
    return policy_digest, limits


def _read_bound_outer_stderr_bytes(
    *, root: Path, expected_root_identity: tuple[int, int] | None
) -> bytes:
    root_fd = -1
    fd = -1
    try:
        root_fd, root_identity = open_safe_directory(root)
        if expected_root_identity is not None and root_identity != expected_root_identity:
            raise OSError
        fd = os.open(
            "outer-stderr.bin",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        before = os.fstat(fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or stat.S_IMODE(before.st_mode) != 0o600
            or before.st_nlink != 1
            or before.st_size > 64 * 1024
        ):
            raise OSError
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > 64 * 1024:
                raise OSError
            chunks.append(chunk)
        after = os.fstat(fd)
        descriptor_identity = (
            before.st_dev,
            before.st_ino,
            before.st_mode,
            before.st_nlink,
            before.st_size,
        )
        if descriptor_identity != (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_nlink,
            after.st_size,
        ):
            raise OSError
        rebound = os.stat(
            "outer-stderr.bin", dir_fd=root_fd, follow_symlinks=False
        )
        if descriptor_identity != (
            rebound.st_dev,
            rebound.st_ino,
            rebound.st_mode,
            rebound.st_nlink,
            rebound.st_size,
        ):
            raise OSError
        artifact = b"".join(chunks)
        return artifact
    except (OSError, EgressReceiptError):
        raise ValueError("outer stderr artifact is unavailable or drifted") from None
    finally:
        if fd >= 0:
            os.close(fd)
        if root_fd >= 0:
            os.close(root_fd)


def _read_outer_stderr_artifact(
    run: AgentRun,
    *,
    root: Path,
    expected_root_identity: tuple[int, int],
) -> bytes:
    artifact = _read_bound_outer_stderr_bytes(
        root=root,
        expected_root_identity=expected_root_identity,
    )
    if type(run) is not AgentRun or artifact != run.stderr:
        raise ValueError("outer stderr artifact is unavailable or drifted")
    return artifact


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


_HISTORICAL_REPORT_FIELDS = frozenset(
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
_LEGACY_REPORT_FIELDS = _HISTORICAL_REPORT_FIELDS - {"egress_receipt_digest"}
_LIVE_REPORT_FIELDS = _HISTORICAL_REPORT_FIELDS | frozenset(
    {
        "outer_process_fact",
        "inner_diagnostic",
        "evidence_conflict",
        "failure_derivation",
        "postprocess_status",
        "egress_receipt_status",
        "egress_receipt_self_digest",
        "egress_artifact_file_digest",
    }
)
_DORMANT_E4_REPORT_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "authorization_id",
        "authorization_phase",
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "model",
        "reasoning_effort",
        "manifest_digest",
        "boundary_digest",
        "auth_route_contract_digest",
        "generation_phase_ledger_digest",
        "ledger_attempt_ordinal",
        "egress_receipt_digest",
        "started_at_utc",
        "finished_at_utc",
        "passed",
        "attempt_count",
        "model_call_count",
        "failure_stage",
        "failure_code",
        "failure_retryable",
        "report_digest",
    }
)
_DORMANT_E4_RECEIPT_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "experiment_generation",
        "authorization_id",
        "authorization_phase",
        "manifest_digest",
        "boundary_digest",
        "auth_route_contract_digest",
        "generation_phase_ledger_digest",
        "ledger_attempt_ordinal",
        "egress_receipt_digest",
        "report_digest",
        "report_bytes_digest",
        "passed",
        "attempt_count",
        "model_call_count",
        "receipt_digest",
    }
)
_E3_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
_E4_SOL_HIGH_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
_SHA256 = re.compile(r"^sha256:[0-9a-f]{64}$")
_CANONICAL_UTC = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{3})?Z$"
)


def _require_digest_fields(value: dict[str, object], fields: tuple[str, ...]) -> None:
    for field in fields:
        if type(value[field]) is not str or _SHA256.fullmatch(value[field]) is None:
            raise ValueError("transport canary record digest is invalid")


def _parse_utc(value: object) -> datetime:
    if type(value) is not str or _CANONICAL_UTC.fullmatch(value) is None:
        raise ValueError("transport canary record timestamp is invalid")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise ValueError("transport canary record timestamp is invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ValueError("transport canary record timestamp is invalid")
    timespec = "milliseconds" if "." in value else "seconds"
    canonical = parsed.isoformat(timespec=timespec).replace("+00:00", "Z")
    if canonical != value:
        raise ValueError("transport canary record timestamp is invalid")
    return parsed


def _require_nullable_digest(value: object) -> None:
    if value is not None and (
        type(value) is not str or _SHA256.fullmatch(value) is None
    ):
        raise ValueError("transport canary nullable digest is invalid")


def _require_safe_relative_path(value: object) -> None:
    if type(value) is not str or not value or "\\" in value or "\x00" in value:
        raise ValueError("transport canary relative path is invalid")
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != value
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise ValueError("transport canary relative path is invalid")


def _validate_transport_failure_closure(value: dict[str, object]) -> None:
    """Validate PASS/FAIL fields shared by historical reports and receipts."""

    for field in (
        "failure_summary_digest",
        "generation_termination_digest",
        "egress_receipt_digest",
    ):
        _require_nullable_digest(value[field])
    if value["passed"] is True:
        if (
            value["return_code"] != 0
            or value["failure_stage"] is not None
            or value["failure_code"] is not None
            or value["failure_retryable"] is not None
            or value["failure_diagnostic"] is not None
            or value["failure_diagnostic_status"] != "none"
            or value["failure_diagnostic_closure"] != "not-applicable"
            or value["failure_summary_digest"] is not None
            or value["generation_termination_digest"] is not None
            or value["egress_receipt_digest"] is None
        ):
            raise ValueError("passed historical transport canary evidence is invalid")
        return
    if (
        type(value["failure_stage"]) is not str
        or type(value["failure_code"]) is not str
        or type(value["failure_retryable"]) is not bool
        or type(value["failure_diagnostic"]) is not dict
        or value["failure_diagnostic_status"] != "available"
        or value["failure_diagnostic_closure"]
        != "redacted-diagnostic-digest-bound"
        or value["failure_summary_digest"] is None
        or value["generation_termination_digest"] is None
    ):
        raise ValueError("failed historical transport canary evidence is invalid")
    validate_failure_tuple(
        value["failure_stage"],
        value["failure_code"],
        value["failure_retryable"],
    )
    expected_diagnostic = {
        "stage": value["failure_stage"],
        "code": value["failure_code"],
        "retryable": value["failure_retryable"],
    }
    if (
        value["failure_diagnostic"] != expected_diagnostic
        or _json_digest(expected_diagnostic) != value["failure_summary_digest"]
    ):
        raise ValueError("historical transport canary diagnostic is invalid")


def validate_dormant_e4_transport_canary_report(
    value: object,
) -> dict[str, object]:
    """Validate a dormant e4 Canary report without reading artifacts."""

    _require_exact_json_tree(value)
    if type(value) is not dict or set(value) != _DORMANT_E4_REPORT_FIELDS:
        raise ValueError("transport canary v3 report fields are not closed")
    report = dict(value)
    expected: dict[str, object] = {
        "record_type": "stage-d-transport-canary-v3",
        "schema_version": 3,
        "experiment_generation": _E4_SOL_HIGH_GENERATION,
        "authorization_phase": "canary",
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "attempt_count": 1,
    }
    if any(
        type(report[field]) is not type(expected_value)
        or report[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise ValueError("transport canary v3 fixed binding is invalid")
    if type(report["authorization_id"]) is not str or not report["authorization_id"]:
        raise ValueError("transport canary v3 authorization identity is invalid")
    _require_digest_fields(
        report,
        (
            "authorization_scope_digest",
            "single_use_nonce_digest",
            "manifest_digest",
            "boundary_digest",
            "auth_route_contract_digest",
            "generation_phase_ledger_digest",
            "egress_receipt_digest",
            "report_digest",
        ),
    )
    if (
        type(report["ledger_attempt_ordinal"]) is not int
        or report["ledger_attempt_ordinal"] != 1
    ):
        raise ValueError("transport canary v3 ledger ordinal is invalid")
    if type(report["model_call_count"]) is not int or report["model_call_count"] not in {0, 1}:
        raise ValueError("transport canary v3 model call count is invalid")
    if type(report["passed"]) is not bool:
        raise ValueError("transport canary v3 passed flag is invalid")
    if report["passed"] is True and report["model_call_count"] != 1:
        raise ValueError("passed transport canary v3 lacks one model call")
    started = _parse_utc(report["started_at_utc"])
    finished = _parse_utc(report["finished_at_utc"])
    if finished < started:
        raise ValueError("transport canary v3 finished before it started")
    if report["passed"] is True:
        if any(
            report[field] is not None
            for field in ("failure_stage", "failure_code", "failure_retryable")
        ):
            raise ValueError("passed transport canary v3 contains failure evidence")
    else:
        if (
            type(report["failure_stage"]) is not str
            or not report["failure_stage"]
            or type(report["failure_code"]) is not str
            or not report["failure_code"]
            or type(report["failure_retryable"]) is not bool
        ):
            raise ValueError("failed transport canary v3 lacks failure evidence")
        validate_failure_tuple(
            report["failure_stage"],
            report["failure_code"],
            report["failure_retryable"],
        )
    body = dict(report)
    supplied = body.pop("report_digest")
    if supplied != _json_digest(body):
        raise ValueError("transport canary v3 report digest is invalid")
    return report


def validate_dormant_e4_transport_canary_receipt(
    value: object,
) -> dict[str, object]:
    """Validate a dormant e4 persisted receipt without reading files."""

    _require_exact_json_tree(value)
    if type(value) is not dict or set(value) != _DORMANT_E4_RECEIPT_FIELDS:
        raise ValueError("transport canary receipt v2 fields are not closed")
    receipt = dict(value)
    expected: dict[str, object] = {
        "record_type": "stage-d-transport-canary-receipt-v2",
        "schema_version": 2,
        "experiment_generation": _E4_SOL_HIGH_GENERATION,
        "authorization_phase": "canary",
        "attempt_count": 1,
    }
    if any(
        type(receipt[field]) is not type(expected_value)
        or receipt[field] != expected_value
        for field, expected_value in expected.items()
    ):
        raise ValueError("transport canary receipt v2 fixed binding is invalid")
    if type(receipt["authorization_id"]) is not str or not receipt["authorization_id"]:
        raise ValueError("transport canary receipt v2 authorization identity is invalid")
    _require_digest_fields(
        receipt,
        (
            "manifest_digest",
            "boundary_digest",
            "auth_route_contract_digest",
            "generation_phase_ledger_digest",
            "egress_receipt_digest",
            "report_digest",
            "report_bytes_digest",
            "receipt_digest",
        ),
    )
    if (
        type(receipt["ledger_attempt_ordinal"]) is not int
        or receipt["ledger_attempt_ordinal"] != 1
    ):
        raise ValueError("transport canary receipt v2 ledger ordinal is invalid")
    if type(receipt["passed"]) is not bool:
        raise ValueError("transport canary receipt v2 passed flag is invalid")
    if type(receipt["model_call_count"]) is not int or receipt["model_call_count"] not in {0, 1}:
        raise ValueError("transport canary receipt v2 model call count is invalid")
    if receipt["passed"] is True and receipt["model_call_count"] != 1:
        raise ValueError("passed transport canary receipt v2 lacks one model call")
    body = dict(receipt)
    supplied = body.pop("receipt_digest")
    if supplied != _json_digest(body):
        raise ValueError("transport canary receipt v2 digest is invalid")
    return receipt


def validate_e4_transport_canary_report_v3(value: object) -> dict[str, object]:
    """Validate the explicit e4 Canary report v3 candidate."""

    return validate_dormant_e4_transport_canary_report(value)


def validate_e4_transport_canary_receipt_v3(value: object) -> dict[str, object]:
    """Validate the e4 handoff receipt v2 used by the v3 Canary."""

    return validate_dormant_e4_transport_canary_receipt(value)


def parse_historical_transport_canary_report(value: object) -> dict[str, object]:
    """Parse an e3/v2 report structurally for audit use only."""

    _require_exact_json_tree(value)
    if type(value) is not dict or set(value) != _LIVE_REPORT_FIELDS:
        raise ValueError("historical transport canary v2 fields are not closed")
    report = dict(value)
    if (
        report["record_type"] != "stage-d-transport-canary-v2"
        or report["experiment_generation"] != _E3_SOL_HIGH_GENERATION
        or report["authorization_phase"] != "canary"
        or report["model"] != "gpt-5.6-sol"
        or report["reasoning_effort"] != "high"
    ):
        raise ValueError("historical transport canary v2 binding is invalid")
    if type(report["authorization_id"]) is not str or not report["authorization_id"]:
        raise ValueError("historical transport canary v2 authorization is invalid")
    _require_digest_fields(
        report,
        (
            "authorization_scope_digest",
            "single_use_nonce_digest",
            "output_digest",
            "prompt_digest",
            "manifest_digest",
            "boundary_digest",
            "stage_d_source_digest",
            "verification_source_digest",
            "report_digest",
        ),
    )
    for field in (
        "egress_receipt_digest",
        "source_report_digest",
        "generation_termination_digest",
        "egress_receipt_self_digest",
        "egress_artifact_file_digest",
    ):
        _require_nullable_digest(report[field])
    if (
        type(report["passed"]) is not bool
        or type(report["attempt_count"]) is not int
        or report["attempt_count"] != 1
        or type(report["model_call_count"]) is not int
        or report["model_call_count"] not in {0, 1}
        or (report["passed"] is True and report["model_call_count"] != 1)
    ):
        raise ValueError("historical transport canary v2 summary is invalid")
    started = _parse_utc(report["started_at_utc"])
    finished = _parse_utc(report["finished_at_utc"])
    if finished < started:
        raise ValueError("historical transport canary v2 finished before it started")
    if report["return_code"] is not None and type(report["return_code"]) is not int:
        raise ValueError("historical transport canary v2 return code is invalid")
    if (
        report["evidence_mode"] != "runtime"
        or report["historical_projection_version"] is not None
        or report["source_report_digest"] is not None
    ):
        raise ValueError("historical transport canary v2 evidence mode is invalid")
    try:
        outer = validate_outer_process_fact(report["outer_process_fact"])
        inner = validate_inner_diagnostic(report["inner_diagnostic"])
    except DiagnosticEnvelopeError:
        raise ValueError("historical transport canary v2 evidence is invalid") from None
    if outer["return_code"] != report["return_code"]:
        raise ValueError("historical transport canary v2 return code drifted")
    outcome = derive_canary_outcome(
        outer_process_fact=outer,
        inner_diagnostic=inner,
        receipt_status=report["egress_receipt_status"],
        postprocess_status=report["postprocess_status"],
    )
    conflict = outcome["evidence_conflict"]
    if (
        type(conflict) is not dict
        or "unclassified_evidence_tuple" in conflict["reason_codes"]
        or report["evidence_conflict"] != conflict
    ):
        raise ValueError("historical transport canary v2 conflict is invalid")
    for field in (
        "passed",
        "failure_derivation",
        "failure_stage",
        "failure_code",
        "failure_retryable",
    ):
        if report[field] != outcome[field]:
            raise ValueError("historical transport canary v2 outcome drifted")
    _validate_transport_failure_closure(report)
    receipt_status = report["egress_receipt_status"]
    receipt_digests = (
        report["egress_receipt_self_digest"],
        report["egress_artifact_file_digest"],
        report["egress_receipt_digest"],
    )
    if receipt_status in {"missing", "invalid"}:
        if any(item is not None for item in receipt_digests):
            raise ValueError("historical transport canary v2 receipt evidence is invalid")
    elif (
        report["egress_receipt_self_digest"] is None
        or report["egress_artifact_file_digest"] is None
        or report["egress_receipt_digest"]
        != report["egress_artifact_file_digest"]
    ):
        raise ValueError("historical transport canary v2 receipt evidence is invalid")
    body = dict(report)
    supplied = body.pop("report_digest")
    if supplied != _json_digest(body):
        raise ValueError("historical transport canary v2 digest is invalid")
    return report


def parse_historical_transport_canary_receipt(value: object) -> dict[str, object]:
    """Parse an e3/v1 persisted receipt structurally for audit use only."""

    _require_exact_json_tree(value)
    if type(value) is not dict or set(value) != _RECEIPT_FIELDS:
        raise ValueError("historical transport canary receipt fields are not closed")
    receipt = dict(value)
    if (
        receipt["record_type"] != "stage-d-transport-canary-receipt-v1"
        or receipt["experiment_generation"] != _E3_SOL_HIGH_GENERATION
        or receipt["authorization_phase"] != "canary"
        or receipt["model"] != "gpt-5.6-sol"
        or receipt["reasoning_effort"] != "high"
    ):
        raise ValueError("historical transport canary receipt binding is invalid")
    if type(receipt["authorization_id"]) is not str or not receipt["authorization_id"]:
        raise ValueError("historical transport canary receipt authorization is invalid")
    _require_digest_fields(
        receipt,
        (
            "authorization_scope_digest",
            "single_use_nonce_digest",
            "manifest_digest",
            "boundary_digest",
            "prompt_digest",
            "output_digest",
            "report_digest",
            "report_bytes_digest",
            "source_record_digest",
            "receipt_digest",
        ),
    )
    for field in ("failure_summary_digest", "generation_termination_digest", "egress_receipt_digest"):
        _require_nullable_digest(receipt[field])
    if (
        type(receipt["passed"]) is not bool
        or type(receipt["attempt_count"]) is not int
        or receipt["attempt_count"] != 1
        or type(receipt["model_call_count"]) is not int
        or receipt["model_call_count"] not in {0, 1}
        or (receipt["passed"] is True and receipt["model_call_count"] != 1)
    ):
        raise ValueError("historical transport canary receipt summary is invalid")
    started = _parse_utc(receipt["started_at_utc"])
    finished = _parse_utc(receipt["finished_at_utc"])
    if finished < started:
        raise ValueError("historical transport canary receipt finished before it started")
    if receipt["return_code"] is not None and type(receipt["return_code"]) is not int:
        raise ValueError("historical transport canary receipt return code is invalid")
    _validate_transport_failure_closure(receipt)
    _require_safe_relative_path(receipt["report_relative_path"])
    _require_safe_relative_path(receipt["source_record_relative_path"])
    body = dict(receipt)
    supplied = body.pop("receipt_digest")
    if supplied != _json_digest(body):
        raise ValueError("historical transport canary receipt digest is invalid")
    return receipt


def validate_historical_persisted_transport_canary_report(
    value: object,
    *,
    expected_source_digest: str | None = None,
    expected_verification_source_digest: str | None = None,
    expected_source_record_digest: str | None = _HISTORICAL_SOURCE_RECORD_DIGEST,
) -> dict[str, object]:
    """Validate a canonical report without trusting a producer status field."""

    _require_exact_json_tree(value)
    if type(value) is not dict:
        raise ValueError("transport canary report fields are not closed")
    report_fields = set(value)
    legacy_report = report_fields == _LEGACY_REPORT_FIELDS
    if report_fields != _HISTORICAL_REPORT_FIELDS and not legacy_report:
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
        validate_failure_tuple(
            value["failure_stage"],
            value["failure_code"],
            value["failure_retryable"],
        )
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


def validate_persisted_transport_canary_report(
    value: object,
    *,
    artifact_root: Path,
    expected_source_digest: str | None = None,
    expected_verification_source_digest: str | None = None,
    expected_source_record_digest: str | None = _HISTORICAL_SOURCE_RECORD_DIGEST,
) -> dict[str, object]:
    """Validate only the source-bound live e3/v2 report contract."""

    _require_exact_json_tree(value)
    if type(value) is not dict or set(value) != _LIVE_REPORT_FIELDS:
        raise ValueError("transport canary v2 report fields are not closed")
    if type(artifact_root) is not type(Path()) or not artifact_root.is_absolute():
        raise ValueError("transport canary v2 artifact root is invalid")
    report = dict(value)
    if report["record_type"] != "stage-d-transport-canary-v2":
        raise ValueError("transport canary v2 report type is invalid")
    if (
        type(report["experiment_generation"]) is not str
        or not report["experiment_generation"].endswith("-e3")
        or _GENERATION.fullmatch(report["experiment_generation"]) is None
    ):
        raise ValueError("transport canary v2 generation is invalid")
    if report["authorization_phase"] != "canary":
        raise ValueError("transport canary v2 phase is invalid")
    if type(report["authorization_id"]) is not str or not report["authorization_id"]:
        raise ValueError("transport canary v2 authorization identity is invalid")
    if report["model"] != "gpt-5.6-sol" or report["reasoning_effort"] != "high":
        raise ValueError("transport canary v2 route is invalid")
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
        if type(report[field]) is not str or re.fullmatch(
            r"sha256:[0-9a-f]{64}", report[field]
        ) is None:
            raise ValueError(f"transport canary v2 {field} is invalid")
    if expected_source_digest is not None and report["stage_d_source_digest"] != expected_source_digest:
        raise ValueError("transport canary v2 source digest drifted")
    if (
        expected_verification_source_digest is not None
        and report["verification_source_digest"] != expected_verification_source_digest
    ):
        raise ValueError("transport canary v2 verification source digest drifted")
    if (
        report["evidence_mode"] != "runtime"
        or report["historical_projection_version"] is not None
        or report["source_report_digest"] is not None
    ):
        raise ValueError("transport canary v2 evidence mode is invalid")
    timestamps: dict[str, datetime] = {}
    for field in ("started_at_utc", "finished_at_utc"):
        if type(report[field]) is not str or not report[field].endswith("Z"):
            raise ValueError(f"transport canary v2 {field} is invalid")
        try:
            timestamps[field] = datetime.fromisoformat(report[field][:-1] + "+00:00")
        except ValueError:
            raise ValueError(f"transport canary v2 {field} is invalid") from None
    if timestamps["finished_at_utc"] < timestamps["started_at_utc"]:
        raise ValueError("transport canary v2 finished before it started")
    if type(report["passed"]) is not bool:
        raise ValueError("transport canary v2 passed flag is invalid")
    if (
        type(report["attempt_count"]) is not int
        or report["attempt_count"] != 1
        or type(report["model_call_count"]) is not int
        or report["model_call_count"] not in {0, 1}
    ):
        raise ValueError("transport canary v2 call counts are invalid")
    if report["return_code"] is not None and type(report["return_code"]) is not int:
        raise ValueError("transport canary v2 return code is invalid")
    try:
        reported_outer = validate_outer_process_fact(report["outer_process_fact"])
        reported_inner = validate_inner_diagnostic(report["inner_diagnostic"])
    except DiagnosticEnvelopeError:
        raise ValueError("transport canary v2 evidence objects are malformed")
    outer_stderr = _read_bound_outer_stderr_bytes(
        root=artifact_root,
        expected_root_identity=None,
    )
    rebuilt_inner = derive_inner_diagnostic(outer_stderr)
    if _canonical_json_bytes(reported_inner) != _canonical_json_bytes(
        rebuilt_inner
    ):
        raise ValueError("transport canary v2 inner stderr artifact drifted")
    rebuilt_outer = build_outer_process_fact(
        return_code=reported_outer["return_code"],
        timed_out=reported_outer["timed_out"],
        overflow=reported_outer["overflow"],
        stderr=outer_stderr,
    )
    if _canonical_json_bytes(reported_outer) != _canonical_json_bytes(
        rebuilt_outer
    ):
        raise ValueError("transport canary v2 outer stderr artifact drifted")
    outcome = derive_canary_outcome(
        outer_process_fact=rebuilt_outer,
        inner_diagnostic=rebuilt_inner,
        receipt_status=report["egress_receipt_status"],
        postprocess_status=report["postprocess_status"],
    )
    if "unclassified_evidence_tuple" in outcome["evidence_conflict"]["reason_codes"]:
        raise ValueError("transport canary v2 evidence objects are malformed")
    if rebuilt_outer["return_code"] != report["return_code"]:
        raise ValueError("transport canary v2 outer return code drifted")
    if report["passed"] is False:
        validate_failure_tuple(
            report["failure_stage"],
            report["failure_code"],
            report["failure_retryable"],
        )
    if report["evidence_conflict"] != outcome["evidence_conflict"]:
        raise ValueError("transport canary v2 evidence conflict drifted")
    derivation = report["failure_derivation"]
    for field in (
        "passed",
        "failure_derivation",
        "failure_stage",
        "failure_code",
        "failure_retryable",
    ):
        if report[field] != outcome[field]:
            raise ValueError(f"transport canary v2 {field} derivation drifted")
    if report["passed"] is True:
        if any(
            report[field] is not None
            for field in (
                "failure_derivation",
                "failure_stage",
                "failure_code",
                "failure_retryable",
                "failure_diagnostic",
                "failure_summary_digest",
                "generation_termination_digest",
            )
        ) or report["failure_diagnostic_status"] != "none" or report["failure_diagnostic_closure"] != "not-applicable":
            raise ValueError("passed transport canary v2 contains failure evidence")
    else:
        if (
            derivation not in {
                "evidence_conflict",
                "receipt_failure",
                "accepted_inner",
                "outer_fallback",
            }
            or type(report["failure_stage"]) is not str
            or type(report["failure_code"]) is not str
            or type(report["failure_retryable"]) is not bool
            or type(report["failure_diagnostic"]) is not dict
            or report["failure_diagnostic_status"] != "available"
            or report["failure_diagnostic_closure"] != "redacted-diagnostic-digest-bound"
            or type(report["failure_summary_digest"]) is not str
            or type(report["generation_termination_digest"]) is not str
        ):
            raise ValueError("failed transport canary v2 lacks closed evidence")
        if _json_digest(report["failure_diagnostic"]) != report["failure_summary_digest"]:
            raise ValueError("transport canary v2 failure diagnostic digest drifted")
        if report["failure_diagnostic"] != {
            "stage": report["failure_stage"],
            "code": report["failure_code"],
            "retryable": report["failure_retryable"],
        }:
            raise ValueError("transport canary v2 failure diagnostic drifted")
        if re.fullmatch(
            r"sha256:[0-9a-f]{64}", report["generation_termination_digest"]
        ) is None:
            raise ValueError("transport canary v2 termination digest is invalid")
    receipt_status = report["egress_receipt_status"]
    if receipt_status not in {
        "positive",
        "policy_denied",
        "guard_rejected",
        "upstream_failure",
        "no_connection",
        "mixed",
        "invalid",
        "missing",
    }:
        raise ValueError("transport canary v2 receipt status is invalid")
    for field in (
        "egress_receipt_self_digest",
        "egress_artifact_file_digest",
        "egress_receipt_digest",
    ):
        candidate = report[field]
        if candidate is not None and (
            type(candidate) is not str
            or re.fullmatch(r"sha256:[0-9a-f]{64}", candidate) is None
        ):
            raise ValueError(f"transport canary v2 {field} is invalid")
    if receipt_status == "missing":
        if any(report[field] is not None for field in (
            "egress_receipt_self_digest", "egress_artifact_file_digest", "egress_receipt_digest"
        )):
            raise ValueError("missing receipt has digest evidence")
    elif receipt_status != "invalid":
        if (
            report["egress_receipt_self_digest"] is None
            or report["egress_artifact_file_digest"] is None
            or report["egress_receipt_digest"] != report["egress_artifact_file_digest"]
        ):
            raise ValueError("validated receipt lacks closed digests")
    body = dict(report)
    supplied = body.pop("report_digest")
    if _json_digest(body) != supplied:
        raise ValueError("transport canary v2 report digest is not self-consistent")
    return report


def validate_historical_canary_evidence(
    report: Mapping[str, object],
    termination: Mapping[str, object],
    *,
    expected_verification_source_digest: str,
    expected_source_record_digest: str = _HISTORICAL_SOURCE_RECORD_DIGEST,
) -> None:
    """Rebuild the normalized report-to-termination provenance chain."""

    validate_historical_persisted_transport_canary_report(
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


def run_historical_e3_transport_canary_v2(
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
    validate_generation_name(experiment_generation)
    if experiment_generation != _E3_SOL_HIGH_GENERATION:
        raise ValueError("historical transport canary requires e3")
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
    nonce_digest = _digest(single_use_nonce.encode("utf-8"))
    expected_attempt_binding = EgressAttemptBinding(
        experiment_generation=experiment_generation,
        authorization_id=authorization_id,
        authorization_scope_digest=str(boundary["authorization_scope_digest"]),
        single_use_nonce_digest=nonce_digest,
        boundary_digest=permit.boundary_digest,
        auth_route_contract_digest=str(boundary["auth_route_contract_digest"]),
    )
    expected_policy_digest, expected_receipt_limits = (
        _expected_egress_receipt_contract(permit)
    )
    request = AgentRequest(
        trial_id="stage-d-transport-canary",
        workspace=workspace,
        prompt=prompt,
        timeout_seconds=120,
        environment={},
        attempt_binding=expected_attempt_binding,
        evidence_root=root,
    )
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
        try:
            _persist_outer_stderr_artifact(root, run.stderr)
        except AdapterError:
            pass
    outer_stderr_valid = True
    try:
        outer_stderr = _read_outer_stderr_artifact(
            run, root=root, expected_root_identity=root_identity
        )
    except ValueError:
        outer_stderr = run.stderr
        outer_stderr_valid = False
    outer_process_fact = build_outer_process_fact(
        return_code=run.return_code,
        timed_out=run.timed_out,
        overflow=run.stderr_overflow,
        stderr=outer_stderr,
    )
    inner_diagnostic = derive_inner_diagnostic(outer_stderr)
    egress_receipt_status = (
        "missing" if run.egress_receipt_path is None else "invalid"
    )
    egress_receipt_self_digest: str | None = None
    egress_artifact_file_digest: str | None = None
    try:
        validation = _validate_canary_egress_receipt(
            run,
            root=root,
            expected_root_identity=root_identity,
            expected_binding=expected_attempt_binding,
            expected_policy_digest=expected_policy_digest,
            expected_limits=expected_receipt_limits,
        )
        egress_receipt_status = validation.status
        egress_receipt_self_digest = validation.self_digest
        egress_artifact_file_digest = validation.artifact_file_digest
    except (EgressGuardError, EgressReceiptError, TypeError, ValueError):
        pass
    if not outer_stderr_valid:
        egress_receipt_status = "invalid"
        egress_receipt_self_digest = None
        egress_artifact_file_digest = None
    postprocess_status = "none"
    outcome = derive_canary_outcome(
        outer_process_fact=outer_process_fact,
        inner_diagnostic=inner_diagnostic,
        receipt_status=egress_receipt_status,
        postprocess_status=postprocess_status,
    )
    passed = bool(outcome["passed"])
    failure_derivation = outcome["failure_derivation"]
    failure_stage = outcome["failure_stage"]
    failure_code = outcome["failure_code"]
    failure_retryable = outcome["failure_retryable"]
    evidence_conflict = outcome["evidence_conflict"]
    if passed:
        try:
            parse_candidate_trial_output(run.stdout, channel_mode="rpc")
        except (CaseContractError, TypeError, ValueError):
            postprocess_status = "candidate_output_invalid"
            outcome = derive_canary_outcome(
                outer_process_fact=outer_process_fact,
                inner_diagnostic=inner_diagnostic,
                receipt_status=egress_receipt_status,
                postprocess_status=postprocess_status,
            )
            passed = bool(outcome["passed"])
            failure_derivation = outcome["failure_derivation"]
            failure_stage = outcome["failure_stage"]
            failure_code = outcome["failure_code"]
            failure_retryable = outcome["failure_retryable"]
            evidence_conflict = outcome["evidence_conflict"]
    failure_diagnostic = (
        None
        if passed
        else {
            "stage": failure_stage,
            "code": failure_code,
            "retryable": failure_retryable,
        }
    )
    failure_summary = (
        None if failure_diagnostic is None else _json_digest(failure_diagnostic)
    )
    model_call_count = int(bool(run.invocation_started))
    finished_at_utc = _utc_now()
    body = {
        "record_type": "stage-d-transport-canary-v2",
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
        "failure_derivation": failure_derivation,
        "postprocess_status": postprocess_status,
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
        "outer_process_fact": outer_process_fact,
        "inner_diagnostic": inner_diagnostic,
        "evidence_conflict": evidence_conflict,
        "egress_receipt_status": egress_receipt_status,
        "egress_receipt_self_digest": egress_receipt_self_digest,
        "egress_artifact_file_digest": egress_artifact_file_digest,
        "egress_receipt_digest": egress_artifact_file_digest,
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
                egress_receipt_digest=str(egress_artifact_file_digest),
                reservation_token=reservation_token,
                root=generation_state_root_from_boundary(boundary),
            )
        except Exception:
            postprocess_status = "completion_authority_commit_failed"
            outcome = derive_canary_outcome(
                outer_process_fact=outer_process_fact,
                inner_diagnostic=inner_diagnostic,
                receipt_status=egress_receipt_status,
                postprocess_status=postprocess_status,
            )
            passed = bool(outcome["passed"])
            failure_derivation = outcome["failure_derivation"]
            failure_stage = outcome["failure_stage"]
            failure_code = outcome["failure_code"]
            failure_retryable = outcome["failure_retryable"]
            evidence_conflict = outcome["evidence_conflict"]
            failure_diagnostic = {
                "stage": failure_stage,
                "code": failure_code,
                "retryable": failure_retryable,
            }
            failure_summary = _digest(
                json.dumps(
                    failure_diagnostic,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            )
            body.pop("report_digest", None)
            body.update(
                {
                    "passed": passed,
                    "failure_stage": failure_stage,
                    "failure_code": failure_code,
                    "failure_retryable": failure_retryable,
                    "failure_derivation": failure_derivation,
                    "postprocess_status": postprocess_status,
                    "evidence_conflict": evidence_conflict,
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
        egress_receipt_digest=egress_artifact_file_digest,
        failure_derivation=failure_derivation,
        outer_process_fact=outer_process_fact,
        inner_diagnostic=inner_diagnostic,
        evidence_conflict=evidence_conflict,
        egress_receipt_status=egress_receipt_status,
        egress_receipt_self_digest=egress_receipt_self_digest,
        egress_artifact_file_digest=egress_artifact_file_digest,
    )
    with _RECEIPT_LOCK:
        _ISSUED_RECEIPTS[report_digest] = result
    validate_persisted_transport_canary_report(
        body,
        artifact_root=root,
        expected_source_digest=str(boundary["stage_d_source_digest"]),
    )
    _write_report(root, body)
    report_bytes_digest = _digest((root / "canary-report.json").read_bytes())
    persist_transport_canary_receipt(
        result,
        report_path=root / "canary-report.json",
        receipt_root=root,
    )
    return result


def _closed_e4_transport_object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise ValueError("e4 transport artifact object is invalid")
        result[key] = value
    return result


def _read_e4_transport_artifact(
    path: Path, *, maximum: int = 1_048_576
) -> tuple[dict[str, object], bytes]:
    if type(path) is not type(Path()) or type(maximum) is not int or maximum < 1:
        raise ValueError("e4 transport artifact path is invalid")
    directory_fd = file_fd = -1
    try:
        directory_fd, _identity = open_safe_directory(path.parent)
        file_fd = os.open(
            path.name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=directory_fd,
        )
        before = os.fstat(file_fd)
        named = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.getuid()
            or stat.S_IMODE(before.st_mode) != 0o600
            or before.st_nlink != 1
            or before.st_size > maximum
            or (before.st_dev, before.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(file_fd, 65_536)
            if not chunk:
                break
            total += len(chunk)
            if total > maximum:
                raise OSError
            chunks.append(chunk)
        after = os.fstat(file_fd)
        rebound = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
        identity = (before.st_dev, before.st_ino, before.st_mode, before.st_size)
        if identity != (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_size,
        ) or identity != (
            rebound.st_dev,
            rebound.st_ino,
            rebound.st_mode,
            rebound.st_size,
        ):
            raise OSError
        payload = b"".join(chunks)
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_closed_e4_transport_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(ValueError()),
        )
        if type(decoded) is not dict or _canonical_json_bytes(decoded) != payload:
            raise ValueError
        return decoded, payload
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        raise ValueError("e4 transport artifact is unavailable or invalid") from None
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        if directory_fd >= 0:
            os.close(directory_fd)


def _persist_e4_transport_artifact(
    root: Path, *, name: str, value: Mapping[str, object]
) -> tuple[Path, str]:
    if (
        type(root) is not type(Path())
        or name not in {"canary-report-v3.json", "canary-receipt-v2.json"}
        or type(value) is not dict
    ):
        raise ValueError("e4 transport artifact input is invalid")
    payload = _canonical_json_bytes(value)
    root_fd = file_fd = -1
    temp_name: str | None = None
    published_inode: tuple[int, int] | None = None
    try:
        root_fd, _identity = open_safe_directory(root)
        root_stat = os.fstat(root_fd)
        if root_stat.st_uid != os.getuid() or stat.S_IMODE(root_stat.st_mode) != 0o700:
            raise OSError
        try:
            os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError
        token = secrets.token_hex(16)
        if type(token) is not str or re.fullmatch(r"[0-9a-f]{32}", token) is None:
            raise OSError
        temp_name = f".{name}.{token}.tmp"
        file_fd = os.open(
            temp_name,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW
            | os.O_CLOEXEC,
            0o600,
            dir_fd=root_fd,
        )
        view = memoryview(payload)
        offset = 0
        while offset < len(view):
            try:
                written = os.write(file_fd, view[offset:])
            except InterruptedError:
                continue
            if type(written) is not int or written < 1:
                raise OSError
            offset += written
        os.fsync(file_fd)
        staged = os.fstat(file_fd)
        if (
            not stat.S_ISREG(staged.st_mode)
            or staged.st_uid != os.getuid()
            or stat.S_IMODE(staged.st_mode) != 0o600
            or staged.st_nlink != 1
            or staged.st_size != len(payload)
        ):
            raise OSError
        os.link(
            temp_name,
            name,
            src_dir_fd=root_fd,
            dst_dir_fd=root_fd,
            follow_symlinks=False,
        )
        published_inode = (staged.st_dev, staged.st_ino)
        os.unlink(temp_name, dir_fd=root_fd)
        temp_name = None
        os.fsync(root_fd)
        final = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(final.st_mode)
            or final.st_nlink != 1
            or (final.st_dev, final.st_ino) != published_inode
        ):
            raise OSError
        path = root / name
        reread, reread_bytes = _read_e4_transport_artifact(path)
        if reread != value or reread_bytes != payload:
            raise OSError
        published_inode = None
        return path, _digest(payload)
    except Exception:
        if published_inode is not None and root_fd >= 0:
            try:
                current = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
                if (current.st_dev, current.st_ino) == published_inode:
                    os.unlink(name, dir_fd=root_fd)
            except OSError:
                pass
        if temp_name is not None and root_fd >= 0:
            try:
                os.unlink(temp_name, dir_fd=root_fd)
            except OSError:
                pass
        raise ValueError("e4 transport artifact persistence failed") from None
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        if root_fd >= 0:
            os.close(root_fd)


def _validate_e4_transport_roots(
    *, lock_root: Path, ledger_root: Path, evidence_root: TrialEvidenceRoot,
    source_root: Path,
) -> TrialEvidenceRoot:
    path_type = type(Path())
    if (
        type(lock_root) is not path_type
        or type(ledger_root) is not path_type
        or type(source_root) is not path_type
        or type(evidence_root) is not TrialEvidenceRoot
        or not lock_root.is_absolute()
        or not ledger_root.is_absolute()
        or not source_root.is_absolute()
        or source_root.is_symlink()
        or not source_root.is_dir()
    ):
        raise ValueError("e4 transport roots are invalid")
    lock_fd = ledger_fd = -1
    try:
        lock_fd, lock_identity = open_safe_directory(lock_root)
        ledger_fd, ledger_identity = open_safe_directory(ledger_root)
        if lock_identity != ledger_identity:
            raise ValueError("e4 transport lock and ledger roots diverged")
    finally:
        if ledger_fd >= 0:
            os.close(ledger_fd)
        if lock_fd >= 0:
            os.close(lock_fd)
    try:
        sealed = seal_trial_evidence_root(evidence_root.root)
    except Exception:
        raise ValueError("e4 transport evidence root is invalid") from None
    if sealed != evidence_root or sealed.call_index != 1:
        raise ValueError("e4 transport evidence root drifted")
    return sealed


def run_e4_transport_canary_v3(
    *,
    adapter: CommandAdapter,
    phase_permit: E4PhasePermit,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
    verification_time_utc: str,
    lock_root: Path,
    ledger_root: Path,
    evidence_root: TrialEvidenceRoot,
    source_root: Path,
) -> E4TransportCanaryResult:
    """Consume one already-reserved e4 Canary ordinal through the real V3 path."""

    if type(adapter) is not CommandAdapter or type(phase_permit) is not E4PhasePermit:
        raise ValueError("e4 transport requires exact sealed runtime inputs")
    _require_exact_json_tree(authorization_packet)
    _require_exact_json_tree(validation_context)
    if type(authorization_packet) is not dict or type(validation_context) is not dict:
        raise ValueError("e4 transport authorization input is invalid")
    packet = json.loads(_canonical_json_bytes(authorization_packet))
    context = json.loads(_canonical_json_bytes(validation_context))
    verification_time = _parse_utc(verification_time_utc)
    scope_digest = dormant_e4_authorization_scope_digest(packet)
    canonical_packet = dormant_e4_packet_canonical_bytes(
        packet,
        validation_context=context,
        expected_authorization_scope_digest=scope_digest,
        verification_time_utc=verification_time,
    )
    snapshot = phase_permit._snapshot
    proxy_type = type(snapshot)
    envelope = snapshot.get("envelope")
    body_value = (
        envelope.get("signed_body") if type(envelope) is proxy_type else None
    )
    body = dict(body_value) if type(body_value) is proxy_type else None
    ledger_header = context.get("ledger_header")
    route = context.get("route_contract")
    if (
        type(body) is not dict
        or type(ledger_header) is not dict
        or type(route) is not dict
        or body.get("experiment_generation") != _E4_SOL_HIGH_GENERATION
        or body.get("authorization_phase") != "canary"
        or body.get("authorization_record_digest") != _digest(canonical_packet)
        or body.get("schedule_digest") != ledger_header.get("schedule_digest")
        or body.get("ledger_header_digest") != ledger_header.get("self_digest")
        or phase_permit._permit_digest != _digest(phase_permit._canonical_envelope_bytes)
        or packet.get("authorization_phase") != "canary"
        or packet.get("experiment_generation") != _E4_SOL_HIGH_GENERATION
        or packet.get("manifest_digest") != context.get("manifest", {}).get("self_digest")
        or packet.get("authorization_scope_digest") != scope_digest
        or route.get("self_digest")
        != context.get("manifest", {}).get("auth_route_contract_digest")
    ):
        raise ValueError("e4 transport sealed authorization binding drifted")
    sealed = _validate_e4_transport_roots(
        lock_root=lock_root,
        ledger_root=ledger_root,
        evidence_root=evidence_root,
        source_root=source_root,
    )
    ledger = load_execution_ledger(
        root=ledger_root,
        experiment_generation=_E4_SOL_HIGH_GENERATION,
        authorization_phase="canary",
    )
    attempts = ledger.get("attempts") if type(ledger) is dict else None
    attempt = attempts[0] if type(attempts) is list and len(attempts) == 1 else None
    reserved_digest = ledger.get("self_digest") if type(ledger) is dict else None
    schedule_digest = body.get("schedule_digest")
    if (
        type(attempt) is not dict
        or attempt.get("attempt_ordinal") != 1
        or attempt.get("slot_id") != f"{_E4_SOL_HIGH_GENERATION}/canary/1"
        or attempt.get("state") != "reserved"
        or attempt.get("invocation_started") is not None
        or attempt.get("popen_attempted") is not None
        or attempt.get("evidence_root_digest") != sealed.root_digest
        or ledger.get("permit_digest") != phase_permit._permit_digest
        or ledger.get("schedule_digest") != schedule_digest
        or type(reserved_digest) is not str
        or _SHA256.fullmatch(reserved_digest) is None
        or type(schedule_digest) is not str
        or _SHA256.fullmatch(schedule_digest) is None
    ):
        raise ValueError("e4 transport reserved ordinal binding drifted")
    nonce = body.get("single_use_nonce")
    if type(nonce) is not str or not nonce:
        raise ValueError("e4 transport sealed nonce is invalid")
    binding = EgressAttemptBindingV3(
        experiment_generation=_E4_SOL_HIGH_GENERATION,
        authorization_id=str(packet["authorization_id"]),
        authorization_scope_digest=scope_digest,
        single_use_nonce_digest=_digest(nonce.encode("utf-8")),
        boundary_digest=phase_permit._permit_digest,
        auth_route_contract_digest=str(route["self_digest"]),
        authorization_phase="canary",
        trial_id_digest=sealed.trial_id_digest,
        call_index=1,
        schedule_digest=schedule_digest,
        ledger_attempt_ordinal=1,
        evidence_root_digest=sealed.root_digest,
        reserved_generation_phase_ledger_digest=reserved_digest,
    )
    started_at_utc = _utc_now()
    root_fd = -1
    try:
        root_fd, identity = open_safe_directory(sealed.root)
        if identity != (sealed.root_dev, sealed.root_ino):
            raise OSError
        os.mkdir("workspace", 0o700, dir_fd=root_fd)
        os.fsync(root_fd)
    except OSError:
        raise ValueError("e4 transport workspace creation failed") from None
    finally:
        if root_fd >= 0:
            os.close(root_fd)
    request = AgentRequest(
        "stage-d-transport-canary",
        sealed.root / "workspace",
        build_transport_canary_prompt(generation=_E4_SOL_HIGH_GENERATION),
        120,
        {},
        attempt_binding=binding,
        evidence_root=sealed.root,
    )
    try:
        run = adapter._run_e4_authorized(
            request,
            phase_permit=phase_permit,
            ledger_root=ledger_root,
            auth_route_contract=route,
        )
    except AdapterError as error:
        failure = classify_process_failure(
            stderr=str(error).encode("utf-8"),
            return_code=None,
            timed_out=False,
            launch_error=True,
        )
        run = AgentRun(
            None,
            False,
            b"",
            str(error).encode("utf-8"),
            0,
            None,
            "infra",
            failure.stage,
            failure.code,
            _digest(str(error).encode("utf-8")),
            failure.retryable,
            invocation_started=False,
        )
    if type(run) is not AgentRun:
        raise ValueError("e4 transport adapter result is invalid")
    expected_egress_path = sealed.root / "egress" / "guard-receipt-v3.json"
    if run.egress_receipt_path != expected_egress_path:
        raise ValueError("e4 transport egress receipt is unavailable")
    egress_receipt, egress_bytes = _read_e4_transport_artifact(
        expected_egress_path
    )
    policy = dormant_e4_egress_guard_record(auth_route_contract=route)
    host_socket = policy.get("host_socket")
    if type(host_socket) is not dict:
        raise ValueError("e4 transport egress policy is invalid")
    try:
        egress_validation = validate_e4_egress_receipt_v3(
            value=egress_receipt,
            expected_binding=binding,
            expected_policy_digest=str(policy["self_digest"]),
            expected_limits={
                field: host_socket[field] for field in RECEIPT_LIMIT_FIELDS
            },
            artifact_bytes=egress_bytes,
        )
    except EgressReceiptError:
        raise ValueError("e4 transport egress receipt is invalid") from None
    egress_artifact_digest = _digest(egress_bytes)
    passed = (
        run.return_code == 0
        and run.timed_out is False
        and run.invocation_started is True
        and egress_validation.status == "positive"
    )
    failure_stage: str | None = None
    failure_code: str | None = None
    failure_retryable: bool | None = None
    if not passed:
        if (
            type(run.failure_stage) is str
            and type(run.failure_code) is str
            and type(run.failure_retryable) is bool
        ):
            validate_failure_tuple(
                run.failure_stage, run.failure_code, run.failure_retryable
            )
            failure_stage = run.failure_stage
            failure_code = run.failure_code
            failure_retryable = run.failure_retryable
        else:
            failure_stage = "launch"
            failure_code = "receipt_persistence_failed"
            failure_retryable = False
    diagnostic_digest = (
        run.failure_summary_digest
        if type(run.failure_summary_digest) is str
        and _SHA256.fullmatch(run.failure_summary_digest) is not None
        else _digest(run.stderr if run.stderr else b"transport-canary-outcome")
    )
    committed = commit_attempt(
        root=ledger_root,
        experiment_generation=_E4_SOL_HIGH_GENERATION,
        authorization_phase="canary",
        attempt_ordinal=1,
        outcome=(
            "success"
            if passed
            else (
                "provider_failure"
                if failure_stage in {"model_route", "authentication", "provider"}
                else "infrastructure_failure"
            )
        ),
        invocation_started=run.invocation_started,
        popen_attempted=run.invocation_started,
        failure_stage=(
            None
            if passed
            else (failure_stage if run.invocation_started else "pre-popen")
        ),
        proof_digest=(
            None if run.invocation_started else diagnostic_digest
        ),
        receipt_digest=(
            egress_artifact_digest if run.invocation_started else None
        ),
        diagnostic_digest=diagnostic_digest,
    )
    committed_digest = committed.get("self_digest") if type(committed) is dict else None
    if (
        type(committed_digest) is not str
        or _SHA256.fullmatch(committed_digest) is None
        or committed_digest == reserved_digest
    ):
        raise ValueError("e4 transport committed ledger is invalid")
    finished_at_utc = _utc_now()
    report: dict[str, object] = {
        "record_type": "stage-d-transport-canary-v3",
        "schema_version": 3,
        "experiment_generation": _E4_SOL_HIGH_GENERATION,
        "authorization_id": packet["authorization_id"],
        "authorization_phase": "canary",
        "authorization_scope_digest": scope_digest,
        "single_use_nonce_digest": binding.single_use_nonce_digest,
        "model": packet["model"],
        "reasoning_effort": packet["reasoning_effort"],
        "manifest_digest": packet["manifest_digest"],
        "boundary_digest": binding.boundary_digest,
        "auth_route_contract_digest": binding.auth_route_contract_digest,
        "generation_phase_ledger_digest": committed_digest,
        "ledger_attempt_ordinal": 1,
        "egress_receipt_digest": egress_artifact_digest,
        "started_at_utc": started_at_utc,
        "finished_at_utc": finished_at_utc,
        "passed": passed,
        "attempt_count": 1,
        "model_call_count": 1 if run.invocation_started else 0,
        "failure_stage": failure_stage,
        "failure_code": failure_code,
        "failure_retryable": failure_retryable,
        "report_digest": "",
    }
    report["report_digest"] = _json_digest(
        {key: value for key, value in report.items() if key != "report_digest"}
    )
    validate_e4_transport_canary_report_v3(report)
    report_path, report_bytes_digest = _persist_e4_transport_artifact(
        sealed.root, name="canary-report-v3.json", value=report
    )
    persisted_report, persisted_report_bytes = _read_e4_transport_artifact(
        report_path
    )
    validate_e4_transport_canary_report_v3(persisted_report)
    if _digest(persisted_report_bytes) != report_bytes_digest:
        raise ValueError("e4 transport report bytes drifted")
    receipt: dict[str, object] = {
        "record_type": "stage-d-transport-canary-receipt-v2",
        "schema_version": 2,
        "experiment_generation": _E4_SOL_HIGH_GENERATION,
        "authorization_id": packet["authorization_id"],
        "authorization_phase": "canary",
        "manifest_digest": packet["manifest_digest"],
        "boundary_digest": binding.boundary_digest,
        "auth_route_contract_digest": binding.auth_route_contract_digest,
        "generation_phase_ledger_digest": committed_digest,
        "ledger_attempt_ordinal": 1,
        "egress_receipt_digest": egress_artifact_digest,
        "report_digest": report["report_digest"],
        "report_bytes_digest": report_bytes_digest,
        "passed": passed,
        "attempt_count": 1,
        "model_call_count": 1 if run.invocation_started else 0,
        "receipt_digest": "",
    }
    receipt["receipt_digest"] = _json_digest(
        {key: value for key, value in receipt.items() if key != "receipt_digest"}
    )
    validate_e4_transport_canary_receipt_v3(receipt)
    receipt_path, _receipt_bytes_digest = _persist_e4_transport_artifact(
        sealed.root, name="canary-receipt-v2.json", value=receipt
    )
    persisted_receipt, _receipt_bytes = _read_e4_transport_artifact(receipt_path)
    validate_e4_transport_canary_receipt_v3(persisted_receipt)
    return E4TransportCanaryResult(
        experiment_generation=_E4_SOL_HIGH_GENERATION,
        authorization_id=str(packet["authorization_id"]),
        authorization_phase="canary",
        model=str(packet["model"]),
        reasoning_effort=str(packet["reasoning_effort"]),
        manifest_digest=str(packet["manifest_digest"]),
        boundary_digest=binding.boundary_digest,
        auth_route_contract_digest=binding.auth_route_contract_digest,
        generation_phase_ledger_digest=committed_digest,
        ledger_attempt_ordinal=1,
        egress_receipt_digest=egress_artifact_digest,
        passed=passed,
        attempt_count=1,
        model_call_count=1 if run.invocation_started else 0,
        report_digest=str(report["report_digest"]),
        receipt_digest=str(receipt["receipt_digest"]),
        failure_stage=failure_stage,
        failure_code=failure_code,
        failure_retryable=failure_retryable,
        report_path=report_path,
        receipt_path=receipt_path,
        egress_receipt_path=expected_egress_path,
    )


# Current public selector remains historical until Task9.
run_transport_canary = run_historical_e3_transport_canary_v2


__all__ = [
    "E4TransportCanaryResult",
    "TransportCanaryResult",
    "build_transport_canary_prompt",
    "consume_transport_canary_receipt",
    "is_issued_transport_canary_receipt",
    "load_transport_canary_receipt",
    "parse_historical_transport_canary_receipt",
    "parse_historical_transport_canary_report",
    "persist_transport_canary_receipt",
    "run_e4_transport_canary_v3",
    "run_historical_e3_transport_canary_v2",
    "run_transport_canary",
    "validate_historical_persisted_transport_canary_report",
    "validate_dormant_e4_transport_canary_receipt",
    "validate_dormant_e4_transport_canary_report",
    "validate_e4_transport_canary_receipt_v3",
    "validate_e4_transport_canary_report_v3",
    "validate_persisted_transport_canary_report",
]
