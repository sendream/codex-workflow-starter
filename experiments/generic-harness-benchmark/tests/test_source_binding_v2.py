from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from calibration.source_binding_v2 import (
    SourceBindingError,
    observe_benchmark_source_binding,
    observe_clean_source_binding,
)


class SourceBindingV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self._git("init", "-q")
        self._git("config", "user.email", "ghb@example.invalid")
        self._git("config", "user.name", "GHB Test")
        (self.root / ".gitignore").write_text("/.agent-state/\n")
        benchmark = self.root / "bench"
        benchmark.mkdir()
        (benchmark / "a.py").write_text("VALUE = 1\n")
        (benchmark / "b.json").write_text('{"value":1}\n')
        self._git("add", ".")
        self._git("commit", "-qm", "fixture")
        self.paths = ("bench/a.py", "bench/b.json")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _git(self, *args: str) -> str:
        return subprocess.run(
            ("git", *args),
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def test_clean_binding_uses_the_observed_head_and_tracked_bytes(self) -> None:
        binding = observe_clean_source_binding(self.root, self.paths)

        self.assertEqual(binding.head_commit, self._git("rev-parse", "HEAD"))
        self.assertEqual(binding.tracked_paths, self.paths)
        self.assertRegex(
            binding.implementation_tree_digest,
            r"\Asha256:[0-9a-f]{64}\Z",
        )
        self.assertEqual(binding.unrelated_untracked_paths, ())

    def test_unrelated_document_commit_does_not_change_implementation_commit(
        self,
    ) -> None:
        implementation_commit = self._git("rev-parse", "HEAD")
        (self.root / "README.md").write_text("documentation only\n")
        self._git("add", "README.md")
        self._git("commit", "-qm", "docs")

        binding = observe_clean_source_binding(self.root, self.paths)

        self.assertEqual(binding.head_commit, implementation_commit)

    def test_modified_tracked_source_is_rejected(self) -> None:
        (self.root / "bench" / "a.py").write_text("VALUE = 2\n")

        with self.assertRaisesRegex(
            SourceBindingError,
            "tracked source drift",
        ):
            observe_clean_source_binding(self.root, self.paths)

    def test_staged_tracked_source_is_rejected(self) -> None:
        (self.root / "bench" / "a.py").write_text("VALUE = 2\n")
        self._git("add", "bench/a.py")

        with self.assertRaisesRegex(
            SourceBindingError,
            "tracked source drift",
        ):
            observe_clean_source_binding(self.root, self.paths)

    def test_deleted_tracked_source_is_rejected(self) -> None:
        (self.root / "bench" / "a.py").unlink()

        with self.assertRaisesRegex(
            SourceBindingError,
            "tracked source drift",
        ):
            observe_clean_source_binding(self.root, self.paths)

    def test_untracked_file_inside_bound_tree_is_rejected(self) -> None:
        (self.root / "bench" / "extra.py").write_text("VALUE = 3\n")

        with self.assertRaisesRegex(
            SourceBindingError,
            "untracked source",
        ):
            observe_clean_source_binding(self.root, self.paths)

    def test_ignored_runtime_state_does_not_drift_binding(self) -> None:
        runtime = self.root / ".agent-state"
        runtime.mkdir()
        (runtime / "run.json").write_text("{}\n")

        binding = observe_clean_source_binding(self.root, self.paths)

        self.assertEqual(binding.unrelated_untracked_paths, ())

    def test_visible_untracked_repository_state_is_rejected(self) -> None:
        (self.root / "notes.txt").write_text("review note\n")

        with self.assertRaisesRegex(SourceBindingError, "untracked repository state"):
            observe_clean_source_binding(self.root, self.paths)

    def test_benchmark_binding_discovers_runner_authority_and_schema_files(
        self,
    ) -> None:
        for relative in (
            "bench/runner/entry.py",
            "bench/calibration/v2/task.json",
            "bench/calibration/governance/revocations.json",
            "bench/schemas/v2/task.schema.json",
        ):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}\n")
        self._git("add", ".")
        self._git("commit", "-qm", "benchmark")

        binding = observe_benchmark_source_binding(
            self.root,
            self.root / "bench",
        )

        self.assertEqual(
            binding.tracked_paths,
            (
                "bench/calibration/governance/revocations.json",
                "bench/calibration/v2/task.json",
                "bench/runner/entry.py",
                "bench/schemas/v2/task.schema.json",
            ),
        )


if __name__ == "__main__":
    unittest.main()
