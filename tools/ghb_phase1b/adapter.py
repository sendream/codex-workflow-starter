"""Bounded, no-shell command adapter for the Stage D live-run boundary."""

from __future__ import annotations

import json
import os
import selectors
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .live_boundary import LiveRunPermit


@dataclass(frozen=True, slots=True)
class AgentRequest:
    trial_id: str
    workspace: Path
    prompt: bytes
    timeout_seconds: float
    environment: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class AgentRun:
    return_code: int | None
    timed_out: bool
    stdout: bytes
    stderr: bytes
    wall_ms: int
    token_usage: int | None
    failure_domain: str | None


class AdapterError(ValueError):
    """The command adapter contract is invalid."""


def _token_usage(stdout: bytes) -> int | None:
    """Read only explicit provider usage; never infer tokens from text."""

    for line in stdout.splitlines():
        try:
            value = json.loads(line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(value, Mapping) or "stage_d_usage" not in value:
            continue
        usage = value["stage_d_usage"]
        if not isinstance(usage, Mapping):
            return None
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        if (
            type(input_tokens) is not int
            or type(output_tokens) is not int
            or input_tokens < 0
            or output_tokens < 0
        ):
            return None
        return input_tokens + output_tokens
    return None


class CommandAdapter:
    def __init__(
        self,
        argv: tuple[str, ...],
        *,
        allowed_environment: frozenset[str],
        max_stdout_bytes: int,
        max_stderr_bytes: int,
    ) -> None:
        if not argv or any(not isinstance(item, str) or not item for item in argv):
            raise AdapterError("argv must be a non-empty string tuple")
        if any(value < 1 for value in (max_stdout_bytes, max_stderr_bytes)):
            raise AdapterError("output limits must be positive")
        self.argv = tuple(argv)
        self.allowed_environment = frozenset(allowed_environment)
        self.max_stdout_bytes = max_stdout_bytes
        self.max_stderr_bytes = max_stderr_bytes

    @staticmethod
    def _terminate(process: subprocess.Popen[bytes]) -> None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=1)

    def run(self, request: AgentRequest) -> AgentRun:
        if not request.workspace.is_dir():
            raise AdapterError("workspace must be a directory")
        if type(request.timeout_seconds) not in {int, float} or request.timeout_seconds <= 0:
            raise AdapterError("timeout_seconds must be positive")
        environment = {
            key: value
            for key, value in request.environment.items()
            if key in self.allowed_environment
        }
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                self.argv,
                cwd=request.workspace,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
        except OSError as error:
            return AgentRun(None, False, b"", str(error).encode(), 0, None, "infra")
        timed_out = False
        overflow = False
        buffers = {"stdout": bytearray(), "stderr": bytearray()}
        limits = {"stdout": self.max_stdout_bytes, "stderr": self.max_stderr_bytes}
        streams = {
            process.stdout: "stdout",
            process.stderr: "stderr",
        }
        selector = selectors.DefaultSelector()
        for stream, name in streams.items():
            if stream is None:  # pragma: no cover - Popen contract
                continue
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, name)
        try:
            if process.stdin is not None:
                try:
                    process.stdin.write(request.prompt)
                    process.stdin.close()
                except (BrokenPipeError, OSError):
                    pass
            deadline = time.monotonic() + float(request.timeout_seconds)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    self._terminate(process)
                    break
                events = selector.select(min(remaining, 0.1))
                if not events:
                    if process.poll() is not None:
                        # Continue draining EOF from both pipes.
                        continue
                    continue
                for key, _ in events:
                    stream = key.fileobj
                    name = key.data
                    try:
                        chunk = os.read(stream.fileno(), 65536)
                    except BlockingIOError:
                        continue
                    except OSError:
                        chunk = b""
                    if not chunk:
                        selector.unregister(stream)
                        continue
                    room = limits[name] + 1 - len(buffers[name])
                    if room > 0:
                        buffers[name].extend(chunk[:room])
                    if len(buffers[name]) > limits[name]:
                        overflow = True
                        self._terminate(process)
                        break
                if timed_out or overflow:
                    break
            if timed_out or overflow:
                # The process group is already terminated.  Drain only the
                # bounded prefix; never call communicate() after unbounded
                # output has been observed.
                for key in list(selector.get_map().values()):
                    stream = key.fileobj
                    name = key.data
                    while len(buffers[name]) <= limits[name]:
                        try:
                            chunk = os.read(stream.fileno(), 65536)
                        except (BlockingIOError, OSError):
                            break
                        if not chunk:
                            break
                        room = limits[name] + 1 - len(buffers[name])
                        buffers[name].extend(chunk[:room])
                        if len(buffers[name]) > limits[name]:
                            break
        finally:
            selector.close()
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
            if process.poll() is None:
                self._terminate(process)
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._terminate(process)
        stdout = bytes(buffers["stdout"][: self.max_stdout_bytes])
        stderr = bytes(buffers["stderr"][: self.max_stderr_bytes])
        wall_ms = int((time.monotonic() - started) * 1000)
        over_limit = overflow or len(buffers["stdout"]) > self.max_stdout_bytes or len(buffers["stderr"]) > self.max_stderr_bytes
        if timed_out:
            return AgentRun(None, True, stdout, stderr, wall_ms, None, "candidate")
        if over_limit:
            return AgentRun(process.returncode, False, stdout, stderr, wall_ms, None, "candidate")
        return_code = process.returncode
        failure = None if return_code == 0 else "candidate"
        return AgentRun(
            return_code,
            False,
            stdout,
            stderr,
            wall_ms,
            _token_usage(stdout),
            failure,
        )


class AuthorizedCommandAdapter:
    """Adapter wrapper only constructible with a validated live permit."""

    def __init__(self, delegate: CommandAdapter, permit: object) -> None:
        if not isinstance(permit, LiveRunPermit):
            raise AdapterError("a sealed LiveRunPermit is required")
        approved = permit.boundary.get("approved_argv")
        if not isinstance(delegate, CommandAdapter):
            raise AdapterError("authorized adapter requires CommandAdapter")
        if not isinstance(approved, (list, tuple)) or tuple(delegate.argv) != tuple(approved):
            raise AdapterError("adapter argv is not bound to the live permit")
        self._delegate = delegate
        self.permit = permit
        self.argv = delegate.argv

    def run(self, request: AgentRequest) -> AgentRun:
        return self._delegate.run(request)


__all__ = [
    "AdapterError",
    "AgentRequest",
    "AgentRun",
    "AuthorizedCommandAdapter",
    "CommandAdapter",
]
