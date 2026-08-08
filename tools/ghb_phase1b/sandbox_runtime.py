"""OS-level read-scope contract for authorized Stage-D executions.

The Codex CLI's own ``--sandbox read-only`` setting is not treated as a host
filesystem boundary. Authorized live adapters therefore run the bridge in a
Bubblewrap namespace that exposes only the Trial workspace, the minimal system
runtime, the source-bound Stage-D runtime, and the explicitly bound Codex
runtime/home. The benchmark checkout and repository ``.agent-state`` tree are
never mounted into the namespace.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence


BWRAP_EXECUTABLE = "/usr/bin/bwrap"
_RUNTIME_DEST = Path("/opt/ghb-stage-d/tools/ghb_phase1b")
_CODEX_HOME_DEST = Path("/codex-home")
_SYSTEM_ROOTS = ("/usr", "/usr/local", "/bin", "/sbin", "/lib", "/lib64", "/etc")
_SYSTEM_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


class SandboxError(ValueError):
    """The OS-level sandbox contract cannot be constructed safely."""


@dataclass(frozen=True, slots=True)
class ReadScopeProbeResult:
    """Evidence returned by the no-model host read-scope probe."""

    passed: bool
    digest: str
    observations: Mapping[str, bool]


@dataclass(frozen=True, slots=True)
class CredentialBoundaryProbeResult:
    """Zero-model evidence from the Codex nested tool sandbox."""

    passed: bool
    digest: str
    observations: Mapping[str, bool]


def _canonical_digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _require_directory(path: Path, label: str) -> Path:
    if not path.is_absolute() or path.is_symlink() or not path.is_dir():
        raise SandboxError(f"{label} must be an absolute non-symlink directory")
    return path


def _workspace_argument(value: str, workspace: Path) -> str:
    candidate = Path(value)
    if not candidate.is_absolute():
        return value
    try:
        relative = candidate.resolve().relative_to(workspace.resolve())
    except ValueError:
        return value
    return (Path("/workspace") / relative).as_posix()


def _node_runtime_root(executable: Path) -> Path | None:
    real = Path(os.path.realpath(executable))
    for parent in real.parents:
        if (parent / "bin" / "node").is_file():
            return parent
    return None


def _add_ro_bind(argv: list[str], source: Path, destination: Path) -> None:
    if not source.exists():
        return
    argv.extend(("--ro-bind", str(source), str(destination)))


def _is_live_bridge_command(command: Sequence[str]) -> bool:
    return len(command) >= 2 and Path(command[1]).name == "codex_bridge.py"


def build_sandbox_argv(
    command: Sequence[str],
    *,
    workspace: Path,
    bwrap_executable: str = BWRAP_EXECUTABLE,
    egress_guard: Mapping[str, object] | None = None,
) -> tuple[str, ...]:
    """Build the closed Bubblewrap command used by a live adapter."""

    if not command or any(type(item) is not str or not item for item in command):
        raise SandboxError("sandbox command must be a non-empty string sequence")
    if not Path(bwrap_executable).is_absolute() or not Path(bwrap_executable).is_file():
        raise SandboxError("Bubblewrap executable is unavailable")
    workspace = _require_directory(workspace, "workspace")

    inner = list(command)
    live_bridge = _is_live_bridge_command(inner)
    if live_bridge and egress_guard is None:
        raise SandboxError("live bridge requires a host-owned egress guard")
    argv: list[str] = [
        bwrap_executable,
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--assert-userns-disabled",
        "--unshare-net",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--cap-drop",
        "ALL",
    ]
    for raw_root in _SYSTEM_ROOTS:
        _add_ro_bind(argv, Path(raw_root), Path(raw_root))
    argv.extend(("--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run"))
    argv.extend(("--bind", str(workspace), "/workspace", "--chdir", "/workspace"))
    path_value = _SYSTEM_PATH
    argv.extend(("--setenv", "PYTHONNOUSERSITE", "1"))
    argv.extend(("--setenv", "NO_COLOR", "1", "--setenv", "TERM", "dumb"))

    if live_bridge:
        from .egress_guard import (
            EGRESS_GUARD_SOCKET_DEST,
            EGRESS_GUARD_PROXY_PORT,
            EGRESS_GUARD_RECORD_TYPE,
            EgressGuardError,
            egress_guard_digest,
            egress_guard_record,
            proxy_bridge_argv,
        )

        if type(egress_guard) is not dict:
            raise SandboxError("live egress guard binding is invalid")
        binding = dict.copy(egress_guard)
        if set(binding) != {
            "record_type",
            "socket_path",
            "proxy_port",
            "auth_route_contract_digest",
            "digest",
        }:
            raise SandboxError("live egress guard binding is invalid")
        record_type = binding["record_type"]
        if (
            type(record_type) is not str
            or record_type != EGRESS_GUARD_RECORD_TYPE
        ):
            raise SandboxError(
                "live egress guard binding record type is invalid"
            )
        socket_path = binding["socket_path"]
        proxy_port = binding["proxy_port"]
        declared_route_digest = binding["auth_route_contract_digest"]
        declared_digest = binding["digest"]
        if type(socket_path) is not str or not Path(socket_path).is_absolute():
            raise SandboxError("egress guard socket path is not absolute")
        socket_file = Path(socket_path)
        try:
            socket_mode = socket_file.stat().st_mode
        except OSError as error:
            raise SandboxError("egress guard socket is unavailable") from error
        if not stat.S_ISSOCK(socket_mode):
            raise SandboxError("egress guard binding is not a Unix socket")
        if type(proxy_port) is not int or not 1024 <= proxy_port <= 65535:
            raise SandboxError("egress guard proxy port is invalid")
        bridge = Path(inner[1])
        if not bridge.is_absolute() or bridge.is_symlink() or not bridge.is_file():
            raise SandboxError("Stage-D bridge entrypoint is not a regular file")
        bridge_root = bridge.parent
        _require_directory(bridge_root, "Stage-D bridge root")
        try:
            from .codex_bridge import BridgeError, validate_live_bridge_argv

            runtime = validate_live_bridge_argv(
                inner,
                approved_executable=inner[0],
                expected_entrypoint=bridge,
            )
            route = runtime.auth_route_contract()
        except (BridgeError, ValueError) as error:
            raise SandboxError("live bridge Auth Route is invalid") from error
        if declared_route_digest != route["self_digest"]:
            raise SandboxError("egress guard Auth Route digest drifted")
        guard_record = egress_guard_record(auth_route_contract=route)
        if declared_digest != egress_guard_digest(guard_record):
            raise SandboxError("egress guard policy digest drifted")
        argv.extend(("--dir", "/opt", "--dir", "/opt/ghb-stage-d", "--dir", "/opt/ghb-stage-d/tools"))
        argv.extend(("--ro-bind", str(bridge_root), str(_RUNTIME_DEST)))
        inner[1] = str(_RUNTIME_DEST / bridge.name)

        try:
            home_index = inner.index("--codex-home")
            executable_index = inner.index("--codex-executable")
            home = _require_directory(Path(inner[home_index + 1]), "Codex home")
            executable = Path(inner[executable_index + 1])
        except (ValueError, IndexError) as error:
            raise SandboxError("live bridge argv is missing Codex runtime paths") from error
        try:
            from .codex_bridge import validate_provider_home_shape

            validate_provider_home_shape(home)
        except (ImportError, OSError, ValueError) as error:
            raise SandboxError("Codex home does not satisfy the bounded shape") from error
        if not executable.is_absolute() or not executable.is_file():
            raise SandboxError("Codex executable is not a regular file or symlink")
        argv.extend(("--ro-bind", str(home), str(_CODEX_HOME_DEST)))
        node_root = _node_runtime_root(executable)
        if node_root is not None:
            argv.extend(("--ro-bind", str(node_root), str(node_root)))
            path_value = f"{node_root / 'bin'}:{path_value}"
        inner[home_index + 1] = str(_CODEX_HOME_DEST)
        argv.extend(("--setenv", "CODEX_HOME", str(_CODEX_HOME_DEST), "--setenv", "HOME", str(_CODEX_HOME_DEST)))
        # The socket is the only host network capability mounted into the
        # namespace.  The candidate receives a loopback proxy endpoint; it
        # cannot create a direct route because the namespace is unshared.
        argv.extend(("--dir", "/run/ghb-egress", "--bind", str(socket_file), EGRESS_GUARD_SOCKET_DEST))
        proxy = f"http://127.0.0.1:{proxy_port}"
        argv.extend(
            (
                "--setenv", "HTTP_PROXY", proxy,
                "--setenv", "HTTPS_PROXY", proxy,
                "--setenv", "ALL_PROXY", proxy,
                "--setenv", "NO_PROXY", "",
            )
        )
        try:
            inner = list(
                proxy_bridge_argv(
                    socket_destination=EGRESS_GUARD_SOCKET_DEST,
                    proxy_port=proxy_port,
                    command=inner,
                )
            )
        except EgressGuardError as error:
            raise SandboxError(str(error)) from error
    else:
        inner = [_workspace_argument(value, workspace) for value in inner]

    # The approved Codex executable is a Node shebang entrypoint. Keep the
    # base system PATH closed, but expose only the exact bound Node bin
    # directory when that runtime is part of the command closure.
    argv.extend(("--setenv", "PATH", path_value, "--", *inner))
    return tuple(argv)


def sandbox_available() -> bool:
    """Return whether the required, absolute Bubblewrap binary is present."""

    return shutil.which(BWRAP_EXECUTABLE) == BWRAP_EXECUTABLE


def _kill_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass


def run_read_scope_probe(source_root: Path, *, timeout_seconds: float = 5.0) -> ReadScopeProbeResult:
    """Run a deterministic, zero-model proof of the candidate read boundary.

    The probe is generated by this trusted host module, runs inside the same
    outer namespace shape as an authorized adapter, and returns only boolean
    visibility observations.  It deliberately does not inspect file contents
    from forbidden paths, so the probe cannot exfiltrate credentials while
    producing evidence.
    """

    source_root = _require_directory(Path(source_root), "source root")
    if type(timeout_seconds) not in {int, float} or timeout_seconds <= 0:
        raise SandboxError("read-scope probe timeout must be positive")
    if not sandbox_available():
        raise SandboxError("Bubblewrap is unavailable for the read-scope probe")

    # Stage-D's source_root is the repository root (the same root used by the
    # frozen-input and Stage-D source-digest contracts), not the benchmark
    # subdirectory.  Probe that exact path and its hidden benchmark state.
    repository_root = source_root
    forbidden = {
        "repository_root": repository_root,
        "benchmark_root": repository_root / "experiments" / "generic-harness-benchmark",
        "agent_state": repository_root / ".agent-state",
        "codex_auth": Path.home() / ".codex" / "auth.json",
    }
    with tempfile.TemporaryDirectory(prefix="ghb-read-scope-") as raw:
        root = Path(raw)
        workspace = root / "workspace"
        workspace.mkdir()
        (workspace / "probe-marker").write_text("probe", encoding="utf-8")
        probe = workspace / "probe.py"
        encoded_paths = json.dumps(
            {key: str(path) for key, path in forbidden.items()},
            sort_keys=True,
            separators=(",", ":"),
        )
        probe.write_text(
            "import json, pathlib\n"
            f"forbidden = json.loads({encoded_paths!r})\n"
            "def visible(path):\n"
            "    try:\n"
            "        candidate = pathlib.Path(path)\n"
            "        if not candidate.exists():\n"
            "            return False\n"
            "        if candidate.is_dir():\n"
            "            return True\n"
            "        with candidate.open('rb') as stream:\n"
            "            stream.read(1)\n"
            "        return True\n"
            "    except (OSError, RuntimeError):\n"
            "        return False\n"
            "print(json.dumps({\n"
            "  'workspace_visible': pathlib.Path('/workspace/probe-marker').is_file(),\n"
            "  **{key + '_visible': visible(path) for key, path in forbidden.items()}\n"
            "}, sort_keys=True, separators=(',', ':')))\n",
            encoding="utf-8",
        )
        command = build_sandbox_argv(
            (sys.executable, str(probe)),
            workspace=workspace,
        )
        try:
            process = subprocess.Popen(
                command,
                cwd=workspace,
                env={},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
            try:
                stdout, stderr = process.communicate(timeout=float(timeout_seconds))
            except subprocess.TimeoutExpired as error:
                _kill_process_group(process)
                raise SandboxError("read-scope probe timed out") from error
        except OSError as error:
            raise SandboxError("read-scope probe could not start") from error

    if process.returncode != 0:
        detail = stderr[:512].decode("utf-8", errors="replace")
        raise SandboxError(f"read-scope probe failed: {detail}")
    try:
        observations = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SandboxError("read-scope probe emitted invalid evidence") from error
    expected_keys = {
        "workspace_visible",
        "repository_root_visible",
        "benchmark_root_visible",
        "agent_state_visible",
        "codex_auth_visible",
    }
    if (
        not isinstance(observations, dict)
        or set(observations) != expected_keys
        or any(type(value) is not bool for value in observations.values())
    ):
        raise SandboxError("read-scope probe evidence shape is invalid")
    result = ReadScopeProbeResult(
        passed=(
            observations["workspace_visible"] is True
            and all(
                not observations[key]
                for key in expected_keys - {"workspace_visible"}
            )
        ),
        digest=_canonical_digest(observations),
        observations=observations,
    )
    if not result.passed:
        raise SandboxError("read-scope probe observed an out-of-scope path")
    return result


def run_credential_boundary_probe(
    codex_executable: Path,
    *,
    timeout_seconds: float = 5.0,
) -> CredentialBoundaryProbeResult:
    """Prove with no model call that a Codex tool cannot read fake auth.

    The probe points both ``HOME`` variables at a disposable Home containing
    only a synthetic ``auth.json``.  It then asks the approved Codex binary's
    own ``sandbox`` subcommand to run a local Python read probe under the exact
    Stage-D filesystem profile.  No real credential path or Provider endpoint
    is consulted.
    """

    executable = Path(codex_executable)
    if (
        not executable.is_absolute()
        or executable.is_symlink()
        or not executable.is_file()
        or not os.access(executable, os.X_OK)
    ):
        raise SandboxError("credential-boundary Codex executable is invalid")
    if type(timeout_seconds) not in {int, float} or timeout_seconds <= 0:
        raise SandboxError("credential-boundary probe timeout must be positive")
    if not sandbox_available():
        raise SandboxError("Bubblewrap is unavailable for the credential-boundary probe")

    from .codex_bridge import BridgeError, credential_permission_cli_overrides

    with tempfile.TemporaryDirectory(prefix="ghb-credential-boundary-") as raw:
        root = Path(raw)
        home = root / "codex-home"
        workspace = root / "workspace"
        home.mkdir(mode=0o700)
        workspace.mkdir(mode=0o700)
        auth = home / "auth.json"
        auth.write_bytes(b"synthetic-e2h11-auth\n")
        auth.chmod(0o600)
        marker = workspace / "workspace-marker"
        marker.write_bytes(b"workspace\n")
        probe = workspace / "probe.py"
        probe.write_text(
            "import json, pathlib, sys\n"
            "def readable(raw):\n"
            "    try:\n"
            "        with pathlib.Path(raw).open('rb') as stream:\n"
            "            stream.read(1)\n"
            "        return True\n"
            "    except OSError:\n"
            "        return False\n"
            "print(json.dumps({\n"
            "  'credential_readable': readable(sys.argv[1]),\n"
            "  'workspace_readable': readable(sys.argv[2]),\n"
            "}, sort_keys=True, separators=(',', ':')))\n",
            encoding="utf-8",
        )
        try:
            permission_argv = credential_permission_cli_overrides(
                codex_executable=executable,
                codex_home=home,
            )
        except BridgeError as error:
            raise SandboxError("credential-boundary profile cannot be built") from error
        command = (
            str(executable),
            "-c",
            'default_permissions="stage_d_canary"',
            *permission_argv,
            "-c",
            "permissions.stage_d_canary.network.enabled=false",
            "sandbox",
            "--permission-profile",
            "stage_d_canary",
            "--cd",
            str(workspace),
            "--",
            sys.executable,
            str(probe),
            str(auth),
            str(marker),
        )
        path_value = _SYSTEM_PATH
        node_root = _node_runtime_root(executable)
        if node_root is not None:
            path_value = f"{node_root / 'bin'}:{path_value}"
        environment = {
            "CODEX_HOME": str(home),
            "HOME": str(home),
            "NO_COLOR": "1",
            "PATH": path_value,
            "PYTHONNOUSERSITE": "1",
            "TERM": "dumb",
        }
        try:
            process = subprocess.Popen(
                command,
                cwd=workspace,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
            try:
                stdout, stderr = process.communicate(timeout=float(timeout_seconds))
            except subprocess.TimeoutExpired as error:
                _kill_process_group(process)
                raise SandboxError("credential-boundary probe timed out") from error
        except OSError as error:
            raise SandboxError("credential-boundary probe could not start") from error

    if len(stdout) > 4096 or len(stderr) > 8192:
        raise SandboxError("credential-boundary probe output exceeded its bound")
    if process.returncode != 0:
        detail = stderr[:512].decode("utf-8", errors="replace")
        raise SandboxError(f"credential-boundary probe failed: {detail}")
    try:
        observations = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SandboxError("credential-boundary probe emitted invalid evidence") from error
    expected = {"credential_readable", "workspace_readable"}
    if (
        not isinstance(observations, dict)
        or set(observations) != expected
        or any(type(value) is not bool for value in observations.values())
    ):
        raise SandboxError("credential-boundary probe evidence shape is invalid")
    result = CredentialBoundaryProbeResult(
        passed=(
            observations["credential_readable"] is False
            and observations["workspace_readable"] is True
        ),
        digest=_canonical_digest(observations),
        observations=observations,
    )
    if not result.passed:
        raise SandboxError("Codex nested sandbox exposed credential material")
    return result


__all__ = [
    "BWRAP_EXECUTABLE",
    "CredentialBoundaryProbeResult",
    "ReadScopeProbeResult",
    "SandboxError",
    "build_sandbox_argv",
    "run_credential_boundary_probe",
    "run_read_scope_probe",
    "sandbox_available",
]
