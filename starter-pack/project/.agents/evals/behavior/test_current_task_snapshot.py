#!/usr/bin/env python3
"""Deterministic contract tests for the read-only current-task snapshot."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = PROJECT_ROOT / ".agents" / "scripts"
LOCAL_FULL_PLANNING_HOOK = SCRIPTS / "planning-hook.py"
SOURCE_FULL_PLANNING_HOOK = PROJECT_ROOT / "../profiles/full/project/.agents/scripts/planning-hook.py"
FULL_PLANNING_HOOK = (
    LOCAL_FULL_PLANNING_HOOK if LOCAL_FULL_PLANNING_HOOK.is_file() else SOURCE_FULL_PLANNING_HOOK
)
FULL_PLANNING_HOOK_AVAILABLE = FULL_PLANNING_HOOK.is_file()
sys.path.insert(0, str(SCRIPTS))

from current_task_snapshot import is_continuable_active_task, load_current_task_snapshot  # noqa: E402


def tree_digest(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def load_planning_hook() -> object:
    spec = importlib.util.spec_from_file_location("planning_hook_snapshot_contract", FULL_PLANNING_HOOK.resolve())
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load planning hook")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def valid_state(root: Path, *, task_id: str = "example-task") -> None:
    write(
        root / "task_plan.md",
        f"""# Task Plan

## Active Task Snapshot

- Active task id: `{task_id}`

## Workflow Routing

| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
""",
    )
    write(
        root / "progress.md",
        f"""# Progress

## Current Status

- Active task id: `{task_id}`
- Lifecycle state: `verifying`
- Next Action: run snapshot contract tests
""",
    )
    write(
        root / "findings.md",
        f"""# Findings

## Active Task

- Active task id: `{task_id}`
""",
    )


class CurrentTaskSnapshotTests(unittest.TestCase):
    def test_valid_snapshot_is_complete_and_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            before = tree_digest(root)

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("complete", snapshot.source_status)
            self.assertEqual("example-task", snapshot.task_id)
            self.assertEqual("verifying", snapshot.lifecycle_state)
            self.assertEqual("high", snapshot.risk_tier)
            self.assertEqual("cross-package", snapshot.impact_scope)
            self.assertEqual("run snapshot contract tests", snapshot.next_action)
            self.assertEqual({"task_plan.md", "progress.md", "findings.md"}, set(snapshot.source_digests))
            self.assertEqual(before, tree_digest(root))

    def test_missing_root_file_is_partial_without_creating_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            (root / "findings.md").unlink()
            before = tree_digest(root)

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("partial", snapshot.source_status)
            self.assertEqual("example-task", snapshot.task_id)
            self.assertNotIn("findings.md", snapshot.source_digests)
            self.assertFalse((root / ".agent-state").exists())
            self.assertFalse((root / ".agents").exists())
            self.assertEqual(before, tree_digest(root))

    def test_placeholder_task_ids_do_not_become_active_task_ids(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root, task_id="optional / 待填写")

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("partial", snapshot.source_status)
            self.assertIsNone(snapshot.task_id)

    def test_missing_id_in_a_present_source_is_partial(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(root / "findings.md", "# Findings\n\n## Active Task\n\n- Status: current\n")

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("partial", snapshot.source_status)
            self.assertEqual("example-task", snapshot.task_id)

    def test_reboot_facts_active_task_in_findings_is_a_complete_state_source(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(root / "findings.md", "# Findings\n\n## Reboot Facts\n\n- Active task: `example-task`\n")

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("complete", snapshot.source_status)
            self.assertEqual("example-task", snapshot.task_id)

    def test_contradictory_ids_return_partial_without_inventing_an_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(
                root / "progress.md",
                "# Progress\n\n## Current Status\n\n- Active task id: `other-task`\n- Lifecycle state: `verifying`\n- Next Action: reconcile state\n",
            )

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("partial", snapshot.source_status)
            self.assertIsNone(snapshot.task_id)
            self.assertEqual("verifying", snapshot.lifecycle_state)

    def test_oversized_source_is_partial_and_digest_is_bounded_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            findings = root / "findings.md"
            findings.write_text(findings.read_text(encoding="utf-8") + "x" * 2048, encoding="utf-8")
            before = tree_digest(root)

            snapshot = load_current_task_snapshot(root, max_bytes=256)

            self.assertEqual("partial", snapshot.source_status)
            self.assertIn("findings.md", snapshot.source_digests)
            self.assertEqual(hashlib.sha256(findings.read_bytes()[:256]).hexdigest(), snapshot.source_digests["findings.md"])
            self.assertEqual(before, tree_digest(root))

    def test_review_only_record_remains_read_only_and_does_not_hide_task_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(
                root / "progress.md",
                "# Progress\n\n## Current Status\n\n- Active task id: `example-task`\n- Lifecycle state: `verifying`\n- Next Action: return assessment\n\n## Review / Audit Boundary\n\n| item | value |\n|---|---|\n| Mode | review-only |\n",
            )
            before = tree_digest(root)

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("complete", snapshot.source_status)
            self.assertEqual("example-task", snapshot.task_id)
            self.assertEqual("return assessment", snapshot.next_action)
            self.assertEqual(before, tree_digest(root))

    def test_missing_optional_routing_fields_do_not_invalidate_a_complete_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(root / "task_plan.md", "# Task Plan\n\n- Active task id: `example-task`\n")

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("complete", snapshot.source_status)
            self.assertEqual("example-task", snapshot.task_id)
            self.assertIsNone(snapshot.risk_tier)
            self.assertIsNone(snapshot.impact_scope)

    def test_in_progress_complete_snapshot_is_continuable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(
                root / "progress.md",
                "# Progress\n\n## Current Status\n\n- Active task id: `example-task`\n- Lifecycle state: `in_progress`\n- Next Action: keep going\n",
            )

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("complete", snapshot.source_status)
            self.assertTrue(is_continuable_active_task(snapshot))

    def test_terminal_lifecycles_are_not_continuable(self) -> None:
        for lifecycle in ("archived", "submitted", "cancelled"):
            with self.subTest(lifecycle=lifecycle), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                valid_state(root)
                write(
                    root / "progress.md",
                    f"# Progress\n\n## Current Status\n\n- Active task id: `example-task`\n- Lifecycle state: `{lifecycle}`\n- Next Action: stop\n",
                )
                snapshot = load_current_task_snapshot(root)
                self.assertEqual("complete", snapshot.source_status)
                self.assertFalse(is_continuable_active_task(snapshot))

    def test_incomplete_source_is_not_continuable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            (root / "findings.md").unlink()

            snapshot = load_current_task_snapshot(root)

            self.assertEqual("partial", snapshot.source_status)
            self.assertFalse(is_continuable_active_task(snapshot))

    @unittest.skipUnless(FULL_PLANNING_HOOK_AVAILABLE, "full-profile planning hook is not installed")
    def test_full_planning_hook_reads_the_shared_snapshot_on_an_active_task(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            hook = load_planning_hook()
            before = tree_digest(root)

            post_bash = hook.event_message("post-bash", root)
            context = hook.active_context(root)

            self.assertIn("Bash 已执行", post_bash)
            self.assertIn("Next: run snapshot contract tests", context)
            self.assertNotIn("Required:", context)
            self.assertNotIn("Reminder:", context)
            self.assertEqual(before, tree_digest(root))

    @unittest.skipUnless(FULL_PLANNING_HOOK_AVAILABLE, "full-profile planning hook is not installed")
    def test_full_planning_hook_skips_archived_task(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(
                root / "progress.md",
                "# Progress\n\n## Current Status\n\n- Active task id: `example-task`\n- Lifecycle state: `archived`\n- Next Action: ignore me\n",
            )
            hook = load_planning_hook()

            context = hook.active_context(root)
            complete, message = hook.completion_status(root)
            post_bash = hook.event_message("post-bash", root)

            self.assertEqual("", context)
            self.assertTrue(complete)
            self.assertIn("Terminal lifecycle", message)
            self.assertEqual("", post_bash)

    @unittest.skipUnless(FULL_PLANNING_HOOK_AVAILABLE, "full-profile planning hook is not installed")
    def test_full_planning_hook_does_not_claim_completion_from_partial_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            valid_state(root)
            write(
                root / "task_plan.md",
                """# Task Plan

## Task

- completed current task

## Current phase

- complete

- [x] final verification

## Active Task Snapshot

- Active task id: `example-task`
""",
            )
            (root / "findings.md").unlink()
            hook = load_planning_hook()

            complete, message = hook.completion_status(root)
            context = hook.active_context(root)

        self.assertFalse(complete)
        self.assertIn("source state is partial", message)
        self.assertIn("source state is partial", context)

    @unittest.skipUnless(FULL_PLANNING_HOOK_AVAILABLE, "full-profile planning hook is not installed")
    def test_full_stop_without_root_state_is_silent_but_exposes_internal_telemetry(self) -> None:
        """A clean default Stop must not add a no-active-task message tax."""

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            result = subprocess.run(
                [sys.executable, str(FULL_PLANNING_HOOK), "stop", str(root)],
                input="{}\n",
                text=True,
                capture_output=True,
                env={
                    **os.environ,
                    "CODEX_WORKFLOW_HOOK_TELEMETRY": "1",
                    "PYTHONPATH": str(SCRIPTS) + os.pathsep + os.environ.get("PYTHONPATH", ""),
                },
                check=False,
            )
        payload = json.loads(result.stdout)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertNotIn("systemMessage", payload)
        self.assertEqual(0, payload["_workflow_telemetry"]["state_bytes_read"])


if __name__ == "__main__":
    unittest.main()
