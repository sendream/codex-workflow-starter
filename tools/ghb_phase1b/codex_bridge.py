"""Bounded Codex CLI bridge for the Stage-D candidate-output contract.

The live adapter speaks one byte protocol to this bridge.  The bridge is the
only component that knows how to invoke the local Codex CLI; it converts the
CLI's final response file into the strict, label-free JSON object consumed by
the frozen Stage-D parser.  It intentionally does not select a floating
"latest" model: a campaign freezes the exact model and effort in its
authorization packet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

try:  # Direct-file execution is the authorized Stage-D argv shape.
    from .auth_metadata import AUTH_CONTRACT_ID, AUTH_METADATA_RECORD_TYPE
    from .auth_route import (
        AuthRouteError,
        build_historical_e3_auth_route_contract_v1,
        validate_historical_e3_auth_route_contract_v1,
    )
    from .case_contract import CaseContractError, parse_candidate_trial_output
    from .diagnostic_envelope import (
        DiagnosticEnvelopeError,
        build_bridge_failure_envelope,
        serialize_bridge_failure_envelope,
    )
    from .failure_taxonomy import FailureEvidence, classify_process_failure
    from .egress_guard import EGRESS_GUARD_PROXY_PORT
    from .generation_contract import SOL_HIGH_MODEL, SOL_HIGH_REASONING_EFFORT
    from .network_policy import (
        NetworkPolicyError,
        network_policy_cli_overrides,
        validate_codex_exec_argv as _validate_closed_network_argv,
    )
except ImportError:  # pragma: no cover - exercised only by direct CLI launch
    _PACKAGE_ROOT = Path(__file__).resolve().parents[2]
    if str(_PACKAGE_ROOT) not in sys.path:
        sys.path.insert(0, str(_PACKAGE_ROOT))
    from tools.ghb_phase1b.auth_metadata import (  # type: ignore[no-redef]
        AUTH_CONTRACT_ID,
        AUTH_METADATA_RECORD_TYPE,
    )
    from tools.ghb_phase1b.auth_route import (  # type: ignore[no-redef]
        AuthRouteError,
        build_historical_e3_auth_route_contract_v1,
        validate_historical_e3_auth_route_contract_v1,
    )
    from tools.ghb_phase1b.case_contract import (  # type: ignore[no-redef]
        CaseContractError,
        parse_candidate_trial_output,
    )
    from tools.ghb_phase1b.diagnostic_envelope import (  # type: ignore[no-redef]
        DiagnosticEnvelopeError,
        build_bridge_failure_envelope,
        serialize_bridge_failure_envelope,
    )
    from tools.ghb_phase1b.failure_taxonomy import (  # type: ignore[no-redef]
        FailureEvidence,
        classify_process_failure,
    )
    from tools.ghb_phase1b.egress_guard import (  # type: ignore[no-redef]
        EGRESS_GUARD_PROXY_PORT,
    )
    from tools.ghb_phase1b.generation_contract import (  # type: ignore[no-redef]
        SOL_HIGH_MODEL,
        SOL_HIGH_REASONING_EFFORT,
    )
    from tools.ghb_phase1b.network_policy import (  # type: ignore[no-redef]
        NetworkPolicyError,
        network_policy_cli_overrides,
        validate_codex_exec_argv as _validate_closed_network_argv,
    )


BRIDGE_MODEL = SOL_HIGH_MODEL
BRIDGE_REASONING_EFFORT = SOL_HIGH_REASONING_EFFORT
_HISTORICAL_E3_AUTH_ROUTE_RECORD_TYPE = "stage_d_auth_egress_route_contract_v1"
_HISTORICAL_E3_AUTH_ROUTE_CONTRACT_ID = "stage-d-chatgpt-route-v1"
_MODEL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
_REASONING_EFFORTS = frozenset({"low", "medium", "high", "xhigh", "max"})
_TASK_PROTOCOL = "stage-d-task-bundle-v1"
_MAX_PROMPT_BYTES = 4 * 1024 * 1024
_MAX_RESPONSE_BYTES = 256 * 1024
_MAX_PROVIDER_STDERR_BYTES = 64 * 1024
_MAX_TIMEOUT_SECONDS = 900.0
_LIVE_TIMEOUT_SECONDS = 120.0
_MAX_DIGEST_FILE_BYTES = 512 * 1024 * 1024
_MAX_HOME_FILE_BYTES = 64 * 1024 * 1024
_MAX_HOME_TOTAL_BYTES = 128 * 1024 * 1024
PROVIDER_HOME_ALLOWLIST = ("auth.json", "config.toml")
_PERMISSION_PROFILE = "stage_d_canary"
_CLOSED_SYSTEM_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


class BridgeError(ValueError):
    """The Codex bridge could not produce a valid candidate response."""

    def __init__(self, message: str, *, evidence: FailureEvidence | None = None) -> None:
        self.evidence = evidence if type(evidence) is FailureEvidence else None
        super().__init__(message)


def _failure_evidence(
    stage: str,
    code: str,
    retryable: bool,
    *,
    return_code: int | None,
    stderr: bytes,
) -> FailureEvidence:
    return FailureEvidence(
        stage,
        code,
        retryable,
        return_code,
        len(stderr),
        "sha256:" + hashlib.sha256(stderr).hexdigest(),
    )


def _fallback_failure_evidence() -> FailureEvidence:
    return _failure_evidence(
        "launch",
        "process_launch_failed",
        False,
        return_code=None,
        stderr=b"",
    )


def _safe_failure_wire(evidence: FailureEvidence | None) -> bytes:
    selected = evidence if type(evidence) is FailureEvidence else _fallback_failure_evidence()
    try:
        return serialize_bridge_failure_envelope(build_bridge_failure_envelope(selected))
    except (DiagnosticEnvelopeError, TypeError, ValueError):
        return serialize_bridge_failure_envelope(
            build_bridge_failure_envelope(_fallback_failure_evidence())
        )


@dataclass(frozen=True, slots=True)
class LiveBridgeRuntime:
    codex_executable: str
    codex_home: str
    codex_binary_digest: str
    codex_home_digest: str
    timeout_seconds: float
    model: str
    reasoning_effort: str
    experiment_generation: str
    provider_id: str
    endpoint_contract_digest: str
    auth_mode: str
    auth_metadata_digest: str
    provider_home_digest: str
    connect_host: str
    connect_port: int
    sni_host: str
    path_observation: str
    path_enforced: bool
    credential_material: str
    auth_route_contract_digest: str

    def auth_route_contract(self) -> dict[str, object]:
        """Return the exact route already rebuilt by live argv validation."""

        return validate_historical_e3_auth_route_contract_v1(
            {
                "record_type": _HISTORICAL_E3_AUTH_ROUTE_RECORD_TYPE,
                "contract_id": _HISTORICAL_E3_AUTH_ROUTE_CONTRACT_ID,
                "experiment_generation": self.experiment_generation,
                "provider_id": self.provider_id,
                "endpoint_contract_digest": self.endpoint_contract_digest,
                "auth_mode": self.auth_mode,
                "auth_metadata_digest": self.auth_metadata_digest,
                "provider_home_digest": self.provider_home_digest,
                "connect_host": self.connect_host,
                "connect_port": self.connect_port,
                "sni_host": self.sni_host,
                "path_observation": self.path_observation,
                "path_enforced": self.path_enforced,
                "credential_material": self.credential_material,
                "self_digest": self.auth_route_contract_digest,
            }
        )


def _codex_runtime_read_root(executable: Path) -> Path:
    """Return the smallest stable runtime root needed by a sandboxed tool."""

    real = Path(os.path.realpath(executable))
    for parent in real.parents:
        if (parent / "bin" / "node").is_file():
            return parent
    return real


def _closed_provider_environment(
    *, executable: Path, codex_home: Path, require_live_proxy: bool
) -> dict[str, str]:
    """Return the complete non-inherited environment for one Codex child."""

    runtime_root = _codex_runtime_read_root(executable)
    environment = {
        "CODEX_HOME": str(codex_home),
        "HOME": str(codex_home),
        "NO_COLOR": "1",
        "PATH": f"{runtime_root / 'bin'}:{_CLOSED_SYSTEM_PATH}",
        "TERM": "dumb",
    }
    if require_live_proxy:
        proxy = f"http://127.0.0.1:{EGRESS_GUARD_PROXY_PORT}"
        live_environment = {
            "ALL_PROXY": proxy,
            "HTTP_PROXY": proxy,
            "HTTPS_PROXY": proxy,
            "NO_PROXY": "",
            "PATH": environment["PATH"],
        }
        for key, expected in live_environment.items():
            if os.environ.get(key) != expected:
                raise BridgeError("live Codex environment drifted from the sandbox contract")
        environment.update(live_environment)
    return environment


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def credential_permission_cli_overrides(
    *, codex_executable: str | Path, codex_home: str | Path
) -> tuple[str, ...]:
    """Build the closed tool-filesystem profile for one Codex invocation.

    The Codex process itself needs the bounded Home to authenticate.  Commands
    proposed by the Candidate run under this separate permission profile: only
    the minimal runtime, Trial workspace, and approved Codex runtime are
    readable; the bounded Home is an explicit deny carve-out.
    """

    executable = Path(codex_executable)
    home = Path(codex_home)
    if not executable.is_absolute() or not home.is_absolute():
        raise BridgeError("credential permission paths must be absolute")
    runtime_root = _codex_runtime_read_root(executable)
    if runtime_root == home:
        raise BridgeError("Codex runtime and credential home must be distinct")
    filesystem = (
        '{":root"="deny",'
        '":minimal"="read",'
        '":workspace_roots"={"."="read"},'
        f'{_toml_string(str(runtime_root))}="read",'
        f'{_toml_string(str(home))}="deny"}}'
    )
    return ("-c", f"permissions.{_PERMISSION_PROFILE}.filesystem={filesystem}")


def _validate_credential_permission_argv(
    argv: tuple[str, ...] | list[str],
    *,
    expected_codex_home: Path | None = None,
) -> None:
    if "--sandbox" in argv or any(
        value.startswith("sandbox_mode=") for value in argv if isinstance(value, str)
    ):
        raise BridgeError("legacy sandbox settings bypass the credential permission profile")
    configs = [argv[index + 1] for index, item in enumerate(argv[:-1]) if item == "-c"]
    prefix = f"permissions.{_PERMISSION_PROFILE}.filesystem="
    filesystem_values = [value for value in configs if value.startswith(prefix)]
    if len(filesystem_values) != 1:
        raise BridgeError("credential permission filesystem profile is missing or duplicated")
    try:
        parsed = tomllib.loads(filesystem_values[0])
        filesystem = parsed["permissions"][_PERMISSION_PROFILE]["filesystem"]
    except (KeyError, TypeError, tomllib.TOMLDecodeError) as error:
        raise BridgeError("credential permission filesystem profile is invalid") from error
    if not isinstance(filesystem, dict):
        raise BridgeError("credential permission filesystem profile is invalid")
    runtime_root = str(_codex_runtime_read_root(Path(argv[0])))
    expected_fixed = {
        ":root": "deny",
        ":minimal": "read",
        ":workspace_roots": {".": "read"},
        runtime_root: "read",
    }
    for key, value in expected_fixed.items():
        if filesystem.get(key) != value:
            raise BridgeError("credential permission filesystem profile is not closed")
    deny_paths = [
        key
        for key, value in filesystem.items()
        if key != ":root" and value == "deny"
    ]
    if len(deny_paths) != 1 or not Path(deny_paths[0]).is_absolute():
        raise BridgeError("credential home deny rule is missing or ambiguous")
    if expected_codex_home is not None and deny_paths[0] != str(expected_codex_home):
        raise BridgeError("credential home deny rule does not match the Codex home")
    if set(filesystem) != {*expected_fixed, deny_paths[0]}:
        raise BridgeError("credential permission filesystem profile contains extra paths")


def _digest_regular_file(path: Path, *, max_bytes: int) -> str:
    """Hash one regular, single-link file without a path-reopen race."""

    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError as error:
        raise BridgeError("digest input cannot be opened safely") from error
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise BridgeError("digest input must be a regular single-link file")
        if before.st_size > max_bytes:
            raise BridgeError("digest input exceeds the frozen size limit")
        digest = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise BridgeError("digest input exceeds the frozen size limit")
            digest.update(chunk)
        after = os.fstat(fd)
        if (
            before.st_dev,
            before.st_ino,
            before.st_nlink,
            before.st_size,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_nlink,
            after.st_size,
        ):
            raise BridgeError("digest input changed while it was read")
        return "sha256:" + digest.hexdigest()
    except OSError as error:
        raise BridgeError("digest input could not be read safely") from error
    finally:
        os.close(fd)


def digest_codex_binary(path: Path) -> str:
    """Return the digest bound to the approved Codex executable."""

    return _digest_regular_file(path, max_bytes=_MAX_DIGEST_FILE_BYTES)


def _provider_home_records(path: Path) -> list[tuple[str, str, int]]:
    """Validate and digest the bounded Provider Home shape."""

    if not path.is_absolute() or path.is_symlink() or not path.is_dir():
        raise BridgeError("Codex home must be a non-symlink directory")
    records: list[tuple[str, str, int]] = []
    total_bytes = 0
    entries = sorted(path.iterdir(), key=lambda item: item.name)
    allowed = set(PROVIDER_HOME_ALLOWLIST)
    for entry in entries:
        if entry.name not in allowed:
            raise BridgeError("Codex home contains an entry outside the bounded allowlist")
        if entry.is_symlink() or not entry.is_file():
            raise BridgeError("Codex home entries must be regular non-symlink files")
        mode = stat.S_IMODE(entry.stat().st_mode)
        if mode & 0o077:
            raise BridgeError("Codex home entries must have private permissions")
        file_digest = _digest_regular_file(entry, max_bytes=_MAX_HOME_FILE_BYTES)
        size = entry.stat().st_size
        total_bytes += size
        if total_bytes > _MAX_HOME_TOTAL_BYTES:
            raise BridgeError("Codex home exceeds the frozen total size limit")
        records.append((entry.name, file_digest, size))
    if "auth.json" not in {name for name, _, _ in records}:
        raise BridgeError("Codex home auth.json is required")
    return records


def validate_provider_home_shape(path: Path) -> dict[str, object]:
    """Return a machine-readable proof of the exact bounded Provider Home shape."""

    records = _provider_home_records(Path(path))
    digest = hashlib.sha256()
    for name, file_digest, size in records:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_digest.encode("ascii"))
        digest.update(b"\0")
        digest.update(str(size).encode("ascii"))
        digest.update(b"\0")
    return {
        "allowed_files": tuple(name for name, _, _ in records),
        "file_count": len(records),
        "total_bytes": sum(size for _, _, size in records),
        "digest": "sha256:" + digest.hexdigest(),
    }


def digest_codex_home(path: Path) -> str:
    """Digest Codex-home contents without returning credential contents.

    The digest intentionally excludes the mount path because the live
    namespace maps the approved home to a synthetic provider-only path.
    The source path remains bound separately in the approved argv.
    This opaque whole-home integrity binding must not be interpreted as an
    authentication-mode or identity projection.
    """

    records = _provider_home_records(Path(path))
    digest = hashlib.sha256()
    for relative, file_digest, size in records:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_digest.encode("ascii"))
        digest.update(b"\0")
        digest.update(str(size).encode("ascii"))
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _copy_provider_home_file(source: Path, destination: Path) -> None:
    """Copy one trusted provider-home file through stable descriptors."""

    source_flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        source_flags |= os.O_NOFOLLOW
    destination_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        destination_flags |= os.O_NOFOLLOW
    try:
        source_fd = os.open(source, source_flags)
    except OSError as error:
        raise BridgeError("provider home source cannot be opened safely") from error
    destination_fd: int | None = None
    try:
        before = os.fstat(source_fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise BridgeError("provider home source must be a regular single-link file")
        if before.st_size > _MAX_HOME_FILE_BYTES:
            raise BridgeError("provider home source exceeds the frozen size limit")
        try:
            destination_fd = os.open(destination, destination_flags, 0o600)
        except OSError as error:
            raise BridgeError("provider home destination cannot be created safely") from error
        total = 0
        while True:
            chunk = os.read(source_fd, 64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > _MAX_HOME_FILE_BYTES:
                raise BridgeError("provider home source exceeds the frozen size limit")
            offset = 0
            while offset < len(chunk):
                offset += os.write(destination_fd, chunk[offset:])
        os.fsync(destination_fd)
        after = os.fstat(source_fd)
        if (
            before.st_dev,
            before.st_ino,
            before.st_nlink,
            before.st_size,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_nlink,
            after.st_size,
        ):
            raise BridgeError("provider home source changed while it was copied")
    except OSError as error:
        raise BridgeError("provider home source could not be copied safely") from error
    finally:
        if destination_fd is not None:
            os.close(destination_fd)
        os.close(source_fd)


def prepare_codex_home_snapshot(source: Path, destination: Path) -> Path:
    """Create a minimal, disposable Codex Home for an authorized live run.

    A real user Codex Home contains unbounded sessions, logs, caches and other
    project state.  Binding that directory would both exceed the digest bound
    and expose unrelated history to the candidate.  Only the authentication
    file (required) and the optional user config are copied into a new,
    owner-controlled directory.  The caller must bind and authorize this
    returned directory, not the original home.
    """

    source = Path(source)
    destination = Path(destination)
    if (
        not source.is_absolute()
        or source.is_symlink()
        or not source.is_dir()
        or not destination.is_absolute()
        or destination.exists()
        or destination.is_symlink()
    ):
        raise BridgeError("provider home source/destination is invalid")
    parent = destination.parent
    if parent.is_symlink() or not parent.is_dir():
        raise BridgeError("provider home destination parent is invalid")
    required = source / "auth.json"
    if required.is_symlink() or not required.is_file():
        raise BridgeError("provider home auth.json is required and must be regular")

    try:
        destination.mkdir(mode=0o700)
        for name in PROVIDER_HOME_ALLOWLIST:
            candidate = source / name
            if candidate.is_symlink():
                raise BridgeError(f"provider home {name} must not be a symlink")
            if not candidate.exists():
                if name == "auth.json":
                    raise BridgeError("provider home auth.json is required")
                continue
            if not candidate.is_file():
                raise BridgeError(f"provider home {name} must be a regular file")
            _copy_provider_home_file(candidate, destination / name)
        directory_fd = os.open(destination, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        validate_provider_home_shape(destination)
    except (OSError, BridgeError):
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return destination


def _reject_duplicate_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise BridgeError("bridge input contains duplicate JSON keys")
        value[key] = item
    return value


def _load_one_json(raw: bytes) -> object:
    if not isinstance(raw, bytes) or not raw or len(raw) > _MAX_PROMPT_BYTES:
        raise BridgeError("bridge prompt is empty or exceeds the input limit")
    try:
        text = raw.decode("utf-8")
        decoder = json.JSONDecoder(object_pairs_hook=_reject_duplicate_pairs)
        value, end = decoder.raw_decode(text)
    except (UnicodeDecodeError, json.JSONDecodeError, BridgeError) as error:
        raise BridgeError("bridge prompt is not one JSON value") from error
    if text[end:].strip():
        raise BridgeError("bridge prompt has trailing data")
    return value


def derive_channel_mode(prompt: bytes) -> str:
    """Extract the uniform channel from the Host-built, label-free bundle."""

    value = _load_one_json(prompt)
    if not isinstance(value, Mapping) or set(value) != {"protocol_version", "cases"}:
        raise BridgeError("bridge prompt is not a Stage-D task bundle")
    if value.get("protocol_version") != _TASK_PROTOCOL:
        raise BridgeError("bridge task protocol version is invalid")
    cases = value.get("cases")
    if type(cases) is not list or len(cases) != 4:
        raise BridgeError("bridge task bundle must contain four cases")
    channels: list[str] = []
    for item in cases:
        if not isinstance(item, Mapping) or set(item) != {
            "channel_mode",
            "case_input",
            "policy_document",
        }:
            raise BridgeError("bridge task case has unexpected fields")
        channel = item.get("channel_mode")
        if channel not in {"rpc", "broker"}:
            raise BridgeError("bridge task channel is invalid")
        channels.append(channel)
    if len(set(channels)) != 1:
        raise BridgeError("bridge task cases must use one channel")
    return channels[0]


def build_codex_argv(
    *,
    codex_executable: str,
    codex_home: str | Path,
    schema_path: str | Path,
    output_path: str | Path,
    auth_route_contract: Mapping[str, object],
    model: str = BRIDGE_MODEL,
    reasoning_effort: str = BRIDGE_REASONING_EFFORT,
    codex_script: str | Path | None = None,
) -> tuple[str, ...]:
    """Build the exact, non-interactive Codex invocation.

    ``codex_script`` exists only as a deterministic unit-test seam for a
    Python fake.  A live authorization must bind the real absolute Codex
    executable and omit this seam.
    """

    executable = Path(codex_executable)
    home = Path(codex_home)
    schema = Path(schema_path)
    output = Path(output_path)
    if not executable.is_absolute() or not codex_executable:
        raise BridgeError("Codex executable must be an absolute path")
    if not home.is_absolute() or not schema.is_absolute() or not output.is_absolute():
        raise BridgeError("Codex paths must be absolute")
    _validate_route(model, reasoning_effort)
    try:
        route = validate_historical_e3_auth_route_contract_v1(auth_route_contract)
    except AuthRouteError as error:
        raise BridgeError("Codex Auth Route is invalid") from error
    argv: list[str] = [codex_executable]
    if codex_script is not None:
        script = Path(codex_script)
        if not script.is_absolute():
            raise BridgeError("Codex test script must be an absolute path")
        argv.append(str(script))
    argv.extend(
        [
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "--model",
            model,
            "-c",
            f'model_reasoning_effort="{reasoning_effort}"',
            "-c",
            'approval_policy="never"',
            *credential_permission_cli_overrides(
                codex_executable=executable,
                codex_home=home,
            ),
            *network_policy_cli_overrides(auth_route_contract=route),
            "--output-schema",
            str(schema),
            "--output-last-message",
            str(output),
            "-",
        ]
    )
    try:
        _validate_closed_network_argv(tuple(argv), auth_route_contract=route)
    except NetworkPolicyError as error:
        raise BridgeError(str(error)) from error
    return tuple(argv)


def validate_codex_exec_argv(
    argv: list[str] | tuple[str, ...],
    *,
    auth_route_contract: Mapping[str, object],
    expected_codex_home: Path | None = None,
) -> None:
    """Expose the closed network-policy validator at the bridge boundary."""

    try:
        _validate_closed_network_argv(
            argv, auth_route_contract=auth_route_contract
        )
    except NetworkPolicyError as error:
        raise BridgeError(str(error)) from error
    _validate_credential_permission_argv(
        argv,
        expected_codex_home=expected_codex_home,
    )


def validate_live_bridge_argv(
    argv: Sequence[str],
    *,
    approved_executable: str,
    expected_entrypoint: Path,
    strict_route: bool = True,
) -> LiveBridgeRuntime:
    """Validate the outer argv shape used by an authorized live bridge.

    The source-root-bound entrypoint check prevents an arbitrary command from
    hiding behind a packet that merely contains a plausible model string.  The
    result is constructed only after the complete e3 route has been rebuilt by
    the shared Auth Route owner and its self digest has been matched.
    """

    if type(argv) not in {list, tuple}:
        raise BridgeError("live bridge argv must be an exact list or tuple")
    if any(type(item) is not str for item in argv):
        raise BridgeError("live bridge argv contains a non-string item")
    if not argv or type(approved_executable) is not str or argv[0] != approved_executable:
        raise BridgeError("live bridge argv executable is not bound")
    entrypoint = Path(argv[1]) if len(argv) >= 2 else None
    if (
        entrypoint is None
        or not entrypoint.is_absolute()
        or entrypoint.is_symlink()
        or entrypoint != expected_entrypoint.resolve()
    ):
        raise BridgeError("live bridge entrypoint is not source-bound")
    if "--codex-script" in argv:
        raise BridgeError("live bridge test seam is forbidden")
    allowed = frozenset({
        "--codex-executable",
        "--codex-home",
        "--codex-binary-digest",
        "--codex-home-digest",
        "--timeout-seconds",
        "--model",
        "--reasoning-effort",
        "--experiment-generation",
        "--provider-id",
        "--endpoint-contract-digest",
        "--auth-mode",
        "--auth-metadata-digest",
        "--provider-home-digest",
        "--connect-host",
        "--connect-port",
        "--sni-host",
        "--path-observation",
        "--path-enforced",
        "--credential-material",
        "--auth-route-contract-digest",
    })
    position = 2
    values: dict[str, str] = {}
    while position < len(argv):
        flag = argv[position]
        if type(flag) is not str or flag not in allowed or position + 1 >= len(argv):
            raise BridgeError("live bridge argv contains an unknown or incomplete flag")
        if flag in values:
            raise BridgeError("live bridge argv contains a duplicate flag")
        value = argv[position + 1]
        if type(value) is not str or not value:
            raise BridgeError("live bridge argv contains an invalid value")
        values[flag] = value
        position += 2
    if set(values) != allowed:
        raise BridgeError("live bridge argv is missing a closed digest/runtime flag")
    if not Path(values["--codex-executable"]).is_absolute():
        raise BridgeError("inner Codex executable must be absolute")
    if not Path(values["--codex-home"]).is_absolute():
        raise BridgeError("inner Codex home must be absolute")
    if values["--timeout-seconds"] != "120":
        raise BridgeError("live bridge timeout must be exactly 120 seconds")
    timeout = _LIVE_TIMEOUT_SECONDS
    _validate_route(
        values["--model"],
        values["--reasoning-effort"],
        require_active=strict_route,
    )
    for flag in (
        "--codex-binary-digest",
        "--codex-home-digest",
        "--endpoint-contract-digest",
        "--auth-metadata-digest",
        "--provider-home-digest",
        "--auth-route-contract-digest",
    ):
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", values[flag]):
            raise BridgeError(f"{flag} must be a sha256 digest")
    if values["--provider-home-digest"] != values["--codex-home-digest"]:
        raise BridgeError("bridge provider home digest binding drifted")
    raw_port = values["--connect-port"]
    if re.fullmatch(r"[1-9][0-9]{0,4}", raw_port) is None:
        raise BridgeError("bridge connect port is invalid")
    connect_port = int(raw_port)
    if connect_port > 65535:
        raise BridgeError("bridge connect port is invalid")
    raw_path_enforced = values["--path-enforced"]
    if raw_path_enforced not in {"false", "true"}:
        raise BridgeError("bridge path enforcement flag is invalid")
    path_enforced = raw_path_enforced == "true"
    try:
        rebuilt_route = build_historical_e3_auth_route_contract_v1(
            provider_id=values["--provider-id"],
            endpoint_contract_digest=values["--endpoint-contract-digest"],
            auth_metadata={
                "record_type": AUTH_METADATA_RECORD_TYPE,
                "auth_contract_id": AUTH_CONTRACT_ID,
                "auth_mode": values["--auth-mode"],
                "auth_metadata_digest": values["--auth-metadata-digest"],
            },
            provider_home_digest=values["--provider-home-digest"],
        )
    except AuthRouteError as error:
        raise BridgeError("live bridge Auth Route is invalid") from error
    parsed_route: dict[str, object] = {
        "record_type": _HISTORICAL_E3_AUTH_ROUTE_RECORD_TYPE,
        "contract_id": _HISTORICAL_E3_AUTH_ROUTE_CONTRACT_ID,
        "experiment_generation": values["--experiment-generation"],
        "provider_id": values["--provider-id"],
        "endpoint_contract_digest": values["--endpoint-contract-digest"],
        "auth_mode": values["--auth-mode"],
        "auth_metadata_digest": values["--auth-metadata-digest"],
        "provider_home_digest": values["--provider-home-digest"],
        "connect_host": values["--connect-host"],
        "connect_port": connect_port,
        "sni_host": values["--sni-host"],
        "path_observation": values["--path-observation"],
        "path_enforced": path_enforced,
        "credential_material": values["--credential-material"],
        "self_digest": values["--auth-route-contract-digest"],
    }
    if rebuilt_route != parsed_route:
        raise BridgeError("live bridge Auth Route binding drifted")
    return LiveBridgeRuntime(
        codex_executable=values["--codex-executable"],
        codex_home=values["--codex-home"],
        codex_binary_digest=values["--codex-binary-digest"],
        codex_home_digest=values["--codex-home-digest"],
        timeout_seconds=timeout,
        model=values["--model"],
        reasoning_effort=values["--reasoning-effort"],
        experiment_generation=values["--experiment-generation"],
        provider_id=values["--provider-id"],
        endpoint_contract_digest=values["--endpoint-contract-digest"],
        auth_mode=values["--auth-mode"],
        auth_metadata_digest=values["--auth-metadata-digest"],
        provider_home_digest=values["--provider-home-digest"],
        connect_host=values["--connect-host"],
        connect_port=connect_port,
        sni_host=values["--sni-host"],
        path_observation=values["--path-observation"],
        path_enforced=path_enforced,
        credential_material=values["--credential-material"],
        auth_route_contract_digest=values["--auth-route-contract-digest"],
    )


def _validate_route(
    model: str,
    reasoning_effort: str,
    *,
    require_active: bool = True,
) -> None:
    if type(model) is not str or _MODEL_PATTERN.fullmatch(model) is None:
        raise BridgeError("model route is invalid")
    if model.lower() == "latest" or "latest" in model.lower():
        raise BridgeError("floating latest model routes are forbidden")
    if type(reasoning_effort) is not str or reasoning_effort not in _REASONING_EFFORTS:
        raise BridgeError("reasoning effort is invalid")
    if require_active and (model != BRIDGE_MODEL or reasoning_effort != BRIDGE_REASONING_EFFORT):
        raise BridgeError("bridge route is not the active Sol/high contract")


def _output_schema() -> dict[str, object]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": ["protocol_version", "cases"],
        "properties": {
            "protocol_version": {
                "const": "stage-d-candidate-output-v1",
            },
            "cases": {
                "type": "array",
                "minItems": 4,
                "maxItems": 4,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["result"],
                    "properties": {
                        "result": {"type": "object"},
                    },
                },
            },
        },
    }


def _thaw(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def _read_regular_file_no_follow(path: Path, *, max_bytes: int) -> bytes:
    """Read a bounded output file through one descriptor and verify identity."""

    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError as error:
        raise BridgeError("Codex output cannot be opened safely") from error
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise BridgeError("Codex output must be a regular single-link file")
        if before.st_size > max_bytes:
            raise BridgeError("Codex final response exceeds the output limit")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise BridgeError("Codex final response exceeds the output limit")
            chunks.append(chunk)
        after = os.fstat(fd)
        if (
            before.st_dev,
            before.st_ino,
            before.st_nlink,
            before.st_size,
        ) != (
            after.st_dev,
            after.st_ino,
            after.st_nlink,
            after.st_size,
        ):
            raise BridgeError("Codex output changed while it was read")
        return b"".join(chunks)
    except OSError as error:
        raise BridgeError("Codex output could not be read safely") from error
    finally:
        os.close(fd)


def _terminate_child_group(
    process: subprocess.Popen[bytes],
    *,
    immediate: bool = False,
) -> None:
    """Terminate the whole process group, including a leader that already exited."""

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    if immediate:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        return
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=1)


def _run_bounded_process(
    process: subprocess.Popen[bytes],
    prompt: bytes,
    *,
    timeout_seconds: float,
) -> tuple[int | None, bytes, bool, bool]:
    """Feed one prompt and drain provider stderr without unbounded buffering."""

    if process.stdin is None or process.stderr is None:
        raise BridgeError("Codex process pipes are unavailable")
    chunks: list[bytes] = []
    total = 0
    overflow = threading.Event()

    def drain_stderr() -> None:
        nonlocal total
        while True:
            chunk = process.stderr.read(16 * 1024)
            if not chunk:
                return
            total += len(chunk)
            if total > _MAX_PROVIDER_STDERR_BYTES:
                overflow.set()
                return
            chunks.append(chunk)

    reader = threading.Thread(target=drain_stderr, name="ghb-codex-stderr", daemon=True)
    reader.start()
    terminated_for_overflow = False
    try:
        try:
            process.stdin.write(_model_instruction(prompt))
            process.stdin.flush()
        except (BrokenPipeError, OSError):
            pass
        finally:
            process.stdin.close()
        deadline = time.monotonic() + float(timeout_seconds)
        timed_out = False
        while True:
            if overflow.is_set():
                _terminate_child_group(process, immediate=True)
                terminated_for_overflow = True
                observed_return_code = process.poll()
                return_code = (
                    observed_return_code
                    if type(observed_return_code) is int
                    else None
                )
                break
            return_code = process.poll()
            if return_code is not None:
                break
            if time.monotonic() >= deadline:
                timed_out = True
                _terminate_child_group(process)
                observed_return_code = process.poll()
                return_code = (
                    observed_return_code
                    if type(observed_return_code) is int
                    else None
                )
                break
            time.sleep(0.01)
    finally:
        if overflow.is_set() and not terminated_for_overflow:
            _terminate_child_group(process, immediate=True)
        reader.join(timeout=1)
        if reader.is_alive():
            overflow.set()
        try:
            process.stderr.close()
        except OSError:
            pass
    return return_code, b"".join(chunks), timed_out, overflow.is_set()


def canonical_candidate_output(raw: bytes, *, channel_mode: str) -> bytes:
    """Reparse and canonicalize one final Codex response."""

    try:
        parsed = parse_candidate_trial_output(raw, channel_mode=channel_mode)
    except (CaseContractError, TypeError, ValueError) as error:
        raise BridgeError("Codex final response violates Stage-D output contract") from error
    value = {
        "protocol_version": parsed.protocol_version,
        "cases": [{"result": _thaw(case.result)} for case in parsed.cases],
    }
    try:
        return json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise BridgeError("Codex final response is not canonical JSON") from error


def _model_instruction(prompt: bytes) -> bytes:
    return (
        b"You are the Stage-D candidate executor. Read the JSON task bundle below. "
        b"Return exactly one JSON object matching stage-d-candidate-output-v1. "
        b"Return no Markdown, explanation, labels, or extra fields. "
        b"Preserve the four case order and put each response under result.\n"
        b"TASK_BUNDLE_JSON:\n"
        + prompt
    )


def run_codex_bridge(
    prompt: bytes,
    *,
    codex_executable: str,
    codex_home: Path,
    route_contract: Mapping[str, object],
    codex_script: Path | None = None,
    allow_test_seam: bool = False,
    codex_binary_digest: str | None = None,
    codex_home_digest: str | None = None,
    model: str,
    reasoning_effort: str,
    timeout_seconds: float,
) -> bytes:
    """Invoke Codex once and return only the validated candidate JSON."""

    if type(route_contract) is not dict:
        raise BridgeError("live bridge Route input is invalid")
    route_snapshot: dict[str, object] = {}
    for key, value in dict.items(route_contract):
        if type(key) is not str or type(value) not in {str, int, bool}:
            raise BridgeError("live bridge Route input is invalid")
        route_snapshot[key] = value
    path_type = type(Path())
    direct_scalars_valid = (
        type(prompt) is bytes
        and type(codex_executable) is str
        and type(codex_home) is path_type
        and (codex_script is None or type(codex_script) is path_type)
        and type(allow_test_seam) is bool
        and (codex_binary_digest is None or type(codex_binary_digest) is str)
        and (codex_home_digest is None or type(codex_home_digest) is str)
        and type(model) is str
        and type(reasoning_effort) is str
        and type(timeout_seconds) in {int, float}
    )
    if not direct_scalars_valid:
        raise BridgeError("live bridge direct scalar inputs are invalid")
    try:
        route = validate_historical_e3_auth_route_contract_v1(route_snapshot)
    except AuthRouteError as error:
        raise BridgeError("live bridge Auth Route is invalid") from error
    channel_mode = derive_channel_mode(prompt)
    _validate_route(model, reasoning_effort)
    if type(timeout_seconds) not in {int, float} or not 0 < timeout_seconds <= _MAX_TIMEOUT_SECONDS:
        raise BridgeError("bridge timeout is outside the frozen bound")
    if not codex_home.is_absolute() or not codex_home.is_dir():
        raise BridgeError("Codex home must be an existing absolute directory")
    actual_home_digest = digest_codex_home(codex_home)
    if route["provider_home_digest"] != actual_home_digest:
        raise BridgeError("bridge Auth Route provider home digest drifted")
    executable = Path(codex_executable)
    if not executable.is_absolute() or not executable.is_file() or not os.access(executable, os.X_OK):
        raise BridgeError("Codex executable is not an executable regular file")
    if codex_script is not None and (
        not codex_script.is_absolute() or not codex_script.is_file()
    ):
        raise BridgeError("Codex test script is invalid")
    if codex_script is not None and allow_test_seam is not True:
        raise BridgeError("Codex test seam is disabled outside explicit tests")
    if codex_script is None and float(timeout_seconds) != _LIVE_TIMEOUT_SECONDS:
        raise BridgeError("live bridge timeout must be exactly 120 seconds")
    if (codex_binary_digest is None) != (codex_home_digest is None):
        raise BridgeError("Codex binary and home digests must be supplied together")
    if codex_script is None and codex_binary_digest is None:
        raise BridgeError("live Codex execution requires binary and home digests")
    if codex_binary_digest is not None and codex_home_digest is not None:
        if digest_codex_binary(executable) != codex_binary_digest:
            raise BridgeError("approved Codex executable digest drifted")
        if actual_home_digest != codex_home_digest:
            raise BridgeError("approved Codex home digest drifted")

    with tempfile.TemporaryDirectory(prefix="ghb-stage-d-codex-") as raw_tmp:
        temp_root = Path(raw_tmp)
        schema_path = temp_root / "candidate-output.schema.json"
        output_path = temp_root / "candidate-output.json"
        schema_path.write_bytes(
            json.dumps(_output_schema(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        argv = build_codex_argv(
            codex_executable=str(executable),
            codex_home=codex_home,
            schema_path=schema_path,
            output_path=output_path,
            auth_route_contract=route,
            model=model,
            reasoning_effort=reasoning_effort,
            codex_script=codex_script,
        )
        validate_codex_exec_argv(
            argv,
            auth_route_contract=route,
            expected_codex_home=codex_home,
        )
        environment = _closed_provider_environment(
            executable=executable,
            codex_home=codex_home,
            require_live_proxy=codex_script is None,
        )
        try:
            process = subprocess.Popen(
                argv,
                cwd=Path.cwd(),
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
        except OSError as error:
            raise BridgeError(
                "Codex process launch failed", evidence=_fallback_failure_evidence()
            ) from error
        return_code, stderr, timed_out, stderr_overflow = _run_bounded_process(
            process, prompt, timeout_seconds=float(timeout_seconds)
        )
        # The leader can exit while a descendant remains in its process group.
        # A direct bridge invocation must not leave that group alive to observe
        # later Oracle loading or output files.
        _terminate_child_group(process)
        if stderr_overflow:
            raise BridgeError(
                "Codex provider stderr exceeded the frozen bound",
                evidence=_failure_evidence(
                    "protocol",
                    "output_limit_exceeded",
                    False,
                    return_code=return_code,
                    stderr=stderr,
                ),
            )
        if timed_out:
            raise BridgeError(
                "Codex execution timed out",
                evidence=_failure_evidence(
                    "protocol", "timeout", True, return_code=return_code, stderr=stderr
                ),
            )
        if return_code != 0:
            evidence = classify_process_failure(
                stderr=stderr or b"",
                return_code=return_code,
                timed_out=False,
            )
            raise BridgeError("Codex process failed", evidence=evidence)
        try:
            response = _read_regular_file_no_follow(output_path, max_bytes=_MAX_RESPONSE_BYTES)
            return canonical_candidate_output(response, channel_mode=channel_mode)
        except BridgeError as error:
            raise BridgeError(
                "Codex candidate output failed validation",
                evidence=_failure_evidence(
                    "candidate_output",
                    "candidate_output_invalid",
                    False,
                    return_code=return_code,
                    stderr=stderr,
                ),
            ) from error


def main(argv: list[str] | tuple[str, ...] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-executable", required=True)
    parser.add_argument("--codex-home", required=True)
    parser.add_argument("--codex-binary-digest", required=True)
    parser.add_argument("--codex-home-digest", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--reasoning-effort", required=True)
    parser.add_argument("--timeout-seconds", type=float, required=True)
    parser.add_argument("--experiment-generation", required=True)
    parser.add_argument("--provider-id", required=True)
    parser.add_argument("--endpoint-contract-digest", required=True)
    parser.add_argument("--auth-mode", required=True)
    parser.add_argument("--auth-metadata-digest", required=True)
    parser.add_argument("--provider-home-digest", required=True)
    parser.add_argument("--connect-host", required=True)
    parser.add_argument("--connect-port", type=int, required=True)
    parser.add_argument("--sni-host", required=True)
    parser.add_argument("--path-observation", required=True)
    parser.add_argument("--path-enforced", choices=("false", "true"), required=True)
    parser.add_argument("--credential-material", required=True)
    parser.add_argument("--auth-route-contract-digest", required=True)
    try:
        if argv is None:
            system_argv = sys.argv
            if type(system_argv) is not list or any(
                type(item) is not str for item in list.__iter__(system_argv)
            ):
                raise BridgeError("bridge argv input is invalid")
            raw_argv = list.__getitem__(system_argv, slice(1, None))
        elif type(argv) is list:
            if any(type(item) is not str for item in list.__iter__(argv)):
                raise BridgeError("bridge argv input is invalid")
            raw_argv = list.copy(argv)
        elif type(argv) is tuple:
            if any(type(item) is not str for item in tuple.__iter__(argv)):
                raise BridgeError("bridge argv input is invalid")
            raw_argv = [item for item in tuple.__iter__(argv)]
        else:
            raise BridgeError("bridge argv input is invalid")
        runtime = validate_live_bridge_argv(
            (sys.executable, str(Path(__file__).resolve()), *raw_argv),
            approved_executable=sys.executable,
            expected_entrypoint=Path(__file__).resolve(),
        )
        args = parser.parse_args(raw_argv)
        route_contract: dict[str, object] = {
            "record_type": _HISTORICAL_E3_AUTH_ROUTE_RECORD_TYPE,
            "contract_id": _HISTORICAL_E3_AUTH_ROUTE_CONTRACT_ID,
            "experiment_generation": args.experiment_generation,
            "provider_id": args.provider_id,
            "endpoint_contract_digest": args.endpoint_contract_digest,
            "auth_mode": args.auth_mode,
            "auth_metadata_digest": args.auth_metadata_digest,
            "provider_home_digest": args.provider_home_digest,
            "connect_host": args.connect_host,
            "connect_port": args.connect_port,
            "sni_host": args.sni_host,
            "path_observation": args.path_observation,
            "path_enforced": args.path_enforced == "true",
            "credential_material": args.credential_material,
            "self_digest": args.auth_route_contract_digest,
        }
        output = run_codex_bridge(
            sys.stdin.buffer.read(_MAX_PROMPT_BYTES + 1),
            codex_executable=runtime.codex_executable,
            codex_home=Path(runtime.codex_home),
            route_contract=route_contract,
            codex_binary_digest=runtime.codex_binary_digest,
            codex_home_digest=runtime.codex_home_digest,
            model=runtime.model,
            reasoning_effort=runtime.reasoning_effort,
            timeout_seconds=runtime.timeout_seconds,
        )
    except BridgeError as error:
        sys.stderr.buffer.write(_safe_failure_wire(error.evidence))
        sys.stderr.buffer.flush()
        return 2
    sys.stdout.buffer.write(output)
    sys.stdout.buffer.flush()
    return 0


def validate_e4_bridge_candidate_v3(
    *, auth_route_contract: object
) -> dict[str, object]:
    """Validate the e4 bridge binding without host reads or a child process."""

    from .auth_route import validate_e4_auth_route_contract_v2

    route = validate_e4_auth_route_contract_v2(auth_route_contract)
    return {
        "experiment_generation": route["experiment_generation"],
        "execution_locked": True,
    }


if __name__ == "__main__":  # pragma: no cover - exercised by adapter integration
    raise SystemExit(main())


__all__ = [
    "BRIDGE_MODEL",
    "BRIDGE_REASONING_EFFORT",
    "PROVIDER_HOME_ALLOWLIST",
    "BridgeError",
    "LiveBridgeRuntime",
    "build_codex_argv",
    "canonical_candidate_output",
    "credential_permission_cli_overrides",
    "derive_channel_mode",
    "digest_codex_binary",
    "digest_codex_home",
    "validate_provider_home_shape",
    "main",
    "prepare_codex_home_snapshot",
    "run_codex_bridge",
    "validate_live_bridge_argv",
    "validate_e4_bridge_candidate_v3",
    "validate_codex_exec_argv",
]
