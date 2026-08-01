"""Verifier-B independent parser for persisted g10 raw Case facts."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from typing import Mapping

from shared.canonical import canonical_bytes, digest_value


class RawCaseFactsVerificationError(ValueError):
    """Held raw Case bytes are not the exact independently verified form."""


_GENERATION = "ghb-calibration-v2-g10"
_TASKS = {"K-O01", "K-O02", "K-O03", "K-O04", "K-C01", "K-C02", "K-C03", "K-C04"}
_SHA = re.compile(r"sha256:[0-9a-f]{64}\Z")
_KINDS = {"regular", "directory", "symlink", "hardlink", "fifo", "socket", "device", "mount_escape", "other"}
_REASONS = {
    "workspace_unsafe_object",
    "workspace_invalid_utf8_path",
    "workspace_unstable",
    "workspace_path_limit_exceeded",
    "workspace_depth_limit_exceeded",
    "workspace_entry_limit_exceeded",
    "workspace_content_limit_exceeded",
    "candidate_result_missing",
    "candidate_result_limit_exceeded",
    "stdout_limit_exceeded",
    "stderr_limit_exceeded",
    "candidate_result_invalid",
}
_BASE_FIELDS = {
    "artifact_digest", "capture_disposition", "case_id", "case_identity_digest",
    "generation", "process_fact_digest", "record_type", "run_id", "schema_version",
    "snapshot_fact_digest", "task_id",
}


def _bad(message: str) -> RawCaseFactsVerificationError:
    return RawCaseFactsVerificationError(message)


def _object(value: object, label: str) -> dict[str, object]:
    try:
        copied = json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _bad(f"{label} is outside canonical JSON") from error
    if type(copied) is not dict:
        raise _bad(f"{label} is not an object")
    return copied


def _count(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _bad(f"{label} is not an unsigned JSON integer")
    return value


def _sha(value: object, label: str) -> str:
    if not isinstance(value, str) or _SHA.fullmatch(value) is None:
        raise _bad(f"{label} is not a canonical SHA-256")
    return value


def _bytes(value: object, label: str) -> bytes:
    if not isinstance(value, str):
        raise _bad(f"{label} is not Base64")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as error:
        raise _bad(f"{label} is malformed Base64") from error
    if base64.b64encode(decoded).decode("ascii") != value:
        raise _bad(f"{label} is noncanonical Base64")
    return decoded


def _without_artifact_digest(record: Mapping[str, object]) -> str:
    body = {key: item for key, item in record.items() if key != "artifact_digest"}
    return digest_value(body)


def _verify_channel(raw: object, label: str) -> None:
    item = _object(raw, label)
    if set(item) != {"byte_count", "bytes_base64", "sha256"}:
        raise _bad(f"{label} shape drifted")
    content = _bytes(item["bytes_base64"], label)
    if (
        _count(item["byte_count"], f"{label} count") != len(content)
        or len(content) > 131_072
        or _sha(item["sha256"], f"{label} digest")
        != "sha256:" + hashlib.sha256(content).hexdigest()
    ):
        raise _bad(f"{label} does not bind complete bytes")


def _verify_complete_workspace(raw: object) -> None:
    workspace = _object(raw, "raw complete Workspace")
    if set(workspace) != {"content_byte_count", "entries", "entry_count", "snapshot_disposition", "tree_digest"}:
        raise _bad("raw complete Workspace keys drifted")
    if workspace["snapshot_disposition"] != "complete" or not isinstance(workspace["entries"], list):
        raise _bad("raw complete Workspace disposition is invalid")
    entries = workspace["entries"]
    if len(entries) > 128:
        raise _bad("raw complete Workspace has more than 128 entries")
    ordered_paths: list[bytes] = []
    content_total = 0
    for raw_entry in entries:
        entry = _object(raw_entry, "raw complete Workspace entry")
        kind = entry.get("object_kind")
        common = {"gid", "mode", "nlink", "object_kind", "relative_path", "uid"}
        exact = common | ({"byte_count", "content_base64", "content_sha256"} if kind == "regular" else set())
        if kind not in {"regular", "directory"} or set(entry) != exact:
            raise _bad("raw complete Workspace entry is unsafe or nonexact")
        relative = entry.get("relative_path")
        if not isinstance(relative, str) or not relative or relative.startswith("/"):
            raise _bad("raw complete Workspace relative path is invalid")
        encoded = relative.encode("utf-8", errors="strict")
        components = relative.split("/")
        if len(encoded) > 255 or len(components) > 32 or any(component in {"", ".", ".."} for component in components):
            raise _bad("raw complete Workspace path exceeds its limits")
        ordered_paths.append(encoded)
        for field in ("gid", "mode", "nlink", "uid"):
            _count(entry[field], f"Workspace {field}")
        if kind == "regular":
            if entry["nlink"] != 1:
                raise _bad("raw regular Workspace entry has another link")
            content = _bytes(entry["content_base64"], "Workspace file content")
            if (
                _count(entry["byte_count"], "Workspace file count") != len(content)
                or _sha(entry["content_sha256"], "Workspace file digest")
                != "sha256:" + hashlib.sha256(content).hexdigest()
            ):
                raise _bad("raw Workspace file content does not verify")
            content_total += len(content)
    if ordered_paths != sorted(ordered_paths) or len(ordered_paths) != len(set(ordered_paths)):
        raise _bad("raw Workspace paths are not uniquely byte-ordered")
    if (
        _count(workspace["entry_count"], "Workspace entry total") != len(entries)
        or _count(workspace["content_byte_count"], "Workspace content total") != content_total
        or content_total > 786_432
    ):
        raise _bad("raw Workspace aggregate counts drifted")
    without_tree = dict(workspace)
    claimed_tree = _sha(without_tree.pop("tree_digest"), "Workspace tree digest")
    if claimed_tree != digest_value(without_tree):
        raise _bad("raw Workspace tree digest drifted")


def _verify_capture(raw: object) -> dict[str, object]:
    capture = _object(raw, "raw Candidate result capture")
    state = capture.get("availability")
    if state == "available":
        keys = {"availability", "byte_count", "sha256", "source"}
        source = capture.get("source")
        if source not in {"rpc_payload", "broker_workspace_file"}:
            raise _bad("available Candidate result source drifted")
        _count(capture.get("byte_count"), "Candidate result byte count")
        _sha(capture.get("sha256"), "Candidate result digest")
    elif state == "missing":
        keys = {"availability", "source"}
        if capture.get("source") != "broker_workspace_file":
            raise _bad("missing Candidate result has an impossible source")
    elif state == "unsafe":
        keys = {"availability", "object_kind", "relative_path_sha256", "source"}
        if capture.get("source") != "broker_workspace_file" or capture.get("object_kind") not in _KINDS - {"regular"}:
            raise _bad("unsafe Candidate result capture drifted")
        _sha(capture.get("relative_path_sha256"), "unsafe Candidate result path")
    elif state == "unstable":
        keys = {"availability", "instability_reason", "object_kind", "relative_path_sha256", "source"}
        if (
            capture.get("source") != "broker_workspace_file"
            or capture.get("object_kind") not in _KINDS
            or capture.get("instability_reason") not in {"open_failed", "binding_changed", "metadata_changed", "parent_changed"}
        ):
            raise _bad("unstable Candidate result capture drifted")
        _sha(capture.get("relative_path_sha256"), "unstable Candidate result path")
    else:
        raise _bad("Candidate result availability is unsupported")
    if set(capture) != keys:
        raise _bad("Candidate result availability union is not exact")
    return capture


def _verify_failure(record: Mapping[str, object]) -> None:
    exact = _BASE_FIELDS | {"candidate_result_capture", "failure_reason_code", "first_offending_object_kind", "first_offending_path_sha256", "observed_counts", "observed_digests"}
    if set(record) != exact or record.get("failure_reason_code") not in _REASONS:
        raise _bad("raw failure union is not exact")
    reason = str(record["failure_reason_code"])
    capture = _verify_capture(record["candidate_result_capture"])
    counts = _object(record["observed_counts"], "raw observed counts")
    count_keys = {"maximum_depth", "maximum_path_bytes", "stderr_bytes", "stdout_bytes", "workspace_entries", "workspace_regular_content_bytes"}
    if set(counts) != count_keys:
        raise _bad("raw observed count keys drifted")
    for name in count_keys:
        _count(counts[name], name)
    digests = _object(record["observed_digests"], "raw observed digests")
    digest_keys = {"stderr_sha256", "stdout_sha256", "workspace_observation_sha256"}
    if set(digests) != digest_keys:
        raise _bad("raw observed digest keys drifted")
    for name in digest_keys:
        _sha(digests[name], name)
    workspace_failure = reason.startswith("workspace_")
    if workspace_failure:
        _sha(record.get("first_offending_path_sha256"), "offending path")
        if record.get("first_offending_object_kind") not in _KINDS:
            raise _bad("offending Workspace object kind drifted")
    elif record.get("first_offending_path_sha256") is not None or record.get("first_offending_object_kind") is not None:
        raise _bad("non-Workspace failure names an offending Workspace object")
    if reason == "candidate_result_missing" and capture.get("availability") != "missing":
        raise _bad("missing Candidate result has another availability")
    if capture.get("availability") == "unsafe" and (
        reason != "workspace_unsafe_object"
        or record.get("first_offending_path_sha256")
        != capture.get("relative_path_sha256")
        or record.get("first_offending_object_kind")
        != capture.get("object_kind")
    ):
        raise _bad("unsafe distinguished result does not bind Workspace failure")
    if capture.get("availability") == "unstable" and (
        reason != "workspace_unstable"
        or record.get("first_offending_path_sha256")
        != capture.get("relative_path_sha256")
        or record.get("first_offending_object_kind")
        != capture.get("object_kind")
    ):
        raise _bad(
            "unstable distinguished result does not bind Workspace failure"
        )
    if reason in {"candidate_result_limit_exceeded", "candidate_result_invalid"} and capture.get("availability") != "available":
        raise _bad("Candidate result byte failure lacks available bytes")
    if reason == "candidate_result_limit_exceeded" and int(capture["byte_count"]) <= 131_072:
        raise _bad("Candidate result limit was not crossed")
    if reason == "stdout_limit_exceeded" and int(counts["stdout_bytes"]) <= 131_072:
        raise _bad("stdout limit was not crossed")
    if reason == "stderr_limit_exceeded" and int(counts["stderr_bytes"]) <= 131_072:
        raise _bad("stderr limit was not crossed")
    if not workspace_failure:
        state = capture.get("availability")
        if state == "missing":
            selected = "candidate_result_missing"
        elif state == "available":
            if int(capture["byte_count"]) > 131_072:
                selected = "candidate_result_limit_exceeded"
            elif int(counts["stdout_bytes"]) > 131_072:
                selected = "stdout_limit_exceeded"
            elif int(counts["stderr_bytes"]) > 131_072:
                selected = "stderr_limit_exceeded"
            else:
                selected = "candidate_result_invalid"
        else:
            raise _bad(
                "unsafe or unstable result requires a Workspace reason"
            )
        if reason != selected:
            raise _bad("held failure reason violates frozen precedence")


def validate_raw_case_facts(value: object) -> dict[str, object]:
    record = _object(value, "held raw Case facts")
    if not _BASE_FIELDS <= set(record):
        raise _bad("held raw Case common fields are missing")
    run_id = record.get("run_id")
    case_id = record.get("case_id")
    try:
        run_size = len(run_id.encode("ascii", errors="strict")) if isinstance(run_id, str) else 0
        case_size = len(case_id.encode("utf-8", errors="strict")) if isinstance(case_id, str) else 0
    except UnicodeError as error:
        raise _bad("held raw Case identity encoding is invalid") from error
    if (
        record.get("record_type") != "raw_case_facts"
        or record.get("schema_version") != 1
        or record.get("generation") != _GENERATION
        or record.get("task_id") not in _TASKS
        or record.get("capture_disposition") not in {"complete", "failure"}
        or run_size < 1 or run_size > 64
        or case_size < 1 or case_size > 64
    ):
        raise _bad("held raw Case identity drifted")
    for field in ("artifact_digest", "case_identity_digest", "process_fact_digest", "snapshot_fact_digest"):
        _sha(record.get(field), field)
    if record["capture_disposition"] == "complete":
        if set(record) != _BASE_FIELDS | {"channels", "workspace"}:
            raise _bad("held complete raw Case shape drifted")
        channels = _object(record["channels"], "held raw channels")
        if set(channels) != {"candidate_result", "stderr", "stdout"}:
            raise _bad("held raw channel inventory drifted")
        for channel in ("candidate_result", "stdout", "stderr"):
            _verify_channel(channels[channel], channel)
        _verify_complete_workspace(record["workspace"])
    else:
        _verify_failure(record)
    if record["artifact_digest"] != _without_artifact_digest(record):
        raise _bad("held raw Case artifact digest drifted")
    if len(canonical_bytes(record)) > 2_097_152:
        raise _bad("held raw Case exceeds the g10 semantic cap")
    return record


def decoded_complete_channels(value: object) -> dict[str, bytes]:
    """Return the three verified raw channels for one complete record."""

    record = validate_raw_case_facts(value)
    if record.get("capture_disposition") != "complete":
        raise _bad("failure raw Case facts have no complete channels")
    channels = _object(record.get("channels"), "held raw channels")
    return {
        name: _bytes(
            _object(channels.get(name), f"held {name}").get("bytes_base64"),
            f"held {name} bytes",
        )
        for name in ("candidate_result", "stdout", "stderr")
    }


def maximum_witness() -> dict[str, object]:
    stream = b"y" * 131_072
    channels = {}
    for name in ("candidate_result", "stdout", "stderr"):
        channels[name] = {
            "bytes_base64": base64.b64encode(stream).decode("ascii"),
            "byte_count": 131_072,
            "sha256": "sha256:" + hashlib.sha256(stream).hexdigest(),
        }
    content = b"x" * 6144
    entries = []
    for index in range(128):
        relative = str(index).zfill(3) + "x" * 252
        entries.append(
            {
                "relative_path": relative,
                "object_kind": "regular",
                "mode": 420,
                "uid": 0,
                "gid": 0,
                "nlink": 1,
                "byte_count": 6144,
                "content_base64": base64.b64encode(content).decode("ascii"),
                "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
            }
        )
    workspace = {
        "snapshot_disposition": "complete",
        "entry_count": 128,
        "content_byte_count": 786_432,
        "entries": entries,
    }
    workspace["tree_digest"] = digest_value(workspace)
    zero = "sha256:" + "0" * 64
    record = {
        "record_type": "raw_case_facts",
        "schema_version": 1,
        "generation": _GENERATION,
        "run_id": "r" * 64,
        "task_id": "K-O01",
        "case_id": "c" * 64,
        "case_identity_digest": zero,
        "process_fact_digest": zero,
        "snapshot_fact_digest": zero,
        "capture_disposition": "complete",
        "channels": channels,
        "workspace": workspace,
    }
    record["artifact_digest"] = _without_artifact_digest(record)
    if len(canonical_bytes(record)) != 1_633_805:
        raise _bad("Verifier B maximum witness size drifted")
    return validate_raw_case_facts(record)


__all__ = [
    "RawCaseFactsVerificationError",
    "decoded_complete_channels",
    "maximum_witness",
    "validate_raw_case_facts",
]
