from __future__ import annotations

import errno
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from calibration import business_cases_v2, workspace_observation_v2


class CandidateResultCaptureV2Tests(unittest.TestCase):
    def test_rpc_capture_preserves_any_accepted_json_result_shape(self) -> None:
        for result, expected in (
            ([], b"[]"),
            ("value", b'"value"'),
            (7, b"7"),
            (None, b"null"),
        ):
            with self.subTest(result=result):
                self.assertEqual(
                    business_cases_v2._freeze_rpc_candidate_result(result),
                    expected,
                )

    def _capture(self, root: Path):
        descriptor = os.open(
            root,
            os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
        )
        try:
            return workspace_observation_v2.capture_candidate_result(descriptor)
        finally:
            os.close(descriptor)

    def test_missing_available_symlink_and_hardlink_are_disjoint(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertEqual(self._capture(root).record["availability"], "missing")
            result = root / "candidate-result.json"
            result.write_bytes(b"{}")
            captured = self._capture(root)
            self.assertEqual(captured.record["availability"], "available")
            self.assertEqual(captured.content, b"{}")
            result.unlink()
            result.symlink_to("missing")
            unsafe = self._capture(root)
            self.assertEqual(unsafe.record["availability"], "unsafe")
            self.assertEqual(unsafe.record["object_kind"], "symlink")
            result.unlink()
            source = root / "source"
            source.write_bytes(b"secret")
            os.link(source, result)
            unsafe = self._capture(root)
            self.assertEqual(unsafe.record["availability"], "unsafe")
            self.assertEqual(unsafe.record["object_kind"], "hardlink")
            self.assertIsNone(unsafe.content)

    def test_fifo_directory_socket_and_binding_drift_are_never_read(self) -> None:
        constructors = {
            "directory": lambda path: path.mkdir(),
            "fifo": lambda path: os.mkfifo(path),
            "socket": self._bind_socket,
        }
        for expected_kind, constructor in constructors.items():
            with self.subTest(kind=expected_kind), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                result = root / "candidate-result.json"
                cleanup = constructor(result)
                try:
                    captured = self._capture(root)
                finally:
                    if callable(cleanup):
                        cleanup()
                self.assertEqual(captured.record["availability"], "unsafe")
                self.assertEqual(captured.record["object_kind"], expected_kind)
                self.assertIsNone(captured.content)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "candidate-result.json").write_bytes(b"{}")
            with mock.patch.object(
                workspace_observation_v2,
                "_same",
                side_effect=(False, True, True),
            ):
                captured = self._capture(root)
            self.assertEqual(captured.record["availability"], "unstable")
            self.assertEqual(
                captured.record["instability_reason"],
                "binding_changed",
            )
            self.assertIsNone(captured.content)

    def test_host_io_and_resource_faults_are_never_candidate_unstable(self) -> None:
        fault_numbers = (
            errno.EIO,
            errno.ENOMEM,
            errno.EMFILE,
            errno.ENFILE,
            errno.ENOSPC,
            12345,
        )
        stages = {
            "stat": ("stat", 1),
            "open": ("open", 1),
            "read": ("read", 1),
            "opened-fstat": ("fstat", 2),
            "completed-fstat": ("fstat", 3),
            "recheck-stat": ("stat", 2),
            "recheck-fstat": ("fstat", 4),
        }
        for stage, (method_name, failing_call) in stages.items():
            for fault_number in fault_numbers:
                with (
                    self.subTest(stage=stage, errno=fault_number),
                    tempfile.TemporaryDirectory() as temporary,
                ):
                    root = Path(temporary)
                    (root / "candidate-result.json").write_bytes(b"{}")
                    descriptor = os.open(
                        root,
                        os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
                    )
                    real_method = getattr(
                        workspace_observation_v2.os,
                        method_name,
                    )
                    call_count = 0

                    def inject(*args, **kwargs):
                        nonlocal call_count
                        call_count += 1
                        if call_count == failing_call:
                            raise OSError(
                                fault_number,
                                "injected Host capture fault",
                            )
                        return real_method(*args, **kwargs)

                    try:
                        with mock.patch.object(
                            workspace_observation_v2.os,
                            method_name,
                            side_effect=inject,
                        ):
                            with self.assertRaises(
                                workspace_observation_v2
                                .WorkspaceObservationError
                            ) as raised:
                                workspace_observation_v2.capture_candidate_result(
                                    descriptor
                                )
                    finally:
                        os.close(descriptor)
                    self.assertIsInstance(raised.exception.__cause__, OSError)

    def test_registered_source_race_and_permission_faults_remain_unstable(
        self,
    ) -> None:
        for fault_number in (
            errno.ENOENT,
            errno.ENOTDIR,
            errno.ELOOP,
            errno.EACCES,
            errno.EPERM,
        ):
            with (
                self.subTest(errno=fault_number),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                (root / "candidate-result.json").write_bytes(b"{}")
                descriptor = os.open(
                    root,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
                )
                try:
                    with mock.patch.object(
                        workspace_observation_v2.os,
                        "open",
                        side_effect=OSError(
                            fault_number,
                            "injected source race or permission failure",
                        ),
                    ):
                        captured = (
                            workspace_observation_v2.capture_candidate_result(
                                descriptor
                            )
                        )
                finally:
                    os.close(descriptor)
                self.assertEqual(captured.record["availability"], "unstable")
                self.assertEqual(
                    captured.record["instability_reason"],
                    "open_failed",
                )
                self.assertIsNone(captured.content)

    @staticmethod
    def _bind_socket(path: Path):
        channel = socket.socket(socket.AF_UNIX)
        channel.bind(str(path))
        return channel.close


if __name__ == "__main__":
    unittest.main()
