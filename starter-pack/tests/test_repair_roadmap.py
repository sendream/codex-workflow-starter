"""Bounded A/B/C regression checks against real consumers; no model runs."""
from __future__ import annotations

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
FULL = PACK / "profiles/full/project/.agents/scripts"
sys.path.insert(0, str(SCRIPTS))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


selector = module("roadmap_selector", SCRIPTS / "context-select.py")
hook = module("roadmap_planning_hook", FULL / "planning-hook.py")


def write_state(root, lifecycle="verifying", task_id="repair"):
    (root / "task_plan.md").write_text(
        f"# Task Plan\n\n- Active task id: `{task_id}`\n\n## Workflow Routing\n"
        "| item | value |\n|---|---|\n| Risk Tier | high |\n| Impact Scope | cross-package |\n"
        "\n## Current phase\nImplement\n\n- [ ] Remaining work\n", encoding="utf-8")
    (root / "progress.md").write_text(
        f"# Progress\n\n## Current Status\n- Active task id: `{task_id}`\n"
        f"- Lifecycle state: `{lifecycle}`\n- Next Action: run focused recovery tests\n"
        "\n## Handoff\n- 下一步：run focused recovery tests\n", encoding="utf-8")
    (root / "findings.md").write_text(f"# Findings\n- Active task id: `{task_id}`\n", encoding="utf-8")


class RoutingAndRecovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="roadmap routing ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copyfile(PROJECT / "AGENTS.md", self.root / "AGENTS.md")
        shutil.copytree(PROJECT / ".agents/references", self.root / ".agents/references")
        (self.root / "code_review.md").write_text("# Proportionate review\n", encoding="utf-8")

    def select(self, prompt, *extra):
        return selector.build_selection(selector.parse_args(["--root", str(self.root), "--prompt", prompt, *extra]))

    def gates(self, report):
        return {card["id"] for card in report["selected_gate_cards"]}

    def test_review_and_clear_acceptance_do_not_request_role_reviewer_or_clarification(self):
        report = self.select("review these 15 lines; requirements and acceptance are clear")
        self.assertTrue({"G00_REVIEW_AUTH", "G19_CODE_REVIEW"} <= self.gates(report))
        self.assertFalse({"G03_CLARIFICATION", "G16_ROLE_REVIEWER"} & self.gates(report))
        self.assertFalse(report["inputs"]["used_active_task_routing"])

    def test_focused_tests_and_weak_scope_words_do_not_open_heavy_gates(self):
        for prompt in ("运行已有测试，验收已明确", "focused test/lint/build", "review 全仓影响面与调用链"):
            with self.subTest(prompt=prompt):
                report = self.select(prompt)
                self.assertFalse({"G03_CLARIFICATION", "G04_SCOPE_BRAKE", "G14_STRUCTURAL_INDEX", "G16_ROLE_REVIEWER"} & self.gates(report))
                self.assertNotIn(".agents/references/workflow/context-memory.md", {p["path"] for p in report["must_read"]})

    def test_explicit_challenge_ambiguity_growth_and_release_are_preserved(self):
        for prompt, expected in (
            ("请作独立只读挑战", {"G00_REVIEW_AUTH", "G16_ROLE_REVIEWER"}),
            ("验收不明确，会改变实现选择", {"G03_CLARIFICATION"}),
            ("调查发现跨模块 API 字段契约需要协调修改", {"G04_SCOPE_BRAKE", "G09_BEHAVIOR_CONTRACT"}),
            ("明确跨模块结构分析", {"G14_STRUCTURAL_INDEX"}),
        ):
            with self.subTest(prompt=prompt):
                self.assertTrue(expected <= self.gates(self.select(prompt)))
        report = self.select("release deployable artifact", "--risk-tier", "release", "--impact-scope", "external-system")
        self.assertTrue({"G10_TEST_EVIDENCE", "G17_SHIP_CHECK", "G18_RELEASE_SOURCE"} <= self.gates(report))
        self.assertNotIn("G04_SCOPE_BRAKE", self.gates(report))
        self.assertEqual(report["inputs"]["risk_tier"], "release")

    def test_negated_challenge_does_not_start_reviewer_route(self):
        self.assertNotIn("G16_ROLE_REVIEWER", self.gates(self.select("review only; no isolated reviewer")))

    def test_old_terminal_or_unrelated_active_state_does_not_affect_new_review(self):
        for state in ("submitted", "archived", "cancelled", "verifying"):
            with self.subTest(state=state):
                write_state(self.root, state)
                report = self.select("review these 15 lines")
                self.assertFalse(report["inputs"]["used_active_task_routing"])
                self.assertEqual(report["inputs"]["risk_tier"], "standard")
                self.assertFalse({"task_plan.md", "progress.md", "findings.md"} & set(report["required_when_reached"]))

    def test_explicit_continuation_requires_complete_resumable_state(self):
        write_state(self.root)
        report = self.select("继续当前任务", "--use-active-task")
        self.assertTrue(report["inputs"]["used_active_task_routing"])
        self.assertEqual(report["inputs"]["risk_tier"], "high")
        self.assertTrue({"task_plan.md", "progress.md", "findings.md"} <= set(report["required_when_reached"]))
        for state in ("archived", "submitted", "cancelled", "blocked", "deferred"):
            write_state(self.root, state)
            report = self.select("继续当前任务", "--use-active-task")
            self.assertFalse(report["inputs"]["used_active_task_routing"], state)
        write_state(self.root)
        (self.root / "findings.md").write_text("- Active task id: other\n", encoding="utf-8")
        report = self.select("继续当前任务", "--use-active-task")
        self.assertFalse(report["inputs"]["used_active_task_routing"])
        self.assertTrue(report["needs_confirmation"])

    def test_missing_future_reference_does_not_invalidate_current_load(self):
        (self.root / ".agents/references/workflow/lifecycle-recovery.md").unlink()
        report = self.select("跨模块实现一个已授权的局部改动", "--phase", "implementation")
        self.assertEqual(report["unresolved_required"], [])
        self.assertEqual(report["budget"]["current_stage_status"], "within-budget")
        self.assertTrue(report["not_a_gate"] and report["not_a_runner"])

    def test_terminal_session_and_stop_do_not_restore_old_plan(self):
        write_state(self.root, "archived")
        self.assertEqual(hook.event_message("session-start", self.root), "")
        self.assertEqual(hook.event_message("user-prompt", self.root), "")
        env = {**os.environ, "PYTHONPATH": str(SCRIPTS), "PYTHONUTF8": "1"}
        result = subprocess.run([sys.executable, str(FULL / "planning-hook.py"), "stop", str(self.root)], input="{}", capture_output=True, text=True, encoding="utf-8", env=env, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    def test_unknown_association_repeats_are_silent_and_explicit_recovery_sees_new_risk(self):
        write_state(self.root)
        with patch.dict(os.environ, {"CODEX_WORKFLOW_TASK_ID": ""}):
            self.assertIn("Saved task repair", hook.event_message("session-start", self.root))
            for event in ("user-prompt", "post-bash", "user-prompt"):
                self.assertEqual(hook.event_message(event, self.root), "")
        with patch.dict(os.environ, {"CODEX_WORKFLOW_TASK_ID": "repair"}):
            self.assertIn("Next: run focused recovery tests", hook.event_message("session-start", self.root))
            write_state(self.root, "blocked")
            self.assertIn("lifecycle=blocked", hook.event_message("session-start", self.root))
            (self.root / "findings.md").unlink()
            self.assertIn("source state is partial", hook.event_message("session-start", self.root))
            self.assertEqual(hook.event_message("user-prompt", self.root), "")


if __name__ == "__main__":
    unittest.main()
