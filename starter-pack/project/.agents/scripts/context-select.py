#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import workflow_routing as wr


DEFAULT_BUDGETS = {
    "fast": 8000,
    "standard": 12000,
    "high": 20000,
    "release": 20000,
}

BASE_FORBIDDEN = (
    ".agent-state/** raw logs",
    ".agents/tasks/** full archives",
    "graphify-out/**",
    ".codegraph/**",
    "codegraph-out/**",
    "node_modules/**",
    "dist/**",
    "build/**",
    "target/**",
    "coverage/**",
)


@dataclass
class ContextItem:
    path: str
    reason: str


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def file_estimated_tokens(root: Path, path: str) -> int:
    target = root / path
    if not target.is_file():
        return 0
    try:
        return max(1, target.stat().st_size // 4)
    except OSError:
        return 0


def normalize(value: str | None) -> str:
    return (value or "").strip().lower()


def contains_any(text: str, patterns: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(pattern in lowered for pattern in patterns)


def is_doc_only_prompt(prompt: str) -> bool:
    return contains_any(
        prompt,
        (
            "文档",
            "说明",
            "readme",
            "docs",
            "documentation",
            "typo",
            "错别字",
            "拼写",
            "copy",
            "label",
            "标题",
            "描述",
        ),
    ) and not contains_any(
        prompt,
        (
            "external-system",
            "external system",
            "外部系统",
            "生产",
            "prod",
            "production",
            "rollback",
            "回滚",
            "artifact",
            "交付包",
            "发布包",
            "上线",
            "发版",
        ),
    )


def has_release_signal(prompt: str) -> bool:
    if not contains_any(prompt, ("release", "deploy", "发布", "部署", "交付")):
        return False
    return not is_doc_only_prompt(prompt)


def infer_task_class(prompt: str, explicit: str | None) -> str:
    value = normalize(explicit)
    if value in {"fast", "complex", "review", "release", "workflow"}:
        return value
    if has_release_signal(prompt):
        return "release"
    if contains_any(prompt, ("review", "audit", "审查", "评估", "复盘", "核查")):
        return "review"
    if contains_any(prompt, ("workflow", "starter-pack", "validator", "工作流")):
        return "workflow"
    if contains_any(prompt, ("跨模块", "迁移", "重构", "多阶段", "handoff")):
        return "complex"
    return "fast"


def inferred_routing(
    root: Path,
    risk_tier: str | None,
    impact_scope: str | None,
    task_class: str,
    prompt: str,
    use_active_task: bool,
) -> tuple[str, str]:
    task_plan = read_text(root / "task_plan.md") if use_active_task else ""
    prompt_risk = ""
    prompt_impact = ""
    if task_class == "release" or has_release_signal(prompt):
        prompt_risk = "release"
    elif task_class in {"complex", "workflow"}:
        prompt_risk = "standard"
    elif task_class == "fast":
        prompt_risk = "low"

    if contains_any(prompt, ("external-system", "external system", "外部系统", "production", "prod")) or has_release_signal(prompt):
        prompt_impact = "external-system"
    elif contains_any(prompt, ("cross-package", "cross module", "跨模块", "跨层", "全仓")):
        prompt_impact = "cross-package"

    risk = normalize(risk_tier) or prompt_risk or wr.extract_risk_tier(task_plan)
    impact = normalize(impact_scope) or prompt_impact or wr.extract_impact_scope(task_plan)
    if not risk:
        risk = "standard"
    if not impact:
        impact = "visible"
    if risk not in wr.VALID_RISK_TIERS:
        risk = "standard"
    if impact not in wr.VALID_IMPACT_SCOPES:
        impact = "visible"
    return risk, impact


def add_unique(items: list[ContextItem], path: str, reason: str) -> None:
    if not any(item.path == path for item in items):
        items.append(ContextItem(path, reason))


def build_selection(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve()
    prompt = args.prompt or ""
    task_class = infer_task_class(prompt, args.task_class)
    use_active_task = bool(args.use_active_task or task_class != "fast")
    risk_tier, impact_scope = inferred_routing(root, args.risk_tier, args.impact_scope, task_class, prompt, use_active_task)
    phase = normalize(args.phase) or "unspecified"

    must_read: list[ContextItem] = []
    conditional_read: list[ContextItem] = []
    manifest_refs: list[ContextItem] = []
    history_queries: list[str] = []
    structural_index_decision = "not-needed"

    add_unique(must_read, "AGENTS.md", "top-level project workflow routing and hard boundaries")

    complex_like = task_class in {"complex", "release", "workflow"} or risk_tier in {"high", "release"} or impact_scope in {"cross-package", "external-system"}
    review_like = task_class == "review"
    release_like = task_class == "release" or risk_tier == "release" or impact_scope == "external-system"

    if complex_like:
        add_unique(must_read, ".agents/references/workflow-details.md", "complex-task gates, evidence, loop, and handoff details")
        add_unique(conditional_read, ".agents/skills/project-context/SKILL.md", "project boundary and long-term knowledge orientation")
        add_unique(conditional_read, "task_plan.md", "active task contract when an active complex task exists")
        add_unique(conditional_read, "progress.md", "active task status and evidence when an active complex task exists")
        add_unique(conditional_read, "findings.md", "active findings and knowledge-promotion rows when an active complex task exists")

    if review_like or risk_tier in {"high", "release"} or (risk_tier == "standard" and task_class != "fast"):
        add_unique(conditional_read, "code_review.md", "code review tier and local/enhanced review checklist")

    if release_like:
        add_unique(conditional_read, ".agents/skills/ship-check/SKILL.md", "core/release ship-check path")
        add_unique(conditional_read, ".agents/references/validator-map.md", "select release/evidence/reviewer validators without loading every validator")
        manifest_refs.append(ContextItem(".agent-state/runs/<run_id>/manifest.json", "read only run manifests referenced by progress/task_plan evidence fields"))

    if contains_any(prompt, ("需求", "prd", "requirement", "验收", "acceptance")):
        add_unique(conditional_read, ".agents/skills/requirements-to-plan/SKILL.md", "requirements-to-plan only when requirements are supplied or requested")

    if contains_any(prompt, ("计划", "分阶段", "implementation plan", "handoff")) or complex_like:
        add_unique(conditional_read, ".agents/skills/planning-with-files/SKILL.md", "manual three-file maintenance when complex path is active")

    if contains_any(prompt, ("历史", "archive", "归档", "previous task", "长期知识", "knowledge")):
        history_queries.append(args.history_query or "<derive targeted query from task terms>")
        add_unique(conditional_read, ".agents/references/validator-map.md", "history search boundary and archive/run manifest validators")

    if contains_any(prompt, ("graphify", "codegraph", "structural index", "调用链", "影响面", "全仓", "结构索引")):
        structural_index_decision = "explicit-read-only-query"
        add_unique(conditional_read, ".agents/references/tooling-map.md", "structural index read-only query class and tool boundaries")
        add_unique(conditional_read, ".agents/references/workflow-details.md", "Structural Index Decision and stale/source-confirmation rules")

    explicit_paths = [path.strip() for path in args.explicit_path if path.strip()]
    for path in explicit_paths:
        add_unique(must_read, path, "explicitly supplied by user/task")

    must_paths = {item.path for item in must_read}
    conditional_read = [item for item in conditional_read if item.path not in must_paths]

    must_tokens = sum(file_estimated_tokens(root, item.path) for item in must_read)
    conditional_tokens = sum(file_estimated_tokens(root, item.path) for item in conditional_read)
    estimated_tokens = must_tokens + conditional_tokens
    budget_key = "fast" if task_class == "fast" and risk_tier in {"low", "standard"} else risk_tier
    budget = DEFAULT_BUDGETS.get(budget_key, DEFAULT_BUDGETS["standard"])
    budget_status = "within-budget" if must_tokens <= budget else "over-budget"
    split_stage_suggestion = "not-needed"
    if budget_status == "over-budget":
        split_stage_suggestion = "read must_read first; defer conditional references until the matching gate is reached"

    return {
        "kind": "context-selection",
        "source_of_truth": "AGENTS.md routing plus explicit user/task inputs",
        "not_a_gate": True,
        "not_a_runner": True,
        "root": str(root),
        "inputs": {
            "task_class": task_class,
            "risk_tier": risk_tier,
            "impact_scope": impact_scope,
            "phase": phase,
            "prompt_supplied": bool(prompt),
            "used_active_task_routing": use_active_task,
            "explicit_paths": explicit_paths,
        },
        "must_read": [asdict(item) for item in must_read],
        "conditional_read": [asdict(item) for item in conditional_read],
        "do_not_read_by_default": list(BASE_FORBIDDEN),
        "history_queries": history_queries,
        "structural_index_decision": structural_index_decision,
        "manifest_refs": [asdict(item) for item in manifest_refs],
        "budget": {
            "must_read_tokens": must_tokens,
            "conditional_read_tokens": conditional_tokens,
            "estimated_tokens": estimated_tokens,
            "budget_tokens": budget,
            "status": budget_status,
            "split_stage_suggestion": split_stage_suggestion,
        },
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Produce a report-only context read plan for the current task.")
    parser.add_argument("--root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--task-class", choices=("fast", "complex", "review", "release", "workflow"), help="Task class hint.")
    parser.add_argument("--risk-tier", choices=wr.VALID_RISK_TIERS, help="Risk tier hint.")
    parser.add_argument("--impact-scope", choices=wr.VALID_IMPACT_SCOPES, help="Impact scope hint.")
    parser.add_argument("--phase", help="Current phase, for reporting only.")
    parser.add_argument("--prompt", help="Short task prompt or summary used only for routing hints.")
    parser.add_argument("--history-query", help="Explicit summary/manifest history query to suggest.")
    parser.add_argument("--explicit-path", action="append", default=[], help="User-specified file/path that must be read.")
    parser.add_argument("--use-active-task", action="store_true", help="Allow task_plan.md to influence routing even for fast task hints.")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    return parser.parse_args(argv)


def emit_text(selection: dict[str, Any]) -> None:
    inputs = selection["inputs"]
    print(f"Context selection: {inputs['task_class']} / {inputs['risk_tier']} / {inputs['impact_scope']}")
    print(f"Budget: {selection['budget']['status']} ({selection['budget']['estimated_tokens']}/{selection['budget']['budget_tokens']} tokens est.)")
    print("Must read:")
    for item in selection["must_read"]:
        print(f"- {item['path']}: {item['reason']}")
    print("Conditional read:")
    for item in selection["conditional_read"]:
        print(f"- {item['path']}: {item['reason']}")
    print("Do not read by default:")
    for item in selection["do_not_read_by_default"]:
        print(f"- {item}")


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    selection = build_selection(args)
    if args.format == "text":
        emit_text(selection)
    else:
        json.dump(selection, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
