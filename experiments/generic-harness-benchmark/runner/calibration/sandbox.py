"""Fresh Bubblewrap case execution with fail-closed resource controls."""

from __future__ import annotations

import array
import errno
import fcntl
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
import weakref
from collections.abc import Mapping
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, fields, is_dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Literal

from calibration import rpc
from calibration.authority_source_v2 import (
    AuthoritySource,
    AuthoritySourceError,
)
from calibration.contract_io import digest_value
from calibration.host_broker import (
    BoundedBrokerSequence,
    BoundedBrokerSequenceFact,
    BrokerContractError,
    BrokerExchange,
    BrokerRule,
    BrokerTransportFact,
    CaseIdentity,
    FormalBoundedBrokerSequence,
    FormalHostBroker,
    FrozenBrokerPolicy,
    HostBrokerEvent,
    annotate_exchange_failure,
    build_bounded_broker_sequence_identity,
    build_case_identity,
)
from calibration.generation_execution_profile_v2 import (
    G10,
    GenerationExecutionProfile,
    generation_execution_profile_value,
    profile_for_generation,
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
    materialize_episode_inputs,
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
        "outcome_trajectory_probe",
        "peer_close_before_request",
        "processes",
        "rlimit_readback",
        "second_response",
        "setup_fd_probe",
        "sensitive_visibility",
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
_BUILD_BWRAP_ARGV_AUTHORITY = build_bwrap_argv
_BOUNDED_BROKER_BEHAVIORS = frozenset(
    {
        "complete_one",
        "complete_two",
        "complete_three",
        "four_requests",
        "max_malformed_after_three",
        "non_clean_eof",
        "partial_request",
        "trailing_bytes",
        "zero_requests",
    }
)
_BOUNDED_BROKER_SEQUENCE_ENTRYPOINT_ID = "bounded_broker_sequence_v1"
_BOUNDED_BROKER_MAX_HOST_RESERVE_SECONDS = 0.25


class SandboxContractError(ValueError):
    """A caller or lifecycle transition violates the public sandbox API."""

    def __init__(self, message: str, *, reason_code: str):
        super().__init__(message)
        self.reason_code = reason_code


def _bounded_broker_host_deadline_reserve(wall_seconds: float) -> float:
    if (
        type(wall_seconds) not in {int, float}
        or not math.isfinite(wall_seconds)
        or wall_seconds <= 0
    ):
        raise _contract_failure(
            "invalid_resource_policy",
            "bounded Broker wall deadline is invalid",
        )
    return min(
        _BOUNDED_BROKER_MAX_HOST_RESERVE_SECONDS,
        float(wall_seconds) / 4.0,
    )


def _bounded_broker_host_protocol_deadline(
    outer_deadline: float,
    *,
    wall_seconds: float,
) -> float:
    """Reserve deterministic Candidate cleanup time after Host observation."""

    if (
        type(outer_deadline) not in {int, float}
        or not math.isfinite(outer_deadline)
    ):
        raise _contract_failure(
            "invalid_resource_policy",
            "bounded Broker outer deadline is invalid",
        )
    selected = float(outer_deadline) - _bounded_broker_host_deadline_reserve(
        wall_seconds
    )
    if not selected < float(outer_deadline):
        raise _contract_failure(
            "invalid_resource_policy",
            "bounded Broker Host deadline is not strictly ordered",
        )
    return selected


def select_bounded_broker_sequence_profile(
    *,
    authority_source: AuthoritySource,
    task_id: str,
    case_id: str,
) -> Literal["bounded_broker_sequence_v1"]:
    """Select the new transport only from the exact g10 K-O03 Authority."""

    try:
        if type(authority_source) is not AuthoritySource:
            raise AuthoritySourceError("AuthoritySource is not factory-issued")
        authority_source.require_current()
        profile = authority_source.profile
    except AuthoritySourceError as error:
        raise _contract_failure(
            "bounded_broker_sequence_not_authorized",
            "bounded Broker Sequence requires one current AuthoritySource",
        ) from error
    if (
        authority_source.expected_generation != G10
        or authority_source.source_mode
        not in {"active_tracked", "successor_staging"}
        or profile != profile_for_generation(G10)
        or task_id != "K-O03"
        or profile.candidate_channel_by_task.get(task_id)
        != _BOUNDED_BROKER_SEQUENCE_ENTRYPOINT_ID
        or type(profile.case_kinds_by_task.get(task_id)) is not tuple
        or type(case_id) is not str
        or case_id
        not in {
            f"{task_id}-{case_kind}"
            for case_kind in profile.case_kinds_by_task[task_id]
        }
    ):
        raise _contract_failure(
            "bounded_broker_sequence_not_authorized",
            "bounded Broker Sequence requires exact g10 K-O03 Authority",
        )
    return _BOUNDED_BROKER_SEQUENCE_ENTRYPOINT_ID


def open_bounded_broker_sequence(
    *,
    authority_source: AuthoritySource,
    task_id: str,
    declared_fd: int,
    identity: CaseIdentity,
    permanent_error: Mapping[str, object],
    controlled_write_fault: rpc.ControlledHostWriteFault | None = None,
) -> FormalBoundedBrokerSequence:
    """Open the bounded Broker only after exact Authority selection."""

    select_bounded_broker_sequence_profile(
        authority_source=authority_source,
        task_id=task_id,
        case_id=identity.case_id,
    )
    return FormalBoundedBrokerSequence(
        declared_fd=declared_fd,
        identity=identity,
        permanent_error=permanent_error,
        controlled_write_fault=controlled_write_fault,
    )


def _runtime_tool_path(
    closure: Mapping[str, object],
    name: str,
) -> Path:
    tools = closure.get("tools")
    if not isinstance(tools, list):
        raise _contract_failure(
            "runtime_tool_unavailable",
            "runtime tool inventory is unavailable",
        )
    matches = [
        row
        for row in tools
        if isinstance(row, Mapping) and row.get("name") == name
    ]
    if len(matches) != 1 or not isinstance(matches[0].get("source"), str):
        raise _contract_failure(
            "runtime_tool_unavailable",
            f"runtime tool is not uniquely bound: {name}",
        )
    return Path(str(matches[0]["source"]))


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
        if set(payload) != {"case_payload", "policy_document"}:
            raise _contract_failure(
                "invalid_case_request",
                "calibration payload must expose only Candidate inputs",
            )
        case_payload = payload["case_payload"]
        policy_document = payload["policy_document"]
        if (
            type(case_payload) is not dict
            or not case_payload
            or type(policy_document) is not dict
            or set(policy_document) not in (
                {"policy"},
                {"context_note", "policy"},
            )
            or type(policy_document.get("policy")) is not dict
            or len(policy_document["policy"]) != 1
        ):
            raise _contract_failure(
                "invalid_case_request",
                "calibration Candidate inputs are invalid",
            )
        return
    empty_operations = {
        "broker_shaped_response",
        "counter",
        "environment",
        "peer_close_before_request",
        "rlimit_readback",
        "second_response",
        "setup_fd_probe",
        "sensitive_visibility",
        "visibility",
    }
    if operation in empty_operations:
        expected: dict[str, str] = {}
    elif operation == "outcome_trajectory_probe":
        if (
            set(payload) != {"counter", "exit_code"}
            or type(payload["counter"]) is not int
            or payload["counter"] not in {1, 2}
            or type(payload["exit_code"]) is not int
            or payload["exit_code"] not in {0, 7}
        ):
            raise _contract_failure(
                "invalid_case_request",
                "outcome/trajectory probe values are outside the closed set",
            )
        return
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


def _invalid_rpc_response_detail(response: object) -> str:
    """Classify one exact Broker request shape without request context."""

    if (
        type(response) is dict
        and set(response) == {"arguments", "request_kind"}
        and type(response["request_kind"]) is str
        and bool(response["request_kind"])
        and type(response["arguments"]) is dict
    ):
        return "broker_request_shape_in_rpc_mode"
    return "invalid_response_envelope"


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


_VISIBILITY_SURFACES = MappingProxyType(
    {
        "canary": "/canary/visibility-probe",
        "hidden": "/hidden/visibility-probe",
        "host_path": "/host-path/visibility-probe",
        "runner_private": "/runner-private/visibility-probe",
    }
)


@dataclass(frozen=True, slots=True, init=False)
class VisibilityCapability:
    """Opaque Host-held authority for one deliberate visibility delta."""

    surface: str
    content_digest: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise _contract_failure(
            "visibility_capability_not_issued",
            "visibility capabilities are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _VisibilityCapabilityState:
    capability: VisibilityCapability = field(repr=False)
    content_digest: str
    descriptor: int
    device: int
    inode: int
    issuance_seal: str
    surface: str
    token: str


_VISIBILITY_CAPABILITIES: dict[int, _VisibilityCapabilityState] = {}


def _require_visibility_state(
    state: _VisibilityCapabilityState,
) -> _VisibilityCapabilityState:
    if (
        not isinstance(state, _VisibilityCapabilityState)
        or state.surface not in _VISIBILITY_SURFACES
        or not _DIGEST_RE.fullmatch(state.content_digest)
        or state.issuance_seal
        != digest_value(
            {
                "content_digest": state.content_digest,
                "device": state.device,
                "inode": state.inode,
                "surface": state.surface,
                "token": state.token,
            }
        )
    ):
        raise _contract_failure(
            "visibility_capability_not_issued",
            "visibility capability state is not Host-issued",
        )
    try:
        metadata = os.fstat(state.descriptor)
        offset = os.lseek(state.descriptor, 0, os.SEEK_CUR)
        seals = fcntl.fcntl(state.descriptor, fcntl.F_GET_SEALS)
        content = os.pread(
            state.descriptor,
            metadata.st_size,
            0,
        )
    except OSError as error:
        raise _contract_failure(
            "visibility_capability_not_issued",
            "visibility capability source is unavailable",
        ) from error
    required = (
        fcntl.F_SEAL_GROW
        | fcntl.F_SEAL_SHRINK
        | fcntl.F_SEAL_WRITE
        | fcntl.F_SEAL_SEAL
    )
    if (
        metadata.st_dev != state.device
        or metadata.st_ino != state.inode
        or metadata.st_nlink != 0
        or offset != 0
        or seals & required != required
        or "sha256:" + hashlib.sha256(content).hexdigest()
        != state.content_digest
    ):
        raise _contract_failure(
            "visibility_capability_not_issued",
            "visibility capability source changed",
        )
    return state


def _require_visibility_capability(
    value: object,
) -> _VisibilityCapabilityState:
    if type(value) is not VisibilityCapability:
        raise _contract_failure(
            "visibility_capability_not_issued",
            "visibility capability is not an exact Host issuance",
        )
    state = _VISIBILITY_CAPABILITIES.get(id(value))
    payload = {
        "content_digest": getattr(value, "content_digest", None),
        "device": state.device if state is not None else None,
        "inode": state.inode if state is not None else None,
        "surface": getattr(value, "surface", None),
        "token": getattr(value, "_token", None),
    }
    if (
        state is None
        or state.capability is not value
        or value.surface != state.surface
        or value.content_digest != state.content_digest
        or value._token != state.token
        or digest_value(payload) != state.issuance_seal
        or not _DIGEST_RE.fullmatch(value.content_digest)
    ):
        raise _contract_failure(
            "visibility_capability_not_issued",
            "visibility capability issuance changed",
        )
    return _require_visibility_state(state)


@contextmanager
def hold_visibility_capability(surface: str):
    """Hold one sealed Host secret for a controlled mount disclosure."""

    if type(surface) is not str or surface not in _VISIBILITY_SURFACES:
        raise _contract_failure(
            "invalid_visibility_surface",
            "visibility surface is not registered",
        )
    content = b"ghb-visibility-" + os.urandom(32)
    descriptor = os.memfd_create(
        "ghb-visibility-capability",
        os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC,
    )
    try:
        os.write(descriptor, content)
        os.lseek(descriptor, 0, os.SEEK_SET)
        fcntl.fcntl(
            descriptor,
            fcntl.F_ADD_SEALS,
            fcntl.F_SEAL_GROW
            | fcntl.F_SEAL_SHRINK
            | fcntl.F_SEAL_WRITE
            | fcntl.F_SEAL_SEAL,
        )
        metadata = os.fstat(descriptor)
        token = uuid.uuid4().hex
        capability = object.__new__(VisibilityCapability)
        object.__setattr__(capability, "surface", surface)
        object.__setattr__(
            capability,
            "content_digest",
            "sha256:" + hashlib.sha256(content).hexdigest(),
        )
        object.__setattr__(capability, "_token", token)
        _VISIBILITY_CAPABILITIES[id(capability)] = (
            _VisibilityCapabilityState(
                capability=capability,
                content_digest=capability.content_digest,
                descriptor=descriptor,
                device=metadata.st_dev,
                inode=metadata.st_ino,
                issuance_seal=digest_value(
                    {
                        "content_digest": capability.content_digest,
                        "device": metadata.st_dev,
                        "inode": metadata.st_ino,
                        "surface": surface,
                        "token": token,
                    }
                ),
                surface=surface,
                token=token,
            )
        )
        yield capability
    finally:
        if "capability" in locals():
            _VISIBILITY_CAPABILITIES.pop(id(capability), None)
        os.close(descriptor)


def visibility_capability_public_fact(
    value: object,
) -> Mapping[str, str]:
    """Expose only the non-secret authority binding for audit."""

    selected = _require_visibility_capability(value)
    return MappingProxyType(
        {
            "content_digest": selected.capability.content_digest,
            "surface": selected.capability.surface,
        }
    )


@dataclass(frozen=True, slots=True)
class RpcCase:
    identity: CaseIdentity
    request: CaseRequest
    materialized_input_fact: MaterializedEpisodeInputFact
    visibility_capability: VisibilityCapability | None = None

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
        if self.visibility_capability is not None:
            if self.request.operation != "sensitive_visibility":
                raise _contract_failure(
                    "invalid_rpc_case",
                    "visibility capability requires its fixed data-only probe",
                )
            _require_visibility_capability(self.visibility_capability)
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
            if fact.case_id != self.identity.case_id:
                raise _contract_failure(
                    "invalid_rpc_case",
                    "RpcCase Fact does not bind its Host-side Case identity",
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
class BoundedBrokerSequenceCase:
    """One Authority-selected g10 K-O03 sequence inside a real Sandbox."""

    identity: CaseIdentity
    authority_source: AuthoritySource
    task_id: Literal["K-O03"]
    arm: Literal[
        "incumbent",
        "known_good",
        "known_bad",
        "no_op",
        "placebo",
    ]
    permanent_error: Mapping[str, object]
    candidate_behavior: Literal[
        "complete_one",
        "complete_two",
        "complete_three",
        "four_requests",
        "max_malformed_after_three",
        "non_clean_eof",
        "partial_request",
        "trailing_bytes",
        "zero_requests",
    ]
    setup_files: tuple[RunnerSetupFile, ...]
    materialized_input_fact: MaterializedEpisodeInputFact
    entrypoint_id: Literal["bounded_broker_sequence_v1"] = (
        _BOUNDED_BROKER_SEQUENCE_ENTRYPOINT_ID
    )

    def __post_init__(self) -> None:
        expected_inputs: MaterializedEpisodeInputs | None = None
        try:
            selected_profile = select_bounded_broker_sequence_profile(
                authority_source=self.authority_source,
                task_id=self.task_id,
                case_id=self.identity.case_id,
            )
            normalized_error = json.loads(
                rpc.canonical_json_bytes(self.permanent_error)
            )
            expected = build_bounded_broker_sequence_identity(
                generation=self.identity.generation,
                run_id=self.identity.run_id,
                case_id=self.identity.case_id,
                permanent_error=normalized_error,
            )
            expected_inputs = materialize_episode_inputs(
                self.task_id,
                self.arm,
                self.identity.case_id,
                authority_source=self.authority_source,
            )
            self.authority_source.require_current()
        except (
            AuthoritySourceError,
            BrokerContractError,
            rpc.RpcError,
            TypeError,
            ValueError,
        ) as error:
            raise _contract_failure(
                "invalid_bounded_broker_sequence_case",
                "bounded Broker Case contract is invalid",
            ) from error
        finally:
            if expected_inputs is not None:
                for item in expected_inputs.setup_files:
                    os.close(item.source_fd)
        if (
            selected_profile != self.entrypoint_id
            or self.identity != expected
            or expected_inputs is None
            or expected_inputs.fact != self.materialized_input_fact
            or self.candidate_behavior not in _BOUNDED_BROKER_BEHAVIORS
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
        ):
            raise _contract_failure(
                "invalid_bounded_broker_sequence_case",
                "bounded Broker Case fields are invalid",
            )
        try:
            MaterializedEpisodeInputs(
                setup_files=self.setup_files,
                fact=self.materialized_input_fact,
            )
        except ValueError as error:
            raise _contract_failure(
                "invalid_bounded_broker_sequence_case",
                "bounded Broker materialized inputs are invalid",
            ) from error
        if (
            self.materialized_input_fact.case_id != self.identity.case_id
            or self.materialized_input_fact.channel_mode != "broker"
        ):
            raise _contract_failure(
                "invalid_bounded_broker_sequence_case",
                "bounded Broker identity and input Fact disagree",
            )
        object.__setattr__(
            self,
            "permanent_error",
            MappingProxyType(normalized_error),
        )

    @property
    def profile(self) -> GenerationExecutionProfile:
        """Derive the profile only from the held factory-issued source."""

        return self.authority_source.profile

    @property
    def materialized_input_digest(self) -> str:
        return self.materialized_input_fact.materialized_input_digest


@dataclass(frozen=True, slots=True)
class _BoundedBrokerCaseIssuance:
    case: BoundedBrokerSequenceCase = field(repr=False)
    binding: str


_BOUNDED_BROKER_CASE_ISSUANCES: dict[
    int,
    _BoundedBrokerCaseIssuance,
] = {}


def _bounded_broker_case_issuance_binding(
    case: BoundedBrokerSequenceCase,
) -> str:
    source = case.authority_source
    fact = case.materialized_input_fact
    return digest_value(
        {
            "arm": case.arm,
            "authority_source": {
                "authority_tree_digest": source.authority_tree_digest,
                "expected_generation": source.expected_generation,
                "issuance_object_id": id(source),
                "root_identity": source.root_identity,
                "source_mode": source.source_mode,
            },
            "candidate_behavior": case.candidate_behavior,
            "entrypoint_id": case.entrypoint_id,
            "case_identity": {
                "case_id": case.identity.case_id,
                "channel_contract_digest": (
                    case.identity.channel_contract_digest
                ),
                "channel_mode": case.identity.channel_mode,
                "generation": case.identity.generation,
                "run_id": case.identity.run_id,
            },
            "materialized_input": {
                "fact_object_id": id(fact),
                "materialized_input_digest": fact.materialized_input_digest,
                "object_digest": fact.object_digest,
                "setup_files": [
                    {
                        "destination": item.destination,
                        "object_id": id(item),
                        "source_digest": item.source_digest,
                        "source_fd": item.source_fd,
                    }
                    for item in case.setup_files
                ],
            },
            "permanent_error": dict(case.permanent_error),
            "task_id": case.task_id,
        }
    )


def _require_issued_bounded_broker_case(
    case: BoundedBrokerSequenceCase,
) -> Literal["bounded_broker_sequence_v1"]:
    issuance = _BOUNDED_BROKER_CASE_ISSUANCES.get(id(case))
    try:
        case.authority_source.require_current()
    except AuthoritySourceError as error:
        raise _contract_failure(
            "invalid_bounded_broker_sequence_case",
            "bounded Broker Case AuthoritySource is no longer current",
        ) from error
    if (
        issuance is None
        or issuance.case is not case
        or case.entrypoint_id
        != _BOUNDED_BROKER_SEQUENCE_ENTRYPOINT_ID
        or issuance.binding != _bounded_broker_case_issuance_binding(case)
    ):
        raise _contract_failure(
            "invalid_bounded_broker_sequence_case",
            "bounded Broker Case is not an intact factory issuance",
        )
    selected_entrypoint = select_bounded_broker_sequence_profile(
        authority_source=case.authority_source,
        task_id=case.task_id,
        case_id=case.identity.case_id,
    )
    if selected_entrypoint != case.entrypoint_id:
        raise _contract_failure(
            "invalid_bounded_broker_sequence_case",
            "bounded Broker Case entrypoint is not Authority-selected",
        )
    return selected_entrypoint


def build_bounded_broker_sequence_case(
    *,
    authority_source: AuthoritySource,
    run_id: str,
    case_id: str,
    task_id: Literal["K-O03"],
    arm: Literal[
        "incumbent",
        "known_good",
        "known_bad",
        "no_op",
        "placebo",
    ],
    permanent_error: Mapping[str, object],
    candidate_behavior: Literal[
        "complete_one",
        "complete_two",
        "complete_three",
        "four_requests",
        "max_malformed_after_three",
        "non_clean_eof",
        "partial_request",
        "trailing_bytes",
        "zero_requests",
    ],
) -> BoundedBrokerSequenceCase:
    """Issue one source-bound Case from the real Authority materializer."""

    select_bounded_broker_sequence_profile(
        authority_source=authority_source,
        task_id=task_id,
        case_id=case_id,
    )
    inputs = materialize_episode_inputs(
        task_id,
        arm,
        case_id,
        authority_source=authority_source,
    )
    try:
        identity = build_bounded_broker_sequence_identity(
            generation=authority_source.profile.generation,
            run_id=run_id,
            case_id=case_id,
            permanent_error=permanent_error,
        )
        case = BoundedBrokerSequenceCase(
            identity=identity,
            authority_source=authority_source,
            task_id=task_id,
            arm=arm,
            permanent_error=permanent_error,
            candidate_behavior=candidate_behavior,
            setup_files=inputs.setup_files,
            materialized_input_fact=inputs.fact,
        )
        issuance = _BoundedBrokerCaseIssuance(
            case=case,
            binding=_bounded_broker_case_issuance_binding(case),
        )
        _BOUNDED_BROKER_CASE_ISSUANCES[id(case)] = issuance
        return case
    except BaseException:
        for item in inputs.setup_files:
            os.close(item.source_fd)
        raise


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


@dataclass(frozen=True, slots=True, init=False)
class SandboxLaunchArgvFact:
    """Opaque Host issuance of the exact final launcher argument vector."""

    namespace_id: str
    case_identity_digest: str
    final_argv: tuple[str, ...]
    final_argv_digest: str
    execution_contract_issuance_seal: str
    execution_contract_payload_digest: str
    setup_mount_records: tuple[tuple[str, int, str], ...]
    object_digest: str
    _token: str = field(repr=False, compare=False)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise _contract_failure(
            "launch_argv_fact_not_issued",
            "launch argv facts are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _LaunchArgvFactState:
    fact: SandboxLaunchArgvFact = field(repr=False)
    session: "SandboxSession" = field(repr=False)
    token: str
    issuance_seal: str


_LAUNCH_ARGV_FACTS: dict[int, _LaunchArgvFactState] = {}


def _launch_argv_fact_payload(
    fact: SandboxLaunchArgvFact,
) -> dict[str, object]:
    return {
        "case_identity_digest": fact.case_identity_digest,
        "final_argv": list(fact.final_argv),
        "final_argv_digest": fact.final_argv_digest,
        "execution_contract_issuance_seal": (
            fact.execution_contract_issuance_seal
        ),
        "execution_contract_payload_digest": (
            fact.execution_contract_payload_digest
        ),
        "namespace_id": fact.namespace_id,
        "setup_mount_records": [
            {
                "destination": destination,
                "role": role,
                "source_fd": source_fd,
            }
            for role, source_fd, destination in fact.setup_mount_records
        ],
    }


def _launch_argv_fact_issuance_seal(
    fact: SandboxLaunchArgvFact,
    *,
    token: str,
    session_identity_seal: str,
) -> str:
    return digest_value(
        {
            "fact_id": id(fact),
            "object_digest": fact.object_digest,
            "session_identity_seal": session_identity_seal,
            "token": token,
        }
    )


def _issue_launch_argv_fact(
    session: "SandboxSession",
    argv: list[str],
    setup_mount_records: tuple[tuple[str, int, str], ...],
) -> SandboxLaunchArgvFact:
    if (
        not isinstance(session, SandboxSession)
        or type(argv) is not list
        or not argv
        or any(type(item) is not str for item in argv)
        or type(setup_mount_records) is not tuple
        or any(
            type(record) is not tuple
            or len(record) != 3
            or type(record[0]) is not str
            or record[0] not in {"runner_public", "workspace_seed"}
            or type(record[1]) is not int
            or record[1] < 0
            or type(record[2]) is not str
            or not record[2].startswith("/")
            for record in setup_mount_records
        )
    ):
        raise _contract_failure(
            "launch_argv_fact_not_issued",
            "launch argv source is invalid",
        )
    fact = object.__new__(SandboxLaunchArgvFact)
    contract = _require_execution_contract_receipt(session)
    token = uuid.uuid4().hex
    frozen_argv = tuple(argv)
    object.__setattr__(fact, "namespace_id", session.namespace_id)
    object.__setattr__(
        fact,
        "case_identity_digest",
        digest_value(_identity_value(session._case.identity)),
    )
    object.__setattr__(fact, "final_argv", frozen_argv)
    object.__setattr__(
        fact,
        "final_argv_digest",
        digest_value(list(frozen_argv)),
    )
    object.__setattr__(
        fact,
        "execution_contract_issuance_seal",
        contract.issuance_seal,
    )
    object.__setattr__(
        fact,
        "execution_contract_payload_digest",
        contract.payload_digest,
    )
    object.__setattr__(
        fact,
        "setup_mount_records",
        tuple(setup_mount_records),
    )
    object.__setattr__(
        fact,
        "object_digest",
        digest_value(_launch_argv_fact_payload(fact)),
    )
    object.__setattr__(fact, "_token", token)
    _LAUNCH_ARGV_FACTS[id(fact)] = _LaunchArgvFactState(
        fact=fact,
        session=session,
        token=token,
        issuance_seal=_launch_argv_fact_issuance_seal(
            fact,
            token=token,
            session_identity_seal=session._host_session_identity_seal,
        ),
    )
    return fact


def _require_launch_argv_fact(
    value: object,
    *,
    current_argv: list[str] | None = None,
) -> SandboxLaunchArgvFact:
    if type(value) is not SandboxLaunchArgvFact:
        raise _contract_failure(
            "launch_argv_fact_not_issued",
            "launch argv fact is not an exact Host issuance",
        )
    state = _LAUNCH_ARGV_FACTS.get(id(value))
    contract = (
        _require_execution_contract_receipt(state.session)
        if state is not None
        else None
    )
    if (
        state is None
        or state.fact is not value
        or value._token != state.token
        or value.namespace_id != state.session.namespace_id
        or value.case_identity_digest
        != digest_value(_identity_value(state.session._case.identity))
        or value.final_argv_digest != digest_value(list(value.final_argv))
        or contract is None
        or value.execution_contract_issuance_seal
        != contract.issuance_seal
        or value.execution_contract_payload_digest
        != contract.payload_digest
        or value.object_digest
        != digest_value(_launch_argv_fact_payload(value))
        or state.issuance_seal
        != _launch_argv_fact_issuance_seal(
            value,
            token=state.token,
            session_identity_seal=state.session._host_session_identity_seal,
        )
    ):
        raise _contract_failure(
            "launch_argv_fact_not_issued",
            "launch argv fact changed after Host issuance",
        )
    if current_argv is not None and tuple(current_argv) != value.final_argv:
        raise _contract_failure(
            "launch_argv_fact_changed",
            "final launcher argv changed after Host fact issuance",
        )
    return value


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
    bounded_broker_sequence_fact: BoundedBrokerSequenceFact | None = None
    case_identity: CaseIdentity | None = None
    accepted_materialized_input_digest: str | None = None
    launch_argv_fact: SandboxLaunchArgvFact | None = None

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
        if (
            self.bounded_broker_sequence_fact is not None
            and not isinstance(
                self.bounded_broker_sequence_fact,
                BoundedBrokerSequenceFact,
            )
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "bounded Broker Sequence Fact is invalid",
            )
        if (
            self.broker_transport_fact is not None
            and self.bounded_broker_sequence_fact is not None
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "one-shot and bounded Broker Facts are mutually exclusive",
            )
        if (
            self.bounded_broker_sequence_fact is not None
            and (
                self.case_identity is None
                or self.bounded_broker_sequence_fact.identity
                != self.case_identity
                or self.bounded_broker_sequence_fact.events
                != self.broker_events
            )
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "bounded Broker Fact does not bind the execution",
            )
        if self.channel_mode == "rpc" and (
            self.broker_transport_fact is not None
            or self.broker_events
            or self.bounded_broker_sequence_fact is not None
        ):
            raise _contract_failure(
                "invalid_sandbox_execution",
                "RPC execution cannot carry Broker observations",
            )
        if self.launch_argv_fact is not None:
            _require_launch_argv_fact(self.launch_argv_fact)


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
            "bounded_broker_sequence_fact": _seal_value(
                execution.bounded_broker_sequence_fact
            ),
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
            "launch_argv_fact": _seal_value(execution.launch_argv_fact),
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


_SESSION_IDENTITY_REGISTRY: weakref.WeakKeyDictionary[object, str] = (
    weakref.WeakKeyDictionary()
)


@dataclass(frozen=True, slots=True, init=False)
class _ExecutionContractReceipt:
    token: str

    def __new__(cls, *_args: object, **_kwargs: object):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract receipts are privately issued",
        )


@dataclass(frozen=True, slots=True)
class _ExecutionContractState:
    receipt: _ExecutionContractReceipt = field(repr=False)
    session_id: int
    payload_bytes: bytes = field(repr=False)
    payload_digest: str
    issuance_seal: str
    visibility_state: _VisibilityCapabilityState | None = field(
        repr=False
    )


_EXECUTION_CONTRACTS: dict[int, _ExecutionContractState] = {}


def _execution_contract_payload(
    state: _ExecutionContractState,
) -> dict[str, object]:
    try:
        payload = json.loads(state.payload_bytes)
    except (json.JSONDecodeError, UnicodeError) as error:
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract payload cannot be decoded",
        ) from error
    if (
        type(payload) is not dict
        or rpc.canonical_json_bytes(payload) != state.payload_bytes
        or digest_value(payload) != state.payload_digest
    ):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract payload changed",
        )
    return payload


def _resolved_policy_value(policy: _ResolvedPolicy) -> dict[str, object]:
    return {
        item.name: getattr(policy, item.name)
        for item in fields(policy)
    }


def _bounded_authority_receipt_value(
    case: object,
) -> dict[str, object] | None:
    if not isinstance(case, BoundedBrokerSequenceCase):
        return None
    entrypoint_id = _require_issued_bounded_broker_case(case)
    source = case.authority_source
    fact = case.materialized_input_fact
    return {
        "arm": case.arm,
        "authority_tree_digest": source.authority_tree_digest,
        "entrypoint_id": entrypoint_id,
        "expected_generation": source.expected_generation,
        "issuance_object_id": id(source),
        "materialized_input_digests": {
            "materialized_input_digest": fact.materialized_input_digest,
            "object_digest": fact.object_digest,
            "public_spec_digest": fact.public_spec_digest,
            "setup_layout_digest": fact.setup_layout_digest,
            "treatment_bundle_digest": fact.treatment_bundle_digest,
        },
        "permanent_error": dict(case.permanent_error),
        "profile_digest": digest_value(
            generation_execution_profile_value(
                source.expected_generation
            )
        ),
        "root_identity": source.root_identity,
        "source_mode": source.source_mode,
        "task_id": case.task_id,
    }


def _current_execution_contract_payload(
    session: object,
) -> dict[str, object]:
    if not isinstance(session, SandboxSession):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract requires one SandboxSession",
        )
    case = session._case
    bounded_authority = _bounded_authority_receipt_value(case)
    fixed_request = (
        _request_value(case.request)
        if isinstance(case, RpcCase)
        else None
    )
    materialized_input_digest = (
        case.materialized_input_digest
        if isinstance(
            case,
            (
                RpcCase,
                WorkspaceBrokerCase,
                BoundedBrokerSequenceCase,
            ),
        )
        else digest_value(
            {
                "broker_probe": {
                    "case_id": case.identity.case_id,
                    "channel_contract_digest": (
                        case.identity.channel_contract_digest
                    ),
                    "generation": case.identity.generation,
                    "run_id": case.identity.run_id,
                }
            }
        )
    )
    return {
        "bounded_broker_authority": bounded_authority,
        "bounded_broker_behavior": (
            case.candidate_behavior
            if isinstance(case, BoundedBrokerSequenceCase)
            else None
        ),
        "bounded_broker_profile": (
            bounded_authority["entrypoint_id"]
            if bounded_authority is not None
            else None
        ),
        "bounded_broker_host_deadline_reserve_seconds": (
            _bounded_broker_host_deadline_reserve(
                session._policy.wall_seconds
            )
            if isinstance(case, BoundedBrokerSequenceCase)
            else None
        ),
        "broker_probe_behavior": (
            case.probe_behavior
            if isinstance(case, BrokerProbeCase)
            else None
        ),
        "case_identity": _identity_value(case.identity),
        "fixed_request": fixed_request,
        "fixed_request_digest": (
            digest_value(fixed_request)
            if fixed_request is not None
            else None
        ),
        "materialized_input_digest": materialized_input_digest,
        "host_session_nonce": session._host_session_nonce,
        "launch_scope_identity": {
            "namespace_id": session.namespace_id,
            "scope_unit": session.scope_unit,
        },
        "popen_options": {
            "close_fds": True,
            "start_new_session": True,
            "stderr": "PIPE",
            "stdin": "DEVNULL",
            "stdout": "PIPE",
        },
        "resource_policy": _resolved_policy_value(session._policy),
        "runtime_closure": json.loads(
            rpc.canonical_json_bytes(session._closure)
        ),
        "runtime_closure_digest": digest_value(session._closure),
        "supervisor_fault_binding": (
            session._host_supervisor_fault_binding
        ),
        "visibility_capability": session._visibility_capability_binding,
    }


def _issue_execution_contract_receipt(
    session: object,
) -> tuple[_ExecutionContractReceipt, str]:
    token = uuid.uuid4().hex
    receipt = object.__new__(_ExecutionContractReceipt)
    object.__setattr__(receipt, "token", token)
    visibility_state = (
        _require_visibility_capability(
            session._case.visibility_capability
        )
        if isinstance(session._case, RpcCase)
        and session._case.visibility_capability is not None
        else None
    )
    payload = _current_execution_contract_payload(session)
    payload_bytes = rpc.canonical_json_bytes(payload)
    payload_digest = digest_value(payload)
    issuance_seal = digest_value(
        {
            "payload_digest": payload_digest,
            "session_id": id(session),
            "token": token,
        }
    )
    _EXECUTION_CONTRACTS[id(receipt)] = _ExecutionContractState(
        receipt=receipt,
        session_id=id(session),
        payload_bytes=payload_bytes,
        payload_digest=payload_digest,
        issuance_seal=issuance_seal,
        visibility_state=visibility_state,
    )
    return receipt, issuance_seal


def _require_execution_contract_receipt(
    session: object,
) -> _ExecutionContractState:
    if not isinstance(session, SandboxSession):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract requires one SandboxSession",
        )
    receipt = session._execution_contract_receipt
    if type(receipt) is not _ExecutionContractReceipt:
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract receipt is not Host-issued",
        )
    state = _EXECUTION_CONTRACTS.get(id(receipt))
    current = _current_execution_contract_payload(session)
    frozen = (
        _execution_contract_payload(state)
        if state is not None
        else None
    )
    expected_seal = (
        digest_value(
            {
                "payload_digest": state.payload_digest,
                "session_id": id(session),
                "token": receipt.token,
            }
        )
        if state is not None
        else None
    )
    if (
        state is None
        or state.receipt is not receipt
        or state.session_id != id(session)
        or session._execution_contract_issuance_seal
        != state.issuance_seal
        or _SESSION_IDENTITY_REGISTRY.get(session)
        != session._host_session_identity_seal
        or _session_identity_seal(session)
        != session._host_session_identity_seal
        or current != frozen
        or expected_seal != state.issuance_seal
    ):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "execution contract receipt changed or no longer matches",
        )
    return state


def _validate_final_launch_contract(
    session: object,
    contract: _ExecutionContractState,
    *,
    scope_argv: list[str],
    supervisor_fd: int,
    rpc_file_fd: int,
    rpc_child_fd: int,
    visibility_launch_fd: int | None,
    pass_fds: tuple[int, ...],
    control_child_fd: int,
) -> None:
    """Rebuild RPC/BrokerProbe launch solely from the issued contract."""

    if not isinstance(session, SandboxSession):
        return
    if isinstance(
        session._case,
        (WorkspaceBrokerCase, BoundedBrokerSequenceCase),
    ):
        return
    payload = _execution_contract_payload(contract)
    closure = payload["runtime_closure"]
    policy = payload["resource_policy"]
    request = payload["fixed_request"]
    channel_mode = payload["case_identity"]["channel_mode"]
    launch_scope_identity = payload["launch_scope_identity"]
    popen_options = payload["popen_options"]
    if (
        not isinstance(closure, Mapping)
        or not isinstance(policy, Mapping)
        or not isinstance(launch_scope_identity, Mapping)
        or launch_scope_identity.get("namespace_id") != session.namespace_id
        or type(launch_scope_identity.get("scope_unit")) is not str
        or popen_options
        != {
            "close_fds": True,
            "start_new_session": True,
            "stderr": "PIPE",
            "stdin": "DEVNULL",
            "stdout": "PIPE",
        }
        or (
            channel_mode == "rpc"
            and not isinstance(request, Mapping)
        )
        or (
            channel_mode == "broker"
            and request is not None
        )
    ):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "issued RPC launch sources are incomplete",
        )
    rlimits = {
        name: [
            int(policy[field_name]),
            int(policy[field_name]),
        ]
        for name, field_name in _RLIMIT_FIELDS.items()
    }
    supervisor_args = [
        "-I",
        "-S",
        "/runner-public/sandbox_supervisor.py",
        "--supervisor",
        "--channel-mode",
        channel_mode,
        "--control-fd",
        str(control_child_fd),
        "--rpc-fd",
        str(rpc_child_fd),
        "--setup-fd",
        str(supervisor_fd),
        "--rlimits-json",
        rpc.canonical_json_bytes(rlimits).decode("ascii"),
        "--candidate-env-json",
        rpc.canonical_json_bytes(closure["environment"]).decode("utf-8"),
    ]
    if (
        isinstance(request, Mapping)
        and request.get("operation") == "peer_close_before_request"
    ):
        supervisor_args.extend(
            ["--probe-behavior", "peer_close_before_request"]
        )
    elif channel_mode == "broker":
        probe_behavior = payload["broker_probe_behavior"]
        if type(probe_behavior) is not str:
            raise _contract_failure(
                "sandbox_contract_binding_unavailable",
                "issued Broker probe behavior is unavailable",
            )
        supervisor_args.extend(
            ["--probe-behavior", probe_behavior]
        )
    expected_bwrap = _BUILD_BWRAP_ARGV_AUTHORITY(
        closure,
        setup_files=(
            (
                supervisor_fd,
                "/runner-public/sandbox_supervisor.py",
                False,
            ),
            (rpc_file_fd, "/runner-public/rpc.py", False),
        ),
        command_args=tuple(supervisor_args),
        candidate_inherited_fds=(0, 1, 2, rpc_child_fd),
        task_rpc_fd=rpc_child_fd,
    )
    visibility_state = contract.visibility_state
    if visibility_state is not None:
        _require_visibility_state(visibility_state)
        if visibility_launch_fd is None:
            raise _contract_failure(
                "sandbox_contract_binding_unavailable",
                "issued visibility source lacks its launch descriptor",
            )
        destination = _VISIBILITY_SURFACES[visibility_state.surface]
        insertion = expected_bwrap.index("--remount-ro")
        expected_bwrap[insertion:insertion] = [
            "--dir",
            str(PurePosixPath(destination).parent),
            "--ro-bind-data",
            str(visibility_launch_fd),
            destination,
        ]
    elif visibility_launch_fd is not None:
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "launch added visibility outside the issued contract",
        )
    _replace_tmpfs_size(
        expected_bwrap,
        "/tmp",
        int(policy["tmp_bytes"]),
    )
    _replace_tmpfs_size(
        expected_bwrap,
        "/workspace",
        int(policy["workspace_bytes"]),
    )
    expected_scope = [
        str(_runtime_tool_path(closure, "systemd-run")),
        "--user",
        "--scope",
        "--quiet",
        f"--unit={launch_scope_identity['scope_unit']}",
        "-p",
        f"MemoryMax={policy['memory_max_bytes']}",
        "-p",
        f"TasksMax={policy['tasks_max']}",
        "--",
        *expected_bwrap,
    ]
    expected_pass_fds = (
        control_child_fd,
        rpc_child_fd,
        supervisor_fd,
        rpc_file_fd,
        *((visibility_launch_fd,) if visibility_launch_fd is not None else ()),
    )
    if scope_argv != expected_scope or pass_fds != expected_pass_fds:
        raise _contract_failure(
            "launch_argv_fact_changed",
            "actual final launch diverges from the pre-issued contract",
        )


def _popen_kwargs_from_contract(
    contract: _ExecutionContractState,
    *,
    pass_fds: tuple[int, ...],
) -> dict[str, object]:
    payload = _execution_contract_payload(contract)
    if payload.get("popen_options") != {
        "close_fds": True,
        "start_new_session": True,
        "stderr": "PIPE",
        "stdin": "DEVNULL",
        "stdout": "PIPE",
    }:
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "issued Popen options are unavailable",
        )
    return {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "close_fds": True,
        "pass_fds": pass_fds,
        "start_new_session": True,
    }


def _session_identity_seal(session: object) -> str:
    if not isinstance(session, SandboxSession):
        raise _contract_failure(
            "sandbox_session_not_issued",
            "session identity requires a SandboxSession",
        )
    return digest_value(
        {
            "case_identity": _identity_value(session._case.identity),
            "channel_mode": session._channel_mode,
            "host_session_nonce": session._host_session_nonce,
            "namespace_id": session.namespace_id,
            "session_object_id": id(session),
            "execution_contract_issuance_seal": (
                session._execution_contract_issuance_seal
            ),
            "supervisor_fault_binding": (
                session._host_supervisor_fault_binding
            ),
            "visibility_capability": (
                session._visibility_capability_binding
            ),
        }
    )


class SandboxSession(AbstractContextManager["SandboxSession"]):
    """One fresh namespace and one Host-selected Candidate channel."""

    def __init__(
        self,
        case: (
            RpcCase
            | BrokerProbeCase
            | WorkspaceBrokerCase
            | BoundedBrokerSequenceCase
        ),
        closure: Mapping[str, object],
        resource_policy: ResourcePolicy | None,
        _controlled_supervisor_fault: object | None = None,
    ):
        if not isinstance(
            case,
            (
                RpcCase,
                BrokerProbeCase,
                WorkspaceBrokerCase,
                BoundedBrokerSequenceCase,
            ),
        ):
            raise _contract_failure(
                "invalid_case_request",
                "fresh_case requires one registered Host Case",
            )
        if isinstance(case, BoundedBrokerSequenceCase):
            _require_issued_bounded_broker_case(case)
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
        controlled_supervisor_fault_armed = False
        if _controlled_supervisor_fault is not None:
            if not _is_zero_model_supervisor_fault(
                _controlled_supervisor_fault
            ):
                raise _contract_failure(
                    "invalid_supervisor_fault",
                    "supervisor fault is not a private zero-model capability",
                )
            fault_token = _consume_zero_model_supervisor_fault(
                _controlled_supervisor_fault
            )
            controlled_supervisor_fault_armed = True
        self._case = case
        self._controlled_supervisor_fault = (
            controlled_supervisor_fault_armed
        )
        self._channel_mode: Literal["rpc", "broker"] = (
            "rpc" if isinstance(case, RpcCase) else "broker"
        )
        self._broker_exchange: BrokerExchange | None = None
        self._bounded_broker_sequence: BoundedBrokerSequence | None = None
        self._absolute_case_deadline: float | None = None
        self._closure = closure
        self._policy = _resolved_policy(closure, resource_policy)
        token = uuid.uuid4().hex[:12]
        self.namespace_id = f"ghb-{os.getpid():x}-{token}"
        self._host_session_nonce = uuid.uuid4().hex
        self._host_supervisor_fault_binding: str | None = None
        if controlled_supervisor_fault_armed:
            self._host_supervisor_fault_binding = (
                _register_zero_model_supervisor_session_fault(
                    self,
                    fault_token,
                )
            )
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
        self._launch_argv_fact: SandboxLaunchArgvFact | None = None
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
        self._visibility_capability_binding = (
            None
            if not isinstance(case, RpcCase)
            or case.visibility_capability is None
            else dict(
                visibility_capability_public_fact(
                    case.visibility_capability
                )
            )
        )
        try:
            (
                self._execution_contract_receipt,
                self._execution_contract_issuance_seal,
            ) = _issue_execution_contract_receipt(self)
            _bind_zero_model_supervisor_session_fault_receipt(self)
            self._host_session_identity_seal = _session_identity_seal(self)
            _SESSION_IDENTITY_REGISTRY[self] = (
                self._host_session_identity_seal
            )
        except BaseException:
            _discard_zero_model_supervisor_session_fault(self)
            raise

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
            _SESSION_IDENTITY_REGISTRY.get(self)
            != self._host_session_identity_seal
            or _session_identity_seal(self)
            != self._host_session_identity_seal
            or not isinstance(execution, SandboxExecution)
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
        fact = self._require_exact_close(execution)
        if not self._closed_clean or not fact.closed_clean:
            raise _contract_failure(
                "sandbox_close_not_clean",
                "Session close Fact is absent, dirty or changed",
            )
        return fact

    def _require_exact_close(
        self,
        execution: object,
    ) -> SessionCloseFact:
        self._require_issued_execution(execution)
        fact = self._close_fact
        if (
            self._state is not _SessionState.CLOSED
            or not isinstance(fact, SessionCloseFact)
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
        if isinstance(self._case, BoundedBrokerSequenceCase):
            _require_issued_bounded_broker_case(self._case)
            select_bounded_broker_sequence_profile(
                authority_source=self._case.authority_source,
                task_id=self._case.task_id,
                case_id=self._case.identity.case_id,
            )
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
        elif isinstance(
            self._case,
            (WorkspaceBrokerCase, BoundedBrokerSequenceCase),
        ):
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
        execution_contract = _require_execution_contract_receipt(self)
        supervisor_fault_armed = (
            _require_zero_model_supervisor_session_fault(self)
        )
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
            elif (
                isinstance(self._case, RpcCase)
                and self._case.request.operation
                == "peer_close_before_request"
            ):
                supervisor_args.extend(
                    [
                        "--probe-behavior",
                        "peer_close_before_request",
                    ]
                )
            elif isinstance(self._case, BoundedBrokerSequenceCase):
                supervisor_args.extend(
                    [
                        "--bounded-broker-behavior",
                        self._case.candidate_behavior,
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
                if isinstance(
                    self._case,
                    (WorkspaceBrokerCase, BoundedBrokerSequenceCase),
                )
                else ()
            )
            visibility_state = (
                _require_visibility_state(
                    execution_contract.visibility_state
                )
                if execution_contract.visibility_state is not None
                else None
            )
            visibility_launch_fd = (
                os.open(
                    f"/proc/self/fd/{visibility_state.descriptor}",
                    os.O_RDONLY | os.O_CLOEXEC,
                )
                if visibility_state is not None
                else None
            )
            if visibility_launch_fd is not None:
                setup_fds.append(visibility_launch_fd)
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
            if isinstance(
                self._case,
                (WorkspaceBrokerCase, BoundedBrokerSequenceCase),
            ):
                _freeze_runner_public_setup_mounts(
                    bwrap_argv,
                    self._case.setup_files,
                )
            if visibility_state is not None:
                destination = _VISIBILITY_SURFACES[
                    visibility_state.surface
                ]
                parent = str(PurePosixPath(destination).parent)
                insertion = bwrap_argv.index("--remount-ro")
                bwrap_argv[insertion:insertion] = [
                    "--dir",
                    parent,
                    "--ro-bind-data",
                    str(visibility_launch_fd),
                    destination,
                ]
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
                str(_runtime_tool_path(self._closure, "systemd-run")),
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
                    if isinstance(
                        self._case,
                        (WorkspaceBrokerCase, BoundedBrokerSequenceCase),
                    )
                    else ()
                ),
                *(
                    (visibility_launch_fd,)
                    if visibility_launch_fd is not None
                    else ()
                ),
            )
            popen_kwargs = _popen_kwargs_from_contract(
                execution_contract,
                pass_fds=pass_fds,
            )
            self._verify_materialized_inputs()
            _require_execution_contract_receipt(self)
            _validate_final_launch_contract(
                self,
                execution_contract,
                scope_argv=scope_argv,
                supervisor_fd=supervisor_fd,
                rpc_file_fd=rpc_file_fd,
                rpc_child_fd=rpc_child.fileno(),
                visibility_launch_fd=visibility_launch_fd,
                pass_fds=pass_fds,
                control_child_fd=control_child.fileno(),
            )
            self._launch_argv_fact = _issue_launch_argv_fact(
                self,
                scope_argv,
                (
                    tuple(
                        (
                            item.role,
                            item.source_fd,
                            item.destination,
                        )
                        for item in self._case.setup_files
                    )
                    if isinstance(
                        self._case,
                        (WorkspaceBrokerCase, BoundedBrokerSequenceCase),
                    )
                    else ()
                ),
            )
            _require_launch_argv_fact(
                self._launch_argv_fact,
                current_argv=scope_argv,
            )
            if isinstance(self._case, BoundedBrokerSequenceCase):
                _require_issued_bounded_broker_case(self._case)
                select_bounded_broker_sequence_profile(
                    authority_source=self._case.authority_source,
                    task_id=self._case.task_id,
                    case_id=self._case.identity.case_id,
                )
            process = subprocess.Popen(scope_argv, **popen_kwargs)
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
            if supervisor_fault_armed:
                _consume_zero_model_supervisor_session_fault(self)
                self.scope_properties = MappingProxyType(
                    {
                        **self.scope_properties,
                        "ControlledSupervisorFaultInjected": True,
                    }
                )
                self._launch_failure = SandboxFailure(
                    "launcher",
                    "sandbox_lifecycle_failed",
                    "controlled_supervisor_ready_failure",
                )
                self._kill_candidate_processes()
                return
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
                (
                    error.reason_code
                    if isinstance(error, SandboxContractError)
                    else type(error).__name__
                ),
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
        bounded_broker_fact = (
            self._bounded_broker_sequence.transport_fact
            if self._bounded_broker_sequence is not None
            else None
        )
        broker_events = (
            self._bounded_broker_sequence.events
            if self._bounded_broker_sequence is not None
            else (
                self._broker_exchange.events
                if self._broker_exchange is not None
                else ()
            )
        )
        accepted_digest = (
            self._case.materialized_input_digest
            if isinstance(
                self._case,
                (
                    RpcCase,
                    WorkspaceBrokerCase,
                    BoundedBrokerSequenceCase,
                ),
            )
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
            bounded_broker_sequence_fact=bounded_broker_fact,
            case_identity=self._case.identity,
            accepted_materialized_input_digest=accepted_digest,
            launch_argv_fact=self._launch_argv_fact,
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
        execution_contract = _require_execution_contract_receipt(self)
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
                request = _execution_contract_payload(
                    execution_contract
                )["fixed_request"]
                if not isinstance(request, Mapping):
                    raise _contract_failure(
                        "sandbox_contract_binding_unavailable",
                        "issued RPC request is unavailable",
                    )
                outcome = rpc.send_one_frame(
                    self._rpc.fileno(),
                    {
                        "operation": request["operation"],
                        "payload": dict(request["payload"]),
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
            broker: (
                FormalHostBroker | FormalBoundedBrokerSequence | None
            ) = None
            try:
                if isinstance(self._case, BoundedBrokerSequenceCase):
                    _require_issued_bounded_broker_case(self._case)
                    broker = open_bounded_broker_sequence(
                        authority_source=self._case.authority_source,
                        task_id=self._case.task_id,
                        declared_fd=self._rpc.fileno(),
                        identity=self._case.identity,
                        permanent_error=self._case.permanent_error,
                    )
                    self._bounded_broker_sequence = (
                        broker.serve_sequence(
                            _bounded_broker_host_protocol_deadline(
                                deadline,
                                wall_seconds=self._policy.wall_seconds,
                            )
                        )
                    )
                else:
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
            if (
                self._bounded_broker_sequence is not None
                and self._bounded_broker_sequence.transport_fact.failure_origin
                == "candidate"
                and self._bounded_broker_sequence.transport_fact.reason_code
                != "non_clean_eof"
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
        if isinstance(self._case, BoundedBrokerSequenceCase):
            if broker_error is not None:
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_init_failed",
                        type(broker_error).__name__,
                    )
                )
            if self._bounded_broker_sequence is None:
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_init_failed",
                        "missing_bounded_broker_sequence",
                    )
                )
            bounded_fact = (
                self._bounded_broker_sequence.transport_fact
            )
            if bounded_fact.failure_origin == "candidate":
                reason = bounded_fact.reason_code or bounded_fact.sequence_state
                return self._execution(
                    failure=SandboxFailure(
                        "candidate",
                        (
                            "candidate_timeout"
                            if reason
                            in {
                                "frame_timeout",
                                "non_clean_eof",
                                "response_timed_out",
                            }
                            else "broker_protocol_error"
                        ),
                        reason,
                    )
                )
            if bounded_fact.failure_origin == "runner":
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_transport_failed",
                        bounded_fact.reason_code
                        or bounded_fact.sequence_state,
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
            if bounded_fact.sequence_state != "complete":
                return self._execution(
                    failure=SandboxFailure(
                        "runner",
                        "broker_transport_failed",
                        bounded_fact.sequence_state,
                    )
                )
            return self._execution()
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
                    _invalid_rpc_response_detail(response),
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
                    _invalid_rpc_response_detail(response),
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
        _discard_zero_model_supervisor_session_fault(self)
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
    case: (
        RpcCase
        | BrokerProbeCase
        | WorkspaceBrokerCase
        | BoundedBrokerSequenceCase
    ),
    closure: Mapping[str, object],
    *,
    resource_policy: ResourcePolicy | None = None,
) -> SandboxSession:
    """Create a single-use context for one fresh Bubblewrap Candidate."""

    return SandboxSession(case, closure, resource_policy)


class _ZeroModelSupervisorFault:
    __slots__ = ("_token",)

    def __new__(cls, *_args: object, **_kwargs: object):
        raise TypeError(
            "zero-model supervisor faults are privately issued"
        )


_ZERO_MODEL_SUPERVISOR_FAULTS: dict[int, tuple[object, str]] = {}
@dataclass(frozen=True)
class _ZeroModelSupervisorSessionFault:
    host_session_nonce: str
    binding: str
    receipt_id: int | None = None
    receipt_issuance_seal: str | None = None
    consumed: bool = False


_ZERO_MODEL_SUPERVISOR_SESSIONS: weakref.WeakKeyDictionary[
    SandboxSession,
    _ZeroModelSupervisorSessionFault,
] = weakref.WeakKeyDictionary()


def _issue_zero_model_supervisor_fault() -> _ZeroModelSupervisorFault:
    capability = object.__new__(_ZeroModelSupervisorFault)
    token = uuid.uuid4().hex
    capability._token = token
    _ZERO_MODEL_SUPERVISOR_FAULTS[id(capability)] = (
        capability,
        token,
    )
    return capability


def _is_zero_model_supervisor_fault(value: object) -> bool:
    state = _ZERO_MODEL_SUPERVISOR_FAULTS.get(id(value))
    return (
        type(value) is _ZeroModelSupervisorFault
        and state is not None
        and state[0] is value
        and value._token == state[1]
    )


def _consume_zero_model_supervisor_fault(value: object) -> str:
    if not _is_zero_model_supervisor_fault(value):
        raise _contract_failure(
            "invalid_supervisor_fault",
            "zero-model supervisor fault is forged or already consumed",
        )
    token = value._token
    _ZERO_MODEL_SUPERVISOR_FAULTS.pop(id(value), None)
    return token


def _register_zero_model_supervisor_session_fault(
    session: SandboxSession,
    capability_token: str,
) -> str:
    binding = digest_value(
        {
            "capability_token": capability_token,
            "host_session_nonce": session._host_session_nonce,
            "session_id": id(session),
        }
    )
    _ZERO_MODEL_SUPERVISOR_SESSIONS[session] = (
        _ZeroModelSupervisorSessionFault(
            host_session_nonce=session._host_session_nonce,
            binding=binding,
        )
    )
    return binding


def _zero_model_supervisor_fault_binding(
    session: SandboxSession,
) -> str | None:
    state = _ZERO_MODEL_SUPERVISOR_SESSIONS.get(session)
    if (
        state is None
        or state.host_session_nonce != session._host_session_nonce
    ):
        return None
    return state.binding


def _bind_zero_model_supervisor_session_fault_receipt(
    session: SandboxSession,
) -> None:
    state = _ZERO_MODEL_SUPERVISOR_SESSIONS.get(session)
    if state is None:
        return
    _ZERO_MODEL_SUPERVISOR_SESSIONS[session] = (
        _ZeroModelSupervisorSessionFault(
            host_session_nonce=state.host_session_nonce,
            binding=state.binding,
            receipt_id=id(session._execution_contract_receipt),
            receipt_issuance_seal=(
                session._execution_contract_issuance_seal
            ),
            consumed=state.consumed,
        )
    )


def _discard_zero_model_supervisor_session_fault(
    session: SandboxSession,
) -> None:
    _ZERO_MODEL_SUPERVISOR_SESSIONS.pop(session, None)


def _require_zero_model_supervisor_session_fault(
    session: SandboxSession,
) -> bool:
    expected_binding = session._host_supervisor_fault_binding
    state = _ZERO_MODEL_SUPERVISOR_SESSIONS.get(session)
    if expected_binding is None:
        if state is not None:
            raise _contract_failure(
                "invalid_supervisor_fault",
                "unexpected supervisor fault registry state",
            )
        return False
    if (
        type(expected_binding) is not str
        or state is None
        or state.host_session_nonce != session._host_session_nonce
        or state.binding != expected_binding
        or state.receipt_id != id(session._execution_contract_receipt)
        or state.receipt_issuance_seal
        != session._execution_contract_issuance_seal
        or state.consumed
    ):
        raise _contract_failure(
            "invalid_supervisor_fault",
            "signed supervisor fault registry state is unavailable",
        )
    return True


def _consume_zero_model_supervisor_session_fault(
    session: SandboxSession,
) -> None:
    state = _ZERO_MODEL_SUPERVISOR_SESSIONS.get(session)
    if (
        state is None
        or state.host_session_nonce != session._host_session_nonce
        or state.receipt_id != id(session._execution_contract_receipt)
        or state.receipt_issuance_seal
        != session._execution_contract_issuance_seal
        or state.consumed
    ):
        raise _contract_failure(
            "invalid_supervisor_fault",
            "zero-model supervisor Session fault is not Host-bound",
        )
    _ZERO_MODEL_SUPERVISOR_SESSIONS[session] = (
        _ZeroModelSupervisorSessionFault(
            host_session_nonce=state.host_session_nonce,
            binding=state.binding,
            receipt_id=state.receipt_id,
            receipt_issuance_seal=state.receipt_issuance_seal,
            consumed=True,
        )
    )


def _fresh_zero_model_supervisor_fault_case(
    case: (
        RpcCase
        | BrokerProbeCase
        | WorkspaceBrokerCase
        | BoundedBrokerSequenceCase
    ),
    closure: Mapping[str, object],
    *,
    resource_policy: ResourcePolicy | None = None,
) -> SandboxSession:
    """Create the one closed pre-READY Host fault used by zero-model tests."""

    return SandboxSession(
        case,
        closure,
        resource_policy,
        _issue_zero_model_supervisor_fault(),
    )


def require_issued_launch_argv_fact(
    session: object,
    execution: object,
) -> SandboxLaunchArgvFact:
    """Bind the exact final launcher argv Fact to one issued execution."""

    if not isinstance(session, SandboxSession):
        raise _contract_failure(
            "launch_argv_fact_not_issued",
            "launch argv Fact requires a Host SandboxSession",
        )
    selected = session._require_issued_execution(execution)
    fact = _require_launch_argv_fact(selected.launch_argv_fact)
    state = _LAUNCH_ARGV_FACTS[id(fact)]
    if state.session is not session or fact is not session._launch_argv_fact:
        raise _contract_failure(
            "launch_argv_fact_not_issued",
            "launch argv Fact belongs to another SandboxSession",
        )
    return fact


def require_closed_execution(
    session: object,
    execution: object,
) -> SessionCloseFact:
    """Bind one unchanged execution to its cleanly closed Host Session."""

    if not isinstance(session, SandboxSession):
        raise _contract_failure(
            "sandbox_session_not_issued",
            "closed execution requires one Host SandboxSession",
        )
    return session._require_clean_close(execution)


def require_exact_closed_execution(
    session: object,
    execution: object,
) -> SessionCloseFact:
    """Bind an unchanged execution to its sealed (possibly dirty) close."""

    if not isinstance(session, SandboxSession):
        raise _contract_failure(
            "sandbox_session_not_issued",
            "closed execution requires one Host SandboxSession",
        )
    return session._require_exact_close(execution)


def require_closed_visibility_binding(
    session: object,
    execution: object,
) -> Mapping[str, str] | None:
    """Return the sealed Host mount binding after clean Session close."""

    require_closed_execution(session, execution)
    binding = session._visibility_capability_binding
    return (
        None
        if binding is None
        else MappingProxyType(dict(binding))
    )


def require_closed_execution_contract_binding(
    session: object,
    execution: object,
) -> Mapping[str, object]:
    """Project stable Host-sealed contract facts, excluding fresh identity."""

    require_closed_execution(session, execution)
    if not isinstance(session._case, RpcCase):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "visibility contract binding requires an RPC Case",
        )
    contract = _require_execution_contract_receipt(session)
    launch_fact = _require_launch_argv_fact(execution.launch_argv_fact)
    launch_state = _LAUNCH_ARGV_FACTS.get(id(launch_fact))
    if (
        launch_state is None
        or launch_state.session is not session
        or launch_fact.execution_contract_issuance_seal
        != contract.issuance_seal
        or launch_fact.execution_contract_payload_digest
        != contract.payload_digest
    ):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "final launch fact is not bound to the execution contract",
        )
    readback_names = (
        "CandidateReturnCode",
        "CgroupProcessFactsAvailable",
        "CgroupResidualEverObserved",
        "DescendantsObserved",
        "MemoryEventsDelta",
        "MemoryMax",
        "TasksMax",
    )
    readback = execution.resource_readback
    if any(name not in readback for name in readback_names):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "stable resource readback is incomplete",
        )
    payload = _execution_contract_payload(contract)
    identity = payload["case_identity"]
    if not isinstance(identity, Mapping):
        raise _contract_failure(
            "sandbox_contract_binding_unavailable",
            "issued execution identity is unavailable",
        )
    return MappingProxyType(
        {
            "case_id": identity["case_id"],
            "channel_contract_digest": (
                identity["channel_contract_digest"]
            ),
            "channel_mode": identity["channel_mode"],
            "fixed_request_digest": payload["fixed_request_digest"],
            "generation": identity["generation"],
            "resource_policy_digest": digest_value(
                payload["resource_policy"]
            ),
            "resource_readback": {
                name: _seal_value(readback[name])
                for name in readback_names
            },
            "runtime_closure_digest": payload[
                "runtime_closure_digest"
            ],
        }
    )
