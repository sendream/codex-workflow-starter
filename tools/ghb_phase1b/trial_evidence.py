"""Descriptor-relative allocator and reader for dormant Stage-D trial evidence."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping


_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_LEAF = re.compile(r"^(\d{3})-([0-9a-f]{16})$")
_JOURNAL = re.compile(r"^\.allocation-(\d{3})\.json$")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_JOURNAL_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "authorization_phase",
        "run_id",
        "call_index",
        "trial_id_digest",
        "leaf_name",
        "generation_root_dev",
        "generation_root_ino",
        "leaf_dev",
        "leaf_ino",
        "previous_record_digest",
        "self_digest",
    }
)


class TrialEvidenceError(ValueError):
    """A unique private evidence root cannot be allocated or read safely."""


@dataclass(frozen=True, slots=True)
class TrialEvidenceRoot:
    root: Path
    root_digest: str
    trial_id_digest: str
    call_index: int
    root_dev: int
    root_ino: int
    allocation_record_digest: str


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise TrialEvidenceError("evidence allocation journal is invalid") from error


def _record_digest(value: Mapping[str, object]) -> str:
    body = dict(value)
    body.pop("self_digest", None)
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _open_absolute_directory(path: Path, *, private_final: bool) -> int:
    path = Path(path)
    parts = path.parts
    if not path.is_absolute() or not parts or any(part in {"", ".", ".."} for part in parts[1:]):
        raise TrialEvidenceError("evidence root path is unsafe")
    current_fd = -1
    try:
        current_fd = os.open(
            "/",
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
        for component in parts[1:]:
            next_fd = os.open(
                component,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=current_fd,
            )
            held = os.fstat(next_fd)
            named = os.stat(component, dir_fd=current_fd, follow_symlinks=False)
            if (
                not stat.S_ISDIR(held.st_mode)
                or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
            ):
                os.close(next_fd)
                raise OSError
            os.close(current_fd)
            current_fd = next_fd
        final = os.fstat(current_fd)
        if private_final and (
            final.st_uid != os.getuid() or stat.S_IMODE(final.st_mode) != 0o700
        ):
            raise OSError
        return current_fd
    except OSError as error:
        if current_fd >= 0:
            os.close(current_fd)
        raise TrialEvidenceError("evidence root path is unsafe") from error


def _open_child(parent_fd: int, name: str) -> int:
    fd = -1
    try:
        fd = os.open(
            name,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=parent_fd,
        )
        held = os.fstat(fd)
        named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if (
            not stat.S_ISDIR(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o700
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        return fd
    except OSError as error:
        if fd >= 0:
            os.close(fd)
        raise TrialEvidenceError("evidence root component is unsafe") from error


def _open_or_create_child(parent_fd: int, name: str) -> int:
    try:
        os.mkdir(name, 0o700, dir_fd=parent_fd)
        os.fsync(parent_fd)
    except FileExistsError:
        pass
    return _open_child(parent_fd, name)


def _open_lock(run_fd: int) -> int:
    fd = -1
    try:
        fd = os.open(
            ".allocation.lock",
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=run_fd,
        )
        held = os.fstat(fd)
        named = os.stat(".allocation.lock", dir_fd=run_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        fcntl.flock(fd, fcntl.LOCK_EX)
        locked = os.fstat(fd)
        locked_name = os.stat(".allocation.lock", dir_fd=run_fd, follow_symlinks=False)
        if (locked.st_dev, locked.st_ino) != (locked_name.st_dev, locked_name.st_ino):
            raise OSError
        return fd
    except OSError as error:
        if fd >= 0:
            os.close(fd)
        raise TrialEvidenceError("evidence allocation lock is unsafe") from error


def _validate_record(value: object) -> dict[str, object]:
    if type(value) is not dict or set(value) != _JOURNAL_FIELDS:
        raise TrialEvidenceError("evidence allocation journal is invalid")
    record = value.copy()
    if (
        record["record_type"] != "stage_d_trial_evidence_allocation_v1"
        or record["schema_version"] != 1
        or record["authorization_phase"] not in {"canary", "screen"}
        or type(record["run_id"]) is not str
        or _IDENTIFIER.fullmatch(record["run_id"]) is None
        or type(record["call_index"]) is not int
        or not 1 <= record["call_index"] <= 999
        or type(record["leaf_name"]) is not str
        or _LEAF.fullmatch(record["leaf_name"]) is None
        or not _is_digest(record["trial_id_digest"])
        or type(record["generation_root_dev"]) is not int
        or type(record["generation_root_ino"]) is not int
        or type(record["leaf_dev"]) is not int
        or type(record["leaf_ino"]) is not int
        or min(
            record["generation_root_dev"],
            record["generation_root_ino"],
            record["leaf_dev"],
            record["leaf_ino"],
        )
        < 1
        or (
            record["previous_record_digest"] is not None
            and not _is_digest(record["previous_record_digest"])
        )
        or not _is_digest(record["self_digest"])
        or record["self_digest"] != _record_digest(record)
    ):
        raise TrialEvidenceError("evidence allocation journal is invalid")
    return record


def _read_record(run_fd: int, name: str) -> dict[str, object]:
    fd = -1
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=run_fd)
        held = os.fstat(fd)
        named = os.stat(name, dir_fd=run_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or held.st_size > 16384
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        payload = os.read(fd, 16385)
        after = os.fstat(fd)
        if len(payload) > 16384 or (
            held.st_dev,
            held.st_ino,
            held.st_size,
        ) != (after.st_dev, after.st_ino, after.st_size):
            raise OSError
        decoded = json.loads(payload.decode("utf-8"))
        if _canonical(decoded) != payload:
            raise OSError
        return _validate_record(decoded)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise TrialEvidenceError("evidence allocation journal is unsafe") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _publish_leaf_binding(leaf_fd: int, allocation_record_digest: str) -> None:
    payload = _canonical(
        {
            "record_type": "stage_d_trial_evidence_leaf_binding_v1",
            "allocation_record_digest": allocation_record_digest,
        }
    )
    fd = -1
    try:
        fd = os.open(
            ".allocation-binding.json",
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=leaf_fd,
        )
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError
            offset += written
        os.fsync(fd)
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
            or info.st_size != len(payload)
        ):
            raise OSError
        os.fsync(leaf_fd)
    except OSError as error:
        raise TrialEvidenceError("evidence leaf binding persistence failed") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _validate_leaf_binding(leaf_fd: int, allocation_record_digest: str) -> None:
    fd = -1
    try:
        fd = os.open(
            ".allocation-binding.json",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=leaf_fd,
        )
        held = os.fstat(fd)
        named = os.stat(
            ".allocation-binding.json",
            dir_fd=leaf_fd,
            follow_symlinks=False,
        )
        payload = os.read(fd, 1025)
        after = os.fstat(fd)
        expected = _canonical(
            {
                "record_type": "stage_d_trial_evidence_leaf_binding_v1",
                "allocation_record_digest": allocation_record_digest,
            }
        )
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
            or payload != expected
            or (held.st_dev, held.st_ino, held.st_size)
            != (after.st_dev, after.st_ino, after.st_size)
            or after.st_size != len(expected)
        ):
            raise OSError
    except OSError as error:
        raise TrialEvidenceError("evidence leaf binding is unsafe") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _scan_allocations(
    run_fd: int,
    *,
    generation_identity: tuple[int, int],
    authorization_phase: str,
    run_id: str,
) -> list[dict[str, object]]:
    journal_names: dict[int, str] = {}
    leaf_names: set[str] = set()
    for name in os.listdir(run_fd):
        if name == ".allocation.lock":
            continue
        journal_match = _JOURNAL.fullmatch(name)
        if journal_match is not None:
            journal_names[int(journal_match.group(1))] = name
            continue
        if _LEAF.fullmatch(name) is not None:
            leaf_names.add(name)
            continue
        raise TrialEvidenceError("evidence run contains an unknown leaf")
    if sorted(journal_names) != list(range(1, len(journal_names) + 1)):
        raise TrialEvidenceError("evidence allocation journal is not contiguous")
    records: list[dict[str, object]] = []
    previous_digest: str | None = None
    for index in range(1, len(journal_names) + 1):
        record = _read_record(run_fd, journal_names[index])
        if (
            record["call_index"] != index
            or record["authorization_phase"] != authorization_phase
            or record["run_id"] != run_id
            or (record["generation_root_dev"], record["generation_root_ino"])
            != generation_identity
            or record["previous_record_digest"] != previous_digest
        ):
            raise TrialEvidenceError("evidence allocation journal binding drifted")
        leaf_name = str(record["leaf_name"])
        if leaf_name not in leaf_names:
            raise TrialEvidenceError("evidence allocation leaf is missing")
        leaf_fd = _open_child(run_fd, leaf_name)
        try:
            leaf = os.fstat(leaf_fd)
            if (leaf.st_dev, leaf.st_ino) != (record["leaf_dev"], record["leaf_ino"]):
                raise TrialEvidenceError("evidence allocation leaf identity drifted")
            _validate_leaf_binding(leaf_fd, str(record["self_digest"]))
        finally:
            os.close(leaf_fd)
        previous_digest = str(record["self_digest"])
        records.append(record)
    if leaf_names != {str(record["leaf_name"]) for record in records}:
        raise TrialEvidenceError("evidence run contains an unjournaled leaf")
    return records


def _publish_record(run_fd: int, name: str, record: Mapping[str, object]) -> None:
    payload = _canonical(record)
    fd = -1
    try:
        fd = os.open(
            name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=run_fd,
        )
        offset = 0
        while offset < len(payload):
            written = os.write(fd, payload[offset:])
            if written <= 0:
                raise OSError
            offset += written
        os.fsync(fd)
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
            or info.st_size != len(payload)
        ):
            raise OSError
        os.fsync(run_fd)
    except OSError as error:
        raise TrialEvidenceError("evidence allocation journal persistence failed") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _sealed_root(path: Path, record: Mapping[str, object]) -> TrialEvidenceRoot:
    binding = {
        "root": str(path),
        "root_dev": record["leaf_dev"],
        "root_ino": record["leaf_ino"],
        "allocation_record_digest": record["self_digest"],
    }
    return TrialEvidenceRoot(
        root=path,
        root_digest="sha256:" + hashlib.sha256(_canonical(binding)).hexdigest(),
        trial_id_digest=str(record["trial_id_digest"]),
        call_index=int(record["call_index"]),
        root_dev=int(record["leaf_dev"]),
        root_ino=int(record["leaf_ino"]),
        allocation_record_digest=str(record["self_digest"]),
    )


def allocate_trial_evidence_root(
    *,
    generation_root: Path,
    authorization_phase: str,
    run_id: str,
    call_index: int,
    trial_id: str,
) -> TrialEvidenceRoot:
    """Allocate and journal ``phase/run/NNN-trialdigest`` without following links."""

    generation_root = Path(generation_root)
    if authorization_phase not in {"canary", "screen"}:
        raise TrialEvidenceError("evidence authorization phase is invalid")
    if type(run_id) is not str or _IDENTIFIER.fullmatch(run_id) is None:
        raise TrialEvidenceError("evidence run id is invalid")
    if type(trial_id) is not str or _IDENTIFIER.fullmatch(trial_id) is None:
        raise TrialEvidenceError("evidence trial id is invalid")
    if type(call_index) is not int or not 1 <= call_index <= 999:
        raise TrialEvidenceError("evidence call index is invalid")
    trial_digest_hex = hashlib.sha256(trial_id.encode("utf-8")).hexdigest()
    trial_id_digest = "sha256:" + trial_digest_hex
    leaf_name = f"{call_index:03d}-{trial_digest_hex[:16]}"

    root_fd = _open_absolute_directory(generation_root, private_final=True)
    phase_fd = run_fd = lock_fd = leaf_fd = -1
    try:
        root_info = os.fstat(root_fd)
        generation_identity = (root_info.st_dev, root_info.st_ino)
        phase_fd = _open_or_create_child(root_fd, authorization_phase)
        run_fd = _open_or_create_child(phase_fd, run_id)
        lock_fd = _open_lock(run_fd)
        records = _scan_allocations(
            run_fd,
            generation_identity=generation_identity,
            authorization_phase=authorization_phase,
            run_id=run_id,
        )
        if call_index != len(records) + 1:
            raise TrialEvidenceError("evidence call index is not contiguous")
        if any(record["trial_id_digest"] == trial_id_digest for record in records):
            raise TrialEvidenceError("evidence trial id was reused")
        try:
            os.mkdir(leaf_name, 0o700, dir_fd=run_fd)
        except OSError as error:
            raise TrialEvidenceError("evidence leaf already exists or is unsafe") from error
        leaf_fd = _open_child(run_fd, leaf_name)
        leaf = os.fstat(leaf_fd)
        os.fsync(leaf_fd)
        os.fsync(run_fd)
        record: dict[str, object] = {
            "record_type": "stage_d_trial_evidence_allocation_v1",
            "schema_version": 1,
            "authorization_phase": authorization_phase,
            "run_id": run_id,
            "call_index": call_index,
            "trial_id_digest": trial_id_digest,
            "leaf_name": leaf_name,
            "generation_root_dev": generation_identity[0],
            "generation_root_ino": generation_identity[1],
            "leaf_dev": leaf.st_dev,
            "leaf_ino": leaf.st_ino,
            "previous_record_digest": records[-1]["self_digest"] if records else None,
            "self_digest": "",
        }
        record["self_digest"] = _record_digest(record)
        _publish_record(run_fd, f".allocation-{call_index:03d}.json", record)
        _publish_leaf_binding(leaf_fd, str(record["self_digest"]))
        return _sealed_root(
            generation_root / authorization_phase / run_id / leaf_name,
            record,
        )
    finally:
        for fd in (leaf_fd, lock_fd, run_fd, phase_fd, root_fd):
            if fd >= 0:
                os.close(fd)


def seal_trial_evidence_root(root: Path) -> TrialEvidenceRoot:
    """Rebuild a sealed root solely from its persistent journal and inode binding."""

    root = Path(root)
    match = _LEAF.fullmatch(root.name)
    if match is None or len(root.parents) < 3:
        raise TrialEvidenceError("evidence root leaf is invalid")
    run_id = root.parent.name
    authorization_phase = root.parent.parent.name
    generation_root = root.parents[2]
    if (
        authorization_phase not in {"canary", "screen"}
        or _IDENTIFIER.fullmatch(run_id) is None
    ):
        raise TrialEvidenceError("evidence root binding is invalid")
    generation_fd = _open_absolute_directory(generation_root, private_final=True)
    phase_fd = run_fd = lock_fd = -1
    try:
        generation_info = os.fstat(generation_fd)
        generation_identity = (generation_info.st_dev, generation_info.st_ino)
        phase_fd = _open_child(generation_fd, authorization_phase)
        run_fd = _open_child(phase_fd, run_id)
        lock_fd = _open_lock(run_fd)
        records = _scan_allocations(
            run_fd,
            generation_identity=generation_identity,
            authorization_phase=authorization_phase,
            run_id=run_id,
        )
        index = int(match.group(1))
        if not 1 <= index <= len(records) or records[index - 1]["leaf_name"] != root.name:
            raise TrialEvidenceError("evidence root has no allocation record")
        return _sealed_root(root, records[index - 1])
    finally:
        for fd in (lock_fd, run_fd, phase_fd, generation_fd):
            if fd >= 0:
                os.close(fd)


def read_trial_evidence_file(
    sealed_root: TrialEvidenceRoot,
    relative_path: str,
    *,
    max_bytes: int = 1_048_576,
) -> bytes:
    """Read one sealed evidence leaf through descriptor-relative nofollow traversal."""

    if type(sealed_root) is not TrialEvidenceRoot:
        raise TrialEvidenceError("sealed evidence root is invalid")
    current = seal_trial_evidence_root(sealed_root.root)
    if current != sealed_root:
        raise TrialEvidenceError("sealed evidence root identity drifted")
    if type(relative_path) is not str or type(max_bytes) is not int or max_bytes < 0:
        raise TrialEvidenceError("evidence relative path is invalid")
    relative = PurePosixPath(relative_path)
    if (
        relative.is_absolute()
        or not relative.parts
        or any(part in {"", ".", ".."} for part in relative.parts)
    ):
        raise TrialEvidenceError("evidence relative path is invalid")
    root_fd = _open_absolute_directory(sealed_root.root, private_final=True)
    current_fd = root_fd
    file_fd = -1
    try:
        root_info = os.fstat(root_fd)
        if (root_info.st_dev, root_info.st_ino) != (sealed_root.root_dev, sealed_root.root_ino):
            raise TrialEvidenceError("sealed evidence root identity drifted")
        for component in relative.parts[:-1]:
            next_fd = _open_child(current_fd, component)
            if current_fd != root_fd:
                os.close(current_fd)
            current_fd = next_fd
        final_name = relative.parts[-1]
        file_fd = os.open(
            final_name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
            dir_fd=current_fd,
        )
        held = os.fstat(file_fd)
        named = os.stat(final_name, dir_fd=current_fd, follow_symlinks=False)
        if (
            not stat.S_ISREG(held.st_mode)
            or held.st_uid != os.getuid()
            or stat.S_IMODE(held.st_mode) != 0o600
            or held.st_nlink != 1
            or held.st_size > max_bytes
            or (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino)
        ):
            raise OSError
        chunks: list[bytes] = []
        total = 0
        while total < held.st_size:
            try:
                chunk = os.read(file_fd, min(65536, held.st_size - total))
            except InterruptedError:
                continue
            if not chunk:
                raise OSError
            total += len(chunk)
            if total > held.st_size or total > max_bytes:
                raise OSError
            chunks.append(chunk)
        while True:
            try:
                trailing = os.read(file_fd, 1)
                break
            except InterruptedError:
                continue
        if trailing:
            raise OSError
        payload = b"".join(chunks)
        after = os.fstat(file_fd)
        if len(payload) != held.st_size or len(payload) > max_bytes or (
            held.st_dev,
            held.st_ino,
            held.st_mode,
            held.st_uid,
            held.st_gid,
            held.st_nlink,
            held.st_size,
            held.st_mtime_ns,
            held.st_ctime_ns,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_uid,
            after.st_gid,
            after.st_nlink,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        ):
            raise OSError
        return payload
    except OSError as error:
        raise TrialEvidenceError("evidence file is unsafe") from error
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        if current_fd != root_fd:
            os.close(current_fd)
        os.close(root_fd)


__all__ = [
    "TrialEvidenceError",
    "TrialEvidenceRoot",
    "allocate_trial_evidence_root",
    "read_trial_evidence_file",
    "seal_trial_evidence_root",
]
