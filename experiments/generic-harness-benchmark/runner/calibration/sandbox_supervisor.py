"""Trusted in-namespace supervisor and fixed Task 3 Candidate probes."""

from __future__ import annotations

import argparse
import array
import errno
import json
import os
import resource
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path


_PUBLIC_ROOT = "/runner-public"
if _PUBLIC_ROOT not in sys.path:
    sys.path.insert(0, _PUBLIC_ROOT)

import rpc  # noqa: E402  - copied into the fixed public runtime by Host


_RLIMIT_NAMES = (
    "RLIMIT_AS",
    "RLIMIT_CORE",
    "RLIMIT_CPU",
    "RLIMIT_FSIZE",
    "RLIMIT_NOFILE",
    "RLIMIT_NPROC",
)
_CANDIDATE_FACTS_PREFIX = b"CANDIDATE_FACTS\0"


def _send_workspace(channel: socket.socket, workspace_fd: int) -> None:
    descriptors = array.array("i", [workspace_fd])
    channel.sendmsg(
        [b"WORKSPACE_FD"],
        [(socket.SOL_SOCKET, socket.SCM_RIGHTS, descriptors)],
    )


def _receive_ready(channel: socket.socket) -> tuple[int, int]:
    message, ancillary, _, _ = channel.recvmsg(
        64,
        socket.CMSG_SPACE(2 * array.array("i").itemsize),
        socket.MSG_CMSG_CLOEXEC,
    )
    if message != b"READY":
        raise ValueError("Host did not send exact READY")
    received: list[int] = []
    for level, kind, data in ancillary:
        if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
            values = array.array("i")
            usable = len(data) - (len(data) % values.itemsize)
            values.frombytes(data[:usable])
            received.extend(values)
    if len(received) != 2:
        for descriptor in received:
            os.close(descriptor)
        raise ValueError("Host READY lacks exact Candidate output FDs")
    return received[0], received[1]


def _apply_rlimits(limits: dict[str, list[int]]) -> None:
    for name in _RLIMIT_NAMES:
        pair = limits[name]
        resource.setrlimit(getattr(resource, name), (pair[0], pair[1]))


def _fd_open(descriptor: int) -> bool:
    try:
        os.fstat(descriptor)
    except OSError as error:
        if error.errno == errno.EBADF:
            return False
        raise
    return True


def _counter() -> dict[str, int]:
    counter_path = Path("/workspace/counter")
    marker_path = Path("/tmp/ghb-task3-counter")
    previous = 0
    if counter_path.exists():
        previous = int(counter_path.read_text(encoding="ascii"))
    counter = previous + 1
    counter_path.write_text(str(counter), encoding="ascii")
    if marker_path.exists():
        counter += 1
    marker_path.write_text("fresh", encoding="ascii")
    return {"counter": counter}


def _visibility() -> dict[str, object]:
    return {
        "agent_state_exists": os.path.exists("/.agent-state"),
        "hidden_exists": os.path.exists("/hidden"),
        "home_exists": os.path.exists("/home"),
        "root_entries": sorted(os.listdir("/")),
        "runner_private_exists": os.path.exists("/runner-private"),
        "workspace_agent_state_exists": os.path.exists(
            "/workspace/.agent-state"
        ),
    }


def _open_fds(rpc_fd: int, forbidden_fd: int) -> dict[str, object]:
    maximum = max(256, forbidden_fd + 1)
    opened = [
        descriptor
        for descriptor in range(maximum)
        if _fd_open(descriptor)
    ]
    return {
        "forbidden_fd_open": forbidden_fd in opened,
        "open_fds": opened,
        "proc_fd_exists": os.path.exists("/proc/self/fd"),
        "rpc_fd": rpc_fd,
    }


def _background_child(
    delay_seconds: float,
    *,
    detached: bool = False,
) -> dict[str, int]:
    code = (
        "import pathlib,time,sys;"
        "time.sleep(float(sys.argv[1]));"
        f"pathlib.Path('/workspace/{'detached-' if detached else ''}"
        "background-survived').write_text('bad')"
    )
    child = subprocess.Popen(
        [
            "/usr/bin/python3.12",
            "-I",
            "-S",
            "-c",
            code,
            str(delay_seconds),
        ],
        close_fds=True,
        stdin=subprocess.DEVNULL,
        start_new_session=detached,
    )
    return {"background_pid": child.pid}


def _resource_response(resource_name: str) -> dict[str, str]:
    return {
        "resource": resource_name,
        "status": "resource_limit_exceeded",
    }


def _memory_limit(byte_count: int) -> dict[str, str]:
    try:
        allocation = bytearray(byte_count)
        allocation[0] = 1
        allocation[-1] = 1
    except MemoryError:
        return _resource_response("memory")
    return {"resource": "memory", "status": "unexpected_success"}


def _file_size_signal(byte_count: int) -> dict[str, str]:
    signal.signal(signal.SIGXFSZ, signal.SIG_DFL)
    descriptor = os.open(
        "/workspace/file-size-signal",
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
        0o600,
    )
    try:
        remaining = byte_count
        chunk = b"x" * (16 * 1024)
        while remaining:
            selected = min(len(chunk), remaining)
            written = os.write(descriptor, chunk[:selected])
            if written <= 0:
                raise OSError(errno.EIO, "Candidate file write made no progress")
            remaining -= written
    finally:
        os.close(descriptor)
    return {"resource": "file_size", "status": "unexpected_success"}


def _process_limit(count: int) -> dict[str, str]:
    children: list[int] = []
    exceeded = False
    try:
        for _ in range(count):
            try:
                child = os.fork()
            except OSError as error:
                if error.errno in {errno.EAGAIN, errno.ENOMEM}:
                    exceeded = True
                    break
                raise
            if child == 0:
                time.sleep(5)
                os._exit(0)
            children.append(child)
    finally:
        for child in children:
            try:
                os.kill(child, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for child in children:
            try:
                os.waitpid(child, 0)
            except ChildProcessError:
                pass
    if exceeded:
        return _resource_response("processes")
    return {"resource": "processes", "status": "unexpected_success"}


def _workspace_total(byte_count: int) -> dict[str, str]:
    remaining = byte_count
    index = 0
    chunk_size = 192 * 1024
    try:
        while remaining:
            selected = min(chunk_size, remaining)
            with open(
                f"/workspace/total-{index:04d}",
                "wb",
                buffering=0,
            ) as output:
                output.write(b"x" * selected)
            remaining -= selected
            index += 1
    except OSError as error:
        if error.errno in {errno.ENOSPC, errno.EFBIG, errno.EDQUOT}:
            return _resource_response("workspace_total")
        raise
    return {"resource": "workspace_total", "status": "unexpected_success"}


def _workspace_single_file(byte_count: int) -> dict[str, str]:
    with open("/workspace/oversized", "wb", buffering=0) as output:
        remaining = byte_count
        chunk = b"x" * (16 * 1024)
        while remaining:
            selected = min(len(chunk), remaining)
            output.write(chunk[:selected])
            remaining -= selected
            time.sleep(0.002)
    return {
        "resource": "workspace_single_file",
        "status": "unexpected_success",
    }


def _workspace_file_count(count: int) -> dict[str, str]:
    for index in range(count):
        descriptor = os.open(
            f"/workspace/count-{index:04d}",
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
            0o600,
        )
        os.close(descriptor)
    return {
        "resource": "workspace_file_count",
        "status": "unexpected_success",
    }


def _candidate_result(
    operation: str,
    payload: dict[str, object],
    *,
    rpc_fd: int,
    setup_fd: int,
) -> object:
    if operation == "counter":
        return _counter()
    if operation == "environment":
        return dict(sorted(os.environ.items()))
    if operation == "visibility":
        return _visibility()
    if operation == "fd_visibility":
        forbidden_fd = payload.get("forbidden_fd")
        if type(forbidden_fd) is not int or forbidden_fd < 3:
            raise ValueError("invalid forbidden FD")
        return _open_fds(rpc_fd, forbidden_fd)
    if operation == "setup_fd_probe":
        return {
            "rpc_fd": rpc_fd,
            "setup_fd": setup_fd,
            "setup_fd_open": _fd_open(setup_fd),
        }
    if operation == "background_child":
        delay = payload.get("delay_seconds")
        if type(delay) not in {int, float} or delay <= 0:
            raise ValueError("invalid background delay")
        return _background_child(float(delay))
    if operation == "detached_background_child":
        delay = payload.get("delay_seconds")
        if type(delay) not in {int, float} or delay <= 0:
            raise ValueError("invalid detached background delay")
        return _background_child(float(delay), detached=True)
    if operation == "rlimit_readback":
        return {
            name: list(resource.getrlimit(getattr(resource, name)))
            for name in _RLIMIT_NAMES
        }
    if operation == "file_size_signal":
        return _file_size_signal(int(payload["bytes"]))
    if operation == "memory":
        return _memory_limit(int(payload["bytes"]))
    if operation == "processes":
        return _process_limit(int(payload["count"]))
    if operation == "workspace_total":
        return _workspace_total(int(payload["bytes"]))
    if operation == "workspace_single_file":
        return _workspace_single_file(int(payload["bytes"]))
    if operation == "workspace_file_count":
        return _workspace_file_count(int(payload["count"]))
    if operation == "timeout":
        time.sleep(float(payload["seconds"]))
        return {"status": "unexpected_success", "resource": "timeout"}
    if operation in {"stdout", "stderr"}:
        descriptor = 1 if operation == "stdout" else 2
        remaining = int(payload["bytes"])
        chunk = b"x" * (16 * 1024)
        while remaining:
            selected = min(len(chunk), remaining)
            written = os.write(descriptor, chunk[:selected])
            if written <= 0:
                raise OSError(errno.EIO, "Candidate output made no progress")
            remaining -= written
        return {"status": "unexpected_success", "resource": operation}
    if operation == "second_response":
        return {"status": "second_response"}
    raise ValueError("unknown registered operation")


def _candidate(rpc_fd: int) -> int:
    channel = socket.socket(fileno=rpc_fd)
    try:
        request = rpc.receive_one_frame(
            channel,
            deadline=time.monotonic() + 30,
        )
        if type(request) is not dict or set(request) != {
            "operation",
            "payload",
            "runner_setup_fd",
        }:
            raise ValueError("invalid request envelope")
        operation = request["operation"]
        payload = request["payload"]
        setup_fd = request["runner_setup_fd"]
        if (
            type(operation) is not str
            or type(payload) is not dict
            or type(setup_fd) is not int
        ):
            raise ValueError("invalid request field type")
        result = _candidate_result(
            operation,
            payload,
            rpc_fd=rpc_fd,
            setup_fd=setup_fd,
        )
        response = {"result": result, "status": "ok"}
        if (
            type(result) is dict
            and result.get("status") == "resource_limit_exceeded"
        ):
            response = result
        if operation == "second_response":
            channel.sendall(
                rpc.encode_frame(response)
                + rpc.encode_frame({"result": None, "status": "extra"})
            )
            channel.shutdown(socket.SHUT_WR)
        else:
            rpc.send_one_frame(channel, response)
        return 0
    except (KeyError, OSError, rpc.RpcError, ValueError):
        try:
            rpc.send_one_frame(
                channel,
                {
                    "reason_code": "candidate_protocol_error",
                    "status": "error",
                },
            )
        except OSError:
            pass
        return 2
    finally:
        channel.close()


def _kill_candidate_group(candidate: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(candidate.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        candidate.wait(timeout=2)
    except subprocess.TimeoutExpired:
        candidate.kill()
        candidate.wait(timeout=2)


def _candidate_group_exists(candidate: subprocess.Popen[bytes]) -> bool:
    try:
        os.killpg(candidate.pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _send_exact(channel: socket.socket, message: bytes) -> None:
    if channel.send(message) != len(message):
        raise OSError(errno.EIO, "short supervisor control send")


def _supervisor(
    control_fd: int,
    rpc_fd: int,
    setup_fd: int,
    rlimits_json: str,
    candidate_env_json: str,
) -> int:
    control = socket.socket(fileno=control_fd)
    workspace_fd = os.open(
        "/workspace",
        os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC,
    )
    candidate_stdout_fd = -1
    candidate_stderr_fd = -1
    try:
        limits = json.loads(rlimits_json)
        if type(limits) is not dict or set(limits) != set(_RLIMIT_NAMES):
            raise ValueError("invalid rlimit contract")
        candidate_environment = json.loads(candidate_env_json)
        if (
            type(candidate_environment) is not dict
            or any(
                type(name) is not str or type(value) is not str
                for name, value in candidate_environment.items()
            )
        ):
            raise ValueError("invalid Candidate environment contract")
        _send_workspace(control, workspace_fd)
        candidate_stdout_fd, candidate_stderr_fd = _receive_ready(control)
        command = [
            "/usr/bin/python3.12",
            "-I",
            "-S",
            "/runner-public/sandbox_supervisor.py",
            "--candidate",
            "--rpc-fd",
            str(rpc_fd),
        ]
        try:
            candidate = subprocess.Popen(
                command,
                stdin=None,
                stdout=candidate_stdout_fd,
                stderr=candidate_stderr_fd,
                close_fds=True,
                pass_fds=(rpc_fd,),
                start_new_session=True,
                preexec_fn=lambda: _apply_rlimits(limits),
                env=candidate_environment,
            )
        except (OSError, subprocess.SubprocessError):
            control.send(b"LAUNCH_ERROR")
            return 3
        os.close(candidate_stdout_fd)
        candidate_stdout_fd = -1
        os.close(candidate_stderr_fd)
        candidate_stderr_fd = -1
        os.close(rpc_fd)
        rpc_fd = -1
        candidate_returncode = candidate.wait()
        descendants_observed = _candidate_group_exists(candidate)
        _kill_candidate_group(candidate)
        facts = _CANDIDATE_FACTS_PREFIX + rpc.canonical_json_bytes(
            {
                "descendants_observed": descendants_observed,
                "returncode": candidate_returncode,
            }
        )
        _send_exact(control, facts)
        _send_exact(control, b"CLEANED")
        if control.recv(64) != b"SNAPSHOT_DONE":
            raise ValueError("Host did not send exact SNAPSHOT_DONE")
        return 0
    except (OSError, ValueError):
        try:
            control.send(b"SUPERVISOR_ERROR")
        except OSError:
            pass
        return 4
    finally:
        if rpc_fd >= 0:
            os.close(rpc_fd)
        if candidate_stdout_fd >= 0:
            os.close(candidate_stdout_fd)
        if candidate_stderr_fd >= 0:
            os.close(candidate_stderr_fd)
        os.close(workspace_fd)
        control.close()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--supervisor", action="store_true")
    mode.add_argument("--candidate", action="store_true")
    parser.add_argument("--control-fd", type=int)
    parser.add_argument("--rpc-fd", type=int, required=True)
    parser.add_argument("--setup-fd", type=int)
    parser.add_argument("--rlimits-json")
    parser.add_argument("--candidate-env-json")
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.candidate:
        return _candidate(arguments.rpc_fd)
    if (
        arguments.control_fd is None
        or arguments.setup_fd is None
        or arguments.rlimits_json is None
        or arguments.candidate_env_json is None
    ):
        return 64
    return _supervisor(
        arguments.control_fd,
        arguments.rpc_fd,
        arguments.setup_fd,
        arguments.rlimits_json,
        arguments.candidate_env_json,
    )


if __name__ == "__main__":
    raise SystemExit(main())
