"""Fresh Bubblewrap case execution with fail-closed resource controls."""

from __future__ import annotations

import array
import errno
import hashlib
import json
import math
import os
import re
import signal
import socket
import stat
import subprocess
import threading
import time
import uuid
from collections.abc import Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass, field, fields, is_dataclass
from enum import Enum
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from calibration import rpc
from calibration.contract_io import digest_value
from calibration.host_broker import (
    BrokerContractError,
    BrokerExchange,
    BrokerRule,
    BrokerTransportFact,
    CaseIdentity,
    FormalHostBroker,
    FrozenBrokerPolicy,
    HostBrokerEvent,
    annotate_exchange_failure,
    build_case_identity,
)
from calibration.runtime_closure import RuntimeClosureError, build_bwrap_argv
from calibration.v2_authorities import (
    MaterializedEpisodeInputFact,
    MaterializedEpisodeInputs,
    RunnerSetupFile,
    build_materialized_input_fact,
    build_workspace_case_identity,
    capture_setup_file_facts,
    derive_setup_layout_digest,
)


_REGISTERED_OPERATIONS = frozenset(
    {
        "background_child",
        "broker_shaped_response",
        "calibration_episode_v2",
        "counter",
        "detached_background_child",
        "environment",
        "fd_visibility",
        "file_size_signal",
        "memory",
        "processes",
        "rlimit_readback",
        "second_response",
        "setup_fd_probe",
        "stderr",
        "stdout",
        "timeout",
        "visibility",
        "workspace_file_count",
        "workspace_single_file",
        "workspace_total",
    }
)
_RESOURCE_OPERATIONS = frozenset(
    {
        "file_size_signal",
        "memory",
        "processes",
        "stderr",
        "stdout",
        "timeout",
        "workspace_file_count",
        "workspace_single_file",
        "workspace_total",
    }
)
_RLIMIT_FIELDS = {
    "RLIMIT_AS": "address_space_bytes",
    "RLIMIT_CORE": "core_bytes",
    "RLIMIT_CPU": "cpu_seconds",
    "RLIMIT_FSIZE": "file_size_bytes",
    "RLIMIT_NOFILE": "open_files",
    "RLIMIT_NPROC": "processes",
}
_CANDIDATE_FACTS_PREFIX = b"CANDIDATE_FACTS\0"
_DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}\Z")


class SandboxContractError(ValueError):
    """A caller or lifecycle transition violates the public sandbox API."""

    def __init__(self, message: str, *, reason_code: str):
        super().__init__(message)
        self.reason_code = reason_code


def _contract_failure(
    reason_code: str,
    message: str,
) -> SandboxContractError:
    return SandboxContractError(message, reason_code=reason_code)


def _plain_json(value: object) -> object:
    try:
        return json.loads(rpc.canonical_json_bytes(value))
    except (rpc.RpcError, UnicodeError) as error:
        raise _contract_failure(
            "invalid_case_request",
            "CaseRequest payload must be data-only canonical JSON",
        ) from error


def _validate_request_payload(
    operation: str,
    payload: dict[str, object],
) -> None:
    if operation == "calibration_episode_v2":
        if set(payload) != {
            "authority_bindings",
            "case_id",
            "case_payload",
            "selected_treatment",
        }:
            raise _contract_failure(
                "invalid_case_request",
                "calibration payload must bind exact authority inputs",
            )
        bindings = payload["authority_bindings"]
        case_id = payload["case_id"]
        case_payload = payload["case_payload"]
        selected_treatment = payload["selected_treatment"]
        if (
            type(bindings) is not dict
            or set(bindings)
            != {"public_spec_digest", "treatment_bundle_digest"}
            or any(
                type(value) is not str
                or _DIGEST_RE.fullmatch(value) is None
                for value in bindings.values()
            )
            or type(case_id) is not str
            or re.fullmatch(r"K-[CO][0-9]{2}-[a-z0-9-]+", case_id) is None
            or type(case_payload) is not dict
            or not case_payload
            or type(selected_treatment) is not dict
            or set(selected_treatment)
            != {
                "arm",
                "treatment_bundle",
                "treatment_bundle_digest",
            }
            or type(selected_treatment["arm"]) is not str
            or not selected_treatment["arm"]
            or type(selected_treatment["treatment_bundle"]) is not dict
            or selected_treatment["treatment_bundle_digest"]
            != bindings["treatment_bundle_digest"]
        ):
            raise _contract_failure(
                "invalid_case_request",
                "calibration authority bindings are invalid",
            )
        return
    empty_operations = {
        "broker_shaped_response",
        "counter",
        "environment",
        "rlimit_readback",
        "second_response",
        "setup_fd_probe",
        "visibility",
    }
    if operation in empty_operations:
        expected: dict[str, str] = {}
    elif operation == "fd_visibility":
        expected = {"forbidden_fd": "positive_int"}
    elif operation in {"background_child", "detached_background_child"}:
        expected = {"delay_seconds": "positive_number"}
    elif operation in {
        "file_size_signal",
        "memory",
        "stderr",
        "stdout",
        "workspace_single_file",
        "workspace_total",
    }:
        expected = {"bytes": "positive_int"}
    elif operation in {"processes", "workspace_file_count"}:
        expected = {"count": "positive_int"}
    elif operation == "timeout":
        expected = {"seconds": "positive_number"}
    else:
        raise _contract_failure(
            "invalid_case_request",
            "operation has no registered payload schema",
        )
    if set(payload) != set(expected):
        raise _contract_failure(
            "invalid_case_request",
            "payload must have the exact registered fields",
        )
    for name, kind in expected.items():
        value = payload[name]
        if kind == "positive_int" and (
            type(value) is not int or value <= 0
        ):
            raise _contract_failure(
                "invalid_case_request",
                f"{name} must be a positive integer",
            )
        if kind == "positive_number" and (
            type(value) not in {int, float} or value <= 0
        ):
            raise _contract_failure(
                "invalid_case_request",
                f"{name} must be a positive number",
            )


def _request_value(request: CaseRequest) -> dict[str, object]:
    return {
        "operation": request.operation,
        "payload": dict(request.payload),
        "stateful_case_sequence": request.stateful_case_sequence,
    }


@dataclass(frozen=True, slots=True)
class CaseRequest:
    operation: str
    payload: Mapping[str, object] = field(default_factory=dict)
    stateful_case_sequence: bool = False

    def __post_init__(self) -> None:
        if type(self.operation) is not str or self.operation not in (
            _REGISTERED_OPERATIONS
        ):
            raise _contract_failure(
                "invalid_case_request",
                "operation must name one registered Task 3 case",
            )
        if type(self.stateful_case_sequence) is not bool:
            raise _contract_failure(
                "invalid_case_request",
                "stateful_case_sequence must be a boolean",
            )
        if self.stateful_case_sequence:
            raise _contract_failure(
                "stateful_case_sequence_not_supported",
                "Phase 1A permits one fresh namespace per case only",
            )
        if not isinstance(self.payload, Mapping):
            raise _contract_failure(
                "invalid_case_request",
                "payload must be a JSON object",
            )
        plain = _plain_json(dict(self.payload))
        if type(plain) is not dict:
            raise _contract_failure(
                "invalid_case_request",
                "payload must be a JSON object",
            )
        _validate_request_payload(self.operation, plain)
        object.__setattr__(self, "payload", MappingProxyType(plain))


@dataclass(frozen=True, slots=True)
class RpcCase:
    identity: CaseIdentity
    request: CaseRequest
    materialized_input_fact: MaterializedEpisodeInputFact

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, CaseIdentity)
            or not isinstance(self.request, CaseRequest)
            or not isinstance(
                self.materialized_input_fact,
                MaterializedEpisodeInputFact,
            )
        ):
            raise _contract_failure(
                "invalid_rpc_case",
                "RpcCase requires one Host identity, request and full input Fact",
            )
        expected = build_case_identity(
            generation=self.identity.generation,
            run_id=self.identity.run_id,
            case_id=self.identity.case_id,
            channel_mode="rpc",
        )
        if self.identity != expected:
            raise _contract_failure(
                "invalid_rpc_case",
                "RpcCase identity does not bind the RPC contract",
            )
        fact = self.materialized_input_fact
        if (
            fact.case_id != self.identity.case_id
            or fact.channel_mode != "rpc"
            or fact.rpc_request_digest != digest_value(
                _request_value(self.request)
            )
        ):
            raise _contract_failure(
                "invalid_rpc_case",
                "RpcCase identity, request and input Fact disagree",
            )
        if self.request.operation == "calibration_episode_v2":
            payload = self.request.payload
            bindings = payload["authority_bindings"]
            if (
                fact.public_spec_digest
                != bindings["public_spec_digest"]
                or fact.treatment_bundle_digest
                != bindings["treatment_bundle_digest"]
                or fact.case_id != payload["case_id"]
            ):
                raise _contract_failure(
                    "invalid_rpc_case",
                    "RpcCase Fact does not bind its authority payload",
                )

    @property
    def materialized_input_digest(self) -> str:
        return self.materialized_input_fact.materialized_input_digest


@dataclass(frozen=True, slots=True)
class BrokerProbeCase:
    identity: CaseIdentity
    probe_behavior: Literal[
        "clean_eof",
        "request_echo",
        "wait_for_case_request",
        "exit_nonzero",
        "partial_prefix",
    ]
    policy: FrozenBrokerPolicy
    entrypoint_id: Literal["broker_probe_v1"] = "broker_probe_v1"

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, CaseIdentity)
            or type(self.probe_behavior) is not str
            or not isinstance(self.policy, FrozenBrokerPolicy)
            or self.entrypoint_id != "broker_probe_v1"
        ):
            raise _contract_failure(
                "invalid_broker_probe_case",
                "BrokerProbeCase requires one fixed Host contract",
            )
        try:
            expected = build_case_identity(
                generation=self.identity.generation,
                run_id=self.identity.run_id,
                case_id=self.identity.case_id,
                channel_mode="broker",
                probe_behavior=self.probe_behavior,
                policy=self.policy,
            )
        except BrokerContractError as error:
            raise _contract_failure(
                "invalid_broker_probe_case",
                "BrokerProbeCase behavior or policy is invalid",
            ) from error
        if self.identity != expected:
            raise _contract_failure(
                "invalid_broker_probe_case",
                "BrokerProbeCase identity does not bind its Broker contract",
            )


@dataclass(frozen=True, slots=True)
class WorkspaceBrokerCase:
    identity: CaseIdentity
    entrypoint_id: Literal["workspace_candidate_v1"]
    setup_files: tuple[RunnerSetupFile, ...]
    materialized_input_fact: MaterializedEpisodeInputFact
    policy: FrozenBrokerPolicy

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, CaseIdentity)
            or self.identity.channel_mode != "broker"
            or self.entrypoint_id != "workspace_candidate_v1"
            or type(self.setup_files) is not tuple
            or not self.setup_files
            or any(
                not isinstance(item, RunnerSetupFile)
                for item in self.setup_files
            )
            or not isinstance(
                self.materialized_input_fact,
                MaterializedEpisodeInputFact,
            )
            or not isinstance(self.policy, FrozenBrokerPolicy)
        ):
            raise _contract_failure(
                "invalid_workspace_broker_case",
                "WorkspaceBrokerCase requires one fixed Host contract",
            )
        try:
            expected = build_workspace_case_identity(
                generation=self.identity.generation,
                run_id=self.identity.run_id,
                case_id=self.identity.case_id,
                policy=self.policy,
            )
        except (BrokerContractError, ValueError) as error:
            raise _contract_failure(
                "invalid_workspace_broker_case",
                "WorkspaceBrokerCase policy is invalid",
            ) from error
        if self.identity != expected:
            raise _contract_failure(
                "invalid_workspace_broker_case",
                "WorkspaceBrokerCase identity does not bind its policy",
            )
        fact = self.materialized_input_fact
        try:
            MaterializedEpisodeInputs(
                setup_files=self.setup_files,
                fact=fact,
            )
        except ValueError as error:
            raise _contract_failure(
                "invalid_workspace_broker_case",
                "Workspace runtime inputs do not match their full Fact",
            ) from error
        if (
            fact.case_id != self.identity.case_id
            or fact.channel_mode != "broker"
        ):
            raise _contract_failure(
                "invalid_workspace_broker_case",
                "Workspace Case identity and input Fact disagree",
            )

    @property
    def materialized_input_digest(self) -> str:
        return self.materialized_input_fact.materialized_input_digest


@dataclass(frozen=True, slots=True)
class ResourcePolicy:
    wall_seconds: int | float | None = None
    cpu_seconds: int | None = None
    address_space_bytes: int | None = None
    processes: int | None = None
    open_files: int | None = None
    file_size_bytes: int | None = None
    core_bytes: int | None = None
    stdout_bytes: int | None = None
    stderr_bytes: int | None = None
    tmp_bytes: int | None = None
    workspace_bytes: int | None = None
    workspace_files: int | None = None
    workspace_single_file_bytes: int | None = None
    memory_max_bytes: int | None = None
    tasks_max: int | None = None

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if value is None:
                continue
            if name == "wall_seconds":
                if (
                    type(value) not in {int, float}
                    or not math.isfinite(value)
                    or value <= 0
                ):
                    raise _contract_failure(
                        "invalid_resource_policy",
                        "wall_seconds must be a finite positive number",
                    )
                continue
            if type(value) is not int:
                raise _contract_failure(
                    "invalid_resource_policy",
                    f"{name} must be an integer",
                )
            minimum = 0 if name == "core_bytes" else 1
            if value < minimum:
                raise _contract_failure(
                    "invalid_resource_policy",
                    f"{name} is below its valid minimum",
                )


@dataclass(frozen=True, slots=True)
class SandboxFailure:
    origin: str
    reason_code: str
    detail: str = ""

    def __post_init__(self) -> None:
        if self.origin not in {"candidate", "kernel", "launcher", "runner"}:
            raise _contract_failure(
                "invalid_sandbox_failure",
                "failure origin is not trusted",
            )
        if type(self.reason_code) is not str or not self.reason_code:
            raise _contract_failure(
                "invalid_sandbox_failure",
                "failure reason must be a non-empty string",
            )
        if type(self.detail) is not str:
            raise _contract_failure(
                "invalid_sandbox_failure",
                "failure detail must be a string",
            )


class SandboxLifecycleError(RuntimeError):
    """A launched sandbox could not complete its trusted close handshake."""

    def __init__(self, failure: SandboxFailure):
        if not isinstance(failure, SandboxFailure):
            raise _contract_failure(
                "invalid_sandbox_failure",
                "lifecycle error requires a structured SandboxFailure",
            )
        self.failure = failure
        super().__init__(
            f"{failure.reason_code}: {failure.detail or failure.origin}"
        )


@dataclass(frozen=True, slots=True)
class SandboxExecution:
    result: object
    namespace_id: str
    failure: SandboxFailure | None
    stdout: bytes
    stderr: bytes
    resource_readback: Mapping[str, object]
    residual_processes: int
    channel_mode: Literal["rpc", "broker"]
    broker_transport_fact: BrokerTransportFact | None
    broker_events: tuple[HostBrokerEvent, ...]
    case_identity: CaseIdentity | None = None
    accepted_materialized_input_digest: str | None = None

    def __post_init__(self) -> None:
        if type(self.namespace_id) is not str or not self.namespace_id:
            raise _contract_failure(
                "invalid_sandbox_execution",
                "namespace identity is invalid",
            )
        if self.failure is not None and not isinstance(
            self.failure,
            SandboxFailure,
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "failure must be a structured SandboxFailure",
            )
        if type(self.stdout) is not bytes or type(self.stderr) is not bytes:
            raise _contract_failure(
                "invalid_sandbox_execution",
                "captured outputs must be bytes",
            )
        if not isinstance(self.resource_readback, Mapping):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "resource readback must be a mapping",
            )
        if type(self.residual_processes) is not int:
            raise _contract_failure(
                "invalid_sandbox_execution",
                "residual process count must be an integer",
            )
        if self.channel_mode not in {"rpc", "broker"}:
            raise _contract_failure(
                "invalid_sandbox_execution",
                "execution channel mode is invalid",
            )
        if (self.case_identity is None) != (
            self.accepted_materialized_input_digest is None
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "execution Case identity and accepted input digest must pair",
            )
        if self.case_identity is not None and (
            not isinstance(self.case_identity, CaseIdentity)
            or type(self.accepted_materialized_input_digest) is not str
            or _DIGEST_RE.fullmatch(
                self.accepted_materialized_input_digest
            )
            is None
            or self.case_identity.channel_mode != self.channel_mode
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "execution Case identity or accepted input digest is invalid",
            )
        if (
            self.broker_transport_fact is not None
            and not isinstance(
                self.broker_transport_fact,
                BrokerTransportFact,
            )
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "Broker transport fact is invalid",
            )
        if type(self.broker_events) is not tuple or any(
            not isinstance(event, HostBrokerEvent)
            for event in self.broker_events
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "Broker events are invalid",
            )
        if self.channel_mode == "rpc" and (
            self.broker_transport_fact is not None or self.broker_events
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "RPC execution cannot carry Broker observations",
            )


def _identity_value(identity: CaseIdentity) -> dict[str, str]:
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def _seal_value(value: object) -> object:
    if value is None or type(value) in {bool, int, float, str}:
        return value
    if type(value) is bytes:
        return {
            "digest": "sha256:" + hashlib.sha256(value).hexdigest(),
            "size": len(value),
        }
    if isinstance(value, Mapping):
        if any(type(key) is not str for key in value):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "execution seal mappings require string keys",
            )
        return {
            key: _seal_value(item)
            for key, item in value.items()
        }
    if type(value) in {list, tuple}:
        return [_seal_value(item) for item in value]
    if is_dataclass(value) and not isinstance(value, type):
        return {
            item.name: _seal_value(getattr(value, item.name))
            for item in fields(value)
        }
    raise _contract_failure(
        "invalid_sandbox_execution",
        "execution contains a value outside the canonical issuance seal",
    )


def _execution_seal(execution: SandboxExecution) -> str:
    return digest_value(
        {
            "accepted_materialized_input_digest": (
                execution.accepted_materialized_input_digest
            ),
            "broker_events": _seal_value(execution.broker_events),
            "broker_transport_fact": _seal_value(
                execution.broker_transport_fact
            ),
            "case_identity": (
                _identity_value(execution.case_identity)
                if execution.case_identity is not None
                else None
            ),
            "channel_mode": execution.channel_mode,
            "failure": _seal_value(execution.failure),
            "namespace_id": execution.namespace_id,
            "residual_processes": execution.residual_processes,
            "resource_readback": _seal_value(execution.resource_readback),
            "result": _seal_value(execution.result),
            "stderr": _seal_value(execution.stderr),
            "stdout": _seal_value(execution.stdout),
        }
    )


@dataclass(frozen=True, slots=True)
class SessionCloseFact:
    """Host-observed close handshake bound to one exact sandbox issuance."""

    case_identity: CaseIdentity
    namespace_id: str
    materialized_input_digest: str
    snapshot_done: bool
    snapshot_done_bytes_sent: int
    launcher_wait_completed: bool
    launcher_returncode: int | None
    stdout_join_completed: bool
    stderr_join_completed: bool
    launcher_stdout_join_completed: bool
    launcher_stderr_join_completed: bool
    cleanup_completed: bool
    body_exception: str | None
    details: tuple[str, ...]
    closed_clean: bool
    object_digest: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.case_identity, CaseIdentity)
            or type(self.namespace_id) is not str
            or not self.namespace_id
            or type(self.materialized_input_digest) is not str
            or _DIGEST_RE.fullmatch(self.materialized_input_digest) is None
            or any(
                type(value) is not bool
                for value in (
                    self.snapshot_done,
                    self.launcher_wait_completed,
                    self.stdout_join_completed,
                    self.stderr_join_completed,
                    self.launcher_stdout_join_completed,
                    self.launcher_stderr_join_completed,
                    self.cleanup_completed,
                    self.closed_clean,
                )
            )
            or type(self.snapshot_done_bytes_sent) is not int
            or self.snapshot_done_bytes_sent < 0
            or (
                self.launcher_returncode is not None
                and type(self.launcher_returncode) is not int
            )
            or (
                self.body_exception is not None
                and (
                    type(self.body_exception) is not str
                    or not self.body_exception
                )
            )
            or type(self.details) is not tuple
            or any(type(detail) is not str for detail in self.details)
            or type(self.object_digest) is not str
            or _DIGEST_RE.fullmatch(self.object_digest) is None
        ):
            raise _contract_failure(
                "invalid_session_close_fact",
                "SessionCloseFact fields are invalid",
            )
        if digest_value(_session_close_value(self)) != self.object_digest:
            raise _contract_failure(
                "invalid_session_close_fact",
                "SessionCloseFact digest does not verify",
            )


def _session_close_value(fact: SessionCloseFact) -> dict[str, object]:
    return {
        "body_exception": fact.body_exception,
        "case_identity": _identity_value(fact.case_identity),
        "cleanup_completed": fact.cleanup_completed,
        "closed_clean": fact.closed_clean,
        "details": list(fact.details),
        "launcher_returncode": fact.launcher_returncode,
        "launcher_stderr_join_completed": (
            fact.launcher_stderr_join_completed
        ),
        "launcher_stdout_join_completed": (
            fact.launcher_stdout_join_completed
        ),
        "launcher_wait_completed": fact.launcher_wait_completed,
        "materialized_input_digest": fact.materialized_input_digest,
        "namespace_id": fact.namespace_id,
        "snapshot_done": fact.snapshot_done,
        "snapshot_done_bytes_sent": fact.snapshot_done_bytes_sent,
        "stderr_join_completed": fact.stderr_join_completed,
        "stdout_join_completed": fact.stdout_join_completed,
    }


def _new_session_close_fact(**values: object) -> SessionCloseFact:
    unsigned = {
        **values,
        "case_identity": _identity_value(values["case_identity"]),
        "details": list(values["details"]),
    }
    return SessionCloseFact(
        **values,
        object_digest=digest_value(unsigned),
    )


@dataclass(frozen=True, slots=True)
class _ResolvedPolicy:
    wall_seconds: float
    cpu_seconds: int
    address_space_bytes: int
    processes: int
    open_files: int
    file_size_bytes: int
    core_bytes: int
    stdout_bytes: int
    stderr_bytes: int
    tmp_bytes: int
    workspace_bytes: int
    workspace_files: int
    workspace_single_file_bytes: int
    memory_max_bytes: int
    tasks_max: int

    @property
    def rlimits(self) -> dict[str, list[int]]:
        return {
            name: [
                int(getattr(self, field_name)),
                int(getattr(self, field_name)),
            ]
            for name, field_name in _RLIMIT_FIELDS.items()
        }


def _resolved_policy(
    closure: Mapping[str, object],
    overrides: ResourcePolicy | None,
) -> _ResolvedPolicy:
    try:
        output_limits = closure["output_limits"]
        rlimits = closure["rlimits"]
        scope = closure["systemd_scope"]
        properties = scope["properties"]
        maxima: dict[str, int | float] = {
            "wall_seconds": output_limits["wall_seconds"],
            "cpu_seconds": rlimits["RLIMIT_CPU"][0],
            "address_space_bytes": rlimits["RLIMIT_AS"][0],
            "processes": rlimits["RLIMIT_NPROC"][0],
            "open_files": rlimits["RLIMIT_NOFILE"][0],
            "file_size_bytes": rlimits["RLIMIT_FSIZE"][0],
            "core_bytes": rlimits["RLIMIT_CORE"][0],
            "stdout_bytes": output_limits["stdout_bytes"],
            "stderr_bytes": output_limits["stderr_bytes"],
            "tmp_bytes": closure["tmp_bytes"],
            "workspace_bytes": closure["workspace_bytes"],
            "workspace_files": closure["workspace_files"],
            "workspace_single_file_bytes": closure[
                "workspace_single_file_bytes"
            ],
            "memory_max_bytes": properties["MemoryMax"],
            "tasks_max": properties["TasksMax"],
        }
    except (KeyError, TypeError) as error:
        raise _contract_failure(
            "invalid_runtime_closure",
            "Runtime Closure resource fields are invalid",
        ) from error
    supplied = overrides or ResourcePolicy()
    values: dict[str, int | float] = {}
    for name, maximum in maxima.items():
        selected = getattr(supplied, name)
        if selected is None:
            selected = maximum
        if selected > maximum:
            raise _contract_failure(
                "resource_policy_may_only_tighten",
                f"{name} exceeds the frozen Runtime Closure",
            )
        values[name] = selected
    if values["workspace_single_file_bytes"] > values["workspace_bytes"]:
        raise _contract_failure(
            "invalid_resource_policy",
            "single-file Workspace limit exceeds total Workspace limit",
        )
    return _ResolvedPolicy(
        wall_seconds=float(values["wall_seconds"]),
        cpu_seconds=int(values["cpu_seconds"]),
        address_space_bytes=int(values["address_space_bytes"]),
        processes=int(values["processes"]),
        open_files=int(values["open_files"]),
        file_size_bytes=int(values["file_size_bytes"]),
        core_bytes=int(values["core_bytes"]),
        stdout_bytes=int(values["stdout_bytes"]),
        stderr_bytes=int(values["stderr_bytes"]),
        tmp_bytes=int(values["tmp_bytes"]),
        workspace_bytes=int(values["workspace_bytes"]),
        workspace_files=int(values["workspace_files"]),
        workspace_single_file_bytes=int(
            values["workspace_single_file_bytes"]
        ),
        memory_max_bytes=int(values["memory_max_bytes"]),
        tasks_max=int(values["tasks_max"]),
    )


class _PipeCapture:
    def __init__(self, pipe, limit: int):
        self._pipe = pipe
        self._limit = limit
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self.exceeded = threading.Event()
        self._thread = threading.Thread(target=self._read, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _read(self) -> None:
        while True:
            chunk = self._pipe.read(64 * 1024)
            if not chunk:
                return
            with self._lock:
                remaining = max(0, self._limit - len(self._buffer))
                self._buffer.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    self.exceeded.set()

    def value(self) -> bytes:
        with self._lock:
            return bytes(self._buffer)

    def join(self) -> bool:
        self._thread.join(timeout=2)
        complete = not self._thread.is_alive()
        if complete and not self._pipe.closed:
            self._pipe.close()
        return complete


def _replace_tmpfs_size(argv: list[str], destination: str, size: int) -> None:
    for index in range(len(argv) - 3):
        if argv[index : index + 4][0::2] == ["--size", "--tmpfs"] and (
            argv[index + 3] == destination
        ):
            argv[index + 1] = str(size)
            return
    raise _contract_failure(
        "invalid_runtime_closure",
        f"Runtime Closure lacks the {destination} tmpfs",
    )


def _freeze_runner_public_setup_mounts(
    argv: list[str],
    setup_files: tuple[RunnerSetupFile, ...],
) -> None:
    for setup_file in setup_files:
        expected = [
            "--file",
            str(setup_file.source_fd),
            setup_file.destination,
        ]
        matches = [
            index
            for index in range(len(argv) - 2)
            if argv[index : index + 3] == expected
        ]
        if len(matches) != 1:
            raise _contract_failure(
                "invalid_runtime_closure",
                "Workspace setup mount binding is missing or duplicated",
            )
        if setup_file.role == "runner_public":
            argv[matches[0]] = "--ro-bind-data"


def _receive_workspace_fd(
    channel: socket.socket,
    *,
    timeout: float,
) -> int:
    channel.settimeout(timeout)
    message, ancillary, _, _ = channel.recvmsg(
        64,
        socket.CMSG_SPACE(array.array("i").itemsize),
        socket.MSG_CMSG_CLOEXEC,
    )
    if message != b"WORKSPACE_FD":
        raise OSError(errno.EPROTO, "supervisor Workspace handshake failed")
    received: list[int] = []
    for level, kind, data in ancillary:
        if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
            values = array.array("i")
            values.frombytes(data[: values.itemsize])
            received.extend(values)
    if len(received) != 1:
        for descriptor in received:
            os.close(descriptor)
        raise OSError(errno.EPROTO, "supervisor sent an invalid Workspace FD")
    return received[0]


def _send_ready(
    channel: socket.socket,
    candidate_stdout_fd: int,
    candidate_stderr_fd: int,
    absolute_case_deadline: float,
) -> None:
    descriptors = array.array(
        "i",
        [candidate_stdout_fd, candidate_stderr_fd],
    )
    message = b"READY\0" + rpc.canonical_json_bytes(
        {"absolute_case_deadline": absolute_case_deadline}
    )
    sent = channel.sendmsg(
        [message],
        [(socket.SOL_SOCKET, socket.SCM_RIGHTS, descriptors)],
    )
    if sent != len(message):
        raise OSError(errno.EIO, "supervisor READY handshake failed")


def _systemd_property(unit: str, property_name: str) -> str:
    completed = subprocess.run(
        [
            "/usr/bin/systemctl",
            "--user",
            "show",
            unit,
            "-p",
            property_name,
            "--value",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=2,
    )
    if completed.returncode != 0 or completed.stderr:
        raise OSError(errno.ENOTSUP, "systemd scope readback failed")
    return completed.stdout.strip()


def _scope_readback(
    unit: str,
    policy: _ResolvedPolicy,
) -> tuple[Mapping[str, object], Path]:
    memory = _systemd_property(unit, "MemoryMax")
    tasks = _systemd_property(unit, "TasksMax")
    control_group = _systemd_property(unit, "ControlGroup")
    active = _systemd_property(unit, "ActiveState")
    if (
        memory != str(policy.memory_max_bytes)
        or tasks != str(policy.tasks_max)
        or active != "active"
    ):
        raise OSError(errno.ENOTSUP, "systemd scope property mismatch")
    if (
        not control_group.startswith("/")
        or "\x00" in control_group
        or ".." in Path(control_group).parts
    ):
        raise OSError(errno.ENOTSUP, "systemd returned an unsafe cgroup path")
    cgroup = Path("/sys/fs/cgroup") / control_group.lstrip("/")
    if not cgroup.is_dir() or not (cgroup / "cgroup.procs").is_file():
        raise OSError(errno.ENOTSUP, "cgroup v2 scope path is unavailable")
    return (
        MappingProxyType(
            {
                "ActiveState": active,
                "ControlGroup": control_group,
                "MemoryMax": int(memory),
                "TasksMax": int(tasks),
            }
        ),
        cgroup,
    )


def _cgroup_pids(cgroup: Path | None) -> set[int]:
    if cgroup is None:
        raise OSError(errno.ENOTSUP, "cgroup v2 path is unavailable")
    try:
        lines = (cgroup / "cgroup.procs").read_text(encoding="ascii").split()
    except (OSError, UnicodeError) as error:
        raise OSError(
            errno.ENOTSUP,
            "cgroup v2 process facts are unavailable",
        ) from error
    result: set[int] = set()
    for value in lines:
        if not value.isascii() or not value.isdigit():
            raise OSError(errno.ENOTSUP, "invalid cgroup process fact")
        result.add(int(value))
    return result


def _memory_events(cgroup: Path | None) -> Mapping[str, int]:
    if cgroup is None:
        raise OSError(errno.ENOTSUP, "cgroup v2 path is unavailable")
    try:
        lines = (cgroup / "memory.events").read_text(
            encoding="ascii"
        ).splitlines()
    except (OSError, UnicodeError) as error:
        raise OSError(
            errno.ENOTSUP,
            "cgroup v2 memory.events is unavailable",
        ) from error
    events: dict[str, int] = {}
    for line in lines:
        fields = line.split()
        if (
            len(fields) != 2
            or not fields[0].isascii()
            or not fields[0].replace("_", "").isalpha()
            or not fields[1].isascii()
            or not fields[1].isdigit()
            or fields[0] in events
        ):
            raise OSError(errno.ENOTSUP, "invalid cgroup memory.events")
        events[fields[0]] = int(fields[1])
    if not {"max", "oom", "oom_kill"}.issubset(events):
        raise OSError(errno.ENOTSUP, "incomplete cgroup memory.events")
    return MappingProxyType(events)


def _workspace_usage(root_fd: int) -> tuple[int, int]:
    readable = os.open(
        ".",
        os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
        dir_fd=root_fd,
    )
    count = 0
    largest = 0
    pending = [readable]
    try:
        while pending:
            directory = pending.pop()
            try:
                for name in os.listdir(directory):
                    metadata = os.stat(
                        name,
                        dir_fd=directory,
                        follow_symlinks=False,
                    )
                    count += 1
                    if stat.S_ISDIR(metadata.st_mode):
                        pending.append(
                            os.open(
                                name,
                                os.O_RDONLY
                                | os.O_DIRECTORY
                                | os.O_NOFOLLOW
                                | os.O_CLOEXEC,
                                dir_fd=directory,
                            )
                        )
                    elif stat.S_ISREG(metadata.st_mode):
                        largest = max(largest, metadata.st_size)
            finally:
                os.close(directory)
    except BaseException:
        for descriptor in pending:
            os.close(descriptor)
        raise
    return count, largest


class _SessionState(str, Enum):
    NEW = "NEW"
    ACTIVE = "ACTIVE"
    RAN = "RAN"
    CLOSED = "CLOSED"


@dataclass(frozen=True, slots=True)
class _ResidualCleanupFacts:
    ever_observed: bool
    final_count: int
    available: bool


class SandboxSession(AbstractContextManager["SandboxSession"]):
    """One fresh namespace and one Host-selected Candidate channel."""

    def __init__(
        self,
        case: RpcCase | BrokerProbeCase | WorkspaceBrokerCase,
        closure: Mapping[str, object],
        resource_policy: ResourcePolicy | None,
    ):
        if not isinstance(
            case,
            (RpcCase, BrokerProbeCase, WorkspaceBrokerCase),
        ):
            raise _contract_failure(
                "invalid_case_request",
                "fresh_case requires one registered Host Case",
            )
        if not isinstance(closure, Mapping):
            raise _contract_failure(
                "invalid_runtime_closure",
                "fresh_case requires a validated Runtime Closure",
            )
        if resource_policy is not None and not isinstance(
            resource_policy,
            ResourcePolicy,
        ):
            raise _contract_failure(
                "invalid_resource_policy",
                "resource_policy must be a ResourcePolicy",
            )
        self._case = case
        self._channel_mode: Literal["rpc", "broker"] = (
            "rpc" if isinstance(case, RpcCase) else "broker"
        )
        self._broker_exchange: BrokerExchange | None = None
        self._absolute_case_deadline: float | None = None
        self._closure = closure
        self._policy = _resolved_policy(closure, resource_policy)
        token = uuid.uuid4().hex[:12]
        self.namespace_id = f"ghb-{os.getpid():x}-{token}"
        self.scope_unit = f"{self.namespace_id}.scope"
        self.workspace_root_fd = -1
        self.scope_properties: Mapping[str, object] = MappingProxyType({})
        self._cgroup: Path | None = None
        self._baseline_pids: set[int] = set()
        self._memory_events_baseline: Mapping[str, int] | None = None
        self._memory_events_delta: Mapping[str, int] | None = None
        self._control: socket.socket | None = None
        self._rpc: socket.socket | None = None
        self._process: subprocess.Popen[bytes] | None = None
        self._stdout: _PipeCapture | None = None
        self._stderr: _PipeCapture | None = None
        self._launcher_stdout: _PipeCapture | None = None
        self._launcher_stderr: _PipeCapture | None = None
        self._setup_fd_number = -1
        self._state = _SessionState.NEW
        self._launch_failure: SandboxFailure | None = None
        self._candidate_returncode: int | None = None
        self._descendants_observed: bool | None = None
        self._cgroup_process_facts_available = True
        self._cgroup_residual_ever_observed = False
        self._snapshot_ready = False
        self._infrastructure_failure_exposed = False
        self._monitor_stop = threading.Event()
        self._resource_violation = threading.Event()
        self._monitor: threading.Thread | None = None
        self._issued_execution: SandboxExecution | None = None
        self._issued_execution_seal: str | None = None
        self._pending_snapshot: object | None = None
        self._pending_snapshot_seal: str | None = None
        self._close_fact: SessionCloseFact | None = None
        self._close_fact_seal: str | None = None
        self._closed_clean = False

    @property
    def state(self) -> str:
        return self._state.value

    @property
    def close_fact(self) -> SessionCloseFact | None:
        return self._close_fact

    @property
    def closed_clean(self) -> bool:
        return self._closed_clean

    @property
    def namespace_alive(self) -> bool:
        return (
            self._state in {_SessionState.ACTIVE, _SessionState.RAN}
            and self.workspace_root_fd >= 0
            and self._process is not None
            and self._process.poll() is None
        )

    @property
    def scope_alive(self) -> bool:
        if not self.namespace_alive:
            return False
        try:
            return _systemd_property(self.scope_unit, "ActiveState") == "active"
        except (OSError, subprocess.SubprocessError):
            return False

    def _issue_execution(
        self,
        execution: SandboxExecution,
    ) -> SandboxExecution:
        if self._issued_execution is not None:
            raise _contract_failure(
                "sandbox_execution_already_issued",
                "SandboxSession can issue one execution only",
            )
        self._issued_execution = execution
        self._issued_execution_seal = _execution_seal(execution)
        return execution

    def _require_issued_execution(
        self,
        execution: object,
    ) -> SandboxExecution:
        if (
            not isinstance(execution, SandboxExecution)
            or execution is not self._issued_execution
            or self._issued_execution_seal is None
            or _execution_seal(execution) != self._issued_execution_seal
        ):
            raise _contract_failure(
                "sandbox_execution_not_issued",
                "execution is not the exact unchanged Session issuance",
            )
        return execution

    def _bind_pending_snapshot(
        self,
        pending: object,
        seal: str,
    ) -> None:
        if self._state is not _SessionState.RAN:
            raise _contract_failure(
                "sandbox_snapshot_not_live",
                "pending Snapshot requires the live RAN Session",
            )
        if self._pending_snapshot is not None:
            raise _contract_failure(
                "sandbox_snapshot_already_issued",
                "SandboxSession can issue one pending Snapshot only",
            )
        if type(seal) is not str or _DIGEST_RE.fullmatch(seal) is None:
            raise _contract_failure(
                "sandbox_snapshot_not_issued",
                "pending Snapshot seal is invalid",
            )
        self._pending_snapshot = pending
        self._pending_snapshot_seal = seal

    def _require_pending_snapshot_slot(self) -> None:
        if self._pending_snapshot is not None:
            raise _contract_failure(
                "sandbox_snapshot_already_issued",
                "SandboxSession can issue one pending Snapshot only",
            )

    def _require_pending_snapshot(
        self,
        pending: object,
        seal: str,
    ) -> None:
        if (
            pending is not self._pending_snapshot
            or seal != self._pending_snapshot_seal
        ):
            raise _contract_failure(
                "sandbox_snapshot_not_issued",
                "pending Snapshot is not the exact Session issuance",
            )

    def _require_clean_close(
        self,
        execution: object,
    ) -> SessionCloseFact:
        self._require_issued_execution(execution)
        fact = self._close_fact
        if (
            self._state is not _SessionState.CLOSED
            or not self._closed_clean
            or not isinstance(fact, SessionCloseFact)
            or not fact.closed_clean
            or fact.case_identity != self._case.identity
            or fact.namespace_id != self.namespace_id
            or fact.materialized_input_digest
            != execution.accepted_materialized_input_digest
            or digest_value(_session_close_value(fact))
            != fact.object_digest
            or self._close_fact_seal is None
            or digest_value(
                {
                    **_session_close_value(fact),
                    "object_digest": fact.object_digest,
                }
            )
            != self._close_fact_seal
        ):
            raise _contract_failure(
                "sandbox_close_not_clean",
                "Session close Fact is absent, dirty or changed",
            )
        return fact

    def __enter__(self) -> "SandboxSession":
        if self._state is not _SessionState.NEW:
            raise _contract_failure(
                "sandbox_session_not_new",
                "SandboxSession contexts are single-use",
            )
        self._state = _SessionState.ACTIVE
        try:
            self._launch()
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def _verify_materialized_inputs(self) -> None:
        if isinstance(self._case, RpcCase):
            accepted = self._case.materialized_input_fact
            recomputed = build_materialized_input_fact(
                case_id=self._case.identity.case_id,
                channel_mode="rpc",
                public_spec_digest=accepted.public_spec_digest,
                treatment_bundle_digest=(
                    accepted.treatment_bundle_digest
                ),
                files=(),
                rpc_request_digest=digest_value(
                    _request_value(self._case.request)
                ),
                setup_layout_digest=digest_value([]),
            )
            if recomputed != accepted:
                raise _contract_failure(
                    "materialized_input_digest_mismatch",
                    "RPC full input Fact changed before spawn",
                )
        elif isinstance(self._case, WorkspaceBrokerCase):
            for item in self._case.setup_files:
                RunnerSetupFile(
                    source_fd=item.source_fd,
                    destination=item.destination,
                    executable=item.executable,
                    role=item.role,
                    source_authority_role=item.source_authority_role,
                    source_digest=item.source_digest,
                )
            files = capture_setup_file_facts(
                self._case.setup_files,
                require_launch_offset=True,
            )
            accepted = self._case.materialized_input_fact
            recomputed = build_materialized_input_fact(
                case_id=self._case.identity.case_id,
                channel_mode="broker",
                public_spec_digest=accepted.public_spec_digest,
                treatment_bundle_digest=(
                    accepted.treatment_bundle_digest
                ),
                files=files,
                rpc_request_digest=None,
                setup_layout_digest=derive_setup_layout_digest(
                    self._case.setup_files
                ),
            )
            if recomputed != accepted:
                raise _contract_failure(
                    "materialized_input_digest_mismatch",
                    "Workspace full input Fact changed before spawn",
                )

    def _launch(self) -> None:
        self._verify_materialized_inputs()
        module_root = Path(__file__).resolve().parent
        supervisor_source = module_root / "sandbox_supervisor.py"
        rpc_source = module_root / "rpc.py"
        setup_fds: list[int] = []
        control_host: socket.socket | None = None
        control_child: socket.socket | None = None
        rpc_host: socket.socket | None = None
        rpc_child: socket.socket | None = None
        candidate_stdout_read = -1
        candidate_stdout_write = -1
        candidate_stderr_read = -1
        candidate_stderr_write = -1
        try:
            supervisor_fd = os.open(
                supervisor_source,
                os.O_RDONLY | os.O_CLOEXEC,
            )
            setup_fds.append(supervisor_fd)
            rpc_file_fd = os.open(rpc_source, os.O_RDONLY | os.O_CLOEXEC)
            setup_fds.append(rpc_file_fd)
            self._setup_fd_number = supervisor_fd
            control_host, control_child = socket.socketpair(
                socket.AF_UNIX,
                socket.SOCK_SEQPACKET,
            )
            rpc_host, rpc_child = socket.socketpair()
            candidate_stdout_read, candidate_stdout_write = os.pipe2(
                os.O_CLOEXEC
            )
            candidate_stderr_read, candidate_stderr_write = os.pipe2(
                os.O_CLOEXEC
            )
            rlimits_json = rpc.canonical_json_bytes(
                self._policy.rlimits
            ).decode("ascii")
            candidate_env_json = rpc.canonical_json_bytes(
                self._closure["environment"]
            ).decode("utf-8")
            supervisor_args = [
                "-I",
                "-S",
                "/runner-public/sandbox_supervisor.py",
                "--supervisor",
                "--channel-mode",
                self._channel_mode,
                "--control-fd",
                str(control_child.fileno()),
                "--rpc-fd",
                str(rpc_child.fileno()),
                "--setup-fd",
                str(supervisor_fd),
                "--rlimits-json",
                rlimits_json,
                "--candidate-env-json",
                candidate_env_json,
            ]
            if isinstance(self._case, BrokerProbeCase):
                supervisor_args.extend(
                    [
                        "--probe-behavior",
                        self._case.probe_behavior,
                    ]
                )
            elif isinstance(self._case, WorkspaceBrokerCase):
                workspace_setup_json = rpc.canonical_json_bytes(
                    [
                        {
                            "destination": item.destination,
                            "executable": item.executable,
                            "role": item.role,
                            "source_authority_role": (
                                item.source_authority_role
                            ),
                        }
                        for item in self._case.setup_files
                    ]
                ).decode("utf-8")
                supervisor_args.extend(
                    [
                        "--entrypoint-id",
                        self._case.entrypoint_id,
                        "--workspace-setup-json",
                        workspace_setup_json,
                    ]
                )
            case_setup_files = (
                tuple(
                    (
                        item.source_fd,
                        item.destination,
                        item.executable,
                    )
                    for item in self._case.setup_files
                )
                if isinstance(self._case, WorkspaceBrokerCase)
                else ()
            )
            bwrap_argv = build_bwrap_argv(
                self._closure,
                setup_files=(
                    (
                        supervisor_fd,
                        "/runner-public/sandbox_supervisor.py",
                        False,
                    ),
                    (rpc_file_fd, "/runner-public/rpc.py", False),
                    *case_setup_files,
                ),
                command_args=tuple(supervisor_args),
                candidate_inherited_fds=(
                    0,
                    1,
                    2,
                    rpc_child.fileno(),
                ),
                task_rpc_fd=rpc_child.fileno(),
            )
            if isinstance(self._case, WorkspaceBrokerCase):
                _freeze_runner_public_setup_mounts(
                    bwrap_argv,
                    self._case.setup_files,
                )
            _replace_tmpfs_size(
                bwrap_argv,
                "/tmp",
                self._policy.tmp_bytes,
            )
            _replace_tmpfs_size(
                bwrap_argv,
                "/workspace",
                self._policy.workspace_bytes,
            )
            scope_argv = [
                "/usr/bin/systemd-run",
                "--user",
                "--scope",
                "--quiet",
                f"--unit={self.scope_unit}",
                "-p",
                f"MemoryMax={self._policy.memory_max_bytes}",
                "-p",
                f"TasksMax={self._policy.tasks_max}",
                "--",
                *bwrap_argv,
            ]
            pass_fds = (
                control_child.fileno(),
                rpc_child.fileno(),
                supervisor_fd,
                rpc_file_fd,
                *(
                    tuple(
                        item.source_fd
                        for item in self._case.setup_files
                    )
                    if isinstance(self._case, WorkspaceBrokerCase)
                    else ()
                ),
            )
            self._verify_materialized_inputs()
            process = subprocess.Popen(
                scope_argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                close_fds=True,
                pass_fds=pass_fds,
                start_new_session=True,
            )
            self._process = process
            if process.stdout is None or process.stderr is None:
                raise OSError(errno.EIO, "launcher output pipes unavailable")
            self._stdout = _PipeCapture(
                os.fdopen(candidate_stdout_read, "rb", buffering=0),
                self._policy.stdout_bytes,
            )
            candidate_stdout_read = -1
            self._stderr = _PipeCapture(
                os.fdopen(candidate_stderr_read, "rb", buffering=0),
                self._policy.stderr_bytes,
            )
            candidate_stderr_read = -1
            self._launcher_stdout = _PipeCapture(
                process.stdout,
                self._policy.stdout_bytes,
            )
            self._launcher_stderr = _PipeCapture(
                process.stderr,
                self._policy.stderr_bytes,
            )
            self._stdout.start()
            self._stderr.start()
            self._launcher_stdout.start()
            self._launcher_stderr.start()
            control_child.close()
            control_child = None
            rpc_child.close()
            rpc_child = None
            for descriptor in setup_fds:
                os.close(descriptor)
            setup_fds.clear()
            self.workspace_root_fd = _receive_workspace_fd(
                control_host,
                timeout=4,
            )
            self.scope_properties, self._cgroup = _scope_readback(
                self.scope_unit,
                self._policy,
            )
            self._memory_events_baseline = _memory_events(self._cgroup)
            self._baseline_pids = _cgroup_pids(self._cgroup)
            self._absolute_case_deadline = (
                time.monotonic() + self._policy.wall_seconds
            )
            _send_ready(
                control_host,
                candidate_stdout_write,
                candidate_stderr_write,
                self._absolute_case_deadline,
            )
            os.close(candidate_stdout_write)
            candidate_stdout_write = -1
            os.close(candidate_stderr_write)
            candidate_stderr_write = -1
            self._control = control_host
            control_host = None
            self._rpc = rpc_host
            rpc_host = None
        except RuntimeClosureError as error:
            self._launch_failure = SandboxFailure(
                "launcher",
                "resource_control_unavailable",
                error.code,
            )
        except (
            OSError,
            subprocess.SubprocessError,
            SandboxContractError,
        ) as error:
            origin = "kernel" if isinstance(error, OSError) and (
                error.errno in {errno.ENODEV, errno.ENOTSUP}
            ) else "launcher"
            self._launch_failure = SandboxFailure(
                origin,
                "resource_control_unavailable",
                type(error).__name__,
            )
        finally:
            for descriptor in setup_fds:
                os.close(descriptor)
            for descriptor in (
                candidate_stdout_read,
                candidate_stdout_write,
                candidate_stderr_read,
                candidate_stderr_write,
            ):
                if descriptor >= 0:
                    os.close(descriptor)
            for channel in (
                control_child,
                rpc_child,
                control_host,
                rpc_host,
            ):
                if channel is not None:
                    channel.close()

    def _kill_candidate_processes(
        self,
        process_ids: set[int] | None = None,
    ) -> None:
        if process_ids is None:
            try:
                process_ids = (
                    _cgroup_pids(self._cgroup) - self._baseline_pids
                )
            except OSError:
                self._cgroup_process_facts_available = False
                return
        for process_id in process_ids:
            try:
                os.kill(process_id, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except PermissionError:
                self._cgroup_process_facts_available = False

    def _monitor_resources(self) -> None:
        while not self._monitor_stop.wait(0.01):
            violated = (
                (self._stdout is not None and self._stdout.exceeded.is_set())
                or (self._stderr is not None and self._stderr.exceeded.is_set())
            )
            try:
                count, largest = _workspace_usage(self.workspace_root_fd)
            except OSError:
                return
            if (
                count > self._policy.workspace_files
                or largest > self._policy.workspace_single_file_bytes
            ):
                violated = True
            if violated:
                self._resource_violation.set()
                self._kill_candidate_processes()

    def _wait_control(self, deadline: float) -> bytes:
        if self._control is None:
            return b""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return b""
        try:
            self._control.settimeout(remaining)
            return self._control.recv(4096)
        except (OSError, TimeoutError):
            return b""

    def _accept_candidate_facts(self, message: bytes) -> bool:
        if not message.startswith(_CANDIDATE_FACTS_PREFIX):
            return False
        encoded = message[len(_CANDIDATE_FACTS_PREFIX) :]
        try:
            facts = json.loads(encoded)
            if rpc.canonical_json_bytes(facts) != encoded:
                return False
        except (json.JSONDecodeError, rpc.RpcError, UnicodeError):
            return False
        if type(facts) is not dict or set(facts) != {
            "descendants_observed",
            "returncode",
        }:
            return False
        returncode = facts["returncode"]
        descendants_observed = facts["descendants_observed"]
        if (
            type(returncode) is not int
            or type(descendants_observed) is not bool
        ):
            return False
        self._candidate_returncode = returncode
        self._descendants_observed = descendants_observed
        return True

    def _cleanup_residuals(self) -> _ResidualCleanupFacts:
        ever_observed = False
        for _ in range(20):
            try:
                residual = (
                    _cgroup_pids(self._cgroup) - self._baseline_pids
                )
            except OSError:
                self._cgroup_process_facts_available = False
                return _ResidualCleanupFacts(
                    ever_observed=ever_observed,
                    final_count=0,
                    available=False,
                )
            if not residual:
                self._cgroup_residual_ever_observed |= ever_observed
                return _ResidualCleanupFacts(
                    ever_observed=ever_observed,
                    final_count=0,
                    available=True,
                )
            ever_observed = True
            self._kill_candidate_processes(residual)
            if not self._cgroup_process_facts_available:
                return _ResidualCleanupFacts(
                    ever_observed=True,
                    final_count=len(residual),
                    available=False,
                )
            time.sleep(0.01)
        try:
            final_residual = (
                _cgroup_pids(self._cgroup) - self._baseline_pids
            )
        except OSError:
            self._cgroup_process_facts_available = False
            return _ResidualCleanupFacts(
                ever_observed=True,
                final_count=0,
                available=False,
            )
        self._cgroup_residual_ever_observed = True
        return _ResidualCleanupFacts(
            ever_observed=True,
            final_count=len(final_residual),
            available=True,
        )

    def _execution(
        self,
        *,
        result: object = None,
        failure: SandboxFailure | None = None,
        residual_processes: int = 0,
    ) -> SandboxExecution:
        if (
            failure is not None
            and failure.origin == "candidate"
            and self._broker_exchange is not None
            and self._broker_exchange.transport_fact.failure_origin is None
        ):
            self._broker_exchange = annotate_exchange_failure(
                self._broker_exchange,
                failure_origin="candidate",
                reason_code=failure.reason_code,
            )
        if failure is not None and failure.origin in {
            "kernel",
            "launcher",
            "runner",
        }:
            self._infrastructure_failure_exposed = True
        stdout = self._stdout.value() if self._stdout is not None else b""
        stderr = self._stderr.value() if self._stderr is not None else b""
        readback = dict(self.scope_properties)
        if self._candidate_returncode is not None:
            readback["CandidateReturnCode"] = self._candidate_returncode
        if self._descendants_observed is not None:
            readback["DescendantsObserved"] = self._descendants_observed
        readback["CgroupProcessFactsAvailable"] = (
            self._cgroup_process_facts_available
        )
        readback["CgroupResidualEverObserved"] = (
            self._cgroup_residual_ever_observed
        )
        if self._memory_events_baseline is not None:
            readback["MemoryEventsBaseline"] = self._memory_events_baseline
        if self._memory_events_delta is not None:
            readback["MemoryEventsDelta"] = self._memory_events_delta
        broker_fact = (
            self._broker_exchange.transport_fact
            if self._broker_exchange is not None
            else None
        )
        broker_events = (
            self._broker_exchange.events
            if self._broker_exchange is not None
            else ()
        )
        accepted_digest = (
            self._case.materialized_input_digest
            if isinstance(self._case, (RpcCase, WorkspaceBrokerCase))
            else digest_value(
                {
                    "broker_probe": {
                        "case_id": self._case.identity.case_id,
                        "channel_contract_digest": (
                            self._case.identity.channel_contract_digest
                        ),
                        "generation": self._case.identity.generation,
                        "run_id": self._case.identity.run_id,
                    }
                }
            )
        )
        return SandboxExecution(
            result=result,
            namespace_id=self.namespace_id,
            failure=failure,
            stdout=stdout,
            stderr=stderr,
            resource_readback=MappingProxyType(readback),
            residual_processes=residual_processes,
            channel_mode=self._channel_mode,
            broker_transport_fact=broker_fact,
            broker_events=broker_events,
            case_identity=self._case.identity,
            accepted_materialized_input_digest=accepted_digest,
        )

    def run(self) -> SandboxExecution:
        if self._state is _SessionState.RAN:
            raise _contract_failure(
                "sandbox_session_already_run",
                "SandboxSession.run() is single-use",
            )
        if self._state is not _SessionState.ACTIVE:
            raise _contract_failure(
                "sandbox_session_not_active",
                "SandboxSession.run() requires an active context",
            )
        self._state = _SessionState.RAN
        return self._issue_execution(self._run_once())

    def _run_once(self) -> SandboxExecution:
        if self._launch_failure is not None:
            return self._execution(failure=self._launch_failure)
        if self._rpc is None or self._control is None:
            return self._execution(
                failure=SandboxFailure(
                    "launcher",
                    "resource_control_unavailable",
                    "missing_supervisor_channel",
                )
            )

        deadline = self._absolute_case_deadline
        if deadline is None:
            return self._execution(
                failure=SandboxFailure(
                    "runner",
                    "resource_control_unavailable",
                    "missing_absolute_case_deadline",
                )
            )
        startup_message = self._wait_control(deadline)
        if startup_message != b"CANDIDATE_STARTED":
            self._kill_candidate_processes()
            return self._execution(
                failure=SandboxFailure(
                    "launcher",
                    "resource_control_unavailable",
                    "candidate_start_handshake_failed",
                )
            )
        self._monitor = threading.Thread(
            target=self._monitor_resources,
            daemon=True,
        )
        self._monitor.start()
        response: object = None
        rpc_error: rpc.RpcError | None = None
        broker_error: BrokerContractError | None = None
        rpc_write_failure: SandboxFailure | None = None
        if isinstance(self._case, RpcCase):
            try:
                request = self._case.request
                outcome = rpc.send_one_frame(
                    self._rpc.fileno(),
                    {
                        "operation": request.operation,
                        "payload": dict(request.payload),
                        "runner_setup_fd": self._setup_fd_number,
                    },
                    absolute_deadline=deadline,
                    close_write=True,
                )
                if outcome.state == "peer_closed":
                    rpc_write_failure = SandboxFailure(
                        "candidate",
                        "rpc_protocol_error",
                        "request_peer_closed",
                    )
                    self._kill_candidate_processes()
                elif outcome.state == "timed_out":
                    rpc_write_failure = SandboxFailure(
                        "candidate",
                        "candidate_timeout",
                        "request_write_timed_out",
                    )
                    self._kill_candidate_processes()
                elif outcome.state == "host_transport_failed":
                    rpc_write_failure = SandboxFailure(
                        "runner",
                        "rpc_transport_failed",
                        "host_transport_failed",
                    )
                    self._kill_candidate_processes()
                else:
                    response = rpc.receive_one_frame(
                        self._rpc,
                        deadline=deadline,
                    )
            except OSError as error:
                rpc_write_failure = SandboxFailure(
                    "runner",
                    "rpc_transport_failed",
                    type(error).__name__,
                )
                self._kill_candidate_processes()
            except rpc.RpcError as error:
                rpc_error = error
                if (
                    error.reason_code == "frame_timeout"
                    and time.monotonic() >= deadline
                ):
                    self._resource_violation.set()
                self._kill_candidate_processes()
        else:
            broker: FormalHostBroker | None = None
            try:
                broker = FormalHostBroker(
                    declared_fd=self._rpc.fileno(),
                    identity=self._case.identity,
                    policy=self._case.policy,
                )
                self._broker_exchange = broker.serve_optional(deadline)
            except BrokerContractError as error:
                broker_error = error
                self._kill_candidate_processes()
            finally:
                if broker is not None:
                    broker.close()
            if (
                self._broker_exchange is not None
                and self._broker_exchange.transport_fact.failure_origin
                == "candidate"
            ):
                self._kill_candidate_processes()

        facts_message = self._wait_control(deadline + 2)
        facts_valid = self._accept_candidate_facts(facts_message)
        control_message = self._wait_control(deadline + 2)
        output_capture_complete = True
        if not facts_valid or control_message != b"CLEANED":
            self._kill_candidate_processes()
        else:
            self._snapshot_ready = True
        residual = self._cleanup_residuals()
        self._cgroup_residual_ever_observed |= residual.ever_observed
        if facts_valid and control_message == b"CLEANED":
            if self._stdout is not None:
                output_capture_complete &= self._stdout.join()
                if self._stdout.exceeded.is_set():
                    self._resource_violation.set()
            if self._stderr is not None:
                output_capture_complete &= self._stderr.join()
                if self._stderr.exceeded.is_set():
                    self._resource_violation.set()
        self._monitor_stop.set()
        if self._monitor is not None:
            self._monitor.join(timeout=2)
        try:
            count, largest = _workspace_usage(self.workspace_root_fd)
            if (
                count > self._policy.workspace_files
                or largest > self._policy.workspace_single_file_bytes
            ):
                self._resource_violation.set()
        except OSError:
            pass

        memory_events_available = True
        try:
            final_memory_events = _memory_events(self._cgroup)
            baseline_memory_events = self._memory_events_baseline
            if (
                baseline_memory_events is None
                or set(final_memory_events) != set(baseline_memory_events)
                or any(
                    final_memory_events[name]
                    < baseline_memory_events[name]
                    for name in final_memory_events
                )
            ):
                raise OSError(
                    errno.ENOTSUP,
                    "cgroup memory.events counters are inconsistent",
                )
            self._memory_events_delta = MappingProxyType(
                {
                    name: final_memory_events[name]
                    - baseline_memory_events[name]
                    for name in final_memory_events
                }
            )
        except OSError:
            memory_events_available = False

        if (
            not facts_valid
            or control_message != b"CLEANED"
            or not output_capture_complete
        ):
            return self._execution(
                failure=SandboxFailure(
                    "launcher",
                    "resource_control_unavailable",
                    "supervisor_cleanup_handshake_failed",
                ),
                residual_processes=residual.final_count,
            )
        if (
            not residual.available
            or not self._cgroup_process_facts_available
        ):
            return self._execution(
                failure=SandboxFailure(
                    "kernel",
                    "resource_control_unavailable",
                    "cgroup_process_fact_unavailable",
                ),
                residual_processes=residual.final_count,
            )
        if not memory_events_available:
            return self._execution(
                failure=SandboxFailure(
                    "kernel",
                    "resource_control_unavailable",
                    "memory_events_unavailable",
                ),
                residual_processes=residual.final_count,
            )
        if rpc_write_failure is not None:
            return self._execution(
                failure=rpc_write_failure,
                residual_processes=residual.final_count,
            )
        if residual.final_count:
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    "residual_candidate_processes",
                ),
                residual_processes=residual.final_count,
            )
        if residual.ever_observed:
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    "cgroup_descendants_observed",
                ),
                residual_processes=0,
            )
        if self._descendants_observed:
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    "descendant_processes_observed",
                )
            )
        if self._resource_violation.is_set():
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    "authoritative_host_limit",
                )
            )
        if self._memory_events_delta is not None and any(
            self._memory_events_delta.get(name, 0) > 0
            for name in ("max", "oom", "oom_kill", "oom_group_kill")
        ):
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    "memory_events_delta",
                )
            )
        if self._candidate_returncode in {
            -signal.SIGXCPU,
            -signal.SIGXFSZ,
        }:
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    "candidate_resource_signal",
                )
            )
        if isinstance(
            self._case,
            (BrokerProbeCase, WorkspaceBrokerCase),
        ):
            if broker_error is not None:
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_init_failed",
                        type(broker_error).__name__,
                    )
                )
            if self._broker_exchange is None:
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_init_failed",
                        "missing_broker_exchange",
                    )
                )
            broker_fact = self._broker_exchange.transport_fact
            if broker_fact.request_state == "timed_out" or (
                isinstance(self._case, BrokerProbeCase)
                and self._case.probe_behavior == "wait_for_case_request"
                and self._candidate_returncode not in {None, 0}
                and time.monotonic() >= deadline
            ):
                return self._execution(
                    failure=SandboxFailure(
                        "candidate",
                        "candidate_timeout",
                        broker_fact.reason_code or "frame_timeout",
                    )
                )
            if broker_fact.failure_origin == "candidate":
                return self._execution(
                    failure=SandboxFailure(
                        "candidate",
                        "broker_protocol_error",
                        broker_fact.reason_code or broker_fact.request_state,
                    )
                )
            if broker_fact.failure_origin == "runner":
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_transport_failed",
                        broker_fact.reason_code or broker_fact.request_state,
                    )
                )
            if self._candidate_returncode not in {None, 0}:
                return self._execution(
                    failure=SandboxFailure(
                        "candidate",
                        "candidate_nonzero_exit",
                        str(self._candidate_returncode),
                    )
                )
            return self._execution(result=self._broker_exchange.result)
        if rpc_error is not None:
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "rpc_protocol_error",
                    rpc_error.reason_code,
                )
            )
        if type(response) is not dict:
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "rpc_protocol_error",
                    "invalid_response_envelope",
                )
            )
        if set(response) == {"resource", "status"} and (
            response.get("status") == "resource_limit_exceeded"
        ):
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "resource_limit_exceeded",
                    str(response["resource"]),
                )
            )
        if set(response) != {"result", "status"} or (
            response.get("status") != "ok"
        ):
            return self._execution(
                failure=SandboxFailure(
                    "candidate",
                    "rpc_protocol_error",
                    "invalid_response_envelope",
                )
            )
        result = response["result"]
        request = self._case.request
        if (
            request.operation in _RESOURCE_OPERATIONS
            and type(result) is dict
            and result.get("status") == "unexpected_success"
        ):
            return self._execution(
                failure=SandboxFailure(
                    "kernel",
                    "resource_control_unavailable",
                    str(result.get("resource", "unknown_resource")),
                )
            )
        return self._execution(result=result)

    def _terminate_launcher(self) -> None:
        process = self._process
        if process is None or process.poll() is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2)

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        del traceback
        if self._state is _SessionState.CLOSED:
            return None
        previous_state = self._state
        self._state = _SessionState.CLOSED
        self._closed_clean = False
        self._monitor_stop.set()
        lifecycle_details: list[str] = []
        snapshot_done = False
        snapshot_done_bytes_sent = 0
        launcher_wait_completed = False
        launcher_returncode: int | None = None
        stdout_join_completed = self._stdout is None
        stderr_join_completed = self._stderr is None
        launcher_stdout_join_completed = self._launcher_stdout is None
        launcher_stderr_join_completed = self._launcher_stderr is None
        cleanup_completed = True
        body_exception = (
            exc_type.__name__
            if isinstance(exc_type, type)
            else None
        )

        if self._snapshot_ready and self._control is not None:
            try:
                sent = self._control.send(b"SNAPSHOT_DONE")
                snapshot_done_bytes_sent = max(0, sent)
                if sent != len(b"SNAPSHOT_DONE"):
                    lifecycle_details.append("snapshot_done_short_send")
                else:
                    snapshot_done = True
            except OSError as error:
                lifecycle_details.append(
                    f"snapshot_done_send_failed:{error.errno}"
                )
        if self.workspace_root_fd >= 0:
            try:
                os.close(self.workspace_root_fd)
            except OSError as error:
                cleanup_completed = False
                lifecycle_details.append(
                    f"workspace_close_failed:{error.errno}"
                )
            finally:
                self.workspace_root_fd = -1
        if self._rpc is not None:
            try:
                self._rpc.close()
            except OSError as error:
                cleanup_completed = False
                lifecycle_details.append(f"rpc_close_failed:{error.errno}")
            finally:
                self._rpc = None
        if self._control is not None:
            try:
                self._control.close()
            except OSError as error:
                cleanup_completed = False
                lifecycle_details.append(
                    f"control_close_failed:{error.errno}"
                )
            finally:
                self._control = None
        process = self._process
        if process is not None:
            if self._snapshot_ready:
                try:
                    process.wait(timeout=3)
                    launcher_wait_completed = True
                except subprocess.TimeoutExpired:
                    lifecycle_details.append("launcher_wait_timeout")
                    try:
                        self._terminate_launcher()
                    except (OSError, subprocess.SubprocessError) as error:
                        cleanup_completed = False
                        lifecycle_details.append(
                            f"launcher_terminate_failed:{type(error).__name__}"
                        )
                except (OSError, subprocess.SubprocessError) as error:
                    lifecycle_details.append(
                        f"launcher_wait_failed:{type(error).__name__}"
                    )
                    try:
                        self._terminate_launcher()
                    except (OSError, subprocess.SubprocessError) as terminate:
                        cleanup_completed = False
                        lifecycle_details.append(
                            "launcher_terminate_failed:"
                            f"{type(terminate).__name__}"
                        )
            else:
                try:
                    self._terminate_launcher()
                except (OSError, subprocess.SubprocessError) as error:
                    cleanup_completed = False
                    lifecycle_details.append(
                        f"launcher_terminate_failed:{type(error).__name__}"
                    )
            launcher_returncode = process.poll()
            if (
                self._snapshot_ready
                and launcher_returncode is not None
                and launcher_returncode != 0
            ):
                lifecycle_details.append(
                    f"launcher_exit_status:{launcher_returncode}"
                )
        if (
            previous_state is _SessionState.RAN
            and not self._snapshot_ready
            and not self._infrastructure_failure_exposed
        ):
            lifecycle_details.append("snapshot_handshake_incomplete")
        try:
            self._terminate_launcher()
        except (OSError, subprocess.SubprocessError) as error:
            cleanup_completed = False
            lifecycle_details.append(
                f"launcher_terminate_failed:{type(error).__name__}"
            )
        if self._stdout is not None:
            try:
                stdout_join_completed = self._stdout.join()
            except (OSError, RuntimeError) as error:
                stdout_join_completed = False
                lifecycle_details.append(
                    f"stdout_capture_join_failed:{type(error).__name__}"
                )
            if not stdout_join_completed:
                lifecycle_details.append("stdout_capture_join_timeout")
        if self._stderr is not None:
            try:
                stderr_join_completed = self._stderr.join()
            except (OSError, RuntimeError) as error:
                stderr_join_completed = False
                lifecycle_details.append(
                    f"stderr_capture_join_failed:{type(error).__name__}"
                )
            if not stderr_join_completed:
                lifecycle_details.append("stderr_capture_join_timeout")
        if self._launcher_stdout is not None:
            try:
                launcher_stdout_join_completed = (
                    self._launcher_stdout.join()
                )
            except (OSError, RuntimeError) as error:
                launcher_stdout_join_completed = False
                lifecycle_details.append(
                    "launcher_stdout_join_failed:"
                    f"{type(error).__name__}"
                )
            if not launcher_stdout_join_completed:
                lifecycle_details.append("launcher_stdout_join_timeout")
        if self._launcher_stderr is not None:
            try:
                launcher_stderr_join_completed = (
                    self._launcher_stderr.join()
                )
            except (OSError, RuntimeError) as error:
                launcher_stderr_join_completed = False
                lifecycle_details.append(
                    "launcher_stderr_join_failed:"
                    f"{type(error).__name__}"
                )
            if not launcher_stderr_join_completed:
                lifecycle_details.append("launcher_stderr_join_timeout")

        issued = self._issued_execution
        issued_intact = False
        if issued is not None:
            try:
                self._require_issued_execution(issued)
                issued_intact = True
            except SandboxContractError:
                lifecycle_details.append("issued_execution_seal_drift")
        self._closed_clean = (
            previous_state is _SessionState.RAN
            and issued_intact
            and self._snapshot_ready
            and snapshot_done
            and launcher_wait_completed
            and launcher_returncode == 0
            and stdout_join_completed
            and stderr_join_completed
            and launcher_stdout_join_completed
            and launcher_stderr_join_completed
            and cleanup_completed
            and body_exception is None
            and not lifecycle_details
        )
        materialized_input_digest = (
            issued.accepted_materialized_input_digest
            if issued is not None
            else None
        )
        if materialized_input_digest is None:
            materialized_input_digest = digest_value(
                {
                    "unissued_case": _identity_value(
                        self._case.identity
                    )
                }
            )
        self._close_fact = _new_session_close_fact(
            body_exception=body_exception,
            case_identity=self._case.identity,
            cleanup_completed=cleanup_completed,
            closed_clean=self._closed_clean,
            details=tuple(lifecycle_details),
            launcher_returncode=launcher_returncode,
            launcher_stderr_join_completed=(
                launcher_stderr_join_completed
            ),
            launcher_stdout_join_completed=(
                launcher_stdout_join_completed
            ),
            launcher_wait_completed=launcher_wait_completed,
            materialized_input_digest=materialized_input_digest,
            namespace_id=self.namespace_id,
            snapshot_done=snapshot_done,
            snapshot_done_bytes_sent=snapshot_done_bytes_sent,
            stderr_join_completed=stderr_join_completed,
            stdout_join_completed=stdout_join_completed,
        )
        self._close_fact_seal = digest_value(
            {
                **_session_close_value(self._close_fact),
                "object_digest": self._close_fact.object_digest,
            }
        )
        if (
            lifecycle_details
            and not self._infrastructure_failure_exposed
            and exc_type is None
        ):
            raise SandboxLifecycleError(
                SandboxFailure(
                    "launcher",
                    "sandbox_lifecycle_failed",
                    ";".join(lifecycle_details),
                )
            )
        return None


def fresh_case(
    case: RpcCase | BrokerProbeCase | WorkspaceBrokerCase,
    closure: Mapping[str, object],
    *,
    resource_policy: ResourcePolicy | None = None,
) -> SandboxSession:
    """Create a single-use context for one fresh Bubblewrap Candidate."""

    return SandboxSession(case, closure, resource_policy)
