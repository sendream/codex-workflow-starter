"""Verifier-owned materialization of one content-addressed runtime bundle."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping

from shared.canonical import canonical_bytes, digest_value, load_object


class RuntimeProjectionBError(ValueError):
    """Verifier B cannot reconstruct the frozen runtime projection."""


@dataclass(frozen=True)
class RuntimeProjection:
    """Verifier-owned projection record; it imports no campaign code."""

    root: Path
    closure: dict[str, object]
    bwrap_path: Path
    systemd_run_path: Path
    python_path: Path
    manifest_digest: str
    inventory_digest: str
    materialized_paths: tuple[Path, ...]


def _fail(message: str) -> RuntimeProjectionBError:
    return RuntimeProjectionBError(message)


def _mapping(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise _fail(f"{label} must be an object")
    return value


def _list(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise _fail(f"{label} must be an array")
    return value


def _string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise _fail(f"{label} must be a non-empty string")
    return value


def _integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _fail(f"{label} must be a non-negative integer")
    return value


def _digest(value: object, label: str) -> str:
    selected = _string(value, label)
    if (
        len(selected) != 71
        or not selected.startswith("sha256:")
        or any(character not in "0123456789abcdef" for character in selected[7:])
    ):
        raise _fail(f"{label} must be a SHA-256 digest")
    return selected


def _relative(value: object, label: str) -> str:
    path = PurePosixPath(_string(value, label))
    if (
        path.is_absolute()
        or path == PurePosixPath(".")
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise _fail(f"{label} is unsafe")
    return path.as_posix()


def _closure_sources(closure: dict[str, object]) -> list[dict[str, object]]:
    runtime = _mapping(closure.get("runtime"), "runtime")
    result: list[dict[str, object]] = []

    def add(
        row_value: object,
        *,
        kind: str,
        logical_name: str,
        label: str,
        source_override: str | None = None,
    ) -> None:
        row = _mapping(row_value, label)
        source = (
            source_override
            if source_override is not None
            else _string(row.get("source"), f"{label}.source")
        )
        if not Path(source).is_absolute():
            raise _fail(f"{label}.source must be absolute")
        result.append(
            {
                "digest": _digest(row.get("digest"), f"{label}.digest"),
                "kind": kind,
                "logical_name": logical_name,
                "mode": _integer(row.get("mode"), f"{label}.mode"),
                "size": _integer(row.get("size"), f"{label}.size"),
                "source": source,
            }
        )

    for index, raw_tool in enumerate(_list(closure.get("tools"), "tools")):
        tool = _mapping(raw_tool, f"tools[{index}]")
        add(
            tool,
            kind="tool",
            logical_name=_string(tool.get("name"), f"tools[{index}].name"),
            label=f"tools[{index}]",
        )
    for key in ("python", "elf_loader"):
        add(
            runtime.get(key),
            kind="runtime",
            logical_name=key,
            label=f"runtime.{key}",
        )
    for index, raw_library in enumerate(
        _list(runtime.get("libraries"), "runtime.libraries")
    ):
        library = _mapping(raw_library, f"runtime.libraries[{index}]")
        add(
            library,
            kind="runtime",
            logical_name=_string(
                library.get("name"),
                f"runtime.libraries[{index}].name",
            ),
            label=f"runtime.libraries[{index}]",
        )
    stdlib = _mapping(runtime.get("stdlib"), "runtime.stdlib")
    stdlib_root = Path(
        _string(stdlib.get("source"), "runtime.stdlib.source")
    )
    for index, raw_file in enumerate(
        _list(stdlib.get("files"), "runtime.stdlib.files")
    ):
        file_row = _mapping(
            raw_file,
            f"runtime.stdlib.files[{index}]",
        )
        relative = _relative(
            file_row.get("path"),
            f"runtime.stdlib.files[{index}].path",
        )
        add(
            file_row,
            kind="stdlib",
            logical_name=relative,
            label=f"runtime.stdlib.files[{index}]",
            source_override=str(stdlib_root / relative),
        )
    result.sort(
        key=lambda row: (
            str(row["kind"]),
            str(row["logical_name"]),
            str(row["source"]),
        )
    )
    return result


def _logical_inventory(
    sources: list[dict[str, object]],
) -> list[dict[str, object]]:
    result = [
        {
            "digest": row["digest"],
            "kind": row["kind"],
            "logical_name": row["logical_name"],
            "mode": row["mode"],
            "size": row["size"],
        }
        for row in sources
    ]
    result.sort(
        key=lambda row: (
            str(row["kind"]),
            str(row["logical_name"]),
            str(row["digest"]),
        )
    )
    return result


def _projection_relative(row: Mapping[str, object]) -> PurePosixPath:
    kind = str(row["kind"])
    logical_name = str(row["logical_name"])
    if kind == "stdlib":
        return PurePosixPath("stdlib") / _relative(
            logical_name,
            "stdlib logical name",
        )
    basename = PurePosixPath(logical_name).name
    if not basename or basename in {".", ".."} or "\x00" in basename:
        raise _fail("runtime logical name is unsafe")
    discriminator = hashlib.sha256(
        f"{kind}\0{logical_name}".encode("utf-8")
    ).hexdigest()[:16]
    return PurePosixPath(kind) / f"{discriminator}-{basename}"


def _read_object(path: Path, size: int, digest: str) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
        os,
        "O_NOFOLLOW",
        0,
    )
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise _fail("runtime bundle object is unavailable") from error
    try:
        metadata = os.fstat(descriptor)
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or metadata.st_size != size
        ):
            raise _fail("runtime bundle object is unsafe")
        payload = bytearray()
        while len(payload) < size:
            chunk = os.read(descriptor, min(1_048_576, size - len(payload)))
            if not chunk:
                raise _fail("runtime bundle object is truncated")
            payload.extend(chunk)
        if os.read(descriptor, 1):
            raise _fail("runtime bundle object has trailing bytes")
    finally:
        os.close(descriptor)
    selected = bytes(payload)
    if "sha256:" + hashlib.sha256(selected).hexdigest() != digest:
        raise _fail("runtime bundle object digest mismatch")
    return selected


def _write_projection(path: Path, payload: bytes, executable: bool) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    try:
        descriptor = os.open(path, flags, 0o500 if executable else 0o400)
    except OSError as error:
        raise _fail("runtime projection destination is unsafe") from error
    try:
        view = memoryview(payload)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise _fail("runtime projection write failed")
            view = view[written:]
        os.fsync(descriptor)
        os.fchmod(descriptor, 0o555 if executable else 0o444)
        metadata = os.fstat(descriptor)
        if metadata.st_nlink != 1 or metadata.st_mode & 0o222:
            raise _fail("runtime projection output is unsafe")
    finally:
        os.close(descriptor)


def _rewrite_closure(
    closure: dict[str, object],
    projected_by_source: dict[str, str],
    stdlib_root: Path,
    bwrap_path: Path,
) -> dict[str, object]:
    value = json.loads(json.dumps(closure))
    runtime = _mapping(value.get("runtime"), "runtime")
    original_stdlib = _string(
        _mapping(runtime.get("stdlib"), "runtime.stdlib").get("source"),
        "runtime.stdlib.source",
    )
    for raw_tool in _list(value.get("tools"), "tools"):
        tool = _mapping(raw_tool, "tool")
        tool["source"] = projected_by_source[
            _string(tool.get("source"), "tool.source")
        ]
    for key in ("python", "elf_loader"):
        row = _mapping(runtime.get(key), f"runtime.{key}")
        row["source"] = projected_by_source[
            _string(row.get("source"), f"runtime.{key}.source")
        ]
    for raw_library in _list(runtime.get("libraries"), "runtime.libraries"):
        row = _mapping(raw_library, "runtime library")
        row["source"] = projected_by_source[
            _string(row.get("source"), "runtime library source")
        ]
    _mapping(runtime.get("stdlib"), "runtime.stdlib")["source"] = str(
        stdlib_root
    )
    for raw_mount in _list(value.get("mounts"), "mounts"):
        mount = _mapping(raw_mount, "mount")
        source = mount.get("source")
        if source is None:
            continue
        mount["source"] = (
            str(stdlib_root)
            if source == original_stdlib
            else projected_by_source[str(source)]
        )
    argv = _list(value.get("bwrap_argv"), "bwrap_argv")
    argv[0] = str(bwrap_path)
    for index, item in enumerate(argv):
        if item == "--ro-bind":
            source = argv[index + 1]
            argv[index + 1] = (
                str(stdlib_root)
                if source == original_stdlib
                else projected_by_source[str(source)]
            )
    return value


def build_projection(
    *,
    closure: dict[str, object],
    bundle_root: Path,
    projection_root: Path,
    expected_manifest_digest: str,
    expected_inventory_digest: str,
) -> RuntimeProjection:
    """Independently verify and materialize Verifier B's runtime bytes."""

    root = Path(projection_root)
    if root.exists():
        raise _fail("runtime projection destination already exists")
    manifest_path = Path(bundle_root) / "manifest.json"
    try:
        manifest = load_object(manifest_path, label="runtime bundle manifest")
        if manifest_path.read_bytes() != canonical_bytes(manifest):
            raise ValueError
    except (OSError, ValueError) as error:
        raise _fail("runtime bundle manifest is unavailable") from error
    selected = _mapping(manifest, "runtime bundle manifest")
    if set(selected) != {
        "bundle_type",
        "bundle_version",
        "objects",
        "runtime_closure_digest",
        "sources",
        "tools",
    }:
        raise _fail("runtime bundle manifest fields are not exact")
    if (
        selected["bundle_type"] != "ghb_content_addressed_runtime"
        or selected["bundle_version"] != 1
        or selected["runtime_closure_digest"] != digest_value(closure)
    ):
        raise _fail("runtime bundle manifest header is invalid")
    expected_sources = _closure_sources(closure)
    sources = _list(selected["sources"], "sources")
    if canonical_bytes(sources) != canonical_bytes(expected_sources):
        raise _fail("runtime bundle sources do not match the closure")
    logical_inventory = _logical_inventory(expected_sources)
    object_sizes: dict[str, int] = {}
    for row in expected_sources:
        digest = str(row["digest"])
        size = int(row["size"])
        if digest in object_sizes and object_sizes[digest] != size:
            raise _fail("runtime bundle object sizes conflict")
        object_sizes[digest] = size
    expected_objects = [
        {"digest": digest, "size": object_sizes[digest]}
        for digest in sorted(object_sizes)
    ]
    if canonical_bytes(selected["objects"]) != canonical_bytes(expected_objects):
        raise _fail("runtime bundle object inventory is invalid")
    expected_tools = [
        {
            "digest": row["digest"],
            "name": row["logical_name"],
            "source": row["source"],
        }
        for row in expected_sources
        if row["kind"] == "tool"
    ]
    if canonical_bytes(selected["tools"]) != canonical_bytes(expected_tools):
        raise _fail("runtime bundle tool inventory is invalid")
    logical_manifest = {
        "bundle_type": "ghb_content_addressed_runtime",
        "bundle_version": 1,
        "inventory": logical_inventory,
        "objects": expected_objects,
    }
    if (
        digest_value(logical_manifest) != expected_manifest_digest
        or digest_value(logical_inventory) != expected_inventory_digest
    ):
        raise _fail("runtime bundle does not match Suite binding")
    object_root = Path(bundle_root) / "objects"
    try:
        present = {child.name for child in object_root.iterdir()}
    except OSError as error:
        raise _fail("runtime bundle object directory is unavailable") from error
    if present != {digest[7:] for digest in object_sizes}:
        raise _fail("runtime bundle object set is invalid")

    root.mkdir(mode=0o700, parents=True)
    projected_by_source: dict[str, str] = {}
    materialized: list[Path] = []
    for row in expected_sources:
        destination = root / _projection_relative(row)
        payload = _read_object(
            object_root / str(row["digest"])[7:],
            int(row["size"]),
            str(row["digest"]),
        )
        _write_projection(
            destination,
            payload,
            bool(int(row["mode"]) & 0o111),
        )
        projected_by_source[str(row["source"])] = str(destination)
        materialized.append(destination)
    source_by_key = {
        (str(row["kind"]), str(row["logical_name"])): str(row["source"])
        for row in expected_sources
    }
    try:
        bwrap_path = Path(
            projected_by_source[source_by_key[("tool", "bubblewrap")]]
        )
        systemd_path = Path(
            projected_by_source[source_by_key[("tool", "systemd-run")]]
        )
        python_path = Path(
            projected_by_source[source_by_key[("runtime", "python")]]
        )
    except KeyError as error:
        raise _fail("runtime executable inventory is incomplete") from error
    closure_value = _rewrite_closure(
        closure,
        projected_by_source,
        root / "stdlib",
        bwrap_path,
    )
    for directory in sorted(
        {path.parent for path in materialized},
        key=lambda path: len(path.parts),
        reverse=True,
    ):
        directory.chmod(0o555)
    root.chmod(0o555)
    return RuntimeProjection(
        root=root,
        closure=closure_value,
        bwrap_path=bwrap_path,
        systemd_run_path=systemd_path,
        python_path=python_path,
        manifest_digest=expected_manifest_digest,
        inventory_digest=expected_inventory_digest,
        materialized_paths=tuple(sorted(materialized)),
    )
