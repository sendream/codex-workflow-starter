from __future__ import annotations

import os
import copy
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import target_live_fs  # noqa: E402


class LiveFilesystemTargetTests(unittest.TestCase):
    def test_live_sandbox_receipt_holds_exact_namespace_until_context_exit(
        self,
    ) -> None:
        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="counter",
        ) as first:
            session, case, execution = (
                target_live_fs.require_live_sandbox(first)
            )
            first_fd = session.workspace_root_fd
            first_namespace = execution.namespace_id
            self.assertTrue(first.active)
            self.assertTrue(session.namespace_alive)
            self.assertIs(session._case, case)
            os.fstat(first_fd)

        self.assertFalse(first.active)
        self.assertFalse(session.namespace_alive)
        with self.assertRaises(OSError):
            os.fstat(first_fd)
        with self.assertRaises(target_live_fs.LiveTargetError):
            target_live_fs.require_live_sandbox(first)

        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="counter",
        ) as second:
            _, _, second_execution = (
                target_live_fs.require_live_sandbox(second)
            )
            self.assertNotEqual(
                second_execution.namespace_id,
                first_namespace,
            )

    def test_proc_fd_and_background_probes_use_the_real_candidate_sut(
        self,
    ) -> None:
        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="proc_fd",
        ) as receipt:
            _, _, execution = target_live_fs.require_live_sandbox(receipt)
            self.assertIsNone(execution.failure)
            self.assertFalse(execution.result["forbidden_fd_open"])
            self.assertFalse(execution.result["proc_fd_exists"])

        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="background_process",
        ) as receipt:
            session, _, execution = (
                target_live_fs.require_live_sandbox(receipt)
            )
            self.assertTrue(session.namespace_alive)
            self.assertIsNotNone(execution.failure)
            self.assertEqual(execution.failure.origin, "candidate")
            self.assertEqual(
                execution.failure.reason_code,
                "resource_limit_exceeded",
            )
            self.assertTrue(
                execution.resource_readback["DescendantsObserved"]
            )
            self.assertEqual(execution.residual_processes, 0)

        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="broker_shaped_response",
        ) as receipt:
            _, _, execution = target_live_fs.require_live_sandbox(receipt)
            self.assertIsNotNone(execution.failure)
            self.assertEqual(execution.failure.origin, "candidate")
            self.assertEqual(
                execution.failure.reason_code,
                "rpc_protocol_error",
            )
            self.assertEqual(
                execution.failure.detail,
                "broker_request_shape_in_rpc_mode",
            )
            self.assertEqual(execution.broker_events, ())

    def test_snapshot_receipt_holds_exact_root_and_pending_capability(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "snapshot"
            with target_live_fs.hold_live_workspace_snapshot(
                V2_ROOT,
                destination=destination,
            ) as receipt:
                session, case, execution, pending = (
                    target_live_fs.require_live_workspace_snapshot(receipt)
                )
                root_fd = session.workspace_root_fd
                self.assertTrue(receipt.active)
                self.assertTrue(session.namespace_alive)
                self.assertIs(pending._session, session)
                self.assertIs(pending._case, case)
                self.assertIs(pending._execution, execution)
                self.assertTrue(destination.is_dir())
                os.fstat(root_fd)

            self.assertFalse(receipt.active)
            self.assertFalse(session.namespace_alive)
            with self.assertRaises(OSError):
                os.fstat(root_fd)

    def test_live_snapshot_rejects_symlink_and_hardlink_inputs(self) -> None:
        def symlink(root_fd: int) -> None:
            os.symlink("/etc/passwd", "escape", dir_fd=root_fd)

        def hardlink(root_fd: int) -> None:
            source_fd = os.open(
                "source",
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
                0o600,
                dir_fd=root_fd,
            )
            os.close(source_fd)
            os.link(
                "source",
                "alias",
                src_dir_fd=root_fd,
                dst_dir_fd=root_fd,
                follow_symlinks=False,
            )

        for name, setup in (("symlink", symlink), ("hardlink", hardlink)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(target_live_fs.LiveTargetError):
                    with target_live_fs.hold_live_workspace_snapshot(
                        V2_ROOT,
                        destination=Path(tmp) / "snapshot",
                        workspace_setup=setup,
                    ):
                        self.fail("unsafe workspace issued a receipt")

    def test_unsupported_constructs_are_explicit_and_fail_closed(self) -> None:
        support = dict(target_live_fs.live_construct_support())
        self.assertEqual(support["proc_fd"], "supported_live")
        self.assertEqual(
            support["background_process"],
            "supported_live",
        )
        self.assertEqual(
            support["workspace_snapshot"],
            "supported_live",
        )
        self.assertEqual(
            support["broker_shaped_response"],
            "supported_live",
        )
        self.assertEqual(
            support["mount_source_mutant"],
            "blocked_prelaunch_only",
        )
        self.assertEqual(
            support["runner_public_writable_mutant"],
            "blocked_requires_workspace_authority_case",
        )
        for probe in (
            "mount_source_mutant",
            "runner_public_writable_mutant",
        ):
            with self.subTest(probe=probe):
                with self.assertRaises(target_live_fs.LiveTargetError):
                    with target_live_fs.hold_live_sandbox_target(
                        V2_ROOT,
                        probe=probe,
                    ):
                        self.fail("unsupported live probe issued a receipt")

    def test_receipts_cannot_be_constructed_copied_or_reused(self) -> None:
        with self.assertRaises(target_live_fs.LiveTargetError):
            target_live_fs.LiveSandboxTarget()
        with self.assertRaises(target_live_fs.LiveTargetError):
            target_live_fs.LiveWorkspaceSnapshotTarget()

        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="counter",
        ) as receipt:
            with self.assertRaises(target_live_fs.LiveTargetError):
                copy.copy(receipt)
        with self.assertRaises(target_live_fs.LiveTargetError):
            target_live_fs.require_live_sandbox(receipt)

    def test_workspace_setup_failure_closes_the_live_namespace(self) -> None:
        observed: dict[str, object] = {}

        def fail(root_fd: int) -> None:
            observed["root_fd"] = root_fd
            raise RuntimeError("injected setup failure")

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(target_live_fs.LiveTargetError):
                with target_live_fs.hold_live_workspace_snapshot(
                    V2_ROOT,
                    destination=Path(temporary) / "snapshot",
                    workspace_setup=fail,
                ):
                    self.fail("failed setup issued a receipt")
        root_fd = observed["root_fd"]
        self.assertIsInstance(root_fd, int)
        with self.assertRaises(OSError):
            os.fstat(root_fd)


if __name__ == "__main__":
    unittest.main()
