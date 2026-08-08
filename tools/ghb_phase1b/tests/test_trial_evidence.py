from __future__ import annotations

import importlib
import json
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock


class TrialEvidenceTests(unittest.TestCase):
    def _module(self):
        try:
            return importlib.import_module("tools.ghb_phase1b.trial_evidence")
        except ModuleNotFoundError:
            self.fail("trial evidence module is missing")

    def test_allocator_creates_exact_unique_private_roots_with_contiguous_indices(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o700)
            first = evidence.allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="run-001",
                call_index=1,
                trial_id="task-1-arm-a",
            )
            second = evidence.allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="run-001",
                call_index=2,
                trial_id="task-1-arm-b",
            )
            self.assertNotEqual(first.root, second.root)
            self.assertEqual(first.root.parent, generation_root / "screen" / "run-001")
            self.assertTrue(first.root.name.startswith("001-"))
            self.assertEqual(stat.S_IMODE(first.root.stat().st_mode), 0o700)
            self.assertRegex(first.root_digest, r"^sha256:[0-9a-f]{64}$")
            self.assertRegex(first.trial_id_digest, r"^sha256:[0-9a-f]{64}$")

    def test_duplicate_trial_index_gap_existing_leaf_and_unsafe_parent_fail_closed(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o700)
            evidence.allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="run-001",
                call_index=1,
                trial_id="trial-a",
            )
            for index, trial_id in ((2, "trial-a"), (3, "trial-c")):
                with self.subTest(index=index, trial_id=trial_id), self.assertRaises(
                    evidence.TrialEvidenceError
                ):
                    evidence.allocate_trial_evidence_root(
                        generation_root=generation_root,
                        authorization_phase="screen",
                        run_id="run-001",
                        call_index=index,
                        trial_id=trial_id,
                    )

        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o755)
            with self.assertRaises(evidence.TrialEvidenceError):
                evidence.allocate_trial_evidence_root(
                    generation_root=generation_root,
                    authorization_phase="screen",
                    run_id="run-001",
                    call_index=1,
                    trial_id="trial-a",
                )

    def test_generation_root_with_any_symlinked_ancestor_is_rejected(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            real_parent = base / "real"
            real_parent.mkdir(mode=0o700)
            generation_root = real_parent / "generation"
            generation_root.mkdir(mode=0o700)
            linked_parent = base / "linked"
            linked_parent.symlink_to(real_parent, target_is_directory=True)
            with self.assertRaises(evidence.TrialEvidenceError):
                evidence.allocate_trial_evidence_root(
                    generation_root=linked_parent / "generation",
                    authorization_phase="screen",
                    run_id="run-001",
                    call_index=1,
                    trial_id="trial-a",
                )

    def test_persistent_allocation_journal_binds_leaf_inode_and_rejects_recreation(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o700)
            allocated = evidence.allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="run-001",
                call_index=1,
                trial_id="trial-a",
            )
            journal = allocated.root.parent / ".allocation-001.json"
            record = json.loads(journal.read_text())
            self.assertEqual(record["leaf_dev"], allocated.root.stat().st_dev)
            self.assertEqual(record["leaf_ino"], allocated.root.stat().st_ino)
            sealed = evidence.seal_trial_evidence_root(allocated.root)
            self.assertEqual(sealed.root_ino, allocated.root.stat().st_ino)
            shutil.rmtree(allocated.root)
            allocated.root.mkdir(mode=0o700)
            with self.assertRaises(evidence.TrialEvidenceError):
                evidence.seal_trial_evidence_root(allocated.root)

    def test_descriptor_relative_read_rejects_symlink_and_hardlink_files(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o700)
            allocated = evidence.allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="run-001",
                call_index=1,
                trial_id="trial-a",
            )
            artifact = allocated.root / "artifact.bin"
            artifact.write_bytes(b"bound evidence")
            artifact.chmod(0o600)
            sealed = evidence.seal_trial_evidence_root(allocated.root)
            self.assertEqual(
                evidence.read_trial_evidence_file(sealed, "artifact.bin"),
                b"bound evidence",
            )
            (allocated.root / "linked.bin").symlink_to(artifact)
            with self.assertRaises(evidence.TrialEvidenceError):
                evidence.read_trial_evidence_file(sealed, "linked.bin")
            os.link(artifact, allocated.root / "hardlinked.bin")
            with self.assertRaises(evidence.TrialEvidenceError):
                evidence.read_trial_evidence_file(sealed, "artifact.bin")

    def test_descriptor_read_handles_eintr_short_reads_eof_limits_and_post_read_drift(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o700)
            allocated = evidence.allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="run-001",
                call_index=1,
                trial_id="trial-a",
            )
            artifact = allocated.root / "artifact.bin"
            expected = b"bound evidence"
            artifact.write_bytes(expected)
            artifact.chmod(0o600)
            sealed = evidence.seal_trial_evidence_root(allocated.root)
            artifact_identity = (artifact.stat().st_dev, artifact.stat().st_ino)
            real_read = os.read

            short_calls = 0

            def short_read(fd: int, count: int) -> bytes:
                nonlocal short_calls
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino) == artifact_identity:
                    short_calls += 1
                    return real_read(fd, min(count, 3))
                return real_read(fd, count)

            with mock.patch.object(evidence.os, "read", side_effect=short_read):
                self.assertEqual(
                    evidence.read_trial_evidence_file(sealed, "artifact.bin"),
                    expected,
                )
            self.assertGreater(short_calls, 1)

            interrupted = False

            def interrupted_read(fd: int, count: int) -> bytes:
                nonlocal interrupted
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino) == artifact_identity and not interrupted:
                    interrupted = True
                    raise InterruptedError
                return real_read(fd, count)

            with mock.patch.object(evidence.os, "read", side_effect=interrupted_read):
                self.assertEqual(
                    evidence.read_trial_evidence_file(sealed, "artifact.bin"),
                    expected,
                )

            def early_eof(fd: int, count: int) -> bytes:
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino) == artifact_identity:
                    return b""
                return real_read(fd, count)

            with mock.patch.object(evidence.os, "read", side_effect=early_eof):
                with self.assertRaises(evidence.TrialEvidenceError):
                    evidence.read_trial_evidence_file(sealed, "artifact.bin")

            with self.assertRaises(evidence.TrialEvidenceError):
                evidence.read_trial_evidence_file(
                    sealed,
                    "artifact.bin",
                    max_bytes=len(expected) - 1,
                )

            drifted = False

            def read_then_grow(fd: int, count: int) -> bytes:
                nonlocal drifted
                payload = real_read(fd, count)
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino) == artifact_identity and not drifted:
                    drifted = True
                    with artifact.open("ab") as stream:
                        stream.write(b"!")
                        stream.flush()
                        os.fsync(stream.fileno())
                return payload

            with mock.patch.object(evidence.os, "read", side_effect=read_then_grow):
                with self.assertRaises(evidence.TrialEvidenceError):
                    evidence.read_trial_evidence_file(sealed, "artifact.bin")

            artifact.write_bytes(expected)
            artifact.chmod(0o600)
            replaced = False

            def read_then_replace_same_size(fd: int, count: int) -> bytes:
                nonlocal replaced
                payload = real_read(fd, count)
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino) == artifact_identity and not replaced:
                    replaced = True
                    replacement = bytes([expected[0] ^ 1]) + expected[1:]
                    with artifact.open("r+b") as stream:
                        stream.write(replacement)
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.utime(
                        artifact,
                        ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000_000),
                    )
                return payload

            with mock.patch.object(
                evidence.os,
                "read",
                side_effect=read_then_replace_same_size,
            ):
                with self.assertRaises(evidence.TrialEvidenceError):
                    evidence.read_trial_evidence_file(sealed, "artifact.bin")

    def test_concurrent_duplicate_allocation_publishes_one_leaf_and_one_journal(self) -> None:
        evidence = self._module()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "generation"
            generation_root.mkdir(mode=0o700)
            read_fd, write_fd = os.pipe()
            children: list[int] = []
            for _index in (1, 2):
                child = os.fork()
                if child == 0:
                    os.close(read_fd)
                    try:
                        evidence.allocate_trial_evidence_root(
                            generation_root=generation_root,
                            authorization_phase="screen",
                            run_id="run-001",
                            call_index=1,
                            trial_id="trial-a",
                        )
                    except evidence.TrialEvidenceError:
                        os.write(write_fd, b"E")
                    else:
                        os.write(write_fd, b"S")
                    os.close(write_fd)
                    os._exit(0)
                children.append(child)
            os.close(write_fd)
            for child in children:
                _pid, status = os.waitpid(child, 0)
                self.assertEqual(os.WEXITSTATUS(status), 0)
            outcomes = os.read(read_fd, 2)
            os.close(read_fd)
            self.assertCountEqual(outcomes, b"SE")
            run_root = generation_root / "screen" / "run-001"
            self.assertEqual(len(list(run_root.glob(".allocation-*.json"))), 1)
            self.assertEqual(len(list(run_root.glob("001-*"))), 1)


if __name__ == "__main__":
    unittest.main()
