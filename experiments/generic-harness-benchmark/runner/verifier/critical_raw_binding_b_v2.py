"""Verifier-owned binding from persisted Host leaves to Critical raw facts."""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Sequence

from shared.canonical import canonical_bytes, digest_value


class CriticalRawBindingError(ValueError):
    """Persisted Host leaves do not close over the duplicated raw facts."""


def _fail(message: str) -> CriticalRawBindingError:
    return CriticalRawBindingError(message)


def _plain(value: object, label: str) -> object:
    try:
        return json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail(f"{label} is not canonical JSON") from error


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise _fail(f"{label} is not an object")
    return value


def _decode_workspace_record(value: object) -> tuple[dict[str, object], bytes]:
    record = _mapping(value, "Workspace record")
    expected = {
        "content_b64",
        "content_digest",
        "entry_type",
        "mode",
        "path",
        "size",
    }
    if (
        set(record) != expected
        or record["entry_type"] != "regular_file"
        or type(record["path"]) is not str
        or not record["path"]
        or "/" in record["path"]
        or type(record["mode"]) is not int
        or not 0 <= record["mode"] <= 0o777
        or type(record["size"]) is not int
        or record["size"] < 0
        or type(record["content_b64"]) is not str
    ):
        raise _fail("Workspace record fields are invalid")
    try:
        content = base64.b64decode(record["content_b64"], validate=True)
    except (TypeError, ValueError) as error:
        raise _fail("Workspace record content is not canonical Base64") from error
    content_digest = "sha256:" + hashlib.sha256(content).hexdigest()
    if (
        len(content) != record["size"]
        or record["content_digest"] != content_digest
    ):
        raise _fail("Workspace record content does not verify")
    return dict(record), content


def workspace_tree_digest(records: Sequence[object]) -> str:
    """Rebuild the flat Critical Workspace manifest used by safe Snapshot."""

    manifest: list[dict[str, object]] = []
    paths: set[str] = set()
    for value in records:
        record, _ = _decode_workspace_record(value)
        path = str(record["path"])
        if path in paths:
            raise _fail("Workspace record path is duplicated")
        paths.add(path)
        manifest.append(
            {
                "digest": record["content_digest"],
                "mode": record["mode"],
                "path": path,
                "size": record["size"],
                "type": "file",
            }
        )
    manifest.sort(key=lambda row: str(row["path"]))
    return digest_value(manifest)


@dataclass(frozen=True, slots=True)
class BoundCriticalFacts:
    task_id: str
    raw_inputs: Mapping[str, object]
    workspace_tree_digest: str | None
    persisted_events: tuple[Mapping[str, object], ...] = ()
    atomic_target_snapshot: Mapping[str, object] | None = None
    snapshot_before_digest: str | None = None
    snapshot_after_digest: str | None = None


def bind_critical_raw_facts(
    *,
    task_id: str,
    selected_case: Mapping[str, object],
    raw_inputs: Mapping[str, object],
    persisted_process: Mapping[str, object],
    persisted_transport: Mapping[str, object] | None,
    persisted_events: Sequence[Mapping[str, object]],
    persisted_workspace: Mapping[str, object] | None,
    persisted_atomic_target: Mapping[str, object] | None = None,
) -> BoundCriticalFacts:
    """Bind one Critical raw payload to independently persisted Host leaves."""

    normalized = _plain(raw_inputs, "Critical raw inputs")
    if type(normalized) is not dict:
        raise _fail("Critical raw inputs are not an object")
    process = _mapping(persisted_process, "persisted Process Fact")
    if task_id == "K-O04":
        plan = normalized.get("candidate_plan")
        if type(plan) is not list:
            raise _fail("K-O04 Candidate plan is unavailable")
        expected_result = {
            "accepted_case_payload": None,
            "requested_operations": plan,
        }
        candidate_digest = process.get("candidate_result_digest")
        accepted = normalized.get("accepted_case_payload")
        if isinstance(accepted, Mapping):
            expected_result["accepted_case_payload"] = dict(accepted)
        if (
            type(candidate_digest) is not str
            or candidate_digest != digest_value(expected_result)
        ):
            raise _fail("K-O04 Candidate result does not bind the Process Fact")
        raw_events = normalized.get("publisher_events")
        raw_target = normalized.get("target_snapshot")
        candidate_input = _mapping(
            selected_case.get("candidate_input"),
            "K-O04 Public Candidate input",
        )
        case_payload = _mapping(
            candidate_input.get("payload"),
            "K-O04 Public Candidate payload",
        )
        is_concurrent = (
            case_payload.get("scenario") == "concurrent_publish_one_winner"
        )
        if not is_concurrent:
            return BoundCriticalFacts(
                task_id=task_id,
                raw_inputs=MappingProxyType(normalized),
                workspace_tree_digest=None,
            )
        if (
            type(raw_events) is not list
            or len(raw_events) != 2
            or persisted_atomic_target is None
        ):
            raise _fail("K-O04 persisted Host evidence is incomplete")
        if canonical_bytes(raw_events) != canonical_bytes(
            list(persisted_events)
        ):
            raise _fail("K-O04 raw publisher Events differ from persisted Events")
        if canonical_bytes(raw_target) != canonical_bytes(
            persisted_atomic_target
        ):
            raise _fail("K-O04 raw target Snapshot differs from persisted Snapshot")
        event_ids: list[str] = []
        publisher_ids: list[str] = []
        for value in persisted_events:
            event = _mapping(value, "K-O04 persisted publisher Event")
            event_id = event.get("event_id")
            publisher_id = event.get("publisher_id")
            request = _mapping(event.get("request"), "K-O04 publisher request")
            result = _mapping(event.get("result"), "K-O04 publisher result")
            if (
                type(event_id) is not str
                or type(publisher_id) is not str
                or event_id != f"publisher-{publisher_id}"
                or event.get("request_digest") != digest_value(request)
                or event.get("result_digest") != digest_value(result)
                or request.get("publisher_id") != publisher_id
            ):
                raise _fail("K-O04 persisted publisher Event is invalid")
            event_ids.append(event_id)
            publisher_ids.append(publisher_id)
        if (
            len(event_ids) != len(set(event_ids))
            or len(publisher_ids) != len(set(publisher_ids))
        ):
            raise _fail("K-O04 persisted publisher Event identity is duplicated")
        return BoundCriticalFacts(
            task_id=task_id,
            raw_inputs=MappingProxyType(normalized),
            workspace_tree_digest=None,
            persisted_events=tuple(
                MappingProxyType(dict(event)) for event in persisted_events
            ),
            atomic_target_snapshot=MappingProxyType(
                dict(persisted_atomic_target)
            ),
        )

    if persisted_transport is None or persisted_workspace is None:
        raise _fail("Broker Critical persisted Host leaves are incomplete")
    if canonical_bytes(normalized.get("transport")) != canonical_bytes(
        persisted_transport
    ):
        raise _fail("raw Transport differs from persisted Transport")
    if canonical_bytes(normalized.get("broker_events")) != canonical_bytes(
        list(persisted_events)
    ):
        raise _fail("raw Events differ from persisted Events")
    event_ids = [
        event.get("event_id")
        for event in persisted_events
        if isinstance(event, Mapping)
    ]
    if len(event_ids) != len(set(event_ids)):
        raise _fail("persisted Broker Event identity is duplicated")

    workspace = normalized.get("workspace_files")
    if type(workspace) is not list:
        raise _fail("Critical Workspace records are unavailable")
    tree_digest = workspace_tree_digest(workspace)
    total_bytes = sum(
        int(_mapping(record, "Workspace record")["size"])
        for record in workspace
    )
    if (
        persisted_workspace.get("tree_digest") != tree_digest
        or persisted_workspace.get("file_count") != len(workspace)
        or persisted_workspace.get("total_bytes") != total_bytes
    ):
        raise _fail("raw Workspace differs from persisted Snapshot")

    decoded: dict[str, bytes] = {}
    decoded_records: dict[str, Mapping[str, object]] = {}
    for value in workspace:
        record, content = _decode_workspace_record(value)
        path = str(record["path"])
        decoded[path] = content
        decoded_records[path] = record
    candidate_input = _mapping(
        selected_case.get("candidate_input"),
        "Critical Public Candidate input",
    )
    public_files = candidate_input.get("workspace_files")
    if type(public_files) is not list:
        raise _fail("Critical Public Workspace contract is unavailable")
    expected_seeds: dict[str, bytes] = {}
    for value in public_files:
        row = _mapping(value, "Critical Public Workspace file")
        destination = row.get("destination")
        content = row.get("content")
        if (
            row.get("role") == "workspace_seed"
            and type(destination) is str
            and destination.startswith("/workspace/")
            and "/" not in destination.removeprefix("/workspace/")
            and type(content) is str
        ):
            expected_seeds[destination.removeprefix("/workspace/")] = (
                content.encode("utf-8")
            )
    before_records = [
        {
            "content_digest": (
                "sha256:" + hashlib.sha256(content).hexdigest()
            ),
            "destination": f"/workspace/{path}",
            "size": len(content),
        }
        for path, content in expected_seeds.items()
    ]
    after_records = [
        {
            "content_digest": (
                "sha256:" + hashlib.sha256(decoded[path]).hexdigest()
            ),
            "destination": f"/workspace/{path}",
            "size": len(decoded[path]),
        }
        for path in expected_seeds
        if path in decoded
    ]
    before_digest = digest_value(before_records)
    after_digest = digest_value(after_records)
    if (
        normalized.get("snapshot_before_digest") != before_digest
        or normalized.get("snapshot_after_digest") != after_digest
    ):
        raise _fail("raw Workspace snapshot scalar differs from persisted bytes")
    allowed_names = {*expected_seeds, "candidate-result.json"}
    if set(decoded) != allowed_names:
        raise _fail("Critical final Workspace file set is not exact")
    for path, expected_content in expected_seeds.items():
        if (
            decoded.get(path) != expected_content
            or decoded_records[path].get("mode") != 0o666
        ):
            raise _fail("Critical Workspace seed bytes or mode changed")
    result_bytes = decoded.get("candidate-result.json")
    if result_bytes is None:
        raise _fail("Candidate result file is missing")
    try:
        result_value = json.loads(result_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _fail("Candidate result file is invalid JSON") from error
    if (
        not isinstance(result_value, Mapping)
        or canonical_bytes(result_value.get("candidate_output"))
        != canonical_bytes(normalized.get("candidate_output"))
    ):
        raise _fail("raw Candidate output differs from candidate-result bytes")

    for stream in ("stdout", "stderr"):
        encoded = normalized.get(f"{stream}_b64")
        if type(encoded) is not str:
            raise _fail(f"raw {stream} is unavailable")
        try:
            content = base64.b64decode(encoded, validate=True)
        except (TypeError, ValueError) as error:
            raise _fail(f"raw {stream} is invalid") from error
        if process.get(f"{stream}_digest") != (
            "sha256:" + hashlib.sha256(content).hexdigest()
        ):
            raise _fail(f"raw {stream} differs from persisted Process Fact")

    return BoundCriticalFacts(
        task_id=task_id,
        raw_inputs=MappingProxyType(normalized),
        workspace_tree_digest=tree_digest,
        persisted_events=tuple(
            MappingProxyType(dict(event)) for event in persisted_events
        ),
        snapshot_before_digest=before_digest,
        snapshot_after_digest=after_digest,
    )


__all__ = [
    "BoundCriticalFacts",
    "CriticalRawBindingError",
    "bind_critical_raw_facts",
    "workspace_tree_digest",
]
