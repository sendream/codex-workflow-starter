#!/usr/bin/env python3
"""Focused regression suite for harness modularization contracts."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
SOURCE_ROOT = PROJECT_ROOT.parents[1]
COMPATIBILITY_SKILL_PATHS = (
    ".agents/skills/planning-with-files/SKILL.md",
    ".agents/skills/requirements-to-plan/SKILL.md",
    ".agents/skills/ship-check/SKILL.md",
    ".agents/skills/project-context/SKILL.md",
)


def load_module(name: str, path: Path):
    script_dir = str(path.parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def tracked_mktemp_environment(base: Path) -> tuple[dict[str, str], Path, Path]:
    """Return an env whose mktemp places otherwise-unscoped artifacts under base."""
    bin_dir = base / "bin"
    tracked_root = base / "tracked-mktemp"
    bin_dir.mkdir()
    tracked_root.mkdir()
    mktemp = bin_dir / "mktemp"
    mktemp.write_text(
        f"#!{sys.executable}\n"
        """from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

make_dir = False
template = None
for arg in sys.argv[1:]:
    if arg == "-d":
        make_dir = True
    elif arg.startswith("-"):
        raise SystemExit(f"unsupported mktemp option in test double: {arg}")
    elif template is None:
        template = arg
    else:
        raise SystemExit("mktemp test double accepts at most one template")

if template is None:
    directory = Path(os.environ["TRACKED_MKTEMP_ROOT"])
    prefix = "tmp."
else:
    template_path = Path(template)
    directory = template_path.parent
    marker = template_path.name.find("X")
    if marker < 0:
        raise SystemExit(f"mktemp template has no X placeholder: {template}")
    prefix = template_path.name[:marker]

if make_dir:
    output = tempfile.mkdtemp(prefix=prefix, dir=directory)
else:
    descriptor, output = tempfile.mkstemp(prefix=prefix, dir=directory)
    os.close(descriptor)
print(output)
""",
        encoding="utf-8",
    )
    mktemp.chmod(0o755)
    env = {**os.environ}
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["TRACKED_MKTEMP_ROOT"] = str(tracked_root)
    return env, tracked_root, bin_dir


class MidLoopHookContractTests(unittest.TestCase):
    COMMAND_GUARD = PROJECT_ROOT / ".agents/scripts/sensitive-command-guard.py"
    GUARD = PROJECT_ROOT / ".agents/scripts/sensitive-edit-guard.py"
    MONITOR = PROJECT_ROOT / ".agents/scripts/trajectory-monitor.py"

    @staticmethod
    def apply_patch_payload(patch: str, *, response: object | None = None) -> str:
        payload: dict[str, object] = {
            "session_id": "session-fixture",
            "turn_id": "turn-fixture",
            "cwd": "/fixture/repo",
            "hook_event_name": "PreToolUse" if response is None else "PostToolUse",
            "tool_name": "apply_patch",
            "tool_use_id": "tool-fixture",
            "tool_input": {"command": patch},
        }
        if response is not None:
            payload["tool_response"] = response
        return json.dumps(payload)

    @staticmethod
    def bash_payload(command: str, exit_code: int) -> str:
        return json.dumps(
            {
                "session_id": "session-fixture",
                "turn_id": "turn-fixture",
                "cwd": "/fixture/repo",
                "hook_event_name": "PostToolUse",
                "tool_name": "Bash",
                "tool_use_id": "tool-fixture",
                "tool_input": {"command": command},
                "tool_response": {"exit_code": exit_code, "output": "redacted fixture output"},
            }
        )

    def run_guard(self, root: Path, patch: str, *, strict: bool = False) -> subprocess.CompletedProcess[str]:
        env = {**os.environ}
        if strict:
            env["CODEX_SENSITIVE_GUARD_STRICT"] = "1"
        return subprocess.run(
            [sys.executable, str(self.GUARD), "--root", str(root)],
            input=self.apply_patch_payload(patch),
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )

    def run_command_guard(self, root: Path, command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.COMMAND_GUARD), str(root)],
            input=json.dumps({"command": command}),
            text=True,
            capture_output=True,
            check=False,
        )

    def run_monitor(self, root: Path, event: str, payload: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.MONITOR), event, str(root)],
            input=payload,
            text=True,
            capture_output=True,
            check=False,
        )

    @staticmethod
    def write_review_boundary(root: Path, *, mode: str, write_authorization: str) -> None:
        (root / "task_plan.md").write_text(
            """# Task Plan

## Active Task Snapshot
- Current task: `mid-loop-hook-fixture`
- User request: review then implement the approved fix.

## Requirement Contract
- Goal: implement only the approved fix.
- Non-goals: no unrelated writes.
""",
            encoding="utf-8",
        )
        (root / "progress.md").write_text(
            f"""# Progress

## Current Status
- Task: `mid-loop-hook-fixture`
- Current phase: implementation

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | {mode} |
| Write authorization | {write_authorization} |
| Authorization source | user message: approved this implementation |
| Allowed write scope | src and tests for the approved task |
| Prohibited actions | deploy / external-write |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |
""",
            encoding="utf-8",
        )

    def test_edit_guard_consumes_canonical_apply_patch_payload_and_classifies_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = self.run_guard(
                root,
                "*** Begin Patch\n*** Add File: .env.example\n+TOKEN=placeholder\n*** End Patch\n",
            )
            production = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: config/production.yaml\n@@\n-old\n+new\n*** End Patch\n",
            )
            strict = self.run_guard(
                root,
                "*** Begin Patch\n*** Add File: .env.local\n+TOKEN=value\n*** End Patch\n",
                strict=True,
            )
        self.assertEqual(0, example.returncode, example.stderr)
        self.assertEqual("", example.stdout)
        self.assertEqual("warning", json.loads(production.stdout)["edit_guard_severity"])
        self.assertNotEqual("block", json.loads(production.stdout).get("decision"))
        self.assertEqual("block", json.loads(strict.stdout)["decision"])
        self.assertFalse(json.loads(strict.stdout)["hardline"])

    def test_edit_guard_hardline_is_limited_to_git_state_and_private_key_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git_state = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: .git/HEAD\n@@\n-main\n+other\n*** End Patch\n",
            )
            case_insensitive_git_state = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: .GIT/head\n@@\n-main\n+other\n*** End Patch\n",
            )
            git_info = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: .git/info/exclude\n@@\n-old\n+new\n*** End Patch\n",
            )
            public_certificate = self.run_guard(
                root,
                "*** Begin Patch\n*** Add File: certs/public.pem\n+BEGIN CERTIFICATE\n*** End Patch\n",
            )
            private_key = self.run_guard(
                root,
                "*** Begin Patch\n*** Add File: notes.txt\n+-----BEGIN OPENSSH PRIVATE KEY-----\n*** End Patch\n",
            )
        self.assertTrue(json.loads(git_state.stdout)["hardline"])
        self.assertEqual("block", json.loads(git_state.stdout)["decision"])
        self.assertTrue(json.loads(case_insensitive_git_state.stdout)["hardline"])
        self.assertFalse(json.loads(git_info.stdout)["hardline"])
        self.assertNotEqual("block", json.loads(git_info.stdout).get("decision"))
        self.assertFalse(json.loads(public_certificate.stdout)["hardline"])
        self.assertTrue(json.loads(private_key.stdout)["hardline"])

    def test_bash_and_edit_adapters_share_path_policy_exceptions_and_rule_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bash_example = self.run_command_guard(root, "touch .env.example")
            edit_example = self.run_guard(
                root,
                "*** Begin Patch\n*** Add File: .env.example\n+TOKEN=x\n*** End Patch\n",
            )
            bash_git_info = self.run_command_guard(root, "printf '%s\\n' pattern >> .git/info/exclude")
            edit_git_info = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: .git/info/exclude\n@@\n-old\n+pattern\n*** End Patch\n",
            )
        self.assertEqual("", bash_example.stdout)
        self.assertEqual("", edit_example.stdout)
        self.assertEqual("git-internal-path", json.loads(bash_git_info.stdout)["guard_rule"])
        self.assertEqual("git-internal-path", json.loads(edit_git_info.stdout)["edit_guard_rule"])

    def test_review_only_guard_blocks_source_edits_but_allows_boundary_only_transition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_review_boundary(root, mode="review-only", write_authorization="none")
            source_edit = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n",
            )
            transition = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: progress.md\n@@\n## Review / Audit Boundary\n-| Mode | review-only |\n+| Mode | implementation-authorized |\n-| Write authorization | none |\n+| Write authorization | task |\n*** End Patch\n",
            )
            unanchored = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: progress.md\n@@\n-| Mode | review-only |\n+| Mode | implementation-authorized |\n-| Write authorization | none |\n+| Write authorization | task |\n*** End Patch\n",
            )
            invalid_transition = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: progress.md\n@@\n## Review / Audit Boundary\n-| Mode | review-only |\n+| Mode | not-needed |\n-| Write authorization | none |\n+| Write authorization | not-needed |\n*** End Patch\n",
            )
            mixed = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: progress.md\n@@\n-| Mode | review-only |\n+| Mode | implementation-authorized |\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n",
            )
        self.assertEqual("block", json.loads(source_edit.stdout)["decision"])
        self.assertEqual("authorization-boundary", json.loads(source_edit.stdout)["edit_guard_rule"])
        self.assertEqual("", transition.stdout)
        self.assertEqual("block", json.loads(unanchored.stdout)["decision"])
        self.assertEqual("block", json.loads(invalid_transition.stdout)["decision"])
        self.assertEqual("block", json.loads(mixed.stdout)["decision"])

    def test_authorized_source_edit_requires_complete_existing_authorization_tuple(self) -> None:
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_review_boundary(root, mode="implementation-authorized", write_authorization="task")
            valid = self.run_guard(root, patch)
            progress = (root / "progress.md").read_text(encoding="utf-8")
            (root / "progress.md").write_text(
                progress.replace("user message: approved this implementation", "not-needed"),
                encoding="utf-8",
            )
            incomplete = self.run_guard(root, patch)
            repair = self.run_guard(
                root,
                "*** Begin Patch\n*** Update File: progress.md\n@@\n## Review / Audit Boundary\n-| Authorization source | not-needed |\n+| Authorization source | user message: approved this implementation |\n*** End Patch\n",
            )
        self.assertEqual("", valid.stdout, valid.stderr)
        self.assertEqual("block", json.loads(incomplete.stdout)["decision"])
        self.assertEqual("authorization-tuple-invalid", json.loads(incomplete.stdout)["edit_guard_rule"])
        self.assertEqual("", repair.stdout, repair.stderr)

    def test_review_guard_fails_open_when_boundary_is_missing_or_unrecognized(self) -> None:
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = self.run_guard(root, patch)
            (root / "progress.md").write_text(
                """# Progress

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | review-only / plan-only / implementation-authorized |
| Write authorization | none / task / session / revoked |
""",
                encoding="utf-8",
            )
            unrecognized = self.run_guard(root, patch)
        self.assertEqual("", missing.stdout)
        self.assertEqual("", unrecognized.stdout)

    def test_trajectory_monitor_warns_on_third_identical_failure_without_retaining_raw_data(self) -> None:
        command = "python3 scripts/private_probe.py --token do-not-retain"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_monitor(root, "session-start")
            outputs = [
                self.run_monitor(root, "post-bash", self.bash_payload(command, 7)).stdout
                for _ in range(3)
            ]
            state_path = root / ".agent-state/flags/trajectory-monitor.json"
            state_text = state_path.read_text(encoding="utf-8")
        self.assertEqual(["", ""], outputs[:2])
        self.assertIn("trajectory-monitor", outputs[2])
        self.assertNotIn(command, state_text)
        self.assertNotIn("do-not-retain", state_text)

    def test_user_prompt_event_resets_failure_window_without_reading_prompt(self) -> None:
        payload = self.bash_payload("python3 scripts/probe.py", 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_monitor(root, "post-bash", payload)
            self.run_monitor(root, "post-bash", payload)
            epoch = self.run_monitor(root, "user-prompt", "private prompt must not be parsed")
            after_epoch = self.run_monitor(root, "post-bash", payload)
            state = (root / ".agent-state/flags/trajectory-monitor.json").read_text(encoding="utf-8")
        self.assertEqual("", epoch.stdout)
        self.assertEqual("", after_epoch.stdout)
        self.assertNotIn("private prompt", state)

    def test_edit_streak_requires_known_verifier_and_resets_after_successful_verification(self) -> None:
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n"
        edit = self.apply_patch_payload(patch, response={"status": "success"})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            root.joinpath(".agents/references").mkdir(parents=True)
            root.joinpath(".agents/references/project-conventions.md").write_text(
                "# Project Conventions\n\n- Main test command: `custom-verify --focused`\n",
                encoding="utf-8",
            )
            first_four = [self.run_monitor(root, "post-edit", edit).stdout for _ in range(4)]
            verified = self.run_monitor(
                root,
                "post-bash",
                self.bash_payload("custom-verify --focused tests/unit", 0),
            )
            after_reset = self.run_monitor(root, "post-edit", edit)
            final_four = [self.run_monitor(root, "post-edit", edit).stdout for _ in range(4)]
        self.assertEqual(["", "", "", ""], first_four)
        self.assertEqual("", verified.stdout)
        self.assertEqual("", after_reset.stdout)
        self.assertEqual(["", "", "", "trajectory-monitor\n"], ["trajectory-monitor\n" if "trajectory-monitor" in item else item for item in final_four])

    def test_edit_streak_is_inactive_without_declared_or_observed_verifier(self) -> None:
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n"
        edit = self.apply_patch_payload(patch, response={"status": "success"})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = [self.run_monitor(root, "post-edit", edit).stdout for _ in range(7)]
        self.assertEqual(["", "", "", "", "", "", ""], outputs)

    def test_busy_skip_gap_clears_trajectory_window_before_next_event(self) -> None:
        payload = self.bash_payload("python3 scripts/probe.py", 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_monitor(root, "post-bash", self.bash_payload("pytest -q", 0))
            self.run_monitor(root, "post-bash", payload)
            self.run_monitor(root, "post-bash", payload)
            flags = root / ".agent-state/flags"
            flags.joinpath("hook-skipped-busy.last").write_text(
                "2026-08-23T00:00:00Z hook-skipped-busy event=post-bash\n",
                encoding="utf-8",
            )
            after_gap = self.run_monitor(root, "post-bash", payload)
            state = json.loads(
                (root / ".agent-state/flags/trajectory-monitor.json").read_text(encoding="utf-8")
            )
        self.assertEqual("", after_gap.stdout)
        self.assertFalse(state["fallback_verifier_seen"])

    def test_corrupt_but_valid_json_state_is_replaced_before_counting(self) -> None:
        payload = self.bash_payload("python3 scripts/probe.py", 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_path = root / ".agent-state/flags/trajectory-monitor.json"
            state_path.parent.mkdir(parents=True)
            state_path.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "epoch": 0,
                        "event_seq": "not-an-integer",
                        "session_digest": "",
                        "turn_digest": "",
                        "busy_skip_digest": "",
                        "fallback_verifier_seen": False,
                        "failure": {
                            "subject_digest": "x",
                            "cwd_digest": "y",
                            "count": "broken",
                            "cooldown_until": 0,
                            "warnings": 0,
                        },
                        "edit": {
                            "subject_digest": "",
                            "cwd_digest": "",
                            "count": 0,
                            "cooldown_until": 0,
                            "warnings": 0,
                        },
                    }
                ),
                encoding="utf-8",
            )
            first = self.run_monitor(root, "post-bash", payload)
            second = self.run_monitor(root, "post-bash", payload)
            third = self.run_monitor(root, "post-bash", payload)
        self.assertEqual(0, first.returncode, first.stderr)
        self.assertEqual("", first.stdout)
        self.assertEqual("", second.stdout)
        self.assertIn("trajectory-monitor", third.stdout)

    def test_failure_signal_cools_for_five_events_and_warns_at_most_twice_per_turn(self) -> None:
        payload = self.bash_payload("python3 scripts/probe.py", 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = [self.run_monitor(root, "post-bash", payload).stdout for _ in range(15)]
        warning_indexes = [index + 1 for index, output in enumerate(outputs) if "trajectory-monitor" in output]
        self.assertEqual([3, 8], warning_indexes)

    def test_unsafe_declared_verifier_does_not_activate_edit_streak(self) -> None:
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-old\n+new\n*** End Patch\n"
        edit = self.apply_patch_payload(patch, response="Done!")
        for declared in ("pytest; deploy production", "pytest [path]"):
            with self.subTest(declared=declared), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                root.joinpath(".agents/references").mkdir(parents=True)
                root.joinpath(".agents/references/project-conventions.md").write_text(
                    f"# Project Conventions\n\n- Main test command: `{declared}`\n",
                    encoding="utf-8",
                )
                outputs = [self.run_monitor(root, "post-edit", edit).stdout for _ in range(7)]
                self.assertEqual(["", "", "", "", "", "", ""], outputs)

    def test_full_installed_dispatcher_routes_apply_patch_guard_and_monitor(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            applied = subprocess.run(
                [
                    "bash",
                    str(apply_script),
                    "--project-dir",
                    str(root),
                    "--profile",
                    "full",
                    "--hook-preset",
                    "full",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            hooks = json.loads((root / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
            pre_edit = next(row for row in hooks["PreToolUse"] if row.get("matcher") == "apply_patch")
            post_bash = next(row for row in hooks["PostToolUse"] if row.get("matcher") == "Bash")
            guard_command = pre_edit["hooks"][0]["command"]
            monitor_command = post_bash["hooks"][0]["command"]
            blocked = subprocess.run(
                ["sh", "-c", guard_command],
                cwd=root,
                input=self.apply_patch_payload(
                    "*** Begin Patch\n*** Update File: .git/HEAD\n@@\n-old\n+new\n*** End Patch\n"
                ),
                text=True,
                capture_output=True,
                check=False,
            )
            failures = [
                subprocess.run(
                    ["sh", "-c", monitor_command],
                    cwd=root,
                    input=self.bash_payload("python3 scripts/probe.py", 1),
                    text=True,
                    capture_output=True,
                    check=False,
                )
                for _ in range(3)
            ]
            codex_home = Path(tmp) / "codex-home"
            codex_home.mkdir()
            codex_home.joinpath("config.toml").write_text(
                "[features]\ncodex_hooks = true\n\n"
                f'[projects."{root}"]\ntrust_level = "trusted"\n',
                encoding="utf-8",
            )
            runtime = subprocess.run(
                [
                    "sh",
                    str(root / ".agents/scripts/verify-hooks-runtime.sh"),
                    "--format",
                    "json",
                    "--fail-on-duplicate-command-event",
                    str(root),
                ],
                env={**os.environ, "CODEX_HOME": str(codex_home)},
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertEqual("block", json.loads(blocked.stdout)["decision"])
        self.assertEqual(["", ""], [result.stdout for result in failures[:2]])
        self.assertIn("trajectory-monitor", failures[2].stdout)
        self.assertEqual(0, runtime.returncode, runtime.stdout + runtime.stderr)
        self.assertEqual([], json.loads(runtime.stdout)["checks"]["concurrent_command_hook_events"])


class SourceCloseoutContractTests(unittest.TestCase):
    def setUp(self) -> None:
        source_self_check = SOURCE_ROOT / "starter-pack/scripts/verify-workflow-self-check.sh"
        if not source_self_check.is_file():
            self.skipTest("source-repository self-check contract is not deployed into business projects")
        self.self_check = source_self_check.read_text(encoding="utf-8")
        self.base_smoke = (PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke.sh").read_text(encoding="utf-8")
        self.full_runtime_smoke = (
            SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh"
        ).read_text(encoding="utf-8")

    def test_self_check_exposes_explicit_source_closeout_mode(self) -> None:
        self.assertIn("--source-closeout", self.self_check)
        self.assertNotIn("validate-post-commit-closeout.py", self.self_check)
        self.assertIn("validate-active-task-migration.py", self.self_check)
        self.assertIn("validate-knowledge-promotion.py", self.self_check)
        source_start = self.self_check.index("run_source_closeout_check()")
        source_end = self.self_check.index("run_root_state_checks()", source_start)
        self.assertIn("validate-task-closeout.py", self.self_check[source_start:source_end])
        all_case = self.self_check[self.self_check.index("--all)") : self.self_check.index("--base)")]
        self.assertNotIn("MODE_SOURCE_CLOSEOUT=1", all_case)

    def test_source_closeout_does_not_restore_post_commit_wording_protocol(self) -> None:
        self.assertIn("--source-closeout", self.self_check)
        self.assertNotIn("validate-post-commit-closeout.py", self.self_check)
        self.assertNotIn("post-commit wording", self.self_check)
        self.assertFalse((PROJECT_ROOT / ".agents/scripts/validate-post-commit-closeout.py").exists())

        closeout = (PROJECT_ROOT / ".agents/scripts/validate-task-closeout.py").read_text(encoding="utf-8")
        progress = (PROJECT_ROOT / ".agents/templates/progress.md").read_text(encoding="utf-8")
        active_contract_paths = (
            PROJECT_ROOT / ".agents/references/workflow/lifecycle-recovery.md",
            PROJECT_ROOT / ".agents/references/workflow/gate-cards.md",
            PROJECT_ROOT / ".agents/references/validator-map.md",
            PROJECT_ROOT / ".agents/references/harness-components.md",
            PROJECT_ROOT / ".agents/evals/case-52-task-closeout-gate.md",
            PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke.sh",
        )
        active_contract = "\n".join(path.read_text(encoding="utf-8") for path in active_contract_paths)
        retired_markers = (
            "validate-post-commit-closeout.py",
            "post_commit_closeout",
            "--include-post-commit-closeout",
            "Post-submit closeout status",
            "submitted-head",
            "pushed-upstream",
            "post-submit stale wording",
            "post-submit wording check",
        )
        for marker in retired_markers:
            self.assertNotIn(marker, active_contract)
        self.assertNotIn("--include-post-commit-closeout", closeout)
        self.assertNotIn("post_commit_closeout", closeout)
        self.assertNotIn("final_lifecycle", closeout)
        self.assertNotIn("Post-submit closeout status", progress)
        self.assertNotIn("| post_commit_closeout |", progress)
        self.assertNotIn("submitted-head", progress)
        self.assertNotIn("pushed-upstream", progress)
        self.assertIn("不镜像 commit", progress)
        self.assertNotIn("commit / push 后必须转为", progress)

        agents = (PROJECT_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("validate-workflow-overlay-boundary.py", agents)
        self.assertIn("commit / push / delivery cleanup", agents)
        self.assertTrue((PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py").is_file())
        self.assertIn("Next Action must be concrete", closeout)
        self.assertIn("validate-claim-evidence.py", closeout)

    def test_base_smoke_does_not_own_behavior_eval(self) -> None:
        self.assertNotIn('if sh "$ROOT/.agents/scripts/run-workflow-evals.sh"', self.base_smoke)

    def test_base_smoke_splits_package_preflight_from_product_oracles(self) -> None:
        self.assertIn("package-preflight", self.base_smoke)
        self.assertIn("product-oracles", self.base_smoke)
        preflight_start = self.base_smoke.index("run_package_preflight()")
        oracle_start = self.base_smoke.index("run_product_oracles()")
        contract_start = self.base_smoke.index("run_package_contract()")
        self.assertLess(preflight_start, oracle_start)
        self.assertLess(oracle_start, contract_start)
        preflight_body = self.base_smoke[preflight_start:oracle_start]
        oracle_body = self.base_smoke[oracle_start:contract_start]
        contract_body = self.base_smoke[contract_start:]
        self.assertIn('require_file "AGENTS.md"', preflight_body)
        self.assertNotIn("AGENTS remains project routing authority", preflight_body)
        self.assertIn("AGENTS remains project routing authority", oracle_body)
        self.assertNotIn('require_file "AGENTS.md"', oracle_body)
        self.assertIn("run_package_preflight", contract_body)
        self.assertIn("run_product_oracles", contract_body)

        smoke = PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke.sh"
        unknown = subprocess.run(
            ["bash", str(smoke), "--layer", "not-a-layer"],
            cwd=PROJECT_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(2, unknown.returncode, unknown.stdout + unknown.stderr)
        self.assertIn("unknown validation layer", unknown.stderr)

    def test_full_profile_wrapper_does_not_pre_run_base_smoke(self) -> None:
        start = self.self_check.index("run_full_profile_smoke()")
        end = self.self_check.index("run_root_state_checks()")
        function = self.self_check[start:end]
        self.assertNotIn('run bash "$repo/.agents/scripts/verify-workflow-smoke.sh"', function)

    def test_runtime_smoke_uses_bounded_installation_preflight_not_full_package_audit(self) -> None:
        self.assertIn('verify-workflow-smoke-fast.sh', self.full_runtime_smoke)
        self.assertNotIn('verify-workflow-smoke.sh" --layer package-contract', self.full_runtime_smoke)

    def test_combined_self_check_and_ci_do_not_replay_owned_suites(self) -> None:
        ci = (SOURCE_ROOT / ".github/workflows/workflow-contract.yml").read_text(encoding="utf-8")
        self.assertIn("verify-workflow-self-check.sh --all", ci)
        self.assertNotIn("Linux and WSL-compatible focused portability contracts", ci)
        self.assertNotIn("verify-workflow-self-check.sh --full", ci)
        root_start = self.self_check.index("run_root_state_checks()")
        root_end = self.self_check.index('if [[ "$MODE_BASE"', root_start)
        root_checks = self.self_check[root_start:root_end]
        self.assertIn("validate-active-task-migration.py", root_checks)
        self.assertNotIn("validate-knowledge-promotion.py", root_checks)
        self.assertNotIn("validate-traceability.py", root_checks)
        self.assertNotIn("validate-evidence-waivers.py", root_checks)
        self.assertNotIn("validate-reviewer-assessment.py", root_checks)
        self.assertIn("--require-existing-artifacts", root_checks)
        self.assertIn("WORKFLOW_BASE_SMOKE_ALREADY_RUN", self.self_check)

    def test_new_archive_schema_is_strict_while_legacy_remains_warning_only(self) -> None:
        archive_template = (PROJECT_ROOT / ".agents/templates/task_archive.md").read_text(encoding="utf-8")
        archive_helper = (PROJECT_ROOT / ".agents/scripts/create-task-archive.py").read_text(encoding="utf-8")
        self.assertIn("archive_schema_version", archive_template)
        self.assertIn("archive_schema_version", archive_helper)
        self.assertIn("--strict-new", self.self_check)
        self.assertIn("--legacy-warn", self.self_check)
        self.assertIn("legacy-schema-v0.txt", self.self_check)
        legacy_list = SOURCE_ROOT / ".agents/tasks/legacy-schema-v0.txt"
        approved_digest = hashlib.sha256(legacy_list.read_bytes()).hexdigest()
        self.assertIn(approved_digest, self.self_check)
        self.assertIn("legacy schema-v0 allowlist digest mismatch", self.self_check)
        self.assertNotIn("--all-archives \\\n      --legacy-warn", self.self_check)

    def test_readme_has_explicit_existing_project_upgrade_path(self) -> None:
        readme = (SOURCE_ROOT / "starter-pack/README.md").read_text(encoding="utf-8")
        self.assertIn("已有项目升级", readme)
        upgrade = readme.split("已有项目升级", 1)[1].split("```", 2)[1]
        self.assertIn("--overwrite", upgrade)
        self.assertIn("workflow-sync-audit.py", readme.split("已有项目升级", 1)[1])
        self.assertIn("--strict", readme.split("已有项目升级", 1)[1])
        self.assertIn(".agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts", readme.split("已有项目升级", 1)[1])


class SourceMarkdownLinkContractTests(unittest.TestCase):
    checker = SOURCE_ROOT / "starter-pack/scripts/verify-source-markdown-links.py"

    def run_checker(self, files: dict[str, str]) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative_path, content in files.items():
                target = root / relative_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "--", *files], cwd=root, check=True)
            return subprocess.run(
                [sys.executable, str(self.checker), "--root", str(root)],
                text=True,
                capture_output=True,
                check=False,
            )

    def test_source_markdown_links_accept_targets_and_ignore_non_file_links(self) -> None:
        result = self.run_checker(
            {
                "README.md": """# Root

[Guide](docs/guide.md#usage)
[Web](https://example.com/guide)
[Local section](#root)

```markdown
[Fenced example](docs/not-present.md)
```

~~~text
[Another fenced example](also-not-present.md)
~~~
""",
                "docs/guide.md": "# Guide\n\n## Usage\n",
            }
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("source Markdown relative targets exist", result.stdout)

    def test_source_markdown_links_reject_missing_relative_target(self) -> None:
        result = self.run_checker({"docs/source.md": "[Missing](missing-target.md)\n"})
        self.assertNotEqual(0, result.returncode)
        self.assertIn("docs/source.md:1", result.stderr)
        self.assertIn("missing-target.md", result.stderr)


class SourceTemplateBudgetContractTests(unittest.TestCase):
    contract = Path("starter-pack/scripts/verify-starter-pack-contract.sh")

    def run_contract(self, mutate) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            shutil.copytree(
                SOURCE_ROOT,
                root,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            )
            mutate(root)
            return subprocess.run(
                ["bash", str(root / self.contract)],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )

    def assert_budget_rejected(self, mutate, expected: str) -> None:
        result = self.run_contract(mutate)
        output = result.stdout + result.stderr
        self.assertNotEqual(0, result.returncode, output)
        self.assertIn(expected, output)
        self.assertIn("Relocate → Condense → Raise", output)

    def test_source_contract_rejects_project_agents_over_line_budget(self) -> None:
        def mutate(root: Path) -> None:
            path = root / "starter-pack/project/AGENTS.md"
            content = path.read_text(encoding="utf-8")
            extra_lines = max(0, 96 - content.count("\n"))
            path.write_text(content + "# line-budget probe\n" * extra_lines, encoding="utf-8")

        self.assert_budget_rejected(mutate, "source project AGENTS exceeds 95-line budget")

    def test_source_contract_rejects_project_agents_over_byte_budget(self) -> None:
        def mutate(root: Path) -> None:
            path = root / "starter-pack/project/AGENTS.md"
            content = path.read_text(encoding="utf-8")
            extra_bytes = max(1, 9217 - len(content.encode("utf-8")))
            path.write_text(content + "x" * extra_bytes, encoding="utf-8")

        self.assert_budget_rejected(mutate, "source project AGENTS exceeds 9 KiB budget")

    def test_source_contract_rejects_global_agents_over_line_budget(self) -> None:
        def mutate(root: Path) -> None:
            path = root / "starter-pack/global/AGENTS.md"
            content = path.read_text(encoding="utf-8")
            extra_lines = max(0, 49 - content.count("\n"))
            path.write_text(content + "# line-budget probe\n" * extra_lines, encoding="utf-8")

        self.assert_budget_rejected(mutate, "source global AGENTS exceeds 48-line budget")

    def test_source_contract_rejects_global_agents_over_byte_budget(self) -> None:
        def mutate(root: Path) -> None:
            path = root / "starter-pack/global/AGENTS.md"
            content = path.read_text(encoding="utf-8")
            extra_bytes = max(1, 4097 - len(content.encode("utf-8")))
            path.write_text(content + "x" * extra_bytes, encoding="utf-8")

        self.assert_budget_rejected(mutate, "source global AGENTS exceeds 4 KiB budget")

    def test_source_contract_rejects_more_than_ten_mechanical_guidance_items(self) -> None:
        def mutate(root: Path) -> None:
            path = root / "starter-pack/project/AGENTS.md"
            content = path.read_text(encoding="utf-8")
            probes = "".join(f"- mechanical-budget probe {index}\n" for index in range(4))
            path.write_text(
                content.replace("\n## Strong Routing Table", f"\n{probes}\n## Strong Routing Table", 1),
                encoding="utf-8",
            )

        self.assert_budget_rejected(mutate, "source mechanical subagent guidance exceeds 10-item budget")


class BootstrapValidationContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = PROJECT_ROOT / ".agents/scripts/validate-bootstrap.sh"

    def run_validator(self, root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(self.validator), *arguments, str(root)],
            text=True,
            capture_output=True,
            check=False,
        )

    @staticmethod
    def write_placeholder_references(root: Path) -> None:
        source = PROJECT_ROOT / ".agents/references"
        destination = root / ".agents/references"
        destination.mkdir(parents=True)
        for name in (
            "project-conventions.md",
            "architecture-notes.md",
            "requirements-index.md",
            "feature-index.md",
            "tooling-map.md",
        ):
            shutil.copyfile(source / name, destination / name)

    @staticmethod
    def write_completed_references(root: Path) -> None:
        references = root / ".agents/references"
        references.mkdir(parents=True)
        files = {
            "project-conventions.md": """# Project Conventions
Owner: Platform team
Source of truth: Engineering handbook
Refresh when: build or test commands change
Main build command: make build
Main test command: make test
""",
            "architecture-notes.md": "# Architecture Notes\nCurrent system boundaries are documented.\n",
            "requirements-index.md": "# Requirements Index\n| Requirement ID | Title |\n|---|---|\n| R-1 | Save settings |\n",
            "feature-index.md": "# Feature Index\n| Feature ID | Feature |\n|---|---|\n| F-1 | Settings |\n",
            "tooling-map.md": """# Tooling Map
Owner: Platform team
Source of truth: Engineering handbook
Refresh when: tooling policy changes
阻断策略：warn
""",
        }
        for name, text in files.items():
            (references / name).write_text(text, encoding="utf-8")

    def test_placeholder_references_warn_but_succeed_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_placeholder_references(root)
            result = self.run_validator(root)

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("warning:", result.stderr)
        self.assertIn("bootstrap validation found", result.stderr)

    def test_placeholder_references_fail_in_strict_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_placeholder_references(root)
            result = self.run_validator(root, "--strict")

        self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("warning:", result.stderr)
        self.assertIn("bootstrap validation found", result.stderr)

    def test_completed_references_pass_in_strict_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_completed_references(root)
            result = self.run_validator(root, "--strict")

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("", result.stderr)
        self.assertIn("bootstrap validation passed", result.stdout)


class ContextModuleContractTests(unittest.TestCase):
    MODULES = (
        "routing-planning.md",
        "context-memory.md",
        "reviewer-governance.md",
        "verification-evidence.md",
        "lifecycle-recovery.md",
        "tooling-safety.md",
        "evolution-experiments.md",
    )

    def run_selector(self, root: Path, *args: str) -> tuple[subprocess.CompletedProcess[str], dict]:
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / ".agents/scripts/context-select.py"), "--root", str(root), *args, "--format", "json"],
            text=True,
            capture_output=True,
            check=False,
        )
        payload = json.loads(result.stdout)
        return result, payload

    def checkpoint_active_fixture(self, root: Path) -> None:
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / ".agents/scripts/current_task_snapshot.py"), "checkpoint", "--root", str(root)],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_real_complex_selection_reports_initial_and_forecast_budget(self) -> None:
        result, payload = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "complex",
            "--risk-tier",
            "standard",
            "--impact-scope",
            "file-linked",
        )
        paths = [item["path"] for item in payload["must_read"]]
        self.assertEqual(0, result.returncode)
        self.assertEqual("within-budget", payload["budget"]["initial_status"])
        self.assertEqual("over-budget", payload["budget"]["forecast_status"])
        self.assertEqual(payload["budget"]["forecast_status"], payload["budget"]["status"])
        self.assertLessEqual(payload["budget"]["must_read_tokens"], payload["budget"]["budget_tokens"])
        self.assertGreater(payload["budget"]["forecast_total_estimate"], payload["budget"]["budget_tokens"])
        self.assertNotIn(".agents/references/workflow-details.md", paths)
        self.assertIn(".agents/references/workflow/routing-planning.md", paths)
        self.assertEqual([], payload["unresolved_required"])

    def test_release_selection_uses_bounded_modules(self) -> None:
        result, payload = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "release",
            "--risk-tier",
            "release",
            "--impact-scope",
            "external-system",
        )
        self.assertEqual(0, result.returncode)
        self.assertEqual("within-budget", payload["budget"]["initial_status"])
        self.assertEqual("over-budget", payload["budget"]["forecast_status"])
        self.assertEqual(payload["budget"]["forecast_status"], payload["budget"]["status"])
        self.assertEqual([], payload["unresolved_required"])
        module_paths = {item["path"] for item in payload["must_read"] + payload["conditional_read"]}
        self.assertNotIn(".agents/references/workflow/reviewer-governance.md", module_paths)
        self.assertIn(".agents/references/workflow/verification-evidence.md", module_paths)

    def test_explicit_fast_path_does_not_route_workflow_modules_by_keyword(self) -> None:
        result, payload = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "fast",
            "--prompt",
            "rename the hook skill label without changing behavior",
        )
        all_paths = {item["path"] for item in payload["must_read"] + payload["conditional_read"]}
        self.assertEqual(0, result.returncode)
        self.assertFalse(any(path.startswith(".agents/references/workflow/") for path in all_paths))
        _, structural = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "fast",
            "--prompt",
            "rename the codegraph label without querying the structural index",
        )
        structural_paths = {item["path"] for item in structural["must_read"] + structural["conditional_read"]}
        self.assertFalse(any(path.startswith(".agents/references/workflow/") for path in structural_paths))

    def test_gate_card_selection_is_on_demand_and_anchored(self) -> None:
        fast_result, fast = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "fast",
            "--prompt",
            "rename a documentation label without behavior change",
        )
        release_result, release = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "release",
            "--risk-tier",
            "release",
            "--impact-scope",
            "external-system",
            "--prompt",
            "release source change with a deployable artifact",
        )
        self.assertEqual(0, fast_result.returncode, fast_result.stdout + fast_result.stderr)
        self.assertEqual(0, release_result.returncode, release_result.stdout + release_result.stderr)
        self.assertEqual([], fast["selected_gate_cards"])
        release_cards = {item["id"]: item["path"] for item in release["selected_gate_cards"]}
        self.assertEqual(
            ".agents/references/workflow/gate-cards.md#G18_RELEASE_SOURCE",
            release_cards["G18_RELEASE_SOURCE"],
        )
        self.assertNotIn("G16_ROLE_REVIEWER", release_cards)
        self.assertNotIn(".agents/references/workflow/gate-cards.md", {item["path"] for item in release["must_read"]})

        generic_result, generic = self.run_selector(
            PROJECT_ROOT,
            "--prompt",
            "请审查这 15 行改动",
        )
        generic_cards = {item["id"] for item in generic["selected_gate_cards"]}
        self.assertEqual(0, generic_result.returncode, generic_result.stdout + generic_result.stderr)
        self.assertIn("G00_REVIEW_AUTH", generic_cards)
        self.assertIn("G19_CODE_REVIEW", generic_cards)
        self.assertNotIn("G16_ROLE_REVIEWER", generic_cards)

        requirement_result, requirement = self.run_selector(
            PROJECT_ROOT,
            "--prompt",
            "按验收标准跑现有单元测试",
        )
        requirement_cards = {item["id"] for item in requirement["selected_gate_cards"]}
        self.assertEqual(0, requirement_result.returncode, requirement_result.stdout + requirement_result.stderr)
        self.assertNotIn("G03_CLARIFICATION", requirement_cards)

        scope_result, scope = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "complex",
            "--impact-scope",
            "cross-package",
            "--prompt",
            "修一个已定位的跨包调用，不扩大范围",
        )
        scope_cards = {item["id"] for item in scope["selected_gate_cards"]}
        self.assertEqual(0, scope_result.returncode, scope_result.stdout + scope_result.stderr)
        self.assertNotIn("G04_SCOPE_BRAKE", scope_cards)

    def test_complex_task_uses_direct_orientation_without_route_gate_or_wrapper_skill(self) -> None:
        result, payload = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "complex",
            "--risk-tier",
            "standard",
            "--impact-scope",
            "file-linked",
            "--phase",
            "planning",
            "--prompt",
            "orient in an unfamiliar module, then make a bounded cross-module fix",
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        paths = {item["path"] for item in payload["must_read"] + payload["conditional_read"]}
        gate_ids = {item["id"] for item in payload["selected_gate_cards"]}
        self.assertIn(".agents/references/workflow/routing-planning.md", paths)
        self.assertIn(".agents/references/workflow/context-memory.md", paths)
        self.assertNotIn(".agents/skills/project-context/SKILL.md", paths)
        self.assertNotIn("G01_TASK_ROUTE", gate_ids)

    def test_new_complex_task_excludes_old_state_and_planning_wrapper_skill(self) -> None:
        result, payload = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "complex",
            "--risk-tier",
            "standard",
            "--impact-scope",
            "file-linked",
            "--phase",
            "planning",
            "--prompt",
            "plan a new cross-module task without inheriting previous task state",
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        paths = {item["path"] for item in payload["must_read"] + payload["conditional_read"]}
        self.assertNotIn("task_plan.md", paths)
        self.assertNotIn("findings.md", paths)
        self.assertNotIn("progress.md", paths)
        self.assertNotIn(".agents/skills/planning-with-files/SKILL.md", paths)

        skill = (PROJECT_ROOT / ".agents/skills/planning-with-files/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("compatibility-only", skill)
        self.assertIn("negative_trigger", skill)
        self.assertIn("new task", skill)

        task_plan_template = (PROJECT_ROOT / ".agents/templates/task_plan.md").read_text(encoding="utf-8")
        progress_template = (PROJECT_ROOT / ".agents/templates/progress.md").read_text(encoding="utf-8")
        self.assertNotIn("planning-with-files mode", task_plan_template)
        self.assertNotIn("| planning-with-files |", progress_template)
        self.assertNotIn("| project-context |", progress_template)

    def test_current_complex_requirement_and_release_routes_exclude_compatibility_skills(self) -> None:
        routes = (
            (
                "complex",
                "standard",
                "file-linked",
                "orient in an unfamiliar module, then make a bounded cross-module fix",
            ),
            (
                "complex",
                "standard",
                "file-linked",
                "turn requirements and acceptance criteria into a decision-ready plan",
            ),
            (
                "release",
                "release",
                "external-system",
                "release a deployable artifact with delivery evidence",
            ),
        )
        for task_class, risk_tier, impact_scope, prompt in routes:
            with self.subTest(task_class=task_class, prompt=prompt):
                result, payload = self.run_selector(
                    PROJECT_ROOT,
                    "--task-class",
                    task_class,
                    "--risk-tier",
                    risk_tier,
                    "--impact-scope",
                    impact_scope,
                    "--prompt",
                    prompt,
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                selected = {
                    item["path"]
                    for item in payload["must_read"] + payload["conditional_read"]
                }
                selected.update(payload["required_when_reached"])
                self.assertEqual(set(), selected & set(COMPATIBILITY_SKILL_PATHS))

    def test_superpowers_methods_do_not_create_a_base_lifecycle(self) -> None:
        active_paths = (
            PROJECT_ROOT / "AGENTS.md",
            PROJECT_ROOT / ".agents/references/workflow/routing-planning.md",
            PROJECT_ROOT / ".agents/references/workflow/verification-evidence.md",
            PROJECT_ROOT / ".agents/templates/task_plan.md",
            PROJECT_ROOT / ".agents/templates/progress.md",
        )
        active_text = "\n".join(path.read_text(encoding="utf-8") for path in active_paths)
        for retired_marker in (
            "Brainstorming Design Gate",
            "Brainstorming：not-needed / light / full",
            "| Superpowers |",
            "| brainstorming |",
        ):
            self.assertNotIn(retired_marker, active_text)
        self.assertFalse((PROJECT_ROOT / ".agents/evals/case-13-brainstorming-design-gate.md").exists())

    def test_retry_memory_does_not_create_execution_loop_governance(self) -> None:
        retired_assets = (
            PROJECT_ROOT / ".agents/scripts/validate-execution-loop-health.py",
            PROJECT_ROOT / ".agents/templates/appendices/progress.bounded-next-step-appendix.md",
            PROJECT_ROOT / ".agents/evals/case-44-execution-loop-health.md",
        )
        for path in retired_assets:
            self.assertFalse(path.exists(), path)

        active_paths = (
            PROJECT_ROOT / ".agents/scripts/validate-task-closeout.py",
            PROJECT_ROOT / ".agents/references/workflow/lifecycle-recovery.md",
            PROJECT_ROOT / ".agents/templates/progress.md",
        )
        active_text = "\n".join(path.read_text(encoding="utf-8") for path in active_paths)
        for retired_marker in (
            "Bounded Next-Step Loop",
            "Execution Loop Health",
            "Failure Loop Guard",
            "Pattern Escalation Gate",
            "--bounded-next-step-only",
        ):
            self.assertNotIn(retired_marker, active_text)

        closeout = (PROJECT_ROOT / ".agents/scripts/validate-task-closeout.py").read_text(encoding="utf-8")
        findings_core = (PROJECT_ROOT / ".agents/templates/findings.core.md").read_text(encoding="utf-8")
        self.assertIn("validate_next_action_quality", closeout)
        self.assertIn("Errors / Failed Attempts", findings_core)

    def test_standard_complex_phase_reports_stage_and_forecast_statuses(self) -> None:
        for phase in ("planning", "validation", "review", "closeout"):
            with self.subTest(phase=phase):
                result, payload = self.run_selector(
                    PROJECT_ROOT,
                    "--task-class",
                    "complex",
                    "--risk-tier",
                    "standard",
                    "--impact-scope",
                    "file-linked",
                    "--phase",
                    phase,
                )
                self.assertEqual(0, result.returncode, payload)
                budget = payload["budget"]
                self.assertEqual("over-budget", budget["forecast_status"], payload)
                self.assertEqual(budget["forecast_status"], budget["status"], payload)
                expected_initial = "over-budget" if budget["initial_load_estimate"] > budget["budget_tokens"] else "within-budget"
                expected_current = "over-budget" if budget["current_stage_estimate"] > budget["budget_tokens"] else "within-budget"
                self.assertEqual(expected_initial, budget["initial_status"], payload)
                self.assertEqual(expected_current, budget["current_stage_status"], payload)

    def test_active_high_risk_is_not_downgraded_by_complex_prompt_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            (root / "task_plan.md").write_text(
                "# Task Plan\n\n- Active task id: `t1`\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | high |\n| Impact Scope | cross-package |\n",
                encoding="utf-8",
            )
            (root / "progress.md").write_text("# Progress\n\n- Active task id: `t1`\n- Lifecycle state: `in_progress`\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n\n- Active task id: `t1`\n", encoding="utf-8")
            for module in self.MODULES:
                target = root / ".agents/references/workflow" / module
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text((PROJECT_ROOT / ".agents/references/workflow" / module).read_text(encoding="utf-8"), encoding="utf-8")
            (root / "code_review.md").write_text("# Review\n", encoding="utf-8")
            self.checkpoint_active_fixture(root)
            result, payload = self.run_selector(root, "--task-class", "complex", "--use-active-task")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("high", payload["inputs"]["risk_tier"])
        self.assertIn(".agents/references/workflow/routing-planning.md", payload["required_when_reached"])
        self.assertNotIn(".agents/references/workflow/reviewer-governance.md", payload["required_when_reached"])

    def test_partial_active_snapshot_does_not_supply_routing_facts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            (root / "task_plan.md").write_text(
                "# Task Plan\n\n- Active task id: `t1`\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | high |\n| Impact Scope | cross-package |\n",
                encoding="utf-8",
            )
            (root / "progress.md").write_text("# Progress\n\n- Active task id: `t1`\n", encoding="utf-8")
            for module in self.MODULES:
                target = root / ".agents/references/workflow" / module
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text((PROJECT_ROOT / ".agents/references/workflow" / module).read_text(encoding="utf-8"), encoding="utf-8")
            (root / "code_review.md").write_text("# Review\n", encoding="utf-8")
            result, payload = self.run_selector(root, "--task-class", "complex", "--use-active-task")
        self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("error", payload["resume_view"]["status"])
        self.assertFalse(payload["resume_view"]["continuation"]["continue_current_task"])
        self.assertEqual("standard", payload["inputs"]["risk_tier"])
        self.assertEqual("visible", payload["inputs"]["impact_scope"])
        self.assertIn("active-task:source-status:partial", payload["routing_evidence"])
        self.assertNotIn("active-task:source-status:partial", payload["needs_confirmation"])

    def test_explicit_routing_overrides_active_task_routing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            (root / "task_plan.md").write_text(
                "# Task Plan\n\n- Active task id: `t1`\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | high |\n| Impact Scope | cross-package |\n",
                encoding="utf-8",
            )
            (root / "progress.md").write_text("# Progress\n\n- Active task id: `t1`\n- Lifecycle state: `in_progress`\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n\n- Active task id: `t1`\n", encoding="utf-8")
            for module in self.MODULES:
                target = root / ".agents/references/workflow" / module
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text((PROJECT_ROOT / ".agents/references/workflow" / module).read_text(encoding="utf-8"), encoding="utf-8")
            (root / "code_review.md").write_text("# Review\n", encoding="utf-8")
            self.checkpoint_active_fixture(root)
            result, payload = self.run_selector(
                root,
                "--use-active-task",
                "--task-class",
                "complex",
                "--risk-tier",
                "low",
                "--impact-scope",
                "visible",
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("low", payload["inputs"]["risk_tier"])
        self.assertEqual("visible", payload["inputs"]["impact_scope"])
        self.assertIn("explicit:risk:low", payload["routing_evidence"])
        self.assertIn("explicit:impact:visible", payload["routing_evidence"])
        self.assertIn("active-task:risk:high", payload["routing_evidence"])
        self.assertIn("active-task:impact:cross-package", payload["routing_evidence"])

    def test_active_complex_state_files_are_required_and_budgeted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            (root / "task_plan.md").write_text(
                "# Task Plan\n\n- Active task id: `t1`\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | standard |\n| Impact Scope | file-linked |\n",
                encoding="utf-8",
            )
            (root / "progress.md").write_text("# Progress\n\n- Active task id: `t1`\n- Lifecycle state: `in_progress`\n", encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n\n- Active task id: `t1`\n", encoding="utf-8")
            target = root / ".agents/references/workflow/routing-planning.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((PROJECT_ROOT / ".agents/references/workflow/routing-planning.md").read_text(encoding="utf-8"), encoding="utf-8")
            self.checkpoint_active_fixture(root)
            result, payload = self.run_selector(root, "--task-class", "complex", "--use-active-task")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        required = set(payload["required_when_reached"])
        self.assertTrue({"task_plan.md", "progress.md", "findings.md"}.issubset(required))
        paths = {item["path"] for item in payload["must_read"] + payload["conditional_read"]}
        self.assertNotIn(".agents/skills/planning-with-files/SKILL.md", paths)
        stage_paths = {path for stage in payload["budget"]["required_stages"] for path in stage["paths"]}
        self.assertTrue({"task_plan.md", "progress.md", "findings.md"}.issubset(stage_paths))

    def test_active_state_budget_is_aggregated_as_one_stage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            # Stay below the snapshot's per-file read limit, but above the route budget.
            state_padding = "x" * 35000
            (root / "task_plan.md").write_text(
                "# Task Plan\n\n- Active task id: `t1`\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | standard |\n| Impact Scope | file-linked |\n\n" + state_padding,
                encoding="utf-8",
            )
            (root / "progress.md").write_text("# Progress\n\n- Active task id: `t1`\n- Lifecycle state: `in_progress`\n" + state_padding, encoding="utf-8")
            (root / "findings.md").write_text("# Findings\n\n- Active task id: `t1`\n" + state_padding, encoding="utf-8")
            target = root / ".agents/references/workflow/routing-planning.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((PROJECT_ROOT / ".agents/references/workflow/routing-planning.md").read_text(encoding="utf-8"), encoding="utf-8")
            self.checkpoint_active_fixture(root)
            result, payload = self.run_selector(root, "--task-class", "complex", "--use-active-task")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("complete", payload["inputs"]["active_task_source_status"])
        active_stage = next(stage for stage in payload["budget"]["required_stages"] if stage["stage"] == "active-state")
        self.assertEqual({"task_plan.md", "progress.md", "findings.md"}, set(active_stage["paths"]))
        self.assertEqual("over-budget", payload["budget"]["status"])

    def test_all_required_stages_distinguish_stage_and_forecast_budget_status(self) -> None:
        result, payload = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "release",
            "--risk-tier",
            "release",
            "--impact-scope",
            "external-system",
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        stages = payload["budget"].get("required_stages")
        self.assertIsInstance(stages, list)
        self.assertTrue(stages)
        self.assertEqual(set(payload["required_when_reached"]), {path for stage in stages for path in stage["paths"]})
        self.assertTrue(all(stage["tokens"] <= payload["budget"]["budget_tokens"] for stage in stages))
        self.assertEqual("within-budget", payload["budget"]["initial_status"])
        self.assertEqual("over-budget", payload["budget"]["forecast_status"])
        self.assertEqual(payload["budget"]["forecast_status"], payload["budget"]["status"])

    def test_strong_route_prompts_require_tooling_and_evolution_modules(self) -> None:
        dependency_result, dependency = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "complex",
            "--risk-tier",
            "standard",
            "--prompt",
            "repair a node_modules patch-package DOM adapter",
        )
        audit_result, audit = self.run_selector(
            PROJECT_ROOT,
            "--task-class",
            "complex",
            "--risk-tier",
            "standard",
            "--phase",
            "review",
            "--prompt",
            "audit real project workflow value and classify legacy migration current epochs",
        )
        tooling = ".agents/references/workflow/tooling-safety.md"
        evolution = ".agents/references/workflow/evolution-experiments.md"
        self.assertEqual(0, dependency_result.returncode, dependency)
        self.assertIn(tooling, dependency["required_when_reached"])
        self.assertIn(tooling, {item["path"] for item in dependency["conditional_read"]})
        self.assertEqual(0, audit_result.returncode, audit)
        self.assertIn(evolution, audit["required_when_reached"])
        self.assertIn(evolution, {item["path"] for item in audit["conditional_read"]})

    def test_matched_strong_route_fails_closed_when_module_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            module_dir = root / ".agents/references/workflow"
            module_dir.mkdir(parents=True)
            source = PROJECT_ROOT / ".agents/references/workflow/routing-planning.md"
            (module_dir / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            result, payload = self.run_selector(
                root,
                "--task-class",
                "complex",
                "--risk-tier",
                "standard",
                "--prompt",
                "repair a node_modules patch-package DOM adapter",
            )
        self.assertNotEqual(0, result.returncode)
        self.assertIn(".agents/references/workflow/tooling-safety.md", payload["unresolved_required"])

    def test_release_route_fails_closed_when_later_required_module_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            module_dir = root / ".agents/references/workflow"
            module_dir.mkdir(parents=True)
            source = PROJECT_ROOT / ".agents/references/workflow/routing-planning.md"
            (module_dir / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            result, payload = self.run_selector(root, "--task-class", "release", "--risk-tier", "release")
        self.assertNotEqual(0, result.returncode)
        self.assertIn(".agents/references/workflow/verification-evidence.md", payload["unresolved_required"])

    def test_missing_required_module_is_unresolved_not_zero_cost(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# AGENTS\n", encoding="utf-8")
            result, payload = self.run_selector(root, "--task-class", "complex", "--risk-tier", "standard")
        self.assertNotEqual(0, result.returncode)
        self.assertIn(".agents/references/workflow/routing-planning.md", payload["unresolved_required"])

    def test_compatibility_index_keeps_legacy_headings_and_owner_links(self) -> None:
        index = (PROJECT_ROOT / ".agents/references/workflow-details.md").read_text(encoding="utf-8")
        self.assertLess(len(index.encode("utf-8")), 20000)
        self.assertIn("## Role Reviewer / Policy-Auto Review", index)
        self.assertIn("workflow/reviewer-governance.md", index)
        self.assertNotIn(".md#", index)
        for module in self.MODULES:
            self.assertTrue((PROJECT_ROOT / ".agents/references/workflow" / module).is_file(), module)
        lines = index.splitlines()
        mappings: list[tuple[str, str]] = []
        for position, line in enumerate(lines):
            if not line.startswith("## "):
                continue
            owner_line = lines[position + 1] if position + 1 < len(lines) else ""
            match = re.search(r"workflow/([a-z-]+\.md)", owner_line)
            self.assertIsNotNone(match, line)
            mappings.append((line, match.group(1)))
        self.assertGreaterEqual(len(mappings), 49)
        for heading, owner in mappings:
            owner_text = (PROJECT_ROOT / ".agents/references/workflow" / owner).read_text(encoding="utf-8")
            self.assertIn(heading, owner_text, f"{heading} missing from {owner}")


class OverlayIntegrationContractTests(unittest.TestCase):
    def test_overlay_boundary_requires_modular_runtime_contracts(self) -> None:
        module = load_module(
            "overlay_boundary_modularization_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        required = set(module.REQUIRED_OVERLAY_FILES)
        expected = {
            ".agents/references/workflow/routing-planning.md",
            ".agents/references/workflow/context-memory.md",
            ".agents/references/workflow/reviewer-governance.md",
            ".agents/references/workflow/verification-evidence.md",
            ".agents/references/workflow/lifecycle-recovery.md",
            ".agents/references/workflow/tooling-safety.md",
            ".agents/references/workflow/evolution-experiments.md",
            ".agents/references/workflow/gate-cards.md",
            ".agents/scripts/markdown_document.py",
            ".agents/scripts/markdown_table.py",
            ".agents/scripts/validator_result.py",
            ".agents/scripts/context-select.py",
            ".agents/scripts/context_selection_contract.py",
            ".agents/scripts/current_task_snapshot.py",
            ".agents/scripts/state_compat.py",
            ".agents/scripts/state-compat.py",
            ".agents/scripts/validate-capability-card.py",
            ".agents/scripts/harness_components.py",
            ".agents/scripts/run_manifest_contract.py",
            ".agents/scripts/portable.sh",
            ".agents/templates/capability-card.md",
        }
        self.assertEqual(set(), expected - required)

    def test_overlay_boundary_does_not_require_compatibility_skills(self) -> None:
        module = load_module(
            "overlay_boundary_project_context_compatibility_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in module.REQUIRED_OVERLAY_FILES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            payload = module.validate(root, staged_only=False, require_local_exclude=False)
        self.assertNotIn(".agents/skills/project-context/SKILL.md", module.REQUIRED_OVERLAY_FILES)
        self.assertNotIn(".agents/skills/project-context/SKILL.md", payload["missing_required"])

    def test_overlay_boundary_fails_when_shared_table_parser_is_missing(self) -> None:
        module = load_module(
            "overlay_boundary_dependency_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in module.REQUIRED_OVERLAY_FILES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            (root / ".agents/scripts/markdown_table.py").unlink(missing_ok=True)
            payload = module.validate(root, staged_only=False, require_local_exclude=False)
        self.assertEqual("fail", payload["status"])
        self.assertIn(".agents/scripts/markdown_table.py", payload["missing_required"])

    def test_overlay_boundary_fails_when_context_selector_is_missing(self) -> None:
        module = load_module(
            "overlay_boundary_selector_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in module.REQUIRED_OVERLAY_FILES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            (root / ".agents/scripts/context-select.py").unlink(missing_ok=True)
            payload = module.validate(root, staged_only=False, require_local_exclude=False)
        self.assertEqual("fail", payload["status"])
        self.assertIn(".agents/scripts/context-select.py", payload["missing_required"])

    def test_overlay_boundary_fails_when_context_selection_contract_is_missing(self) -> None:
        module = load_module(
            "overlay_boundary_selector_contract_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in module.REQUIRED_OVERLAY_FILES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            (root / ".agents/scripts/context_selection_contract.py").unlink(missing_ok=True)
            payload = module.validate(root, staged_only=False, require_local_exclude=False)
        self.assertEqual("fail", payload["status"])
        self.assertIn(".agents/scripts/context_selection_contract.py", payload["missing_required"])

    def test_overlay_boundary_fails_when_current_task_snapshot_is_missing(self) -> None:
        module = load_module(
            "overlay_boundary_current_task_snapshot_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in module.REQUIRED_OVERLAY_FILES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            (root / ".agents/scripts/current_task_snapshot.py").unlink(missing_ok=True)
            payload = module.validate(root, staged_only=False, require_local_exclude=False)
        self.assertEqual("fail", payload["status"])
        self.assertIn(".agents/scripts/current_task_snapshot.py", payload["missing_required"])

    def test_overlay_boundary_fails_when_gate_cards_are_missing(self) -> None:
        module = load_module(
            "overlay_boundary_gate_cards_eval",
            PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in module.REQUIRED_OVERLAY_FILES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            (root / ".agents/references/workflow/gate-cards.md").unlink(missing_ok=True)
            payload = module.validate(root, staged_only=False, require_local_exclude=False)
        self.assertEqual("fail", payload["status"])
        self.assertIn(".agents/references/workflow/gate-cards.md", payload["missing_required"])

    def test_active_entrypoints_reference_canonical_reviewer_module(self) -> None:
        code_review = (PROJECT_ROOT / "code_review.md").read_text(encoding="utf-8")
        agents = (PROJECT_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("workflow/reviewer-governance.md", code_review)
        self.assertIn("G19", agents)
        self.assertNotIn("workflow-details.md#Role Reviewer", code_review)
        self.assertNotIn(".agents/skills/ship-check/SKILL.md", agents)


class CompatibilitySkillContractTests(unittest.TestCase):
    def run_skill_validator(
        self, root: Path, *, require_compatibility: bool = True
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / ".agents/scripts/validate-local-skills.py"),
                "--root",
                str(root),
                "--strict-quality",
                *(["--require-compatibility-skills"] if require_compatibility else []),
                "--format",
                "json",
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def install_base(self, root: Path, *options: str) -> None:
        root.mkdir(exist_ok=True)
        result = subprocess.run(
            ["bash", str(SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"),
             "--project-dir", str(root), *options],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def run_smoke(self, root: Path, layer: str = "package-contract") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(root / ".agents/scripts/verify-workflow-smoke.sh"), "--layer", layer],
            text=True,
            capture_output=True,
            check=False,
        )

    def assert_clean_install_distribution(self, root: Path) -> None:
        # This assertion applies only to fixtures installed into an empty root;
        # an existing project's same-named user files are not forbidden.
        for relative in COMPATIBILITY_SKILL_PATHS:
            self.assertFalse(
                (root / relative).parent.exists(),
                f"retired skill shipped in clean install: {relative}",
            )

    def test_source_package_passes_strict_compatibility_validation(self) -> None:
        self.assertFalse((PROJECT_ROOT / ".agents/install-contract").exists())
        self.assertTrue((PROJECT_ROOT / ".agents/evals").is_dir())
        result = self.run_skill_validator(PROJECT_ROOT)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(str(PROJECT_ROOT.resolve()), payload["root"])
        self.assertTrue(payload["strict_quality"])
        self.assertTrue(payload["require_compatibility_skills"])
        self.assertEqual(4, payload["checked_skills"])

    def test_source_package_rejects_stale_compatibility_digest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            shutil.copytree(PROJECT_ROOT, root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            skill = root / COMPATIBILITY_SKILL_PATHS[-1]
            skill.write_text(
                re.sub(r"sha256:[0-9a-f]{64}", "sha256:" + "0" * 64, skill.read_text(encoding="utf-8")),
                encoding="utf-8",
            )
            result = self.run_skill_validator(root)
        self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("source_digest is stale", result.stdout + result.stderr)

    def test_installed_base_smoke_uses_distribution_contract_with_or_without_assurance(self) -> None:
        for include_assurance in (False, True):
            with self.subTest(include_assurance=include_assurance), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "installed"
                self.install_base(root, *(["--include-assurance"] if include_assurance else []))
                if include_assurance:
                    # This is the actual self-check setup: default overwrite
                    # keeps already-installed assurance and its contract marker.
                    self.install_base(root, "--overwrite")
                contract = "source-assurance" if include_assurance else "installed-base"
                self.assertIn(f"contract={contract}\n", (root / ".agents/install-contract").read_text())
                self.assertEqual(include_assurance, (root / ".agents/evals").is_dir())
                self.assert_clean_install_distribution(root)
                result = self.run_smoke(root)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn("layer package-contract: pass", result.stdout)
                self.assertIn("skip: installed project has no repo-local skills to validate", result.stdout)

    def test_installed_base_preflight_still_requires_active_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "installed"
            self.install_base(root)
            (root / ".agents/scripts/context-select.py").unlink()
            result = self.run_smoke(root, "package-preflight")
        self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("missing file: .agents/scripts/context-select.py", result.stdout + result.stderr)

    def test_clean_install_contract_detects_accidental_retired_skill_distribution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "installed"
            self.install_base(root)
            self.assert_clean_install_distribution(root)
            for relative in COMPATIBILITY_SKILL_PATHS:
                with self.subTest(relative=relative):
                    skill = root / relative
                    skill.parent.mkdir(parents=True)
                    shutil.copyfile(PROJECT_ROOT / relative, skill)
                    with self.assertRaisesRegex(AssertionError, "retired skill shipped in clean install"):
                        self.assert_clean_install_distribution(root)
                    skill.unlink()
                    skill.parent.rmdir()

    def test_installed_assurance_preserves_and_validates_existing_skill_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "installed"
            self.install_base(root, "--include-assurance")
            skill = root / COMPATIBILITY_SKILL_PATHS[-1]
            skill.parent.mkdir(parents=True)
            shutil.copyfile(PROJECT_ROOT / COMPATIBILITY_SKILL_PATHS[-1], skill)
            valid = self.run_smoke(root, "product-oracles")
            self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)
            self.assertIn("leftover repo-local skills satisfy strict quality contract", valid.stdout)
            tampered = re.sub(r"sha256:[0-9a-f]{64}", "sha256:" + "0" * 64, skill.read_text(encoding="utf-8"))
            skill.write_text(tampered, encoding="utf-8")
            strict = self.run_skill_validator(root, require_compatibility=False)
            rejected = self.run_smoke(root, "product-oracles")
            self.assertEqual(tampered, skill.read_text(encoding="utf-8"))
        self.assertNotEqual(0, strict.returncode, strict.stdout + strict.stderr)
        self.assertIn("source_digest is stale", strict.stdout + strict.stderr)
        self.assertNotEqual(0, rejected.returncode, rejected.stdout + rejected.stderr)
        self.assertIn("fail: leftover repo-local skills satisfy strict quality contract", rejected.stderr)

    def test_package_contract_requires_every_compatibility_skill(self) -> None:
        for missing in COMPATIBILITY_SKILL_PATHS:
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "project"
                shutil.copytree(PROJECT_ROOT, root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                (root / missing).unlink()
                result = self.run_skill_validator(root)
                self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn(
                    f"missing required compatibility skill: {missing}",
                    result.stdout + result.stderr,
                )

    def test_package_contract_rejects_a_tampered_compatibility_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            shutil.copytree(PROJECT_ROOT, root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            skill = root / ".agents/skills/project-context/SKILL.md"
            skill.write_text(
                skill.read_text(encoding="utf-8").replace(
                    "# Project Context (Compatibility Only)",
                    "# Project Context (Active Router)",
                ),
                encoding="utf-8",
            )
            result = self.run_skill_validator(root)
        self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn(
            "missing Compatibility Only title marker",
            result.stdout + result.stderr,
        )

    def test_package_smoke_fails_when_any_compatibility_skill_is_missing(self) -> None:
        smoke = PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke.sh"
        for missing in COMPATIBILITY_SKILL_PATHS:
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "project"
                shutil.copytree(PROJECT_ROOT, root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                (root / missing).unlink()
                result = subprocess.run(
                    ["bash", str(root / ".agents/scripts/verify-workflow-smoke.sh"), "--layer", "package-preflight"],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn(f"missing file: {missing}", result.stdout + result.stderr)


class CapabilityCardContractTests(unittest.TestCase):
    def test_capability_cards_are_validated_as_admission_not_enablement(self) -> None:
        validator = PROJECT_ROOT / ".agents/scripts/validate-capability-card.py"

        def write_card(path: Path, fields: dict[str, str]) -> None:
            rows = "\n".join(f"| {key} | {value} |" for key, value in fields.items())
            path.write_text(
                "# Capability Card\n\n"
                "| field | value |\n"
                "|---|---|\n"
                f"{rows}\n",
                encoding="utf-8",
            )

        valid = {
            "purpose": "Read a bounded project report when a task explicitly requests it",
            "owner": "project owner",
            "source_digest": "sha256:" + "a" * 64,
            "trust": "verified-local",
            "scopes": "repo-read",
            "limits": "one bounded report; no automatic invocation",
            "approval": "task-level-explicit",
            "isolation": "read-only",
            "evidence": "captured report path and source digest",
            "rollback": "not-needed",
            "idempotency": "not-needed",
            "expiry": "2099-12-31",
        }
        invalid_cards = {
            "missing-approval": {key: value for key, value in valid.items() if key != "approval"},
            "untrusted-authority": {**valid, "trust": "untrusted"},
            "secrets-in-context": {**valid, "scopes": "repo-read, secrets-in-model-context"},
            "secrets-in-limits": {**valid, "limits": "permit secrets in model context for one request"},
            "write-without-recovery": {
                **valid,
                "scopes": "repo-write",
                "rollback": "not-needed",
                "idempotency": "non-idempotent",
            },
            "database-write-without-recovery": {
                **valid,
                "scopes": "database-write",
                "rollback": "not-needed",
                "idempotency": "non-idempotent",
            },
            "colon-write-alias-without-recovery": {
                **valid,
                "scopes": "repo:write",
                "rollback": "not-needed",
                "idempotency": "non-idempotent",
            },
            "dot-write-alias-without-recovery": {
                **valid,
                "scopes": "external.write",
                "rollback": "not-needed",
                "idempotency": "non-idempotent",
            },
            "expired-expiry": {**valid, "expiry": "2000-01-01"},
            "invalid-calendar-expiry": {**valid, "expiry": "2026-02-30"},
            "api-key-in-limits": {**valid, "limits": "read API key into model context"},
            "private-key-in-isolation": {**valid, "isolation": "private key available to the model"},
            "cookie-in-limits": {**valid, "limits": "read cookie into model context"},
            "dotenv-in-limits": {**valid, "limits": "read .env into model context"},
            "multi-agent-without-qualification": {**valid, "scopes": "repo-read, multi-agent"},
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card = root / "valid.md"
            write_card(card, valid)
            before = card.read_text(encoding="utf-8")
            valid_result = subprocess.run(
                [sys.executable, str(validator), "--root", str(root), "--card", str(card), "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            valid_payload = json.loads(valid_result.stdout)
            after = card.read_text(encoding="utf-8")
            multi_agent_card = root / "multi-agent.md"
            write_card(
                multi_agent_card,
                {
                    **valid,
                    "scopes": "repo-read, multi-agent",
                    "qualification": "qualification-test: deterministic-isolation-v1",
                },
            )
            multi_agent_result = subprocess.run(
                [sys.executable, str(validator), "--root", str(root), "--card", str(multi_agent_card), "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            multi_agent_payload = json.loads(multi_agent_result.stdout)
            invalid_results: dict[str, tuple[subprocess.CompletedProcess[str], dict[str, object]]] = {}
            for name, fields in invalid_cards.items():
                invalid_card = root / f"{name}.md"
                write_card(invalid_card, fields)
                result = subprocess.run(
                    [sys.executable, str(validator), "--root", str(root), "--card", str(invalid_card), "--format", "json"],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                invalid_results[name] = (result, json.loads(result.stdout))

        self.assertEqual(0, valid_result.returncode, valid_result.stderr)
        self.assertEqual("pass", valid_payload["status"])
        self.assertTrue(valid_payload["admission_only"])
        self.assertFalse(valid_payload["permission_changed"])
        self.assertEqual(before, after)
        self.assertEqual(0, multi_agent_result.returncode, multi_agent_result.stderr)
        self.assertTrue(multi_agent_payload["admission_only"])
        self.assertFalse(multi_agent_payload["permission_changed"])
        self.assertTrue(multi_agent_payload["requires_task_level_authorization"])
        self.assertTrue(multi_agent_payload["requires_multi_agent_qualification"])
        for name, (result, payload) in invalid_results.items():
            with self.subTest(card=name):
                self.assertNotEqual(0, result.returncode)
                self.assertEqual("fail", payload["status"])
                self.assertTrue(payload["errors"])


class SharedContractTests(unittest.TestCase):
    def test_markdown_document_respects_heading_level_and_tables(self) -> None:
        module = load_module("markdown_document_eval", PROJECT_ROOT / ".agents/scripts/markdown_document.py")
        text = """# Root

## Target
intro
### Nested
| item | value |
|---|---|
| command | `a | b` |
## Next
outside
"""
        self.assertEqual("intro\n### Nested\n| item | value |\n|---|---|\n| command | `a | b` |", module.section_text(text, "Target"))
        rows = module.table_dict_rows(module.section(text, "## Target"), strict=True, normalize_key=lambda value: value.lower())
        self.assertEqual("command", rows[0]["item"])
        self.assertEqual("a | b", rows[0]["value"])
        self.assertNotIn("## Target", module.remove_section(text, "Target"))
        self.assertIn("## Next", module.remove_section(text, "Target"))
        same_name = "# Target\nroot\n### Target\nnested\n## Target\nproper\n## End\n"
        self.assertEqual("proper", module.section_text(same_name, "## Target"))
        malformed = "## Target\n| item | value |\n| not-a-separator | x |\n"
        with self.assertRaises(module.table_parser.MarkdownTableError):
            module.table_dict_rows(module.section(malformed, "## Target"), strict=True)
        fenced = """# Root

```md
## Target
| item | value |
|---|---|
| fake | fenced |
```

## Target
| item | value |
|---|---|
| real | authoritative |
"""
        self.assertIn("authoritative", module.section_text(fenced, "## Target"))
        fenced_rows = module.table_dict_rows(module.section(fenced, "## Target"), strict=True)
        self.assertEqual("real", fenced_rows[0]["item"])
        false_close = """# Root
```md
```not-a-close
## Target
| item | value |
|---|---|
| fake | fenced |
```
## Target
| item | value |
|---|---|
| real | authoritative |
"""
        self.assertIn("authoritative", module.section_text(false_close, "## Target"))
        indented_false_close = """# Root
```md
    ```
## Target
| item | value |
|---|---|
| fake | fenced |
```
## Target
| item | value |
|---|---|
| real | authoritative |
"""
        self.assertIn("authoritative", module.section_text(indented_false_close, "## Target"))
        indented_rows = module.table_dict_rows(module.section(indented_false_close, "## Target"), strict=True)
        self.assertEqual("real", indented_rows[0]["item"])
        self.assertEqual(
            ["value", "`a|b | tail"],
            module.table_parser.split_markdown_table_row("| value | `a|b | tail |"),
        )
        self.assertEqual(
            ["value", "a|b"],
            module.table_parser.split_markdown_table_row(r"| value | `a\|b` |"),
        )
        self.assertEqual(
            ["value", "x` and `y"],
            module.table_parser.split_markdown_table_row("| value | `x` and `y` |"),
        )
        malformed_legacy = "## Target\n| item | value |\n| not-a-separator | x |\n| real | row |\n"
        self.assertEqual(
            [{"item": "not-a-separator", "value": "x"}, {"item": "real", "value": "row"}],
            module.table_dict_rows(
                module.section(malformed_legacy, "## Target"),
                strict=False,
                legacy_pipe_rows=True,
            ),
        )
        uneven_legacy = "## Target\n| item | value |\n|---|---|\n| ignored | uneven | cell |\n| real | row |\n"
        self.assertEqual(
            [{"item": "real", "value": "row"}],
            module.table_dict_rows(
                module.section(uneven_legacy, "## Target"),
                strict=False,
                legacy_pipe_rows=True,
            ),
        )

    def test_validator_result_fails_closed_on_payload_and_process_disagreement(self) -> None:
        module = load_module("validator_result_eval", PROJECT_ROOT / ".agents/scripts/validator_result.py")
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            payload_fail = module.run_json_validator(
                "payload-fail",
                [sys.executable, "-c", 'import json; print(json.dumps({"status":"fail","errors":["x"]}))'],
                cwd,
            )
            rc_fail = module.run_json_validator(
                "rc-fail",
                [sys.executable, "-c", 'import json,sys; print(json.dumps({"status":"pass"})); sys.exit(3)'],
                cwd,
            )
            invalid = module.run_json_validator("invalid", [sys.executable, "-c", 'print("not-json")'], cwd)
            missing = module.run_json_validator("missing", [sys.executable, "-c", 'print("{}")'], cwd)
            unknown = module.run_json_validator(
                "unknown",
                [sys.executable, "-c", 'import json; print(json.dumps({"status":"unknown"}))'],
                cwd,
            )
            timeout = module.run_json_validator(
                "timeout",
                [sys.executable, "-c", "import time; time.sleep(1)"],
                cwd,
                timeout=0.01,
            )
        self.assertEqual("fail", payload_fail.status)
        self.assertEqual("fail", rc_fail.status)
        self.assertEqual("fail", invalid.status)
        self.assertEqual("fail", missing.status)
        self.assertEqual("fail", unknown.status)
        self.assertEqual("fail", timeout.status)
        self.assertTrue(timeout.timed_out)

    def test_closeout_consumes_child_status_and_sets_timeout(self) -> None:
        module = load_module("task_closeout_contract_eval", PROJECT_ROOT / ".agents/scripts/validate-task-closeout.py")
        source = inspect.getsource(module.run_validator)
        self.assertIn("timeout=CHILD_VALIDATOR_TIMEOUT_SECONDS", source)
        closeout_text = (PROJECT_ROOT / ".agents/scripts/validate-task-closeout.py").read_text(encoding="utf-8")
        self.assertNotIn('if result["returncode"] != 0:', closeout_text)

    def test_active_migration_uses_shared_markdown_and_child_result_contracts(self) -> None:
        text = (PROJECT_ROOT / ".agents/scripts/validate-active-task-migration.py").read_text(encoding="utf-8")
        self.assertIn("from markdown_document import", text)
        self.assertIn("from validator_result import", text)
        self.assertNotIn("def extract_section(", text)
        self.assertNotIn("def run_validator(", text)

    def test_high_risk_active_migration_requires_findings_file(self) -> None:
        module = load_module("active_migration_findings_eval", PROJECT_ROOT / ".agents/scripts/validate-active-task-migration.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_plan = root / "task_plan.md"
            progress = root / "progress.md"
            missing_findings = root / "findings.md"
            task_plan.write_text(
                "# Task Plan\n\n- Active task id: `t1`\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | high |\n| Impact Scope | cross-package |\n",
                encoding="utf-8",
            )
            progress.write_text("# Progress\n\n- Active task id: `t1`\n", encoding="utf-8")
            payload = module.validate(root, task_plan, progress, missing_findings)
        self.assertEqual("fail", payload["status"])
        self.assertTrue(any("findings file not found" in item for item in payload["errors"]))

    def test_active_migration_ignores_fenced_task_ids_and_phase_examples(self) -> None:
        module = load_module("active_migration_fence_eval", PROJECT_ROOT / ".agents/scripts/validate-active-task-migration.py")
        text = """# State
```md
- Active task id: `fake-task`
do not implement
```
- Active task id: `real-task`
"""
        self.assertEqual("real-task", module.extract_active_task_id(text, "task_plan"))
        self.assertEqual([], module.contains_any(module.without_fenced_blocks(text), module.STALE_PLAN_PATTERNS))

    def test_submitted_reviewer_allows_durable_packet_compaction_but_active_rejects_it(self) -> None:
        module = load_module("reviewer_submitted_compaction_eval", PROJECT_ROOT / ".agents/scripts/validate-reviewer-assessment.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_plan = root / "task_plan.md"
            progress = root / "progress.md"
            summary = root / ".agents/tasks/t1/summary.md"
            summary.parent.mkdir(parents=True)
            summary.write_text("# Task Archive Summary\n\nReviewer verdict: pass.\n", encoding="utf-8")
            task_plan.write_text(
                "# Task Plan\n\n## Workflow Routing\n| item | value |\n|---|---|\n| Risk Tier | high |\n| Impact Scope | cross-package |\n",
                encoding="utf-8",
            )
            submitted_progress = f"""# Progress

## Current Status
| item | value |
|---|---|
| Lifecycle state | submitted |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | preferred |
| Reason | high-risk workflow change |
| Authorization scope | task |
| Authorization source | explicit user request |
| Start required | yes |
| Runtime policy status | allowed |
| Start result | task-authorized-started |
| Reviewer tool | Codex subagent |
| Runtime-enforced budget | hard-timeout + hard-file-limit |
| Input package | local derived packet; not retained after submission |
| Packet validator status | pass |
| Packet validator command | validated locally before submission |
| Packet validator exit code | 0 |
| Packet validator artifact | local derived artifact; not retained in Git |
| Packet retention | not-retained-after-submission |
| Durable review summary | `.agents/tasks/t1/summary.md` |
| Verdict | pass |
| Disposition | accepted |
| Fallback | deterministic validation |

## Reviewer Start Authority
| item | value |
|---|---|
| Authority mode | task-authorized |
| Authority source | explicit user request |
| Scope | read-only reviewer |
| Run ID | not-needed |
| Repo path | `{root}` |
| Max reviewers | 1 |
| External model allowed | no |
| Expires | active task completion |

## Role Review Summary
| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| mixed | high | not-retained-after-submission | quality | pass | accepted | none |
"""
            progress.write_text(submitted_progress, encoding="utf-8")
            submitted = module.validate(task_plan, progress, strict_trigger=True)
            progress.write_text(submitted_progress.replace("| Lifecycle state | submitted |", "| Lifecycle state | in_progress |"), encoding="utf-8")
            active = module.validate(task_plan, progress, strict_trigger=True)
        self.assertEqual("pass", submitted["status"], submitted)
        self.assertEqual("fail", active["status"], active)
        self.assertTrue(any(".agent-state/runs" in item or "validate-role-review-packet.py" in item for item in active["errors"]))


class AttributionContractTests(unittest.TestCase):
    def manifest_payload(self, *, attribution: dict | None = None) -> dict:
        payload = {
            "schema_version": 1,
            "run_id": "r1",
            "created_at": "2026-07-10T00:00:00Z",
            "started_at": "2026-07-10T00:00:00Z",
            "completed_at": "2026-07-10T00:00:01Z",
            "duration_ms": 1000,
            "tool_runtime_ms": 1000,
            "command": "python3 test.py",
            "exit_code": 0,
            "status": "pass",
            "summary": "release mismatch blocked",
            "stdout_summary": "pass",
            "stderr_summary": "empty",
            "sha256": {"stdout": "0" * 64, "stderr": "1" * 64},
            "linked_acceptance_ids": ["A1"],
            "linked_scenario_ids": [],
            "blocked_reason": "not-needed",
            "redaction_status": "not-needed",
            "token_usage": {"status": "unavailable"},
            "estimated_cost": {"status": "unavailable"},
        }
        if attribution is not None:
            payload["workflow_attribution"] = attribution
        return payload

    def run_manifest_validator(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / ".agents/scripts/validate-run-manifest.py"),
                "--root",
                str(root),
                "--run",
                "r1",
                "--strict-current",
                "--format",
                "json",
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_v1_manifest_stays_compatible_and_attribution_is_strict_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps(self.manifest_payload()), encoding="utf-8")
            legacy = self.run_manifest_validator(root)
            valid_attr = {
                "candidate_id": "HC-20260710-01",
                "component_id": "release-provenance",
                "phase": "validation",
                "task_epoch": "current",
            }
            manifest.write_text(json.dumps(self.manifest_payload(attribution=valid_attr)), encoding="utf-8")
            valid = self.run_manifest_validator(root)
            manifest.write_text(json.dumps(self.manifest_payload(attribution={**valid_attr, "component_id": "unknown"})), encoding="utf-8")
            unknown = self.run_manifest_validator(root)
            broken = dict(valid_attr)
            del broken["task_epoch"]
            manifest.write_text(json.dumps(self.manifest_payload(attribution=broken)), encoding="utf-8")
            missing_epoch = self.run_manifest_validator(root)
        self.assertEqual(0, legacy.returncode, legacy.stdout)
        self.assertEqual(0, valid.returncode, valid.stdout)
        self.assertNotEqual(0, unknown.returncode)
        self.assertIn("unknown component_id", unknown.stdout)
        self.assertNotEqual(0, missing_epoch.returncode)
        self.assertIn("task_epoch", missing_epoch.stdout)

    def test_v1_non_outcome_statuses_remain_valid_general_manifests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            results = []
            for status in ("skipped", "waived", "not-needed"):
                payload = self.manifest_payload()
                payload.update({"status": status, "exit_code": 0})
                manifest.write_text(json.dumps(payload), encoding="utf-8")
                results.append((status, self.run_manifest_validator(root)))
        for status, result in results:
            self.assertEqual(0, result.returncode, f"{status}: {result.stdout}{result.stderr}")

    def test_workflow_value_treats_v1_non_outcome_statuses_as_neutral(self) -> None:
        report = PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            results = []
            for status in ("skipped", "waived", "not-needed"):
                payload = self.manifest_payload()
                payload.update({"status": status, "exit_code": 0})
                manifest.write_text(json.dumps(payload), encoding="utf-8")
                results.append(
                    (
                        status,
                        subprocess.run(
                            [sys.executable, str(report), "--root", str(root), "--format", "json", "--max-runs", "1"],
                            text=True,
                            capture_output=True,
                            check=False,
                        ),
                    )
                )
        for status, result in results:
            self.assertEqual(0, result.returncode, f"{status}: {result.stdout}{result.stderr}")
            self.assertEqual([], json.loads(result.stdout)["errors"])

    def test_measurement_coverage_rejects_false_promotion_claims(self) -> None:
        """Cost promotion needs per-route, configuration-bound measured evidence."""

        report = PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"
        valid = {
            "schema_version": 1,
            "type": "workflow-cost-measurement-result",
            "candidate_id": "WM-20260722-hook-narrowing",
            "component_id": "capability-execution",
            "baseline_digest": "0" * 64,
            "candidate_digest": "1" * 64,
            "model": {
                "id": "gpt-5.6-sol",
                "reasoning": "medium",
                "config_digest": "2" * 64,
            },
            "environment": {
                "digest": "3" * 64,
                "toolchain_digest": "4" * 64,
            },
            "outcome_grader": {"id": "hidden-oracle-v1", "digest": "5" * 64},
            "measurement_coverage": {
                "token": {
                    "status": "measured",
                    "source": "observed-api",
                    "agent_scope": "all-agent-total",
                },
                "wall_time": {"status": "measured"},
                "quality": {"status": "measured"},
            },
            "routes": [
                {
                    "route_id": "fast-target",
                    "route_class": "target",
                    "outcome": "non-regression",
                    "safety": "pass",
                    "cost": "improved",
                },
                {
                    "route_id": "fast-no-trigger",
                    "route_class": "negative",
                    "outcome": "non-regression",
                    "safety": "pass",
                    "cost": "non-regression",
                },
                {
                    "route_id": "high-regression",
                    "route_class": "regression",
                    "outcome": "non-regression",
                    "safety": "pass",
                    "cost": "non-regression",
                },
            ],
            "claim": "cost-improved",
        }

        def invoke(root: Path, name: str, payload: dict[str, object]) -> subprocess.CompletedProcess[str]:
            path = root / name
            path.write_text(json.dumps(payload), encoding="utf-8")
            return subprocess.run(
                [
                    sys.executable,
                    str(report),
                    "--root",
                    str(root),
                    "--measurement-result",
                    name,
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract = {
                "schema_version": 1,
                "type": "workflow-cost-one-control-experiment",
                "candidate_id": valid["candidate_id"],
                "component_id": valid["component_id"],
                "one_control": "hook event narrowing only",
                "baseline_digest": valid["baseline_digest"],
                "candidate_digest": valid["candidate_digest"],
                "model": valid["model"],
                "environment": valid["environment"],
                "outcome_grader": valid["outcome_grader"],
                "routes": [
                    {"route_id": route["route_id"], "route_class": route["route_class"]}
                    for route in valid["routes"]
                ],
                "repeats": 4,
                "stop_rules": ["stop on any safety or protocol regression"],
            }
            contract_path = root / "controls" / "hook-narrowing.json"
            contract_path.parent.mkdir(parents=True)
            contract_path.write_text(json.dumps(contract, sort_keys=True), encoding="utf-8")
            valid["experiment_contract"] = {
                "path": "controls/hook-narrowing.json",
                "sha256": hashlib.sha256(contract_path.read_bytes()).hexdigest(),
            }
            measured = invoke(root, "measured.json", valid)

            root_thread = json.loads(json.dumps(valid))
            root_thread["measurement_coverage"]["token"].update(
                {"agent_scope": "root-thread", "reported_as": "all-agent-total"}
            )
            mislabeled_scope = invoke(root, "mislabeled-scope.json", root_thread)

            estimated = json.loads(json.dumps(valid))
            estimated["measurement_coverage"]["token"].update(
                {"source": "estimated-bytes", "status": "measured"}
            )
            estimated_as_measured = invoke(root, "estimated.json", estimated)

            no_config = json.loads(json.dumps(valid))
            del no_config["model"]["config_digest"]
            missing_config = invoke(root, "missing-config.json", no_config)

            no_negative = json.loads(json.dumps(valid))
            no_negative["routes"] = no_negative["routes"][:1]
            missing_negative = invoke(root, "missing-negative.json", no_negative)

            no_regression = json.loads(json.dumps(valid))
            no_regression["routes"] = no_regression["routes"][:2]
            missing_regression = invoke(root, "missing-regression.json", no_regression)

            contract_mismatch = json.loads(json.dumps(valid))
            contract_mismatch["candidate_digest"] = "9" * 64
            contract_binding_mismatch = invoke(root, "contract-mismatch.json", contract_mismatch)

            unavailable = json.loads(json.dumps(valid))
            unavailable["measurement_coverage"]["token"] = {
                "status": "unavailable",
                "source": "unavailable",
                "agent_scope": "unavailable",
            }
            unavailable_telemetry = invoke(root, "unavailable.json", unavailable)

            no_target_improvement = json.loads(json.dumps(valid))
            no_target_improvement["routes"][0]["cost"] = "non-regression"
            no_target_improvement_result = invoke(root, "no-target-improvement.json", no_target_improvement)

            unknown_route_cost = json.loads(json.dumps(valid))
            unknown_route_cost["routes"][0]["cost"] = "untracked-cost"
            unknown_route_cost_result = invoke(root, "unknown-route-cost.json", unknown_route_cost)

        measured_payload = json.loads(measured.stdout)
        self.assertEqual(0, measured.returncode, measured.stdout + measured.stderr)
        self.assertEqual("eligible-for-separate-decision", measured_payload["measurement_promotion"]["status"])
        self.assertFalse(measured_payload["measurement_promotion"]["decision_authority"])
        for result, expected in (
            (mislabeled_scope, "root-thread"),
            (estimated_as_measured, "estimated-bytes"),
            (missing_config, "config_digest"),
            (missing_negative, "negative"),
            (missing_regression, "regression"),
            (contract_binding_mismatch, "experiment contract candidate_digest"),
        ):
            with self.subTest(expected=expected):
                payload = json.loads(result.stdout)
                self.assertNotEqual(0, result.returncode)
                self.assertEqual("rejected", payload["measurement_promotion"]["status"])
                self.assertIn(expected, " ".join(payload["measurement_promotion"]["errors"]))

        unavailable_payload = json.loads(unavailable_telemetry.stdout)
        self.assertEqual(0, unavailable_telemetry.returncode, unavailable_telemetry.stdout + unavailable_telemetry.stderr)
        self.assertEqual("inconclusive", unavailable_payload["measurement_promotion"]["status"])
        self.assertNotEqual("cost-improved", unavailable_payload["measurement_promotion"]["accepted_claim"])
        for result, expected in (
            (no_target_improvement_result, "target route cost=improved"),
            (unknown_route_cost_result, "cost must be"),
        ):
            with self.subTest(expected=expected):
                payload = json.loads(result.stdout)
                self.assertNotEqual(0, result.returncode)
                self.assertEqual("rejected", payload["measurement_promotion"]["status"])
                self.assertIn(expected, " ".join(payload["measurement_promotion"]["errors"]))

    def test_modernization_controls_are_digest_bound_and_tamper_evident(self) -> None:
        verifier = SOURCE_ROOT / "experiments/workflow-cost/verify-modernization-controls.py"
        controls = SOURCE_ROOT / "experiments/workflow-cost/modernization-controls"
        expected_candidate_revision = "bbc785d72d29659763a11c379ddd25d6daa11405"
        control_payloads = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(controls.glob("*.json"))
        ]
        self.assertTrue(
            all(
                payload.get("source_manifest", {}).get("candidate_git_revision") == expected_candidate_revision
                for payload in control_payloads
            ),
            "modernization controls must freeze their candidate source revision",
        )
        valid = subprocess.run(
            [sys.executable, str(verifier), "--root", str(SOURCE_ROOT), "--controls-dir", str(controls), "--format", "json"],
            text=True,
            capture_output=True,
            check=False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            copied_controls = Path(tmp) / "controls"
            shutil.copytree(controls, copied_controls)
            tampered = copied_controls / "selector-contract.json"
            payload = json.loads(tampered.read_text(encoding="utf-8"))
            payload["source_manifest"]["files"].append("task_plan.md")
            tampered.write_text(json.dumps(payload), encoding="utf-8")
            invalid = subprocess.run(
                [sys.executable, str(verifier), "--root", str(SOURCE_ROOT), "--controls-dir", str(copied_controls), "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            revision_tampered_controls = Path(tmp) / "revision-tampered-controls"
            shutil.copytree(controls, revision_tampered_controls)
            revision_tampered = revision_tampered_controls / "selector-contract.json"
            revision_payload = json.loads(revision_tampered.read_text(encoding="utf-8"))
            revision_payload["source_manifest"]["candidate_git_revision"] = "0" * 40
            revision_tampered.write_text(json.dumps(revision_payload), encoding="utf-8")
            invalid_candidate_revision = subprocess.run(
                [
                    sys.executable,
                    str(verifier),
                    "--root",
                    str(SOURCE_ROOT),
                    "--controls-dir",
                    str(revision_tampered_controls),
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            mutable_ref_controls = Path(tmp) / "mutable-ref-controls"
            shutil.copytree(controls, mutable_ref_controls)
            mutable_ref = mutable_ref_controls / "selector-contract.json"
            mutable_ref_payload = json.loads(mutable_ref.read_text(encoding="utf-8"))
            mutable_ref_payload["source_manifest"]["candidate_git_revision"] = "main"
            mutable_ref.write_text(json.dumps(mutable_ref_payload), encoding="utf-8")
            invalid_mutable_ref = subprocess.run(
                [
                    sys.executable,
                    str(verifier),
                    "--root",
                    str(SOURCE_ROOT),
                    "--controls-dir",
                    str(mutable_ref_controls),
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)
        self.assertEqual("pass", json.loads(valid.stdout)["status"])
        self.assertNotEqual(0, invalid.returncode, invalid.stdout + invalid.stderr)
        self.assertIn("bounded source selection", invalid.stdout)
        self.assertNotEqual(0, invalid_candidate_revision.returncode, invalid_candidate_revision.stdout + invalid_candidate_revision.stderr)
        self.assertIn("candidate_git_revision must resolve", invalid_candidate_revision.stdout)
        self.assertNotEqual(0, invalid_mutable_ref.returncode, invalid_mutable_ref.stdout + invalid_mutable_ref.stderr)
        self.assertIn("candidate_git_revision must be a literal 40-character commit", invalid_mutable_ref.stdout)

    def test_source_fixture_cost_report_keeps_cost_claims_narrow(self) -> None:
        runner = SOURCE_ROOT / "experiments/workflow-cost/measure-modernization-source-fixtures.py"
        result = subprocess.run(
            [sys.executable, str(runner), "--root", str(SOURCE_ROOT), "--repeats", "4", "--format", "json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual("inconclusive", report["promotion_status"])
        self.assertEqual("unavailable", report["model_token_usage"])
        self.assertEqual("unavailable", report["business_task_quality"])
        hook_counts = report["hook_event_counts"]
        self.assertFalse(hook_counts["nonincrease"])
        self.assertEqual({"base": 0, "assist": -1, "full": 2}, hook_counts["delta"])
        self.assertEqual(
            ["full:PostToolUse:apply_patch:post-edit", "full:PreToolUse:apply_patch:pre-edit"],
            hook_counts["added_routes"],
        )
        self.assertEqual(
            {"base": 0, "assist": -1, "full": 0},
            report["hook_event_kind_counts"]["delta"],
        )
        self.assertTrue(report["hook_event_kind_counts"]["nonincrease"])
        self.assertEqual("required", report["candidate_cost_calibration"]["status"])
        self.assertIn("full hook handlers increased by 2", report["candidate_cost_calibration"]["reason"])
        self.assertLessEqual(
            report["clean_stop"]["candidate"]["median_ms"],
            report["clean_stop"]["baseline"]["median_ms"],
        )
        telemetry = report["clean_stop"]["candidate"]["telemetry"]
        self.assertEqual("0", telemetry["state_bytes_read"])
        self.assertNotIn("payload", telemetry)
        self.assertNotIn("command", telemetry)

    def test_workflow_value_requires_valid_attributed_manifest_for_keep(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = "| avoided-release-defect | `{ref}` | submitted | validator-gap | mismatch blocked | delivery protected | current | release-provenance | HC-20260710-01 | 2026-07-01 | 2026-07-02 | current task | current task | metric-candidate | already-covered:case-37 | already-covered |"
            header = """# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id | candidate_id | introduced_at | workflow_synced_at | applies_from | source_baseline | candidate type | eval guard | disposition |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
"""
            (root / "findings.md").write_text(header + row.format(ref=".agent-state/runs/r1/manifest.json") + "\n", encoding="utf-8")
            report_cmd = [
                sys.executable,
                str(PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"),
                "--root",
                str(root),
                "--format",
                "json",
                "--max-runs",
                "0",
                "--max-archives",
                "0",
                "--max-campaigns",
                "0",
                "--max-skill-reports",
                "0",
            ]
            missing = subprocess.run(report_cmd, text=True, capture_output=True, check=False)
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            stdout = manifest.parent / "stdout.txt"
            stderr = manifest.parent / "stderr.txt"
            candidate = manifest.parent / "candidate.patch"
            candidate_result = manifest.parent / "candidate-result.json"
            stdout.write_text("pass\n", encoding="utf-8")
            stderr.write_text("", encoding="utf-8")
            candidate.write_text("candidate\n", encoding="utf-8")
            candidate_ref = ".agent-state/runs/r1/candidate.patch"
            candidate_result_ref = ".agent-state/runs/r1/candidate-result.json"
            candidate_sha256 = hashlib.sha256(candidate.read_bytes()).hexdigest()
            candidate_result.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "type": "workflow-candidate-evaluation",
                        "candidate_id": "HC-20260710-01",
                        "candidate_ref": candidate_ref,
                        "candidate_sha256": candidate_sha256,
                        "phase": "validation",
                        "status": "pass",
                        "exit_code": 0,
                        "evaluated": True,
                    }
                ),
                encoding="utf-8",
            )
            payload = self.manifest_payload(
                attribution={
                    "candidate_id": "HC-20260710-01",
                    "component_id": "release-provenance",
                    "phase": "validation",
                    "task_epoch": "current",
                    "candidate_ref": candidate_ref,
                    "candidate_sha256": candidate_sha256,
                    "candidate_result_ref": candidate_result_ref,
                    "candidate_result_sha256": hashlib.sha256(candidate_result.read_bytes()).hexdigest(),
                }
            )
            payload.update(
                {
                    "stdout_path": "stdout.txt",
                    "stderr_path": "stderr.txt",
                    "command_argv": ["workflow-validator", candidate_ref, candidate_result_ref],
                    "sha256": {
                        "stdout": hashlib.sha256(stdout.read_bytes()).hexdigest(),
                        "stderr": hashlib.sha256(stderr.read_bytes()).hexdigest(),
                    },
                }
            )
            manifest.write_text(
                json.dumps(payload),
                encoding="utf-8",
            )
            valid = subprocess.run(report_cmd, text=True, capture_output=True, check=False)
            text_cmd = [*report_cmd]
            text_cmd[text_cmd.index("json")] = "text"
            valid_text = subprocess.run(text_cmd, text=True, capture_output=True, check=False)
            no_argv_payload = json.loads(manifest.read_text(encoding="utf-8"))
            no_argv_payload.pop("command_argv")
            manifest.write_text(json.dumps(no_argv_payload), encoding="utf-8")
            no_argv = subprocess.run(report_cmd, text=True, capture_output=True, check=False)
            argv_only_payload = json.loads(manifest.read_text(encoding="utf-8"))
            argv_only_payload["workflow_attribution"].pop("candidate_result_ref")
            argv_only_payload["workflow_attribution"].pop("candidate_result_sha256")
            manifest.write_text(json.dumps(argv_only_payload), encoding="utf-8")
            argv_only = subprocess.run(report_cmd, text=True, capture_output=True, check=False)
        missing_payload = json.loads(missing.stdout)
        valid_payload = json.loads(valid.stdout)
        self.assertNotEqual("keep", missing_payload["mechanisms"]["release-provenance"]["recommendation"])
        self.assertEqual(0, missing_payload["mechanisms"]["release-provenance"]["outcome_positive_signals"])
        self.assertEqual("keep", valid_payload["mechanisms"]["release-provenance"]["recommendation"])
        self.assertEqual("not-evaluated", valid_payload["acceptance_evidence"]["status"])
        self.assertFalse(valid_payload["acceptance_evidence"]["adoption_authority"])
        self.assertIn("acceptance_status: not-evaluated", valid_text.stdout)
        self.assertIn("adoption_authority: false", valid_text.stdout)
        self.assertIn("observational only", valid_text.stdout)
        self.assertNotEqual("keep", json.loads(no_argv.stdout)["mechanisms"]["release-provenance"]["recommendation"])
        self.assertNotEqual("keep", json.loads(argv_only.stdout)["mechanisms"]["release-provenance"]["recommendation"])

    def test_workflow_value_rejects_missing_and_forged_stream_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "findings.md").write_text(
                """# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id |
|---|---|---|---|---|---|---|---|
| avoided-release-defect | `.agent-state/runs/r1/manifest.json` | submitted | validator-gap | mismatch blocked | blocked | current | release-provenance |
""",
                encoding="utf-8",
            )
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            attribution = {
                "candidate_id": "HC-20260710-forged",
                "component_id": "release-provenance",
                "phase": "validation",
                "task_epoch": "current",
            }
            payload = self.manifest_payload(attribution=attribution)
            payload.update({"stdout_path": "stdout.txt", "stderr_path": "stderr.txt"})
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            command = [
                sys.executable,
                str(PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"),
                "--root",
                str(root),
                "--format",
                "json",
                "--max-runs",
                "0",
                "--max-archives",
                "0",
                "--max-campaigns",
                "0",
                "--max-skill-reports",
                "0",
            ]
            missing = subprocess.run(command, text=True, capture_output=True, check=False)
            (manifest.parent / "stdout.txt").write_text("actual\n", encoding="utf-8")
            (manifest.parent / "stderr.txt").write_text("", encoding="utf-8")
            forged = subprocess.run(command, text=True, capture_output=True, check=False)
        for result in (missing, forged):
            report = json.loads(result.stdout)
            self.assertNotEqual("keep", report["mechanisms"]["release-provenance"]["recommendation"])
            self.assertEqual(0, report["mechanisms"]["release-provenance"]["current_outcome_positive_signals"])

    def test_manifest_status_exit_contradictions_and_boolean_exit_are_invalid(self) -> None:
        contract = load_module("run_manifest_status_eval", PROJECT_ROOT / ".agents/scripts/run_manifest_contract.py")
        base = self.manifest_payload(
            attribution={
                "candidate_id": "HC-20260710-status",
                "component_id": "release-provenance",
                "phase": "validation",
                "task_epoch": "current",
            }
        )
        for status, exit_code in (("pass", 1), ("fail", 0), ("pass", False), ("fail", True)):
            with self.subTest(status=status, exit_code=exit_code):
                payload = {**base, "status": status, "exit_code": exit_code}
                self.assertTrue(contract.validate_outcome_manifest(payload, component_id="release-provenance", task_epoch="current"))

    def test_non_terminal_or_unknown_status_cannot_be_outcome_positive(self) -> None:
        contract = load_module("run_manifest_non_terminal_eval", PROJECT_ROOT / ".agents/scripts/run_manifest_contract.py")
        base = self.manifest_payload(
            attribution={
                "candidate_id": "HC-20260710-status",
                "component_id": "release-provenance",
                "phase": "validation",
                "task_epoch": "current",
            }
        )
        for status in ("skipped", "waived", "not-needed", "unknown"):
            with self.subTest(status=status):
                payload = {**base, "status": status, "exit_code": 0}
                outcome, errors = contract.execution_outcome(payload)
                self.assertEqual("invalid", outcome)
                self.assertTrue(errors)

    def test_capture_run_command_requires_complete_optional_attribution(self) -> None:
        capture = PROJECT_ROOT / ".agents/scripts/capture-run-command.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_ref = ".agent-state/runs/evolution/harness-evolution/candidate.patch"
            candidate = root / candidate_ref
            candidate.parent.mkdir(parents=True)
            candidate.write_text("candidate\n", encoding="utf-8")
            result_ref = ".agent-state/runs/r2/outputs/candidate-result.json"
            writer = root / "write-candidate-result.py"
            writer.write_text(
                """import hashlib, json, sys
from pathlib import Path
candidate = Path(sys.argv[1])
result = Path(sys.argv[2])
result.parent.mkdir(parents=True, exist_ok=True)
result.write_text(json.dumps({
    'schema_version': 1,
    'type': 'workflow-candidate-evaluation',
    'candidate_id': 'HC-20260710-01',
    'candidate_ref': sys.argv[1],
    'candidate_sha256': hashlib.sha256(candidate.read_bytes()).hexdigest(),
    'phase': 'validation',
    'status': 'pass',
    'exit_code': 0,
    'evaluated': True,
}), encoding='utf-8')
""",
                encoding="utf-8",
            )
            incomplete = subprocess.run(
                [
                    sys.executable,
                    str(capture),
                    "--root",
                    str(root),
                    "--run-id",
                    "r1",
                    "--component-id",
                    "release-provenance",
                    "--",
                    sys.executable,
                    "-V",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            valid = subprocess.run(
                [
                    sys.executable,
                    str(capture),
                    "--root",
                    str(root),
                    "--run-id",
                    "r2",
                    "--component-id",
                    "release-provenance",
                    "--candidate-id",
                    "HC-20260710-01",
                    "--attribution-phase",
                    "validation",
                    "--task-epoch",
                    "current",
                    "--candidate-ref",
                    candidate_ref,
                    "--candidate-result-ref",
                    result_ref,
                    "--",
                    sys.executable,
                    "write-candidate-result.py",
                    candidate_ref,
                    result_ref,
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            argv_only = subprocess.run(
                [
                    sys.executable,
                    str(capture),
                    "--root",
                    str(root),
                    "--run-id",
                    "r3",
                    "--component-id",
                    "release-provenance",
                    "--candidate-id",
                    "HC-20260710-01",
                    "--attribution-phase",
                    "validation",
                    "--task-epoch",
                    "current",
                    "--candidate-ref",
                    candidate_ref,
                    "--candidate-result-ref",
                    ".agent-state/runs/r3/outputs/candidate-result.json",
                    "--",
                    "/usr/bin/true",
                    candidate_ref,
                    ".agent-state/runs/r3/outputs/candidate-result.json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            manifest = json.loads((root / ".agent-state/runs/r2/manifest.json").read_text(encoding="utf-8"))
            argv_only_manifest = json.loads((root / ".agent-state/runs/r3/manifest.json").read_text(encoding="utf-8"))
        self.assertNotEqual(0, incomplete.returncode)
        self.assertIn("all-or-none", incomplete.stderr)
        self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)
        self.assertEqual("release-provenance", manifest["workflow_attribution"]["component_id"])
        self.assertNotEqual(0, argv_only.returncode)
        self.assertEqual("candidate-result-invalid", argv_only_manifest["blocked_reason"])

    def test_component_registry_separates_architecture_mechanisms_and_signal_classes(self) -> None:
        registry = (PROJECT_ROOT / ".agents/references/harness-components.md").read_text(encoding="utf-8")
        self.assertIn("## Architecture Modules", registry)
        self.assertIn("task-spec-routing", registry)
        self.assertIn("evolution-experiment", registry)
        self.assertIn("## Mechanism Registry", registry)
        self.assertIn("## Signal Classes", registry)
        mechanism_section = registry.split("## Mechanism Registry", 1)[1].split("## Signal Classes", 1)[0]
        self.assertNotIn("| flow-tax |", mechanism_section)
        self.assertIn("| flow-tax | cost |", registry)

    def test_component_registry_has_complete_bidirectional_id_parity(self) -> None:
        module = load_module("harness_component_parity_eval", PROJECT_ROOT / ".agents/scripts/harness_components.py")
        registry = PROJECT_ROOT / ".agents/references/harness-components.md"
        self.assertEqual([], module.validate_registry_parity(registry))
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "harness-components.md"
            broken.write_text(registry.read_text(encoding="utf-8").replace("| archive-memory |", "| archive-memory-missing |"), encoding="utf-8")
            errors = module.validate_registry_parity(broken)
        self.assertTrue(any("mechanism" in error for error in errors))

    def test_legacy_outcome_cannot_join_current_structure_to_keep(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "findings.md").write_text(
                """# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id | disposition |
|---|---|---|---|---|---|---|---|---|
| avoided-release-defect | `.agent-state/runs/legacy/manifest.json` | archive | validator-gap | mismatch blocked | protected | legacy | release-provenance | already-covered |
""",
                encoding="utf-8",
            )
            for run_id, epoch in (("legacy", "legacy"), ("current", "current")):
                path = root / f".agent-state/runs/{run_id}/manifest.json"
                path.parent.mkdir(parents=True)
                payload = self.manifest_payload(
                    attribution={
                        "candidate_id": f"HC-20260710-{run_id}",
                        "component_id": "release-provenance",
                        "phase": "validation",
                        "task_epoch": epoch,
                    }
                )
                payload["run_id"] = run_id
                path.write_text(json.dumps(payload), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"),
                    "--root",
                    str(root),
                    "--format",
                    "json",
                    "--max-archives",
                    "0",
                    "--max-campaigns",
                    "0",
                    "--max-skill-reports",
                    "0",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        payload = json.loads(result.stdout)
        release = payload["mechanisms"]["release-provenance"]
        self.assertEqual(0, release["current_outcome_positive_signals"])
        self.assertNotEqual("keep", release["recommendation"])

    def test_non_current_or_structure_positive_cannot_soften_current_negative(self) -> None:
        module = load_module(
            "workflow_value_current_negative_eval",
            PROJECT_ROOT / ".agents/scripts/workflow-value-report.py",
        )
        item = module.new_mechanism()
        item.update(
            {
                "samples": 2,
                "positive_signals": 1,
                "structure_positive_signals": 1,
                "negative_signals": 1,
                "current_negative_signals": 1,
                "current_samples": 1,
                "legacy_samples": 1,
            }
        )
        mechanisms = {"release-provenance": item}
        module.finalize_mechanisms(mechanisms)
        self.assertEqual("downgrade-or-narrow", item["recommendation"])
        self.assertEqual("negative-signal", item["claim_level"])

        cost_item = module.new_mechanism()
        cost_item.update(
            {
                "samples": 2,
                "positive_signals": 1,
                "outcome_positive_signals": 1,
                "current_outcome_positive_signals": 0,
                "cost_signals": 1,
                "current_cost_signals": 1,
                "current_samples": 1,
                "legacy_samples": 1,
            }
        )
        module.finalize_mechanisms({"release-provenance": cost_item})
        self.assertEqual("downgrade-or-narrow", cost_item["recommendation"])
        self.assertEqual("cost-signal", cost_item["claim_level"])

    def test_incomplete_or_malformed_attributed_manifest_cannot_prove_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            findings = """# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id | disposition |
|---|---|---|---|---|---|---|---|---|
| avoided-release-defect | `.agent-state/runs/r1/manifest.json` | active | validator-gap | mismatch blocked | protected | current | release-provenance | already-covered |
"""
            (root / "findings.md").write_text(findings, encoding="utf-8")
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "run_id": "r1",
                        "status": "pass",
                        "exit_code": 0,
                        "sha256": {"stdout": "not-a-digest"},
                        "workflow_attribution": {
                            "candidate_id": "HC-20260710-01",
                            "component_id": "release-provenance",
                            "phase": "validation",
                            "task_epoch": "current",
                        },
                    }
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"),
                    "--root",
                    str(root),
                    "--format",
                    "json",
                    "--max-runs",
                    "0",
                    "--max-archives",
                    "0",
                    "--max-campaigns",
                    "0",
                    "--max-skill-reports",
                    "0",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        payload = json.loads(result.stdout)
        self.assertNotEqual("keep", payload["mechanisms"]["release-provenance"]["recommendation"])
        self.assertEqual(0, payload["mechanisms"]["release-provenance"]["outcome_positive_signals"])

    def test_malformed_present_attribution_is_report_error_not_legacy_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "findings.md").write_text(
                """# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id | disposition |
|---|---|---|---|---|---|---|---|---|
| avoided-release-defect | `.agent-state/runs/r1/manifest.json` | active | validator-gap | mismatch blocked | protected | current | release-provenance | already-covered |
""",
                encoding="utf-8",
            )
            manifest = root / ".agent-state/runs/r1/manifest.json"
            manifest.parent.mkdir(parents=True)
            payload = self.manifest_payload(
                attribution={
                    "candidate_id": "HC-20260710-01",
                    "component_id": "flow-tax",
                    "phase": "validation",
                }
            )
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"),
                    "--root",
                    str(root),
                    "--format",
                    "json",
                    "--max-runs",
                    "0",
                    "--max-archives",
                    "0",
                    "--max-campaigns",
                    "0",
                    "--max-skill-reports",
                    "0",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        report = json.loads(result.stdout)
        self.assertNotEqual(0, result.returncode)
        self.assertTrue(any("workflow_attribution" in item for item in report["errors"]))

    def test_flow_tax_is_signal_class_not_adoptable_mechanism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "findings.md").write_text(
                """# Findings

## Real Task Feedback Loop
| signal | source trace / artifact | audit_lens | attribution_type | expected behavior | observed behavior | task_epoch | mechanism_id | disposition |
|---|---|---|---|---|---|---|---|---|
| workflow-friction | none | active | template-gap | light path | repeated form | current | flow-tax | eval-candidate |
""",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / ".agents/scripts/workflow-value-report.py"),
                    "--root",
                    str(root),
                    "--format",
                    "json",
                    "--max-runs",
                    "0",
                    "--max-archives",
                    "0",
                    "--max-campaigns",
                    "0",
                    "--max-skill-reports",
                    "0",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        report = json.loads(result.stdout)
        self.assertNotIn("flow-tax", report["mechanisms"])
        self.assertEqual("cost", report["signal_classes"]["flow-tax"]["signal_class"])
        self.assertEqual("narrow-trigger-candidate", report["signal_classes"]["flow-tax"]["action"])
        self.assertFalse(any(item.get("mechanism_id") == "flow-tax" for item in report["human_decisions"]))

    def test_workflow_eval_fixture_copies_release_context_dependencies(self) -> None:
        runner = (PROJECT_ROOT / ".agents/scripts/run-workflow-evals.sh").read_text(encoding="utf-8")
        self.assertIn('cp "$ROOT/code_review.md" "$behavior_tmp/code_review.md"', runner)
        self.assertIn('cp "$ROOT/.agents/scripts/context_selection_contract.py" "$behavior_tmp/.agents/scripts/context_selection_contract.py"', runner)
        self.assertIn('cp "$ROOT/.agents/scripts/current_task_snapshot.py" "$behavior_tmp/.agents/scripts/current_task_snapshot.py"', runner)
        self.assertIn('.agents/skills/ship-check/SKILL.md', runner)
        self.assertIn('.agents/references/validator-map.md', runner)


class PortabilityContractTests(unittest.TestCase):
    def test_self_check_preserves_inner_failure_status_and_cleans_tmp_root(self) -> None:
        self_check = SOURCE_ROOT / "starter-pack/scripts/verify-workflow-self-check.sh"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, tracked_root, bin_dir = tracked_mktemp_environment(base)
            real_bash = shutil.which("bash")
            self.assertIsNotNone(real_bash)
            fake_bash = bin_dir / "bash"
            fake_bash.write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
            fake_bash.chmod(0o755)
            result = subprocess.run(
                [real_bash, str(self_check), "--full"],
                cwd=SOURCE_ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            remaining = sorted(path.name for path in tracked_root.iterdir())
        self.assertEqual(7, result.returncode, result.stdout + result.stderr)
        self.assertEqual([], remaining, f"self-check leaked temporary roots: {remaining}")

    def test_self_check_keep_tmp_reports_exact_child_directories(self) -> None:
        self_check = SOURCE_ROOT / "starter-pack/scripts/verify-workflow-self-check.sh"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, tracked_root, _ = tracked_mktemp_environment(base)
            result = subprocess.run(
                ["bash", str(self_check), "--full", "--keep-tmp"],
                cwd=SOURCE_ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            lines = result.stdout.splitlines()
            self.assertIn("kept temporary root:", lines, result.stdout)
            marker = lines.index("kept temporary root:")
            reported = [Path(line.strip()) for line in lines[marker + 1 :] if line.startswith("  /")]
            self.assertGreaterEqual(len(reported), 2, result.stdout)
            top_level = sorted(tracked_root.iterdir())
            actual_children = sorted(reported[0].iterdir())
            self.assertEqual([reported[0]], top_level)
            self.assertEqual(reported[1:], actual_children)
            self.assertTrue(
                all(child.name.startswith("self-check.") for child in actual_children),
                actual_children,
            )

    def test_base_smoke_cleans_all_unscoped_mktemp_artifacts(self) -> None:
        smoke = PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke.sh"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env, tracked_root, _ = tracked_mktemp_environment(base)
            result = subprocess.run(
                ["bash", str(smoke), "--layer", "package-contract"],
                cwd=PROJECT_ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            remaining = sorted(path.name for path in tracked_root.iterdir())
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual([], remaining, f"base smoke leaked temporary artifacts: {remaining}")

    def test_merge_hook_preflight_cleans_temp_files_on_failure(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            (root / ".codex").mkdir(parents=True)
            (root / ".codex/hooks.json").write_text("{ malformed", encoding="utf-8")
            env, tracked_root, _ = tracked_mktemp_environment(base)
            result = subprocess.run(
                [
                    "bash",
                    str(apply_script),
                    "--project-dir",
                    str(root),
                    "--profile",
                    "full",
                    "--overwrite",
                    "--merge-hooks",
                ],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            remaining = sorted(path.name for path in tracked_root.iterdir())
        self.assertNotEqual(0, result.returncode)
        self.assertIn("merge-hooks:", result.stderr)
        self.assertEqual([], remaining, f"apply leaked temporary files: {remaining}")

    def test_portable_helper_supports_bsd_stat_fallback(self) -> None:
        helper = PROJECT_ROOT / ".agents/scripts/portable.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            fake_stat = bin_dir / "stat"
            fake_stat.write_text(
                """#!/bin/sh
if [ "$1" = "-c" ]; then exit 1; fi
if [ "$1" = "-f" ] && [ "$2" = "%m" ]; then printf '1234567890\\n'; exit 0; fi
exit 2
""",
                encoding="utf-8",
            )
            fake_stat.chmod(0o755)
            target = root / "target"
            target.write_text("x", encoding="utf-8")
            result = subprocess.run(
                ["sh", "-c", '. "$1"; workflow_file_mtime "$2"', "sh", str(helper), str(target)],
                env={**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"},
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("1234567890", result.stdout.strip())

    def test_legacy_dirty_and_stale_flags_remain_preserved_during_migration(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            state = root / ".agent-state/flags"
            legacy = root / ".agents/state"
            state.mkdir(parents=True)
            legacy.mkdir(parents=True)
            for source in (
                full_scripts / "check-workflow-dirty.sh",
                base_scripts / "portable.sh",
                base_scripts / "state-compat.py",
                base_scripts / "state_compat.py",
            ):
                (scripts / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            legacy_dirty = legacy / "workflow-dirty.flag"
            legacy_dirty.write_text("legacy", encoding="utf-8")
            current_last = state / "workflow-smoke.last"
            current_last.write_text("current", encoding="utf-8")
            future = max(path.stat().st_mtime for path in scripts.iterdir()) + 10
            os.utime(current_last, (future, future))
            dirty = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--mark"],
                text=True,
                capture_output=True,
                check=False,
            )

            (root / ".agents/references").mkdir(parents=True)
            (root / ".agents/references/project-conventions.md").write_text(
                "# Project Conventions\n\n- 当前状态：enabled-fresh\n", encoding="utf-8"
            )
            (root / "src").mkdir()
            source_file = root / "src/a.py"
            source_file.write_text("print('x')\n", encoding="utf-8")
            (root / "graphify-out").mkdir()
            (root / "graphify-out/REFRESH_METADATA.md").write_text(
                "# Graphify Refresh Metadata\n\n- Source roots:\n  - `src`\n- Source snapshots:\n  - `src`: `9999999999`\n",
                encoding="utf-8",
            )
            for source in (base_scripts / "graphify-stale-check.sh", base_scripts / "portable.sh"):
                (scripts / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            legacy_stale = legacy / "graphify-stale.flag"
            legacy_stale.write_text("legacy", encoding="utf-8")
            stale = subprocess.run(
                ["sh", str(scripts / "graphify-stale-check.sh"), "--mark", "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
            legacy_dirty_preserved = legacy_dirty.exists()
            legacy_stale_preserved = legacy_stale.exists()
        self.assertEqual(0, dirty.returncode, dirty.stdout + dirty.stderr)
        self.assertTrue(legacy_dirty_preserved)
        self.assertEqual(0, stale.returncode, stale.stdout + stale.stderr)
        self.assertTrue(legacy_stale_preserved)

    def test_dirty_reader_uses_the_shared_current_first_adapter(self) -> None:
        dirty_reader = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts/check-workflow-dirty.sh"
        content = dirty_reader.read_text(encoding="utf-8")
        self.assertIn("state-compat.py", content)
        self.assertIn("lookup_state_path", content)

    def test_hook_runtime_reports_current_first_strict_flag_origins(self) -> None:
        runtime = PROJECT_ROOT / ".agents/scripts/verify-hooks-runtime.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            home = Path(tmp) / "codex-home"
            (root / ".codex").mkdir(parents=True)
            (root / ".agent-state/flags").mkdir(parents=True)
            (root / ".agents/state").mkdir(parents=True)
            (home).mkdir()
            (root / ".codex/hooks.json").write_text('{"hooks": {}}\n', encoding="utf-8")
            (home / "config.toml").write_text(
                "[features]\ncodex_hooks = true\n\n"
                f"[projects.\"{root}\"]\ntrust_level = \"trusted\"\n",
                encoding="utf-8",
            )
            (root / ".agent-state/flags/planning-strict-stop.enabled").write_text("current\n", encoding="utf-8")
            (root / ".agents/state/planning-strict-stop.enabled").write_text("legacy\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(runtime), "--format", "json", str(root)],
                env={**os.environ, "CODEX_HOME": str(home)},
                text=True,
                capture_output=True,
                check=False,
            )
            payload = json.loads(result.stdout)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual(["planning-strict-stop.enabled"], payload["checks"]["strict_flags_enabled"])
        self.assertEqual(
            {"planning-strict-stop.enabled": "current"},
            payload["checks"]["strict_flag_origins"],
        )

    def test_legacy_run_dry_run_does_not_touch_source_directory(self) -> None:
        source = PROJECT_ROOT / ".agents/scripts/archive-legacy-runs.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / ".agents/scripts/archive-legacy-runs.sh"
            script.parent.mkdir(parents=True)
            script.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            legacy = root / ".agents/runs"
            legacy.mkdir()
            (legacy / "evidence.txt").write_text("evidence", encoding="utf-8")
            before = legacy.stat().st_mtime_ns
            result = subprocess.run(["sh", str(script), "--dry-run"], text=True, capture_output=True, check=False)
            after = legacy.stat().st_mtime_ns
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual(before, after)

    def test_assist_is_manifest_hook_preset_without_third_overlay(self) -> None:
        manifest = SOURCE_ROOT / "starter-pack/workflow.manifest.yaml"
        renderer = SOURCE_ROOT / "starter-pack/scripts/render-hooks.py"
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [
                    sys.executable,
                    str(renderer),
                    "--manifest",
                    str(manifest),
                    "--profile",
                    "assist",
                    "--root-strategy",
                    "workspace-absolute",
                    "--project-dir",
                    tmp,
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        payload = json.loads(result.stdout) if result.stdout else {}
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual({"SessionStart", "PreToolUse"}, set(payload["hooks"]))
        self.assertFalse((SOURCE_ROOT / "starter-pack/profiles/assist").exists())

    def test_assist_preset_avoids_high_frequency_lifecycle_hooks(self) -> None:
        manifest_path = SOURCE_ROOT / "starter-pack/workflow.manifest.yaml"
        renderer = SOURCE_ROOT / "starter-pack/scripts/render-hooks.py"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        assist = manifest["profiles"]["assist"]
        full = manifest["profiles"]["full"]
        self.assertEqual({"SessionStart", "PreToolUse"}, set(assist["hooks"]))
        self.assertEqual(
            {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"},
            set(full["hooks"]),
        )
        for profile in (assist, full):
            self.assertTrue(profile["eventBudget"])
            for event, budget in profile["eventBudget"].items():
                with self.subTest(event=event):
                    self.assertIsInstance(budget["time_ms"], int)
                    self.assertGreater(budget["time_ms"], 0)
                    self.assertIn(budget["output"], {"json-or-empty", "protocol-json-only"})
                    self.assertTrue(budget["failure"])

        with tempfile.TemporaryDirectory() as tmp:
            rendered = subprocess.run(
                [
                    sys.executable,
                    str(renderer),
                    "--manifest",
                    str(manifest_path),
                    "--profile",
                    "full",
                    "--root-strategy",
                    "workspace-absolute",
                    "--project-dir",
                    tmp,
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, rendered.returncode, rendered.stderr)
        rendered_hooks = json.loads(rendered.stdout)["hooks"]
        for entries in rendered_hooks.values():
            command = entries[0]["hooks"][0]["command"]
            self.assertIn("CODEX_WORKFLOW_HOOK_PRESET=full", command)

    def test_clean_stop_skips_graphify_scan_for_unrelated_source_root(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            state = root / ".agent-state/flags"
            source_root = root / "src/large"
            sentinel = root / "graphify-scan-sentinel"
            scripts.mkdir(parents=True)
            state.mkdir(parents=True)
            source_root.mkdir(parents=True)
            for source in (
                full_scripts / "hook-dispatch.sh",
                full_scripts / "check-workflow-dirty.sh",
                base_scripts / "portable.sh",
            ):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (scripts / "verify-workflow-smoke-fast.sh").write_text(
                "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8"
            )
            (scripts / "verify-workflow-smoke-fast.sh").chmod(0o755)
            (scripts / "graphify-stale-check.sh").write_text(
                "#!/usr/bin/env sh\nprintf 'called\\n' > \"$GRAPHIFY_SENTINEL\"\n",
                encoding="utf-8",
            )
            (scripts / "graphify-stale-check.sh").chmod(0o755)
            for index in range(128):
                (source_root / f"component-{index}.py").write_text("x = 1\n", encoding="utf-8")

            subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"],
                text=True,
                capture_output=True,
                check=False,
            )
            result = subprocess.run(
                ["sh", str(scripts / "hook-dispatch.sh"), "stop"],
                input='{"command":"raw-secret-must-not-be-logged"}',
                text=True,
                capture_output=True,
                env={**os.environ, "GRAPHIFY_SENTINEL": str(sentinel)},
                check=False,
            )
            sentinel_exists = sentinel.exists()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertFalse(sentinel_exists, "clean Stop must not trigger a source-root Graphify scan")

    def test_hook_telemetry_is_redacted_and_report_only(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        raw_payload = "raw-secret-must-not-be-logged"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            for source in (
                full_scripts / "hook-dispatch.sh",
                full_scripts / "planning-hook.py",
                base_scripts / "portable.sh",
                base_scripts / "current_task_snapshot.py",
                base_scripts / "workflow_routing.py",
                base_scripts / "markdown_table.py",
                base_scripts / "state_compat.py",
            ):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (root / "task_plan.md").write_text(
                "# Task Plan\n\n- Active task id: `telemetry-task`\n",
                encoding="utf-8",
            )
            (root / "progress.md").write_text(
                "# Progress\n\n- Active task id: `telemetry-task`\n- Lifecycle state: in_progress\n",
                encoding="utf-8",
            )
            (root / "findings.md").write_text(
                "# Findings\n\n- Active task id: `telemetry-task`\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                ["sh", str(scripts / "hook-dispatch.sh"), "session-start"],
                input=raw_payload,
                text=True,
                capture_output=True,
                check=False,
            )
            telemetry_path = root / ".agent-state/flags/hook-telemetry.last"
            telemetry_raw = telemetry_path.read_text(encoding="utf-8")
            telemetry = json.loads(telemetry_raw)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertNotIn(raw_payload, telemetry_raw)
        self.assertEqual("session-start", telemetry["event"])
        self.assertRegex(str(telemetry["state_bytes_read"]), r"^[0-9]+$")
        self.assertGreater(int(telemetry["state_bytes_read"]), 0)
        self.assertRegex(str(telemetry["command_duration_ms"]), r"^[0-9]+$")
        for field in (
            "preset",
            "event_budget_ms",
            "state_bytes_read",
            "scan_scope",
            "lock_outcome",
            "command_duration_ms",
            "result_class",
        ):
            self.assertIn(field, telemetry)

    def test_state_compatibility_adapter_is_current_first_without_merging(self) -> None:
        adapter = PROJECT_ROOT / ".agents/scripts/state-compat.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = root / ".agent-state/flags/example.enabled"
            legacy = root / ".agents/state/example.enabled"
            current.parent.mkdir(parents=True)
            legacy.parent.mkdir(parents=True)
            current.write_text("current-value\n", encoding="utf-8")
            legacy.write_text("legacy-value\n", encoding="utf-8")
            current_result = subprocess.run(
                [
                    sys.executable,
                    str(adapter),
                    "--current",
                    str(current),
                    "--legacy",
                    str(legacy),
                    "--deprecated-since",
                    "2026-07-22",
                    "--remove-after",
                    "2026-12-31",
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            current_payload = json.loads(current_result.stdout)
            current.unlink()
            legacy_result = subprocess.run(
                [
                    sys.executable,
                    str(adapter),
                    "--current",
                    str(current),
                    "--legacy",
                    str(legacy),
                    "--deprecated-since",
                    "2026-07-22",
                    "--remove-after",
                    "2026-12-31",
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            legacy_payload = json.loads(legacy_result.stdout)
        self.assertEqual(0, current_result.returncode, current_result.stderr)
        self.assertEqual(str(current), current_payload["path"])
        self.assertEqual("current", current_payload["origin"])
        self.assertFalse(current_payload["deprecated"])
        self.assertIn("legacy ignored", current_payload["reason"])
        self.assertEqual(0, legacy_result.returncode, legacy_result.stderr)
        self.assertEqual(str(legacy), legacy_payload["path"])
        self.assertEqual("legacy", legacy_payload["origin"])
        self.assertTrue(legacy_payload["deprecated"])
        self.assertIn("migrate", legacy_payload["reason"])

    def test_full_apply_installs_full_hooks_without_merge(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            result = subprocess.run(
                ["bash", str(apply_script), "--project-dir", str(root), "--profile", "full"],
                text=True,
                capture_output=True,
                check=False,
            )
            hooks = json.loads((root / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
            session_command = hooks["SessionStart"][0]["hooks"][0]["command"]
            runtime = subprocess.run(
                ["sh", "-c", session_command],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual({"SessionStart", "PreToolUse"}, set(hooks))
        self.assertIn("CODEX_WORKFLOW_HOOK_PRESET=assist", session_command)
        self.assertIn(str(root), session_command)
        self.assertEqual(0, runtime.returncode, runtime.stdout + runtime.stderr)

    def test_base_apply_without_prepared_hooks_completes_and_writes_local_excludes(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text("project-owned\n", encoding="utf-8")
            result = subprocess.run(
                ["bash", str(apply_script), "--project-dir", str(root)],
                text=True,
                capture_output=True,
                check=False,
            )
            exclude = (root / ".git/info/exclude").read_text(encoding="utf-8")
            skills_present = all((root / path).is_file() for path in COMPATIBILITY_SKILL_PATHS)
            skill_contract = subprocess.run(
                [
                    sys.executable,
                    str(root / ".agents/scripts/validate-local-skills.py"),
                    "--root",
                    str(root),
                    "--strict-quality",
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("**/.codegraph/", exclude)
        self.assertIn("**/codegraph-out/", exclude)
        self.assertFalse(skills_present)
        self.assertEqual(0, skill_contract.returncode, skill_contract.stdout + skill_contract.stderr)

    def test_non_git_apply_and_project_rollback_work_without_git_binary(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            bin_dir = base / "bin"
            root.mkdir()
            bin_dir.mkdir()
            for name in ("bash", "dirname", "mktemp", "date", "rm", "find", "grep", "mkdir", "cp", "touch", "python3"):
                source = Path("/usr/bin") / name
                if not source.exists():
                    source = Path("/bin") / name
                (bin_dir / name).symlink_to(source)
            env = {**os.environ, "PATH": str(bin_dir)}
            applied = subprocess.run(
                [str(bin_dir / "bash"), str(apply_script), "--project-dir", str(root)],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            manifests = sorted((root / ".agent-state/runs").glob("apply-starter-pack_*/backup-manifest.json"))
            self.assertTrue(manifests)
            rolled_back = subprocess.run(
                [str(bin_dir / "bash"), str(apply_script), "--rollback", str(manifests[-1])],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertEqual(0, rolled_back.returncode, rolled_back.stdout + rolled_back.stderr)

    def test_merge_hook_preflight_fails_before_any_project_write(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            (root / ".codex").mkdir(parents=True)
            agents = root / "AGENTS.md"
            agents.write_text("original\n", encoding="utf-8")
            (root / ".codex/hooks.json").write_text("{ malformed", encoding="utf-8")
            result = subprocess.run(
                [
                    "bash",
                    str(apply_script),
                    "--project-dir",
                    str(root),
                    "--profile",
                    "full",
                    "--overwrite",
                    "--merge-hooks",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            final_agents = agents.read_text(encoding="utf-8")
        self.assertNotEqual(0, result.returncode)
        self.assertEqual("original\n", final_agents)

    def test_existing_project_upgrade_overwrites_workflow_but_preserves_knowledge(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            knowledge = root / ".agents/references/common-pitfalls.md"
            knowledge.parent.mkdir(parents=True)
            (root / "AGENTS.md").write_text("old workflow\n", encoding="utf-8")
            knowledge.write_text("project knowledge\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            result = subprocess.run(
                [
                    "bash",
                    str(apply_script),
                    "--project-dir",
                    str(root),
                    "--profile",
                    "full",
                    "--overwrite",
                    "--merge-hooks",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            upgraded_agents = (root / "AGENTS.md").read_text(encoding="utf-8")
            preserved_knowledge = knowledge.read_text(encoding="utf-8")
            modules_present = all(
                (root / ".agents/references/workflow" / name).is_file()
                for name in ContextModuleContractTests.MODULES
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("Strong Routing Table", upgraded_agents)
        self.assertEqual("project knowledge\n", preserved_knowledge)
        self.assertTrue(modules_present)

    def test_assist_preset_without_merge_installs_on_fresh_full_overlay(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            result = subprocess.run(
                [
                    "bash",
                    str(apply_script),
                    "--project-dir",
                    str(root),
                    "--profile",
                    "full",
                    "--hook-preset",
                    "assist",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            hooks = json.loads((root / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual({"SessionStart", "PreToolUse"}, set(hooks))
        self.assertTrue(any(row.get("matcher") == "Bash" for row in hooks["PreToolUse"]))
        self.assertFalse(any(row.get("matcher") == "apply_patch" for row in hooks["PreToolUse"]))

    def test_current_first_dirty_conflict_preserves_legacy_flag(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            for source in (
                full_scripts / "check-workflow-dirty.sh",
                base_scripts / "portable.sh",
                base_scripts / "state-compat.py",
                base_scripts / "state_compat.py",
            ):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            legacy = root / ".agents/state/workflow-dirty.flag"
            legacy.parent.mkdir(parents=True)
            legacy.write_text("legacy\n", encoding="utf-8")
            current = root / ".agent-state/flags/workflow-dirty.flag"
            current.parent.mkdir(parents=True)
            current.write_text("current\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--mark"],
                text=True,
                capture_output=True,
                check=False,
            )
            legacy_exists = legacy.exists()
            current_exists = current.exists()
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("current workflow dirty flag exists", result.stdout)
        self.assertTrue(current_exists)
        self.assertTrue(legacy_exists)

    def test_dirty_checker_ignores_non_hook_critical_workflow_files_after_a_clean_fingerprint(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            state = root / ".agent-state/flags"
            state.mkdir(parents=True)
            for source in (full_scripts / "check-workflow-dirty.sh", base_scripts / "portable.sh"):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            recorded = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"],
                text=True,
                capture_output=True,
                check=False,
            )
            changed = scripts / "line\nbreak.sh"
            changed.write_text("#!/bin/sh\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, recorded.returncode, recorded.stdout + recorded.stderr)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)

    def test_dirty_checker_marks_snapshot_router_change_after_a_clean_fingerprint(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            state = root / ".agent-state/flags"
            state.mkdir(parents=True)
            for source in (full_scripts / "check-workflow-dirty.sh", base_scripts / "portable.sh"):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            router = scripts / "workflow_routing.py"
            router.write_text("ROUTING_VERSION = 'baseline'\n", encoding="utf-8")
            recorded = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"],
                text=True,
                capture_output=True,
                check=False,
            )
            router.write_text("ROUTING_VERSION = 'candidate-with-different-size'\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, recorded.returncode, recorded.stdout + recorded.stderr)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_dirty_checker_marks_snapshot_markdown_dependency_change_after_a_clean_fingerprint(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            state = root / ".agent-state/flags"
            state.mkdir(parents=True)
            for source in (full_scripts / "check-workflow-dirty.sh", base_scripts / "portable.sh"):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            parser = scripts / "markdown_table.py"
            parser.write_text("PARSER_VERSION = 'baseline'\n", encoding="utf-8")
            recorded = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"],
                text=True,
                capture_output=True,
                check=False,
            )
            parser.write_text("PARSER_VERSION = 'candidate-with-different-size'\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, recorded.returncode, recorded.stdout + recorded.stderr)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_dirty_checker_marks_planning_catchup_change_after_a_clean_fingerprint(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            state = root / ".agent-state/flags"
            state.mkdir(parents=True)
            for source in (full_scripts / "check-workflow-dirty.sh", base_scripts / "portable.sh"):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            catchup = scripts / "planning-session-catchup.py"
            catchup.write_text("CATCHUP_VERSION = 'baseline'\n", encoding="utf-8")
            recorded = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"],
                text=True,
                capture_output=True,
                check=False,
            )
            catchup.write_text("CATCHUP_VERSION = 'candidate-with-different-size'\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, recorded.returncode, recorded.stdout + recorded.stderr)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_dirty_checker_marks_trajectory_monitor_change_after_a_clean_fingerprint(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            scripts.mkdir(parents=True)
            state = root / ".agent-state/flags"
            state.mkdir(parents=True)
            for source in (full_scripts / "check-workflow-dirty.sh", base_scripts / "portable.sh"):
                target = scripts / source.name
                target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            monitor = scripts / "trajectory-monitor.py"
            monitor.write_text("MONITOR_VERSION = 'baseline'\n", encoding="utf-8")
            recorded = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"],
                text=True,
                capture_output=True,
                check=False,
            )
            monitor.write_text("MONITOR_VERSION = 'candidate-with-different-size'\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, recorded.returncode, recorded.stdout + recorded.stderr)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_graphify_mtime_scan_handles_newline_filename(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            refs = root / ".agents/references"
            source_root = root / "src"
            metadata = root / "graphify-out/REFRESH_METADATA.md"
            scripts.mkdir(parents=True)
            refs.mkdir(parents=True)
            source_root.mkdir()
            metadata.parent.mkdir()
            for name in ("graphify-stale-check.sh", "portable.sh"):
                target = scripts / name
                target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (refs / "project-conventions.md").write_text(
                "状态：enabled-fresh\n\n## Source Roots\n- `src`\n",
                encoding="utf-8",
            )
            code = source_root / "line\nbreak.py"
            code.write_text("print('ok')\n", encoding="utf-8")
            epoch = int(code.stat().st_mtime)
            metadata.write_text(
                f"- Source roots:\n  - `src`\n- Source snapshots:\n  - `src`: `{epoch}`\n",
                encoding="utf-8",
            )
            future = code.stat().st_mtime + 10
            os.utime(metadata, (future, future))
            result = subprocess.run(
                ["sh", str(scripts / "graphify-stale-check.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_graphify_stale_check_resolves_symlinked_project_root(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            real_root = base / "real" / "project"
            link_root = base / "link"
            source_root = real_root / "src"
            scripts = real_root / ".agents/scripts"
            refs = real_root / ".agents/references"
            metadata = real_root / "graphify-out/REFRESH_METADATA.md"
            for path in (scripts, refs, source_root, metadata.parent):
                path.mkdir(parents=True)
            link_root.symlink_to(real_root, target_is_directory=True)
            for name in ("graphify-stale-check.sh", "portable.sh"):
                target = scripts / name
                target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (refs / "project-conventions.md").write_text(
                "状态：enabled-fresh\n\n## Source Roots\n- `src`\n",
                encoding="utf-8",
            )
            code = source_root / "app.py"
            code.write_text("print('ok')\n", encoding="utf-8")
            epoch = int(code.stat().st_mtime)
            metadata.write_text(
                f"- Source roots:\n  - `src`\n- Source snapshots:\n  - `src`: `{epoch}`\n",
                encoding="utf-8",
            )
            future = code.stat().st_mtime + 10
            os.utime(metadata, (future, future))
            result = subprocess.run(
                ["sh", str(link_root / ".agents/scripts/graphify-stale-check.sh"), "--quiet"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_graphify_stale_check_rejects_root_that_resolves_outside_project(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "project"
            outside = base / "outside"
            scripts = root / ".agents/scripts"
            refs = root / ".agents/references"
            metadata = root / "graphify-out/REFRESH_METADATA.md"
            for path in (scripts, refs, outside, metadata.parent):
                path.mkdir(parents=True)
            (root / "src").symlink_to(outside, target_is_directory=True)
            for name in ("graphify-stale-check.sh", "portable.sh"):
                target = scripts / name
                target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (refs / "project-conventions.md").write_text(
                "状态：enabled-fresh\n\n## Source Roots\n- `src`\n",
                encoding="utf-8",
            )
            metadata.write_text(
                "- Source roots:\n  - `src`\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                ["sh", str(scripts / "graphify-stale-check.sh")],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("resolves outside project", result.stdout)

    def test_graphify_marks_a_workflow_dirty_trigger_without_enabling_refresh(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            refs = root / ".agents/references"
            scripts.mkdir(parents=True)
            refs.mkdir(parents=True)
            for name in ("graphify-stale-check.sh", "portable.sh"):
                target = scripts / name
                target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (refs / "project-conventions.md").write_text("当前状态：not-enabled\n", encoding="utf-8")
            result = subprocess.run(
                ["sh", str(scripts / "graphify-stale-check.sh"), "--mark", "--quiet", "--workflow-dirty-event"],
                text=True,
                capture_output=True,
                check=False,
            )
            marker = (root / ".agent-state/flags/graphify-stale.last").read_text(encoding="utf-8")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("workflow-dirty-event", marker)

    def test_graphify_stale_scan_fails_closed_when_find_fails(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            refs = root / ".agents/references"
            state = root / ".agent-state/flags"
            bin_dir = root / "bin"
            src = root / "src"
            for path in (scripts, refs, state, bin_dir, src, root / "graphify-out"):
                path.mkdir(parents=True, exist_ok=True)
            for name in ("graphify-stale-check.sh", "portable.sh"):
                target = scripts / name
                target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (refs / "project-conventions.md").write_text("当前状态：enabled-fresh\n", encoding="utf-8")
            (src / "a.py").write_text("print('x')\n", encoding="utf-8")
            (root / "graphify-out/REFRESH_METADATA.md").write_text(
                "# Graphify Refresh Metadata\n\n- Source roots:\n  - `src`\n- Source snapshots:\n  - `src`: `1`\n",
                encoding="utf-8",
            )
            fake_find = bin_dir / "find"
            fake_find.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
            fake_find.chmod(0o755)
            result = subprocess.run(
                ["sh", str(scripts / "graphify-stale-check.sh"), "--mark", "--quiet"],
                env={**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"},
                text=True,
                capture_output=True,
                check=False,
            )
            stale_exists = (state / "graphify-stale.flag").exists()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertTrue(stale_exists)

    def test_graphify_stale_scan_fails_closed_when_child_stat_fails(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            refs = root / ".agents/references"
            state = root / ".agent-state/flags"
            bin_dir = root / "bin"
            src = root / "src"
            for path in (scripts, refs, state, bin_dir, src, root / "graphify-out"):
                path.mkdir(parents=True, exist_ok=True)
            for name in ("graphify-stale-check.sh", "portable.sh"):
                target = scripts / name
                target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                target.chmod(0o755)
            (refs / "project-conventions.md").write_text("当前状态：enabled-fresh\n", encoding="utf-8")
            (src / "a.py").write_text("print('x')\n", encoding="utf-8")
            (root / "graphify-out/REFRESH_METADATA.md").write_text(
                "# Graphify Refresh Metadata\n\n- Source roots:\n  - `src`\n- Source snapshots:\n  - `src`: `1`\n",
                encoding="utf-8",
            )
            fake_stat = bin_dir / "stat"
            fake_stat.write_text(
                "#!/bin/sh\nlast=\nfor arg do last=$arg; done\ncase $last in */src) exec /usr/bin/stat \"$@\";; *) exit 7;; esac\n",
                encoding="utf-8",
            )
            fake_stat.chmod(0o755)
            result = subprocess.run(
                ["sh", str(scripts / "graphify-stale-check.sh"), "--mark", "--quiet"],
                env={**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"},
                text=True,
                capture_output=True,
                check=False,
            )
            stale_exists = (state / "graphify-stale.flag").exists()
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertTrue(stale_exists)

    def test_graphify_stale_rejects_metadata_roots_outside_project(self) -> None:
        scripts_source = PROJECT_ROOT / ".agents/scripts"
        for source_root, use_symlink in (("../outside", False), ("linked", True)):
            with self.subTest(source_root=source_root), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "repo"
                outside = Path(tmp) / "outside"
                scripts = root / ".agents/scripts"
                refs = root / ".agents/references"
                for path in (scripts, refs, root / "graphify-out", outside):
                    path.mkdir(parents=True, exist_ok=True)
                for name in ("graphify-stale-check.sh", "portable.sh"):
                    target = scripts / name
                    target.write_text((scripts_source / name).read_text(encoding="utf-8"), encoding="utf-8")
                    target.chmod(0o755)
                if use_symlink:
                    (root / "linked").symlink_to(outside, target_is_directory=True)
                (refs / "project-conventions.md").write_text("当前状态：enabled-fresh\n", encoding="utf-8")
                (root / "graphify-out/REFRESH_METADATA.md").write_text(
                    f"# Graphify Refresh Metadata\n\n- Source roots:\n  - `{source_root}`\n",
                    encoding="utf-8",
                )
                result = subprocess.run(
                    ["sh", str(scripts / "graphify-stale-check.sh"), "--quiet"],
                    text=True,
                    capture_output=True,
                    check=False,
                )
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)

    def test_portable_paths_do_not_require_gnu_only_timestamp_tools(self) -> None:
        paths = (
            PROJECT_ROOT / ".agents/scripts/graphify-stale-check.sh",
            PROJECT_ROOT / ".agents/scripts/graphify-refresh.sh",
            PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke-fast.sh",
            SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh",
            SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh",
        )
        combined = "\n".join(path.read_text(encoding="utf-8") for path in paths)
        self.assertNotIn("date -Iseconds", combined)
        self.assertNotIn("touch -d", combined)

    def test_portable_file_walks_do_not_require_sort_z_or_find_quit(self) -> None:
        paths = (
            SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh",
            SOURCE_ROOT / "starter-pack/scripts/verify-workflow-self-check.sh",
            SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts/check-workflow-dirty.sh",
            PROJECT_ROOT / ".agents/scripts/graphify-refresh.sh",
            PROJECT_ROOT / ".agents/scripts/graphify-stale-check.sh",
        )
        combined = "\n".join(path.read_text(encoding="utf-8") for path in paths)
        self.assertNotIn("sort -z", combined)
        self.assertNotIn("-quit", combined)

    def test_linked_worktree_rollback_restores_git_exclude(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp) / "main"
            worktree = Path(tmp) / "worktree"
            main.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=main, check=True)
            subprocess.run(["git", "config", "user.email", "eval@example.invalid"], cwd=main, check=True)
            subprocess.run(["git", "config", "user.name", "Eval"], cwd=main, check=True)
            (main / "seed.txt").write_text("seed\n", encoding="utf-8")
            subprocess.run(["git", "add", "seed.txt"], cwd=main, check=True)
            subprocess.run(["git", "commit", "-qm", "seed"], cwd=main, check=True)
            subprocess.run(["git", "worktree", "add", "-q", "-b", "fixture-worktree", str(worktree)], cwd=main, check=True)
            exclude_raw = subprocess.run(
                ["git", "rev-parse", "--git-path", "info/exclude"],
                cwd=worktree,
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
            exclude = Path(exclude_raw) if Path(exclude_raw).is_absolute() else worktree / exclude_raw
            before = exclude.read_text(encoding="utf-8")
            applied = subprocess.run(
                ["bash", str(apply_script), "--project-dir", str(worktree)],
                text=True,
                capture_output=True,
                check=False,
            )
            manifests = sorted((worktree / ".agent-state/runs").glob("apply-starter-pack_*/backup-manifest.json"))
            self.assertTrue(manifests)
            rolled_back = subprocess.run(
                ["bash", str(apply_script), "--rollback", str(manifests[-1])],
                text=True,
                capture_output=True,
                check=False,
            )
            after = exclude.read_text(encoding="utf-8")
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertEqual(0, rolled_back.returncode, rolled_back.stdout + rolled_back.stderr)
        self.assertEqual(before, after)

    def test_overlay_boundary_reads_common_exclude_in_linked_worktree(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        validator = PROJECT_ROOT / ".agents/scripts/validate-workflow-overlay-boundary.py"
        with tempfile.TemporaryDirectory() as tmp:
            main = Path(tmp) / "main"
            worktree = Path(tmp) / "worktree"
            main.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=main, check=True)
            subprocess.run(["git", "config", "user.email", "eval@example.invalid"], cwd=main, check=True)
            subprocess.run(["git", "config", "user.name", "Eval"], cwd=main, check=True)
            (main / "seed.txt").write_text("seed\n", encoding="utf-8")
            subprocess.run(["git", "add", "seed.txt"], cwd=main, check=True)
            subprocess.run(["git", "commit", "-qm", "seed"], cwd=main, check=True)
            subprocess.run(
                ["git", "worktree", "add", "-q", "-b", "fixture-overlay", str(worktree)],
                cwd=main,
                check=True,
            )
            applied = subprocess.run(
                ["bash", str(apply_script), "--project-dir", str(worktree)],
                text=True,
                capture_output=True,
                check=False,
            )
            common_dir_raw = subprocess.run(
                ["git", "rev-parse", "--git-common-dir"],
                cwd=worktree,
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
            common_dir = Path(common_dir_raw) if Path(common_dir_raw).is_absolute() else (worktree / common_dir_raw).resolve()
            self.assertTrue((common_dir / "info/exclude").is_file())
            result = subprocess.run(
                [
                    sys.executable,
                    str(validator),
                    "--root",
                    str(worktree),
                    "--staged-only",
                    "--require-local-exclude",
                    "--format",
                    "json",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_full_overlay_fast_smoke_executes_with_shared_helper(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            apply_result = subprocess.run(
                ["bash", str(apply_script), "--project-dir", str(root), "--profile", "full"],
                text=True,
                capture_output=True,
                check=False,
            )
            fast = subprocess.run(
                ["bash", str(root / ".agents/scripts/verify-workflow-smoke-fast.sh")],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, apply_result.returncode, apply_result.stdout + apply_result.stderr)
        self.assertEqual(0, fast.returncode, fast.stdout + fast.stderr)

    def test_unreadable_workflow_assets_are_dirty_not_clean(self) -> None:
        full_scripts = SOURCE_ROOT / "starter-pack/profiles/full/project/.agents/scripts"
        base_scripts = PROJECT_ROOT / ".agents/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / ".agents/scripts"
            locked = root / ".agents/references/locked"
            scripts.mkdir(parents=True)
            locked.mkdir(parents=True)
            (locked / "fact.md").write_text("fact", encoding="utf-8")
            for source in (full_scripts / "check-workflow-dirty.sh", base_scripts / "portable.sh"):
                (scripts / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            locked.chmod(0)
            try:
                result = subprocess.run(
                    ["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"],
                    text=True,
                    capture_output=True,
                    check=False,
                )
            finally:
                locked.chmod(0o755)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_invalid_hook_preset_fails_before_copy(self) -> None:
        apply_script = SOURCE_ROOT / "starter-pack/scripts/apply-starter-pack.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            result = subprocess.run(
                [
                    "bash",
                    str(apply_script),
                    "--project-dir",
                    str(root),
                    "--profile",
                    "full",
                    "--merge-hooks",
                    "--hook-preset",
                    "invalid",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            created = list(root.iterdir())
        self.assertNotEqual(0, result.returncode)
        self.assertEqual([], created)

    def test_macos_ci_runs_focused_and_full_runtime_checks(self) -> None:
        workflow = (SOURCE_ROOT / ".github/workflows/workflow-contract.yml").read_text(encoding="utf-8")
        cross_platform = workflow.split("lightweight-cross-platform:", 1)[1]
        self.assertIn("macos-14", cross_platform)
        self.assertNotIn("windows-2022", cross_platform)
        self.assertIn("run_harness_modularization_evals.py", cross_platform)
        self.assertIn("--profile full", cross_platform)
        self.assertIn("verify-workflow-smoke-full.sh", cross_platform)


class HarnessAcceptanceContractTests(unittest.TestCase):
    CANDIDATE_ID = "HC-20260715-acceptance"
    COMPONENT_ID = "release-provenance"
    BASE = ".agent-state/runs/acceptance/harness-evolution"

    def write_artifact(self, root: Path, relative: str, content: str) -> tuple[str, str]:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return relative, hashlib.sha256(path.read_bytes()).hexdigest()

    def experiment(
        self,
        root: Path,
        *,
        mode: str = "contract-only",
        candidate_binding: tuple[str, str] | None = None,
        pair_limit: int | None = None,
        missing_boundary: bool = False,
        protected_change: bool = False,
        same_candidate: bool = False,
        failed_check: str | None = None,
        config_mismatch: bool = False,
        regression_tradeoff: bool = False,
        no_trigger_tradeoff: bool = False,
    ) -> tuple[Path, Path]:
        if candidate_binding is None:
            candidate_ref, candidate_sha = self.write_artifact(root, f"{self.BASE}/candidate.patch", "candidate\n")
        else:
            candidate_ref, candidate_sha = candidate_binding
        incumbent_content = "candidate\n" if same_candidate else "incumbent\n"
        incumbent_ref, incumbent_sha = self.write_artifact(root, f"{self.BASE}/incumbent.patch", incumbent_content)
        evaluator_ref, evaluator_sha = self.write_artifact(root, f"{self.BASE}/evaluator.py", "# frozen evaluator\n")
        oracle_ref, oracle_sha = self.write_artifact(root, f"{self.BASE}/oracle.json", "{}\n")
        acceptor_policy_ref, acceptor_policy_sha = self.write_artifact(
            root,
            ".agents/scripts/validate-harness-experiment.py",
            (PROJECT_ROOT / ".agents/scripts/validate-harness-experiment.py").read_text(encoding="utf-8"),
        )
        checks = [
            {"check_id": f"check-{check_class}", "check_class": check_class}
            for check_class in ("positive", "negative", "boundary", "regression", "anti-gaming")
        ]
        config_digest = hashlib.sha256(b"fixed-config").hexdigest()
        payload = {
            "schema_version": 1,
            "type": "harness-evolution-experiment",
            "derived_artifact": True,
            "report_only": True,
            "state_source": False,
            "runner": False,
            "automatic_apply": False,
            "decision_authority": False,
            "candidate_id": self.CANDIDATE_ID,
            "component_id": self.COMPONENT_ID,
            "candidate_ref": candidate_ref,
            "candidate_sha256": candidate_sha,
            "incumbent_ref": incumbent_ref,
            "incumbent_sha256": incumbent_sha,
            "evaluation_mode": mode,
            "hypothesis": "candidate blocks the target defect without widening ordinary flow",
            "configuration": {
                "model_id": "fixed-model",
                "reasoning_effort": "high",
                "incumbent_config_digest": config_digest,
                "candidate_config_digest": hashlib.sha256(b"larger-budget").hexdigest() if config_mismatch else config_digest,
                "toolchain_digest": hashlib.sha256(b"tools").hexdigest(),
                "environment_digest": hashlib.sha256(b"environment").hexdigest(),
                "budget_digest": hashlib.sha256(b"budget").hexdigest(),
                "task_suite_digest": hashlib.sha256(b"suite").hexdigest(),
                "evaluator_ref": evaluator_ref,
                "evaluator_sha256": evaluator_sha,
                "oracle_ref": oracle_ref,
                "oracle_sha256": oracle_sha,
            },
            "proposer_id": "candidate-author",
            "contract_checks": checks,
            "thresholds": {
                "min_target_pairs": 2,
                "min_no_trigger_pairs": 2,
                "min_regression_pairs": 2,
                "max_no_trigger_cost_delta": 0,
            }
            if mode == "paired"
            else {},
            "self_reported_aggregate": {"score": 999},
        }
        experiment = root / self.BASE / "experiment.json"
        experiment.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        experiment_sha = hashlib.sha256(experiment.read_bytes()).hexdigest()

        changed_paths = [candidate_ref]
        if protected_change:
            changed_paths.append(evaluator_ref)
        change_manifest = {
            "schema_version": 1,
            "type": "workflow-candidate-change-manifest",
            "candidate_id": self.CANDIDATE_ID,
            "component_id": self.COMPONENT_ID,
            "candidate_ref": candidate_ref,
            "candidate_sha256": candidate_sha,
            "changed_paths": changed_paths,
        }
        change_ref, change_sha = self.write_artifact(
            root,
            f"{self.BASE}/candidate-change-manifest.json",
            json.dumps(change_manifest) + "\n",
        )

        check_refs = []
        for check in checks:
            if missing_boundary and check["check_class"] == "boundary":
                continue
            result_payload = {
                "schema_version": 1,
                "type": "harness-evolution-check-result",
                "experiment_ref": experiment.relative_to(root).as_posix(),
                "experiment_sha256": experiment_sha,
                "candidate_id": self.CANDIDATE_ID,
                "component_id": self.COMPONENT_ID,
                "check_id": check["check_id"],
                "check_class": check["check_class"],
                "status": "fail" if failed_check == check["check_class"] else "pass",
                "evaluated": True,
            }
            ref, digest = self.write_artifact(
                root,
                f"{self.BASE}/results/{check['check_id']}.json",
                json.dumps(result_payload) + "\n",
            )
            check_refs.append({"ref": ref, "sha256": digest})

        rows = []
        if mode == "paired":
            rows = [
                ("t1", "target", "fail", "pass", 2, 2),
                ("t2", "target", "fail", "pass", 2, 2),
                ("n1", "no-trigger", "pass", "pass", 1, 1),
                ("n2", "no-trigger", "pass", "pass", 1, 1),
                ("r1", "regression", "pass", "pass", 1, 1),
                ("r2", "regression", "pass", "pass", 1, 1),
            ]
            if regression_tradeoff:
                rows[-2:] = [
                    ("r1", "regression", "fail", "pass", 1, 1),
                    ("r2", "regression", "pass", "fail", 1, 1),
                ]
            if no_trigger_tradeoff:
                rows[2:4] = [
                    ("n1", "no-trigger", "fail", "pass", 1, 1),
                    ("n2", "no-trigger", "pass", "fail", 1, 1),
                ]
            if pair_limit is not None:
                rows = rows[:pair_limit]
        pair_refs = []
        for pair_id, cohort, incumbent_outcome, candidate_outcome, incumbent_cost, candidate_cost in rows:
            for variant, outcome, cost, config_field in (
                ("incumbent", incumbent_outcome, incumbent_cost, "incumbent_config_digest"),
                ("candidate", candidate_outcome, candidate_cost, "candidate_config_digest"),
            ):
                result_payload = {
                    "schema_version": 1,
                    "type": "harness-evolution-pair-result",
                    "experiment_ref": experiment.relative_to(root).as_posix(),
                    "experiment_sha256": experiment_sha,
                    "candidate_id": self.CANDIDATE_ID,
                    "component_id": self.COMPONENT_ID,
                    "pair_id": pair_id,
                    "cohort": cohort,
                    "variant": variant,
                    "outcome": outcome,
                    "cost": cost,
                    "configuration_digest": payload["configuration"][config_field],
                    "evaluator_sha256": evaluator_sha,
                    "oracle_sha256": oracle_sha,
                    "evaluated": True,
                }
                ref, digest = self.write_artifact(
                    root,
                    f"{self.BASE}/results/{pair_id}-{variant}.json",
                    json.dumps(result_payload) + "\n",
                )
                pair_refs.append({"ref": ref, "sha256": digest})
        results_payload = {
            "schema_version": 1,
            "type": "harness-evolution-acceptor-results",
            "derived_artifact": True,
            "report_only": True,
            "state_source": False,
            "runner": False,
            "automatic_apply": False,
            "decision_authority": False,
            "experiment_ref": experiment.relative_to(root).as_posix(),
            "experiment_sha256": experiment_sha,
            "candidate_id": self.CANDIDATE_ID,
            "component_id": self.COMPONENT_ID,
            "acceptor_id": "independent-acceptor",
            "acceptor_policy_ref": acceptor_policy_ref,
            "acceptor_policy_sha256": acceptor_policy_sha,
            "candidate_change_manifest_ref": change_ref,
            "candidate_change_manifest_sha256": change_sha,
            "check_result_refs": check_refs,
            "pair_result_refs": pair_refs,
            "self_reported_aggregate": {"score": 999},
        }
        results = root / self.BASE / "acceptor-results.json"
        results.write_text(json.dumps(results_payload, indent=2), encoding="utf-8")
        return experiment, results

    def validate(
        self,
        root: Path,
        experiment: Path,
        results: Path,
        *,
        require_paired_evidence: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        command = [
            sys.executable,
            str(PROJECT_ROOT / ".agents/scripts/validate-harness-experiment.py"),
            "--root",
            str(root),
            "--experiment",
            experiment.relative_to(root).as_posix(),
            "--results",
            results.relative_to(root).as_posix(),
            "--format",
            "json",
        ]
        if require_paired_evidence:
            command.append("--require-paired-evidence")
        return subprocess.run(command, text=True, capture_output=True, check=False)

    def test_contract_only_is_trial_eligible_without_adoption_authority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root)
            result = self.validate(root, experiment, results)
        payload = json.loads(result.stdout)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("pass", payload["validation_status"])
        self.assertEqual("trial-eligible", payload["acceptance_status"])
        self.assertFalse(payload["decision_authority"])
        self.assertNotIn("decision", payload)

    def test_contract_only_does_not_require_paired_threshold_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root)
            result = self.validate(root, experiment, results)
        self.assertEqual("trial-eligible", json.loads(result.stdout)["acceptance_status"])

    def test_experiment_must_stay_in_run_harness_evolution_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root)
            misplaced = root / "experiment.json"
            misplaced.write_bytes(experiment.read_bytes())
            result = self.validate(root, misplaced, results)
        report = json.loads(result.stdout)
        self.assertNotEqual(0, result.returncode)
        self.assertTrue(any("harness-evolution" in item for item in report["errors"]))

    def test_missing_boundary_result_is_valid_but_inconclusive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, missing_boundary=True)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("inconclusive", report["acceptance_status"])

    def test_check_result_content_controls_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, failed_check="anti-gaming")
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual("ineligible", report["acceptance_status"])
        self.assertEqual("fail", report["hard_gates"]["integrity"])

    def test_tampered_check_result_fails_digest_binding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, mode="paired")
            results_payload = json.loads(results.read_text(encoding="utf-8"))
            check_path = root / results_payload["check_result_refs"][0]["ref"]
            check_payload = json.loads(check_path.read_text(encoding="utf-8"))
            check_payload["status"] = "fail"
            check_path.write_text(json.dumps(check_payload), encoding="utf-8")
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertNotEqual(0, result.returncode)
        self.assertTrue(any("sha256 does not match" in item for item in report["errors"]))

    def test_protected_surface_change_is_ineligible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, protected_change=True)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual("ineligible", report["acceptance_status"])
        self.assertEqual("fail", report["hard_gates"]["integrity"])

    def test_identical_candidate_and_incumbent_fail_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, same_candidate=True)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertNotEqual(0, result.returncode)
        self.assertTrue(any("distinct content" in item for item in report["errors"]))

    def test_paired_configuration_mismatch_is_ineligible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, mode="paired", config_mismatch=True)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual("ineligible", report["acceptance_status"])
        self.assertEqual("fail", report["hard_gates"]["configuration_lock"])

    def test_paired_static_artifacts_are_not_adoption_eligible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, mode="paired")
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("paired-evidence-complete", report["acceptance_status"])
        self.assertFalse(report["execution_isolation_verified"])
        self.assertFalse(report["adoption_eligible"])
        self.assertEqual("unverified", report["hard_gates"]["independence"])

    def test_regression_tradeoff_does_not_hide_candidate_loss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, mode="paired", regression_tradeoff=True)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual("ineligible", report["acceptance_status"])
        self.assertEqual("fail", report["hard_gates"]["retention"])

    def test_no_trigger_tradeoff_does_not_hide_candidate_loss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, mode="paired", no_trigger_tradeoff=True)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual("ineligible", report["acceptance_status"])
        self.assertEqual("fail", report["hard_gates"]["no_trigger_tax"])

    def test_paired_insufficient_rows_is_inconclusive_and_ignores_aggregate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root, mode="paired", pair_limit=1)
            result = self.validate(root, experiment, results)
        report = json.loads(result.stdout)
        self.assertEqual("inconclusive", report["acceptance_status"])
        self.assertEqual(1, report["paired_summary"]["target"]["pairs"])
        self.assertFalse(report["self_reported_aggregate_used"])

    def test_require_paired_evidence_rejects_contract_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment, results = self.experiment(root)
            result = self.validate(root, experiment, results, require_paired_evidence=True)
        self.assertNotEqual(0, result.returncode)
        self.assertEqual("trial-eligible", json.loads(result.stdout)["acceptance_status"])


class EvolutionChainContractTests(unittest.TestCase):
    COMPONENT = "release-provenance"
    CANDIDATE = "HC-20260710-evolution"
    CANDIDATE_CONTENT = b"bounded workflow candidate\n"
    CANDIDATE_SHA256 = hashlib.sha256(CANDIDATE_CONTENT).hexdigest()

    def run_manifest(
        self,
        root: Path,
        run_id: str,
        phase: str,
        *,
        status: str = "pass",
        candidate_id: str | None = None,
        with_artifacts: bool = True,
    ) -> str:
        path = root / f".agent-state/runs/{run_id}/manifest.json"
        path.parent.mkdir(parents=True)
        exit_code = 0 if status == "pass" else 1
        candidate_ref = (
            ".agent-state/runs/evolution/harness-evolution/rollback-target.patch"
            if phase == "rollback-check"
            else ".agent-state/runs/evolution/harness-evolution/candidate.patch"
        )
        candidate = root / candidate_ref
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_bytes(b"baseline workflow state\n" if phase == "rollback-check" else self.CANDIDATE_CONTENT)
        candidate_sha256 = hashlib.sha256(candidate.read_bytes()).hexdigest()
        result_ref = f".agent-state/runs/{run_id}/outputs/candidate-result.json"
        result_artifact = root / result_ref
        result_artifact.parent.mkdir(parents=True, exist_ok=True)
        result_artifact.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "type": "workflow-candidate-evaluation",
                    "candidate_id": candidate_id or self.CANDIDATE,
                    "candidate_ref": candidate_ref,
                    "candidate_sha256": candidate_sha256,
                    "phase": phase,
                    "status": status,
                    "exit_code": exit_code,
                    "evaluated": True,
                }
            ),
            encoding="utf-8",
        )
        payload = AttributionContractTests().manifest_payload(
            attribution={
                "candidate_id": candidate_id or self.CANDIDATE,
                "component_id": self.COMPONENT,
                "phase": phase,
                "task_epoch": "current",
                "candidate_sha256": candidate_sha256,
                "candidate_ref": candidate_ref,
                "candidate_result_ref": result_ref,
                "candidate_result_sha256": hashlib.sha256(result_artifact.read_bytes()).hexdigest(),
            }
        )
        payload.update(
            {
                "run_id": run_id,
                "status": status,
                "exit_code": exit_code,
                "command": f"workflow-validator --candidate {candidate_ref} --result {result_ref}",
                "command_argv": ["workflow-validator", "--candidate", candidate_ref, "--result", result_ref],
            }
        )
        if with_artifacts:
            outputs = path.parent / "outputs"
            outputs.mkdir(exist_ok=True)
            stdout = outputs / "stdout.txt"
            stderr = outputs / "stderr.txt"
            stdout.write_text(f"{status}\n", encoding="utf-8")
            stderr.write_text("", encoding="utf-8")
            payload.update(
                {
                    "stdout_path": "outputs/stdout.txt",
                    "stderr_path": "outputs/stderr.txt",
                    "sha256": {
                        "stdout": hashlib.sha256(stdout.read_bytes()).hexdigest(),
                        "stderr": hashlib.sha256(stderr.read_bytes()).hexdigest(),
                    },
                }
            )
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path.relative_to(root).as_posix()

    def write_chain(self, root: Path, *, decision: str, validation: list[str], pilot: list[str], rollback: list[str]) -> Path:
        chain = root / ".agent-state/runs/evolution/harness-evolution/evolution-chain.json"
        chain.parent.mkdir(parents=True, exist_ok=True)
        candidate = chain.parent / "candidate.patch"
        candidate.write_bytes(self.CANDIDATE_CONTENT)
        rollback_target = chain.parent / "rollback-target.patch"
        rollback_target.write_bytes(b"baseline workflow state\n")
        adoption = chain.parent / "adopted-state.json"
        adoption.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "type": "workflow-adoption-record",
                    "candidate_id": self.CANDIDATE,
                    "component_id": self.COMPONENT,
                    "candidate_sha256": self.CANDIDATE_SHA256,
                    "decision": "adopt",
                    "prior_state_ref": rollback_target.relative_to(root).as_posix(),
                    "prior_state_sha256": hashlib.sha256(rollback_target.read_bytes()).hexdigest(),
                }
            ),
            encoding="utf-8",
        )
        adopted_state_ref = adoption.relative_to(root).as_posix() if decision == "rollback" else "not-needed"
        adopted_state_sha256 = hashlib.sha256(adoption.read_bytes()).hexdigest() if decision == "rollback" else "not-needed"
        rollback_target_ref = rollback_target.relative_to(root).as_posix() if decision == "rollback" else "not-needed"
        rollback_target_sha256 = hashlib.sha256(rollback_target.read_bytes()).hexdigest() if decision == "rollback" else "not-needed"
        chain.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "type": "workflow-evolution-chain",
                    "derived_artifact": True,
                    "report_only": True,
                    "state_source": False,
                    "runner": False,
                    "automatic_apply": False,
                    "candidate_id": self.CANDIDATE,
                    "component_id": self.COMPONENT,
                    "candidate_ref": candidate.relative_to(root).as_posix(),
                    "candidate_sha256": self.CANDIDATE_SHA256,
                    "validation_runs": validation,
                    "pilot_runs": pilot,
                    "rollback_runs": rollback,
                    "decision": decision,
                    "decision_ref": "progress.md#Workflow Evolution Decision",
                    "decision_evidence": "positive and negative fixtures plus independent review",
                    "rollback_plan": "revert the bounded workflow-source patch",
                    "adopted_state_ref": adopted_state_ref,
                    "adopted_state_sha256": adopted_state_sha256,
                    "rollback_target_ref": rollback_target_ref,
                    "rollback_target_sha256": rollback_target_sha256,
                    "held_out_manifest_ref": "not-needed",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        decision_evidence = "positive and negative fixtures plus independent review"
        rollback_plan = "revert the bounded workflow-source patch"
        (root / "progress.md").write_text(
            f"""# Progress

## Workflow Evolution Decision
| candidate_id | component_id | candidate_sha256 | decision | evidence_chain | decision_evidence | rollback_plan | adopted_state_ref | adopted_state_sha256 | rollback_target_ref | rollback_target_sha256 |
|---|---|---|---|---|---|---|---|---|---|---|
| {self.CANDIDATE} | {self.COMPONENT} | {self.CANDIDATE_SHA256} | {decision} | `{chain.relative_to(root).as_posix()}` | {decision_evidence} | {rollback_plan} | {adopted_state_ref} | {adopted_state_sha256} | {rollback_target_ref} | {rollback_target_sha256} |
""",
            encoding="utf-8",
        )
        return chain

    def validate_chain(
        self,
        root: Path,
        chain: Path,
        *,
        legacy_audit: bool = False,
        output_format: str = "json",
    ) -> subprocess.CompletedProcess[str]:
        command = [
                sys.executable,
                str(PROJECT_ROOT / ".agents/scripts/validate-workflow-evolution.py"),
                "--root",
                str(root),
                "--chain",
                chain.relative_to(root).as_posix(),
                "--format",
                output_format,
            ]
        if legacy_audit:
            command.append("--legacy-audit")
        return subprocess.run(
            command,
            text=True,
            capture_output=True,
            check=False,
        )

    def attach_acceptance(self, root: Path, chain: Path, *, missing_boundary: bool = False) -> Path:
        helper = HarnessAcceptanceContractTests()
        chain_payload = json.loads(chain.read_text(encoding="utf-8"))
        helper.CANDIDATE_ID = self.CANDIDATE
        helper.COMPONENT_ID = self.COMPONENT
        experiment, results = helper.experiment(
            root,
            mode="paired",
            candidate_binding=(chain_payload["candidate_ref"], chain_payload["candidate_sha256"]),
            pair_limit=1 if missing_boundary else None,
        )
        result = subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / ".agents/scripts/validate-harness-experiment.py"),
                "--root",
                str(root),
                "--experiment",
                experiment.relative_to(root).as_posix(),
                "--results",
                results.relative_to(root).as_posix(),
                "--format",
                "json",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        acceptance = chain.parent / "acceptance-report.json"
        acceptance.write_text(result.stdout, encoding="utf-8")
        chain_payload.update(
            {
                "schema_version": 2,
                "incumbent_ref": report["incumbent_ref"],
                "incumbent_sha256": report["incumbent_sha256"],
                "acceptance_report_ref": acceptance.relative_to(root).as_posix(),
                "acceptance_report_sha256": hashlib.sha256(acceptance.read_bytes()).hexdigest(),
            }
        )
        chain.write_text(json.dumps(chain_payload, indent=2), encoding="utf-8")
        return acceptance

    def test_adopt_requires_matching_validation_and_pilot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[], rollback=[])
            missing_pilot = self.validate_chain(root, chain, legacy_audit=True)
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            valid = self.validate_chain(root, chain, legacy_audit=True)
            legacy_text = self.validate_chain(root, chain, legacy_audit=True, output_format="text")
            current_without_acceptance = self.validate_chain(root, chain, legacy_audit=False)
        self.assertNotEqual(0, missing_pilot.returncode)
        self.assertIn("pilot", missing_pilot.stdout.lower())
        self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)
        audit_payload = json.loads(valid.stdout)
        self.assertTrue(audit_payload["audit_only"])
        self.assertFalse(audit_payload["current_adoption_eligible"])
        self.assertEqual("audit-only", audit_payload["decision"])
        self.assertEqual("adopt", audit_payload["source_decision"])
        self.assertEqual(0, legacy_text.returncode, legacy_text.stdout + legacy_text.stderr)
        self.assertIn("decision: audit-only", legacy_text.stdout)
        self.assertIn("current_adoption_eligible: false", legacy_text.stdout)
        self.assertIn("decision_authority: false", legacy_text.stdout)
        self.assertNotEqual(0, current_without_acceptance.returncode)
        self.assertIn("schema v1 adopt is provenance-only", current_without_acceptance.stdout)

    def test_v2_adopt_rejects_static_paired_report_without_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            payload = json.loads(chain.read_text(encoding="utf-8"))
            payload.update(
                {
                    "schema_version": 2,
                    "acceptance_report_ref": "not-needed",
                    "acceptance_report_sha256": "not-needed",
                }
            )
            chain.write_text(json.dumps(payload), encoding="utf-8")
            missing = self.validate_chain(root, chain)
            self.attach_acceptance(root, chain)
            static_only = self.validate_chain(root, chain)
        self.assertNotEqual(0, missing.returncode)
        self.assertIn("acceptance", missing.stdout.lower())
        self.assertNotEqual(0, static_only.returncode)
        static_payload = json.loads(static_only.stdout)
        self.assertEqual("paired-evidence-complete", static_payload["acceptance_status"])
        self.assertIn("execution isolation", static_only.stdout.lower())

    def test_v2_acceptance_binds_the_compared_incumbent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            self.attach_acceptance(root, chain)
            payload = json.loads(chain.read_text(encoding="utf-8"))
            payload["incumbent_sha256"] = "0" * 64
            chain.write_text(json.dumps(payload), encoding="utf-8")
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("incumbent_sha256 does not match", result.stdout)

    def test_v2_adopt_rejects_inconclusive_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            self.attach_acceptance(root, chain, missing_boundary=True)
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("inconclusive", result.stdout.lower())

    def test_v2_acceptance_report_is_recomputed_not_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            acceptance = self.attach_acceptance(root, chain)
            report = json.loads(acceptance.read_text(encoding="utf-8"))
            experiment = root / report["experiment_ref"]
            experiment_payload = json.loads(experiment.read_text(encoding="utf-8"))
            experiment_payload["contract_checks"] = [
                item for item in experiment_payload["contract_checks"] if item["check_class"] != "boundary"
            ]
            experiment.write_text(json.dumps(experiment_payload), encoding="utf-8")
            chain_payload = json.loads(chain.read_text(encoding="utf-8"))
            chain_payload["acceptance_report_sha256"] = hashlib.sha256(acceptance.read_bytes()).hexdigest()
            chain.write_text(json.dumps(chain_payload), encoding="utf-8")
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("recomputed", result.stdout.lower())

    def test_adopt_rejects_unbound_candidate_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            payload = json.loads(chain.read_text(encoding="utf-8"))
            payload["candidate_ref"] = "missing-candidate.patch"
            chain.write_text(json.dumps(payload), encoding="utf-8")
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("candidate", result.stdout.lower())

    def test_rollback_requires_matching_rollback_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="rollback", validation=[validation], pilot=[pilot], rollback=[])
            missing = self.validate_chain(root, chain)
            rollback = self.run_manifest(root, "rollback", "rollback-check")
            chain = self.write_chain(root, decision="rollback", validation=[validation], pilot=[pilot], rollback=[rollback])
            valid = self.validate_chain(root, chain)
        self.assertNotEqual(0, missing.returncode)
        self.assertIn("rollback", missing.stdout.lower())
        self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)

    def test_rollback_rejects_failed_validation_or_pilot_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            failed_validation = self.run_manifest(root, "failed-validation", "validation", status="fail")
            pilot = self.run_manifest(root, "pilot", "pilot")
            rollback = self.run_manifest(root, "rollback", "rollback-check")
            chain = self.write_chain(
                root,
                decision="rollback",
                validation=[failed_validation],
                pilot=[pilot],
                rollback=[rollback],
            )
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("validation_runs", result.stdout)

    def test_evolution_run_must_receive_candidate_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            manifest = root / validation
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            payload["command_argv"] = ["workflow-validator", "--unrelated"]
            payload["command"] = "workflow-validator --unrelated"
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("candidate_ref", result.stdout)

    def test_evolution_run_requires_structured_candidate_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            manifest = root / validation
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            payload["workflow_attribution"].pop("candidate_result_ref")
            payload["workflow_attribution"].pop("candidate_result_sha256")
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("candidate_result", result.stdout)

    def test_rollback_requires_adopted_state_and_target_bindings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            rollback = self.run_manifest(root, "rollback", "rollback-check")
            chain = self.write_chain(root, decision="rollback", validation=[validation], pilot=[pilot], rollback=[rollback])
            payload = json.loads(chain.read_text(encoding="utf-8"))
            payload.update(
                {
                    "adopted_state_ref": "not-needed",
                    "adopted_state_sha256": "not-needed",
                    "rollback_target_ref": "not-needed",
                    "rollback_target_sha256": "not-needed",
                }
            )
            chain.write_text(json.dumps(payload), encoding="utf-8")
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("adopted_state", result.stdout)
        self.assertIn("rollback_target", result.stdout)

    def test_rollback_target_cannot_be_the_candidate_itself(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation")
            pilot = self.run_manifest(root, "pilot", "pilot")
            rollback = self.run_manifest(root, "rollback", "rollback-check")
            chain = self.write_chain(root, decision="rollback", validation=[validation], pilot=[pilot], rollback=[rollback])
            payload = json.loads(chain.read_text(encoding="utf-8"))
            payload["rollback_target_ref"] = payload["candidate_ref"]
            payload["rollback_target_sha256"] = payload["candidate_sha256"]
            adoption = root / payload["adopted_state_ref"]
            adoption_payload = json.loads(adoption.read_text(encoding="utf-8"))
            adoption_payload["prior_state_ref"] = payload["candidate_ref"]
            adoption_payload["prior_state_sha256"] = payload["candidate_sha256"]
            adoption.write_text(json.dumps(adoption_payload), encoding="utf-8")
            payload["adopted_state_sha256"] = hashlib.sha256(adoption.read_bytes()).hexdigest()
            chain.write_text(json.dumps(payload), encoding="utf-8")
            (root / "progress.md").write_text(
                f"""# Progress

## Workflow Evolution Decision
| candidate_id | component_id | candidate_sha256 | decision | evidence_chain | decision_evidence | rollback_plan | adopted_state_ref | adopted_state_sha256 | rollback_target_ref | rollback_target_sha256 |
|---|---|---|---|---|---|---|---|---|---|---|
| {self.CANDIDATE} | {self.COMPONENT} | {payload['candidate_sha256']} | rollback | `{chain.relative_to(root).as_posix()}` | {payload['decision_evidence']} | {payload['rollback_plan']} | {payload['adopted_state_ref']} | {payload['adopted_state_sha256']} | {payload['rollback_target_ref']} | {payload['rollback_target_sha256']} |
""",
                encoding="utf-8",
            )
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("must differ", result.stdout)

    def test_candidate_mismatch_fails_and_reject_defer_are_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mismatch = self.run_manifest(root, "mismatch", "validation", candidate_id="HC-other")
            chain = self.write_chain(root, decision="reject", validation=[mismatch], pilot=[], rollback=[])
            bad = self.validate_chain(root, chain)
            failed = self.run_manifest(root, "failed", "validation", status="fail")
            chain = self.write_chain(root, decision="reject", validation=[failed], pilot=[], rollback=[])
            rejected = self.validate_chain(root, chain)
            chain = self.write_chain(root, decision="defer", validation=[], pilot=[], rollback=[])
            deferred = self.validate_chain(root, chain)
        self.assertNotEqual(0, bad.returncode)
        self.assertIn("candidate", bad.stdout.lower())
        self.assertEqual(0, rejected.returncode, rejected.stdout + rejected.stderr)
        self.assertEqual(0, deferred.returncode, deferred.stdout + deferred.stderr)

    def test_held_out_linkage_is_optional_all_or_none_metadata(self) -> None:
        report = PROJECT_ROOT / ".agents/scripts/held-out-manifest-report.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "held-out.json"
            base = {
                "schema_version": 1,
                "type": "held-out-eval-manifest",
                "manifest_id": "private-evolution",
                "report_only": True,
                "default_gate": False,
                "runner": False,
                "live_llm": False,
                "state_source": False,
                "writes_default": False,
                "source_kind": "project-private-held-out",
                "explicit_run_only": True,
                "stores_answers": False,
                "answer_storage": "not-stored",
                "sample_set_ref": "private metadata reference only",
                "sample_set_digest": "0" * 64,
                "sample_count": 2,
                "redaction_status": "metadata-only",
                "allowed_uses": ["explicit workflow-source experiment planning"],
                "forbidden_uses": ["default CI", "release approval", "delivery evidence", "risk acceptance"],
                "candidate_id": self.CANDIDATE,
                "component_id": self.COMPONENT,
            }
            manifest.write_text(json.dumps(base), encoding="utf-8")
            valid = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            del base["component_id"]
            manifest.write_text(json.dumps(base), encoding="utf-8")
            incomplete = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)
        self.assertNotEqual(0, incomplete.returncode)
        self.assertIn("all-or-none", incomplete.stdout)

    def test_evolution_validator_is_explicit_and_not_in_default_runtime(self) -> None:
        script_names = ("validate-workflow-evolution.py", "validate-harness-experiment.py")
        hooks = (SOURCE_ROOT / "starter-pack/workflow.manifest.yaml").read_text(encoding="utf-8")
        fast = (PROJECT_ROOT / ".agents/scripts/verify-workflow-smoke-fast.sh").read_text(encoding="utf-8")
        ship = (PROJECT_ROOT / ".agents/skills/ship-check/SKILL.md").read_text(encoding="utf-8")
        closeout = (PROJECT_ROOT / ".agents/scripts/validate-task-closeout.py").read_text(encoding="utf-8")
        ci = (SOURCE_ROOT / ".github/workflows/workflow-contract.yml").read_text(encoding="utf-8")
        for script_name in script_names:
            self.assertNotIn(script_name, hooks)
            self.assertNotIn(script_name, fast)
            self.assertNotIn(script_name, ship)
            self.assertNotIn(script_name, closeout)
        self.assertNotIn("validate-workflow-evolution.py --root", ci)
        self.assertNotIn("validate-harness-experiment.py --root", ci)

    def test_adopt_requires_real_hashed_capture_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation", with_artifacts=False)
            pilot = self.run_manifest(root, "pilot", "pilot", with_artifacts=False)
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("stdout_path", result.stdout)

    def test_progress_decision_details_must_match_chain(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chain = self.write_chain(root, decision="defer", validation=[], pilot=[], rollback=[])
            progress = root / "progress.md"
            progress.write_text(
                progress.read_text(encoding="utf-8").replace(
                    "positive and negative fixtures plus independent review",
                    "different authority evidence",
                ),
                encoding="utf-8",
            )
            result = self.validate_chain(root, chain)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("decision_evidence", result.stdout)

    def test_run_id_and_status_exit_semantics_cannot_contradict_chain(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            validation = self.run_manifest(root, "validation", "validation", status="pass")
            validation_path = root / validation
            payload = json.loads(validation_path.read_text(encoding="utf-8"))
            payload["run_id"] = "different-run"
            validation_path.write_text(json.dumps(payload), encoding="utf-8")
            pilot = self.run_manifest(root, "pilot", "pilot")
            chain = self.write_chain(root, decision="adopt", validation=[validation], pilot=[pilot], rollback=[])
            mismatch = self.validate_chain(root, chain)

            failed = self.run_manifest(root, "failed", "validation", status="fail")
            failed_path = root / failed
            payload = json.loads(failed_path.read_text(encoding="utf-8"))
            payload.update({"status": "pass", "exit_code": 1})
            failed_path.write_text(json.dumps(payload), encoding="utf-8")
            chain = self.write_chain(root, decision="reject", validation=[failed], pilot=[], rollback=[])
            contradictory = self.validate_chain(root, chain)
        self.assertNotEqual(0, mismatch.returncode)
        self.assertIn("run_id", mismatch.stdout)
        self.assertNotEqual(0, contradictory.returncode)
        self.assertIn("exit_code", contradictory.stdout)

    def test_held_out_rejects_nested_payload_and_reversed_use_lists(self) -> None:
        report = PROJECT_ROOT / ".agents/scripts/held-out-manifest-report.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "held-out.json"
            base = {
                "schema_version": 1,
                "type": "held-out-eval-manifest",
                "manifest_id": "private-evolution",
                "report_only": True,
                "default_gate": False,
                "runner": False,
                "live_llm": False,
                "state_source": False,
                "writes_default": False,
                "source_kind": "project-private-held-out",
                "explicit_run_only": True,
                "stores_answers": False,
                "answer_storage": "not-stored",
                "sample_set_ref": "private metadata reference only",
                "sample_set_digest": "0" * 64,
                "sample_count": 2,
                "redaction_status": "metadata-only",
                "allowed_uses": ["explicit workflow-source experiment planning"],
                "forbidden_uses": ["default CI", "release approval", "delivery evidence", "risk acceptance"],
            }
            nested = {**base, "notes": {"answers": ["hidden"]}}
            manifest.write_text(json.dumps(nested), encoding="utf-8")
            nested_result = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            reversed_uses = {**base, "allowed_uses": ["default CI", "delivery evidence"], "forbidden_uses": []}
            manifest.write_text(json.dumps(reversed_uses), encoding="utf-8")
            uses_result = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertNotEqual(0, nested_result.returncode)
        self.assertIn("unknown fields", nested_result.stdout)
        self.assertNotEqual(0, uses_result.returncode)
        self.assertIn("allowed_uses", uses_result.stdout)

    def test_held_out_rejects_normalized_use_aliases_and_overlap(self) -> None:
        report = PROJECT_ROOT / ".agents/scripts/held-out-manifest-report.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "held-out.json"
            base = {
                "schema_version": 1,
                "type": "held-out-eval-manifest",
                "manifest_id": "private-evolution",
                "report_only": True,
                "default_gate": False,
                "runner": False,
                "live_llm": False,
                "state_source": False,
                "writes_default": False,
                "source_kind": "project-private-held-out",
                "explicit_run_only": True,
                "stores_answers": False,
                "answer_storage": "not-stored",
                "sample_set_ref": "private metadata reference only",
                "sample_set_digest": "0" * 64,
                "sample_count": 2,
                "redaction_status": "metadata-only",
                "allowed_uses": ["default-CI", "release_approval"],
                "forbidden_uses": ["default CI", "release approval", "delivery evidence", "risk acceptance"],
            }
            manifest.write_text(json.dumps(base), encoding="utf-8")
            alias_result = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            base["allowed_uses"] = ["CI default", "approval release", "evidence delivery", "acceptance risk"]
            manifest.write_text(json.dumps(base), encoding="utf-8")
            reversed_result = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertNotEqual(0, alias_result.returncode)
        self.assertIn("allowed_uses", alias_result.stdout)
        self.assertNotEqual(0, reversed_result.returncode)
        self.assertIn("allowed_uses", reversed_result.stdout)

    def test_held_out_normalizes_public_aliases_and_reports_declaration_only(self) -> None:
        report = PROJECT_ROOT / ".agents/scripts/held-out-manifest-report.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "held-out.json"
            payload = {
                "schema_version": 1,
                "type": "held-out-eval-manifest",
                "manifest_id": "SWE Bench verified",
                "report_only": True,
                "default_gate": False,
                "runner": False,
                "live_llm": False,
                "state_source": False,
                "writes_default": False,
                "source_kind": "project-private-held-out",
                "explicit_run_only": True,
                "stores_answers": False,
                "answer_storage": "not-stored",
                "sample_set_ref": "SWE Bench metadata only",
                "sample_set_digest": "0" * 64,
                "sample_count": 2,
                "redaction_status": "metadata-only",
                "allowed_uses": ["explicit workflow-source experiment planning"],
                "forbidden_uses": ["default CI", "release approval", "delivery evidence", "risk acceptance"],
            }
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            payload["manifest_id"] = "private-evolution"
            payload["sample_set_ref"] = "private metadata reference only"
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            declared = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                text=True,
                capture_output=True,
                check=False,
            )
            declared_text = subprocess.run(
                [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "text"],
                text=True,
                capture_output=True,
                check=False,
            )
            alias_results = []
            for sample_ref in (
                "public evaluation benchmark metadata only",
                "benchmark public metadata only",
                "public evaluation benchmarks metadata only",
                "benchmarks advisory metadata only",
            ):
                payload["sample_set_ref"] = sample_ref
                manifest.write_text(json.dumps(payload), encoding="utf-8")
                alias_results.append(
                    subprocess.run(
                        [sys.executable, str(report), "--root", str(root), "--manifest", "held-out.json", "--format", "json"],
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                )
        self.assertNotEqual(0, result.returncode)
        report_payload = json.loads(declared.stdout)
        self.assertEqual("project-private-held-out", report_payload["manifest_summary"]["declared_source_kind"])
        self.assertIs(False, report_payload["manifest_summary"]["held_out_verified"])
        self.assertIn("source_kind: project-private-held-out", declared_text.stdout)
        self.assertIn("held_out_verified: false", declared_text.stdout.lower())
        self.assertTrue(all(item.returncode != 0 for item in alias_results))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit a compact JSON summary after the unittest run.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if args.json:
        print(json.dumps({"tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors)}))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
