"""Bounded raw Host inputs for independent Critical observation rebuilds."""

from __future__ import annotations

import base64
import json
from typing import Mapping, Sequence

from calibration.host_broker import BrokerTransportFact, HostBrokerEvent
from shared.canonical import canonical_bytes


class CriticalObservationContractError(ValueError):
    """Critical raw observation inputs are incomplete or noncanonical."""


def _fail(message: str) -> CriticalObservationContractError:
    return CriticalObservationContractError(message)


def _plain(value: object, label: str) -> object:
    try:
        return json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail(f"{label} is not canonical JSON") from error


def _event_value(event: HostBrokerEvent) -> dict[str, object]:
    if not isinstance(event, HostBrokerEvent):
        raise _fail("Broker Event was not Host-issued")
    return {
        "disposition": event.disposition,
        "event_id": event.event_id,
        "policy_digest": event.policy_digest,
        "request_digest": event.request_digest,
        "request_kind": event.request_kind,
        "result_digest": event.result_digest,
    }


def _identity_value(identity: object) -> dict[str, object]:
    fields = (
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    )
    try:
        return {field: getattr(identity, field) for field in fields}
    except AttributeError as error:
        raise _fail("Broker Transport identity is invalid") from error


def _transport_value(fact: BrokerTransportFact) -> dict[str, object]:
    if not isinstance(fact, BrokerTransportFact):
        raise _fail("Broker Transport Fact was not Host-issued")
    return {
        "broker_event_digests": list(fact.broker_event_digests),
        "failure_origin": fact.failure_origin,
        "frame_write_binding_digest": fact.frame_write_binding_digest,
        "frame_write_invocation_nonce": fact.frame_write_invocation_nonce,
        "frame_write_provenance_digest": fact.frame_write_provenance_digest,
        "host_selected_mode": fact.host_selected_mode,
        "identity": _identity_value(fact.identity),
        "intended_response_frame_digest": fact.intended_response_frame_digest,
        "intended_response_frame_size": fact.intended_response_frame_size,
        "object_digest": fact.object_digest,
        "reason_code": fact.reason_code,
        "request_bytes_digest": fact.request_bytes_digest,
        "request_bytes_size": fact.request_bytes_size,
        "request_state": fact.request_state,
        "response_bytes_written": fact.response_bytes_written,
        "response_state": fact.response_state,
    }


def build_host_observation_inputs(
    *,
    candidate_output: Mapping[str, object],
    broker_events: Sequence[HostBrokerEvent],
    transport_fact: BrokerTransportFact,
    stdout: bytes,
    stderr: bytes,
    workspace_files: Sequence[Mapping[str, object]],
    snapshot_before_digest: str,
    snapshot_after_digest: str,
) -> dict[str, object]:
    """Serialize the raw facts required by verifier-owned task projections."""

    if not isinstance(candidate_output, Mapping):
        raise _fail("Candidate output is not an object")
    if type(stdout) is not bytes or type(stderr) is not bytes:
        raise _fail("Candidate output streams are not bytes")
    if (
        type(snapshot_before_digest) is not str
        or type(snapshot_after_digest) is not str
    ):
        raise _fail("Workspace snapshot digests are invalid")
    value = {
        "broker_events": [_event_value(event) for event in broker_events],
        "candidate_output": _plain(candidate_output, "Candidate output"),
        "snapshot_after_digest": snapshot_after_digest,
        "snapshot_before_digest": snapshot_before_digest,
        "stderr_b64": base64.b64encode(stderr).decode("ascii"),
        "stdout_b64": base64.b64encode(stdout).decode("ascii"),
        "transport": _transport_value(transport_fact),
        "workspace_files": _plain(
            list(workspace_files),
            "Workspace output records",
        ),
    }
    normalized = _plain(value, "Critical raw observation inputs")
    if type(normalized) is not dict:
        raise _fail("Critical raw observation inputs are not an object")
    return normalized


__all__ = [
    "CriticalObservationContractError",
    "build_host_observation_inputs",
]
