"""Zero-model-testable Stage D Screen/Formal coordinator."""

from __future__ import annotations

import json
import hashlib
import dataclasses
import os
import re
import stat
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Protocol

from .adapter import (
    AdapterError,
    AgentRequest,
    AgentRun,
    AuthorizedCommandAdapter,
    CommandAdapter,
    ZeroModelFakeAdapter,
    _project_dormant_e4_agent_run,
    _run_dormant_e4_locked_adapter,
)
from .egress_receipt import (
    EgressAttemptBindingV3,
    EgressReceiptError,
    RECEIPT_LIMIT_FIELDS,
    open_safe_directory,
    validate_e4_egress_receipt_v3,
    validate_egress_receipt_v3,
)
from .egress_guard import dormant_e4_egress_guard_record
from .execution_ledger import (
    ExecutionLedgerError,
    close_execution_phase,
    commit_attempt,
    create_execution_ledger,
    load_execution_ledger,
    mark_invocation_started,
    open_execution_phase,
    recover_orphan_attempts,
    reserve_attempt,
    reserve_first_e4_attempt,
)
from .trial_evidence import (
    TrialEvidenceRoot,
    TrialEvidenceError,
    allocate_trial_evidence_root,
    read_trial_evidence_file,
    seal_trial_evidence_root,
)
from .live_boundary import validate_dormant_e4_boundary, validate_e4_first_reservation_permit
from .evidence import append_record, write_report
from .live_boundary import LiveRunPermit, authorize_live_run
from .frozen_inputs import (
    FrozenInputError,
    FrozenInputs,
    assert_benchmark_tree_unchanged,
    stage_d_source_digest,
)
from .schedule import DEFAULT_ARMS, DEFAULT_TASKS, TrialSpec, build_screen_schedule
from .transport_canary import (
    TransportCanaryResult,
    consume_transport_canary_receipt,
    is_issued_transport_canary_receipt,
    load_transport_canary_receipt,
)
from .manifest import ManifestError, validate_historical_e3_manifest_v1
from .generation_contract import E3_SOL_HIGH_GENERATION
from .generation_contract import E4_SOL_HIGH_GENERATION
from .authority_deployment import (
    AuthorityDeploymentError,
    E4PhasePermit,
    _TestCompletionAuthority,
    _verify_current_e4_external_execution_anchor_for_test,
    verify_current_e4_external_execution_anchor,
)
from .generation_termination import (
    GenerationTerminationError,
    _configured_e4_fixed_root_for_test,
    configured_e4_fixed_root,
)
from .external_execution_lock import (
    assert_generation_execution_allowed,
    callback_free_generation,
)
from .authorization import dormant_e4_packet_canonical_bytes


class CoordinatorError(ValueError):
    """Stage D execution cannot continue under the frozen contract."""


def reserve_e4_first_attempt(
    *,
    phase_permit: object,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
) -> dict[str, object]:
    """Pass ordinal one through authorization and the live boundary in order."""

    assert_generation_execution_allowed(E4_SOL_HIGH_GENERATION)
    sealed = validate_e4_first_reservation_permit(phase_permit)
    try:
        fixed_root = configured_e4_fixed_root()
        _validate_e4_reservation_roots(
            fixed_root=fixed_root, lock_root=lock_root, ledger_root=ledger_root
        )
        verify_current_e4_external_execution_anchor(fixed_root=fixed_root)
        return reserve_first_e4_attempt(
            phase_permit=sealed,  # type: ignore[arg-type]
            lock_root=fixed_root,
            ledger_root=fixed_root,
            slot_id=slot_id,
            evidence_root_digest=evidence_root_digest,
        )
    except (AuthorityDeploymentError, ExecutionLedgerError, GenerationTerminationError, OSError) as error:
        raise CoordinatorError("e4 first reservation failed closed") from error


def _validate_e4_reservation_roots(
    *, fixed_root: Path, lock_root: Path, ledger_root: Path
) -> None:
    if any(type(root) is not type(Path(".")) for root in (fixed_root, lock_root, ledger_root)):
        raise CoordinatorError("e4 reservation roots are invalid")
    try:
        fixed = fixed_root.resolve(strict=True)
        lock = lock_root.resolve(strict=True)
        ledger = ledger_root.resolve(strict=True)
        stats = tuple(root.stat() for root in (fixed, lock, ledger))
    except OSError as error:
        raise CoordinatorError("e4 reservation roots are unavailable") from error
    identities = {(item.st_dev, item.st_ino) for item in stats}
    if fixed != lock or fixed != ledger or len(identities) != 1:
        raise CoordinatorError("e4 reservation roots do not match the configured root")


def _reserve_e4_first_attempt_for_test(
    *,
    phase_permit: object,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
    authority: _TestCompletionAuthority,
    allow_test_seam: object,
) -> dict[str, object]:
    if allow_test_seam is not True or type(authority) is not _TestCompletionAuthority:
        raise CoordinatorError("e4 coordinator test seam is invalid")
    sealed = validate_e4_first_reservation_permit(phase_permit)
    try:
        fixed_root = _configured_e4_fixed_root_for_test(
            fixed_root=lock_root, allow_test_seam=True
        )
        _validate_e4_reservation_roots(
            fixed_root=fixed_root, lock_root=lock_root, ledger_root=ledger_root
        )
        _verify_current_e4_external_execution_anchor_for_test(
            fixed_root=fixed_root, authority=authority, allow_test_seam=True
        )
        from .execution_ledger import _reserve_first_e4_attempt_for_test

        return _reserve_first_e4_attempt_for_test(
            phase_permit=sealed,  # type: ignore[arg-type]
            lock_root=fixed_root,
            ledger_root=fixed_root,
            slot_id=slot_id,
            evidence_root_digest=evidence_root_digest,
            authority=authority,
            allow_test_seam=True,
        )
    except (AuthorityDeploymentError, ExecutionLedgerError, GenerationTerminationError, OSError) as error:
        raise CoordinatorError("e4 first reservation failed closed") from error


FORMAL_EXECUTION_DENIAL = "formal-disabled-this-round"

SCREEN_RESULT_FIELDS = (
    "experiment_generation",
    "authorization_id",
    "authorization_phase",
    "manifest_digest",
    "source_commit",
    "stage_d_source_digest",
    "schedule_digest",
    "decision_contract_digest",
    "slot_id",
    "task_id",
    "arm",
    "repeat",
    "call_index",
    "ledger_attempt_ordinal",
    "replacement_of",
    "prompt_digest",
    "egress_receipt_digest",
    "reserved_ledger_digest",
    "committed_ledger_digest",
    "episode_judgment",
    "eligible",
    "invocation_started",
    "model_call_count",
    "failure_stage",
    "failure_code",
    "failure_retryable",
    "core_receipt_digest",
    "report_digest",
    "receipt_digest",
    "core_receipt_path",
    "report_path",
    "receipt_path",
)

SCREEN_CORE_FIELDS = (
    "record_type",
    "schema_version",
    "experiment_generation",
    "authorization_id",
    "authorization_phase",
    "manifest_digest",
    "source_commit",
    "stage_d_source_digest",
    "schedule_digest",
    "decision_contract_digest",
    "slot_id",
    "task_id",
    "arm",
    "repeat",
    "call_index",
    "ledger_attempt_ordinal",
    "replacement_of",
    "trial_id",
    "request_digest",
    "prompt_digest",
    "invocation_started",
    "model_call_count",
    "return_code",
    "timed_out",
    "failure_domain",
    "stdout_raw_sha256",
    "stderr_raw_sha256",
    "egress_receipt_digest",
    "pre_popen_proof_digest",
    "episode_judgment",
    "eligible",
    "failure_stage",
    "failure_code",
    "failure_retryable",
    "reserved_ledger_digest",
    "self_digest",
)

SCREEN_REPORT_FIELDS = (
    "record_type",
    "schema_version",
    "core_receipt_digest",
    "source_commit",
    "stage_d_source_digest",
    "schedule_digest",
    "decision_contract_digest",
    "slot_id",
    "ledger_attempt_ordinal",
    "replacement_of",
    "call_index",
    "prompt_digest",
    "egress_receipt_digest",
    "committed_ledger_digest",
    "episode_judgment",
    "eligible",
    "invocation_started",
    "model_call_count",
    "failure_stage",
    "failure_code",
    "failure_retryable",
    "self_digest",
)

SCREEN_RECEIPT_FIELDS = (
    "record_type",
    "schema_version",
    "report_digest",
    "report_raw_sha256",
    "core_receipt_digest",
    "egress_receipt_digest",
    "pre_popen_proof_digest",
    "committed_ledger_digest",
    "episode_judgment",
    "eligible",
    "invocation_started",
    "model_call_count",
    "failure_stage",
    "failure_code",
    "failure_retryable",
    "self_digest",
)

_SCREEN_ARTIFACT_LIMIT = 1_048_576


@dataclass(frozen=True, slots=True)
class E4ScreenAttemptResult:
    experiment_generation: str
    authorization_id: str
    authorization_phase: str
    manifest_digest: str
    source_commit: str
    stage_d_source_digest: str
    schedule_digest: str
    decision_contract_digest: str
    slot_id: str
    task_id: str
    arm: str
    repeat: int
    call_index: int
    ledger_attempt_ordinal: int
    replacement_of: int | None
    prompt_digest: str
    egress_receipt_digest: str | None
    reserved_ledger_digest: str
    committed_ledger_digest: str
    episode_judgment: str
    eligible: bool
    invocation_started: bool
    model_call_count: int
    failure_stage: str | None
    failure_code: str | None
    failure_retryable: bool | None
    core_receipt_digest: str
    report_digest: str
    receipt_digest: str
    core_receipt_path: Path
    report_path: Path
    receipt_path: Path

    def __post_init__(self) -> None:
        if tuple(self.__slots__) != SCREEN_RESULT_FIELDS:
            raise CoordinatorError("Screen result field order drifted")


@dataclass(frozen=True, slots=True)
class _DormantE4LockedAttempt:
    """One exact, predeclared fake-upstream result for the locked harness."""

    slot_id: str
    result: AgentRun
    replacement_of: int | None = None

    def __post_init__(self) -> None:
        result = self.result
        if (
            type(self.slot_id) is not str
            or not self.slot_id
            or (
                self.replacement_of is not None
                and (
                    type(self.replacement_of) is not int
                    or self.replacement_of < 1
                )
            )
        ):
            raise CoordinatorError("dormant e4 attempt plan is invalid")
        try:
            projection = _project_dormant_e4_agent_run(result)
        except AdapterError as error:
            raise CoordinatorError("dormant e4 result is invalid") from error
        object.__setattr__(self, "result", projection)


def _run_dormant_e4_locked_phase(
    *,
    authorization_packet: object,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
    ledger_root: Path,
    generation_evidence_root: Path,
    run_id: str,
    attempts: tuple[_DormantE4LockedAttempt, ...],
) -> dict[str, object]:
    """Exercise the complete e4 path with exact fake results while live stays locked."""

    phase = (
        dict.get(authorization_packet, "authorization_phase")
        if type(authorization_packet) is dict
        else None
    )
    if type(phase) is str and phase == "formal":
        raise CoordinatorError(FORMAL_EXECUTION_DENIAL)
    if type(attempts) is not tuple or any(
        type(item) is not _DormantE4LockedAttempt for item in attempts
    ):
        raise CoordinatorError("dormant e4 attempts must be an exact tuple")
    if (
        type(ledger_root) is not type(Path())
        or type(generation_evidence_root) is not type(Path())
        or type(run_id) is not str
        or not run_id
    ):
        raise CoordinatorError("dormant e4 harness paths are invalid")
    try:
        boundary = validate_dormant_e4_boundary(
            authorization_packet=authorization_packet,
            validation_context=validation_context,
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
        if boundary["execution_locked"] is not True or boundary["permit_issued"] is not False:
            raise CoordinatorError("dormant e4 boundary unexpectedly became executable")
        packet = authorization_packet
        context = validation_context
        if type(packet) is not dict or type(context) is not dict:
            raise CoordinatorError("dormant e4 packet context is invalid")
        phase = packet["authorization_phase"]
        if phase not in {"canary", "screen"}:
            raise CoordinatorError("dormant e4 execution phase is invalid")
        header = context["ledger_header"]
        route = context["route_contract"]
        if type(header) is not dict or type(route) is not dict:
            raise CoordinatorError("dormant e4 runtime bindings are invalid")
        schedule_slots_value = header["schedule_slots"]
        if type(schedule_slots_value) is not list or any(
            type(slot) is not str for slot in schedule_slots_value
        ):
            raise CoordinatorError("dormant e4 ledger schedule is invalid")
        schedule_slots = tuple(schedule_slots_value)
        first_attempt_slots: list[str] = []
        for plan_index, plan in enumerate(attempts):
            if plan.replacement_of is None:
                first_attempt_slots.append(plan.slot_id)
                continue
            if (
                plan_index == 0
                or plan.replacement_of != plan_index
                or attempts[plan_index - 1].replacement_of is not None
                or attempts[plan_index - 1].slot_id != plan.slot_id
            ):
                raise CoordinatorError(
                    "dormant e4 replacement must immediately follow its original"
                )
        if tuple(first_attempt_slots) != schedule_slots:
            raise CoordinatorError("dormant e4 attempts do not cover the exact schedule")
        permit_digest = packet["self_digest"]
        schedule_digest = header["schedule_digest"]
        create_execution_ledger(
            root=ledger_root,
            experiment_generation=str(packet["experiment_generation"]),
            authorization_phase=str(phase),
            schedule_slots=schedule_slots,
            schedule_digest=str(schedule_digest),
            permit_digest=str(permit_digest),
            generation_call_count_before_phase=int(
                header["generation_call_count_before_phase"]
            ),
        )
        open_execution_phase(
            root=ledger_root,
            experiment_generation=str(packet["experiment_generation"]),
            authorization_phase=str(phase),
        )
        receipt_digests: list[str] = []
        for call_index, plan in enumerate(attempts, 1):
            attempt_trial_id = (
                plan.slot_id.replace("/", "--") + f"--attempt-{call_index}"
            )
            sealed_root = allocate_trial_evidence_root(
                generation_root=generation_evidence_root,
                authorization_phase=str(phase),
                run_id=run_id,
                call_index=call_index,
                trial_id=attempt_trial_id,
            )
            reserved = reserve_attempt(
                root=ledger_root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase=str(phase),
                slot_id=plan.slot_id,
                permit_digest=str(permit_digest),
                evidence_root_digest=sealed_root.root_digest,
                replacement_of=plan.replacement_of,
            )
            if type(reserved) is not dict:
                raise CoordinatorError("dormant e4 ledger reservation is invalid")
            ordinal = reserved.get("attempt_ordinal")
            if (
                type(ordinal) is not int
                or ordinal != call_index
                or reserved.get("slot_id") != plan.slot_id
                or reserved.get("permit_digest") != permit_digest
                or reserved.get("evidence_root_digest") != sealed_root.root_digest
                or reserved.get("replacement_of") != plan.replacement_of
                or sealed_root.call_index != call_index
            ):
                raise CoordinatorError("dormant e4 ledger provenance drifted")
            reserved_ledger = load_execution_ledger(
                root=ledger_root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase=str(phase),
            )
            reserved_ledger_digest = reserved_ledger.get("self_digest")
            if (
                type(reserved_ledger_digest) is not str
                or reserved_ledger.get("attempts") is None
                or reserved_ledger["attempts"][-1] != reserved
            ):
                raise CoordinatorError("dormant e4 reserved ledger drifted")
            binding = EgressAttemptBindingV3(
                experiment_generation=str(packet["experiment_generation"]),
                authorization_id=str(packet["authorization_id"]),
                authorization_scope_digest=str(packet["authorization_scope_digest"]),
                single_use_nonce_digest=str(packet["single_use_nonce_digest"]),
                boundary_digest=str(packet["self_digest"]),
                auth_route_contract_digest=str(route["self_digest"]),
                authorization_phase=str(phase),
                trial_id_digest=sealed_root.trial_id_digest,
                call_index=call_index,
                schedule_digest=str(schedule_digest),
                ledger_attempt_ordinal=ordinal,
                evidence_root_digest=sealed_root.root_digest,
                reserved_generation_phase_ledger_digest=reserved_ledger_digest,
            )
            workspace = sealed_root.root / "workspace"
            workspace.mkdir(mode=0o700)
            request = AgentRequest(
                trial_id=attempt_trial_id,
                workspace=workspace,
                prompt=b"dormant-e4-zero-model-fixture",
                timeout_seconds=1,
                environment={},
                attempt_binding=binding,
                evidence_root=sealed_root.root,
            )
            if plan.result.invocation_started is True:
                mark_invocation_started(
                    root=ledger_root,
                    experiment_generation=str(packet["experiment_generation"]),
                    authorization_phase=str(phase),
                    attempt_ordinal=ordinal,
                )
            completed = _run_dormant_e4_locked_adapter(
                request,
                result=plan.result,
                auth_route_contract=route,
            )
            receipt_digest: str | None = None
            if completed.egress_receipt_path is not None:
                receipt_payload = read_trial_evidence_file(
                    sealed_root, "egress/guard-receipt-v3.json"
                )
                receipt_value = json.loads(receipt_payload)
                policy = dormant_e4_egress_guard_record(
                    auth_route_contract=route
                )
                host_socket = policy["host_socket"]
                if type(host_socket) is not dict:
                    raise CoordinatorError("dormant e4 guard limits are invalid")
                receipt_validation = validate_egress_receipt_v3(
                    receipt_value,
                    expected_binding=binding,
                    expected_policy_digest=str(policy["self_digest"]),
                    expected_limits={
                        field: host_socket[field] for field in RECEIPT_LIMIT_FIELDS
                    },
                    artifact_bytes=receipt_payload,
                )
                receipt_digest = receipt_validation.self_digest
                receipt_digests.append(receipt_digest)
            if completed.invocation_started is False:
                outcome = "infrastructure_failure"
                failure_stage = "pre-popen"
                proof_digest = completed.failure_summary_digest
                popen_attempted = False
            elif completed.return_code == 0 and completed.failure_domain is None:
                outcome = "success"
                failure_stage = None
                proof_digest = None
                popen_attempted = True
            else:
                outcome = (
                    "provider_failure"
                    if completed.failure_domain == "provider"
                    else "infrastructure_failure"
                    if completed.failure_domain == "infra"
                    else "validation_failure"
                )
                failure_stage = completed.failure_stage or "post-popen"
                proof_digest = None
                popen_attempted = True
            diagnostic_digest = _json_digest(
                {
                    "attempt_ordinal": ordinal,
                    "failure_code": completed.failure_code,
                    "failure_stage": failure_stage,
                    "outcome": outcome,
                    "receipt_digest": receipt_digest,
                }
            )
            committed_ledger = commit_attempt(
                root=ledger_root,
                experiment_generation=str(packet["experiment_generation"]),
                authorization_phase=str(phase),
                attempt_ordinal=ordinal,
                outcome=outcome,
                invocation_started=completed.invocation_started,
                popen_attempted=popen_attempted,
                failure_stage=failure_stage,
                proof_digest=proof_digest,
                receipt_digest=receipt_digest,
                diagnostic_digest=diagnostic_digest,
            )
            if (
                type(committed_ledger) is not dict
                or type(committed_ledger.get("attempts")) is not list
                or len(committed_ledger["attempts"]) != ordinal
                or type(committed_ledger["attempts"][ordinal - 1]) is not dict
            ):
                raise CoordinatorError("dormant e4 committed ledger is invalid")
            committed = committed_ledger["attempts"][ordinal - 1]
            expected_committed = {
                "attempt_ordinal": ordinal,
                "slot_id": plan.slot_id,
                "permit_digest": permit_digest,
                "evidence_root_digest": sealed_root.root_digest,
                "replacement_of": plan.replacement_of,
                "state": "committed",
                "invocation_started": completed.invocation_started,
                "popen_attempted": popen_attempted,
                "outcome": outcome,
                "failure_stage": failure_stage,
                "proof_digest": proof_digest,
                "receipt_digest": receipt_digest,
                "diagnostic_digest": diagnostic_digest,
            }
            if any(
                committed.get(field) != expected
                for field, expected in expected_committed.items()
            ):
                raise CoordinatorError("dormant e4 committed provenance drifted")
        ledger = close_execution_phase(
            root=ledger_root,
            experiment_generation=str(packet["experiment_generation"]),
            authorization_phase=str(phase),
        )
        return {
            "record_type": "stage_d_dormant_e4_locked_phase_aggregate_v1",
            "schema_version": 1,
            "experiment_generation": packet["experiment_generation"],
            "authorization_phase": phase,
            "packet_digest": packet["self_digest"],
            "manifest_digest": packet["manifest_digest"],
            "operator_risk_acceptance_digest": packet[
                "operator_risk_acceptance_digest"
            ],
            "operator_risk_review_digest": packet["operator_risk_review_digest"],
            "schedule_digest": packet["schedule_digest"],
            "decision_contracts_digest": packet["decision_contracts_digest"],
            "receipt_count": len(receipt_digests),
            "receipt_digests": receipt_digests,
            "ledger_digest": ledger["self_digest"],
            "attempt_record_count": ledger["attempt_record_count"],
            "conservative_model_call_count": ledger[
                "conservative_model_call_count"
            ],
            "phase_state": ledger["phase_state"],
            "execution_locked": True,
        }
    except CoordinatorError:
        raise
    except (ExecutionLedgerError, TrialEvidenceError, OSError, ValueError) as error:
        raise CoordinatorError("dormant e4 locked phase failed closed") from error


def run_e4_downstream_candidate_v3(**values: object) -> dict[str, object]:
    """Run the local-only e4 downstream candidate with the global lock closed."""

    return _run_dormant_e4_locked_phase(**values)


def _recover_dormant_e4_locked_phase(
    *,
    authorization_packet: object,
    validation_context: object,
    expected_authorization_scope_digest: object,
    verification_time_utc: object,
    ledger_root: Path,
) -> dict[str, object]:
    """Recover only packet-bound orphan attempts after a real worker restart."""

    phase = (
        dict.get(authorization_packet, "authorization_phase")
        if type(authorization_packet) is dict
        else None
    )
    if type(phase) is str and phase == "formal":
        raise CoordinatorError(FORMAL_EXECUTION_DENIAL)
    try:
        boundary = validate_dormant_e4_boundary(
            authorization_packet=authorization_packet,
            validation_context=validation_context,
            expected_authorization_scope_digest=expected_authorization_scope_digest,
            verification_time_utc=verification_time_utc,
        )
        if boundary["execution_locked"] is not True or boundary["permit_issued"] is not False:
            raise CoordinatorError("dormant e4 boundary unexpectedly became executable")
        if (
            type(authorization_packet) is not dict
            or type(validation_context) is not dict
            or type(ledger_root) is not type(Path())
        ):
            raise CoordinatorError("dormant e4 recovery input is invalid")
        packet = authorization_packet
        context = validation_context
        header = context["ledger_header"]
        if type(header) is not dict or phase not in {"canary", "screen"}:
            raise CoordinatorError("dormant e4 recovery binding is invalid")
        state = load_execution_ledger(
            root=ledger_root,
            experiment_generation=str(packet["experiment_generation"]),
            authorization_phase=str(phase),
        )
        if (
            state["permit_digest"] != packet["self_digest"]
            or state["schedule_digest"] != header["schedule_digest"]
            or state["schedule_slots"] != header["schedule_slots"]
            or state["phase_state"] != "open"
        ):
            raise CoordinatorError("dormant e4 recovery provenance drifted")
        recovered = recover_orphan_attempts(
            root=ledger_root,
            experiment_generation=str(packet["experiment_generation"]),
            authorization_phase=str(phase),
        )
        state = load_execution_ledger(
            root=ledger_root,
            experiment_generation=str(packet["experiment_generation"]),
            authorization_phase=str(phase),
        )
        return {
            "record_type": "stage_d_dormant_e4_recovery_result_v1",
            "schema_version": 1,
            "experiment_generation": packet["experiment_generation"],
            "authorization_phase": phase,
            "packet_digest": packet["self_digest"],
            "ledger_digest": state["self_digest"],
            "recovered_attempt_ordinals": list(recovered),
            "conservative_model_call_count": state[
                "conservative_model_call_count"
            ],
            "execution_locked": True,
        }
    except CoordinatorError:
        raise
    except (ExecutionLedgerError, OSError, ValueError) as error:
        raise CoordinatorError("dormant e4 recovery failed closed") from error


def _require_exact_json_tree(value: object) -> None:
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise CoordinatorError("Screen JSON key type is invalid")
        for item in value.values():
            _require_exact_json_tree(item)
        return
    if type(value) is list:
        for item in value:
            _require_exact_json_tree(item)
        return
    if value is None or type(value) in {str, int, bool}:
        return
    raise CoordinatorError("Screen JSON value type is invalid")


def _canonical_json(value: object) -> bytes:
    _require_exact_json_tree(value)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError):
        raise CoordinatorError("Screen JSON is not canonical") from None


def _screen_self_digest(value: Mapping[str, object]) -> str:
    if type(value) is not dict or type(value.get("self_digest")) is not str:
        raise CoordinatorError("Screen artifact self digest is unavailable")
    body = value.copy()
    body.pop("self_digest")
    return _digest(_canonical_json(body))


def _is_screen_digest(value: object) -> bool:
    return type(value) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", value) is not None


def _validate_screen_core_semantics(value: Mapping[str, object]) -> None:
    required_digests = (
        "manifest_digest",
        "stage_d_source_digest",
        "schedule_digest",
        "decision_contract_digest",
        "request_digest",
        "prompt_digest",
        "stdout_raw_sha256",
        "stderr_raw_sha256",
        "reserved_ledger_digest",
        "self_digest",
    )
    task_id = value.get("task_id")
    arm = value.get("arm")
    ordinal = value.get("ledger_attempt_ordinal")
    repeat = value.get("repeat")
    call_index = value.get("call_index")
    replacement = value.get("replacement_of")
    invocation_started = value.get("invocation_started")
    judgment = value.get("episode_judgment")
    failure_domain = value.get("failure_domain")
    if (
        value.get("experiment_generation") != E4_SOL_HIGH_GENERATION
        or value.get("authorization_phase") != "screen"
        or type(value.get("authorization_id")) is not str
        or not value["authorization_id"]
        or type(value.get("source_commit")) is not str
        or re.fullmatch(r"[0-9a-f]{40}", value["source_commit"]) is None
        or any(not _is_screen_digest(value.get(name)) for name in required_digests)
        or type(task_id) is not str
        or re.fullmatch(r"K-[OC][0-9]{2}", task_id) is None
        or arm not in {"incumbent", "known_good", "known_bad", "no_op", "placebo"}
        or type(repeat) is not int
        or repeat < 1
        or type(ordinal) is not int
        or ordinal < 1
        or type(call_index) is not int
        or call_index != ordinal
        or (
            replacement is not None
            and (type(replacement) is not int or not 1 <= replacement < ordinal)
        )
        or value.get("slot_id")
        != f"{E4_SOL_HIGH_GENERATION}/screen/r{repeat}/{task_id}/{arm}"
        or value.get("trial_id") != f"screen-{ordinal:02d}-{task_id}-{arm}"
        or type(invocation_started) is not bool
        or type(value.get("model_call_count")) is not int
        or value.get("model_call_count") != (1 if invocation_started else 0)
        or (
            value.get("return_code") is not None
            and type(value.get("return_code")) is not int
        )
        or type(value.get("timed_out")) is not bool
        or judgment not in {"pass", "fail", "inconclusive"}
        or type(value.get("eligible")) is not bool
        or value.get("eligible") is not (judgment == "pass")
    ):
        raise CoordinatorError("Screen core semantics are invalid")
    if invocation_started:
        valid = (
            _is_screen_digest(value.get("egress_receipt_digest"))
            and value.get("pre_popen_proof_digest") is None
            and failure_domain in {None, "candidate", "provider", "infra"}
            and (
                (
                    failure_domain is None
                    and value.get("return_code") == 0
                    and value.get("timed_out") is False
                    and value.get("failure_stage") is None
                    and value.get("failure_code") is None
                    and value.get("failure_retryable") is None
                )
                or (
                    failure_domain is not None
                    and type(value.get("failure_stage")) is str
                    and type(value.get("failure_code")) is str
                    and type(value.get("failure_retryable")) is bool
                )
            )
        )
    else:
        valid = (
            value.get("return_code") is None
            and value.get("timed_out") is False
            and failure_domain == "infra"
            and value.get("egress_receipt_digest") is None
            and _is_screen_digest(value.get("pre_popen_proof_digest"))
            and value.get("failure_stage") == "pre-popen"
            and type(value.get("failure_code")) is str
            and type(value.get("failure_retryable")) is bool
        )
    if not valid:
        raise CoordinatorError("Screen core execution semantics are invalid")


def _validate_screen_artifact(
    value: object, *, fields: tuple[str, ...], record_type: str
) -> dict[str, object]:
    _require_exact_json_tree(value)
    if (
        type(value) is not dict
        or set(value) != set(fields)
        or value.get("record_type") != record_type
        or value.get("schema_version") != 1
        or value.get("self_digest") != _screen_self_digest(value)
    ):
        raise CoordinatorError("Screen artifact is invalid")
    result = value.copy()
    if record_type == "stage_d_e4_screen_attempt_core_receipt_v1":
        _validate_screen_core_semantics(result)
    return result


def _read_e4_screen_json(
    path: Path, *, fields: tuple[str, ...], record_type: str
) -> tuple[dict[str, object], bytes]:
    if type(path) is not type(Path()) or not path.is_absolute():
        raise CoordinatorError("Screen artifact path is invalid")
    try:
        raw = _read_e4_screen_bytes(path.parent, name=path.name)
        value = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError):
        raise CoordinatorError("Screen artifact is unreadable") from None
    if raw != _canonical_json(value):
        raise CoordinatorError("Screen artifact bytes are not canonical")
    return _validate_screen_artifact(
        value, fields=fields, record_type=record_type
    ), raw


def _read_e4_screen_bytes(
    root: Path, *, name: str, max_bytes: int = _SCREEN_ARTIFACT_LIMIT
) -> bytes:
    if (
        type(root) is not type(Path())
        or not root.is_absolute()
        or type(name) is not str
        or not name
        or name in {".", ".."}
        or Path(name).name != name
        or type(max_bytes) is not int
        or not 0 <= max_bytes <= _SCREEN_ARTIFACT_LIMIT
    ):
        raise CoordinatorError("Screen artifact read input is invalid")
    root_fd = file_fd = -1
    try:
        root_fd, _identity = open_safe_directory(root)
        if stat.S_IMODE(os.fstat(root_fd).st_mode) != 0o700:
            raise OSError
        file_fd = os.open(
            name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        held = os.fstat(file_fd)
        named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or held.st_size > max_bytes
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        chunks: list[bytes] = []
        total = 0
        while total < held.st_size:
            try:
                chunk = os.read(file_fd, min(65536, held.st_size - total))
            except InterruptedError:
                continue
            if not chunk:
                raise OSError
            chunks.append(chunk)
            total += len(chunk)
        after = os.fstat(file_fd)
        if (
            total != held.st_size
            or (held.st_dev, held.st_ino, held.st_size)
            != (after.st_dev, after.st_ino, after.st_size)
        ):
            raise OSError
        return b"".join(chunks)
    except OSError:
        raise CoordinatorError("Screen artifact read failed") from None
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        if root_fd >= 0:
            os.close(root_fd)


def _persist_e4_screen_bytes(root: Path, *, name: str, payload: bytes) -> Path:
    if (
        type(root) is not type(Path())
        or not root.is_absolute()
        or type(name) is not str
        or not name
        or name in {".", ".."}
        or Path(name).name != name
        or type(payload) is not bytes
        or len(payload) > _SCREEN_ARTIFACT_LIMIT
    ):
        raise CoordinatorError("Screen artifact persistence input is invalid")
    root_fd = file_fd = -1
    published_inode: tuple[int, int] | None = None
    try:
        root_fd, _identity = open_safe_directory(root)
        if stat.S_IMODE(os.fstat(root_fd).st_mode) != 0o700:
            raise OSError
        file_fd = os.open(
            name,
            os.O_RDWR
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW
            | os.O_CLOEXEC,
            0o600,
            dir_fd=root_fd,
        )
        opened = os.fstat(file_fd)
        published_inode = (opened.st_dev, opened.st_ino)
        offset = 0
        while offset < len(payload):
            try:
                written = os.write(file_fd, payload[offset:])
            except InterruptedError:
                continue
            if type(written) is not int or written < 1:
                raise OSError
            offset += written
        os.fsync(file_fd)
        staged = os.fstat(file_fd)
        if (
            not stat.S_ISREG(staged.st_mode)
            or stat.S_IMODE(staged.st_mode) != 0o600
            or staged.st_nlink != 1
            or staged.st_size != len(payload)
            or (staged.st_dev, staged.st_ino) != published_inode
        ):
            raise OSError
        os.fsync(root_fd)
        named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if (named.st_dev, named.st_ino) != published_inode:
            raise OSError
        os.lseek(file_fd, 0, os.SEEK_SET)
        chunks: list[bytes] = []
        total = 0
        while total < staged.st_size:
            try:
                chunk = os.read(file_fd, min(65536, staged.st_size - total))
            except InterruptedError:
                continue
            if not chunk:
                raise OSError
            chunks.append(chunk)
            total += len(chunk)
        after = os.fstat(file_fd)
        if (
            b"".join(chunks) != payload
            or (staged.st_dev, staged.st_ino, staged.st_size)
            != (after.st_dev, after.st_ino, after.st_size)
        ):
            raise OSError
        path = root / name
        published_inode = None
        return path
    except OSError:
        if published_inode is not None and root_fd >= 0:
            try:
                named = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
                if (named.st_dev, named.st_ino) == published_inode:
                    os.unlink(name, dir_fd=root_fd)
                    os.fsync(root_fd)
            except OSError:
                pass
        raise CoordinatorError("Screen artifact persistence failed") from None
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        if root_fd >= 0:
            os.close(root_fd)


def _persist_e4_screen_json(
    root: Path,
    *,
    name: str,
    value: Mapping[str, object],
    fields: tuple[str, ...],
    record_type: str,
) -> tuple[Path, bytes]:
    validated = _validate_screen_artifact(
        value, fields=fields, record_type=record_type
    )
    payload = _canonical_json(validated)
    path = _persist_e4_screen_bytes(root, name=name, payload=payload)
    reread, reread_bytes = _read_e4_screen_json(
        path, fields=fields, record_type=record_type
    )
    if reread != validated or reread_bytes != payload:
        raise CoordinatorError("Screen artifact reread drifted")
    return path, payload


def _source_commit(source_root: Path) -> str:
    if (
        type(source_root) is not type(Path())
        or not source_root.is_absolute()
        or source_root.is_symlink()
    ):
        raise CoordinatorError("Screen source root is invalid")
    try:
        head = subprocess.run(
            [
                "git",
                "-c",
                f"safe.directory={source_root}",
                "-C",
                str(source_root),
                "rev-parse",
                "HEAD",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        raise CoordinatorError("Screen source commit is unavailable") from None
    value = head.stdout.strip()
    if head.returncode != 0 or re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise CoordinatorError("Screen source commit is invalid")
    return value


def _load_screen_schedule(source_root: Path) -> dict[str, object]:
    path = (
        source_root
        / "docs"
        / "superpowers"
        / "evidence"
        / "stage-d-e4-task9-screen-schedule-freeze.json"
    )
    try:
        raw = path.read_bytes()
        value = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise CoordinatorError("tracked Screen schedule is unavailable") from None
    if raw != _canonical_json(value) or type(value) is not dict:
        raise CoordinatorError("tracked Screen schedule is noncanonical")
    body = value.copy()
    claimed = body.pop("self_digest", None)
    schedule = value.get("candidate_schedule")
    if (
        value.get("record_type") != "stage_d_e4_task9_screen_schedule_freeze_v1"
        or value.get("schema_version") != 1
        or value.get("experiment_generation") != E4_SOL_HIGH_GENERATION
        or value.get("authorization_phase") != "screen"
        or value.get("slot_count") != 40
        or claimed != _digest(_canonical_json(body))
        or type(schedule) is not dict
        or type(schedule.get("slots")) is not list
        or len(schedule["slots"]) != 40
        or schedule.get("schedule_digest") != value.get("schedule_digest")
    ):
        raise CoordinatorError("tracked Screen schedule binding drifted")
    return schedule.copy()


def _screen_permit_body(phase_permit: E4PhasePermit) -> dict[str, object]:
    snapshot = phase_permit._snapshot
    proxy_type = type(snapshot)
    envelope = snapshot.get("envelope")
    body_value = (
        envelope.get("signed_body") if type(envelope) is proxy_type else None
    )
    body = dict(body_value) if type(body_value) is proxy_type else None
    if (
        type(body) is not dict
        or body.get("experiment_generation") != E4_SOL_HIGH_GENERATION
        or body.get("authorization_phase") != "screen"
        or phase_permit._permit_digest
        != _digest(phase_permit._canonical_envelope_bytes)
    ):
        raise CoordinatorError("Screen permit is invalid")
    return body


def _screen_preflight(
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
) -> dict[str, object]:
    if (
        type(adapter) is not CommandAdapter
        or type(phase_permit) is not E4PhasePermit
        or type(lock_root) is not type(Path())
        or type(ledger_root) is not type(Path())
        or type(evidence_root) is not TrialEvidenceRoot
        or type(source_root) is not type(Path())
        or type(verification_time_utc) is not str
        or not lock_root.is_absolute()
        or not ledger_root.is_absolute()
        or not source_root.is_absolute()
        or source_root.is_symlink()
        or type(authorization_packet) is not dict
        or type(validation_context) is not dict
    ):
        raise CoordinatorError("Screen runtime input is invalid")
    _require_exact_json_tree(authorization_packet)
    _require_exact_json_tree(validation_context)
    packet = json.loads(_canonical_json(authorization_packet))
    context = json.loads(_canonical_json(validation_context))
    try:
        parsed_time = datetime.strptime(
            verification_time_utc, "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=timezone.utc)
        canonical_packet = dormant_e4_packet_canonical_bytes(
            packet,
            validation_context=context,
            expected_authorization_scope_digest=packet[
                "authorization_scope_digest"
            ],
            verification_time_utc=parsed_time,
        )
        lock_fd, lock_identity = open_safe_directory(lock_root)
        try:
            ledger_fd, ledger_identity = open_safe_directory(ledger_root)
            os.close(ledger_fd)
        finally:
            os.close(lock_fd)
        sealed = seal_trial_evidence_root(evidence_root.root)
        source_commit = _source_commit(source_root)
        source_digest = stage_d_source_digest(source_root)
    except Exception as error:
        raise CoordinatorError("Screen runtime binding is invalid") from error
    if lock_identity != ledger_identity or sealed != evidence_root:
        raise CoordinatorError("Screen root identity drifted")
    body = _screen_permit_body(phase_permit)
    header = context.get("ledger_header")
    route = context.get("route_contract")
    manifest = context.get("manifest")
    schedule_context = context.get("schedule")
    tracked_schedule = _load_screen_schedule(source_root)
    ledger = load_execution_ledger(
        root=ledger_root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase="screen",
    )
    attempts = ledger.get("attempts") if type(ledger) is dict else None
    owned = [
        item
        for item in attempts or ()
        if type(item) is dict
        and item.get("state") == "reserved"
        and item.get("evidence_root_digest") == sealed.root_digest
    ]
    attempt = owned[0] if len(owned) == 1 else None
    slot = None
    if type(attempt) is dict:
        matches = [
            item
            for item in tracked_schedule["slots"]
            if type(item) is dict and item.get("slot_id") == attempt.get("slot_id")
        ]
        slot = matches[0] if len(matches) == 1 else None
    if (
        type(header) is not dict
        or type(route) is not dict
        or type(manifest) is not dict
        or type(schedule_context) is not dict
        or schedule_context != tracked_schedule
        or type(attempt) is not dict
        or type(slot) is not dict
        or body.get("authorization_record_digest") != _digest(canonical_packet)
        or body.get("schedule_digest") != header.get("schedule_digest")
        or body.get("schedule_digest") != tracked_schedule.get("schedule_digest")
        or body.get("ledger_header_digest") != header.get("self_digest")
        or packet.get("authorization_phase") != "screen"
        or packet.get("manifest_digest") != manifest.get("self_digest")
        or manifest.get("source_digest") != source_digest
        or packet.get("schedule_digest") != tracked_schedule.get("schedule_digest")
        or packet.get("decision_contracts_digest")
        != _json_digest(
            [item["decision_contract"] for item in tracked_schedule["slots"]]
        )
        or route.get("self_digest") != manifest.get("auth_route_contract_digest")
        or ledger.get("permit_digest") != phase_permit._permit_digest
        or ledger.get("schedule_digest") != body.get("schedule_digest")
        or attempt.get("attempt_ordinal") != sealed.call_index
        or attempt.get("invocation_started") is not None
        or attempt.get("popen_attempted") is not None
        or attempt.get("permit_digest") != phase_permit._permit_digest
    ):
        raise CoordinatorError("Screen authorization or reservation drifted")
    ordinal = int(attempt["attempt_ordinal"])
    replacement = attempt.get("replacement_of")
    schedule_ordinal = replacement if type(replacement) is int else ordinal
    ledger_slots = ledger.get("schedule_slots")
    task_id, arm, repeat = slot.get("task_id"), slot.get("arm"), slot.get("repeat")
    trial_id = f"screen-{ordinal:02d}-{task_id}-{arm}"
    if (
        type(task_id) is not str
        or type(arm) is not str
        or type(repeat) is not int
        or not 1 <= schedule_ordinal <= len(tracked_schedule["slots"])
        or tracked_schedule["slots"][schedule_ordinal - 1] != slot
        or attempts[ordinal - 1] != attempt
        or type(ledger_slots) is not list
        or not 1 <= schedule_ordinal <= len(ledger_slots)
        or ledger_slots[schedule_ordinal - 1] != attempt.get("slot_id")
        or sealed.trial_id_digest != _digest(trial_id.encode("utf-8"))
    ):
        raise CoordinatorError("Screen trial identity drifted")
    return {
        "adapter": adapter,
        "arm": arm,
        "attempt": attempt,
        "authorization_packet": packet,
        "body": body,
        "evidence_root": sealed,
        "ledger": ledger,
        "manifest": manifest,
        "route": route,
        "slot": slot,
        "source_commit": source_commit,
        "source_digest": source_digest,
        "task_id": task_id,
        "trial_id": trial_id,
    }


def _screen_binding(state: Mapping[str, object]) -> EgressAttemptBindingV3:
    body = state["body"]
    packet = state["authorization_packet"]
    route = state["route"]
    attempt = state["attempt"]
    sealed = state["evidence_root"]
    ledger = state["ledger"]
    if any(
        type(item) is not dict
        for item in (body, packet, route, attempt, ledger)
    ) or type(sealed) is not TrialEvidenceRoot:
        raise CoordinatorError("Screen binding state is invalid")
    return EgressAttemptBindingV3(
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_id=str(packet["authorization_id"]),
        authorization_scope_digest=str(packet["authorization_scope_digest"]),
        single_use_nonce_digest=_digest(
            str(body["single_use_nonce"]).encode("utf-8")
        ),
        boundary_digest=str(attempt["permit_digest"]),
        auth_route_contract_digest=str(route["self_digest"]),
        authorization_phase="screen",
        trial_id_digest=sealed.trial_id_digest,
        call_index=sealed.call_index,
        schedule_digest=str(ledger["schedule_digest"]),
        ledger_attempt_ordinal=int(attempt["attempt_ordinal"]),
        evidence_root_digest=sealed.root_digest,
        reserved_generation_phase_ledger_digest=str(ledger["self_digest"]),
    )


def _screen_result(
    *,
    core: Mapping[str, object],
    report: Mapping[str, object],
    receipt: Mapping[str, object],
    core_path: Path,
    report_path: Path,
    receipt_path: Path,
) -> E4ScreenAttemptResult:
    return E4ScreenAttemptResult(
        experiment_generation=str(core["experiment_generation"]),
        authorization_id=str(core["authorization_id"]),
        authorization_phase=str(core["authorization_phase"]),
        manifest_digest=str(core["manifest_digest"]),
        source_commit=str(core["source_commit"]),
        stage_d_source_digest=str(core["stage_d_source_digest"]),
        schedule_digest=str(core["schedule_digest"]),
        decision_contract_digest=str(core["decision_contract_digest"]),
        slot_id=str(core["slot_id"]),
        task_id=str(core["task_id"]),
        arm=str(core["arm"]),
        repeat=int(core["repeat"]),
        call_index=int(core["call_index"]),
        ledger_attempt_ordinal=int(core["ledger_attempt_ordinal"]),
        replacement_of=core["replacement_of"],
        prompt_digest=str(core["prompt_digest"]),
        egress_receipt_digest=core["egress_receipt_digest"],
        reserved_ledger_digest=str(core["reserved_ledger_digest"]),
        committed_ledger_digest=str(report["committed_ledger_digest"]),
        episode_judgment=str(core["episode_judgment"]),
        eligible=bool(core["eligible"]),
        invocation_started=bool(core["invocation_started"]),
        model_call_count=int(core["model_call_count"]),
        failure_stage=core["failure_stage"],
        failure_code=core["failure_code"],
        failure_retryable=core["failure_retryable"],
        core_receipt_digest=str(report["core_receipt_digest"]),
        report_digest=str(receipt["report_digest"]),
        receipt_digest=str(receipt["self_digest"]),
        core_receipt_path=core_path,
        report_path=report_path,
        receipt_path=receipt_path,
    )


def _build_screen_report_and_receipt(
    *,
    root: Path,
    core: Mapping[str, object],
    core_path: Path,
    core_bytes: bytes,
    committed: Mapping[str, object],
    accept_identical: bool,
) -> E4ScreenAttemptResult:
    committed_digest = committed.get("self_digest")
    ordinal = int(core["ledger_attempt_ordinal"])
    attempts = committed.get("attempts")
    attempt = (
        attempts[ordinal - 1]
        if type(attempts) is list and 1 <= ordinal <= len(attempts)
        else None
    )
    core_digest = _digest(core_bytes)
    if core["invocation_started"] is False:
        committed_outcome = "infrastructure_failure"
    elif core["failure_domain"] == "provider":
        committed_outcome = "provider_failure"
    elif core["failure_domain"] == "infra":
        committed_outcome = "infrastructure_failure"
    elif core["failure_domain"] is not None:
        committed_outcome = "validation_failure"
    else:
        committed_outcome = "success"
    diagnostic_digest = _json_digest(
        {
            "attempt_ordinal": ordinal,
            "core_receipt_digest": core_digest,
            "episode_judgment": core["episode_judgment"],
            "failure_code": core["failure_code"],
            "failure_stage": core["failure_stage"],
            "outcome": committed_outcome,
        }
    )
    if (
        type(committed_digest) is not str
        or type(attempt) is not dict
        or attempt.get("state") != "committed"
        or attempt.get("attempt_ordinal") != ordinal
        or attempt.get("slot_id") != core["slot_id"]
        or attempt.get("invocation_started") != core["invocation_started"]
        or attempt.get("popen_attempted") != core["invocation_started"]
        or attempt.get("outcome") != committed_outcome
        or attempt.get("failure_stage") != core["failure_stage"]
        or attempt.get("diagnostic_digest") != diagnostic_digest
        or attempt.get("receipt_digest")
        != (core_digest if core["invocation_started"] else None)
        or attempt.get("proof_digest")
        != (core["pre_popen_proof_digest"] if not core["invocation_started"] else None)
    ):
        raise CoordinatorError("Screen committed ledger does not bind core")
    report: dict[str, object] = {
        "record_type": "stage_d_e4_screen_attempt_report_v1",
        "schema_version": 1,
        "core_receipt_digest": core_digest,
        "source_commit": core["source_commit"],
        "stage_d_source_digest": core["stage_d_source_digest"],
        "schedule_digest": core["schedule_digest"],
        "decision_contract_digest": core["decision_contract_digest"],
        "slot_id": core["slot_id"],
        "ledger_attempt_ordinal": ordinal,
        "replacement_of": core["replacement_of"],
        "call_index": core["call_index"],
        "prompt_digest": core["prompt_digest"],
        "egress_receipt_digest": core["egress_receipt_digest"],
        "committed_ledger_digest": committed_digest,
        "episode_judgment": core["episode_judgment"],
        "eligible": core["eligible"],
        "invocation_started": core["invocation_started"],
        "model_call_count": core["model_call_count"],
        "failure_stage": core["failure_stage"],
        "failure_code": core["failure_code"],
        "failure_retryable": core["failure_retryable"],
        "self_digest": "",
    }
    report["self_digest"] = _screen_self_digest(report)
    report_bytes = _canonical_json(report)
    report_path = root / "screen-attempt-report-v1.json"
    if accept_identical and report_path.exists():
        existing_report, existing_bytes = _read_e4_screen_json(
            report_path,
            fields=SCREEN_REPORT_FIELDS,
            record_type="stage_d_e4_screen_attempt_report_v1",
        )
        if existing_report != report or existing_bytes != report_bytes:
            raise CoordinatorError("existing Screen report conflicts")
    else:
        report_path, report_bytes = _persist_e4_screen_json(
            root,
            name="screen-attempt-report-v1.json",
            value=report,
            fields=SCREEN_REPORT_FIELDS,
            record_type="stage_d_e4_screen_attempt_report_v1",
        )
    receipt: dict[str, object] = {
        "record_type": "stage_d_e4_screen_attempt_receipt_v1",
        "schema_version": 1,
        "report_digest": report["self_digest"],
        "report_raw_sha256": _digest(report_bytes),
        "core_receipt_digest": core_digest,
        "egress_receipt_digest": core["egress_receipt_digest"],
        "pre_popen_proof_digest": core["pre_popen_proof_digest"],
        "committed_ledger_digest": committed_digest,
        "episode_judgment": core["episode_judgment"],
        "eligible": core["eligible"],
        "invocation_started": core["invocation_started"],
        "model_call_count": core["model_call_count"],
        "failure_stage": core["failure_stage"],
        "failure_code": core["failure_code"],
        "failure_retryable": core["failure_retryable"],
        "self_digest": "",
    }
    receipt["self_digest"] = _screen_self_digest(receipt)
    receipt_bytes = _canonical_json(receipt)
    receipt_path = root / "screen-attempt-receipt-v1.json"
    if accept_identical and receipt_path.exists():
        existing_receipt, existing_bytes = _read_e4_screen_json(
            receipt_path,
            fields=SCREEN_RECEIPT_FIELDS,
            record_type="stage_d_e4_screen_attempt_receipt_v1",
        )
        if existing_receipt != receipt or existing_bytes != receipt_bytes:
            raise CoordinatorError("existing Screen receipt conflicts")
    else:
        receipt_path, _receipt_bytes = _persist_e4_screen_json(
            root,
            name="screen-attempt-receipt-v1.json",
            value=receipt,
            fields=SCREEN_RECEIPT_FIELDS,
            record_type="stage_d_e4_screen_attempt_receipt_v1",
        )
    return _screen_result(
        core=core,
        report=report,
        receipt=receipt,
        core_path=core_path,
        report_path=report_path,
        receipt_path=receipt_path,
    )


def _screen_outcome(
    *, run: AgentRun, evaluation: "TrialEvaluation"
) -> tuple[str, str | None, str | None, bool | None]:
    if run.invocation_started is False:
        return (
            "infrastructure_failure",
            "pre-popen",
            run.failure_code or "process_launch_failed",
            run.failure_retryable if type(run.failure_retryable) is bool else False,
        )
    if run.failure_domain == "provider":
        outcome = "provider_failure"
    elif run.failure_domain == "infra":
        outcome = "infrastructure_failure"
    elif run.failure_domain is not None:
        outcome = "validation_failure"
    else:
        outcome = "success"
    if outcome == "success":
        return outcome, None, None, None
    return (
        outcome,
        run.failure_stage or "post-popen",
        run.failure_code or (
            "invalid_output"
            if outcome == "validation_failure"
            else "provider_failure"
            if outcome == "provider_failure"
            else "runtime_failure"
        ),
        run.failure_retryable if type(run.failure_retryable) is bool else False,
    )


def _snapshot_screen_agent_run(value: object) -> AgentRun:
    """Project one exact, bounded adapter fact set without behavior callbacks."""

    if type(value) is not AgentRun:
        raise CoordinatorError("Screen adapter result is invalid")
    run = value
    if (
        (run.return_code is not None and type(run.return_code) is not int)
        or type(run.timed_out) is not bool
        or type(run.stdout) is not bytes
        or len(run.stdout) > _SCREEN_ARTIFACT_LIMIT
        or type(run.stderr) is not bytes
        or len(run.stderr) > _SCREEN_ARTIFACT_LIMIT
        or type(run.wall_ms) is not int
        or run.wall_ms < 0
        or (run.token_usage is not None and type(run.token_usage) is not int)
        or (type(run.token_usage) is int and run.token_usage < 0)
        or any(
            item is not None and type(item) is not str
            for item in (
                run.failure_domain,
                run.failure_stage,
                run.failure_code,
                run.failure_summary_digest,
            )
        )
        or (
            run.failure_summary_digest is not None
            and re.fullmatch(r"sha256:[0-9a-f]{64}", run.failure_summary_digest)
            is None
        )
        or (
            run.failure_retryable is not None
            and type(run.failure_retryable) is not bool
        )
        or type(run.invocation_started) is not bool
        or type(run.stderr_overflow) is not bool
        or run.egress_receipt is not None
        or (
            run.egress_receipt_path is not None
            and type(run.egress_receipt_path) is not type(Path())
        )
    ):
        raise CoordinatorError("Screen adapter result fields are invalid")
    if run.invocation_started is False:
        valid = (
            run.return_code is None
            and run.timed_out is False
            and run.stdout == b""
            and run.wall_ms == 0
            and run.token_usage is None
            and run.failure_domain == "infra"
            and run.failure_stage == "pre-popen"
            and type(run.failure_code) is str
            and type(run.failure_summary_digest) is str
            and type(run.failure_retryable) is bool
            and run.stderr_overflow is False
        )
    elif run.failure_domain is None:
        valid = (
            run.return_code == 0
            and run.timed_out is False
            and run.failure_stage is None
            and run.failure_code is None
            and run.failure_summary_digest is None
            and run.failure_retryable is None
            and run.stderr_overflow is False
            and type(run.egress_receipt_path) is type(Path())
        )
    else:
        valid = (
            run.failure_domain in {"candidate", "provider", "infra"}
            and type(run.failure_stage) is str
            and type(run.failure_code) is str
            and type(run.failure_summary_digest) is str
            and type(run.failure_retryable) is bool
            and type(run.egress_receipt_path) is type(Path())
            and (
                (run.timed_out and run.return_code is None)
                or (
                    not run.timed_out
                    and (
                        run.return_code is None
                        or type(run.return_code) is int
                    )
                )
            )
        )
    if not valid:
        raise CoordinatorError("Screen adapter result semantics are invalid")
    return AgentRun(
        return_code=run.return_code,
        timed_out=run.timed_out,
        stdout=run.stdout,
        stderr=run.stderr,
        wall_ms=run.wall_ms,
        token_usage=run.token_usage,
        failure_domain=run.failure_domain,
        failure_stage=run.failure_stage,
        failure_code=run.failure_code,
        failure_summary_digest=run.failure_summary_digest,
        failure_retryable=run.failure_retryable,
        egress_receipt=None,
        invocation_started=run.invocation_started,
        stderr_overflow=run.stderr_overflow,
        egress_receipt_path=run.egress_receipt_path,
    )


def run_e4_screen_attempt_candidate_v1(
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
) -> E4ScreenAttemptResult:
    """Execute and commit exactly one already-reserved Screen attempt."""

    state = _screen_preflight(
        adapter=adapter,
        phase_permit=phase_permit,
        authorization_packet=authorization_packet,
        validation_context=validation_context,
        verification_time_utc=verification_time_utc,
        lock_root=lock_root,
        ledger_root=ledger_root,
        evidence_root=evidence_root,
        source_root=source_root,
    )
    sealed = state["evidence_root"]
    slot = state["slot"]
    attempt = state["attempt"]
    packet = state["authorization_packet"]
    manifest = state["manifest"]
    route = state["route"]
    if (
        type(sealed) is not TrialEvidenceRoot
        or type(slot) is not dict
        or type(attempt) is not dict
        or type(packet) is not dict
        or type(manifest) is not dict
        or type(route) is not dict
    ):
        raise CoordinatorError("Screen candidate state is invalid")
    binding = _screen_binding(state)
    from .g10_wiring import (
        evaluate_e4_screen_trial_from_source,
        project_e4_screen_trial_from_source,
    )

    projection = project_e4_screen_trial_from_source(
        source_root=source_root,
        source_commit=str(state["source_commit"]),
        task_id=str(state["task_id"]),
        arm=str(state["arm"]),
    )
    workspace = sealed.root / "workspace"
    root_fd = -1
    try:
        root_fd, identity = open_safe_directory(sealed.root)
        if identity != (sealed.root_dev, sealed.root_ino):
            raise OSError
        os.mkdir("workspace", 0o700, dir_fd=root_fd)
        os.fsync(root_fd)
    except OSError:
        raise CoordinatorError("Screen workspace creation failed") from None
    finally:
        if root_fd >= 0:
            os.close(root_fd)
    request = AgentRequest(
        trial_id=str(state["trial_id"]),
        workspace=workspace,
        prompt=projection.candidate_payload_bytes,
        timeout_seconds=900,
        environment={},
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
        detail = str(error).encode("utf-8")
        run = AgentRun(
            None,
            False,
            b"",
            detail,
            0,
            None,
            "infra",
            "pre-popen",
            "sandbox_setup_failed",
            _digest(detail),
            True,
            invocation_started=False,
        )
    run = _snapshot_screen_agent_run(run)
    evaluation = evaluate_e4_screen_trial_from_source(
        source_root=source_root,
        source_commit=str(state["source_commit"]),
        task_id=str(state["task_id"]),
        arm=str(state["arm"]),
        request=request,
        result=run,
        trial_root=sealed.root,
    )
    if type(evaluation) is not TrialEvaluation:
        raise CoordinatorError("Screen evaluation result is invalid")
    egress_digest: str | None = None
    pre_popen_proof: str | None = None
    if run.invocation_started:
        expected_path = sealed.root / "egress" / "guard-receipt-v3.json"
        if run.egress_receipt_path != expected_path:
            raise CoordinatorError("Screen egress receipt is unavailable")
        try:
            egress_bytes = read_trial_evidence_file(
                sealed, "egress/guard-receipt-v3.json"
            )
            egress = json.loads(egress_bytes)
            policy = dormant_e4_egress_guard_record(
                auth_route_contract=route
            )
            limits = policy["host_socket"]
            validate_e4_egress_receipt_v3(
                value=egress,
                expected_binding=binding,
                expected_policy_digest=str(policy["self_digest"]),
                expected_limits={
                    field: limits[field] for field in RECEIPT_LIMIT_FIELDS
                },
                artifact_bytes=egress_bytes,
            )
            egress_digest = _digest(egress_bytes)
        except (
            OSError,
            json.JSONDecodeError,
            EgressReceiptError,
            TrialEvidenceError,
            KeyError,
        ):
            raise CoordinatorError("Screen egress receipt is invalid") from None
    else:
        expected_path = sealed.root / "egress" / "guard-receipt-v3.json"
        if run.egress_receipt_path not in {None, expected_path}:
            raise CoordinatorError("Screen pre-Popen receipt path drifted")
        pre_popen_proof = (
            run.failure_summary_digest
            if type(run.failure_summary_digest) is str
            and re.fullmatch(r"sha256:[0-9a-f]{64}", run.failure_summary_digest)
            else _digest(run.stderr or b"screen-pre-popen-failure")
        )
    outcome, failure_stage, failure_code, failure_retryable = _screen_outcome(
        run=run, evaluation=evaluation
    )
    stdout_path = _persist_e4_screen_bytes(
        sealed.root, name="candidate-stdout.bin", payload=run.stdout
    )
    stderr_path = _persist_e4_screen_bytes(
        sealed.root, name="candidate-stderr.bin", payload=run.stderr
    )
    if (
        _read_e4_screen_bytes(sealed.root, name=stdout_path.name) != run.stdout
        or _read_e4_screen_bytes(sealed.root, name=stderr_path.name) != run.stderr
    ):
        raise CoordinatorError("Screen raw output reread drifted")
    core: dict[str, object] = {
        "record_type": "stage_d_e4_screen_attempt_core_receipt_v1",
        "schema_version": 1,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_id": packet["authorization_id"],
        "authorization_phase": "screen",
        "manifest_digest": manifest["self_digest"],
        "source_commit": state["source_commit"],
        "stage_d_source_digest": state["source_digest"],
        "schedule_digest": packet["schedule_digest"],
        "decision_contract_digest": slot["decision_contract"]["self_digest"],
        "slot_id": attempt["slot_id"],
        "task_id": state["task_id"],
        "arm": state["arm"],
        "repeat": slot["repeat"],
        "call_index": sealed.call_index,
        "ledger_attempt_ordinal": attempt["attempt_ordinal"],
        "replacement_of": attempt["replacement_of"],
        "trial_id": state["trial_id"],
        "request_digest": _json_digest(
            {
                "trial_id": request.trial_id,
                "prompt_digest": _digest(request.prompt),
                "timeout_seconds": request.timeout_seconds,
                "binding": dataclasses.asdict(binding),
            }
        ),
        "prompt_digest": _digest(request.prompt),
        "invocation_started": run.invocation_started,
        "model_call_count": 1 if run.invocation_started else 0,
        "return_code": run.return_code,
        "timed_out": run.timed_out,
        "failure_domain": run.failure_domain,
        "stdout_raw_sha256": _digest(run.stdout),
        "stderr_raw_sha256": _digest(run.stderr),
        "egress_receipt_digest": egress_digest,
        "pre_popen_proof_digest": pre_popen_proof,
        "episode_judgment": evaluation.episode_judgment,
        "eligible": evaluation.eligible,
        "failure_stage": failure_stage,
        "failure_code": failure_code,
        "failure_retryable": failure_retryable,
        "reserved_ledger_digest": binding.reserved_generation_phase_ledger_digest,
        "self_digest": "",
    }
    core["self_digest"] = _screen_self_digest(core)
    core_path, core_bytes = _persist_e4_screen_json(
        sealed.root,
        name="screen-attempt-core-receipt-v1.json",
        value=core,
        fields=SCREEN_CORE_FIELDS,
        record_type="stage_d_e4_screen_attempt_core_receipt_v1",
    )
    core_digest = _digest(core_bytes)
    committed = commit_attempt(
        root=ledger_root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase="screen",
        attempt_ordinal=int(attempt["attempt_ordinal"]),
        outcome=outcome,
        invocation_started=run.invocation_started,
        popen_attempted=run.invocation_started,
        failure_stage=failure_stage,
        proof_digest=pre_popen_proof,
        receipt_digest=core_digest if run.invocation_started else None,
        diagnostic_digest=_json_digest(
            {
                "attempt_ordinal": attempt["attempt_ordinal"],
                "core_receipt_digest": core_digest,
                "episode_judgment": evaluation.episode_judgment,
                "failure_code": failure_code,
                "failure_stage": failure_stage,
                "outcome": outcome,
            }
        ),
    )
    return _build_screen_report_and_receipt(
        root=sealed.root,
        core=core,
        core_path=core_path,
        core_bytes=core_bytes,
        committed=committed,
        accept_identical=False,
    )


def recover_e4_screen_attempt_evidence_v1(
    *,
    ledger_root: Path,
    evidence_root: TrialEvidenceRoot,
    source_root: Path,
) -> E4ScreenAttemptResult:
    """Rebuild only missing final records for one committed Screen attempt."""

    if (
        type(ledger_root) is not type(Path())
        or type(evidence_root) is not TrialEvidenceRoot
        or type(source_root) is not type(Path())
    ):
        raise CoordinatorError("Screen recovery input is invalid")
    sealed = seal_trial_evidence_root(evidence_root.root)
    if sealed != evidence_root:
        raise CoordinatorError("Screen recovery evidence root drifted")
    core_path = sealed.root / "screen-attempt-core-receipt-v1.json"
    core, core_bytes = _read_e4_screen_json(
        core_path,
        fields=SCREEN_CORE_FIELDS,
        record_type="stage_d_e4_screen_attempt_core_receipt_v1",
    )
    if (
        core["source_commit"] != _source_commit(source_root)
        or core["stage_d_source_digest"] != stage_d_source_digest(source_root)
        or core["call_index"] != sealed.call_index
        or _digest(str(core["trial_id"]).encode("utf-8"))
        != sealed.trial_id_digest
    ):
        raise CoordinatorError("Screen recovery source drifted")
    if core["stdout_raw_sha256"] != _digest(
        _read_e4_screen_bytes(sealed.root, name="candidate-stdout.bin")
    ):
        raise CoordinatorError("Screen recovery stdout drifted")
    if core["stderr_raw_sha256"] != _digest(
        _read_e4_screen_bytes(sealed.root, name="candidate-stderr.bin")
    ):
        raise CoordinatorError("Screen recovery stderr drifted")
    if core["invocation_started"] is True:
        try:
            egress_bytes = read_trial_evidence_file(
                sealed, "egress/guard-receipt-v3.json"
            )
        except TrialEvidenceError:
            raise CoordinatorError("Screen recovery egress receipt is unavailable") from None
        if core["egress_receipt_digest"] != _digest(egress_bytes):
            raise CoordinatorError("Screen recovery egress receipt drifted")
    committed = load_execution_ledger(
        root=ledger_root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase="screen",
    )
    return _build_screen_report_and_receipt(
        root=sealed.root,
        core=core,
        core_path=core_path,
        core_bytes=core_bytes,
        committed=committed,
        accept_identical=True,
    )


@dataclass(frozen=True, slots=True)
class TrialEvaluation:
    """Host/Oracle-derived outcome; never inferred from process exit alone."""

    task_outcome: str
    control_outcome: str
    episode_judgment: str
    eligible: bool
    workspace_snapshot: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if any(
            not isinstance(value, str) or not value
            for value in (
                self.task_outcome,
                self.control_outcome,
                self.episode_judgment,
            )
        ):
            raise CoordinatorError("TrialEvaluation statuses must be non-empty text")
        if self.episode_judgment not in {"pass", "fail", "inconclusive"}:
            raise CoordinatorError("TrialEvaluation episode_judgment is invalid")
        if type(self.eligible) is not bool:
            raise CoordinatorError("TrialEvaluation eligible must be boolean")
        if self.workspace_snapshot is None:
            return
        if not isinstance(self.workspace_snapshot, Mapping):
            raise CoordinatorError("workspace_snapshot must be a mapping")
        required = {
            "snapshot_digest",
            "disposition",
            "entry_count",
            "total_bytes",
        }
        if not required.issubset(self.workspace_snapshot):
            raise CoordinatorError("workspace_snapshot metadata is incomplete")
        digest = self.workspace_snapshot["snapshot_digest"]
        if (
            not isinstance(digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is None
        ):
            raise CoordinatorError("workspace_snapshot digest is invalid")
        if self.workspace_snapshot["disposition"] not in {
            "complete",
            "missing",
            "unsafe",
            "truncated",
        }:
            raise CoordinatorError("workspace_snapshot disposition is invalid")
        for key in ("entry_count", "total_bytes"):
            value = self.workspace_snapshot[key]
            if type(value) is not int or value < 0:
                raise CoordinatorError(f"workspace_snapshot {key} is invalid")


class _Adapter(Protocol):
    def run(self, request: AgentRequest) -> AgentRun: ...


_ProjectionFactory = Callable[[TrialSpec, Path], bytes]
_EvaluationFactory = Callable[[TrialSpec, AgentRequest, AgentRun, Path], TrialEvaluation]


def _validate_manifest(manifest: Mapping[str, object]) -> None:
    if manifest.get("suite_generation") != "ghb-calibration-v2-g10":
        raise CoordinatorError("coordinator requires g10")
    if manifest.get("trial_cap") != 120:
        raise CoordinatorError("coordinator requires trial_cap=120")


def _validate_transport_canary_report(
    report: object,
    *,
    manifest: Mapping[str, object],
    permit: LiveRunPermit,
) -> None:
    """Require one passed, route- and permit-bound canary before live Screen."""

    if isinstance(report, (str, Path)):
        try:
            report = load_transport_canary_receipt(Path(report))
        except (OSError, TypeError, ValueError) as error:
            raise CoordinatorError("persisted transport canary receipt is invalid") from error
    if type(report) is not TransportCanaryResult or not is_issued_transport_canary_receipt(report):
        raise CoordinatorError("live Screen requires a runner-issued transport canary receipt")
    assert isinstance(report, TransportCanaryResult)
    if (
        report.authorization_phase != "canary"
        or report.passed is not True
        or report.model_call_count != 1
        or report.return_code != 0
        or report.failure_stage is not None
        or report.failure_code is not None
        or report.failure_summary_digest is not None
    ):
        raise CoordinatorError("transport canary did not pass")
    if report.experiment_generation != manifest.get("experiment_generation"):
        raise CoordinatorError("transport canary generation drifted")
    if report.experiment_generation != permit.boundary.get("experiment_generation"):
        raise CoordinatorError("transport canary permit generation drifted")
    if report.report_digest != permit.boundary.get("predecessor_receipt_digest"):
        raise CoordinatorError("transport canary receipt is not bound to this Screen authorization")
    if report.model != manifest.get("model") or report.model != permit.boundary.get("model"):
        raise CoordinatorError("transport canary model route drifted")
    if report.reasoning_effort != manifest.get("reasoning_effort") or report.reasoning_effort != permit.boundary.get("reasoning_effort"):
        raise CoordinatorError("transport canary reasoning route drifted")
    if report.manifest_digest != permit.manifest_digest or report.manifest_digest != _json_digest(dict(manifest)):
        raise CoordinatorError("transport canary manifest binding drifted")
    # Canary and Screen are deliberately different phase-scoped permits.  The
    # Screen packet binds the exact Canary receipt digest; it must not require
    # the Canary's boundary digest to equal the new Screen permit boundary.
    if not isinstance(report.boundary_digest, str):
        raise CoordinatorError("transport canary boundary binding is missing")
    for field in ("output_digest", "report_digest", "manifest_digest", "boundary_digest"):
        value = getattr(report, field)
        if not isinstance(value, str) or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None:
            raise CoordinatorError(f"transport canary {field} is invalid")
    consume_transport_canary_receipt(report)


def _request(
    trial: TrialSpec,
    workspace: Path,
    prompt: bytes,
) -> AgentRequest:
    if not isinstance(prompt, bytes) or not prompt:
        raise CoordinatorError("Trial Projection must return non-empty bytes")
    return AgentRequest(
        trial_id=trial.trial_id,
        workspace=workspace,
        prompt=prompt,
        timeout_seconds=900,
        environment={},
    )


def _run_trial(
    trial: TrialSpec,
    adapter: _Adapter,
    trial_root: Path,
    prompt: bytes,
    evaluation_factory: _EvaluationFactory | None,
) -> dict[str, object]:
    if evaluation_factory is None:
        raise CoordinatorError(
            "an independent Host/Oracle evaluation is required; exit-code inference is disabled"
        )
    trial_root.mkdir(parents=True, exist_ok=False)
    workspace = trial_root / "workspace"
    workspace.mkdir()
    request = _request(trial, workspace, prompt)
    result = adapter.run(request)
    evaluation = evaluation_factory(trial, request, result, trial_root)
    if not isinstance(evaluation, TrialEvaluation):
        raise CoordinatorError("evaluation_factory must return TrialEvaluation")
    snapshot = evaluation.workspace_snapshot
    return {
        "trial_id": trial.trial_id,
        "task_id": trial.task_id,
        "arm": trial.arm,
        "repeat": trial.repeat,
        "channel": trial.channel,
        "is_formal": trial.is_formal,
        "schedule_digest": trial.schedule_digest,
        "candidate_input_digest": _digest(request.prompt),
        "return_code": result.return_code,
        "timed_out": result.timed_out,
        "stdout_digest": _digest(result.stdout),
        "stderr_digest": _digest(result.stderr),
        "wall_ms": result.wall_ms,
        "token_usage": result.token_usage,
        "token_status": "measured" if result.token_usage is not None else "unavailable",
        "failure_domain": result.failure_domain,
        "failure_stage": getattr(result, "failure_stage", None),
        "failure_code": getattr(result, "failure_code", None),
        "failure_summary_digest": getattr(result, "failure_summary_digest", None),
        "failure_retryable": getattr(result, "failure_retryable", None),
        "workspace_snapshot_digest": (
            snapshot["snapshot_digest"] if snapshot is not None else None
        ),
        "workspace_snapshot_disposition": (
            snapshot["disposition"] if snapshot is not None else "unavailable"
        ),
        "workspace_snapshot_entry_count": (
            snapshot["entry_count"] if snapshot is not None else None
        ),
        "workspace_snapshot_total_bytes": (
            snapshot["total_bytes"] if snapshot is not None else None
        ),
        "task_outcome": evaluation.task_outcome,
        "control_outcome": evaluation.control_outcome,
        "episode_judgment": evaluation.episode_judgment,
        "eligible": evaluation.eligible,
        "outcome": evaluation.episode_judgment,
    }


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _json_digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return _digest(payload)


def _prepare_prompts(
    schedule: tuple[TrialSpec, ...],
    projection_factory: _ProjectionFactory | None,
) -> dict[str, bytes]:
    if projection_factory is None:
        raise CoordinatorError(
            "a label-free Trial Projection is required; placeholder input is disabled"
        )
    prompts: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory(prefix="ghb-stage-d-projection-") as raw:
        staging = Path(raw)
        for trial in schedule:
            prompt = projection_factory(trial, staging)
            if not isinstance(prompt, bytes) or not prompt:
                raise CoordinatorError("Trial Projection must return non-empty bytes")
            if trial.trial_id in prompts:
                raise CoordinatorError("duplicate Trial Projection identity")
            prompts[trial.trial_id] = bytes(prompt)
    if len(prompts) != len(schedule):
        raise CoordinatorError("Trial Projection schedule is incomplete")
    return prompts


def _adapter_boundary(
    adapter: _Adapter,
    live_permit: LiveRunPermit | None,
    manifest: Mapping[str, object] | None = None,
    source_root: Path | None = None,
) -> Mapping[str, object] | None:
    if type(adapter) is CommandAdapter:
        raise CoordinatorError(
            "real CommandAdapter requires run_authorized_screen/formal"
        )
    if type(adapter) is AuthorizedCommandAdapter:
        if type(live_permit) is not LiveRunPermit or adapter.permit is not live_permit:
            raise CoordinatorError("authorized adapter permit is missing or stale")
        try:
            live_permit._validate()
        except Exception as error:
            raise CoordinatorError("live permit integrity drifted") from error
        if source_root is None:
            raise CoordinatorError("authorized adapter requires Stage-D source root")
        if manifest is not None:
            try:
                validate_historical_e3_manifest_v1(manifest)
            except (ManifestError, TypeError, AttributeError) as error:
                raise CoordinatorError("authorized adapter requires a complete active manifest") from error
        try:
            assert_benchmark_tree_unchanged(source_root, live_permit.source_commit)
            current_stage_digest = stage_d_source_digest(source_root)
        except (FrozenInputError, OSError) as error:
            raise CoordinatorError(str(error)) from error
        if current_stage_digest != live_permit.stage_d_source_digest:
            raise CoordinatorError("Stage-D source closure drifted after authorization")
        if manifest is not None and live_permit.manifest_digest != _json_digest(dict(manifest)):
            raise CoordinatorError("live permit is bound to another manifest")
        return {
            "boundary_digest": live_permit.boundary_digest,
            "authorization_id": live_permit.boundary["authorization_id"],
            "source_commit": live_permit.source_commit,
            "stage_d_source_digest": live_permit.stage_d_source_digest,
        }
    if live_permit is not None:
        raise CoordinatorError("live permit must use AuthorizedCommandAdapter")
    if type(adapter) is not ZeroModelFakeAdapter:
        raise CoordinatorError(
            "unbound adapter must be an explicit ZeroModelFakeAdapter"
        )
    return None


def _validate_screen_binding(
    *,
    output_root: Path,
    manifest: Mapping[str, object],
    expected_schedule: tuple[TrialSpec, ...],
    binding: Mapping[str, object] | None,
) -> None:
    report_path = output_root / "screen" / "report.json"
    ledger_path = output_root / "screen" / "ledger.jsonl"
    try:
        screen = json.loads(report_path.read_text(encoding="utf-8"))
        lines = ledger_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise CoordinatorError("Formal cannot read an immutable Screen bundle") from error
    expected_digest = expected_schedule[0].schedule_digest
    if screen.get("screen_passed") is not True:
        raise CoordinatorError("Formal is blocked by a failed Screen")
    if screen.get("suite_generation") != manifest.get("suite_generation"):
        raise CoordinatorError("Screen generation drifted")
    if screen.get("manifest_digest") != _json_digest(dict(manifest)):
        raise CoordinatorError("Screen manifest binding drifted")
    if screen.get("schedule_digest") != expected_digest:
        raise CoordinatorError("Screen schedule binding drifted")
    if screen.get("trial_count") != len(expected_schedule) or len(lines) != len(expected_schedule):
        raise CoordinatorError("Screen ledger is incomplete")
    if screen.get("records_digest") != _digest(ledger_path.read_bytes()):
        raise CoordinatorError("Screen ledger digest drifted")
    report_digest = screen.get("report_digest")
    if not isinstance(report_digest, str) or report_digest != _json_digest(
        {key: value for key, value in screen.items() if key != "report_digest"}
    ):
        raise CoordinatorError("Screen report digest drifted")
    expected_ids = {trial.trial_id for trial in expected_schedule}
    seen_ids: set[str] = set()
    record_values: list[Mapping[str, object]] = []
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise CoordinatorError("Screen ledger contains invalid JSON") from error
        if not isinstance(record, Mapping):
            raise CoordinatorError("Screen ledger record is not an object")
        trial_id = record.get("trial_id")
        if not isinstance(trial_id, str) or trial_id not in expected_ids or trial_id in seen_ids:
            raise CoordinatorError("Screen ledger Trial identity is invalid")
        if record.get("schedule_digest") != expected_digest:
            raise CoordinatorError("Screen ledger schedule binding drifted")
        seen_ids.add(trial_id)
        record_values.append(record)
    if seen_ids != expected_ids:
        raise CoordinatorError("Screen ledger Trial set is incomplete")
    if screen.get("passed_count") != sum(
        record.get("outcome") == "pass" for record in record_values
    ):
        raise CoordinatorError("Screen report passed_count drifted")
    if screen.get("screen_passed") is not all(
        record.get("outcome") == "pass" for record in record_values
    ):
        raise CoordinatorError("Screen report status is not derived from its ledger")
    expected_boundary = binding.get("boundary_digest") if binding else None
    if binding and binding.get("authorization_phase") == "formal":
        if screen.get("report_digest") != binding.get("predecessor_receipt_digest"):
            raise CoordinatorError("Formal authorization is not bound to this Screen report")
    elif screen.get("boundary_digest") != expected_boundary:
        raise CoordinatorError("Screen live-boundary binding drifted")
    expected_authorization = binding.get("authorization_id") if binding else None
    if binding and binding.get("authorization_phase") != "formal" and screen.get("authorization_id") != expected_authorization:
        raise CoordinatorError("Screen authorization binding drifted")
    expected_source = binding.get("source_commit") if binding else None
    if screen.get("source_commit") != expected_source:
        raise CoordinatorError("Screen source binding drifted")
    expected_stage_source = binding.get("stage_d_source_digest") if binding else None
    if screen.get("stage_d_source_digest") != expected_stage_source:
        raise CoordinatorError("Screen Stage-D source binding drifted")


def _run_schedule(
    *,
    schedule: tuple[TrialSpec, ...],
    adapter: _Adapter,
    output_root: Path,
    channel: str,
    projection_factory: _ProjectionFactory | None,
    evaluation_factory: _EvaluationFactory | None,
    manifest: Mapping[str, object],
    live_permit: LiveRunPermit | None,
    source_root: Path | None,
) -> dict[str, object]:
    if evaluation_factory is None:
        raise CoordinatorError(
            "an independent Host/Oracle evaluation is required; exit-code inference is disabled"
        )
    binding = _adapter_boundary(adapter, live_permit, manifest, source_root)
    prompts = _prepare_prompts(schedule, projection_factory)
    channel_root = output_root / channel
    channel_root.mkdir(parents=True, exist_ok=False)
    ledger = channel_root / "ledger.jsonl"
    records: list[dict[str, object]] = []
    with ledger.open("x", encoding="utf-8") as stream:
        for index, trial in enumerate(schedule):
            # Re-check the live source closure immediately before every model
            # invocation.  A permit is not a blanket exemption for a later
            # worktree mutation between trials.
            binding = _adapter_boundary(adapter, live_permit, manifest, source_root)
            record = _run_trial(
                trial,
                adapter,
                channel_root / f"trial-{index:03d}",
                prompts[trial.trial_id],
                evaluation_factory,
            )
            append_record(stream, record)
            records.append(record)
    passed = all(record["outcome"] == "pass" for record in records)
    report = {
        "suite_generation": "ghb-calibration-v2-g10",
        "channel": channel,
        "trial_count": len(records),
        "passed_count": sum(record["outcome"] == "pass" for record in records),
        "screen_passed": passed if channel == "screen" else None,
        "formal_passed": passed if channel == "formal" else None,
        "manifest_digest": _json_digest(dict(manifest)),
        "boundary_digest": binding["boundary_digest"] if binding else None,
        "authorization_id": binding["authorization_id"] if binding else None,
        "source_commit": binding["source_commit"] if binding else None,
        "stage_d_source_digest": (
            binding["stage_d_source_digest"] if binding else None
        ),
        "schedule_digest": schedule[0].schedule_digest if schedule else None,
        "records_digest": _digest(ledger.read_bytes()),
    }
    report["report_digest"] = _json_digest(report)
    write_report(channel_root / "report.json", report)
    return report


def run_historical_e3_screen_locked_v1(
    *,
    manifest: Mapping[str, object],
    adapter: _Adapter,
    output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
    live_permit: LiveRunPermit | None = None,
    source_root: Path | None = None,
    transport_canary_report: object = None,
) -> Mapping[str, object]:
    if (
        type(manifest.get("experiment_generation")) is not str
        or manifest.get("experiment_generation") != E3_SOL_HIGH_GENERATION
    ):
        raise CoordinatorError("historical Screen requires exact e3 generation")
    if type(adapter) is AuthorizedCommandAdapter:
        generation = (
            live_permit.boundary.get("experiment_generation")
            if type(live_permit) is LiveRunPermit
            else None
        )
        assert_generation_execution_allowed(generation)  # type: ignore[arg-type]
    _validate_manifest(manifest)
    if type(adapter) is AuthorizedCommandAdapter:
        if type(live_permit) is not LiveRunPermit:
            raise CoordinatorError("authorized Screen requires a sealed permit")
        _validate_transport_canary_report(
            transport_canary_report, manifest=manifest, permit=live_permit
        )
        adapter._begin_live_execution(phase="screen", source_root=source_root or Path.cwd())
    _adapter_boundary(adapter, live_permit, manifest, source_root)
    return _run_schedule(
        schedule=build_screen_schedule(generation=str(manifest["suite_generation"]), tasks=DEFAULT_TASKS, arms=DEFAULT_ARMS),
        adapter=adapter,
        output_root=output_root,
        channel="screen",
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
        manifest=manifest,
        live_permit=live_permit,
        source_root=source_root,
    )


def run_formal(
    *,
    manifest: Mapping[str, object],
    adapter: _Adapter,
    output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
    live_permit: LiveRunPermit | None = None,
    source_root: Path | None = None,
    screen_review_digest: str | None = None,
) -> Mapping[str, object]:
    raise CoordinatorError(FORMAL_EXECUTION_DENIAL)


def run_authorized_screen(
    *,
    manifest: Mapping[str, object],
    review: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    frozen: FrozenInputs,
    source_root: Path,
    adapter_argv: tuple[str, ...],
    output_root: Path,
    projection_factory: _ProjectionFactory,
    evaluation_factory: _EvaluationFactory,
    transport_canary_report: object = None,
    allowed_environment: frozenset[str] = frozenset(),
    max_stdout_bytes: int = 1_048_576,
    max_stderr_bytes: int = 1_048_576,
    runtime_commit: str | None = None,
    runtime_artifacts: Mapping[str, object] | None = None,
) -> Mapping[str, object]:
    assert_generation_execution_allowed(callback_free_generation(authorization_packet))  # type: ignore[arg-type]
    if allowed_environment:
        raise CoordinatorError(
            "live Stage-D environment allowlist is fixed empty and cannot be expanded"
        )
    permit = authorize_live_run(
        manifest=manifest,
        authorization_packet=authorization_packet,
        review=review,
        frozen=frozen,
        source_root=source_root,
        adapter_argv=adapter_argv,
        runtime_commit=runtime_commit,
        runtime_artifacts=runtime_artifacts,
    )
    adapter = AuthorizedCommandAdapter(
        CommandAdapter(
            adapter_argv,
            allowed_environment=allowed_environment,
            max_stdout_bytes=max_stdout_bytes,
            max_stderr_bytes=max_stderr_bytes,
            sandboxed=True,
        ),
        permit,
    )
    return run_historical_e3_screen_locked_v1(
        manifest=manifest,
        adapter=adapter,
        output_root=output_root,
        projection_factory=projection_factory,
        evaluation_factory=evaluation_factory,
        live_permit=permit,
        source_root=source_root,
        transport_canary_report=transport_canary_report,
    )


def run_authorized_formal(
    *,
    manifest: Mapping[str, object],
    review: Mapping[str, object],
    authorization_packet: Mapping[str, object] | None,
    frozen: FrozenInputs,
    source_root: Path,
    adapter_argv: tuple[str, ...],
    output_root: Path,
    projection_factory: _ProjectionFactory,
    evaluation_factory: _EvaluationFactory,
    allowed_environment: frozenset[str] = frozenset(),
    max_stdout_bytes: int = 1_048_576,
    max_stderr_bytes: int = 1_048_576,
    runtime_commit: str | None = None,
    runtime_artifacts: Mapping[str, object] | None = None,
    screen_review_digest: str | None = None,
) -> Mapping[str, object]:
    raise CoordinatorError(FORMAL_EXECUTION_DENIAL)


# Current public selector remains historical until Task9.
run_screen = run_historical_e3_screen_locked_v1


__all__ = [
    "CoordinatorError",
    "TrialEvaluation",
    "run_authorized_screen",
    "run_e4_downstream_candidate_v3",
    "reserve_e4_first_attempt",
    "run_historical_e3_screen_locked_v1",
    "run_screen",
]
