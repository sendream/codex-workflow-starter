"""Independent generation-bound Authority source for Verifier B."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping

from shared.canonical import digest_value

from .generation_execution_profile_b_v2 import (
    G9,
    G10,
    GenerationExecutionProfile,
    generation_execution_profile_value,
    parse_generation_execution_profile,
    profile_for_generation,
)


_TRACKED_ROOT = Path(__file__).resolve().parents[2]
_MODES = frozenset({"active_tracked", "successor_staging"})
_TASK = re.compile(r"K-[CO][0-9]{2}\Z")
_GENERATION = re.compile(r"ghb-calibration-v2-g[0-9]+\Z")
_ROOTS = (
    PurePosixPath("calibration/governance"),
    PurePosixPath("calibration/v2"),
    PurePosixPath("schemas/v2"),
)
_REVOCATIONS = "calibration/governance/generation-revocations.json"
_READ_LIMIT = 16 * 1024 * 1024
_DIR_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_DIRECTORY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_LEAF_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_ISSUED_B_SOURCES: dict[
    int,
    tuple[object, tuple[Path, str, str, str, str]],
] = {}


class AuthoritySourceBError(ValueError):
    """Verifier B rejected an unsafe, stale, or generation-mixed tree."""


def _identity(metadata: os.stat_result) -> str:
    return digest_value(
        {
            "device": metadata.st_dev,
            "inode": metadata.st_ino,
            "object_kind": "directory",
        }
    )


def _unchanged(first: os.stat_result, second: os.stat_result) -> bool:
    return (
        first.st_dev,
        first.st_ino,
        first.st_mode,
        first.st_size,
        first.st_mtime_ns,
        first.st_ctime_ns,
    ) == (
        second.st_dev,
        second.st_ino,
        second.st_mode,
        second.st_size,
        second.st_mtime_ns,
        second.st_ctime_ns,
    )


def _leaf_bytes(
    parent_fd: int,
    name: str,
    before: os.stat_result,
    held_fds: list[int],
    leaf_bindings: list[tuple[int, str, int, os.stat_result]],
) -> bytes:
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise AuthoritySourceBError("B Authority leaf is not a safe regular file")
    try:
        leaf_fd = os.open(name, _LEAF_FLAGS, dir_fd=parent_fd)
    except OSError as exc:
        raise AuthoritySourceBError("B Authority leaf open failed") from exc
    retained = False
    try:
        opened = os.fstat(leaf_fd)
        if not _unchanged(before, opened):
            raise AuthoritySourceBError("B Authority leaf changed while opening")
        chunks: list[bytes] = []
        byte_count = 0
        while True:
            chunk = os.read(leaf_fd, min(65536, _READ_LIMIT + 1 - byte_count))
            if not chunk:
                break
            chunks.append(chunk)
            byte_count += len(chunk)
            if byte_count > _READ_LIMIT:
                raise AuthoritySourceBError("B Authority leaf is oversized")
        after = os.fstat(leaf_fd)
        held = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if not _unchanged(opened, after) or not _unchanged(after, held):
            raise AuthoritySourceBError("B Authority leaf changed while reading")
        leaf_bindings.append((parent_fd, name, leaf_fd, opened))
        held_fds.append(leaf_fd)
        retained = True
        return b"".join(chunks)
    finally:
        if not retained:
            os.close(leaf_fd)


def _walk(
    directory_fd: int,
    prefix: PurePosixPath,
    rows: list[dict[str, object]],
    payloads: dict[str, bytes],
    held_fds: list[int],
    directory_bindings: list[
        tuple[int, str, int, os.stat_result]
    ],
    leaf_bindings: list[tuple[int, str, int, os.stat_result]],
) -> None:
    opened_directory = os.fstat(directory_fd)
    if not stat.S_ISDIR(opened_directory.st_mode):
        raise AuthoritySourceBError("B Authority directory descriptor is invalid")
    try:
        entries = sorted(os.listdir(directory_fd))
    except OSError as exc:
        raise AuthoritySourceBError("B Authority directory list failed") from exc
    for entry in entries:
        if (
            not isinstance(entry, str)
            or entry in {"", ".", ".."}
            or "/" in entry
            or "\x00" in entry
        ):
            raise AuthoritySourceBError("B Authority entry name is unsafe")
        relative = prefix / entry
        try:
            before = os.stat(entry, dir_fd=directory_fd, follow_symlinks=False)
        except OSError as exc:
            raise AuthoritySourceBError("B Authority entry stat failed") from exc
        if stat.S_ISDIR(before.st_mode):
            rows.append(
                {
                    "relative_path": relative.as_posix(),
                    "object_kind": "directory",
                }
            )
            try:
                child_fd = os.open(entry, _DIR_FLAGS, dir_fd=directory_fd)
            except OSError as exc:
                raise AuthoritySourceBError(
                    "B Authority directory open failed"
                ) from exc
            opened = os.fstat(child_fd)
            if not _unchanged(before, opened):
                os.close(child_fd)
                raise AuthoritySourceBError(
                    "B Authority directory changed while opening"
                )
            directory_bindings.append(
                (directory_fd, entry, child_fd, opened)
            )
            held_fds.append(child_fd)
            _walk(
                child_fd,
                relative,
                rows,
                payloads,
                held_fds,
                directory_bindings,
                leaf_bindings,
            )
            after = os.fstat(child_fd)
            current = os.stat(
                entry,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )
            if not _unchanged(opened, after) or not _unchanged(
                after,
                current,
            ):
                raise AuthoritySourceBError(
                    "B Authority directory changed while traversing"
                )
        elif stat.S_ISREG(before.st_mode):
            content = _leaf_bytes(
                directory_fd,
                entry,
                before,
                held_fds,
                leaf_bindings,
            )
            path = relative.as_posix()
            rows.append(
                {
                    "relative_path": path,
                    "object_kind": "regular",
                    "byte_count": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            )
            payloads[path] = content
        else:
            raise AuthoritySourceBError("B Authority object kind is forbidden")
    if not _unchanged(opened_directory, os.fstat(directory_fd)):
        raise AuthoritySourceBError(
            "B Authority directory changed during enumeration"
        )


def _scan(root: Path) -> tuple[str, str, Mapping[str, bytes]]:
    try:
        root_fd = os.open(os.fspath(root), _DIR_FLAGS)
    except OSError as exc:
        raise AuthoritySourceBError("B Authority root open failed") from exc
    try:
        root_before = os.fstat(root_fd)
        if not stat.S_ISDIR(root_before.st_mode):
            raise AuthoritySourceBError("B Authority root is not a directory")
        rows: list[dict[str, object]] = []
        payloads: dict[str, bytes] = {}
        held_fds: list[int] = []
        directory_bindings: list[
            tuple[int, str, int, os.stat_result]
        ] = []
        leaf_bindings: list[
            tuple[int, str, int, os.stat_result]
        ] = []
        try:
            for tree_root in _ROOTS:
                held_fds.append(os.dup(root_fd))
                current_fd = held_fds[-1]
                prefix = PurePosixPath()
                for component in tree_root.parts:
                    before = os.stat(
                        component,
                        dir_fd=current_fd,
                        follow_symlinks=False,
                    )
                    if not stat.S_ISDIR(before.st_mode):
                        raise AuthoritySourceBError(
                            "B Authority subtree is not a directory"
                        )
                    next_fd = os.open(
                        component,
                        _DIR_FLAGS,
                        dir_fd=current_fd,
                    )
                    opened = os.fstat(next_fd)
                    if not _unchanged(before, opened):
                        os.close(next_fd)
                        raise AuthoritySourceBError(
                            "B Authority subtree changed while opening"
                        )
                    directory_bindings.append(
                        (current_fd, component, next_fd, opened)
                    )
                    held_fds.append(next_fd)
                    current_fd = next_fd
                    prefix /= component
                    rows.append(
                        {
                            "relative_path": prefix.as_posix(),
                            "object_kind": "directory",
                        }
                    )
                _walk(
                    current_fd,
                    prefix,
                    rows,
                    payloads,
                    held_fds,
                    directory_bindings,
                    leaf_bindings,
                )
            for (
                parent_fd,
                name,
                leaf_fd,
                opened,
            ) in reversed(leaf_bindings):
                after = os.fstat(leaf_fd)
                current = os.stat(
                    name,
                    dir_fd=parent_fd,
                    follow_symlinks=False,
                )
                if (
                    not _unchanged(opened, after)
                    or not _unchanged(after, current)
                ):
                    raise AuthoritySourceBError(
                        "B Authority leaf binding changed"
                    )
            for (
                parent_fd,
                component,
                child_fd,
                opened,
            ) in reversed(directory_bindings):
                after = os.fstat(child_fd)
                current = os.stat(
                    component,
                    dir_fd=parent_fd,
                    follow_symlinks=False,
                )
                if (
                    not _unchanged(opened, after)
                    or not _unchanged(after, current)
                ):
                    raise AuthoritySourceBError(
                        "B Authority subtree binding changed"
                    )
        except OSError as exc:
            raise AuthoritySourceBError(
                "B Authority subtree traversal failed"
            ) from exc
        finally:
            for descriptor in reversed(held_fds):
                os.close(descriptor)
        if not _unchanged(root_before, os.fstat(root_fd)):
            raise AuthoritySourceBError("B Authority root changed")
        ordered = sorted(rows, key=lambda row: str(row["relative_path"]))
        return _identity(root_before), digest_value(ordered), payloads
    finally:
        os.close(root_fd)


def inspect_authority_source_root_b(root: Path) -> tuple[str, str]:
    """Independently inspect the selected Verifier B Authority tree."""

    identity, tree_digest, _ = _scan(Path(root))
    return identity, tree_digest


def _generation_set(value: object) -> set[str]:
    if isinstance(value, dict):
        result: set[str] = set()
        for item in value.values():
            result.update(_generation_set(item))
        return result
    if isinstance(value, list):
        result = set()
        for item in value:
            result.update(_generation_set(item))
        return result
    return (
        {value}
        if isinstance(value, str) and _GENERATION.fullmatch(value)
        else set()
    )


def _decode(
    payloads: Mapping[str, bytes],
    generation: str,
) -> Mapping[str, object]:
    values: dict[str, object] = {}
    observed: set[str] = set()
    for relative, content in payloads.items():
        try:
            value = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AuthoritySourceBError("B Authority JSON decode failed") from exc
        values[relative] = value
        if relative != _REVOCATIONS:
            observed.update(_generation_set(value))
    if observed != {generation}:
        raise AuthoritySourceBError("B Authority tree is generation-mixed")
    return values


@dataclass(frozen=True, slots=True, init=False)
class AuthoritySourceB:
    root: Path
    expected_generation: str
    source_mode: str
    root_identity: str
    authority_tree_digest: str

    def __new__(cls, *args: object, **kwargs: object) -> AuthoritySourceB:
        del args, kwargs
        raise AuthoritySourceBError(
            "AuthoritySourceB instances are factory-issued"
        )

    @property
    def profile(self) -> GenerationExecutionProfile:
        return _derived_profile_b(self)

    def require_current(self) -> None:
        _require_issued_b_source(self)
        identity, tree_digest = inspect_authority_source_root_b(self.root)
        if identity != self.root_identity or tree_digest != self.authority_tree_digest:
            raise AuthoritySourceBError("B Authority source is stale")

    def load_authority_value(self, relative: str) -> object:
        content = self.load_authority_bytes(relative)
        try:
            return json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AuthoritySourceBError("B Authority JSON decode failed") from exc

    def load_authority_bytes(self, relative: str) -> bytes:
        _require_issued_b_source(self)
        path = PurePosixPath(relative)
        if (
            path.is_absolute()
            or ".." in path.parts
            or path.as_posix() != relative
        ):
            raise AuthoritySourceBError("B Authority relative path is invalid")
        identity, tree_digest, payloads = _scan(self.root)
        if identity != self.root_identity or tree_digest != self.authority_tree_digest:
            raise AuthoritySourceBError("B Authority source is stale")
        values = _decode(payloads, self.expected_generation)
        if relative not in values:
            raise AuthoritySourceBError("B Authority path is outside inventory")
        return payloads[relative]

    def _task_value(self, relative: str, task_id: str) -> Mapping[str, object]:
        value = self.load_authority_value(relative)
        if (
            not isinstance(value, dict)
            or value.get("suite_generation") != self.expected_generation
            or value.get("task_id") != task_id
        ):
            raise AuthoritySourceBError("B Authority task leaf is invalid")
        return value

    def load_crosswalk(self) -> Mapping[str, object]:
        value = self.load_authority_value(
            "calibration/v2/trial-crosswalk.yaml"
        )
        if (
            not isinstance(value, dict)
            or value.get("suite_generation") != self.expected_generation
        ):
            raise AuthoritySourceBError("B Authority Crosswalk is invalid")
        return value

    def load_sandbox_contract(self) -> Mapping[str, object]:
        value = self.load_authority_value(
            "calibration/v2/sandbox-runtime-closure.yaml"
        )
        if not isinstance(value, dict):
            raise AuthoritySourceBError("B Authority Sandbox contract is invalid")
        return value

    def load_mutation_catalog(self) -> Mapping[str, object]:
        value = self.load_authority_value(
            "calibration/v2/critical-mutations.json"
        )
        if (
            not isinstance(value, dict)
            or value.get("suite_generation") != self.expected_generation
        ):
            raise AuthoritySourceBError("B Authority mutation catalog is invalid")
        return value

    def load_revocation_registry_bytes(self) -> bytes:
        return self.load_authority_bytes(_REVOCATIONS)

    def load_schema(self, schema_name: str) -> Mapping[str, object]:
        if schema_name not in {
            "gate-claim-result.schema.json",
            "instrument-calibration-attestation.schema.json",
            "task-manifest.schema.json",
            "trial-evidence.schema.json",
        }:
            raise AuthoritySourceBError("B Authority schema name is invalid")
        value = self.load_authority_value(f"schemas/v2/{schema_name}")
        if not isinstance(value, dict):
            raise AuthoritySourceBError("B Authority schema is invalid")
        return value

    def load_public_spec(self, task_id: str) -> Mapping[str, object]:
        if _TASK.fullmatch(task_id) is None:
            raise AuthoritySourceBError("B task_id is invalid")
        return self._task_value(
            f"calibration/v2/public-specs/{task_id}.json",
            task_id,
        )

    def load_treatment(self, task_id: str) -> Mapping[str, object]:
        if _TASK.fullmatch(task_id) is None:
            raise AuthoritySourceBError("B task_id is invalid")
        return self._task_value(
            f"calibration/v2/arm-treatments/{task_id}.json",
            task_id,
        )

    def load_independent_oracle(self, task_id: str) -> Mapping[str, object]:
        if _TASK.fullmatch(task_id) is None:
            raise AuthoritySourceBError("B task_id is invalid")
        return self._task_value(
            f"calibration/v2/independent-oracles/{task_id}.json",
            task_id,
        )


def _binding_b(
    source: AuthoritySourceB,
) -> tuple[Path, str, str, str, str]:
    return (
        source.root,
        source.expected_generation,
        source.source_mode,
        source.root_identity,
        source.authority_tree_digest,
    )


def _require_issued_b_source(source: AuthoritySourceB) -> None:
    issued = _ISSUED_B_SOURCES.get(id(source))
    if (
        type(source) is not AuthoritySourceB
        or issued is None
        or issued[0] is not source
        or issued[1] != _binding_b(source)
        or source.source_mode not in _MODES
    ):
        raise AuthoritySourceBError(
            "B AuthoritySource is not an intact factory-issued source"
        )


def _derived_profile_b(
    source: AuthoritySourceB,
) -> GenerationExecutionProfile:
    _require_issued_b_source(source)
    try:
        profile = profile_for_generation(source.expected_generation)
    except ValueError as error:
        raise AuthoritySourceBError(
            "B AuthoritySource generation profile is invalid"
        ) from error
    if profile.generation != source.expected_generation:
        raise AuthoritySourceBError(
            "B AuthoritySource generation profile is inconsistent"
        )
    return profile


def _issue_b_source(
    *,
    root: Path,
    expected_generation: str,
    source_mode: str,
    root_identity: str,
    authority_tree_digest: str,
) -> AuthoritySourceB:
    source = object.__new__(AuthoritySourceB)
    object.__setattr__(source, "root", root)
    object.__setattr__(source, "expected_generation", expected_generation)
    object.__setattr__(source, "source_mode", source_mode)
    object.__setattr__(source, "root_identity", root_identity)
    object.__setattr__(
        source,
        "authority_tree_digest",
        authority_tree_digest,
    )
    binding = _binding_b(source)
    _ISSUED_B_SOURCES[id(source)] = (source, binding)
    return source


def open_authority_source(
    *,
    root: Path,
    expected_generation: str,
    source_mode: str,
    root_identity: str,
    authority_tree_digest: str,
    normal_cli: bool = False,
) -> AuthoritySourceB:
    """Open the exact B Authority source without trusting Producer A."""

    selected = Path(root)
    if source_mode not in _MODES:
        raise AuthoritySourceBError("B Authority source_mode is invalid")
    if normal_cli and (
        source_mode != "active_tracked"
        or expected_generation not in {G9, G10}
    ):
        raise AuthoritySourceBError("normal CLI accepts only active tracked g9/g10")
    if source_mode == "active_tracked":
        try:
            if expected_generation not in {G9, G10} or not os.path.samefile(
                selected,
                _TRACKED_ROOT,
            ):
                raise AuthoritySourceBError(
                    "active tracked mode requires the tracked g9/g10 root"
                )
        except OSError as exc:
            raise AuthoritySourceBError("B tracked root is unavailable") from exc
    actual_identity, actual_digest, payloads = _scan(selected)
    if root_identity != actual_identity or authority_tree_digest != actual_digest:
        raise AuthoritySourceBError("B Authority identity or digest mismatched")
    _decode(payloads, expected_generation)
    profile = parse_generation_execution_profile(
        generation_execution_profile_value(expected_generation),
        expected_generation=expected_generation,
    )
    if profile != profile_for_generation(expected_generation):
        raise AuthoritySourceBError(
            "B Authority generation profile parser is inconsistent"
        )
    return _issue_b_source(
        root=selected,
        expected_generation=expected_generation,
        source_mode=source_mode,
        root_identity=actual_identity,
        authority_tree_digest=actual_digest,
    )


__all__ = (
    "AuthoritySourceB",
    "AuthoritySourceBError",
    "inspect_authority_source_root_b",
    "open_authority_source",
)
