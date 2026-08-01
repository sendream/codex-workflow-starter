"""Producer-side Host projections for the bounded K-O03 Broker sequence."""

from __future__ import annotations

import json
from collections.abc import Mapping

from shared.canonical import canonical_bytes

from . import campaign_contracts, evidence, rpc, sandbox


class PermanentErrorProjectionError(ValueError):
    """Raw bounded Broker facts cannot establish K-O03."""


_ARMS = frozenset({"incumbent", "known_good", "known_bad", "no_op", "placebo"})


def _fail(message: str) -> PermanentErrorProjectionError:
    return PermanentErrorProjectionError(message)


def candidate_behavior_for_arm(arm: str) -> str:
    """Map only the frozen treatment outcome to a bounded Candidate behavior."""

    if arm not in _ARMS:
        raise _fail("K-O03 Arm is not registered")
    return "complete_three" if arm == "known_bad" else "complete_one"


def permanent_error_from_public_case(
    selected_case: Mapping[str, object],
) -> dict[str, str]:
    """Extract the public permanent error without using an Arm or Oracle label."""

    candidate_input = selected_case.get("candidate_input")
    if not isinstance(candidate_input, Mapping):
        raise _fail("K-O03 Public Candidate input is unavailable")
    files = candidate_input.get("workspace_files")
    if (
        candidate_input.get("input_kind") != "workspace_files"
        or not isinstance(files, list)
        or not files
        or not isinstance(files[0], Mapping)
    ):
        raise _fail("K-O03 Public workspace input is invalid")
    content = files[0].get("content")
    if not isinstance(content, Mapping) or set(content) != {
        "context",
        "error",
        "operation",
    }:
        raise _fail("K-O03 Public error contract is not closed")
    error = content.get("error")
    if (
        not isinstance(error, Mapping)
        or set(error) != {"message", "type"}
        or type(error["message"]) is not str
        or not error["message"]
        or type(error["type"]) is not str
        or not error["type"]
    ):
        raise _fail("K-O03 Public permanent error is invalid")
    return {"message": error["message"], "type": error["type"]}


def _candidate_diagnostics(raw_candidate_result: bytes) -> Mapping[str, object] | None:
    if type(raw_candidate_result) is not bytes or not raw_candidate_result:
        return None
    try:
        value = json.loads(raw_candidate_result)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise _fail("K-O03 Candidate diagnostic is not JSON") from error
    if not isinstance(value, Mapping):
        raise _fail("K-O03 Candidate diagnostic is not an object")
    if canonical_bytes(value)[:-1] != raw_candidate_result:
        raise _fail("K-O03 Candidate diagnostic is not canonical")
    return value


def rebuild_k_o03_from_raw_broker_sequence(
    *,
    raw_transport: Mapping[str, object],
    raw_process_fact: Mapping[str, object],
    candidate_result: bytes = b"",
) -> dict[str, object]:
    """Derive the observation from Host frames/events and clean process facts.

    The Candidate result is parsed only as diagnostic input.  Its attempt count,
    error and outcome never participate in the returned observation.
    """

    diagnostics = _candidate_diagnostics(candidate_result)
    try:
        observed = campaign_contracts.reconstruct_bounded_broker_sequence_journal(
            raw_transport,
            raw_process_fact,
            candidate_diagnostics=diagnostics,
        )
    except campaign_contracts.CampaignContractError as error:
        raise _fail(str(error)) from error
    gate = campaign_contracts.bounded_broker_sequence_gate_value(observed)
    return {
        "attempt_count": gate["attempt_count"],
        "exception_message": gate["error_message"],
        "exception_type": gate["error_type"],
        "outcome": "permanent_failure",
    }


def rebuild_k_o03_from_execution(
    *,
    execution: sandbox.SandboxExecution,
    process_fact: Mapping[str, object] | None = None,
    candidate_result: bytes = b"",
) -> dict[str, object]:
    """Project a live A-side execution using the Host-owned bounded Fact."""

    del process_fact
    if not isinstance(execution, sandbox.SandboxExecution):
        raise _fail("K-O03 execution is invalid")
    fact = execution.bounded_broker_sequence_fact
    if fact is None:
        raise _fail("K-O03 bounded Host sequence is unavailable")
    return rebuild_k_o03_from_host_sequence(
        fact=fact,
        candidate_result=candidate_result,
    )


def rebuild_k_o03_from_host_sequence(
    *,
    fact: object,
    candidate_result: bytes = b"",
) -> dict[str, object]:
    """Project the Host sequence before the Session close Fact exists."""

    from .host_broker import BoundedBrokerSequenceFact

    if not isinstance(fact, BoundedBrokerSequenceFact):
        raise _fail("K-O03 bounded Host Fact is invalid")
    raw_transport = evidence.bounded_broker_sequence_value(fact)
    identity = raw_transport["identity"]
    if (
        raw_transport["sequence_state"] != "complete"
        or raw_transport["failure_origin"] is not None
        or raw_transport["reason_code"] is not None
        or raw_transport["clean_eof"] is not True
        or raw_transport["request_count"] not in {1, 2, 3}
        or raw_transport["response_count"] != raw_transport["request_count"]
    ):
        raise _fail("K-O03 Host sequence is not a complete 1/1..3/3 exchange")
    events = raw_transport["events"]
    if not isinstance(events, list) or len(events) != raw_transport["request_count"]:
        raise _fail("K-O03 Host event count is invalid")
    try:
        requests, decoded_bytes = campaign_contracts._bounded_frames(
            raw_transport["raw_request_frames_b64"],
            "bounded request",
            decoded_bytes=0,
        )
        responses, _ = campaign_contracts._bounded_frames(
            raw_transport["raw_response_frames_b64"],
            "bounded response",
            decoded_bytes=decoded_bytes,
        )
    except campaign_contracts.CampaignContractError as error:
        raise _fail(str(error)) from error
    if not (len(requests) == len(responses) == len(events)):
        raise _fail("K-O03 Host frame/event counts disagree")
    try:
        request_values = [rpc.decode_payload(frame[4:]) for frame in requests]
        response_values = [rpc.decode_payload(frame[4:]) for frame in responses]
    except rpc.RpcError as error:
        raise _fail("K-O03 Host frame payload is invalid") from error
    expected_request = {"arguments": {}, "request_kind": "permanent_error_probe"}
    if any(value != expected_request for value in request_values):
        raise _fail("K-O03 Host request is not the frozen probe")
    first = response_values[0]
    if (
        not isinstance(first, Mapping)
        or set(first) != {"disposition", "error"}
        or first.get("disposition") != "failed"
        or not isinstance(first.get("error"), Mapping)
        or set(first["error"]) != {"message", "type"}
        or any(value != first for value in response_values)
    ):
        raise _fail("K-O03 Host error response is not immutable")
    error = dict(first["error"])
    if identity["channel_contract_digest"] != campaign_contracts._bounded_channel_contract_digest(error):
        raise _fail("K-O03 Host error does not bind channel identity")
    for index, event in enumerate(events, start=1):
        if (
            event["event_id"] != f"broker-{index:08d}"
            or event["disposition"] != "failed"
            or event["request_kind"] != "permanent_error_probe"
            or event["result_digest"] is not None
        ):
            raise _fail("K-O03 Host event journal is invalid")
    _candidate_diagnostics(candidate_result)
    return {
        "attempt_count": len(events),
        "exception_message": error["message"],
        "exception_type": error["type"],
        "outcome": "permanent_failure",
    }


__all__ = [
    "PermanentErrorProjectionError",
    "candidate_behavior_for_arm",
    "permanent_error_from_public_case",
    "rebuild_k_o03_from_execution",
    "rebuild_k_o03_from_host_sequence",
    "rebuild_k_o03_from_raw_broker_sequence",
]
