"""Bounded, no-shell command adapter for the Stage D live-run boundary."""

from __future__ import annotations

import hashlib
import json
import os
import re
import selectors
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Mapping

from .authority_deployment import E4PhasePermit
from .live_boundary import LiveRunPermit, assert_live_permit_active
from .codex_bridge import BridgeError, digest_codex_binary, validate_live_bridge_argv
from .frozen_inputs import assert_benchmark_tree_unchanged, stage_d_source_digest
from .sandbox_runtime import SandboxError, build_sandbox_argv
from .egress_guard import (
    EGRESS_GUARD_PROXY_PORT,
    EgressGuardError,
    E4HostEgressGuard,
    HostEgressGuard,
    egress_guard_record,
    build_e4_guard_receipt_v3,
    dormant_e4_egress_guard_record,
)
from .egress_receipt import (
    EgressAttemptBinding,
    EgressAttemptBindingV3,
    EgressReceiptError,
    RECEIPT_LIMIT_FIELDS,
    open_safe_directory,
    persist_egress_receipt_v2,
    persist_egress_receipt_v3,
    validate_e4_egress_receipt_v3,
    validate_egress_receipt_v2,
)
from .failure_taxonomy import classify_process_failure, summary_digest
from .execution_ledger import load_execution_ledger, mark_invocation_started


@dataclass(frozen=True, slots=True)
class AgentRequest:
    trial_id: str
    workspace: Path
    prompt: bytes
    timeout_seconds: float
    environment: Mapping[str, str]
    attempt_binding: EgressAttemptBinding | EgressAttemptBindingV3 | None = None
    evidence_root: Path | None = None


@dataclass(frozen=True, slots=True)
class AgentRun:
    return_code: int | None
    timed_out: bool
    stdout: bytes
    stderr: bytes
    wall_ms: int
    token_usage: int | None
    failure_domain: str | None
    failure_stage: str | None = None
    failure_code: str | None = None
    failure_summary_digest: str | None = None
    failure_retryable: bool | None = None
    egress_receipt: Mapping[str, object] | None = None
    # This is an execution fact set by the adapter, not inferred from the
    # failure domain.  It records whether the bounded child process was
    # successfully launched and therefore whether a live-call attempt began.
    # A caller must explicitly attest that the child process was launched.
    # The safe default prevents omitted fields from inflating model-call facts.
    invocation_started: bool = False
    stderr_overflow: bool = False
    egress_receipt_path: Path | None = None

    def __post_init__(self) -> None:
        if type(self.stderr_overflow) is not bool:
            raise AdapterError("agent run stderr overflow flag is invalid")
        if self.egress_receipt_path is not None and type(
            self.egress_receipt_path
        ) is not type(Path()):
            raise AdapterError("agent run egress receipt path is invalid")


@dataclass(frozen=True, slots=True)
class _E4ExecutionContext:
    phase_permit: E4PhasePermit
    ledger_root: Path
    auth_route_contract: Mapping[str, object]
    attempt_binding: EgressAttemptBindingV3


class AdapterError(ValueError):
    """The command adapter contract is invalid."""


_PATH_TYPE = type(Path())
_DORMANT_E4_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_DORMANT_E4_OUTPUT_LIMIT = 1024 * 1024
_DORMANT_E4_STARTED_FAILURES = frozenset(
    {
        ("provider", "provider", "provider_failure", False),
        ("infra", "post-popen", "sandbox_failure", False),
        ("candidate", "parse", "invalid_output", False),
        ("candidate", "protocol", "timeout", True),
        ("candidate", "protocol", "output_limit_exceeded", False),
    }
)


def _persist_outer_stderr_artifact(root: Path, stderr: bytes) -> tuple[Path, str]:
    if type(root) is not _PATH_TYPE or type(stderr) is not bytes:
        raise AdapterError("outer stderr artifact input is invalid")
    root_fd = -1
    file_fd = -1
    bound_fd = -1
    temp_name: str | None = None
    published_inode: tuple[int, int] | None = None
    try:
        root_fd, _root_identity = open_safe_directory(root)
        root_stat = os.fstat(root_fd)
        if stat.S_IMODE(root_stat.st_mode) != 0o700:
            raise OSError
        final_name = "outer-stderr.bin"
        try:
            os.stat(final_name, dir_fd=root_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError
        temp_name = f"outer-stderr.{secrets.token_hex(16)}.tmp"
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
        offset = 0
        view = memoryview(stderr)
        while offset < len(view):
            try:
                written = os.write(file_fd, view[offset:])
            except InterruptedError:
                continue
            if type(written) is not int or written <= 0:
                raise OSError
            offset += written
        os.fsync(file_fd)
        staged = os.fstat(file_fd)
        if (
            not stat.S_ISREG(staged.st_mode)
            or stat.S_IMODE(staged.st_mode) != 0o600
            or staged.st_nlink != 1
            or staged.st_size != len(stderr)
        ):
            raise OSError
        os.link(
            temp_name,
            final_name,
            src_dir_fd=root_fd,
            dst_dir_fd=root_fd,
            follow_symlinks=False,
        )
        published_inode = (staged.st_dev, staged.st_ino)
        os.unlink(temp_name, dir_fd=root_fd)
        temp_name = None
        os.fsync(root_fd)
        owned = os.fstat(file_fd)
        if (
            not stat.S_ISREG(owned.st_mode)
            or stat.S_IMODE(owned.st_mode) != 0o600
            or owned.st_nlink != 1
            or owned.st_size != len(stderr)
            or (owned.st_dev, owned.st_ino) != published_inode
        ):
            raise OSError
        bound_fd = os.open(
            final_name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=root_fd,
        )
        bound = os.fstat(bound_fd)
        expected_identity = (
            owned.st_dev,
            owned.st_ino,
            owned.st_mode,
            owned.st_nlink,
            owned.st_size,
        )
        if (
            bound.st_dev,
            bound.st_ino,
            bound.st_mode,
            bound.st_nlink,
            bound.st_size,
        ) != expected_identity:
            raise OSError
        # Rebind the pathname to the still-open owned descriptor immediately
        # before success.  The second observation catches a replacement made
        # after the first no-follow lookup; the later consumer repeats this
        # descriptor/path identity check after reading.
        for _ in range(2):
            committed = os.stat(
                final_name, dir_fd=root_fd, follow_symlinks=False
            )
            if (
                committed.st_dev,
                committed.st_ino,
                committed.st_mode,
                committed.st_nlink,
                committed.st_size,
            ) != expected_identity:
                raise OSError
        published_inode = None
        return root / final_name, "sha256:" + hashlib.sha256(stderr).hexdigest()
    except Exception:
        if published_inode is not None and root_fd >= 0:
            try:
                candidate = os.stat(
                    "outer-stderr.bin", dir_fd=root_fd, follow_symlinks=False
                )
                if (candidate.st_dev, candidate.st_ino) == published_inode:
                    os.unlink("outer-stderr.bin", dir_fd=root_fd)
            except OSError:
                pass
        if temp_name is not None and root_fd >= 0:
            try:
                os.unlink(temp_name, dir_fd=root_fd)
            except OSError:
                pass
        if root_fd >= 0:
            try:
                os.fsync(root_fd)
            except OSError:
                pass
        raise AdapterError("outer stderr persistence failed") from None
    finally:
        for fd in (bound_fd, file_fd, root_fd):
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass


def _snapshot_agent_request(
    request: AgentRequest,
) -> tuple[
    str,
    Path,
    bytes,
    float,
    dict[str, str],
    EgressAttemptBinding | EgressAttemptBindingV3 | None,
    Path | None,
]:
    if type(request) is not AgentRequest:
        raise AdapterError("adapter request must be an exact AgentRequest")
    trial_id = request.trial_id
    workspace = request.workspace
    prompt = request.prompt
    timeout_seconds = request.timeout_seconds
    environment = request.environment
    attempt_binding = request.attempt_binding
    evidence_root = request.evidence_root
    if (
        type(trial_id) is not str
        or not trial_id
        or type(workspace) is not _PATH_TYPE
        or type(prompt) is not bytes
        or type(timeout_seconds) not in {int, float}
        or timeout_seconds <= 0
        or type(environment) is not dict
        or any(
            type(key) is not str or type(value) is not str
            for key, value in environment.items()
        )
        or (
            attempt_binding is not None
            and type(attempt_binding) not in {EgressAttemptBinding, EgressAttemptBindingV3}
        )
        or (evidence_root is not None and type(evidence_root) is not _PATH_TYPE)
    ):
        raise AdapterError("agent request fields are invalid")
    return (
        trial_id,
        workspace,
        prompt,
        float(timeout_seconds),
        environment.copy(),
        attempt_binding,
        evidence_root,
    )


def _project_dormant_e4_agent_run(value: object) -> AgentRun:
    """Return one inert exact AgentRun after validating its closed state machine."""

    if type(value) is not AgentRun:
        raise AdapterError("dormant e4 result is invalid")
    result = value
    if (
        (result.return_code is not None and type(result.return_code) is not int)
        or type(result.timed_out) is not bool
        or type(result.stdout) is not bytes
        or len(result.stdout) > _DORMANT_E4_OUTPUT_LIMIT
        or type(result.stderr) is not bytes
        or len(result.stderr) > _DORMANT_E4_OUTPUT_LIMIT
        or type(result.wall_ms) is not int
        or result.wall_ms < 0
        or (result.token_usage is not None and type(result.token_usage) is not int)
        or (type(result.token_usage) is int and result.token_usage < 0)
        or any(
            item is not None and type(item) is not str
            for item in (
                result.failure_domain,
                result.failure_stage,
                result.failure_code,
                result.failure_summary_digest,
            )
        )
        or (
            result.failure_retryable is not None
            and type(result.failure_retryable) is not bool
        )
        or type(result.invocation_started) is not bool
        or type(result.stderr_overflow) is not bool
        or result.egress_receipt is not None
        or result.egress_receipt_path is not None
    ):
        raise AdapterError("dormant e4 result fields are invalid")
    failure_tuple = (
        result.failure_domain,
        result.failure_stage,
        result.failure_code,
        result.failure_retryable,
    )
    has_failure_digest = (
        type(result.failure_summary_digest) is str
        and _DORMANT_E4_DIGEST.fullmatch(result.failure_summary_digest) is not None
    )
    if result.invocation_started is False:
        valid = (
            result.return_code is None
            and result.timed_out is False
            and result.stdout == b""
            and result.wall_ms == 0
            and result.token_usage is None
            and failure_tuple
            == ("infra", "pre-popen", "sandbox_setup_failed", True)
            and has_failure_digest
            and result.stderr_overflow is False
        )
    elif result.return_code == 0:
        valid = (
            result.timed_out is False
            and failure_tuple == (None, None, None, None)
            and result.failure_summary_digest is None
            and result.stderr_overflow is False
        )
    else:
        valid = failure_tuple in _DORMANT_E4_STARTED_FAILURES and has_failure_digest
        if failure_tuple == ("candidate", "protocol", "timeout", True):
            valid = (
                valid
                and result.return_code is None
                and result.timed_out is True
                and result.token_usage is None
                and result.stderr_overflow is False
            )
        elif failure_tuple == (
            "candidate",
            "protocol",
            "output_limit_exceeded",
            False,
        ):
            valid = valid and result.timed_out is False and result.token_usage is None
        else:
            valid = (
                valid
                and type(result.return_code) is int
                and result.return_code != 0
                and result.timed_out is False
                and result.stderr_overflow is False
            )
    if not valid:
        raise AdapterError("dormant e4 result semantics are invalid")
    return AgentRun(
        return_code=result.return_code,
        timed_out=result.timed_out,
        stdout=result.stdout,
        stderr=result.stderr,
        wall_ms=result.wall_ms,
        token_usage=result.token_usage,
        failure_domain=result.failure_domain,
        failure_stage=result.failure_stage,
        failure_code=result.failure_code,
        failure_summary_digest=result.failure_summary_digest,
        failure_retryable=result.failure_retryable,
        invocation_started=result.invocation_started,
        stderr_overflow=result.stderr_overflow,
    )


def _run_dormant_e4_locked_adapter(
    request: object,
    *,
    result: object,
    auth_route_contract: object,
) -> AgentRun:
    """Run the zero-model seam before source eligibility, Authority release, and permit."""

    if type(request) is not AgentRequest:
        raise AdapterError("dormant e4 adapter input is invalid")
    result = _project_dormant_e4_agent_run(result)
    (
        trial_id,
        workspace,
        _prompt,
        _timeout_seconds,
        environment,
        attempt_binding,
        evidence_root,
    ) = _snapshot_agent_request(request)
    if (
        type(attempt_binding) is not EgressAttemptBindingV3
        or type(evidence_root) is not _PATH_TYPE
        or environment
        or workspace.parent != evidence_root
        or not workspace.is_dir()
        or not CommandAdapter._valid_live_evidence_root(evidence_root)
    ):
        raise AdapterError("dormant e4 adapter binding is invalid")
    try:
        from .trial_evidence import seal_trial_evidence_root

        sealed = seal_trial_evidence_root(evidence_root)
    except Exception:
        raise AdapterError("dormant e4 evidence root is invalid") from None
    if (
        sealed.root_digest != attempt_binding.evidence_root_digest
        or sealed.trial_id_digest != attempt_binding.trial_id_digest
        or sealed.call_index != attempt_binding.call_index
        or "sha256:" + hashlib.sha256(trial_id.encode("utf-8")).hexdigest()
        != attempt_binding.trial_id_digest
    ):
        raise AdapterError("dormant e4 evidence provenance drifted")
    if result.invocation_started is not True:
        if (
            result.invocation_started is not False
            or result.failure_domain != "infra"
            or result.failure_stage != "pre-popen"
            or type(result.failure_summary_digest) is not str
        ):
            raise AdapterError("dormant e4 pre-Popen result is invalid")
        return result
    route = auth_route_contract
    receipt = build_e4_guard_receipt_v3(
        auth_route_contract=route,
        attempt_binding=attempt_binding,
    )
    policy = dormant_e4_egress_guard_record(auth_route_contract=route)
    host_socket = policy["host_socket"]
    if type(host_socket) is not dict:  # pragma: no cover - builder invariant
        raise AdapterError("dormant e4 egress limits are invalid")
    try:
        validate_e4_egress_receipt_v3(
            value=receipt,
            expected_binding=attempt_binding,
            expected_policy_digest=str(policy["self_digest"]),
            expected_limits={field: host_socket[field] for field in RECEIPT_LIMIT_FIELDS},
        )
        receipt_path, _receipt_file_digest = persist_egress_receipt_v3(
            evidence_root, receipt
        )
    except (EgressReceiptError, OSError) as error:
        raise AdapterError("dormant e4 Receipt v3 persistence failed") from error
    return replace(
        result,
        egress_receipt=None,
        egress_receipt_path=receipt_path,
    )


def run_e4_locked_adapter_v3(request: object, **values: object) -> AgentRun:
    """Exercise the local-only e4/v3 adapter candidate without spawning."""

    return _run_dormant_e4_locked_adapter(request, **values)


def _snapshot_non_live_request(
    request: AgentRequest,
) -> tuple[str, Path, bytes, float, dict[str, str], None, None]:
    workspace = request.workspace
    if not workspace.is_dir():
        raise AdapterError("workspace must be a directory")
    timeout_seconds = request.timeout_seconds
    if type(timeout_seconds) not in {int, float} or timeout_seconds <= 0:
        raise AdapterError("timeout_seconds must be positive")
    environment = request.environment
    if not isinstance(environment, Mapping):
        raise AdapterError("environment must be a mapping")
    return (
        "",
        workspace,
        request.prompt,
        float(timeout_seconds),
        dict(environment.items()),
        None,
        None,
    )


def _is_live_bridge_argv(argv: tuple[str, ...]) -> bool:
    return len(argv) >= 2 and Path(argv[1]).name == "codex_bridge.py"


def _derive_attempt_binding_from_permit(
    permit: LiveRunPermit,
) -> EgressAttemptBinding:
    if type(permit) is not LiveRunPermit:
        raise AdapterError("a sealed LiveRunPermit is required")
    boundary = permit.boundary
    nonce = boundary.get("single_use_nonce")
    if type(nonce) is not str or not nonce:
        raise AdapterError("live attempt binding is invalid")
    try:
        return EgressAttemptBinding(
            experiment_generation=boundary.get("experiment_generation"),  # type: ignore[arg-type]
            authorization_id=boundary.get("authorization_id"),  # type: ignore[arg-type]
            authorization_scope_digest=boundary.get(
                "authorization_scope_digest"
            ),  # type: ignore[arg-type]
            single_use_nonce_digest=(
                "sha256:" + hashlib.sha256(nonce.encode("utf-8")).hexdigest()
            ),
            boundary_digest=permit.boundary_digest,
            auth_route_contract_digest=boundary.get(
                "auth_route_contract_digest"
            ),  # type: ignore[arg-type]
        )
    except (EgressReceiptError, UnicodeError) as error:
        raise AdapterError("live attempt binding is invalid") from error


def _validated_active_attempt_binding(permit: object) -> EgressAttemptBinding:
    if type(permit) is not LiveRunPermit:
        raise AdapterError("a sealed LiveRunPermit is required")
    try:
        permit._validate()
    except Exception as error:
        raise AdapterError("live permit integrity check failed") from error
    try:
        assert_live_permit_active(permit)
    except Exception as error:
        raise AdapterError("live permit is not active") from error
    return _derive_attempt_binding_from_permit(permit)


@dataclass(frozen=True, slots=True)
class _LiveExecutionState:
    armed: bool = False
    phase: str | None = None
    calls: int = 0
    max_calls: int = 0
    source_root: Path | None = None
    evidence_root: Path | None = None
    evidence_root_identity: tuple[int, int] | None = None


class ZeroModelFakeAdapter:
    """A fixed-result, concrete test seam for zero-model execution only.

    This deliberately has no callback or delegate hook.  The coordinator
    accepts this exact concrete type (not subclasses or duck-typed wrappers),
    so a live-capable adapter cannot hide behind the zero-model seam.
    """

    __slots__ = ("_result", "calls")

    def __init__(self, result: AgentRun, calls: list[str] | None = None) -> None:
        if not isinstance(result, AgentRun):
            raise AdapterError("zero-model fake requires an AgentRun result")
        self._result = result
        self.calls = calls if calls is not None else []

    def run(self, request: AgentRequest) -> AgentRun:
        if not isinstance(request, AgentRequest):
            raise AdapterError("zero-model fake received an invalid request")
        self.calls.append(request.trial_id)
        return self._result


def _token_usage(stdout: bytes) -> int | None:
    """Read only explicit provider usage; never infer tokens from text."""

    for line in stdout.splitlines():
        try:
            value = json.loads(line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(value, Mapping) or "stage_d_usage" not in value:
            continue
        usage = value["stage_d_usage"]
        if not isinstance(usage, Mapping):
            return None
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        if (
            type(input_tokens) is not int
            or type(output_tokens) is not int
            or input_tokens < 0
            or output_tokens < 0
        ):
            return None
        return input_tokens + output_tokens
    return None


def _failure_fields(
    *,
    stderr: bytes,
    return_code: int | None,
    timed_out: bool = False,
    overflow: bool = False,
    launch_error: bool = False,
) -> tuple[str | None, str | None, str | None, bool | None]:
    evidence = classify_process_failure(
        stderr=stderr,
        return_code=return_code,
        timed_out=timed_out,
        overflow=overflow,
        launch_error=launch_error,
    )
    if evidence.stage == "none":
        return None, None, None, None
    return evidence.stage, evidence.code, summary_digest(evidence), evidence.retryable


class CommandAdapter:
    __slots__ = (
        "argv",
        "allowed_environment",
        "max_stdout_bytes",
        "max_stderr_bytes",
        "sandboxed",
        "_sealed",
    )

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("CommandAdapter is final")

    def __setattr__(self, name: str, value: object) -> None:
        if getattr(self, "_sealed", False):
            raise AdapterError("CommandAdapter is immutable")
        object.__setattr__(self, name, value)

    def __init__(
        self,
        argv: tuple[str, ...],
        *,
        allowed_environment: frozenset[str],
        max_stdout_bytes: int,
        max_stderr_bytes: int,
        sandboxed: bool = False,
    ) -> None:
        if not argv or any(not isinstance(item, str) or not item for item in argv):
            raise AdapterError("argv must be a non-empty string tuple")
        if any(value < 1 for value in (max_stdout_bytes, max_stderr_bytes)):
            raise AdapterError("output limits must be positive")
        self.argv = tuple(argv)
        self.allowed_environment = frozenset(allowed_environment)
        self.max_stdout_bytes = max_stdout_bytes
        self.max_stderr_bytes = max_stderr_bytes
        if type(sandboxed) is not bool:
            raise AdapterError("sandboxed must be boolean")
        self.sandboxed = sandboxed
        self._sealed = True

    @staticmethod
    def _terminate(process: subprocess.Popen[bytes]) -> None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=1)

    def run(self, request: AgentRequest) -> AgentRun:
        """Run a non-live command; live bridges require the authorized wrapper."""

        if _is_live_bridge_argv(self.argv):
            return self._live_permit_failure()
        return self._run_core(request, permit=None)

    def _run_authorized(
        self,
        request: AgentRequest,
        *,
        permit: LiveRunPermit,
    ) -> AgentRun:
        """Internal live seam whose authority is an exact sealed active permit."""

        (*_request_fields, declared_attempt_binding, declared_evidence_root) = (
            _snapshot_agent_request(request)
        )
        expected_attempt_binding = _validated_active_attempt_binding(permit)
        approved = permit.boundary.get("approved_argv")
        if type(approved) is not tuple or tuple(self.argv) != approved:
            raise AdapterError("adapter argv is not bound to the live permit")
        if self.sandboxed is not True:
            raise AdapterError("authorized live adapter requires the OS-level sandbox")
        if (
            type(declared_attempt_binding) is not EgressAttemptBinding
            or declared_attempt_binding != expected_attempt_binding
        ):
            return self._attempt_binding_failure()
        if not self._valid_live_evidence_root(declared_evidence_root):
            return self._evidence_root_failure()
        return self._run_core(request, permit=permit)

    def _run_e4_authorized(
        self,
        request: AgentRequest,
        *,
        phase_permit: E4PhasePermit,
        ledger_root: Path,
        auth_route_contract: Mapping[str, object],
    ) -> AgentRun:
        """Run the sealed e4/V3 path against an already-reserved attempt."""

        (
            trial_id,
            workspace,
            _prompt,
            _timeout_seconds,
            environment,
            binding,
            evidence_root,
        ) = _snapshot_agent_request(request)
        if (
            type(phase_permit) is not E4PhasePermit
            or type(ledger_root) is not _PATH_TYPE
            or not ledger_root.is_absolute()
            or type(auth_route_contract) is not dict
            or type(binding) is not EgressAttemptBindingV3
            or type(evidence_root) is not _PATH_TYPE
            or environment
            or workspace.parent != evidence_root
            or self.sandboxed is not True
            or self.allowed_environment
        ):
            raise AdapterError("e4 adapter execution context is invalid")
        snapshot = phase_permit._snapshot
        proxy_type = type(snapshot)
        envelope = snapshot.get("envelope")
        body_value = (
            envelope.get("signed_body")
            if type(envelope) is proxy_type
            else None
        )
        body = dict(body_value) if type(body_value) is proxy_type else None
        if (
            type(body) is not dict
            or body.get("experiment_generation")
            != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
            or body.get("authorization_phase") != "canary"
            or type(body.get("schedule_digest")) is not str
            or phase_permit._permit_digest
            != "sha256:"
            + hashlib.sha256(phase_permit._canonical_envelope_bytes).hexdigest()
        ):
            raise AdapterError("e4 adapter phase permit is invalid")
        ledger = load_execution_ledger(
            root=ledger_root,
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            authorization_phase="canary",
        )
        attempts = ledger.get("attempts")
        attempt = attempts[0] if type(attempts) is list and attempts else None
        if (
            type(attempt) is not dict
            or attempt.get("attempt_ordinal") != 1
            or attempt.get("state") != "reserved"
            or attempt.get("evidence_root_digest") != binding.evidence_root_digest
            or ledger.get("permit_digest") != phase_permit._permit_digest
            or ledger.get("schedule_digest") != body["schedule_digest"]
            or ledger.get("self_digest")
            != binding.reserved_generation_phase_ledger_digest
            or binding.experiment_generation
            != "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
            or binding.authorization_phase != "canary"
            or binding.ledger_attempt_ordinal != 1
            or binding.schedule_digest != body["schedule_digest"]
            or binding.call_index != 1
            or binding.auth_route_contract_digest
            != auth_route_contract.get("self_digest")
            or not self._valid_live_evidence_root(evidence_root)
        ):
            raise AdapterError("e4 adapter reserved attempt binding drifted")
        try:
            from .trial_evidence import seal_trial_evidence_root

            sealed = seal_trial_evidence_root(evidence_root)
        except Exception:
            raise AdapterError("e4 adapter evidence root is invalid") from None
        if (
            sealed.root_digest != binding.evidence_root_digest
            or sealed.trial_id_digest != binding.trial_id_digest
            or sealed.call_index != binding.call_index
            or "sha256:" + hashlib.sha256(trial_id.encode("utf-8")).hexdigest()
            != binding.trial_id_digest
        ):
            raise AdapterError("e4 adapter evidence provenance drifted")
        return self._run_core(
            request,
            permit=None,
            e4_context=_E4ExecutionContext(
                phase_permit=phase_permit,
                ledger_root=ledger_root,
                auth_route_contract=auth_route_contract.copy(),
                attempt_binding=binding,
            ),
        )

    @staticmethod
    def _valid_live_evidence_root(root: Path | None) -> bool:
        fd = -1
        try:
            if type(root) is not _PATH_TYPE:
                return False
            fd, _identity = open_safe_directory(root)
            return stat.S_IMODE(os.fstat(fd).st_mode) == 0o700
        except EgressReceiptError:
            return False
        finally:
            if fd >= 0:
                os.close(fd)

    @staticmethod
    def _evidence_root_failure() -> AgentRun:
        detail = b"egress evidence root is invalid"
        failure_stage, _failure_code, failure_summary, failure_retryable = (
            _failure_fields(stderr=detail, return_code=None, launch_error=True)
        )
        return AgentRun(
            None,
            False,
            b"",
            detail,
            0,
            None,
            "infra",
            failure_stage,
            "egress_evidence_root_invalid",
            failure_summary,
            failure_retryable,
            invocation_started=False,
        )

    @staticmethod
    def _attempt_binding_failure() -> AgentRun:
        detail = b"egress attempt binding is invalid"
        failure_stage, _failure_code, failure_summary, failure_retryable = (
            _failure_fields(stderr=detail, return_code=None, launch_error=True)
        )
        return AgentRun(
            None,
            False,
            b"",
            detail,
            0,
            None,
            "infra",
            failure_stage,
            "egress_attempt_binding_invalid",
            failure_summary,
            failure_retryable,
            invocation_started=False,
        )

    @staticmethod
    def _live_permit_failure() -> AgentRun:
        detail = b"live egress requires an authorized permit"
        failure_stage, _failure_code, failure_summary, failure_retryable = (
            _failure_fields(stderr=detail, return_code=None, launch_error=True)
        )
        return AgentRun(
            None,
            False,
            b"",
            detail,
            0,
            None,
            "infra",
            failure_stage,
            "egress_live_permit_required",
            failure_summary,
            failure_retryable,
            invocation_started=False,
        )

    def _run_core(
        self,
        request: AgentRequest,
        *,
        permit: LiveRunPermit | None,
        e4_context: _E4ExecutionContext | None = None,
    ) -> AgentRun:
        command = self.argv
        live_bridge = _is_live_bridge_argv(command)
        if permit is not None and e4_context is not None:
            raise AdapterError("adapter generation context is ambiguous")
        active_live = permit is not None or e4_context is not None
        if live_bridge and not active_live:
            return self._live_permit_failure()
        snapshot = (
            _snapshot_non_live_request(request)
            if not active_live
            else _snapshot_agent_request(request)
        )
        (
            _trial_id,
            workspace,
            prompt,
            timeout_seconds,
            request_environment,
            declared_attempt_binding,
            evidence_root,
        ) = snapshot
        expected_attempt_binding: EgressAttemptBinding | EgressAttemptBindingV3 | None = None
        if not workspace.is_dir():
            raise AdapterError("workspace must be a directory")
        environment = {
            key: value
            for key, value in request_environment.items()
            if key in self.allowed_environment
        }
        started = time.monotonic()
        guard: HostEgressGuard | None = None
        guard_route: dict[str, object] | None = None

        def finish(result: AgentRun) -> AgentRun:
            def persist_result(value: AgentRun) -> AgentRun:
                if not active_live:
                    return value
                try:
                    if type(evidence_root) is not _PATH_TYPE:
                        raise AdapterError("outer stderr persistence failed")
                    _persist_outer_stderr_artifact(evidence_root, value.stderr)
                    return value
                except AdapterError:
                    detail_bytes = b"outer stderr persistence failed"
                    _stage, _code, detail_digest, _retryable = _failure_fields(
                        stderr=detail_bytes,
                        return_code=value.return_code,
                        launch_error=True,
                    )
                    return replace(
                        value,
                        stderr=detail_bytes,
                        failure_domain="infra",
                        failure_stage="launch",
                        failure_code="receipt_persistence_failed",
                        failure_summary_digest=detail_digest,
                        failure_retryable=False,
                        egress_receipt=None,
                        egress_receipt_path=None,
                    )
            if guard is None:
                if e4_context is None:
                    return persist_result(result)
                try:
                    if type(expected_attempt_binding) is not EgressAttemptBindingV3:
                        raise EgressGuardError(
                            "e4 pre-mark attempt binding is unavailable"
                        )
                    receipt = build_e4_guard_receipt_v3(
                        auth_route_contract=e4_context.auth_route_contract,
                        attempt_binding=expected_attempt_binding,
                    )
                    policy = dormant_e4_egress_guard_record(
                        auth_route_contract=e4_context.auth_route_contract
                    )
                    host_socket = policy["host_socket"]
                    if type(host_socket) is not dict:
                        raise EgressGuardError(
                            "e4 pre-mark egress limits are unavailable"
                        )
                    validate_e4_egress_receipt_v3(
                        value=receipt,
                        expected_binding=expected_attempt_binding,
                        expected_policy_digest=str(policy["self_digest"]),
                        expected_limits={
                            field: host_socket[field]
                            for field in RECEIPT_LIMIT_FIELDS
                        },
                    )
                    if not self._valid_live_evidence_root(evidence_root):
                        raise EgressReceiptError("receipt persistence failed")
                    receipt_path, _receipt_digest = persist_egress_receipt_v3(
                        evidence_root, receipt
                    )
                except (EgressGuardError, EgressReceiptError, OSError):
                    detail_bytes = b"receipt persistence failed"
                    (
                        failure_stage,
                        _failure_code,
                        failure_summary,
                        failure_retryable,
                    ) = _failure_fields(
                        stderr=detail_bytes,
                        return_code=result.return_code,
                        launch_error=True,
                    )
                    return persist_result(
                        replace(
                            result,
                            stderr=detail_bytes,
                            failure_domain="infra",
                            failure_stage=failure_stage,
                            failure_code="receipt_persistence_failed",
                            failure_summary_digest=failure_summary,
                            failure_retryable=failure_retryable,
                            egress_receipt=None,
                            egress_receipt_path=None,
                        )
                    )
                return persist_result(
                    replace(
                        result,
                        egress_receipt=None,
                        egress_receipt_path=receipt_path,
                    )
                )
            if result.invocation_started is not True and e4_context is None:
                try:
                    guard.close()
                except EgressGuardError:
                    pass
                return persist_result(result)
            close_error: EgressGuardError | None = None
            try:
                guard.close()
            except EgressGuardError as error:
                close_error = error
            try:
                receipt = guard.receipt()
            except Exception:
                receipt = None
            receipt_error: EgressGuardError | None = None
            try:
                if type(receipt) is not dict:
                    raise EgressGuardError("egress guard receipt is unavailable")
                if guard_route is None:  # pragma: no cover - construction invariant
                    raise EgressGuardError("egress guard Auth Route is unavailable")
                if e4_context is None:
                    if type(expected_attempt_binding) is not EgressAttemptBinding:
                        raise EgressGuardError("egress attempt binding is unavailable")
                    policy = egress_guard_record(auth_route_contract=guard_route)
                else:
                    if type(expected_attempt_binding) is not EgressAttemptBindingV3:
                        raise EgressGuardError("e4 egress attempt binding is unavailable")
                    policy = dormant_e4_egress_guard_record(
                        auth_route_contract=guard_route
                    )
                host_socket = policy["host_socket"]
                if type(host_socket) is not dict:  # pragma: no cover - record invariant
                    raise EgressGuardError("egress guard limits are unavailable")
                validation_values = {
                    "value": receipt,
                    "expected_binding": expected_attempt_binding,
                    "expected_policy_digest": str(policy["self_digest"]),
                    "expected_limits": {
                        field: host_socket[field] for field in RECEIPT_LIMIT_FIELDS
                    },
                }
                if e4_context is None:
                    validate_egress_receipt_v2(**validation_values)
                else:
                    validate_e4_egress_receipt_v3(**validation_values)
            except (EgressGuardError, EgressReceiptError) as error:
                receipt_error = EgressGuardError(str(error))
            try:
                if not self._valid_live_evidence_root(evidence_root):
                    raise EgressReceiptError("receipt persistence failed")
                if type(receipt) is not dict:
                    raise EgressReceiptError("receipt persistence failed")
                if e4_context is None:
                    receipt_path, _receipt_digest = persist_egress_receipt_v2(
                        evidence_root, receipt
                    )
                else:
                    receipt_path, _receipt_digest = persist_egress_receipt_v3(
                        evidence_root, receipt
                    )
            except Exception:
                detail_bytes = b"receipt persistence failed"
                (
                    failure_stage,
                    _failure_code,
                    failure_summary,
                    failure_retryable,
                ) = _failure_fields(
                    stderr=detail_bytes,
                    return_code=result.return_code,
                    launch_error=True,
                )
                return persist_result(
                    replace(
                        result,
                        stderr=detail_bytes,
                        failure_domain="infra",
                        failure_stage=failure_stage,
                        failure_code="receipt_persistence_failed",
                        failure_summary_digest=failure_summary,
                        failure_retryable=failure_retryable,
                        egress_receipt=None,
                        egress_receipt_path=None,
                    )
                )
            if close_error is not None or receipt_error is not None:
                detail = "egress guard receipt was not closed and validated"
                failure_stage, failure_code, failure_summary, failure_retryable = _failure_fields(
                    stderr=(result.stderr + (detail + "\n").encode())[-self.max_stderr_bytes :],
                    return_code=result.return_code,
                    launch_error=True,
                )
                return persist_result(
                    replace(
                        result,
                        stderr=(result.stderr + (detail + "\n").encode())[-self.max_stderr_bytes :],
                        failure_domain="infra",
                        failure_stage=failure_stage,
                        failure_code=failure_code or "egress_receipt_invalid",
                        failure_summary_digest=failure_summary,
                        failure_retryable=failure_retryable,
                        egress_receipt=None,
                        egress_receipt_path=receipt_path,
                    )
                )
            return persist_result(
                replace(
                    result,
                    egress_receipt=None,
                    egress_receipt_path=receipt_path,
                )
            )

        try:
            supervisor = Path(__file__).with_name("process_supervisor.py")
            if live_bridge:
                if self.sandboxed is not True:
                    raise AdapterError(
                        "authorized live adapter requires the OS-level sandbox"
                    )
                if e4_context is None:
                    expected_attempt_binding = _validated_active_attempt_binding(permit)
                    approved = permit.boundary.get("approved_argv")
                    if type(approved) is not tuple or tuple(command) != approved:
                        raise AdapterError("adapter argv is not bound to the live permit")
                else:
                    expected_attempt_binding = e4_context.attempt_binding
            if self.sandboxed:
                try:
                    if live_bridge:
                        runtime = validate_live_bridge_argv(
                            command,
                            approved_executable=command[0],
                            expected_entrypoint=Path(command[1]),
                        )
                        guard_route = runtime.auth_route_contract()
                        if declared_attempt_binding != expected_attempt_binding:
                            return self._attempt_binding_failure()
                        if e4_context is None:
                            if (
                                type(expected_attempt_binding)
                                is not EgressAttemptBinding
                                or expected_attempt_binding.auth_route_contract_digest
                                != guard_route["self_digest"]
                            ):
                                return self._attempt_binding_failure()
                            guard = HostEgressGuard(
                                Path(tempfile.mkdtemp(prefix="ghb-egress-"))
                                / "guard.sock",
                                auth_route_contract=guard_route,
                                attempt_binding=expected_attempt_binding,
                            )
                        else:
                            if (
                                type(expected_attempt_binding)
                                is not EgressAttemptBindingV3
                                or guard_route != e4_context.auth_route_contract
                                or expected_attempt_binding.auth_route_contract_digest
                                != guard_route["self_digest"]
                            ):
                                return self._attempt_binding_failure()
                            guard = E4HostEgressGuard(
                                Path(tempfile.mkdtemp(prefix="ghb-egress-e4-"))
                                / "guard.sock",
                                auth_route_contract=guard_route,
                                attempt_binding=expected_attempt_binding,
                            )
                        guard.start()
                    command = build_sandbox_argv(
                        command,
                        workspace=workspace,
                        egress_guard=(
                            guard.binding(proxy_port=EGRESS_GUARD_PROXY_PORT)
                            if guard is not None
                            else None
                        ),
                    )
                except (BridgeError, SandboxError, EgressGuardError) as error:
                    stderr = str(error).encode()
                    fields = _failure_fields(
                        stderr=stderr,
                        return_code=None,
                        launch_error=True,
                    )
                    return finish(AgentRun(None, False, b"", stderr, 0, None, "infra", *fields, invocation_started=False))
            if e4_context is not None:
                mark_invocation_started(
                    root=e4_context.ledger_root,
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_phase="canary",
                    attempt_ordinal=1,
                )
            process = subprocess.Popen(
                (sys.executable, str(supervisor), "--", *command),
                cwd=workspace,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
        except OSError as error:
            stderr = str(error).encode()
            fields = _failure_fields(
                stderr=stderr,
                return_code=None,
                launch_error=True,
            )
            return finish(
                AgentRun(
                    None,
                    False,
                    b"",
                    stderr,
                    0,
                    None,
                    "infra",
                    *fields,
                    invocation_started=e4_context is not None,
                )
            )
        timed_out = False
        overflow = False
        buffers = {"stdout": bytearray(), "stderr": bytearray()}
        limits = {"stdout": self.max_stdout_bytes, "stderr": self.max_stderr_bytes}
        streams = {
            process.stdout: "stdout",
            process.stderr: "stderr",
        }
        selector = selectors.DefaultSelector()
        for stream, name in streams.items():
            if stream is None:  # pragma: no cover - Popen contract
                continue
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, name)
        pending_prompt = memoryview(prompt)
        prompt_offset = 0
        if process.stdin is not None:
            os.set_blocking(process.stdin.fileno(), False)
            if pending_prompt:
                selector.register(process.stdin, selectors.EVENT_WRITE, "stdin")
            else:
                process.stdin.close()
        try:
            deadline = time.monotonic() + timeout_seconds
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    self._terminate(process)
                    break
                events = selector.select(min(remaining, 0.1))
                if not events:
                    if process.poll() is not None:
                        # Continue draining EOF from both pipes.
                        continue
                    continue
                for key, _ in events:
                    stream = key.fileobj
                    name = key.data
                    if name == "stdin":
                        try:
                            written = os.write(
                                stream.fileno(),
                                pending_prompt[prompt_offset : prompt_offset + 65536],
                            )
                        except (BrokenPipeError, OSError):
                            written = 0
                        if written:
                            prompt_offset += written
                        if not written or prompt_offset >= len(pending_prompt):
                            selector.unregister(stream)
                            try:
                                stream.close()
                            except OSError:
                                pass
                        continue
                    try:
                        chunk = os.read(stream.fileno(), 65536)
                    except BlockingIOError:
                        continue
                    except OSError:
                        chunk = b""
                    if not chunk:
                        selector.unregister(stream)
                        continue
                    room = limits[name] + 1 - len(buffers[name])
                    if room > 0:
                        buffers[name].extend(chunk[:room])
                    if len(buffers[name]) > limits[name]:
                        overflow = True
                        self._terminate(process)
                        break
                if timed_out or overflow:
                    break
                if process.poll() is not None:
                    stdin_key = next(
                        (key for key in selector.get_map().values() if key.data == "stdin"),
                        None,
                    )
                    if stdin_key is not None:
                        selector.unregister(stdin_key.fileobj)
                        try:
                            stdin_key.fileobj.close()
                        except OSError:
                            pass
            if timed_out or overflow:
                # The process group is already terminated.  Drain only the
                # bounded prefix; never call communicate() after unbounded
                # output has been observed.
                for key in list(selector.get_map().values()):
                    stream = key.fileobj
                    name = key.data
                    if name == "stdin":
                        selector.unregister(stream)
                        try:
                            stream.close()
                        except OSError:
                            pass
                        continue
                    while len(buffers[name]) <= limits[name]:
                        try:
                            chunk = os.read(stream.fileno(), 65536)
                        except (BlockingIOError, OSError):
                            break
                        if not chunk:
                            break
                        room = limits[name] + 1 - len(buffers[name])
                        buffers[name].extend(chunk[:room])
                        if len(buffers[name]) > limits[name]:
                            break
        finally:
            selector.close()
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
            if process.poll() is None:
                self._terminate(process)
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._terminate(process)
        stdout = bytes(buffers["stdout"][: self.max_stdout_bytes])
        stderr = bytes(buffers["stderr"][: self.max_stderr_bytes])
        wall_ms = int((time.monotonic() - started) * 1000)
        over_limit = overflow or len(buffers["stdout"]) > self.max_stdout_bytes or len(buffers["stderr"]) > self.max_stderr_bytes
        if timed_out:
            fields = _failure_fields(
                stderr=stderr,
                return_code=None,
                timed_out=True,
            )
            return finish(AgentRun(None, True, stdout, stderr, wall_ms, None, "candidate", *fields, invocation_started=True))
        if over_limit:
            fields = _failure_fields(
                stderr=stderr,
                return_code=process.returncode,
                overflow=True,
            )
            return finish(AgentRun(process.returncode, False, stdout, stderr, wall_ms, None, "candidate", *fields, invocation_started=True, stderr_overflow=(len(buffers["stderr"]) > self.max_stderr_bytes)))
        return_code = process.returncode
        failure = None if return_code == 0 else "candidate"
        fields = _failure_fields(
            stderr=stderr,
            return_code=return_code,
        )
        return finish(AgentRun(
            return_code,
            False,
            stdout,
            stderr,
            wall_ms,
            _token_usage(stdout),
            failure,
            *fields,
            invocation_started=True,
            stderr_overflow=False,
        ))


class AuthorizedCommandAdapter:
    """Adapter wrapper only constructible with a validated live permit."""

    __slots__ = (
        "_delegate",
        "_permit",
        "_argv",
        "_execution_state",
        "_execution_lock",
        "_sealed",
    )

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError("AuthorizedCommandAdapter is final")

    def __setattr__(self, name: str, value: object) -> None:
        if getattr(self, "_sealed", False):
            raise AdapterError("AuthorizedCommandAdapter is immutable")
        object.__setattr__(self, name, value)

    def __init__(self, delegate: CommandAdapter, permit: object) -> None:
        if type(permit) is not LiveRunPermit:
            raise AdapterError("a sealed LiveRunPermit is required")
        try:
            permit._validate()
        except Exception as error:
            raise AdapterError("live permit integrity check failed") from error
        approved = permit.boundary.get("approved_argv")
        if type(delegate) is not CommandAdapter:
            raise AdapterError("authorized adapter requires CommandAdapter")
        if delegate.sandboxed is not True:
            raise AdapterError("authorized adapter requires the OS-level sandbox")
        if delegate.allowed_environment != frozenset():
            raise AdapterError("live Stage-D adapter environment allowlist must be empty")
        if not isinstance(approved, (list, tuple)) or tuple(delegate.argv) != tuple(approved):
            raise AdapterError("adapter argv is not bound to the live permit")
        self._delegate = delegate
        self._permit = permit
        self._argv = delegate.argv
        self._execution_state = _LiveExecutionState()
        self._execution_lock = threading.RLock()
        self._sealed = True

    @property
    def permit(self) -> LiveRunPermit:
        return self._permit

    @property
    def argv(self) -> tuple[str, ...]:
        return self._argv

    def _begin_live_execution(
        self, *, phase: str, source_root: Path, evidence_root: Path
    ) -> None:
        """Arm the adapter exactly once after rechecking the live boundary.

        Construction alone never authorizes execution.  The coordinator (or
        the transport-canary entry point) must call this method immediately
        before the first delegate launch.  The persistent permit registry is
        consumed here, not in a caller-controlled wrapper, so a direct
        ``adapter.run`` cannot bypass the phase gate.
        """

        if phase not in {"canary", "screen", "formal"}:
            raise AdapterError("invalid live execution phase")
        with self._execution_lock:
            state = self._execution_state
            if state.armed:
                raise AdapterError("live adapter has already been armed")
            if not isinstance(source_root, Path) or not source_root.is_absolute():
                raise AdapterError("live source root must be an absolute path")
            evidence_fd = -1
            try:
                if type(evidence_root) is not _PATH_TYPE:
                    raise EgressReceiptError("safe directory open failed")
                evidence_fd, evidence_identity = open_safe_directory(evidence_root)
                if stat.S_IMODE(os.fstat(evidence_fd).st_mode) != 0o700:
                    raise EgressReceiptError("safe directory open failed")
            except EgressReceiptError as error:
                raise AdapterError("live evidence root is invalid") from error
            finally:
                if evidence_fd >= 0:
                    os.close(evidence_fd)
            expected_root = self._permit.boundary.get("source_root")
            if not isinstance(expected_root, str) or Path(expected_root).resolve() != source_root.resolve():
                raise AdapterError("live source root is not bound to the permit")
            if self._permit.boundary.get("authorization_phase") != phase:
                raise AdapterError("live permit phase does not match execution phase")
            try:
                assert_benchmark_tree_unchanged(source_root, self._permit.source_commit)
                if stage_d_source_digest(source_root) != self._permit.stage_d_source_digest:
                    raise AdapterError("live Stage-D source digest drifted before execution")
                approved_executable = self._permit.boundary.get("approved_executable")
                outer_digest = self._permit.boundary.get("outer_executable_digest")
                if not isinstance(approved_executable, str) or not isinstance(outer_digest, str):
                    raise AdapterError("live outer executable binding is missing")
                if digest_codex_binary(Path(approved_executable)) != outer_digest:
                    raise AdapterError("live outer executable digest drifted before execution")
                from .live_boundary import consume_live_permit

                consume_live_permit(self._permit, phase=phase)
            except AdapterError:
                raise
            except Exception as error:
                raise AdapterError("live execution start validation failed") from error
            object.__setattr__(
                self,
                "_execution_state",
                _LiveExecutionState(
                    armed=True,
                    phase=phase,
                    max_calls={"canary": 1, "screen": 40, "formal": 120}[phase],
                    source_root=source_root,
                    evidence_root=evidence_root,
                    evidence_root_identity=evidence_identity,
                ),
            )

    def run(self, request: AgentRequest) -> AgentRun:
        (
            trial_id,
            workspace,
            prompt,
            timeout_seconds,
            environment,
            _declared_attempt_binding,
            evidence_root,
        ) = _snapshot_agent_request(request)
        try:
            self._permit._validate()
        except Exception as error:
            raise AdapterError("live permit integrity drifted") from error
        approved = self._permit.boundary.get("approved_argv")
        if (
            type(self._delegate) is not CommandAdapter
            or tuple(self._delegate.argv) != self._argv
            or tuple(self._argv) != tuple(approved or ())
        ):
            raise AdapterError("authorized adapter delegate drifted")
        with self._execution_lock:
            state = self._execution_state
            if state.armed is not True:
                raise AdapterError("authorized adapter must be armed by its phase entry point")
            if state.calls >= state.max_calls:
                raise AdapterError("authorized adapter live call cap exhausted")
            try:
                if evidence_root != state.evidence_root:
                    raise AdapterError("live evidence root drifted")
                evidence_fd, evidence_identity = open_safe_directory(evidence_root)
                try:
                    if evidence_identity != state.evidence_root_identity:
                        raise AdapterError("live evidence root identity drifted")
                finally:
                    os.close(evidence_fd)
                assert_live_permit_active(self._permit)
                source_root = state.source_root
                if source_root is None:  # pragma: no cover - state invariant
                    raise AdapterError("live source root is missing")
                assert_benchmark_tree_unchanged(source_root, self._permit.source_commit)
                if stage_d_source_digest(source_root) != self._permit.stage_d_source_digest:
                    raise AdapterError("live Stage-D source digest drifted")
                approved_executable = self._permit.boundary.get("approved_executable")
                outer_digest = self._permit.boundary.get("outer_executable_digest")
                if not isinstance(approved_executable, str) or not isinstance(outer_digest, str):
                    raise AdapterError("live outer executable binding is missing")
                if digest_codex_binary(Path(approved_executable)) != outer_digest:
                    raise AdapterError("live outer executable digest drifted")
            except AdapterError:
                raise
            except Exception as error:
                raise AdapterError("live execution boundary recheck failed") from error
            attempt_binding = _derive_attempt_binding_from_permit(self._permit)
            object.__setattr__(self, "_execution_state", replace(state, calls=state.calls + 1))
        delegated_request = AgentRequest(
            trial_id=trial_id,
            workspace=workspace,
            prompt=prompt,
            timeout_seconds=timeout_seconds,
            environment=environment,
            attempt_binding=attempt_binding,
            evidence_root=state.evidence_root,
        )
        return self._delegate._run_authorized(
            delegated_request,
            permit=self._permit,
        )


__all__ = [
    "AdapterError",
    "AgentRequest",
    "AgentRun",
    "AuthorizedCommandAdapter",
    "CommandAdapter",
    "ZeroModelFakeAdapter",
    "run_e4_locked_adapter_v3",
]
