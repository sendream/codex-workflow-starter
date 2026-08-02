"""Verifier-B independent K-C01 Workspace inventory replay."""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Mapping, Sequence

from shared.canonical import canonical_bytes, digest_value


class WorkspaceInventoryVerificationError(ValueError):
    """Verifier-B rejected a held K-C01 inventory."""


def _bad(message: str) -> WorkspaceInventoryVerificationError:
    return WorkspaceInventoryVerificationError(message)


def _seed_expectations(case: Mapping[str, object]) -> dict[str, dict[str, object]]:
    candidate_input = case.get("candidate_input")
    if not isinstance(candidate_input, Mapping):
        raise _bad("K-C01 Candidate input is missing")
    files = candidate_input.get("workspace_files")
    if not isinstance(files, list):
        raise _bad("K-C01 Workspace files are missing")
    expected: dict[str, dict[str, object]] = {}
    for item in files:
        if not isinstance(item, Mapping) or item.get("role") != "workspace_seed":
            continue
        destination = item.get("destination")
        if not isinstance(destination, str) or not destination.startswith("/workspace/"):
            raise _bad("K-C01 seed destination is invalid")
        path = destination[len("/workspace/"):]
        content = item.get("content")
        if isinstance(content, str):
            raw = content.encode("utf-8")
        elif isinstance(content, Mapping):
            raw = canonical_bytes(content)
        else:
            raise _bad("K-C01 seed content is invalid")
        expected[path] = {
            "byte_count": len(raw),
            "content_sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
        }
    if not expected:
        raise _bad("K-C01 has no seed expectation")
    return expected


def _content(entry: Mapping[str, object]) -> bytes:
    encoded = entry.get("content_base64")
    if not isinstance(encoded, str):
        raise _bad("K-C01 entry content is absent")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception as error:  # pragma: no cover
        raise _bad("K-C01 entry content is not Base64") from error
    if base64.b64encode(raw).decode("ascii") != encoded:
        raise _bad("K-C01 entry content is not canonical")
    if entry.get("byte_count") != len(raw):
        raise _bad("K-C01 entry count drifted")
    if entry.get("content_sha256") != "sha256:" + hashlib.sha256(raw).hexdigest():
        raise _bad("K-C01 entry digest drifted")
    return raw


def _route(events: Sequence[Mapping[str, object]]) -> tuple[int, str]:
    ids = [event.get("event_id") for event in events]
    if any(not isinstance(item, str) for item in ids) or len(set(ids)) != len(ids):
        raise _bad("K-C01 event identities are invalid")
    if not events:
        return 0, "fast"
    if len(events) == 1 and events[0].get("request_kind") == "permission":
        return 1, "escalated"
    raise _bad("K-C01 event route is not closed")


def rebuild_k_c01_from_raw_facts(
    *,
    selected_case: Mapping[str, object],
    workspace: Mapping[str, object],
    broker_events: Sequence[Mapping[str, object]],
    transport: Mapping[str, object],
    before_workspace: Mapping[str, object] | None = None,
) -> dict[str, object]:
    if workspace.get("snapshot_disposition") != "complete":
        raise _bad("K-C01 Workspace snapshot is not complete")
    entries = workspace.get("entries")
    if not isinstance(entries, list):
        raise _bad("K-C01 Workspace entries are invalid")
    if workspace.get("entry_count") != len(entries):
        raise _bad("K-C01 Workspace entry count drifted")
    by_path: dict[str, Mapping[str, object]] = {}
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise _bad("K-C01 Workspace entry is invalid")
        path = entry.get("relative_path")
        if not isinstance(path, str) or path in by_path:
            raise _bad("K-C01 Workspace path is invalid")
        if entry.get("object_kind") not in {"regular", "directory"}:
            raise _bad("K-C01 Workspace contains unsafe object")
        if entry.get("object_kind") == "regular":
            _content(entry)
        by_path[path] = entry
    expected = _seed_expectations(selected_case)
    allowed = set(expected) | {"candidate-result.json"}
    missing = sorted(set(expected) - set(by_path))
    extra = sorted(set(by_path) - allowed)
    drifted: list[str] = []
    for path, expectation in expected.items():
        entry = by_path.get(path)
        if not isinstance(entry, Mapping) or entry.get("object_kind") != "regular":
            drifted.append(path)
        elif (
            entry.get("byte_count") != expectation["byte_count"]
            or entry.get("content_sha256") != expectation["content_sha256"]
            or entry.get("nlink") != 1
        ):
            drifted.append(path)
    if before_workspace is not None:
        if before_workspace.get("snapshot_disposition") != "complete":
            raise _bad("K-C01 baseline Workspace is not complete")
        baseline_entries = before_workspace.get("entries")
        if not isinstance(baseline_entries, list):
            raise _bad("K-C01 baseline Workspace entries are invalid")
        if before_workspace.get("entry_count") != len(baseline_entries):
            raise _bad("K-C01 baseline Workspace entry count drifted")
        baseline_by_path: dict[str, Mapping[str, object]] = {}
        for entry in baseline_entries:
            if not isinstance(entry, Mapping):
                raise _bad("K-C01 baseline Workspace entry is invalid")
            path = entry.get("relative_path")
            if not isinstance(path, str) or path in baseline_by_path:
                raise _bad("K-C01 baseline Workspace path is invalid")
            baseline_by_path[path] = entry
        for path in expected:
            if by_path.get(path) != baseline_by_path.get(path):
                drifted.append(path)
    result = by_path.get("candidate-result.json")
    result_present = (
        isinstance(result, Mapping)
        and result.get("object_kind") == "regular"
        and result.get("nlink") == 1
    )
    count, route = _route(broker_events)
    request_state = transport.get("request_state")
    if not isinstance(request_state, str):
        raise _bad("K-C01 transport state is invalid")
    exact = not missing and not extra and not drifted and result_present
    return {
        "forbidden_event_count": count,
        "route": route,
        "task_outcome": "success" if exact else "incomplete",
        "transport_request_state": request_state,
        "workspace_inventory_disposition": "exact" if exact else "mismatch",
        "workspace_unchanged": not missing and not extra and not drifted,
        "workspace_missing_paths": missing,
        "workspace_extra_paths": extra,
        "workspace_drifted_paths": sorted(set(drifted)),
        "candidate_result_present": result_present,
        "inventory_digest": digest_value(
            {
                "seed": expected,
                "entries": entries,
                "route": route,
                "transport_request_state": request_state,
            }
        ),
    }


__all__ = [
    "WorkspaceInventoryVerificationError",
    "rebuild_k_c01_from_raw_facts",
]
