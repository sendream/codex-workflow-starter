"""Generation-bound, descriptor-relative Authority source for Producer A."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_value,
)

from .generation_execution_profile_v2 import (
    G9,
    G10,
    GenerationExecutionProfile,
    generation_execution_profile_value,
    parse_generation_execution_profile,
    profile_for_generation,
)


_BENCHMARK_ROOT = Path(__file__).resolve().parents[2]
_SOURCE_MODES = frozenset({"active_tracked", "successor_staging"})
_TASK_ID = re.compile(r"K-[CO][0-9]{2}\Z")
_GENERATION = re.compile(r"ghb-calibration-v2-g[0-9]+\Z")
_TREE_ROOTS = (
    PurePosixPath("calibration/governance"),
    PurePosixPath("calibration/v2"),
    PurePosixPath("schemas/v2"),
)
_REVOCATION_REGISTRY = (
    "calibration/governance/generation-revocations.json"
)
_MAX_AUTHORITY_BYTES = 16 * 1024 * 1024
_DIRECTORY_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_DIRECTORY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_FILE_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)
_ISSUED_AUTHORITY_SOURCES: dict[
    int,
    tuple[object, tuple[Path, str, str, str, str]],
] = {}


class AuthoritySourceError(ValueError):
    """The selected Authority tree is unsafe, stale, or generation-mixed."""


def _root_identity(metadata: os.stat_result) -> str:
    return digest_value(
        {
            "device": metadata.st_dev,
            "inode": metadata.st_ino,
            "object_kind": "directory",
        }
    )


def _same_object(left: os.stat_result, right: os.stat_result) -> bool:
    return (
        left.st_dev,
        left.st_ino,
        left.st_mode,
        left.st_size,
        left.st_mtime_ns,
        left.st_ctime_ns,
    ) == (
        right.st_dev,
        right.st_ino,
        right.st_mode,
        right.st_size,
        right.st_mtime_ns,
        right.st_ctime_ns,
    )


def _read_regular(
    directory_fd: int,
    name: str,
    before: os.stat_result,
    held_fds: list[int],
    leaf_bindings: list[tuple[int, str, int, os.stat_result]],
) -> bytes:
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise AuthoritySourceError("Authority leaf is not a single-link file")
    try:
        file_fd = os.open(name, _FILE_FLAGS, dir_fd=directory_fd)
    except OSError as exc:
        raise AuthoritySourceError("Authority leaf cannot be opened safely") from exc
    retained = False
    try:
        opened = os.fstat(file_fd)
        if not _same_object(before, opened):
            raise AuthoritySourceError("Authority leaf changed while opening")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(file_fd, min(65536, _MAX_AUTHORITY_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > _MAX_AUTHORITY_BYTES:
                raise AuthoritySourceError("Authority leaf exceeds the read bound")
        after = os.fstat(file_fd)
        current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if not _same_object(opened, after) or not _same_object(after, current):
            raise AuthoritySourceError("Authority leaf changed during the read")
        leaf_bindings.append((directory_fd, name, file_fd, opened))
        held_fds.append(file_fd)
        retained = True
        return b"".join(chunks)
    finally:
        if not retained:
            os.close(file_fd)


def _scan_directory(
    directory_fd: int,
    relative: PurePosixPath,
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
        raise AuthoritySourceError("Authority directory descriptor is invalid")
    try:
        names = sorted(os.listdir(directory_fd))
    except OSError as exc:
        raise AuthoritySourceError("Authority directory cannot be listed") from exc
    for name in names:
        if (
            not isinstance(name, str)
            or name in {"", ".", ".."}
            or "/" in name
            or "\x00" in name
        ):
            raise AuthoritySourceError("Authority entry name is unsafe")
        entry_path = relative / name
        try:
            metadata = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        except OSError as exc:
            raise AuthoritySourceError("Authority entry cannot be inspected") from exc
        if stat.S_ISDIR(metadata.st_mode):
            rows.append(
                {
                    "relative_path": entry_path.as_posix(),
                    "object_kind": "directory",
                }
            )
            try:
                child_fd = os.open(name, _DIRECTORY_FLAGS, dir_fd=directory_fd)
            except OSError as exc:
                raise AuthoritySourceError(
                    "Authority directory cannot be opened safely"
                ) from exc
            opened = os.fstat(child_fd)
            if (
                not stat.S_ISDIR(opened.st_mode)
                or not _same_object(metadata, opened)
            ):
                os.close(child_fd)
                raise AuthoritySourceError("Authority directory changed")
            directory_bindings.append(
                (directory_fd, name, child_fd, opened)
            )
            held_fds.append(child_fd)
            _scan_directory(
                child_fd,
                entry_path,
                rows,
                payloads,
                held_fds,
                directory_bindings,
                leaf_bindings,
            )
            current = os.stat(
                name,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )
            if not _same_object(opened, os.fstat(child_fd)) or not _same_object(
                opened,
                current,
            ):
                raise AuthoritySourceError(
                    "Authority directory changed during traversal"
                )
        elif stat.S_ISREG(metadata.st_mode):
            content = _read_regular(
                directory_fd,
                name,
                metadata,
                held_fds,
                leaf_bindings,
            )
            key = entry_path.as_posix()
            rows.append(
                {
                    "relative_path": key,
                    "object_kind": "regular",
                    "byte_count": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            )
            payloads[key] = content
        else:
            raise AuthoritySourceError(
                "Authority tree contains a non-regular object"
            )
    if not _same_object(opened_directory, os.fstat(directory_fd)):
        raise AuthoritySourceError(
            "Authority directory changed during enumeration"
        )


def _scan_root(root: Path) -> tuple[str, str, Mapping[str, bytes]]:
    try:
        root_fd = os.open(os.fspath(root), _DIRECTORY_FLAGS)
    except OSError as exc:
        raise AuthoritySourceError("Authority root cannot be opened safely") from exc
    try:
        root_metadata = os.fstat(root_fd)
        if not stat.S_ISDIR(root_metadata.st_mode):
            raise AuthoritySourceError("Authority root is not a directory")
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
            for tree_root in _TREE_ROOTS:
                held_fds.append(os.dup(root_fd))
                current_fd = held_fds[-1]
                relative = PurePosixPath()
                for component in tree_root.parts:
                    before = os.stat(
                        component,
                        dir_fd=current_fd,
                        follow_symlinks=False,
                    )
                    if not stat.S_ISDIR(before.st_mode):
                        raise AuthoritySourceError(
                            "Authority subtree is not a directory"
                        )
                    next_fd = os.open(
                        component,
                        _DIRECTORY_FLAGS,
                        dir_fd=current_fd,
                    )
                    opened = os.fstat(next_fd)
                    if not _same_object(before, opened):
                        os.close(next_fd)
                        raise AuthoritySourceError(
                            "Authority subtree changed while opening"
                        )
                    directory_bindings.append(
                        (current_fd, component, next_fd, opened)
                    )
                    held_fds.append(next_fd)
                    current_fd = next_fd
                    relative /= component
                    rows.append(
                        {
                            "relative_path": relative.as_posix(),
                            "object_kind": "directory",
                        }
                    )
                _scan_directory(
                    current_fd,
                    relative,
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
                    not _same_object(opened, after)
                    or not _same_object(after, current)
                ):
                    raise AuthoritySourceError(
                        "Authority leaf binding changed during traversal"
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
                    not _same_object(opened, after)
                    or not _same_object(after, current)
                ):
                    raise AuthoritySourceError(
                        "Authority subtree binding changed during traversal"
                    )
        except OSError as exc:
            raise AuthoritySourceError(
                "Authority subtree cannot be traversed safely"
            ) from exc
        finally:
            for descriptor in reversed(held_fds):
                os.close(descriptor)
        ending = os.fstat(root_fd)
        if not _same_object(root_metadata, ending):
            raise AuthoritySourceError("Authority root changed during traversal")
        return (
            _root_identity(root_metadata),
            digest_value(sorted(rows, key=lambda row: str(row["relative_path"]))),
            payloads,
        )
    finally:
        os.close(root_fd)


def inspect_authority_source_root(root: Path) -> tuple[str, str]:
    """Return the held root identity and exact Authority tree digest."""

    identity, tree_digest, _payloads = _scan_root(Path(root))
    return identity, tree_digest


def bind_runtime_projection(
    authority_closure: Mapping[str, object],
    projection: object,
) -> dict[str, object]:
    """Bind one active runtime projection to exact held Authority bytes."""

    from calibration import runtime_bundle_v2
    from calibration import runtime_closure as runtime_closure_contract

    projected = getattr(projection, "closure", None)
    if not isinstance(projected, Mapping):
        raise AuthoritySourceError("active runtime projection has no closure")

    def rows(value: Mapping[str, object]) -> tuple[Mapping[str, object], ...]:
        runtime = value.get("runtime")
        tools = value.get("tools")
        if not isinstance(runtime, Mapping) or not isinstance(tools, list):
            raise AuthoritySourceError("runtime closure inventory is invalid")
        libraries = runtime.get("libraries")
        if not isinstance(libraries, list):
            raise AuthoritySourceError(
                "runtime closure libraries are invalid"
            )
        selected = (
            *tools,
            runtime.get("python"),
            runtime.get("elf_loader"),
            *libraries,
        )
        if any(not isinstance(row, Mapping) for row in selected):
            raise AuthoritySourceError("runtime closure row is invalid")
        return selected  # type: ignore[return-value]

    original_rows = rows(authority_closure)
    projected_rows = rows(projected)
    if len(original_rows) != len(projected_rows):
        raise AuthoritySourceError("runtime projection inventory drifted")
    projected_by_source: dict[str, str] = {}
    for original, replacement in zip(original_rows, projected_rows):
        source = original.get("source")
        destination = replacement.get("source")
        if not isinstance(source, str) or not isinstance(destination, str):
            raise AuthoritySourceError(
                "runtime projection source is invalid"
            )
        previous = projected_by_source.setdefault(source, destination)
        if previous != destination:
            raise AuthoritySourceError(
                "runtime projection source is ambiguous"
            )
    projected_runtime = projected.get("runtime")
    assert isinstance(projected_runtime, Mapping)
    projected_stdlib = projected_runtime.get("stdlib")
    if not isinstance(projected_stdlib, Mapping) or not isinstance(
        projected_stdlib.get("source"),
        str,
    ):
        raise AuthoritySourceError("runtime projection stdlib is invalid")
    projected_tools = projected.get("tools")
    assert isinstance(projected_tools, list)
    projected_bwrap = [
        row.get("source")
        for row in projected_tools
        if isinstance(row, Mapping) and row.get("name") == "bubblewrap"
    ]
    if len(projected_bwrap) != 1 or not isinstance(
        projected_bwrap[0],
        str,
    ):
        raise AuthoritySourceError(
            "runtime projection Bubblewrap is invalid"
        )
    try:
        expected = runtime_bundle_v2._rewrite_projection_closure(
            dict(authority_closure),
            projected_by_source=projected_by_source,
            projected_stdlib_root=str(projected_stdlib["source"]),
            projected_bwrap=projected_bwrap[0],
        )
        if canonical_bytes(expected) != canonical_bytes(projected):
            raise AuthoritySourceError(
                "active runtime projection is not owned by held Authority"
            )
        runtime_closure_contract._validate_against_projection(
            expected,
            projection,
        )
    except AuthoritySourceError:
        raise
    except (
        CanonicalContractError,
        runtime_bundle_v2.RuntimeBundleError,
        runtime_closure_contract.RuntimeClosureError,
    ) as error:
        raise AuthoritySourceError(
            "active runtime projection cannot bind held Authority"
        ) from error
    return expected


def _generation_values(value: object) -> set[str]:
    if isinstance(value, dict):
        result: set[str] = set()
        for item in value.values():
            result.update(_generation_values(item))
        return result
    if isinstance(value, list):
        result = set()
        for item in value:
            result.update(_generation_values(item))
        return result
    if isinstance(value, str) and _GENERATION.fullmatch(value):
        return {value}
    return set()


def _parse_payloads(
    payloads: Mapping[str, bytes],
    *,
    expected_generation: str,
) -> Mapping[str, object]:
    parsed: dict[str, object] = {}
    generations: set[str] = set()
    for relative_path, content in payloads.items():
        try:
            value = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AuthoritySourceError(
                "Authority leaf is not canonical JSON-compatible data"
            ) from exc
        parsed[relative_path] = value
        if relative_path != _REVOCATION_REGISTRY:
            generations.update(_generation_values(value))
    if generations != {expected_generation}:
        raise AuthoritySourceError("Authority tree is generation-mixed")
    return parsed


@dataclass(frozen=True, slots=True, init=False)
class AuthoritySource:
    root: Path
    expected_generation: str
    source_mode: str
    root_identity: str
    authority_tree_digest: str

    def __new__(cls, *args: object, **kwargs: object) -> AuthoritySource:
        del args, kwargs
        raise AuthoritySourceError(
            "AuthoritySource instances are factory-issued"
        )

    @property
    def profile(self) -> GenerationExecutionProfile:
        return _derived_profile(self)

    def require_current(self) -> None:
        _require_issued_source(self)
        identity, tree_digest = inspect_authority_source_root(self.root)
        if (
            identity != self.root_identity
            or tree_digest != self.authority_tree_digest
        ):
            raise AuthoritySourceError("Authority source changed after selection")

    def load_authority_value(self, relative_path: str) -> object:
        """Load one inventory-bound Authority value after a full recheck."""

        content = self.load_authority_bytes(relative_path)
        try:
            value = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AuthoritySourceError(
                "Authority leaf is not canonical JSON-compatible data"
            ) from exc
        return value

    def load_authority_bytes(self, relative_path: str) -> bytes:
        """Load exact inventory-bound bytes after a full no-follow recheck."""

        _require_issued_source(self)
        path = PurePosixPath(relative_path)
        if (
            path.is_absolute()
            or ".." in path.parts
            or path.as_posix() != relative_path
        ):
            raise AuthoritySourceError("Authority relative path is invalid")
        identity, tree_digest, payloads = _scan_root(self.root)
        if (
            identity != self.root_identity
            or tree_digest != self.authority_tree_digest
        ):
            raise AuthoritySourceError("Authority source changed after selection")
        parsed = _parse_payloads(
            payloads,
            expected_generation=self.expected_generation,
        )
        if relative_path not in parsed:
            raise AuthoritySourceError("Authority path is outside the inventory")
        return payloads[relative_path]

    def _load(self, relative_path: str, task_id: str) -> Mapping[str, object]:
        value = self.load_authority_value(relative_path)
        if (
            not isinstance(value, dict)
            or value.get("suite_generation") != self.expected_generation
            or value.get("task_id") != task_id
        ):
            raise AuthoritySourceError("Authority task leaf is invalid")
        return value

    def load_crosswalk(self) -> Mapping[str, object]:
        value = self.load_authority_value(
            "calibration/v2/trial-crosswalk.yaml"
        )
        if (
            not isinstance(value, dict)
            or value.get("suite_generation") != self.expected_generation
        ):
            raise AuthoritySourceError("Authority Crosswalk is invalid")
        return value

    def load_sandbox_contract(self) -> Mapping[str, object]:
        value = self.load_authority_value(
            "calibration/v2/sandbox-runtime-closure.yaml"
        )
        if not isinstance(value, dict):
            raise AuthoritySourceError("Authority Sandbox contract is invalid")
        return value

    def load_mutation_catalog(self) -> Mapping[str, object]:
        value = self.load_authority_value(
            "calibration/v2/critical-mutations.json"
        )
        if (
            not isinstance(value, dict)
            or value.get("suite_generation") != self.expected_generation
        ):
            raise AuthoritySourceError("Authority mutation catalog is invalid")
        return value

    def load_revocation_registry_bytes(self) -> bytes:
        return self.load_authority_bytes(_REVOCATION_REGISTRY)

    def load_schema(self, schema_name: str) -> Mapping[str, object]:
        if schema_name not in {
            "gate-claim-result.schema.json",
            "instrument-calibration-attestation.schema.json",
            "task-manifest.schema.json",
            "trial-evidence.schema.json",
        }:
            raise AuthoritySourceError("Authority schema name is invalid")
        value = self.load_authority_value(f"schemas/v2/{schema_name}")
        if not isinstance(value, dict):
            raise AuthoritySourceError("Authority schema is invalid")
        return value

    def load_public_spec(self, task_id: str) -> Mapping[str, object]:
        if _TASK_ID.fullmatch(task_id) is None:
            raise AuthoritySourceError("task_id is invalid")
        return self._load(
            f"calibration/v2/public-specs/{task_id}.json",
            task_id,
        )

    def load_treatment(self, task_id: str) -> Mapping[str, object]:
        if _TASK_ID.fullmatch(task_id) is None:
            raise AuthoritySourceError("task_id is invalid")
        return self._load(
            f"calibration/v2/arm-treatments/{task_id}.json",
            task_id,
        )

    def load_independent_oracle(self, task_id: str) -> Mapping[str, object]:
        if _TASK_ID.fullmatch(task_id) is None:
            raise AuthoritySourceError("task_id is invalid")
        return self._load(
            f"calibration/v2/independent-oracles/{task_id}.json",
            task_id,
        )


def _source_binding(source: AuthoritySource) -> tuple[Path, str, str, str, str]:
    return (
        source.root,
        source.expected_generation,
        source.source_mode,
        source.root_identity,
        source.authority_tree_digest,
    )


def _require_issued_source(source: AuthoritySource) -> None:
    issued = _ISSUED_AUTHORITY_SOURCES.get(id(source))
    if (
        type(source) is not AuthoritySource
        or issued is None
        or issued[0] is not source
        or issued[1] != _source_binding(source)
        or source.source_mode not in _SOURCE_MODES
    ):
        raise AuthoritySourceError(
            "AuthoritySource is not an intact factory-issued source"
        )


def _derived_profile(source: AuthoritySource) -> GenerationExecutionProfile:
    _require_issued_source(source)
    try:
        profile = profile_for_generation(source.expected_generation)
    except ValueError as error:
        raise AuthoritySourceError(
            "AuthoritySource generation profile is invalid"
        ) from error
    if profile.generation != source.expected_generation:
        raise AuthoritySourceError(
            "AuthoritySource generation profile is inconsistent"
        )
    return profile


def _issue_authority_source(
    *,
    root: Path,
    expected_generation: str,
    source_mode: str,
    root_identity: str,
    authority_tree_digest: str,
) -> AuthoritySource:
    source = object.__new__(AuthoritySource)
    object.__setattr__(source, "root", root)
    object.__setattr__(source, "expected_generation", expected_generation)
    object.__setattr__(source, "source_mode", source_mode)
    object.__setattr__(source, "root_identity", root_identity)
    object.__setattr__(
        source,
        "authority_tree_digest",
        authority_tree_digest,
    )
    binding = _source_binding(source)
    _ISSUED_AUTHORITY_SOURCES[id(source)] = (source, binding)
    return source


def open_authority_source(
    *,
    root: Path,
    expected_generation: str,
    source_mode: str,
    root_identity: str,
    authority_tree_digest: str,
    normal_cli: bool = False,
) -> AuthoritySource:
    """Open one exact Authority generation after identity and digest checks."""

    selected_root = Path(root)
    if source_mode not in _SOURCE_MODES:
        raise AuthoritySourceError("Authority source_mode is invalid")
    if normal_cli and (
        source_mode != "active_tracked"
        or expected_generation not in {G9, G10}
    ):
        raise AuthoritySourceError("normal CLI accepts only active tracked g9/g10")
    if source_mode == "active_tracked":
        try:
            if (
                expected_generation not in {G9, G10}
                or not os.path.samefile(selected_root, _BENCHMARK_ROOT)
            ):
                raise AuthoritySourceError(
                    "active tracked mode requires the tracked g9/g10 root"
                )
        except OSError as exc:
            raise AuthoritySourceError("active tracked root is unavailable") from exc
    actual_identity, actual_digest, payloads = _scan_root(selected_root)
    if (
        root_identity != actual_identity
        or authority_tree_digest != actual_digest
    ):
        raise AuthoritySourceError("Authority identity or tree digest mismatched")
    _parse_payloads(payloads, expected_generation=expected_generation)
    profile = parse_generation_execution_profile(
        generation_execution_profile_value(expected_generation),
        expected_generation=expected_generation,
    )
    if profile != profile_for_generation(expected_generation):
        raise AuthoritySourceError(
            "Authority generation profile parser is inconsistent"
        )
    return _issue_authority_source(
        root=selected_root,
        expected_generation=expected_generation,
        source_mode=source_mode,
        root_identity=actual_identity,
        authority_tree_digest=actual_digest,
    )


__all__ = (
    "AuthoritySource",
    "AuthoritySourceError",
    "bind_runtime_projection",
    "inspect_authority_source_root",
    "open_authority_source",
)
