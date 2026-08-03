"""Bounded, no-shell command adapter for the Stage D live-run boundary."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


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
        try:
            stdout, stderr = process.communicate(
                input=request.prompt,
                timeout=float(request.timeout_seconds),
            )
        except subprocess.TimeoutExpired as error:
            timed_out = True
            self._terminate(process)
            try:
                drained_stdout, drained_stderr = process.communicate(timeout=1)
            except subprocess.TimeoutExpired:
                drained_stdout, drained_stderr = b"", b""
            stdout = drained_stdout or (
                error.stdout if isinstance(error.stdout, bytes) else b""
            )
            stderr = drained_stderr or (
                error.stderr if isinstance(error.stderr, bytes) else b""
            )
        wall_ms = int((time.monotonic() - started) * 1000)
        stdout_length = len(stdout)
        stderr_length = len(stderr)
        stdout = bytes(stdout[: self.max_stdout_bytes])
        stderr = bytes(stderr[: self.max_stderr_bytes])
        over_limit = (
            stdout_length > self.max_stdout_bytes
            or stderr_length > self.max_stderr_bytes
        )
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


__all__ = ["AdapterError", "AgentRequest", "AgentRun", "CommandAdapter"]
