from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from shared.canonical import digest_value
from verifier import source_binding_b


class SourceBindingBV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self._git("init", "-q")
        self._git("config", "user.email", "ghb@example.invalid")
        self._git("config", "user.name", "GHB Test")
        benchmark = self.root / "bench"
        for relative in (
            "calibration/governance/revocations.json",
            "calibration/v2/task.json",
            "runner/entry.py",
            "schemas/v2/task.schema.json",
        ):
            path = benchmark / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}\n")
        self._git("add", ".")
        self._git("commit", "-qm", "fixture")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _git(self, *arguments: str) -> str:
        return subprocess.run(
            ("git", *arguments),
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def test_verifier_recomputes_binding_without_calibration_binder(
        self,
    ) -> None:
        observed = source_binding_b.recompute_benchmark_source_binding(
            self.root,
            self.root / "bench",
        )
        policy_binding = {
            "head_commit": observed["head_commit"],
            "implementation_tree_digest": (
                observed["implementation_tree_digest"]
            ),
            "tracked_paths": observed["tracked_paths"],
            "unrelated_untracked_paths": (
                observed["unrelated_untracked_paths"]
            ),
        }

        source_binding_b.verify_policy_source_binding(
            self.root,
            self.root / "bench",
            policy_binding,
        )
        self.assertEqual(
            digest_value(policy_binding),
            digest_value(observed),
        )

    def test_forged_a_side_binding_is_rejected(self) -> None:
        observed = source_binding_b.recompute_benchmark_source_binding(
            self.root,
            self.root / "bench",
        )
        forged = dict(observed)
        forged["implementation_tree_digest"] = "sha256:" + "0" * 64

        with self.assertRaisesRegex(
            source_binding_b.SourceBindingVerificationError,
            "does not match",
        ):
            source_binding_b.verify_policy_source_binding(
                self.root,
                self.root / "bench",
                forged,
            )

    def test_visible_untracked_repository_state_is_rejected(self) -> None:
        (self.root / "notes.txt").write_text("review note\n")

        with self.assertRaisesRegex(
            source_binding_b.SourceBindingVerificationError,
            "untracked repository state",
        ):
            source_binding_b.recompute_benchmark_source_binding(
                self.root, self.root / "bench"
            )

    def test_document_commit_preserves_benchmark_implementation_identity(
        self,
    ) -> None:
        implementation_commit = self._git("rev-parse", "HEAD")
        (self.root / "README.md").write_text("documentation only\n")
        self._git("add", "README.md")
        self._git("commit", "-qm", "docs")

        observed = source_binding_b.recompute_benchmark_source_binding(
            self.root,
            self.root / "bench",
        )

        self.assertEqual(observed["head_commit"], implementation_commit)


if __name__ == "__main__":
    unittest.main()
