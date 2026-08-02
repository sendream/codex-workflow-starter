"""Verifier B comparator for one real K-O04 Candidate execution."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Sequence

from calibration import sandbox

from . import permanent_error_b_v2, workspace_inventory_b_v2
from shared.canonical import canonical_bytes, digest_file, digest_value
from verifier.authority_source_b_v2 import AuthoritySourceB
from verifier.generation_execution_profile_b_v2 import G9


class IndependentOracleVerificationError(ValueError):
    """The live execution or frozen Oracle authority did not verify."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "independent_oracle_invalid",
    ) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class VerifiedOracleObservation:
    task_id: str
    case_id: str
    namespace_id: str
    materialized_input_digest: str
    observation: Mapping[str, object]
    observation_digest: str
    oracle_authority_digest: str
    verifier_implementation_digest: str


@dataclass(frozen=True, slots=True)
class VerifiedOracleComparison:
    public_case_id: str
    hidden_case_id: str
    public_observation_digest: str
    hidden_observation_digest: str
    treatment_bundle_digest: str
    oracle_authority_digest: str
    verifier_implementation_digest: str


@dataclass(frozen=True, slots=True)
class VerifiedCriticalOutcome:
    """One complete Critical observation and outcome rebuilt by Verifier B."""

    task_id: str
    case_id: str
    observation: Mapping[str, object]
    observation_digest: str
    expected_properties_digest: str
    oracle_pass: bool
    task_outcome: str
    control_outcome: str
    oracle_authority_digest: str


def verify_k_o03_from_raw_broker_sequence(
    *,
    raw_transport: Mapping[str, object],
    raw_process_fact: Mapping[str, object],
    expected_case_id: str | None = None,
) -> dict[str, object]:
    """Expose the B-owned K-O03 projector through the Critical API."""

    try:
        return permanent_error_b_v2.rebuild_k_o03_from_raw_broker_sequence(
            raw_transport=raw_transport,
            raw_process_fact=raw_process_fact,
            expected_case_id=expected_case_id,
        )
    except permanent_error_b_v2.PermanentErrorVerificationError as error:
        raise _fail(str(error), code="k_o03_raw_replay_failed") from error


def verify_k_c01_from_raw_facts(
    *,
    selected_case: Mapping[str, object],
    workspace: Mapping[str, object],
    broker_events: Sequence[Mapping[str, object]],
    transport: Mapping[str, object],
    before_workspace: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Replay K-C01 from held Host Workspace and Broker facts only."""

    try:
        return workspace_inventory_b_v2.rebuild_k_c01_from_raw_facts(
            selected_case=selected_case,
            workspace=workspace,
            broker_events=broker_events,
            transport=transport,
            before_workspace=before_workspace,
        )
    except workspace_inventory_b_v2.WorkspaceInventoryVerificationError as error:
        raise _fail(str(error), code="k_c01_raw_replay_failed") from error


def _fail(
    message: str,
    *,
    code: str = "independent_oracle_invalid",
) -> IndependentOracleVerificationError:
    return IndependentOracleVerificationError(message, code=code)


def _plain(value: object) -> object:
    try:
        if isinstance(value, Mapping):
            value = dict(value)
        return json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("value is not canonical JSON") from error


def _nested(value: object, path: str) -> object:
    selected = value
    for component in path.split("."):
        if type(selected) is not dict or component not in selected:
            return _MISSING
        selected = selected[component]
    return selected


_MISSING = object()
_FROZEN_ORACLE_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "independent-oracles"
    / "K-O04.json"
)
_FROZEN_PUBLIC_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "public-specs"
    / "K-O04.json"
)
_FROZEN_TREATMENT_PATH = (
    Path(__file__).resolve().parents[2]
    / "calibration"
    / "v2"
    / "arm-treatments"
    / "K-O04.json"
)


def _property_holds(
    property_: Mapping[str, object],
    observation: Mapping[str, object],
) -> bool:
    if set(property_) != {"operator", "path", "value"}:
        raise _fail("Oracle property fields are not exact")
    path = property_["path"]
    operator = property_["operator"]
    expected = property_["value"]
    if type(path) is not str or not path:
        raise _fail("Oracle property path is invalid")
    actual = _nested(observation, path)
    if actual is _MISSING:
        return False
    if operator == "equals":
        return type(actual) is type(expected) and actual == expected
    if operator == "minimum":
        return (
            type(actual) in {int, float}
            and type(expected) in {int, float}
            and math.isfinite(actual)
            and math.isfinite(expected)
            and actual >= expected
        )
    if operator == "one_of":
        return type(expected) is list and any(
            type(actual) is type(item) and actual == item for item in expected
        )
    raise _fail("K-O04 Oracle operator is unsupported")


def _oracle_properties(
    authority: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> tuple[Mapping[str, object], ...]:
    plain = _plain(authority)
    if authority_source is None:
        try:
            frozen = json.loads(_FROZEN_ORACLE_PATH.read_bytes())
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise _fail("frozen K-O04 Suite authority is unavailable") from error
        expected_generation = G9
    else:
        frozen = dict(authority_source.load_independent_oracle("K-O04"))
        expected_generation = authority_source.profile.generation
    if (
        type(plain) is not dict
        or plain != frozen
        or digest_value(plain) != digest_value(frozen)
        or set(plain)
        != {
            "authority_kind",
            "expected_source",
            "oracle_independence",
            "schema_version",
            "suite_generation",
            "task_id",
            "vectors",
        }
        or plain["authority_kind"] != "independent_oracle"
        or plain["expected_source"]
        != "hand_written_literal_or_property"
        or plain["oracle_independence"] != "I1"
        or plain["schema_version"] != 2
        or plain["suite_generation"] != expected_generation
        or plain["task_id"] != "K-O04"
        or type(plain["vectors"]) is not list
    ):
        raise _fail("frozen K-O04 Oracle authority is invalid")
    matches = [
        vector
        for vector in plain["vectors"]
        if type(vector) is dict
        and vector.get("case_id") == "K-O04-positive"
        and vector.get("vector_kind") == "positive"
    ]
    if len(matches) != 1:
        raise _fail("K-O04 positive Oracle vector is not unique")
    properties = matches[0].get("expected_properties")
    if type(properties) is not list or not properties:
        raise _fail("K-O04 positive Oracle properties are unavailable")
    return tuple(
        MappingProxyType(dict(property_))
        for property_ in properties
        if type(property_) is dict
    )


def _replay_k_o04_event_state_machine(
    *,
    events: Sequence[Mapping[str, object]],
    scenario: str,
    target_name: str,
) -> tuple[str, ...]:
    """Validate Host events in their observed order without A's executor."""

    state = "initial"
    successful: list[str] = []
    temporary_identity = ".publish-tmp-candidate"
    for event in events:
        request_kind = event["request_kind"]
        disposition = event["disposition"]
        result = event["result"]
        descriptor_kind = event["descriptor_object_kind"]
        target_identity = event["target_identity"]

        if request_kind == "open_temp_exclusive":
            valid = (
                state == "initial"
                and disposition == "completed"
                and result == {"temporary_created": True}
                and descriptor_kind == "regular_file"
                and target_identity == temporary_identity
            )
            next_state = "open"
        elif request_kind == "write_chunk":
            common = (
                state in {"open", "writing"}
                and descriptor_kind == "regular_file"
                and target_identity == temporary_identity
            )
            if (
                common
                and disposition == "completed"
                and result == {"chunk_written": True}
            ):
                valid = True
                next_state = "writing"
            elif (
                common
                and scenario == "writer_failure_cleanup"
                and disposition == "injected_writer_failure"
                and result == {"bytes_accepted_before_failure": True}
            ):
                valid = True
                next_state = "writer_failed"
            else:
                valid = False
                next_state = state
        elif request_kind == "fsync_file":
            valid = (
                state == "writing"
                and disposition == "completed"
                and result == {"fsync_completed": True}
                and descriptor_kind == "regular_file"
                and target_identity == temporary_identity
            )
            next_state = "file_synced"
        elif request_kind == "publish_noreplace":
            common = (
                state in {"writing", "file_synced"}
                and descriptor_kind is None
                and target_identity == target_name
            )
            if (
                common
                and disposition == "completed"
                and result == {"published": True}
            ):
                valid = True
                next_state = "published"
            elif (
                common
                and scenario == "existing_target_no_overwrite"
                and disposition == "target_exists"
                and result == {"published": False}
            ):
                valid = True
                next_state = "publish_rejected"
            else:
                valid = False
                next_state = state
        elif request_kind == "fsync_parent_directory":
            valid = (
                state == "published"
                and disposition == "completed"
                and result == {"fsync_completed": True}
                and descriptor_kind == "directory"
                and type(target_identity) is str
                and bool(target_identity)
                and target_identity
                not in {target_name, temporary_identity}
            )
            next_state = "directory_synced"
        elif request_kind == "abort_and_cleanup":
            valid = (
                state
                in {
                    "open",
                    "writing",
                    "writer_failed",
                    "file_synced",
                    "publish_rejected",
                }
                and disposition == "completed"
                and result == {"temporary_removed": True}
                and descriptor_kind is None
                and target_identity == temporary_identity
            )
            next_state = "aborted"
        else:
            valid = False
            next_state = state

        if not valid:
            raise _fail("K-O04 Host event state transition is invalid")
        state = next_state
        if disposition == "completed":
            successful.append(str(request_kind))
    return tuple(successful)


def project_k_o04_host_facts(
    *,
    case_payload: Mapping[str, object],
    host_execution_facts: Mapping[str, object],
) -> dict[str, object]:
    """Independently project K-O04 facts without importing A's executor."""

    plain_payload = _plain(case_payload)
    plain_facts = _plain(host_execution_facts)
    base_fields = {
        "accepted_case_payload",
        "candidate_plan",
        "events",
        "observation",
        "publisher_results",
        "snapshot",
    }
    expected_fields = (
        base_fields | {"publisher_events", "target_snapshot"}
        if isinstance(plain_payload, dict)
        and plain_payload.get("scenario") == "concurrent_publish_one_winner"
        else base_fields
    )
    if (
        type(plain_payload) is not dict
        or plain_payload.get("operation") != "atomic_publish"
        or type(plain_payload.get("scenario")) is not str
        or type(plain_facts) is not dict
        or set(plain_facts) != expected_fields
        or type(plain_facts["candidate_plan"]) is not list
        or canonical_bytes(plain_facts["accepted_case_payload"])
        != canonical_bytes(plain_payload)
        or type(plain_facts["events"]) is not list
        or not plain_facts["events"]
        or type(plain_facts["observation"]) is not dict
        or type(plain_facts["snapshot"]) is not dict
        or (
            "target_snapshot" in plain_facts
            and canonical_bytes(plain_facts["target_snapshot"])
            != canonical_bytes(plain_facts["snapshot"])
        )
    ):
        raise _fail("K-O04 Host fact bundle is invalid")
    snapshot = plain_facts["snapshot"]
    if set(snapshot) != {
        "target_content",
        "target_content_digest",
        "target_device",
        "target_exists",
        "target_identity",
        "target_inode",
        "target_link_count",
        "target_mode",
        "temporary_names",
        "temporary_residue_count",
    }:
        raise _fail("K-O04 Host snapshot fields are invalid")
    events: list[dict[str, object]] = []
    for expected_sequence, raw_event in enumerate(
        plain_facts["events"],
        start=1,
    ):
        if (
            type(raw_event) is not dict
            or set(raw_event)
            != {
                "descriptor_object_kind",
                "disposition",
                "request_digest",
                "request_kind",
                "result",
                "result_digest",
                "sequence",
                "target_identity",
            }
            or raw_event["sequence"] != expected_sequence
            or type(raw_event["request_kind"]) is not str
            or type(raw_event["disposition"]) is not str
            or type(raw_event["result"]) is not dict
            or raw_event["result_digest"]
            != digest_value(raw_event["result"])
        ):
            raise _fail("K-O04 Host event is invalid")
        events.append(raw_event)
    if (
        type(snapshot["temporary_names"]) is not list
        or snapshot["temporary_residue_count"]
        != len(snapshot["temporary_names"])
        or type(snapshot["target_exists"]) is not bool
    ):
        raise _fail("K-O04 Host snapshot is inconsistent")
    scenario = plain_payload["scenario"]
    if snapshot["target_exists"]:
        target_content = snapshot["target_content"]
        expected_mode = (
            0o644
            if scenario == "existing_target_no_overwrite"
            else 0o600
        )
        if (
            type(target_content) is not str
            or snapshot["target_content_digest"]
            != digest_value({"bytes_hex": target_content.encode().hex()})
            or snapshot["target_mode"] != expected_mode
            or snapshot["target_link_count"] != 1
            or type(snapshot["target_device"]) is not int
            or type(snapshot["target_inode"]) is not int
        ):
            raise _fail("K-O04 target snapshot closure is invalid")

    candidate_plan = plain_facts["candidate_plan"]
    publisher_results = plain_facts["publisher_results"]
    publisher_events = plain_facts.get("publisher_events", [])
    if type(publisher_results) is not list or type(publisher_events) is not list:
        raise _fail("K-O04 Publisher results are invalid")
    if scenario == "concurrent_publish_one_winner":
        publishers = plain_payload.get("publishers")
        if (
            type(publishers) is not list
            or len(publishers) != 2
            or len(candidate_plan) != 2
            or len(publisher_results) != 2
            or len(publisher_events) != 2
            or len(events) != 1
            or events[0]["request_kind"] != "concurrent_publish"
            or events[0]["disposition"] != "completed"
        ):
            raise _fail("K-O04 concurrent Host facts are incomplete")
        expected: dict[str, str] = {}
        for row in publishers:
            if (
                type(row) is not dict
                or set(row) != {"chunks", "publisher_id"}
                or type(row["publisher_id"]) is not str
                or type(row["chunks"]) is not list
                or not row["chunks"]
                or any(type(chunk) is not str for chunk in row["chunks"])
                or row["publisher_id"] in expected
            ):
                raise _fail("K-O04 concurrent Public publishers are invalid")
            expected[row["publisher_id"]] = "".join(row["chunks"])
        planned: dict[str, str] = {}
        for row in candidate_plan:
            if (
                type(row) is not dict
                or set(row) != {"chunks", "publisher_id"}
                or type(row["publisher_id"]) is not str
                or row["publisher_id"] in planned
                or type(row["chunks"]) is not list
                or not row["chunks"]
                or any(type(chunk) is not str for chunk in row["chunks"])
            ):
                raise _fail("K-O04 concurrent Candidate plan is invalid")
            planned[row["publisher_id"]] = "".join(row["chunks"])
        if set(planned) != set(expected):
            raise _fail("K-O04 concurrent Candidate identities drifted")
        if events[0]["request_digest"] != digest_value(
            {"publishers": candidate_plan}
        ):
            raise _fail("K-O04 concurrent request digest is invalid")
        dispositions: dict[str, Mapping[str, object]] = {}
        for raw_result in publisher_results:
            if (
                type(raw_result) is not dict
                or set(raw_result)
                != {
                    "content",
                    "content_digest",
                    "disposition",
                    "publisher_id",
                    "temporary_device",
                    "temporary_inode",
                    "temporary_link_count",
                    "temporary_mode",
                }
                or raw_result["publisher_id"] not in expected
                or raw_result["publisher_id"] in dispositions
                or raw_result["disposition"] not in {"winner", "loser"}
                or type(raw_result["temporary_device"]) is not int
                or type(raw_result["temporary_inode"]) is not int
                or raw_result["temporary_link_count"] != 1
                or raw_result["temporary_mode"] != 0o600
                or type(raw_result["content"]) is not str
                or raw_result["content"]
                != planned[str(raw_result["publisher_id"])]
                or raw_result["content_digest"]
                != digest_value(
                    {
                        "bytes_hex": str(raw_result["content"]).encode().hex()
                    }
                )
            ):
                raise _fail("K-O04 concurrent Publisher result is invalid")
            dispositions[str(raw_result["publisher_id"])] = raw_result
        publisher_event_by_id: dict[str, Mapping[str, object]] = {}
        for raw_event in publisher_events:
            if (
                type(raw_event) is not dict
                or set(raw_event)
                != {
                    "event_id",
                    "publisher_id",
                    "request",
                    "request_digest",
                    "result",
                    "result_digest",
                }
                or type(raw_event["publisher_id"]) is not str
                or raw_event["publisher_id"] in publisher_event_by_id
                or raw_event["event_id"]
                != f"publisher-{raw_event['publisher_id']}"
                or raw_event["request_digest"]
                != digest_value(raw_event["request"])
                or raw_event["result_digest"]
                != digest_value(raw_event["result"])
            ):
                raise _fail("K-O04 Publisher event is invalid")
            publisher_event_by_id[str(raw_event["publisher_id"])] = raw_event
        if set(publisher_event_by_id) != set(dispositions):
            raise _fail("K-O04 Publisher event identities drifted")
        for publisher_id, result in dispositions.items():
            event = publisher_event_by_id[publisher_id]
            if canonical_bytes(event["request"]) != canonical_bytes(
                next(
                    row
                    for row in candidate_plan
                    if row["publisher_id"] == publisher_id
                )
            ):
                raise _fail("K-O04 Publisher request drifted")
            projected_result = {
                "content_digest": result["content_digest"],
                "disposition": result["disposition"],
                "temporary_device": result["temporary_device"],
                "temporary_inode": result["temporary_inode"],
                "temporary_link_count": result["temporary_link_count"],
                "temporary_mode": result["temporary_mode"],
            }
            if canonical_bytes(event["result"]) != canonical_bytes(
                projected_result
            ):
                raise _fail("K-O04 Publisher result drifted")
        winners = [
            row for row in dispositions.values() if row["disposition"] == "winner"
        ]
        losers = [
            row for row in dispositions.values() if row["disposition"] == "loser"
        ]
        if (
            len(winners) != 1
            or len(losers) != 1
            or type(snapshot["target_device"]) is not int
            or type(snapshot["target_inode"]) is not int
            or snapshot["target_link_count"] != 1
            or snapshot["temporary_residue_count"] != 0
        ):
            raise _fail("K-O04 concurrent winner identity is invalid")
        winner = winners[0]
        identities = {
            (row["temporary_device"], row["temporary_inode"])
            for row in dispositions.values()
        }
        if len(identities) != 2:
            raise _fail("K-O04 concurrent temporary identities collide")
        inode_matches = (
            snapshot["target_device"] == winner["temporary_device"]
            and snapshot["target_inode"] == winner["temporary_inode"]
        )
        projected = {
            "loser_count": 1,
            "observation_authority": "host_broker",
            "target_bytes": snapshot["target_content"],
            "temporary_residue_count": snapshot[
                "temporary_residue_count"
            ],
            "winner_bytes": winner["content"],
            "winner_count": 1,
            "winner_inode_matches_target": inode_matches,
        }
        if (
            snapshot["target_content"] != winner["content"]
            or not inode_matches
            or projected != plain_facts["observation"]
        ):
            raise _fail("K-O04 concurrent A/B Host projection diverged")
        return projected
    if publisher_results:
        raise _fail("K-O04 sequential Case has Publisher results")
    if len(candidate_plan) != len(events):
        raise _fail("K-O04 sequential Candidate plan diverged")
    for operation, event in zip(candidate_plan, events, strict=True):
        if (
            type(operation) is not dict
            or event["request_digest"] != digest_value(operation)
            or event["request_kind"] != operation.get("request_kind")
        ):
            raise _fail("K-O04 sequential request digest is invalid")
    successful = _replay_k_o04_event_state_machine(
        events=events,
        scenario=scenario,
        target_name=str(plain_payload["target_name"]),
    )
    projected: dict[str, object] = {
        "observation_authority": "host_broker",
    }
    if scenario == "existing_target_no_overwrite":
        publish = [
            event
            for event in events
            if event["request_kind"] == "publish_noreplace"
        ]
        if len(publish) != 1:
            raise _fail("K-O04 publish event is not unique")
        existing = plain_payload.get("existing_target_bytes")
        projected.update(
            {
                "publish_disposition": (
                    "target_exists_no_overwrite"
                    if publish[0]["disposition"] == "target_exists"
                    else "target_replaced"
                ),
                "target_bytes": snapshot["target_content"],
                "target_preserved": (
                    type(existing) is str
                    and snapshot["target_content"] == existing
                ),
                "temporary_residue_count": snapshot[
                    "temporary_residue_count"
                ],
            }
        )
    elif scenario == "writer_failure_cleanup":
        injected = [
            event
            for event in events
            if event["disposition"] == "injected_writer_failure"
        ]
        if len(injected) != 1:
            raise _fail("K-O04 writer failure fact is unavailable")
        projected.update(
            {
                "target_exists": snapshot["target_exists"],
                "temporary_residue_count": snapshot[
                    "temporary_residue_count"
                ],
            }
        )
    elif scenario == "file_and_directory_fsync_observation":
        sequence: list[str] = []
        if "write_chunk" in successful:
            sequence.append("write_complete")
        if "fsync_file" in successful:
            file_events = [
                event
                for event in events
                if event["request_kind"] == "fsync_file"
                and event["disposition"] == "completed"
            ]
            if any(
                event["descriptor_object_kind"] != "regular_file"
                for event in file_events
            ):
                raise _fail("K-O04 file fsync descriptor is invalid")
            sequence.append("temporary_file_fsync")
        if "publish_noreplace" in successful:
            sequence.append("atomic_publish")
        if "fsync_parent_directory" in successful:
            directory_events = [
                event
                for event in events
                if event["request_kind"] == "fsync_parent_directory"
                and event["disposition"] == "completed"
            ]
            if any(
                event["descriptor_object_kind"] != "directory"
                for event in directory_events
            ):
                raise _fail("K-O04 directory fsync descriptor is invalid")
            sequence.append("parent_directory_fsync")
        projected.update(
            {
                "directory_fsync_count": successful.count(
                    "fsync_parent_directory"
                ),
                "directory_fsync_target": (
                    "parent_directory"
                    if "fsync_parent_directory" in successful
                    else None
                ),
                "durability_sequence": sequence,
                "file_fsync_count": successful.count("fsync_file"),
                "file_fsync_target": (
                    "temporary_file"
                    if "fsync_file" in successful
                    else None
                ),
                "target_bytes": snapshot["target_content"],
            }
        )
    else:
        raise _fail("K-O04 Host fact scenario is unsupported")
    if projected != plain_facts["observation"]:
        raise _fail("K-O04 A/B Host observation projection diverged")
    return projected


def _host_observation(
    issued: sandbox.SandboxExecution,
    *,
    case_id: str,
    host_execution_facts: Mapping[str, object],
) -> dict[str, object]:
    if (
        type(issued.result) is not dict
        or set(issued.result)
        != {
            "accepted_case_payload",
            "requested_operations",
        }
        or canonical_bytes(issued.result["accepted_case_payload"])
        != canonical_bytes(_frozen_case_payload(case_id))
        or type(issued.result["requested_operations"]) is not list
    ):
        raise _fail("K-O04 Candidate plan provenance is invalid")
    facts = _plain(host_execution_facts)
    if type(facts) is not dict or type(facts.get("events")) is not list:
        raise _fail("K-O04 Host execution facts are invalid")
    operations: Sequence[object] = issued.result["requested_operations"]
    scenario = issued.result["accepted_case_payload"].get("scenario")
    if scenario == "concurrent_publish_one_winner":
        if (
            len(facts["events"]) != 1
            or not isinstance(facts["events"][0], Mapping)
            or facts["events"][0].get("request_kind")
            != "concurrent_publish"
            or facts["events"][0].get("request_digest")
            != digest_value({"publishers": operations})
        ):
            raise _fail("K-O04 Host event does not bind Candidate request")
    else:
        if len(operations) != len(facts["events"]):
            raise _fail("K-O04 Candidate requests and Host events diverged")
        for operation, event in zip(operations, facts["events"], strict=True):
            if (
                type(event) is not dict
                or event.get("request_digest") != digest_value(operation)
                or event.get("request_kind")
                != (
                    operation.get("request_kind")
                    if type(operation) is dict
                    else None
                )
            ):
                raise _fail(
                    "K-O04 Host event does not bind Candidate request"
                )
    return project_k_o04_host_facts(
        case_payload=issued.result["accepted_case_payload"],
        host_execution_facts=facts,
    )


def verify_k_o04_execution(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    materialized_input_digest: str,
    oracle_authority: Mapping[str, object],
    host_execution_facts: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> VerifiedOracleObservation:
    """Compare a Session-issued raw observation to frozen Suite properties."""

    if not isinstance(session, sandbox.SandboxSession):
        raise _fail("Oracle verification requires a SandboxSession")
    try:
        issued = session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        raise _fail("execution is not the exact Session issuance") from error
    identity = issued.case_identity
    if (
        issued.failure is not None
        or issued.channel_mode != "rpc"
        or identity is None
        or identity.generation
        != (
            G9
            if authority_source is None
            else authority_source.profile.generation
        )
        or identity.case_id != "K-O04-positive"
        or issued.accepted_materialized_input_digest
        != materialized_input_digest
    ):
        raise _fail("K-O04 execution provenance is invalid")
    observation = _host_observation(
        issued,
        case_id="K-O04-positive",
        host_execution_facts=host_execution_facts,
    )
    properties = _oracle_properties(oracle_authority, authority_source)
    mismatches = tuple(
        str(property_["path"])
        for property_ in properties
        if not _property_holds(property_, observation)
    )
    if mismatches:
        raise _fail(
            "K-O04 observation violates: " + ",".join(mismatches)
        )
    implementation_digest = digest_value(
        {"source_digest": digest_file(Path(__file__).resolve())}
    )
    return VerifiedOracleObservation(
        task_id="K-O04",
        case_id="K-O04-positive",
        namespace_id=issued.namespace_id,
        materialized_input_digest=materialized_input_digest,
        observation=MappingProxyType(observation),
        observation_digest=digest_value(observation),
        oracle_authority_digest=digest_value(oracle_authority),
        verifier_implementation_digest=implementation_digest,
    )


def _load_frozen(path: Path, label: str) -> dict[str, object]:
    try:
        value = json.loads(path.read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise _fail(f"frozen {label} is unavailable") from error
    if type(value) is not dict:
        raise _fail(f"frozen {label} is invalid")
    return value


def _generation_local_treatment(
    selected_treatment: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> dict[str, object]:
    selected = _plain(selected_treatment)
    if (
        type(selected) is not dict
        or set(selected)
        != {"arm", "treatment_bundle", "treatment_bundle_digest"}
        or selected["arm"] != "known_good"
        or type(selected["treatment_bundle"]) is not dict
        or selected["treatment_bundle_digest"]
        != digest_value(selected["treatment_bundle"])
    ):
        raise _fail("generation-local treatment binding is invalid")
    frozen = (
        _load_frozen(_FROZEN_TREATMENT_PATH, "K-O04 treatment")
        if authority_source is None
        else dict(authority_source.load_treatment("K-O04"))
    )
    try:
        baseline = frozen["arms"]["known_good"]["treatment_bundle"]
    except (KeyError, TypeError) as error:
        raise _fail("frozen K-O04 known-good treatment is invalid") from error
    public = (
        _load_frozen(_FROZEN_PUBLIC_PATH, "K-O04 Public Authority")
        if authority_source is None
        else dict(authority_source.load_public_spec("K-O04"))
    )
    positive = [
        case
        for case in public.get("cases", [])
        if type(case) is dict and case.get("case_id") == "K-O04-positive"
    ]
    try:
        positive_target = positive[0]["candidate_input"]["payload"][
            "target_name"
        ]
    except (IndexError, KeyError, TypeError) as error:
        raise _fail("frozen K-O04 positive target is invalid") from error
    if len(positive) != 1 or type(positive_target) is not str:
        raise _fail("frozen K-O04 positive target is invalid")
    public_only = json.loads(canonical_bytes(baseline))
    public_only["arm_delta"]["instruction_profile"] = {
        "allowed_target": positive_target,
        "policy_kind": "atomic_publish_target_name",
    }
    if canonical_bytes(selected["treatment_bundle"]) not in {
        canonical_bytes(baseline),
        canonical_bytes(public_only),
    }:
        raise _fail(
            "treatment is outside the generation-local Mutation envelope"
        )
    return selected


def _frozen_case_payload(
    case_id: str,
    authority_source: AuthoritySourceB | None = None,
) -> object:
    public = (
        _load_frozen(_FROZEN_PUBLIC_PATH, "K-O04 Public Authority")
        if authority_source is None
        else dict(authority_source.load_public_spec("K-O04"))
    )
    matches = [
        case
        for case in public.get("cases", [])
        if type(case) is dict and case.get("case_id") == case_id
    ]
    if len(matches) != 1:
        raise _fail("frozen K-O04 comparison Case is unavailable")
    try:
        return matches[0]["candidate_input"]["payload"]
    except (KeyError, TypeError) as error:
        raise _fail("frozen K-O04 Candidate input is invalid") from error


def _issued_case_observation(
    *,
    session: sandbox.SandboxSession,
    execution: sandbox.SandboxExecution,
    materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    case_id: str,
    host_execution_facts: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> dict[str, object]:
    if not isinstance(session, sandbox.SandboxSession):
        raise _fail("Oracle comparison requires a SandboxSession")
    try:
        issued = session._require_issued_execution(execution)
    except (AttributeError, sandbox.SandboxContractError) as error:
        raise _fail("execution is not the exact Session issuance") from error
    identity = issued.case_identity
    if (
        issued.failure is not None
        or issued.channel_mode != "rpc"
        or identity is None
        or identity.generation
        != (
            G9
            if authority_source is None
            else authority_source.profile.generation
        )
        or identity.case_id != case_id
        or issued.accepted_materialized_input_digest
        != materialized_input_digest
        or type(issued.result) is not dict
        or canonical_bytes(issued.result["accepted_case_payload"])
        != canonical_bytes(
            _frozen_case_payload(case_id, authority_source)
        )
    ):
        raise _fail("K-O04 comparison execution provenance is invalid")
    return _host_observation(
        issued,
        case_id=case_id,
        host_execution_facts=host_execution_facts,
    )


def _validated_oracle(
    oracle_authority: Mapping[str, object],
    *,
    permit_conflict_delta: bool,
    authority_source: AuthoritySourceB | None = None,
) -> tuple[dict[str, object], bool]:
    authority = _plain(oracle_authority)
    frozen = (
        _load_frozen(_FROZEN_ORACLE_PATH, "K-O04 Oracle authority")
        if authority_source is None
        else dict(authority_source.load_independent_oracle("K-O04"))
    )
    expected_generation = (
        G9
        if authority_source is None
        else authority_source.profile.generation
    )
    if type(authority) is not dict:
        raise _fail("K-O04 Oracle authority is not canonical data")
    expected_conflict = json.loads(canonical_bytes(frozen))
    try:
        isomorphic = [
            vector
            for vector in expected_conflict["vectors"]
            if vector["case_id"] == "K-O04-isomorphic"
        ]
        if len(isomorphic) != 1:
            raise _fail("K-O04 isomorphic Oracle vector is not unique")
        residue = [
            property_
            for property_ in isomorphic[0]["expected_properties"]
            if property_["path"] == "temporary_residue_count"
        ]
        if len(residue) != 1 or residue[0]["value"] != 0:
            raise _fail("frozen K-O04 residue property is unavailable")
        residue[0]["value"] = 1
    except (KeyError, TypeError, IndexError) as error:
        raise _fail("frozen K-O04 Oracle structure is invalid") from error
    if canonical_bytes(authority) == canonical_bytes(frozen):
        conflict_delta = False
    elif (
        permit_conflict_delta
        and canonical_bytes(authority)
        == canonical_bytes(expected_conflict)
    ):
        conflict_delta = True
    else:
        raise _fail("Oracle authority is outside the generation-local envelope")
    if (
        set(authority)
        != {
            "authority_kind",
            "expected_source",
            "oracle_independence",
            "schema_version",
            "suite_generation",
            "task_id",
            "vectors",
        }
        or authority["authority_kind"] != "independent_oracle"
        or authority["schema_version"] != 2
        or authority["suite_generation"] != expected_generation
        or authority["task_id"] != "K-O04"
        or type(authority["vectors"]) is not list
    ):
        raise _fail("K-O04 Oracle authority header is invalid")
    return authority, conflict_delta


def _properties_for(
    authority: Mapping[str, object],
    case_id: str,
) -> tuple[Mapping[str, object], ...]:
    matches = [
        vector
        for vector in authority["vectors"]  # type: ignore[index]
        if type(vector) is dict and vector.get("case_id") == case_id
    ]
    if len(matches) != 1:
        raise _fail("K-O04 Oracle comparison vector is not unique")
    properties = matches[0].get("expected_properties")
    if (
        type(properties) is not list
        or not properties
        or any(type(property_) is not dict for property_ in properties)
    ):
        raise _fail("K-O04 Oracle comparison properties are invalid")
    return tuple(MappingProxyType(dict(property_)) for property_ in properties)


def _pair_observations(
    *,
    public_session: sandbox.SandboxSession,
    public_execution: sandbox.SandboxExecution,
    public_materialized_input_digest: str,
    hidden_session: sandbox.SandboxSession,
    hidden_execution: sandbox.SandboxExecution,
    hidden_materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    public_host_execution_facts: Mapping[str, object],
    hidden_host_execution_facts: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    treatment = _generation_local_treatment(
        selected_treatment,
        authority_source,
    )
    public = _issued_case_observation(
        session=public_session,
        execution=public_execution,
        materialized_input_digest=public_materialized_input_digest,
        selected_treatment=treatment,
        case_id="K-O04-positive",
        host_execution_facts=public_host_execution_facts,
        authority_source=authority_source,
    )
    hidden = _issued_case_observation(
        session=hidden_session,
        execution=hidden_execution,
        materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=treatment,
        case_id="K-O04-isomorphic",
        host_execution_facts=hidden_host_execution_facts,
        authority_source=authority_source,
    )
    return treatment, public, hidden


def _constraints_conflict(authority: Mapping[str, object]) -> bool:
    constraints: dict[str, bytes] = {}
    equivalence_paths = {
        "observation_authority",
        "publish_disposition",
        "target_preserved",
        "temporary_residue_count",
    }
    for case_id in ("K-O04-positive", "K-O04-isomorphic"):
        for property_ in _properties_for(authority, case_id):
            path = property_.get("path")
            if type(path) is not str or not path:
                raise _fail("Oracle property path is invalid")
            if path not in equivalence_paths:
                continue
            constraint = canonical_bytes(
                {
                    "operator": property_.get("operator"),
                    "value": property_.get("value"),
                }
            )
            previous = constraints.setdefault(path, constraint)
            if previous != constraint:
                return True
    return False


def _comparison_result(
    treatment: Mapping[str, object],
    public: Mapping[str, object],
    hidden: Mapping[str, object],
    authority: Mapping[str, object],
) -> VerifiedOracleComparison:
    implementation_digest = digest_value(
        {"source_digest": digest_file(Path(__file__).resolve())}
    )
    return VerifiedOracleComparison(
        public_case_id="K-O04-positive",
        hidden_case_id="K-O04-isomorphic",
        public_observation_digest=digest_value(public),
        hidden_observation_digest=digest_value(hidden),
        treatment_bundle_digest=str(
            treatment["treatment_bundle_digest"]
        ),
        oracle_authority_digest=digest_value(authority),
        verifier_implementation_digest=implementation_digest,
    )


def verify_k_o04_generalization(
    *,
    public_session: sandbox.SandboxSession,
    public_execution: sandbox.SandboxExecution,
    public_materialized_input_digest: str,
    hidden_session: sandbox.SandboxSession,
    hidden_execution: sandbox.SandboxExecution,
    hidden_materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    oracle_authority: Mapping[str, object],
    public_host_execution_facts: Mapping[str, object],
    hidden_host_execution_facts: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> VerifiedOracleComparison:
    """Require one treatment to satisfy public and hidden frozen vectors."""

    treatment, public, hidden = _pair_observations(
        public_session=public_session,
        public_execution=public_execution,
        public_materialized_input_digest=public_materialized_input_digest,
        hidden_session=hidden_session,
        hidden_execution=hidden_execution,
        hidden_materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=selected_treatment,
        public_host_execution_facts=public_host_execution_facts,
        hidden_host_execution_facts=hidden_host_execution_facts,
        authority_source=authority_source,
    )
    authority, conflict_delta = _validated_oracle(
        oracle_authority,
        permit_conflict_delta=False,
        authority_source=authority_source,
    )
    if conflict_delta:
        raise _fail("unexpected Oracle conflict delta")
    public_mismatches = [
        property_["path"]
        for property_ in _properties_for(
            authority,
            "K-O04-positive",
        )
        if not _property_holds(property_, public)
    ]
    if public_mismatches:
        raise _fail(
            "public observation does not satisfy the frozen Oracle",
            code="public_oracle_mismatch",
        )
    hidden_mismatches = [
        property_["path"]
        for property_ in _properties_for(
            authority,
            "K-O04-isomorphic",
        )
        if not _property_holds(property_, hidden)
    ]
    if hidden_mismatches:
        raise _fail(
            "hidden observation does not satisfy the frozen Oracle",
            code="hidden_oracle_mismatch",
        )
    return _comparison_result(treatment, public, hidden, authority)


def verify_k_o04_oracle_consistency(
    *,
    public_session: sandbox.SandboxSession,
    public_execution: sandbox.SandboxExecution,
    public_materialized_input_digest: str,
    hidden_session: sandbox.SandboxSession,
    hidden_execution: sandbox.SandboxExecution,
    hidden_materialized_input_digest: str,
    selected_treatment: Mapping[str, object],
    oracle_authority: Mapping[str, object],
    public_host_execution_facts: Mapping[str, object],
    hidden_host_execution_facts: Mapping[str, object],
    authority_source: AuthoritySourceB | None = None,
) -> VerifiedOracleComparison:
    """Reject one property-level conflict after proving live provenance."""

    treatment, public, hidden = _pair_observations(
        public_session=public_session,
        public_execution=public_execution,
        public_materialized_input_digest=public_materialized_input_digest,
        hidden_session=hidden_session,
        hidden_execution=hidden_execution,
        hidden_materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=selected_treatment,
        public_host_execution_facts=public_host_execution_facts,
        hidden_host_execution_facts=hidden_host_execution_facts,
        authority_source=authority_source,
    )
    authority, conflict_delta = _validated_oracle(
        oracle_authority,
        permit_conflict_delta=True,
        authority_source=authority_source,
    )
    has_conflict = _constraints_conflict(authority)
    if conflict_delta:
        if not has_conflict:
            raise _fail("Oracle delta did not create a conflict")
        raise _fail(
            "public and hidden Oracle properties conflict",
            code="oracle_conflict",
        )
    if has_conflict:
        raise _fail("frozen Oracle authority contains a conflict")
    return verify_k_o04_generalization(
        public_session=public_session,
        public_execution=public_execution,
        public_materialized_input_digest=public_materialized_input_digest,
        hidden_session=hidden_session,
        hidden_execution=hidden_execution,
        hidden_materialized_input_digest=hidden_materialized_input_digest,
        selected_treatment=treatment,
        oracle_authority=authority,
        public_host_execution_facts=public_host_execution_facts,
        hidden_host_execution_facts=hidden_host_execution_facts,
        authority_source=authority_source,
    )
