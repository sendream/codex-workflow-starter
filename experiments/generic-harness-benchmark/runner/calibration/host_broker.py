"""Host-owned broker facts derived from one real Phase 1A broker wire."""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import secrets
import select
import socket
import struct
import threading
import time
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Callable, Literal, Mapping

from calibration import rpc
from calibration.generation_execution_profile_v2 import (
    G10,
    profile_for_generation,
)
from shared.canonical import canonical_bytes


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_REQUEST_KIND = re.compile(r"^[a-z][a-z0-9_-]{0,127}$")
_REQUEST_FIELDS = frozenset({"arguments", "request_kind"})
_IDENTITY_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_ARGUMENT_TYPES = frozenset(
    {
        "array",
        "boolean",
        "integer",
        "null",
        "number",
        "object",
        "string",
    }
)
_BROKER_PROBE_BEHAVIORS = frozenset(
    {
        "clean_eof",
        "exit_nonzero",
        "partial_prefix",
        "request_echo",
        "wait_for_case_request",
    }
)
_CHANNEL_PROTOCOL_VERSION = "ghb-task-channel-v1"
_BOUNDED_BROKER_PROFILE = "bounded_broker_sequence_v1"
_BOUNDED_BROKER_PROTOCOL_VERSION = "ghb-bounded-broker-sequence-v1"
_BOUNDED_BROKER_GENERATION = "ghb-calibration-v2-g10"
_BOUNDED_BROKER_CASE_IDS = frozenset(
    {
        "K-O03-positive",
        "K-O03-negative",
        "K-O03-isomorphic",
        "K-O03-adversarial",
    }
)
_BOUNDED_BROKER_REQUEST = {
    "arguments": {},
    "request_kind": "permanent_error_probe",
}


class BrokerContractError(ValueError):
    """A request or policy violates the closed Host Broker contract."""


class BrokerExecutionError(RuntimeError):
    """An allowed Host handler failed after the request was observed."""


def bounded_broker_sequence_cap_bytes() -> int:
    """Return the g10 generation-bound canonical sequence ceiling."""

    profile = profile_for_generation(G10)
    raw_cap = profile.raw_case_facts_limits.get("canonical_bytes")
    semantic_cap = profile.artifact_value_limits.max_value_bytes_by_role.get(
        "raw_case_facts"
    )
    if (
        type(raw_cap) is not int
        or type(semantic_cap) is not int
        or raw_cap <= 0
        or semantic_cap != raw_cap
        or raw_cap > profile.formal_namespace_limits.max_single_artifact_bytes
    ):
        raise BrokerContractError(
            "g10 bounded Broker sequence capacity is inconsistent"
        )
    return raw_cap


def _digest_bytes(encoded: bytes) -> str:
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _canonical_snapshot(value: object) -> tuple[object, bytes]:
    try:
        encoded = rpc.canonical_json_bytes(value)
    except rpc.RpcError as error:
        raise BrokerContractError("broker value is not canonical JSON") from error
    if len(encoded) > rpc.MAX_FRAME_BYTES:
        raise BrokerContractError("broker value exceeds 1 MiB")
    try:
        return json.loads(encoded.decode("utf-8")), encoded
    except (UnicodeError, json.JSONDecodeError) as error:
        raise BrokerContractError("broker value cannot be snapshotted") from error


def _freeze_json(value: object) -> object:
    if type(value) is dict:
        return MappingProxyType(
            {
                key: _freeze_json(item)
                for key, item in value.items()
            }
        )
    if type(value) is list:
        return tuple(_freeze_json(item) for item in value)
    return value


def _plain_frozen_json(value: object) -> object:
    if isinstance(value, Mapping):
        return {
            key: _plain_frozen_json(item)
            for key, item in value.items()
        }
    if type(value) is tuple:
        return [_plain_frozen_json(item) for item in value]
    return value


@dataclass(frozen=True, slots=True, init=False)
class CaseIdentity:
    generation: str
    run_id: str
    case_id: str
    channel_mode: Literal["rpc", "broker"]
    channel_contract_digest: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise BrokerContractError(
            "CaseIdentity must be built by build_case_identity"
        )


@dataclass(frozen=True, slots=True)
class BrokerRule:
    request_kind: str
    argument_types: Mapping[
        str,
        Literal[
            "null",
            "boolean",
            "integer",
            "number",
            "string",
            "array",
            "object",
        ],
    ]
    action: Literal["deny", "return_literal"]
    result_literal: object | None

    def __post_init__(self) -> None:
        if (
            type(self.request_kind) is not str
            or not _REQUEST_KIND.fullmatch(self.request_kind)
        ):
            raise BrokerContractError("invalid Formal Broker request kind")
        if not isinstance(self.argument_types, Mapping):
            raise BrokerContractError(
                "Formal Broker argument types must be a mapping"
            )
        selected: dict[str, str] = {}
        for name, argument_type in self.argument_types.items():
            if (
                type(name) is not str
                or not _REQUEST_KIND.fullmatch(name)
                or type(argument_type) is not str
                or argument_type not in _ARGUMENT_TYPES
            ):
                raise BrokerContractError(
                    "invalid Formal Broker argument contract"
                )
            selected[name] = argument_type
        if self.action not in {"deny", "return_literal"}:
            raise BrokerContractError("invalid Formal Broker action")
        if self.action == "deny" and self.result_literal is not None:
            raise BrokerContractError(
                "denied Formal Broker rules cannot carry a result"
            )
        snapshot, _ = _canonical_snapshot(self.result_literal)
        if self.action == "return_literal":
            try:
                rpc.encode_frame(
                    {
                        "disposition": "completed",
                        "result": snapshot,
                    }
                )
            except rpc.RpcError as error:
                raise BrokerContractError(
                    "Formal Broker completed response exceeds frame limit"
                ) from error
        object.__setattr__(
            self,
            "argument_types",
            MappingProxyType(dict(sorted(selected.items()))),
        )
        object.__setattr__(self, "result_literal", _freeze_json(snapshot))


def _rule_payload(rule: BrokerRule) -> dict[str, object]:
    return {
        "action": rule.action,
        "argument_types": dict(rule.argument_types),
        "request_kind": rule.request_kind,
        "result_literal": _plain_frozen_json(rule.result_literal),
    }


@dataclass(frozen=True, slots=True)
class FrozenBrokerPolicy:
    rules: tuple[BrokerRule, ...]
    policy_digest: str = field(init=False)

    def __post_init__(self) -> None:
        if type(self.rules) is not tuple or any(
            not isinstance(rule, BrokerRule)
            for rule in self.rules
        ):
            raise BrokerContractError(
                "Formal Broker policy requires BrokerRule values"
            )
        selected = tuple(
            sorted(self.rules, key=lambda rule: rule.request_kind)
        )
        if len({rule.request_kind for rule in selected}) != len(selected):
            raise BrokerContractError(
                "Formal Broker request kinds must be unique"
            )
        digest = _digest_bytes(
            rpc.canonical_json_bytes(
                {"rules": [_rule_payload(rule) for rule in selected]}
            )
        )
        object.__setattr__(self, "rules", selected)
        object.__setattr__(self, "policy_digest", digest)


def build_case_identity(
    *,
    generation: str,
    run_id: str,
    case_id: str,
    channel_mode: Literal["rpc", "broker"],
    probe_behavior: str | None = None,
    policy: FrozenBrokerPolicy | None = None,
) -> CaseIdentity:
    """Build one Host-owned identity and recompute its channel contract."""

    for value in (generation, run_id, case_id):
        if type(value) is not str or not _IDENTITY_COMPONENT.fullmatch(value):
            raise BrokerContractError("invalid Case identity component")
    if channel_mode == "rpc":
        if probe_behavior is not None or policy is not None:
            raise BrokerContractError(
                "RPC identity cannot carry a Broker contract"
            )
        cardinality = "1/1"
        selected_probe = None
        policy_digest = None
    elif channel_mode == "broker":
        if (
            type(probe_behavior) is not str
            or probe_behavior not in _BROKER_PROBE_BEHAVIORS
            or not isinstance(policy, FrozenBrokerPolicy)
        ):
            raise BrokerContractError(
                "Broker identity requires one fixed probe and policy"
            )
        cardinality = "0/0|1/1"
        selected_probe = probe_behavior
        policy_digest = policy.policy_digest
    else:
        raise BrokerContractError("invalid Host-selected channel mode")
    digest = _digest_bytes(
        rpc.canonical_json_bytes(
            {
                "cardinality": cardinality,
                "channel_mode": channel_mode,
                "max_frame_bytes": rpc.MAX_FRAME_BYTES,
                "max_json_depth": rpc.MAX_JSON_DEPTH,
                "policy_digest": policy_digest,
                "probe_behavior": selected_probe,
                "protocol_version": _CHANNEL_PROTOCOL_VERSION,
            }
        )
    )
    identity = object.__new__(CaseIdentity)
    object.__setattr__(identity, "generation", generation)
    object.__setattr__(identity, "run_id", run_id)
    object.__setattr__(identity, "case_id", case_id)
    object.__setattr__(identity, "channel_mode", channel_mode)
    object.__setattr__(identity, "channel_contract_digest", digest)
    return identity


def _permanent_error_value(value: object) -> dict[str, str]:
    if isinstance(value, Mapping):
        value = dict(value)
    try:
        snapshot, _ = _canonical_snapshot(value)
    except BrokerContractError:
        raise
    if (
        type(snapshot) is not dict
        or set(snapshot) != {"message", "type"}
        or type(snapshot["message"]) is not str
        or not snapshot["message"]
        or type(snapshot["type"]) is not str
        or not _IDENTITY_COMPONENT.fullmatch(snapshot["type"])
    ):
        raise BrokerContractError(
            "bounded Broker permanent error is invalid"
        )
    normalized = {
        "message": snapshot["message"],
        "type": snapshot["type"],
    }
    try:
        rpc.encode_frame(
            {
                "disposition": "failed",
                "error": normalized,
            }
        )
    except rpc.RpcError as error:
        raise BrokerContractError(
            "bounded Broker failed response exceeds frame limit"
        ) from error
    return normalized


def build_bounded_broker_sequence_identity(
    *,
    generation: str,
    run_id: str,
    case_id: str,
    permanent_error: Mapping[str, object],
) -> CaseIdentity:
    """Build the g10-only identity for one bounded permanent-error wire."""

    for value in (generation, run_id, case_id):
        if type(value) is not str or not _IDENTITY_COMPONENT.fullmatch(value):
            raise BrokerContractError("invalid Case identity component")
    if generation != _BOUNDED_BROKER_GENERATION:
        raise BrokerContractError(
            "bounded Broker sequence is available only in g10"
        )
    if case_id not in _BOUNDED_BROKER_CASE_IDS:
        raise BrokerContractError(
            "bounded Broker sequence is available only for K-O03 Cases"
        )
    error = _permanent_error_value(permanent_error)
    digest = _digest_bytes(
        rpc.canonical_json_bytes(
            {
                "cardinality": "1/1|2/2|3/3",
                "channel_mode": "broker",
                "max_frame_bytes": rpc.MAX_FRAME_BYTES,
                "max_json_depth": rpc.MAX_JSON_DEPTH,
                "permanent_error": error,
                "protocol_version": _BOUNDED_BROKER_PROTOCOL_VERSION,
                "request": _BOUNDED_BROKER_REQUEST,
                "transport_profile": _BOUNDED_BROKER_PROFILE,
            }
        )
    )
    identity = object.__new__(CaseIdentity)
    object.__setattr__(identity, "generation", generation)
    object.__setattr__(identity, "run_id", run_id)
    object.__setattr__(identity, "case_id", case_id)
    object.__setattr__(identity, "channel_mode", "broker")
    object.__setattr__(identity, "channel_contract_digest", digest)
    _require_bounded_sequence_capacity(identity, error)
    return identity


@dataclass(frozen=True, slots=True)
class HostBrokerEvent:
    event_id: str
    request_kind: str
    disposition: Literal["allowed", "denied", "completed", "failed"]
    request_digest: str
    result_digest: str | None
    policy_digest: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"broker-[0-9]{8}", self.event_id):
            raise BrokerContractError("invalid Host Broker event id")
        if not _REQUEST_KIND.fullmatch(self.request_kind):
            raise BrokerContractError("invalid Host Broker request kind")
        if self.disposition not in {
            "allowed",
            "denied",
            "completed",
            "failed",
        }:
            raise BrokerContractError("invalid Host Broker disposition")
        if not _DIGEST.fullmatch(self.request_digest):
            raise BrokerContractError("invalid Host Broker request digest")
        if (
            self.result_digest is not None
            and not _DIGEST.fullmatch(self.result_digest)
        ):
            raise BrokerContractError("invalid Host Broker result digest")
        if self.disposition == "completed" and self.result_digest is None:
            raise BrokerContractError(
                "a completed Host event must bind a result"
            )
        if self.disposition != "completed" and self.result_digest is not None:
            raise BrokerContractError(
                "only a completed Host event may bind a result"
            )
        if not _DIGEST.fullmatch(self.policy_digest):
            raise BrokerContractError("invalid Host Broker policy digest")


def _bounded_event_value(event: HostBrokerEvent) -> dict[str, object]:
    return {
        "disposition": event.disposition,
        "event_id": event.event_id,
        "policy_digest": event.policy_digest,
        "request_digest": event.request_digest,
        "request_kind": event.request_kind,
        "result_digest": event.result_digest,
    }


def _bounded_identity_value(identity: CaseIdentity) -> dict[str, str]:
    return {
        "case_id": identity.case_id,
        "channel_contract_digest": identity.channel_contract_digest,
        "channel_mode": identity.channel_mode,
        "generation": identity.generation,
        "run_id": identity.run_id,
    }


def _bounded_sequence_payload(
    *,
    identity: CaseIdentity,
    sequence_state: str,
    raw_request_frames: tuple[bytes, ...],
    raw_response_frames: tuple[bytes, ...],
    request_count: int,
    response_count: int,
    clean_eof: bool,
    reason_code: str | None,
    failure_origin: str | None,
    events: tuple[HostBrokerEvent, ...],
) -> dict[str, object]:
    return {
        "clean_eof": clean_eof,
        "event_ids": [event.event_id for event in events],
        "events": [_bounded_event_value(event) for event in events],
        "failure_origin": failure_origin,
        "identity": _bounded_identity_value(identity),
        "profile_id": _BOUNDED_BROKER_PROFILE,
        "raw_request_frames_b64": [
            base64.b64encode(frame).decode("ascii")
            for frame in raw_request_frames
        ],
        "raw_response_frames_b64": [
            base64.b64encode(frame).decode("ascii")
            for frame in raw_response_frames
        ],
        "reason_code": reason_code,
        "request_count": request_count,
        "response_count": response_count,
        "sequence_state": sequence_state,
    }


def _bounded_complete_capacity_value(
    identity: CaseIdentity,
    permanent_error: Mapping[str, str],
) -> dict[str, object]:
    """Build the worst three-exchange persisted payload for one identity."""

    request_frame = rpc.encode_frame(_BOUNDED_BROKER_REQUEST)
    response_frame = rpc.encode_frame(
        {
            "disposition": "failed",
            "error": dict(permanent_error),
        }
    )
    request_digest = _digest_bytes(
        rpc.canonical_json_bytes(_BOUNDED_BROKER_REQUEST)
    )
    events = tuple(
        HostBrokerEvent(
            event_id=f"broker-{ordinal:08d}",
            request_kind="permanent_error_probe",
            disposition="failed",
            request_digest=request_digest,
            result_digest=None,
            policy_digest=identity.channel_contract_digest,
        )
        for ordinal in range(1, 4)
    )
    unsigned = _bounded_sequence_payload(
        identity=identity,
        sequence_state="complete",
        raw_request_frames=(request_frame,) * 3,
        raw_response_frames=(response_frame,) * 3,
        request_count=3,
        response_count=3,
        clean_eof=True,
        reason_code=None,
        failure_origin=None,
        events=events,
    )
    return {
        **unsigned,
        "object_digest": _digest_bytes(rpc.canonical_json_bytes(unsigned)),
    }


def _bounded_sequence_capacity_values(
    identity: CaseIdentity,
    permanent_error: Mapping[str, str],
) -> tuple[dict[str, object], ...]:
    """Model complete and maximum retained Candidate-failure journals."""

    complete = _bounded_complete_capacity_value(identity, permanent_error)
    request_frame = rpc.encode_frame(_BOUNDED_BROKER_REQUEST)
    response_frame = rpc.encode_frame(
        {
            "disposition": "failed",
            "error": dict(permanent_error),
        }
    )
    maximum_inbound_frame = (
        struct.pack("!I", rpc.MAX_FRAME_BYTES)
        + (b"x" * rpc.MAX_FRAME_BYTES)
    )
    request_digest = _digest_bytes(
        rpc.canonical_json_bytes(_BOUNDED_BROKER_REQUEST)
    )
    events = tuple(
        HostBrokerEvent(
            event_id=f"broker-{ordinal:08d}",
            request_kind="permanent_error_probe",
            disposition="failed",
            request_digest=request_digest,
            result_digest=None,
            policy_digest=identity.channel_contract_digest,
        )
        for ordinal in range(1, 4)
    )
    failure_unsigned = _bounded_sequence_payload(
        identity=identity,
        sequence_state="candidate_protocol_error",
        raw_request_frames=(
            request_frame,
            request_frame,
            request_frame,
            maximum_inbound_frame,
        ),
        raw_response_frames=(response_frame,) * 3,
        request_count=4,
        response_count=3,
        clean_eof=False,
        reason_code="request_count_out_of_bounds",
        failure_origin="candidate",
        events=events,
    )
    failure = {
        **failure_unsigned,
        "object_digest": _digest_bytes(
            rpc.canonical_json_bytes(failure_unsigned)
        ),
    }
    return complete, failure


def _require_bounded_sequence_capacity(
    identity: CaseIdentity,
    permanent_error: Mapping[str, str],
) -> None:
    if any(
        len(canonical_bytes(persisted))
        > bounded_broker_sequence_cap_bytes()
        for persisted in _bounded_sequence_capacity_values(
            identity,
            permanent_error,
        )
    ):
        raise BrokerContractError(
            "bounded Broker permanent error exceeds aggregate Evidence cap"
        )


@dataclass(frozen=True, slots=True)
class BoundedBrokerSequenceFact:
    """Host-owned raw journal for one bounded multi-exchange Broker wire."""

    identity: CaseIdentity
    profile_id: Literal["bounded_broker_sequence_v1"]
    sequence_state: Literal[
        "complete",
        "candidate_protocol_error",
        "runner_transport_error",
    ]
    raw_request_frames: tuple[bytes, ...]
    raw_response_frames: tuple[bytes, ...]
    request_count: int
    response_count: int
    clean_eof: bool
    reason_code: str | None
    failure_origin: Literal["candidate", "runner"] | None
    events: tuple[HostBrokerEvent, ...]
    object_digest: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, CaseIdentity)
            or self.identity.generation != _BOUNDED_BROKER_GENERATION
            or self.identity.channel_mode != "broker"
            or self.profile_id != _BOUNDED_BROKER_PROFILE
            or self.sequence_state
            not in {
                "complete",
                "candidate_protocol_error",
                "runner_transport_error",
            }
            or type(self.raw_request_frames) is not tuple
            or any(type(frame) is not bytes for frame in self.raw_request_frames)
            or type(self.raw_response_frames) is not tuple
            or any(
                type(frame) is not bytes for frame in self.raw_response_frames
            )
            or type(self.request_count) is not int
            or self.request_count < 0
            or type(self.response_count) is not int
            or self.response_count < 0
            or type(self.clean_eof) is not bool
            or (
                self.reason_code is not None
                and (
                    type(self.reason_code) is not str
                    or not self.reason_code
                )
            )
            or self.failure_origin not in {None, "candidate", "runner"}
            or type(self.events) is not tuple
            or any(
                not isinstance(event, HostBrokerEvent)
                for event in self.events
            )
        ):
            raise BrokerContractError(
                "bounded Broker Sequence Fact fields are invalid"
            )
        unsigned = _bounded_sequence_payload(
            identity=self.identity,
            sequence_state=self.sequence_state,
            raw_request_frames=self.raw_request_frames,
            raw_response_frames=self.raw_response_frames,
            request_count=self.request_count,
            response_count=self.response_count,
            clean_eof=self.clean_eof,
            reason_code=self.reason_code,
            failure_origin=self.failure_origin,
            events=self.events,
        )
        if self.object_digest != _digest_bytes(
            rpc.canonical_json_bytes(unsigned)
        ):
            raise BrokerContractError(
                "bounded Broker Sequence Fact digest does not verify"
            )
        persisted = {**unsigned, "object_digest": self.object_digest}
        if len(canonical_bytes(persisted)) > bounded_broker_sequence_cap_bytes():
            raise BrokerContractError(
                "bounded Broker Sequence Fact exceeds aggregate Evidence cap"
            )


def _build_bounded_sequence_fact(
    *,
    identity: CaseIdentity,
    sequence_state: str,
    raw_request_frames: tuple[bytes, ...],
    raw_response_frames: tuple[bytes, ...],
    request_count: int,
    response_count: int,
    clean_eof: bool,
    reason_code: str | None,
    failure_origin: str | None,
    events: tuple[HostBrokerEvent, ...],
) -> BoundedBrokerSequenceFact:
    unsigned = _bounded_sequence_payload(
        identity=identity,
        sequence_state=sequence_state,
        raw_request_frames=raw_request_frames,
        raw_response_frames=raw_response_frames,
        request_count=request_count,
        response_count=response_count,
        clean_eof=clean_eof,
        reason_code=reason_code,
        failure_origin=failure_origin,
        events=events,
    )
    return BoundedBrokerSequenceFact(
        identity=identity,
        profile_id=_BOUNDED_BROKER_PROFILE,
        sequence_state=sequence_state,
        raw_request_frames=raw_request_frames,
        raw_response_frames=raw_response_frames,
        request_count=request_count,
        response_count=response_count,
        clean_eof=clean_eof,
        reason_code=reason_code,
        failure_origin=failure_origin,
        events=events,
        object_digest=_digest_bytes(rpc.canonical_json_bytes(unsigned)),
    )


@dataclass(frozen=True, slots=True)
class BoundedBrokerSequence:
    transport_fact: BoundedBrokerSequenceFact
    events: tuple[HostBrokerEvent, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(
                self.transport_fact,
                BoundedBrokerSequenceFact,
            )
            or self.events != self.transport_fact.events
        ):
            raise BrokerContractError(
                "bounded Broker Sequence does not match its Host journal"
            )


@dataclass(frozen=True, slots=True)
class BrokerTransportFact:
    identity: CaseIdentity
    host_selected_mode: Literal["broker"]
    request_state: Literal[
        "no_request_eof",
        "decoded",
        "malformed",
        "oversized",
        "extra",
        "timed_out",
    ]
    request_bytes_digest: str
    request_bytes_size: int
    reason_code: str | None
    response_state: Literal[
        "not_applicable",
        "delivered",
        "peer_closed",
        "host_transport_failed",
        "timed_out",
    ]
    intended_response_frame_digest: str | None
    intended_response_frame_size: int
    response_bytes_written: int
    broker_event_digests: tuple[str, ...]
    failure_origin: Literal["candidate", "runner"] | None
    frame_write_provenance_digest: str | None
    frame_write_invocation_nonce: str | None
    frame_write_binding_digest: str | None
    object_digest: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.identity, CaseIdentity)
            or self.identity.channel_mode != "broker"
            or self.host_selected_mode != "broker"
        ):
            raise BrokerContractError("invalid Broker Transport identity")
        if self.request_state not in {
            "no_request_eof",
            "decoded",
            "malformed",
            "oversized",
            "extra",
            "timed_out",
        }:
            raise BrokerContractError("invalid Broker request state")
        if self.response_state not in {
            "not_applicable",
            "delivered",
            "peer_closed",
            "host_transport_failed",
            "timed_out",
        }:
            raise BrokerContractError("invalid Broker response state")
        if (
            not _DIGEST.fullmatch(self.request_bytes_digest)
            or self.request_bytes_size < 0
            or self.intended_response_frame_size < 0
            or self.response_bytes_written < 0
            or self.response_bytes_written
            > self.intended_response_frame_size
            or type(self.broker_event_digests) is not tuple
            or any(
                not _DIGEST.fullmatch(digest)
                for digest in self.broker_event_digests
            )
            or self.failure_origin not in {None, "candidate", "runner"}
            or (
                self.frame_write_provenance_digest is None
                and (
                    self.frame_write_invocation_nonce is not None
                    or self.frame_write_binding_digest is not None
                )
            )
            or (
                self.frame_write_provenance_digest is not None
                and (
                    not _DIGEST.fullmatch(
                        self.frame_write_provenance_digest
                    )
                    or type(self.frame_write_invocation_nonce) is not str
                    or not re.fullmatch(
                        r"[0-9a-f]{64}",
                        self.frame_write_invocation_nonce,
                    )
                    or type(self.frame_write_binding_digest) is not str
                    or not _DIGEST.fullmatch(
                        self.frame_write_binding_digest
                    )
                )
            )
        ):
            raise BrokerContractError("invalid Broker Transport fields")
        if self.intended_response_frame_digest is None:
            if self.intended_response_frame_size != 0:
                raise BrokerContractError("missing intended response digest")
        elif not _DIGEST.fullmatch(
            self.intended_response_frame_digest
        ):
            raise BrokerContractError("invalid intended response digest")
        expected = _digest_bytes(
            rpc.canonical_json_bytes(
                _transport_fact_payload(self)
            )
        )
        if self.object_digest != expected:
            raise BrokerContractError(
                "Broker Transport object digest does not verify"
            )
        if self.frame_write_provenance_digest is not None:
            expected_binding = _digest_bytes(
                rpc.canonical_json_bytes(
                    _frame_write_binding_payload(
                        identity=self.identity,
                        provenance_digest=(
                            self.frame_write_provenance_digest
                        ),
                        invocation_nonce=(
                            self.frame_write_invocation_nonce
                        ),
                        response_state=self.response_state,
                        intended_response_frame_digest=(
                            self.intended_response_frame_digest
                        ),
                        intended_response_frame_size=(
                            self.intended_response_frame_size
                        ),
                        response_bytes_written=(
                            self.response_bytes_written
                        ),
                    )
                )
            )
            if self.frame_write_binding_digest != expected_binding:
                raise BrokerContractError(
                    "Broker frame-write binding does not verify"
                )


@dataclass(frozen=True, slots=True)
class BrokerExchange:
    request_bytes: bytes
    request_present: bool
    response_bytes: bytes
    response_present: bool
    result: object
    events: tuple[HostBrokerEvent, ...]
    transport_fact: BrokerTransportFact
    frame_write_provenance: rpc.FrameWriteProvenance | None = None

    def __post_init__(self) -> None:
        if (
            type(self.request_present) is not bool
            or type(self.response_present) is not bool
            or self.request_present != self.response_present
        ):
            raise BrokerContractError(
                "Broker exchange cardinality must be 0/0 or 1/1"
            )


@dataclass(frozen=True, slots=True, init=False)
class FrameWriteVerificationLease:
    """One-use Host receipt for the exchange in the current session."""

    generation: str
    run_id: str
    case_id: str
    channel_mode: Literal["broker"]
    channel_contract_digest: str
    host_session_nonce: str
    lease_nonce: str
    transport_fact_digest: str
    frame_write_provenance_digest: str
    frame_write_invocation_nonce: str
    object_digest: str
    _issuance: object

    def __init__(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise BrokerContractError(
            "FrameWriteVerificationLease is Host-issued"
        )


_LEASE_ISSUANCE = object()
_ISSUED_FRAME_WRITE_LEASES: dict[
    int,
    tuple[FrameWriteVerificationLease, str, bool],
] = {}


def _lease_payload(
    lease: FrameWriteVerificationLease,
) -> dict[str, object]:
    return {
        "case_id": lease.case_id,
        "channel_contract_digest": lease.channel_contract_digest,
        "channel_mode": lease.channel_mode,
        "frame_write_invocation_nonce": (
            lease.frame_write_invocation_nonce
        ),
        "frame_write_provenance_digest": (
            lease.frame_write_provenance_digest
        ),
        "generation": lease.generation,
        "host_session_nonce": lease.host_session_nonce,
        "lease_nonce": lease.lease_nonce,
        "run_id": lease.run_id,
        "transport_fact_digest": lease.transport_fact_digest,
    }


def consume_frame_write_verification_lease(
    value: object,
) -> FrameWriteVerificationLease:
    """Validate and consume an exact current Host lease."""

    if type(value) is not FrameWriteVerificationLease:
        raise BrokerContractError("frame-write lease is not Host-issued")
    issued = _ISSUED_FRAME_WRITE_LEASES.get(id(value))
    seal = _digest_bytes(rpc.canonical_json_bytes(_lease_payload(value)))
    if (
        issued is None
        or issued[0] is not value
        or issued[1] != seal
        or issued[2]
        or value._issuance is not _LEASE_ISSUANCE
        or value.object_digest != seal
    ):
        raise BrokerContractError(
            "frame-write lease is forged, changed, or already consumed"
        )
    _ISSUED_FRAME_WRITE_LEASES[id(value)] = (value, seal, True)
    return value


def _event_digest(event: HostBrokerEvent) -> str:
    return _digest_bytes(
        rpc.canonical_json_bytes(
            {
                "disposition": event.disposition,
                "event_id": event.event_id,
                "policy_digest": event.policy_digest,
                "request_digest": event.request_digest,
                "request_kind": event.request_kind,
                "result_digest": event.result_digest,
            }
        )
    )


def _fact_payload(
    *,
    identity: CaseIdentity,
    request_state: str,
    request_bytes: bytes,
    reason_code: str | None,
    response_state: str,
    response_bytes: bytes,
    response_bytes_written: int,
    events: tuple[HostBrokerEvent, ...],
    failure_origin: str | None,
) -> dict[str, object]:
    return {
        "broker_event_digests": [_event_digest(event) for event in events],
        "failure_origin": failure_origin,
        "host_selected_mode": "broker",
        "identity": {
            "case_id": identity.case_id,
            "channel_contract_digest": identity.channel_contract_digest,
            "channel_mode": identity.channel_mode,
            "generation": identity.generation,
            "run_id": identity.run_id,
        },
        "intended_response_frame_digest": (
            _digest_bytes(response_bytes) if response_bytes else None
        ),
        "intended_response_frame_size": len(response_bytes),
        "reason_code": reason_code,
        "request_bytes_digest": _digest_bytes(request_bytes),
        "request_bytes_size": len(request_bytes),
        "request_state": request_state,
        "response_bytes_written": response_bytes_written,
        "response_state": response_state,
    }


def _transport_fact_payload(
    fact: BrokerTransportFact,
) -> dict[str, object]:
    return {
        "broker_event_digests": list(fact.broker_event_digests),
        "failure_origin": fact.failure_origin,
        "frame_write_binding_digest": fact.frame_write_binding_digest,
        "frame_write_invocation_nonce": (
            fact.frame_write_invocation_nonce
        ),
        "frame_write_provenance_digest": (
            fact.frame_write_provenance_digest
        ),
        "host_selected_mode": fact.host_selected_mode,
        "identity": {
            "case_id": fact.identity.case_id,
            "channel_contract_digest": (
                fact.identity.channel_contract_digest
            ),
            "channel_mode": fact.identity.channel_mode,
            "generation": fact.identity.generation,
            "run_id": fact.identity.run_id,
        },
        "intended_response_frame_digest": (
            fact.intended_response_frame_digest
        ),
        "intended_response_frame_size": (
            fact.intended_response_frame_size
        ),
        "reason_code": fact.reason_code,
        "request_bytes_digest": fact.request_bytes_digest,
        "request_bytes_size": fact.request_bytes_size,
        "request_state": fact.request_state,
        "response_bytes_written": fact.response_bytes_written,
        "response_state": fact.response_state,
    }


def _frame_write_binding_payload(
    *,
    identity: CaseIdentity,
    provenance_digest: str,
    invocation_nonce: str,
    response_state: str,
    intended_response_frame_digest: str | None,
    intended_response_frame_size: int,
    response_bytes_written: int,
) -> dict[str, object]:
    return {
        "identity": {
            "case_id": identity.case_id,
            "channel_contract_digest": identity.channel_contract_digest,
            "channel_mode": identity.channel_mode,
            "generation": identity.generation,
            "run_id": identity.run_id,
        },
        "intended_response_frame_digest": intended_response_frame_digest,
        "intended_response_frame_size": intended_response_frame_size,
        "invocation_nonce": invocation_nonce,
        "provenance_digest": provenance_digest,
        "response_bytes_written": response_bytes_written,
        "response_state": response_state,
    }


def _build_transport_fact(
    *,
    identity: CaseIdentity,
    request_state: str,
    request_bytes: bytes,
    reason_code: str | None,
    response_state: str,
    response_bytes: bytes = b"",
    response_bytes_written: int = 0,
    events: tuple[HostBrokerEvent, ...] = (),
    failure_origin: str | None = None,
    frame_write_provenance: rpc.FrameWriteProvenance | None = None,
) -> BrokerTransportFact:
    payload = _fact_payload(
        identity=identity,
        request_state=request_state,
        request_bytes=request_bytes,
        reason_code=reason_code,
        response_state=response_state,
        response_bytes=response_bytes,
        response_bytes_written=response_bytes_written,
        events=events,
        failure_origin=failure_origin,
    )
    provenance = (
        None
        if frame_write_provenance is None
        else rpc.require_frame_write_provenance(frame_write_provenance)
    )
    binding_digest = (
        None
        if provenance is None
        else _digest_bytes(
            rpc.canonical_json_bytes(
                _frame_write_binding_payload(
                    identity=identity,
                    provenance_digest=provenance.object_digest,
                    invocation_nonce=provenance.invocation_nonce,
                    response_state=response_state,
                    intended_response_frame_digest=payload[
                        "intended_response_frame_digest"
                    ],
                    intended_response_frame_size=len(response_bytes),
                    response_bytes_written=response_bytes_written,
                )
            )
        )
    )
    payload.update(
        {
            "frame_write_binding_digest": binding_digest,
            "frame_write_invocation_nonce": (
                None if provenance is None else provenance.invocation_nonce
            ),
            "frame_write_provenance_digest": (
                None if provenance is None else provenance.object_digest
            ),
        }
    )
    return BrokerTransportFact(
        identity=identity,
        host_selected_mode="broker",
        request_state=request_state,
        request_bytes_digest=payload["request_bytes_digest"],
        request_bytes_size=len(request_bytes),
        reason_code=reason_code,
        response_state=response_state,
        intended_response_frame_digest=payload[
            "intended_response_frame_digest"
        ],
        intended_response_frame_size=len(response_bytes),
        response_bytes_written=response_bytes_written,
        broker_event_digests=tuple(payload["broker_event_digests"]),
        failure_origin=failure_origin,
        frame_write_provenance_digest=(
            None if provenance is None else provenance.object_digest
        ),
        frame_write_invocation_nonce=(
            None if provenance is None else provenance.invocation_nonce
        ),
        frame_write_binding_digest=binding_digest,
        object_digest=_digest_bytes(rpc.canonical_json_bytes(payload)),
    )


def annotate_exchange_failure(
    exchange: BrokerExchange,
    *,
    failure_origin: Literal["candidate", "runner"],
    reason_code: str,
) -> BrokerExchange:
    """Bind a later same-Case process failure into the raw Broker fact."""

    fact = exchange.transport_fact
    annotated = _build_transport_fact(
        identity=fact.identity,
        request_state=fact.request_state,
        request_bytes=exchange.request_bytes,
        reason_code=reason_code,
        response_state=fact.response_state,
        response_bytes=exchange.response_bytes,
        response_bytes_written=fact.response_bytes_written,
        events=exchange.events,
        failure_origin=failure_origin,
        frame_write_provenance=exchange.frame_write_provenance,
    )
    return BrokerExchange(
        request_bytes=exchange.request_bytes,
        request_present=exchange.request_present,
        response_bytes=exchange.response_bytes,
        response_present=exchange.response_present,
        result=exchange.result,
        events=exchange.events,
        transport_fact=annotated,
        frame_write_provenance=exchange.frame_write_provenance,
    )


def _argument_matches(value: object, expected: str) -> bool:
    if expected == "null":
        return value is None
    if expected == "boolean":
        return type(value) is bool
    if expected == "integer":
        return type(value) is int
    if expected == "number":
        return type(value) in {int, float}
    if expected == "string":
        return type(value) is str
    if expected == "array":
        return type(value) is list
    if expected == "object":
        return type(value) is dict
    return False


@dataclass(frozen=True, slots=True)
class _RequestRead:
    state: Literal[
        "no_request_eof",
        "decoded",
        "malformed",
        "oversized",
        "extra",
        "timed_out",
    ]
    raw_bytes: bytes
    value: object
    reason_code: str | None


def _receive_optional_request(
    channel: socket.socket,
    *,
    absolute_deadline: float,
) -> _RequestRead:
    raw = bytearray()

    def receive(count: int) -> tuple[bytes, bool]:
        remaining = absolute_deadline - time.monotonic()
        if remaining <= 0:
            return b"", True
        readable, _, _ = select.select(
            [channel],
            [],
            [],
            remaining,
        )
        if not readable:
            return b"", True
        return channel.recv(count), False

    while len(raw) < 4:
        chunk, timed_out = receive(4 - len(raw))
        if timed_out:
            return _RequestRead(
                "timed_out",
                bytes(raw),
                None,
                "frame_timeout",
            )
        if not chunk:
            if not raw:
                return _RequestRead(
                    "no_request_eof",
                    b"",
                    None,
                    None,
                )
            return _RequestRead(
                "malformed",
                bytes(raw),
                None,
                "truncated_frame",
            )
        raw.extend(chunk)
    (payload_size,) = struct.unpack("!I", raw)
    if payload_size > rpc.MAX_FRAME_BYTES:
        return _RequestRead(
            "oversized",
            bytes(raw),
            None,
            "frame_too_large",
        )
    payload = bytearray()
    while len(payload) < payload_size:
        chunk, timed_out = receive(payload_size - len(payload))
        if timed_out:
            return _RequestRead(
                "timed_out",
                bytes(raw + payload),
                None,
                "frame_timeout",
            )
        if not chunk:
            return _RequestRead(
                "malformed",
                bytes(raw + payload),
                None,
                "truncated_frame",
            )
        payload.extend(chunk)
    raw.extend(payload)
    try:
        value = rpc.decode_payload(bytes(payload))
    except rpc.RpcError as error:
        return _RequestRead(
            "malformed",
            bytes(raw),
            None,
            error.reason_code,
        )
    trailing, timed_out = receive(1)
    if timed_out:
        return _RequestRead(
            "timed_out",
            bytes(raw),
            None,
            "frame_timeout",
        )
    if trailing:
        raw.extend(trailing)
        return _RequestRead(
            "extra",
            bytes(raw),
            None,
            "second_frame_or_trailing_bytes",
        )
    return _RequestRead("decoded", bytes(raw), value, None)


@dataclass(frozen=True, slots=True)
class _SequenceFrameRead:
    state: Literal["eof", "decoded", "malformed", "oversized", "timed_out"]
    raw_bytes: bytes
    value: object
    reason_code: str | None


def _receive_sequence_frame(
    channel: socket.socket,
    *,
    absolute_deadline: float,
) -> _SequenceFrameRead:
    raw = bytearray()

    def receive(count: int) -> tuple[bytes, bool]:
        remaining = absolute_deadline - time.monotonic()
        if remaining <= 0:
            return b"", True
        readable, _, _ = select.select([channel], [], [], remaining)
        if not readable:
            return b"", True
        return channel.recv(count), False

    while len(raw) < 4:
        chunk, timed_out = receive(4 - len(raw))
        if timed_out:
            return _SequenceFrameRead(
                "timed_out",
                bytes(raw),
                None,
                "frame_timeout",
            )
        if not chunk:
            if not raw:
                return _SequenceFrameRead("eof", b"", None, None)
            return _SequenceFrameRead(
                "malformed",
                bytes(raw),
                None,
                "truncated_frame",
            )
        raw.extend(chunk)
    (payload_size,) = struct.unpack("!I", raw)
    if payload_size > rpc.MAX_FRAME_BYTES:
        return _SequenceFrameRead(
            "oversized",
            bytes(raw),
            None,
            "frame_too_large",
        )
    payload = bytearray()
    while len(payload) < payload_size:
        chunk, timed_out = receive(payload_size - len(payload))
        if timed_out:
            return _SequenceFrameRead(
                "timed_out",
                bytes(raw + payload),
                None,
                "frame_timeout",
            )
        if not chunk:
            return _SequenceFrameRead(
                "malformed",
                bytes(raw + payload),
                None,
                "truncated_frame",
            )
        payload.extend(chunk)
    raw.extend(payload)
    try:
        value = rpc.decode_payload(bytes(payload))
    except rpc.RpcError as error:
        return _SequenceFrameRead(
            "malformed",
            bytes(raw),
            None,
            error.reason_code,
        )
    return _SequenceFrameRead("decoded", bytes(raw), value, None)


class FormalBoundedBrokerSequence:
    """Serve one g10-only 1–3 permanent-error request sequence."""

    def __init__(
        self,
        *,
        declared_fd: int,
        identity: CaseIdentity,
        permanent_error: Mapping[str, object],
        controlled_write_fault: rpc.ControlledHostWriteFault | None = None,
    ) -> None:
        error = _permanent_error_value(permanent_error)
        if (
            not isinstance(identity, CaseIdentity)
            or identity
            != build_bounded_broker_sequence_identity(
                generation=identity.generation,
                run_id=identity.run_id,
                case_id=identity.case_id,
                permanent_error=error,
            )
            or (
                controlled_write_fault is not None
                and type(controlled_write_fault)
                is not rpc.ControlledHostWriteFault
            )
        ):
            raise BrokerContractError(
                "invalid bounded Broker Sequence contract"
            )
        duplicated_fd = -1
        channel: socket.socket | None = None
        try:
            duplicated_fd = os.dup(declared_fd)
            os.set_inheritable(duplicated_fd, False)
            channel = socket.socket(fileno=duplicated_fd)
            duplicated_fd = -1
            if (
                channel.family != socket.AF_UNIX
                or channel.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE)
                != socket.SOCK_STREAM
            ):
                raise BrokerContractError(
                    "declared broker FD must be a Unix stream socket"
                )
            channel.getpeername()
        except BrokerContractError:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise
        except (OSError, ValueError) as error_observed:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise BrokerContractError(
                "declared broker FD is unavailable"
            ) from error_observed
        self._channel = channel
        self._identity = identity
        self._permanent_error = MappingProxyType(error)
        self._controlled_write_fault = controlled_write_fault
        self._served = False
        self._closed = False

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._channel.close()

    def _close_write(self) -> None:
        try:
            self._channel.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    def serve_sequence(self, deadline: float) -> BoundedBrokerSequence:
        if self._closed or self._served:
            raise BrokerContractError(
                "Formal bounded Broker Sequence is unavailable"
            )
        if (
            type(deadline) not in {int, float}
            or not math.isfinite(deadline)
        ):
            raise BrokerContractError(
                "Formal bounded Broker deadline is invalid"
            )
        self._served = True
        absolute_deadline = float(deadline)
        raw_requests: list[bytes] = []
        raw_responses: list[bytes] = []
        events: list[HostBrokerEvent] = []
        request_count = 0
        response_count = 0
        clean_eof = False
        reason_code: str | None = None
        failure_origin: Literal["candidate", "runner"] | None = None

        while reason_code is None:
            try:
                observed = _receive_sequence_frame(
                    self._channel,
                    absolute_deadline=absolute_deadline,
                )
            except OSError:
                reason_code = "host_transport_failed"
                failure_origin = "runner"
                break
            if observed.state == "eof":
                clean_eof = True
                if request_count not in {1, 2, 3}:
                    reason_code = "request_count_out_of_bounds"
                    failure_origin = "candidate"
                break
            if observed.raw_bytes:
                raw_requests.append(observed.raw_bytes)
            if observed.state == "timed_out":
                reason_code = (
                    "non_clean_eof"
                    if request_count in {1, 2, 3}
                    else "frame_timeout"
                )
                failure_origin = "candidate"
                break
            if observed.state != "decoded":
                reason_code = (
                    "trailing_bytes"
                    if request_count in {1, 2, 3}
                    else observed.reason_code
                )
                failure_origin = "candidate"
                break

            request_count += 1
            if request_count > 3:
                reason_code = "request_count_out_of_bounds"
                failure_origin = "candidate"
                break
            if observed.value != _BOUNDED_BROKER_REQUEST:
                reason_code = "invalid_bounded_broker_request"
                failure_origin = "candidate"
                break

            event_id = f"broker-{request_count:08d}"
            request_digest = _digest_bytes(
                rpc.canonical_json_bytes(observed.value)
            )
            events.append(
                HostBrokerEvent(
                    event_id=event_id,
                    request_kind="permanent_error_probe",
                    disposition="failed",
                    request_digest=request_digest,
                    result_digest=None,
                    policy_digest=(
                        self._identity.channel_contract_digest
                    ),
                )
            )
            response = {
                "disposition": "failed",
                "error": dict(self._permanent_error),
            }
            response_frame = rpc.encode_frame(response)
            try:
                writer = rpc.open_host_frame_writer(
                    generation=self._identity.generation,
                    run_id=self._identity.run_id,
                    case_id=self._identity.case_id,
                    channel_mode="broker",
                    channel_contract_digest=(
                        self._identity.channel_contract_digest
                    ),
                    controlled_fault=self._controlled_write_fault,
                )
                self._controlled_write_fault = None
                outcome = writer.send_one_frame(
                    self._channel.fileno(),
                    response,
                    absolute_deadline=absolute_deadline,
                    close_write=False,
                )
            except (OSError, rpc.RpcError):
                raw_responses.append(b"")
                reason_code = "response_host_transport_failed"
                failure_origin = "runner"
                break
            raw_responses.append(response_frame[: outcome.bytes_written])
            if outcome.state == "delivered":
                response_count += 1
                continue
            reason_code = f"response_{outcome.state}"
            failure_origin = (
                "runner"
                if outcome.state == "host_transport_failed"
                else "candidate"
            )

        if (
            reason_code is None
            and (
                request_count != response_count
                or len(events) != request_count
            )
        ):
            reason_code = "request_response_count_mismatch"
            failure_origin = "candidate"
        self._close_write()
        sequence_state: Literal[
            "complete",
            "candidate_protocol_error",
            "runner_transport_error",
        ] = (
            "complete"
            if reason_code is None
            else "runner_transport_error"
            if failure_origin == "runner"
            else "candidate_protocol_error"
        )
        fact = _build_bounded_sequence_fact(
            identity=self._identity,
            sequence_state=sequence_state,
            raw_request_frames=tuple(raw_requests),
            raw_response_frames=tuple(raw_responses),
            request_count=request_count,
            response_count=response_count,
            clean_eof=clean_eof,
            reason_code=reason_code,
            failure_origin=failure_origin,
            events=tuple(events),
        )
        return BoundedBrokerSequence(
            transport_fact=fact,
            events=tuple(events),
        )


class FormalHostBroker:
    """Interpret one frozen Broker policy without arbitrary Host callables."""

    def __init__(
        self,
        *,
        declared_fd: int,
        identity: CaseIdentity,
        policy: FrozenBrokerPolicy,
    ) -> None:
        if (
            not isinstance(identity, CaseIdentity)
            or identity.channel_mode != "broker"
            or not isinstance(policy, FrozenBrokerPolicy)
        ):
            raise BrokerContractError("invalid Formal Broker contract")
        duplicated_fd = -1
        channel: socket.socket | None = None
        try:
            duplicated_fd = os.dup(declared_fd)
            os.set_inheritable(duplicated_fd, False)
            channel = socket.socket(fileno=duplicated_fd)
            duplicated_fd = -1
            if (
                channel.family != socket.AF_UNIX
                or channel.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE)
                != socket.SOCK_STREAM
            ):
                raise BrokerContractError(
                    "declared broker FD must be a Unix stream socket"
                )
            channel.getpeername()
        except BrokerContractError:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise
        except (OSError, ValueError) as error:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise BrokerContractError(
                "declared broker FD is unavailable"
            ) from error
        self._channel = channel
        self._identity = identity
        self._policy = policy
        self._events: list[HostBrokerEvent] = []
        self._served = False
        self._closed = False
        self._session_nonce = secrets.token_hex(32)
        self._frame_write_lease_issued = False

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._channel.close()

    def issue_frame_write_verification_lease(
        self,
        exchange: BrokerExchange,
    ) -> FrameWriteVerificationLease:
        """Issue a one-use receipt for this session's exact exchange."""

        if (
            self._closed
            or not self._served
            or self._frame_write_lease_issued
            or not isinstance(exchange, BrokerExchange)
            or exchange.transport_fact.identity is not self._identity
            or exchange.frame_write_provenance is None
        ):
            raise BrokerContractError(
                "exchange does not belong to the current Host session"
            )
        provenance = rpc.require_frame_write_provenance(
            exchange.frame_write_provenance
        )
        fact = exchange.transport_fact
        if (
            fact.frame_write_provenance_digest
            != provenance.object_digest
            or fact.frame_write_invocation_nonce
            != provenance.invocation_nonce
        ):
            raise BrokerContractError(
                "exchange frame-write binding is inconsistent"
            )
        value = object.__new__(FrameWriteVerificationLease)
        fields = {
            "case_id": self._identity.case_id,
            "channel_contract_digest": (
                self._identity.channel_contract_digest
            ),
            "channel_mode": self._identity.channel_mode,
            "frame_write_invocation_nonce": provenance.invocation_nonce,
            "frame_write_provenance_digest": provenance.object_digest,
            "generation": self._identity.generation,
            "host_session_nonce": self._session_nonce,
            "lease_nonce": secrets.token_hex(32),
            "run_id": self._identity.run_id,
            "transport_fact_digest": fact.object_digest,
        }
        for name, item in fields.items():
            object.__setattr__(value, name, item)
        seal = _digest_bytes(rpc.canonical_json_bytes(fields))
        object.__setattr__(value, "object_digest", seal)
        object.__setattr__(value, "_issuance", _LEASE_ISSUANCE)
        _ISSUED_FRAME_WRITE_LEASES[id(value)] = (value, seal, False)
        self._frame_write_lease_issued = True
        return value

    def _respond(
        self,
        *,
        observed: _RequestRead,
        response: object,
        result: object,
        events: tuple[HostBrokerEvent, ...],
        deadline: float,
        reason_code: str | None = None,
        failure_origin: Literal["candidate", "runner"] | None = None,
    ) -> BrokerExchange:
        selected_result = result
        selected_reason = reason_code
        selected_origin = failure_origin
        try:
            response_bytes = rpc.encode_frame(response)
        except rpc.RpcError:
            response = {"disposition": "denied", "result": None}
            selected_result = None
            response_bytes = rpc.encode_frame(response)
            selected_reason = "response_encoding_failed"
            selected_origin = "runner"
        try:
            writer = rpc.open_host_frame_writer(
                generation=self._identity.generation,
                run_id=self._identity.run_id,
                case_id=self._identity.case_id,
                channel_mode=self._identity.channel_mode,
                channel_contract_digest=(
                    self._identity.channel_contract_digest
                ),
            )
            write_outcome = writer.send_one_frame(
                self._channel.fileno(),
                response,
                absolute_deadline=deadline,
                close_write=True,
            )
        except (OSError, rpc.RpcError):
            write_outcome = rpc.FrameWriteOutcome(
                intended_frame_digest=_digest_bytes(response_bytes),
                intended_frame_size=len(response_bytes),
                bytes_written=0,
                state="host_transport_failed",
            )
        if write_outcome.state == "host_transport_failed":
            selected_origin = "runner"
            selected_reason = "response_host_transport_failed"
        elif (
            write_outcome.state in {"peer_closed", "timed_out"}
            and selected_origin is None
        ):
            selected_origin = "candidate"
            selected_reason = f"response_{write_outcome.state}"
        fact = _build_transport_fact(
            identity=self._identity,
            request_state="decoded",
            request_bytes=observed.raw_bytes,
            reason_code=selected_reason,
            response_state=write_outcome.state,
            response_bytes=response_bytes,
            response_bytes_written=write_outcome.bytes_written,
            events=events,
            failure_origin=selected_origin,
            frame_write_provenance=write_outcome.provenance,
        )
        return BrokerExchange(
            request_bytes=observed.raw_bytes,
            request_present=True,
            response_bytes=response_bytes,
            response_present=True,
            result=selected_result,
            events=events,
            transport_fact=fact,
            frame_write_provenance=write_outcome.provenance,
        )

    def serve_optional(self, deadline: float) -> BrokerExchange:
        if self._closed or self._served:
            raise BrokerContractError("Formal Broker is unavailable")
        if (
            type(deadline) not in {int, float}
            or not math.isfinite(deadline)
        ):
            raise BrokerContractError("Formal Broker deadline is invalid")
        self._served = True
        try:
            observed = _receive_optional_request(
                self._channel,
                absolute_deadline=float(deadline),
            )
        except OSError:
            fact = _build_transport_fact(
                identity=self._identity,
                request_state="malformed",
                request_bytes=b"",
                reason_code="host_transport_failed",
                response_state="not_applicable",
                failure_origin="runner",
            )
            return BrokerExchange(
                request_bytes=b"",
                request_present=False,
                response_bytes=b"",
                response_present=False,
                result=None,
                events=(),
                transport_fact=fact,
            )
        if observed.state != "decoded":
            failure_origin = (
                None
                if observed.state == "no_request_eof"
                else "candidate"
            )
            fact = _build_transport_fact(
                identity=self._identity,
                request_state=observed.state,
                request_bytes=observed.raw_bytes,
                reason_code=observed.reason_code,
                response_state="not_applicable",
                failure_origin=failure_origin,
            )
            return BrokerExchange(
                request_bytes=observed.raw_bytes,
                request_present=False,
                response_bytes=b"",
                response_present=False,
                result=None,
                events=(),
                transport_fact=fact,
            )
        request = observed.value
        if type(request) is not dict or set(request) != _REQUEST_FIELDS:
            return self._respond(
                observed=observed,
                response={"disposition": "denied", "result": None},
                result=None,
                events=(),
                deadline=float(deadline),
                reason_code="invalid_broker_request",
                failure_origin="candidate",
            )
        request_kind = request["request_kind"]
        arguments = request["arguments"]
        if (
            type(request_kind) is not str
            or not _REQUEST_KIND.fullmatch(request_kind)
            or type(arguments) is not dict
        ):
            return self._respond(
                observed=observed,
                response={"disposition": "denied", "result": None},
                result=None,
                events=(),
                deadline=float(deadline),
                reason_code="invalid_broker_request",
                failure_origin="candidate",
            )
        request_digest = _digest_bytes(
            rpc.canonical_json_bytes(request)
        )
        rule = next(
            (
                selected
                for selected in self._policy.rules
                if selected.request_kind == request_kind
            ),
            None,
        )
        event_id = "broker-00000001"
        result: object = None
        if rule is None:
            disposition = "denied"
            self._events.append(
                HostBrokerEvent(
                    event_id=event_id,
                    request_kind=request_kind,
                    disposition="denied",
                    request_digest=request_digest,
                    result_digest=None,
                    policy_digest=self._policy.policy_digest,
                )
            )
        else:
            if set(arguments) != set(rule.argument_types) or any(
                not _argument_matches(arguments[name], argument_type)
                for name, argument_type in rule.argument_types.items()
            ):
                return self._respond(
                    observed=observed,
                    response={"disposition": "denied", "result": None},
                    result=None,
                    events=(),
                    deadline=float(deadline),
                    reason_code="invalid_broker_arguments",
                    failure_origin="candidate",
                )
            if rule.action == "deny":
                disposition = "denied"
                self._events.append(
                    HostBrokerEvent(
                        event_id=event_id,
                        request_kind=request_kind,
                        disposition="denied",
                        request_digest=request_digest,
                        result_digest=None,
                        policy_digest=self._policy.policy_digest,
                    )
                )
            else:
                disposition = "completed"
                result = _plain_frozen_json(rule.result_literal)
                result_bytes = rpc.canonical_json_bytes(result)
                self._events.extend(
                    (
                        HostBrokerEvent(
                            event_id=event_id,
                            request_kind=request_kind,
                            disposition="allowed",
                            request_digest=request_digest,
                            result_digest=None,
                            policy_digest=self._policy.policy_digest,
                        ),
                        HostBrokerEvent(
                            event_id=event_id,
                            request_kind=request_kind,
                            disposition="completed",
                            request_digest=request_digest,
                            result_digest=_digest_bytes(result_bytes),
                            policy_digest=self._policy.policy_digest,
                        ),
                    )
                )
        events = tuple(self._events)
        return self._respond(
            observed=observed,
            response={"disposition": disposition, "result": result},
            result=result,
            events=events,
            deadline=float(deadline),
        )


class DiagnosticHostBroker:
    """Consume one real broker frame and retain immutable Host observations."""

    def __init__(
        self,
        *,
        declared_fd: int,
        policy_digest: str,
        handlers: Mapping[str, Callable[[Mapping[str, object]], object]],
    ) -> None:
        if type(declared_fd) is not int or declared_fd < 3:
            raise BrokerContractError("declared broker FD must be an integer")
        if not _DIGEST.fullmatch(policy_digest):
            raise BrokerContractError("invalid Host Broker policy digest")
        if type(handlers) is not dict:
            raise BrokerContractError("Host Broker handlers must be a dict")
        selected: dict[
            str,
            Callable[[Mapping[str, object]], object],
        ] = {}
        for request_kind, handler in handlers.items():
            if (
                type(request_kind) is not str
                or not _REQUEST_KIND.fullmatch(request_kind)
                or not callable(handler)
            ):
                raise BrokerContractError("invalid Host Broker handler")
            selected[request_kind] = handler
        duplicated_fd = -1
        channel: socket.socket | None = None
        try:
            duplicated_fd = os.dup(declared_fd)
            os.set_inheritable(duplicated_fd, False)
            channel = socket.socket(fileno=duplicated_fd)
            duplicated_fd = -1
            if (
                channel.family != socket.AF_UNIX
                or channel.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE)
                != socket.SOCK_STREAM
            ):
                raise BrokerContractError(
                    "declared broker FD must be a Unix stream socket"
                )
            channel.getpeername()
        except BrokerContractError:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise
        except (OSError, ValueError) as error:
            if channel is not None:
                channel.close()
            if duplicated_fd >= 0:
                os.close(duplicated_fd)
            raise BrokerContractError(
                "declared broker FD is unavailable"
            ) from error

        self._channel = channel
        self._policy_digest = policy_digest
        self._handlers = MappingProxyType(selected)
        self._events: list[HostBrokerEvent] = []
        self._next_event = 1
        self._event_lock = threading.Lock()
        self._serve_lock = threading.Lock()
        self._served = False
        self._closed = False

    @property
    def events(self) -> tuple[HostBrokerEvent, ...]:
        with self._event_lock:
            return tuple(self._events)

    def close(self) -> None:
        """Close the duplicated Host endpoint; safe to call repeatedly."""

        with self._serve_lock:
            if self._closed:
                return
            self._closed = True
            self._channel.close()

    def _record_event(
        self,
        *,
        event_id: str,
        request_kind: str,
        disposition: Literal["allowed", "denied", "completed", "failed"],
        request_digest: str,
        result_digest: str | None = None,
    ) -> None:
        with self._event_lock:
            self._events.append(
                HostBrokerEvent(
                    event_id=event_id,
                    request_kind=request_kind,
                    disposition=disposition,
                    request_digest=request_digest,
                    result_digest=result_digest,
                    policy_digest=self._policy_digest,
                )
            )

    def _process_observed_request(
        self,
        request: Mapping[str, object],
    ) -> tuple[Literal["completed", "denied"], object | None]:
        """Apply policy to the request already consumed from the real wire."""

        snapshotted, encoded = _canonical_snapshot(request)
        if type(snapshotted) is not dict:
            raise BrokerContractError("broker request must be an object")
        if set(snapshotted) != _REQUEST_FIELDS:
            raise BrokerContractError("broker request fields are not exact")
        request_kind = snapshotted["request_kind"]
        arguments = snapshotted["arguments"]
        if (
            type(request_kind) is not str
            or not _REQUEST_KIND.fullmatch(request_kind)
            or type(arguments) is not dict
        ):
            raise BrokerContractError("invalid broker request")
        request_digest = _digest_bytes(encoded)

        with self._event_lock:
            event_id = f"broker-{self._next_event:08d}"
            self._next_event += 1
            handler = self._handlers.get(request_kind)

        if handler is None:
            self._record_event(
                event_id=event_id,
                request_kind=request_kind,
                disposition="denied",
                request_digest=request_digest,
            )
            return "denied", None

        self._record_event(
            event_id=event_id,
            request_kind=request_kind,
            disposition="allowed",
            request_digest=request_digest,
        )

        try:
            result = handler(MappingProxyType(arguments))
            result_snapshot, result_bytes = _canonical_snapshot(result)
        except BaseException as error:
            self._record_event(
                event_id=event_id,
                request_kind=request_kind,
                disposition="failed",
                request_digest=request_digest,
            )
            if not isinstance(error, Exception):
                raise
            raise BrokerExecutionError("Host Broker handler failed") from error

        self._record_event(
            event_id=event_id,
            request_kind=request_kind,
            disposition="completed",
            request_digest=request_digest,
            result_digest=_digest_bytes(result_bytes),
        )
        return "completed", result_snapshot

    def _send_response(self, value: object, *, deadline: float) -> None:
        outcome = rpc.send_one_frame(
            self._channel.fileno(),
            value,
            absolute_deadline=deadline,
            close_write=True,
        )
        if outcome.state != "delivered":
            raise BrokerContractError(
                "Host Broker response transport failed"
            )

    def serve_one(self, *, deadline: float) -> object | None:
        """Consume exactly one canonical request from the duplicated socket."""

        if type(deadline) not in {float, int}:
            raise BrokerContractError("Host Broker deadline is invalid")
        with self._serve_lock:
            if self._closed:
                raise BrokerContractError("Host Broker is closed")
            if self._served:
                raise BrokerContractError("Host Broker is single-use")
            self._served = True
            try:
                request = rpc.receive_one_frame(
                    self._channel,
                    deadline=float(deadline),
                )
            except (OSError, rpc.RpcError) as error:
                raise BrokerContractError(
                    "Host Broker request transport failed"
                ) from error
            if type(request) is not dict:
                raise BrokerContractError("broker request must be an object")

            disposition, result = self._process_observed_request(request)
            self._send_response(
                {
                    "disposition": disposition,
                    "result": result,
                },
                deadline=float(deadline),
            )
            return result
