"""Model-free staged continuation checks through shipped command entry points."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(os.environ.get("WORKFLOW_RESUME_SCRIPTS", Path(__file__).resolve().parents[1] / "project/.agents/scripts"))

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="resume-stages-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "src").mkdir()
        (self.root / "AGENTS.md").write_text("# Project rules\n", encoding="utf8")
        (self.root / "src/merge.py").write_text("# implementation v1\n", encoding="utf8")
        (self.root / "proof.json").write_text('{}', encoding="utf8")
        self.plan("自动合并；保留来源；保留顺序", "无")
        (self.root / "findings.md").write_text("# Findings\n\n## Context\n- Active task id: case-1\n\n## Key Findings\n- 来源判断依赖 `src/merge.py`。\n", encoding="utf8")
        (self.root / "progress.md").write_text("# Progress\n\n## Current Status\n- Active task id: case-1\n- Lifecycle state: in_progress\n- Next Action: 补充测试和说明\n- Blocked By: none\n\n## Changed Files Manifest\n| path | reason |\n|---|---|\n| `src/merge.py` | 已修改 |\n\n## Validation\n- `proof.json` 是旧检查记录，当前未验证。\n", encoding="utf8")
    def plan(self, requirements, revoked):
        (self.root / "task_plan.md").write_text(f"# Plan\n\n## Task\n处理合并结果\n\n## Current phase\n- Active task id: case-1\n\n## Requirement Contract\n- 当前有效: {requirements}\n- 已撤销: {revoked}\n\n## Negative Constraints\n- 保留来源与顺序\n\n## Execution Table\n- 测试及说明尚未完成\n", encoding="utf8")
    def run_entry(self, action, *, selector=False, expected=0):
        script = SCRIPTS / ("context-select.py" if selector else "current_task_snapshot.py")
        args = ["--root", str(self.root), "--use-active-task"] if selector else [action, "--root", str(self.root)]
        r = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf8", timeout=30, env={**os.environ, "PYTHONUTF8": "1"})
        self.assertEqual(r.returncode, expected, r.stderr or r.stdout)
        return json.loads(r.stdout)
    def test_staged_resume_and_missing_materials(self):
        self.assertEqual(self.run_entry("checkpoint")["status"], "saved")
        first = self.run_entry("resume")
        self.assertEqual(first["checkpoint"], "available")
        self.assertEqual(first["record_changes"], [])
        self.assertEqual(first["related_file_changes"], [])
        self.assertEqual(next(x for x in first["related_files"] if x["path"] == "src/merge.py")["comparison"], "unchanged")
        self.assertIn("补充测试和说明", first["sections"]["progress.md"]["Current Status"])
        self.plan("保留来源；保留顺序", "自动合并；来源: 用户明确撤销")
        partial = self.run_entry("resume", selector=True)["resume_view"]
        self.assertIn("task_plan.md", partial["record_changes"])
        self.assertEqual(partial["checkpoint"], "stale-records")
        req = partial["sections"]["task_plan.md"]["Requirement Contract"]
        self.assertIn("当前有效: 保留来源；保留顺序", req)
        self.assertIn("已撤销: 自动合并", req)
        self.assertIn("已修改", partial["sections"]["progress.md"]["Changed Files Manifest"])
        self.assertIn("尚未完成", partial["sections"]["task_plan.md"]["Execution Table"])
        self.assertIn("当前未验证", partial["sections"]["progress.md"]["Validation"])
        self.run_entry("checkpoint")
        (self.root / "unrelated.txt").write_text("outside", encoding="utf8")
        unrelated = self.run_entry("resume")
        self.assertEqual(unrelated["related_file_changes"], [])
        self.assertEqual(unrelated["workspace_git_status"], "unknown")
        (self.root / "src/merge.py").write_text("# external edit\n", encoding="utf8")
        changed = self.run_entry("resume")
        hit = next(x for x in changed["related_file_changes"] if x["path"] == "src/merge.py")
        self.assertEqual(hit["comparison"], "changed")
        self.assertIn("findings.md#Key Findings", hit["recheck"])
        self.assertEqual((self.root / "src/merge.py").read_text(encoding="utf8"), "# external edit\n")
        (self.root / "proof.json").unlink()
        missing = self.run_entry("resume")
        self.assertEqual(next(x for x in missing["related_file_changes"] if x["path"] == "proof.json")["current"]["status"], "missing")
        (self.root / "findings.md").write_bytes(bytes([255]))
        damaged = self.run_entry("resume", expected=1)
        self.assertEqual(damaged["source_status"], "invalid")
        self.assertIn("task_plan.md", damaged["sections"])
        self.assertIn("progress.md", damaged["sections"])
        self.assertIn("findings.md", damaged["record_changes"])
    def test_identity_mismatch_does_not_inherit_index(self):
        self.run_entry("checkpoint")
        p=self.root/"progress.md";p.write_text(p.read_text(encoding="utf8").replace("case-1", "case-2"), encoding="utf8")
        result=self.run_entry("resume", expected=1)
        self.assertEqual(result["checkpoint"], "identity-mismatch")
        self.assertEqual(result["source_status"], "partial")
    def test_git_unrelated_change_is_only_coarse_status(self):
        result = subprocess.run(["git", "init", "-q", str(self.root)], capture_output=True)
        if result.returncode:
            self.skipTest("git unavailable")
        self.run_entry("checkpoint")
        self.assertEqual(self.run_entry("resume")["workspace_git_status"], "status-unchanged")
        (self.root / "unrelated.txt").write_text("unrelated", encoding="utf8")
        view = self.run_entry("resume")
        self.assertEqual(view["workspace_git_status"], "status-changed")
        self.assertEqual(view["related_file_changes"], [])

    def test_corrupt_index_and_registered_possible_move(self):
        self.run_entry("checkpoint")
        source = self.root / "src/merge.py"
        moved = self.root / "src/new.py"
        moved.write_bytes(source.read_bytes())
        source.unlink()
        plan = self.root / "task_plan.md"
        plan.write_text(plan.read_text(encoding="utf8") + "\nRelated: `src/new.py`\n", encoding="utf8")
        view = self.run_entry("resume")
        old = next(x for x in view["related_file_changes"] if x["path"] == "src/merge.py")
        self.assertEqual(old["possible_move_to"], ["src/new.py"])
        self.assertEqual(next(x for x in view["related_files"] if x["path"] == "src/new.py")["comparison"], "uncomparable")
        (self.root / ".agent-state/tasks/current/resume-index.json").write_text("{broken", encoding="utf8")
        view = self.run_entry("resume", expected=1)
        self.assertEqual(view["checkpoint"], "invalid")
        self.assertIn("task_plan.md", view["sections"])

    def test_checkpoint_detects_record_changed_during_capture(self):
        import importlib.util
        from unittest.mock import patch
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location("resume_conflict_fixture", SCRIPTS / "current_task_snapshot.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            def mutate(_root):
                plan = self.root / "task_plan.md"
                plan.write_text(plan.read_text(encoding="utf8") + "\nuser edit\n", encoding="utf8")
                return {"status": "unavailable"}
            with patch.object(module, "_git_status", side_effect=mutate):
                with self.assertRaisesRegex(ValueError, "changed during checkpoint"):
                    module.save_resume_checkpoint(self.root)
            self.assertIn("user edit", (self.root / "task_plan.md").read_text(encoding="utf8"))
            self.assertFalse((self.root / ".agent-state/tasks/current/resume-index.json").exists())
        finally:
            sys.path.remove(str(SCRIPTS))

    def test_records_replaced_only_by_user_not_checkpoint(self):
        before={p:p.read_bytes() for p in self.root.glob('*.md')}
        self.run_entry("checkpoint"); self.run_entry("resume")
        self.assertEqual(before,{p:p.read_bytes() for p in self.root.glob('*.md')})

    def test_missing_incompatible_identity_and_read_only_resume(self):
        self.assertEqual(self.run_entry("resume", expected=1)["checkpoint"], "missing")
        self.run_entry("checkpoint")
        index = self.root / ".agent-state/tasks/current/resume-index.json"
        before = index.read_bytes()
        self.run_entry("resume")
        self.assertEqual(index.read_bytes(), before)
        mismatch = subprocess.run([sys.executable, str(SCRIPTS / "current_task_snapshot.py"), "resume", "--root", str(self.root), "--task-id", "unrelated"], capture_output=True, text=True, encoding="utf8", env={**os.environ, "PYTHONUTF8": "1"})
        self.assertEqual(mismatch.returncode, 1)
        self.assertEqual(json.loads(mismatch.stdout)["sections"], {})
        value = json.loads(before)
        value["version"] = 999
        index.write_text(json.dumps(value), encoding="utf8")
        self.assertEqual(self.run_entry("resume", expected=1)["checkpoint"], "incompatible-version")
        value["version"] = 1
        value["project"] = "unrelated workspace"
        index.write_text(json.dumps(value), encoding="utf8")
        result = self.run_entry("resume", expected=1)
        self.assertEqual(result["checkpoint"], "identity-mismatch")
        self.assertEqual(result["sections"], {})
        selected = self.run_entry("resume", selector=True, expected=1)
        self.assertFalse(selected["inputs"]["used_active_task_routing"])
        self.assertEqual(selected["resume_view"]["sections"], {})

    def test_file_classifications_and_git_unavailable(self):
        plan = self.root / "task_plan.md"
        plan.write_text(plan.read_text(encoding="utf8") + "\n- `src/future.py`\n", encoding="utf8")
        self.run_entry("checkpoint")
        (self.root / "src/future.py").write_text("new", encoding="utf8")
        (self.root / "src/merge.py").write_text("modified", encoding="utf8")
        (self.root / "proof.json").unlink()
        view = self.run_entry("resume")
        states = {item["path"]: item["comparison"] for item in view["related_files"]}
        self.assertEqual(states["src/future.py"], "added")
        self.assertEqual(states["src/merge.py"], "modified")
        self.assertEqual(states["proof.json"], "deleted")
        self.assertEqual(view["git_availability"], "unavailable")

if __name__ == "__main__": unittest.main()

