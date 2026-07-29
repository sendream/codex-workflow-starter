"""Content-addressed evidence bundle for one frozen sandbox runtime closure."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_value,
    load_object,
)


_CHUNK_SIZE = 1024 * 1024
_MAX_OBJECT_BYTES = 32 * 1024 * 1024
_MAX_BUNDLE_BYTES = 256 * 1024 * 1024
_DIGEST_PREFIX = "sha256:"
_MANIFEST_FIELDS = frozenset(
    {
        "bundle_type",
        "bundle_version",
        "objects",
        "runtime_closure_digest",
        "sources",
        "tools",
    }
)
_OBJECT_FIELDS = frozenset({"digest", "size"})
_SOURCE_FIELDS = frozenset(
    {"digest", "kind", "logical_name", "mode", "size", "source"}
)
_TOOL_FIELDS = frozenset({"digest", "name", "source"})


class RuntimeBundleError(ValueError):
    """The frozen runtime bundle is incomplete, unsafe, or inconsistent."""


@dataclass(frozen=True)
class RuntimeProjection:
    """One path-bounded, read-only replay view of verified runtime bytes."""

    root: Path
    closure: dict[str, object]
    bwrap_path: Path
    systemd_run_path: Path
    python_path: Path
    manifest_digest: str
    inventory_digest: str
    materialized_paths: tuple[Path, ...]


def _require_mapping(value: object, *, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise RuntimeBundleError(f"{label} must be an object")
    return value


def _require_list(value: object, *, label: str) -> list[object]:
    if not isinstance(value, list):
        raise RuntimeBundleError(f"{label} must be an array")
    return value


def _require_string(value: object, *, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise RuntimeBundleError(f"{label} must be a non-empty string")
    return value


def _require_integer(value: object, *, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise RuntimeBundleError(f"{label} must be a non-negative integer")
    return value


def _digest_hex(value: str, *, label: str) -> str:
    selected = _require_string(value, label=label)
    if (
        not selected.startswith(_DIGEST_PREFIX)
        or len(selected) != len(_DIGEST_PREFIX) + 64
    ):
        raise RuntimeBundleError(f"{label} is not a SHA-256 digest")
    suffix = selected[len(_DIGEST_PREFIX) :]
    if any(character not in "0123456789abcdef" for character in suffix):
        raise RuntimeBundleError(f"{label} is not a SHA-256 digest")
    return suffix


def _safe_relative(value: object, *, label: str) -> str:
    selected = PurePosixPath(_require_string(value, label=label))
    if selected.is_absolute() or selected == PurePosixPath("."):
        raise RuntimeBundleError(f"{label} must be a relative path")
    if any(part in {"", ".", ".."} for part in selected.parts):
        raise RuntimeBundleError(f"{label} contains an unsafe component")
    return selected.as_posix()


def _exact_fields(
    value: dict[str, object],
    expected: frozenset[str],
    *,
    label: str,
) -> None:
    if set(value) != expected:
        raise RuntimeBundleError(f"{label} fields are not exact")


def _source_row(
    value: object,
    *,
    kind: str,
    label: str,
    logical_name: str,
) -> dict[str, object]:
    row = _require_mapping(value, label=label)
    source = Path(_require_string(row.get("source"), label=f"{label}.source"))
    if not source.is_absolute():
        raise RuntimeBundleError(f"{label}.source must be absolute")
    digest = _require_string(row.get("digest"), label=f"{label}.digest")
    _digest_hex(digest, label=f"{label}.digest")
    size = _require_integer(row.get("size"), label=f"{label}.size")
    mode = _require_integer(row.get("mode"), label=f"{label}.mode")
    return {
        "digest": digest,
        "kind": kind,
        "logical_name": logical_name,
        "mode": mode,
        "size": size,
        "source": str(source),
    }


def _source_inventory(closure: dict[str, object]) -> list[dict[str, object]]:
    runtime = _require_mapping(closure.get("runtime"), label="runtime")
    inventory: list[dict[str, object]] = []

    tools = _require_list(closure.get("tools"), label="tools")
    for index, raw_tool in enumerate(tools):
        tool = _require_mapping(raw_tool, label=f"tools[{index}]")
        name = _require_string(tool.get("name"), label=f"tools[{index}].name")
        inventory.append(
            _source_row(
                tool,
                kind="tool",
                label=f"tools[{index}]",
                logical_name=name,
            )
        )

    for key in ("python", "elf_loader"):
        inventory.append(
            _source_row(
                runtime.get(key),
                kind="runtime",
                label=f"runtime.{key}",
                logical_name=key,
            )
        )

    libraries = _require_list(
        runtime.get("libraries"),
        label="runtime.libraries",
    )
    for index, raw_library in enumerate(libraries):
        library = _require_mapping(
            raw_library,
            label=f"runtime.libraries[{index}]",
        )
        name = _require_string(
            library.get("name"),
            label=f"runtime.libraries[{index}].name",
        )
        inventory.append(
            _source_row(
                library,
                kind="runtime",
                label=f"runtime.libraries[{index}]",
                logical_name=name,
            )
        )

    stdlib = _require_mapping(runtime.get("stdlib"), label="runtime.stdlib")
    stdlib_root = Path(
        _require_string(
            stdlib.get("source"),
            label="runtime.stdlib.source",
        )
    )
    if not stdlib_root.is_absolute():
        raise RuntimeBundleError("runtime.stdlib.source must be absolute")
    files = _require_list(stdlib.get("files"), label="runtime.stdlib.files")
    for index, raw_file in enumerate(files):
        file_row = _require_mapping(
            raw_file,
            label=f"runtime.stdlib.files[{index}]",
        )
        relative = _safe_relative(
            file_row.get("path"),
            label=f"runtime.stdlib.files[{index}].path",
        )
        inventory.append(
            _source_row(
                {
                    **file_row,
                    "source": str(stdlib_root / relative),
                },
                kind="stdlib",
                label=f"runtime.stdlib.files[{index}]",
                logical_name=relative,
            )
        )

    inventory.sort(
        key=lambda row: (
            str(row["kind"]),
            str(row["logical_name"]),
            str(row["source"]),
        )
    )
    return inventory


def _read_source(row: dict[str, object]) -> bytes:
    path = Path(str(row["source"]))
    expected_size = int(row["size"])
    if expected_size > _MAX_OBJECT_BYTES:
        raise RuntimeBundleError(f"runtime object exceeds size limit: {path}")
    flags = os.O_RDONLY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise RuntimeBundleError(f"runtime source cannot be opened: {path}") from error
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise RuntimeBundleError(
                f"runtime source must be a single-link regular file: {path}"
            )
        if before.st_size != expected_size:
            raise RuntimeBundleError(f"runtime source size drift: {path}")
        chunks: list[bytes] = []
        remaining = expected_size
        digest = hashlib.sha256()
        while remaining:
            chunk = os.read(descriptor, min(_CHUNK_SIZE, remaining))
            if not chunk:
                raise RuntimeBundleError(f"runtime source truncated: {path}")
            chunks.append(chunk)
            digest.update(chunk)
            remaining -= len(chunk)
        if os.read(descriptor, 1):
            raise RuntimeBundleError(f"runtime source grew while reading: {path}")
        after = os.fstat(descriptor)
        identity_fields = (
            "st_dev",
            "st_ino",
            "st_mode",
            "st_nlink",
            "st_size",
            "st_mtime_ns",
            "st_ctime_ns",
        )
        if any(getattr(before, field) != getattr(after, field) for field in identity_fields):
            raise RuntimeBundleError(f"runtime source changed while reading: {path}")
        actual_digest = _DIGEST_PREFIX + digest.hexdigest()
        if actual_digest != row["digest"]:
            raise RuntimeBundleError(f"runtime source digest drift: {path}")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _publish_object(path: Path, payload: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    try:
        descriptor = os.open(path, flags, 0o400)
    except FileExistsError:
        return
    try:
        view = memoryview(payload)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise RuntimeBundleError(f"failed to write runtime object: {path}")
            view = view[written:]
        os.fsync(descriptor)
        os.fchmod(descriptor, 0o400)
    finally:
        os.close(descriptor)


def _expected_manifest(
    closure: dict[str, object],
    inventory: Iterable[dict[str, object]],
) -> dict[str, object]:
    sources = [dict(row) for row in inventory]
    object_sizes: dict[str, int] = {}
    for row in sources:
        digest = str(row["digest"])
        size = int(row["size"])
        previous = object_sizes.setdefault(digest, size)
        if previous != size:
            raise RuntimeBundleError("one digest has conflicting object sizes")
    objects = [
        {"digest": digest, "size": object_sizes[digest]}
        for digest in sorted(object_sizes)
    ]
    tools = [
        {
            "digest": row["digest"],
            "name": row["logical_name"],
            "source": row["source"],
        }
        for row in sources
        if row["kind"] == "tool"
    ]
    return {
        "bundle_type": "ghb_content_addressed_runtime",
        "bundle_version": 1,
        "objects": objects,
        "runtime_closure_digest": digest_value(closure),
        "sources": sources,
        "tools": tools,
    }


def logical_inventory(manifest: object) -> list[dict[str, object]]:
    """Return the path-independent logical runtime object inventory."""

    selected = _require_mapping(manifest, label="runtime bundle manifest")
    _exact_fields(selected, _MANIFEST_FIELDS, label="runtime bundle manifest")
    if (
        selected.get("bundle_type") != "ghb_content_addressed_runtime"
        or selected.get("bundle_version") != 1
    ):
        raise RuntimeBundleError("runtime bundle manifest header is invalid")
    closure_digest = _require_string(
        selected.get("runtime_closure_digest"),
        label="runtime_closure_digest",
    )
    _digest_hex(closure_digest, label="runtime_closure_digest")

    sources: list[dict[str, object]] = []
    logical_keys: set[tuple[str, str]] = set()
    for index, raw_source in enumerate(
        _require_list(selected.get("sources"), label="sources")
    ):
        source = _require_mapping(raw_source, label=f"sources[{index}]")
        _exact_fields(source, _SOURCE_FIELDS, label=f"sources[{index}]")
        digest = _require_string(
            source.get("digest"),
            label=f"sources[{index}].digest",
        )
        _digest_hex(digest, label=f"sources[{index}].digest")
        kind = _require_string(
            source.get("kind"),
            label=f"sources[{index}].kind",
        )
        if kind not in {"runtime", "stdlib", "tool"}:
            raise RuntimeBundleError(f"sources[{index}].kind is invalid")
        logical_name = _require_string(
            source.get("logical_name"),
            label=f"sources[{index}].logical_name",
        )
        logical_key = (kind, logical_name)
        if logical_key in logical_keys:
            raise RuntimeBundleError("runtime bundle logical source is duplicated")
        logical_keys.add(logical_key)
        source_path = Path(
            _require_string(
                source.get("source"),
                label=f"sources[{index}].source",
            )
        )
        if not source_path.is_absolute():
            raise RuntimeBundleError(
                f"sources[{index}].source must be absolute provenance"
            )
        sources.append(
            {
                "digest": digest,
                "kind": kind,
                "logical_name": logical_name,
                "mode": _require_integer(
                    source.get("mode"),
                    label=f"sources[{index}].mode",
                ),
                "size": _require_integer(
                    source.get("size"),
                    label=f"sources[{index}].size",
                ),
            }
        )
    sources.sort(
        key=lambda row: (
            str(row["kind"]),
            str(row["logical_name"]),
            str(row["digest"]),
        )
    )

    objects: list[dict[str, object]] = []
    object_digests: set[str] = set()
    for index, raw_object in enumerate(
        _require_list(selected.get("objects"), label="objects")
    ):
        row = _require_mapping(raw_object, label=f"objects[{index}]")
        _exact_fields(row, _OBJECT_FIELDS, label=f"objects[{index}]")
        digest = _require_string(
            row.get("digest"),
            label=f"objects[{index}].digest",
        )
        _digest_hex(digest, label=f"objects[{index}].digest")
        if digest in object_digests:
            raise RuntimeBundleError("runtime bundle object is duplicated")
        object_digests.add(digest)
        objects.append(
            {
                "digest": digest,
                "size": _require_integer(
                    row.get("size"),
                    label=f"objects[{index}].size",
                ),
            }
        )
    objects.sort(key=lambda row: str(row["digest"]))
    expected_objects: dict[str, int] = {}
    for row in sources:
        digest = str(row["digest"])
        size = int(row["size"])
        prior = expected_objects.setdefault(digest, size)
        if prior != size:
            raise RuntimeBundleError("one digest has conflicting source sizes")
    if objects != [
        {"digest": digest, "size": expected_objects[digest]}
        for digest in sorted(expected_objects)
    ]:
        raise RuntimeBundleError(
            "runtime bundle objects do not match the logical inventory"
        )

    tools: list[dict[str, object]] = []
    for index, raw_tool in enumerate(
        _require_list(selected.get("tools"), label="tools")
    ):
        tool = _require_mapping(raw_tool, label=f"tools[{index}]")
        _exact_fields(tool, _TOOL_FIELDS, label=f"tools[{index}]")
        digest = _require_string(
            tool.get("digest"),
            label=f"tools[{index}].digest",
        )
        _digest_hex(digest, label=f"tools[{index}].digest")
        name = _require_string(
            tool.get("name"),
            label=f"tools[{index}].name",
        )
        source = Path(
            _require_string(
                tool.get("source"),
                label=f"tools[{index}].source",
            )
        )
        if not source.is_absolute():
            raise RuntimeBundleError(
                f"tools[{index}].source must be absolute provenance"
            )
        tools.append({"digest": digest, "name": name})
    tools.sort(key=lambda row: (str(row["name"]), str(row["digest"])))
    expected_tools = sorted(
        (
            {"digest": row["digest"], "name": row["logical_name"]}
            for row in sources
            if row["kind"] == "tool"
        ),
        key=lambda row: (str(row["name"]), str(row["digest"])),
    )
    if tools != expected_tools:
        raise RuntimeBundleError(
            "runtime bundle tools do not match the logical inventory"
        )
    return sources


def logical_manifest(manifest: object) -> dict[str, object]:
    """Return the path-independent logical bundle manifest."""

    selected = _require_mapping(manifest, label="runtime bundle manifest")
    inventory = logical_inventory(selected)
    objects = sorted(
        (
            {
                "digest": str(row["digest"]),
                "size": int(row["size"]),
            }
            for row in _require_list(selected.get("objects"), label="objects")
            if isinstance(row, dict)
        ),
        key=lambda row: row["digest"],
    )
    return {
        "bundle_type": "ghb_content_addressed_runtime",
        "bundle_version": 1,
        "inventory": inventory,
        "objects": objects,
    }


def runtime_bundle_identity(manifest: object) -> dict[str, str]:
    """Derive the two Suite bindings without Host path dependence."""

    inventory = logical_inventory(manifest)
    logical = logical_manifest(manifest)
    return {
        "runtime_bundle_inventory_digest": digest_value(inventory),
        "runtime_bundle_manifest_digest": digest_value(logical),
    }


def build_runtime_bundle(
    closure: dict[str, object],
    bundle_root: Path,
) -> dict[str, object]:
    """Capture every frozen runtime file into a content-addressed directory."""

    selected_root = Path(bundle_root)
    if selected_root.exists():
        raise RuntimeBundleError("runtime bundle destination already exists")
    inventory = _source_inventory(closure)
    expected_total = sum(int(row["size"]) for row in inventory)
    if expected_total > _MAX_BUNDLE_BYTES:
        raise RuntimeBundleError("runtime bundle exceeds total size limit")

    selected_root.mkdir(mode=0o700, parents=True)
    objects_root = selected_root / "objects"
    objects_root.mkdir(mode=0o700)
    seen: set[str] = set()
    try:
        for row in inventory:
            payload = _read_source(row)
            digest = str(row["digest"])
            if digest in seen:
                continue
            seen.add(digest)
            _publish_object(
                objects_root / _digest_hex(digest, label="object digest"),
                payload,
            )
        manifest = _expected_manifest(closure, inventory)
        (selected_root / "manifest.json").write_bytes(canonical_bytes(manifest))
        return manifest
    except BaseException:
        raise


def _read_bundle_object(path: Path, *, expected_size: int) -> bytes:
    flags = os.O_RDONLY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise RuntimeBundleError(f"runtime bundle object unavailable: {path}") from error
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise RuntimeBundleError("runtime bundle object is not a safe regular file")
        if metadata.st_size != expected_size:
            raise RuntimeBundleError("runtime bundle object digest/size mismatch")
        payload = bytearray()
        while len(payload) < expected_size:
            chunk = os.read(
                descriptor,
                min(_CHUNK_SIZE, expected_size - len(payload)),
            )
            if not chunk:
                raise RuntimeBundleError("runtime bundle object is truncated")
            payload.extend(chunk)
        if os.read(descriptor, 1):
            raise RuntimeBundleError("runtime bundle object has trailing bytes")
        return bytes(payload)
    finally:
        os.close(descriptor)


def verify_runtime_bundle(
    closure: dict[str, object],
    bundle_root: Path,
) -> dict[str, object]:
    """Rebuild the expected manifest and verify every content object."""

    selected_root = Path(bundle_root)
    try:
        manifest = load_object(
            selected_root / "manifest.json",
            label="runtime bundle manifest",
        )
    except CanonicalContractError as error:
        raise RuntimeBundleError("runtime bundle manifest is invalid") from error
    expected = _expected_manifest(closure, _source_inventory(closure))
    if canonical_bytes(manifest) != canonical_bytes(expected):
        raise RuntimeBundleError("runtime bundle manifest does not match closure")

    objects_root = selected_root / "objects"
    try:
        present = {
            child.name
            for child in objects_root.iterdir()
            if child.name not in {".", ".."}
        }
    except OSError as error:
        raise RuntimeBundleError("runtime bundle object directory is unavailable") from error
    expected_names = {
        _digest_hex(str(row["digest"]), label="object digest")
        for row in expected["objects"]
    }
    if present != expected_names:
        raise RuntimeBundleError("runtime bundle object set mismatch")

    for row in expected["objects"]:
        digest = str(row["digest"])
        expected_size = int(row["size"])
        payload = _read_bundle_object(
            objects_root / _digest_hex(digest, label="object digest"),
            expected_size=expected_size,
        )
        actual = _DIGEST_PREFIX + hashlib.sha256(payload).hexdigest()
        if actual != digest:
            raise RuntimeBundleError("runtime bundle object digest mismatch")
    return manifest


def _projection_relative_path(row: dict[str, object]) -> PurePosixPath:
    kind = str(row["kind"])
    logical_name = str(row["logical_name"])
    if kind == "stdlib":
        return PurePosixPath("stdlib") / _safe_relative(
            logical_name,
            label="stdlib logical name",
        )
    safe_basename = PurePosixPath(logical_name).name
    if (
        not safe_basename
        or safe_basename in {".", ".."}
        or "\x00" in safe_basename
    ):
        raise RuntimeBundleError("runtime logical name is unsafe")
    discriminator = hashlib.sha256(
        f"{kind}\0{logical_name}".encode("utf-8")
    ).hexdigest()[:16]
    return PurePosixPath(kind) / f"{discriminator}-{safe_basename}"


def _publish_projection_file(
    destination: Path,
    payload: bytes,
    *,
    executable: bool,
) -> None:
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(destination, flags, 0o500 if executable else 0o400)
    except OSError as error:
        raise RuntimeBundleError(
            f"runtime projection destination cannot be created: {destination}"
        ) from error
    try:
        view = memoryview(payload)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise RuntimeBundleError(
                    f"runtime projection write failed: {destination}"
                )
            view = view[written:]
        os.fsync(descriptor)
        os.fchmod(descriptor, 0o555 if executable else 0o444)
        metadata = os.fstat(descriptor)
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or metadata.st_mode & 0o222
        ):
            raise RuntimeBundleError("runtime projection file is unsafe")
    finally:
        os.close(descriptor)


def _rewrite_projection_closure(
    closure: dict[str, object],
    *,
    projected_by_source: dict[str, str],
    projected_stdlib_root: str,
    projected_bwrap: str,
) -> dict[str, object]:
    selected = json.loads(json.dumps(closure))
    tools = _require_list(selected.get("tools"), label="tools")
    for index, raw_tool in enumerate(tools):
        tool = _require_mapping(raw_tool, label=f"tools[{index}]")
        source = _require_string(
            tool.get("source"),
            label=f"tools[{index}].source",
        )
        try:
            tool["source"] = projected_by_source[source]
        except KeyError as error:
            raise RuntimeBundleError(
                "runtime tool lacks a projected source"
            ) from error

    runtime = _require_mapping(selected.get("runtime"), label="runtime")
    for key in ("python", "elf_loader"):
        row = _require_mapping(runtime.get(key), label=f"runtime.{key}")
        source = _require_string(
            row.get("source"),
            label=f"runtime.{key}.source",
        )
        try:
            row["source"] = projected_by_source[source]
        except KeyError as error:
            raise RuntimeBundleError(
                f"runtime.{key} lacks a projected source"
            ) from error
    for index, raw_library in enumerate(
        _require_list(runtime.get("libraries"), label="runtime.libraries")
    ):
        library = _require_mapping(
            raw_library,
            label=f"runtime.libraries[{index}]",
        )
        source = _require_string(
            library.get("source"),
            label=f"runtime.libraries[{index}].source",
        )
        try:
            library["source"] = projected_by_source[source]
        except KeyError as error:
            raise RuntimeBundleError(
                "runtime library lacks a projected source"
            ) from error
    stdlib = _require_mapping(runtime.get("stdlib"), label="runtime.stdlib")
    original_stdlib_root = _require_string(
        stdlib.get("source"),
        label="runtime.stdlib.source",
    )
    stdlib["source"] = projected_stdlib_root

    mounts = _require_list(selected.get("mounts"), label="mounts")
    for index, raw_mount in enumerate(mounts):
        mount = _require_mapping(raw_mount, label=f"mounts[{index}]")
        source = mount.get("source")
        if source is None:
            continue
        if source == original_stdlib_root:
            mount["source"] = projected_stdlib_root
            continue
        if not isinstance(source, str) or source not in projected_by_source:
            raise RuntimeBundleError("runtime mount lacks a projected source")
        mount["source"] = projected_by_source[source]

    argv = _require_list(selected.get("bwrap_argv"), label="bwrap_argv")
    if not argv:
        raise RuntimeBundleError("Bubblewrap argv is empty")
    argv[0] = projected_bwrap
    index = 0
    while index < len(argv):
        if argv[index] == "--ro-bind":
            if index + 2 >= len(argv):
                raise RuntimeBundleError("Bubblewrap argv is truncated")
            source = argv[index + 1]
            if source == original_stdlib_root:
                argv[index + 1] = projected_stdlib_root
            elif isinstance(source, str) and source in projected_by_source:
                argv[index + 1] = projected_by_source[source]
            else:
                raise RuntimeBundleError(
                    "Bubblewrap argv has an unprojected runtime source"
                )
            index += 3
        else:
            index += 1
    return selected


def build_campaign_runtime_projection(
    *,
    closure: dict[str, object],
    bundle_root: Path,
    projection_root: Path,
    expected_manifest_digest: str,
    expected_inventory_digest: str,
) -> RuntimeProjection:
    """Build the campaign-owned replay projection without Host discovery."""

    root = Path(projection_root)
    if root.exists():
        raise RuntimeBundleError("runtime projection destination already exists")
    manifest = verify_runtime_bundle(closure, bundle_root)
    identity = runtime_bundle_identity(manifest)
    if identity != {
        "runtime_bundle_manifest_digest": expected_manifest_digest,
        "runtime_bundle_inventory_digest": expected_inventory_digest,
    }:
        raise RuntimeBundleError("runtime bundle does not match Suite binding")

    root.mkdir(mode=0o700, parents=True)
    projected_by_source: dict[str, str] = {}
    materialized: list[Path] = []
    stdlib_root = root / "stdlib"
    try:
        sources = _require_list(manifest.get("sources"), label="sources")
        for index, raw_row in enumerate(sources):
            row = _require_mapping(raw_row, label=f"sources[{index}]")
            relative = _projection_relative_path(row)
            destination = root / relative.as_posix()
            digest = _require_string(
                row.get("digest"),
                label=f"sources[{index}].digest",
            )
            payload = _read_bundle_object(
                Path(bundle_root)
                / "objects"
                / _digest_hex(digest, label="source digest"),
                expected_size=_require_integer(
                    row.get("size"),
                    label=f"sources[{index}].size",
                ),
            )
            if _DIGEST_PREFIX + hashlib.sha256(payload).hexdigest() != digest:
                raise RuntimeBundleError(
                    "runtime projection object digest mismatch"
                )
            _publish_projection_file(
                destination,
                payload,
                executable=bool(int(row.get("mode", 0)) & 0o111),
            )
            projected_by_source[
                _require_string(
                    row.get("source"),
                    label=f"sources[{index}].source",
                )
            ] = str(destination)
            materialized.append(destination)

        bwrap_source = next(
            (
                str(row["source"])
                for row in sources
                if isinstance(row, dict)
                and row.get("kind") == "tool"
                and row.get("logical_name") == "bubblewrap"
            ),
            None,
        )
        systemd_source = next(
            (
                str(row["source"])
                for row in sources
                if isinstance(row, dict)
                and row.get("kind") == "tool"
                and row.get("logical_name") == "systemd-run"
            ),
            None,
        )
        python_source = next(
            (
                str(row["source"])
                for row in sources
                if isinstance(row, dict)
                and row.get("kind") == "runtime"
                and row.get("logical_name") == "python"
            ),
            None,
        )
        if None in {bwrap_source, systemd_source, python_source}:
            raise RuntimeBundleError(
                "runtime projection executable inventory is incomplete"
            )
        assert bwrap_source is not None
        assert systemd_source is not None
        assert python_source is not None
        projected_closure = _rewrite_projection_closure(
            closure,
            projected_by_source=projected_by_source,
            projected_stdlib_root=str(stdlib_root),
            projected_bwrap=projected_by_source[bwrap_source],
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
            closure=projected_closure,
            bwrap_path=Path(projected_by_source[bwrap_source]),
            systemd_run_path=Path(projected_by_source[systemd_source]),
            python_path=Path(projected_by_source[python_source]),
            manifest_digest=identity["runtime_bundle_manifest_digest"],
            inventory_digest=identity["runtime_bundle_inventory_digest"],
            materialized_paths=tuple(sorted(materialized)),
        )
    except BaseException:
        try:
            root.chmod(0o700)
            for directory, directories, files in os.walk(root):
                Path(directory).chmod(0o700)
                for name in directories:
                    (Path(directory) / name).chmod(0o700)
                for name in files:
                    (Path(directory) / name).chmod(0o600)
            shutil.rmtree(root)
        except OSError:
            pass
        raise
