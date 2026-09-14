"""M2 rule contracts and real public-CLI compatibility; no model calls.

Selector checks exercise the existing report-only helper, not natural-language
agent compliance. Shared receipt fixtures measure writes/executions, not speed.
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

PACK = Path(__file__).resolve().parents[1]
PROJECT = PACK / "project"
SCRIPTS = PROJECT / ".agents/scripts"
ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def run_script(name, root, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), "--root", str(root), *args],
        capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=30,
    )


class RoutingRules(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="m2 routing ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copyfile(PROJECT / "AGENTS.md", self.root / "AGENTS.md")
        shutil.copytree(PROJECT / ".agents/references", self.root / ".agents/references")

    def select(self, prompt, *args):
        result = run_script("context-select.py", self.root, "--prompt", prompt, "--format", "json", *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_unknown_cause_and_simple_changes_do_not_require_task_files(self):
        for prompt in (
            "修正 README 错别字",
            "修复局部按钮重复显示问题，根因和改动文件尚未定位，先查直接调用方",
            "Investigate a local display defect; root cause unknown",
            "机械同步 40 个文档文件，共 2000 行，预计 3 小时",
        ):
            with self.subTest(prompt=prompt):
                report = self.select(prompt)
                self.assertEqual(report["inputs"]["task_class"], "fast")
                self.assertFalse(report["inputs"]["used_active_task_routing"])
                reads = {row["path"] for row in report["must_read"] + report["conditional_read"]}
                self.assertFalse(reads & {"task_plan.md", "findings.md", "progress.md"})
                self.assertTrue(report["not_a_gate"])
                self.assertTrue(report["not_a_runner"])
        self.assertFalse(any((self.root / name).exists() for name in ("task_plan.md", "findings.md", "progress.md")))

    def test_discovered_cross_component_contract_risk_escalates(self):
        initial = self.select("局部显示异常，根因未知")
        self.assertEqual(initial["inputs"]["task_class"], "fast")
        later = self.select("调查发现跨模块 API 字段契约需要协调修改", "--risk-tier", "high", "--impact-scope", "cross-package")
        gates = {row["id"] for row in later["selected_gate_cards"]}
        self.assertTrue({"G04_SCOPE_BRAKE", "G09_BEHAVIOR_CONTRACT", "G10_TEST_EVIDENCE"} <= gates)
        self.assertFalse(later["inputs"]["used_active_task_routing"])
        self.assertEqual(later["inputs"]["risk_tier"], "high")
        self.assertEqual(later["inputs"]["impact_scope"], "cross-package")
        self.assertNotIn("G16_ROLE_REVIEWER", gates)

    def test_one_line_release_artifact_still_requires_strict_gates(self):
        report = self.select("只改一行，release deployable artifact，需验证发布回退条件", "--risk-tier", "release", "--impact-scope", "external-system")
        gates = {row["id"] for row in report["selected_gate_cards"]}
        self.assertTrue({"G10_TEST_EVIDENCE", "G17_SHIP_CHECK", "G18_RELEASE_SOURCE"} <= gates)

    def test_authoritative_rule_removes_unknown_cause_and_count_only_triggers(self):
        rules = (PROJECT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("按 complex-task path 起步", rules)
        self.assertIn("允许先有界调查", rules)
        self.assertIn("必须在行动前处理", rules)
        self.assertIn("不能单独决定风险", rules)
        cards = (PROJECT / ".agents/references/workflow/gate-cards.md").read_text(encoding="utf-8")
        scope = cards.split("## G04_SCOPE_BRAKE\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("about 10 source files", scope)
        self.assertIn("alone do not trigger this gate", scope)


class EvidenceOwnership(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="m2 ownership ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        spec = importlib.util.spec_from_file_location(
            "m2_existing_fixtures", PROJECT / ".agents/evals/behavior/run_behavior_evals.py"
        )
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        fixtures.valid_traceability_fixture(self.root)
        probe = self.root / "receipt_probe.py"
        probe.write_text(
            "from pathlib import Path\n"
            "p = Path(__file__).with_name('executions.txt')\n"
            "p.write_text(str(int(p.read_text()) + 1) if p.exists() else '1')\n"
            "print('two fixture assertions passed')\n", encoding="utf-8",
        )
        result = run_script("capture-run-command.py", self.root, "--run-id", "shared", "--", sys.executable, str(probe))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.receipt = ".agent-state/runs/shared/manifest.json"
        self.manifest = self.root / self.receipt
        plan = (self.root / "task_plan.md").read_text(encoding="utf-8").split("## Acceptance Evidence Map", 1)[0]
        plan += "## Requirement Contract\nSource: requirements.md (authorized fixture source)\n\n| id | requirement | acceptance | evidence |\n|---|---|---|---|\n| R1 | requirements.md#R1 | A1 | progress.md#Final Evidence Ledger |\n| R2 | requirements.md#R2 | A2 | progress.md#Final Evidence Ledger |\n"
        progress = (self.root / "progress.md").read_text(encoding="utf-8")
        for old in (".agent-state/runs/r1/api.txt", ".agent-state/runs/r1/api-boundary.txt"):
            plan = plan.replace(old, "progress.md#Final Evidence Ledger")
            progress = progress.replace(old, self.receipt)
        (self.root / "task_plan.md").write_text(plan, encoding="utf-8")
        (self.root / "progress.md").write_text(progress, encoding="utf-8")
        (self.root / "requirements.md").write_text("# R1\nStore valid subject.\n# R2\nPersist empty email as empty string.\n", encoding="utf-8")

    def validate(self, script, *extra):
        return run_script(script, self.root, "--format", "json", *extra)

    def assert_passes(self, script, *extra):
        result = self.validate(script, *extra)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "pass")

    def assert_rejected(self, script, *extra):
        result = self.validate(script, *extra)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "fail")
        return payload

    def test_shared_receipt_passes_strict_consumers_without_duplicate_tables_or_execution(self):
        self.assert_passes("validate-traceability.py", "--strict-trigger")
        self.assert_passes("validate-evidence-waivers.py", "--strict-trigger")
        self.assert_passes("validate-claim-evidence.py")
        self.assert_passes("validate-run-manifest.py", "--manifest", self.receipt, "--strict-current", "--require-existing-artifacts")
        self.assertEqual((self.root / "executions.txt").read_text(), "1")
        progress = (self.root / "progress.md").read_text(encoding="utf-8")
        for duplicate in ("## Validation", "## Run Evidence", "## Acceptance Evidence"):
            self.assertNotIn(duplicate, progress)

    def test_source_clarification_requires_one_text_edit_not_table_synchronization(self):
        # A non-semantic clarification: changed behavior would require fresh
        # alignment review; these validators cannot prove domain equivalence.
        paths = [self.root / "task_plan.md", self.root / "progress.md", self.manifest]
        before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        source = self.root / "requirements.md"
        source.write_text(source.read_text(encoding="utf-8") + "\nTerminology: subject means the submitted subject field.\n", encoding="utf-8")
        self.assert_passes("validate-traceability.py", "--strict-trigger")
        self.assertEqual(before, {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        self.assertEqual((self.root / "executions.txt").read_text(), "1")

    def test_missing_receipt_is_not_pass(self):
        self.manifest.unlink()
        self.assert_rejected("validate-claim-evidence.py")

    def test_invalid_receipt_json_is_not_pass(self):
        self.manifest.write_text("{broken", encoding="utf-8")
        self.assert_rejected("validate-claim-evidence.py")

    def test_tampered_stream_is_not_pass(self):
        (self.manifest.parent / "outputs/stdout.txt").write_text("tampered", encoding="utf-8")
        self.assert_rejected("validate-claim-evidence.py")

    def test_nonzero_exit_is_not_pass(self):
        payload = json.loads(self.manifest.read_text(encoding="utf-8"))
        payload["exit_code"] = 7
        self.manifest.write_text(json.dumps(payload), encoding="utf-8")
        self.assert_rejected("validate-claim-evidence.py")

    def test_missing_acceptance_cannot_hide_behind_references(self):
        path = self.root / "progress.md"
        path.write_text(path.read_text(encoding="utf-8").split("## Final Evidence Ledger")[0], encoding="utf-8")
        self.assert_rejected("validate-traceability.py", "--strict-trigger")

    def test_requirement_mismatch_or_unknown_semantics_still_blocks_pass(self):
        path = self.root / "progress.md"
        original = path.read_text(encoding="utf-8")
        for status in ("mismatch", "needs-human-check"):
            with self.subTest(status=status):
                path.write_text(original.replace("| pass | accept |", f"| {status} | resolve |"), encoding="utf-8")
                self.assert_rejected("validate-traceability.py", "--strict-trigger")

    def test_legacy_explicit_pending_result_still_conflicts_with_pass(self):
        path = self.root / "task_plan.md"
        text = path.read_text(encoding="utf-8").replace("| blocking | evidence |", "| blocking | status | evidence |")
        text = text.replace("|---|---|---|---|---|---|---|---|---|---|\n| A1", "|---|---|---|---|---|---|---|---|---|---|---|\n| A1")
        text = text.replace("| block | progress.md#", "| block | pending | progress.md#")
        path.write_text(text, encoding="utf-8")
        result = self.assert_rejected("validate-traceability.py", "--strict-trigger")
        self.assertTrue(any("remains pending" in error for error in result["errors"]), result)


if __name__ == "__main__":
    unittest.main()
