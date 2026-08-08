from __future__ import annotations

import importlib
import json
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path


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
