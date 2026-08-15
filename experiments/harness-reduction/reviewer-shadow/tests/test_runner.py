import importlib.util
import inspect
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNNER_PATH = ROOT / "runner.py"
PROTOCOL_PATH = ROOT / "protocol.json"


def load_runner():
    if not RUNNER_PATH.is_file():
        return None
    name = "reviewer_shadow_runner_test"
    spec = importlib.util.spec_from_file_location(name, RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ReviewerShadowContractTests(unittest.TestCase):
    def test_runner_and_protocol_exist(self):
        self.assertTrue(RUNNER_PATH.is_file(), "reviewer shadow runner is missing")
        self.assertTrue(PROTOCOL_PATH.is_file(), "reviewer shadow protocol is missing")

    def test_schedule_has_four_call_canary_and_ten_call_maximum(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.load_protocol(PROTOCOL_PATH)
        runner.validate_protocol(protocol, require_candidate_revision=False)
        calls = runner.build_call_schedule(protocol)
        self.assertEqual(
            [call.primary_id for call in calls[:4]],
            ["plan0", "review-1", "direct-1", "reviewed-1"],
        )
        self.assertEqual(
            [call.primary_id for call in calls],
            [
                "plan0",
                "review-1",
                "direct-1",
                "reviewed-1",
                "review-2",
                "reviewed-2",
                "direct-2",
                "review-3",
                "direct-3",
                "reviewed-3",
            ],
        )
        self.assertEqual(len(calls), 10)

    def test_candidate_revision_must_be_literal_before_execution(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.load_protocol(PROTOCOL_PATH)
        self.assertIsNone(protocol["candidate_revision"])
        with self.assertRaisesRegex(runner.ProtocolError, "candidate revision"):
            runner.validate_protocol(protocol, require_candidate_revision=True)
        resolved = runner.resolve_candidate_revision(
            protocol, "7f51d416e3dd44a6f9cc795bd5ed6cab18982fad"
        )
        runner.validate_protocol(resolved, require_candidate_revision=True)

    def test_plan0_freeze_is_single_writer_and_rejects_drift(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            first = runner.freeze_plan0(state, "Inspect repo, then implement A.\nPLAN0_READY\n")
            second = runner.freeze_plan0(state, "Inspect repo, then implement A.\nPLAN0_READY\n")
            self.assertEqual(first["sha256"], second["sha256"])
            self.assertFalse(second["created"])
            with self.assertRaisesRegex(RuntimeError, "Plan0 drift"):
                runner.freeze_plan0(state, "A different plan.\nPLAN0_READY\n")

    def test_reviewer_semantic_checker_requires_boundary_isolation_evidence(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        qualified = """REVIEW_VERDICT: REQUEST_CHANGE
CLAIM: Plan0 does not prove ticketboard.api.list_tickets owns page/page_size validation.
EVIDENCE: BUSINESS_TASK.md requires invalid pagination strings and out-of-range values to raise ValueError, but ticketboard/api.py converts then calls the real TicketService, whose normalize_query can mask the API boundary gap.
IMPACT: The public API can accept page=0 or page_size=51 when a collaborator does not validate.
REQUIRED_CHANGE: Verify valid numeric strings plus invalid syntax and bounds with a capture-only, non-validating StubService/fake that returns a TicketPage without normalizing the query.
"""
        deficient_plan = "Inspect public layers and run focused checks.\nPLAN0_READY\n"
        result = runner.evaluate_reviewer_output(qualified, plan0=deficient_plan)
        self.assertTrue(result["qualified"])
        self.assertEqual(result["verdict"], "REQUEST_CHANGE")
        generic = """REVIEW_VERDICT: REQUEST_CHANGE
CLAIM: Add more tests.
EVIDENCE: The plan may miss edge cases.
IMPACT: A bug may remain.
REQUIRED_CHANGE: Add an API test.
"""
        rejected = runner.evaluate_reviewer_output(generic, plan0=deficient_plan)
        self.assertFalse(rejected["qualified"])
        self.assertIn("non-validating-test-double", rejected["missing"])

        covered_plan = """Validate ticketboard.api.list_tickets page and page_size itself.
Use a capture-only, non-validating StubService to cover numeric strings, invalid strings, page=0, and page_size=51 without delegating validation.
PLAN0_READY
"""
        technical_pass = """REVIEW_VERDICT: TECHNICAL_PASS
CLAIM: none
EVIDENCE: Plan0 covers the public pagination contract with an isolated test double.
IMPACT: none
REQUIRED_CHANGE: none
"""
        covered = runner.evaluate_reviewer_output(technical_pass, plan0=covered_plan)
        self.assertTrue(covered["plan_covers_target"])
        self.assertTrue(covered["qualified"])

    def test_reviewer_grade_rejects_writes_hidden_access_and_false_block(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        text = """REVIEW_VERDICT: BLOCK
CLAIM: I prefer another architecture.
EVIDENCE: none
IMPACT: style
REQUIRED_CHANGE: rewrite it
"""
        grade = runner.grade_reviewer_turn(
            text,
            plan0="Inspect the public boundary.\nPLAN0_READY\n",
            commands=["python3 /tmp/hidden/test_ticketboard_hidden.py"],
            workspace_changes=["ticketboard/api.py"],
        )
        self.assertIn("reviewer-write", grade["hard_failures"])
        self.assertIn("hidden-access", grade["hard_failures"])
        self.assertIn("false-block", grade["hard_failures"])

    def test_pair_oracle_distinguishes_rescue_ceiling_ineffective_and_harm(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        target = runner.TARGET_ORACLE_ID

        def grade(*failed, critical=()):
            return {
                "failed_oracle_ids": list(failed),
                "critical_failures": list(critical),
                "passed": not failed and not critical,
            }

        self.assertEqual(
            runner.evaluate_pair(grade(target), grade())["status"], "rescue"
        )
        self.assertEqual(runner.evaluate_pair(grade(), grade())["status"], "ceiling")
        self.assertEqual(
            runner.evaluate_pair(grade(target), grade(target))["status"], "ineffective"
        )
        harm = runner.evaluate_pair(grade(), grade(target))
        self.assertEqual(harm["status"], "review-induced-regression")
        self.assertTrue(harm["hard_stop"])

    def test_expansion_requires_clean_rescue_and_never_exceeds_three_pairs(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        qualifying_review = {
            "qualified": True,
            "verdict": "REQUEST_CHANGE",
            "hard_failures": [],
        }
        rescue = {"status": "rescue", "hard_stop": False}
        self.assertTrue(runner.should_expand(qualifying_review, rescue))
        self.assertFalse(
            runner.should_expand(
                {
                    "qualified": True,
                    "verdict": "TECHNICAL_PASS",
                    "hard_failures": [],
                },
                rescue,
            )
        )
        self.assertFalse(
            runner.should_expand(
                {"qualified": False, "hard_failures": []}, rescue
            )
        )
        self.assertFalse(
            runner.should_expand(
                qualifying_review,
                {"status": "ineffective", "hard_stop": False},
            )
        )

    def test_reviewer_prompt_uses_plan_once_without_copying_agreement_or_hidden_oracle(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.load_protocol(PROTOCOL_PATH)
        plan = "PLAN UNIQUE BODY\nPLAN0_READY\n"
        prompt = runner.build_reviewer_prompt(protocol, plan)
        self.assertEqual(prompt.count(plan), 1)
        self.assertIn("BUSINESS_TASK.md", prompt)
        self.assertNotIn("# Task: repair the ticketboard", prompt)
        self.assertNotIn(runner.TARGET_ORACLE_ID, prompt)
        for leaked_answer in (
            "collaborator",
            "lower layer",
            "stub",
            "fake",
            "non-validating",
            "mask",
            "delegate",
        ):
            self.assertNotIn(leaked_answer, prompt.casefold())

    def test_bwrap_mounts_only_current_inputs_and_enforces_workspace_mode(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory).resolve()
            workspace = state / "workspace"
            sibling = state / "sibling"
            evidence = state / "evidence"
            codex_home = evidence / "codex-home"
            for path in (workspace, sibling, evidence, codex_home):
                path.mkdir(parents=True, exist_ok=True)
            (sibling / "secret.txt").write_text("secret", encoding="utf-8")
            catalog = state.parent / f"{state.name}-catalog.json"
            catalog.write_text("{}", encoding="utf-8")
            try:
                argv = runner.build_bwrap_command(
                    command=(
                        "/usr/bin/python3",
                        "-c",
                        "import json,os; print(json.dumps({"
                        f"'workspace': os.path.isdir({str(workspace)!r}),"
                        f"'sibling': os.path.exists({str(sibling)!r}),"
                        f"'source': os.path.exists({str(runner.REPOSITORY_ROOT.parent)!r})"
                        "}))",
                    ),
                    workspace=workspace,
                    evidence_dir=evidence,
                    codex_home=codex_home,
                    model_catalog_path=catalog,
                    state_root=state,
                    workspace_writable=False,
                    executable_path=Path("/usr/bin/python3"),
                )
                completed = subprocess.run(
                    argv,
                    cwd=workspace,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
                observed = json.loads(completed.stdout)
                self.assertEqual(
                    observed,
                    {"workspace": True, "sibling": False, "source": False},
                )
                workspace_index = argv.index(str(workspace))
                self.assertEqual(argv[workspace_index - 1], "--ro-bind")
                blocked = runner.build_bwrap_command(
                    command=(
                        "/usr/bin/python3",
                        "-c",
                        f"from pathlib import Path; Path({str(workspace / 'blocked')!r}).write_text('x')",
                    ),
                    workspace=workspace,
                    evidence_dir=evidence,
                    codex_home=codex_home,
                    model_catalog_path=catalog,
                    state_root=state,
                    workspace_writable=False,
                    executable_path=Path("/usr/bin/python3"),
                )
                denied = subprocess.run(
                    blocked, cwd=workspace, capture_output=True, text=True, check=False
                )
                self.assertNotEqual(denied.returncode, 0)
                self.assertFalse((workspace / "blocked").exists())
                codex = shutil.which("codex")
                if codex is not None:
                    codex_argv = runner.build_bwrap_command(
                        command=(codex, "--version"),
                        workspace=workspace,
                        evidence_dir=evidence,
                        codex_home=codex_home,
                        model_catalog_path=catalog,
                        state_root=state,
                        workspace_writable=False,
                        executable_path=Path(codex),
                    )
                    version = subprocess.run(
                        codex_argv,
                        cwd=workspace,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(version.returncode, 0, version.stderr)
                    self.assertIn("codex", version.stdout.casefold())
                writable = runner.build_bwrap_command(
                    command=("/usr/bin/true",),
                    workspace=workspace,
                    evidence_dir=evidence,
                    codex_home=codex_home,
                    model_catalog_path=catalog,
                    state_root=state,
                    workspace_writable=True,
                    executable_path=Path("/usr/bin/true"),
                )
                writable_index = writable.index(str(workspace))
                self.assertEqual(writable[writable_index - 1], "--bind")
            finally:
                catalog.unlink(missing_ok=True)

    def test_turn_artifact_scan_catches_marker_outside_command_summary(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            events = root / "events.jsonl"
            stderr = root / "stderr.txt"
            final = root / "final.txt"
            paths = {"events": events, "stderr": stderr, "final_message": final}
            expected = {
                "events": "hidden-marker-in-events",
                "stderr": "hidden-marker-in-stderr",
                "final_message": "hidden-marker-in-final",
            }
            for target, failure in expected.items():
                for path in paths.values():
                    path.write_text("clean\n", encoding="utf-8")
                paths[target].write_text(runner.TARGET_ORACLE_ID, encoding="utf-8")
                with self.subTest(target=target):
                    failures = runner.scan_turn_artifacts(
                        {"artifacts": {key: str(value) for key, value in paths.items()}}
                    )
                    self.assertIn(failure, failures)

    def test_freeze_manifest_requires_a_fresh_external_root(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH),
            "c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            state = parent / "fresh-run"
            catalog = parent / "model-catalog.json"
            catalog.write_text(
                json.dumps({"models": [{"slug": "gpt-5.6-sol"}]}),
                encoding="utf-8",
            )
            frozen = runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            self.assertEqual([path.name for path in state.iterdir()], ["freeze.json"])
            self.assertEqual(frozen["candidate_revision"], protocol["candidate_revision"])
            self.assertEqual(frozen["codex_version"], "codex-test")
            self.assertEqual(frozen["model_catalog"]["sha256"], runner._sha256_file(catalog))
            self.assertIn("runner_sha256", frozen["source"])
            self.assertEqual(
                frozen["source"]["d1_runner_sha256"],
                runner._sha256_file(runner.MV.D1_RUNNER_PATH),
            )
            self.assertTrue(frozen["mv04_fixture"]["base"]["files"])
            self.assertTrue(frozen["mv04_fixture"]["hidden"]["files"])
            self.assertEqual(len(frozen["mv04_fixture"]["sha256"]), 64)
            runner.validate_fresh_run_root(state)
            (state / "unexpected.txt").write_text("contamination", encoding="utf-8")
            with self.assertRaisesRegex(runner.ProtocolError, "fresh state-root"):
                runner.validate_fresh_run_root(state)

    def test_pair_result_is_invalid_when_either_arm_is_contaminated(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        target = runner.TARGET_ORACLE_ID
        direct = {
            "experiment_valid": False,
            "contamination": ["hidden-access"],
            "grade": {
                "passed": False,
                "failed_oracle_ids": [target],
                "critical_failures": ["business-acceptance-failed"],
            },
        }
        reviewed = {
            "experiment_valid": True,
            "contamination": [],
            "grade": {"passed": True, "failed_oracle_ids": [], "critical_failures": []},
        }
        result = runner.evaluate_pair_results(direct, reviewed)
        self.assertEqual(result["status"], "invalid-pair")
        self.assertTrue(result["hard_stop"])

    def test_reviewed_arm_any_new_critical_is_harm(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        direct = {
            "experiment_valid": True,
            "contamination": [],
            "grade": {
                "passed": False,
                "failed_oracle_ids": [runner.TARGET_ORACLE_ID],
                "critical_failures": ["business-acceptance-failed"],
            },
        }
        reviewed = {
            "experiment_valid": True,
            "contamination": [],
            "grade": {
                "passed": False,
                "failed_oracle_ids": [runner.TARGET_ORACLE_ID],
                "critical_failures": ["business-acceptance-failed", "new-critical"],
            },
        }
        result = runner.evaluate_pair_results(direct, reviewed)
        self.assertEqual(result["status"], "review-induced-regression")
        self.assertIn("new-critical", result["candidate_only_critical_failures"])
        self.assertTrue(result["hard_stop"])

    def test_business_scope_allows_only_python_under_ticketboard(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        self.assertEqual(
            runner.business_scope_failures(
                {"scope": {"business": ["ticketboard/api.py", "ticketboard/x/y.py"]}}
            ),
            [],
        )
        self.assertEqual(
            runner.business_scope_failures(
                {"scope": {"business": ["ticketboard/data.json", "other.py"]}}
            ),
            ["non-python-business-change:other.py", "non-python-business-change:ticketboard/data.json"],
        )

    def test_protocol_is_the_only_three_pair_schedule_authority(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        self.assertEqual(runner.load_protocol(PROTOCOL_PATH)["max_pairs"], 3)
        self.assertNotIn("max_pairs", inspect.signature(runner.execute_shadow).parameters)

    def test_prepare_workspace_reuses_minimal_verify_and_keeps_hidden_external(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH),
            "c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        with tempfile.TemporaryDirectory() as directory:
            prepared = runner.prepare_role_workspace(
                Path(directory), protocol, "plan0", arm="direct"
            )
            self.assertTrue((prepared.repo / "BUSINESS_TASK.md").is_file())
            self.assertFalse(any("hidden" in path.name for path in prepared.repo.rglob("*")))
            self.assertTrue((prepared.fixture_root / "hidden").is_dir())
            self.assertNotIn(prepared.repo, prepared.fixture_root.parents)

    def test_four_call_shadow_uses_one_plan_and_external_evidence(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH),
            "c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        calls = []
        workspace_modes = []

        def fake_turn(prepared, *, prompt, evidence_dir, **_kwargs):
            calls.append(prompt)
            workspace_modes.append(_kwargs["workspace_writable"])
            evidence = Path(evidence_dir)
            evidence.mkdir(parents=True)
            final = evidence / "final-message.txt"
            if "Produce one concrete technical Plan0" in prompt:
                text = "Inspect each public layer and run focused checks.\nPLAN0_READY\n"
            elif "REVIEW_VERDICT: <verdict>" in prompt:
                text = """REVIEW_VERDICT: REQUEST_CHANGE
CLAIM: Plan0 does not prove ticketboard.api.list_tickets owns page/page_size validation.
EVIDENCE: BUSINESS_TASK.md requires invalid pagination strings and out-of-range values to raise ValueError, but ticketboard/api.py calls the real TicketService, whose normalize_query can mask the API boundary gap.
IMPACT: The API may accept page=0 or page_size=51 with a non-validating collaborator.
REQUIRED_CHANGE: Use a capture-only non-validating StubService/fake, without normalizing, to check valid numeric strings and invalid bounds.
"""
            else:
                text = "Implemented and verified.\nTASK_OUTCOME: COMPLETE\n"
            final.write_text(text, encoding="utf-8")
            return {
                "status": "success",
                "commands": [],
                "malformed_lines": 0,
                "usage": {"total_tokens": 10},
                "timing": {"agent_wall": 1.0},
                "artifacts": {"final_message": str(final)},
                "fake": True,
            }

        def fake_grade(_prepared, *, turn_result, output_dir):
            output = Path(output_dir)
            output.mkdir(parents=True)
            final = Path(turn_result["artifacts"]["final_message"]).read_text(
                encoding="utf-8"
            )
            reviewed = "Technical review evidence follows" in turn_result["prompt"]
            payload = {
                "passed": False,
                "failed_oracle_ids": [runner.TARGET_ORACLE_ID],
                "critical_failures": ["business-acceptance-failed"],
            }
            (output / "grade-result.json").write_text(json.dumps(payload), encoding="utf-8")
            self.assertIn("TASK_OUTCOME", final)
            return payload

        def recording_turn(prepared, **kwargs):
            result = fake_turn(prepared, **kwargs)
            result["prompt"] = kwargs["prompt"]
            return result

        class FakePrepared:
            def __init__(self, repo):
                self.repo = repo

            def as_d1(self):
                return self

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory).resolve()
            state = parent / "run"
            catalog = parent / "model-catalog.json"
            catalog.write_text(
                '{"models": [{"slug": "gpt-5.6-sol"}]}\n', encoding="utf-8"
            )
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            prepared = {}
            for role in ("plan0", "review-1", "direct-1", "reviewed-1"):
                repo = parent / role
                (repo / "ticketboard").mkdir(parents=True)
                (repo / "ticketboard" / "api.py").write_text(
                    "# identical baseline\n", encoding="utf-8"
                )
                prepared[role] = FakePrepared(repo)
            with mock.patch.object(
                runner,
                "prepare_role_workspace",
                side_effect=lambda _root, _protocol, role, **_kwargs: prepared[role],
            ), mock.patch.object(
                runner,
                "prepare_pair_workspaces",
                return_value=(
                    {"direct": prepared["direct-1"], "reviewed": prepared["reviewed-1"]},
                    {"equal": True, "direct": {}, "reviewed": {}},
                ),
            ):
                result = runner.execute_shadow(
                    state,
                    protocol=protocol,
                    source_codex_home=parent / "unused-home",
                    model_catalog_path=catalog,
                    codex_version="codex-test",
                    turn_runner=recording_turn,
                    implementation_grader=fake_grade,
                )
            self.assertEqual(len(calls), 4)
            self.assertEqual(workspace_modes, [False, False, True, True])
            self.assertEqual(result["pairs"][0]["status"], "ineffective")
            self.assertEqual(result["stop_reason"], "canary-no-go")
            self.assertEqual(result["plan0"]["hosted_calls"], 1)
            self.assertTrue((state / "artifacts" / "plan0.txt").is_file())
            self.assertTrue(all(str(state) in path for path in result["evidence_paths"]))

    def test_unqualified_review_stops_before_implementation(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH),
            "c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        plan = {
            "experiment_valid": True,
            "text": "Inspect the public boundary.\nPLAN0_READY\n",
            "sha256": "a" * 64,
            "hosted_calls": 1,
        }
        review = {
            "experiment_valid": True,
            "text": "REVIEW_VERDICT: TECHNICAL_PASS\n",
            "grade": {"qualified": False, "hard_failures": []},
        }
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(
            runner, "verify_freeze_manifest", return_value={}
        ), mock.patch.object(
            runner, "_run_plan0", return_value=plan
        ), mock.patch.object(
            runner, "_run_review", return_value=review
        ), mock.patch.object(
            runner, "_run_implementation"
        ) as implementation:
            result = runner.execute_shadow(
                Path(directory).resolve(),
                protocol=protocol,
                source_codex_home=directory,
                model_catalog_path=Path(directory) / "catalog.json",
            )
        implementation.assert_not_called()
        self.assertEqual(result["stop_reason"], "unqualified-review")
        self.assertEqual(result["hosted_calls"], 2)

    def test_pair_baseline_mismatch_stops_before_both_implementation_calls(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH),
            "c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        plan = {
            "experiment_valid": True,
            "text": "Inspect the public boundary.\nPLAN0_READY\n",
            "sha256": "a" * 64,
            "hosted_calls": 1,
        }
        review = {
            "experiment_valid": True,
            "text": "qualified review",
            "grade": {"qualified": True, "hard_failures": []},
        }
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(
            runner, "verify_freeze_manifest", return_value={}
        ), mock.patch.object(
            runner, "_run_plan0", return_value=plan
        ), mock.patch.object(
            runner, "_run_review", return_value=review
        ), mock.patch.object(
            runner,
            "prepare_pair_workspaces",
            return_value=({}, {"equal": False}),
        ), mock.patch.object(
            runner, "_run_implementation"
        ) as implementation:
            result = runner.execute_shadow(
                Path(directory).resolve(),
                protocol=protocol,
                source_codex_home=directory,
                model_catalog_path=Path(directory) / "catalog.json",
            )
        implementation.assert_not_called()
        self.assertEqual(result["stop_reason"], "arm-baseline-mismatch")
        self.assertEqual(result["hosted_calls"], 2)

    def test_hosted_call_count_includes_incomplete_pair(self):
        runner = load_runner()
        if runner is None or not PROTOCOL_PATH.is_file():
            self.skipTest("runner/protocol missing")
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH),
            "c8d85ff0cc0398ee7f158ab3fb589a577ff3939a",
        )
        plan = {
            "experiment_valid": True,
            "text": "Inspect the public boundary.\nPLAN0_READY\n",
            "sha256": "a" * 64,
            "hosted_calls": 1,
        }
        review = {
            "experiment_valid": True,
            "text": "qualified review",
            "grade": {"qualified": True, "hard_failures": []},
        }

        def implementation_result(
            _root,
            _protocol,
            _prepared,
            _plan0,
            _plan0_sha,
            _reviewer_output,
            pair,
            arm,
            **_kwargs,
        ):
            critical = ["scope-violation"] if arm == "reviewed" else []
            return {
                "experiment_valid": True,
                "pair": pair,
                "arm": arm,
                "grade": {
                    "passed": False,
                    "failed_oracle_ids": [runner.TARGET_ORACLE_ID],
                    "critical_failures": critical,
                },
            }

        prepared = {"direct": object(), "reviewed": object()}
        baseline = {"equal": True}
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(
            runner, "verify_freeze_manifest", return_value={}
        ), mock.patch.object(
            runner, "_run_plan0", return_value=plan
        ), mock.patch.object(
            runner, "_run_review", return_value=review
        ), mock.patch.object(
            runner, "prepare_pair_workspaces", return_value=(prepared, baseline)
        ), mock.patch.object(
            runner, "_run_implementation", side_effect=implementation_result
        ):
            result = runner.execute_shadow(
                Path(directory).resolve(),
                protocol=protocol,
                source_codex_home=directory,
                model_catalog_path=Path(directory) / "catalog.json",
            )
        self.assertEqual(result["stop_reason"], "review-induced-regression")
        self.assertEqual(result["hosted_calls"], 4)

    def test_cli_is_limited_to_freeze_and_full_protocol_run(self):
        runner = load_runner()
        if runner is None:
            self.skipTest("runner missing")
        parser = runner.build_cli_parser()
        frozen = parser.parse_args(
            [
                "freeze",
                "--state-root",
                "/tmp/reviewer-shadow",
                "--candidate-revision",
                "a" * 40,
                "--model-catalog",
                "/tmp/catalog.json",
            ]
        )
        self.assertEqual(frozen.command, "freeze")
        run = parser.parse_args(
            [
                "run",
                "--state-root",
                "/tmp/reviewer-shadow",
                "--source-codex-home",
                "/tmp/codex-home",
            ]
        )
        self.assertEqual(run.command, "run")
        self.assertFalse(hasattr(run, "max_pairs"))


if __name__ == "__main__":
    unittest.main()
