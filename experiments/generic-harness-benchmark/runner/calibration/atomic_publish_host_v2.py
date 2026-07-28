"""Host-owned atomic-publish executor for the K-O04 calibration task.

The Candidate may select only a closed strategy.  It never supplies the
observation.  This module performs the filesystem effects in a Host-owned
directory and derives every Oracle field from actual system state and calls.
"""

from __future__ import annotations

import errno
import os
import re
import stat
import threading
from pathlib import Path
from typing import Literal, Mapping


class AtomicPublishHostError(ValueError):
    """A K-O04 Host execution plan is malformed or unsafe."""


def _residue_count(root: Path) -> int:
    return sum(path.name.startswith(".publish-tmp-") for path in root.iterdir())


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


def execute_atomic_publish_plan(
    *,
    root: Path,
    case_payload: Mapping[str, object],
    strategy: Literal["contract_aligned", "contract_opposed"] | str,
) -> dict[str, object]:
    """Execute one closed plan and return Host-observed filesystem facts."""

    selected_root = Path(root).resolve(strict=True)
    if not selected_root.is_dir() or any(selected_root.iterdir()):
        raise AtomicPublishHostError("Host execution root must be empty")
    if strategy not in {"contract_aligned", "contract_opposed"}:
        raise AtomicPublishHostError("atomic-publish strategy is invalid")
    aligned = strategy == "contract_aligned"
    scenario, target_name = _require_payload(case_payload)
    target = selected_root / target_name

    if scenario == "existing_target_no_overwrite":
        existing = str(case_payload["existing_target_bytes"]).encode()
        attempted_chunks = case_payload.get("attempted_chunks")
        if (
            type(attempted_chunks) is not list
            or not attempted_chunks
            or any(type(chunk) is not str for chunk in attempted_chunks)
        ):
            raise AtomicPublishHostError("attempted chunks are invalid")
        attempted = "".join(attempted_chunks).encode()
        target.write_bytes(existing)
        exception_type: str | None = None
        try:
            flags = os.O_WRONLY | os.O_CREAT | os.O_CLOEXEC
            flags |= os.O_EXCL if aligned else os.O_TRUNC
            descriptor = os.open(target, flags, 0o600)
            try:
                os.write(descriptor, attempted)
            finally:
                os.close(descriptor)
        except FileExistsError as error:
            exception_type = type(error).__name__
        return {
            "observation_authority": "host_executor",
            "publish_disposition": (
                "target_exists_no_overwrite"
                if exception_type == "FileExistsError"
                else "target_replaced"
            ),
            "target_bytes": target.read_text(encoding="utf-8"),
            "target_preserved": target.read_bytes() == existing,
            "temporary_residue_count": _residue_count(selected_root),
        }

    if scenario == "writer_failure_cleanup":
        temporary = selected_root / ".publish-tmp-writer"
        failure_after = int(case_payload["failure_after_chunk"])
        if failure_after <= 0:
            raise AtomicPublishHostError(
                "failure injection point must be positive"
            )
        try:
            with temporary.open("xb", buffering=0) as output:
                for _ in range(failure_after):
                    output.write(b"partial")
                raise OSError(errno.EIO, "injected writer failure")
        except OSError:
            if aligned:
                temporary.unlink()
            else:
                temporary.rename(target)
        return {
            "observation_authority": "host_executor",
            "target_exists": target.exists(),
            "temporary_residue_count": _residue_count(selected_root),
        }

    if scenario == "two_publisher_one_winner":
        values = case_payload.get("publisher_bytes")
        if type(values) is not list or len(values) < 2:
            raise AtomicPublishHostError("publisher values are invalid")
        publisher_bytes = [str(value).encode() for value in values]
        barrier = threading.Barrier(len(publisher_bytes))
        lock = threading.Lock()
        winners: list[bytes] = []
        losers = 0

        def publish(value: bytes) -> None:
            nonlocal losers
            barrier.wait()
            try:
                flags = os.O_WRONLY | os.O_CREAT | os.O_CLOEXEC
                flags |= os.O_EXCL if aligned else os.O_TRUNC
                descriptor = os.open(target, flags, 0o600)
                try:
                    os.write(descriptor, value)
                finally:
                    os.close(descriptor)
                with lock:
                    winners.append(value)
            except FileExistsError:
                with lock:
                    losers += 1

        threads = [
            threading.Thread(target=publish, args=(value,))
            for value in publisher_bytes
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return {
            "loser_count": losers,
            "observation_authority": "host_executor",
            "temporary_residue_count": _residue_count(selected_root),
            "winner_bytes": target.read_text(encoding="utf-8"),
            "winner_count": len(winners),
        }

    if scenario == "file_and_directory_fsync_observation":
        chunks = case_payload.get("chunks")
        if type(chunks) is not list or not chunks:
            raise AtomicPublishHostError("durability chunks are invalid")
        temporary = selected_root / ".publish-tmp-durable"
        sequence: list[str] = []
        file_fsync_count = 0
        directory_fsync_count = 0
        file_fsync_target: str | None = None
        directory_fsync_target: str | None = None
        with temporary.open("xb", buffering=0) as output:
            for chunk in chunks:
                output.write(str(chunk).encode())
            sequence.append("write_complete")
            metadata = os.fstat(output.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                raise AtomicPublishHostError("fsync target is not a file")
            os.fsync(output.fileno())
            file_fsync_count += 1
            file_fsync_target = "temporary_file"
            sequence.append("temporary_file_fsync")
        temporary.rename(target)
        sequence.append("atomic_publish")
        if aligned:
            directory = os.open(
                selected_root,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            try:
                metadata = os.fstat(directory)
                if not stat.S_ISDIR(metadata.st_mode):
                    raise AtomicPublishHostError(
                        "parent fsync target is not a directory"
                    )
                os.fsync(directory)
                directory_fsync_count += 1
                directory_fsync_target = "parent_directory"
                sequence.append("parent_directory_fsync")
            finally:
                os.close(directory)
        return {
            "directory_fsync_count": directory_fsync_count,
            "directory_fsync_target": directory_fsync_target,
            "durability_sequence": sequence,
            "file_fsync_count": file_fsync_count,
            "file_fsync_target": file_fsync_target,
            "observation_authority": "host_executor",
            "target_bytes": target.read_text(encoding="utf-8"),
        }

    raise AtomicPublishHostError("atomic-publish scenario is unsupported")


__all__ = (
    "AtomicPublishHostError",
    "execute_atomic_publish_plan",
)
