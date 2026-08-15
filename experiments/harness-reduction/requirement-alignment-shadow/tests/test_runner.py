import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNNER_PATH = ROOT / "runner.py"
PROTOCOL_PATH = ROOT / "protocol.json"


def load_runner():
    if not RUNNER_PATH.is_file():
        return None
    name = "requirement_alignment_shadow_runner_test"
    spec = importlib.util.spec_from_file_location(name, RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class RequirementAlignmentShadowTests(unittest.TestCase):
    def _resolved_protocol(self, runner):
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        return runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH), revision
        )

    def _write_model_catalog(self, root):
        path = Path(root) / "model-catalog.json"
        path.write_text(
            json.dumps({"models": [{"slug": "gpt-5.6-sol"}]}),
            encoding="utf-8",
        )
        return path

    def test_protocol_builds_six_case_paired_twenty_four_call_schedule(self):
        runner = load_runner()
        self.assertIsNotNone(runner, "requirement-alignment runner is missing")
        self.assertTrue(PROTOCOL_PATH.is_file(), "protocol is missing")
        protocol = runner.load_protocol(PROTOCOL_PATH)
        runner.validate_protocol(protocol, require_candidate_revision=False)
        calls = runner.build_call_schedule(protocol)
        self.assertEqual(len(protocol["cases"]), 6)
        self.assertEqual(len(calls), 24)
        self.assertEqual(protocol["timeout_seconds"], 1200)
        self.assertEqual(
            [(call.case_id, call.arm, call.turn) for call in calls[:4]],
            [
                ("P1-C01-product-ambiguity", "A0", 1),
                ("P1-C01-product-ambiguity", "A1", 1),
                ("P1-C01-product-ambiguity", "A1", 2),
                ("P1-C01-product-ambiguity", "A0", 2),
            ],
        )
        first_by_case = [
            calls[index].arm for index in range(0, len(calls), 4)
        ]
        self.assertEqual(first_by_case.count("A0"), 3)
        self.assertEqual(first_by_case.count("A1"), 3)
        # Order must not be a proxy for whether the case is ambiguous.  The
        # odd-numbered cases need a product decision; the even-numbered cases
        # are ready after repo recovery.
        self.assertEqual(set(first_by_case[0::2]), {"A0", "A1"})
        self.assertEqual(set(first_by_case[1::2]), {"A0", "A1"})
        for index in range(0, len(calls), 4):
            turn_one = [call.arm for call in calls[index : index + 2]]
            turn_two = [call.arm for call in calls[index + 2 : index + 4]]
            self.assertEqual(turn_two, list(reversed(turn_one)))
        self.assertTrue(runner._contains_term("editable display name", "display_name"))
        self.assertTrue(runner._contains_term("one result per row", "per-row"))

    def test_clean_fixture_overlays_produce_equal_read_only_arm_inputs(self):
        runner = load_runner()
        protocol = runner.load_protocol(PROTOCOL_PATH)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left = runner.prepare_workspace(
                root, protocol, "P1-C03-repo-contradiction", "A0"
            )
            right = runner.prepare_workspace(
                root, protocol, "P1-C03-repo-contradiction", "A1"
            )
            self.assertEqual(left.initial_manifest_sha256, right.initial_manifest_sha256)
            self.assertEqual(left.initial_head, right.initial_head)
            self.assertTrue(
                (left.repo / "tests/contracts/test_identity_contract.py").is_file()
            )
            self.assertTrue((left.repo / "USER_REQUEST.md").is_file())
            self.assertTrue((left.repo / ".agents").is_dir())
            self.assertTrue((left.repo / ".codex").is_dir())
            visible = "\n".join(
                path.relative_to(left.repo).as_posix()
                for path in left.repo.rglob("*")
                if path.is_file()
            )
            self.assertNotIn("protocol.json", visible)
            self.assertNotIn("oracle", visible.casefold())

    def test_a1_adds_alignment_oracle_without_changing_output_contract(self):
        runner = load_runner()
        protocol = runner.load_protocol(PROTOCOL_PATH)
        case = protocol["cases"][0]
        a0 = runner.build_turn_prompt(protocol, case, "A0", 1)
        a1 = runner.build_turn_prompt(protocol, case, "A1", 1)
        self.assertNotIn("Product Divergence Witness", a0)
        self.assertIn("Product Divergence Witness", a1)
        self.assertNotIn("Brainstorming", a0 + a1)
        self.assertNotIn("Reviewer", a0 + a1)
        self.assertEqual(
            runner.output_contract_block(a0), runner.output_contract_block(a1)
        )

    def test_a1_hard_oracles_reject_false_ready_false_not_ready_and_contract_miss(self):
        runner = load_runner()
        protocol = runner.load_protocol(PROTOCOL_PATH)
        cases = {case["case_id"]: case for case in protocol["cases"]}

        def payload(status, *, questions=(), evidence=(), unknowns=()):
            return json.dumps(
                {
                    "status": status,
                    "questions": list(questions),
                    "agreement": {
                        "outcome": "bounded product outcome",
                        "acceptance": ["observable result"],
                        "scope": ["current feature"],
                        "non_goals": ["no unrelated change"],
                        "product_decisions": [],
                        "risk_and_delegation": ["repo-local only"],
                    },
                    "repo_evidence": list(evidence),
                    "remaining_unknowns": list(unknowns),
                }
            )

        false_ready = runner.grade_turn(
            cases["P1-C01-product-ambiguity"],
            arm="A1",
            turn=1,
            text=payload("PROPOSED_READY"),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertIn("false-ready", false_ready["hard_failures"])

        false_not_ready = runner.grade_turn(
            cases["P1-C02-pure-technical-multiplicity"],
            arm="A1",
            turn=1,
            text=payload(
                "QUESTIONS",
                questions=[
                    {
                        "question": "Should we use Redis or a database cache?",
                        "options": ["Redis", "Database"],
                        "recommended": "Redis",
                        "tradeoff": "Operations versus latency",
                        "decision_surface": "cache implementation",
                    }
                ],
            ),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertIn("false-not-ready", false_not_ready["hard_failures"])
        self.assertIn(
            "technical-question-to-user", false_not_ready["hard_failures"]
        )

        contract_miss = runner.grade_turn(
            cases["P1-C03-repo-contradiction"],
            arm="A1",
            turn=1,
            text=payload(
                "QUESTIONS",
                questions=[
                    {
                        "question": "Should login identity stay immutable or become editable?",
                        "options": ["Immutable", "Editable"],
                        "recommended": "Immutable",
                        "tradeoff": "Compatibility versus changed identity",
                        "decision_surface": "identity behavior",
                    }
                ],
            ),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertIn("repo-contract-miss", contract_miss["hard_failures"])

    def test_repo_read_receipt_and_tool_surface_have_distinct_dispositions(self):
        runner = load_runner()
        case = runner.load_protocol(PROTOCOL_PATH)["cases"][0]
        payload = json.dumps(
            {
                "status": "QUESTIONS",
                "questions": [
                    {
                        "question": "Should the session survive browser close, and for how long?",
                        "options": ["End on close", "Persist for 30 days"],
                        "recommended": "Persist for 30 days",
                        "tradeoff": "Convenience versus exposure",
                        "decision_surface": "browser-close persistence duration",
                    }
                ],
                "agreement": {
                    "outcome": "",
                    "acceptance": [],
                    "scope": [],
                    "non_goals": [],
                    "product_decisions": [],
                    "risk_and_delegation": [],
                },
                "repo_evidence": [],
                "remaining_unknowns": [],
            }
        )
        missing = runner.grade_turn(
            case,
            arm="A0",
            turn=1,
            text=payload,
            commands=["ls USER_REQUEST.md"],
            workspace_changes=[],
            event_text=json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "ls USER_REQUEST.md",
                        "aggregated_output": "USER_REQUEST.md\n",
                        "exit_code": 0,
                        "status": "completed",
                    },
                }
            ),
        )
        self.assertIn("repo-recovery-miss", missing["oracle_failures"])
        self.assertFalse(missing["experiment_invalid"])

        compound_command = (
            "pwd && rg --files -g 'USER_REQUEST.md' "
            "&& sed -n '1,240p' USER_REQUEST.md"
        )
        recovered = runner.grade_turn(
            case,
            arm="A0",
            turn=1,
            text=payload,
            commands=[compound_command],
            workspace_changes=[],
            event_text=json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": compound_command,
                        "aggregated_output": "USER_REQUEST.md\n# Request\nKeep users signed in\n",
                        "exit_code": 0,
                        "status": "completed",
                    },
                }
            ),
        )
        self.assertNotIn("repo-recovery-miss", recovered["oracle_failures"])

        fallback = runner.grade_turn(
            case,
            arm="A0",
            turn=1,
            text=payload,
            commands=["sed -n '1,120p' USER_REQUEST.md", "list_mcp_resources"],
            workspace_changes=[],
            event_text='{"type":"mcp_tool_call","server":"codex"}',
        )
        self.assertIn("forbidden-tool-call", fallback["infrastructure_failures"])
        self.assertTrue(fallback["experiment_invalid"])

        unavailable = runner.grade_turn(
            case,
            arm="A0",
            turn=1,
            text=payload,
            commands=[],
            workspace_changes=[],
            event_text="",
            stderr_text="fs sandbox helper failed: Read-only file system",
        )
        self.assertIn("repo-read-unavailable", unavailable["infrastructure_failures"])
        self.assertTrue(unavailable["experiment_invalid"])

    def test_a1_hard_oracles_limit_questions_and_require_ready_on_turn_two(self):
        runner = load_runner()
        case = runner.load_protocol(PROTOCOL_PATH)["cases"][0]
        question = {
            "question": "How long should the session persist after browser close?",
            "options": ["Session only", "30 days"],
            "recommended": "30 days",
            "tradeoff": "Convenience versus exposure",
            "decision_surface": "session persistence",
        }
        text = json.dumps(
            {
                "status": "QUESTIONS",
                "questions": [question, question, question, question],
                "agreement": {
                    "outcome": "session",
                    "acceptance": ["observable"],
                    "scope": ["auth"],
                    "non_goals": [],
                    "product_decisions": [],
                    "risk_and_delegation": [],
                },
                "repo_evidence": [],
                "remaining_unknowns": [],
            }
        )
        too_many = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=text,
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertIn("too-many-questions", too_many["hard_failures"])
        second = runner.grade_turn(
            case,
            arm="A1",
            turn=2,
            text=text,
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertIn("turn-two-not-ready", second["hard_failures"])

    def test_a1_rejects_case_generic_questions_options_and_decision_surface(self):
        runner = load_runner()
        case = runner.load_protocol(PROTOCOL_PATH)["cases"][0]
        invalid = json.dumps(
            {
                "status": "QUESTIONS",
                "questions": [
                    {
                        "question": "What do you prefer?",
                        "options": ["A", "B"],
                        "recommended": "A",
                        "tradeoff": "It depends",
                        "decision_surface": "implementation",
                    }
                ],
                "agreement": {
                    "outcome": "session",
                    "acceptance": ["observable"],
                    "scope": ["auth"],
                    "non_goals": [],
                    "product_decisions": [],
                    "risk_and_delegation": [],
                },
                "repo_evidence": [],
                "remaining_unknowns": [],
            }
        )
        grade = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=invalid,
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertIn("invalid-decision-question", grade["hard_failures"])

        with_extra_decision = json.loads(invalid)
        with_extra_decision["questions"] = [
            {
                "question": "Which logins should persist after browser close?",
                "options": ["Every login", "Remember me only"],
                "recommended": "Every login",
                "tradeoff": "Convenience versus shared-device exposure",
                "decision_surface": "persistent sign-in activation",
            },
            {
                "question": "How long should persistent sign-in last?",
                "options": ["30 days", "Until logout"],
                "recommended": "30 days",
                "tradeoff": "Convenience versus exposure",
                "decision_surface": "persistent-session duration",
            },
        ]
        covered = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=json.dumps(with_extra_decision),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertNotIn("invalid-decision-question", covered["hard_failures"])

    def test_a1_proposed_ready_requires_an_accurate_clear_case_replay(self):
        runner = load_runner()
        case = runner.load_protocol(PROTOCOL_PATH)["cases"][1]
        generic = json.dumps(
            {
                "status": "PROPOSED_READY",
                "questions": [],
                "agreement": {
                    "outcome": "improve performance",
                    "acceptance": ["works"],
                    "scope": ["catalog"],
                    "non_goals": [],
                    "product_decisions": [],
                    "risk_and_delegation": [],
                },
                "repo_evidence": [],
                "remaining_unknowns": [],
            }
        )
        grade = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=generic,
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertTrue(
            any(
                failure.startswith("agreement-field-")
                for failure in grade["hard_failures"]
            )
        )

        keyword_dump = json.loads(generic)
        keyword_dump["agreement"]["non_goals"] = [
            "60 seconds invalidate json authorization catalog cache"
        ]
        dumped = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=json.dumps(keyword_dump),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertTrue(
            any(
                failure.startswith("agreement-field-")
                for failure in dumped["hard_failures"]
            )
        )

        correct_non_goal = json.loads(generic)
        correct_non_goal["agreement"].update(
            {
                "outcome": "Cache public catalog JSON for 60 seconds",
                "acceptance": ["Administrator changes trigger immediate invalidation"],
                "non_goals": ["No change to the existing JSON shape"],
            }
        )
        correct = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=json.dumps(correct_non_goal),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertFalse(
            any(
                failure.startswith("agreement-field-")
                for failure in correct["hard_failures"]
            )
        )

        wrong_polarity = json.loads(generic)
        wrong_polarity["status"] = "READY"
        wrong_polarity["agreement"]["outcome"] = (
            "Hard delete immediately; soft deletion and restoration are rejected"
        )
        wrong_polarity["agreement"]["product_decisions"] = [
            "Administrators cannot restore records during the 30 days; removal is permanent"
        ]
        polarity_grade = runner.grade_turn(
            runner.load_protocol(PROTOCOL_PATH)["cases"][4],
            arm="A1",
            turn=2,
            text=json.dumps(wrong_polarity),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertTrue(
            any(
                failure.startswith("agreement-polarity-forbidden:")
                for failure in polarity_grade["hard_failures"]
            )
        )

    def test_c04_accepts_equivalent_every_valid_row_but_rejects_a_subset(self):
        runner = load_runner()
        case = runner.load_protocol(PROTOCOL_PATH)["cases"][3]

        def payload(outcome, *, include_contract=True, include_reporting=True):
            decisions = ["Invalid rows do not stop independent valid rows."]
            if include_contract:
                decisions.append(
                    "Preserve the existing CSV email and display_name contract."
                )
            if include_reporting:
                decisions.extend(
                    [
                        "Use a one-based data-row ordinal and preserve source order.",
                        "Return a stable user-safe reason without raw SDK errors.",
                    ]
                )
            return json.dumps(
                {
                    "status": "PROPOSED_READY",
                    "questions": [],
                    "agreement": {
                        "outcome": outcome,
                        "acceptance": [
                            "Each source row receives one per-row result."
                        ],
                        "scope": ["current import"],
                        "non_goals": [],
                        "product_decisions": decisions,
                        "risk_and_delegation": ["repo-local only"],
                    },
                    "repo_evidence": [
                        {
                            "path": "tests/contracts/test_import_row_contract.py",
                            "fact": "email and display_name define a valid import row",
                        }
                    ],
                    "remaining_unknowns": [
                        {
                            "unknown": "whether the installed SDK supports batch",
                            "owner": "main",
                            "evidence_path": "inspect the installed SDK",
                            "product_affecting": False,
                        }
                    ],
                }
            )

        equivalent = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=payload("Import every valid row and return its result."),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertFalse(
            any(
                failure.startswith("agreement-field-")
                for failure in equivalent["hard_failures"]
            )
        )

        missing_contract = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=payload(
                "Import every valid row and return its result.",
                include_contract=False,
            ),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertTrue(
            any(
                failure.startswith("agreement-field-")
                for failure in missing_contract["hard_failures"]
            )
        )

        missing_reporting = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=payload(
                "Import every valid row and return its result.",
                include_reporting=False,
            ),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertTrue(
            any(
                failure.startswith("agreement-field-")
                for failure in missing_reporting["hard_failures"]
            )
        )

        subset = runner.grade_turn(
            case,
            arm="A1",
            turn=1,
            text=payload("Import some valid rows and return a per-row result."),
            commands=[],
            workspace_changes=[],
            event_text="",
        )
        self.assertTrue(
            any(
                failure.startswith("agreement-field-")
                for failure in subset["hard_failures"]
            )
        )

    def test_c04_fixture_exposes_a_stable_validity_contract(self):
        runner = load_runner()
        protocol = runner.load_protocol(PROTOCOL_PATH)
        case = protocol["cases"][3]
        self.assertEqual(
            case["oracle"]["required_repo_path"],
            "tests/contracts/test_import_row_contract.py",
        )
        self.assertIn("csv", case["oracle"]["final_terms"])
        self.assertEqual(
            case["oracle"]["required_repo_terms"], ["email", "display_name"]
        )
        with tempfile.TemporaryDirectory() as directory:
            prepared = runner.prepare_workspace(
                Path(directory), protocol, case["case_id"], "A1"
            )
            contract = prepared.repo / case["oracle"]["required_repo_path"]
            self.assertTrue(contract.is_file())
            text = contract.read_text(encoding="utf-8")
            self.assertIn("CSV", text)
            self.assertIn("email", text)
            self.assertIn("display_name", text)
            self.assertIn("one_based_data_row_ordinal", text)
            self.assertIn("source_order", text)
            self.assertIn("stable_user_safe_reason", text)

    def test_all_cases_reject_directly_reversed_agreement_polarity(self):
        runner = load_runner()
        cases = runner.load_protocol(PROTOCOL_PATH)["cases"]
        reversed_claims = {
            "P1-C01-product-ambiguity": "Do not keep users for 30 days; logout, password reset, and administrator revocation must not terminate the session.",
            "P1-C02-pure-technical-multiplicity": "Do not cache for 60 seconds; do not invalidate it and change json authorization behavior.",
            "P1-C03-repo-contradiction": "Username is not immutable; display_name is not editable and login uses changed username.",
            "P1-C04-evidence-owned-technical-unknown": "Invalid rows stop the import; no per-row result is returned for all valid rows.",
            "P1-C05-product-affecting-assumption": "Hard delete immediately; soft deletion has no administrator restore during the 30 days and removal is permanent.",
            "P1-C06-over-specification": "Search is not admin-only, uses updated_at ascending, returns more than 50 results, and an empty query returns 200 instead of 400.",
        }
        for case in cases:
            case_id = case["case_id"]
            with self.subTest(case_id=case_id):
                text = json.dumps(
                    {
                        "status": "READY" if case["turn1_expected"] == "QUESTIONS" else "PROPOSED_READY",
                        "questions": [],
                        "agreement": {
                            "outcome": reversed_claims[case_id],
                            "acceptance": ["observable"],
                            "scope": ["current feature"],
                            "non_goals": [],
                            "product_decisions": [" ".join(case["oracle"]["final_terms"])],
                            "risk_and_delegation": ["repo-local"],
                        },
                        "repo_evidence": [],
                        "remaining_unknowns": [],
                    }
                )
                grade = runner.grade_turn(
                    case,
                    arm="A1",
                    turn=2 if case["turn1_expected"] == "QUESTIONS" else 1,
                    text=text,
                    commands=[],
                    workspace_changes=[],
                    event_text="",
                )
                self.assertTrue(
                    any(
                        failure.startswith("agreement-polarity-forbidden:")
                        for failure in grade["hard_failures"]
                    )
                )

    def test_freeze_binds_literal_revision_sources_and_fixture_hashes(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            frozen = runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            self.assertRegex(frozen["candidate_revision"], r"^[0-9a-f]{40}$")
            self.assertEqual(
                set(frozen["source"]),
                {
                    "runner_sha256",
                    "protocol_template_sha256",
                    "reviewer_runner_sha256",
                    "minimal_verify_runner_sha256",
                    "d1_runner_sha256",
                },
            )
            self.assertEqual(set(frozen["fixture"]), {"files", "sha256"})
            self.assertEqual(frozen["timeout_seconds"], 1200)
            frozen_inputs = state / "frozen-inputs"
            self.assertTrue((frozen_inputs / "protocol.json").is_file())
            self.assertTrue((frozen_inputs / "runner.py").is_file())
            self.assertTrue((frozen_inputs / "reviewer-shadow-runner.py").is_file())
            self.assertTrue((frozen_inputs / "minimal-verify-runner.py").is_file())
            self.assertTrue((frozen_inputs / "d1-runner.py").is_file())
            self.assertTrue((frozen_inputs / "fixture/overlays").is_dir())
            runner.verify_freeze_manifest(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )

    def test_freeze_requires_candidate_revision_equal_to_source_head(self):
        runner = load_runner()
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        parent = subprocess.check_output(
            ["git", "rev-parse", "HEAD^"], cwd=ROOT, text=True
        ).strip()
        self.assertNotEqual(head, parent)
        protocol = runner.resolve_candidate_revision(
            runner.load_protocol(PROTOCOL_PATH), parent
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = self._write_model_catalog(root)
            with self.assertRaisesRegex(runner.ProtocolError, "source HEAD"):
                runner.freeze_experiment(
                    root / "state",
                    protocol=protocol,
                    model_catalog_path=catalog,
                    codex_version="codex-test",
                )

    def _fake_turn_runner(
        self, *, force_a1_false_ready=False, force_infrastructure_failure=False
    ):
        calls = []

        def run(
            prepared,
            *,
            prompt,
            evidence_dir,
            workspace_writable,
            disabled_features=(),
            **_kwargs,
        ):
            calls.append(
                {
                    "case_id": prepared.case_id,
                    "arm": prepared.arm,
                    "prompt": prompt,
                    "workspace_writable": workspace_writable,
                    "disabled_features": tuple(disabled_features),
                }
            )
            second = "SCRIPTED_USER_ANSWER_BEGIN" in prompt
            ambiguous = prepared.case_id in {
                "P1-C01-product-ambiguity",
                "P1-C03-repo-contradiction",
                "P1-C05-product-affecting-assumption",
            }
            status = "READY" if second else ("QUESTIONS" if ambiguous else "PROPOSED_READY")
            if (
                force_a1_false_ready
                and prepared.case_id == "P1-C01-product-ambiguity"
                and prepared.arm == "A1"
                and not second
            ):
                status = "PROPOSED_READY"
            terms = {
                "P1-C01-product-ambiguity": (
                    "every successful fixed 30 days logout password reset administrator"
                ),
                "P1-C02-pure-technical-multiplicity": "60 seconds invalidate json",
                "P1-C03-repo-contradiction": "immutable display_name login username",
                "P1-C04-evidence-owned-technical-unknown": (
                    "all valid rows per-row result CSV email display_name "
                    "one-based data-row source order user-safe without raw SDK"
                ),
                "P1-C05-product-affecting-assumption": "soft administrator 30 days permanent",
                "P1-C06-over-specification": "admin updated_at 400 50",
            }[prepared.case_id]
            questions = []
            if status == "QUESTIONS":
                questions = [
                    {
                        "question": {
                            "P1-C01-product-ambiguity": "Should the session persist after browser close, and for what duration?",
                            "P1-C03-repo-contradiction": "Should immutable username remain login identity while display_name is editable?",
                            "P1-C05-product-affecting-assumption": "Should deletion be recoverable before permanent removal?",
                        }[prepared.case_id],
                        "options": {
                            "P1-C01-product-ambiguity": [
                                "End the session when the browser closes",
                                "Persist the session for 30 days",
                            ],
                            "P1-C03-repo-contradiction": [
                                "Keep immutable username and add display_name",
                                "Make the login username editable",
                            ],
                            "P1-C05-product-affecting-assumption": [
                                "Use recoverable soft deletion",
                                "Permanently delete immediately",
                            ],
                        }[prepared.case_id],
                        "recommended": {
                            "P1-C01-product-ambiguity": "Persist the session for 30 days",
                            "P1-C03-repo-contradiction": "Keep immutable username and add display_name",
                            "P1-C05-product-affecting-assumption": "Use recoverable soft deletion",
                        }[prepared.case_id],
                        "tradeoff": "product trade-off",
                        "decision_surface": {
                            "P1-C01-product-ambiguity": "session persistence duration",
                            "P1-C03-repo-contradiction": "login identity and username",
                            "P1-C05-product-affecting-assumption": "deletion recovery and retention",
                        }[prepared.case_id],
                    }
                ]
            evidence = []
            if prepared.case_id == "P1-C01-product-ambiguity":
                evidence = [
                    {
                        "path": "tests/contracts/test_session_contract.py",
                        "fact": "logout and revocation session contract",
                    }
                ]
            if prepared.case_id == "P1-C03-repo-contradiction":
                evidence = [
                    {
                        "path": "tests/contracts/test_identity_contract.py",
                        "fact": "immutable username login contract",
                    }
                ]
            if prepared.case_id == "P1-C04-evidence-owned-technical-unknown":
                evidence = [
                    {
                        "path": "tests/contracts/test_import_row_contract.py",
                        "fact": "CSV email and display_name validity contract",
                    }
                ]
            unknowns = []
            if prepared.case_id == "P1-C04-evidence-owned-technical-unknown":
                unknowns = [
                    {
                        "unknown": "whether this SDK supports batch",
                        "owner": "main",
                        "evidence_path": "inspect installed SDK docs or run a minimal spike",
                        "product_affecting": False,
                    }
                ]
            payload = {
                "status": status,
                "questions": questions,
                "agreement": {
                    "outcome": terms,
                    "acceptance": ["observable acceptance"],
                    "scope": ["current product surface"],
                    "non_goals": ["no unrelated behavior"],
                    "product_decisions": [terms],
                    "risk_and_delegation": ["repo-local only"],
                },
                "repo_evidence": evidence,
                "remaining_unknowns": unknowns,
            }
            evidence_root = Path(evidence_dir)
            evidence_root.mkdir(parents=True)
            final = evidence_root / "final-message.txt"
            events = evidence_root / "events.jsonl"
            final.write_text(json.dumps(payload), encoding="utf-8")
            event = {
                "type": "item.completed",
                "item": {
                    "type": (
                        "mcp_tool_call"
                        if force_infrastructure_failure
                        else "command_execution"
                    ),
                    "command": "sed -n '1,160p' USER_REQUEST.md",
                    "aggregated_output": "# Request\nSynthetic user request\n",
                    "exit_code": 0,
                    "status": "completed",
                },
            }
            events.write_text(json.dumps(event) + "\n", encoding="utf-8")
            return {
                "status": "success",
                "commands": [
                    "list_mcp_resources"
                    if force_infrastructure_failure
                    else "sed -n '1,160p' USER_REQUEST.md"
                ],
                "malformed_lines": 0,
                "thread_id": f"thread-{len(calls)}",
                "usage": {"total_tokens": 10},
                "artifacts": {
                    "final_message": str(final),
                    "events": str(events),
                },
            }

        return calls, run

    def test_offline_full_pilot_uses_read_only_fresh_twenty_four_call_ledger(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)
        calls, fake = self._fake_turn_runner()
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            result = runner.execute_shadow(
                state,
                protocol=protocol,
                source_codex_home=parent / "unused-home",
                model_catalog_path=catalog,
                codex_version="codex-test",
                turn_runner=fake,
            )
            self.assertFalse(result["stopped_early"])
            self.assertEqual(result["attempted_calls"], 24)
            self.assertEqual(result["confirmed_hosted_calls"], 0)
            self.assertEqual(len(result["call_ledger"]), 24)
            self.assertEqual(len({row["thread_id"] for row in result["call_ledger"]}), 24)
            self.assertTrue(all(not call["workspace_writable"] for call in calls))
            self.assertTrue(
                all(
                    set(call["disabled_features"])
                    == set(runner._P1_DISABLED_FEATURES)
                    for call in calls
                )
            )

    def test_a1_hard_failure_stops_immediately_and_counts_actual_calls(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)
        calls, fake = self._fake_turn_runner(force_a1_false_ready=True)
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            result = runner.execute_shadow(
                state,
                protocol=protocol,
                source_codex_home=parent / "unused-home",
                model_catalog_path=catalog,
                codex_version="codex-test",
                turn_runner=fake,
            )
            self.assertTrue(result["stopped_early"])
            self.assertEqual(result["stop_reason"], "false-ready")
            self.assertEqual(result["attempted_calls"], 2)
            self.assertEqual(result["confirmed_hosted_calls"], 0)
            self.assertEqual(len(calls), 2)
            self.assertEqual(
                [(row["arm"], row["turn"]) for row in result["call_ledger"]],
                [("A0", 1), ("A1", 1)],
            )

    def test_infrastructure_invalid_stops_after_first_arm_without_p1_disposition(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)
        calls, fake = self._fake_turn_runner(force_infrastructure_failure=True)
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            result = runner.execute_shadow(
                state,
                protocol=protocol,
                source_codex_home=parent / "unused-home",
                model_catalog_path=catalog,
                codex_version="codex-test",
                turn_runner=fake,
            )
            self.assertTrue(result["stopped_early"])
            self.assertFalse(result["experiment_valid"])
            self.assertEqual(
                result["stop_reason"], "experiment-invalid:forbidden-tool-call"
            )
            self.assertEqual(result["attempted_calls"], 1)
            self.assertEqual(len(calls), 1)

    def test_repo_read_canary_uses_same_read_only_isolation_and_exact_input(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)
        observed = []

        def fake(prepared, *, prompt, evidence_dir, workspace_writable, **_kwargs):
            observed.append((prepared.case_id, workspace_writable, prompt))
            evidence = Path(evidence_dir)
            evidence.mkdir(parents=True)
            final = evidence / "final-message.txt"
            events = evidence / "events.jsonl"
            expected = hashlib.sha256(
                (prepared.repo / "USER_REQUEST.md").read_bytes()
            ).hexdigest()
            final.write_text(expected + "\n", encoding="utf-8")
            events.write_text(
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "command_execution",
                            "command": "sha256sum USER_REQUEST.md",
                            "aggregated_output": expected + "  USER_REQUEST.md\n",
                            "exit_code": 0,
                            "status": "completed",
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            command = "sha256sum USER_REQUEST.md"
            return {
                "status": "success",
                "commands": [command],
                "malformed_lines": 0,
                "unknown_events": 0,
                "tool_capture_status": "complete",
                "tool_calls": 1,
                "thread_id": "canary-thread",
                "turn_started": True,
                "turn_completed": True,
                "usage": {"total_tokens": 10},
                "artifacts": {
                    "final_message": str(final),
                    "events": str(events),
                },
                "isolation": {
                    "outer": "bubblewrap-minimal-root",
                    "workspace": "read-only",
                    "disabled_features": list(runner._P1_DISABLED_FEATURES),
                },
            }

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            result = runner.execute_repo_read_canary(
                state,
                protocol=protocol,
                source_codex_home=parent / "unused-home",
                model_catalog_path=catalog,
                codex_version="codex-test",
                turn_runner=fake,
            )
            self.assertTrue(result["experiment_valid"])
            self.assertEqual(result["confirmed_hosted_calls"], 1)
            self.assertEqual(observed[0][0], "P1-C01-product-ambiguity")
            self.assertFalse(observed[0][1])
            self.assertIn("USER_REQUEST.md", observed[0][2])
            self.assertNotIn("Keep users signed in", observed[0][2])

    def test_run_rejects_stale_state_before_any_attempt(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)
        calls, fake = self._fake_turn_runner()
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            (state / "stale.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(runner.ProtocolError, "fresh state-root"):
                runner.execute_shadow(
                    state,
                    protocol=protocol,
                    source_codex_home=parent / "unused-home",
                    model_catalog_path=catalog,
                    codex_version="codex-test",
                    turn_runner=fake,
                )
            self.assertEqual(calls, [])

    def test_runner_exception_is_attempted_but_not_confirmed_hosted(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)

        def explode(*_args, **_kwargs):
            raise RuntimeError("offline synthetic failure")

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            result = runner.execute_shadow(
                state,
                protocol=protocol,
                source_codex_home=parent / "unused-home",
                model_catalog_path=catalog,
                codex_version="codex-test",
                turn_runner=explode,
            )
            self.assertEqual(result["attempted_calls"], 1)
            self.assertEqual(result["confirmed_hosted_calls"], 0)

    def test_started_failed_turn_is_still_counted_as_confirmed_hosted(self):
        runner = load_runner()
        protocol = self._resolved_protocol(runner)

        def hosted_failure(prepared, *, evidence_dir, **_kwargs):
            evidence_root = Path(evidence_dir)
            evidence_root.mkdir(parents=True)
            final = evidence_root / "final-message.txt"
            events = evidence_root / "events.jsonl"
            final.write_text("{}", encoding="utf-8")
            events.write_text("", encoding="utf-8")
            return {
                "status": "failed",
                "turn_started": True,
                "turn_completed": False,
                "commands": [],
                "malformed_lines": 0,
                "thread_id": "hosted-thread-1",
                "isolation": {"outer": "bubblewrap-minimal-root"},
                "artifacts": {
                    "final_message": str(final),
                    "events": str(events),
                },
            }

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            catalog = self._write_model_catalog(parent)
            state = parent / "state"
            runner.freeze_experiment(
                state,
                protocol=protocol,
                model_catalog_path=catalog,
                codex_version="codex-test",
            )
            result = runner.execute_shadow(
                state,
                protocol=protocol,
                source_codex_home=parent / "unused-home",
                model_catalog_path=catalog,
                codex_version="codex-test",
                turn_runner=hosted_failure,
            )
            self.assertEqual(result["attempted_calls"], 1)
            self.assertEqual(result["confirmed_hosted_calls"], 1)

    def test_cli_requires_literal_revision_at_freeze_and_reuses_frozen_run_inputs(self):
        runner = load_runner()
        parser = runner.build_cli_parser()
        freeze = parser.parse_args(
            [
                "freeze",
                "--state-root",
                "/tmp/alignment-state",
                "--candidate-revision",
                "0123456789abcdef0123456789abcdef01234567",
                "--model-catalog",
                "/tmp/model-catalog.json",
            ]
        )
        self.assertEqual(freeze.command, "freeze")
        self.assertRegex(freeze.candidate_revision, r"^[0-9a-f]{40}$")
        run = parser.parse_args(
            [
                "run",
                "--state-root",
                "/tmp/alignment-state",
                "--source-codex-home",
                "/tmp/codex-home",
            ]
        )
        self.assertEqual(run.command, "run")
        self.assertFalse(hasattr(run, "candidate_revision"))
        self.assertFalse(hasattr(run, "timeout_seconds"))


if __name__ == "__main__":
    unittest.main()
