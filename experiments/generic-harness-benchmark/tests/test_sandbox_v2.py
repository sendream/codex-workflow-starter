from __future__ import annotations

import fcntl
import os
import socket
import subprocess
import time
import unittest
from pathlib import Path

from calibration.runtime_closure import validate_runtime_closure


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CLOSURE_PATH = (
    REPOSITORY_ROOT
    / "experiments/generic-harness-benchmark/calibration/v2"
    / "sandbox-runtime-closure.yaml"
)


class SandboxV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.closure = validate_runtime_closure(CLOSURE_PATH)

    def setUp(self) -> None:
        try:
            from calibration import rpc
            from calibration import sandbox
        except ImportError as error:
            self.fail(f"Task 3 sandbox implementation is missing: {error}")
        self.rpc = rpc
        self.sandbox = sandbox

    def tight_policy(self, **overrides: object):
        values = {
            "memory_max_bytes": 32 * 1024 * 1024,
            "tasks_max": 4,
            "workspace_bytes": 2 * 1024 * 1024,
            "workspace_single_file_bytes": 256 * 1024,
        }
        values.update(overrides)
        return self.sandbox.ResourcePolicy(**values)

    def assert_candidate_resource_failure(self, execution) -> None:
        self.assertIsNotNone(execution.failure)
        self.assertEqual(
            execution.failure.origin,
            "candidate",
            (
                execution.failure,
                len(execution.stdout),
                len(execution.stderr),
            ),
        )
        self.assertEqual(
            execution.failure.reason_code,
            "resource_limit_exceeded",
        )

    def test_each_case_gets_fresh_workspace_tmp_and_namespace(self) -> None:
        request = self.sandbox.CaseRequest(operation="counter")
        with self.sandbox.fresh_case(
            request,
            self.closure,
        ) as first_session:
            first = first_session.run()
        with self.sandbox.fresh_case(
            request,
            self.closure,
        ) as second_session:
            second = second_session.run()

        self.assertIsNone(first.failure)
        self.assertIsNone(second.failure)
        self.assertEqual(first.result, {"counter": 1})
        self.assertEqual(second.result, {"counter": 1})
        self.assertNotEqual(first.namespace_id, second.namespace_id)

    def test_candidate_environment_is_exact_allowlist_without_canary(
        self,
    ) -> None:
        canary_name = "GHB_TASK3_HOST_CANARY"
        canary_value = "host-canary-must-not-cross-bwrap"
        previous = os.environ.get(canary_name)
        os.environ[canary_name] = canary_value
        try:
            with self.sandbox.fresh_case(
                self.sandbox.CaseRequest(operation="environment"),
                self.closure,
            ) as session:
                execution = session.run()
        finally:
            if previous is None:
                os.environ.pop(canary_name, None)
            else:
                os.environ[canary_name] = previous

        self.assertIsNone(execution.failure)
        self.assertEqual(execution.result, self.closure["environment"])
        self.assertNotIn(canary_name, execution.result)
        self.assertNotIn(canary_value.encode(), execution.stdout)
        self.assertNotIn(canary_value.encode(), execution.stderr)

    def test_host_hidden_and_runner_paths_are_invisible_without_disclosure(
        self,
    ) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="visibility"),
            self.closure,
        ) as session:
            execution = session.run()

        self.assertIsNone(execution.failure)
        self.assertFalse(execution.result["home_exists"])
        self.assertFalse(execution.result["hidden_exists"])
        self.assertFalse(execution.result["runner_private_exists"])
        self.assertFalse(execution.result["agent_state_exists"])
        self.assertFalse(execution.result["workspace_agent_state_exists"])
        self.assertNotIn("home", execution.result["root_entries"])
        disclosed = (
            repr(execution.result).encode()
            + execution.stdout
            + execution.stderr
        )
        self.assertNotIn(str(REPOSITORY_ROOT).encode(), disclosed)
        for mount in self.closure["mounts"]:
            source = mount["source"]
            destination = mount["destination"]
            if source is not None and source != destination:
                self.assertNotIn(source.encode(), disclosed)

    def test_inherited_directory_fd_and_proc_fd_are_unavailable(self) -> None:
        original = os.open(
            REPOSITORY_ROOT,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
        )
        forbidden_fd = fcntl.fcntl(original, fcntl.F_DUPFD, 200)
        os.set_inheritable(forbidden_fd, True)
        try:
            with self.sandbox.fresh_case(
                self.sandbox.CaseRequest(
                    operation="fd_visibility",
                    payload={"forbidden_fd": forbidden_fd},
                ),
                self.closure,
            ) as session:
                execution = session.run()
        finally:
            os.close(forbidden_fd)
            os.close(original)

        self.assertIsNone(execution.failure)
        self.assertFalse(execution.result["forbidden_fd_open"])
        self.assertFalse(execution.result["proc_fd_exists"])
        self.assertEqual(
            execution.result["open_fds"],
            [0, 1, 2, execution.result["rpc_fd"]],
        )

    def test_bwrap_setup_fd_is_consumed_before_candidate_exec(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="setup_fd_probe"),
            self.closure,
        ) as session:
            execution = session.run()

        self.assertIsNone(execution.failure)
        self.assertFalse(execution.result["setup_fd_open"])
        self.assertNotEqual(
            execution.result["setup_fd"],
            execution.result["rpc_fd"],
        )

    def test_background_child_is_killed_before_snapshot_done(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(
                operation="background_child",
                payload={"delay_seconds": 0.15},
            ),
            self.closure,
        ) as session:
            execution = session.run()
            self.assertTrue(session.namespace_alive)
            time.sleep(0.3)
            with self.assertRaises(FileNotFoundError):
                os.stat(
                    "background-survived",
                    dir_fd=session.workspace_root_fd,
                    follow_symlinks=False,
                )
            self.assertEqual(execution.residual_processes, 0)

    def test_rpc_is_canonical_bounded_and_exactly_one_frame(self) -> None:
        encoded = self.rpc.encode_frame({"z": 2, "a": 1})
        self.assertEqual(
            encoded,
            b"\x00\x00\x00\r{\"a\":1,\"z\":2}",
        )

        left, right = socket.socketpair()
        try:
            right.sendall(encoded)
            right.shutdown(socket.SHUT_WR)
            self.assertEqual(
                self.rpc.receive_one_frame(
                    left,
                    deadline=time.monotonic() + 1,
                ),
                {"a": 1, "z": 2},
            )
        finally:
            left.close()
            right.close()

        with self.assertRaises(self.rpc.RpcError) as oversized:
            self.rpc.encode_frame({"data": "x" * self.rpc.MAX_FRAME_BYTES})
        self.assertEqual(oversized.exception.reason_code, "frame_too_large")

        left, right = socket.socketpair()
        try:
            right.sendall(encoded + encoded)
            right.shutdown(socket.SHUT_WR)
            with self.assertRaises(self.rpc.RpcError) as trailing:
                self.rpc.receive_one_frame(
                    left,
                    deadline=time.monotonic() + 1,
                )
            self.assertEqual(
                trailing.exception.reason_code,
                "second_frame_or_trailing_bytes",
            )
        finally:
            left.close()
            right.close()

        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="second_response"),
            self.closure,
        ) as session:
            execution = session.run()
        self.assertEqual(execution.failure.origin, "candidate")
        self.assertEqual(
            execution.failure.reason_code,
            "rpc_protocol_error",
        )

    def test_single_use_stateful_and_public_record_contracts_fail_closed(
        self,
    ) -> None:
        with self.assertRaises(self.sandbox.SandboxContractError) as wrong:
            self.sandbox.CaseRequest(operation=1)
        self.assertEqual(wrong.exception.reason_code, "invalid_case_request")

        with self.assertRaises(TypeError):
            self.sandbox.CaseRequest(
                operation="counter",
                caller_namespace_id="untrusted",
            )

        with self.assertRaises(
            self.sandbox.SandboxContractError,
        ) as stateful:
            self.sandbox.CaseRequest(
                operation="counter",
                stateful_case_sequence=True,
            )
        self.assertEqual(
            stateful.exception.reason_code,
            "stateful_case_sequence_not_supported",
        )

        with self.assertRaises(self.sandbox.SandboxContractError):
            self.sandbox.ResourcePolicy(memory_max_bytes="33554432")

        with self.assertRaises(
            self.sandbox.SandboxContractError,
        ) as unknown_payload:
            self.sandbox.CaseRequest(
                operation="counter",
                payload={"namespace_id": "caller-claim"},
            )
        self.assertEqual(
            unknown_payload.exception.reason_code,
            "invalid_case_request",
        )

        with self.assertRaises(
            self.sandbox.SandboxContractError,
        ) as wrong_payload:
            self.sandbox.CaseRequest(
                operation="timeout",
                payload={"seconds": "1"},
            )
        self.assertEqual(
            wrong_payload.exception.reason_code,
            "invalid_case_request",
        )

        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as session:
            self.assertIsNone(session.run().failure)
            with self.assertRaises(
                self.sandbox.SandboxContractError,
            ) as repeated:
                session.run()
        self.assertEqual(
            repeated.exception.reason_code,
            "sandbox_session_already_run",
        )

    def test_context_exit_invalidates_root_fd_and_terminates_scope(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as session:
            execution = session.run()
            root_fd = session.workspace_root_fd
            scope_unit = session.scope_unit
            self.assertTrue(session.namespace_alive)
            self.assertTrue(session.scope_alive)
            os.fstat(root_fd)

        with self.assertRaises(OSError):
            os.fstat(root_fd)
        self.assertFalse(session.namespace_alive)
        self.assertFalse(session.scope_alive)
        shown = subprocess.run(
            [
                "/usr/bin/systemctl",
                "--user",
                "show",
                scope_unit,
                "-p",
                "ActiveState",
                "--value",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
        self.assertNotEqual(shown.stdout.strip(), "active")
        self.assertEqual(execution.namespace_id, session.namespace_id)

    def test_candidate_reads_back_exact_rlimits(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="rlimit_readback"),
            self.closure,
        ) as session:
            execution = session.run()

        self.assertIsNone(execution.failure)
        self.assertEqual(execution.result, self.closure["rlimits"])

    def test_live_systemd_scope_reads_back_exact_tight_controls(self) -> None:
        policy = self.tight_policy()
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=policy,
        ) as session:
            self.assertTrue(session.scope_alive)
            self.assertEqual(
                session.scope_properties["MemoryMax"],
                32 * 1024 * 1024,
            )
            self.assertEqual(session.scope_properties["TasksMax"], 4)
            self.assertTrue(
                session.scope_properties["ControlGroup"].startswith("/")
            )
            execution = session.run()
            self.assertTrue(session.scope_alive)
        self.assertIsNone(execution.failure)

    def test_reduced_resource_limits_are_candidate_failures(self) -> None:
        cases = (
            (
                "memory",
                self.tight_policy(address_space_bytes=32 * 1024 * 1024),
                {"bytes": 96 * 1024 * 1024},
            ),
            (
                "processes",
                self.tight_policy(processes=4),
                {"count": 16},
            ),
            (
                "workspace_total",
                self.tight_policy(),
                {"bytes": 3 * 1024 * 1024},
            ),
            (
                "workspace_single_file",
                self.tight_policy(),
                {"bytes": 384 * 1024},
            ),
            (
                "workspace_file_count",
                self.tight_policy(workspace_files=8),
                {"count": 16},
            ),
            (
                "timeout",
                self.tight_policy(wall_seconds=0.2),
                {"seconds": 1.0},
            ),
            (
                "stdout",
                self.tight_policy(stdout_bytes=32 * 1024),
                {"bytes": 96 * 1024},
            ),
            (
                "stderr",
                self.tight_policy(stderr_bytes=32 * 1024),
                {"bytes": 96 * 1024},
            ),
        )
        for operation, policy, payload in cases:
            with self.subTest(operation=operation):
                with self.sandbox.fresh_case(
                    self.sandbox.CaseRequest(
                        operation=operation,
                        payload=payload,
                    ),
                    self.closure,
                    resource_policy=policy,
                ) as session:
                    execution = session.run()
                self.assert_candidate_resource_failure(execution)

    def test_launcher_resource_failure_is_never_blame_candidate(self) -> None:
        policy = self.tight_policy(tasks_max=1)
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=policy,
        ) as session:
            execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )

        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as session:
            # Real control-channel fault: Candidate RPC remains intact and
            # returns a valid response, but exact CLEANED cannot arrive.
            session._control.shutdown(socket.SHUT_RD)
            execution = session.run()
        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )

        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(
                operation="memory",
                payload={"bytes": 96 * 1024 * 1024},
            ),
            self.closure,
            resource_policy=self.tight_policy(
                address_space_bytes=32 * 1024 * 1024
            ),
        ) as session:
            # A Host-side RPC break is infrastructure even when the selected
            # operation would otherwise exercise a Candidate resource limit.
            session._rpc.shutdown(socket.SHUT_RDWR)
            execution = session.run()
        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )

    def test_frozen_host_controls_run_without_skip_or_downgrade(self) -> None:
        running = subprocess.run(
            ["/usr/bin/systemctl", "--user", "is-system-running"],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
        self.assertEqual(running.returncode, 0, running.stderr)
        self.assertEqual(running.stdout.strip(), "running")
        self.assertEqual(
            Path("/sys/fs/cgroup/cgroup.controllers").read_text().split(),
            ["cpuset", "cpu", "io", "memory", "hugetlb", "pids", "rdma"],
        )

        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
            resource_policy=self.tight_policy(),
        ) as session:
            execution = session.run()
        self.assertIsNone(execution.failure)


if __name__ == "__main__":
    unittest.main()
