"""Zero-model-testable Stage D Screen/Formal coordinator."""

from __future__ import annotations

import json
import hashlib
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime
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
    RECEIPT_LIMIT_FIELDS,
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
    TrialEvidenceError,
    allocate_trial_evidence_root,
    read_trial_evidence_file,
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
