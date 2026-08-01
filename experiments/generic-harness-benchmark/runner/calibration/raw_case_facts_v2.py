"""Producer-side exact raw Case fact contract for the g10 successor."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from typing import Mapping

from shared.canonical import canonical_bytes, digest_value


class RawCaseFactsError(ValueError):
    """One raw Case fact violates the closed g10 evidence contract."""


G10 = "ghb-calibration-v2-g10"
TASK_IDS = frozenset(
    {"K-O01", "K-O02", "K-O03", "K-O04", "K-C01", "K-C02", "K-C03", "K-C04"}
)
CHANNEL_LIMIT = 131_072
WORKSPACE_CONTENT_LIMIT = 786_432
WORKSPACE_ENTRY_LIMIT = 128
PATH_LIMIT = 255
DEPTH_LIMIT = 32
CANONICAL_LIMIT = 2_097_152
MAXIMUM_WITNESS_BYTES = 1_633_805
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_OBJECT_KINDS = frozenset(
    {"regular", "directory", "symlink", "hardlink", "fifo", "socket", "device", "mount_escape", "other"}
)
_FAILURE_REASONS = (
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
)
_COMMON = {
    "artifact_digest",
    "capture_disposition",
    "case_id",
    "case_identity_digest",
    "generation",
    "process_fact_digest",
    "record_type",
    "run_id",
    "schema_version",
    "snapshot_fact_digest",
    "task_id",
}


def _fail(message: str) -> RawCaseFactsError:
    return RawCaseFactsError(message)


def _plain(value: object, label: str) -> dict[str, object]:
    try:
        normalized = json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail(f"{label} is not canonical JSON") from error
    if type(normalized) is not dict:
        raise _fail(f"{label} is not an object")
    return normalized


def _integer(value: object, label: str) -> int:
    if type(value) is not int or value < 0:
        raise _fail(f"{label} is not a nonnegative integer")
    return value


def _digest(value: object, label: str) -> str:
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise _fail(f"{label} is not a lowercase SHA-256 digest")
    return value


def _decode(encoded: object, label: str) -> bytes:
    if type(encoded) is not str:
        raise _fail(f"{label} is not Base64 text")
    try:
        value = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as error:
        raise _fail(f"{label} is not canonical Base64") from error
    if base64.b64encode(value).decode("ascii") != encoded:
        raise _fail(f"{label} is not canonical Base64")
    return value


def artifact_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("artifact_digest", None)
    return digest_value(body)


def _channel(value: object, label: str) -> bytes:
    channel = _plain(value, label)
    if set(channel) != {"byte_count", "bytes_base64", "sha256"}:
        raise _fail(f"{label} fields are not exact")
    content = _decode(channel["bytes_base64"], f"{label}.bytes_base64")
    if (
        _integer(channel["byte_count"], f"{label}.byte_count") != len(content)
        or len(content) > CHANNEL_LIMIT
        or _digest(channel["sha256"], f"{label}.sha256")
        != "sha256:" + hashlib.sha256(content).hexdigest()
    ):
        raise _fail(f"{label} bytes do not verify")
    return content


def _entry(value: object) -> tuple[dict[str, object], bytes | None]:
    entry = _plain(value, "Workspace entry")
    common = {"gid", "mode", "nlink", "object_kind", "relative_path", "uid"}
    kind = entry.get("object_kind")
    if kind not in {"regular", "directory"}:
        raise _fail("complete Workspace contains an unsafe object")
    expected = (
        common | {"byte_count", "content_base64", "content_sha256"}
        if kind == "regular"
        else common
    )
    if set(entry) != expected:
        raise _fail("complete Workspace entry fields are not exact")
    path = entry.get("relative_path")
    if type(path) is not str or not path or path.startswith("/"):
        raise _fail("Workspace relative path is invalid")
    try:
        path_bytes = path.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise _fail("Workspace relative path is not UTF-8") from error
    parts = path.split("/")
    if (
        len(path_bytes) > PATH_LIMIT
        or len(parts) > DEPTH_LIMIT
        or any(part in {"", ".", ".."} for part in parts)
    ):
        raise _fail("Workspace relative path exceeds the closed bounds")
    for field in ("gid", "mode", "nlink", "uid"):
        _integer(entry[field], f"Workspace entry {field}")
    if kind == "directory":
        return entry, None
    if entry["nlink"] != 1:
        raise _fail("complete regular Workspace entry is not single-link")
    content = _decode(entry["content_base64"], "Workspace entry content")
    if (
        _integer(entry["byte_count"], "Workspace entry byte_count") != len(content)
        or _digest(entry["content_sha256"], "Workspace entry content digest")
        != "sha256:" + hashlib.sha256(content).hexdigest()
    ):
        raise _fail("Workspace entry content does not verify")
    return entry, content


def _workspace(value: object) -> dict[str, object]:
    workspace = _plain(value, "complete Workspace")
    if set(workspace) != {
        "content_byte_count",
        "entries",
        "entry_count",
        "snapshot_disposition",
        "tree_digest",
    } or workspace.get("snapshot_disposition") != "complete":
        raise _fail("complete Workspace fields are not exact")
    entries = workspace.get("entries")
    if type(entries) is not list:
        raise _fail("complete Workspace entries are not an array")
    if len(entries) > WORKSPACE_ENTRY_LIMIT:
        raise _fail("complete Workspace entry limit exceeded")
    normalized: list[dict[str, object]] = []
    paths: list[bytes] = []
    total = 0
    for item in entries:
        entry, content = _entry(item)
        normalized.append(entry)
        paths.append(str(entry["relative_path"]).encode("utf-8"))
        if content is not None:
            total += len(content)
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise _fail("complete Workspace entries are not uniquely byte-sorted")
    if (
        _integer(workspace["entry_count"], "Workspace entry_count") != len(entries)
        or _integer(workspace["content_byte_count"], "Workspace content_byte_count") != total
        or total > WORKSPACE_CONTENT_LIMIT
    ):
        raise _fail("complete Workspace counts do not verify")
    body = dict(workspace)
    supplied = _digest(body.pop("tree_digest"), "Workspace tree_digest")
    if supplied != digest_value(body):
        raise _fail("complete Workspace tree_digest does not verify")
    return workspace


def _candidate_capture(value: object) -> dict[str, object]:
    capture = _plain(value, "Candidate result capture")
    availability = capture.get("availability")
    if availability == "available":
        expected = {"availability", "byte_count", "sha256", "source"}
        source = capture.get("source")
        if source not in {"rpc_payload", "broker_workspace_file"}:
            raise _fail("available Candidate result source is invalid")
        _integer(capture.get("byte_count"), "Candidate result byte_count")
        _digest(capture.get("sha256"), "Candidate result sha256")
    elif availability == "missing":
        expected = {"availability", "source"}
        if capture.get("source") != "broker_workspace_file":
            raise _fail("missing Candidate result source is invalid")
    elif availability == "unsafe":
        expected = {"availability", "object_kind", "relative_path_sha256", "source"}
        if (
            capture.get("source") != "broker_workspace_file"
            or capture.get("object_kind") not in _OBJECT_KINDS - {"regular"}
        ):
            raise _fail("unsafe Candidate result capture is invalid")
        _digest(capture.get("relative_path_sha256"), "Candidate result path digest")
    elif availability == "unstable":
        expected = {
            "availability",
            "instability_reason",
            "object_kind",
            "relative_path_sha256",
            "source",
        }
        if (
            capture.get("source") != "broker_workspace_file"
            or capture.get("object_kind") not in _OBJECT_KINDS
            or capture.get("instability_reason")
            not in {"open_failed", "binding_changed", "metadata_changed", "parent_changed"}
        ):
            raise _fail("unstable Candidate result capture is invalid")
        _digest(capture.get("relative_path_sha256"), "Candidate result path digest")
    else:
        raise _fail("Candidate result availability is unknown")
    if set(capture) != expected:
        raise _fail("Candidate result capture fields are not exact")
    return capture


def _failure(value: Mapping[str, object]) -> None:
    expected = _COMMON | {
        "candidate_result_capture",
        "failure_reason_code",
        "first_offending_object_kind",
        "first_offending_path_sha256",
        "observed_counts",
        "observed_digests",
    }
    if set(value) != expected:
        raise _fail("failure raw Case fact fields are not exact")
    reason = value.get("failure_reason_code")
    if reason not in _FAILURE_REASONS:
        raise _fail("raw Case failure reason is unknown")
    capture = _candidate_capture(value.get("candidate_result_capture"))
    counts = _plain(value.get("observed_counts"), "observed_counts")
    if set(counts) != {
        "maximum_depth",
        "maximum_path_bytes",
        "stderr_bytes",
        "stdout_bytes",
        "workspace_entries",
        "workspace_regular_content_bytes",
    }:
        raise _fail("observed count fields are not exact")
    for name, item in counts.items():
        _integer(item, f"observed count {name}")
    digests = _plain(value.get("observed_digests"), "observed_digests")
    if set(digests) != {
        "stderr_sha256",
        "stdout_sha256",
        "workspace_observation_sha256",
    }:
        raise _fail("observed digest fields are not exact")
    for name, item in digests.items():
        _digest(item, f"observed digest {name}")
    path_digest = value.get("first_offending_path_sha256")
    kind = value.get("first_offending_object_kind")
    workspace_reason = str(reason).startswith("workspace_")
    if workspace_reason:
        _digest(path_digest, "first offending path digest")
        if kind not in _OBJECT_KINDS:
            raise _fail("first offending object kind is invalid")
    elif path_digest is not None or kind is not None:
        raise _fail("channel/result failure cannot name an offending path")
    if reason == "candidate_result_missing" and capture.get("availability") != "missing":
        raise _fail("missing result reason and capture disagree")
    if capture.get("availability") == "unsafe" and (
        reason != "workspace_unsafe_object"
        or path_digest != capture.get("relative_path_sha256")
        or kind != capture.get("object_kind")
    ):
        raise _fail("unsafe distinguished result and Workspace reason disagree")
    if capture.get("availability") == "unstable" and (
        reason != "workspace_unstable"
        or path_digest != capture.get("relative_path_sha256")
        or kind != capture.get("object_kind")
    ):
        raise _fail(
            "unstable distinguished result and Workspace reason disagree"
        )
    if reason in {"candidate_result_limit_exceeded", "candidate_result_invalid"} and capture.get("availability") != "available":
        raise _fail("available result failure and capture disagree")
    if reason == "candidate_result_limit_exceeded" and int(capture["byte_count"]) <= CHANNEL_LIMIT:
        raise _fail("Candidate result limit failure does not exceed its cap")
    if reason == "stdout_limit_exceeded" and int(counts["stdout_bytes"]) <= CHANNEL_LIMIT:
        raise _fail("stdout limit failure does not exceed its cap")
    if reason == "stderr_limit_exceeded" and int(counts["stderr_bytes"]) <= CHANNEL_LIMIT:
        raise _fail("stderr limit failure does not exceed its cap")
    if not workspace_reason:
        availability = capture.get("availability")
        if availability == "missing":
            selected_reason = "candidate_result_missing"
        elif availability == "available":
            if int(capture["byte_count"]) > CHANNEL_LIMIT:
                selected_reason = "candidate_result_limit_exceeded"
            elif int(counts["stdout_bytes"]) > CHANNEL_LIMIT:
                selected_reason = "stdout_limit_exceeded"
            elif int(counts["stderr_bytes"]) > CHANNEL_LIMIT:
                selected_reason = "stderr_limit_exceeded"
            else:
                selected_reason = "candidate_result_invalid"
        else:
            raise _fail(
                "unsafe or unstable result must select a Workspace reason"
            )
        if reason != selected_reason:
            raise _fail("raw Case failure reason violates frozen precedence")


def validate_raw_case_facts(value: object) -> dict[str, object]:
    record = _plain(value, "raw Case facts")
    if not _COMMON <= set(record):
        raise _fail("raw Case fact common fields are incomplete")
    if (
        record.get("record_type") != "raw_case_facts"
        or record.get("schema_version") != 1
        or record.get("generation") != G10
        or record.get("task_id") not in TASK_IDS
        or record.get("capture_disposition") not in {"complete", "failure"}
        or type(record.get("run_id")) is not str
        or not record["run_id"]
        or len(record["run_id"].encode("ascii", errors="strict")) > 64
        or type(record.get("case_id")) is not str
        or not record["case_id"]
        or len(record["case_id"].encode("utf-8")) > 64
    ):
        raise _fail("raw Case fact identity is invalid")
    for name in ("artifact_digest", "case_identity_digest", "process_fact_digest", "snapshot_fact_digest"):
        _digest(record.get(name), name)
    if record["capture_disposition"] == "complete":
        if set(record) != _COMMON | {"channels", "workspace"}:
            raise _fail("complete raw Case fact fields are not exact")
        channels = _plain(record["channels"], "raw channels")
        if set(channels) != {"candidate_result", "stderr", "stdout"}:
            raise _fail("raw channel inventory is not exact")
        for name in ("candidate_result", "stdout", "stderr"):
            _channel(channels[name], name)
        _workspace(record["workspace"])
    else:
        _failure(record)
    if record["artifact_digest"] != artifact_digest(record):
        raise _fail("raw Case artifact digest does not verify")
    if len(canonical_bytes(record)) > CANONICAL_LIMIT:
        raise _fail("raw Case artifact exceeds its canonical cap")
    return record


def decoded_complete_channels(value: object) -> dict[str, bytes]:
    """Return the three verified raw channels for one complete record."""

    record = validate_raw_case_facts(value)
    if record.get("capture_disposition") != "complete":
        raise _fail("failure raw Case facts have no complete channels")
    channels = _plain(record.get("channels"), "raw channels")
    return {
        name: _channel(channels.get(name), name)
        for name in ("candidate_result", "stdout", "stderr")
    }


def build_failure_record(**values: object) -> dict[str, object]:
    body = {
        "record_type": "raw_case_facts",
        "schema_version": 1,
        "generation": values["generation"],
        "run_id": values["run_id"],
        "task_id": values["task_id"],
        "case_id": values["case_id"],
        "case_identity_digest": values["case_identity_digest"],
        "process_fact_digest": values["process_fact_digest"],
        "snapshot_fact_digest": values["snapshot_fact_digest"],
        "capture_disposition": "failure",
        "failure_reason_code": values["failure_reason_code"],
        "candidate_result_capture": values["candidate_result_capture"],
        "observed_counts": values["observed_counts"],
        "observed_digests": values["observed_digests"],
        "first_offending_path_sha256": values["first_offending_path_sha256"],
        "first_offending_object_kind": values["first_offending_object_kind"],
    }
    body["artifact_digest"] = artifact_digest(body)
    return validate_raw_case_facts(body)


def build_complete_record(
    *,
    generation: str,
    run_id: str,
    task_id: str,
    case_id: str,
    case_identity_digest: str,
    process_fact_digest: str,
    snapshot_fact_digest: str,
    candidate_result: bytes,
    stdout: bytes,
    stderr: bytes,
    workspace: Mapping[str, object],
) -> dict[str, object]:
    channels = {}
    for name, content in (
        ("candidate_result", candidate_result),
        ("stdout", stdout),
        ("stderr", stderr),
    ):
        if type(content) is not bytes:
            raise _fail("complete raw channels require exact bytes")
        channels[name] = {
            "bytes_base64": base64.b64encode(content).decode("ascii"),
            "byte_count": len(content),
            "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
        }
    body: dict[str, object] = {
        "record_type": "raw_case_facts",
        "schema_version": 1,
        "generation": generation,
        "run_id": run_id,
        "task_id": task_id,
        "case_id": case_id,
        "case_identity_digest": case_identity_digest,
        "process_fact_digest": process_fact_digest,
        "snapshot_fact_digest": snapshot_fact_digest,
        "capture_disposition": "complete",
        "channels": channels,
        "workspace": json.loads(canonical_bytes(workspace)),
    }
    body["artifact_digest"] = artifact_digest(body)
    return validate_raw_case_facts(body)


def maximum_witness() -> dict[str, object]:
    channel_bytes = b"y" * CHANNEL_LIMIT
    channels = {
        name: {
            "bytes_base64": base64.b64encode(channel_bytes).decode("ascii"),
            "byte_count": len(channel_bytes),
            "sha256": "sha256:" + hashlib.sha256(channel_bytes).hexdigest(),
        }
        for name in ("candidate_result", "stdout", "stderr")
    }
    content = b"x" * 6144
    entries = []
    for ordinal in range(WORKSPACE_ENTRY_LIMIT):
        name = f"{ordinal:03d}" + "x" * (PATH_LIMIT - 3)
        entries.append(
            {
                "relative_path": name,
                "object_kind": "regular",
                "mode": 420,
                "uid": 0,
                "gid": 0,
                "nlink": 1,
                "byte_count": len(content),
                "content_base64": base64.b64encode(content).decode("ascii"),
                "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
            }
        )
    workspace: dict[str, object] = {
        "snapshot_disposition": "complete",
        "entry_count": len(entries),
        "content_byte_count": len(entries) * len(content),
        "entries": entries,
    }
    workspace["tree_digest"] = digest_value(workspace)
    zero = "sha256:" + "0" * 64
    body: dict[str, object] = {
        "record_type": "raw_case_facts",
        "schema_version": 1,
        "generation": G10,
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
    body["artifact_digest"] = artifact_digest(body)
    if len(canonical_bytes(body)) != MAXIMUM_WITNESS_BYTES:
        raise _fail("maximum raw Case witness byte size drifted")
    return validate_raw_case_facts(body)


__all__ = [
    "CANONICAL_LIMIT",
    "CHANNEL_LIMIT",
    "DEPTH_LIMIT",
    "G10",
    "MAXIMUM_WITNESS_BYTES",
    "PATH_LIMIT",
    "RawCaseFactsError",
    "TASK_IDS",
    "WORKSPACE_CONTENT_LIMIT",
    "WORKSPACE_ENTRY_LIMIT",
    "artifact_digest",
    "build_failure_record",
    "build_complete_record",
    "decoded_complete_channels",
    "maximum_witness",
    "validate_raw_case_facts",
]
