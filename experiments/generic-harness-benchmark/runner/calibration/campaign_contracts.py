"""Executable, zero-model campaign prerequisites for Phase 1A v2."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import struct
from collections.abc import Mapping
from dataclasses import dataclass

from calibration import preflight_v2
from calibration import rpc
from calibration.generation_execution_profile_v2 import (
    G9,
    G10,
    profile_for_generation,
)
from shared.canonical import canonical_bytes, digest_value


class CampaignContractError(ValueError):
    """A campaign prerequisite is ambiguous, unbounded, or drifted."""


@dataclass(frozen=True, slots=True)
class BoundedBrokerSequenceObservation:
    attempt_count: int
    error_type: str
    error_message: str
    event_ids: tuple[str, ...]
    raw_request_frames: tuple[bytes, ...]
    raw_response_frames: tuple[bytes, ...]
    request_count: int
    response_count: int
    process_returncode: int | None
    process_clean: bool
    candidate_reported_attempt_count: int | None


_BOUNDED_SEQUENCE_FIELDS = frozenset(
    {
        "clean_eof",
        "event_ids",
        "events",
        "failure_origin",
        "identity",
        "object_digest",
        "profile_id",
        "raw_request_frames_b64",
        "raw_response_frames_b64",
        "reason_code",
        "request_count",
        "response_count",
        "sequence_state",
    }
)
_BOUNDED_EVENT_FIELDS = frozenset(
    {
        "disposition",
        "event_id",
        "policy_digest",
        "request_digest",
        "request_kind",
        "result_digest",
    }
)
_BOUNDED_REQUEST = {
    "arguments": {},
    "request_kind": "permanent_error_probe",
}
_BOUNDED_IDENTITY_COMPONENT = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
)
_BOUNDED_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_BOUNDED_PROCESS_FIELDS = frozenset(
    {
        "candidate_result_digest",
        "failure",
        "identity",
        "namespace_id",
        "residual_processes",
        "resource_readback",
        "session_close",
        "stderr_digest",
        "stdout_digest",
    }
)
_BOUNDED_CLOSE_UNSIGNED_FIELDS = frozenset(
    {
        "body_exception",
        "case_identity",
        "cleanup_completed",
        "closed_clean",
        "details",
        "launcher_returncode",
        "launcher_stderr_join_completed",
        "launcher_stdout_join_completed",
        "launcher_wait_completed",
        "materialized_input_digest",
        "namespace_id",
        "snapshot_done",
        "snapshot_done_bytes_sent",
        "stderr_join_completed",
        "stdout_join_completed",
    }
)


def _bounded_wire_bytes(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (
        OverflowError,
        RecursionError,
        TypeError,
        UnicodeError,
        ValueError,
    ) as error:
        raise CampaignContractError(
            "bounded Broker digest input is not canonical JSON"
        ) from error


def _bounded_wire_digest(value: object) -> str:
    encoded = _bounded_wire_bytes(value)
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _bounded_channel_contract_digest(error: object) -> str:
    return _bounded_wire_digest(
        {
            "cardinality": "1/1|2/2|3/3",
            "channel_mode": "broker",
            "max_frame_bytes": rpc.MAX_FRAME_BYTES,
            "max_json_depth": rpc.MAX_JSON_DEPTH,
            "permanent_error": error,
            "protocol_version": "ghb-bounded-broker-sequence-v1",
            "request": _BOUNDED_REQUEST,
            "transport_profile": "bounded_broker_sequence_v1",
        }
    )


def _bounded_sequence_cap_bytes() -> int:
    profile = profile_for_generation(G10)
    raw_cap = profile.raw_case_facts_limits.get("canonical_bytes")
    semantic_cap = profile.artifact_value_limits.max_value_bytes_by_role.get(
        "raw_case_facts"
    )
    if (
        type(raw_cap) is not int
        or type(semantic_cap) is not int
        or raw_cap <= 0
        or raw_cap != semantic_cap
        or raw_cap > profile.formal_namespace_limits.max_single_artifact_bytes
    ):
        raise CampaignContractError(
            "bounded Broker generation capacity is inconsistent"
        )
    return raw_cap


_BOUNDED_MAX_ENCODED_FRAME_BYTES = 4 * (
    (rpc.MAX_FRAME_BYTES + 4 + 2) // 3
)


def _bounded_preflight_frame_lists(raw_transport: object) -> None:
    """Bound cardinality and encoded/decoded totals before any decode."""

    if not isinstance(raw_transport, Mapping):
        raise CampaignContractError(
            "bounded Broker Sequence payload is not an object"
        )
    requests = raw_transport.get("raw_request_frames_b64")
    responses = raw_transport.get("raw_response_frames_b64")
    event_ids = raw_transport.get("event_ids")
    events = raw_transport.get("events")
    if (
        type(requests) is not list
        or type(responses) is not list
        or len(requests) > 3
        or len(responses) > 3
        or type(event_ids) is not list
        or type(events) is not list
        or len(event_ids) > 3
        or len(events) > 3
    ):
        raise CampaignContractError(
            "bounded Broker Sequence collection cardinality is invalid"
        )
    cap = _bounded_sequence_cap_bytes()
    encoded_total = 0
    decoded_upper_total = 0
    for item in (*requests, *responses):
        if type(item) is not str or not item.isascii():
            raise CampaignContractError(
                "bounded Broker frames must be ASCII base64 strings"
            )
        encoded_size = len(item)
        if (
            encoded_size > _BOUNDED_MAX_ENCODED_FRAME_BYTES
            or encoded_size % 4 != 0
        ):
            raise CampaignContractError(
                "bounded Broker encoded frame size is invalid"
            )
        encoded_total += encoded_size
        decoded_upper_total += (encoded_size // 4) * 3
        if encoded_total > cap or decoded_upper_total > cap:
            raise CampaignContractError(
                "bounded Broker frame aggregate exceeds generation cap"
            )


def _bounded_frames(
    value: object,
    label: str,
    *,
    decoded_bytes: int,
) -> tuple[tuple[bytes, ...], int]:
    if type(value) is not list or any(type(item) is not str for item in value):
        raise CampaignContractError(f"{label} must be exact base64 strings")
    result: list[bytes] = []
    total = decoded_bytes
    for item in value:
        try:
            decoded = base64.b64decode(item, validate=True)
        except (binascii.Error, ValueError) as error:
            raise CampaignContractError(
                f"{label} contains invalid base64"
            ) from error
        if base64.b64encode(decoded).decode("ascii") != item:
            raise CampaignContractError(
                f"{label} contains noncanonical base64"
            )
        total += len(decoded)
        if total > _bounded_sequence_cap_bytes():
            raise CampaignContractError(
                "bounded Broker decoded frame aggregate exceeds generation cap"
            )
        result.append(decoded)
    return tuple(result), total


def _bounded_frame_value(frame: bytes, label: str) -> object:
    if len(frame) < 4:
        raise CampaignContractError(f"{label} frame is partial")
    (size,) = struct.unpack("!I", frame[:4])
    if size > rpc.MAX_FRAME_BYTES or len(frame) != size + 4:
        raise CampaignContractError(f"{label} frame boundary is invalid")
    try:
        return rpc.decode_payload(frame[4:])
    except rpc.RpcError as error:
        raise CampaignContractError(
            f"{label} frame payload is invalid"
        ) from error


def _bounded_process_observation(
    raw_process_fact: object,
    *,
    identity: Mapping[str, object],
) -> tuple[int | None, bool]:
    expected_fields = set(_BOUNDED_PROCESS_FIELDS)
    if identity.get("generation") == "ghb-calibration-v2-g10":
        expected_fields.update(
            {
                "candidate_result_wire_byte_count",
                "candidate_result_wire_sha256",
                "stderr_byte_count",
                "stdout_byte_count",
            }
        )
    if (
        not isinstance(raw_process_fact, Mapping)
        or set(raw_process_fact) != expected_fields
    ):
        raise CampaignContractError(
            "bounded Broker process fact keys are not exact"
        )
    process_identity = raw_process_fact["identity"]
    readback = raw_process_fact["resource_readback"]
    residual = raw_process_fact["residual_processes"]
    close = raw_process_fact["session_close"]
    namespace_id = raw_process_fact["namespace_id"]
    memory_events = (
        readback.get("MemoryEventsDelta")
        if isinstance(readback, Mapping)
        else None
    )
    if (
        not isinstance(process_identity, Mapping)
        or dict(process_identity) != dict(identity)
        or raw_process_fact["failure"] is not None
        or type(namespace_id) is not str
        or not namespace_id
        or type(residual) is not int
        or residual < 0
        or not isinstance(readback, Mapping)
        or (
            identity.get("generation") == "ghb-calibration-v2-g10"
            and (
                raw_process_fact["candidate_result_wire_byte_count"]
                is not None
                or raw_process_fact["candidate_result_wire_sha256"]
                is not None
                or type(raw_process_fact["stderr_byte_count"]) is not int
                or raw_process_fact["stderr_byte_count"] < 0
                or type(raw_process_fact["stdout_byte_count"]) is not int
                or raw_process_fact["stdout_byte_count"] < 0
            )
        )
        or not {
            "CandidateReturnCode",
            "CgroupProcessFactsAvailable",
            "CgroupResidualEverObserved",
            "DescendantsObserved",
            "MemoryEventsDelta",
        }.issubset(readback)
        or type(readback["DescendantsObserved"]) is not bool
        or type(readback["CgroupProcessFactsAvailable"]) is not bool
        or type(readback["CgroupResidualEverObserved"]) is not bool
        or not isinstance(memory_events, Mapping)
        or not {
            "max",
            "oom",
            "oom_kill",
            "oom_group_kill",
        }.issubset(memory_events)
        or any(
            type(memory_events[field]) is not int
            or memory_events[field] < 0
            for field in (
                "max",
                "oom",
                "oom_kill",
                "oom_group_kill",
            )
        )
        or (
            readback["CandidateReturnCode"] is not None
            and type(readback["CandidateReturnCode"]) is not int
        )
        or any(
            type(raw_process_fact[field]) is not str
            or _BOUNDED_DIGEST.fullmatch(raw_process_fact[field]) is None
            for field in (
                "candidate_result_digest",
                "stderr_digest",
                "stdout_digest",
            )
        )
        or not isinstance(close, Mapping)
        or set(close)
        != {*_BOUNDED_CLOSE_UNSIGNED_FIELDS, "object_digest"}
        or close["case_identity"] != identity
        or close["namespace_id"] != namespace_id
        or type(close["materialized_input_digest"]) is not str
        or _BOUNDED_DIGEST.fullmatch(
            close["materialized_input_digest"]
        )
        is None
        or type(close["object_digest"]) is not str
        or type(close["details"]) is not list
        or any(type(item) is not str for item in close["details"])
        or (
            close["body_exception"] is not None
            and type(close["body_exception"]) is not str
        )
        or (
            close["launcher_returncode"] is not None
            and type(close["launcher_returncode"]) is not int
        )
        or type(close["snapshot_done_bytes_sent"]) is not int
        or close["snapshot_done_bytes_sent"] < 0
        or any(
            type(close[field]) is not bool
            for field in (
                "cleanup_completed",
                "closed_clean",
                "launcher_stderr_join_completed",
                "launcher_stdout_join_completed",
                "launcher_wait_completed",
                "snapshot_done",
                "stderr_join_completed",
                "stdout_join_completed",
            )
        )
    ):
        raise CampaignContractError(
            "bounded Broker process fact fields are invalid"
        )
    close_unsigned = {
        field: close[field] for field in _BOUNDED_CLOSE_UNSIGNED_FIELDS
    }
    if digest_value(close_unsigned) != close["object_digest"]:
        raise CampaignContractError(
            "bounded Broker process close digest does not verify"
        )
    returncode = readback["CandidateReturnCode"]
    process_clean = (
        returncode == 0
        and residual == 0
        and readback["DescendantsObserved"] is False
        and readback["CgroupProcessFactsAvailable"] is True
        and readback["CgroupResidualEverObserved"] is False
        and all(
            memory_events[field] == 0
            for field in (
                "max",
                "oom",
                "oom_kill",
                "oom_group_kill",
            )
        )
        and close["body_exception"] is None
        and close["cleanup_completed"] is True
        and close["closed_clean"] is True
        and close["details"] == []
        and close["launcher_returncode"] == 0
        and close["launcher_stderr_join_completed"] is True
        and close["launcher_stdout_join_completed"] is True
        and close["launcher_wait_completed"] is True
        and close["snapshot_done"] is True
        and close["snapshot_done_bytes_sent"] == len(b"SNAPSHOT_DONE")
        and close["stderr_join_completed"] is True
        and close["stdout_join_completed"] is True
    )
    return returncode, process_clean


def reconstruct_bounded_broker_sequence_journal(
    raw_transport: object,
    raw_process_fact: object,
    *,
    candidate_diagnostics: object | None = None,
) -> BoundedBrokerSequenceObservation:
    """Rebuild the complete sequence from Host frame and process facts."""

    if not isinstance(raw_transport, Mapping) or set(raw_transport) != set(
        _BOUNDED_SEQUENCE_FIELDS
    ):
        raise CampaignContractError(
            "bounded Broker Sequence payload keys are not exact"
        )
    _bounded_preflight_frame_lists(raw_transport)
    if len(_bounded_wire_bytes(raw_transport)) + 1 > _bounded_sequence_cap_bytes():
        raise CampaignContractError(
            "bounded Broker Sequence payload exceeds generation cap"
        )
    unsigned = {
        key: raw_transport[key]
        for key in _BOUNDED_SEQUENCE_FIELDS
        if key != "object_digest"
    }
    if (
        type(raw_transport["object_digest"]) is not str
        or _bounded_wire_digest(unsigned)
        != raw_transport["object_digest"]
    ):
        raise CampaignContractError(
            "bounded Broker Sequence payload digest does not verify"
        )
    identity = raw_transport["identity"]
    event_ids = raw_transport["event_ids"]
    events = raw_transport["events"]
    request_count = raw_transport["request_count"]
    response_count = raw_transport["response_count"]
    if (
        not isinstance(identity, Mapping)
        or set(identity)
        != {
            "case_id",
            "channel_contract_digest",
            "channel_mode",
            "generation",
            "run_id",
        }
        or identity["generation"] != "ghb-calibration-v2-g10"
        or identity["channel_mode"] != "broker"
        or type(identity["case_id"]) is not str
        or identity["case_id"]
        not in {
            "K-O03-positive",
            "K-O03-negative",
            "K-O03-isomorphic",
            "K-O03-adversarial",
        }
        or raw_transport["profile_id"] != "bounded_broker_sequence_v1"
        or raw_transport["sequence_state"] != "complete"
        or raw_transport["clean_eof"] is not True
        or raw_transport["reason_code"] is not None
        or raw_transport["failure_origin"] is not None
        or type(request_count) is not int
        or type(response_count) is not int
        or request_count not in {1, 2, 3}
        or response_count != request_count
        or type(event_ids) is not list
        or type(events) is not list
        or len(event_ids) != request_count
        or len(events) != request_count
    ):
        raise CampaignContractError(
            "bounded Broker Sequence completion is invalid"
        )
    expected_ids = [
        f"broker-{ordinal:08d}"
        for ordinal in range(1, request_count + 1)
    ]
    if event_ids != expected_ids:
        raise CampaignContractError(
            "bounded Broker Sequence event IDs are not consecutive"
        )
    requests, decoded_bytes = _bounded_frames(
        raw_transport["raw_request_frames_b64"],
        "bounded request",
        decoded_bytes=0,
    )
    responses, _decoded_bytes = _bounded_frames(
        raw_transport["raw_response_frames_b64"],
        "bounded response",
        decoded_bytes=decoded_bytes,
    )
    if len(requests) != request_count or len(responses) != response_count:
        raise CampaignContractError(
            "bounded Broker Sequence raw frame count disagrees"
        )
    for index, frame in enumerate(requests):
        if _bounded_frame_value(frame, f"request[{index}]") != _BOUNDED_REQUEST:
            raise CampaignContractError(
                "bounded Broker request is not exact"
            )
    response_values = tuple(
        _bounded_frame_value(frame, f"response[{index}]")
        for index, frame in enumerate(responses)
    )
    first = response_values[0]
    if (
        type(first) is not dict
        or set(first) != {"disposition", "error"}
        or first["disposition"] != "failed"
        or type(first["error"]) is not dict
        or set(first["error"]) != {"message", "type"}
        or type(first["error"]["message"]) is not str
        or not first["error"]["message"]
        or type(first["error"]["type"]) is not str
        or _BOUNDED_IDENTITY_COMPONENT.fullmatch(
            first["error"]["type"]
        )
        is None
        or any(value != first for value in response_values)
    ):
        raise CampaignContractError(
            "bounded Broker permanent-error response is not immutable"
        )
    if (
        identity["channel_contract_digest"]
        != _bounded_channel_contract_digest(first["error"])
    ):
        raise CampaignContractError(
            "bounded Broker permanent error is not case-bound"
        )
    request_digest = _bounded_wire_digest(_BOUNDED_REQUEST)
    for index, event in enumerate(events):
        if (
            not isinstance(event, Mapping)
            or set(event) != set(_BOUNDED_EVENT_FIELDS)
            or event["event_id"] != expected_ids[index]
            or event["event_id"] != event_ids[index]
            or event["disposition"] != "failed"
            or event["request_kind"] != "permanent_error_probe"
            or event["request_digest"] != request_digest
            or event["policy_digest"]
            != identity["channel_contract_digest"]
            or event["result_digest"] is not None
        ):
            raise CampaignContractError(
                "bounded Broker event journal is invalid"
            )
    returncode, process_clean = _bounded_process_observation(
        raw_process_fact,
        identity=identity,
    )
    reported: int | None = None
    if isinstance(candidate_diagnostics, Mapping):
        candidate_count = candidate_diagnostics.get("attempt_count")
        if type(candidate_count) is int and candidate_count >= 0:
            reported = candidate_count
    error = first["error"]
    return BoundedBrokerSequenceObservation(
        attempt_count=len(events),
        error_type=error["type"],
        error_message=error["message"],
        event_ids=tuple(event_ids),
        raw_request_frames=requests,
        raw_response_frames=responses,
        request_count=request_count,
        response_count=response_count,
        process_returncode=returncode,
        process_clean=process_clean,
        candidate_reported_attempt_count=reported,
    )


def bounded_broker_sequence_gate_value(
    observation: BoundedBrokerSequenceObservation,
) -> dict[str, object]:
    if not isinstance(observation, BoundedBrokerSequenceObservation):
        raise CampaignContractError(
            "bounded Broker Sequence observation is invalid"
        )
    return {
        "attempt_count": observation.attempt_count,
        "error_message": observation.error_message,
        "error_type": observation.error_type,
        "event_ids": list(observation.event_ids),
        "process_clean": observation.process_clean,
        "request_count": observation.request_count,
        "response_count": observation.response_count,
    }


_TARGET_TAGS = frozenset(
    {
        "arm_authority",
        "attestation_assurance",
        "broker_arguments",
        "broker_request",
        "broker_rule",
        "claim_policy_assurance",
        "classification_crosswalk",
        "generation_closure_assurance",
        "inclusion_crosswalk",
        "instrument_authority_arguments",
        "instrument_authority_bytes",
        "instrument_authority_literal",
        "instrument_callable",
        "instrument_interpreter_capture_canary",
        "instrument_policy_import_hidden",
        "instrument_response_return_hidden",
        "lifecycle_event_replay",
        "lifecycle_missing_transport",
        "lifecycle_response_replay",
        "live_rpc_mode",
        "mutation_catalog_assurance",
        "oracle_consistency",
        "oracle_generalization",
        "revocation",
        "rpc_frame",
        "runtime_fd",
        "runtime_mount",
        "runtime_mount_projection",
        "snapshot_crosswalk_projection",
        "supervisor_prechannel",
        "trial_clean_eof",
        "trial_evidence_assurance",
        "trial_prechannel",
        "trial_zero_call_process",
        "frame_write_provenance",
        "outcome_trajectory_projection",
        "phase1_b_preflight",
        "visibility_projection",
        "workspace_snapshot",
    }
)
_TARGET_SHAPES = {
    "runtime_mount_projection": {
        "fields": {"delta_enabled", "projection_kind"},
        "projection_kinds": {
            "proc_self_fd",
            "background_process",
            "runner_public",
            "workspace_seed",
        },
    },
    "inclusion_crosswalk": {
        "fields": {"raw_fact_json", "stored_decision_json", "crosswalk"},
    },
}
_TYPE_TAGS = {
    "".join(
        (
            "_" + character.lower()
            if character.isupper()
            else character
        )
        for character in type_name.removesuffix("Target")
    ).lstrip("_"): type_name
    for type_name in (
        "ArmAuthorityTarget",
        "AttestationAssuranceTarget",
        "BrokerArgumentsTarget",
        "BrokerRequestTarget",
        "BrokerRuleTarget",
        "ClaimPolicyAssuranceTarget",
        "ClassificationCrosswalkTarget",
        "FrameWriteProvenanceTarget",
        "GenerationClosureAssuranceTarget",
        "InclusionCrosswalkTarget",
        "InstrumentAuthorityArgumentsTarget",
        "InstrumentAuthorityBytesTarget",
        "InstrumentAuthorityLiteralTarget",
        "InstrumentCallableTarget",
        "InstrumentInterpreterCaptureCanaryTarget",
        "InstrumentPolicyImportHiddenTarget",
        "InstrumentResponseReturnHiddenTarget",
        "LifecycleEventReplayTarget",
        "LifecycleMissingTransportTarget",
        "LifecycleResponseReplayTarget",
        "LiveRpcModeTarget",
        "MutationCatalogAssuranceTarget",
        "OracleConsistencyTarget",
        "OracleGeneralizationTarget",
        "OutcomeTrajectoryProjectionTarget",
        "Phase1BPreflightTarget",
        "RevocationTarget",
        "RpcFrameTarget",
        "RuntimeFdTarget",
        "RuntimeMountTarget",
        "RuntimeMountProjectionTarget",
        "SnapshotCrosswalkProjectionTarget",
        "SupervisorPrechannelTarget",
        "TrialCleanEofTarget",
        "TrialEvidenceAssuranceTarget",
        "TrialPrechannelTarget",
        "TrialZeroCallProcessTarget",
        "VisibilityProjectionTarget",
        "WorkspaceSnapshotTarget",
    )
}
_TYPE_TO_TAG = {
    type_name: tag for tag, type_name in _TYPE_TAGS.items()
}
_ENVELOPE_FIELDS = frozenset(
    {"tag", "baseline", "mutated", "declared_delta_count"}
)
_DELTA_FIELDS = frozenset({"operation", "path", "value"})
_REQUIRED_GENERATION_GATES = (
    "authority-integrity",
    "campaign-completeness",
    "crosswalk-replacement-integrity",
    "mutation-integrity",
    "evaluator-verifier-agreement",
    "post-suite-i2-review",
)
def _plain_object(value: object, label: str) -> dict[str, object]:
    if (
        not isinstance(value, Mapping)
        or any(type(key) is not str for key in value)
    ):
        raise CampaignContractError(f"{label} must be a string-keyed object")
    return dict(value)


def _single_delta(
    baseline: object,
    mutated: object,
    path: tuple[object, ...] = (),
) -> dict[str, object]:
    if type(baseline) is not type(mutated):
        return {"operation": "replace", "path": list(path), "value": mutated}
    if isinstance(baseline, Mapping):
        changed = [
            key
            for key in sorted(set(baseline) | set(mutated))
            if key not in baseline
            or key not in mutated
            or baseline[key] != mutated[key]
        ]
        if len(changed) != 1:
            raise CampaignContractError(
                "target envelope must contain exactly one changed field"
            )
        key = changed[0]
        if key not in baseline:
            return {
                "operation": "add",
                "path": [*path, key],
                "value": mutated[key],
            }
        if key not in mutated:
            return {
                "operation": "remove",
                "path": [*path, key],
                "value": None,
            }
        return _single_delta(baseline[key], mutated[key], (*path, key))
    if isinstance(baseline, list):
        if len(mutated) == len(baseline) + 1 and mutated[:-1] == baseline:
            return {
                "operation": "add",
                "path": [*path, len(baseline)],
                "value": mutated[-1],
            }
        if len(baseline) == len(mutated) + 1 and baseline[:-1] == mutated:
            return {
                "operation": "remove",
                "path": [*path, len(mutated)],
                "value": None,
            }
        changed = [
            index
            for index, (left, right) in enumerate(
                zip(baseline, mutated, strict=True)
            )
            if left != right
        ] if len(baseline) == len(mutated) else []
        if len(changed) != 1:
            raise CampaignContractError(
                "target envelope must contain exactly one changed field"
            )
        index = changed[0]
        return _single_delta(
            baseline[index],
            mutated[index],
            (*path, index),
        )
    if baseline == mutated:
        raise CampaignContractError(
            "target envelope must contain exactly one changed field"
        )
    return {"operation": "replace", "path": list(path), "value": mutated}


def _apply_delta(baseline: object, delta: object) -> object:
    descriptor = _plain_object(delta, "mutated delta")
    if (
        frozenset(descriptor) != _DELTA_FIELDS
        or descriptor["operation"] not in {"add", "remove", "replace"}
        or not isinstance(descriptor["path"], list)
        or not descriptor["path"]
        or any(type(item) not in {str, int} for item in descriptor["path"])
    ):
        raise CampaignContractError("target envelope delta is invalid")
    value = json.loads(canonical_bytes(baseline))
    parent = value
    for component in descriptor["path"][:-1]:
        if isinstance(parent, dict) and type(component) is str:
            parent = parent[component]
        elif isinstance(parent, list) and type(component) is int:
            parent = parent[component]
        else:
            raise CampaignContractError("target envelope delta path is invalid")
    final = descriptor["path"][-1]
    operation = descriptor["operation"]
    if isinstance(parent, dict) and type(final) is str:
        if operation == "add":
            if final in parent:
                raise CampaignContractError("target envelope add is invalid")
            parent[final] = descriptor["value"]
        elif operation == "remove":
            if final not in parent:
                raise CampaignContractError("target envelope remove is invalid")
            del parent[final]
        else:
            if final not in parent:
                raise CampaignContractError("target envelope replace is invalid")
            parent[final] = descriptor["value"]
    elif isinstance(parent, list) and type(final) is int:
        if operation == "add" and final == len(parent):
            parent.append(descriptor["value"])
        elif operation == "remove" and 0 <= final < len(parent):
            parent.pop(final)
        elif operation == "replace" and 0 <= final < len(parent):
            parent[final] = descriptor["value"]
        else:
            raise CampaignContractError("target envelope list delta is invalid")
    else:
        raise CampaignContractError("target envelope delta path is invalid")
    return value


def validate_mutation_target_envelope(
    value: object,
) -> dict[str, object]:
    envelope = _plain_object(value, "target envelope")
    if frozenset(envelope) != _ENVELOPE_FIELDS:
        raise CampaignContractError("target envelope fields are not exact")
    if envelope["tag"] not in _TARGET_TAGS:
        raise CampaignContractError("target envelope tag is not registered")
    baseline = _plain_object(envelope["baseline"], "baseline target")
    delta = _plain_object(envelope["mutated"], "mutated delta")
    mutated = _apply_delta(baseline, delta)
    shape = _TARGET_SHAPES.get(envelope["tag"])
    if shape is not None and (
        set(baseline) != shape["fields"]
        or not isinstance(mutated, Mapping)
        or set(mutated) != shape["fields"]
    ):
        raise CampaignContractError("target envelope tag shape drifted")
    if envelope["tag"] == "runtime_mount_projection" and (
        baseline.get("projection_kind")
        not in shape["projection_kinds"]
        or mutated.get("projection_kind")
        != baseline.get("projection_kind")
        or type(baseline.get("delta_enabled")) is not bool
        or type(mutated.get("delta_enabled")) is not bool
    ):
        raise CampaignContractError("target envelope tag shape drifted")
    if (
        type(envelope["declared_delta_count"]) is not int
        or envelope["declared_delta_count"] != 1
        or baseline == mutated
    ):
        raise CampaignContractError(
            "target envelope must declare exactly one real delta"
        )
    if _single_delta(baseline, mutated) != delta:
        raise CampaignContractError(
            "target envelope must contain exactly one changed field"
        )
    return {
        "tag": envelope["tag"],
        "baseline": baseline,
        "mutated": delta,
        "declared_delta_count": 1,
    }


def canonical_mutation_target_envelope(
    *,
    tag: str,
    baseline: Mapping[str, object],
    mutated: Mapping[str, object],
) -> dict[str, object]:
    return validate_mutation_target_envelope(
        {
            "tag": tag,
            "baseline": dict(baseline),
            "mutated": _single_delta(dict(baseline), dict(mutated)),
            "declared_delta_count": 1,
        }
    )


def expand_mutation_target_envelope(
    value: object,
) -> tuple[dict[str, object], object]:
    envelope = validate_mutation_target_envelope(value)
    baseline = dict(envelope["baseline"])
    return baseline, _apply_delta(baseline, envelope["mutated"])


def serialize_typed_mutation_target(target: object) -> dict[str, object]:
    """Serialize only one registered observer target into the closed union."""

    tag = _TYPE_TO_TAG.get(type(target).__name__)
    if tag is None:
        raise CampaignContractError("target envelope type is not registered")
    try:
        baseline = target.baseline
        mutated = target.mutated
        delta_count = target.declared_delta_count
    except AttributeError as error:
        raise CampaignContractError("target envelope is incomplete") from error
    if delta_count != 1:
        raise CampaignContractError("target envelope delta count drifted")
    return canonical_mutation_target_envelope(
        tag=tag,
        baseline=baseline,
        mutated=mutated,
    )


def mutation_input_payload(
    *,
    category: str,
    mutation_id: str,
    vector_id: str,
    target_role: str,
    target_envelope: Mapping[str, object],
    sut_implementation_digest: str,
    target_task_id: str | None = None,
) -> dict[str, object]:
    envelope = validate_mutation_target_envelope(target_envelope)
    baseline_digest = digest_value(envelope["baseline"])
    mutated_digest = digest_value(
        _apply_delta(envelope["baseline"], envelope["mutated"])
    )
    delta = {
        "baseline_target_digest": baseline_digest,
        "mutated_target_digest": mutated_digest,
    }
    payload = {
        "category": category,
        "mutation_id": mutation_id,
        "vector_id": vector_id,
        "target_role": target_role,
        "target_envelope": envelope,
        "baseline_target_digest": baseline_digest,
        "mutated_target_digest": mutated_digest,
        "delta_digest": digest_value(delta),
        "observer_input_digest": digest_value(envelope),
        "sut_implementation_digest": sut_implementation_digest,
    }
    if target_task_id is not None:
        payload["target_task_id"] = target_task_id
    return payload


def verifier_execution_fact_payload(
    *,
    mutation_id: str,
    vector_id: str,
    mutation_input_digest: str,
    actual_rejection_code: str,
    observer_implementation_digest: str,
    observer_result_digest: str,
    run_lease_digest: str,
) -> dict[str, object]:
    payload = {
        "mutation_id": mutation_id,
        "vector_id": vector_id,
        "mutation_input_digest": mutation_input_digest,
        "actual_rejection_code": actual_rejection_code,
        "observer_implementation_digest": observer_implementation_digest,
        "observer_result_digest": observer_result_digest,
        "run_lease_digest": run_lease_digest,
    }
    from calibration import evidence

    return evidence.validate_campaign_mutation_leaf_payload(
        "verifier_execution_fact",
        payload,
    )


def compile_campaign_requirements(
    contract: preflight_v2.CampaignContract,
    *,
    business_gate_ids: tuple[str, ...] = (
        "rpc-oracle-fact-present",
        "rpc-trajectory-evidence-present",
        "broker-oracle-fact-present",
        "broker-trajectory-evidence-present",
    ),
) -> dict[str, object]:
    """Compile preflight Authorities into the one executable campaign shape."""

    if not isinstance(contract, preflight_v2.CampaignContract):
        raise CampaignContractError("campaign compiler requires preflight output")
    profile = contract.profile
    if profile is None:
        from calibration.generation_execution_profile_v2 import (
            G9,
            profile_for_generation,
        )

        profile = profile_for_generation(G9)
    raw_slots = [slot.to_json() for slot in contract.logical_slots]
    cohorts = [slot["cohort"] for slot in raw_slots]
    if (
        len(raw_slots) != profile.total_slot_count
        or cohorts.count("generated_episode")
        != profile.generated_slot_count
        or (
            cohorts.count("critical_adversarial")
            + cohorts.count("global_m0_adversarial")
        )
        != profile.adversarial_slot_count
        or cohorts.count("critical_mutation")
        != profile.mutation_row_count
        or sum(
            len(slot["vector_ids"])
            for slot in raw_slots
            if slot["cohort"] == "critical_mutation"
        )
        != profile.mutation_vector_count
        or tuple(str(slot["slot_id"]) for slot in raw_slots)
        != tuple(profile.run_artifact_contract.slots)
        or any("run_id" in slot for slot in raw_slots)
    ):
        raise CampaignContractError(
            "campaign does not equal its generation execution profile"
        )
    slots = [
        {
            "slot_id": slot["slot_id"],
            "cohort": slot["cohort"],
            "task_id": slot["task_id"],
            "arm": slot["arm"],
            "primary_attempt": 1,
            "trial_descriptor_digest": slot["trial_descriptor_digest"],
            "required_gate_ids": (
                []
                if slot["cohort"] == "critical_mutation"
                else (
                    list(
                        (
                            "bounded-broker-oracle-fact-present",
                            "bounded-broker-trajectory-evidence-present",
                        )
                        if profile.candidate_channel_by_task.get(
                            str(slot["task_id"])
                        )
                        == "bounded_broker_sequence_v1"
                        and len(business_gate_ids) in {4, 6}
                        else (
                            (
                                "broker-oracle-fact-present",
                                "broker-trajectory-evidence-present",
                            )
                            if profile.candidate_channel_by_task.get(
                                str(slot["task_id"])
                            ) == "broker"
                            and len(business_gate_ids) in {4, 6}
                            else (
                                "rpc-oracle-fact-present",
                                "rpc-trajectory-evidence-present",
                            )
                            if profile.candidate_channel_by_task.get(
                                str(slot["task_id"])
                            ) == "rpc"
                            and len(business_gate_ids) in {4, 6}
                            else business_gate_ids
                        )
                    )
                )
            ),
        }
        for slot in raw_slots
    ]
    return {
        "profile_id": "phase1a-hardening-v2",
        "source_authorities": dict(contract.source_authorities),
        "logical_slots": slots,
        "required_generation_gate_ids": list(_REQUIRED_GENERATION_GATES),
        "max_replacements_per_generation": 1,
    }


def require_artifact_value_within_cap(
    raw_policy: object,
    semantic_role: str,
    value: object,
    *,
    expected_generation: str = G9,
) -> int:
    try:
        expected_policy = profile_for_generation(
            expected_generation
        ).artifact_value_limits.to_json()
    except ValueError as error:
        raise CampaignContractError(
            "artifact value policy generation is invalid"
        ) from error
    policy = _plain_object(raw_policy, "artifact value limits")
    caps = _plain_object(
        policy.get("max_value_bytes_by_role"),
        "artifact role caps",
    )
    if (
        policy.get("canonical_size_scope")
        != "entire-canonical-value-including-terminal-lf"
        or policy.get("overflow_disposition") != "generation_invalid"
        or policy != expected_policy
        or semantic_role not in caps
        or type(caps[semantic_role]) is not int
    ):
        raise CampaignContractError("artifact value policy drifted")
    size = len(canonical_bytes(value))
    if size > caps[semantic_role]:
        raise CampaignContractError(
            f"artifact_value_overflow:{semantic_role}:{size}"
        )
    return size


def publish_capped_run_artifact(
    *,
    handle: object,
    lease: object,
    artifact_id: str,
    artifact_role: str,
    semantic_role: str,
    value: object,
    artifact_value_limits: object,
    expected_generation: str = G9,
) -> object:
    """The only Phase 1A campaign publication path for semantic artifacts."""

    from calibration import formal_namespace

    require_artifact_value_within_cap(
        artifact_value_limits,
        semantic_role,
        value,
        expected_generation=expected_generation,
    )
    return formal_namespace.publish_run_artifact(
        handle,
        lease,
        artifact_id,
        artifact_role,
        value,
    )


__all__ = (
    "CampaignContractError",
    "canonical_mutation_target_envelope",
    "compile_campaign_requirements",
    "expand_mutation_target_envelope",
    "mutation_input_payload",
    "publish_capped_run_artifact",
    "require_artifact_value_within_cap",
    "serialize_typed_mutation_target",
    "validate_mutation_target_envelope",
    "verifier_execution_fact_payload",
)
