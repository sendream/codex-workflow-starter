"""Live, context-owned sandbox and Workspace target capabilities.

This module deliberately exposes held production objects instead of reducing
them to a count or digest.  Callers can exercise baseline and mutation inputs
through the same ``SandboxSession`` / safe Snapshot implementation while the
owning context keeps the namespace, process and root descriptor alive.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import tempfile
import uuid
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from calibration import evidence, sandbox, snapshot, v2_authorities
from calibration.runtime_closure import (
    RuntimeClosureError,
    validate_runtime_closure,
)
from shared.canonical import digest_value


_CLOSURE_NAME = "sandbox-runtime-closure.yaml"
_GENERATION = "ghb-calibration-v2-g5"
_RUN_ID_PREFIX = "task10m-live"
_ISSUED_SANDBOX: dict[int, "LiveSandboxTarget"] = {}
_ISSUED_SNAPSHOT: dict[int, "LiveWorkspaceSnapshotTarget"] = {}
_SUPPORT: Mapping[str, str] = MappingProxyType(
    {
        "background_process": "supported_live",
        "broker_shaped_response": "supported_live",
        "mount_source_mutant": "blocked_prelaunch_only",
        "proc_fd": "supported_live",
        "runner_public_writable_mutant": (
            "blocked_requires_workspace_authority_case"
        ),
        "workspace_snapshot": "supported_live",
    }
)
_SandboxProbe = Literal[
    "counter",
    "broker_shaped_response",
    "proc_fd",
    "background_process",
    "mount_source_mutant",
    "runner_public_writable_mutant",
]


class LiveTargetError(RuntimeError):
    """A live target cannot be established without weakening the contract."""


@dataclass(frozen=True, slots=True, init=False)
class LiveSandboxTarget:
    """Opaque held capability for one exact live production SandboxSession."""

    target_role: str
    probe: str
    context_nonce: str
    _session: sandbox.SandboxSession = field(repr=False, compare=False)
    _case: sandbox.RpcCase = field(repr=False, compare=False)
    _execution: sandbox.SandboxExecution = field(
        repr=False,
        compare=False,
    )

    def __new__(cls, *_args: object, **_kwargs: object):
        raise LiveTargetError("live target receipts are context-issued only")

    @property
    def active(self) -> bool:
        return (
            _ISSUED_SANDBOX.get(id(self)) is self
            and self._session.namespace_alive
            and self._session.state == "RAN"
        )


@dataclass(frozen=True, slots=True, init=False)
class LiveWorkspaceSnapshotTarget:
    """Opaque held root and pending Snapshot capability for one live Case."""

    target_role: str
    context_nonce: str
    _session: sandbox.SandboxSession = field(repr=False, compare=False)
    _case: sandbox.RpcCase = field(repr=False, compare=False)
    _execution: sandbox.SandboxExecution = field(
        repr=False,
        compare=False,
    )
    _pending: evidence.PendingSnapshotCapture = field(
        repr=False,
        compare=False,
    )

    def __new__(cls, *_args: object, **_kwargs: object):
        raise LiveTargetError("live target receipts are context-issued only")

    @property
    def active(self) -> bool:
        return (
            _ISSUED_SNAPSHOT.get(id(self)) is self
            and self._session.namespace_alive
            and self._session.state == "RAN"
            and self._session.workspace_root_fd >= 0
        )


def live_construct_support() -> Mapping[str, str]:
    """Report which live constructions are currently evidence-capable."""

    return _SUPPORT


def _load_closure(v2_root: Path) -> Mapping[str, object]:
    path = Path(v2_root) / _CLOSURE_NAME
    try:
        return validate_runtime_closure(path)
    except (OSError, ValueError, RuntimeClosureError) as error:
        raise LiveTargetError(
            "sandbox Runtime Closure is unavailable or invalid"
        ) from error


def _request_value(request: sandbox.CaseRequest) -> dict[str, object]:
    return {
        "operation": request.operation,
        "payload": dict(request.payload),
        "stateful_case_sequence": request.stateful_case_sequence,
    }


def _build_rpc_case(
    request: sandbox.CaseRequest,
    *,
    context_nonce: str,
) -> sandbox.RpcCase:
    identity = sandbox.build_case_identity(
        generation=_GENERATION,
        run_id=f"{_RUN_ID_PREFIX}-{context_nonce}",
        case_id=f"live-{request.operation}-{context_nonce}",
        channel_mode="rpc",
    )
    fact = v2_authorities.build_materialized_input_fact(
        case_id=identity.case_id,
        channel_mode="rpc",
        public_spec_digest=digest_value(
            {"live_target": "public", "operation": request.operation}
        ),
        treatment_bundle_digest=digest_value(
            {"live_target": "treatment", "operation": request.operation}
        ),
        files=(),
        rpc_request_digest=digest_value(_request_value(request)),
        setup_layout_digest=digest_value([]),
    )
    return sandbox.RpcCase(
        identity=identity,
        request=request,
        materialized_input_fact=fact,
    )


def _request_for_probe(
    probe: _SandboxProbe,
    stack: contextlib.ExitStack,
) -> sandbox.CaseRequest:
    if probe == "counter":
        return sandbox.CaseRequest(operation="counter")
    if probe == "broker_shaped_response":
        return sandbox.CaseRequest(operation="broker_shaped_response")
    if probe == "proc_fd":
        original = os.open(
            ".",
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
        )
        stack.callback(os.close, original)
        forbidden_fd = fcntl.fcntl(original, fcntl.F_DUPFD, 200)
        stack.callback(os.close, forbidden_fd)
        os.set_inheritable(forbidden_fd, True)
        return sandbox.CaseRequest(
            operation="fd_visibility",
            payload={"forbidden_fd": forbidden_fd},
        )
    if probe == "background_process":
        return sandbox.CaseRequest(
            operation="background_child",
            payload={"delay_seconds": 0.15},
        )
    if probe in {
        "mount_source_mutant",
        "runner_public_writable_mutant",
    }:
        raise LiveTargetError(
            f"{probe} has no honest live production construction yet"
        )
    raise LiveTargetError(f"unknown live sandbox probe: {probe}")


def _issue_sandbox(
    *,
    probe: str,
    context_nonce: str,
    session: sandbox.SandboxSession,
    case: sandbox.RpcCase,
    execution: sandbox.SandboxExecution,
) -> LiveSandboxTarget:
    receipt = object.__new__(LiveSandboxTarget)
    object.__setattr__(receipt, "target_role", "sandbox_runtime")
    object.__setattr__(receipt, "probe", probe)
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "_session", session)
    object.__setattr__(receipt, "_case", case)
    object.__setattr__(receipt, "_execution", execution)
    _ISSUED_SANDBOX[id(receipt)] = receipt
    return receipt


def _issue_snapshot(
    *,
    context_nonce: str,
    session: sandbox.SandboxSession,
    case: sandbox.RpcCase,
    execution: sandbox.SandboxExecution,
    pending: evidence.PendingSnapshotCapture,
) -> LiveWorkspaceSnapshotTarget:
    receipt = object.__new__(LiveWorkspaceSnapshotTarget)
    object.__setattr__(receipt, "target_role", "workspace_snapshot")
    object.__setattr__(receipt, "context_nonce", context_nonce)
    object.__setattr__(receipt, "_session", session)
    object.__setattr__(receipt, "_case", case)
    object.__setattr__(receipt, "_execution", execution)
    object.__setattr__(receipt, "_pending", pending)
    _ISSUED_SNAPSHOT[id(receipt)] = receipt
    return receipt


def require_live_sandbox(
    receipt: object,
) -> tuple[
    sandbox.SandboxSession,
    sandbox.RpcCase,
    sandbox.SandboxExecution,
]:
    """Return exact held SUT objects only while their owner is live."""

    if (
        type(receipt) is not LiveSandboxTarget
        or _ISSUED_SANDBOX.get(id(receipt)) is not receipt
        or not receipt.active
    ):
        raise LiveTargetError("sandbox target is forged, stale or closed")
    try:
        receipt._session._require_issued_execution(receipt._execution)
    except sandbox.SandboxContractError as error:
        raise LiveTargetError(
            "sandbox execution capability changed after issuance"
        ) from error
    return receipt._session, receipt._case, receipt._execution


def require_live_workspace_snapshot(
    receipt: object,
) -> tuple[
    sandbox.SandboxSession,
    sandbox.RpcCase,
    sandbox.SandboxExecution,
    evidence.PendingSnapshotCapture,
]:
    """Return exact held root/Snapshot objects while their owner is live."""

    if (
        type(receipt) is not LiveWorkspaceSnapshotTarget
        or _ISSUED_SNAPSHOT.get(id(receipt)) is not receipt
        or not receipt.active
    ):
        raise LiveTargetError("Workspace target is forged, stale or closed")
    try:
        receipt._session._require_issued_execution(receipt._execution)
        receipt._session._require_pending_snapshot(
            receipt._pending,
            evidence._pending_snapshot_seal(receipt._pending),
        )
    except sandbox.SandboxContractError as error:
        raise LiveTargetError(
            "Workspace execution/Snapshot capability changed after issuance"
        ) from error
    return (
        receipt._session,
        receipt._case,
        receipt._execution,
        receipt._pending,
    )


@contextlib.contextmanager
def hold_live_sandbox_target(
    v2_root: Path,
    *,
    probe: _SandboxProbe = "counter",
) -> Iterator[LiveSandboxTarget]:
    """Run and hold one fresh production Candidate namespace."""

    closure = _load_closure(v2_root)
    context_nonce = uuid.uuid4().hex
    receipt: LiveSandboxTarget | None = None
    with contextlib.ExitStack() as stack:
        request = _request_for_probe(probe, stack)
        case = _build_rpc_case(request, context_nonce=context_nonce)
        session = stack.enter_context(sandbox.fresh_case(case, closure))
        execution = session.run()
        if not session.namespace_alive or session.workspace_root_fd < 0:
            raise LiveTargetError(
                "production Sandbox did not retain a live namespace/root"
            )
        receipt = _issue_sandbox(
            probe=probe,
            context_nonce=context_nonce,
            session=session,
            case=case,
            execution=execution,
        )
        try:
            yield receipt
        finally:
            _ISSUED_SANDBOX.pop(id(receipt), None)


@contextlib.contextmanager
def hold_live_workspace_snapshot(
    v2_root: Path,
    *,
    destination: Path,
    workspace_setup: Callable[[int], None] | None = None,
) -> Iterator[LiveWorkspaceSnapshotTarget]:
    """Capture and hold an exact pending Snapshot from a live root FD."""

    closure = _load_closure(v2_root)
    context_nonce = uuid.uuid4().hex
    case = _build_rpc_case(
        sandbox.CaseRequest(operation="counter"),
        context_nonce=context_nonce,
    )
    receipt: LiveWorkspaceSnapshotTarget | None = None
    deferred_error: Exception | None = None
    with sandbox.fresh_case(case, closure) as session:
        execution = session.run()
        pending: evidence.PendingSnapshotCapture | None = None
        try:
            if workspace_setup is not None:
                workspace_setup(session.workspace_root_fd)
            pending = evidence.capture_pending_workspace_snapshot(
                session=session,
                case=case,
                execution=execution,
                destination=Path(destination),
                limits=snapshot.SnapshotLimits(),
            )
        except Exception as error:
            deferred_error = error
        if deferred_error is None:
            assert pending is not None
            receipt = _issue_snapshot(
                context_nonce=context_nonce,
                session=session,
                case=case,
                execution=execution,
                pending=pending,
            )
            try:
                yield receipt
            finally:
                _ISSUED_SNAPSHOT.pop(id(receipt), None)
    if deferred_error is not None:
        raise LiveTargetError(
            "live Workspace Snapshot was rejected by the production SUT"
        ) from deferred_error
