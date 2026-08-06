#!/usr/bin/env python3

import errno
import fcntl
import hashlib
import importlib
import importlib.machinery
import json
import math
import os
import re
import selectors
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
import types
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


RUNTIME_COMMIT = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
SOURCE_ROOT = Path(f"/opt/ghb-stage-d/live-source/{RUNTIME_COMMIT}")
SOURCE_DIGEST = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
DEPLOYMENT_RECORD_DIGEST = "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8"
BINDING_SET_DIGEST = "sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f"
EXACT_ARGV_DIGEST = "sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e"
INPUT_BINDING_RECORD_TYPE = "stage-d-private-deployment-input-binding-v1"
EXPECTED_UID = 997
EXPECTED_GID = 988
EXPECTED_ENVIRONMENT = (
    ("LC_ALL", "C.UTF-8"),
    ("PYTHONDONTWRITEBYTECODE", "1"),
    ("PYTHONPATH", str(SOURCE_ROOT)),
)
DEPLOYMENT_RECORD_TYPE = "stage-d-e2-live-client-runtime-deployment-v1"
GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e2"
RUNBOOK = "docs/evidence/20260806-ghb-stage-d-e2-live-client-runtime-runbook.md"
NODE_ROOT = Path("/opt/ghb-stage-d/codex-runtime/node-v22.22.2-codex-0.146.0")
OUTER_EXECUTABLE = Path("/usr/bin/python3.12")
CODEX_EXECUTABLE = NODE_ROOT / "lib/node_modules/@openai/codex/bin/codex.js"
PROVIDER_HOME = Path(f"/var/lib/ghb-stage-d/adapter-home/{GENERATION}-bd619065")
CLIENT_STATE_PARENT = Path("/var/lib/ghb-stage-d/client-state/997")
TERMINATION_ROOT = CLIENT_STATE_PARENT / "termination"
REPLAY_ROOT = Path("/var/lib/ghb-stage-d/replay/997")
CANARY_PARENT = Path("/var/lib/ghb-stage-d/canary-runs/997")
FUTURE_TARGET_STEM = f"{GENERATION}-bd619065-20260806T071045Z"
REPLAY_REGISTRY_PATH = REPLAY_ROOT / f"{FUTURE_TARGET_STEM}.used"
CANARY_ROOT = CANARY_PARENT / FUTURE_TARGET_STEM

CODEX_BINARY_DIGEST = "sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477"
CODEX_HOME_DIGEST = "sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23"
OUTER_EXECUTABLE_DIGEST = "sha256:1643dacd9feaedc58f3cc581e4d22577dfe25c09b10282936186ccf0f2e61118"
CONFIGURATION_CONTRACT_DIGEST = "sha256:e592e555b3fa8906cec2c5b7c14a4f4e7c79e04114009b602efcdf1f96e59733"
MATERIALS_PREVIEW_DIGEST = "sha256:d38a68d774484c76b3e22b9285a6559357f98ea33c6e8aa5f30e3de1f4a5ca0c"
EXACT_ARGV_DIGEST_ALGORITHM = "sha256(utf8(json.dumps(argv,ensure_ascii=false,separators=(',',':'))))"
BINDING_SET_DIGEST_ALGORITHM = "sha256(canonical-json(binding_set))"

EXACT_ARGV = (
    str(OUTER_EXECUTABLE),
    str(SOURCE_ROOT / "tools/ghb_phase1b/codex_bridge.py"),
    "--codex-executable",
    str(CODEX_EXECUTABLE),
    "--codex-home",
    str(PROVIDER_HOME),
    "--codex-binary-digest",
    CODEX_BINARY_DIGEST,
    "--codex-home-digest",
    CODEX_HOME_DIGEST,
    "--timeout-seconds",
    "120",
    "--model",
    "gpt-5.6-sol",
    "--reasoning-effort",
    "high",
)

_SHA256_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
_RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_UTC_TIMESTAMP_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
_NETNS_LINK_PATTERN = re.compile(r"net:\[([0-9]+)\]\Z")
_PROCESS_STATUS_FIELDS = (
    "Uid",
    "Gid",
    "Groups",
    "CapInh",
    "CapPrm",
    "CapEff",
    "CapBnd",
    "CapAmb",
    "NoNewPrivs",
)
_CAPABILITY_FIELDS = ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")
_NETWORK_FACT_FIELDS = frozenset(
    {"netns_inode", "interfaces", "ipv4_external_routes", "ipv6_external_routes"}
)
_NETWORK_INTERFACE_PATTERN = re.compile(r"[A-Za-z0-9_.-]+\Z")
_PROC_NET_DEV_HEADER_PARTS = (
    (("Inter-",), ("Receive",), ("Transmit",)),
    (
        ("face",),
        ("bytes", "packets", "errs", "drop", "fifo", "frame", "compressed", "multicast"),
        ("bytes", "packets", "errs", "drop", "fifo", "colls", "carrier", "compressed"),
    ),
)
_PROC_NET_ROUTE_HEADER_TOKENS = (
    "Iface", "Destination", "Gateway", "Flags", "RefCnt", "Use", "Metric", "Mask",
    "MTU", "Window", "IRTT",
)

_INPUT_BINDING_FIELDS = frozenset(
    {
        "record_type",
        "run_id",
        "started_at_utc",
        "review_record_digest",
        "runner_digest",
        "verifier_digest",
        "deployment_record_digest",
        "deployment_record_path",
        "source_root",
        "runtime_commit",
        "source_digest",
        "binding_set_digest",
        "exact_argv_digest",
        "parent_netns_inode",
        "expected_uid",
        "expected_gid",
        "expected_environment",
    }
)

_DEPLOYMENT_RECORD_FIELDS = frozenset(
    {
        "record_type", "schema_version", "status", "observed_at_utc", "generation", "runbook",
        "client_identity", "source", "runtime", "provider_home", "exact_argv", "exact_argv_digest",
        "exact_argv_digest_algorithm", "exact_argv_validation", "binding_set", "binding_set_digest",
        "binding_set_digest_algorithm", "host_runtime_validation", "state_roots", "future_single_use_paths",
        "completion_authority_probe", "gate_state",
    }
)
_CLIENT_IDENTITY_FIELDS = frozenset({"uid", "gid", "supplementary_groups"})
_SOURCE_FIELDS = frozenset(
    {"runtime_commit", "stage_d_source_digest", "path", "uid", "gid", "mode", "recursive_write_bits",
     "git_head", "git_status", "git_remote_count"}
)
_RUNTIME_FIELDS = frozenset({"node", "outer_executable", "codex_cli"})
_RUNTIME_NODE_FIELDS = frozenset({"path", "version", "uid", "gid", "mode", "recursive_write_bits"})
_RUNTIME_EXECUTABLE_FIELDS = frozenset({"path", "digest", "uid", "gid", "mode", "link_count", "file_type"})
_PROVIDER_HOME_FIELDS = frozenset(
    {"path", "uid", "gid", "mode", "allowed_files", "file_count", "total_bytes", "digest",
     "credential_content_in_record", "credential_content_emitted"}
)
_BINDING_SET_FIELDS = frozenset(
    {"codex_binary_digest", "codex_home_digest", "configuration_contract_digest", "exact_argv_digest",
     "outer_executable_digest", "runtime_commit", "stage_d_source_digest"}
)
_HOST_RUNTIME_VALIDATION_FIELDS = frozenset(
    {"status", "materials_preview_digest", "materials_status", "provider_calls"}
)
_STATE_ROOTS_FIELDS = frozenset({"client_state_parent", "termination_root", "replay_root", "canary_parent"})
_STATE_ROOT_FIELDS = frozenset({"path", "uid", "gid", "mode"})
_FUTURE_SINGLE_USE_PATH_FIELDS = frozenset(
    {"replay_registry_path", "replay_registry_exists", "canary_root", "canary_root_exists"}
)
_COMPLETION_AUTHORITY_PROBE_FIELDS = frozenset(
    {"status", "authority_root", "client_uid", "client_gid", "supplementary_groups", "provider_calls"}
)
_GATE_STATE_FIELDS = frozenset(
    {"permit_issued", "user_authorized", "provider_calls", "canary", "screen", "formal",
     "current_head_source_bound_review", "fresh_authority_attestation", "fresh_user_canary_approval"}
)


class VerificationError(ValueError):
    pass


@dataclass(frozen=True)
class InputBinding:
    run_id: str
    started_at_utc: str
    review_record_digest: str
    runner_digest: str
    verifier_digest: str
    deployment_record_path: Path
    source_root: Path
    parent_netns_inode: int
    expected_uid: int
    expected_gid: int
    expected_environment: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ProcessStatus:
    uids: tuple[int, int, int, int]
    gids: tuple[int, int, int, int]
    groups: tuple[int, ...]
    capabilities: tuple[tuple[str, int], ...]
    no_new_privs: int


@dataclass(frozen=True)
class DeploymentRecord:
    runtime_commit: str
    source_digest: str
    binding_set_digest: str
    exact_argv_digest: str
    client_uid: int
    client_gid: int
    supplementary_groups: tuple[int, ...]
    source_root: Path
    provider_home: Path
    provider_home_digest: str
    provider_home_allowed_files: tuple[str, ...]
    provider_home_file_count: int
    provider_home_total_bytes: int
    termination_root: Path
    replay_root: Path
    replay_registry_path: Path
    canary_parent: Path
    canary_root: Path


@dataclass(frozen=True)
class DeployedSourceFact:
    path: Path
    stat_fields: tuple[int, ...]
    sha256: str


@dataclass(frozen=True)
class DeployedRuntimeImports:
    validate_provider_home_shape: Callable[[Path], object]
    stage_d_source_digest: Callable[[Path], str]
    authority_root: Callable[[], Path]
    get_completion_authority: Callable[[], object]
    source_facts: tuple[DeployedSourceFact, ...] = ()


@dataclass(frozen=True)
class FileFact:
    name: str
    device: int
    inode: int
    mode: int
    uid: int
    gid: int
    link_count: int
    size: int
    mtime_ns: int
    ctime_ns: int
    digest: str


@dataclass(frozen=True)
class DirectoryScan:
    device: int
    inode: int
    mode: int
    uid: int
    gid: int
    ctime_ns: int
    entries: tuple[str, ...]
    files: tuple[FileFact, ...]
    file_count: int
    total_bytes: int
    digest: str

    @property
    def allowed_files(self) -> tuple[str, ...]:
        return self.entries


@dataclass(frozen=True)
class VerifierFileFact:
    device: int
    inode: int
    mode: int
    uid: int
    gid: int
    link_count: int
    size: int
    mtime_ns: int
    ctime_ns: int
    digest: str
    access_mode: str


@dataclass
class VerificationDependencies:
    observed_deployment_record_digest: str
    verifier_file_fact: VerifierFileFact
    verify_process: Callable[[], dict[str, object]]
    verify_network: Callable[[], dict[str, object]]
    verify_deployed_source: Callable[[], dict[str, object]]
    verify_provider_home: Callable[[], dict[str, object]]
    verify_termination_root: Callable[[], dict[str, object]]
    verify_authority: Callable[[], dict[str, object]]
    verify_replay_target: Callable[[], dict[str, object]]
    verify_canary_target: Callable[[], dict[str, object]]


@dataclass
class _HeldDirectoryChain:
    fds: list[int]
    names: list[str]
    facts: list[os.stat_result]

    @property
    def final_fd(self) -> int:
        return self.fds[-1]

    def close(self) -> None:
        while self.fds:
            os.close(self.fds.pop())


_PRIVATE_HOME_ENTRIES = ("auth.json",)
_MAX_PRIVATE_FILE_BYTES = 64 * 1024 * 1024
_MAX_PRIVATE_TOTAL_BYTES = 128 * 1024 * 1024
_MAX_DEPLOYED_SOURCE_BYTES = 64 * 1024 * 1024
_MAX_SOURCE_GIT_STDOUT_BYTES = 1024 * 1024
_MAX_SOURCE_GIT_STDERR_BYTES = 1024 * 1024
_SOURCE_GIT_TIMEOUT_SECONDS = 30
_SOURCE_GIT_TERMINATION_CONFIRM_SECONDS = 5
_SOURCE_GIT_PROCESS_GROUP_POLL_SECONDS = 0.01
_RUNTIME_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")
_DEPLOYED_NAMESPACE_PREFIX = "_stage_d_deployed_"
_FORBIDDEN_DEPLOYED_MODULES = frozenset(
    {"adapter", "authorization", "authority_deployment", "coordinator", "live_boundary", "transport_canary"}
)
_DEPLOYED_SOURCE_VERIFICATION_LOCK = threading.RLock()


def _is_deployed_top_level_name(name: str) -> bool:
    return name == "tools" or name == "tools.ghb_phase1b" or name.startswith(
        "tools.ghb_phase1b."
    )


def _make_namespace_package(name: str, path: Path) -> types.ModuleType:
    package = types.ModuleType(name)
    package.__package__ = name
    package.__path__ = [str(path)]
    package.__spec__ = importlib.machinery.ModuleSpec(name, loader=None, is_package=True)
    package.__spec__.submodule_search_locations = [str(path)]
    return package


def _strict_lexical_stat(path: Path, *, directory: bool) -> os.stat_result:
    try:
        observed = os.lstat(path)
        resolved = path.resolve(strict=True)
    except OSError as error:
        raise VerificationError("deployed-import-origin-invalid") from error
    if stat.S_ISLNK(observed.st_mode) or resolved != path:
        raise VerificationError("deployed-import-origin-invalid")
    if directory and not stat.S_ISDIR(observed.st_mode):
        raise VerificationError("deployed-import-origin-invalid")
    if not directory and not stat.S_ISREG(observed.st_mode):
        raise VerificationError("deployed-import-origin-invalid")
    return observed


def _validate_deployed_object(path: Path, *, directory: bool, source_root: Path) -> None:
    try:
        path.relative_to(source_root)
    except ValueError as error:
        raise VerificationError("deployed-import-origin-invalid") from error
    _strict_lexical_stat(path, directory=directory)
    parent = path.parent
    while True:
        _strict_lexical_stat(parent, directory=True)
        if parent == source_root:
            return
        if parent == parent.parent:
            raise VerificationError("deployed-import-origin-invalid")
        parent = parent.parent


def _lexical_exists(path: Path) -> bool:
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError as error:
        raise VerificationError("deployed-import-origin-invalid") from error
    return True


def _read_deployed_source_bytes(path: Path) -> tuple[bytes, DeployedSourceFact]:
    try:
        chain = _open_absolute_directory_chain(path.parent)
    except VerificationError as error:
        raise VerificationError("deployed-import-source-invalid") from error
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        try:
            _verify_directory_chain_bindings(chain)
            listed = os.stat(path.name, dir_fd=chain.final_fd, follow_symlinks=False)
            if not stat.S_ISREG(listed.st_mode) or listed.st_nlink != 1:
                raise VerificationError("deployed-import-source-invalid")
            source_fd = os.open(path.name, flags, dir_fd=chain.final_fd)
        except (OSError, VerificationError) as error:
            raise VerificationError("deployed-import-source-invalid") from error
        try:
            before = os.fstat(source_fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise VerificationError("deployed-import-source-invalid")
            if _stable_stat_fields(listed) != _stable_stat_fields(before):
                raise VerificationError("deployed-import-source-unstable")
            if before.st_size > _MAX_DEPLOYED_SOURCE_BYTES:
                raise VerificationError("deployed-import-source-too-large")

            chunks: list[bytes] = []
            total = 0
            digest = hashlib.sha256()
            while True:
                chunk = os.read(
                    source_fd,
                    min(65536, _MAX_DEPLOYED_SOURCE_BYTES - total + 1),
                )
                if not chunk:
                    break
                chunks.append(chunk)
                digest.update(chunk)
                total += len(chunk)
                if total > _MAX_DEPLOYED_SOURCE_BYTES:
                    raise VerificationError("deployed-import-source-too-large")

            after = os.fstat(source_fd)
            if _stable_stat_fields(before) != _stable_stat_fields(after):
                raise VerificationError("deployed-import-source-unstable")
            if total != before.st_size:
                raise VerificationError("deployed-import-source-unstable")
            rebound = os.stat(path.name, dir_fd=chain.final_fd, follow_symlinks=False)
            if _stable_stat_fields(before) != _stable_stat_fields(rebound):
                raise VerificationError("deployed-import-source-unstable")
            _verify_directory_chain_bindings(chain)
            return b"".join(chunks), DeployedSourceFact(
                path=path,
                stat_fields=_stable_stat_fields(before),
                sha256=f"sha256:{digest.hexdigest()}",
            )
        except OSError as error:
            raise VerificationError("deployed-import-source-invalid") from error
        finally:
            os.close(source_fd)
    finally:
        chain.close()


class _DeployedSourceOnlyLoader:
    def __init__(
        self,
        fullname: str,
        exact_path: Path,
        source_facts: list[DeployedSourceFact],
    ):
        self.fullname = fullname
        self.exact_path = exact_path
        self.source_facts = source_facts

    def create_module(self, _spec: importlib.machinery.ModuleSpec) -> None:
        return None

    def exec_module(self, module: types.ModuleType) -> None:
        source_bytes, source_fact = _read_deployed_source_bytes(self.exact_path)
        code = compile(
            source_bytes,
            str(self.exact_path),
            "exec",
            dont_inherit=True,
        )
        exec(code, module.__dict__)
        self.source_facts.append(source_fact)


def _recheck_deployed_source_facts(
    source_root: Path, source_facts: tuple[DeployedSourceFact, ...]
) -> None:
    if not source_facts:
        raise VerificationError("deployed-import-source-facts-invalid")
    observed_paths: set[Path] = set()
    for expected in source_facts:
        if not isinstance(expected, DeployedSourceFact):
            raise VerificationError("deployed-import-source-facts-invalid")
        try:
            relative = expected.path.relative_to(source_root)
        except ValueError as error:
            raise VerificationError("deployed-import-source-facts-invalid") from error
        if (
            not relative.parts
            or any(part in ("", ".", "..") for part in relative.parts)
            or expected.path in observed_paths
        ):
            raise VerificationError("deployed-import-source-facts-invalid")
        observed_paths.add(expected.path)
        try:
            _source_bytes, observed = _read_deployed_source_bytes(expected.path)
        except VerificationError as error:
            raise VerificationError("deployed-import-source-changed") from error
        if observed != expected:
            raise VerificationError("deployed-import-source-changed")


class _DeployedImportAllowlist:
    def __init__(
        self,
        namespace: str,
        source_root: Path,
        source_facts: list[DeployedSourceFact],
    ):
        self.namespace = namespace
        self.source_root = source_root
        self.source_facts = source_facts

    def find_spec(
        self, fullname: str, _path: object = None, _target: object = None
    ) -> importlib.machinery.ModuleSpec | None:
        if _is_deployed_top_level_name(fullname):
            raise VerificationError("deployed-import-top-level-forbidden")
        if not fullname.startswith(self.namespace + "."):
            return None
        relative_name = fullname[len(self.namespace) + 1 :]
        segments = relative_name.split(".")
        if (
            not segments
            or any(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", item) is None for item in segments)
        ):
            raise VerificationError("deployed-import-origin-invalid")
        if segments[-1] in _FORBIDDEN_DEPLOYED_MODULES:
            raise VerificationError("deployed-import-forbidden")

        module_path = self.source_root.joinpath(*segments[:-1], segments[-1] + ".py")
        package_directory = self.source_root.joinpath(*segments)
        package_init = package_directory / "__init__.py"
        module_exists = _lexical_exists(module_path)
        directory_exists = _lexical_exists(package_directory)
        if module_exists == directory_exists:
            raise VerificationError("deployed-import-origin-invalid")
        if module_exists:
            _validate_deployed_object(
                module_path, directory=False, source_root=self.source_root
            )
            loader = _DeployedSourceOnlyLoader(
                fullname, module_path, self.source_facts
            )
            spec = importlib.machinery.ModuleSpec(
                fullname, loader, origin=str(module_path), is_package=False
            )
            spec.has_location = True
            return spec

        _validate_deployed_object(
            package_directory, directory=True, source_root=self.source_root
        )
        if _lexical_exists(package_init):
            _validate_deployed_object(
                package_init, directory=False, source_root=self.source_root
            )
            loader = _DeployedSourceOnlyLoader(
                fullname, package_init, self.source_facts
            )
            spec = importlib.machinery.ModuleSpec(
                fullname, loader, origin=str(package_init), is_package=True
            )
            spec.has_location = True
            spec.submodule_search_locations = [str(package_directory)]
            return spec

        spec = importlib.machinery.ModuleSpec(fullname, loader=None, is_package=True)
        spec.submodule_search_locations = [str(package_directory)]
        return spec


def _import_deployed_runtime(source_root: Path) -> DeployedRuntimeImports:
    source_root = Path(source_root)
    if any(_is_deployed_top_level_name(name) for name in sys.modules):
        raise VerificationError("deployed-import-top-level-contaminated")
    if any(name.startswith(_DEPLOYED_NAMESPACE_PREFIX) for name in sys.modules):
        raise VerificationError("deployed-import-namespace-contaminated")
    namespace = _DEPLOYED_NAMESPACE_PREFIX + os.urandom(16).hex()
    source_facts: list[DeployedSourceFact] = []
    original_sys_path = sys.path
    original_sys_path_entries = list(sys.path)
    original_top_level_modules = {
        name: module
        for name, module in sys.modules.items()
        if _is_deployed_top_level_name(name)
    }
    import_allowlist = _DeployedImportAllowlist(
        namespace, source_root, source_facts
    )
    sys.modules[namespace] = _make_namespace_package(namespace, source_root)
    sys.meta_path.insert(0, import_allowlist)
    try:
        bridge = importlib.import_module(f"{namespace}.tools.ghb_phase1b.codex_bridge")
        frozen = importlib.import_module(f"{namespace}.tools.ghb_phase1b.frozen_inputs")
        termination = importlib.import_module(
            f"{namespace}.tools.ghb_phase1b.generation_termination"
        )
        exports = DeployedRuntimeImports(
            validate_provider_home_shape=getattr(bridge, "validate_provider_home_shape", None),
            stage_d_source_digest=getattr(frozen, "stage_d_source_digest", None),
            authority_root=getattr(termination, "authority_root", None),
            get_completion_authority=getattr(termination, "get_completion_authority", None),
            source_facts=tuple(source_facts),
        )
        if not all(
            callable(item)
            for item in (
                exports.validate_provider_home_shape,
                exports.stage_d_source_digest,
                exports.authority_root,
                exports.get_completion_authority,
            )
        ):
            raise VerificationError("deployed-import-exports-invalid")
        if any(_is_deployed_top_level_name(name) for name in sys.modules):
            raise VerificationError("deployed-import-top-level-residue")
        return exports
    except VerificationError:
        raise
    except (ImportError, OSError, RuntimeError) as error:
        raise VerificationError("deployed-import-failed") from error
    finally:
        if sys.path is not original_sys_path:
            sys.path = original_sys_path
        original_sys_path[:] = original_sys_path_entries
        if sys.meta_path and sys.meta_path[0] is import_allowlist:
            sys.meta_path.pop(0)
        elif import_allowlist in sys.meta_path:
            sys.meta_path.remove(import_allowlist)
        for name in tuple(sys.modules):
            if name == namespace or name.startswith(namespace + "."):
                sys.modules.pop(name, None)
        for name in tuple(sys.modules):
            if _is_deployed_top_level_name(name):
                sys.modules.pop(name, None)
        sys.modules.update(original_top_level_modules)


def _source_git_process_group_exists(process_group: int) -> bool:
    try:
        os.killpg(process_group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _wait_for_source_git_process_group_exit(
    process_group: int, deadline: float
) -> bool:
    while _source_git_process_group_exists(process_group):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(_SOURCE_GIT_PROCESS_GROUP_POLL_SECONDS, remaining))
    return True


def _terminate_source_git_process_group(process: subprocess.Popen[bytes]) -> bool:
    process_group = process.pid
    deadline = time.monotonic() + _SOURCE_GIT_TERMINATION_CONFIRM_SECONDS
    try:
        os.killpg(process_group, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        try:
            process.kill()
        except OSError:
            pass
    if process.poll() is None:
        try:
            process.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            return False
    return _wait_for_source_git_process_group_exit(process_group, deadline)


def _run_source_git(source_root: Path, *arguments: str) -> str:
    command = [
        "/usr/bin/git",
        "-c",
        f"safe.directory={source_root}",
        "-C",
        str(source_root),
        *arguments,
    ]
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            close_fds=True,
            start_new_session=True,
            env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
            bufsize=0,
        )
    except OSError as error:
        raise VerificationError("source-git-unavailable") from error
    if process.stdout is None or process.stderr is None:
        if not _terminate_source_git_process_group(process):
            raise VerificationError("source-git-process-group-termination-failed")
        raise VerificationError("source-git-command-failed")

    output = {"stdout": bytearray(), "stderr": bytearray()}
    limits = {
        "stdout": _MAX_SOURCE_GIT_STDOUT_BYTES,
        "stderr": _MAX_SOURCE_GIT_STDERR_BYTES,
    }
    selector: selectors.BaseSelector | None = None
    failure_code: str | None = None
    process_group_confirmed = False
    deadline = time.monotonic() + _SOURCE_GIT_TIMEOUT_SECONDS
    try:
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ, "stdout")
        selector.register(process.stderr, selectors.EVENT_READ, "stderr")
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                failure_code = "source-git-timeout"
                break
            try:
                events = selector.select(remaining)
            except OSError:
                failure_code = "source-git-command-failed"
                break
            if not events:
                failure_code = "source-git-timeout"
                break
            for key, _mask in events:
                stream_name = key.data
                maximum_read = min(
                    65536,
                    limits[stream_name] + 1 - len(output[stream_name]),
                )
                if maximum_read <= 0:
                    failure_code = "source-git-output-too-large"
                    break
                try:
                    chunk = os.read(key.fd, maximum_read)
                except OSError:
                    failure_code = "source-git-command-failed"
                    break
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                output[stream_name].extend(chunk)
                if len(output[stream_name]) > limits[stream_name]:
                    failure_code = "source-git-output-too-large"
                    break
            if failure_code is not None:
                break

        if failure_code is None:
            try:
                returncode = process.wait(
                    timeout=max(0.0, deadline - time.monotonic())
                )
            except subprocess.TimeoutExpired:
                failure_code = "source-git-timeout"
        else:
            returncode = process.poll()

        if failure_code is None and returncode != 0:
            failure_code = "source-git-command-failed"
        if failure_code is None:
            if _wait_for_source_git_process_group_exit(process.pid, deadline):
                process_group_confirmed = True
            else:
                failure_code = "source-git-timeout"

        if failure_code is not None:
            if not _terminate_source_git_process_group(process):
                raise VerificationError(
                    "source-git-process-group-termination-failed"
                )
            process_group_confirmed = True
            raise VerificationError(failure_code)
        try:
            stdout_text = bytes(output["stdout"]).decode("utf-8", "strict")
            bytes(output["stderr"]).decode("utf-8", "strict")
        except UnicodeDecodeError as error:
            raise VerificationError("source-git-output-invalid") from error
        return stdout_text
    finally:
        termination_failed = False
        if not process_group_confirmed:
            termination_failed = not _terminate_source_git_process_group(process)
        if selector is not None:
            selector.close()
        process.stdout.close()
        process.stderr.close()
        if termination_failed:
            raise VerificationError("source-git-process-group-termination-failed")


def _verify_deployed_source_once(
    record: DeploymentRecord,
) -> tuple[dict[str, object], DeployedRuntimeImports]:
    with _DEPLOYED_SOURCE_VERIFICATION_LOCK:
        return _verify_deployed_source_once_locked(record)


def _verify_deployed_source_once_locked(
    record: DeploymentRecord,
) -> tuple[dict[str, object], DeployedRuntimeImports]:
    if not isinstance(record, DeploymentRecord):
        raise VerificationError("deployment-record-required")
    source_root = Path(record.source_root)
    if not source_root.is_absolute():
        raise VerificationError("source-path-mismatch")
    try:
        lexical = os.lstat(source_root)
        resolved = source_root.resolve(strict=True)
    except OSError as error:
        raise VerificationError("source-root-unavailable") from error
    if stat.S_ISLNK(lexical.st_mode) or resolved != source_root:
        raise VerificationError("source-root-symlink")
    if not stat.S_ISDIR(lexical.st_mode):
        raise VerificationError("source-root-type-invalid")
    if _RUNTIME_COMMIT_PATTERN.fullmatch(record.runtime_commit) is None:
        raise VerificationError("source-runtime-commit-invalid")
    if _SHA256_PATTERN.fullmatch(record.source_digest) is None:
        raise VerificationError("source-digest-invalid")

    top_level_text = _run_source_git(resolved, "rev-parse", "--show-toplevel")
    top_level_lines = top_level_text.splitlines()
    if len(top_level_lines) != 1:
        raise VerificationError("source-path-mismatch")
    try:
        top_level = Path(top_level_lines[0]).resolve(strict=True)
    except OSError as error:
        raise VerificationError("source-path-mismatch") from error
    if top_level != resolved:
        raise VerificationError("source-path-mismatch")

    head_lines = _run_source_git(resolved, "rev-parse", "HEAD").splitlines()
    if head_lines != [record.runtime_commit]:
        raise VerificationError("source-git-head-mismatch")
    if _run_source_git(
        resolved, "status", "--porcelain=v1", "--untracked-files=all"
    ):
        raise VerificationError("source-git-dirty")
    remote_lines = _run_source_git(resolved, "remote").splitlines()
    if remote_lines:
        raise VerificationError("source-git-remotes-present")

    deployed = _import_deployed_runtime(resolved)
    try:
        observed_digest = deployed.stage_d_source_digest(resolved)
    except Exception as error:
        raise VerificationError("source-digest-unavailable") from error
    if type(observed_digest) is not str or observed_digest != record.source_digest:
        raise VerificationError("source-digest-mismatch")
    if isinstance(deployed, DeployedRuntimeImports):
        _recheck_deployed_source_facts(resolved, deployed.source_facts)
    facts = {
        "record_type": "stage-d-deployed-source-verification-v1",
        "status": "pass",
        "path": str(resolved),
        "runtime_commit": record.runtime_commit,
        "git_head": record.runtime_commit,
        "git_status": "clean",
        "git_remote_count": 0,
        "stage_d_source_digest": observed_digest,
    }
    return facts, deployed


def verify_deployed_source(record: DeploymentRecord) -> dict[str, object]:
    facts, _deployed = _verify_deployed_source_once(record)
    return facts


def _stable_stat_fields(observed: os.stat_result) -> tuple[int, ...]:
    return (
        observed.st_dev,
        observed.st_ino,
        observed.st_mode,
        observed.st_uid,
        observed.st_gid,
        observed.st_nlink,
        observed.st_size,
        observed.st_mtime_ns,
        observed.st_ctime_ns,
    )


def _directory_open_error(parent_fd: int, name: str, error: OSError) -> VerificationError:
    try:
        observed = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        return VerificationError("directory-missing")
    except OSError:
        return VerificationError("directory-open-failed")
    if stat.S_ISLNK(observed.st_mode):
        return VerificationError("symlink-forbidden")
    if not stat.S_ISDIR(observed.st_mode):
        return VerificationError("directory-type-invalid")
    if error.errno == errno.ENOENT:
        return VerificationError("directory-missing")
    return VerificationError("directory-open-failed")


def _open_absolute_directory_chain(path: Path) -> _HeldDirectoryChain:
    path = Path(path)
    if not path.is_absolute() or path.as_posix().startswith("//") or ".." in path.parts:
        raise VerificationError("directory-path-invalid")

    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW
    root_fd = os.open("/", flags)
    chain = _HeldDirectoryChain(fds=[root_fd], names=[], facts=[])
    try:
        root_stat = os.fstat(root_fd)
        if not stat.S_ISDIR(root_stat.st_mode):
            raise VerificationError("directory-type-invalid")
        chain.facts.append(root_stat)
        for component in path.parts[1:]:
            try:
                next_fd = os.open(component, flags, dir_fd=chain.final_fd)
            except OSError as error:
                raise _directory_open_error(chain.final_fd, component, error) from error
            try:
                opened = os.fstat(next_fd)
                if not stat.S_ISDIR(opened.st_mode):
                    raise VerificationError("directory-type-invalid")
            except BaseException:
                os.close(next_fd)
                raise
            chain.names.append(component)
            chain.fds.append(next_fd)
            chain.facts.append(opened)
        return chain
    except BaseException:
        chain.close()
        raise


def _verify_directory_chain_bindings(chain: _HeldDirectoryChain) -> None:
    for index, name in enumerate(chain.names):
        try:
            rebound = os.stat(name, dir_fd=chain.fds[index], follow_symlinks=False)
        except OSError as error:
            raise VerificationError("directory-binding-changed") from error
        held = chain.facts[index + 1]
        if not stat.S_ISDIR(rebound.st_mode) or (rebound.st_dev, rebound.st_ino) != (
            held.st_dev,
            held.st_ino,
        ):
            raise VerificationError("directory-binding-changed")


def open_absolute_directory_nofollow(path: Path) -> int:
    chain = _open_absolute_directory_chain(path)
    try:
        _verify_directory_chain_bindings(chain)
        final_fd = chain.fds.pop()
        return final_fd
    finally:
        chain.close()


def _require_regular_single_link(observed: os.stat_result) -> None:
    if stat.S_ISLNK(observed.st_mode):
        raise VerificationError("symlink-forbidden")
    if not stat.S_ISREG(observed.st_mode):
        raise VerificationError("special-file-forbidden")
    if observed.st_nlink != 1:
        raise VerificationError("hardlink-forbidden")


def scan_regular_file_at(parent_fd: int, name: str) -> FileFact:
    if (
        not isinstance(name, str)
        or not name
        or name in (".", "..")
        or "/" in name
        or "\x00" in name
    ):
        raise VerificationError("file-name-invalid")
    try:
        listed = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError as error:
        raise VerificationError("file-missing") from error
    except OSError as error:
        raise VerificationError("file-stat-failed") from error
    _require_regular_single_link(listed)

    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        file_fd = os.open(name, flags, dir_fd=parent_fd)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise VerificationError("symlink-forbidden") from error
        raise VerificationError("file-open-failed") from error
    try:
        opened = os.fstat(file_fd)
        _require_regular_single_link(opened)
        if (listed.st_dev, listed.st_ino) != (opened.st_dev, opened.st_ino):
            raise VerificationError("file-inode-changed")
        if _stable_stat_fields(listed) != _stable_stat_fields(opened):
            raise VerificationError("file-changed-before-open")
        if opened.st_size > _MAX_PRIVATE_FILE_BYTES:
            raise VerificationError("file-too-large")

        digest = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(file_fd, min(65536, _MAX_PRIVATE_FILE_BYTES - total + 1))
            if not chunk:
                break
            total += len(chunk)
            if total > _MAX_PRIVATE_FILE_BYTES:
                raise VerificationError("file-too-large")
            digest.update(chunk)

        after = os.fstat(file_fd)
        if _stable_stat_fields(opened) != _stable_stat_fields(after) or total != opened.st_size:
            raise VerificationError("file-changed-while-read")
        return FileFact(
            name=name,
            device=opened.st_dev,
            inode=opened.st_ino,
            mode=stat.S_IMODE(opened.st_mode),
            uid=opened.st_uid,
            gid=opened.st_gid,
            link_count=opened.st_nlink,
            size=opened.st_size,
            mtime_ns=opened.st_mtime_ns,
            ctime_ns=opened.st_ctime_ns,
            digest=f"sha256:{digest.hexdigest()}",
        )
    finally:
        os.close(file_fd)


def _validate_private_directory(
    observed: os.stat_result, *, expected_uid: int, expected_gid: int, expected_mode: int
) -> None:
    if not stat.S_ISDIR(observed.st_mode):
        raise VerificationError("directory-type-invalid")
    if (observed.st_uid, observed.st_gid) != (expected_uid, expected_gid):
        raise VerificationError("directory-owner-mismatch")
    if stat.S_IMODE(observed.st_mode) != expected_mode:
        raise VerificationError("directory-mode-mismatch")


def _validate_directory_expectations(
    *, expected_uid: int, expected_gid: int, expected_mode: int
) -> None:
    if (
        type(expected_uid) is not int
        or expected_uid < 0
        or type(expected_gid) is not int
        or expected_gid < 0
        or type(expected_mode) is not int
        or expected_mode < 0
        or expected_mode > 0o7777
    ):
        raise VerificationError("directory-expectation-invalid")


def _scan_private_directory_once(
    directory_fd: int,
    directory_stat: os.stat_result,
    *,
    expected_uid: int,
    expected_gid: int,
    expected_mode: int,
) -> DirectoryScan:
    _validate_private_directory(
        directory_stat,
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        expected_mode=expected_mode,
    )
    entries_buffer: list[str] = []
    try:
        with os.scandir(directory_fd) as iterator:
            for _index in range(len(_PRIVATE_HOME_ENTRIES) + 1):
                try:
                    entry = next(iterator)
                except StopIteration:
                    break
                entries_buffer.append(entry.name)
    except OSError as error:
        raise VerificationError("directory-enumeration-failed") from error
    entries = tuple(sorted(entries_buffer))
    if entries != _PRIVATE_HOME_ENTRIES:
        raise VerificationError("directory-entries-invalid")

    files = tuple(scan_regular_file_at(directory_fd, name) for name in entries)
    for fact in files:
        if (fact.uid, fact.gid) != (expected_uid, expected_gid):
            raise VerificationError("file-owner-mismatch")
        if fact.mode != 0o600:
            raise VerificationError("file-mode-mismatch")
    total_bytes = sum(fact.size for fact in files)
    if total_bytes > _MAX_PRIVATE_TOTAL_BYTES:
        raise VerificationError("directory-too-large")

    digest = hashlib.sha256()
    for fact in files:
        digest.update(fact.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(fact.digest.encode("ascii"))
        digest.update(b"\0")
        digest.update(str(fact.size).encode("ascii"))
        digest.update(b"\0")
    return DirectoryScan(
        device=directory_stat.st_dev,
        inode=directory_stat.st_ino,
        mode=stat.S_IMODE(directory_stat.st_mode),
        uid=directory_stat.st_uid,
        gid=directory_stat.st_gid,
        ctime_ns=directory_stat.st_ctime_ns,
        entries=entries,
        files=files,
        file_count=len(files),
        total_bytes=total_bytes,
        digest=f"sha256:{digest.hexdigest()}",
    )


def _validate_deployed_provider_home_shape(
    path: Path, deployed_validator: Callable[[Path], object] | None = None
) -> object:
    if deployed_validator is None:
        try:
            from tools.ghb_phase1b.codex_bridge import validate_provider_home_shape
        except (ImportError, OSError) as error:
            raise VerificationError("deployed-shape-validator-unavailable") from error
        deployed_validator = validate_provider_home_shape
    try:
        return deployed_validator(path)
    except Exception as error:
        raise VerificationError("deployed-shape-invalid") from error


def _require_deployed_shape_matches(scan: DirectoryScan, value: object) -> None:
    fields = frozenset({"allowed_files", "file_count", "total_bytes", "digest"})
    if not isinstance(value, dict) or frozenset(value) != fields:
        raise VerificationError("deployed-shape-mismatch")
    if (
        type(value["allowed_files"]) is not tuple
        or value["allowed_files"] != scan.allowed_files
        or type(value["file_count"]) is not int
        or value["file_count"] != scan.file_count
        or type(value["total_bytes"]) is not int
        or value["total_bytes"] != scan.total_bytes
        or type(value["digest"]) is not str
        or value["digest"] != scan.digest
    ):
        raise VerificationError("deployed-shape-mismatch")


def scan_directory_twice(
    path: Path,
    *,
    expected_uid: int,
    expected_gid: int,
    expected_mode: int,
    deployed_validator: Callable[[Path], object] | None = None,
) -> DirectoryScan:
    _validate_directory_expectations(
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        expected_mode=expected_mode,
    )
    chain = _open_absolute_directory_chain(path)
    try:
        initial_directory_stat = chain.facts[-1]
        first = _scan_private_directory_once(
            chain.final_fd,
            initial_directory_stat,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            expected_mode=expected_mode,
        )
        _verify_directory_chain_bindings(chain)
        # This legacy pathname validator is a compatibility check only.  The
        # held-descriptor scans below remain the authority for every emitted
        # file fact; no claim is made that this call observed the same inode.
        if deployed_validator is None:
            deployed_shape = _validate_deployed_provider_home_shape(Path(path))
        else:
            deployed_shape = _validate_deployed_provider_home_shape(
                Path(path), deployed_validator
            )
        _require_deployed_shape_matches(first, deployed_shape)
        second = _scan_private_directory_once(
            chain.final_fd,
            initial_directory_stat,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            expected_mode=expected_mode,
        )
        final_directory_stat = os.fstat(chain.final_fd)
        if _stable_stat_fields(initial_directory_stat) != _stable_stat_fields(final_directory_stat):
            raise VerificationError("directory-changed-during-scan")
        if first != second:
            raise VerificationError("directory-scan-changed")
        _require_deployed_shape_matches(second, deployed_shape)
        _verify_directory_chain_bindings(chain)
        return first
    finally:
        chain.close()


def verify_provider_home(record: DeploymentRecord) -> dict[str, object]:
    if not isinstance(record, DeploymentRecord):
        raise VerificationError("deployment-record-required")
    _source_facts, deployed = _verify_deployed_source_once(record)
    if (
        record.client_uid != EXPECTED_UID
        or record.client_gid != EXPECTED_GID
        or record.supplementary_groups != ()
        or record.provider_home_allowed_files != ("auth.json",)
        or type(record.provider_home_file_count) is not int
        or record.provider_home_file_count != 1
        or type(record.provider_home_total_bytes) is not int
        or record.provider_home_total_bytes < 0
        or _SHA256_PATTERN.fullmatch(record.provider_home_digest) is None
    ):
        raise VerificationError("provider-home-record-mismatch")
    observed = scan_directory_twice(
        record.provider_home,
        expected_uid=EXPECTED_UID,
        expected_gid=EXPECTED_GID,
        expected_mode=0o700,
        deployed_validator=deployed.validate_provider_home_shape,
    )
    if (
        type(observed) is not DirectoryScan
        or observed.allowed_files != record.provider_home_allowed_files
        or observed.file_count != record.provider_home_file_count
        or observed.total_bytes != record.provider_home_total_bytes
        or observed.digest != record.provider_home_digest
        or len(observed.files) != 1
    ):
        raise VerificationError("provider-home-record-mismatch")
    credential = observed.files[0]
    if (
        observed.uid != EXPECTED_UID
        or observed.gid != EXPECTED_GID
        or observed.mode != 0o700
        or type(credential) is not FileFact
        or credential.name != "auth.json"
        or credential.uid != EXPECTED_UID
        or credential.gid != EXPECTED_GID
        or credential.mode != 0o600
        or credential.link_count != 1
        or type(credential.size) is not int
        or credential.size != record.provider_home_total_bytes
        or _SHA256_PATTERN.fullmatch(credential.digest) is None
    ):
        raise VerificationError("provider-home-observation-invalid")
    return {
        "record_type": "stage-d-provider-home-verification-v1",
        "status": "pass",
        "path": str(record.provider_home),
        "uid": EXPECTED_UID,
        "gid": EXPECTED_GID,
        "mode": "0700",
        "allowed_files": ["auth.json"],
        "file_count": observed.file_count,
        "total_bytes": observed.total_bytes,
        "digest": observed.digest,
        "credential_file": {
            "name": credential.name,
            "uid": credential.uid,
            "gid": credential.gid,
            "mode": "0600",
            "link_count": credential.link_count,
            "size": credential.size,
            "digest": credential.digest,
        },
        "credential_file_hashed": True,
        "credential_semantics_inspected": False,
        "credential_content_emitted": False,
    }


def verify_absent_target(
    parent: Path,
    target_name: str,
    *,
    expected_uid: int,
    expected_gid: int,
    expected_mode: int,
) -> dict[str, object]:
    if (
        not isinstance(target_name, str)
        or not target_name
        or target_name in (".", "..")
        or "/" in target_name
        or "\x00" in target_name
    ):
        raise VerificationError("target-name-invalid")
    _validate_directory_expectations(
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        expected_mode=expected_mode,
    )
    chain = _open_absolute_directory_chain(parent)
    try:
        initial_directory_stat = chain.facts[-1]
        _validate_private_directory(
            initial_directory_stat,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            expected_mode=expected_mode,
        )
        try:
            os.stat(target_name, dir_fd=chain.final_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        except OSError as error:
            raise VerificationError("target-stat-failed") from error
        else:
            raise VerificationError("target-present")
        final_directory_stat = os.fstat(chain.final_fd)
        if _stable_stat_fields(initial_directory_stat) != _stable_stat_fields(final_directory_stat):
            raise VerificationError("directory-changed-during-scan")
        _verify_directory_chain_bindings(chain)
        return {"target_name": target_name, "status": "absent"}
    finally:
        chain.close()


def _parse_decimal_fields(value: str, *, count: int) -> tuple[int, ...]:
    fields = value.split()
    if len(fields) != count or any(re.fullmatch(r"[0-9]+", field) is None for field in fields):
        raise VerificationError("proc-status-invalid")
    return tuple(int(field, 10) for field in fields)


def read_proc_status(text: str) -> ProcessStatus:
    if not isinstance(text, str):
        raise VerificationError("proc-status-invalid")

    selected: dict[str, str] = {}
    for line in text.splitlines():
        field, separator, value = line.partition(":")
        if not separator or field not in _PROCESS_STATUS_FIELDS:
            continue
        if field in selected:
            raise VerificationError("proc-status-invalid")
        selected[field] = value
    if set(selected) != set(_PROCESS_STATUS_FIELDS):
        raise VerificationError("proc-status-invalid")

    uids = _parse_decimal_fields(selected["Uid"], count=4)
    gids = _parse_decimal_fields(selected["Gid"], count=4)
    groups = _parse_decimal_fields(selected["Groups"], count=len(selected["Groups"].split()))
    capabilities: list[tuple[str, int]] = []
    for field in _CAPABILITY_FIELDS:
        encoded = selected[field].strip()
        if re.fullmatch(r"[0-9A-Fa-f]{16}", encoded) is None:
            raise VerificationError("proc-status-invalid")
        capabilities.append((field, int(encoded, 16)))
    no_new_privs_values = _parse_decimal_fields(selected["NoNewPrivs"], count=1)

    return ProcessStatus(
        uids=(uids[0], uids[1], uids[2], uids[3]),
        gids=(gids[0], gids[1], gids[2], gids[3]),
        groups=groups,
        capabilities=tuple(capabilities),
        no_new_privs=no_new_privs_values[0],
    )


def verify_process_contract(
    *,
    status_text: str,
    groups: list[int],
    cwd: Path,
    umask: int,
    environment: Mapping[str, str],
    expected: InputBinding,
) -> dict[str, object]:
    status = read_proc_status(status_text)
    identity_slots = ("real", "effective", "saved", "filesystem")
    for name, values, wanted in (
        ("uid", status.uids, expected.expected_uid),
        ("gid", status.gids, expected.expected_gid),
    ):
        for slot, value in zip(identity_slots, values, strict=True):
            if value != wanted:
                raise VerificationError(f"{name}-{slot}-mismatch")

    if status.groups or groups:
        raise VerificationError("groups-not-empty")
    capabilities = dict(status.capabilities)
    for field in _CAPABILITY_FIELDS:
        if capabilities[field] != 0:
            raise VerificationError(f"{field.lower()}-not-zero")
    if status.no_new_privs != 1:
        raise VerificationError("no-new-privs-not-one")
    if cwd != Path("/"):
        raise VerificationError("cwd-mismatch")
    if type(umask) is not int or umask != 0o077:
        raise VerificationError("umask-mismatch")

    expected_environment = dict(expected.expected_environment)
    missing = object()
    for key, value in expected_environment.items():
        if environment.get(key, missing) != value:
            error_key = key.lower().replace("_", "-")
            raise VerificationError(f"environment-{error_key}-mismatch")
    if set(environment) != set(expected_environment):
        raise VerificationError("environment-keys-mismatch")

    return {
        "uids": list(status.uids),
        "gids": list(status.gids),
        "groups": list(status.groups),
        "capabilities": capabilities,
        "no_new_privs": status.no_new_privs,
        "cwd": str(cwd),
        "umask": f"{umask:04o}",
        "environment": dict(environment),
    }


def verify_current_process_contract(
    *,
    expected: InputBinding,
    status_path: Path = Path("/proc/self/status"),
    getgroups: Callable[[], list[int]] = os.getgroups,
    getcwd: Callable[[], str] = os.getcwd,
    environment: Mapping[str, str] | None = None,
    umask_function: Callable[[int], int] = os.umask,
) -> dict[str, object]:
    status_text = status_path.read_text(encoding="ascii")
    groups = getgroups()
    cwd = Path(getcwd())
    exact_environment = dict(os.environ if environment is None else environment)
    observed_umask = umask_function(0)
    try:
        return verify_process_contract(
            status_text=status_text,
            groups=groups,
            cwd=cwd,
            umask=observed_umask,
            environment=exact_environment,
            expected=expected,
        )
    finally:
        umask_function(observed_umask)


def _read_netns_inode(path: Path) -> int:
    try:
        target = os.readlink(path)
    except OSError as error:
        raise VerificationError("network-namespace-invalid") from error
    match = _NETNS_LINK_PATTERN.fullmatch(target)
    if match is None:
        raise VerificationError("network-namespace-invalid")
    return int(match.group(1), 10)


def _read_network_interfaces(path: Path) -> list[str]:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeError) as error:
        raise VerificationError("network-interfaces-invalid") from error
    header_parts = tuple(
        tuple(tuple(part.split()) for part in line.split("|")) for line in lines[:2]
    )
    if header_parts != _PROC_NET_DEV_HEADER_PARTS:
        raise VerificationError("network-interfaces-invalid")
    interfaces: list[str] = []
    for line in lines[2:]:
        name, separator, facts = line.partition(":")
        name = name.strip()
        counters = facts.split()
        if (
            not separator
            or _NETWORK_INTERFACE_PATTERN.fullmatch(name) is None
            or name in interfaces
            or len(counters) != 16
            or any(re.fullmatch(r"[0-9]+", counter) is None for counter in counters)
        ):
            raise VerificationError("network-interfaces-invalid")
        interfaces.append(name)
    return sorted(interfaces)


def _read_ipv4_external_routes(path: Path) -> list[str]:
    try:
        contents = path.read_text(encoding="ascii")
    except (OSError, UnicodeError) as error:
        raise VerificationError("ipv4-routes-invalid") from error
    if not contents.strip():
        return []
    lines = contents.splitlines()
    if not lines or tuple(lines[0].split()) != _PROC_NET_ROUTE_HEADER_TOKENS:
        raise VerificationError("ipv4-routes-invalid")
    patterns = (
        _NETWORK_INTERFACE_PATTERN,
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        re.compile(r"[0-9A-Fa-f]{4}\Z"),
        re.compile(r"[0-9]+\Z"),
        re.compile(r"[0-9]+\Z"),
        re.compile(r"[0-9]+\Z"),
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        re.compile(r"[0-9]+\Z"),
        re.compile(r"[0-9]+\Z"),
        re.compile(r"[0-9]+\Z"),
    )
    external: list[str] = []
    for line in lines[1:]:
        fields = line.split()
        if len(fields) != len(patterns) or any(
            pattern.fullmatch(field) is None for pattern, field in zip(patterns, fields, strict=True)
        ):
            raise VerificationError("ipv4-routes-invalid")
        interface, destination = fields[0], fields[1]
        is_loopback = interface == "lo" and (int(destination, 16) & 0xFF) == 127
        if not is_loopback:
            external.append(line)
    return external


def _read_ipv6_external_routes(path: Path) -> list[str]:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeError) as error:
        raise VerificationError("ipv6-routes-invalid") from error
    patterns = (
        re.compile(r"[0-9A-Fa-f]{32}\Z"),
        re.compile(r"[0-9A-Fa-f]{2}\Z"),
        re.compile(r"[0-9A-Fa-f]{32}\Z"),
        re.compile(r"[0-9A-Fa-f]{2}\Z"),
        re.compile(r"[0-9A-Fa-f]{32}\Z"),
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        re.compile(r"[0-9A-Fa-f]{8}\Z"),
        _NETWORK_INTERFACE_PATTERN,
    )
    external: list[str] = []
    for line in lines:
        fields = line.split()
        if len(fields) != len(patterns) or any(
            pattern.fullmatch(field) is None for pattern, field in zip(patterns, fields, strict=True)
        ):
            raise VerificationError("ipv6-routes-invalid")
        destination, prefix_length, flags, interface = fields[0], fields[1], fields[8], fields[9]
        if int(flags, 16) & 0x200:
            continue
        is_loopback = (
            interface == "lo"
            and destination.lower() == "00000000000000000000000000000001"
            and prefix_length.lower() == "80"
        )
        if not is_loopback:
            external.append(line)
    return external


def read_network_namespace_facts(proc_root: Path = Path("/proc")) -> dict[str, object]:
    child_inode = _read_netns_inode(proc_root / "self/ns/net")

    interfaces = _read_network_interfaces(proc_root / "net/dev")
    if interfaces != ["lo"]:
        raise VerificationError("network-interfaces-invalid")
    ipv4_external_routes = _read_ipv4_external_routes(proc_root / "net/route")
    if ipv4_external_routes:
        raise VerificationError("ipv4-external-routes-present")
    ipv6_external_routes = _read_ipv6_external_routes(proc_root / "net/ipv6_route")
    if ipv6_external_routes:
        raise VerificationError("ipv6-external-routes-present")

    return {
        "netns_inode": child_inode,
        "interfaces": interfaces,
        "ipv4_external_routes": ipv4_external_routes,
        "ipv6_external_routes": ipv6_external_routes,
    }


def verify_network_namespace_contract(
    *, facts: dict[str, object], expected: InputBinding
) -> dict[str, object]:
    if type(facts) is not dict or frozenset(facts) != _NETWORK_FACT_FIELDS:
        raise VerificationError("network-facts-invalid")
    netns_inode = facts["netns_inode"]
    if type(netns_inode) is not int or netns_inode <= 0:
        raise VerificationError("network-facts-invalid")
    if facts["interfaces"] != ["lo"]:
        raise VerificationError("network-interfaces-invalid")
    if facts["ipv4_external_routes"] != []:
        raise VerificationError("ipv4-external-routes-present")
    if facts["ipv6_external_routes"] != []:
        raise VerificationError("ipv6-external-routes-present")
    if netns_inode == expected.parent_netns_inode:
        raise VerificationError("network-namespace-not-isolated")
    return {
        "netns_inode": netns_inode,
        "interfaces": ["lo"],
        "ipv4_external_routes": [],
        "ipv6_external_routes": [],
    }


_socket_audit_hook_installed = False


def _socket_audit_hook(event: str, args: tuple[object, ...]) -> None:
    if event != "socket.__new__" or len(args) < 2:
        return
    family = args[1]
    if family != socket.AF_UNIX:
        raise VerificationError("network-family-forbidden")


def install_socket_audit_hook() -> None:
    global _socket_audit_hook_installed
    if not _socket_audit_hook_installed:
        sys.addaudithook(_socket_audit_hook)
        _socket_audit_hook_installed = True


def canonical_json_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def sha256_digest(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


_AUTHORITY_RAW_PROBE_FIELDS = frozenset(
    {"status", "authority_id", "algorithm", "key_id", "ledger_head", "ready", "append_only"}
)


def closed_authority_projection(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or frozenset(value) != _AUTHORITY_RAW_PROBE_FIELDS:
        raise VerificationError("authority-probe-fields-invalid")
    if type(value["status"]) is not str or value["status"] != "ok":
        raise VerificationError("authority-probe-status-invalid")
    if (
        type(value["authority_id"]) is not str
        or value["authority_id"] != "ghb-completion-authority-v1"
    ):
        raise VerificationError("authority-probe-identity-invalid")
    if (
        type(value["algorithm"]) is not str
        or value["algorithm"] != "external-hmac-sha256-v1"
    ):
        raise VerificationError("authority-probe-algorithm-invalid")
    if type(value["key_id"]) is not str or _SHA256_PATTERN.fullmatch(value["key_id"]) is None:
        raise VerificationError("authority-probe-key-id-invalid")
    if (
        type(value["ledger_head"]) is not str
        or _SHA256_PATTERN.fullmatch(value["ledger_head"]) is None
    ):
        raise VerificationError("authority-probe-ledger-head-invalid")
    if value["ready"] is not True:
        raise VerificationError("authority-probe-not-ready")
    if value["append_only"] is not True:
        raise VerificationError("authority-probe-not-append-only")
    return {
        "status": "ok",
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "key_id": value["key_id"],
        "ledger_head": value["ledger_head"],
        "ready": True,
        "append_only": True,
    }


def verify_authority(record: DeploymentRecord) -> dict[str, object]:
    if not isinstance(record, DeploymentRecord):
        raise VerificationError("deployment-record-required")
    if not _socket_audit_hook_installed:
        raise VerificationError("socket-audit-hook-required")
    _source_facts, deployed = _verify_deployed_source_once(record)
    if (
        record.client_uid != EXPECTED_UID
        or record.client_gid != EXPECTED_GID
        or record.supplementary_groups != ()
        or record.termination_root != TERMINATION_ROOT
    ):
        raise VerificationError("authority-record-mismatch")
    try:
        observed_root = deployed.authority_root()
    except VerificationError:
        raise
    except Exception as error:
        raise VerificationError("authority-root-unavailable") from error
    if not isinstance(observed_root, Path) or observed_root != record.termination_root:
        raise VerificationError("authority-root-mismatch")
    try:
        authority = deployed.get_completion_authority()
        probe_details = getattr(authority, "probe_details", None)
        if not callable(probe_details):
            raise VerificationError("authority-probe-unavailable")
        raw_probe = probe_details()
    except VerificationError:
        raise
    except Exception as error:
        raise VerificationError("authority-probe-failed") from error
    raw = closed_authority_projection(raw_probe)
    projection: dict[str, object] = {
        "record_type": "stage-d-private-authority-probe-v1",
        "status": "pass",
        "authority_root": str(record.termination_root),
        "authority_id": raw["authority_id"],
        "algorithm": raw["algorithm"],
        "key_id": raw["key_id"],
        "ledger_head": raw["ledger_head"],
        "ready": raw["ready"],
        "append_only": raw["append_only"],
        "client_uid": record.client_uid,
        "client_gid": record.client_gid,
        "supplementary_groups": list(record.supplementary_groups),
        "provider_calls": 0,
    }
    return {
        **projection,
        "authority_probe_digest": sha256_digest(canonical_json_bytes(projection)),
    }


def _closed_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise VerificationError("duplicate-json-key")
        value[key] = item
    return value


def _reject_json_constant(_value: str) -> object:
    raise VerificationError("json-invalid")


def _parse_finite_json_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise VerificationError("json-invalid")
    return parsed


def _decode_json_object(data: bytes) -> dict[str, object]:
    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_closed_json_object,
            parse_constant=_reject_json_constant,
            parse_float=_parse_finite_json_float,
        )
    except VerificationError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise VerificationError("json-invalid") from error
    if not isinstance(value, dict):
        raise VerificationError("json-object-required")
    return value


def read_exact_json_fd(fd: int, *, maximum_bytes: int) -> dict[str, object]:
    if isinstance(maximum_bytes, bool) or not isinstance(maximum_bytes, int) or maximum_bytes <= 0:
        raise VerificationError("maximum-bytes-invalid")

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = os.read(fd, min(65536, maximum_bytes - total + 1))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > maximum_bytes:
            raise VerificationError("input-too-large")

    return _decode_json_object(b"".join(chunks))


def _require_sha256(value: object, *, error_code: str) -> str:
    if not isinstance(value, str) or _SHA256_PATTERN.fullmatch(value) is None:
        raise VerificationError(error_code)
    return value


def _require_absolute_path(value: object, *, error_code: str) -> Path:
    if not isinstance(value, str) or not value or "\x00" in value or value.startswith("//"):
        raise VerificationError(error_code)
    path = Path(value)
    if not path.is_absolute() or path.as_posix() != value or ".." in path.parts:
        raise VerificationError(error_code)
    return path


def parse_input_binding(value: object) -> InputBinding:
    if not isinstance(value, dict):
        raise VerificationError("binding-object-required")
    if frozenset(value) != _INPUT_BINDING_FIELDS:
        raise VerificationError("binding-fields-invalid")
    if value["record_type"] != INPUT_BINDING_RECORD_TYPE:
        raise VerificationError("binding-record-type-invalid")

    run_id = value["run_id"]
    if not isinstance(run_id, str) or _RUN_ID_PATTERN.fullmatch(run_id) is None:
        raise VerificationError("run-id-invalid")

    started_at_utc = value["started_at_utc"]
    if not isinstance(started_at_utc, str) or _UTC_TIMESTAMP_PATTERN.fullmatch(started_at_utc) is None:
        raise VerificationError("started-at-utc-invalid")
    try:
        datetime.strptime(started_at_utc, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise VerificationError("started-at-utc-invalid") from error

    review_record_digest = _require_sha256(
        value["review_record_digest"], error_code="review-record-digest-invalid"
    )
    runner_digest = _require_sha256(value["runner_digest"], error_code="runner-digest-invalid")
    verifier_digest = _require_sha256(value["verifier_digest"], error_code="verifier-digest-invalid")

    deployment_record_path = _require_absolute_path(
        value["deployment_record_path"], error_code="deployment-record-path-invalid"
    )
    source_root = _require_absolute_path(value["source_root"], error_code="source-root-invalid")
    if source_root != SOURCE_ROOT:
        raise VerificationError("source-root-mismatch")

    fixed_values = (
        ("runtime_commit", RUNTIME_COMMIT),
        ("source_digest", SOURCE_DIGEST),
        ("deployment_record_digest", DEPLOYMENT_RECORD_DIGEST),
        ("binding_set_digest", BINDING_SET_DIGEST),
        ("exact_argv_digest", EXACT_ARGV_DIGEST),
    )
    for field, expected in fixed_values:
        if value[field] != expected:
            raise VerificationError(f"{field.replace('_', '-')}-mismatch")

    parent_netns_inode = value["parent_netns_inode"]
    if isinstance(parent_netns_inode, bool) or not isinstance(parent_netns_inode, int) or parent_netns_inode <= 0:
        raise VerificationError("parent-netns-inode-invalid")
    if type(value["expected_uid"]) is not int or value["expected_uid"] != EXPECTED_UID:
        raise VerificationError("expected-uid-mismatch")
    if type(value["expected_gid"]) is not int or value["expected_gid"] != EXPECTED_GID:
        raise VerificationError("expected-gid-mismatch")

    expected_environment = value["expected_environment"]
    if not isinstance(expected_environment, dict):
        raise VerificationError("expected-environment-invalid")
    if any(not isinstance(key, str) or not isinstance(item, str) for key, item in expected_environment.items()):
        raise VerificationError("expected-environment-invalid")
    normalized_environment = tuple(sorted(expected_environment.items()))
    if normalized_environment != EXPECTED_ENVIRONMENT:
        raise VerificationError("expected-environment-invalid")

    return InputBinding(
        run_id=run_id,
        started_at_utc=started_at_utc,
        review_record_digest=review_record_digest,
        runner_digest=runner_digest,
        verifier_digest=verifier_digest,
        deployment_record_path=deployment_record_path,
        source_root=source_root,
        parent_netns_inode=parent_netns_inode,
        expected_uid=EXPECTED_UID,
        expected_gid=EXPECTED_GID,
        expected_environment=normalized_environment,
    )


def _require_mapping_fields(value: object, fields: frozenset[str], *, context: str) -> dict[str, object]:
    if not isinstance(value, dict) or frozenset(value) != fields:
        raise VerificationError(f"{context}-fields-invalid")
    return value


def _closed_equal(actual: object, expected: object) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return frozenset(actual) == frozenset(expected) and all(
            _closed_equal(actual[key], item) for key, item in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _closed_equal(actual_item, expected_item)
            for actual_item, expected_item in zip(actual, expected)
        )
    return actual == expected


def _require_value(actual: object, expected: object, *, error_code: str) -> None:
    if not _closed_equal(actual, expected):
        raise VerificationError(error_code)


def _require_utc_timestamp(value: object, *, error_code: str) -> str:
    if not isinstance(value, str) or _UTC_TIMESTAMP_PATTERN.fullmatch(value) is None:
        raise VerificationError(error_code)
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise VerificationError(error_code) from error
    return value


def _parse_state_root(value: object, *, context: str, expected_path: Path) -> Path:
    root = _require_mapping_fields(value, _STATE_ROOT_FIELDS, context=context)
    path = _require_absolute_path(root["path"], error_code=f"{context}-path-mismatch")
    if path != expected_path:
        raise VerificationError(f"{context}-path-mismatch")
    if type(root["uid"]) is not int or root["uid"] != EXPECTED_UID:
        raise VerificationError(f"{context}-uid-mismatch")
    if type(root["gid"]) is not int or root["gid"] != EXPECTED_GID:
        raise VerificationError(f"{context}-gid-mismatch")
    if type(root["mode"]) is not str or root["mode"] != "0700":
        raise VerificationError(f"{context}-mode-mismatch")
    return path


def parse_deployment_record(value: object) -> DeploymentRecord:
    if not isinstance(value, dict):
        raise VerificationError("deployment-record-object-required")
    record = _require_mapping_fields(value, _DEPLOYMENT_RECORD_FIELDS, context="deployment-record")

    if record["record_type"] != DEPLOYMENT_RECORD_TYPE:
        raise VerificationError("deployment-record-type-invalid")
    if type(record["schema_version"]) is not int or record["schema_version"] != 1:
        raise VerificationError("deployment-schema-version-invalid")
    if record["status"] != "prepared-not-authorized":
        raise VerificationError("deployment-status-invalid")
    _require_utc_timestamp(record["observed_at_utc"], error_code="deployment-observed-at-utc-invalid")
    if record["generation"] != GENERATION:
        raise VerificationError("deployment-generation-invalid")
    if record["runbook"] != RUNBOOK:
        raise VerificationError("deployment-runbook-invalid")

    identity = _require_mapping_fields(
        record["client_identity"], _CLIENT_IDENTITY_FIELDS, context="client-identity"
    )
    if type(identity["uid"]) is not int or identity["uid"] != EXPECTED_UID:
        raise VerificationError("client-uid-mismatch")
    if type(identity["gid"]) is not int or identity["gid"] != EXPECTED_GID:
        raise VerificationError("client-gid-mismatch")
    if type(identity["supplementary_groups"]) is not list or identity["supplementary_groups"]:
        raise VerificationError("client-groups-mismatch")

    source = _require_mapping_fields(record["source"], _SOURCE_FIELDS, context="source")
    if source["runtime_commit"] != RUNTIME_COMMIT:
        raise VerificationError("source-runtime-commit-mismatch")
    if source["stage_d_source_digest"] != SOURCE_DIGEST:
        raise VerificationError("source-digest-mismatch")
    source_root = _require_absolute_path(source["path"], error_code="source-path-mismatch")
    if source_root != SOURCE_ROOT:
        raise VerificationError("source-path-mismatch")
    if type(source["uid"]) is not int or source["uid"] != 0:
        raise VerificationError("source-uid-invalid")
    if type(source["gid"]) is not int or source["gid"] != 0:
        raise VerificationError("source-gid-invalid")
    if type(source["mode"]) is not str or source["mode"] != "0555":
        raise VerificationError("source-mode-invalid")
    _require_value(source["recursive_write_bits"], "none", error_code="deployment-record-value-invalid")
    if source["git_head"] != RUNTIME_COMMIT:
        raise VerificationError("source-git-head-mismatch")
    if type(source["git_status"]) is not str or source["git_status"] != "clean":
        raise VerificationError("source-git-status-invalid")
    if type(source["git_remote_count"]) is not int or source["git_remote_count"] != 0:
        raise VerificationError("source-git-remote-count-invalid")

    runtime = _require_mapping_fields(record["runtime"], _RUNTIME_FIELDS, context="runtime")
    node = _require_mapping_fields(runtime["node"], _RUNTIME_NODE_FIELDS, context="runtime-node")
    outer = _require_mapping_fields(
        runtime["outer_executable"], _RUNTIME_EXECUTABLE_FIELDS, context="runtime-outer-executable"
    )
    codex = _require_mapping_fields(
        runtime["codex_cli"], _RUNTIME_EXECUTABLE_FIELDS | {"version"}, context="runtime-codex-cli"
    )
    expected_node = {
        "path": str(NODE_ROOT), "version": "v22.22.2", "uid": 0, "gid": 0,
        "mode": "0555", "recursive_write_bits": "none",
    }
    expected_outer = {
        "path": str(OUTER_EXECUTABLE), "digest": OUTER_EXECUTABLE_DIGEST, "uid": 0, "gid": 0,
        "mode": "0755", "link_count": 1, "file_type": "regular",
    }
    expected_codex = {
        "path": str(CODEX_EXECUTABLE), "version": "0.146.0", "digest": CODEX_BINARY_DIGEST,
        "uid": 0, "gid": 0, "mode": "0555", "link_count": 1, "file_type": "regular",
    }
    _require_value(node, expected_node, error_code="deployment-record-value-invalid")
    _require_value(outer, expected_outer, error_code="deployment-record-value-invalid")
    _require_value(codex, expected_codex, error_code="deployment-record-value-invalid")

    home = _require_mapping_fields(record["provider_home"], _PROVIDER_HOME_FIELDS, context="provider-home")
    provider_home = _require_absolute_path(home["path"], error_code="deployment-record-value-invalid")
    if type(home["uid"]) is not int or home["uid"] != EXPECTED_UID:
        raise VerificationError("provider-home-uid-mismatch")
    if type(home["gid"]) is not int or home["gid"] != EXPECTED_GID:
        raise VerificationError("provider-home-gid-mismatch")
    if type(home["mode"]) is not str or home["mode"] != "0700":
        raise VerificationError("provider-home-mode-mismatch")
    expected_home_values = {
        "path": str(PROVIDER_HOME),
        "allowed_files": ["auth.json"],
        "file_count": 1,
        "total_bytes": 4344,
        "digest": CODEX_HOME_DIGEST,
        "credential_content_in_record": False,
        "credential_content_emitted": False,
    }
    for field, expected in expected_home_values.items():
        _require_value(home[field], expected, error_code="deployment-record-value-invalid")

    if type(record["exact_argv"]) is not list or not _closed_equal(record["exact_argv"], list(EXACT_ARGV)):
        raise VerificationError("exact-argv-mismatch")
    if record["exact_argv_digest"] != EXACT_ARGV_DIGEST:
        raise VerificationError("exact-argv-digest-mismatch")
    if sha256_digest(canonical_json_bytes(record["exact_argv"])) != EXACT_ARGV_DIGEST:
        raise VerificationError("exact-argv-digest-mismatch")
    _require_value(
        record["exact_argv_digest_algorithm"], EXACT_ARGV_DIGEST_ALGORITHM,
        error_code="deployment-record-value-invalid",
    )
    _require_value(record["exact_argv_validation"], "pass-not-executed", error_code="deployment-record-value-invalid")

    binding_set = _require_mapping_fields(record["binding_set"], _BINDING_SET_FIELDS, context="binding-set")
    expected_binding_set = {
        "codex_binary_digest": CODEX_BINARY_DIGEST,
        "codex_home_digest": CODEX_HOME_DIGEST,
        "configuration_contract_digest": CONFIGURATION_CONTRACT_DIGEST,
        "exact_argv_digest": EXACT_ARGV_DIGEST,
        "outer_executable_digest": OUTER_EXECUTABLE_DIGEST,
        "runtime_commit": RUNTIME_COMMIT,
        "stage_d_source_digest": SOURCE_DIGEST,
    }
    binding_error_names = {
        "codex_binary_digest": "binding-set-codex-binary-digest-mismatch",
        "codex_home_digest": "binding-set-codex-home-digest-mismatch",
        "configuration_contract_digest": "binding-set-configuration-contract-digest-mismatch",
        "exact_argv_digest": "binding-set-exact-argv-digest-mismatch",
        "outer_executable_digest": "binding-set-outer-executable-digest-mismatch",
        "runtime_commit": "binding-set-runtime-commit-mismatch",
        "stage_d_source_digest": "binding-set-source-digest-mismatch",
    }
    for field, expected in expected_binding_set.items():
        _require_value(binding_set[field], expected, error_code=binding_error_names[field])
    if record["binding_set_digest"] != BINDING_SET_DIGEST:
        raise VerificationError("binding-set-digest-mismatch")
    if sha256_digest(canonical_json_bytes(binding_set)) != BINDING_SET_DIGEST:
        raise VerificationError("binding-set-digest-mismatch")
    _require_value(
        record["binding_set_digest_algorithm"], BINDING_SET_DIGEST_ALGORITHM,
        error_code="deployment-record-value-invalid",
    )

    host = _require_mapping_fields(
        record["host_runtime_validation"], _HOST_RUNTIME_VALIDATION_FIELDS, context="host-runtime-validation"
    )
    if host["status"] != "pass":
        raise VerificationError("host-runtime-status-invalid")
    _require_value(host["materials_preview_digest"], MATERIALS_PREVIEW_DIGEST, error_code="deployment-record-value-invalid")
    if host["materials_status"] != "prepared-not-authorized":
        raise VerificationError("materials-status-invalid")
    if type(host["provider_calls"]) is not int or host["provider_calls"] != 0:
        raise VerificationError("host-provider-calls-invalid")

    roots = _require_mapping_fields(record["state_roots"], _STATE_ROOTS_FIELDS, context="state-roots")
    client_state_parent = _parse_state_root(
        roots["client_state_parent"], context="client-state-parent", expected_path=CLIENT_STATE_PARENT
    )
    termination_root = _parse_state_root(
        roots["termination_root"], context="termination-root", expected_path=TERMINATION_ROOT
    )
    replay_root = _parse_state_root(roots["replay_root"], context="replay-root", expected_path=REPLAY_ROOT)
    canary_parent = _parse_state_root(
        roots["canary_parent"], context="canary-parent", expected_path=CANARY_PARENT
    )
    if termination_root.parent != client_state_parent:
        raise VerificationError("termination-root-path-mismatch")

    future = _require_mapping_fields(
        record["future_single_use_paths"], _FUTURE_SINGLE_USE_PATH_FIELDS, context="future-single-use-paths"
    )
    replay_registry_path = _require_absolute_path(
        future["replay_registry_path"], error_code="replay-registry-path-invalid"
    )
    if replay_registry_path != REPLAY_REGISTRY_PATH or replay_registry_path.parent != replay_root:
        raise VerificationError("replay-registry-path-invalid")
    canary_root = _require_absolute_path(future["canary_root"], error_code="canary-root-invalid")
    if canary_root != CANARY_ROOT or canary_root.parent != canary_parent:
        raise VerificationError("canary-root-invalid")
    if future["replay_registry_exists"] is not False:
        raise VerificationError("replay-registry-exists")
    if future["canary_root_exists"] is not False:
        raise VerificationError("canary-root-exists")

    authority = _require_mapping_fields(
        record["completion_authority_probe"],
        _COMPLETION_AUTHORITY_PROBE_FIELDS,
        context="completion-authority-probe",
    )
    if authority["status"] != "pass":
        raise VerificationError("authority-probe-status-invalid")
    if authority["authority_root"] != str(termination_root):
        raise VerificationError("authority-root-mismatch")
    if type(authority["client_uid"]) is not int or authority["client_uid"] != EXPECTED_UID:
        raise VerificationError("authority-client-uid-mismatch")
    if type(authority["client_gid"]) is not int or authority["client_gid"] != EXPECTED_GID:
        raise VerificationError("authority-client-gid-mismatch")
    if type(authority["supplementary_groups"]) is not list or authority["supplementary_groups"]:
        raise VerificationError("authority-groups-mismatch")
    if type(authority["provider_calls"]) is not int or authority["provider_calls"] != 0:
        raise VerificationError("authority-provider-calls-invalid")

    gate = _require_mapping_fields(record["gate_state"], _GATE_STATE_FIELDS, context="gate-state")
    if gate["permit_issued"] is not False:
        raise VerificationError("gate-permit-issued")
    if gate["user_authorized"] is not False:
        raise VerificationError("gate-user-authorized")
    if type(gate["provider_calls"]) is not int or gate["provider_calls"] != 0:
        raise VerificationError("gate-provider-calls-invalid")
    for field in ("canary", "screen", "formal"):
        if gate[field] != "blocked":
            raise VerificationError(f"gate-{field}-not-blocked")
    if gate["current_head_source_bound_review"] != "required":
        raise VerificationError("gate-source-review-not-required")
    if gate["fresh_authority_attestation"] != "required":
        raise VerificationError("gate-attestation-not-required")
    if gate["fresh_user_canary_approval"] != "required":
        raise VerificationError("gate-canary-approval-not-required")

    return DeploymentRecord(
        runtime_commit=RUNTIME_COMMIT,
        source_digest=SOURCE_DIGEST,
        binding_set_digest=BINDING_SET_DIGEST,
        exact_argv_digest=EXACT_ARGV_DIGEST,
        client_uid=EXPECTED_UID,
        client_gid=EXPECTED_GID,
        supplementary_groups=(),
        source_root=source_root,
        provider_home=provider_home,
        provider_home_digest=CODEX_HOME_DIGEST,
        provider_home_allowed_files=("auth.json",),
        provider_home_file_count=1,
        provider_home_total_bytes=4344,
        termination_root=termination_root,
        replay_root=replay_root,
        replay_registry_path=replay_registry_path,
        canary_parent=canary_parent,
        canary_root=canary_root,
    )


def verify_termination_root(
    path: Path, *, expected_uid: int, expected_gid: int, expected_mode: int
) -> dict[str, object]:
    _validate_directory_expectations(
        expected_uid=expected_uid,
        expected_gid=expected_gid,
        expected_mode=expected_mode,
    )
    chain = _open_absolute_directory_chain(path)
    try:
        initial = chain.facts[-1]
        _validate_private_directory(
            initial,
            expected_uid=expected_uid,
            expected_gid=expected_gid,
            expected_mode=expected_mode,
        )
        final = os.fstat(chain.final_fd)
        if _stable_stat_fields(initial) != _stable_stat_fields(final):
            raise VerificationError("directory-changed-during-scan")
        _verify_directory_chain_bindings(chain)
        return {
            "path": str(path),
            "device": final.st_dev,
            "inode": final.st_ino,
            "uid": final.st_uid,
            "gid": final.st_gid,
            "mode": f"{stat.S_IMODE(final.st_mode):04o}",
        }
    finally:
        chain.close()


def _require_fact(value: object, fields: frozenset[str], *, code: str) -> dict[str, object]:
    if type(value) is not dict or frozenset(value) != fields:
        raise VerificationError(code)
    return value


def _canonical_fact_digest(value: object) -> str:
    return sha256_digest(canonical_json_bytes(value))


def _check_result(
    check_id: str, source_kind: str, source_digest: str, result: dict[str, object]
) -> dict[str, object]:
    if _SHA256_PATTERN.fullmatch(source_digest) is None:
        raise VerificationError(f"{check_id}-source-digest-invalid")
    return {
        "check_id": check_id,
        "source_kind": source_kind,
        "source_digest": source_digest,
        "result": result,
    }


def _sanitize_process_fact(value: object, binding: InputBinding) -> dict[str, object]:
    fields = frozenset(
        {
            "uids", "gids", "groups", "capabilities", "no_new_privs", "cwd", "umask",
            "environment",
        }
    )
    fact = _require_fact(value, fields, code="process-facts-invalid")
    expected_capabilities = {field: 0 for field in _CAPABILITY_FIELDS}
    expected = {
        "uids": [binding.expected_uid] * 4,
        "gids": [binding.expected_gid] * 4,
        "groups": [],
        "capabilities": expected_capabilities,
        "no_new_privs": 1,
        "cwd": "/",
        "umask": "0077",
        "environment": dict(binding.expected_environment),
    }
    if not _closed_equal(fact, expected):
        raise VerificationError("process-facts-invalid")
    return expected


def _sanitize_network_fact(value: object, binding: InputBinding) -> dict[str, object]:
    fact = _require_fact(value, _NETWORK_FACT_FIELDS, code="network-facts-invalid")
    inode = fact["netns_inode"]
    if type(inode) is not int or inode <= 0 or inode == binding.parent_netns_inode:
        raise VerificationError("network-facts-invalid")
    expected = {
        "netns_inode": inode,
        "interfaces": ["lo"],
        "ipv4_external_routes": [],
        "ipv6_external_routes": [],
    }
    if not _closed_equal(fact, expected):
        raise VerificationError("network-facts-invalid")
    return expected


def _sanitize_verifier_fact(value: object, binding: InputBinding) -> dict[str, object]:
    if type(value) is not VerifierFileFact:
        raise VerificationError("verifier-file-fact-invalid")
    if (
        type(value.device) is not int
        or value.device < 0
        or type(value.inode) is not int
        or value.inode <= 0
        or type(value.mode) is not int
        or not stat.S_ISREG(value.mode)
        or stat.S_IMODE(value.mode) & 0o333
        or not stat.S_IMODE(value.mode) & 0o400
        or type(value.uid) is not int
        or value.uid != 0
        or type(value.gid) is not int
        or value.gid != 0
        or type(value.link_count) is not int
        or value.link_count != 1
        or type(value.size) is not int
        or value.size < 0
        or type(value.mtime_ns) is not int
        or type(value.ctime_ns) is not int
        or value.digest != binding.verifier_digest
        or value.access_mode != "read-only"
    ):
        raise VerificationError("verifier-binding-mismatch")
    return {
        "device": value.device,
        "inode": value.inode,
        "mode": f"{stat.S_IMODE(value.mode):04o}",
        "uid": value.uid,
        "gid": value.gid,
        "link_count": value.link_count,
        "size": value.size,
        "mtime_ns": value.mtime_ns,
        "ctime_ns": value.ctime_ns,
        "digest": value.digest,
        "access_mode": value.access_mode,
    }


def _sanitize_deployed_source_fact(
    value: object, binding: InputBinding, record: DeploymentRecord
) -> dict[str, object]:
    fields = frozenset(
        {
            "record_type", "path", "runtime_commit", "git_head", "git_status",
            "git_remote_count", "stage_d_source_digest",
        }
    )
    fact = _require_fact(value, fields, code="deployed-source-facts-invalid")
    expected = {
        "record_type": "stage-d-deployed-source-verification-v1",
        "path": str(record.source_root),
        "runtime_commit": record.runtime_commit,
        "git_head": record.runtime_commit,
        "git_status": "clean",
        "git_remote_count": 0,
        "stage_d_source_digest": record.source_digest,
    }
    if record.source_root != binding.source_root or not _closed_equal(fact, expected):
        raise VerificationError("deployed-source-facts-invalid")
    return expected


def _sanitize_provider_home_fact(value: object, record: DeploymentRecord) -> dict[str, object]:
    fields = frozenset(
        {
            "record_type", "path", "uid", "gid", "mode", "allowed_files", "file_count",
            "total_bytes", "digest", "credential_file", "credential_file_hashed",
            "credential_semantics_inspected", "credential_content_emitted",
        }
    )
    fact = _require_fact(value, fields, code="provider-home-facts-invalid")
    credential_fields = frozenset(
        {"name", "uid", "gid", "mode", "link_count", "size", "digest"}
    )
    credential = _require_fact(
        fact["credential_file"], credential_fields, code="provider-home-facts-invalid"
    )
    if (
        type(credential["digest"]) is not str
        or _SHA256_PATTERN.fullmatch(credential["digest"]) is None
    ):
        raise VerificationError("provider-home-facts-invalid")
    expected_credential = {
        "name": "auth.json",
        "uid": record.client_uid,
        "gid": record.client_gid,
        "mode": "0600",
        "link_count": 1,
        "size": record.provider_home_total_bytes,
        "digest": credential["digest"],
    }
    digest = hashlib.sha256()
    for item in (
        expected_credential["name"],
        expected_credential["digest"],
        str(expected_credential["size"]),
    ):
        digest.update(item.encode("ascii"))
        digest.update(b"\0")
    observed_home_digest = f"sha256:{digest.hexdigest()}"
    expected = {
        "record_type": "stage-d-provider-home-verification-v1",
        "path": str(record.provider_home),
        "uid": record.client_uid,
        "gid": record.client_gid,
        "mode": "0700",
        "allowed_files": list(record.provider_home_allowed_files),
        "file_count": record.provider_home_file_count,
        "total_bytes": record.provider_home_total_bytes,
        "digest": observed_home_digest,
        "credential_file": expected_credential,
        "credential_file_hashed": True,
        "credential_semantics_inspected": False,
        "credential_content_emitted": False,
    }
    if observed_home_digest != record.provider_home_digest or not _closed_equal(fact, expected):
        raise VerificationError("provider-home-facts-invalid")
    return expected


def _sanitize_termination_fact(value: object, record: DeploymentRecord) -> dict[str, object]:
    fields = frozenset({"path", "device", "inode", "uid", "gid", "mode"})
    fact = _require_fact(value, fields, code="termination-root-facts-invalid")
    if (
        fact["path"] != str(record.termination_root)
        or type(fact["device"]) is not int
        or fact["device"] < 0
        or type(fact["inode"]) is not int
        or fact["inode"] <= 0
        or type(fact["uid"]) is not int
        or fact["uid"] != record.client_uid
        or type(fact["gid"]) is not int
        or fact["gid"] != record.client_gid
        or fact["mode"] != "0700"
    ):
        raise VerificationError("termination-root-facts-invalid")
    return dict(fact)


def _sanitize_authority_fact(value: object, record: DeploymentRecord) -> dict[str, object]:
    fields = frozenset(
        {
            "record_type", "authority_root", "authority_id", "algorithm", "key_id",
            "ledger_head", "ready", "append_only", "client_uid", "client_gid",
            "supplementary_groups", "authority_probe_digest",
        }
    )
    fact = _require_fact(value, fields, code="authority-facts-invalid")
    for digest_field in ("key_id", "ledger_head", "authority_probe_digest"):
        if (
            type(fact[digest_field]) is not str
            or _SHA256_PATTERN.fullmatch(fact[digest_field]) is None
        ):
            raise VerificationError("authority-facts-invalid")
    expected = {
        "record_type": "stage-d-private-authority-probe-v1",
        "authority_root": str(record.termination_root),
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "key_id": fact["key_id"],
        "ledger_head": fact["ledger_head"],
        "ready": True,
        "append_only": True,
        "client_uid": record.client_uid,
        "client_gid": record.client_gid,
        "supplementary_groups": [],
        "authority_probe_digest": fact["authority_probe_digest"],
    }
    digest_projection = {
        "record_type": "stage-d-private-authority-probe-v1",
        "status": "pass",
        "authority_root": str(record.termination_root),
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "key_id": fact["key_id"],
        "ledger_head": fact["ledger_head"],
        "ready": True,
        "append_only": True,
        "client_uid": record.client_uid,
        "client_gid": record.client_gid,
        "supplementary_groups": [],
        "provider_calls": 0,
    }
    if (
        not _closed_equal(fact, expected)
        or fact["authority_probe_digest"] != _canonical_fact_digest(digest_projection)
    ):
        raise VerificationError("authority-facts-invalid")
    return expected


def _sanitize_absent_target_fact(
    value: object, *, parent: Path, target_name: str, code: str
) -> dict[str, object]:
    fields = frozenset({"parent_path", "target_name", "target"})
    fact = _require_fact(value, fields, code=code)
    expected = {
        "parent_path": str(parent),
        "target_name": target_name,
        "target": "absent",
    }
    if not _closed_equal(fact, expected):
        raise VerificationError(code)
    return expected


def _strip_status(value: dict[str, object], *, fields: frozenset[str], code: str) -> dict[str, object]:
    if type(value) is not dict or frozenset(value) != fields | {"status"}:
        raise VerificationError(code)
    return {field: value[field] for field in fields}


def _forbidden_claim_key(value: object) -> bool:
    forbidden = frozenset(
        {"provider_calls", "canary_executed", "canary_authorized", "m0", "attestation", "phase1b"}
    )
    if isinstance(value, dict):
        return bool(forbidden & frozenset(value)) or any(
            _forbidden_claim_key(item) for item in value.values()
        )
    if isinstance(value, list):
        return any(_forbidden_claim_key(item) for item in value)
    return False


def verify_private_deployment(
    binding: InputBinding,
    record: DeploymentRecord,
    *,
    dependencies: VerificationDependencies,
) -> dict[str, object]:
    if type(binding) is not InputBinding:
        raise VerificationError("input-binding-required")
    if type(record) is not DeploymentRecord:
        raise VerificationError("deployment-record-required")
    if type(dependencies) is not VerificationDependencies:
        raise VerificationError("verification-dependencies-required")
    if dependencies.observed_deployment_record_digest != DEPLOYMENT_RECORD_DIGEST:
        raise VerificationError("deployment-record-digest-mismatch")
    if (
        record.runtime_commit != RUNTIME_COMMIT
        or record.source_digest != SOURCE_DIGEST
        or record.binding_set_digest != BINDING_SET_DIGEST
        or record.exact_argv_digest != EXACT_ARGV_DIGEST
        or binding.source_root != record.source_root
    ):
        raise VerificationError("input-deployment-binding-mismatch")

    checks: list[dict[str, object]] = []
    input_result = {
        "runtime_commit": record.runtime_commit,
        "source_digest": record.source_digest,
        "binding_set_digest": record.binding_set_digest,
        "exact_argv_digest": record.exact_argv_digest,
    }
    checks.append(
        _check_result(
            "input-deployment-binding",
            "deployment-record-bytes",
            dependencies.observed_deployment_record_digest,
            input_result,
        )
    )

    process = _sanitize_process_fact(dependencies.verify_process(), binding)
    checks.append(
        _check_result(
            "process-contract",
            "proc-self-status-and-process-state",
            _canonical_fact_digest(process),
            process,
        )
    )
    network = _sanitize_network_fact(dependencies.verify_network(), binding)
    checks.append(
        _check_result(
            "network-namespace",
            "proc-self-network-namespace",
            _canonical_fact_digest(network),
            network,
        )
    )
    if not _socket_audit_hook_installed:
        raise VerificationError("socket-audit-hook-required")

    verifier_fact = _sanitize_verifier_fact(dependencies.verifier_file_fact, binding)
    checks.append(
        _check_result(
            "verifier-binding", "inherited-verifier-bytes", binding.verifier_digest, verifier_fact
        )
    )
    deployed_source = _sanitize_deployed_source_fact(
        dependencies.verify_deployed_source(), binding, record
    )
    checks.append(
        _check_result(
            "deployed-source",
            "deployed-source-git-and-source-bytes",
            record.source_digest,
            deployed_source,
        )
    )
    provider_home = _sanitize_provider_home_fact(dependencies.verify_provider_home(), record)
    checks.append(
        _check_result(
            "provider-home",
            "provider-home-descriptor-scan",
            provider_home["digest"],
            provider_home,
        )
    )
    termination = _sanitize_termination_fact(dependencies.verify_termination_root(), record)
    checks.append(
        _check_result(
            "termination-root",
            "termination-root-descriptor-scan",
            _canonical_fact_digest(termination),
            termination,
        )
    )
    authority = _sanitize_authority_fact(dependencies.verify_authority(), record)
    checks.append(
        _check_result(
            "authority-probe",
            "authority-closed-projection",
            authority["authority_probe_digest"],
            authority,
        )
    )
    replay = _sanitize_absent_target_fact(
        dependencies.verify_replay_target(),
        parent=record.replay_root,
        target_name=record.replay_registry_path.name,
        code="replay-target-facts-invalid",
    )
    checks.append(
        _check_result(
            "replay-target",
            "replay-target-descriptor-absence",
            _canonical_fact_digest(replay),
            replay,
        )
    )
    canary = _sanitize_absent_target_fact(
        dependencies.verify_canary_target(),
        parent=record.canary_parent,
        target_name=record.canary_root.name,
        code="canary-target-facts-invalid",
    )
    checks.append(
        _check_result(
            "canary-target",
            "canary-target-descriptor-absence",
            _canonical_fact_digest(canary),
            canary,
        )
    )

    claims = {
        "provider_invocation_by_verifier": "not-invoked",
        "canary_invocation_by_verifier": "not-invoked",
        "replay_target": "absent",
        "canary_target": "absent",
        "deployment_record_canary_status": "blocked",
    }
    checks.append(
        _check_result(
            "claim-boundary",
            "verifier-claim-projection",
            _canonical_fact_digest(claims),
            claims,
        )
    )
    result: dict[str, object] = {
        "record_type": "stage-d-private-deployment-verification-v1",
        "status": "pass",
        "runtime_commit": record.runtime_commit,
        "source_digest": record.source_digest,
        "deployment_record_digest": dependencies.observed_deployment_record_digest,
        "binding_set_digest": record.binding_set_digest,
        "exact_argv_digest": record.exact_argv_digest,
        "verifier_digest": binding.verifier_digest,
        "client_uids": process["uids"],
        "client_gids": process["gids"],
        "supplementary_groups": process["groups"],
        "no_new_privs": True,
        "capability_sets_zero": True,
        "network_namespace": "isolated-no-external-route",
        "credential_file_hashed": True,
        "credential_semantics_inspected": False,
        "credential_content_emitted": False,
        "authority_probe_digest": authority["authority_probe_digest"],
        **claims,
        "checks": checks,
    }
    if _forbidden_claim_key(result):
        raise VerificationError("claim-boundary-invalid")
    if len(checks) != 11:
        raise VerificationError("check-count-invalid")
    return result


_MAX_BINDING_BYTES = 64 * 1024
_MAX_DEPLOYMENT_RECORD_BYTES = 1024 * 1024
_MAX_VERIFIER_BYTES = 16 * 1024 * 1024


def _read_bounded_fd_bytes(fd: int, maximum_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        try:
            chunk = os.read(fd, min(65536, maximum_bytes - total + 1))
        except OSError as error:
            raise VerificationError("input-read-failed") from error
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > maximum_bytes:
            raise VerificationError("input-too-large")
    return b"".join(chunks)


def _parse_json_bytes(data: bytes) -> dict[str, object]:
    return _decode_json_object(data)


def _parse_cli_fds(arguments: Sequence[str], argv0: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"/proc/self/fd/([0-9]+)", argv0)
    if match is None:
        raise VerificationError("verifier-fd-required")
    verifier_text = match.group(1)
    if len(verifier_text) > 10 or (len(verifier_text) > 1 and verifier_text.startswith("0")):
        raise VerificationError("cli-fd-invalid")
    verifier_fd = int(verifier_text, 10)
    if len(arguments) != 4:
        raise VerificationError("cli-arguments-invalid")
    values: dict[str, int] = {}
    for index in (0, 2):
        option = arguments[index]
        raw = arguments[index + 1]
        if option not in ("--binding-fd", "--deployment-record-fd") or option in values:
            raise VerificationError("cli-arguments-invalid")
        if (
            re.fullmatch(r"[0-9]+", raw) is None
            or len(raw) > 10
            or (len(raw) > 1 and raw.startswith("0"))
        ):
            raise VerificationError("cli-fd-invalid")
        parsed_fd = int(raw, 10)
        if parsed_fd > 2_147_483_647:
            raise VerificationError("cli-fd-invalid")
        values[option] = parsed_fd
    if frozenset(values) != frozenset({"--binding-fd", "--deployment-record-fd"}):
        raise VerificationError("cli-arguments-invalid")
    binding_fd = values["--binding-fd"]
    deployment_fd = values["--deployment-record-fd"]
    if (
        verifier_fd > 2_147_483_647
        or
        min(verifier_fd, binding_fd, deployment_fd) <= 2
        or len({verifier_fd, binding_fd, deployment_fd}) != 3
    ):
        raise VerificationError("cli-fd-invalid")
    return verifier_fd, binding_fd, deployment_fd


def _reject_unexpected_file_descriptors(allowed: frozenset[int]) -> None:
    try:
        names = os.listdir("/proc/self/fd")
    except OSError as error:
        raise VerificationError("fd-enumeration-failed") from error
    for name in names:
        if re.fullmatch(r"[0-9]+", name) is None:
            raise VerificationError("fd-enumeration-failed")
        fd = int(name, 10)
        if fd in allowed:
            continue
        try:
            os.fstat(fd)
        except OSError as error:
            if error.errno == errno.EBADF:
                continue
            raise VerificationError("fd-enumeration-failed") from error
        raise VerificationError("unexpected-file-descriptor")


def _read_verifier_file_fact(fd: int) -> VerifierFileFact:
    try:
        initial = os.fstat(fd)
    except OSError as error:
        raise VerificationError("verifier-fd-invalid") from error
    if (
        not stat.S_ISREG(initial.st_mode)
        or initial.st_uid != 0
        or initial.st_gid != 0
        or initial.st_nlink != 1
        or stat.S_IMODE(initial.st_mode) & 0o333
        or not stat.S_IMODE(initial.st_mode) & 0o400
        or initial.st_size < 0
    ):
        raise VerificationError("verifier-fd-invalid")
    try:
        descriptor_flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    except OSError as error:
        raise VerificationError("verifier-fd-invalid") from error
    if descriptor_flags & os.O_ACCMODE != os.O_RDONLY:
        raise VerificationError("verifier-fd-not-read-only")
    if initial.st_size > _MAX_VERIFIER_BYTES:
        raise VerificationError("verifier-too-large")
    try:
        first = os.pread(fd, initial.st_size + 1, 0)
        middle = os.fstat(fd)
        second = os.pread(fd, initial.st_size + 1, 0)
        final = os.fstat(fd)
    except OSError as error:
        raise VerificationError("verifier-read-failed") from error
    if (
        len(first) != initial.st_size
        or first != second
        or _stable_stat_fields(initial) != _stable_stat_fields(middle)
        or _stable_stat_fields(initial) != _stable_stat_fields(final)
    ):
        raise VerificationError("verifier-file-changed")
    return VerifierFileFact(
        device=final.st_dev,
        inode=final.st_ino,
        mode=final.st_mode,
        uid=final.st_uid,
        gid=final.st_gid,
        link_count=final.st_nlink,
        size=final.st_size,
        mtime_ns=final.st_mtime_ns,
        ctime_ns=final.st_ctime_ns,
        digest=sha256_digest(first),
        access_mode="read-only",
    )


def _build_verification_dependencies(
    binding: InputBinding,
    record: DeploymentRecord,
    *,
    observed_deployment_record_digest: str,
    verifier_file_fact: VerifierFileFact,
) -> VerificationDependencies:
    def process() -> dict[str, object]:
        return verify_current_process_contract(expected=binding)

    def network() -> dict[str, object]:
        return verify_network_namespace_contract(
            facts=read_network_namespace_facts(), expected=binding
        )

    def deployed_source() -> dict[str, object]:
        fields = frozenset(
            {
                "record_type", "path", "runtime_commit", "git_head", "git_status",
                "git_remote_count", "stage_d_source_digest",
            }
        )
        return _strip_status(
            verify_deployed_source(record), fields=fields, code="deployed-source-facts-invalid"
        )

    def provider_home() -> dict[str, object]:
        fields = frozenset(
            {
                "record_type", "path", "uid", "gid", "mode", "allowed_files", "file_count",
                "total_bytes", "digest", "credential_file", "credential_file_hashed",
                "credential_semantics_inspected", "credential_content_emitted",
            }
        )
        return _strip_status(
            verify_provider_home(record), fields=fields, code="provider-home-facts-invalid"
        )

    def authority() -> dict[str, object]:
        fields = frozenset(
            {
                "record_type", "authority_root", "authority_id", "algorithm", "key_id",
                "ledger_head", "ready", "append_only", "client_uid", "client_gid",
                "supplementary_groups", "authority_probe_digest",
            }
        )
        raw = verify_authority(record)
        if type(raw) is not dict or frozenset(raw) != fields | {"status", "provider_calls"}:
            raise VerificationError("authority-facts-invalid")
        return {field: raw[field] for field in fields}

    def absent(parent: Path, target: Path) -> dict[str, object]:
        raw = verify_absent_target(
            parent,
            target.name,
            expected_uid=record.client_uid,
            expected_gid=record.client_gid,
            expected_mode=0o700,
        )
        if not _closed_equal(raw, {"target_name": target.name, "status": "absent"}):
            raise VerificationError("target-facts-invalid")
        return {"parent_path": str(parent), "target_name": target.name, "target": "absent"}

    return VerificationDependencies(
        observed_deployment_record_digest=observed_deployment_record_digest,
        verifier_file_fact=verifier_file_fact,
        verify_process=process,
        verify_network=network,
        verify_deployed_source=deployed_source,
        verify_provider_home=provider_home,
        verify_termination_root=lambda: verify_termination_root(
            record.termination_root,
            expected_uid=record.client_uid,
            expected_gid=record.client_gid,
            expected_mode=0o700,
        ),
        verify_authority=authority,
        verify_replay_target=lambda: absent(record.replay_root, record.replay_registry_path),
        verify_canary_target=lambda: absent(record.canary_parent, record.canary_root),
    )


def _closed_error_bytes(error: VerificationError) -> bytes:
    code = str(error)
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", code) is None:
        code = "internal-error"
    return canonical_json_bytes({"error": code}) + b"\n"


def main(argv: Sequence[str] | None = None) -> int:
    try:
        arguments = tuple(sys.argv[1:] if argv is None else argv)
        verifier_fd, binding_fd, deployment_fd = _parse_cli_fds(arguments, sys.argv[0])
        _reject_unexpected_file_descriptors(
            frozenset({0, 1, 2, verifier_fd, binding_fd, deployment_fd})
        )
        install_socket_audit_hook()
        verifier_fact = _read_verifier_file_fact(verifier_fd)
        binding_bytes = _read_bounded_fd_bytes(binding_fd, _MAX_BINDING_BYTES)
        deployment_bytes = _read_bounded_fd_bytes(
            deployment_fd, _MAX_DEPLOYMENT_RECORD_BYTES
        )
        binding = parse_input_binding(_parse_json_bytes(binding_bytes))
        record = parse_deployment_record(_parse_json_bytes(deployment_bytes))
        observed_deployment_digest = sha256_digest(deployment_bytes)
        dependencies = _build_verification_dependencies(
            binding,
            record,
            observed_deployment_record_digest=observed_deployment_digest,
            verifier_file_fact=verifier_fact,
        )
        result = verify_private_deployment(binding, record, dependencies=dependencies)
        sys.stdout.buffer.write(canonical_json_bytes(result) + b"\n")
        return 0
    except VerificationError as error:
        sys.stderr.buffer.write(_closed_error_bytes(error))
        return 1
    except Exception:
        sys.stderr.buffer.write(canonical_json_bytes({"error": "internal-error"}) + b"\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
