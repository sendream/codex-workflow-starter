"""Independent held-FD reconstruction of the Formal v2 generation Closure."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Mapping

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_value,
)

from .generation_execution_profile_b_v2 import (
    GenerationExecutionProfile,
    generation_execution_profile_value,
    parse_generation_execution_profile,
)


_GENERATION = re.compile(
    r"^ghb-calibration-v[1-9][0-9]*(?:-g[1-9][0-9]*)?$"
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_KEY = r"[0-9a-f]{64}"
_SUITE_NAME = re.compile(rf"^suite--({_KEY})\.json$")
_RESERVATION_NAME = re.compile(rf"^run--({_KEY})--reservation\.json$")
_ARTIFACT_NAME = re.compile(
    rf"^run--({_KEY})--artifact--({_KEY})\.json$"
)
_RUN_INDEX_NAME = re.compile(rf"^run--({_KEY})--index\.json$")
_LOCK_NAME = "formal-root.lock"
_MAX_SINGLE_ARTIFACT_BYTES = 4194304
_SUITE_FIELDS = frozenset(
    {
        "manifest_version",
        "generation",
        "authority_tree_digest",
        "authority_digests",
        "runtime_closure_digest",
        "runtime_bundle_binding_digest",
        "runtime_bundle_manifest_digest",
        "runtime_bundle_inventory_digest",
        "schema_family_digest",
        "benchmark_base_commit",
        "benchmark_head_commit",
        "generated_at",
        "generator_identity",
        "bwrap_path",
        "bwrap_version",
        "bwrap_digest",
        "python_executable_path",
        "python_executable_digest",
        "formal_namespace_limits",
    }
)
_GENERATION_INDEX_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "suite_manifest_digest",
        "formal_namespace_limits",
        "included_run_ids",
        "excluded_run_ids",
        "completed_run_indices",
        "poisoned_runs",
        "orphaned_poisoned_entries",
        "crosswalk_decision_entries",
        "replacements",
        "closure_entries",
        "closure_names",
    }
)
_RESERVATION_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "suite_manifest_digest",
        "reservation",
    }
)
_RESERVATION_BODY_FIELDS = frozenset(
    {"task_id", "arm", "attempt", "trial_descriptor_digest"}
)
_ARTIFACT_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "artifact_id",
        "artifact_key",
        "artifact_role",
        "suite_manifest_digest",
        "value",
    }
)
_RUN_INDEX_FIELDS = frozenset(
    {
        "record_type",
        "generation",
        "generation_key",
        "run_id",
        "run_key",
        "suite_manifest_digest",
        "reservation",
        "artifacts",
        "validity",
        "completion_reason",
    }
)
_ENTRY_REF_FIELDS = frozenset({"name", "digest", "size", "role"})
_VALIDITY_FIELDS = frozenset(
    {
        "execution_validity",
        "outcome_validity",
        "trajectory_evidence_validity",
    }
)
_POISON_FIELDS = frozenset({"run_id", "run_key", "entries"})
_REPLACEMENT_FIELDS = frozenset(
    {"source_run_id", "replacement_run_id"}
)
_CROSSWALK_FIELDS = frozenset(
    {
        "trial_status",
        "invalidity_reason",
        "execution_validity",
        "outcome_validity",
        "episode_judgment",
        "outcome_inclusion",
        "cost_inclusion",
        "trajectory_inclusion",
        "replacement_allowed",
    }
)


class VerifierContractError(ValueError):
    """The held Formal root cannot support independent verification."""

    def __init__(self, message: str, *, code: str = "verifier_invalid"):
        super().__init__(message)
        self.code = code


def _fail(message: str, *, code: str = "verifier_invalid") -> None:
    raise VerifierContractError(message, code=code)


def _exact(
    value: Mapping[object, object],
    fields: frozenset[str],
    label: str,
) -> None:
    if any(not isinstance(key, str) for key in value):
        _fail(f"{label} keys must be strings")
    missing = fields - set(value)
    extra = set(value) - fields
    if missing or extra:
        _fail(
            f"{label} has non-exact keys: "
            f"missing={sorted(missing)};extra={sorted(extra)}"
        )


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        _fail(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        _fail(f"{label} keys must be strings")
    return value


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        _fail(f"{label} must be a sha256 digest")
    return value


def _identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _suite_name(generation: str) -> str:
    return f"suite--{_identifier_key(generation)}.json"


def _generation_name(generation: str) -> str:
    return f"generation--{_identifier_key(generation)}--index.json"


def _reject_duplicate(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            _fail(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _decode_canonical(raw: bytes, label: str) -> dict[str, object]:
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate,
            parse_constant=lambda value: _fail(
                f"non-standard JSON constant: {value}"
            ),
        )
    except VerifierContractError:
        raise
    except (UnicodeError, json.JSONDecodeError, TypeError, ValueError) as error:
        raise VerifierContractError(f"{label} is not strict JSON") from error
    if not isinstance(value, dict):
        _fail(f"{label} must be an object")
    try:
        rebuilt = canonical_bytes(value)
    except CanonicalContractError as error:
        raise VerifierContractError(
            f"{label} is not canonical JSON"
        ) from error
    if rebuilt != raw:
        _fail(f"{label} bytes are not canonical")
    return value


def _fd_cloexec(descriptor: int) -> bool:
    try:
        return bool(
            fcntl.fcntl(descriptor, fcntl.F_GETFD) & fcntl.FD_CLOEXEC
        )
    except OSError as error:
        raise VerifierContractError("cannot inspect held FD flags") from error


def _validate_handle_binding(handle: object) -> None:
    required = (
        "root_fd",
        "lock_fd",
        "root_identity",
        "lock_identity",
        "owner_uid",
        "name_max",
        "report_path",
        "process_mutex",
    )
    if any(not hasattr(handle, name) for name in required):
        _fail("handle does not structurally satisfy FormalRootView")
    root_fd = getattr(handle, "root_fd")
    lock_fd = getattr(handle, "lock_fd")
    root_identity = getattr(handle, "root_identity")
    lock_identity = getattr(handle, "lock_identity")
    owner_uid = getattr(handle, "owner_uid")
    report_path = getattr(handle, "report_path")
    if (
        type(root_fd) is not int
        or type(lock_fd) is not int
        or not isinstance(root_identity, tuple)
        or len(root_identity) != 2
        or not isinstance(lock_identity, tuple)
        or len(lock_identity) != 2
        or type(owner_uid) is not int
        or not isinstance(report_path, Path)
    ):
        _fail("FormalRootView fields are invalid")
    try:
        root = os.fstat(root_fd)
        lock = os.fstat(lock_fd)
        path_root = os.stat(report_path, follow_symlinks=False)
        path_lock = os.stat(
            _LOCK_NAME,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
    except OSError as error:
        raise VerifierContractError(
            "held root/lock binding is unavailable"
        ) from error
    if (
        not stat.S_ISDIR(root.st_mode)
        or stat.S_IMODE(root.st_mode) != 0o700
        or root.st_uid != owner_uid
        or (root.st_dev, root.st_ino) != tuple(root_identity)
        or not stat.S_ISDIR(path_root.st_mode)
        or (path_root.st_dev, path_root.st_ino) != tuple(root_identity)
        or not _fd_cloexec(root_fd)
    ):
        _fail("held Formal root metadata or path binding drifted")
    if (
        not stat.S_ISREG(lock.st_mode)
        or stat.S_IMODE(lock.st_mode) != 0o600
        or lock.st_uid != owner_uid
        or lock.st_nlink != 1
        or (lock.st_dev, lock.st_ino) != tuple(lock_identity)
        or not stat.S_ISREG(path_lock.st_mode)
        or (path_lock.st_dev, path_lock.st_ino) != tuple(lock_identity)
        or not _fd_cloexec(lock_fd)
    ):
        _fail("held Formal lock metadata or path binding drifted")
    try:
        name_max = os.fpathconf(root_fd, "PC_NAME_MAX")
    except (OSError, ValueError) as error:
        raise VerifierContractError("root NAME_MAX is unavailable") from error
    if (
        type(getattr(handle, "name_max")) is not int
        or name_max != getattr(handle, "name_max")
        or name_max < 150
    ):
        _fail("root NAME_MAX binding drifted")


@contextmanager
def held_verification(handle: object) -> Iterator[None]:
    """Hold the Publisher's exact mutex, then a nonblocking inode lock."""

    mutex = getattr(handle, "process_mutex", None)
    if mutex is None or not callable(getattr(mutex, "acquire", None)):
        _fail("FormalRootView process_mutex is invalid")
    acquired = mutex.acquire()
    if acquired is False:
        _fail("Formal root process mutex is unavailable", code="formal_root_busy")
    locked = False
    try:
        try:
            fcntl.flock(
                getattr(handle, "lock_fd"),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
            locked = True
        except BlockingIOError as error:
            raise VerifierContractError(
                "Formal root lock is busy",
                code="formal_root_busy",
            ) from error
        except OSError as error:
            raise VerifierContractError(
                "Formal root lock cannot be acquired"
            ) from error
        _validate_handle_binding(handle)
        yield
        _validate_handle_binding(handle)
    finally:
        try:
            if locked:
                fcntl.flock(getattr(handle, "lock_fd"), fcntl.LOCK_UN)
        finally:
            mutex.release()


@dataclass(frozen=True, slots=True)
class VerifiedFormalEntry:
    name: str
    digest: str
    size: int
    role: str


@dataclass(frozen=True, slots=True)
class VerifiedGenerationClosure:
    generation: str
    suite_manifest_digest: str
    generation_index_name: str
    generation_index_digest: str
    verified_closure_digest: str
    entries: tuple[VerifiedFormalEntry, ...]


@dataclass(frozen=True, slots=True)
class _ReadEntry:
    entry: VerifiedFormalEntry
    value: dict[str, object]


def _list_names(root_fd: int) -> set[str]:
    try:
        names = os.listdir(root_fd)
    except OSError as error:
        raise VerifierContractError("cannot list held Formal root") from error
    if any(
        not isinstance(name, str)
        or not name
        or "/" in name
        or name in {".", ".."}
        for name in names
    ):
        _fail("Formal root contains an invalid entry name")
    return set(names)


def _read_entry(
    handle: object,
    name: str,
    role: str,
) -> _ReadEntry:
    root_fd = getattr(handle, "root_fd")
    owner_uid = getattr(handle, "owner_uid")
    flags = os.O_RDONLY
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    try:
        before = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        descriptor = os.open(name, flags, dir_fd=root_fd)
    except OSError as error:
        raise VerifierContractError(f"cannot open Formal entry: {name}") from error
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or stat.S_IMODE(opened.st_mode) != 0o600
            or opened.st_uid != owner_uid
            or opened.st_nlink != 1
            or (opened.st_dev, opened.st_ino)
            != (before.st_dev, before.st_ino)
            or not _fd_cloexec(descriptor)
            or opened.st_size > _MAX_SINGLE_ARTIFACT_BYTES
        ):
            _fail(f"Formal entry metadata is invalid: {name}")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(descriptor, 1024 * 1024)
            if not chunk:
                break
            chunks.append(chunk)
        after_fd = os.fstat(descriptor)
        after_name = os.stat(
            name,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
        if (
            (after_fd.st_dev, after_fd.st_ino, after_fd.st_size)
            != (opened.st_dev, opened.st_ino, opened.st_size)
            or (after_name.st_dev, after_name.st_ino, after_name.st_size)
            != (opened.st_dev, opened.st_ino, opened.st_size)
        ):
            _fail(f"Formal entry changed while read: {name}")
    finally:
        os.close(descriptor)
    raw = b"".join(chunks)
    value = _decode_canonical(raw, name)
    return _ReadEntry(
        entry=VerifiedFormalEntry(
            name=name,
            digest="sha256:" + hashlib.sha256(raw).hexdigest(),
            size=len(raw),
            role=role,
        ),
        value=value,
    )


def _entry_ref(value: object, label: str) -> dict[str, object]:
    mapping = _mapping(value, label)
    _exact(mapping, _ENTRY_REF_FIELDS, label)
    name = mapping["name"]
    role = mapping["role"]
    size = mapping["size"]
    if (
        not isinstance(name, str)
        or not name
        or "/" in name
        or not isinstance(role, str)
        or not role
        or type(size) is not int
        or size < 0
    ):
        _fail(f"{label} has invalid values")
    _digest(mapping["digest"], f"{label}.digest")
    return dict(mapping)


def _refs(value: object, label: str) -> tuple[dict[str, object], ...]:
    if not isinstance(value, list):
        _fail(f"{label} must be an array")
    result = tuple(_entry_ref(item, label) for item in value)
    names = tuple(item["name"] for item in result)
    if names != tuple(sorted(set(names))):
        _fail(f"{label} must be sorted and unique")
    return result


def _ref_matches(ref: Mapping[str, object], entry: VerifiedFormalEntry) -> bool:
    return dict(ref) == {
        "name": entry.name,
        "digest": entry.digest,
        "size": entry.size,
        "role": entry.role,
    }


def _suite(
    value: Mapping[str, object],
    expected_generation: str,
    expected_suite_digest: str,
    expected_limits: Mapping[str, int],
) -> None:
    _exact(value, _SUITE_FIELDS, "Suite Manifest")
    if (
        value["manifest_version"] != 2
        or value["generation"] != expected_generation
        or value["formal_namespace_limits"] != expected_limits
        or digest_value(value) != expected_suite_digest
    ):
        _fail("Suite Manifest binding mismatch")
    authority = _mapping(value["authority_digests"], "authority_digests")
    if not authority or any(
        not isinstance(role, str) or _DIGEST.fullmatch(str(digest)) is None
        for role, digest in authority.items()
    ):
        _fail("Suite Authority digest map is invalid")
    if digest_value(dict(sorted(authority.items()))) != value[
        "authority_tree_digest"
    ]:
        _fail("Suite Authority tree digest mismatch")
    for field in (
        "runtime_closure_digest",
        "runtime_bundle_binding_digest",
        "runtime_bundle_manifest_digest",
        "runtime_bundle_inventory_digest",
        "schema_family_digest",
        "bwrap_digest",
        "python_executable_digest",
    ):
        _digest(value[field], field)


def _role_from_name_and_value(
    name: str,
    value: Mapping[str, object],
) -> str:
    if _SUITE_NAME.fullmatch(name):
        return "suite_manifest"
    if _RESERVATION_NAME.fullmatch(name):
        return "run_reservation"
    if _RUN_INDEX_NAME.fullmatch(name):
        return "run_index"
    if _ARTIFACT_NAME.fullmatch(name):
        role = value.get("artifact_role")
        if role not in {"run_artifact", "crosswalk_decision"}:
            _fail("stored Artifact has an invalid role")
        return str(role)
    _fail(f"unknown Closure entry name: {name}")
    raise AssertionError("unreachable")


def _run_binding(
    value: Mapping[str, object],
    *,
    fields: frozenset[str],
    record_type: str,
    generation: str,
    suite_digest: str,
    run_key: str,
    label: str,
) -> str:
    _exact(value, fields, label)
    run_id = value["run_id"]
    if (
        not isinstance(run_id, str)
        or not run_id
        or value["record_type"] != record_type
        or value["generation"] != generation
        or value["generation_key"] != _identifier_key(generation)
        or value["run_key"] != run_key
        or _identifier_key(run_id) != run_key
        or value["suite_manifest_digest"] != suite_digest
    ):
        _fail(f"{label} binding mismatch")
    return run_id


def _validate_crosswalk(value: object) -> Mapping[str, object]:
    mapping = _mapping(value, "CrosswalkDecision")
    _exact(mapping, _CROSSWALK_FIELDS, "CrosswalkDecision")
    if (
        mapping["trial_status"]
        not in {
            "pass",
            "fail",
            "timeout",
            "agent_error",
            "infra_invalid",
            "inconclusive",
        }
        or mapping["invalidity_reason"]
        not in {
            "none",
            "task_fixture_invalid",
            "oracle_invalid",
            "grader_invalid",
            "runner_invalid",
            "provider_invalid",
            "infrastructure_invalid",
            "integrity_invalid",
            "unresolved",
        }
        or mapping["execution_validity"]
        not in {"valid", "invalid", "inconclusive"}
        or mapping["outcome_validity"]
        not in {"valid", "invalid", "inconclusive"}
        or mapping["episode_judgment"]
        not in {"pass", "fail", "infra_invalid", "inconclusive"}
        or mapping["outcome_inclusion"]
        not in {
            "primary",
            "excluded",
            "diagnostic_only",
            "profile_dependent",
        }
        or mapping["cost_inclusion"]
        not in {
            "primary",
            "excluded",
            "diagnostic_only",
            "profile_dependent",
        }
        or mapping["trajectory_inclusion"]
        not in {
            "primary",
            "excluded",
            "diagnostic_only",
            "profile_dependent",
        }
        or type(mapping["replacement_allowed"]) is not bool
    ):
        _fail("CrosswalkDecision values are invalid")
    if mapping["replacement_allowed"] and (
        mapping["trial_status"] != "infra_invalid"
        or mapping["outcome_inclusion"] != "excluded"
        or mapping["cost_inclusion"] != "diagnostic_only"
    ):
        _fail("replacement-eligible CrosswalkDecision is contradictory")
    return mapping


def _validate_records(
    entries: Mapping[str, _ReadEntry],
    *,
    generation: str,
    suite_digest: str,
    index: Mapping[str, object],
) -> None:
    reservations: dict[str, _ReadEntry] = {}
    artifacts_by_run: dict[str, dict[str, _ReadEntry]] = {}
    run_indices: dict[str, _ReadEntry] = {}
    crosswalks: dict[str, _ReadEntry] = {}
    crosswalks_by_run: dict[
        str,
        tuple[_ReadEntry, Mapping[str, object]],
    ] = {}
    for name, read in entries.items():
        value = read.value
        reservation_match = _RESERVATION_NAME.fullmatch(name)
        artifact_match = _ARTIFACT_NAME.fullmatch(name)
        run_index_match = _RUN_INDEX_NAME.fullmatch(name)
        if read.entry.role == "suite_manifest":
            continue
        if reservation_match:
            run_key = reservation_match.group(1)
            run_id = _run_binding(
                value,
                fields=_RESERVATION_FIELDS,
                record_type="run_reservation",
                generation=generation,
                suite_digest=suite_digest,
                run_key=run_key,
                label="run reservation",
            )
            body = _mapping(value["reservation"], "reservation body")
            _exact(body, _RESERVATION_BODY_FIELDS, "reservation body")
            reservations[run_id] = read
            continue
        if artifact_match:
            run_key, artifact_key = artifact_match.groups()
            run_id = _run_binding(
                value,
                fields=_ARTIFACT_FIELDS,
                record_type="run_artifact",
                generation=generation,
                suite_digest=suite_digest,
                run_key=run_key,
                label="run Artifact",
            )
            artifact_id = value["artifact_id"]
            if (
                not isinstance(artifact_id, str)
                or not artifact_id
                or value["artifact_key"] != artifact_key
                or _identifier_key(artifact_id) != artifact_key
            ):
                _fail("run Artifact id binding mismatch")
            if read.entry.role == "crosswalk_decision":
                decision = _validate_crosswalk(value["value"])
                if run_id in crosswalks_by_run:
                    _fail("Run contains duplicate CrosswalkDecision Artifacts")
                crosswalks[name] = read
                crosswalks_by_run[run_id] = (read, decision)
            artifacts_by_run.setdefault(run_id, {})[name] = read
            continue
        if run_index_match:
            run_key = run_index_match.group(1)
            run_id = _run_binding(
                value,
                fields=_RUN_INDEX_FIELDS,
                record_type="run_index",
                generation=generation,
                suite_digest=suite_digest,
                run_key=run_key,
                label="run index",
            )
            run_indices[run_id] = read
            continue
        _fail(f"Closure contains an unsupported role/name: {name}")

    for run_id, read in run_indices.items():
        value = read.value
        reservation = reservations.get(run_id)
        if reservation is None or not _ref_matches(
            _entry_ref(value["reservation"], "run index reservation"),
            reservation.entry,
        ):
            _fail("run index does not bind its reservation")
        artifact_refs = _refs(value["artifacts"], "run index artifacts")
        expected_artifacts = artifacts_by_run.get(run_id, {})
        if tuple(ref["name"] for ref in artifact_refs) != tuple(
            sorted(expected_artifacts)
        ):
            _fail("run index Artifact set does not match Closure")
        for ref in artifact_refs:
            actual = expected_artifacts[str(ref["name"])].entry
            if not _ref_matches(ref, actual):
                _fail("run index Artifact reference drifted")
        validity = _mapping(value["validity"], "run validity")
        _exact(validity, _VALIDITY_FIELDS, "run validity")
        if (
            validity["execution_validity"]
            not in {"valid", "invalid", "inconclusive"}
            or validity["outcome_validity"]
            not in {"valid", "invalid", "inconclusive"}
            or validity["trajectory_evidence_validity"]
            not in {
                "complete",
                "partial",
                "conflicted",
                "tampered",
                "unavailable",
            }
        ):
            _fail("run index validity is invalid")

    completed_refs = _refs(
        index["completed_run_indices"],
        "completed_run_indices",
    )
    if tuple(ref["name"] for ref in completed_refs) != tuple(
        sorted(read.entry.name for read in run_indices.values())
    ):
        _fail("generation index completed Run relation mismatch")
    for ref in completed_refs:
        actual = next(
            read.entry
            for read in run_indices.values()
            if read.entry.name == ref["name"]
        )
        if not _ref_matches(ref, actual):
            _fail("completed Run index reference drifted")

    included = index["included_run_ids"]
    excluded = index["excluded_run_ids"]
    if (
        not isinstance(included, list)
        or not isinstance(excluded, list)
        or included != sorted(set(included))
        or excluded != sorted(set(excluded))
        or set(included) & set(excluded)
        or set(included) | set(excluded) != set(run_indices)
    ):
        _fail("generation Run coverage relation is invalid")

    crosswalk_refs = _refs(
        index["crosswalk_decision_entries"],
        "crosswalk_decision_entries",
    )
    if tuple(ref["name"] for ref in crosswalk_refs) != tuple(
        sorted(crosswalks)
    ):
        _fail("generation Crosswalk set does not match Closure")
    for ref in crosswalk_refs:
        actual = crosswalks.get(str(ref["name"]))
        if actual is None or not _ref_matches(ref, actual.entry):
            _fail("generation Crosswalk relation drifted")
    if set(crosswalks_by_run) != set(run_indices):
        _fail("generation Crosswalk Run coverage is not exact")
    for run_id in included:
        decision = crosswalks_by_run[run_id][1]
        validity = _mapping(
            run_indices[run_id].value["validity"],
            "included Run validity",
        )
        if (
            decision["outcome_inclusion"] != "primary"
            or decision["execution_validity"]
            != validity["execution_validity"]
            or decision["outcome_validity"]
            != validity["outcome_validity"]
        ):
            _fail("included Run and CrosswalkDecision disagree")
    for run_id in excluded:
        decision = crosswalks_by_run[run_id][1]
        validity = _mapping(
            run_indices[run_id].value["validity"],
            "excluded Run validity",
        )
        if (
            decision["outcome_inclusion"] != "excluded"
            or decision["execution_validity"]
            != validity["execution_validity"]
            or decision["outcome_validity"]
            != validity["outcome_validity"]
        ):
            _fail("excluded Run and CrosswalkDecision disagree")

    replacements = index["replacements"]
    if not isinstance(replacements, list):
        _fail("replacements must be an array")
    pairs: list[tuple[str, str]] = []
    for item in replacements:
        mapping = _mapping(item, "replacement")
        _exact(mapping, _REPLACEMENT_FIELDS, "replacement")
        source = mapping["source_run_id"]
        target = mapping["replacement_run_id"]
        if (
            not isinstance(source, str)
            or not isinstance(target, str)
            or not source
            or not target
            or source == target
        ):
            _fail("replacement relation is invalid")
        pairs.append((source, target))
    if tuple(pairs) != tuple(sorted(set(pairs))):
        _fail("replacement relation is not sorted and unique")
    if len({source for source, _ in pairs}) != len(pairs):
        _fail("replacement source Run is duplicated")
    if len({target for _, target in pairs}) != len(pairs):
        _fail("replacement target Run is reused")
    replacement_graph = {source: target for source, target in pairs}
    for source, target in pairs:
        if (
            source not in excluded
            or target not in included
            or not crosswalks_by_run[source][1]["replacement_allowed"]
        ):
            _fail("replacement relation is not bound to eligible Runs")
        source_reservation = _mapping(
            reservations[source].value["reservation"],
            "replacement source reservation",
        )
        target_reservation = _mapping(
            reservations[target].value["reservation"],
            "replacement target reservation",
        )
        if (
            source_reservation["task_id"]
            != target_reservation["task_id"]
            or source_reservation["arm"] != target_reservation["arm"]
            or source_reservation["trial_descriptor_digest"]
            != target_reservation["trial_descriptor_digest"]
            or type(source_reservation["attempt"]) is not int
            or type(target_reservation["attempt"]) is not int
            or target_reservation["attempt"]
            <= source_reservation["attempt"]
        ):
            _fail("replacement does not inherit its logical slot")
        seen: set[str] = set()
        current = source
        while current in replacement_graph:
            if current in seen:
                _fail("replacement relation contains a cycle")
            seen.add(current)
            current = replacement_graph[current]

    poisoned = index["poisoned_runs"]
    if not isinstance(poisoned, list):
        _fail("poisoned_runs must be an array")
    poisoned_names: set[str] = set()
    for item in poisoned:
        mapping = _mapping(item, "poisoned Run")
        _exact(mapping, _POISON_FIELDS, "poisoned Run")
        run_id = mapping["run_id"]
        if (
            not isinstance(run_id, str)
            or mapping["run_key"] != _identifier_key(run_id)
            or run_id in run_indices
        ):
            _fail("poisoned Run binding is invalid")
        refs = _refs(mapping["entries"], "poisoned Run entries")
        poisoned_names.update(str(ref["name"]) for ref in refs)
        for ref in refs:
            actual = entries.get(str(ref["name"]))
            if actual is None or not _ref_matches(ref, actual.entry):
                _fail("poisoned Run entry drifted")
    orphaned = _refs(
        index["orphaned_poisoned_entries"],
        "orphaned_poisoned_entries",
    )
    poisoned_names.update(str(ref["name"]) for ref in orphaned)
    for ref in orphaned:
        actual = entries.get(str(ref["name"]))
        if actual is None or not _ref_matches(ref, actual.entry):
            _fail("orphaned poisoned entry drifted")
    incomplete_names = {
        read.entry.name
        for run_id, read in reservations.items()
        if run_id not in run_indices
    }
    for run_id, values in artifacts_by_run.items():
        if run_id not in run_indices:
            incomplete_names.update(values)
    if incomplete_names != poisoned_names:
        _fail("poisoned entry coverage mismatch")


def _verify_generation_closure_under_lock(
    handle: object,
    expected_generation: str,
    expected_suite_digest: str,
) -> tuple[
    VerifiedGenerationClosure,
    dict[str, object],
    dict[str, object],
    dict[str, object],
]:
    if (
        not isinstance(expected_generation, str)
        or _GENERATION.fullmatch(expected_generation) is None
    ):
        _fail("expected_generation is invalid")
    _digest(expected_suite_digest, "expected_suite_digest")
    try:
        profile = parse_generation_execution_profile(
            generation_execution_profile_value(expected_generation),
            expected_generation=expected_generation,
        )
    except ValueError as exc:
        raise VerifierContractError(
            "expected_generation has no exact B execution profile"
        ) from exc
    limits = profile.formal_namespace_limits.to_json()
    root_fd = getattr(handle, "root_fd")
    names = _list_names(root_fd)
    generation_name = _generation_name(expected_generation)
    suite_name = _suite_name(expected_generation)
    if generation_name not in names:
        _fail("generation index is required")
    generation_read = _read_entry(
        handle,
        generation_name,
        "generation_index",
    )
    index = generation_read.value
    _exact(index, _GENERATION_INDEX_FIELDS, "generation index")
    if (
        index["record_type"] != "generation_index"
        or index["generation"] != expected_generation
        or index["generation_key"] != _identifier_key(expected_generation)
        or index["suite_manifest_digest"] != expected_suite_digest
        or index["formal_namespace_limits"] != limits
    ):
        _fail("generation index Suite/limit binding mismatch")
    closure_refs = _refs(index["closure_entries"], "closure_entries")
    closure_names = index["closure_names"]
    if (
        not isinstance(closure_names, list)
        or closure_names != sorted(set(closure_names))
        or closure_names != [ref["name"] for ref in closure_refs]
        or _LOCK_NAME in closure_names
        or generation_name in closure_names
        or suite_name not in closure_names
    ):
        _fail("generation Closure names are invalid or self-referential")
    expected_names = {_LOCK_NAME, generation_name, *closure_names}
    if names != expected_names:
        _fail("actual root names do not equal generation Closure")
    if len(names) > limits["max_root_entries"]:
        _fail("Formal root entry limit exceeded")

    reads: dict[str, _ReadEntry] = {}
    business_bytes = generation_read.entry.size
    for ref in closure_refs:
        name = str(ref["name"])
        provisional = _read_entry(handle, name, "run_artifact")
        role = _role_from_name_and_value(name, provisional.value)
        read = (
            provisional
            if role == provisional.entry.role
            else _ReadEntry(
                entry=VerifiedFormalEntry(
                    name=provisional.entry.name,
                    digest=provisional.entry.digest,
                    size=provisional.entry.size,
                    role=role,
                ),
                value=provisional.value,
            )
        )
        if not _ref_matches(ref, read.entry):
            _fail(f"Closure reference drifted: {name}")
        reads[name] = read
        business_bytes += read.entry.size
    if business_bytes > limits["max_total_bytes"]:
        _fail("Formal root business byte limit exceeded")

    suite_roles = [
        name
        for name, read in reads.items()
        if read.entry.role == "suite_manifest"
    ]
    if suite_roles != [suite_name]:
        _fail("generation Closure must contain exactly one bound Suite")
    suite_read = reads[suite_name]
    if suite_read.entry.role != "suite_manifest":
        _fail("Suite entry role mismatch")
    _suite(
        suite_read.value,
        expected_generation,
        expected_suite_digest,
        limits,
    )
    _validate_records(
        reads,
        generation=expected_generation,
        suite_digest=expected_suite_digest,
        index=index,
    )
    entries = tuple(
        reads[name].entry
        for name in sorted(reads)
    )
    payload = {
        "entries": [
            {
                "name": entry.name,
                "digest": entry.digest,
                "size": entry.size,
                "role": entry.role,
            }
            for entry in entries
        ],
        "generation": expected_generation,
        "generation_index_digest": generation_read.entry.digest,
        "generation_index_name": generation_name,
        "suite_manifest_digest": expected_suite_digest,
    }
    closure = VerifiedGenerationClosure(
        generation=expected_generation,
        suite_manifest_digest=expected_suite_digest,
        generation_index_name=generation_name,
        generation_index_digest=generation_read.entry.digest,
        verified_closure_digest=digest_value(payload),
        entries=entries,
    )
    return (
        closure,
        suite_read.value,
        {name: read.value for name, read in reads.items()},
        dict(index),
    )


def verify_generation_closure(
    handle: object,
    expected_generation: str,
    expected_suite_digest: str,
) -> VerifiedGenerationClosure:
    with held_verification(handle):
        closure, _, _, _ = _verify_generation_closure_under_lock(
            handle,
            expected_generation,
            expected_suite_digest,
        )
        return closure


def verify_profile_entry_set(
    *,
    profile: GenerationExecutionProfile,
    actual_entry_ids: frozenset[str],
    artifact_value_limits: Mapping[str, object],
) -> None:
    """Verify the exact generation-bound M0 entry and semantic-cap sets."""

    if not isinstance(profile, GenerationExecutionProfile):
        _fail("profile must be Verifier B's parsed generation profile")
    try:
        expected_profile = parse_generation_execution_profile(
            generation_execution_profile_value(profile.generation),
            expected_generation=profile.generation,
        )
    except ValueError as exc:
        raise VerifierContractError("profile generation is not registered") from exc
    if profile != expected_profile:
        _fail("profile is not the exact independently parsed B profile")
    if (
        not isinstance(actual_entry_ids, frozenset)
        or any(not isinstance(entry_id, str) for entry_id in actual_entry_ids)
        or actual_entry_ids != profile.eligible_entry_ids
        or len(actual_entry_ids) != profile.eligible_root_entries
        or digest_value(sorted(actual_entry_ids))
        != profile.eligible_entry_set_digest
    ):
        _fail("actual Formal entry IDs do not equal the eligible profile set")
    if (
        not isinstance(artifact_value_limits, Mapping)
        or dict(artifact_value_limits)
        != profile.artifact_value_limits.to_json()
    ):
        _fail("artifact value limits do not match the generation profile")
    limits = profile.formal_namespace_limits
    if (
        len(actual_entry_ids) > limits.max_root_entries
        or profile.expected_capacity.root_entries > limits.max_root_entries
        or profile.expected_capacity.total_bytes > limits.max_total_bytes
        or profile.expected_capacity.largest_artifact_bytes
        > limits.max_single_artifact_bytes
    ):
        _fail("generation profile exceeds its Formal Namespace limits")


__all__ = (
    "VerifiedFormalEntry",
    "VerifiedGenerationClosure",
    "VerifierContractError",
    "verify_generation_closure",
    "verify_profile_entry_set",
)
