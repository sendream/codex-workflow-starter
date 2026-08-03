"""Closed Stage-D candidate-output and Host-fact contracts.

This module is deliberately a boundary, not an executor.  A model may return
one ordered result per public Case, but it cannot name the Case or Arm and it
cannot manufacture the facts used to judge the result.  RPC and Broker
executors can later consume the same contract while keeping their channel
specific Host observations separate.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


class CaseContractError(ValueError):
    """Candidate or Host data does not satisfy the frozen Stage-D contract."""


_PROTOCOL_VERSION = "stage-d-candidate-output-v1"
_FACT_VERSION = "stage-d-host-facts-v1"
_CHANNELS = frozenset({"rpc", "broker"})
_FORBIDDEN_KEYS = frozenset(
    {
        "case_id",
        "task_id",
        "arm",
        "known_good",
        "known_bad",
        "vector_kind",
        "variant",
        "hidden_oracle",
        "selected_treatment",
        "agent_state",
    }
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_BROKER_EVENT_ID = re.compile(r"^broker-[0-9]{8}$")
_RPC_REQUEST_STATES = frozenset(
    {"clean_eof", "response_delivered", "candidate_failure", "host_failure"}
)
_BROKER_REQUEST_STATES = frozenset(
    {"no_request_eof", "clean_eof", "response_delivered", "candidate_failure", "host_failure"}
)


def _reject_duplicate_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise CaseContractError("duplicate JSON object key")
        result[key] = value
    return result


def _load_json(raw: bytes) -> object:
    if not isinstance(raw, bytes) or not raw:
        raise CaseContractError("contract input must be non-empty bytes")
    decoder = json.JSONDecoder(object_pairs_hook=_reject_duplicate_pairs)
    try:
        text = raw.decode("utf-8")
        value, end = decoder.raw_decode(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CaseContractError("contract input is not one JSON value") from error
    if text[end:].strip():
        raise CaseContractError("contract input has trailing JSON")
    return value


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise CaseContractError("contract value is not canonical JSON data") from error


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _walk_forbidden(value: object, path: str = "$") -> None:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if type(key) is not str:
                raise CaseContractError(f"non-string object key at {path}")
            if key in _FORBIDDEN_KEYS or key == ".agent-state":
                raise CaseContractError(f"candidate label/secret field at {path}.{key}")
            _walk_forbidden(child, f"{path}.{key}")
        return
    if isinstance(value, list):
        for index, child in enumerate(value):
            _walk_forbidden(child, f"{path}[{index}]")
        return
    if isinstance(value, str) and ".agent-state" in value:
        raise CaseContractError("candidate payload references .agent-state")


def _freeze(value: object) -> object:
    if isinstance(value, dict):
        return MappingProxyType({str(key): _freeze(child) for key, child in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(child) for child in value)
    return value


@dataclass(frozen=True, slots=True)
class CandidateCaseOutput:
    """One result in the fixed public-Case order; no Case identity is exposed."""

    case_index: int
    result: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class CandidateTrialOutput:
    """Strict four-result response from one model call."""

    protocol_version: str
    channel_mode: str
    cases: tuple[CandidateCaseOutput, ...]


def parse_candidate_trial_output(raw: bytes, *, channel_mode: str) -> CandidateTrialOutput:
    """Parse one model response without trusting any comparison label.

    The four Case identities remain Host-side.  The response is therefore an
    ordered list, not a mapping keyed by case IDs.  Channel-specific Host
    execution is responsible for deciding whether each result is useful.
    """

    if channel_mode not in _CHANNELS:
        raise CaseContractError("unknown Stage-D channel mode")
    value = _load_json(raw)
    if not isinstance(value, Mapping):
        raise CaseContractError("candidate trial output must be an object")
    if set(value) != {"protocol_version", "cases"}:
        raise CaseContractError("candidate trial output has unexpected fields")
    if value.get("protocol_version") != _PROTOCOL_VERSION:
        raise CaseContractError("candidate trial output protocol version is invalid")
    cases = value.get("cases")
    if type(cases) is not list or len(cases) != 4:
        raise CaseContractError("candidate trial output must contain four cases")
    parsed: list[CandidateCaseOutput] = []
    for index, item in enumerate(cases):
        if not isinstance(item, Mapping) or set(item) != {"result"}:
            raise CaseContractError("candidate Case output must contain only result")
        result = item.get("result")
        if not isinstance(result, Mapping):
            raise CaseContractError("candidate Case result must be an object")
        _walk_forbidden(result)
        frozen = _freeze(dict(result))
        if not isinstance(frozen, Mapping):  # pragma: no cover - guarded above
            raise CaseContractError("candidate Case result is not an object")
        parsed.append(CandidateCaseOutput(index, frozen))
    return CandidateTrialOutput(_PROTOCOL_VERSION, channel_mode, tuple(parsed))


def _require_digest(value: object, label: str, *, allow_none: bool = False) -> None:
    if allow_none and value is None:
        return
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise CaseContractError(f"{label} must be a sha256 digest")


def validate_host_case_facts(value: Mapping[str, object]) -> dict[str, object]:
    """Validate one Host-owned fact envelope and derive its digest.

    The caller may not submit ``facts_digest`` or change ``fact_source`` to a
    Candidate/Runner value.  The returned digest is calculated from the
    validated source bytes, not accepted from a producer status field.
    """

    if not isinstance(value, Mapping):
        raise CaseContractError("Host facts must be an object")
    required = {
        "fact_version",
        "fact_source",
        "case_index",
        "channel_mode",
        "transport",
        "observation",
        "events",
        "workspace",
    }
    if set(value) != required:
        raise CaseContractError("Host facts have missing or unexpected fields")
    if value.get("fact_version") != _FACT_VERSION:
        raise CaseContractError("Host fact version is invalid")
    if value.get("fact_source") != "host":
        raise CaseContractError("Host facts must be issued by the Host")
    case_index = value.get("case_index")
    if type(case_index) is not int or not 0 <= case_index < 4:
        raise CaseContractError("Host fact case_index is invalid")
    channel_mode = value.get("channel_mode")
    if channel_mode not in _CHANNELS:
        raise CaseContractError("Host fact channel_mode is invalid")
    transport = value.get("transport")
    if not isinstance(transport, Mapping) or set(transport) != {
        "request_state",
        "exit_code",
        "request_count",
        "response_count",
    }:
        raise CaseContractError("Host transport facts are incomplete")
    if not isinstance(transport.get("request_state"), str) or not transport["request_state"]:
        raise CaseContractError("Host request state is invalid")
    allowed_states = (
        _RPC_REQUEST_STATES if channel_mode == "rpc" else _BROKER_REQUEST_STATES
    )
    if transport["request_state"] not in allowed_states:
        raise CaseContractError("Host request state is invalid for this channel")
    if transport.get("exit_code") is not None and type(transport.get("exit_code")) is not int:
        raise CaseContractError("Host exit_code must be an integer or null")
    for key in ("request_count", "response_count"):
        count = transport.get(key)
        if type(count) is not int or count < 0:
            raise CaseContractError(f"Host {key} is invalid")
    observation = value.get("observation")
    if not isinstance(observation, Mapping):
        raise CaseContractError("Host observation is required")
    events = value.get("events")
    if type(events) is not list or any(not isinstance(item, Mapping) for item in events):
        raise CaseContractError("Host event facts must be a list of objects")
    if channel_mode == "broker":
        for event in events:
            if set(event) != {
                "event_id",
                "request_kind",
                "disposition",
                "request_digest",
                "result_digest",
                "policy_digest",
            }:
                raise CaseContractError("Broker event facts are incomplete")
            if not isinstance(event["event_id"], str) or _BROKER_EVENT_ID.fullmatch(event["event_id"]) is None:
                raise CaseContractError("Broker event id is invalid")
            if not isinstance(event["request_kind"], str) or not event["request_kind"]:
                raise CaseContractError("Broker request kind is invalid")
            if event["disposition"] not in {"allowed", "denied", "completed", "failed"}:
                raise CaseContractError("Broker disposition is invalid")
            _require_digest(event["request_digest"], "Broker request digest")
            _require_digest(event["policy_digest"], "Broker policy digest")
            _require_digest(event["result_digest"], "Broker result digest", allow_none=True)
            if event["disposition"] == "completed" and event["result_digest"] is None:
                raise CaseContractError("completed Broker event needs a result digest")
            if event["disposition"] != "completed" and event["result_digest"] is not None:
                raise CaseContractError("non-completed Broker event cannot have a result digest")
    workspace = value.get("workspace")
    if not isinstance(workspace, Mapping) or set(workspace) != {
        "before_digest",
        "after_digest",
        "entries",
    }:
        raise CaseContractError("Host workspace facts are incomplete")
    _require_digest(workspace.get("before_digest"), "workspace.before_digest", allow_none=True)
    _require_digest(workspace.get("after_digest"), "workspace.after_digest", allow_none=True)
    if type(workspace.get("entries")) is not list:
        raise CaseContractError("Host workspace entries must be a list")
    if channel_mode == "broker" and (
        workspace.get("before_digest") is None or workspace.get("after_digest") is None
    ):
        raise CaseContractError("Broker facts require before/after workspace digests")
    canonical = json.loads(_canonical(dict(value)).decode("utf-8"))
    canonical["facts_digest"] = _digest(canonical)
    return canonical


__all__ = [
    "CaseContractError",
    "CandidateCaseOutput",
    "CandidateTrialOutput",
    "parse_candidate_trial_output",
    "validate_host_case_facts",
]
