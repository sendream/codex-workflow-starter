"""Frozen, fail-closed Bubblewrap runtime closure for Phase 1A v2."""

from __future__ import annotations

import os
import posixpath
import re
import stat
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path, PurePosixPath
from typing import Iterator, Mapping, Sequence

from shared.canonical import (
    CanonicalContractError,
    canonical_bytes,
    digest_file,
    digest_value,
    load_object,
    write_once_json,
)


_BWRAP_PATH = Path("/usr/bin/bwrap")
_SYSTEMD_RUN_PATH = Path("/usr/bin/systemd-run")
_PYTHON_PATH = Path("/usr/bin/python3.12")
_LDD_PATH = Path("/usr/bin/ldd")
_STDLIB_PATH = Path("/usr/lib/python3.12")

_ENVIRONMENT = {
    "HOME": "/nonexistent",
    "LANG": "C",
    "LC_ALL": "C",
    "PATH": "/usr/bin",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONHASHSEED": "0",
    "PYTHONNOUSERSITE": "1",
}
_VISIBLE_EXECUTABLES = ["/usr/bin/python3.12"]
_WORKSPACE_BYTES = 16_777_216
_WORKSPACE_FILES = 2048
_WORKSPACE_SINGLE_FILE_BYTES = 4_194_304
_TMP_BYTES = 67_108_864

_MANDATORY_BWRAP_FLAGS = (
    "--unshare-all",
    "--unshare-user",
    "--unshare-net",
    "--unshare-pid",
    "--unshare-ipc",
    "--unshare-uts",
    "--unshare-cgroup",
    "--disable-userns",
    "--assert-userns-disabled",
    "--die-with-parent",
    "--new-session",
    "--clearenv",
    "--remount-ro",
)
_WRITABLE_NAMESPACE_MOUNTS = ("/dev", "/tmp", "/workspace")
_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_LDD_LINK_PATTERN = re.compile(
    r"^\s*(?P<name>\S+)\s+=>\s+(?P<path>/\S+)\s+\(0x[0-9a-fA-F]+\)\s*$"
)
_LDD_LOADER_PATTERN = re.compile(
    r"^\s*(?P<path>/\S+)\s+\(0x[0-9a-fA-F]+\)\s*$"
)
_LDD_VDSO_PATTERN = re.compile(
    r"^\s*linux-vdso\.so\.1\s+\(0x[0-9a-fA-F]+\)\s*$"
)
_TOP_LEVEL_FIELDS = frozenset(
    {
        "bwrap_argv",
        "contract_type",
        "contract_version",
        "environment",
        "fd_policy",
        "mounts",
        "output_limits",
        "rlimits",
        "runtime",
        "systemd_scope",
        "tmp_bytes",
        "tools",
        "visible_executables",
        "workspace_bytes",
        "workspace_files",
        "workspace_single_file_bytes",
    }
)
_MOUNT_FIELDS = frozenset(
    {"destination", "digest", "mount_type", "readonly", "source"}
)
_RUNTIME_PROBE_MARKER = "ghb-runtime-closure-probe-v2"
_RUNTIME_PROBE_CODE = (
    "import hashlib,json,socket,unittest;"
    f"print({_RUNTIME_PROBE_MARKER!r})"
)


class RuntimeClosureError(ValueError):
    """A Host runtime or frozen closure violates the v2 sandbox contract."""

    def __init__(self, message: str, *, code: str):
        super().__init__(message)
        self.code = code

    def as_report(self) -> dict[str, object]:
        return {
            "valid": False,
            "reason_code": self.code,
            "error": str(self),
        }


_ACTIVE_RUNTIME_PROJECTION: ContextVar[object | None] = ContextVar(
    "ghb_active_runtime_projection",
    default=None,
)


def _fail(code: str, message: str) -> RuntimeClosureError:
    return RuntimeClosureError(message, code=code)


def _regular_source(
    path: Path,
    *,
    label: str,
    executable: bool,
) -> dict[str, object]:
    selected = Path(path)
    if not selected.is_absolute():
        raise _fail(
            "unsafe_runtime_source",
            f"{label} source must be an absolute path",
        )
    try:
        metadata = os.stat(selected, follow_symlinks=False)
    except OSError as error:
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} source is unavailable: {selected}",
        ) from error
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
        raise _fail(
            "unsafe_runtime_source",
            f"{label} source must be a single-link non-symlink regular file",
        )
    if not os.access(selected, os.R_OK):
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} source is not readable",
        )
    if executable and not os.access(selected, os.X_OK):
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} source is not executable",
        )
    if os.access(selected, os.W_OK):
        raise _fail(
            "runtime_source_writable",
            f"{label} source is writable by the calibration user",
        )
    try:
        file_digest = digest_file(selected)
    except CanonicalContractError as error:
        raise _fail(
            "unsafe_runtime_source",
            f"{label} source changed or is not a safe regular file",
        ) from error
    return {
        "digest": file_digest,
        "gid": metadata.st_gid,
        "mode": stat.S_IMODE(metadata.st_mode),
        "size": metadata.st_size,
        "source": str(selected),
        "uid": metadata.st_uid,
    }


def _resolved_regular_source(
    path: Path,
    *,
    label: str,
    executable: bool,
) -> dict[str, object]:
    try:
        resolved = Path(path).resolve(strict=True)
    except OSError as error:
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} source cannot be resolved",
        ) from error
    return _regular_source(resolved, label=label, executable=executable)


def _run_tool(argv: Sequence[str], *, label: str) -> subprocess.CompletedProcess[str]:
    try:
        completed = subprocess.run(
            list(argv),
            check=False,
            capture_output=True,
            text=True,
            env=_ENVIRONMENT,
            timeout=5,
            close_fds=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} probe could not run",
        ) from error
    if completed.returncode != 0:
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} probe exited {completed.returncode}",
        )
    return completed


def _first_output_line(
    completed: subprocess.CompletedProcess[str],
    *,
    label: str,
) -> str:
    lines = [
        line.strip()
        for line in (completed.stdout + "\n" + completed.stderr).splitlines()
        if line.strip()
    ]
    if not lines:
        raise _fail(
            "runtime_capability_unavailable",
            f"{label} probe returned no version",
        )
    return lines[0]


def _tool_record(
    name: str,
    path: Path,
    *,
    version_argv: Sequence[str],
) -> dict[str, object]:
    source = _regular_source(path, label=name, executable=True)
    version = _first_output_line(
        _run_tool(version_argv, label=name),
        label=name,
    )
    return {
        "digest": source["digest"],
        "executable": True,
        "gid": source["gid"],
        "mode": source["mode"],
        "name": name,
        "readonly": True,
        "size": source["size"],
        "source": source["source"],
        "source_type": "regular_file",
        "uid": source["uid"],
        "version": version,
    }


def _check_bwrap_capabilities(path: Path) -> None:
    help_text = _run_tool([str(path), "--help"], label="bubblewrap").stdout
    required = {*_MANDATORY_BWRAP_FLAGS, "--cap-drop", "--size", "--tmpfs"}
    missing = sorted(flag for flag in required if flag not in help_text)
    if missing:
        raise _fail(
            "runtime_capability_unavailable",
            "bubblewrap lacks required flags: " + ",".join(missing),
        )


def _parse_ldd_output(
    output: str,
) -> tuple[tuple[str, Path], list[tuple[str, Path]]]:
    loader: tuple[str, Path] | None = None
    libraries: list[tuple[str, Path]] = []
    for raw_line in output.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            continue
        if _LDD_VDSO_PATTERN.fullmatch(line):
            continue
        linked = _LDD_LINK_PATTERN.fullmatch(line)
        if linked is not None:
            libraries.append(
                (linked.group("name"), Path(linked.group("path")))
            )
            continue
        direct = _LDD_LOADER_PATTERN.fullmatch(line)
        if direct is not None:
            if loader is not None:
                raise _fail(
                    "unknown_ldd_line",
                    "ldd returned more than one ELF loader",
                )
            logical_path = Path(direct.group("path"))
            loader = (logical_path.name, logical_path)
            continue
        if "=> not found" in line:
            raise _fail(
                "runtime_capability_unavailable",
                "ldd reported a missing direct library",
            )
        raise _fail(
            "unknown_ldd_line",
            f"ldd returned an unknown line: {line.strip()}",
        )
    if loader is None or not libraries:
        raise _fail(
            "runtime_capability_unavailable",
            "ldd did not return an ELF loader and direct libraries",
        )
    destinations = [str(path) for _, path in libraries]
    if len(destinations) != len(set(destinations)):
        raise _fail("unknown_ldd_line", "ldd returned duplicate libraries")
    libraries.sort(key=lambda item: (str(item[1]), item[0]))
    return loader, libraries


def _runtime_file(
    *,
    name: str,
    source_path: Path,
    destination: str,
    executable: bool,
    resolve_source: bool,
) -> dict[str, object]:
    if resolve_source:
        source = _resolved_regular_source(
            source_path,
            label=name,
            executable=executable,
        )
    else:
        source = _regular_source(
            source_path,
            label=name,
            executable=executable,
        )
    return {
        "destination": destination,
        "digest": source["digest"],
        "gid": source["gid"],
        "mode": source["mode"],
        "mount_type": "file",
        "name": name,
        "readonly": True,
        "size": source["size"],
        "source": source["source"],
        "uid": source["uid"],
    }


def _path_contains_package_site(path: str) -> bool:
    return any(
        component in {"site-packages", "dist-packages"}
        for component in PurePosixPath(path).parts
    )


def validate_runtime_mount_boundary(
    source: str | None,
    destination: str,
) -> None:
    """Reject state/package exposure without binding to a host path."""

    if isinstance(source, str) and (
        ".agent-state" in source or _path_contains_package_site(source)
    ):
        raise _fail(
            "forbidden_mount",
            "mount source exposes forbidden state or package sites",
        )
    if ".agent-state" in destination or _path_contains_package_site(
        destination
    ):
        raise _fail(
            "forbidden_mount",
            "mount destination exposes forbidden state or package sites",
        )


def _stdlib_namespace_target(relative: str, target: str) -> str:
    destination = PurePosixPath("/usr/lib/python3.12") / relative
    if target.startswith("/"):
        combined = target
    else:
        combined = str(destination.parent / target)
    normalized = posixpath.normpath("/" + combined.lstrip("/"))
    if not normalized.startswith("/"):
        raise _fail(
            "unsafe_stdlib_symlink_target",
            "stdlib symlink target is not absolute after namespace resolution",
        )
    return normalized


def _within_namespace_mount(path: str, mount: str) -> bool:
    return path == mount or path.startswith(mount + "/")


def _stdlib_tree(path: Path) -> dict[str, object]:
    root = Path(path)
    if not root.is_absolute():
        raise _fail(
            "unsafe_runtime_source",
            "stdlib source must be an absolute path",
        )
    try:
        root_metadata = os.stat(root, follow_symlinks=False)
    except OSError as error:
        raise _fail(
            "runtime_capability_unavailable",
            "stdlib source is unavailable",
        ) from error
    if not stat.S_ISDIR(root_metadata.st_mode):
        raise _fail(
            "unsafe_runtime_source",
            "stdlib source must be a non-symlink directory",
        )
    if os.access(root, os.W_OK):
        raise _fail(
            "runtime_source_writable",
            "stdlib source is writable by the calibration user",
        )
    root_metadata_record = {
        "gid": root_metadata.st_gid,
        "mode": stat.S_IMODE(root_metadata.st_mode),
        "nlink": root_metadata.st_nlink,
        "uid": root_metadata.st_uid,
    }

    directories: list[dict[str, object]] = []
    files: list[dict[str, object]] = []
    symlinks: list[dict[str, object]] = []

    def visit(directory: Path) -> None:
        try:
            with os.scandir(directory) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name)
        except OSError as error:
            raise _fail(
                "runtime_capability_unavailable",
                "stdlib tree cannot be enumerated",
            ) from error
        for entry in entries:
            entry_path = Path(entry.path)
            relative = entry_path.relative_to(root).as_posix()
            if _path_contains_package_site(relative):
                raise _fail(
                    "package_site_directory_present",
                    "stdlib tree contains a package site directory",
                )
            try:
                metadata = entry.stat(follow_symlinks=False)
            except OSError as error:
                raise _fail(
                    "runtime_capability_unavailable",
                    "stdlib entry changed during discovery",
                ) from error
            if stat.S_ISDIR(metadata.st_mode):
                if os.access(entry_path, os.W_OK):
                    raise _fail(
                        "runtime_source_writable",
                        f"stdlib directory is writable: {relative}",
                    )
                directories.append(
                    {
                        "gid": metadata.st_gid,
                        "mode": stat.S_IMODE(metadata.st_mode),
                        "path": relative,
                        "uid": metadata.st_uid,
                    }
                )
                visit(entry_path)
                continue
            if stat.S_ISREG(metadata.st_mode):
                if metadata.st_nlink != 1:
                    raise _fail(
                        "unsafe_runtime_source",
                        f"stdlib file has multiple links: {relative}",
                    )
                if os.access(entry_path, os.W_OK):
                    raise _fail(
                        "runtime_source_writable",
                        f"stdlib file is writable: {relative}",
                    )
                try:
                    file_digest = digest_file(entry_path)
                except CanonicalContractError as error:
                    raise _fail(
                        "unsafe_runtime_source",
                        f"stdlib file changed or is unsafe: {relative}",
                    ) from error
                files.append(
                    {
                        "digest": file_digest,
                        "gid": metadata.st_gid,
                        "mode": stat.S_IMODE(metadata.st_mode),
                        "path": relative,
                        "size": metadata.st_size,
                        "uid": metadata.st_uid,
                    }
                )
                continue
            if stat.S_ISLNK(metadata.st_mode):
                if metadata.st_nlink != 1:
                    raise _fail(
                        "unsafe_runtime_source",
                        f"stdlib symlink has multiple links: {relative}",
                    )
                try:
                    target = os.readlink(entry_path)
                    resolved = entry_path.resolve(strict=True)
                    resolved_metadata = os.stat(
                        resolved,
                        follow_symlinks=False,
                    )
                except OSError as error:
                    raise _fail(
                        "unsafe_runtime_source",
                        f"stdlib symlink is unresolved: {relative}",
                    ) from error
                if not stat.S_ISREG(resolved_metadata.st_mode):
                    raise _fail(
                        "unsafe_runtime_source",
                        f"stdlib symlink target is not regular: {relative}",
                    )
                try:
                    resolved.relative_to(root)
                except ValueError:
                    resolution = "external_unmounted"
                else:
                    resolution = "internal_regular"
                namespace_target = _stdlib_namespace_target(relative, target)
                if any(
                    _within_namespace_mount(namespace_target, mount)
                    for mount in _WRITABLE_NAMESPACE_MOUNTS
                ):
                    raise _fail(
                        "unsafe_stdlib_symlink_target",
                        "stdlib symlink resolves into a writable namespace mount",
                    )
                symlinks.append(
                    {
                        "gid": metadata.st_gid,
                        "mode": stat.S_IMODE(metadata.st_mode),
                        "nlink": metadata.st_nlink,
                        "namespace_target": namespace_target,
                        "path": relative,
                        "resolution": resolution,
                        "resolved_target": str(resolved),
                        "target": target,
                        "uid": metadata.st_uid,
                    }
                )
                continue
            raise _fail(
                "unsafe_runtime_source",
                f"stdlib contains a non-regular entry: {relative}",
            )

    visit(root)
    directories.sort(key=lambda item: str(item["path"]))
    files.sort(key=lambda item: str(item["path"]))
    symlinks.sort(key=lambda item: str(item["path"]))
    tree_entries = {
        "directories": directories,
        "files": files,
        "root_metadata": root_metadata_record,
        "symlinks": symlinks,
    }
    return {
        "destination": "/usr/lib/python3.12",
        "directories": directories,
        "directory_count": len(directories),
        "file_count": len(files),
        "files": files,
        "mount_type": "tree",
        "readonly": True,
        "regular_file_tree_digest": digest_value(files),
        "root_metadata": root_metadata_record,
        "source": str(root),
        "symlink_count": len(symlinks),
        "symlinks": symlinks,
        "tree_digest": digest_value(tree_entries),
    }


def _mount_from_runtime(value: Mapping[str, object]) -> dict[str, object]:
    digest = (
        value["tree_digest"]
        if value["mount_type"] == "tree"
        else value["digest"]
    )
    return {
        "destination": value["destination"],
        "digest": digest,
        "mount_type": value["mount_type"],
        "readonly": True,
        "source": value["source"],
    }


def _empty_mount(destination: str, mount_type: str) -> dict[str, object]:
    return {
        "destination": destination,
        "digest": None,
        "mount_type": mount_type,
        "readonly": False,
        "source": None,
    }


def _mount_parent_directories(
    runtime_mounts: Sequence[Mapping[str, object]],
) -> list[str]:
    directories = {
        "/dev",
        "/lib",
        "/lib64",
        "/runner-public",
        "/tmp",
        "/usr",
        "/usr/bin",
        "/usr/lib",
        "/workspace",
    }
    for mount in runtime_mounts:
        destination = PurePosixPath(str(mount["destination"]))
        for parent in destination.parents:
            text = str(parent)
            if text != "/":
                directories.add(text)
    return sorted(
        directories,
        key=lambda item: (len(PurePosixPath(item).parts), item),
    )


def _bwrap_argv(
    *,
    bwrap_path: str,
    runtime_mounts: Sequence[Mapping[str, object]],
) -> list[str]:
    argv = [
        bwrap_path,
        "--unshare-all",
        "--unshare-user",
        "--unshare-net",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup",
        "--disable-userns",
        "--assert-userns-disabled",
        "--cap-drop",
        "ALL",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
    ]
    for name, value in sorted(_ENVIRONMENT.items()):
        argv.extend(["--setenv", name, value])
    for directory in _mount_parent_directories(runtime_mounts):
        argv.extend(["--dir", directory])
    for mount in runtime_mounts:
        argv.extend(
            [
                "--ro-bind",
                str(mount["source"]),
                str(mount["destination"]),
            ]
        )
    argv.extend(
        [
            "--size",
            str(_TMP_BYTES),
            "--tmpfs",
            "/tmp",
            "--size",
            str(_WORKSPACE_BYTES),
            "--tmpfs",
            "/workspace",
            "--dev",
            "/dev",
            "--chdir",
            "/workspace",
            "--remount-ro",
            "/",
            "--",
            "/usr/bin/python3.12",
        ]
    )
    return argv


def _probe_bwrap_runtime(argv: Sequence[str]) -> None:
    completed = _run_tool(
        [
            *argv,
            "-I",
            "-S",
            "-c",
            _RUNTIME_PROBE_CODE,
        ],
        label="bubblewrap runtime",
    )
    if completed.stderr or completed.stdout != _RUNTIME_PROBE_MARKER + "\n":
        raise _fail(
            "runtime_capability_unavailable",
            "Bubblewrap exact runtime probe returned unexpected output",
        )


def discover_runtime_closure(
    *,
    bwrap_path: Path = _BWRAP_PATH,
    systemd_run_path: Path = _SYSTEMD_RUN_PATH,
    python_path: Path = _PYTHON_PATH,
    ldd_path: Path = _LDD_PATH,
    stdlib_path: Path = _STDLIB_PATH,
) -> dict[str, object]:
    """Discover the exact Host runtime needed by the v2 Python sandbox."""

    selected_bwrap = Path(bwrap_path)
    selected_systemd = Path(systemd_run_path)
    selected_python = Path(python_path)
    selected_ldd = Path(ldd_path)
    selected_stdlib = Path(stdlib_path)

    bwrap = _tool_record(
        "bubblewrap",
        selected_bwrap,
        version_argv=[str(selected_bwrap), "--version"],
    )
    _check_bwrap_capabilities(selected_bwrap)
    ldd = _tool_record(
        "ldd",
        selected_ldd,
        version_argv=[str(selected_ldd), "--version"],
    )
    systemd = _tool_record(
        "systemd-run",
        selected_systemd,
        version_argv=[str(selected_systemd), "--version"],
    )

    python = _runtime_file(
        name="python3.12",
        source_path=selected_python,
        destination="/usr/bin/python3.12",
        executable=True,
        resolve_source=False,
    )
    python["version"] = _first_output_line(
        _run_tool([str(selected_python), "--version"], label="python3.12"),
        label="python3.12",
    )

    ldd_probe = _run_tool(
        [str(selected_ldd), str(selected_python)],
        label="ldd",
    )
    if ldd_probe.stderr.strip():
        raise _fail(
            "unknown_ldd_line",
            "ldd returned unexpected stderr output",
        )
    ldd_output = ldd_probe.stdout
    loader_spec, library_specs = _parse_ldd_output(ldd_output)
    loader = _runtime_file(
        name=loader_spec[0],
        source_path=loader_spec[1],
        destination=str(loader_spec[1]),
        executable=True,
        resolve_source=True,
    )
    libraries = [
        _runtime_file(
            name=name,
            source_path=path,
            destination=str(path),
            executable=False,
            resolve_source=True,
        )
        for name, path in library_specs
    ]
    stdlib = _stdlib_tree(selected_stdlib)

    runtime_mounts = [
        _mount_from_runtime(python),
        _mount_from_runtime(loader),
        *(_mount_from_runtime(library) for library in libraries),
        _mount_from_runtime(stdlib),
    ]
    mounts = [
        *runtime_mounts,
        _empty_mount("/tmp", "tmpfs"),
        _empty_mount("/workspace", "tmpfs"),
        _empty_mount("/dev", "dev"),
    ]
    bwrap_argv = _bwrap_argv(
        bwrap_path=str(selected_bwrap),
        runtime_mounts=runtime_mounts,
    )
    _probe_bwrap_runtime(bwrap_argv)
    return {
        "bwrap_argv": bwrap_argv,
        "contract_type": "ghb_sandbox_runtime_closure",
        "contract_version": 2,
        "environment": dict(_ENVIRONMENT),
        "fd_policy": {
            "candidate_inherited": [
                {"fd": 0, "purpose": "stdin"},
                {"fd": 1, "purpose": "stdout"},
                {"fd": 2, "purpose": "stderr"},
                {
                    "fd": "task_rpc",
                    "maximum": 1,
                    "purpose": "task_rpc_or_broker",
                },
            ],
            "close_fds": True,
            "setup": {
                "consumed_before_candidate": True,
                "purpose": "workspace_or_runner_public_file",
            },
        },
        "mounts": mounts,
        "output_limits": {
            "stderr_bytes": 1_048_576,
            "stdout_bytes": 1_048_576,
            "wall_seconds": 10,
        },
        "rlimits": {
            "RLIMIT_AS": [536_870_912, 536_870_912],
            "RLIMIT_CORE": [0, 0],
            "RLIMIT_CPU": [5, 5],
            "RLIMIT_FSIZE": [16_777_216, 16_777_216],
            "RLIMIT_NOFILE": [64, 64],
            "RLIMIT_NPROC": [32, 32],
        },
        "runtime": {
            "elf_loader": loader,
            "libraries": libraries,
            "python": python,
            "stdlib": stdlib,
        },
        "systemd_scope": {
            "argv": [
                str(selected_systemd),
                "--user",
                "--scope",
                "--quiet",
                "-p",
                "MemoryMax=536870912",
                "-p",
                "TasksMax=32",
                "--",
            ],
            "properties": {
                "MemoryMax": 536_870_912,
                "TasksMax": 32,
            },
        },
        "tmp_bytes": _TMP_BYTES,
        "tools": [bwrap, ldd, systemd],
        "visible_executables": list(_VISIBLE_EXECUTABLES),
        "workspace_bytes": _WORKSPACE_BYTES,
        "workspace_files": _WORKSPACE_FILES,
        "workspace_single_file_bytes": _WORKSPACE_SINGLE_FILE_BYTES,
    }


def _require_exact_keys(
    value: Mapping[object, object],
    expected: frozenset[str],
    *,
    label: str,
) -> None:
    supplied = set(value)
    if any(not isinstance(key, str) for key in supplied):
        raise _fail("invalid_runtime_closure", f"{label} keys must be strings")
    if supplied != expected:
        raise _fail(
            "invalid_runtime_closure",
            f"{label} must have exact keys",
        )


def _same_json(left: object, right: object) -> bool:
    try:
        return canonical_bytes(left) == canonical_bytes(right)
    except CanonicalContractError:
        return False


def _semantic_validate(value: Mapping[str, object]) -> None:
    if not isinstance(value, Mapping):
        raise _fail(
            "invalid_runtime_closure",
            "runtime closure must be an object",
        )
    _require_exact_keys(value, _TOP_LEVEL_FIELDS, label="runtime closure")
    if (
        value["contract_type"] != "ghb_sandbox_runtime_closure"
        or type(value["contract_version"]) is not int
        or value["contract_version"] != 2
    ):
        raise _fail(
            "invalid_runtime_closure",
            "runtime closure identity is invalid",
        )
    if not _same_json(value["environment"], _ENVIRONMENT):
        raise _fail("environment_drift", "environment allowlist drift")
    if not _same_json(value["visible_executables"], _VISIBLE_EXECUTABLES):
        raise _fail(
            "visible_executable_drift",
            "visible executable inventory drift",
        )
    expected_resources = {
        "tmp_bytes": _TMP_BYTES,
        "workspace_bytes": _WORKSPACE_BYTES,
        "workspace_files": _WORKSPACE_FILES,
        "workspace_single_file_bytes": _WORKSPACE_SINGLE_FILE_BYTES,
    }
    if any(
        type(value[name]) is not int or value[name] != expected
        for name, expected in expected_resources.items()
    ):
        raise _fail("resource_limit_drift", "tmpfs or Workspace limit drift")
    expected_fd_policy = {
        "candidate_inherited": [
            {"fd": 0, "purpose": "stdin"},
            {"fd": 1, "purpose": "stdout"},
            {"fd": 2, "purpose": "stderr"},
            {
                "fd": "task_rpc",
                "maximum": 1,
                "purpose": "task_rpc_or_broker",
            },
        ],
        "close_fds": True,
        "setup": {
            "consumed_before_candidate": True,
            "purpose": "workspace_or_runner_public_file",
        },
    }
    if not _same_json(value["fd_policy"], expected_fd_policy):
        raise _fail("fd_policy_drift", "FD allowlist drift")

    mounts = value["mounts"]
    if not isinstance(mounts, list):
        raise _fail("invalid_runtime_closure", "mounts must be a list")
    runtime_pairs: list[tuple[str, str]] = []
    tree_pairs: list[tuple[str, str]] = []
    for item in mounts:
        if not isinstance(item, Mapping):
            raise _fail("invalid_runtime_closure", "mount must be an object")
        _require_exact_keys(item, _MOUNT_FIELDS, label="mount")
        source = item["source"]
        destination = item["destination"]
        mount_type = item["mount_type"]
        readonly = item["readonly"]
        mount_digest = item["digest"]
        if source is not None and not isinstance(source, str):
            raise _fail(
                "invalid_runtime_closure",
                "mount source must be an absolute path or null",
            )
        if (
            not isinstance(destination, str)
            or not destination.startswith("/")
        ):
            raise _fail(
                "invalid_runtime_closure",
                "mount destination must be absolute",
            )
        if not isinstance(mount_type, str):
            raise _fail(
                "invalid_runtime_closure",
                "mount type must be a string",
            )
        if type(readonly) is not bool:
            raise _fail(
                "invalid_runtime_closure",
                "mount readonly must be a boolean",
            )
        if mount_digest is not None and not isinstance(mount_digest, str):
            raise _fail(
                "invalid_runtime_closure",
                "mount digest must be a string or null",
            )
        if source in {"/usr", "/lib"} or destination in {"/usr", "/lib"}:
            if mount_type in {"file", "tree"}:
                raise _fail(
                    "forbidden_root_mount",
                    "the /usr and /lib roots cannot be mounted",
                )
        if (
            mount_type == "tree"
            and (
                source in {"/usr/bin", "/bin", "/usr/sbin", "/sbin"}
                or destination in {"/usr/bin", "/bin", "/usr/sbin", "/sbin"}
            )
        ):
            raise _fail(
                "unenumerated_executable_tree",
                "an executable tree cannot be mounted",
            )
        validate_runtime_mount_boundary(source, destination)
        if mount_type in {"file", "tree"}:
            if (
                not isinstance(source, str)
                or not source.startswith("/")
                or item["readonly"] is not True
                or not isinstance(item["digest"], str)
                or _DIGEST_PATTERN.fullmatch(item["digest"]) is None
            ):
                raise _fail(
                    "invalid_runtime_closure",
                    "runtime mount must be readonly and digest-bound",
                )
            try:
                metadata = os.stat(source, follow_symlinks=False)
            except OSError as error:
                raise _fail(
                    "runtime_capability_unavailable",
                    "runtime mount source is unavailable",
                ) from error
            expected_mode = stat.S_ISREG if mount_type == "file" else stat.S_ISDIR
            if not expected_mode(metadata.st_mode):
                raise _fail(
                    "unsafe_runtime_source",
                    "runtime mount source type is unsafe",
                )
            runtime_pairs.append((source, destination))
            if mount_type == "tree":
                tree_pairs.append((source, destination))
        elif mount_type in {"tmpfs", "dev"}:
            if (
                source is not None
                or item["digest"] is not None
                or item["readonly"] is not False
            ):
                raise _fail(
                    "invalid_runtime_closure",
                    "synthetic mount contract is invalid",
                )
        else:
            raise _fail(
                "invalid_runtime_closure",
                "unknown mount type",
            )
    if tree_pairs != [("/usr/lib/python3.12", "/usr/lib/python3.12")]:
        raise _fail(
            "mount_contract_drift",
            "stdlib must be the only runtime tree mount",
        )

    argv = value["bwrap_argv"]
    if not isinstance(argv, list) or any(
        not isinstance(argument, str) for argument in argv
    ):
        raise _fail("bwrap_argv_drift", "Bubblewrap argv must be strings")
    if any(
        forbidden in argv
        for forbidden in (
            "--bind",
            "--bind-try",
            "--dev-bind",
            "--dev-bind-try",
            "--proc",
            "--share-net",
        )
    ):
        raise _fail(
            "bwrap_argv_drift",
            "Bubblewrap argv contains a forbidden capability",
        )
    for flag in _MANDATORY_BWRAP_FLAGS:
        if argv.count(flag) != 1:
            raise _fail(
                "bwrap_argv_drift",
                f"Bubblewrap argv must contain exactly one {flag}",
            )
    if argv.count("--cap-drop") != 1:
        raise _fail(
            "bwrap_argv_drift",
            "Bubblewrap argv must drop all capabilities",
        )
    cap_index = argv.index("--cap-drop")
    if cap_index + 1 >= len(argv) or argv[cap_index + 1] != "ALL":
        raise _fail(
            "bwrap_argv_drift",
            "Bubblewrap argv must use --cap-drop ALL",
        )
    remount_index = argv.index("--remount-ro")
    if (
        remount_index + 1 >= len(argv)
        or argv[remount_index + 1] != "/"
    ):
        raise _fail(
            "bwrap_argv_drift",
            "Bubblewrap argv must remount the namespace root readonly",
        )
    if argv.count("--") != 1:
        raise _fail("bwrap_argv_drift", "Bubblewrap argv separator drift")
    separator = argv.index("--")
    if remount_index != separator - 2:
        raise _fail(
            "bwrap_argv_drift",
            "namespace root must become readonly after all setup",
        )
    if argv[separator + 1 :] != _VISIBLE_EXECUTABLES:
        raise _fail(
            "visible_executable_drift",
            "Bubblewrap command must use the sole visible executable",
        )
    ro_bind_pairs: list[tuple[str, str]] = []
    for index, argument in enumerate(argv):
        if argument != "--ro-bind":
            continue
        if index + 2 >= separator:
            raise _fail("bwrap_argv_drift", "truncated --ro-bind argument")
        pair = (argv[index + 1], argv[index + 2])
        if pair in {("/usr", "/usr"), ("/lib", "/lib")}:
            raise _fail(
                "forbidden_root_mount",
                "the /usr and /lib roots cannot be mounted",
            )
        if pair in {
            ("/usr/bin", "/usr/bin"),
            ("/bin", "/bin"),
            ("/usr/sbin", "/usr/sbin"),
            ("/sbin", "/sbin"),
        }:
            raise _fail(
                "unenumerated_executable_tree",
                "an executable tree cannot be mounted",
            )
        ro_bind_pairs.append(pair)
    if ro_bind_pairs != runtime_pairs:
        raise _fail(
            "mount_contract_drift",
            "Bubblewrap runtime mounts do not match the mount inventory",
        )
    required_tmpfs = (
        ["--size", str(_TMP_BYTES), "--tmpfs", "/tmp"],
        ["--size", str(_WORKSPACE_BYTES), "--tmpfs", "/workspace"],
    )
    windows = [argv[index : index + 4] for index in range(len(argv) - 3)]
    if any(list(required) not in windows for required in required_tmpfs):
        raise _fail(
            "bwrap_argv_drift",
            "Bubblewrap tmpfs size contract drift",
        )
    if any(
        ".agent-state" in argument
        or _path_contains_package_site(argument)
        for argument in argv
    ):
        raise _fail(
            "forbidden_mount",
            "Bubblewrap argv exposes forbidden state or package sites",
        )

    runtime = value["runtime"]
    if not isinstance(runtime, Mapping) or set(runtime) != {
        "elf_loader",
        "libraries",
        "python",
        "stdlib",
    }:
        raise _fail("invalid_runtime_closure", "runtime inventory is invalid")
    tools = value["tools"]
    if not isinstance(tools, list):
        raise _fail("invalid_runtime_closure", "tools must be a list")


def _validate_against_host(value: Mapping[str, object]) -> None:
    _semantic_validate(value)
    expected = discover_runtime_closure()

    if not _same_json(value["tools"], expected["tools"]):
        actual_tools = value["tools"]
        expected_tools = expected["tools"]
        if (
            isinstance(actual_tools, list)
            and len(actual_tools) == len(expected_tools)
            and any(
                isinstance(actual, Mapping)
                and actual.get("digest") != expected_item["digest"]
                for actual, expected_item in zip(actual_tools, expected_tools)
            )
        ):
            raise _fail("tool_digest_drift", "Host tool digest drift")
        raise _fail("tool_contract_drift", "Host tool contract drift")

    runtime = value["runtime"]
    expected_runtime = expected["runtime"]
    if not _same_json(runtime["python"], expected_runtime["python"]):
        if (
            isinstance(runtime["python"], Mapping)
            and runtime["python"].get("digest")
            != expected_runtime["python"]["digest"]
        ):
            raise _fail(
                "executable_digest_drift",
                "Python executable digest drift",
            )
        raise _fail(
            "executable_contract_drift",
            "Python executable contract drift",
        )
    if (
        not _same_json(
            runtime["elf_loader"],
            expected_runtime["elf_loader"],
        )
        or not _same_json(
            runtime["libraries"],
            expected_runtime["libraries"],
        )
    ):
        raise _fail(
            "library_digest_drift",
            "ELF loader or direct library drift",
        )
    if not _same_json(runtime["stdlib"], expected_runtime["stdlib"]):
        raise _fail("stdlib_digest_drift", "stdlib tree digest drift")
    if not _same_json(value["mounts"], expected["mounts"]):
        actual_mounts = value["mounts"]
        expected_mounts = expected["mounts"]
        if (
            isinstance(actual_mounts, list)
            and len(actual_mounts) == len(expected_mounts)
            and any(
                isinstance(actual, Mapping)
                and actual.get("digest") != expected_item["digest"]
                for actual, expected_item in zip(actual_mounts, expected_mounts)
            )
        ):
            raise _fail("mount_digest_drift", "mount digest drift")
        raise _fail("mount_contract_drift", "mount inventory drift")
    if not _same_json(value["bwrap_argv"], expected["bwrap_argv"]):
        raise _fail("bwrap_argv_drift", "Bubblewrap argv drift")
    for field, code in (
        ("systemd_scope", "systemd_scope_drift"),
        ("rlimits", "resource_limit_drift"),
        ("output_limits", "resource_limit_drift"),
    ):
        if not _same_json(value[field], expected[field]):
            raise _fail(code, f"{field} drift")
    if not _same_json(value, expected):
        raise _fail(
            "runtime_closure_drift",
            "runtime closure differs from deterministic Host discovery",
        )


def validate_runtime_closure(path: Path) -> dict[str, object]:
    """Load a canonical frozen closure and match it to current Host facts."""

    active = _ACTIVE_RUNTIME_PROJECTION.get()
    if active is not None:
        closure = getattr(active, "closure", None)
        if not isinstance(closure, dict):
            raise _fail(
                "invalid_runtime_projection",
                "active runtime projection has no closure",
            )
        _validate_against_projection(closure, active)
        return closure

    selected = Path(path)
    try:
        value = load_object(selected, label="runtime closure")
        encoded = selected.read_bytes()
    except (CanonicalContractError, OSError) as error:
        raise _fail(
            "invalid_runtime_closure",
            "runtime closure is not a safe readable JSON-compatible YAML file",
        ) from error
    if encoded != canonical_bytes(value):
        raise _fail(
            "invalid_runtime_closure",
            "runtime closure bytes are not canonical JSON-compatible YAML",
        )
    _validate_against_host(value)
    return value


def _projection_regular_file(
    path: Path,
    *,
    root: Path,
    expected_digest: str,
    expected_size: int,
    executable: bool,
) -> None:
    try:
        selected = path.resolve(strict=True)
        selected.relative_to(root)
        metadata = os.stat(selected, follow_symlinks=False)
    except (OSError, ValueError) as error:
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection path escapes or is unavailable",
        ) from error
    if (
        selected != path
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_nlink != 1
        or metadata.st_mode & 0o222
        or metadata.st_size != expected_size
        or (executable and not metadata.st_mode & 0o111)
    ):
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection object is unsafe",
        )
    try:
        actual = digest_file(selected)
    except CanonicalContractError as error:
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection object cannot be digested",
        ) from error
    if actual != expected_digest:
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection object digest drift",
        )


def _validate_against_projection(
    closure: Mapping[str, object],
    projection: object,
) -> None:
    root_value = getattr(projection, "root", None)
    frozen_closure = getattr(projection, "closure", None)
    if (
        not isinstance(root_value, Path)
        or not isinstance(frozen_closure, Mapping)
    ):
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection scope does not own this closure",
        )
    try:
        root = root_value.resolve(strict=True)
        if (
            not root.is_dir()
            or root.stat().st_mode & 0o222
            or set(closure) != _TOP_LEVEL_FIELDS
        ):
            raise ValueError
        runtime = closure["runtime"]
        tools = closure["tools"]
        if not isinstance(runtime, Mapping) or not isinstance(tools, list):
            raise ValueError
        rows = [
            *tools,
            runtime["python"],
            runtime["elf_loader"],
            *runtime["libraries"],
        ]
        for row in rows:
            if not isinstance(row, Mapping):
                raise ValueError
            _projection_regular_file(
                Path(str(row["source"])),
                root=root,
                expected_digest=str(row["digest"]),
                expected_size=int(row["size"]),
                executable=bool(row.get("executable", False)),
            )
        stdlib = runtime["stdlib"]
        if not isinstance(stdlib, Mapping):
            raise ValueError
        stdlib_root = Path(str(stdlib["source"]))
        for row in stdlib["files"]:
            if not isinstance(row, Mapping):
                raise ValueError
            _projection_regular_file(
                stdlib_root / str(row["path"]),
                root=root,
                expected_digest=str(row["digest"]),
                expected_size=int(row["size"]),
                executable=False,
            )
        projected_bwrap = getattr(projection, "bwrap_path", None)
        projected_systemd = getattr(projection, "systemd_run_path", None)
        projected_python = getattr(projection, "python_path", None)
        if (
            not isinstance(projected_bwrap, Path)
            or not isinstance(projected_systemd, Path)
            or not isinstance(projected_python, Path)
        ):
            raise ValueError
        tool_sources = {
            str(row["name"]): Path(str(row["source"]))
            for row in tools
            if isinstance(row, Mapping)
        }
        if (
            tool_sources.get("bubblewrap") != projected_bwrap
            or tool_sources.get("systemd-run") != projected_systemd
            or Path(str(runtime["python"]["source"])) != projected_python
        ):
            raise ValueError
        mounts = closure["mounts"]
        argv = closure["bwrap_argv"]
        if not isinstance(mounts, list) or not isinstance(argv, list) or not argv:
            raise ValueError
        if argv[0] != str(projected_bwrap):
            raise ValueError
        for mount in mounts:
            if not isinstance(mount, Mapping):
                raise ValueError
            source = mount.get("source")
            if source is None:
                continue
            try:
                Path(str(source)).resolve(strict=True).relative_to(root)
            except (OSError, ValueError) as error:
                raise _fail(
                    "forbidden_mount",
                    "runtime projection mount source escapes its root",
                ) from error
        index = 0
        while index < len(argv):
            if argv[index] == "--ro-bind":
                if index + 2 >= len(argv):
                    raise ValueError
                try:
                    Path(str(argv[index + 1])).resolve(
                        strict=True
                    ).relative_to(root)
                except (OSError, ValueError) as error:
                    raise _fail(
                        "forbidden_mount",
                        "runtime projection argv mount escapes its root",
                    ) from error
                index += 3
            else:
                index += 1
        if canonical_bytes(frozen_closure) != canonical_bytes(closure):
            raise ValueError
    except RuntimeClosureError:
        raise
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection closure is malformed",
        ) from error


@contextmanager
def use_runtime_projection(projection: object) -> Iterator[None]:
    """Activate one already verified projection with no live-Host fallback."""

    closure = getattr(projection, "closure", None)
    if not isinstance(closure, dict):
        raise _fail(
            "invalid_runtime_projection",
            "runtime projection has no canonical closure",
        )
    _validate_against_projection(closure, projection)
    token = _ACTIVE_RUNTIME_PROJECTION.set(projection)
    try:
        yield
    finally:
        _ACTIVE_RUNTIME_PROJECTION.reset(token)


def freeze_runtime_closure(path: Path) -> dict[str, object]:
    """Discover and publish one canonical JSON-compatible YAML closure."""

    selected = Path(path)
    value = discover_runtime_closure()
    try:
        write_once_json(selected, value)
    except CanonicalContractError as error:
        raise _fail(
            "runtime_closure_freeze_conflict",
            "runtime closure output cannot be published exactly once",
        ) from error
    return validate_runtime_closure(selected)


def _safe_setup_destination(destination: str) -> PurePosixPath:
    if (
        not isinstance(destination, str)
        or "\x00" in destination
        or not destination.startswith("/")
    ):
        raise _fail(
            "invalid_setup_file",
            "setup destination must be a normalized absolute path",
        )
    selected = PurePosixPath(destination)
    if str(selected) != destination or ".." in selected.parts:
        raise _fail(
            "invalid_setup_file",
            "setup destination must be normalized",
        )
    allowed = (
        selected.parent == PurePosixPath("/workspace")
        or selected.parent == PurePosixPath("/runner-public")
    )
    if not allowed:
        raise _fail(
            "invalid_setup_file",
            "setup files must be direct Workspace or Runner-public children",
        )
    return selected


def validate_candidate_inherited_fds(
    candidate_inherited_fds: Sequence[int] = (0, 1, 2),
    task_rpc_fd: int | None = None,
) -> tuple[int, ...]:
    """Validate the path-independent Candidate descriptor contract."""

    if task_rpc_fd is not None and (
        type(task_rpc_fd) is not int
        or task_rpc_fd < 3
    ):
        raise _fail(
            "inherited_fd_not_allowed",
            "task RPC/Broker FD is invalid",
        )
    expected_fds = (
        (0, 1, 2)
        if task_rpc_fd is None
        else (0, 1, 2, task_rpc_fd)
    )
    supplied_fds = tuple(candidate_inherited_fds)
    if (
        any(type(descriptor) is not int for descriptor in supplied_fds)
        or supplied_fds != expected_fds
    ):
        raise _fail(
            "inherited_fd_not_allowed",
            "Candidate may inherit only stdio and one declared RPC/Broker FD",
        )
    return supplied_fds


def build_bwrap_argv(
    closure: Mapping[str, object],
    *,
    setup_files: Sequence[tuple[int, str, bool]] = (),
    command_args: Sequence[str] = (),
    candidate_inherited_fds: Sequence[int] = (0, 1, 2),
    task_rpc_fd: int | None = None,
) -> list[str]:
    """Build exact Bubblewrap argv while enforcing setup and Candidate FDs."""

    active = _ACTIVE_RUNTIME_PROJECTION.get()
    if active is None:
        _validate_against_host(closure)
    else:
        _validate_against_projection(closure, active)
    setup_records: list[tuple[int, PurePosixPath, bool]] = []
    setup_fds: set[int] = set()
    destinations: set[str] = set()
    for record in setup_files:
        if (
            not isinstance(record, tuple)
            or len(record) != 3
            or type(record[0]) is not int
            or record[0] < 3
            or type(record[2]) is not bool
        ):
            raise _fail(
                "invalid_setup_file",
                "setup file must be an (fd, destination, executable) tuple",
            )
        descriptor, destination, executable = record
        selected_destination = _safe_setup_destination(destination)
        if descriptor in setup_fds or destination in destinations:
            raise _fail(
                "invalid_setup_file",
                "setup FD and destination bindings must be unique",
            )
        setup_fds.add(descriptor)
        destinations.add(destination)
        setup_records.append(
            (descriptor, selected_destination, executable)
        )
    if task_rpc_fd is not None and task_rpc_fd in setup_fds:
        raise _fail(
            "inherited_fd_not_allowed",
            "task RPC/Broker FD conflicts with setup",
        )
    validate_candidate_inherited_fds(
        candidate_inherited_fds,
        task_rpc_fd,
    )
    if any(
        not isinstance(argument, str) or "\x00" in argument
        for argument in command_args
    ):
        raise _fail(
            "invalid_candidate_command",
            "Candidate Python arguments must be strings without NUL",
        )

    argv = list(closure["bwrap_argv"])
    setup_index = argv.index("--remount-ro")
    dynamic: list[str] = []
    for descriptor, destination, executable in setup_records:
        if executable:
            dynamic.extend(["--perms", "0755"])
        dynamic.extend(["--file", str(descriptor), str(destination)])
    argv[setup_index:setup_index] = dynamic
    argv.extend(command_args)
    return argv
