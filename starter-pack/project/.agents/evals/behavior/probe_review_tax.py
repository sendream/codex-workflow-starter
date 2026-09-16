#!/usr/bin/env python3
"""Before/after probe for the review-tax slice.

This is a local oracle: it records current selector, planning-hook, dirty-checker,
AGENTS.md, installer-contract, and profile-smoke behavior for the P0/P1 items.
It is not a Codex session trajectory test.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


REPO = Path(__file__).resolve().parents[5]
PROJECT = REPO / "starter-pack" / "project"
SCRIPTS = PROJECT / ".agents" / "scripts"
FULL_SCRIPTS = REPO / "starter-pack" / "profiles" / "full" / "project" / ".agents" / "scripts"
SELECTOR = SCRIPTS / "context-select.py"
PLANNING = FULL_SCRIPTS / "planning-hook.py"
DIRTY = FULL_SCRIPTS / "check-workflow-dirty.sh"
PORTABLE = SCRIPTS / "portable.sh"
STATE_COMPAT = SCRIPTS / "state-compat.py"


def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, check=False)


def select(*args: str) -> dict:
    result = run([sys.executable, str(SELECTOR), "--root", str(PROJECT), "--format", "json", *args])
    payload = json.loads(result.stdout or "{}")
    payload["_returncode"] = result.returncode
    payload["_stderr"] = result.stderr.strip()
    return payload


def gate_ids(payload: dict) -> list[str]:
    return [card["id"] for card in payload.get("selected_gate_cards", [])]


def must(payload: dict) -> list[str]:
    return [item["path"] for item in payload.get("must_read", [])]


def cond(payload: dict) -> list[str]:
    return [item["path"] for item in payload.get("conditional_read", [])]


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def three_files(root: Path, *, task_id: str, lifecycle: str) -> None:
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
- Lifecycle state: `{lifecycle}`
- Next Action: continue slice
""",
    )
    write(
        root / "findings.md",
        f"""# Findings

## Active Task

- Active task id: `{task_id}`
""",
    )


def probe_selector() -> dict[str, object]:
    cases = []
    specs = [
        ("neg-generic-review", ["--prompt", "只读看这 15 行改动"]),
        ("neg-review-keyword-not-g16", ["--prompt", "请审查这 15 行改动"]),
        ("neg-focused-test", ["--prompt", "跑已有测试验证这次单函数修复"]),
        ("neg-requirement-word", ["--prompt", "按验收标准跑现有单元测试"]),
        ("neg-cross-package-word", ["--task-class", "complex", "--impact-scope", "cross-package", "--prompt", "修一个已定位的跨包调用，不扩大范围"]),
        ("neg-impact-surface-word", ["--task-class", "complex", "--prompt", "先看影响面再决定要不要改"]),
        ("pos-explicit-reviewer", ["--prompt", "请启动只读挑战 Role Reviewer"]),
        ("pos-clarification-ambiguity", ["--prompt", "验收标准有歧义，先澄清目标再实现"]),
        ("pos-scope-expand", ["--task-class", "complex", "--prompt", "当前改动超出 Minimal file set，正在跨模块扩大"]),
        ("pos-structural-index", ["--task-class", "complex", "--prompt", "显式查询 structural index / codegraph"]),
        ("pos-unlocated-bug-prompt", ["--prompt", "有个失败测试，还不知道函数在哪，先搜一下再修"]),
    ]
    for name, args in specs:
        payload = select(*args)
        cases.append(
            {
                "name": name,
                "task_class": payload.get("inputs", {}).get("task_class"),
                "used_active_task": payload.get("inputs", {}).get("used_active_task_routing"),
                "gates": gate_ids(payload),
                "must_read": must(payload),
                "conditional_read": cond(payload),
                "structural_index_decision": payload.get("structural_index_decision"),
            }
        )
    return {"cases": cases}


def probe_agents_md() -> dict[str, bool]:
    text = (PROJECT / "AGENTS.md").read_text(encoding="utf-8")
    return {
        "forces_unlocated_defect_to_complex": "根因或改动文件尚未定位" in text and "complex-task path 起步" in text,
        "routing_table_tests_to_context_memory": "构建、测试、部署" in text or "构建、测试、部署、SSH" in text,
        "maintain_active_reads_core_templates": "维护 active complex task 三文件" in text and "三份 core template" in text,
    }


def probe_planning_hook() -> dict[str, object]:
    tmp = Path(tempfile.mkdtemp(prefix="planning-hook-probe-"))
    shutil.copy(PLANNING, tmp / "planning-hook.py")
    for name in (
        "current_task_snapshot.py",
        "workflow_routing.py",
        "context_selection_contract.py",
        "markdown_table.py",
        "markdown_document.py",
    ):
        src = SCRIPTS / name
        if src.is_file():
            shutil.copy(src, tmp / name)
    results = {}
    for lifecycle in ("in_progress", "archived", "submitted"):
        root = tmp / lifecycle
        three_files(root, task_id=f"task-{lifecycle}", lifecycle=lifecycle)
        proc = run([sys.executable, str(tmp / "planning-hook.py"), "status", str(root)])
        results[lifecycle] = {
            "stdout": proc.stdout.strip(),
            "mentions_active_plan": "存在 active plan" in proc.stdout,
        }
    shutil.rmtree(tmp, ignore_errors=True)
    return results


def probe_dirty_legacy() -> dict[str, object]:
    tmp = Path(tempfile.mkdtemp(prefix="dirty-probe-"))
    scripts = tmp / ".agents" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(DIRTY, scripts / "check-workflow-dirty.sh")
    shutil.copy(PORTABLE, scripts / "portable.sh")
    if STATE_COMPAT.is_file():
        shutil.copy(STATE_COMPAT, scripts / "state-compat.py")
    py_compat = SCRIPTS / "state_compat.py"
    if py_compat.is_file():
        shutil.copy(py_compat, scripts / "state_compat.py")
    os.chmod(scripts / "check-workflow-dirty.sh", 0o755)
    first = run(["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"], cwd=tmp)
    legacy = tmp / ".agents" / "state"
    legacy.mkdir(parents=True, exist_ok=True)
    (legacy / "workflow-dirty.flag").write_text("legacy dirty\n", encoding="utf-8")
    second = run(["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"], cwd=tmp)
    third = run(["sh", str(scripts / "check-workflow-dirty.sh"), "--record-clean"], cwd=tmp)
    fourth = run(["sh", str(scripts / "check-workflow-dirty.sh"), "--quiet"], cwd=tmp)
    leftover = (legacy / "workflow-dirty.flag").exists()
    shutil.rmtree(tmp, ignore_errors=True)
    return {
        "record_clean_exit": first.returncode,
        "legacy_present_quiet_exit0_means_dirty": second.returncode,
        "record_clean_after_legacy_exit": third.returncode,
        "second_quiet_after_record_clean_exit": fourth.returncode,
        "legacy_flag_left_after_record_clean": leftover,
        "legacy_quiet_stderr": second.stderr.strip()[:300],
        "legacy_quiet_stdout": second.stdout.strip()[:300],
    }


def probe_profile_smokes_require_evals() -> dict[str, object]:
    doc = (REPO / "starter-pack/profiles/document-ingestion/project/.agents/scripts/verify-document-ingestion-smoke.sh").read_text(encoding="utf-8")
    win = (REPO / "starter-pack/profiles/windows-browser-regression/project/.agents/scripts/verify-windows-browser-regression-smoke.sh").read_text(encoding="utf-8")
    full = (REPO / "starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh").read_text(encoding="utf-8")
    installer = (REPO / "starter-pack/scripts/apply-starter-pack.sh").read_text(encoding="utf-8")
    audit = (REPO / "starter-pack/scripts/workflow-sync-audit.py").read_text(encoding="utf-8")
    return {
        "document_smoke_requires_case_23": ".agents/evals/case-23-document-ingestion.md" in doc,
        "windows_smoke_requires_case_10": ".agents/evals/case-10-windows-browser-regression.md" in win,
        "full_smoke_hardcodes_preset_full": 'assert "CODEX_WORKFLOW_HOOK_PRESET=full" in entries' in full,
        "installer_default_hook_preset_full": 'HOOK_PRESET="full"' in installer,
        "installer_skips_evals_without_assurance": ".agents/evals|.agents/evals/*" in installer,
        "audit_has_no_assurance_filter": "read_install_contract" not in audit,
        "audit_protects_tooling_map": '".agents/references/tooling-map.md"' in audit,
        "installer_protects_tooling_map": "tooling-map.md" in installer,
        "installer_skips_compat_skills": "compatibility skill; not distributed on new installs" in installer,
    }


def main() -> int:
    report = {
        "commit": "070c71b98c01912b5dbfbf03d7f020ec1b010a06",
        "agents_md": probe_agents_md(),
        "selector": probe_selector(),
        "planning_hook": probe_planning_hook(),
        "dirty_legacy": probe_dirty_legacy(),
        "contracts": probe_profile_smokes_require_evals(),
    }
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
