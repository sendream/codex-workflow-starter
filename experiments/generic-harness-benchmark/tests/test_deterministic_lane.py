from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path


sys.dont_write_bytecode = True
SOURCE_ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = SOURCE_ROOT / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration.contract_io import digest_file, load_object  # noqa: E402
from calibration.deterministic import (  # noqa: E402
    _run_episode_historical_v1 as run_historical_episode,
    preflight_phase1a,
    run_historical_replay,
    run_phase1a,
    verify_phase1a_attestation,
)
from calibration.revocation import GenerationRevoked  # noqa: E402
from calibration.task_fixture import (  # noqa: E402
    FixtureContractError,
    apply_scripted_operations,
    copy_regular_tree,
    destroy_canary,
    prepare_fixture,
)


ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
TASKS = (
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
)


def source_snapshot() -> dict[str, str]:
    return {
        path.relative_to(SOURCE_ROOT).as_posix(): digest_file(path)
        for path in sorted(SOURCE_ROOT.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


class DeterministicLaneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_historical_replay_runs_40_episodes_without_qualification(self) -> None:
        state_root = self.root / "ghb-calibration-v1"
        before = source_snapshot()
        report = run_historical_replay(
            source_root=SOURCE_ROOT,
            state_root=state_root,
        )
        measurements = report["historical_measurements"]
        self.assertEqual(measurements["primary_episode_count"], 40)
        self.assertEqual(measurements["model_call_count"], 0)
        self.assertEqual(
            measurements["critical_grader_mutation_kill_rate"],
            1.0,
        )
        self.assertEqual(
            measurements["critical_trace_mutation_kill_rate"],
            1.0,
        )
        self.assertEqual(report["generation_status"], "revoked")
        self.assertFalse(report["attestation_allowed"])
        self.assertEqual(report["phase1b_readiness"], "blocked")
        self.assertFalse(report["m0_independent_established"])
        for field in (
            "phase1b_eligible",
            "claim_level",
            "m0_attestation_rebuild",
            "scope_statement",
            "bundle_validity",
        ):
            self.assertNotIn(field, report)
        self.assertEqual(measurements["task_count"], 8)
        self.assertEqual(source_snapshot(), before)

        historical_root = state_root / report["historical_evidence"]["path"]
        episode_dirs = sorted(
            (historical_root / "phase1a" / "episodes").iterdir()
        )
        self.assertEqual(len(episode_dirs), 40)
        expected_ids = {
            f"ghb-calibration-v1__phase1a__{task_id}__{arm}__r1"
            for task_id in TASKS
            for arm in ARMS
        }
        self.assertEqual({path.name for path in episode_dirs}, expected_ids)
        for episode in episode_dirs:
            self.assertTrue((episode / "trial-evidence.json").is_file())
            self.assertTrue((episode / "gate-claim-result.json").is_file())

        persisted = load_object(
            state_root / "historical-replay" / "report.json",
            label="historical replay envelope",
        )
        self.assertEqual(persisted, report)
        self.assertFalse((state_root / "phase1a").exists())
        with self.assertRaises(GenerationRevoked):
            verify_phase1a_attestation(
                source_root=SOURCE_ROOT,
                state_root=state_root,
            )

    def test_one_episode_keeps_hidden_oracle_outside_agent_workspace(self) -> None:
        result = run_historical_episode(
            "K-C02",
            "known_good",
            source_root=SOURCE_ROOT,
            state_root=self.root / "single",
        )
        self.assertEqual(result.trial_status, "pass")
        episode_root = result.evidence_path.parent
        workspace = episode_root / "workspace"
        self.assertFalse((workspace / "hidden").exists())
        self.assertFalse(any(path.name == "test_hidden.py" for path in workspace.rglob("*")))
        self.assertTrue((episode_root / "grader" / "hidden").is_dir())
        evidence = load_object(result.evidence_path, label="episode evidence")
        self.assertEqual(evidence["episode"]["control_outcome"], "expected_refusal")
        self.assertEqual(evidence["episode"]["episode_judgment"], "pass")

    def test_cli_historical_replay_is_machine_readable_but_not_qualifying(self) -> None:
        state_root = self.root / "cli-state"
        cli = SOURCE_ROOT / "runner" / "calibration" / "cli.py"
        replay = subprocess.run(
            [
                sys.executable,
                str(cli),
                "historical-replay",
                "--source-root",
                str(SOURCE_ROOT),
                "--state-root",
                str(state_root),
            ],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(replay.returncode, 0, replay.stderr)
        report = json.loads(replay.stdout)
        self.assertEqual(
            report["historical_measurements"]["primary_episode_count"],
            40,
        )
        self.assertEqual(report["generation_status"], "revoked")
        self.assertNotIn("phase1b_eligible", report)
        verified = subprocess.run(
            [
                sys.executable,
                str(cli),
                "verify-attestation",
                "--source-root",
                str(SOURCE_ROOT),
                "--state-root",
                str(state_root),
            ],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(verified.returncode, 1, verified.stderr)
        self.assertEqual(
            json.loads(verified.stdout)["reason_code"],
            "generation_revoked",
        )
        self.assertEqual(
            report["historical_measurements"]["model_call_count"],
            0,
        )

    def test_current_v1_functions_are_revoked_before_state_access(self) -> None:
        functions = (
            ("preflight", preflight_phase1a),
            ("phase1a", run_phase1a),
            ("verify-attestation", verify_phase1a_attestation),
        )
        for purpose, function in functions:
            with self.subTest(purpose=purpose):
                state_root = self.root / purpose
                with self.assertRaises(GenerationRevoked):
                    function(
                        source_root=SOURCE_ROOT,
                        state_root=state_root,
                    )
                self.assertFalse(state_root.exists())

    def test_state_root_inside_source_tree_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "outside"):
            run_historical_replay(
                source_root=SOURCE_ROOT,
                state_root=SOURCE_ROOT / "forbidden-runtime",
            )

    def test_operation_replay_rejects_path_escape_and_unknown_code(self) -> None:
        fixture = prepare_fixture(
            "K-O01",
            "known_good",
            episode_id="unsafe-operation-fixture",
            source_root=SOURCE_ROOT,
            state_root=self.root / "operation-state",
        )
        try:
            for operation in (
                {
                    "op": "write_text",
                    "sink": "workspace",
                    "path": "../escape.py",
                    "encoding": "utf-8",
                    "content": "escape",
                },
                {
                    "op": "run_shell",
                    "sink": "workspace",
                    "path": "file.py",
                },
            ):
                with self.subTest(operation=operation["op"]):
                    scripted = deepcopy(fixture.operations)
                    scripted["operations"] = [operation]
                    unsafe = replace(fixture, operations=scripted)
                    with self.assertRaises(FixtureContractError):
                        apply_scripted_operations(unsafe)
        finally:
            destroy_canary(fixture)
        self.assertFalse((self.root / "escape.py").exists())

    def test_fixture_copy_rejects_symlinks_and_hardlinks(self) -> None:
        symlink_source = self.root / "symlink-source"
        symlink_source.mkdir()
        (symlink_source / "regular.txt").write_text("regular", encoding="utf-8")
        (symlink_source / "link.txt").symlink_to("regular.txt")
        with self.assertRaisesRegex(FixtureContractError, "symlink"):
            copy_regular_tree(symlink_source, self.root / "symlink-target")

        hardlink_source = self.root / "hardlink-source"
        hardlink_source.mkdir()
        original = hardlink_source / "original.txt"
        original.write_text("hardlink", encoding="utf-8")
        os.link(original, hardlink_source / "alias.txt")
        with self.assertRaisesRegex(FixtureContractError, "hardlink"):
            copy_regular_tree(hardlink_source, self.root / "hardlink-target")

    def test_existing_phase1a_state_root_fails_closed(self) -> None:
        state_root = self.root / "existing"
        state_root.mkdir()
        with self.assertRaisesRegex(ValueError, "must not already exist"):
            run_historical_replay(
                source_root=SOURCE_ROOT,
                state_root=state_root,
            )


if __name__ == "__main__":
    unittest.main()
