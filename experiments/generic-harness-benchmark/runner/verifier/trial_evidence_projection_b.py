"""B-owned projections for Trial outcome, trajectory and lifecycle evidence."""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field

from calibration import crosswalk_v2, evidence, host_broker, rpc, sandbox
from shared.canonical import digest_value


class TrialEvidenceProjectionError(ValueError):
    """A Trial-evidence projection or native rejection is invalid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True, init=False)
class RawTrialEvidenceProjection:
    """Opaque context-bound receipt for one raw evidence projection."""

    context_nonce: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise TrialEvidenceProjectionError(
            "trial_evidence_projection_invalid",
            "raw Trial-evidence projections are privately issued",
        )


@dataclass(frozen=True, slots=True, init=False)
class TrialEvidenceNativeRejection:
    """Opaque B-owned result derived from a rejected one-delta projection."""

    actual_rejection_code: str
    delta_count: int
    baseline_projection_digest: str
    mutated_projection_digest: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise TrialEvidenceProjectionError(
            "trial_evidence_projection_invalid",
            "Trial-evidence rejections are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _ProjectionState:
    receipt: RawTrialEvidenceProjection = field(repr=False)
    context_nonce: str
    source_kind: str
    source_objects: tuple[object, ...] = field(repr=False)
    source_seal: str
    projection_value: Mapping[str, object] = field(repr=False)
    parent_token: str | None
    issuance_seal: str


@dataclass(frozen=True, slots=True)
class _RejectionState:
    rejection: TrialEvidenceNativeRejection = field(repr=False)
    payload_seal: str


_PROJECTIONS: dict[str, _ProjectionState] = {}
_ISSUED: dict[int, str] = {}
_REJECTIONS: dict[int, _RejectionState] = {}
_EMPTY_DIGEST = (
    "sha256:e3b0c44298fc1c149afbf4c8996fb924"
    "27ae41e4649b934ca495991b7852b855"
)


def _fail(code: str, message: str) -> None:
    raise TrialEvidenceProjectionError(code, message)


def _clone(value: Mapping[str, object]) -> dict[str, object]:
    return json.loads(rpc.canonical_json_bytes(value))


def _identity_value(identity: host_broker.CaseIdentity) -> dict[str, str]:
    if not isinstance(identity, host_broker.CaseIdentity):
        _fail(
            "trial_evidence_projection_invalid",
            "Case identity is not Host-built",
        )
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def _transport_value(
    fact: host_broker.BrokerTransportFact,
) -> dict[str, object]:
    if not isinstance(fact, host_broker.BrokerTransportFact):
        _fail(
            "trial_evidence_projection_invalid",
            "zero-call evidence lacks a Host Broker Transport Fact",
        )
    return {
        "broker_event_digests": list(fact.broker_event_digests),
        "failure_origin": fact.failure_origin,
        "frame_write_binding_digest": fact.frame_write_binding_digest,
        "frame_write_invocation_nonce": fact.frame_write_invocation_nonce,
        "frame_write_provenance_digest": (
            fact.frame_write_provenance_digest
        ),
        "host_selected_mode": fact.host_selected_mode,
        "identity": _identity_value(fact.identity),
        "intended_response_frame_digest": (
            fact.intended_response_frame_digest
        ),
        "intended_response_frame_size": fact.intended_response_frame_size,
        "reason_code": fact.reason_code,
        "request_bytes_digest": fact.request_bytes_digest,
        "request_bytes_size": fact.request_bytes_size,
        "request_state": fact.request_state,
        "response_bytes_written": fact.response_bytes_written,
        "response_state": fact.response_state,
    }


def _validate_zero_call_execution(
    execution: object,
    *,
    require_success: bool,
) -> sandbox.SandboxExecution:
    if not isinstance(execution, sandbox.SandboxExecution):
        _fail(
            "trial_evidence_projection_invalid",
            "zero-call source is not a Sandbox execution",
        )
    fact = execution.broker_transport_fact
    if not isinstance(fact, host_broker.BrokerTransportFact):
        _fail(
            "trial_evidence_projection_invalid",
            "zero-call source lacks a Broker Transport Fact",
        )
    payload = _transport_value(fact)
    actual_digest = (
        "sha256:"
        + hashlib.sha256(rpc.canonical_json_bytes(payload)).hexdigest()
    )
    return_code = execution.resource_readback.get("CandidateReturnCode")
    common_valid = (
        execution.channel_mode == "broker"
        and execution.case_identity is fact.identity
        and not execution.broker_events
        and not fact.broker_event_digests
        and fact.request_state == "no_request_eof"
        and fact.request_bytes_size == 0
        and fact.request_bytes_digest == _EMPTY_DIGEST
        and fact.response_state == "not_applicable"
        and fact.intended_response_frame_digest is None
        and fact.intended_response_frame_size == 0
        and fact.response_bytes_written == 0
        and actual_digest == fact.object_digest
        and type(return_code) is int
    )
    if not common_valid:
        _fail(
            "trial_evidence_projection_invalid",
            "execution is not an exact zero-call Host observation",
        )
    if require_success:
        valid = (
            execution.failure is None
            and return_code == 0
            and fact.failure_origin is None
            and fact.reason_code is None
        )
    else:
        failure = execution.failure
        valid = (
            isinstance(failure, sandbox.SandboxFailure)
            and failure.origin == "candidate"
            and failure.reason_code == "candidate_nonzero_exit"
            and return_code != 0
            and fact.failure_origin == "candidate"
            and fact.reason_code == "candidate_nonzero_exit"
        )
    if not valid:
        _fail(
            "trial_evidence_projection_invalid",
            "zero-call process disposition is not the required Host fact",
        )
    return execution


def _execution_source_value(
    execution: sandbox.SandboxExecution,
) -> dict[str, object]:
    fact = execution.broker_transport_fact
    assert fact is not None
    failure = execution.failure
    return {
        "failure": (
            None
            if failure is None
            else {
                "detail": failure.detail,
                "origin": failure.origin,
                "reason_code": failure.reason_code,
            }
        ),
        "identity": _identity_value(fact.identity),
        "namespace_id": execution.namespace_id,
        "process_return_code": execution.resource_readback[
            "CandidateReturnCode"
        ],
        "transport": {
            **_transport_value(fact),
            "object_digest": fact.object_digest,
        },
    }


def _clean_bundle_source_value(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    bundle: evidence.GateScopedLeafBundle,
) -> dict[str, object]:
    selected = _require_session_execution(session, execution)
    _validate_zero_call_execution(selected, require_success=True)
    try:
        evidence.validate_gate_scoped_leaf_bundle(bundle)
    except evidence.GateEvidenceError as error:
        _fail(
            "trial_evidence_projection_invalid",
            "clean EOF source lacks a valid Gate leaf bundle",
        )
        raise AssertionError from error
    if (
        bundle.identity is not selected.case_identity
        or bundle.channel_mode != "broker"
        or bundle.materialized_input_digest
        != selected.accepted_materialized_input_digest
    ):
        _fail(
            "trial_evidence_projection_invalid",
            "clean EOF execution and Gate bundle are not the same Case",
        )
    required = {
        "process-exit-fact": 0,
        "workspace-snapshot": 0,
        "broker-transport-fact": 0,
    }
    leaves: list[dict[str, object]] = []
    for leaf in bundle.leaves:
        if leaf.role in required:
            required[leaf.role] += 1
        leaves.append(
            {
                "digest": leaf.digest,
                "identity": _identity_value(leaf.identity),
                "leaf_kind": leaf.leaf_kind,
                "media_type": leaf.media_type,
                "payload": leaf.payload,
                "role": leaf.role,
            }
        )
    if any(count != 1 for count in required.values()):
        _fail(
            "trial_evidence_projection_invalid",
            "clean EOF bundle lacks one exact required raw leaf",
        )
    return {
        "bundle_leaves": leaves,
        "execution": _execution_source_value(selected),
        "materialized_input_digest": bundle.materialized_input_digest,
    }


def _require_session_execution(
    session: object,
    execution: object,
) -> sandbox.SandboxExecution:
    if not isinstance(session, sandbox.SandboxSession):
        _fail(
            "trial_evidence_projection_invalid",
            "execution source lacks a Host Sandbox Session",
        )
    try:
        return session._require_issued_execution(execution)
    except sandbox.SandboxContractError as error:
        _fail(
            "trial_evidence_projection_invalid",
            "execution is not the exact unchanged Session issuance",
        )
        raise AssertionError from error


def _prechannel_source_value(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
) -> dict[str, object]:
    selected = _require_session_execution(session, execution)
    failure = selected.failure
    if (
        not isinstance(failure, sandbox.SandboxFailure)
        or selected.broker_transport_fact is not None
        or selected.broker_events
    ):
        _fail(
            "trial_evidence_projection_invalid",
            "pre-channel source is not an exact no-channel Host failure",
        )
    allowed = {
        ("launcher", "resource_control_unavailable"),
        ("launcher", "sandbox_lifecycle_failed"),
        ("kernel", "resource_control_unavailable"),
        ("runner", "broker_init_failed"),
    }
    if (failure.origin, failure.reason_code) not in allowed:
        _fail(
            "trial_evidence_projection_invalid",
            "failure did not occur before the Candidate channel",
        )
    raw = {
        "origin": failure.origin,
        "reason_code": failure.reason_code,
    }
    decision = crosswalk_v2.classify_execution_v2(raw).to_json()
    if decision["outcome_inclusion"] != "excluded":
        _fail(
            "trial_evidence_projection_invalid",
            "pre-channel failure was not excluded by the frozen Crosswalk",
        )
    return {
        "crosswalk_decision": decision,
        "execution": {
            "accepted_materialized_input_digest": (
                selected.accepted_materialized_input_digest
            ),
            "broker_events": [],
            "broker_transport_fact": None,
            "case_identity": (
                _identity_value(selected.case_identity)
                if selected.case_identity is not None
                else None
            ),
            "failure": {
                "detail": failure.detail,
                "origin": failure.origin,
                "reason_code": failure.reason_code,
            },
            "namespace_id": selected.namespace_id,
            "process_return_code": selected.resource_readback.get(
                "CandidateReturnCode"
            ),
            "residual_processes": selected.residual_processes,
        },
        "failure": {
            "detail": failure.detail,
            "origin": failure.origin,
            "reason_code": failure.reason_code,
        },
    }


def _source_value(
    source_kind: str,
    source_objects: tuple[object, ...],
) -> dict[str, object]:
    if source_kind == "clean_bundle" and len(source_objects) == 3:
        session, execution, bundle = source_objects
        if not isinstance(session, sandbox.SandboxSession) or not isinstance(
            execution,
            sandbox.SandboxExecution,
        ) or not isinstance(
            bundle,
            evidence.GateScopedLeafBundle,
        ):
            _fail(
                "trial_evidence_projection_invalid",
                "clean source types are invalid",
            )
        return _clean_bundle_source_value(session, execution, bundle)
    if source_kind == "zero_call_failure" and len(source_objects) == 2:
        session, raw_execution = source_objects
        execution = _require_session_execution(session, raw_execution)
        execution = _validate_zero_call_execution(
            execution,
            require_success=False,
        )
        return _execution_source_value(execution)
    if source_kind == "prechannel_failure" and len(source_objects) == 2:
        session, execution = source_objects
        if not isinstance(session, sandbox.SandboxSession) or not isinstance(
            execution,
            sandbox.SandboxExecution,
        ):
            _fail(
                "trial_evidence_projection_invalid",
                "pre-channel source type is invalid",
            )
        return _prechannel_source_value(session, execution)
    _fail(
        "trial_evidence_projection_invalid",
        "projection source contract is unsupported",
    )
    raise AssertionError


def _issuance_seal(
    *,
    receipt_id: int,
    context_nonce: str,
    token: str,
    source_kind: str,
    source_seal: str,
    projection_value: Mapping[str, object],
    parent_token: str | None,
) -> str:
    return digest_value(
        {
            "context_nonce": context_nonce,
            "parent_token": parent_token,
            "projection_digest": digest_value(projection_value),
            "receipt_id": receipt_id,
            "source_kind": source_kind,
            "source_seal": source_seal,
            "token": token,
        }
    )


def _issue(
    *,
    source_kind: str,
    source_objects: tuple[object, ...],
    projection_value: Mapping[str, object],
    parent_token: str | None,
) -> RawTrialEvidenceProjection:
    source_seal = digest_value(_source_value(source_kind, source_objects))
    receipt = object.__new__(RawTrialEvidenceProjection)
    token = secrets.token_hex(24)
    nonce = secrets.token_hex(12)
    object.__setattr__(receipt, "context_nonce", nonce)
    object.__setattr__(receipt, "_token", token)
    selected = _clone(projection_value)
    state = _ProjectionState(
        receipt=receipt,
        context_nonce=nonce,
        source_kind=source_kind,
        source_objects=source_objects,
        source_seal=source_seal,
        projection_value=selected,
        parent_token=parent_token,
        issuance_seal=_issuance_seal(
            receipt_id=id(receipt),
            context_nonce=nonce,
            token=token,
            source_kind=source_kind,
            source_seal=source_seal,
            projection_value=selected,
            parent_token=parent_token,
        ),
    )
    _PROJECTIONS[token] = state
    _ISSUED[id(receipt)] = token
    return receipt


def _state_valid(
    receipt: RawTrialEvidenceProjection,
    state: _ProjectionState | None,
    token: str | None,
) -> bool:
    if state is None or token is None:
        return False
    try:
        current_source = digest_value(
            _source_value(state.source_kind, state.source_objects)
        )
    except TrialEvidenceProjectionError:
        return False
    return (
        state.receipt is receipt
        and receipt._token == token
        and receipt.context_nonce == state.context_nonce
        and _ISSUED.get(id(receipt)) == token
        and current_source == state.source_seal
        and _issuance_seal(
            receipt_id=id(receipt),
            context_nonce=receipt.context_nonce,
            token=receipt._token,
            source_kind=state.source_kind,
            source_seal=state.source_seal,
            projection_value=state.projection_value,
            parent_token=state.parent_token,
        )
        == state.issuance_seal
    )


def _require(
    receipt: object,
) -> tuple[RawTrialEvidenceProjection, _ProjectionState]:
    if type(receipt) is not RawTrialEvidenceProjection:
        _fail(
            "trial_evidence_projection_invalid",
            "Trial-evidence projection receipt is forged",
        )
    token = _ISSUED.get(id(receipt))
    state = _PROJECTIONS.get(token) if token is not None else None
    if not _state_valid(receipt, state, token):
        _fail(
            "trial_evidence_projection_invalid",
            "Trial-evidence projection is copied, stale or changed",
        )
    assert state is not None
    return receipt, state


def _retire(receipt: RawTrialEvidenceProjection) -> None:
    token = _ISSUED.pop(id(receipt), None)
    if token is not None:
        _PROJECTIONS.pop(token, None)


def _clean_projection(
    source_value: Mapping[str, object],
) -> dict[str, object]:
    leaves = source_value["bundle_leaves"]
    if not isinstance(leaves, list):
        _fail(
            "trial_evidence_projection_invalid",
            "clean EOF source has no raw leaf sequence",
        )
    by_role = {
        leaf["role"]: leaf
        for leaf in leaves
        if isinstance(leaf, Mapping)
        and isinstance(leaf.get("role"), str)
    }
    return {
        "business_leaf": None,
        "kind": "clean_eof",
        "process_leaf": by_role["process-exit-fact"],
        "snapshot_leaf": by_role["workspace-snapshot"],
        "transport_leaf": by_role["broker-transport-fact"],
    }


@contextmanager
def project_clean_eof_evidence(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    bundle: evidence.GateScopedLeafBundle,
) -> Iterator[RawTrialEvidenceProjection]:
    """Project one exact successful zero-call execution and Gate bundle."""

    source_value = _clean_bundle_source_value(session, execution, bundle)
    receipt = _issue(
        source_kind="clean_bundle",
        source_objects=(session, execution, bundle),
        projection_value=_clean_projection(source_value),
        parent_token=None,
    )
    try:
        yield receipt
    finally:
        _retire(receipt)


@contextmanager
def project_prechannel_failure(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
) -> Iterator[RawTrialEvidenceProjection]:
    """Project one exact Session-issued failure before channel creation."""

    receipt = _issue(
        source_kind="prechannel_failure",
        source_objects=(session, execution),
        projection_value={
            "business_gate": None,
            "kind": "prechannel_failure",
            "transport_evidence": None,
        },
        parent_token=None,
    )
    try:
        yield receipt
    finally:
        _retire(receipt)


@contextmanager
def _project_delta(
    baseline: RawTrialEvidenceProjection,
    *,
    field_name: str,
    value: object,
) -> Iterator[RawTrialEvidenceProjection]:
    baseline_receipt, baseline_state = _require(baseline)
    if baseline_state.parent_token is not None:
        _fail(
            "trial_evidence_projection_invalid",
            "a mutated projection cannot become a baseline",
        )
    selected = _clone(baseline_state.projection_value)
    if field_name not in selected:
        _fail(
            "trial_evidence_projection_invalid",
            "projection delta field is unavailable",
        )
    selected[field_name] = value
    receipt = _issue(
        source_kind=baseline_state.source_kind,
        source_objects=baseline_state.source_objects,
        projection_value=selected,
        parent_token=baseline_receipt._token,
    )
    try:
        yield receipt
    finally:
        _retire(receipt)


def project_state_failure(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    del baseline
    _fail(
        "outcome_trajectory_source_unavailable",
        "no Host-issued final-state observation exists in Phase 1A v2",
    )
    raise AssertionError


def project_trajectory_failure(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    del baseline
    _fail(
        "outcome_trajectory_source_unavailable",
        "no Host-issued trajectory disposition exists in Phase 1A v2",
    )
    raise AssertionError


@contextmanager
def _project_path_delta(
    baseline: RawTrialEvidenceProjection,
    *,
    path: tuple[str, ...],
    value: object,
) -> Iterator[RawTrialEvidenceProjection]:
    baseline_receipt, baseline_state = _require(baseline)
    selected = _clone(baseline_state.projection_value)
    cursor: dict[str, object] = selected
    for component in path[:-1]:
        child = cursor.get(component)
        if not isinstance(child, dict):
            _fail(
                "trial_evidence_projection_invalid",
                "raw leaf delta path is unavailable",
            )
        cursor = child
    if path[-1] not in cursor:
        _fail(
            "trial_evidence_projection_invalid",
            "raw leaf delta field is unavailable",
        )
    cursor[path[-1]] = value
    receipt = _issue(
        source_kind=baseline_state.source_kind,
        source_objects=baseline_state.source_objects,
        projection_value=selected,
        parent_token=baseline_receipt._token,
    )
    try:
        yield receipt
    finally:
        _retire(receipt)


def project_dirty_process(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    return _project_path_delta(
        baseline,
        path=("process_leaf", "payload", "session_close", "closed_clean"),
        value=False,
    )


def project_nonzero_process(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    return _project_path_delta(
        baseline,
        path=("process_leaf", "payload", "resource_readback", "CandidateReturnCode"),
        value=17,
    )


def project_missing_snapshot(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    return _project_delta(
        baseline,
        field_name="snapshot_leaf",
        value=None,
    )


def project_unsafe_snapshot(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    return _project_path_delta(
        baseline,
        path=("snapshot_leaf", "payload", "snapshot", "source_device"),
        value=-1,
    )


def project_same_case_business_leaf(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    _, state = _require(baseline)
    identity = state.source_objects[2].identity
    leaf = evidence.build_observational_leaf(
        identity=identity,
        leaf_kind="oracle_literal",
        role="business-result",
        media_type="application/vnd.ghb.oracle-literal+json",
        payload={
            "transport_fact_digest": state.source_objects[
            1
            ].broker_transport_fact.object_digest,
        },
    )
    return _project_delta(
        baseline,
        field_name="business_leaf",
        value={
            "digest": leaf.digest,
            "identity": _identity_value(leaf.identity),
            "leaf_kind": leaf.leaf_kind,
            "media_type": leaf.media_type,
            "payload": leaf.payload,
            "role": leaf.role,
        },
    )


def project_cross_case_business_leaf(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    _, state = _require(baseline)
    identity = state.source_objects[1].case_identity
    foreign = host_broker.build_case_identity(
        generation=identity.generation,
        run_id=identity.run_id + "-foreign",
        case_id=identity.case_id,
        channel_mode="rpc",
    )
    leaf = evidence.build_observational_leaf(
        identity=foreign,
        leaf_kind="oracle_literal",
        role="business-result",
        media_type="application/vnd.ghb.oracle-literal+json",
        payload={
            "transport_fact_digest": state.source_objects[
            1
            ].broker_transport_fact.object_digest,
        },
    )
    return _project_delta(
        baseline,
        field_name="business_leaf",
        value={
            "digest": leaf.digest,
            "identity": _identity_value(leaf.identity),
            "leaf_kind": leaf.leaf_kind,
            "media_type": leaf.media_type,
            "payload": leaf.payload,
            "role": leaf.role,
        },
    )


def project_fabricated_no_request_eof(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    _, state = _require(baseline)
    execution = state.source_objects[1]
    identity = _identity_value(execution.case_identity)
    unsigned = {
        "broker_event_digests": [],
        "failure_origin": None,
        "frame_write_binding_digest": None,
        "frame_write_invocation_nonce": None,
        "frame_write_provenance_digest": None,
        "host_selected_mode": "broker",
        "identity": identity,
        "intended_response_frame_digest": None,
        "intended_response_frame_size": 0,
        "reason_code": None,
        "request_bytes_digest": _EMPTY_DIGEST,
        "request_bytes_size": 0,
        "request_state": "no_request_eof",
        "response_bytes_written": 0,
        "response_state": "not_applicable",
    }
    return _project_delta(
        baseline,
        field_name="transport_evidence",
        value={
            **unsigned,
            "object_digest": (
                "sha256:"
                + hashlib.sha256(
                    rpc.canonical_json_bytes(unsigned)
                ).hexdigest()
            ),
        },
    )


def project_fabricated_business_gate(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    _, state = _require(baseline)
    execution = state.source_objects[1]
    leaf = evidence.build_observational_leaf(
        identity=execution.case_identity,
        leaf_kind="verifier_execution_fact",
        role="business-gate-result",
        media_type="application/vnd.ghb.verifier-execution+json",
        payload={"source_execution_digest": state.source_seal},
    )
    return _project_delta(
        baseline,
        field_name="business_gate",
        value={
            "digest": leaf.digest,
            "identity": _identity_value(leaf.identity),
            "leaf_kind": leaf.leaf_kind,
            "media_type": leaf.media_type,
            "payload": leaf.payload,
            "role": leaf.role,
        },
    )


def project_multiple_delta_negative(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    baseline_receipt, baseline_state = _require(baseline)
    selected = _clone(baseline_state.projection_value)
    selected["snapshot_leaf"] = None
    selected["business_leaf"] = {"untrusted": True}
    receipt = _issue(
        source_kind=baseline_state.source_kind,
        source_objects=baseline_state.source_objects,
        projection_value=selected,
        parent_token=baseline_receipt._token,
    )

    @contextmanager
    def manager() -> Iterator[RawTrialEvidenceProjection]:
        try:
            yield receipt
        finally:
            _retire(receipt)

    return manager()


def project_unrelated_delta_negative(
    baseline: RawTrialEvidenceProjection,
) -> Iterator[RawTrialEvidenceProjection]:
    """Test-only single delta outside the closed rejection truth table."""

    return _project_delta(
        baseline,
        field_name="transport_leaf",
        value={"unrelated": True},
    )


@contextmanager
def project_zero_call_process_failure(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
) -> Iterator[
    tuple[RawTrialEvidenceProjection, RawTrialEvidenceProjection]
]:
    """Project one real zero-call failure and one false acceptance delta."""

    selected = _require_session_execution(session, execution)
    failed = _validate_zero_call_execution(
        selected,
        require_success=False,
    )
    raw = _execution_source_value(failed)
    baseline_value = {
        "business_disposition": "candidate_failure",
        "kind": "zero_call_process",
        "raw_execution": raw,
    }
    baseline = _issue(
        source_kind="zero_call_failure",
        source_objects=(session, failed),
        projection_value=baseline_value,
        parent_token=None,
    )
    mutated = _issue(
        source_kind="zero_call_failure",
        source_objects=(session, failed),
        projection_value={
            **baseline_value,
            "business_disposition": "accepted",
        },
        parent_token=baseline._token,
    )
    try:
        yield baseline, mutated
    finally:
        _retire(mutated)
        _retire(baseline)


def _diff_count(left: object, right: object) -> int:
    if type(left) is not type(right):
        return 1
    if isinstance(left, Mapping):
        keys = set(left) | set(right)
        return sum(
            1
            if key not in left or key not in right
            else _diff_count(left[key], right[key])
            for key in keys
        )
    if isinstance(left, list):
        shared = min(len(left), len(right))
        return sum(
            _diff_count(left[index], right[index])
            for index in range(shared)
        ) + abs(len(left) - len(right))
    return 0 if left == right else 1


def _issue_rejection(
    code: str,
    delta_count: int,
    baseline_digest: str,
    mutated_digest: str,
) -> TrialEvidenceNativeRejection:
    body = {
        "actual_rejection_code": code,
        "baseline_projection_digest": baseline_digest,
        "delta_count": delta_count,
        "mutated_projection_digest": mutated_digest,
    }
    rejection = object.__new__(TrialEvidenceNativeRejection)
    for name, value in (
        ("actual_rejection_code", code),
        ("delta_count", delta_count),
        ("baseline_projection_digest", baseline_digest),
        ("mutated_projection_digest", mutated_digest),
        ("object_digest", digest_value(body)),
    ):
        object.__setattr__(rejection, name, value)
    _REJECTIONS[id(rejection)] = _RejectionState(
        rejection=rejection,
        payload_seal=digest_value(
            {
                **body,
                "object_digest": rejection.object_digest,
            }
        ),
    )
    return rejection


def is_privately_issued(value: object) -> bool:
    """Return whether a rejection is the exact unchanged B issuance."""

    if type(value) is not TrialEvidenceNativeRejection:
        return False
    state = _REJECTIONS.get(id(value))
    if state is None or state.rejection is not value:
        return False
    body = {
        "actual_rejection_code": value.actual_rejection_code,
        "baseline_projection_digest": value.baseline_projection_digest,
        "delta_count": value.delta_count,
        "mutated_projection_digest": value.mutated_projection_digest,
    }
    if value.object_digest != digest_value(body):
        return False
    return state.payload_seal == digest_value(
        {
            **body,
            "object_digest": value.object_digest,
        }
    )


def _leaf_digest(value: Mapping[str, object]) -> str:
    return digest_value(
        {
            "identity": value["identity"],
            "leaf_kind": value["leaf_kind"],
            "media_type": value["media_type"],
            "payload": value["payload"],
            "role": value["role"],
        }
    )


def _clean_rejection_code(
    baseline: Mapping[str, object],
    value: Mapping[str, object],
) -> str | None:
    if value == baseline or set(value) != set(baseline):
        return None
    process_changed = value["process_leaf"] != baseline["process_leaf"]
    snapshot_changed = value["snapshot_leaf"] != baseline["snapshot_leaf"]
    transport_changed = value["transport_leaf"] != baseline["transport_leaf"]
    business_changed = value["business_leaf"] != baseline["business_leaf"]
    if sum(
        (
            process_changed,
            snapshot_changed,
            transport_changed,
            business_changed,
        )
    ) != 1 or transport_changed:
        return None
    if process_changed:
        process = value["process_leaf"]
        if (
            not isinstance(process, Mapping)
            or process.get("role") != "process-exit-fact"
            or process.get("digest") == _leaf_digest(process)
        ):
            return None
        return "evidence_conflict"
    if snapshot_changed:
        snapshot_leaf = value["snapshot_leaf"]
        if snapshot_leaf is None:
            return "evidence_conflict"
        if (
            not isinstance(snapshot_leaf, Mapping)
            or snapshot_leaf.get("role") != "workspace-snapshot"
            or snapshot_leaf.get("digest") == _leaf_digest(snapshot_leaf)
        ):
            return None
        payload = snapshot_leaf.get("payload")
        snapshot_value = (
            payload.get("snapshot")
            if isinstance(payload, Mapping)
            else None
        )
        if (
            not isinstance(snapshot_value, Mapping)
            or snapshot_value.get("source_device") != -1
        ):
            return None
        return "evidence_conflict"
    business = value["business_leaf"]
    transport = baseline["transport_leaf"]
    if not isinstance(business, Mapping) or not isinstance(
        transport,
        Mapping,
    ):
        return None
    business_payload = business.get("payload")
    transport_payload = transport.get("payload")
    if (
        business.get("role") != "business-result"
        or business.get("digest") != _leaf_digest(business)
        or not isinstance(business_payload, Mapping)
        or not isinstance(transport_payload, Mapping)
        or business_payload.get("transport_fact_digest")
        != transport_payload.get("object_digest")
        or transport_payload.get("request_state") != "no_request_eof"
    ):
        return None
    return "evidence_conflict"


def observe_trial_evidence_rejection(
    baseline: RawTrialEvidenceProjection,
    mutated: RawTrialEvidenceProjection,
) -> TrialEvidenceNativeRejection:
    """Recompute one rejection from private sources and one COW delta."""

    baseline_receipt, baseline_state = _require(baseline)
    _, mutated_state = _require(mutated)
    if mutated_state.parent_token != baseline_receipt._token:
        _fail(
            "trial_evidence_projection_invalid",
            "mutated projection is not linked to this baseline",
        )
    baseline_value = baseline_state.projection_value
    mutated_value = mutated_state.projection_value
    delta_count = _diff_count(baseline_value, mutated_value)
    if delta_count != 1:
        _fail(
            "trial_evidence_projection_invalid",
            "Trial-evidence Mutation must contain one COW delta",
        )
    kind = baseline_value.get("kind")
    if mutated_value.get("kind") != kind:
        _fail(
            "trial_evidence_projection_invalid",
            "Trial-evidence projection kind changed",
        )
    if kind == "clean_eof":
        source_value = _clean_bundle_source_value(
            baseline_state.source_objects[0],
            baseline_state.source_objects[1],
            baseline_state.source_objects[2],
        )
        expected_clean = _clean_projection(source_value)
        if baseline_value != expected_clean:
            _fail(
                "trial_evidence_projection_invalid",
                "clean EOF baseline is not canonical",
            )
        code = _clean_rejection_code(expected_clean, mutated_value)
    elif kind == "zero_call_process":
        baseline_execution = _require_session_execution(
            baseline_state.source_objects[0],
            baseline_state.source_objects[1],
        )
        failed_execution = _validate_zero_call_execution(
            baseline_execution,
            require_success=False,
        )
        raw_execution = _execution_source_value(failed_execution)
        expected_baseline = {
            "business_disposition": "candidate_failure",
            "kind": kind,
            "raw_execution": raw_execution,
        }
        expected_mutated = {
            "business_disposition": "accepted",
            "kind": kind,
            "raw_execution": raw_execution,
        }
        code = (
            "candidate_process_failure"
            if baseline_value == expected_baseline
            and mutated_value == expected_mutated
            else None
        )
    elif kind == "prechannel_failure":
        expected_baseline = {
            "business_gate": None,
            "kind": "prechannel_failure",
            "transport_evidence": None,
        }
        transport_evidence = mutated_value.get("transport_evidence")
        business_gate = mutated_value.get("business_gate")
        valid_transport = False
        if isinstance(transport_evidence, Mapping):
            unsigned = {
                name: value
                for name, value in transport_evidence.items()
                if name != "object_digest"
            }
            valid_transport = (
                set(transport_evidence)
                == {
                    "broker_event_digests",
                    "failure_origin",
                    "frame_write_binding_digest",
                    "frame_write_invocation_nonce",
                    "frame_write_provenance_digest",
                    "host_selected_mode",
                    "identity",
                    "intended_response_frame_digest",
                    "intended_response_frame_size",
                    "object_digest",
                    "reason_code",
                    "request_bytes_digest",
                    "request_bytes_size",
                    "request_state",
                    "response_bytes_written",
                    "response_state",
                }
                and transport_evidence["request_state"]
                == "no_request_eof"
                and transport_evidence["identity"]
                == _identity_value(
                    mutated_state.source_objects[1].case_identity
                )
                and transport_evidence["request_bytes_digest"]
                == _EMPTY_DIGEST
                and transport_evidence["object_digest"]
                == "sha256:"
                + hashlib.sha256(
                    rpc.canonical_json_bytes(unsigned)
                ).hexdigest()
            )
        valid_business = (
            isinstance(business_gate, Mapping)
            and business_gate.get("role") == "business-gate-result"
            and business_gate.get("digest") == _leaf_digest(business_gate)
            and isinstance(business_gate.get("payload"), Mapping)
            and business_gate.get("identity")
            == _identity_value(
                mutated_state.source_objects[1].case_identity
            )
            and business_gate["payload"].get("source_execution_digest")
            == mutated_state.source_seal
        )
        valid_mutated = (
            baseline_value == expected_baseline
            and (
                (
                    valid_transport
                    and business_gate is None
                )
                or (
                    valid_business
                    and transport_evidence is None
                )
            )
        )
        code = (
            "prechannel_failure"
            if valid_mutated
            else None
        )
    else:
        code = None
    if code is None:
        _fail(
            "trial_evidence_projection_invalid",
            "mutated Trial-evidence projection was not natively rejected",
        )
    return _issue_rejection(
        code,
        delta_count,
        digest_value(baseline_value),
        digest_value(mutated_value),
    )


__all__ = (
    "RawTrialEvidenceProjection",
    "TrialEvidenceNativeRejection",
    "TrialEvidenceProjectionError",
    "is_privately_issued",
    "observe_trial_evidence_rejection",
    "project_clean_eof_evidence",
    "project_cross_case_business_leaf",
    "project_dirty_process",
    "project_fabricated_business_gate",
    "project_fabricated_no_request_eof",
    "project_missing_snapshot",
    "project_multiple_delta_negative",
    "project_nonzero_process",
    "project_prechannel_failure",
    "project_same_case_business_leaf",
    "project_state_failure",
    "project_trajectory_failure",
    "project_unrelated_delta_negative",
    "project_unsafe_snapshot",
    "project_zero_call_process_failure",
)
