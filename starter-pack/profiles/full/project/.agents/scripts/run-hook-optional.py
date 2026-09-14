#!/usr/bin/env python3
"""Bound one optional hook child with the event's remaining execution budget.

This is not a guard runner: mandatory pre-tool authorization never calls it.
Timeout/launch/cleanup failures are non-PASS and must not record workflow clean.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-ms", type=int, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if args.budget_ms <= 100 or not command:
        print("optional diagnostic not started: no remaining budget", file=sys.stderr)
        return 125
    if command[0] == "python3":
        command[0] = sys.executable
    deadline = time.monotonic() + (args.budget_ms - 100) / 1000
    try:
        process = subprocess.Popen(
            command, start_new_session=os.name != "nt",
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
    except OSError as error:
        print(f"optional diagnostic unavailable: {error}", file=sys.stderr)
        return 125
    try:
        return process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        cleanup = "unverified"
        try:
            if os.name == "nt":
                taskkill = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/taskkill.exe"
                killed = subprocess.run(
                    [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True, timeout=1,
                )
                cleanup = "tree-termination-requested" if killed.returncode == 0 else "unverified"
            else:
                os.killpg(process.pid, signal.SIGKILL)
                cleanup = "process-group-termination-requested"
            process.wait(timeout=0.2)
        except (OSError, subprocess.SubprocessError):
            try:
                process.kill()
            except OSError:
                pass
            cleanup = "unverified"
        print(f"optional diagnostic timed out; cleanup={cleanup}", file=sys.stderr)
        return 124


if __name__ == "__main__":
    raise SystemExit(main())
