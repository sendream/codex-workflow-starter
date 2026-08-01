"""Bounded descriptor-relative Workspace observer for raw g10 evidence."""

from __future__ import annotations

import base64
import binascii
import errno
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from shared.canonical import canonical_bytes, digest_value


class WorkspaceObservationError(ValueError):
    """The live Workspace cannot produce one bounded source observation."""


@dataclass(frozen=True, slots=True)
class CandidateResultCapture:
    record: Mapping[str, object]
    content: bytes | None


_ENTRY_LIMIT = 128
_CONTENT_LIMIT = 786_432
_PATH_LIMIT = 255
_DEPTH_LIMIT = 32
_RESULT_OUTER_LIMIT = 4 * 1024 * 1024
_KINDS = {
    "regular", "directory", "symlink", "hardlink", "fifo", "socket",
    "device", "mount_escape", "other",
}
_DISPOSITION_REASON = {
    "unsafe_object": "workspace_unsafe_object",
    "invalid_utf8_path": "workspace_invalid_utf8_path",
    "unstable": "workspace_unstable",
    "path_limit_exceeded": "workspace_path_limit_exceeded",
    "depth_limit_exceeded": "workspace_depth_limit_exceeded",
    "entry_limit_exceeded": "workspace_entry_limit_exceeded",
    "content_limit_exceeded": "workspace_content_limit_exceeded",
}
_FACT_FIELDS = {
    "artifact_digest",
    "failure_reason_code",
    "identity",
    "observation",
    "process_fact_digest",
    "record_type",
    "schema_version",
}
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_SOURCE_INSTABILITY_ERRNOS = frozenset(
    {
        errno.EACCES,
        errno.ENOENT,
        errno.ENOTDIR,
        errno.ELOOP,
        errno.EPERM,
    }
)


def _fail(message: str) -> WorkspaceObservationError:
    return WorkspaceObservationError(message)


def _require_source_instability(error: OSError, message: str) -> None:
    """Fail closed unless one exact source-race/permission errno occurred."""

    if error.errno not in _SOURCE_INSTABILITY_ERRNOS:
        raise _fail(message) from error


def _kind(metadata: os.stat_result, root_device: int) -> str:
    if metadata.st_dev != root_device:
        return "mount_escape"
    mode = metadata.st_mode
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISREG(mode):
        return "regular" if metadata.st_nlink == 1 else "hardlink"
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISFIFO(mode):
        return "fifo"
    if stat.S_ISSOCK(mode):
        return "socket"
    if stat.S_ISCHR(mode) or stat.S_ISBLK(mode):
        return "device"
    return "other"


def _same(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev,
        left.st_ino,
        left.st_mode,
        left.st_nlink,
        left.st_size,
        left.st_uid,
        left.st_gid,
        left.st_mtime_ns,
        left.st_ctime_ns,
    ) == (
        right.st_dev,
        right.st_ino,
        right.st_mode,
        right.st_nlink,
        right.st_size,
        right.st_uid,
        right.st_gid,
        right.st_mtime_ns,
        right.st_ctime_ns,
    )


def _path_digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _journal_entry(path: bytes, kind: str, metadata: os.stat_result) -> dict[str, object]:
    value: dict[str, object] = {
        "relative_path_bytes_base64": base64.b64encode(path).decode("ascii"),
        "object_kind": kind,
        "mode": stat.S_IMODE(metadata.st_mode),
        "uid": metadata.st_uid,
        "gid": metadata.st_gid,
        "nlink": metadata.st_nlink,
    }
    if kind == "regular":
        value["byte_count"] = metadata.st_size
    return value


def _observation_digest(value: Mapping[str, object]) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()


def _depth_first_order(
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
            raise _fail("Workspace observation contains an orphan path")
        children.setdefault(parent, []).append(path)
    ordered: list[bytes] = []

    def visit(parent: bytes) -> None:
        for path in sorted(children.get(parent, [])):
            ordered.append(path)
            if by_path[path].get("object_kind") == "directory":
                visit(path)

    visit(b"")
    if len(ordered) != len(paths):
        raise _fail("Workspace observation hierarchy does not close")
    return ordered


def _first_deterministic_failure(
    traversal_order: list[bytes],
    paths: list[bytes],
    entries: list[dict[str, object]],
) -> tuple[str, bytes, str] | None:
    by_path = dict(zip(paths, entries, strict=True))
    content_count = 0
    for ordinal, path in enumerate(traversal_order, start=1):
        entry = by_path[path]
        kind = str(entry["object_kind"])
        if kind not in {"regular", "directory"}:
            return "unsafe_object", path, kind
        try:
            path.decode("utf-8", errors="strict")
        except UnicodeError:
            return "invalid_utf8_path", path, kind
        if len(path) > _PATH_LIMIT:
            return "path_limit_exceeded", path, kind
        if len(path.split(b"/")) > _DEPTH_LIMIT:
            return "depth_limit_exceeded", path, kind
        if ordinal > _ENTRY_LIMIT:
            return "entry_limit_exceeded", path, kind
        if kind == "regular":
            content_count = min(
                _CONTENT_LIMIT + 1,
                content_count + int(entry["byte_count"]),
            )
            if content_count > _CONTENT_LIMIT:
                return "content_limit_exceeded", path, kind
    return None


def observe_workspace(root_fd: int) -> dict[str, object]:
    """Observe metadata only, stopping at the first deterministic bound."""

    if type(root_fd) is not int or root_fd < 0:
        raise _fail("Workspace root FD is invalid")
    try:
        root_before = os.fstat(root_fd)
    except OSError as error:
        raise _fail("Workspace root FD is unavailable") from error
    if not stat.S_ISDIR(root_before.st_mode):
        raise _fail("Workspace root FD is not a directory")
    root_device = root_before.st_dev
    entries: list[dict[str, object]] = []
    content_count = 0
    maximum_path = 0
    maximum_depth = 0
    selected: tuple[str, bytes, str] | None = None

    def choose(disposition: str, path: bytes, kind: str) -> None:
        nonlocal selected
        if selected is None:
            selected = disposition, path, kind

    def walk(directory_fd: int, prefix: bytes, depth: int) -> None:
        nonlocal content_count, maximum_path, maximum_depth
        if selected is not None:
            return
        try:
            parent_before = os.fstat(directory_fd)
        except OSError as error:
            _require_source_instability(
                error,
                "Workspace directory metadata observation failed",
            )
            choose("unstable", prefix or b".", "directory")
            return
        try:
            raw_names = sorted(os.fsencode(name) for name in os.listdir(directory_fd))
        except OSError as error:
            _require_source_instability(
                error,
                "Workspace directory enumeration failed",
            )
            choose("unstable", prefix or b".", "directory")
            return
        for raw_name in raw_names:
            if selected is not None:
                break
            relative = raw_name if not prefix else prefix + b"/" + raw_name
            current_depth = depth + 1
            maximum_path = max(maximum_path, len(relative))
            maximum_depth = max(maximum_depth, current_depth)
            try:
                before = os.stat(raw_name, dir_fd=directory_fd, follow_symlinks=False)
            except OSError as error:
                _require_source_instability(
                    error,
                    "Workspace entry metadata observation failed",
                )
                choose("unstable", relative, "other")
                break
            object_kind = _kind(before, root_device)
            entries.append(_journal_entry(relative, object_kind, before))
            if object_kind == "regular":
                # Journal aggregates describe every recorded regular entry,
                # including the entry that first crosses an earlier path,
                # depth, or entry-count boundary.  This keeps the aggregate
                # mechanically derivable from the bounded journal.
                content_count = min(
                    _CONTENT_LIMIT + 1,
                    content_count + before.st_size,
                )
            if object_kind not in {"regular", "directory"}:
                choose("unsafe_object", relative, object_kind)
                break
            try:
                relative.decode("utf-8", errors="strict")
            except UnicodeError:
                choose("invalid_utf8_path", relative, object_kind)
                break
            if len(relative) > _PATH_LIMIT:
                choose("path_limit_exceeded", relative, object_kind)
                break
            if current_depth > _DEPTH_LIMIT:
                choose("depth_limit_exceeded", relative, object_kind)
                break
            if len(entries) > _ENTRY_LIMIT:
                choose("entry_limit_exceeded", relative, object_kind)
                break
            if object_kind == "regular":
                if content_count > _CONTENT_LIMIT:
                    choose("content_limit_exceeded", relative, object_kind)
                continue
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            try:
                child_fd = os.open(raw_name, flags, dir_fd=directory_fd)
            except OSError as error:
                _require_source_instability(
                    error,
                    "Workspace source directory open failed",
                )
                choose("unstable", relative, object_kind)
                break
            try:
                try:
                    opened = os.fstat(child_fd)
                except OSError as error:
                    _require_source_instability(
                        error,
                        "Workspace opened directory metadata failed",
                    )
                    choose("unstable", relative, object_kind)
                else:
                    if not _same(before, opened):
                        choose("unstable", relative, object_kind)
                    else:
                        walk(child_fd, relative, current_depth)
            finally:
                os.close(child_fd)
            try:
                rebound = os.stat(raw_name, dir_fd=directory_fd, follow_symlinks=False)
            except OSError as error:
                _require_source_instability(
                    error,
                    "Workspace entry binding recheck failed",
                )
                choose("unstable", relative, object_kind)
                break
            if not _same(before, rebound):
                choose("unstable", relative, object_kind)
                break
        try:
            parent_after = os.fstat(directory_fd)
        except OSError as error:
            _require_source_instability(
                error,
                "Workspace directory metadata recheck failed",
            )
            choose("unstable", prefix or b".", "directory")
        else:
            if not _same(parent_before, parent_after):
                choose("unstable", prefix or b".", "directory")

    root_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        root_flags |= os.O_NOFOLLOW
    try:
        readable_root_fd = os.open(".", root_flags, dir_fd=root_fd)
    except OSError as error:
        _require_source_instability(
            error,
            "Workspace root cannot be opened for observation",
        )
        choose("unstable", b".", "directory")
    else:
        try:
            try:
                opened_root = os.fstat(readable_root_fd)
            except OSError as error:
                _require_source_instability(
                    error,
                    "Workspace opened root metadata failed",
                )
                choose("unstable", b".", "directory")
            else:
                if not _same(root_before, opened_root):
                    choose("unstable", b".", "directory")
                else:
                    walk(readable_root_fd, b"", 0)
        finally:
            os.close(readable_root_fd)
    try:
        root_after = os.fstat(root_fd)
    except OSError as error:
        _require_source_instability(
            error,
            "Workspace root metadata recheck failed",
        )
        choose("unstable", b".", "directory")
    else:
        if not _same(root_before, root_after):
            choose("unstable", b".", "directory")
    disposition = "complete" if selected is None else selected[0]
    entries.sort(
        key=lambda entry: base64.b64decode(
            str(entry["relative_path_bytes_base64"]),
            validate=True,
        )
    )
    domain = {
        "snapshot_disposition": disposition,
        "entry_count": min(len(entries), _ENTRY_LIMIT + 1),
        "regular_content_byte_count": min(content_count, _CONTENT_LIMIT + 1),
        "entries": entries,
    }
    reason = None if selected is None else _DISPOSITION_REASON[selected[0]]
    offending_path = None if selected is None else _path_digest(selected[1])
    offending_kind = None if selected is None else selected[2]
    value = {
        **domain,
        "workspace_observation_sha256": _observation_digest(domain),
        "failure_reason_code": reason,
        "first_offending_path_sha256": offending_path,
        "first_offending_object_kind": offending_kind,
        "maximum_path_bytes": maximum_path,
        "maximum_depth": maximum_depth,
    }
    return validate_workspace_observation(value)


def capture_candidate_result(
    root_fd: int,
    *,
    name: bytes = b"candidate-result.json",
) -> CandidateResultCapture:
    """Capture one distinguished result without following an unsafe entry."""

    if type(root_fd) is not int or root_fd < 0 or type(name) is not bytes or not name or b"/" in name:
        raise _fail("Candidate result capture identity is invalid")
    path_sha = _path_digest(name)
    try:
        parent_before = os.fstat(root_fd)
    except OSError as error:
        raise _fail("Candidate result parent metadata failed") from error
    try:
        before = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
    except FileNotFoundError:
        return CandidateResultCapture(
            record={"availability": "missing", "source": "broker_workspace_file"},
            content=None,
        )
    except OSError as error:
        _require_source_instability(
            error,
            "Candidate result metadata observation failed",
        )
        return CandidateResultCapture(
            record={
                "availability": "unstable",
                "source": "broker_workspace_file",
                "object_kind": "other",
                "relative_path_sha256": path_sha,
                "instability_reason": "open_failed",
            },
            content=None,
        )
    kind = _kind(before, parent_before.st_dev)
    if kind != "regular":
        return CandidateResultCapture(
            record={
                "availability": "unsafe",
                "source": "broker_workspace_file",
                "object_kind": kind,
                "relative_path_sha256": path_sha,
            },
            content=None,
        )
    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(name, flags, dir_fd=root_fd)
    except OSError as error:
        _require_source_instability(
            error,
            "Candidate result open failed",
        )
        return CandidateResultCapture(
            record={
                "availability": "unstable",
                "source": "broker_workspace_file",
                "object_kind": "regular",
                "relative_path_sha256": path_sha,
                "instability_reason": "open_failed",
            },
            content=None,
        )
    state = "available"
    content: bytes | None = None
    try:
        try:
            opened = os.fstat(descriptor)
        except OSError as error:
            _require_source_instability(
                error,
                "Candidate result opened metadata failed",
            )
            state = "binding_changed"
        else:
            if not _same(before, opened):
                state = "binding_changed"
            elif opened.st_size > _RESULT_OUTER_LIMIT:
                raise _fail("Candidate result exceeds the Sandbox single-file ceiling")
            else:
                content = b""
                while len(content) <= _RESULT_OUTER_LIMIT:
                    try:
                        chunk = os.read(
                            descriptor,
                            min(
                                65_536,
                                _RESULT_OUTER_LIMIT + 1 - len(content),
                            ),
                        )
                    except OSError as error:
                        _require_source_instability(
                            error,
                            "Candidate result read failed",
                        )
                        state = "metadata_changed"
                        content = None
                        break
                    if not chunk:
                        break
                    content += chunk
                if state == "available":
                    try:
                        completed = os.fstat(descriptor)
                    except OSError as error:
                        _require_source_instability(
                            error,
                            "Candidate result metadata recheck failed",
                        )
                        state = "metadata_changed"
                        content = None
                    else:
                        if (
                            not _same(opened, completed)
                            or len(content) != opened.st_size
                        ):
                            state = "metadata_changed"
                            content = None
    finally:
        os.close(descriptor)
    try:
        rebound = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
    except OSError as error:
        _require_source_instability(
            error,
            "Candidate result binding recheck failed",
        )
        state = "parent_changed"
        content = None
    else:
        try:
            parent_after = os.fstat(root_fd)
        except OSError as error:
            _require_source_instability(
                error,
                "Candidate result parent metadata recheck failed",
            )
            state = "parent_changed"
            content = None
        else:
            if not _same(parent_before, parent_after):
                state = "parent_changed"
                content = None
            elif not _same(before, rebound):
                state = "binding_changed"
                content = None
    if state != "available":
        return CandidateResultCapture(
            record={
                "availability": "unstable",
                "source": "broker_workspace_file",
                "object_kind": "regular",
                "relative_path_sha256": path_sha,
                "instability_reason": state,
            },
            content=None,
        )
    assert content is not None
    return CandidateResultCapture(
        record={
            "availability": "available",
            "source": "broker_workspace_file",
            "byte_count": len(content),
            "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
        },
        content=content,
    )


def capture_complete_snapshot(snapshot_root: Path) -> dict[str, object]:
    """Read a Grader-owned strict Snapshot into the complete raw inventory."""

    root = Path(snapshot_root)
    try:
        root_meta = root.stat(follow_symlinks=False)
    except OSError as error:
        raise _fail("strict Snapshot root is unavailable") from error
    if not stat.S_ISDIR(root_meta.st_mode):
        raise _fail("strict Snapshot root is not a directory")
    entries: list[dict[str, object]] = []
    total = 0
    for path in sorted(
        (item for item in root.rglob("*")),
        key=lambda item: item.relative_to(root).as_posix().encode("utf-8"),
    ):
        relative = path.relative_to(root).as_posix()
        relative_bytes = relative.encode("utf-8", errors="strict")
        metadata = path.stat(follow_symlinks=False)
        if len(relative_bytes) > _PATH_LIMIT or len(path.relative_to(root).parts) > _DEPTH_LIMIT:
            raise _fail("strict Snapshot path exceeds raw evidence bounds")
        common: dict[str, object] = {
            "relative_path": relative,
            "mode": stat.S_IMODE(metadata.st_mode),
            "uid": metadata.st_uid,
            "gid": metadata.st_gid,
            "nlink": metadata.st_nlink,
        }
        if stat.S_ISDIR(metadata.st_mode):
            common["object_kind"] = "directory"
        elif stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
            flags = os.O_RDONLY | os.O_CLOEXEC
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            descriptor = os.open(path, flags)
            try:
                opened = os.fstat(descriptor)
                if not _same(metadata, opened):
                    raise _fail("strict Snapshot file binding changed")
                content = b""
                while True:
                    chunk = os.read(descriptor, 65_536)
                    if not chunk:
                        break
                    content += chunk
                if len(content) != opened.st_size or not _same(opened, os.fstat(descriptor)):
                    raise _fail("strict Snapshot file metadata changed")
            finally:
                os.close(descriptor)
            common.update(
                {
                    "object_kind": "regular",
                    "byte_count": len(content),
                    "content_base64": base64.b64encode(content).decode("ascii"),
                    "content_sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
                }
            )
            total += len(content)
        else:
            raise _fail("strict Snapshot contains an unsafe entry")
        entries.append(common)
    if len(entries) > _ENTRY_LIMIT or total > _CONTENT_LIMIT:
        raise _fail("strict Snapshot exceeds raw evidence bounds")
    workspace: dict[str, object] = {
        "snapshot_disposition": "complete",
        "entry_count": len(entries),
        "content_byte_count": total,
        "entries": entries,
    }
    workspace["tree_digest"] = digest_value(workspace)
    return workspace


def validate_workspace_observation(value: object) -> dict[str, object]:
    try:
        record = json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("Workspace observation is not canonical JSON") from error
    exact = {
        "entries", "entry_count", "failure_reason_code", "first_offending_object_kind",
        "first_offending_path_sha256", "maximum_depth", "maximum_path_bytes",
        "regular_content_byte_count", "snapshot_disposition", "workspace_observation_sha256",
    }
    if type(record) is not dict or set(record) != exact:
        raise _fail("Workspace observation fields are not exact")
    entries = record["entries"]
    if type(entries) is not list or len(entries) > _ENTRY_LIMIT + 1:
        raise _fail("Workspace observation journal is not bounded")
    paths: list[bytes] = []
    for raw in entries:
        if type(raw) is not dict:
            raise _fail("Workspace observation entry is not an object")
        kind = raw.get("object_kind")
        fields = {"gid", "mode", "nlink", "object_kind", "relative_path_bytes_base64", "uid"}
        if kind == "regular":
            fields.add("byte_count")
        if kind not in _KINDS or set(raw) != fields:
            raise _fail("Workspace observation entry fields are invalid")
        try:
            path = base64.b64decode(raw["relative_path_bytes_base64"], validate=True)
        except (binascii.Error, ValueError, TypeError) as error:
            raise _fail("Workspace observation path is invalid Base64") from error
        if base64.b64encode(path).decode("ascii") != raw["relative_path_bytes_base64"]:
            raise _fail("Workspace observation path is noncanonical Base64")
        if not path or any(
            component in {b"", b".", b".."}
            for component in path.split(b"/")
        ):
            raise _fail("Workspace observation path components are invalid")
        paths.append(path)
        for field in fields - {"object_kind", "relative_path_bytes_base64"}:
            if type(raw[field]) is not int or raw[field] < 0:
                raise _fail("Workspace observation metadata is invalid")
        if kind == "regular" and raw["nlink"] != 1:
            raise _fail("regular Workspace observation entry is not single-link")
        if kind == "hardlink" and raw["nlink"] < 2:
            raise _fail("hardlink Workspace observation entry has one link")
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise _fail("Workspace observation paths are not uniquely byte-sorted")
    traversal_order = _depth_first_order(paths, entries)
    deterministic_failure = _first_deterministic_failure(
        traversal_order,
        paths,
        entries,
    )
    for field in ("entry_count", "regular_content_byte_count", "maximum_depth", "maximum_path_bytes"):
        if type(record[field]) is not int or record[field] < 0:
            raise _fail("Workspace observation aggregate is invalid")
    if record["entry_count"] != len(entries):
        raise _fail("Workspace observation entry count drifted")
    computed_content = min(
        _CONTENT_LIMIT + 1,
        sum(
            int(entry.get("byte_count", 0))
            for entry in entries
            if entry.get("object_kind") == "regular"
        ),
    )
    computed_path = max((len(path) for path in paths), default=0)
    computed_depth = max((len(path.split(b"/")) for path in paths), default=0)
    if record["regular_content_byte_count"] != computed_content:
        raise _fail("Workspace observation content aggregate drifted")
    disposition = record["snapshot_disposition"]
    if disposition == "complete":
        if (
            record["failure_reason_code"] is not None
            or record["first_offending_path_sha256"] is not None
            or record["first_offending_object_kind"] is not None
            or record["entry_count"] > _ENTRY_LIMIT
            or record["regular_content_byte_count"] > _CONTENT_LIMIT
            or record["maximum_depth"] > _DEPTH_LIMIT
            or record["maximum_path_bytes"] > _PATH_LIMIT
            or record["maximum_depth"] != computed_depth
            or record["maximum_path_bytes"] != computed_path
            or any(
                entry.get("object_kind") not in {"regular", "directory"}
                for entry in entries
            )
            or deterministic_failure is not None
        ):
            raise _fail("complete Workspace observation carries failure state")
    elif disposition in _DISPOSITION_REASON:
        if (
            record["failure_reason_code"] != _DISPOSITION_REASON[disposition]
            or type(record["first_offending_path_sha256"]) is not str
            or _DIGEST.fullmatch(record["first_offending_path_sha256"])
            is None
            or record["first_offending_object_kind"] not in _KINDS
        ):
            raise _fail("Workspace observation failure join drifted")
        path_digest = str(record["first_offending_path_sha256"])
        matching = [
            (path, entry)
            for path, entry in zip(paths, entries, strict=True)
            if _path_digest(path) == path_digest
        ]
        if disposition == "unstable":
            if (
                record["maximum_path_bytes"] < computed_path
                or record["maximum_depth"] < computed_depth
                or deterministic_failure is not None
            ):
                raise _fail("unstable Workspace aggregates under-report")
        else:
            if len(matching) != 1:
                raise _fail("Workspace failure does not bind one journal entry")
            offending_path, offending_entry = matching[0]
            if (
                offending_entry.get("object_kind")
                != record["first_offending_object_kind"]
                or record["maximum_path_bytes"] != computed_path
                or record["maximum_depth"] != computed_depth
            ):
                raise _fail("Workspace failure aggregate or object drifted")
            if deterministic_failure != (
                disposition,
                offending_path,
                offending_entry.get("object_kind"),
            ) or offending_path != traversal_order[-1]:
                raise _fail("Workspace failure is not the first observed condition")
            if disposition == "invalid_utf8_path":
                try:
                    offending_path.decode("utf-8", errors="strict")
                except UnicodeError:
                    pass
                else:
                    raise _fail("invalid-UTF-8 disposition names UTF-8 data")
            elif disposition == "path_limit_exceeded":
                if len(offending_path) <= _PATH_LIMIT:
                    raise _fail("path-limit disposition did not cross its cap")
            elif disposition == "depth_limit_exceeded":
                if len(offending_path.split(b"/")) <= _DEPTH_LIMIT:
                    raise _fail("depth-limit disposition did not cross its cap")
            elif disposition == "entry_limit_exceeded":
                if (
                    len(entries) != _ENTRY_LIMIT + 1
                    or offending_path != traversal_order[-1]
                ):
                    raise _fail("entry-limit disposition is not the 129th entry")
            elif disposition == "content_limit_exceeded":
                if (
                    computed_content != _CONTENT_LIMIT + 1
                    or offending_entry.get("object_kind") != "regular"
                ):
                    raise _fail("content-limit disposition did not cross its cap")
            elif disposition == "unsafe_object" and offending_entry.get(
                "object_kind"
            ) in {"regular", "directory"}:
                raise _fail("unsafe-object disposition names a safe entry")
    else:
        raise _fail("Workspace observation disposition is unknown")
    domain = {
        "snapshot_disposition": disposition,
        "entry_count": record["entry_count"],
        "regular_content_byte_count": record["regular_content_byte_count"],
        "entries": entries,
    }
    if record["workspace_observation_sha256"] != _observation_digest(domain):
        raise _fail("Workspace observation digest drifted")
    return record


def validate_workspace_failure_fact(value: object) -> dict[str, object]:
    try:
        fact = json.loads(canonical_bytes(value))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("Workspace failure fact is not canonical JSON") from error
    if not isinstance(fact, dict) or set(fact) != _FACT_FIELDS:
        raise _fail("Workspace failure fact fields are not exact")
    identity = fact.get("identity")
    if (
        fact.get("record_type") != "workspace_observation_failure"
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
        raise _fail("Workspace failure fact binding is invalid")
    observation = validate_workspace_observation(fact.get("observation"))
    if (
        observation["snapshot_disposition"] == "complete"
        or fact.get("failure_reason_code")
        != observation.get("failure_reason_code")
    ):
        raise _fail("Workspace failure fact does not describe a failure")
    body = dict(fact)
    supplied = body.pop("artifact_digest")
    if supplied != digest_value(body):
        raise _fail("Workspace failure fact digest drifted")
    return fact


def build_workspace_failure_fact(
    *,
    identity: Mapping[str, object],
    process_fact_digest: str,
    observation: Mapping[str, object],
) -> dict[str, object]:
    checked = validate_workspace_observation(observation)
    if checked["snapshot_disposition"] == "complete":
        raise _fail("complete observation cannot become a failure fact")
    body: dict[str, object] = {
        "record_type": "workspace_observation_failure",
        "schema_version": 1,
        "identity": json.loads(canonical_bytes(identity)),
        "process_fact_digest": process_fact_digest,
        "failure_reason_code": checked["failure_reason_code"],
        "observation": checked,
    }
    body["artifact_digest"] = digest_value(body)
    return validate_workspace_failure_fact(body)


def distinguished_result_failure_observation(
    complete_observation: Mapping[str, object],
    candidate_result_capture: Mapping[str, object],
) -> dict[str, object]:
    """Bind an unsafe or unstable distinguished result to Workspace failure."""

    checked = validate_workspace_observation(dict(complete_observation))
    if checked["snapshot_disposition"] != "complete":
        raise _fail(
            "distinguished-result conversion requires a complete observation"
        )
    try:
        capture = json.loads(canonical_bytes(candidate_result_capture))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise _fail("Candidate result capture is not canonical JSON") from error
    if not isinstance(capture, dict) or capture.get(
        "source"
    ) != "broker_workspace_file":
        raise _fail("Candidate result capture source is invalid")
    availability = capture.get("availability")
    if availability == "unsafe":
        exact = {
            "availability",
            "object_kind",
            "relative_path_sha256",
            "source",
        }
        disposition = "unsafe_object"
        object_kind = capture.get("object_kind")
        if object_kind not in _KINDS - {"regular"}:
            raise _fail("unsafe Candidate result object kind is invalid")
    elif availability == "unstable":
        exact = {
            "availability",
            "instability_reason",
            "object_kind",
            "relative_path_sha256",
            "source",
        }
        disposition = "unstable"
        object_kind = capture.get("object_kind")
        if (
            object_kind not in _KINDS
            or capture.get("instability_reason")
            not in {
                "open_failed",
                "binding_changed",
                "metadata_changed",
                "parent_changed",
            }
        ):
            raise _fail("unstable Candidate result capture is invalid")
    else:
        raise _fail("Candidate result capture is not unsafe or unstable")
    expected_path = _path_digest(b"candidate-result.json")
    if (
        set(capture) != exact
        or capture.get("relative_path_sha256") != expected_path
    ):
        raise _fail("Candidate result capture path binding is invalid")
    domain = {
        "snapshot_disposition": disposition,
        "entry_count": checked["entry_count"],
        "regular_content_byte_count": checked[
            "regular_content_byte_count"
        ],
        "entries": checked["entries"],
    }
    value = {
        **domain,
        "workspace_observation_sha256": _observation_digest(domain),
        "failure_reason_code": _DISPOSITION_REASON[disposition],
        "first_offending_path_sha256": expected_path,
        "first_offending_object_kind": object_kind,
        "maximum_path_bytes": max(
            int(checked["maximum_path_bytes"]),
            len(b"candidate-result.json"),
        ),
        "maximum_depth": max(int(checked["maximum_depth"]), 1),
    }
    return validate_workspace_observation(value)


def source_snapshot_failure_observation(
    complete_observation: Mapping[str, object],
    *,
    reason_code: str = "snapshot_io_failed",
    repeated_observation: Mapping[str, object] | None = None,
    offending_path: str | bytes | None,
    object_kind: str | None,
) -> dict[str, object]:
    """Reconcile one strict-Snapshot source reason with a fresh Host journal."""

    checked = validate_workspace_observation(dict(complete_observation))
    if checked["snapshot_disposition"] != "complete":
        raise _fail("strict Snapshot failure requires a prior complete observation")
    disposition_by_reason = {
        "source_name_not_utf8": "invalid_utf8_path",
        "source_link_count_invalid": "unsafe_object",
        "source_mount_crossing": "unsafe_object",
        "unsupported_source_entry": "unsafe_object",
        "source_binding_changed": "unstable",
        "source_directory_changed": "unstable",
        "source_directory_unavailable": "unstable",
        "source_metadata_changed": "unstable",
        "source_open_failed": "unstable",
        "snapshot_io_failed": "unstable",
        "snapshot_depth_exceeded": "depth_limit_exceeded",
        "snapshot_entry_count_exceeded": "entry_limit_exceeded",
        "snapshot_file_count_exceeded": "entry_limit_exceeded",
        "snapshot_single_file_exceeded": "content_limit_exceeded",
        "snapshot_total_bytes_exceeded": "content_limit_exceeded",
    }
    try:
        expected = disposition_by_reason[reason_code]
    except KeyError as error:
        raise _fail("strict Snapshot source reason is unmapped") from error
    if (
        (
            not isinstance(offending_path, str)
            and not isinstance(offending_path, bytes)
        )
        or not offending_path
        or object_kind not in _KINDS
    ):
        raise _fail(
            "strict Snapshot source reason lacks exact offending context"
        )
    if repeated_observation is not None:
        repeated = validate_workspace_observation(
            dict(repeated_observation)
        )
        if repeated["snapshot_disposition"] == expected:
            return repeated
        if expected != "unstable" or repeated["snapshot_disposition"] != "complete":
            raise _fail("strict Snapshot reason conflicts with repeated observation")
    elif expected != "unstable":
        raise _fail("strict Snapshot reason needs a matching repeated observation")
    raw_path = (
        offending_path
        if isinstance(offending_path, bytes)
        else offending_path.encode("utf-8", errors="surrogateescape")
    )
    domain = {
        "snapshot_disposition": expected,
        "entry_count": checked["entry_count"],
        "regular_content_byte_count": checked["regular_content_byte_count"],
        "entries": checked["entries"],
    }
    value = {
        **domain,
        "workspace_observation_sha256": _observation_digest(domain),
        "failure_reason_code": _DISPOSITION_REASON[expected],
        "first_offending_path_sha256": _path_digest(raw_path),
        "first_offending_object_kind": object_kind,
        "maximum_path_bytes": checked["maximum_path_bytes"],
        "maximum_depth": checked["maximum_depth"],
    }
    return validate_workspace_observation(value)


__all__ = [
    "CandidateResultCapture",
    "WorkspaceObservationError",
    "build_workspace_failure_fact",
    "capture_candidate_result",
    "capture_complete_snapshot",
    "distinguished_result_failure_observation",
    "observe_workspace",
    "source_snapshot_failure_observation",
    "validate_workspace_observation",
    "validate_workspace_failure_fact",
]
