"""Bounded Host-owned snapshot of an Adapter workspace.

The snapshot is metadata-only: it records paths, object kinds, sizes and
content digests, never file bytes.  It is deliberately conservative because
the workspace is an untrusted execution boundary.  Missing, unsafe, raced or
over-capacity trees produce a non-complete disposition and must not support a
passing Trial judgment.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path


class WorkspaceSnapshotError(ValueError):
    """The workspace snapshot contract cannot be evaluated."""


_VERSION = "stage-d-workspace-snapshot-v1"


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise WorkspaceSnapshotError("workspace snapshot is not canonical JSON") from error


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _result(
    *,
    disposition: str,
    entries: list[dict[str, object]] | None = None,
    total_bytes: int = 0,
    reason: str | None = None,
) -> dict[str, object]:
    body: dict[str, object] = {
        "snapshot_version": _VERSION,
        "disposition": disposition,
        "entry_count": len(entries or []),
        "total_bytes": total_bytes,
        "entries": entries or [],
    }
    if reason is not None:
        body["reason"] = reason
    body["snapshot_digest"] = _digest(body)
    return body


def _file_entry(path: Path, relative_path: str, metadata: os.stat_result) -> tuple[dict[str, object], int]:
    if metadata.st_nlink != 1:
        raise WorkspaceSnapshotError("hardlink entry is not allowed")
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise WorkspaceSnapshotError("workspace file cannot be opened safely") from error
    try:
        opened = os.fstat(descriptor)
        identity = (metadata.st_dev, metadata.st_ino, metadata.st_nlink)
        if (opened.st_dev, opened.st_ino, opened.st_nlink) != identity:
            raise WorkspaceSnapshotError("workspace file changed before read")
        hasher = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(descriptor, 1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
            total += len(chunk)
        closed = os.fstat(descriptor)
        if (
            (closed.st_dev, closed.st_ino, closed.st_nlink) != identity
            or closed.st_size != total
        ):
            raise WorkspaceSnapshotError("workspace file changed during read")
    finally:
        os.close(descriptor)
    return (
        {
            "relative_path": relative_path,
            "object_kind": "regular",
            "content_sha256": "sha256:" + hasher.hexdigest(),
            "byte_count": total,
            "mode": stat.S_IMODE(metadata.st_mode),
            "nlink": metadata.st_nlink,
        },
        total,
    )


def snapshot_workspace(
    root: Path,
    *,
    max_entries: int = 256,
    max_bytes: int = 2 * 1024 * 1024,
) -> dict[str, object]:
    """Return a bounded metadata snapshot with a mechanical disposition."""

    if type(max_entries) is not int or max_entries < 1:
        raise WorkspaceSnapshotError("max_entries must be a positive integer")
    if type(max_bytes) is not int or max_bytes < 1:
        raise WorkspaceSnapshotError("max_bytes must be a positive integer")
    path = Path(root)
    try:
        root_stat = path.lstat()
    except FileNotFoundError:
        return _result(disposition="missing", reason="workspace_missing")
    except OSError:
        return _result(disposition="unsafe", reason="workspace_stat_failed")
    if stat.S_ISLNK(root_stat.st_mode):
        return _result(disposition="unsafe", reason="workspace_root_symlink")
    if not stat.S_ISDIR(root_stat.st_mode):
        return _result(disposition="unsafe", reason="workspace_root_not_directory")

    entries: list[dict[str, object]] = []
    total_bytes = 0

    def walk(directory: Path, prefix: str) -> str | None:
        nonlocal total_bytes
        try:
            with os.scandir(directory) as iterator:
                children = sorted(iterator, key=lambda item: item.name)
            for child in children:
                relative = f"{prefix}/{child.name}" if prefix else child.name
                try:
                    metadata = child.stat(follow_symlinks=False)
                except OSError:
                    return "workspace_entry_stat_failed"
                mode = metadata.st_mode
                if stat.S_ISLNK(mode):
                    return "workspace_symlink"
                if len(entries) >= max_entries:
                    return "workspace_entry_limit"
                if stat.S_ISDIR(mode):
                    entries.append(
                        {
                            "relative_path": relative,
                            "object_kind": "directory",
                            "mode": stat.S_IMODE(mode),
                            "nlink": metadata.st_nlink,
                        }
                    )
                    failure = walk(Path(child.path), relative)
                    if failure is not None:
                        return failure
                    continue
                if not stat.S_ISREG(mode):
                    return "workspace_special_file"
                if total_bytes + metadata.st_size > max_bytes:
                    return "workspace_byte_limit"
                entry, byte_count = _file_entry(Path(child.path), relative, metadata)
                if total_bytes + byte_count > max_bytes:
                    return "workspace_byte_limit"
                total_bytes += byte_count
                entries.append(entry)
        except OSError:
            return "workspace_directory_read_failed"
        return None

    try:
        reason = walk(path, "")
    except WorkspaceSnapshotError as error:
        return _result(disposition="unsafe", reason=str(error))
    if reason is not None:
        disposition = "truncated" if reason in {"workspace_entry_limit", "workspace_byte_limit"} else "unsafe"
        return _result(
            disposition=disposition,
            entries=entries,
            total_bytes=total_bytes,
            reason=reason,
        )
    return _result(disposition="complete", entries=entries, total_bytes=total_bytes)


def write_workspace_snapshot(path: Path, snapshot: dict[str, object]) -> None:
    """Write one immutable canonical snapshot artifact."""

    if path.exists():
        raise WorkspaceSnapshotError("workspace snapshot artifact already exists")
    path.write_bytes(_canonical(snapshot) + b"\n")


__all__ = [
    "WorkspaceSnapshotError",
    "snapshot_workspace",
    "write_workspace_snapshot",
]
