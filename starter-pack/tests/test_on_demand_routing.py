"""Synthetic development cases for base routing; no agents, services or hooks.

Adapted selectively from jins test_repair_roadmap.py and test_m2_workflow.py.
Tool assertions prove deterministic advice only, not agent adoption or benefit.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PACK = Path(__file__).resolve().parents[1]
PROJECT = PACK / "project"
SCRIPTS = PROJECT / ".agents/scripts"
sys.path.insert(0, str(SCRIPTS))
from current_task_snapshot import save_resume_checkpoint


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


selector = module("demand_selector", SCRIPTS / "context-select.py")
fixtures = module("demand_fixtures", PROJECT / ".agents/evals/behavior/run_behavior_evals.py")
snapshot_fixtures = module("demand_snapshot_fixtures", PROJECT / ".agents/evals/behavior/test_current_task_snapshot.py")


class Routing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="synthetic demand ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copyfile(PROJECT / "AGENTS.md", self.root / "AGENTS.md")
        shutil.copytree(PROJECT / ".agents/references", self.root / ".agents/references")
        (self.root / "code_review.md").write_text("# Synthetic review contract\n", encoding="utf-8")

    def select(self, prompt, *extra):
        return selector.build_selection(selector.parse_args(["--root", str(self.root), "--prompt", prompt, *extra]))

    def cli(self, prompt, *extra):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "context-select.py"), "--root", str(self.root), "--prompt", prompt, *extra],
            capture_output=True, text=True, encoding="utf-8", timeout=20,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return result.returncode, json.loads(result.stdout)

    def gates(self, report):
        return {item["id"] for item in report["selected_gate_cards"]}

    def state(self, lifecycle="verifying"):
        snapshot_fixtures.valid_state(self.root, task_id="synthetic-routing-task")
        path = self.root / "progress.md"
        path.write_text(path.read_text(encoding="utf-8").replace("`verifying`", f"`{lifecycle}`"), encoding="utf-8")

    def test_ordinary_unknown_cause_and_file_counts_allow_investigation(self):
        for prompt in ("修正 README 错别字", "局部显示异常，根因未知，先查调用方", "Investigate a local defect; root cause unknown", "机械同步 40 个文档文件，共 2000 行，预计 3 小时"):
            with self.subTest(prompt=prompt):
                report = self.select(prompt)
                self.assertEqual(report["inputs"]["task_class"], "fast")
                self.assertEqual({item["path"] for item in report["must_read"]}, {"AGENTS.md"})
                self.assertFalse({"task_plan.md", "progress.md", "findings.md"} & set(report["required_when_reached"]))
                self.assertTrue(report["not_a_gate"] and report["not_a_runner"])
                self.assertEqual(report["code_context"], "not-implemented")

    def test_typo_multistage_and_security_are_independent(self):
        report = self.select("调整工作流提示中的拼写错误")
        self.assertEqual(report["inputs"]["task_class"], "fast")
        self.assertEqual({item["path"] for item in report["must_read"]}, {"AGENTS.md"})
        report = self.select("多阶段完成局部修改")
        self.assertEqual(report["inputs"]["task_class"], "fast")
        self.assertIn("task_plan.md", {item["path"] for item in report["conditional_read"]})
        self.assertTrue({"G09_BEHAVIOR_CONTRACT", "G10_TEST_EVIDENCE"} <= self.gates(self.select("small change to authentication permission check")))
        self.assertTrue({"G09_BEHAVIOR_CONTRACT", "G10_TEST_EVIDENCE"} <= self.gates(self.select("修复认证权限问题并更新说明")))
        self.assertEqual(self.select("回顾历史任务")['inputs']['task_intent'], 'historical-review')
        self.assertEqual(self.select("处理新任务")['inputs']['task_intent'], 'new')

    def test_code_explanation_and_cross_session_work_do_not_need_full_route(self):
        explanation = self.select("解释这段工作流代码")
        self.assertEqual(explanation["inputs"]["task_class"], "fast")
        self.assertEqual({x["path"] for x in explanation["must_read"]}, {"AGENTS.md"})
        multi_session = self.select("跨多次会话完成低风险工作")
        self.assertEqual(multi_session["inputs"]["task_class"], "fast")
        self.assertIn("task_plan.md", {x["path"] for x in multi_session["conditional_read"]})
        self.assertFalse(multi_session["inputs"]["used_active_task_routing"])
        self.assertNotEqual(self.select("explain workflow and refactor it")["inputs"]["task_class"], "fast")
        self.assertNotEqual(self.select("解释工作流并重构模块")["inputs"]["task_class"], "fast")
        self.assertNotEqual(self.select("explain workflow and modify behavior")["inputs"]["task_class"], "fast")

    def test_unrelated_review_does_not_even_load_old_state(self):
        for lifecycle in ("verifying", "submitted", "archived", "cancelled"):
            self.state(lifecycle)
            before = snapshot_fixtures.tree_digest(self.root)
            with patch.object(selector, "load_current_task_read", side_effect=AssertionError("unrequested state read")):
                report = self.select("review these 15 lines; acceptance is clear")
            self.assertEqual(report["inputs"]["risk_tier"], "standard")
            self.assertFalse(report["inputs"]["used_active_task_routing"])
            self.assertTrue({"G00_REVIEW_AUTH", "G19_CODE_REVIEW"} <= self.gates(report))
            self.assertFalse({"G03_CLARIFICATION", "G16_ROLE_REVIEWER"} & self.gates(report))
            self.assertEqual(before, snapshot_fixtures.tree_digest(self.root))

    def test_explicit_continuation_keeps_required_state_and_risk(self):
        for lifecycle in ("planned", "in_progress", "verifying", "ready_to_submit"):
            self.state(lifecycle)
            save_resume_checkpoint(self.root)
            for prompt, extra in (("继续当前任务", ()), ("resume current task", ()), ("继续", ("--use-active-task",))):
                with self.subTest(lifecycle=lifecycle, prompt=prompt):
                    report = self.select(prompt, *extra)
                    self.assertTrue(report["inputs"]["used_active_task_routing"])
                    self.assertEqual(report["inputs"]["risk_tier"], "high")
                    self.assertTrue({"task_plan.md", "progress.md", "findings.md"} <= set(report["required_when_reached"]))

    def test_ineligible_lifecycle_is_reported_without_inheriting_it(self):
        for lifecycle in ("submitted", "archived", "cancelled", "blocked", "deferred", "unknown"):
            self.state(lifecycle)
            report = self.select("continue current task")
            self.assertFalse(report["inputs"]["used_active_task_routing"])
            self.assertEqual(report["inputs"]["continuation"]["reason"], "lifecycle-invalid" if lifecycle == "unknown" else "lifecycle-not-continuable")
            self.assertTrue(report["needs_confirmation"])

    def test_incomplete_requested_state_fails_cli_without_creating_files(self):
        for kind in ("missing", "partial", "mismatch"):
            with self.subTest(kind=kind):
                if kind != "missing":
                    self.state()
                    path = self.root / "findings.md"
                    if kind == "partial":
                        path.unlink()
                    else:
                        path.write_text("- Active task id: synthetic-other\n", encoding="utf-8")
                before = snapshot_fixtures.tree_digest(self.root)
                code, report = self.cli("continue current task")
                self.assertEqual(code, 1)
                self.assertFalse(report["inputs"]["used_active_task_routing"])
                self.assertNotEqual(report["resume_view"]["source_status"], "complete")
                self.assertEqual(before, snapshot_fixtures.tree_digest(self.root))

    def test_negated_continuation_does_not_load_state(self):
        self.state()
        for prompt in ("不要继续当前任务", "do not resume current task"):
            with patch.object(selector, "load_current_task_read", side_effect=AssertionError("negated state read")):
                self.assertFalse(self.select(prompt)["inputs"]["used_active_task_routing"])

    def test_weak_and_negated_hints_do_not_select_extra_gates(self):
        cases = (
            ("review only; no isolated reviewer", {"G16_ROLE_REVIEWER"}),
            ("review without structural index", {"G14_STRUCTURAL_INDEX"}),
            ("没有超出 Minimal file set", {"G04_SCOPE_BRAKE"}),
            ("没有跨模块扩大", {"G04_SCOPE_BRAKE"}),
            ("no scope expansion", {"G04_SCOPE_BRAKE"}),
            ("focused test/lint/build within minimal file set", {"G03_CLARIFICATION", "G04_SCOPE_BRAKE"}),
            ("根因不清楚，先调查", {"G03_CLARIFICATION"}),
            ("review 全仓影响面与调用链", {"G04_SCOPE_BRAKE", "G14_STRUCTURAL_INDEX", "G16_ROLE_REVIEWER"}),
            ("review; no API change; no permission change", {"G09_BEHAVIOR_CONTRACT"}),
            ("fix capitalization", {"G09_BEHAVIOR_CONTRACT"}),
            ("review; no APIs change; no permissions change", {"G09_BEHAVIOR_CONTRACT"}),
        )
        for prompt, excluded in cases:
            with self.subTest(prompt=prompt):
                self.assertFalse(excluded & self.gates(self.select(prompt)))

    def test_discovered_contract_and_scope_escalate(self):
        self.assertEqual(self.select("局部显示异常，根因未知")["inputs"]["task_class"], "fast")
        later = self.select("调查发现跨模块 API 字段契约需要协调修改", "--risk-tier", "high", "--impact-scope", "cross-package")
        self.assertTrue({"G04_SCOPE_BRAKE", "G09_BEHAVIOR_CONTRACT", "G10_TEST_EVIDENCE"} <= self.gates(later))
        self.assertNotIn("G16_ROLE_REVIEWER", self.gates(later))

    def test_explicit_requests_and_release_gates_are_preserved(self):
        for prompt, expected in (("请作独立只读挑战", "G16_ROLE_REVIEWER"), ("验收标准有歧义，先澄清", "G03_CLARIFICATION"), ("clarify acceptance criteria", "G03_CLARIFICATION"), ("query Graphify", "G14_STRUCTURAL_INDEX"), ("超出授权范围", "G04_SCOPE_BRAKE"), ("change public APIs", "G09_BEHAVIOR_CONTRACT"), ("change permissions", "G09_BEHAVIOR_CONTRACT")):
            with self.subTest(prompt=prompt):
                self.assertIn(expected, self.gates(self.select(prompt)))
        report = self.select("只改一行 release deployable artifact", "--risk-tier", "release", "--impact-scope", "external-system")
        self.assertTrue({"G10_TEST_EVIDENCE", "G17_SHIP_CHECK", "G18_RELEASE_SOURCE"} <= self.gates(report))

    def test_explicit_paths_are_required_even_in_negated_or_fast_prompts(self):
        path = "user-required.md"
        (self.root / path).write_text("# Synthetic required contract\n", encoding="utf-8")
        code, report = self.cli("no extra workflow; focused test", "--explicit-path", path)
        self.assertEqual(code, 0)
        self.assertIn(path, {item["path"] for item in report["must_read"]})
        (self.root / path).unlink()
        code, report = self.cli("focused test", "--explicit-path", path)
        self.assertEqual(code, 1)
        self.assertIn(path, report["unresolved_required"])

    def test_missing_required_routing_reference_is_not_waived(self):
        path = ".agents/references/workflow/routing-planning.md"
        (self.root / path).unlink()
        code, report = self.cli("change API contract", "--risk-tier", "high")
        self.assertEqual(code, 1)
        self.assertIn(path, report["unresolved_required"])

    def test_root_rules_make_selector_optional_but_keep_validation(self):
        rules = (PROJECT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("不强制调用选择器", rules)
        self.assertIn("允许先有界调查", rules)
        self.assertIn("必要验证", rules)


class ValidatorBoundaries(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="synthetic validator ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_capture_command_emits_portable_manifest_and_real_evidence(self):
        (self.root / "capture_ok.py").write_text("print('capture-ok')\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "capture-run-command.py"), "--root", str(self.root),
             "--run-id", "eval-capture", "--acceptance-id", "A1", "--scenario-id", "S1",
             "--summary", "capture helper smoke", "--", sys.executable, "capture_ok.py"],
            capture_output=True, text=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), ".agent-state/runs/eval-capture/manifest.json")
        manifest = self.root / result.stdout.strip()
        payload = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(payload["exit_code"], 0)
        self.assertEqual((manifest.parent / payload["stdout_path"]).read_text(encoding="utf-8").strip(), "capture-ok")
        validator = subprocess.run([sys.executable, str(SCRIPTS / "validate-run-manifest.py"), "--root", str(self.root), "--run", "eval-capture", "--format", "json"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(validator.returncode, 0, validator.stdout + validator.stderr)

    def test_traceability_keeps_strict_and_mixed_state_checks(self):
        validator = module("demand_traceability", SCRIPTS / "validate-traceability.py")
        fixtures.valid_traceability_fixture(self.root)
        plan, progress = self.root / "task_plan.md", self.root / "progress.md"
        self.assertEqual(validator.validate(plan, progress, True)["status"], "pass")
        original = progress.read_text(encoding="utf-8")
        original_plan = plan.read_text(encoding="utf-8")
        for tier in ("high", "standard"):
            plan.write_text(original_plan.replace("Tier：high", f"Tier：{tier}"), encoding="utf-8")
            for status in ("mismatch", "needs-human-check"):
                progress.write_text(original.replace("| pass | accept |", f"| {status} | resolve |"), encoding="utf-8")
                self.assertEqual(validator.validate(plan, progress, True)["status"], "fail")
        plan.write_text(original_plan, encoding="utf-8")
        progress.write_text(original.split("## Final Evidence Ledger")[0], encoding="utf-8")
        self.assertEqual(validator.validate(plan, progress, True)["status"], "fail")
        plan.unlink()
        self.assertEqual(validator.validate(plan, progress, True)["status"], "fail")

    def test_claim_requires_evidence_and_empty_checks_are_not_coverage(self):
        validator = module("demand_claim", SCRIPTS / "validate-claim-evidence.py")
        result = validator.validate("## Validation\n| command | result | artifact |\n|---|---|---|\n| pytest tests/test_example.py | pass | none |\n")
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["checks"]["command_pass_evidence_manifest"]["checked_rows"], 1)
        empty = validator.validate("# No command claim\n")
        self.assertEqual(empty["checks"]["command_pass_evidence_manifest"]["checked_rows"], 0)

    def test_run_manifest_rejects_nonzero_exit_missing_artifact_and_invalid_json(self):
        validator = module("demand_manifest", SCRIPTS / "validate-run-manifest.py")
        fixtures.run_manifest_fixture(self.root, "valid")
        path = self.root / ".agent-state/runs/r1/manifest.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["sha256"] = hashlib.sha256((path.parent / "stdout.txt").read_bytes()).hexdigest()
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(validator.validate_manifest(self.root, path, True, True)["status"], "pass")
        payload["exit_code"] = 1
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(validator.validate_manifest(self.root, path, True, True)["status"], "fail")
        payload["exit_code"] = 0
        path.write_text(json.dumps(payload), encoding="utf-8")
        (path.parent / "stdout.txt").unlink()
        self.assertEqual(validator.validate_manifest(self.root, path, True, True)["status"], "fail")
        path.write_text("{broken", encoding="utf-8")
        self.assertEqual(validator.validate_manifest(self.root, path, True, True)["status"], "fail")


if __name__ == "__main__":
    unittest.main()
