from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from calibration import attestation_publisher_v2 as publisher


class AttestationPublisherV2Tests(unittest.TestCase):
    def test_precommit_fault_leaves_no_final_or_temp(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(publisher.AttestationPublishError):
                publisher.publish_g10_attestation(
                    root,
                    {"value": "payload"},
                    fault="write_error",
                )
            self.assertEqual(list(root.iterdir()), [])

    def test_success_publishes_one_fixed_file_without_temp(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = publisher.publish_g10_attestation(
                root,
                {"value": "payload"},
            )
            target = root / publisher.ATTESTATION_NAME
            self.assertTrue(target.is_file())
            self.assertEqual(list(root.iterdir()), [target])
            self.assertEqual(result["commit_state"], "committed")
            self.assertEqual(
                json.loads(target.read_text(encoding="utf-8")),
                {"value": "payload"},
            )
            mode = target.stat().st_mode & 0o777
            self.assertEqual(mode, 0o600)
            self.assertEqual(target.stat().st_nlink, 1)

    def test_existing_final_is_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / publisher.ATTESTATION_NAME
            target.write_bytes(b"old")
            with self.assertRaisesRegex(
                publisher.AttestationPublishError,
                "exists",
            ):
                publisher.publish_g10_attestation(root, {"value": "new"})
            self.assertEqual(target.read_bytes(), b"old")

    def test_post_publish_fault_retains_complete_uncertain_final(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(
                publisher.AttestationPublishError,
                "uncertain",
            ):
                publisher.publish_g10_attestation(
                    root,
                    {"value": "payload"},
                    fault="directory_fsync",
                )
            target = root / publisher.ATTESTATION_NAME
            self.assertTrue(target.is_file())
            self.assertEqual(target.read_bytes(), b'{"value":"payload"}\n')
            self.assertEqual(list(root.glob(".ghb-attestation-*")), [])

    def test_fault_matrix_has_no_partial_precommit_artifacts(self) -> None:
        for fault in (
            "short_write",
            "file_fsync",
            "fstat",
            "readback",
            "publish",
            "temp_unlink",
            "stdout",
        ):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with self.assertRaises(publisher.AttestationPublishError):
                    publisher.publish_g10_attestation(root, {"v": 1}, fault=fault)
                if fault in {"temp_unlink", "stdout"}:
                    self.assertTrue((root / publisher.ATTESTATION_NAME).exists())
                else:
                    self.assertFalse((root / publisher.ATTESTATION_NAME).exists())
                    self.assertEqual(list(root.glob(".ghb-attestation-*")), [])


if __name__ == "__main__":
    unittest.main()
