"""Small POSIX supervisor used to close detached descendants after a run.

The adapter owns the supervisor process group.  The target inherits the
supervisor's process group and receives ``SIGKILL`` when its parent supervisor
exits (Linux ``PR_SET_PDEATHSIG``).  A target that calls ``setsid`` therefore
cannot leave a child alive after the adapter has observed the target exit.
"""

from __future__ import annotations

import ctypes
import os
import signal
import subprocess
import sys
import time


def _prctl(option: int, value: int) -> bool:
    if os.name != "posix":
        return False
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        result = libc.prctl(option, value)
    except (AttributeError, OSError):
        return False
    return result == 0


def _set_parent_death_signal() -> None:
    if not _prctl(1, signal.SIGKILL):  # PR_SET_PDEATHSIG
        os._exit(125)
    if os.getppid() == 1:
        os._exit(125)


def _proc_parent_map() -> dict[int, int] | None:
    parents: dict[int, int] = {}
    proc = "/proc"
    if not os.path.isdir(proc):
        return None
    try:
        entries = os.listdir(proc)
    except OSError:
        return None
    for entry in entries:
        if not entry.isdigit():
            continue
        try:
            status = open(os.path.join(proc, entry, "status"), encoding="ascii")
            with status:
                parent_line = next(
                    line for line in status if line.startswith("PPid:")
                )
            parents[int(entry)] = int(parent_line.split()[1])
        except (OSError, StopIteration, ValueError):
            continue
    return parents


def _descendants(root_pid: int) -> set[int]:
    parents = _proc_parent_map()
    if parents is None:
        return set()
    result: set[int] = set()
    frontier = {root_pid}
    while frontier:
        children = {
            pid for pid, parent in parents.items() if parent in frontier and pid != root_pid
        }
        children -= result
        if not children:
            break
        result.update(children)
        frontier = children
    return result


def _kill_descendants(root_pid: int) -> bool:
    """Kill and reap every child adopted by this subreaper."""

    if not _prctl(36, 1):  # PR_SET_CHILD_SUBREAPER
        return False
    if not os.path.isdir("/proc"):
        return False
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        descendants = _descendants(root_pid)
        if not descendants:
            return True
        for pid in descendants:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        while True:
            try:
                waited, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if waited == 0:
                break
        time.sleep(0.01)
    return not _descendants(root_pid)


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "--" or len(argv) == 1:
        print("process supervisor requires -- <argv>", file=sys.stderr)
        return 125
    if not _prctl(36, 1):  # PR_SET_CHILD_SUBREAPER
        print("child subreaper is unavailable", file=sys.stderr)
        return 125
    if not os.path.isdir("/proc"):
        print("/proc is required for descendant cleanup", file=sys.stderr)
        return 125
    try:
        child = subprocess.Popen(
            argv[1:],
            stdin=sys.stdin,
            stdout=sys.stdout,
            stderr=sys.stderr,
            shell=False,
            close_fds=True,
            preexec_fn=_set_parent_death_signal,
        )
    except OSError as error:
        print(str(error), file=sys.stderr)
        return 125

    def stop(_signum: int, _frame: object) -> None:
        try:
            os.kill(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        while True:
            try:
                return_code = child.wait()
                break
            except InterruptedError:
                continue
        if not _kill_descendants(os.getpid()):
            return 125
        return return_code
    except BaseException:
        try:
            os.kill(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait()
        raise


if __name__ == "__main__":  # pragma: no cover - executed in a child process
    raise SystemExit(main(sys.argv[1:]))
