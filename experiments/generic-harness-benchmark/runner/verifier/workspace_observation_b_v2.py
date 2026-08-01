"""Verifier-B independent validator for bounded Workspace journals."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re

from shared.canonical import canonical_bytes, digest_value


class WorkspaceObservationVerificationError(ValueError):
    """A held Workspace observation is not the frozen metadata journal."""


_KINDS = {"regular", "directory", "symlink", "hardlink", "fifo", "socket", "device", "mount_escape", "other"}
_REASON_BY_STATE = {
    "unsafe_object": "workspace_unsafe_object",
    "invalid_utf8_path": "workspace_invalid_utf8_path",
    "unstable": "workspace_unstable",
    "path_limit_exceeded": "workspace_path_limit_exceeded",
    "depth_limit_exceeded": "workspace_depth_limit_exceeded",
    "entry_limit_exceeded": "workspace_entry_limit_exceeded",
    "content_limit_exceeded": "workspace_content_limit_exceeded",
}
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def _reject(message: str) -> WorkspaceObservationVerificationError:
    return WorkspaceObservationVerificationError(message)


def _uint(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _reject(f"{label} is not a nonnegative integer")
    return value


def _independent_depth_first_order(
    paths: list[bytes],
    entries: list[dict[str, object]],
) -> list[bytes]:
    by_path = dict(zip(paths, entries, strict=True))
    children: dict[bytes, list[bytes]] = {}
    for path in paths:
        parent, separator, _ = path.rpartition(b"/")
        if separator and (
            parent not in by_path
            or by_path[parent].get("object_kind") != "directory"
        ):
            raise _reject("held Workspace journal contains an orphan path")
        children.setdefault(parent, []).append(path)
    order: list[bytes] = []

    def walk(parent: bytes) -> None:
        for path in sorted(children.get(parent, [])):
            order.append(path)
            if by_path[path].get("object_kind") == "directory":
                walk(path)

    walk(b"")
    if len(order) != len(paths):
        raise _reject("held Workspace hierarchy does not close")
    return order


def _independent_first_failure(
    traversal: list[bytes],
    paths: list[bytes],
    entries: list[dict[str, object]],
) -> tuple[str, bytes, str] | None:
    by_path = dict(zip(paths, entries, strict=True))
    content = 0
    for ordinal, path in enumerate(traversal, start=1):
        entry = by_path[path]
        kind = str(entry["object_kind"])
        if kind not in {"regular", "directory"}:
            return "unsafe_object", path, kind
        try:
            path.decode("utf-8", errors="strict")
        except UnicodeError:
            return "invalid_utf8_path", path, kind
        if len(path) > 255:
            return "path_limit_exceeded", path, kind
        if len(path.split(b"/")) > 32:
            return "depth_limit_exceeded", path, kind
        if ordinal > 128:
            return "entry_limit_exceeded", path, kind
        if kind == "regular":
            content = min(786_433, content + int(entry["byte_count"]))
            if content > 786_432:
                return "content_limit_exceeded", path, kind
    return None


def validate_workspace_observation(value: object) -> dict[str, object]:
    try:
        held = json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _reject("held Workspace observation is not canonical") from error
    keys = {
        "entries", "entry_count", "failure_reason_code", "first_offending_object_kind",
        "first_offending_path_sha256", "maximum_depth", "maximum_path_bytes",
        "regular_content_byte_count", "snapshot_disposition", "workspace_observation_sha256",
    }
    if not isinstance(held, dict) or set(held) != keys:
        raise _reject("held Workspace observation shape drifted")
    raw_entries = held.get("entries")
    if not isinstance(raw_entries, list) or len(raw_entries) > 129:
        raise _reject("held Workspace observation journal is unbounded")
    path_order: list[bytes] = []
    for value_entry in raw_entries:
        if not isinstance(value_entry, dict):
            raise _reject("held Workspace journal entry is not an object")
        object_kind = value_entry.get("object_kind")
        exact = {"gid", "mode", "nlink", "object_kind", "relative_path_bytes_base64", "uid"}
        if object_kind == "regular":
            exact.add("byte_count")
        if object_kind not in _KINDS or set(value_entry) != exact:
            raise _reject("held Workspace journal entry shape drifted")
        encoded_path = value_entry.get("relative_path_bytes_base64")
        if not isinstance(encoded_path, str):
            raise _reject("held Workspace journal path is not Base64 text")
        try:
            raw_path = base64.b64decode(encoded_path, validate=True)
        except (binascii.Error, ValueError) as error:
            raise _reject("held Workspace journal path is invalid Base64") from error
        if base64.b64encode(raw_path).decode("ascii") != encoded_path:
            raise _reject("held Workspace journal path is noncanonical Base64")
        if not raw_path or any(
            component in {b"", b".", b".."}
            for component in raw_path.split(b"/")
        ):
            raise _reject("held Workspace journal path components are invalid")
        path_order.append(raw_path)
        for name in exact - {"object_kind", "relative_path_bytes_base64"}:
            _uint(value_entry[name], f"held Workspace {name}")
        if object_kind == "regular" and value_entry["nlink"] != 1:
            raise _reject("held regular Workspace entry is not single-link")
        if object_kind == "hardlink" and value_entry["nlink"] < 2:
            raise _reject("held hardlink Workspace entry has one link")
        if "content_sha256" in value_entry or "content_base64" in value_entry:
            raise _reject("held failure journal contains partial content")
    if path_order != sorted(path_order) or len(path_order) != len(set(path_order)):
        raise _reject("held Workspace paths are not uniquely byte ordered")
    traversal_order = _independent_depth_first_order(
        path_order,
        raw_entries,
    )
    deterministic_failure = _independent_first_failure(
        traversal_order,
        path_order,
        raw_entries,
    )
    count = _uint(held.get("entry_count"), "held Workspace entry count")
    content = _uint(held.get("regular_content_byte_count"), "held Workspace content count")
    depth = _uint(held.get("maximum_depth"), "held Workspace maximum depth")
    path_size = _uint(held.get("maximum_path_bytes"), "held Workspace maximum path")
    if count != len(raw_entries):
        raise _reject("held Workspace journal count differs from entries")
    computed_content = min(
        786_433,
        sum(
            int(entry.get("byte_count", 0))
            for entry in raw_entries
            if entry.get("object_kind") == "regular"
        ),
    )
    computed_path = max((len(path) for path in path_order), default=0)
    computed_depth = max(
        (len(path.split(b"/")) for path in path_order),
        default=0,
    )
    if content != computed_content:
        raise _reject("held Workspace content aggregate drifted")
    state = held.get("snapshot_disposition")
    if state == "complete":
        if (
            held.get("failure_reason_code") is not None
            or held.get("first_offending_path_sha256") is not None
            or held.get("first_offending_object_kind") is not None
            or count > 128 or content > 786_432 or depth > 32 or path_size > 255
            or depth != computed_depth or path_size != computed_path
            or any(
                entry.get("object_kind") not in {"regular", "directory"}
                for entry in raw_entries
            )
            or deterministic_failure is not None
        ):
            raise _reject("held complete Workspace observation contradicts its bounds")
    elif state in _REASON_BY_STATE:
        path_digest = held.get("first_offending_path_sha256")
        if (
            held.get("failure_reason_code") != _REASON_BY_STATE[state]
            or not isinstance(path_digest, str)
            or _DIGEST.fullmatch(path_digest) is None
            or held.get("first_offending_object_kind") not in _KINDS
        ):
            raise _reject("held Workspace failure state does not close")
        matches = [
            (path, entry)
            for path, entry in zip(path_order, raw_entries, strict=True)
            if "sha256:" + hashlib.sha256(path).hexdigest() == path_digest
        ]
        if state == "unstable":
            if (
                path_size < computed_path
                or depth < computed_depth
                or deterministic_failure is not None
            ):
                raise _reject("held unstable Workspace aggregate under-reports")
        else:
            if len(matches) != 1:
                raise _reject("held Workspace failure has no exact offending entry")
            offending_path, offending_entry = matches[0]
            if (
                offending_entry.get("object_kind")
                != held.get("first_offending_object_kind")
                or path_size != computed_path
                or depth != computed_depth
            ):
                raise _reject("held Workspace failure aggregate drifted")
            if deterministic_failure != (
                state,
                offending_path,
                offending_entry.get("object_kind"),
            ) or offending_path != traversal_order[-1]:
                raise _reject("held Workspace failure is not first")
            if state == "invalid_utf8_path":
                try:
                    offending_path.decode("utf-8", errors="strict")
                except UnicodeError:
                    pass
                else:
                    raise _reject("held invalid path is valid UTF-8")
            elif state == "path_limit_exceeded" and len(offending_path) <= 255:
                raise _reject("held path limit was not crossed")
            elif state == "depth_limit_exceeded" and len(
                offending_path.split(b"/")
            ) <= 32:
                raise _reject("held depth limit was not crossed")
            elif state == "entry_limit_exceeded" and (
                len(raw_entries) != 129
                or offending_path != traversal_order[-1]
            ):
                raise _reject("held entry limit is not the 129th entry")
            elif state == "content_limit_exceeded" and (
                computed_content != 786_433
                or offending_entry.get("object_kind") != "regular"
            ):
                raise _reject("held content limit was not crossed")
            elif state == "unsafe_object" and offending_entry.get(
                "object_kind"
            ) in {"regular", "directory"}:
                raise _reject("held unsafe state names a safe entry")
    else:
        raise _reject("held Workspace disposition is unknown")
    digest_domain = {
        "snapshot_disposition": state,
        "entry_count": count,
        "regular_content_byte_count": content,
        "entries": raw_entries,
    }
    expected = "sha256:" + hashlib.sha256(canonical_bytes(digest_domain)).hexdigest()
    if held.get("workspace_observation_sha256") != expected:
        raise _reject("held Workspace observation digest does not verify")
    return held


def validate_workspace_failure_fact(value: object) -> dict[str, object]:
    try:
        fact = json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _reject("held Workspace failure fact is not canonical") from error
    expected = {
        "artifact_digest",
        "failure_reason_code",
        "identity",
        "observation",
        "process_fact_digest",
        "record_type",
        "schema_version",
    }
    identity = fact.get("identity") if isinstance(fact, dict) else None
    if (
        not isinstance(fact, dict)
        or set(fact) != expected
        or fact.get("record_type") != "workspace_observation_failure"
        or fact.get("schema_version") != 1
        or not isinstance(identity, dict)
        or set(identity)
        != {
            "case_id",
            "channel_contract_digest",
            "channel_mode",
            "generation",
            "run_id",
        }
        or identity.get("generation") != "ghb-calibration-v2-g10"
        or identity.get("channel_mode") not in {"rpc", "broker"}
        or not isinstance(fact.get("process_fact_digest"), str)
        or not str(fact["process_fact_digest"]).startswith("sha256:")
    ):
        raise _reject("held Workspace failure fact binding is invalid")
    observation = validate_workspace_observation(fact.get("observation"))
    if (
        observation["snapshot_disposition"] == "complete"
        or fact.get("failure_reason_code")
        != observation.get("failure_reason_code")
    ):
        raise _reject("held Workspace failure fact does not close")
    domain = dict(fact)
    supplied = domain.pop("artifact_digest")
    if supplied != digest_value(domain):
        raise _reject("held Workspace failure fact digest drifted")
    return fact


__all__ = [
    "WorkspaceObservationVerificationError",
    "validate_workspace_failure_fact",
    "validate_workspace_observation",
]
