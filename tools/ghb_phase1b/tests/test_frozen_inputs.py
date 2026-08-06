from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.frozen_inputs import (
    FrozenInputError,
    FrozenInputs,
    assert_benchmark_tree_unchanged,
    load_frozen_inputs,
    stage_d_source_digest,
)


class FrozenInputsTests(unittest.TestCase):
    def _value(self) -> dict[str, object]:
        digest = "sha256:" + "a" * 64
        return {
            "generation": "ghb-calibration-v2-g10",
            "implementation_commit": "0" * 40,
            "handoff_archive_digest": digest,
            "review_digest": digest,
            "result_digest": digest,
            "attestation_digest": digest,
        }

    def test_loads_closed_frozen_contract(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "frozen.json"
            path.write_text(json.dumps(self._value()), encoding="utf-8")
            value = load_frozen_inputs(path)
        self.assertIsInstance(value, FrozenInputs)
        self.assertEqual(value.generation, "ghb-calibration-v2-g10")

    def test_rejects_unknown_or_missing_fields(self) -> None:
        value = self._value()
        value.pop("result_digest")
        value["extra"] = True
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "frozen.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaises(FrozenInputError):
                load_frozen_inputs(path)

    def test_rejects_non_g10_or_bad_commit(self) -> None:
        value = self._value()
        value["generation"] = "ghb-calibration-v2-g9"
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "frozen.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaises(FrozenInputError):
                load_frozen_inputs(path)

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_is_read_only_and_scoped(self, run: mock.Mock) -> None:
        run.side_effect = [
            mock.Mock(returncode=0, stdout="", stderr=""),
            mock.Mock(returncode=0, stdout="", stderr=""),
        ]
        assert_benchmark_tree_unchanged(
            Path.cwd(),
            "0" * 40,
            tracked_paths=("experiments/generic-harness-benchmark/runner/cli.py",),
        )
        command = run.call_args.args[0]
        self.assertEqual(
            command[:5],
            [
                "git",
                "-c",
                f"safe.directory={Path.cwd()}",
                "-C",
                str(Path.cwd()),
            ],
        )
        self.assertEqual(
            command[-2:], ["--", "experiments/generic-harness-benchmark/runner/cli.py"]
        )
        self.assertNotIn("checkout", command)

    def test_tree_check_accepts_only_the_explicit_root_owned_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "experiments" / "generic-harness-benchmark" / "runner"
            runtime.mkdir(parents=True)
            (runtime / "cli.py").write_text("print('fixture')\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(
                ["git", "-C", str(root), "config", "user.name", "fixture"],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(root), "config", "user.email", "fixture@example.invalid"],
                check=True,
            )
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "fixture"], check=True)
            commit = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
            ).strip()

            with mock.patch.dict(
                os.environ, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}, clear=False
            ):
                assert_benchmark_tree_unchanged(
                    root,
                    commit,
                    tracked_paths=(
                        "experiments/generic-harness-benchmark/runner/cli.py",
                    ),
                )

    def test_tree_check_rejects_paths_outside_frozen_benchmark(self) -> None:
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(
                Path.cwd(), "0" * 40, tracked_paths=("progress.md",)
            )

    def test_tree_check_rejects_empty_explicit_scope(self) -> None:
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40, tracked_paths=())

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_rejects_drift(self, run: mock.Mock) -> None:
        run.side_effect = [
            mock.Mock(returncode=0, stdout="", stderr=""),
            mock.Mock(returncode=1, stdout="changed", stderr=""),
        ]
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40)

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_rejects_untracked_runtime_source(self, run: mock.Mock) -> None:
        run.return_value = mock.Mock(
            returncode=0,
            stdout="?? experiments/generic-harness-benchmark/runner/new.py\n",
            stderr="",
        )
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40)

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_rejects_git_status_failure(self, run: mock.Mock) -> None:
        run.return_value = mock.Mock(returncode=1, stdout="", stderr="git failed")
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40)

    def test_stage_d_source_digest_excludes_tests_and_bytecode(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "tools" / "ghb_phase1b"
            (runtime / "tests").mkdir(parents=True)
            (runtime / "__pycache__").mkdir()
            (runtime / "adapter.py").write_text("one", encoding="utf-8")
            (runtime / "tests" / "test_adapter.py").write_text("test", encoding="utf-8")
            (runtime / "__pycache__" / "adapter.pyc").write_bytes(b"cache")
            first = stage_d_source_digest(root)
            (runtime / "tests" / "test_adapter.py").write_text("changed", encoding="utf-8")
            (runtime / "__pycache__" / "adapter.pyc").write_bytes(b"changed-cache")
            self.assertEqual(first, stage_d_source_digest(root))
            (runtime / "adapter.py").write_text("two", encoding="utf-8")
            self.assertNotEqual(first, stage_d_source_digest(root))

    def test_stage_d_source_digest_rejects_symlink_and_hardlink(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "tools" / "ghb_phase1b"
            runtime.mkdir(parents=True)
            source = runtime / "adapter.py"
            source.write_text("one", encoding="utf-8")
            link = runtime / "linked.py"
            try:
                link.symlink_to(source)
            except OSError as error:
                self.skipTest(f"symlink unavailable: {error}")
            with self.assertRaises(FrozenInputError):
                stage_d_source_digest(root)
            link.unlink()
            hardlink = runtime / "hardlinked.py"
            try:
                hardlink.hardlink_to(source)
            except OSError as error:
                self.skipTest(f"hardlink unavailable: {error}")
            with self.assertRaises(FrozenInputError):
                stage_d_source_digest(root)


if __name__ == "__main__":
    unittest.main()
