from __future__ import annotations

import fcntl
import math
import os
import signal
import socket
import subprocess
import tempfile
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
            self.assert_candidate_resource_failure(execution)
            self.assertTrue(
                execution.resource_readback["DescendantsObserved"]
            )
            time.sleep(0.3)
            with self.assertRaises(FileNotFoundError):
                os.stat(
                    "background-survived",
                    dir_fd=session.workspace_root_fd,
                    follow_symlinks=False,
                )
            self.assertEqual(execution.residual_processes, 0)

    def test_setsid_descendant_is_retained_as_cgroup_residual_fact(
        self,
    ) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(
                operation="detached_background_child",
                payload={"delay_seconds": 5.0},
            ),
            self.closure,
        ) as session:
            execution = session.run()
            self.assert_candidate_resource_failure(execution)
            self.assertTrue(
                execution.resource_readback["CgroupResidualEverObserved"]
            )
            self.assertFalse(
                execution.resource_readback["DescendantsObserved"]
            )
            with self.assertRaises(FileNotFoundError):
                os.stat(
                    "detached-background-survived",
                    dir_fd=session.workspace_root_fd,
                    follow_symlinks=False,
                )
            self.assertEqual(execution.residual_processes, 0)

    def test_output_limit_fact_is_synchronized_after_capture_join(
        self,
    ) -> None:
        for operation in ("stdout", "stderr"):
            with self.subTest(operation=operation):
                with self.sandbox.fresh_case(
                    self.sandbox.CaseRequest(
                        operation=operation,
                        payload={"bytes": 96 * 1024},
                    ),
                    self.closure,
                    resource_policy=self.tight_policy(
                        stdout_bytes=32 * 1024,
                        stderr_bytes=32 * 1024,
                    ),
                ) as session:
                    # Stop the polling monitor before run so the assertion
                    # depends on the synchronous post-join Host fact.
                    session._monitor_stop.set()
                    execution = session.run()
                self.assert_candidate_resource_failure(execution)
                captured = (
                    execution.stdout
                    if operation == "stdout"
                    else execution.stderr
                )
                self.assertEqual(len(captured), 32 * 1024)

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

    def test_resource_policy_rejects_nonfinite_wall_seconds(self) -> None:
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(
                    self.sandbox.SandboxContractError
                ) as rejected:
                    self.sandbox.ResourcePolicy(wall_seconds=value)
                self.assertEqual(
                    rejected.exception.reason_code,
                    "invalid_resource_policy",
                )

    def test_session_state_machine_is_one_way_and_closed_cannot_reenter(
        self,
    ) -> None:
        session = self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        )
        self.assertEqual(getattr(session, "state", None), "NEW")
        session.__exit__(None, None, None)
        self.assertEqual(session.state, "CLOSED")
        with self.assertRaises(self.sandbox.SandboxContractError) as reenter:
            session.__enter__()
        self.assertEqual(
            reenter.exception.reason_code,
            "sandbox_session_not_new",
        )

        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(operation="counter"),
            self.closure,
        ) as active:
            self.assertEqual(active.state, "ACTIVE")
            self.assertIsNone(active.run().failure)
            self.assertEqual(active.state, "RAN")
        self.assertEqual(active.state, "CLOSED")

    def test_lifecycle_error_carries_structured_launcher_failure(
        self,
    ) -> None:
        failure = self.sandbox.SandboxFailure(
            "launcher",
            "sandbox_lifecycle_failed",
            "test_fact",
        )
        lifecycle_error = self.sandbox.SandboxLifecycleError(failure)
        self.assertIs(lifecycle_error.failure, failure)
        self.assertIn("sandbox_lifecycle_failed", str(lifecycle_error))

    def test_snapshot_done_failures_raise_only_after_full_cleanup(
        self,
    ) -> None:
        class ShortSendingControl:
            def __init__(self, channel):
                self.channel = channel

            def send(self, message: bytes) -> int:
                return len(message) - 1

            def close(self) -> None:
                self.channel.close()

        for fault in ("send_failure", "short_send", "wrong_token"):
            with self.subTest(fault=fault):
                session = self.sandbox.fresh_case(
                    self.sandbox.CaseRequest(operation="counter"),
                    self.closure,
                )
                try:
                    session.__enter__()
                    self.assertIsNone(session.run().failure)
                    root_fd = session.workspace_root_fd
                    scope_unit = session.scope_unit
                    if fault == "send_failure":
                        session._control.shutdown(socket.SHUT_WR)
                    elif fault == "short_send":
                        session._control = ShortSendingControl(
                            session._control
                        )
                    else:
                        sent = session._control.send(b"WRONG_SNAPSHOT_DONE")
                        self.assertEqual(sent, len(b"WRONG_SNAPSHOT_DONE"))

                    with self.assertRaises(
                        self.sandbox.SandboxLifecycleError
                    ) as raised:
                        session.__exit__(None, None, None)
                    self.assertEqual(
                        raised.exception.failure.origin,
                        "launcher",
                    )
                    self.assertEqual(
                        raised.exception.failure.reason_code,
                        "sandbox_lifecycle_failed",
                    )
                    if fault == "wrong_token":
                        self.assertIn(
                            "launcher_exit_status:",
                            raised.exception.failure.detail,
                        )
                    self.assertEqual(session.state, "CLOSED")
                    self.assertEqual(session.workspace_root_fd, -1)
                    with self.assertRaises(OSError):
                        os.fstat(root_fd)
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
                finally:
                    if session.state != "CLOSED":
                        try:
                            session.__exit__(None, None, None)
                        except self.sandbox.SandboxLifecycleError:
                            pass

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

    def test_memorymax_only_overage_uses_trusted_cgroup_delta(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(
                operation="memory",
                payload={"bytes": 96 * 1024 * 1024},
            ),
            self.closure,
            resource_policy=self.sandbox.ResourcePolicy(
                memory_max_bytes=32 * 1024 * 1024
            ),
        ) as session:
            execution = session.run()

        self.assert_candidate_resource_failure(execution)
        delta = execution.resource_readback["MemoryEventsDelta"]
        self.assertGreater(
            sum(delta[name] for name in ("max", "oom", "oom_kill")),
            0,
        )

    def test_real_rlimit_signal_uses_trusted_exit_status(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(
                operation="file_size_signal",
                payload={"bytes": 96 * 1024},
            ),
            self.closure,
            resource_policy=self.tight_policy(file_size_bytes=32 * 1024),
        ) as session:
            execution = session.run()

        self.assert_candidate_resource_failure(execution)
        self.assertEqual(
            execution.resource_readback["CandidateReturnCode"],
            -signal.SIGXFSZ,
        )

    def test_unavailable_cgroup_fact_is_never_blame_candidate(self) -> None:
        with self.sandbox.fresh_case(
            self.sandbox.CaseRequest(
                operation="memory",
                payload={"bytes": 96 * 1024 * 1024},
            ),
            self.closure,
            resource_policy=self.tight_policy(),
        ) as session:
            session._cgroup = Path("/definitely-missing-ghb-cgroup")
            execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )
        self.assertEqual(
            execution.failure.detail,
            "cgroup_process_fact_unavailable",
        )

    def test_unavailable_cgroup_process_fact_is_not_empty_success(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fake_cgroup = Path(temporary)
            with self.sandbox.fresh_case(
                self.sandbox.CaseRequest(operation="counter"),
                self.closure,
            ) as session:
                baseline = session._memory_events_baseline
                self.assertIsNotNone(baseline)
                (fake_cgroup / "memory.events").write_text(
                    "".join(
                        f"{name} {value}\n"
                        for name, value in baseline.items()
                    ),
                    encoding="ascii",
                )
                session._cgroup = fake_cgroup
                execution = session.run()

        self.assertIsNotNone(execution.failure)
        self.assertIn(execution.failure.origin, {"launcher", "kernel"})
        self.assertEqual(
            execution.failure.reason_code,
            "resource_control_unavailable",
        )
        self.assertEqual(
            execution.failure.detail,
            "cgroup_process_fact_unavailable",
        )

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
