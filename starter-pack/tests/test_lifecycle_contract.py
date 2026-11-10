"""Lifecycle decisions use the current task, not old notes or unknown states."""
import sys
import json
import importlib.util
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "project/.agents/scripts"
sys.path.insert(0, str(SCRIPTS))
from current_task_snapshot import continuation_decision, is_continuable_active_task, load_current_task_snapshot


class LifecycleContractTests(unittest.TestCase):
    def snapshot(self, state, *, history=""):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "task_plan.md").write_text("# Plan\n- Active task id: t1\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n- Active task id: t1\n", encoding="utf-8")
            line = f"- Lifecycle state: {state}\n" if state is not None else ""
            (root / "progress.md").write_text("# Progress\n## Current Status\n- Active task id: t1\n" + line + history, encoding="utf-8")
            return load_current_task_snapshot(root)

    def test_unknown_and_missing_are_not_active(self):
        for state in ("complete", "unknown", None):
            with self.subTest(state=state):
                snap = self.snapshot(state)
                self.assertFalse(is_continuable_active_task(snap))
                decision = continuation_decision(snap, requested=True)
                self.assertFalse(decision["continue_current_task"])
                self.assertIn(decision["reason"], {"lifecycle-invalid", "lifecycle-missing"})

    def test_current_state_is_not_replaced_by_history(self):
        snap = self.snapshot(None, history="\n## Historical\n- Lifecycle state: in_progress\n")
        self.assertIsNone(snap.lifecycle_state)
        self.assertFalse(is_continuable_active_task(snap))

    def test_missing_current_task_id_is_not_filled_from_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "task_plan.md").write_text("# Plan\n- Active task id: old\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n- Active task id: old\n", encoding="utf-8")
            (root / "progress.md").write_text("# Progress\n## Current Status\n- Lifecycle state: in_progress\n\n## Historical\n- Active task id: old\n", encoding="utf-8")
            snap = load_current_task_snapshot(root)
            self.assertEqual(snap.source_status, "partial")
            self.assertFalse(is_continuable_active_task(snap))

    def test_closeout_does_not_replace_unknown_lifecycle_with_other_status(self):
        spec = importlib.util.spec_from_file_location("lifecycle_closeout", SCRIPTS / "validate-task-closeout.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        progress = "# Progress\n## Current Status\n- Lifecycle state: complete\n- Status: in_progress\n- Archive status: archive-ready\n"
        check = module.active_lifecycle_closeout_check(progress, require_closeout_state=True)
        self.assertEqual(check["status"], "fail")
        self.assertEqual(check["lifecycle_state"], "complete")

    def test_terminal_pause_and_task_mismatch(self):
        for state in ("completed", "submitted", "archived", "cancelled", "deferred", "blocked"):
            with self.subTest(state=state):
                self.assertFalse(is_continuable_active_task(self.snapshot(state)))
        self.assertTrue(is_continuable_active_task(self.snapshot("in_progress")))
        self.assertFalse(continuation_decision(self.snapshot("in_progress"), requested=True, task_id="t2")["continue_current_task"])

    def test_completed_task_requires_explicit_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "task_plan.md").write_text("# Plan\n- Active task id: t1\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n- Active task id: t1\n", encoding="utf-8")
            progress = root / "progress.md"
            def state(value):
                progress.write_text(f"# Progress\n## Current Status\n- Active task id: t1\n- Lifecycle state: {value}\n", encoding="utf-8")
            def run(*args):
                return subprocess.run([sys.executable, str(SCRIPTS / "current_task_snapshot.py"), *args, "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
            state("completed")
            self.assertEqual(run("checkpoint").returncode, 0)
            self.assertNotEqual(run("resume").returncode, 0)
            state("cancelled")
            self.assertNotEqual(run("checkpoint").returncode, 0)
            state("in_progress")
            before = (root / ".agent-state/tasks/current/resume-index.json").read_bytes()
            resumed = run("resume")
            self.assertNotEqual(resumed.returncode, 0)
            self.assertEqual(json.loads(resumed.stdout)["checkpoint"], "reopen-required")
            selected = subprocess.run([sys.executable, str(SCRIPTS / "context-select.py"), "--root", str(root), "--use-active-task"], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(selected.returncode, 0)
            self.assertFalse(json.loads(selected.stdout)["inputs"]["continuation"]["continue_current_task"])
            self.assertNotEqual(run("checkpoint").returncode, 0)
            self.assertNotEqual(run("checkpoint", "--reopen", "--task-id", "t2").returncode, 0)
            self.assertEqual((root / ".agent-state/tasks/current/resume-index.json").read_bytes(), before)
            self.assertEqual(run("checkpoint", "--reopen", "--task-id", "t1").returncode, 0)
            self.assertEqual(run("resume").returncode, 0)

    def test_active_can_be_paused_cancelled_or_completed(self):
        for next_state in ("deferred", "cancelled", "completed"):
            with self.subTest(next_state=next_state), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "task_plan.md").write_text("# Plan\n- Active task id: t1\n", encoding="utf-8")
                (root / "findings.md").write_text("# Findings\n- Active task id: t1\n", encoding="utf-8")
                progress = root / "progress.md"
                command = [sys.executable, str(SCRIPTS / "current_task_snapshot.py")]
                for value in ("in_progress", next_state):
                    progress.write_text(f"# Progress\n## Current Status\n- Active task id: t1\n- Lifecycle state: {value}\n", encoding="utf-8")
                    result = subprocess.run(command + ["checkpoint", "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                resumed = subprocess.run(command + ["resume", "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
                self.assertNotEqual(resumed.returncode, 0)
                self.assertEqual(json.loads(resumed.stdout)["continuation"]["reason"], "lifecycle-not-continuable")

    def test_existing_version_one_checkpoint_remains_read_only_and_usable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "task_plan.md").write_text("# Plan\n- Active task id: t1\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n- Active task id: t1\n", encoding="utf-8")
            (root / "progress.md").write_text("# Progress\n## Current Status\n- Active task id: t1\n- Lifecycle state: in_progress\n", encoding="utf-8")
            command = [sys.executable, str(SCRIPTS / "current_task_snapshot.py")]
            self.assertEqual(subprocess.run(command + ["checkpoint", "--root", str(root)], capture_output=True).returncode, 0)
            index = root / ".agent-state/tasks/current/resume-index.json"
            value = json.loads(index.read_text(encoding="utf-8"))
            del value["lifecycle_state"]
            index.write_text(json.dumps(value), encoding="utf-8")
            before = index.read_bytes()
            result = subprocess.run(command + ["resume", "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(index.read_bytes(), before)
            plan = root / "task_plan.md"
            plan.write_text(plan.read_text(encoding="utf-8") + "\n- Changed requirement; review explicitly.\n", encoding="utf-8")
            changed = subprocess.run(command + ["resume", "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(changed.returncode, 0)
            self.assertEqual(json.loads(changed.stdout)["checkpoint"], "legacy-records-require-review")
            self.assertEqual(index.read_bytes(), before)
            value["lifecycle_state"] = []
            index.write_text(json.dumps(value), encoding="utf-8")
            damaged = subprocess.run(command + ["resume", "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(damaged.returncode, 0)
            self.assertEqual(json.loads(damaged.stdout)["checkpoint"], "invalid")

    def test_checkpoint_refuses_index_change_during_capture(self):
        import current_task_snapshot as module
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "task_plan.md").write_text("# Plan\n- Active task id: t1\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n- Active task id: t1\n", encoding="utf-8")
            progress = root / "progress.md"
            progress.write_text("# Progress\n## Current Status\n- Active task id: t1\n- Lifecycle state: in_progress\n", encoding="utf-8")
            module.save_resume_checkpoint(root)
            index = root / ".agent-state/tasks/current/resume-index.json"
            progress.write_text(progress.read_text(encoding="utf-8") + "- Next Action: inspect\n", encoding="utf-8")
            def mutate(_root):
                index.write_text('{"external": "edit"}', encoding="utf-8")
                return {"status": "unavailable"}
            with patch.object(module, "_git_status", side_effect=mutate):
                with self.assertRaisesRegex(ValueError, "checkpoint index changed concurrently"):
                    module.save_resume_checkpoint(root)
            self.assertEqual(index.read_text(encoding="utf-8"), '{"external": "edit"}')

    def test_unchanged_checkpoint_rechecks_concurrent_record_edit(self):
        import current_task_snapshot as module
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "task_plan.md").write_text("# Plan\n- Active task id: t1\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n- Active task id: t1\n", encoding="utf-8")
            progress = root / "progress.md"
            progress.write_text("# Progress\n## Current Status\n- Active task id: t1\n- Lifecycle state: in_progress\n", encoding="utf-8")
            with patch.object(module, "_git_status", return_value={"status": "unavailable"}):
                module.save_resume_checkpoint(root)
            def mutate(_root):
                progress.write_text(progress.read_text(encoding="utf-8") + "- Next Action: external edit\n", encoding="utf-8")
                return {"status": "unavailable"}
            with patch.object(module, "_git_status", side_effect=mutate):
                with self.assertRaisesRegex(ValueError, "task records changed during checkpoint"):
                    module.save_resume_checkpoint(root)


if __name__ == "__main__":
    unittest.main()
