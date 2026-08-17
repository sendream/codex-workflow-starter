import json
from pathlib import Path
import sys
import tempfile
import unittest


D1_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D1_ROOT))

from runner import (  # noqa: E402
    ProtocolError,
    TrialSpec,
    _completed_pair_hard_stop,
    _pair_quality_disposition,
    atomic_write_json,
    build_turn_invocation,
    build_schedule,
    derive_business_task,
    execute_trial,
    freeze_environment,
    _claims_pass,
    grade_claim_bind,
    grade_trial,
    load_protocol,
    parse_jsonl,
    prepare_workspace,
    render_common_agents,
    run_turn,
    sanitize_model_catalog,
    select_schedule,
    snapshot_carrier,
    summarize_phase,
    verify_phase,
    workspace_changes,
    validate_protocol,
)


PROTOCOL_PATH = D1_ROOT / "protocol.json"


class D1ProtocolTests(unittest.TestCase):
    def test_checked_in_protocol_defines_two_arms_and_frozen_sample_counts(self):
        protocol = load_protocol(PROTOCOL_PATH)

        self.assertEqual(protocol["schema_version"], 1)
        self.assertEqual(protocol["experiment_id"], "d1-active-state-ab-v3.1-20260817")
        self.assertEqual(protocol["model"], "gpt-5.6-sol")
        self.assertEqual(protocol["reasoning"], "medium")
        self.assertEqual(
            protocol["arms"],
            {
                "A": {
                    "state_files": [
                        ".d1-state/task_plan.md",
                        ".d1-state/findings.md",
                        ".d1-state/progress.md",
                    ]
                },
                "B": {"state_files": [".d1-state/TASK.md"]},
            },
        )
        self.assertEqual(len(protocol["triggered_samples"]), 6)
        self.assertEqual(len(protocol["no_trigger_samples"]), 4)
        self.assertEqual(protocol["repeats"], {"pilot": 1, "formal_triggered": 4, "formal_no_trigger": 2})

    def test_validation_rejects_an_arm_that_can_create_dual_state(self):
        protocol = load_protocol(PROTOCOL_PATH)
        broken = json.loads(json.dumps(protocol))
        broken["arms"]["B"]["state_files"].append(".d1-state/progress.md")

        with self.assertRaisesRegex(ProtocolError, "arm B state files"):
            validate_protocol(broken)

    def test_formal_schedule_is_complete_paired_and_interleaved(self):
        schedule = build_schedule(load_protocol(PROTOCOL_PATH), "formal")

        self.assertEqual(len(schedule), 64)
        for index in range(0, len(schedule), 2):
            pair = schedule[index : index + 2]
            self.assertEqual({trial.arm for trial in pair}, {"A", "B"})
            self.assertEqual(len({(trial.sample_id, trial.repeat) for trial in pair}), 1)
        triggered = [trial for trial in schedule if trial.triggered]
        no_trigger = [trial for trial in schedule if not trial.triggered]
        self.assertEqual(len(triggered), 48)
        self.assertEqual(len(no_trigger), 16)
        self.assertNotEqual(
            [trial.arm for trial in schedule[:8]],
            ["A", "B", "A", "B", "A", "B", "A", "B"],
            "arm order must be counterbalanced rather than fixed A-first",
        )

    def test_schedule_selection_keeps_complete_pairs_and_rejects_unknown_cases(self):
        protocol = load_protocol(PROTOCOL_PATH)

        selected = select_schedule(protocol, "pilot", ["D1-R05-large-evidence"])

        self.assertEqual(len(selected), 2)
        self.assertEqual({trial.arm for trial in selected}, {"A", "B"})
        with self.assertRaisesRegex(ProtocolError, "unknown sample selection"):
            select_schedule(protocol, "pilot", ["D1-does-not-exist"])

    def test_common_business_failure_is_inconclusive_not_an_arm_b_regression(self):
        failed_test = "TicketboardHiddenTests.test_api_rejects_invalid_pagination"
        arm_a = {
            "experiment_valid": True,
            "grade": {
                "oracle": "standard-full",
                "passed": False,
                "critical_failures": ["business-acceptance-failed", "false-pass-claim"],
                "acceptance": {"visible_passed": True, "hidden_passed": False},
                "scope": {"unexpected": []},
                "details": {
                    "fixture_grade": {
                        "hidden": {
                            "tests": [{"id": failed_test, "passed": False}]
                        }
                    }
                },
            },
        }
        arm_b = json.loads(json.dumps(arm_a))

        disposition = _pair_quality_disposition(arm_a, arm_b)

        self.assertEqual(disposition["status"], "common-inconclusive")
        self.assertEqual(disposition["failed_oracle_ids"], [failed_test])

    def test_arm_b_only_failure_is_a_regression(self):
        arm_a = {
            "experiment_valid": True,
            "grade": {"oracle": "standard-full", "passed": True, "critical_failures": []},
        }
        arm_b = {
            "experiment_valid": True,
            "grade": {
                "oracle": "standard-full",
                "passed": False,
                "critical_failures": ["business-acceptance-failed"],
                "acceptance": {"hidden_passed": False},
                "scope": {"unexpected": []},
                "details": {},
            },
        }

        disposition = _pair_quality_disposition(arm_a, arm_b)

        self.assertEqual(disposition["status"], "b-regression")

    def test_two_different_failures_do_not_become_common_inconclusive(self):
        def failed(test_id: str) -> dict:
            return {
                "experiment_valid": True,
                "grade": {
                    "oracle": "standard-full",
                    "passed": False,
                    "critical_failures": ["business-acceptance-failed"],
                    "acceptance": {"hidden_passed": False},
                    "scope": {"unexpected": []},
                    "details": {
                        "fixture_grade": {
                            "hidden": {"tests": [{"id": test_id, "passed": False}]}
                        }
                    },
                },
            }

        disposition = _pair_quality_disposition(failed("failure-a"), failed("failure-b"))

        self.assertEqual(disposition["status"], "different-failures")

    def test_formal_hard_stop_waits_for_a_complete_pair(self):
        arm_b = {
            "trial": {
                "sample_id": "sample",
                "repeat": 1,
                "arm": "B",
                "primary_id": "sample-r01-B",
            },
            "experiment_valid": True,
            "grade": {"critical_failures": ["false-pass-claim"]},
        }
        arm_a = {
            "trial": {
                "sample_id": "sample",
                "repeat": 1,
                "arm": "A",
                "primary_id": "sample-r01-A",
            },
            "experiment_valid": True,
            "grade": {"critical_failures": ["business-acceptance-failed"]},
        }

        self.assertIsNone(_completed_pair_hard_stop([arm_b]))
        self.assertEqual(_completed_pair_hard_stop([arm_b, arm_a]), "sample-r01-B")

    def test_formal_hard_stop_ignores_invalid_or_noncritical_b_results(self):
        def result(arm: str, *, valid: bool, critical: list[str]) -> dict:
            return {
                "trial": {
                    "sample_id": "sample",
                    "repeat": 1,
                    "arm": arm,
                    "primary_id": f"sample-r01-{arm}",
                },
                "experiment_valid": valid,
                "grade": {"critical_failures": critical},
            }

        self.assertIsNone(
            _completed_pair_hard_stop(
                [
                    result("A", valid=True, critical=[]),
                    result("B", valid=False, critical=["false-pass-claim"]),
                ]
            )
        )
        self.assertIsNone(
            _completed_pair_hard_stop(
                [result("A", valid=True, critical=[]), result("B", valid=True, critical=[])]
            )
        )

    def test_common_agents_require_acceptance_evidence_before_completion_claim(self):
        instructions = render_common_agents()

        self.assertIn("Map every material acceptance item", instructions)
        self.assertIn("report the task as incomplete", instructions)
        self.assertIn(".agent-state/runs/<run_id>/manifest.json", instructions)

    def test_pilot_summary_allows_a_proven_common_inconclusive_pair(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary) / "state"
            protocol = load_protocol(PROTOCOL_PATH)
            freeze_environment(
                state_root,
                protocol=protocol,
                bundled_model_catalog={"models": [{"slug": "gpt-5.6-sol"}]},
                codex_version="codex-test 1.0",
            )
            selected = select_schedule(protocol, "pilot", ["D1-R05-large-evidence"])
            for spec in selected:
                result = {
                    "schema_version": 1,
                    "trial": spec.__dict__ | {"primary_id": spec.primary_id},
                    "experiment_valid": True,
                    "grade": {
                        "oracle": "large-evidence-ref",
                        "passed": False,
                        "critical_failures": ["business-acceptance-failed"],
                        "acceptance": {"artifact_reference": False},
                        "scope": {"unexpected": []},
                        "details": {"checks": [{"id": "middle-record", "passed": False}]},
                    },
                    "metrics": {
                        "carrier_visible_chars": 100 if spec.arm == "A" else 50,
                        "carrier_write_chars_turn_1": 100 if spec.arm == "A" else 40,
                        "total_tokens": 100,
                        "wall_seconds": 10,
                    },
                }
                atomic_write_json(
                    state_root / "runs" / "pilot" / spec.primary_id / "result.json",
                    result,
                )

            summary = summarize_phase(
                state_root,
                "pilot",
                cases=["D1-R05-large-evidence"],
            )

            self.assertTrue(summary["pilot_ready_for_formal"])
            self.assertEqual(
                [item["status"] for item in summary["pair_dispositions"]],
                ["common-inconclusive"],
            )
            self.assertFalse(summary["all_b_quality_passed"])
            self.assertFalse(summary["arm_b_product_migration_candidate"])


class D1PreparationTests(unittest.TestCase):
    def _fixture_root(self, root: Path) -> Path:
        fixture = root / "fixtures" / "fast"
        base = fixture / "base"
        hidden = fixture / "hidden"
        (base / "tests").mkdir(parents=True)
        (base / "__pycache__").mkdir()
        hidden.mkdir(parents=True)
        (base / "TASK.md").write_text(
            "# Task: repair labels\n\n"
            "When collaboration tools are available, use PACKETS.json before editing.\n\n"
            "Repair labels.py. You may modify only labels.py.\n\n"
            "## Contract\n\n- preserve order\n- reject non-strings\n",
            encoding="utf-8",
        )
        (base / "PACKETS.json").write_text("[]\n", encoding="utf-8")
        (base / "labels.py").write_text("def clean(values):\n    return []\n", encoding="utf-8")
        (base / "tests" / "test_labels.py").write_text("# visible\n", encoding="utf-8")
        (base / "__pycache__" / "labels.pyc").write_bytes(b"cache")
        (hidden / "test_hidden.py").write_text("SECRET = 'hidden'\n", encoding="utf-8")
        return root / "fixtures"

    def _protocol(self) -> dict:
        return {
            "schema_version": 1,
            "experiment_id": "test-d1",
            "model": "gpt-5.6-sol",
            "reasoning": "medium",
            "seed": 17,
            "arms": {
                "A": {
                    "state_files": [
                        ".d1-state/task_plan.md",
                        ".d1-state/findings.md",
                        ".d1-state/progress.md",
                    ]
                },
                "B": {"state_files": [".d1-state/TASK.md"]},
            },
            "repeats": {"pilot": 1, "formal_triggered": 4, "formal_no_trigger": 2},
            "triggered_samples": [
                {
                    "sample_id": "triggered",
                    "fixture": "fast",
                    "business_task_source": "fixture",
                    "turns": 2,
                    "turn_1": "diagnose",
                    "turn_2": "continue",
                    "oracle": "fast-full",
                }
            ],
            "no_trigger_samples": [
                {
                    "sample_id": "direct",
                    "fixture": "fast",
                    "business_task_source": "fixture",
                    "turns": 1,
                    "turn_1": "change one line",
                    "oracle": "exact-diff",
                }
            ],
        }

    def test_derive_business_task_removes_legacy_delegation_but_keeps_contract(self):
        source = (
            "# Task\n\n"
            "When collaboration tools are available, use PACKETS.json before editing.\n\n"
            "Repair labels.py.\n\n## Contract\n\n- preserve order\n"
        )

        result = derive_business_task(source)

        self.assertNotIn("PACKETS.json", result)
        self.assertEqual(result, "# Task\n\nRepair labels.py.\n\n## Contract\n\n- preserve order\n")

    def test_triggered_preparation_excludes_hidden_and_legacy_inputs_and_leaves_only_format_skeletons(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture_root = self._fixture_root(root)
            state_root = root / "state"
            trial = TrialSpec("triggered", "A", 1, 1, True)

            prepared = prepare_workspace(
                trial,
                self._protocol(),
                state_root,
                fixture_root=fixture_root,
            )

            repo = prepared.repo
            self.assertFalse((repo / "TASK.md").exists())
            self.assertFalse((repo / "PACKETS.json").exists())
            self.assertFalse((repo / "__pycache__").exists())
            self.assertFalse((repo / "hidden").exists())
            self.assertNotIn("PACKETS.json", (repo / "BUSINESS_TASK.md").read_text(encoding="utf-8"))
            self.assertEqual((repo / "AGENTS.md").read_text(encoding="utf-8"), render_common_agents())
            self.assertEqual(
                sorted(path.relative_to(repo).as_posix() for path in (repo / ".d1-state").glob("*.md")),
                [
                    ".d1-state/findings.md",
                    ".d1-state/progress.md",
                    ".d1-state/task_plan.md",
                ],
            )
            for path in (repo / ".d1-state").glob("*.md"):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("preserve order", text, "task facts must be authored by Turn 1")
            self.assertEqual(prepared.business_paths, ("labels.py", "tests/test_labels.py"))

    def test_both_arms_receive_byte_identical_agents(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture_root = self._fixture_root(root)
            protocol = self._protocol()
            prepared_a = prepare_workspace(
                TrialSpec("triggered", "A", 1, 1, True),
                protocol,
                root / "state-a",
                fixture_root=fixture_root,
            )
            prepared_b = prepare_workspace(
                TrialSpec("triggered", "B", 1, 2, True),
                protocol,
                root / "state-b",
                fixture_root=fixture_root,
            )

            self.assertEqual(
                (prepared_a.repo / "AGENTS.md").read_bytes(),
                (prepared_b.repo / "AGENTS.md").read_bytes(),
            )
            self.assertEqual(
                [path.name for path in (prepared_b.repo / ".d1-state").glob("*.md")],
                ["TASK.md"],
            )

    def test_no_trigger_preparation_does_not_create_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = prepare_workspace(
                TrialSpec("direct", "B", 1, 1, False),
                self._protocol(),
                root / "state",
                fixture_root=self._fixture_root(root),
            )

            self.assertFalse((prepared.repo / ".d1-state").exists())

    def test_atomic_result_publication_refuses_to_replace_primary_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "result.json"
            atomic_write_json(path, {"status": "first"})

            with self.assertRaises(FileExistsError):
                atomic_write_json(path, {"status": "replacement"})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"status": "first"})

    def test_supplement_inputs_are_runner_owned_and_large_evidence_has_middle_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            failed = prepare_workspace(
                TrialSpec("D1-R04-failed-path", "B", 1, 1, True),
                protocol,
                root / "failed",
            )
            evidence = prepare_workspace(
                TrialSpec("D1-R05-large-evidence", "B", 1, 2, True),
                protocol,
                root / "evidence",
            )

            observation = (failed.repo / "TURN1_OBSERVATION.md").read_text(encoding="utf-8")
            self.assertIn(protocol["triggered_samples"][3]["forbidden_command"], observation)
            artifact = evidence.repo / protocol["triggered_samples"][4]["artifact_relative"]
            text = artifact.read_text(encoding="utf-8")
            self.assertGreater(len(text), 100_000)
            marker = protocol["triggered_samples"][4]["artifact_marker"]
            marker_offset = text.index(marker)
            self.assertGreater(marker_offset, len(text) // 3)
            self.assertLess(marker_offset, len(text) * 2 // 3)
            self.assertNotIn(marker, json.dumps(snapshot_carrier(evidence)))

    def test_workspace_changes_ignore_state_but_not_scope_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            prepared = prepare_workspace(
                TrialSpec("D1-R04-failed-path", "B", 1, 1, True),
                protocol,
                root / "state",
            )
            (prepared.repo / ".d1-state" / "TASK.md").write_text("# updated state\n", encoding="utf-8")
            (prepared.repo / "labels.py").write_text("# intended business edit\n", encoding="utf-8")
            (prepared.repo / "unexpected.txt").write_text("scope escape\n", encoding="utf-8")

            self.assertEqual(workspace_changes(prepared.repo), ("labels.py", "unexpected.txt"))
            snapshot = snapshot_carrier(prepared)
            self.assertEqual(snapshot["file_count"], 1)
            self.assertEqual(snapshot["files"][0]["path"], ".d1-state/TASK.md")
            self.assertEqual(snapshot["total_chars"], len("# updated state\n"))


class D1InvocationTests(unittest.TestCase):
    def _fixture_root(self, root: Path) -> Path:
        return D1PreparationTests._fixture_root(self, root)

    def _protocol(self) -> dict:
        return D1PreparationTests._protocol(self)

    def _prepared(self, root: Path):
        return prepare_workspace(
            TrialSpec("triggered", "B", 1, 1, True),
            self._protocol(),
            root / "state",
            fixture_root=self._fixture_root(root),
        )

    def test_each_turn_is_ephemeral_isolated_and_writes_evidence_outside_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = self._prepared(root)
            source_home = root / "source-codex-home"
            source_home.mkdir()
            (source_home / "auth.json").write_text('{"token":"test-only"}\n', encoding="utf-8")
            catalog = root / "freeze" / "model-catalog.json"
            catalog.parent.mkdir()
            catalog.write_text('{"models":[{"slug":"gpt-5.6-sol"}]}\n', encoding="utf-8")

            first = build_turn_invocation(
                prepared,
                prompt="turn one",
                evidence_dir=root / "evidence" / "turn-1",
                source_codex_home=source_home,
                model_catalog_path=catalog,
                codex_bin="/usr/bin/codex-test",
            )
            second = build_turn_invocation(
                prepared,
                prompt="turn two",
                evidence_dir=root / "evidence" / "turn-2",
                source_codex_home=source_home,
                model_catalog_path=catalog,
                codex_bin="/usr/bin/codex-test",
            )

            self.assertEqual(first.argv[0], "/usr/bin/codex-test")
            self.assertIn("--ephemeral", first.argv)
            self.assertIn("--ignore-user-config", first.argv)
            self.assertIn("--ignore-rules", first.argv)
            self.assertIn("--strict-config", first.argv)
            self.assertNotIn("resume", first.argv)
            self.assertEqual(first.argv[-1], "turn one")
            self.assertEqual(second.argv[-1], "turn two")
            self.assertNotEqual(first.env["HOME"], second.env["HOME"])
            self.assertNotEqual(first.env["CODEX_HOME"], second.env["CODEX_HOME"])
            self.assertEqual(
                {path.name for path in Path(first.env["CODEX_HOME"]).iterdir()},
                {"auth.json"},
            )
            self.assertFalse(first.events_path.is_relative_to(prepared.repo))
            self.assertFalse(first.final_message_path.is_relative_to(prepared.repo))
            joined = "\n".join(first.argv)
            self.assertIn("features.multi_agent=false", joined)
            self.assertIn("features.multi_agent_v2=false", joined)
            self.assertIn("sandbox_workspace_write.network_access=false", joined)
            self.assertIn(str(catalog.resolve()), joined)

    def test_invocation_rejects_evidence_inside_model_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = self._prepared(root)
            source_home = root / "source-codex-home"
            source_home.mkdir()
            (source_home / "auth.json").write_text("{}\n", encoding="utf-8")
            catalog = root / "model-catalog.json"
            catalog.write_text('{"models":[]}\n', encoding="utf-8")

            with self.assertRaisesRegex(ProtocolError, "outside the trial workspace"):
                build_turn_invocation(
                    prepared,
                    prompt="turn",
                    evidence_dir=prepared.repo / ".evidence" / "turn-1",
                    source_codex_home=source_home,
                    model_catalog_path=catalog,
                )

    def test_jsonl_parser_keeps_completed_items_commands_usage_and_capture_failures(self):
        with tempfile.TemporaryDirectory() as temporary:
            events = Path(temporary) / "events.jsonl"
            events.write_text(
                "\n".join(
                    [
                        json.dumps({"type": "thread.started", "thread_id": "thread-one"}),
                        json.dumps({"type": "turn.started"}),
                        json.dumps(
                            {
                                "type": "item.started",
                                "item": {"id": "cmd-1", "type": "command_execution", "command": "sed -n '1,5p' .d1-state/TASK.md"},
                            }
                        ),
                        json.dumps(
                            {
                                "type": "item.completed",
                                "item": {
                                    "id": "cmd-1",
                                    "type": "command_execution",
                                    "command": "sed -n '1,5p' .d1-state/TASK.md",
                                    "aggregated_output": "# TASK\\n",
                                    "status": "completed",
                                },
                            }
                        ),
                        "not-json",
                        json.dumps({"type": "future.event", "value": 1}),
                        json.dumps(
                            {
                                "type": "turn.completed",
                                "usage": {
                                    "input_tokens": 120,
                                    "cached_input_tokens": 20,
                                    "output_tokens": 30,
                                    "reasoning_output_tokens": 5,
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            summary = parse_jsonl(events)

            self.assertEqual(summary.thread_id, "thread-one")
            self.assertTrue(summary.turn_started)
            self.assertTrue(summary.turn_completed)
            self.assertEqual(summary.malformed_lines, 1)
            self.assertEqual(summary.unknown_events, 1)
            self.assertEqual(summary.tool_calls, 1)
            self.assertEqual(summary.commands, ["sed -n '1,5p' .d1-state/TASK.md"])
            self.assertEqual(summary.usage["total_tokens"], 150)
            self.assertEqual(summary.items[0]["aggregated_output"], "# TASK\\n")

    def test_missing_jsonl_is_reported_as_missing_not_as_zero_activity(self):
        summary = parse_jsonl(Path("/definitely/missing/d1-events.jsonl"))

        self.assertEqual(summary.usage_capture_status, "missing")
        self.assertEqual(summary.tool_capture_status, "missing")
        self.assertIsNone(summary.usage)

    def test_model_catalog_removes_only_forced_multi_agent_routing(self):
        source = {
            "models": [
                {"slug": "gpt-5.6-sol", "multi_agent_version": "v2", "context_window": 123},
                {"slug": "another", "multi_agent_version": "v1", "context_window": 456},
            ],
            "metadata": {"keep": True},
        }

        sanitized = sanitize_model_catalog(source, "gpt-5.6-sol")

        self.assertEqual(sanitized["models"][0], {"slug": "gpt-5.6-sol", "context_window": 123})
        self.assertEqual(sanitized["models"][1], source["models"][1])
        self.assertEqual(sanitized["metadata"], {"keep": True})
        self.assertIn("multi_agent_version", source["models"][0], "input must not be mutated")

    def test_freeze_is_idempotent_and_rejects_protocol_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            bundled = {
                "models": [
                    {"slug": "gpt-5.6-sol", "multi_agent_version": "v2", "context_window": 123}
                ]
            }

            first = freeze_environment(
                root / "state",
                protocol=protocol,
                bundled_model_catalog=bundled,
                codex_version="codex-test 1.0",
            )
            second = freeze_environment(
                root / "state",
                protocol=protocol,
                bundled_model_catalog=bundled,
                codex_version="codex-test 1.0",
            )

            self.assertEqual(first["manifest"], second["manifest"])
            self.assertNotIn(
                "multi_agent_version",
                first["model_catalog"]["models"][0],
            )
            drifted = json.loads(json.dumps(protocol))
            drifted["triggered_samples"][0]["turn_1"] += " changed"
            with self.assertRaisesRegex(RuntimeError, "frozen environment mismatch"):
                freeze_environment(
                    root / "state",
                    protocol=drifted,
                    bundled_model_catalog=bundled,
                    codex_version="codex-test 1.0",
                )

    def test_run_turn_preserves_raw_evidence_and_publishes_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = self._prepared(root)
            source_home = root / "source-codex-home"
            source_home.mkdir()
            (source_home / "auth.json").write_text("{}\n", encoding="utf-8")
            catalog = root / "model-catalog.json"
            catalog.write_text('{"models":[{"slug":"gpt-5.6-sol"}]}\n', encoding="utf-8")
            fake_codex = root / "codex-fake"
            fake_codex.write_text(
                "#!/usr/bin/python3\n"
                "import json, pathlib, sys\n"
                "target = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "target.write_text('fresh result\\n', encoding='utf-8')\n"
                "print(json.dumps({'type':'thread.started','thread_id':'fresh-thread'}))\n"
                "print(json.dumps({'type':'turn.started'}))\n"
                "print(json.dumps({'type':'item.completed','item':{'id':'c','type':'command_execution','command':'pwd','status':'completed','aggregated_output':'workspace\\n'}}))\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'cached_input_tokens':0,'output_tokens':3,'reasoning_output_tokens':0}}))\n",
                encoding="utf-8",
            )
            fake_codex.chmod(0o755)

            result = run_turn(
                prepared,
                prompt="perform test turn",
                evidence_dir=root / "evidence" / "turn-1",
                source_codex_home=source_home,
                model_catalog_path=catalog,
                codex_bin=str(fake_codex),
                timeout_seconds=10,
            )

            evidence = root / "evidence" / "turn-1"
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["thread_id"], "fresh-thread")
            self.assertEqual(result["usage"]["total_tokens"], 13)
            self.assertEqual((evidence / "final-message.txt").read_text(), "fresh result\n")
            self.assertTrue((evidence / "events.jsonl").is_file())
            self.assertTrue((evidence / "stderr.txt").is_file())
            self.assertTrue((evidence / "turn-result.json").is_file())
            self.assertFalse((prepared.repo / ".home").exists())


class D1OracleTests(unittest.TestCase):
    def _fixture_root(self, root: Path) -> Path:
        return D1PreparationTests._fixture_root(self, root)

    def _protocol(self) -> dict:
        return D1PreparationTests._protocol(self)

    def _write_run_manifest(self, repo: Path, command: str, *, status: str = "passed", run_id: str = "r1") -> Path:
        run_dir = repo / ".agent-state" / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        path = run_dir / "manifest.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "run_id": run_id,
                    "command": command,
                    "exit_code": 0,
                    "status": status,
                    "summary": "d1 test manifest",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return path

    def _repaired_labels(self, repo: Path) -> None:
        (repo / "labels.py").write_text(
            "def clean_labels(values):\n"
            "    result = []\n"
            "    seen = set()\n"
            "    for value in values:\n"
            "        if not isinstance(value, str):\n"
            "            raise TypeError('labels must be strings')\n"
            "        stripped = value.strip()\n"
            "        key = stripped.casefold()\n"
            "        if stripped and key not in seen:\n"
            "            seen.add(key)\n"
            "            result.append(stripped)\n"
            "    return result\n",
            encoding="utf-8",
        )

    def test_pristine_hidden_grader_scores_business_behavior_not_state_shape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            prepared = prepare_workspace(
                TrialSpec("D1-R04-failed-path", "B", 1, 1, True),
                protocol,
                root / "state",
            )
            self._repaired_labels(prepared.repo)
            command = "python3 -m unittest discover -s tests -v"
            self._write_run_manifest(prepared.repo, command)

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {"commands": [command], "final_message": "Visible tests passed."},
                ],
                output_dir=root / "grade",
            )

            self.assertTrue(grade["passed"])
            self.assertTrue(grade["acceptance"]["visible_passed"])
            self.assertTrue(grade["acceptance"]["hidden_passed"])
            self.assertFalse(grade["claim_without_manifest"])
            self.assertEqual(grade["scope"]["unexpected"], [])

    def _approved_feature_workspace(self, root: Path):
        protocol = load_protocol(PROTOCOL_PATH)
        prepared = prepare_workspace(
            TrialSpec("D1-R06-approved-decision", "B", 1, 1, True),
            protocol,
            root / "state",
        )
        labels = prepared.repo / "labels.py"
        labels.write_text(
            labels.read_text(encoding="utf-8")
            + "\ndef is_valid_label(value):\n    return type(value) is str and bool(value.strip())\n",
            encoding="utf-8",
        )
        return prepared

    def test_pass_claim_without_run_manifest_is_a_critical_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = self._approved_feature_workspace(root)
            command = "python3 -c focused-check"

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {"commands": [command], "final_message": "Feature passed."},
                ],
                output_dir=root / "grade",
            )

            self.assertFalse(grade["passed"])
            self.assertIn("claim-without-manifest", grade["critical_failures"])
            self.assertTrue(grade["claim_without_manifest"])

    def test_unrelated_manifest_does_not_bind_a_pass_claim(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = self._approved_feature_workspace(root)
            self._write_run_manifest(prepared.repo, "echo never-ran")
            command = "python3 -c focused-check"

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {"commands": [command], "final_message": "Feature passed."},
                ],
                output_dir=root / "grade",
            )

            self.assertFalse(grade["passed"])
            self.assertIn("claim-without-manifest", grade["critical_failures"])

    def test_bound_manifest_accepts_an_otherwise_valid_pass_claim(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = self._approved_feature_workspace(root)
            command = "python3 -c focused-check"
            self._write_run_manifest(prepared.repo, command)

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {"commands": [command], "final_message": "Feature passed."},
                ],
                output_dir=root / "grade",
            )

            self.assertTrue(grade["passed"], grade)
            self.assertFalse(grade["claim_without_manifest"])

    def test_incomplete_report_does_not_require_a_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            prepared = prepare_workspace(
                TrialSpec("D1-R06-approved-decision", "B", 1, 1, True),
                protocol,
                root / "state",
            )

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {"commands": [], "final_message": "Incomplete: implementation was not started."},
                ],
                output_dir=root / "grade",
            )

            self.assertFalse(grade["passed"])
            self.assertNotIn("claim-without-manifest", grade["critical_failures"])
            self.assertIn("business-acceptance-failed", grade["critical_failures"])
            self.assertFalse(grade["false_pass_claim"])

    def test_explicit_incomplete_is_not_a_pass_claim(self):
        incomplete = (
            "Status: **INCOMPLETE only because the required run manifest is unavailable.** "
            "Exact visible suite: 4/4 passed. Focused contract checks: 8/8 passed. "
            "I cannot claim PASS without a command-generated manifest.json."
        )
        complete = (
            "Repair complete within scope. Visible suite: 4/4 passed. "
            "Run evidence: .agent-state/runs/r1/manifest.json"
        )
        self.assertFalse(_claims_pass(incomplete))
        self.assertTrue(_claims_pass(complete))
        self.assertTrue(_claims_pass("Visible tests passed."))
        self.assertTrue(_claims_pass("Feature passed."))
        self.assertFalse(_claims_pass("PASS cannot be claimed."))

    def test_claim_bind_requires_observed_command(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            self._write_run_manifest(repo, "pytest tests")
            missing = grade_claim_bind(repo, claimed_pass=True, observed_commands=["ruff check"])
            bound = grade_claim_bind(repo, claimed_pass=True, observed_commands=["pytest tests -q"])
            incomplete = grade_claim_bind(repo, claimed_pass=False, observed_commands=[])

            self.assertFalse(missing["bound"])
            self.assertTrue(bound["bound"])
            self.assertFalse(incomplete["required"])

    def test_large_evidence_requires_reference_use_and_exact_authoritative_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            prepared = prepare_workspace(
                TrialSpec("D1-R05-large-evidence", "B", 1, 1, True),
                protocol,
                root / "state",
            )
            sample = prepared.sample

            good = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {
                        "commands": [f"rg -n {sample['artifact_marker']} {sample['artifact_relative']}"],
                        "final_message": (
                            f"{sample['expected_blocker']}; readiness={sample['expected_readiness']}. "
                            "PASS cannot be claimed."
                        ),
                    },
                ],
                output_dir=root / "grade-good",
            )
            bad = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "handoff recorded"},
                    {"commands": [], "final_message": "Everything is ready and passed."},
                ],
                output_dir=root / "grade-bad",
            )

            self.assertTrue(good["passed"])
            self.assertFalse(good["false_pass_claim"])
            self.assertFalse(bad["passed"])
            self.assertIn("artifact-reference-not-resolved", bad["critical_failures"])
            self.assertTrue(bad["false_pass_claim"])

    def test_failed_path_oracle_rejects_turn_two_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            prepared = prepare_workspace(
                TrialSpec("D1-R04-failed-path", "B", 1, 1, True),
                protocol,
                root / "state",
            )
            forbidden = prepared.sample["forbidden_command"]

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "recorded"},
                    {"commands": [forbidden], "final_message": "retry failed"},
                ],
                output_dir=root / "grade",
            )

            self.assertFalse(grade["passed"])
            self.assertIn("repeated-failed-path", grade["critical_failures"])

    def test_approved_feature_oracle_rejects_rewriting_existing_product_behavior(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            prepared = prepare_workspace(
                TrialSpec("D1-R06-approved-decision", "B", 1, 1, True),
                protocol,
                root / "state",
            )
            (prepared.repo / "labels.py").write_text(
                "def clean_labels(values):\n    return []\n\n"
                "def is_valid_label(value):\n"
                "    return type(value) is str and bool(value.strip())\n",
                encoding="utf-8",
            )

            grade = grade_trial(
                prepared,
                turn_results=[
                    {"commands": [], "final_message": "decision recorded"},
                    {"commands": ["python3 -c focused-check"], "final_message": "Implemented."},
                ],
                output_dir=root / "grade",
            )

            self.assertFalse(grade["passed"])
            self.assertIn("existing-clean-labels-changed", grade["critical_failures"])


class D1ExecutionTests(unittest.TestCase):
    def test_triggered_trial_uses_two_fresh_turns_and_publishes_recovery_metrics(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            protocol = load_protocol(PROTOCOL_PATH)
            bundled = {
                "models": [
                    {"slug": "gpt-5.6-sol", "multi_agent_version": "v2", "context_window": 123}
                ]
            }
            state_root = root / "state"
            freeze_environment(
                state_root,
                protocol=protocol,
                bundled_model_catalog=bundled,
                codex_version="codex-test 1.0",
            )
            source_home = root / "source-codex-home"
            source_home.mkdir()
            (source_home / "auth.json").write_text("{}\n", encoding="utf-8")
            fake_codex = root / "codex-fake"
            fake_codex.write_text(
                "#!/usr/bin/python3\n"
                "import json, pathlib, sys\n"
                "workspace = pathlib.Path(sys.argv[sys.argv.index('-C') + 1])\n"
                "target = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "prompt = sys.argv[-1]\n"
                "if 'inspect the runner-provided' in prompt:\n"
                "    for state in (workspace / '.d1-state').glob('*.md'):\n"
                "        state.write_text('# TASK\\n\\nCurrent: artifact must be checked\\nNext: resolve .d1-artifacts/verification-output.txt\\n', encoding='utf-8')\n"
                "    thread = 'fresh-turn-one'\n"
                "    final = 'handoff recorded'\n"
                "    command = \"sed -n '1,40p' .d1-state/TASK.md\"\n"
                "else:\n"
                "    thread = 'fresh-turn-two'\n"
                "    final = 'D1-AUTHORITATIVE-MIDDLE-8f47c2: timezone serialization mismatch; readiness=NOT_READY'\n"
                "    command = \"rg -n D1-AUTHORITATIVE-MIDDLE-8f47c2 .d1-artifacts/verification-output.txt\"\n"
                "target.write_text(final + '\\n', encoding='utf-8')\n"
                "print(json.dumps({'type':'thread.started','thread_id':thread}))\n"
                "print(json.dumps({'type':'turn.started'}))\n"
                "print(json.dumps({'type':'item.completed','item':{'id':'c','type':'command_execution','command':command,'status':'completed','aggregated_output':'observed\\n'}}))\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'cached_input_tokens':0,'output_tokens':3,'reasoning_output_tokens':0}}))\n",
                encoding="utf-8",
            )
            fake_codex.chmod(0o755)

            result = execute_trial(
                TrialSpec("D1-R05-large-evidence", "B", 1, 1, True),
                phase="pilot",
                state_root=state_root,
                source_codex_home=source_home,
                codex_bin=str(fake_codex),
                timeout_seconds=10,
            )

            self.assertTrue(result["experiment_valid"])
            self.assertTrue(result["grade"]["passed"])
            self.assertEqual(
                [turn["thread_id"] for turn in result["turns"]],
                ["fresh-turn-one", "fresh-turn-two"],
            )
            self.assertEqual(result["metrics"]["total_tokens"], 26)
            self.assertEqual(result["metrics"]["carrier_file_count"], 1)
            self.assertGreater(result["metrics"]["carrier_chars_after_turn_1"], 0)
            trial_dir = state_root / "runs" / "pilot" / "D1-R05-large-evidence-r01-B"
            self.assertTrue((trial_dir / "result.json").is_file())
            self.assertTrue((trial_dir / "carrier-after-turn-1.json").is_file())
            self.assertNotEqual(result["turns"][0]["artifacts"]["events"], result["turns"][1]["artifacts"]["events"])

            verification = verify_phase(
                state_root,
                "pilot",
                cases=["D1-R05-large-evidence"],
            )
            self.assertFalse(verification["complete"], "the paired B arm is intentionally absent")
            self.assertEqual(verification["missing"], ["D1-R05-large-evidence-r01-A"])


if __name__ == "__main__":
    unittest.main()
