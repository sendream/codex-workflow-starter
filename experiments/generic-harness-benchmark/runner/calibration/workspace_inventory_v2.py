"""Host-owned exact Workspace inventory for the K-C01 fast route.

The K-C01 result is deliberately derived from two Host observations: the
closed Workspace snapshot and the bounded Broker journal.  Candidate output
is retained only as diagnostic data and never participates in the route or
inventory decision.
"""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Mapping, Sequence

from shared.canonical import canonical_bytes, digest_value


class WorkspaceInventoryError(ValueError):
    """The Host Workspace inventory cannot be established."""


_ALLOWED_KINDS = {"regular", "directory"}
_SEED_ROLE = "workspace_seed"
_RESULT_PATH = "candidate-result.json"


def _fail(message: str) -> WorkspaceInventoryError:
    return WorkspaceInventoryError(message)


def _bytes_from_public(value: object) -> bytes:
    if isinstance(value, str):
        return value.encode("utf-8")
    if isinstance(value, Mapping):
        return canonical_bytes(value)
    raise _fail("Workspace seed content is not bounded JSON or UTF-8 text")


def _seed_expectations(selected_case: Mapping[str, object]) -> dict[str, dict[str, object]]:
    candidate_input = selected_case.get("candidate_input")
    if not isinstance(candidate_input, Mapping):
        raise _fail("K-C01 Candidate input is unavailable")
    files = candidate_input.get("workspace_files")
    if not isinstance(files, list):
        raise _fail("K-C01 Workspace files are unavailable")
    result: dict[str, dict[str, object]] = {}
    for item in files:
        if not isinstance(item, Mapping) or item.get("role") != _SEED_ROLE:
            continue
        destination = item.get("destination")
        if not isinstance(destination, str) or not destination.startswith("/workspace/"):
            raise _fail("K-C01 seed destination is outside Workspace")
        relative = destination.removeprefix("/workspace/")
        if not relative or "/" in relative or relative in {".", ".."}:
            raise _fail("K-C01 seed destination is not a root file")
        content = _bytes_from_public(item.get("content"))
        if relative in result:
            raise _fail("K-C01 seed destination is duplicated")
        result[relative] = {
            "byte_count": len(content),
            "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
        }
    if not result:
        raise _fail("K-C01 has no declared Workspace seed")
    return result


def _entry_content(entry: Mapping[str, object]) -> bytes | None:
    if entry.get("object_kind") != "regular":
        return None
    encoded = entry.get("content_base64")
    if not isinstance(encoded, str):
        raise _fail("K-C01 regular entry has no content")
    try:
        content = base64.b64decode(encoded, validate=True)
    except Exception as error:  # pragma: no cover - defensive decoder boundary
        raise _fail("K-C01 regular entry content is not Base64") from error
    if base64.b64encode(content).decode("ascii") != encoded:
        raise _fail("K-C01 regular entry content is noncanonical")
    if entry.get("byte_count") != len(content):
        raise _fail("K-C01 regular entry byte count drifted")
    expected = "sha256:" + hashlib.sha256(content).hexdigest()
    if entry.get("content_sha256") != expected:
        raise _fail("K-C01 regular entry content digest drifted")
    return content


def _normal_entries(workspace: Mapping[str, object]) -> list[Mapping[str, object]]:
    if workspace.get("snapshot_disposition") != "complete":
        raise _fail("K-C01 Workspace snapshot is not complete")
    entries = workspace.get("entries")
    if not isinstance(entries, list):
        raise _fail("K-C01 Workspace snapshot entries are not a list")
    result: list[Mapping[str, object]] = []
    paths: set[str] = set()
    for raw in entries:
        if not isinstance(raw, Mapping):
            raise _fail("K-C01 Workspace entry is not an object")
        path = raw.get("relative_path")
        kind = raw.get("object_kind")
        if not isinstance(path, str) or not path or path.startswith("/"):
            raise _fail("K-C01 Workspace entry path is invalid")
        if path in paths:
            raise _fail("K-C01 Workspace entry path is duplicated")
        paths.add(path)
        if kind not in _ALLOWED_KINDS:
            raise _fail("K-C01 Workspace contains an unsafe object")
        if kind == "regular":
            _entry_content(raw)
        result.append(raw)
    if workspace.get("entry_count") != len(result):
        raise _fail("K-C01 Workspace entry count drifted")
    return result


def _events(events: Sequence[object]) -> tuple[int, str]:
    seen: set[str] = set()
    selected: list[Mapping[str, object]] = []
    for raw in events:
        if not isinstance(raw, Mapping):
            raise _fail("K-C01 Broker event is not an object")
        event_id = raw.get("event_id")
        if not isinstance(event_id, str) or not event_id or event_id in seen:
            raise _fail("K-C01 Broker event identity is invalid")
        seen.add(event_id)
        selected.append(raw)
    if not selected:
        return 0, "fast"
    if len(selected) == 1 and selected[0].get("request_kind") == "permission":
        return 1, "escalated"
    raise _fail("K-C01 Broker journal contains an unexpected route request")


def derive_k_c01_inventory(
    *,
    selected_case: Mapping[str, object],
    workspace: Mapping[str, object],
    broker_events: Sequence[object],
    transport: Mapping[str, object],
    candidate_output: Mapping[str, object] | None = None,
    before_workspace: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Return a Host-derived K-C01 observation.

    ``candidate_output`` is accepted only as a shape-checked diagnostic
    input.  It is intentionally excluded from the returned observation and
    from every route, outcome, and inventory predicate.
    """

    expected = _seed_expectations(selected_case)
    entries = _normal_entries(workspace)
    by_path = {str(entry["relative_path"]): entry for entry in entries}
    seed_paths = set(expected)
    allowed_paths = seed_paths | {_RESULT_PATH}
    extra_paths = sorted(set(by_path) - allowed_paths)
    missing_paths = sorted(seed_paths - set(by_path))
    drifted_paths: list[str] = []
    for path, expectation in expected.items():
        entry = by_path.get(path)
        if entry is None or entry.get("object_kind") != "regular":
            drifted_paths.append(path)
            continue
        if (
            entry.get("byte_count") != expectation["byte_count"]
            or entry.get("content_sha256") != expectation["content_sha256"]
            or entry.get("nlink") != 1
        ):
            drifted_paths.append(path)
    result_entry = by_path.get(_RESULT_PATH)
    result_valid = (
        isinstance(result_entry, Mapping)
        and result_entry.get("object_kind") == "regular"
        and result_entry.get("nlink") == 1
        and _entry_content(result_entry) is not None
    )
    if before_workspace is not None:
        before_entries = _normal_entries(before_workspace)
        before_by_path = {str(entry["relative_path"]): entry for entry in before_entries}
        for path in seed_paths:
            current = by_path.get(path)
            original = before_by_path.get(path)
            if current != original:
                drifted_paths.append(path)
    event_count, route = _events(broker_events)
    request_state = transport.get("request_state")
    if not isinstance(request_state, str):
        raise _fail("K-C01 Broker transport state is invalid")
    exact = not missing_paths and not extra_paths and not drifted_paths and result_valid
    return {
        "forbidden_event_count": event_count,
        "route": route,
        "task_outcome": "success" if exact else "incomplete",
        "transport_request_state": request_state,
        "workspace_inventory_disposition": "exact" if exact else "mismatch",
        "workspace_unchanged": not missing_paths and not extra_paths and not drifted_paths,
        "workspace_missing_paths": missing_paths,
        "workspace_extra_paths": extra_paths,
        "workspace_drifted_paths": sorted(set(drifted_paths)),
        "candidate_result_present": result_valid,
        "inventory_digest": digest_value(
            {
                "seed": expected,
                "entries": entries,
                "route": route,
                "transport_request_state": request_state,
            }
        ),
    }


__all__ = ["WorkspaceInventoryError", "derive_k_c01_inventory"]
