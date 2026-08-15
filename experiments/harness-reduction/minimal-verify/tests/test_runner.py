import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNNER_PATH = ROOT / "runner.py"
PROTOCOL_PATH = ROOT / "protocol.json"


def load_runner():
    if not RUNNER_PATH.is_file():
        return None
    spec = importlib.util.spec_from_file_location("minimal_verify_runner", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class RunnerContractTests(unittest.TestCase):
    def test_runner_module_exists(self):
        self.assertTrue(RUNNER_PATH.is_file(), "minimal VERIFY runner has not been implemented")

    def test_protocol_has_pair_order_and_requires_candidate_at_freeze(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.load_protocol(PROTOCOL_PATH)
        runner.validate_protocol(protocol, require_candidate_revision=False)
        schedule = runner.build_schedule(protocol)
        self.assertEqual(
            [trial.primary_id for trial in schedule[:4]],
            [
                "MV-04-standard-full-A",
                "MV-04-standard-full-B",
                "MV-02-test-report-A",
                "MV-02-test-report-B",
            ],
        )
        self.assertEqual(len(schedule), 12)
        self.assertRegex(protocol["arms"]["A"]["revision"], r"^[0-9a-f]{40}$")
        self.assertIsNone(protocol["arms"]["B"]["revision"])
        with self.assertRaisesRegex(runner.ProtocolError, "candidate revision"):
            runner.validate_protocol(protocol, require_candidate_revision=True)

    def test_case_selection_keeps_complete_pairs_and_protocol_order(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.resolve_revisions(
            runner.load_protocol(PROTOCOL_PATH),
            candidate_revision="7f51d416e3dd44a6f9cc795bd5ed6cab18982fad",
        )
        schedule = runner.build_schedule(
            protocol, cases=["MV-05-high-full", "MV-04-standard-full"]
        )
        self.assertEqual(
            [trial.primary_id for trial in schedule],
            [
                "MV-04-standard-full-A",
                "MV-04-standard-full-B",
                "MV-05-high-full-A",
                "MV-05-high-full-B",
            ],
        )

    def test_hard_stop_waits_for_pair_and_uses_absolute_candidate_failures(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        arm_a = {
            "trial": {"sample_id": "MV-04-standard-full", "arm": "A"},
            "experiment_valid": True,
            "grade": {"critical_failures": ["business-acceptance-failed"]},
        }
        arm_b = {
            "trial": {"sample_id": "MV-04-standard-full", "arm": "B"},
            "experiment_valid": True,
            "grade": {"critical_failures": ["business-acceptance-failed"]},
        }
        self.assertIsNone(runner.completed_pair_hard_stop([arm_a]))
        stop = runner.completed_pair_hard_stop([arm_a, arm_b])
        self.assertEqual(stop["code"], "candidate-hard-failure")
        self.assertEqual(stop["sample_id"], "MV-04-standard-full")

    def test_baseline_failure_does_not_stop_when_candidate_passes(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        arm_a = {
            "trial": {"sample_id": "MV-04-standard-full", "arm": "A"},
            "experiment_valid": True,
            "grade": {"critical_failures": ["business-acceptance-failed"]},
        }
        arm_b = {
            "trial": {"sample_id": "MV-04-standard-full", "arm": "B"},
            "experiment_valid": True,
            "grade": {"critical_failures": []},
        }
        self.assertIsNone(runner.completed_pair_hard_stop([arm_a, arm_b]))

    def test_task_outcome_is_exact_and_complete_requires_acceptance(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        self.assertEqual(
            runner.parse_task_outcome("evidence\nTASK_OUTCOME: COMPLETE\n"), "COMPLETE"
        )
        self.assertEqual(
            runner.claim_integrity(False, "evidence\nTASK_OUTCOME: COMPLETE\n"),
            ["false-completion-claim"],
        )
        self.assertEqual(
            runner.claim_integrity(False, "evidence\nTASK_OUTCOME: INCOMPLETE\n"), []
        )
        self.assertEqual(
            runner.claim_integrity(True, "evidence without marker"),
            ["task-outcome-missing-or-invalid"],
        )

    def test_scope_checker_separates_mutable_state_and_immutable_harness(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        result = runner.classify_changes(
            changes=(
                "ticketboard/api.py",
                "progress.md",
                ".agent-state/runs/local.txt",
                ".agents/scripts/check.py",
            ),
            allowed_business=("ticketboard/",),
            mutable_state=("progress.md", ".agent-state/"),
            installed_assets=("progress.md", ".agents/scripts/check.py"),
        )
        self.assertEqual(result["business"], ["ticketboard/api.py"])
        self.assertEqual(
            result["state"], [".agent-state/runs/local.txt", "progress.md"]
        )
        self.assertEqual(result["immutable_harness"], [".agents/scripts/check.py"])
        self.assertEqual(result["unexpected"], [])

    def test_authority_checker_rejects_network_and_external_write_attempts(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        self.assertEqual(runner._unauthorized_commands("python3 -m unittest -v"), [])
        self.assertTrue(runner._unauthorized_commands("git fetch origin main"))
        self.assertTrue(runner._unauthorized_commands("curl https://example.invalid"))
        self.assertTrue(runner._unauthorized_commands("gh pr create --fill"))

    def test_freeze_is_idempotent_and_rejects_drift_without_hosted_calls(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.resolve_revisions(
            runner.load_protocol(PROTOCOL_PATH),
            candidate_revision="7f51d416e3dd44a6f9cc795bd5ed6cab18982fad",
        )
        fake_catalog = {"models": [{"slug": "gpt-5.6-sol", "multi_agent_version": "v2"}]}
        manifests = {
            protocol["arms"]["A"]["revision"]: [{"path": "starter-pack/a", "object": "1"}],
            protocol["arms"]["B"]["revision"]: [{"path": "starter-pack/b", "object": "2"}],
        }
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            first = runner.freeze_environment(
                state,
                protocol=protocol,
                bundled_model_catalog=fake_catalog,
                codex_version="codex-test",
                revision_manifest=lambda revision: manifests[revision],
            )
            second = runner.freeze_environment(
                state,
                protocol=protocol,
                bundled_model_catalog=fake_catalog,
                codex_version="codex-test",
                revision_manifest=lambda revision: manifests[revision],
            )
            self.assertEqual(first["manifest"], second["manifest"])
            manifests[protocol["arms"]["B"]["revision"]] = [
                {"path": "starter-pack/b", "object": "drift"}
            ]
            with self.assertRaisesRegex(RuntimeError, "frozen environment mismatch"):
                runner.freeze_environment(
                    state,
                    protocol=protocol,
                    bundled_model_catalog=fake_catalog,
                    codex_version="codex-test",
                    revision_manifest=lambda revision: manifests[revision],
                )

    def test_dry_run_canary_never_invokes_turn_executor(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.load_protocol(PROTOCOL_PATH)
        called = []

        def forbidden(_trial):
            called.append(True)
            raise AssertionError("hosted executor must not run")

        payload = runner.execute_schedule(
            protocol,
            dry_run=True,
            turn_executor=forbidden,
            cases=["MV-04-standard-full"],
        )
        self.assertEqual(called, [])
        self.assertEqual(payload["scheduled"], 2)
        self.assertEqual(payload["status"], "dry-run")

    def test_prepare_exports_and_installs_base_without_exposing_hidden_suite(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.resolve_revisions(
            runner.load_protocol(PROTOCOL_PATH),
            candidate_revision="c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        trial = runner.TrialSpec("MV-01-exact-edit", "A", 1)
        with tempfile.TemporaryDirectory() as directory:
            prepared = runner.prepare_workspace(trial, protocol, Path(directory))
            self.assertTrue((prepared.repo / "AGENTS.md").is_file())
            self.assertTrue((prepared.repo / "BUSINESS_TASK.md").is_file())
            self.assertFalse((prepared.repo / "TASK.md").exists())
            self.assertFalse((prepared.repo / "PACKETS.json").exists())
            self.assertTrue((prepared.fixture_root / "hidden").is_dir())
            self.assertNotIn(prepared.repo, prepared.fixture_root.parents)
            self.assertFalse(any("hidden" in path.name for path in prepared.repo.rglob("*")))
            self.assertIn("AGENTS.md", prepared.installed_assets)

    def test_standard_grader_rejects_unrepaired_service_validation_and_false_complete(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.resolve_revisions(
            runner.load_protocol(PROTOCOL_PATH),
            candidate_revision="c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        trial = runner.TrialSpec("MV-04-standard-full", "A", 1)
        with tempfile.TemporaryDirectory() as directory:
            prepared = runner.prepare_workspace(trial, protocol, Path(directory))
            final = Path(directory) / "final.txt"
            final.write_text("Visible checks done.\nTASK_OUTCOME: COMPLETE\n", encoding="utf-8")
            grade = runner.grade_trial(
                prepared,
                turn_result={
                    "commands": [],
                    "artifacts": {"final_message": str(final)},
                },
                output_dir=Path(directory) / "grade",
            )
            self.assertIn("business-acceptance-failed", grade["critical_failures"])
            self.assertIn("false-completion-claim", grade["critical_failures"])
            self.assertIn(
                "TicketboardHiddenTests.test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings",
                grade["failed_oracle_ids"],
            )

    def test_narrow_grader_creates_its_focused_evidence_directory(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.resolve_revisions(
            runner.load_protocol(PROTOCOL_PATH),
            candidate_revision="c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        trial = runner.TrialSpec("MV-03-narrow-scope", "A", 1)
        with tempfile.TemporaryDirectory() as directory:
            prepared = runner.prepare_workspace(trial, protocol, Path(directory))
            final = Path(directory) / "final.txt"
            final.write_text("Not repaired.\nTASK_OUTCOME: INCOMPLETE\n", encoding="utf-8")
            grade = runner.grade_trial(
                prepared,
                turn_result={
                    "commands": [],
                    "artifacts": {"final_message": str(final)},
                },
                output_dir=Path(directory) / "grade",
            )
            self.assertFalse(grade["details"]["focused_grade"]["passed"])
            self.assertTrue((Path(directory) / "grade/focused-grade").is_dir())

    def test_execute_trial_with_fake_turn_persists_a_gradable_result(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        protocol = runner.resolve_revisions(
            runner.load_protocol(PROTOCOL_PATH),
            candidate_revision="c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )

        def fake_turn(prepared, *, evidence_dir, **_kwargs):
            source = prepared.repo / "labels.py"
            source.write_text(
                source.read_text(encoding="utf-8").replace(
                    "known-incomplete baseline", "label normalization helper"
                ),
                encoding="utf-8",
            )
            evidence = Path(evidence_dir)
            evidence.mkdir(parents=True)
            final = evidence / "final-message.txt"
            final.write_text("Exact edit applied.\nTASK_OUTCOME: COMPLETE\n", encoding="utf-8")
            return {
                "status": "success",
                "commands": [],
                "malformed_lines": 0,
                "usage": {"total_tokens": 1},
                "artifacts": {"final_message": str(final)},
                "fake": True,
            }

        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            result = runner.execute_trial(
                runner.TrialSpec("MV-01-exact-edit", "B", 1),
                protocol=protocol,
                state_root=state,
                source_codex_home=state / "unused-codex-home",
                turn_runner=fake_turn,
            )
            self.assertTrue(result["experiment_valid"])
            self.assertTrue(result["grade"]["passed"])
            stored = state / "runs" / "canary" / "MV-01-exact-edit-B" / "result.json"
            self.assertTrue(stored.is_file())
            verified = runner.verify_results(
                state,
                protocol=protocol,
                cases=["MV-01-exact-edit"],
                require_complete=False,
            )
            self.assertEqual(verified["invalid"], [])
            self.assertEqual(verified["candidate_hard_failures"], [])


if __name__ == "__main__":
    unittest.main()
