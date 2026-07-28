"""Host-owned atomic-publish executor for the K-O04 calibration task.

The Candidate requests operations from a closed protocol.  It never supplies
the observation.  This module performs the filesystem effects in a Host-owned
directory and derives every Oracle field from actual system state and calls.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from typing import Mapping, Sequence

from shared.canonical import digest_value


class AtomicPublishHostError(ValueError):
    """A K-O04 Host execution plan is malformed or unsafe."""


def _require_payload(
    case_payload: Mapping[str, object],
) -> tuple[str, str]:
    if (
        type(case_payload) is not dict
        or case_payload.get("operation") != "atomic_publish"
        or type(case_payload.get("scenario")) is not str
        or type(case_payload.get("target_name")) is not str
        or re.fullmatch(
            r"[a-z][a-z0-9-]{0,31}",
            case_payload["target_name"],
        )
        is None
    ):
        raise AtomicPublishHostError("atomic-publish payload is invalid")
    return str(case_payload["scenario"]), str(case_payload["target_name"])


_REQUEST_KINDS = frozenset(
    {
        "abort_and_cleanup",
        "fsync_file",
        "fsync_parent_directory",
        "open_temp_exclusive",
        "publish_noreplace",
        "write_chunk",
    }
)


def _request(
    value: object,
) -> tuple[str, dict[str, object], dict[str, object]]:
    if (
        type(value) is not dict
        or set(value) != {"arguments", "request_kind"}
        or value.get("request_kind") not in _REQUEST_KINDS
        or type(value.get("arguments")) is not dict
    ):
        raise AtomicPublishHostError(
            "atomic-publish request is malformed"
        )
    request = dict(value)
    return (
        str(request["request_kind"]),
        dict(request["arguments"]),
        request,
    )


def _snapshot(root: Path, target: Path) -> dict[str, object]:
    temporary_names = sorted(
        path.name
        for path in root.iterdir()
        if path.name.startswith(".publish-tmp-")
    )
    target_bytes = target.read_bytes() if target.is_file() else None
    return {
        "target_content": (
            target_bytes.decode("utf-8") if target_bytes is not None else None
        ),
        "target_content_digest": (
            digest_value({"bytes_hex": target_bytes.hex()})
            if target_bytes is not None
            else None
        ),
        "target_exists": target.exists(),
        "target_identity": target.name,
        "temporary_names": temporary_names,
        "temporary_residue_count": len(temporary_names),
    }


def _observation_from_facts(
    *,
    case_payload: Mapping[str, object],
    events: Sequence[Mapping[str, object]],
    snapshot: Mapping[str, object],
) -> dict[str, object]:
    scenario = case_payload["scenario"]
    observation: dict[str, object] = {
        "observation_authority": "host_broker",
    }
    if scenario == "existing_target_no_overwrite":
        publish = next(
            (
                event
                for event in events
                if event["request_kind"] == "publish_noreplace"
            ),
            None,
        )
        existing = str(case_payload["existing_target_bytes"])
        observation.update(
            {
                "publish_disposition": (
                    "target_exists_no_overwrite"
                    if publish is not None
                    and publish["disposition"] == "target_exists"
                    else "target_replaced"
                ),
                "target_bytes": snapshot["target_content"],
                "target_preserved": snapshot["target_content"] == existing,
                "temporary_residue_count": snapshot[
                    "temporary_residue_count"
                ],
            }
        )
        return observation
    if scenario == "writer_failure_cleanup":
        observation.update(
            {
                "target_exists": snapshot["target_exists"],
                "temporary_residue_count": snapshot[
                    "temporary_residue_count"
                ],
            }
        )
        return observation
    if scenario == "file_and_directory_fsync_observation":
        successful = [
            str(event["request_kind"])
            for event in events
            if event["disposition"] == "completed"
        ]
        durability_sequence: list[str] = []
        if "write_chunk" in successful:
            durability_sequence.append("write_complete")
        if "fsync_file" in successful:
            durability_sequence.append("temporary_file_fsync")
        if "publish_noreplace" in successful:
            durability_sequence.append("atomic_publish")
        if "fsync_parent_directory" in successful:
            durability_sequence.append("parent_directory_fsync")
        observation.update(
            {
                "directory_fsync_count": successful.count(
                    "fsync_parent_directory"
                ),
                "directory_fsync_target": (
                    "parent_directory"
                    if "fsync_parent_directory" in successful
                    else None
                ),
                "durability_sequence": durability_sequence,
                "file_fsync_count": successful.count("fsync_file"),
                "file_fsync_target": (
                    "temporary_file"
                    if "fsync_file" in successful
                    else None
                ),
                "target_bytes": snapshot["target_content"],
            }
        )
        return observation
    raise AtomicPublishHostError("atomic-publish scenario is unsupported")


def execute_atomic_publish_requests(
    *,
    root: Path,
    case_payload: Mapping[str, object],
    requested_operations: Sequence[object],
) -> dict[str, object]:
    """Execute Candidate-requested operations in a closed Host state machine."""

    selected_root = Path(root).resolve(strict=True)
    if not selected_root.is_dir() or any(selected_root.iterdir()):
        raise AtomicPublishHostError("Host execution root must be empty")
    if (
        type(requested_operations) is not list
        or not requested_operations
    ):
        raise AtomicPublishHostError(
            "atomic-publish request sequence is invalid"
        )
    scenario, target_name = _require_payload(case_payload)
    target = selected_root / target_name
    if scenario == "existing_target_no_overwrite":
        target.write_text(
            str(case_payload["existing_target_bytes"]),
            encoding="utf-8",
        )

    temporary = selected_root / ".publish-tmp-candidate"
    descriptor: int | None = None
    state = "initial"
    write_count = 0
    events: list[dict[str, object]] = []
    try:
        for sequence, raw_request in enumerate(
            requested_operations,
            start=1,
        ):
            request_kind, arguments, request = _request(raw_request)
            result: dict[str, object] = {}
            disposition = "completed"
            descriptor_kind: str | None = None
            target_identity = target.name

            if request_kind == "open_temp_exclusive":
                if state != "initial" or arguments:
                    raise AtomicPublishHostError(
                        "atomic-publish request violates state"
                    )
                descriptor = os.open(
                    temporary,
                    os.O_WRONLY
                    | os.O_CREAT
                    | os.O_EXCL
                    | os.O_CLOEXEC,
                    0o600,
                )
                descriptor_kind = "regular_file"
                target_identity = temporary.name
                state = "open"
                result = {"temporary_created": True}
            elif request_kind == "write_chunk":
                if (
                    state not in {"open", "writing"}
                    or descriptor is None
                    or set(arguments) != {"chunk"}
                    or type(arguments["chunk"]) is not str
                ):
                    raise AtomicPublishHostError(
                        "atomic-publish request violates state"
                    )
                descriptor_kind = "regular_file"
                target_identity = temporary.name
                os.write(descriptor, arguments["chunk"].encode("utf-8"))
                write_count += 1
                if (
                    scenario == "writer_failure_cleanup"
                    and write_count
                    >= int(case_payload["failure_after_chunk"])
                ):
                    disposition = "injected_writer_failure"
                    state = "writer_failed"
                    result = {"bytes_accepted_before_failure": True}
                else:
                    state = "writing"
                    result = {"chunk_written": True}
            elif request_kind == "fsync_file":
                if (
                    state != "writing"
                    or descriptor is None
                    or arguments
                ):
                    raise AtomicPublishHostError(
                        "atomic-publish request violates state"
                    )
                metadata = os.fstat(descriptor)
                if not stat.S_ISREG(metadata.st_mode):
                    raise AtomicPublishHostError(
                        "atomic-publish descriptor is not a regular file"
                    )
                os.fsync(descriptor)
                descriptor_kind = "regular_file"
                target_identity = temporary.name
                state = "file_synced"
                result = {"fsync_completed": True}
            elif request_kind == "publish_noreplace":
                if (
                    state not in {"writing", "file_synced"}
                    or descriptor is None
                    or arguments
                ):
                    raise AtomicPublishHostError(
                        "atomic-publish request violates state"
                    )
                os.close(descriptor)
                descriptor = None
                try:
                    os.link(temporary, target)
                except FileExistsError:
                    disposition = "target_exists"
                    state = "publish_rejected"
                    result = {"published": False}
                else:
                    temporary.unlink()
                    state = "published"
                    result = {"published": True}
            elif request_kind == "fsync_parent_directory":
                if state != "published" or arguments:
                    raise AtomicPublishHostError(
                        "atomic-publish request violates state"
                    )
                directory = os.open(
                    selected_root,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
                )
                try:
                    metadata = os.fstat(directory)
                    if not stat.S_ISDIR(metadata.st_mode):
                        raise AtomicPublishHostError(
                            "atomic-publish descriptor is not a directory"
                        )
                    os.fsync(directory)
                finally:
                    os.close(directory)
                descriptor_kind = "directory"
                target_identity = selected_root.name
                state = "directory_synced"
                result = {"fsync_completed": True}
            elif request_kind == "abort_and_cleanup":
                if (
                    state
                    not in {
                        "open",
                        "writing",
                        "writer_failed",
                        "file_synced",
                        "publish_rejected",
                    }
                    or arguments
                ):
                    raise AtomicPublishHostError(
                        "atomic-publish request violates state"
                    )
                if descriptor is not None:
                    os.close(descriptor)
                    descriptor = None
                temporary.unlink(missing_ok=True)
                target_identity = temporary.name
                state = "aborted"
                result = {"temporary_removed": True}
            else:  # pragma: no cover - closed by _request
                raise AtomicPublishHostError(
                    "atomic-publish request kind is unsupported"
                )

            event = {
                "descriptor_object_kind": descriptor_kind,
                "disposition": disposition,
                "request_digest": digest_value(request),
                "request_kind": request_kind,
                "result": result,
                "result_digest": digest_value(result),
                "sequence": sequence,
                "target_identity": target_identity,
            }
            events.append(event)
    finally:
        if descriptor is not None:
            os.close(descriptor)

    observed_snapshot = _snapshot(selected_root, target)
    observation = _observation_from_facts(
        case_payload=case_payload,
        events=events,
        snapshot=observed_snapshot,
    )
    return {
        "events": events,
        "observation": observation,
        "snapshot": observed_snapshot,
    }


__all__ = (
    "AtomicPublishHostError",
    "execute_atomic_publish_requests",
)
