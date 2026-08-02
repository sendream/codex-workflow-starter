"""Run publication, Closure analysis and recovery semantics."""

from __future__ import annotations

import base64
import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal, Mapping, Sequence

from calibration import _formal_io as formal_io
from calibration import _formal_records as records
from calibration import raw_case_facts_v2
from calibration import run_artifact_contract_v2
from calibration import workspace_observation_v2
from calibration.authority_source_v2 import AuthoritySource
from calibration.generation import (
    FormalGenerationError,
    SuiteManifest,
)
from calibration.generation_execution_profile_v2 import (
    G9,
    G10,
    generation_execution_profile_value,
    parse_generation_execution_profile,
    profile_for_generation,
)
from shared.canonical import canonical_bytes, digest_value


_EVALUATOR_CANDIDATE_FIELDS = frozenset(
    {
        "record_type",
        "run_id",
        "slot_id",
        "trial_descriptor_digest",
        "suite_manifest_digest",
        "instrument_policy_digest",
        "authority_tree_digest",
        "authority_input_digests",
        "results",
        "evaluator_a_implementation_digest",
        "object_digest",
    }
)
_OBSERVATIONAL_LEAF_FIELDS = frozenset(
    {
        "record_type",
        "identity",
        "leaf_kind",
        "media_type",
        "payload",
        "role",
        "leaf_digest",
    }
)
_OBSERVATIONAL_IDENTITY_FIELDS = frozenset(
    {
        "case_id",
        "channel_contract_digest",
        "channel_mode",
        "generation",
        "run_id",
    }
)
_INFRA_FAILURE_FIELDS = frozenset(
    {"origin", "reason_code", "detail_digest"}
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_PROCESS_BASE_FIELDS = frozenset(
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
_PROCESS_G10_FIELDS = _PROCESS_BASE_FIELDS | frozenset(
    {
        "candidate_result_wire_byte_count",
        "candidate_result_wire_sha256",
        "stderr_byte_count",
        "stdout_byte_count",
    }
)
_SNAPSHOT_BASE_FIELDS = frozenset(
    {
        "destination",
        "directory_count",
        "file_count",
        "source_device",
        "total_bytes",
        "tree_digest",
    }
)
_SNAPSHOT_G10_FIELDS = _SNAPSHOT_BASE_FIELDS | frozenset(
    {
        "candidate_result_file_byte_count",
        "candidate_result_file_sha256",
        "source_workspace_entry_count",
        "source_workspace_maximum_depth",
        "source_workspace_maximum_path_bytes",
        "source_workspace_observation_sha256",
        "source_workspace_regular_content_byte_count",
        "workspace_content_tree_digest",
    }
)
_PROCESS_IDENTITY_FIELDS = frozenset(
    {"case_id", "channel_contract_digest", "channel_mode", "generation", "run_id"}
)
_RESOURCE_READBACK_FIELDS = frozenset(
    {
        "ActiveState",
        "CandidateReturnCode",
        "CgroupProcessFactsAvailable",
        "CgroupResidualEverObserved",
        "ControlGroup",
        "DescendantsObserved",
        "MemoryEventsBaseline",
        "MemoryEventsDelta",
        "MemoryMax",
        "TasksMax",
    }
)
_MEMORY_EVENT_FIELDS = frozenset(
    {"high", "low", "max", "oom", "oom_group_kill", "oom_kill"}
)
_SESSION_CLOSE_UNSIGNED_FIELDS = frozenset(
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


def _validate_resource_readback_exact_a(value: object) -> None:
    if not isinstance(value, Mapping) or set(value) != _RESOURCE_READBACK_FIELDS:
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "process resource readback schema is not exact",
        )
    if (
        not isinstance(value["ActiveState"], str)
        or not value["ActiveState"]
        or not isinstance(value["ControlGroup"], str)
        or not str(value["ControlGroup"]).startswith("/")
        or type(value["CandidateReturnCode"]) is not int
        or value["CandidateReturnCode"] != 0
        or type(value["MemoryMax"]) is not int
        or value["MemoryMax"] < 0
        or type(value["TasksMax"]) is not int
        or value["TasksMax"] < 0
        or value["CgroupProcessFactsAvailable"] is not True
        or value["CgroupResidualEverObserved"] is not False
        or value["DescendantsObserved"] is not False
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "process resource readback values are invalid",
        )
    for field in ("MemoryEventsBaseline", "MemoryEventsDelta"):
        events = value[field]
        if (
            not isinstance(events, Mapping)
            or set(events) != _MEMORY_EVENT_FIELDS
            or any(type(item) is not int or item < 0 for item in events.values())
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "process memory event schema is invalid",
            )


def _validate_session_close_exact_a(
    value: object,
    *,
    identity: Mapping[str, object],
    namespace_id: object,
) -> Mapping[str, object]:
    if (
        not isinstance(value, Mapping)
        or set(value) != {*_SESSION_CLOSE_UNSIGNED_FIELDS, "object_digest"}
        or not isinstance(value.get("case_identity"), Mapping)
        or set(value["case_identity"]) != _PROCESS_IDENTITY_FIELDS
        or value["case_identity"] != identity
        or value.get("namespace_id") != namespace_id
        or not isinstance(value.get("materialized_input_digest"), str)
        or _DIGEST.fullmatch(str(value["materialized_input_digest"])) is None
        or value.get("closed_clean") is not True
        or value.get("cleanup_completed") is not True
        or value.get("snapshot_done") is not True
        or value.get("launcher_wait_completed") is not True
        or value.get("launcher_returncode") != 0
        or value.get("body_exception") is not None
        or value.get("details") != []
        or value.get("snapshot_done_bytes_sent") != len(b"SNAPSHOT_DONE")
        or any(
            value.get(field) is not True
            for field in (
                "launcher_stderr_join_completed",
                "launcher_stdout_join_completed",
                "stderr_join_completed",
                "stdout_join_completed",
            )
        )
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "process close schema or clean semantics are invalid",
        )
    unsigned = {
        field: value[field] for field in _SESSION_CLOSE_UNSIGNED_FIELDS
    }
    if (
        not isinstance(value.get("object_digest"), str)
        or digest_value(unsigned) != value["object_digest"]
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "process close object digest is invalid",
        )
    return value


@lru_cache(maxsize=2)
def _artifact_value_limits_for_generation(
    generation: str,
) -> dict[str, object]:
    profile = parse_generation_execution_profile(
        generation_execution_profile_value(generation),
        expected_generation=generation,
    )
    return profile.artifact_value_limits.to_json()


def _semantic_value_role(artifact_role: str, value: object) -> str:
    if artifact_role == "crosswalk_decision":
        return "crosswalk_decision"
    if isinstance(value, Mapping):
        if value.get("record_type") == "raw_case_facts":
            return "raw_case_facts"
        if value.get("record_type") == "workspace_observation_failure":
            return "workspace_capture_failure_fact"
        leaf_kind = value.get("leaf_kind")
        role = value.get("role")
        if leaf_kind == "process_exit_fact":
            return "process_exit_fact"
        if leaf_kind == "safe_workspace_snapshot":
            return "safe_snapshot_fact"
        if leaf_kind == "oracle_literal":
            return "independent_oracle_result"
        if leaf_kind == "mutation_input":
            return "mutation_input"
        if leaf_kind == "verifier_execution_fact":
            return "mutation_rejection_fact"
        if leaf_kind == "host_captured_bytes":
            if role == "materialized-episode-input":
                return "materialized_input_fact"
            if role in {
                "broker-transport-fact",
                "bounded-broker-sequence-fact",
            }:
                return "broker_transport_fact"
            if role == "atomic-target-snapshot":
                return "safe_snapshot_fact"
            if isinstance(role, str) and (
                role.startswith("broker-event-")
                or role.startswith("atomic-publisher-event-")
            ):
                return "broker_event_fact"
    return "evaluator_a_candidate"


def _recognized_payload_role(value: object) -> str | None:
    """Derive a known fact role only from one held payload."""

    if not isinstance(value, Mapping):
        return None
    roles: set[str] = set()
    if value.get("record_type") == "evaluator_a_candidate":
        roles.add("evaluator_a_candidate")
    if value.get("record_type") == "raw_case_facts":
        roles.add("raw_case_facts")
    if value.get("record_type") == "workspace_observation_failure":
        roles.add("workspace_capture_failure_fact")
    leaf_kind = value.get("leaf_kind")
    leaf_role = value.get("role")
    if leaf_kind == "process_exit_fact":
        roles.add("process_exit_fact")
    elif leaf_kind == "safe_workspace_snapshot":
        roles.add("safe_snapshot_fact")
    elif leaf_kind == "oracle_literal":
        roles.add("independent_oracle_result")
    elif leaf_kind == "mutation_input":
        roles.add("mutation_input")
    elif leaf_kind == "verifier_execution_fact":
        roles.add("mutation_rejection_fact")
    elif leaf_kind == "host_captured_bytes":
        if leaf_role == "materialized-episode-input":
            roles.add("materialized_input_fact")
        elif leaf_role in {
            "broker-transport-fact",
            "bounded-broker-sequence-fact",
        }:
            roles.add("broker_transport_fact")
        elif leaf_role == "atomic-target-snapshot":
            roles.add("safe_snapshot_fact")
        elif isinstance(leaf_role, str) and (
            leaf_role.startswith("broker-event-")
            or leaf_role.startswith("atomic-publisher-event-")
        ):
            roles.add("broker_event_fact")
    if len(roles) > 1:
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held Artifact payload has conflicting fact discriminators",
        )
    return next(iter(roles), None)


def _require_evaluator_candidate_shape(
    value: object,
    *,
    run_id: str | None,
    suite_manifest_digest: str | None,
) -> None:
    if (
        not isinstance(value, Mapping)
        or frozenset(value) != _EVALUATOR_CANDIDATE_FIELDS
        or value.get("record_type") != "evaluator_a_candidate"
        or not isinstance(value.get("run_id"), str)
        or (run_id is not None and value.get("run_id") != run_id)
        or not isinstance(value.get("slot_id"), str)
        or not isinstance(value.get("authority_input_digests"), Mapping)
        or not isinstance(value.get("results"), list)
        or (
            suite_manifest_digest is not None
            and value.get("suite_manifest_digest")
            != suite_manifest_digest
        )
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held Evaluator A candidate binding is invalid",
        )


def _require_infra_failure_shape(
    value: object,
    *,
    run_id: str | None,
    generation: str | None,
) -> None:
    if (
        not isinstance(value, Mapping)
        or frozenset(value) != _OBSERVATIONAL_LEAF_FIELDS
        or value.get("record_type") != "observational_leaf"
        or value.get("leaf_kind") != "process_exit_fact"
        or value.get("role") != "process-exit-fact"
        or value.get("media_type")
        != "application/vnd.ghb.process-exit+json"
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held infra Artifact is not an exact process-exit leaf",
        )
    identity = value.get("identity")
    payload = value.get("payload")
    if (
        not isinstance(identity, Mapping)
        or frozenset(identity) != _OBSERVATIONAL_IDENTITY_FIELDS
        or (run_id is not None and identity.get("run_id") != run_id)
        or (
            generation is not None
            and identity.get("generation") != generation
        )
        or not isinstance(payload, Mapping)
        or payload.get("observation_source") != "issued_execution"
        or payload.get("transport_fact_digest") is not None
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held infra Artifact identity or provenance is invalid",
        )
    failure = payload.get("failure")
    if (
        not isinstance(failure, Mapping)
        or frozenset(failure) != _INFRA_FAILURE_FIELDS
        or failure.get("origin") != "launcher"
        or failure.get("reason_code") != "sandbox_lifecycle_failed"
        or not isinstance(failure.get("detail_digest"), str)
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held infra Artifact failure provenance is invalid",
        )
    leaf_body = {
        "identity": dict(identity),
        "leaf_kind": value["leaf_kind"],
        "media_type": value["media_type"],
        "payload": dict(payload),
        "role": value["role"],
    }
    if value.get("leaf_digest") != digest_value(leaf_body):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held infra Artifact leaf digest drifted",
        )


def _contract_fact_role(
    artifact_id: str,
    artifact_role: str,
    value: object,
    *,
    run_id: str | None = None,
    generation: str | None = None,
    suite_manifest_digest: str | None = None,
) -> str:
    """Classify held payload first, then bind its Artifact ID."""

    if artifact_role == "crosswalk_decision":
        if artifact_id != "trial-crosswalk":
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "held Crosswalk Artifact ID is not canonical",
            )
        return "crosswalk_decision"
    if artifact_role != "run_artifact":
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held Artifact role is not contract-observable",
        )
    payload_role = _recognized_payload_role(value)
    if artifact_id == "evaluator-a-candidate":
        if payload_role != "evaluator_a_candidate":
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "held Evaluator Artifact payload has another fact role",
            )
        _require_evaluator_candidate_shape(
            value,
            run_id=run_id,
            suite_manifest_digest=suite_manifest_digest,
        )
        return "evaluator_a_candidate"
    if artifact_id in {"infra-invalid-source", "mutation-infra-source"}:
        if payload_role != "process_exit_fact":
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "held infra Artifact payload has another fact role",
            )
        _require_infra_failure_shape(
            value,
            run_id=run_id,
            generation=generation,
        )
        return (
            "infra_invalid_source_fact"
            if artifact_id == "infra-invalid-source"
            else "mutation_infra_source"
        )
    if artifact_id in {
        "raw-case-facts-v1",
        "workspace-observation-failure",
    }:
        expected_role = (
            "raw_case_facts"
            if artifact_id == "raw-case-facts-v1"
            else "workspace_capture_failure_fact"
        )
        if not isinstance(value, Mapping) or payload_role != expected_role:
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "held Stage-C Artifact payload role mismatched",
            )
        if expected_role == "raw_case_facts":
            try:
                raw_case_facts_v2.validate_raw_case_facts(value)
            except raw_case_facts_v2.RawCaseFactsError as error:
                raise records._formal_error(
                    "run_artifact_contract_mismatch",
                    f"held raw Case facts are invalid: {error}",
                ) from error
        else:
            try:
                workspace_observation_v2.validate_workspace_failure_fact(
                    value
                )
            except workspace_observation_v2.WorkspaceObservationError as error:
                raise records._formal_error(
                    "run_artifact_contract_mismatch",
                    f"held Workspace failure fact is invalid: {error}",
                ) from error
        return expected_role
    parts = artifact_id.split("-")
    if (
        len(parts) == 4
        and parts[0] == "mutation"
        and len(parts[1]) == 3
        and parts[1].isdigit()
        and parts[2] in {"input", "rejection"}
        and isinstance(value, Mapping)
    ):
        ordinal = parts[1]
        if (
            parts[2] == "input"
            and value.get("leaf_kind") == "mutation_input"
            and value.get("role") == f"mutation-input-{ordinal}"
        ):
            return f"mutation_input_{ordinal}"
        if (
            parts[2] == "rejection"
            and value.get("leaf_kind") == "verifier_execution_fact"
            and value.get("role") == f"mutation-rejection-{ordinal}"
        ):
            return f"mutation_rejection_fact_{ordinal}"
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held mutation Artifact semantics drifted",
        )
    if not artifact_id.startswith("raw-leaf-") or not isinstance(
        value,
        Mapping,
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "held Artifact has no closed fact-role classification",
        )
    leaf_kind = value.get("leaf_kind")
    leaf_role = value.get("role")
    if leaf_kind == "process_exit_fact":
        return "process_exit_fact"
    if leaf_kind == "safe_workspace_snapshot":
        return "safe_snapshot_fact"
    if leaf_kind == "oracle_literal":
        return "independent_oracle_result"
    if leaf_kind == "host_captured_bytes":
        if leaf_role == "materialized-episode-input":
            return "materialized_input_fact"
        if leaf_role in {
            "broker-transport-fact",
            "bounded-broker-sequence-fact",
        }:
            return "broker_transport_fact"
        if leaf_role == "atomic-target-snapshot":
            return "safe_snapshot_fact"
        if (
            isinstance(leaf_role, str)
            and (
                leaf_role.startswith("broker-event-")
                or leaf_role.startswith("atomic-publisher-event-")
            )
        ):
            return "broker_event_fact"
    raise records._formal_error(
        "run_artifact_contract_mismatch",
        "held raw Artifact fact role is not closed",
    )


def _validate_process_payload_exact_a(
    payload: object,
    *,
    identity: Mapping[str, object],
) -> Mapping[str, object]:
    generation = identity.get("generation")
    channel_mode = identity.get("channel_mode")
    expected = _PROCESS_G10_FIELDS if generation == G10 else _PROCESS_BASE_FIELDS
    if (
        generation not in {G9, G10}
        or channel_mode not in {"rpc", "broker"}
        or not isinstance(payload, Mapping)
        or set(payload) != expected
        or set(identity) != _PROCESS_IDENTITY_FIELDS
        or payload.get("identity") != identity
        or payload.get("failure") is not None
        or not isinstance(payload.get("namespace_id"), str)
        or not payload.get("namespace_id")
        or payload.get("residual_processes") != 0
        or any(
            not isinstance(payload.get(field), str)
            or _DIGEST.fullmatch(str(payload[field])) is None
            for field in (
                "candidate_result_digest",
                "stderr_digest",
                "stdout_digest",
            )
        )
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "raw Case process payload schema is not exact",
        )
    _validate_resource_readback_exact_a(payload.get("resource_readback"))
    _validate_session_close_exact_a(
        payload.get("session_close"),
        identity=identity,
        namespace_id=payload.get("namespace_id"),
    )
    if generation == G10:
        if any(
            type(payload.get(field)) is not int or int(payload[field]) < 0
            for field in ("stderr_byte_count", "stdout_byte_count")
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "g10 process channel counts are invalid",
            )
        wire_count = payload.get("candidate_result_wire_byte_count")
        wire_digest = payload.get("candidate_result_wire_sha256")
        if (
            channel_mode == "rpc"
            and (
                type(wire_count) is not int
                or wire_count < 0
                or not isinstance(wire_digest, str)
                or _DIGEST.fullmatch(wire_digest) is None
            )
        ) or (
            channel_mode == "broker"
            and (wire_count is not None or wire_digest is not None)
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "g10 process Candidate wire binding is invalid",
            )
    return payload


def _validate_snapshot_payload_exact_a(
    payload: object,
    *,
    identity: Mapping[str, object],
    process_payload: Mapping[str, object],
) -> Mapping[str, object]:
    if not isinstance(payload, Mapping) or set(payload) != {
        "identity",
        "materialized_input_digest",
        "namespace_id",
        "process_binding_digest",
        "snapshot",
    }:
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "safe Snapshot payload schema is not exact",
        )
    close = process_payload.get("session_close")
    if (
        not isinstance(close, Mapping)
        or payload.get("identity") != identity
        or payload.get("namespace_id") != process_payload.get("namespace_id")
        or payload.get("namespace_id") != close.get("namespace_id")
        or payload.get("materialized_input_digest")
        != close.get("materialized_input_digest")
        or payload.get("process_binding_digest")
        != digest_value(dict(process_payload))
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "safe Snapshot execution binding is invalid",
        )
    summary = payload.get("snapshot")
    expected = (
        _SNAPSHOT_G10_FIELDS
        if identity.get("generation") == G10
        else _SNAPSHOT_BASE_FIELDS
    )
    if (
        not isinstance(summary, Mapping)
        or set(summary) != expected
        or not isinstance(summary.get("destination"), str)
        or not summary.get("destination")
        or any(
            type(summary.get(field)) is not int or int(summary[field]) < 0
            for field in (
                "directory_count",
                "file_count",
                "source_device",
                "total_bytes",
            )
        )
        or not isinstance(summary.get("tree_digest"), str)
        or _DIGEST.fullmatch(str(summary["tree_digest"])) is None
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "safe Snapshot summary schema is not exact",
        )
    if identity.get("generation") == G10 and (
        any(
            type(summary.get(field)) is not int or int(summary[field]) < 0
            for field in (
                "source_workspace_entry_count",
                "source_workspace_maximum_depth",
                "source_workspace_maximum_path_bytes",
                "source_workspace_regular_content_byte_count",
            )
        )
        or any(
            not isinstance(summary.get(field), str)
            or _DIGEST.fullmatch(str(summary[field])) is None
            for field in (
                "source_workspace_observation_sha256",
                "workspace_content_tree_digest",
            )
        )
        or (
            (summary.get("candidate_result_file_byte_count") is None)
            != (summary.get("candidate_result_file_sha256") is None)
        )
        or (
            summary.get("candidate_result_file_byte_count") is not None
            and (
                type(summary.get("candidate_result_file_byte_count"))
                is not int
                or int(summary["candidate_result_file_byte_count"]) < 0
                or not isinstance(
                    summary.get("candidate_result_file_sha256"), str
                )
                or _DIGEST.fullmatch(
                    str(summary["candidate_result_file_sha256"])
                )
                is None
            )
        )
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "g10 Snapshot compatibility schema is invalid",
        )
    return summary


def _raw_workspace_snapshot_summary(
    record: Mapping[str, object],
) -> dict[str, object]:
    workspace = record.get("workspace")
    if not isinstance(workspace, Mapping):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "complete raw Case facts lack one Workspace",
        )
    entries = workspace.get("entries")
    if not isinstance(entries, list):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "complete raw Workspace entries are unavailable",
        )
    content_manifest: list[dict[str, object]] = []
    strict_manifest: list[dict[str, object]] = []
    source_journal: list[dict[str, object]] = []
    file_count = 0
    directory_count = 0
    total_bytes = 0
    candidate_result_file_byte_count: int | None = None
    candidate_result_file_sha256: str | None = None
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "complete raw Workspace entry is unavailable",
            )
        if entry.get("object_kind") == "directory":
            directory_count += 1
            relative_path = entry.get("relative_path")
            content_manifest.append(
                {
                    "object_kind": "directory",
                    "relative_path": relative_path,
                }
            )
            strict_manifest.append(
                {"path": relative_path, "type": "directory"}
            )
        elif entry.get("object_kind") == "regular":
            file_count += 1
            total_bytes += int(entry["byte_count"])
            relative_path = entry.get("relative_path")
            content_manifest.append(
                {
                    "byte_count": entry.get("byte_count"),
                    "content_sha256": entry.get("content_sha256"),
                    "object_kind": "regular",
                    "relative_path": relative_path,
                }
            )
            strict_manifest.append(
                {
                    "digest": entry.get("content_sha256"),
                    "mode": entry.get("mode"),
                    "path": relative_path,
                    "size": entry.get("byte_count"),
                    "type": "file",
                }
            )
            if entry.get("relative_path") == "candidate-result.json":
                candidate_result_file_byte_count = int(
                    entry.get("byte_count")
                )
                candidate_result_file_sha256 = str(
                    entry.get("content_sha256")
                )
        else:
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "complete raw Workspace contains an unsafe entry",
            )
        relative_path = entry.get("relative_path")
        if not isinstance(relative_path, str):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "complete raw Workspace path is invalid",
            )
        journal_entry: dict[str, object] = {
            "gid": entry.get("gid"),
            "mode": entry.get("mode"),
            "nlink": entry.get("nlink"),
            "object_kind": entry.get("object_kind"),
            "relative_path_bytes_base64": base64.b64encode(
                relative_path.encode("utf-8")
            ).decode("ascii"),
            "uid": entry.get("uid"),
        }
        if entry.get("object_kind") == "regular":
            journal_entry["byte_count"] = entry.get("byte_count")
        source_journal.append(journal_entry)
    source_domain = {
        "snapshot_disposition": "complete",
        "entry_count": len(source_journal),
        "regular_content_byte_count": total_bytes,
        "entries": source_journal,
    }
    raw_paths = [
        str(entry["relative_path"]).encode("utf-8")
        for entry in entries
    ]
    return {
        "directory_count": directory_count,
        "file_count": file_count,
        "total_bytes": total_bytes,
        "candidate_result_file_byte_count": candidate_result_file_byte_count,
        "candidate_result_file_sha256": candidate_result_file_sha256,
        "workspace_content_tree_digest": digest_value(content_manifest),
        "strict_tree_digest": digest_value(strict_manifest),
        "source_workspace_entry_count": len(source_journal),
        "source_workspace_maximum_depth": max(
            (len(path.split(b"/")) for path in raw_paths),
            default=0,
        ),
        "source_workspace_maximum_path_bytes": max(
            (len(path) for path in raw_paths),
            default=0,
        ),
        "source_workspace_observation_sha256": digest_value(source_domain),
        "source_workspace_regular_content_byte_count": total_bytes,
    }


def _wire_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _validate_raw_case_fact_joins(
    artifact_values: Mapping[str, object],
    fact_roles: Mapping[str, str],
    *,
    run_id: str,
    reservation: records.RunReservation,
) -> None:
    raw = artifact_values.get("raw-case-facts-v1")
    if raw is None:
        return
    try:
        record = raw_case_facts_v2.validate_raw_case_facts(raw)
    except raw_case_facts_v2.RawCaseFactsError as error:
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            f"held raw Case facts are invalid: {error}",
        ) from error
    process_ids = [
        artifact_id
        for artifact_id, role in fact_roles.items()
        if role == "process_exit_fact"
    ]
    snapshot_ids = [
        artifact_id
        for artifact_id, role in fact_roles.items()
        if role in {"safe_snapshot_fact", "workspace_capture_failure_fact"}
    ]
    if len(process_ids) != 1 or len(snapshot_ids) != 1:
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "raw Case facts do not bind exactly one process and Workspace fact",
        )
    process = artifact_values.get(process_ids[0])
    workspace = artifact_values.get(snapshot_ids[0])
    if not isinstance(process, Mapping) or not isinstance(workspace, Mapping):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "raw Case facts reference unavailable held facts",
        )
    identity = process.get("identity")
    workspace_identity = workspace.get("identity")
    snapshot_role = fact_roles[snapshot_ids[0]]
    if (
        not isinstance(identity, Mapping)
        or not isinstance(workspace_identity, Mapping)
        or identity != workspace_identity
        or record["run_id"] != run_id
        or record["task_id"] != reservation.task_id
        or record["case_id"] != identity.get("case_id")
        or record["generation"] != identity.get("generation")
        or record["case_identity_digest"] != digest_value(dict(identity))
        or record["process_fact_digest"] != process.get("leaf_digest")
        or record["snapshot_fact_digest"]
        != (
            workspace.get("leaf_digest")
            if snapshot_role == "safe_snapshot_fact"
            else workspace.get("artifact_digest")
        )
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "raw Case facts do not join their exact persisted facts",
        )
    reason = record.get("failure_reason_code")
    if (
        record["capture_disposition"] == "complete"
        and snapshot_role != "safe_snapshot_fact"
    ) or (
        record["capture_disposition"] == "failure"
        and isinstance(reason, str)
        and reason.startswith("workspace_")
        and snapshot_role != "workspace_capture_failure_fact"
    ) or (
        record["capture_disposition"] == "failure"
        and isinstance(reason, str)
        and not reason.startswith("workspace_")
        and snapshot_role != "safe_snapshot_fact"
    ):
        raise records._formal_error(
            "run_artifact_contract_mismatch",
            "raw Case capture disposition mismatches its Workspace fact",
        )
    process_payload = _validate_process_payload_exact_a(
        process.get("payload"),
        identity=identity,
    )
    snapshot_payload = workspace.get("payload")
    snapshot_summary = None
    if snapshot_role == "safe_snapshot_fact":
        snapshot_summary = _validate_snapshot_payload_exact_a(
            snapshot_payload,
            identity=identity,
            process_payload=process_payload,
        )
    if record["capture_disposition"] == "complete":
        channels = raw_case_facts_v2.decoded_complete_channels(record)
        channel_mode = identity.get("channel_mode")
        raw_snapshot = _raw_workspace_snapshot_summary(record)
        if (
            _wire_digest(channels["stdout"])
            != process_payload.get("stdout_digest")
            or len(channels["stdout"])
            != process_payload.get("stdout_byte_count")
            or _wire_digest(channels["stderr"])
            != process_payload.get("stderr_digest")
            or len(channels["stderr"])
            != process_payload.get("stderr_byte_count")
            or (
                channel_mode == "rpc"
                and (
                    _wire_digest(channels["candidate_result"])
                    != process_payload.get("candidate_result_wire_sha256")
                    or len(channels["candidate_result"])
                    != process_payload.get(
                        "candidate_result_wire_byte_count"
                    )
                )
            )
            or (
                channel_mode == "broker"
                and (
                    not isinstance(snapshot_summary, Mapping)
                    or _wire_digest(channels["candidate_result"])
                    != snapshot_summary.get(
                        "candidate_result_file_sha256"
                    )
                    or len(channels["candidate_result"])
                    != snapshot_summary.get(
                        "candidate_result_file_byte_count"
                    )
                )
            )
            or not isinstance(snapshot_summary, Mapping)
            or snapshot_summary.get("directory_count")
            != raw_snapshot["directory_count"]
            or snapshot_summary.get("file_count")
            != raw_snapshot["file_count"]
            or snapshot_summary.get("total_bytes")
            != raw_snapshot["total_bytes"]
            or snapshot_summary.get("tree_digest")
            != raw_snapshot["strict_tree_digest"]
            or snapshot_summary.get("workspace_content_tree_digest")
            != raw_snapshot["workspace_content_tree_digest"]
            or snapshot_summary.get("source_workspace_entry_count")
            != raw_snapshot["source_workspace_entry_count"]
            or snapshot_summary.get("source_workspace_maximum_depth")
            != raw_snapshot["source_workspace_maximum_depth"]
            or snapshot_summary.get("source_workspace_maximum_path_bytes")
            != raw_snapshot["source_workspace_maximum_path_bytes"]
            or snapshot_summary.get("source_workspace_observation_sha256")
            != raw_snapshot["source_workspace_observation_sha256"]
            or snapshot_summary.get(
                "source_workspace_regular_content_byte_count"
            )
            != raw_snapshot[
                "source_workspace_regular_content_byte_count"
            ]
            or snapshot_summary.get("candidate_result_file_byte_count")
            != raw_snapshot["candidate_result_file_byte_count"]
            or snapshot_summary.get("candidate_result_file_sha256")
            != raw_snapshot["candidate_result_file_sha256"]
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "complete raw channels do not join the process fact",
            )
    else:
        digests = record.get("observed_digests")
        if (
            not isinstance(digests, Mapping)
            or digests.get("stdout_sha256")
            != process_payload.get("stdout_digest")
            or digests.get("stderr_sha256")
            != process_payload.get("stderr_digest")
            or record.get("observed_counts", {}).get("stdout_bytes")
            != process_payload.get("stdout_byte_count")
            or record.get("observed_counts", {}).get("stderr_bytes")
            != process_payload.get("stderr_byte_count")
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "raw Case channels do not join the process fact",
            )
        capture = record.get("candidate_result_capture")
        if not isinstance(capture, Mapping):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "raw Candidate result capture is unavailable",
            )
        source = capture.get("source")
        availability = capture.get("availability")
        expected_source = (
            "rpc_payload"
            if identity.get("channel_mode") == "rpc"
            else "broker_workspace_file"
        )
        if source != expected_source:
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "raw Candidate result source contradicts the channel",
            )
        if (
            source == "rpc_payload"
            and availability == "available"
            and (
                capture.get("sha256")
                != process_payload.get("candidate_result_wire_sha256")
                or capture.get("byte_count")
                != process_payload.get(
                    "candidate_result_wire_byte_count"
                )
            )
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "raw RPC Candidate result does not join the process fact",
            )
        if (
            source == "broker_workspace_file"
            and availability in {"available", "missing"}
            and (
                not isinstance(snapshot_summary, Mapping)
                or snapshot_summary.get("candidate_result_file_sha256")
                != (
                    capture.get("sha256")
                    if availability == "available"
                    else None
                )
                or snapshot_summary.get("candidate_result_file_byte_count")
                != (
                    capture.get("byte_count")
                    if availability == "available"
                    else None
                )
            )
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "raw Broker Candidate result contradicts the safe Snapshot",
            )
        if snapshot_role == "safe_snapshot_fact":
            counts = record.get("observed_counts")
            digests = record.get("observed_digests")
            if (
                not isinstance(snapshot_summary, Mapping)
                or not isinstance(counts, Mapping)
                or not isinstance(digests, Mapping)
                or counts.get("workspace_entries")
                != snapshot_summary.get("source_workspace_entry_count")
                or counts.get("workspace_regular_content_bytes")
                != snapshot_summary.get(
                    "source_workspace_regular_content_byte_count"
                )
                or counts.get("maximum_path_bytes")
                != snapshot_summary.get(
                    "source_workspace_maximum_path_bytes"
                )
                or counts.get("maximum_depth")
                != snapshot_summary.get("source_workspace_maximum_depth")
                or digests.get("workspace_observation_sha256")
                != snapshot_summary.get(
                    "source_workspace_observation_sha256"
                )
            ):
                raise records._formal_error(
                    "run_artifact_contract_mismatch",
                    "raw failure Workspace contradicts the safe Snapshot",
                )
    if snapshot_role == "workspace_capture_failure_fact":
        observation = workspace.get("observation")
        counts = record.get("observed_counts")
        digests = record.get("observed_digests")
        if (
            workspace.get("process_fact_digest")
            != process.get("leaf_digest")
            or workspace.get("failure_reason_code")
            != record.get("failure_reason_code")
            or not isinstance(observation, Mapping)
            or not isinstance(counts, Mapping)
            or not isinstance(digests, Mapping)
            or digests.get("workspace_observation_sha256")
            != observation.get("workspace_observation_sha256")
            or counts.get("workspace_entries")
            != observation.get("entry_count")
            or counts.get("workspace_regular_content_bytes")
            != observation.get("regular_content_byte_count")
            or counts.get("maximum_path_bytes")
            != observation.get("maximum_path_bytes")
            or counts.get("maximum_depth")
            != observation.get("maximum_depth")
            or record.get("first_offending_path_sha256")
            != observation.get("first_offending_path_sha256")
            or record.get("first_offending_object_kind")
            != observation.get("first_offending_object_kind")
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "raw Case failure does not join its Workspace observation",
            )
    elif record["capture_disposition"] == "complete":
        expected_summary = _raw_workspace_snapshot_summary(record)
        if not isinstance(snapshot_summary, Mapping) or any(
            snapshot_summary.get(
                "tree_digest" if field == "strict_tree_digest" else field
            )
            != expected
            for field, expected in expected_summary.items()
        ):
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "complete raw Workspace contradicts its safe Snapshot",
            )


def _require_semantic_value_cap(
    handle: formal_io.FormalRootHandle,
    artifact_role: str,
    value: object,
) -> None:
    role = _semantic_value_role(artifact_role, value)
    size = len(canonical_bytes(value))
    generation = (
        handle._manifest.generation
        if handle._manifest is not None
        else G9
    )
    limit_value = _artifact_value_limits_for_generation(generation)
    caps = limit_value["max_value_bytes_by_role"]
    if not isinstance(caps, Mapping) or role not in caps:
        raise records._formal_error(
            "artifact_value_role_invalid",
            f"artifact_value_role_invalid:{role}",
        )
    if size > caps[role]:
        raise records._formal_error(
            "artifact_value_overflow",
            f"artifact_value_overflow:{role}:{size}",
        )


@dataclass
class _ClosureAnalysis:
    entries: dict[str, records.PublishedFormalEntry]
    completed_run_indices: dict[str, records.PublishedFormalEntry]
    poisoned_runs: dict[str, tuple[records.PublishedFormalEntry, ...]]
    orphaned_entries: tuple[records.PublishedFormalEntry, ...]
    crosswalk_values: dict[str, tuple[str, Mapping[str, object]]]
    reservations: dict[str, records.RunReservation]
    artifact_fact_roles: dict[str, dict[str, str]]


def _verify_suite_locked(handle: formal_io.FormalRootHandle) -> None:
    if handle._manifest is None or handle._suite_entry is None:
        raise records._formal_error(
            "suite_not_published",
            "Suite Manifest must be published first",
        )
    try:
        stable = formal_io._verify_published_entry(
            handle,
            handle._suite_entry,
        )
    except FormalGenerationError:
        handle._invalid = True
        raise
    value = records._decode_canonical_object(
        stable.encoded,
        handle._suite_entry.name,
    )
    try:
        manifest = SuiteManifest.from_json(value)
    except FormalGenerationError as error:
        raise records._formal_error(
            "invalid_suite_manifest",
            "published Suite Manifest is invalid",
        ) from error
    if (
        manifest.to_json() != handle._manifest.to_json()
        or manifest.digest != handle._manifest.digest
    ):
        raise records._formal_error(
            "suite_manifest_drift",
            "published Suite Manifest drifted",
        )


def publish_suite_manifest(
    handle: formal_io.FormalRootHandle,
    manifest: SuiteManifest,
) -> records.PublishedFormalEntry:
    if not isinstance(manifest, SuiteManifest):
        raise records._formal_error(
            "invalid_suite_manifest",
            "manifest must be a SuiteManifest",
        )
    with formal_io._exclusive_handle(handle):
        formal_io._require_unsealed(handle)
        if handle._manifest is None:
            usage = formal_io._root_usage(handle)
            if usage.entry_count != 1:
                raise records._formal_error(
                    "suite_not_first",
                    "Suite Manifest must be the first business entry",
                )
        elif handle._manifest.digest != manifest.digest:
            raise records._formal_error(
                "suite_already_published",
                "a different Suite Manifest is already published",
            )
        intent = records._PublicationIntent(
            role="suite_manifest",
            generation=manifest.generation,
            value=manifest.to_json(),
        )
        entry = formal_io._publish_direct_final_locked(handle, intent)
        handle._manifest = manifest
        handle._suite_entry = entry
        return entry


def reserve_run(
    handle: formal_io.FormalRootHandle,
    generation: str,
    run_id: str,
    reservation: records.RunReservation,
) -> formal_io.RunLease:
    selected_generation = records._require_generation(generation)
    selected_run = records._require_identifier(run_id, "run_id")
    if not isinstance(reservation, records.RunReservation):
        raise records._formal_error(
            "invalid_run_reservation",
            "reservation must be a RunReservation",
        )
    with formal_io._exclusive_handle(handle):
        formal_io._require_unsealed(handle)
        _verify_suite_locked(handle)
        manifest = handle._manifest
        assert manifest is not None
        if selected_generation != manifest.generation:
            raise records._formal_error(
                "generation_mismatch",
                "reservation generation does not match Suite",
            )
        run_key = records._identifier_key(selected_run)
        existing = formal_io._run_prefix_names(handle, run_key)
        reservation_filename = records._reservation_name(selected_run)
        if reservation_filename in existing:
            raise records._formal_error(
                "formal_name_exists",
                "Run reservation final name already exists",
            )
        if existing:
            raise records._formal_error(
                "run_poisoned",
                "Run prefix already contains partial state",
            )
        intent = records._PublicationIntent(
            role="run_reservation",
            generation=selected_generation,
            run_id=selected_run,
            value=records._reservation_payload(
                manifest,
                selected_generation,
                selected_run,
                reservation,
            ),
        )
        entry = formal_io._publish_direct_final_locked(handle, intent)
        lease = formal_io._issue_run_lease(
            handle,
            selected_generation,
            selected_run,
            reservation,
            entry,
        )
        handle._active_leases[run_key] = lease
        return lease


def publish_run_artifact(
    handle: formal_io.FormalRootHandle,
    lease: formal_io.RunLease,
    artifact_id: str,
    artifact_role: Literal["run_artifact", "crosswalk_decision"],
    value: object,
) -> records.PublishedFormalEntry:
    selected_artifact = records._require_identifier(
        artifact_id,
        "artifact_id",
    )
    if artifact_role not in records._ARTIFACT_ROLES:
        raise records._formal_error(
            "invalid_artifact_role",
            "artifact_role must be run_artifact or crosswalk_decision",
        )
    with formal_io._exclusive_handle(handle):
        selected_value = value
        if artifact_role == "crosswalk_decision":
            selected_value = records._snapshot_crosswalk_decision(value)
        _require_semantic_value_cap(handle, artifact_role, selected_value)
        formal_io._require_unsealed(handle)
        _verify_suite_locked(handle)
        selected_lease = formal_io._require_active_lease(handle, lease)
        manifest = handle._manifest
        assert manifest is not None
        artifact_key = records._identifier_key(selected_artifact)
        if artifact_key in selected_lease._artifact_entries:
            raise records._formal_error(
                "formal_name_exists",
                "Artifact final name already exists",
            )
        expected_names = {
            selected_lease._reservation_entry.name,
            *(
                entry.name
                for entry in selected_lease._artifact_entries.values()
            ),
        }
        if (
            formal_io._run_prefix_names(handle, selected_lease._run_key)
            != expected_names
        ):
            raise records._formal_error(
                "run_poisoned",
                "Run prefix contains state outside the active ledger",
            )
        intent = records._PublicationIntent(
            role=artifact_role,
            generation=selected_lease._generation,
            run_id=selected_lease._run_id,
            artifact_id=selected_artifact,
            value=records._artifact_payload(
                manifest,
                selected_lease._generation,
                selected_lease._run_id,
                selected_artifact,
                artifact_role,
                selected_value,
            ),
        )
        entry = formal_io._publish_direct_final_locked(handle, intent)
        selected_lease._artifact_entries[artifact_key] = entry
        selected_lease._artifact_values[artifact_key] = selected_value
        return entry


def publish_run_artifact_pair(
    handle: formal_io.FormalRootHandle,
    lease: formal_io.RunLease,
    artifacts: Sequence[
        tuple[
            str,
            Literal["run_artifact", "crosswalk_decision"],
            object,
        ]
    ],
) -> tuple[records.PublishedFormalEntry, records.PublishedFormalEntry]:
    """Preflight and publish exactly two leaves under one Run lock.

    All semantic, name and ledger conflicts are rejected before either
    direct-final name is created. An I/O failure still invalidates the whole
    Formal Root, so a partial pair can never be accepted or retried.
    """

    if len(artifacts) != 2:
        raise records._formal_error(
            "invalid_artifact_pair",
            "artifact pair must contain exactly two leaves",
        )
    normalized: list[
        tuple[
            str,
            Literal["run_artifact", "crosswalk_decision"],
            object,
        ]
    ] = []
    artifact_keys: set[str] = set()
    for artifact_id, artifact_role, value in artifacts:
        selected_artifact = records._require_identifier(
            artifact_id,
            "artifact_id",
        )
        if artifact_role not in records._ARTIFACT_ROLES:
            raise records._formal_error(
                "invalid_artifact_role",
                "artifact_role must be run_artifact or crosswalk_decision",
            )
        selected_value = (
            records._snapshot_crosswalk_decision(value)
            if artifact_role == "crosswalk_decision"
            else value
        )
        _require_semantic_value_cap(handle, artifact_role, selected_value)
        artifact_key = records._identifier_key(selected_artifact)
        if artifact_key in artifact_keys:
            raise records._formal_error(
                "formal_name_exists",
                "artifact pair contains a duplicate final name",
            )
        artifact_keys.add(artifact_key)
        normalized.append(
            (selected_artifact, artifact_role, selected_value)
        )

    with formal_io._exclusive_handle(handle):
        formal_io._require_unsealed(handle)
        _verify_suite_locked(handle)
        selected_lease = formal_io._require_active_lease(handle, lease)
        if artifact_keys & set(selected_lease._artifact_entries):
            raise records._formal_error(
                "formal_name_exists",
                "Artifact final name already exists",
            )
        expected_names = {
            selected_lease._reservation_entry.name,
            *(
                entry.name
                for entry in selected_lease._artifact_entries.values()
            ),
        }
        if (
            formal_io._run_prefix_names(handle, selected_lease._run_key)
            != expected_names
        ):
            raise records._formal_error(
                "run_poisoned",
                "Run prefix contains state outside the active ledger",
            )
        manifest = handle._manifest
        assert manifest is not None
        intents = [
            (
                records._identifier_key(artifact_id),
                value,
                records._PublicationIntent(
                    role=artifact_role,
                    generation=selected_lease._generation,
                    run_id=selected_lease._run_id,
                    artifact_id=artifact_id,
                    value=records._artifact_payload(
                        manifest,
                        selected_lease._generation,
                        selected_lease._run_id,
                        artifact_id,
                        artifact_role,
                        value,
                    ),
                ),
            )
            for artifact_id, artifact_role, value in normalized
        ]
        published = tuple(
            formal_io._publish_direct_final_locked(handle, intent)
            for _, _, intent in intents
        )
        for (artifact_key, value, _), entry in zip(
            intents,
            published,
            strict=True,
        ):
            selected_lease._artifact_entries[artifact_key] = entry
            selected_lease._artifact_values[artifact_key] = value
        return published  # type: ignore[return-value]


def seal_run(
    handle: formal_io.FormalRootHandle,
    lease: formal_io.RunLease,
    validity: records.RunValidity,
    completion_reason: str,
) -> records.PublishedFormalEntry:
    if not isinstance(validity, records.RunValidity):
        raise records._formal_error(
            "invalid_run_validity",
            "validity must be RunValidity",
        )
    if (
        not isinstance(completion_reason, str)
        or records._COMPLETION_REASON_PATTERN.fullmatch(completion_reason)
        is None
    ):
        raise records._formal_error(
            "invalid_completion_reason",
            "completion_reason is not normalized",
        )
    with formal_io._exclusive_handle(handle):
        formal_io._require_unsealed(handle)
        _verify_suite_locked(handle)
        selected_lease = formal_io._require_active_lease(handle, lease)
        expected_names = {
            selected_lease._reservation_entry.name,
            *(
                entry.name
                for entry in selected_lease._artifact_entries.values()
            ),
        }
        if (
            formal_io._run_prefix_names(handle, selected_lease._run_key)
            != expected_names
        ):
            raise records._formal_error(
                "run_artifact_set_mismatch",
                "Run root names do not match the active publication ledger",
            )
        formal_io._verify_published_entry(
            handle,
            selected_lease._reservation_entry,
        )
        for entry in selected_lease._artifact_entries.values():
            formal_io._verify_published_entry(handle, entry)
        manifest = handle._manifest
        assert manifest is not None
        intent = records._PublicationIntent(
            role="run_index",
            generation=selected_lease._generation,
            run_id=selected_lease._run_id,
            value=records._run_index_payload(
                manifest,
                selected_lease._generation,
                selected_lease._run_id,
                selected_lease._reservation_entry,
                selected_lease._artifact_entries,
                validity,
                completion_reason,
            ),
        )
        entry = formal_io._publish_direct_final_locked(handle, intent)
        selected_lease._revoked = True
        del handle._active_leases[selected_lease._run_key]
        return entry


def _analyze_closure_locked(
    handle: formal_io.FormalRootHandle,
    *,
    classify_contract_facts: bool = False,
) -> _ClosureAnalysis:
    _verify_suite_locked(handle)
    manifest = handle._manifest
    suite_entry = handle._suite_entry
    assert manifest is not None and suite_entry is not None
    generation_name = records._generation_index_name(manifest.generation)
    expected_suite_name = records._suite_name(manifest.generation)
    entries: dict[str, records.PublishedFormalEntry] = {
        suite_entry.name: suite_entry
    }
    run_groups: dict[str, list[str]] = {}
    stable_entries: dict[str, formal_io._StableEntry] = {}
    try:
        usage = formal_io._root_usage(handle)
        formal_io._enforce_root_limits(handle, usage)
        names = formal_io._list_root_names(handle)
        names.discard(records._LOCK_NAME)
        names.discard(generation_name)
        if expected_suite_name not in names:
            raise records._formal_error(
                "invalid_suite_manifest",
                "Suite Manifest is absent from Closure",
            )
        for name in sorted(names):
            role = records._role_for_name(name)
            if role == "suite_manifest":
                if name != expected_suite_name:
                    raise records._formal_error(
                        "unknown_formal_name",
                        "Closure contains another Suite name",
                    )
                continue
            if role == "generation_index":
                raise records._formal_error(
                    "generation_index_self_reference",
                    "generation index cannot enter Closure",
                )
            match = (
                records._RESERVATION_NAME_PATTERN.fullmatch(name)
                or records._ARTIFACT_NAME_PATTERN.fullmatch(name)
                or records._RUN_INDEX_NAME_PATTERN.fullmatch(name)
            )
            if match is None:
                raise records._formal_error(
                    "unknown_formal_name",
                    f"unknown Closure name: {name}",
                )
            run_groups.setdefault(match.group(1), []).append(name)
            stable_entries[name] = formal_io._read_stable_entry(
                handle,
                name,
                role,
            )
    except FormalGenerationError:
        handle._invalid = True
        raise
    completed: dict[str, records.PublishedFormalEntry] = {}
    poisoned: dict[
        str,
        tuple[records.PublishedFormalEntry, ...],
    ] = {}
    orphaned: list[records.PublishedFormalEntry] = []
    crosswalk_values: dict[
        str,
        tuple[str, Mapping[str, object]],
    ] = {}
    reservations: dict[str, records.RunReservation] = {}
    artifact_fact_roles: dict[str, dict[str, str]] = {}

    for run_key, group_names in sorted(run_groups.items()):
        group_entries: dict[str, records.PublishedFormalEntry] = {}
        reservation_result: tuple[
            str,
            records.RunReservation,
        ] | None = None
        artifact_results: dict[
            str,
            tuple[records.PublishedFormalEntry, str, object],
        ] = {}
        run_index_result: tuple[
            records.PublishedFormalEntry,
            str,
            dict[str, object],
            tuple[dict[str, object], ...],
        ] | None = None
        run_fact_roles: dict[str, str] = {}
        artifact_values_by_id: dict[str, object] = {}
        parse_failed = False

        for name in sorted(group_names):
            role = records._role_for_name(name)
            stable = stable_entries[name]
            entry = stable.published
            try:
                value = records._decode_canonical_object(
                    stable.encoded,
                    name,
                )
                if role == "run_reservation":
                    reservation_result = records._parse_reservation_payload(
                        value,
                        manifest,
                        run_key,
                    )
                elif role == "run_artifact":
                    match = records._ARTIFACT_NAME_PATTERN.fullmatch(name)
                    assert match is not None
                    run_id, artifact_role, artifact_value = (
                        records._parse_artifact_payload(
                            value,
                            manifest,
                            run_key,
                            match.group(2),
                        )
                    )
                    artifact_id = value["artifact_id"]
                    assert isinstance(artifact_id, str)
                    artifact_values_by_id[artifact_id] = artifact_value
                    if classify_contract_facts:
                        run_fact_roles[artifact_id] = _contract_fact_role(
                            artifact_id,
                            artifact_role,
                            artifact_value,
                            run_id=run_id,
                            generation=manifest.generation,
                            suite_manifest_digest=manifest.digest,
                        )
                    entry = records.PublishedFormalEntry(
                        name=entry.name,
                        digest=entry.digest,
                        size=entry.size,
                        role=artifact_role,
                        device=entry.device,
                        inode=entry.inode,
                    )
                    artifact_results[name] = (
                        entry,
                        run_id,
                        artifact_value,
                    )
                    if artifact_role == "crosswalk_decision":
                        assert isinstance(artifact_value, Mapping)
                        crosswalk_values[name] = (
                            run_id,
                            artifact_value,
                        )
                else:
                    run_id, reservation_ref, artifact_refs = (
                        records._parse_run_index_payload(
                            value,
                            manifest,
                            run_key,
                        )
                    )
                    run_index_result = (
                        entry,
                        run_id,
                        reservation_ref,
                        artifact_refs,
                    )
                group_entries[name] = entry
            except FormalGenerationError:
                group_entries[name] = stable.published
                parse_failed = True

        entries.update(group_entries)
        run_id = (
            reservation_result[0]
            if reservation_result is not None
            else None
        )
        if run_id is not None and reservation_result is not None:
            reservations[run_id] = reservation_result[1]
            artifact_fact_roles[run_id] = dict(run_fact_roles)
            if classify_contract_facts:
                _validate_raw_case_fact_joins(
                    artifact_values_by_id,
                    run_fact_roles,
                    run_id=run_id,
                    reservation=reservation_result[1],
                )
        valid_completed = (
            not parse_failed
            and run_id is not None
            and run_index_result is not None
            and all(
                artifact_run_id == run_id
                for _, artifact_run_id, _ in artifact_results.values()
            )
        )
        if valid_completed:
            assert run_id is not None and run_index_result is not None
            (
                index_entry,
                index_run_id,
                reservation_ref,
                artifact_refs,
            ) = run_index_result
            reservation_entry = group_entries.get(
                records._reservation_name(run_id)
            )
            artifact_entries = {
                name: item[0]
                for name, item in artifact_results.items()
            }
            expected_group_names = {
                records._reservation_name(run_id),
                records._run_index_name(run_id),
                *artifact_entries,
            }
            valid_completed = (
                index_run_id == run_id
                and reservation_entry is not None
                and records._reference_matches(
                    reservation_ref,
                    reservation_entry,
                )
                and {
                    item["name"]: item
                    for item in artifact_refs
                }
                == {
                    name: records._entry_reference(entry)
                    for name, entry in artifact_entries.items()
                }
                and set(group_names) == expected_group_names
            )
            if valid_completed:
                completed[run_id] = index_entry
        if not valid_completed:
            ordered_entries = tuple(
                group_entries[name]
                for name in sorted(group_entries)
            )
            if run_id is None:
                orphaned.extend(ordered_entries)
            else:
                poisoned[run_id] = ordered_entries

    return _ClosureAnalysis(
        entries=entries,
        completed_run_indices=completed,
        poisoned_runs=poisoned,
        orphaned_entries=tuple(
            sorted(orphaned, key=lambda item: item.name)
        ),
        crosswalk_values=crosswalk_values,
        reservations=reservations,
        artifact_fact_roles=artifact_fact_roles,
    )


def _validate_replacement_graph(
    replacements: tuple[tuple[str, str], ...],
) -> None:
    sources = tuple(source for source, _ in replacements)
    if len(sources) != len(set(sources)):
        raise records._formal_error(
            "invalid_closure_plan",
            "replacement graph contains duplicate source edges",
        )
    edges = dict(replacements)
    for start in edges:
        seen: set[str] = set()
        current = start
        while current in edges:
            if current in seen:
                raise records._formal_error(
                    "invalid_closure_plan",
                    "replacement graph contains a cycle",
                )
            seen.add(current)
            current = edges[current]


def _validate_closure_plan(
    handle: formal_io.FormalRootHandle,
    plan: records.GenerationClosurePlan,
    analysis: _ClosureAnalysis,
) -> None:
    completed_ids = set(analysis.completed_run_indices)
    included = set(plan.included_run_ids)
    excluded = set(plan.excluded_run_ids)
    if included | excluded != completed_ids:
        raise records._formal_error(
            "invalid_closure_plan",
            "included/excluded Run IDs must exactly cover completed Runs",
        )
    if (included | excluded) & set(analysis.poisoned_runs):
        raise records._formal_error(
            "invalid_closure_plan",
            "poisoned Runs cannot be completed or excluded",
        )
    actual_entries = analysis.entries
    declared_crosswalk_names: set[str] = set()
    decisions_by_run: dict[str, Mapping[str, object]] = {}
    for declared in plan.crosswalk_decision_entries:
        actual = actual_entries.get(declared.name)
        if (
            actual is None
            or actual.role != "crosswalk_decision"
            or actual != declared
            or declared.name in declared_crosswalk_names
        ):
            raise records._formal_error(
                "invalid_closure_plan",
                "Crosswalk decision entry no longer matches root state",
            )
        declared_crosswalk_names.add(declared.name)
        binding = analysis.crosswalk_values.get(declared.name)
        if binding is None:
            raise records._formal_error(
                "invalid_closure_plan",
                "Crosswalk decision payload is unavailable",
            )
        run_id, decision = binding
        if run_id in decisions_by_run:
            raise records._formal_error(
                "invalid_closure_plan",
                "one Run cannot contribute multiple Crosswalk decisions",
            )
        decisions_by_run[run_id] = decision
    if not excluded <= set(decisions_by_run):
        raise records._formal_error(
            "invalid_closure_plan",
            "excluded Runs lack Crosswalk binding",
        )
    if any(
        decisions_by_run[run_id]["outcome_inclusion"] != "excluded"
        for run_id in excluded
    ):
        raise records._formal_error(
            "invalid_closure_plan",
            "excluded Run has a non-excluded Crosswalk decision",
        )
    existing = completed_ids | set(analysis.poisoned_runs)
    for source, target in plan.replacements:
        if (
            source in included
            or source not in existing
            or target not in existing
            or source not in decisions_by_run
            or target not in decisions_by_run
            or decisions_by_run[source]["replacement_allowed"] is not True
        ):
            raise records._formal_error(
                "invalid_closure_plan",
                "replacement lacks valid existing Run/Crosswalk bindings",
            )
    _validate_replacement_graph(plan.replacements)


def seal_generation_index(
    handle: formal_io.FormalRootHandle,
    closure_plan: records.GenerationClosurePlan,
    *,
    authority_source: AuthoritySource | None = None,
) -> records.PublishedFormalEntry:
    if not isinstance(closure_plan, records.GenerationClosurePlan):
        raise records._formal_error(
            "invalid_closure_plan",
            "closure_plan must be a GenerationClosurePlan",
        )
    with formal_io._exclusive_handle(handle):
        formal_io._require_unsealed(handle)
        _verify_suite_locked(handle)
        manifest = handle._manifest
        assert manifest is not None
        if authority_source is None and manifest.generation != G9:
            raise records._formal_error(
                "run_artifact_contract_mismatch",
                "non-g9 Formal seal requires an exact AuthoritySource",
            )
        analysis = _analyze_closure_locked(
            handle,
            classify_contract_facts=authority_source is not None,
        )
        _validate_closure_plan(handle, closure_plan, analysis)
        if authority_source is not None:
            if (
                not isinstance(authority_source, AuthoritySource)
                or authority_source.expected_generation
                != manifest.generation
            ):
                raise records._formal_error(
                    "run_artifact_contract_mismatch",
                    "AuthoritySource generation does not bind the Formal root",
                )
            authority_source.require_current()
            exact_profile = profile_for_generation(manifest.generation)
            actual_entry_ids = {
                records._LOCK_NAME,
                records._generation_index_name(manifest.generation),
                *analysis.entries,
            }
            included = set(closure_plan.included_run_ids)
            excluded = set(closure_plan.excluded_run_ids)
            held_runs = {
                run_id: {
                    "task_id": reservation.task_id,
                    "attempt": reservation.attempt,
                    "closure_disposition": (
                        "included" if run_id in included else "excluded"
                    ),
                    "artifact_fact_roles": dict(
                        analysis.artifact_fact_roles.get(run_id, {})
                    ),
                }
                for run_id, reservation in analysis.reservations.items()
                if run_id in included or run_id in excluded
            }
            try:
                outcomes = (
                    run_artifact_contract_v2
                    .observed_outcomes_from_held_root(
                        exact_profile.run_artifact_contract,
                        actual_entry_ids=actual_entry_ids,
                        held_runs=held_runs,
                        replacement_relations=closure_plan.replacements,
                    )
                )
            except (
                run_artifact_contract_v2.RunArtifactContractError
            ) as error:
                raise records._formal_error(
                    "run_artifact_contract_mismatch",
                    f"held Formal root violates its RunArtifactContract: {error}",
                ) from error
            authority_source.require_current()
        intent = records._PublicationIntent(
            role="generation_index",
            generation=manifest.generation,
            value=records._generation_index_payload(
                manifest,
                closure_plan,
                analysis.entries,
                analysis.completed_run_indices,
                analysis.poisoned_runs,
                analysis.orphaned_entries,
            ),
        )
        entry = formal_io._publish_direct_final_locked(handle, intent)
        handle._generation_sealed = True
        for lease in handle._active_leases.values():
            lease._revoked = True
        handle._active_leases.clear()
        return entry


def _validate_generation_index_payload(
    handle: formal_io.FormalRootHandle,
    value: object,
    analysis: _ClosureAnalysis,
) -> None:
    manifest = handle._manifest
    assert manifest is not None
    if not isinstance(value, Mapping):
        raise records._formal_error(
            "invalid_generation_index",
            "generation index must be an object",
        )
    records._require_exact_keys(
        value,
        records._GENERATION_INDEX_FIELDS,
        "generation index",
    )
    if (
        value["record_type"] != "generation_index"
        or value["generation"] != manifest.generation
        or value["generation_key"]
        != records._identifier_key(manifest.generation)
        or value["suite_manifest_digest"] != manifest.digest
        or value["formal_namespace_limits"]
        != manifest.formal_namespace_limits.to_json()
    ):
        raise records._formal_error(
            "invalid_generation_index",
            "generation index Suite binding mismatch",
        )
    included = records._sorted_unique_identifiers(
        value["included_run_ids"],
        "included_run_ids",
    )
    excluded = records._sorted_unique_identifiers(
        value["excluded_run_ids"],
        "excluded_run_ids",
    )
    if set(included) & set(excluded):
        raise records._formal_error(
            "invalid_generation_index",
            "included and excluded Runs overlap",
        )
    completed_refs = records._parse_reference_list(
        value["completed_run_indices"],
        "completed_run_indices",
    )
    expected_completed = tuple(
        records._entry_reference(entry)
        for entry in sorted(
            analysis.completed_run_indices.values(),
            key=lambda item: item.name,
        )
    )
    if completed_refs != expected_completed:
        raise records._formal_error(
            "invalid_generation_index",
            "completed Run index relation mismatch",
        )
    if set(included) | set(excluded) != set(
        analysis.completed_run_indices
    ):
        raise records._formal_error(
            "invalid_generation_index",
            "Run coverage relation mismatch",
        )

    poisoned_value = value["poisoned_runs"]
    if not isinstance(poisoned_value, list):
        raise records._formal_error(
            "invalid_generation_index",
            "poisoned_runs must be a list",
        )
    expected_poisoned = [
        {
            "run_id": run_id,
            "run_key": records._identifier_key(run_id),
            "entries": [
                records._entry_reference(entry)
                for entry in analysis.poisoned_runs[run_id]
            ],
        }
        for run_id in sorted(analysis.poisoned_runs)
    ]
    for item in poisoned_value:
        if not isinstance(item, Mapping):
            raise records._formal_error(
                "invalid_generation_index",
                "poisoned Run must be an object",
            )
        records._require_exact_keys(
            item,
            records._POISONED_RUN_FIELDS,
            "poisoned Run",
        )
    if poisoned_value != expected_poisoned:
        raise records._formal_error(
            "invalid_generation_index",
            "poisoned Run relation mismatch",
        )
    orphaned_refs = records._parse_reference_list(
        value["orphaned_poisoned_entries"],
        "orphaned_poisoned_entries",
    )
    expected_orphaned = tuple(
        records._entry_reference(entry)
        for entry in analysis.orphaned_entries
    )
    if orphaned_refs != expected_orphaned:
        raise records._formal_error(
            "invalid_generation_index",
            "orphaned poisoned relation mismatch",
        )
    crosswalk_refs = records._parse_reference_list(
        value["crosswalk_decision_entries"],
        "crosswalk_decision_entries",
    )
    if any(item["role"] != "crosswalk_decision" for item in crosswalk_refs):
        raise records._formal_error(
            "invalid_generation_index",
            "Crosswalk relation has a non-Crosswalk role",
        )
    crosswalk_entries: list[records.PublishedFormalEntry] = []
    for reference in crosswalk_refs:
        actual = analysis.entries.get(reference["name"])  # type: ignore[arg-type]
        if (
            actual is None
            or actual.role != "crosswalk_decision"
            or not records._reference_matches(reference, actual)
        ):
            raise records._formal_error(
                "invalid_generation_index",
                "Crosswalk relation does not match Closure state",
            )
        crosswalk_entries.append(actual)

    replacements_value = value["replacements"]
    if not isinstance(replacements_value, list):
        raise records._formal_error(
            "invalid_generation_index",
            "replacements must be a list",
        )
    replacements: list[tuple[str, str]] = []
    for item in replacements_value:
        if not isinstance(item, Mapping):
            raise records._formal_error(
                "invalid_generation_index",
                "replacement must be an object",
            )
        records._require_exact_keys(
            item,
            records._REPLACEMENT_FIELDS,
            "replacement",
        )
        replacements.append(
            (
                records._require_identifier(
                    item["source_run_id"],
                    "replacement source",
                ),
                records._require_identifier(
                    item["replacement_run_id"],
                    "replacement target",
                ),
            )
        )
    if tuple(replacements) != tuple(sorted(set(replacements))):
        raise records._formal_error(
            "invalid_generation_index",
            "replacement relation is not sorted and unique",
        )
    _validate_replacement_graph(tuple(replacements))
    recovered_plan = records.GenerationClosurePlan(
        included_run_ids=included,
        excluded_run_ids=excluded,
        crosswalk_decision_entries=tuple(crosswalk_entries),
        replacements=tuple(replacements),
    )
    _validate_closure_plan(handle, recovered_plan, analysis)

    closure_refs = records._parse_reference_list(
        value["closure_entries"],
        "closure_entries",
    )
    closure_names_value = value["closure_names"]
    if not isinstance(closure_names_value, list) or any(
        not isinstance(name, str)
        for name in closure_names_value
    ):
        raise records._formal_error(
            "invalid_generation_index",
            "closure_names must be a string list",
        )
    closure_names = tuple(closure_names_value)
    generation_name = records._generation_index_name(manifest.generation)
    if (
        closure_names != tuple(sorted(set(closure_names)))
        or records._LOCK_NAME in closure_names
        or generation_name in closure_names
        or closure_names
        != tuple(item["name"] for item in closure_refs)
    ):
        raise records._formal_error(
            "invalid_generation_index",
            "Closure names are missing, extra, or self-referential",
        )
    expected_closure = tuple(
        records._entry_reference(entry)
        for entry in sorted(
            analysis.entries.values(),
            key=lambda item: item.name,
        )
    )
    if closure_refs != expected_closure:
        raise records._formal_error(
            "invalid_generation_index",
            "Closure entry relation mismatch",
        )
    actual_names = formal_io._list_root_names(handle)
    if actual_names != {
        records._LOCK_NAME,
        generation_name,
        *closure_names,
    }:
        raise records._formal_error(
            "invalid_generation_index",
            "actual root names do not equal frozen Closure",
        )


def _recover_state_locked(
    handle: formal_io.FormalRootHandle,
    expected_generation: str,
    expected_suite_digest: str,
) -> None:
    usage = formal_io._root_usage(handle)
    # The Manifest is loaded below, so the handle cannot yet select the
    # generation-specific namespace profile.  Apply the expected generation
    # explicitly during this pre-load check; otherwise a valid g10 root is
    # incorrectly checked against the g9 1024-entry limit.
    formal_io._enforce_root_limits(
        handle,
        usage,
        prospective_generation=expected_generation,
    )
    names = formal_io._list_root_names(handle)
    suite_filename = records._suite_name(expected_generation)
    generation_filename = records._generation_index_name(
        expected_generation
    )
    foreign_suites = {
        name
        for name in names
        if records._SUITE_NAME_PATTERN.fullmatch(name)
        and name != suite_filename
    }
    foreign_generation_indices = {
        name
        for name in names
        if records._GENERATION_INDEX_NAME_PATTERN.fullmatch(name)
        and name != generation_filename
    }
    if foreign_suites or foreign_generation_indices:
        raise records._formal_error(
            "unknown_formal_name",
            "campaign contains a foreign Suite or generation index name",
        )
    if suite_filename not in names:
        raise records._formal_error(
            "invalid_suite_manifest",
            "expected Suite Manifest is missing",
        )
    suite_stable = formal_io._read_stable_entry(
        handle,
        suite_filename,
        "suite_manifest",
    )
    suite_value = records._decode_canonical_object(
        suite_stable.encoded,
        suite_filename,
    )
    try:
        manifest = SuiteManifest.from_json(suite_value)
    except FormalGenerationError as error:
        raise records._formal_error(
            "invalid_suite_manifest",
            "published Suite Manifest is partial or invalid",
        ) from error
    if (
        manifest.generation != expected_generation
        or manifest.digest != expected_suite_digest
    ):
        raise records._formal_error(
            "suite_manifest_mismatch",
            "recovered Suite does not match expected generation/digest",
        )
    handle._manifest = manifest
    handle._suite_entry = suite_stable.published
    if generation_filename in names:
        generation_stable = formal_io._read_stable_entry(
            handle,
            generation_filename,
            "generation_index",
        )
        generation_value = records._decode_canonical_object(
            generation_stable.encoded,
            generation_filename,
        )
        analysis = _analyze_closure_locked(handle)
        _validate_generation_index_payload(
            handle,
            generation_value,
            analysis,
        )
        handle._generation_sealed = True


def recover_formal_root(
    report_path: Path,
    expected_generation: str,
    expected_suite_digest: str,
) -> formal_io.FormalRootHandle:
    """Open a campaign, verify its Suite/Closure and start with no RunLease."""

    if not isinstance(report_path, Path):
        raise records._formal_error(
            "invalid_formal_root",
            "report_path must be a Path",
        )
    selected_generation = records._require_generation(expected_generation)
    selected_digest = records._require_digest(
        expected_suite_digest,
        "expected_suite_digest",
    )
    handle: formal_io.FormalRootHandle | None = None
    try:
        handle = formal_io._open_recovery_handle(report_path)
        with formal_io._exclusive_handle(handle):
            _recover_state_locked(
                handle,
                selected_generation,
                selected_digest,
            )
        return handle
    except Exception:
        if handle is not None:
            handle.close()
        raise
