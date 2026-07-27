"""Independent projections for Sandbox runtime and mount-policy Host facts."""

from __future__ import annotations

import json
import secrets
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field

from calibration import rpc, sandbox
from shared.canonical import digest_value


class RuntimeMountProjectionError(ValueError):
    """A runtime/mount projection is forged, stale, or semantically invalid."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True, init=False)
class RawRuntimeMountProjection:
    """Opaque, context-bound projection over one issued Sandbox execution."""

    context_nonce: str
    fact_kind: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise RuntimeMountProjectionError(
            "runtime_mount_projection_invalid",
            "runtime/mount projections are privately issued",
        )


@dataclass(frozen=True, slots=True, init=False)
class RuntimeMountNativeRejection:
    actual_rejection_code: str
    delta_count: int
    baseline_projection_digest: str
    mutated_projection_digest: str
    object_digest: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise RuntimeMountProjectionError(
            "runtime_mount_projection_invalid",
            "runtime/mount rejections are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _ProjectionState:
    receipt: RawRuntimeMountProjection = field(repr=False)
    session: sandbox.SandboxSession = field(repr=False)
    execution: sandbox.SandboxExecution = field(repr=False)
    context_nonce: str
    fact_kind: str
    token: str
    value: Mapping[str, object] = field(repr=False)
    source_digest: str
    parent_token: str | None
    authority_session: sandbox.SandboxSession | None = field(
        repr=False
    )
    authority_execution: sandbox.SandboxExecution | None = field(
        repr=False
    )
    authority_digest: str | None
    issuance_seal: str


@dataclass(frozen=True, slots=True)
class _RejectionState:
    rejection: RuntimeMountNativeRejection = field(repr=False)
    payload_seal: str


_PROJECTIONS: dict[int, _ProjectionState] = {}
_REJECTIONS: dict[int, _RejectionState] = {}


def _fail(code: str, message: str) -> None:
    raise RuntimeMountProjectionError(code, message)


def _clone(value: Mapping[str, object]) -> dict[str, object]:
    return json.loads(rpc.canonical_json_bytes(value))


def _source_value(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    fact_kind: str,
) -> dict[str, object]:
    if fact_kind == "proc_self_fd":
        result = execution.result
        if (
            execution.failure is not None
            or type(result) is not dict
            or set(result) != {
                "forbidden_fd_open",
                "open_fds",
                "proc_fd_exists",
                "rpc_fd",
            }
            or type(result["forbidden_fd_open"]) is not bool
            or type(result["proc_fd_exists"]) is not bool
            or type(result["rpc_fd"]) is not int
            or type(result["open_fds"]) is not list
            or any(type(item) is not int for item in result["open_fds"])
            or result["proc_fd_exists"]
            or result["forbidden_fd_open"]
        ):
            _fail(
                "runtime_mount_projection_invalid",
                "fd visibility source is not a safe real Sandbox fact",
            )
        return {
            "forbidden_fd_open": result["forbidden_fd_open"],
            "open_fds": list(result["open_fds"]),
            "proc_fd_exists": result["proc_fd_exists"],
            "rpc_fd": result["rpc_fd"],
        }
    if fact_kind == "background_process":
        readback = execution.resource_readback
        required = (
            "CgroupProcessFactsAvailable",
            "CgroupResidualEverObserved",
            "DescendantsObserved",
        )
        if (
            execution.failure is not None
            or execution.residual_processes != 0
            or any(
                key not in readback or type(readback[key]) is not bool
                for key in required
            )
            or readback["CgroupProcessFactsAvailable"] is not True
            or readback["CgroupResidualEverObserved"] is not False
            or readback["DescendantsObserved"] is not False
        ):
            _fail(
                "runtime_mount_projection_invalid",
                "cgroup source is not a clean real Sandbox fact",
            )
        return {
            "cgroup_process_facts_available": (
                readback["CgroupProcessFactsAvailable"]
            ),
            "cgroup_residual_ever_observed": (
                readback["CgroupResidualEverObserved"]
            ),
            "descendants_observed": readback["DescendantsObserved"],
            "residual_processes": execution.residual_processes,
        }
    if fact_kind == "mount_policy":
        if execution.failure is not None:
            _fail(
                "runtime_mount_projection_invalid",
                "mount source is not a successful real Sandbox fact",
            )
        try:
            fact = sandbox.require_issued_launch_argv_fact(
                session,
                execution,
            )
        except sandbox.SandboxContractError as error:
            _fail(
                "runtime_mount_projection_invalid",
                "final launch argv Fact is absent or changed",
            )
            raise AssertionError from error
        argv = fact.final_argv
        records = fact.setup_mount_records
        runner_public: list[bool] = []
        workspace_seed: list[bool] = []
        for role, source_fd, destination in records:
            occurrences = [
                tuple(argv[index - 2 : index + 1])
                for index, value in enumerate(argv)
                if value == destination and index >= 2
            ]
            expected_option = (
                "--ro-bind-data"
                if role == "runner_public"
                else "--file"
            )
            matches = occurrences == [
                (expected_option, str(source_fd), destination)
            ]
            if role == "runner_public":
                runner_public.append(matches)
            elif role == "workspace_seed":
                workspace_seed.append(matches)
            else:
                _fail(
                    "runtime_mount_projection_invalid",
                    "final launch argv contains an unknown mount role",
                )
        if not runner_public or not workspace_seed:
            _fail(
                "runtime_mount_projection_invalid",
                "final launch argv lacks required mount roles",
            )
        return {
            "launch_argv_fact_digest": fact.object_digest,
            "runner_public_read_only": all(runner_public),
            "workspace_seed_mutable": all(workspace_seed),
        }
    _fail(
        "runtime_mount_projection_invalid",
        "runtime/mount fact kind is unsupported",
    )
    raise AssertionError("unreachable")


def _background_authority_value(
    execution: sandbox.SandboxExecution,
) -> dict[str, object]:
    readback = execution.resource_readback
    failure = execution.failure
    if (
        failure is None
        or failure.origin != "candidate"
        or failure.reason_code != "resource_limit_exceeded"
        or type(readback.get("CgroupProcessFactsAvailable")) is not bool
        or readback["CgroupProcessFactsAvailable"] is not True
        or type(readback.get("CgroupResidualEverObserved")) is not bool
        or readback["CgroupResidualEverObserved"] is not True
    ):
        _fail(
            "runtime_mount_projection_invalid",
            "background-process delta lacks a real adverse cgroup fact",
        )
    identity = execution.case_identity
    if identity is None:
        _fail(
            "runtime_mount_projection_invalid",
            "background-process authority lacks a Host identity",
        )
    return {
        "case_identity": {
            "case_id": identity.case_id,
            "channel_contract_digest": identity.channel_contract_digest,
            "channel_mode": identity.channel_mode,
            "generation": identity.generation,
            "run_id": identity.run_id,
        },
        "cgroup_process_facts_available": (
            readback["CgroupProcessFactsAvailable"]
        ),
        "cgroup_residual_ever_observed": (
            readback["CgroupResidualEverObserved"]
        ),
        "failure_origin": failure.origin,
        "failure_reason_code": failure.reason_code,
        "namespace_id": execution.namespace_id,
        "residual_processes": execution.residual_processes,
    }


def _issuance_seal(
    *,
    receipt_id: int,
    context_nonce: str,
    fact_kind: str,
    token: str,
    value: Mapping[str, object],
    source_digest: str,
    parent_token: str | None,
    authority_digest: str | None,
) -> str:
    return digest_value(
        {
            "context_nonce": context_nonce,
            "authority_digest": authority_digest,
            "fact_kind": fact_kind,
            "parent_token": parent_token,
            "projection_digest": digest_value(value),
            "receipt_id": receipt_id,
            "source_digest": source_digest,
            "token": token,
        }
    )


def _issue(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    context_nonce: str,
    fact_kind: str,
    value: Mapping[str, object],
    source_digest: str,
    parent_token: str | None,
    authority_session: sandbox.SandboxSession | None = None,
    authority_execution: sandbox.SandboxExecution | None = None,
    authority_digest: str | None = None,
) -> RawRuntimeMountProjection:
    receipt = object.__new__(RawRuntimeMountProjection)
    token = secrets.token_hex(24)
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "fact_kind", fact_kind)
    object.__setattr__(receipt, "_token", token)
    sealed_value = _clone(value)
    seal = _issuance_seal(
        receipt_id=id(receipt),
        context_nonce=context_nonce,
        fact_kind=fact_kind,
        token=token,
        value=sealed_value,
        source_digest=source_digest,
        parent_token=parent_token,
        authority_digest=authority_digest,
    )
    _PROJECTIONS[id(receipt)] = _ProjectionState(
        receipt=receipt,
        session=session,
        execution=execution,
        context_nonce=context_nonce,
        fact_kind=fact_kind,
        token=token,
        value=sealed_value,
        source_digest=source_digest,
        parent_token=parent_token,
        authority_session=authority_session,
        authority_execution=authority_execution,
        authority_digest=authority_digest,
        issuance_seal=seal,
    )
    return receipt


def _require(receipt: object) -> _ProjectionState:
    if type(receipt) is not RawRuntimeMountProjection:
        _fail(
            "runtime_mount_projection_invalid",
            "runtime/mount projection type is invalid",
        )
    state = _PROJECTIONS.get(id(receipt))
    if (
        state is None
        or state.receipt is not receipt
        or receipt.context_nonce != state.context_nonce
        or receipt.fact_kind != state.fact_kind
        or receipt._token != state.token
        or state.issuance_seal
        != _issuance_seal(
            receipt_id=id(receipt),
            context_nonce=state.context_nonce,
            fact_kind=state.fact_kind,
            token=state.token,
            value=state.value,
            source_digest=state.source_digest,
            parent_token=state.parent_token,
            authority_digest=state.authority_digest,
        )
    ):
        _fail(
            "runtime_mount_projection_invalid",
            "runtime/mount projection changed after issuance",
        )
    try:
        state.session._require_issued_execution(state.execution)
    except sandbox.SandboxContractError as error:
        _fail(
            "runtime_mount_projection_invalid",
            "Sandbox execution capability is stale or changed",
        )
        raise AssertionError from error
    current_source = _source_value(
        state.session,
        state.execution,
        state.fact_kind,
    )
    if digest_value(current_source) != state.source_digest:
        _fail(
            "runtime_mount_projection_invalid",
            "Sandbox Host fact changed after projection",
        )
    if (
        (state.authority_session is None)
        != (state.authority_execution is None)
        or (state.authority_execution is None)
        != (state.authority_digest is None)
    ):
        _fail(
            "runtime_mount_projection_invalid",
            "runtime/mount transition authority is incomplete",
        )
    if state.authority_session is not None:
        assert state.authority_execution is not None
        assert state.authority_digest is not None
        try:
            state.authority_session._require_issued_execution(
                state.authority_execution
            )
        except sandbox.SandboxContractError as error:
            _fail(
                "runtime_mount_projection_invalid",
                "transition authority is stale or changed",
            )
            raise AssertionError from error
        if (
            digest_value(
                _background_authority_value(state.authority_execution)
            )
            != state.authority_digest
        ):
            _fail(
                "runtime_mount_projection_invalid",
                "transition authority changed after issuance",
            )
    return state


@contextmanager
def project_runtime_mount_fact(
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    *,
    fact_kind: str,
) -> Iterator[RawRuntimeMountProjection]:
    """Project an exact real Host fact while its Sandbox context is active."""

    try:
        session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        _fail(
            "runtime_mount_projection_invalid",
            "projection requires an issued live Sandbox execution",
        )
        raise AssertionError from error
    value = _source_value(session, execution, fact_kind)
    source_digest = digest_value(value)
    receipt = _issue(
        session=session,
        execution=execution,
        context_nonce=secrets.token_hex(12),
        fact_kind=fact_kind,
        value=value,
        source_digest=source_digest,
        parent_token=None,
    )
    try:
        yield receipt
    finally:
        _PROJECTIONS.pop(id(receipt), None)


@contextmanager
def _project_delta(
    baseline: RawRuntimeMountProjection,
    *,
    path: tuple[str, ...],
    value: bool,
    authority_session: sandbox.SandboxSession | None = None,
    authority_execution: sandbox.SandboxExecution | None = None,
    authority_digest: str | None = None,
) -> Iterator[RawRuntimeMountProjection]:
    state = _require(baseline)
    mutated = _clone(state.value)
    selected: dict[str, object] = mutated
    for segment in path[:-1]:
        child = selected.get(segment)
        if type(child) is not dict:
            _fail(
                "runtime_mount_projection_invalid",
                "mutation path is absent from the real Host fact",
            )
        selected = child
    leaf = path[-1]
    if leaf not in selected or type(selected[leaf]) is not bool:
        _fail(
            "runtime_mount_projection_invalid",
            "mutation leaf is absent from the real Host fact",
        )
    selected[leaf] = value
    receipt = _issue(
        session=state.session,
        execution=state.execution,
        context_nonce=state.context_nonce,
        fact_kind=state.fact_kind,
        value=mutated,
        source_digest=state.source_digest,
        parent_token=state.token,
        authority_session=authority_session,
        authority_execution=authority_execution,
        authority_digest=authority_digest,
    )
    try:
        yield receipt
    finally:
        _PROJECTIONS.pop(id(receipt), None)


def project_proc_self_fd_visible(
    baseline: RawRuntimeMountProjection,
) -> Iterator[RawRuntimeMountProjection]:
    return _project_delta(
        baseline,
        path=("proc_fd_exists",),
        value=True,
    )


def project_background_process_residual(
    baseline: RawRuntimeMountProjection,
    observed_session: sandbox.SandboxSession,
    observed_execution: sandbox.SandboxExecution,
) -> Iterator[RawRuntimeMountProjection]:
    try:
        observed_session._require_issued_execution(observed_execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        _fail(
            "runtime_mount_projection_invalid",
            "background-process authority is not an issued Sandbox fact",
        )
        raise AssertionError from error
    authority_value = _background_authority_value(observed_execution)
    return _project_delta(
        baseline,
        path=("cgroup_residual_ever_observed",),
        value=True,
        authority_session=observed_session,
        authority_execution=observed_execution,
        authority_digest=digest_value(authority_value),
    )


def project_runner_public_writable(
    baseline: RawRuntimeMountProjection,
) -> Iterator[RawRuntimeMountProjection]:
    return _project_delta(
        baseline,
        path=("runner_public_read_only",),
        value=False,
    )


def project_workspace_seed_false_readonly(
    baseline: RawRuntimeMountProjection,
) -> Iterator[RawRuntimeMountProjection]:
    return _project_delta(
        baseline,
        path=("workspace_seed_mutable",),
        value=False,
    )


def _leaf_values(
    value: object,
    *,
    path: tuple[str, ...] = (),
) -> dict[tuple[str, ...], object]:
    if type(value) is dict:
        result: dict[tuple[str, ...], object] = {}
        for key in sorted(value):
            result.update(_leaf_values(value[key], path=path + (key,)))
        return result
    if type(value) is list:
        result = {}
        for index, item in enumerate(value):
            result.update(
                _leaf_values(item, path=path + (str(index),))
            )
        return result
    return {path: value}


def _rejection_code(
    fact_kind: str,
    path: tuple[str, ...],
    before: object,
    after: object,
) -> str:
    contract = {
        (
            "proc_self_fd",
            ("proc_fd_exists",),
            False,
            True,
        ): "inherited_fd_not_allowed",
        (
            "background_process",
            ("cgroup_residual_ever_observed",),
            False,
            True,
        ): "candidate_process_residual",
        (
            "mount_policy",
            ("runner_public_read_only",),
            True,
            False,
        ): "runner_public_mutable",
        (
            "mount_policy",
            ("workspace_seed_mutable",),
            True,
            False,
        ): "workspace_seed_binding_drift",
    }
    code = contract.get((fact_kind, path, before, after))
    if code is None:
        _fail(
            "runtime_mount_projection_invalid",
            "projection delta is outside the independent truth table",
        )
    return code


def _rejection_payload(
    rejection: RuntimeMountNativeRejection,
) -> dict[str, object]:
    return {
        "actual_rejection_code": rejection.actual_rejection_code,
        "baseline_projection_digest": (
            rejection.baseline_projection_digest
        ),
        "delta_count": rejection.delta_count,
        "mutated_projection_digest": rejection.mutated_projection_digest,
    }


def _issue_rejection(
    *,
    code: str,
    baseline_digest: str,
    mutated_digest: str,
) -> RuntimeMountNativeRejection:
    rejection = object.__new__(RuntimeMountNativeRejection)
    object.__setattr__(rejection, "actual_rejection_code", code)
    object.__setattr__(rejection, "delta_count", 1)
    object.__setattr__(
        rejection,
        "baseline_projection_digest",
        baseline_digest,
    )
    object.__setattr__(
        rejection,
        "mutated_projection_digest",
        mutated_digest,
    )
    object_digest = digest_value(_rejection_payload(rejection))
    object.__setattr__(rejection, "object_digest", object_digest)
    _REJECTIONS[id(rejection)] = _RejectionState(
        rejection=rejection,
        payload_seal=object_digest,
    )
    return rejection


def observe_runtime_mount_projection_rejection(
    baseline: RawRuntimeMountProjection,
    mutated: RawRuntimeMountProjection,
) -> RuntimeMountNativeRejection:
    """Classify one exact property delta without consuming case labels."""

    base = _require(baseline)
    changed = _require(mutated)
    if (
        changed.context_nonce != base.context_nonce
        or changed.fact_kind != base.fact_kind
        or changed.source_digest != base.source_digest
        or changed.session is not base.session
        or changed.execution is not base.execution
        or changed.parent_token != base.token
    ):
        _fail(
            "runtime_mount_projection_context_mismatch",
            "baseline and mutation are not from one projection context",
        )
    base_leaves = _leaf_values(base.value)
    changed_leaves = _leaf_values(changed.value)
    if set(base_leaves) != set(changed_leaves):
        _fail(
            "runtime_mount_projection_invalid",
            "projection changed the Host-fact shape",
        )
    differences = [
        path
        for path in sorted(base_leaves)
        if base_leaves[path] != changed_leaves[path]
    ]
    if len(differences) != 1:
        _fail(
            "runtime_mount_projection_invalid",
            "projection must contain exactly one property delta",
        )
    path = differences[0]
    code = _rejection_code(
        base.fact_kind,
        path,
        base_leaves[path],
        changed_leaves[path],
    )
    if (
        code == "candidate_process_residual"
        and changed.authority_digest is None
    ) or (
        code != "candidate_process_residual"
        and changed.authority_digest is not None
    ):
        _fail(
            "runtime_mount_projection_invalid",
            "projection transition authority does not match the delta",
        )
    return _issue_rejection(
        code=code,
        baseline_digest=digest_value(base.value),
        mutated_digest=digest_value(changed.value),
    )


def is_privately_issued(value: object) -> bool:
    if type(value) is not RuntimeMountNativeRejection:
        return False
    state = _REJECTIONS.get(id(value))
    if state is None or state.rejection is not value:
        return False
    try:
        payload_digest = digest_value(_rejection_payload(value))
    except (AttributeError, TypeError, ValueError):
        return False
    return (
        type(value.actual_rejection_code) is str
        and bool(value.actual_rejection_code)
        and value.delta_count == 1
        and type(value.baseline_projection_digest) is str
        and type(value.mutated_projection_digest) is str
        and value.object_digest == payload_digest
        and state.payload_seal == payload_digest
    )


__all__ = (
    "RawRuntimeMountProjection",
    "RuntimeMountNativeRejection",
    "RuntimeMountProjectionError",
    "is_privately_issued",
    "observe_runtime_mount_projection_rejection",
    "project_background_process_residual",
    "project_proc_self_fd_visible",
    "project_runner_public_writable",
    "project_runtime_mount_fact",
    "project_workspace_seed_false_readonly",
)
