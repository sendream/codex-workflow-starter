from __future__ import annotations

import importlib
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


if __name__ == "__main__":
    unittest.main()
