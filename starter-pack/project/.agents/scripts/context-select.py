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
ACTIVE_TASK_RE = re.compile(r"^\s*-\s*Active task id\s*:\s*`?([^`\n]+?)`?\s*$", re.IGNORECASE | re.MULTILINE)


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

    explicit_risk = normalize(risk_tier)
    explicit_impact = normalize(impact_scope)
    active_risk = wr.extract_risk_tier(task_plan)
    active_impact = wr.extract_impact_scope(task_plan)
    risk_rank = {"low": 0, "standard": 1, "high": 2, "release": 3}
    impact_rank = {"visible": 0, "file-linked": 1, "cross-package": 2, "external-system": 3}
    risk_candidates = [value for value in (explicit_risk, prompt_risk, active_risk) if value in risk_rank]
    impact_candidates = [value for value in (explicit_impact, prompt_impact, active_impact) if value in impact_rank]
    risk = max(risk_candidates, key=risk_rank.__getitem__) if risk_candidates else ""
    impact = max(impact_candidates, key=impact_rank.__getitem__) if impact_candidates else ""
    if not risk:
        risk = "standard"
    if not impact:
        impact = "visible"
    if risk not in wr.VALID_RISK_TIERS:
        risk = "standard"
    if impact not in wr.VALID_IMPACT_SCOPES:
        impact = "visible"
    return risk, impact


def required_budget_stages(root: Path, must_read: list[ContextItem], required_paths: list[str]) -> list[dict[str, Any]]:
    required = set(required_paths)
    stages: list[tuple[str, list[str]]] = [("current", [item.path for item in must_read if item.path in required])]
    group_specs = (
        ("active-state", ("task_plan.md", "progress.md", "findings.md")),
        ("review", ("code_review.md", "reviewer-governance.md")),
        ("verification", ("verification-evidence.md", "ship-check/SKILL.md", "validator-map.md")),
        ("lifecycle", ("lifecycle-recovery.md",)),
        ("tooling", ("tooling-safety.md",)),
        ("evolution", ("evolution-experiments.md",)),
    )
    assigned = set(stages[0][1])
    for name, suffixes in group_specs:
        paths = [path for path in required_paths if path not in assigned and any(path.endswith(suffix) for suffix in suffixes)]
        if paths:
            stages.append((name, paths))
            assigned.update(paths)
    for path in required_paths:
        if path not in assigned:
            stages.append((f"required-{len(stages) + 1}", [path]))
            assigned.add(path)
    return [
        {
            "stage": name,
            "paths": paths,
            "tokens": sum(file_estimated_tokens(root, path) for path in paths),
        }
        for name, paths in stages
        if paths
    ]


def add_unique(items: list[ContextItem], path: str, reason: str) -> None:
    if not any(item.path == path for item in items):
        items.append(ContextItem(path, reason))


def active_task_present(root: Path) -> bool:
    match = ACTIVE_TASK_RE.search(read_text(root / "task_plan.md"))
    if not match:
        return False
    value = normalize(match.group(1)).strip("`")
    return bool(value and value not in {"none", "not-needed", "optional", "待填写"} and "待填写" not in value)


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
    route_required: list[str] = []
    history_queries: list[str] = []
    structural_index_decision = "not-needed"

    add_unique(must_read, "AGENTS.md", "top-level project workflow routing and hard boundaries")

    complex_like = task_class in {"complex", "release", "workflow"} or risk_tier in {"high", "release"} or impact_scope in {"cross-package", "external-system"}
    review_like = task_class == "review"
    release_like = task_class == "release" or risk_tier == "release" or impact_scope == "external-system"

    if complex_like:
        primary_module = ".agents/references/workflow/routing-planning.md"
        primary_reason = "complex-task routing, clarification, scope, and planning contract"
        if phase in {"validation", "verification", "test", "testing"}:
            primary_module = ".agents/references/workflow/verification-evidence.md"
            primary_reason = "current validation phase evidence and verification contract"
        elif phase in {"review", "audit"}:
            primary_module = ".agents/references/workflow/reviewer-governance.md"
            primary_reason = "current review phase authorization and reviewer contract"
        elif phase in {"closeout", "delivery", "handoff"}:
            primary_module = ".agents/references/workflow/lifecycle-recovery.md"
            primary_reason = "current closeout phase lifecycle and recovery contract"
        add_unique(must_read, primary_module, primary_reason)
        route_required.append(primary_module)
        add_unique(conditional_read, ".agents/references/workflow/context-memory.md", "context, handoff, archive, and long-term knowledge only when needed")
        add_unique(conditional_read, ".agents/references/workflow/verification-evidence.md", "verification and evidence gates when implementation or validation starts")
        add_unique(conditional_read, ".agents/references/workflow/lifecycle-recovery.md", "failure recovery, lifecycle, and closeout when the matching phase starts")
        add_unique(conditional_read, ".agents/skills/project-context/SKILL.md", "project boundary and long-term knowledge orientation")
        add_unique(conditional_read, "task_plan.md", "active task contract when an active complex task exists")
        add_unique(conditional_read, "progress.md", "active task status and evidence when an active complex task exists")
        add_unique(conditional_read, "findings.md", "active findings and knowledge-promotion rows when an active complex task exists")
        if use_active_task and active_task_present(root):
            route_required.extend(("task_plan.md", "progress.md", "findings.md"))

    if review_like or risk_tier in {"high", "release"} or (risk_tier == "standard" and task_class != "fast"):
        add_unique(conditional_read, "code_review.md", "code review tier and local/enhanced review checklist")
        add_unique(conditional_read, ".agents/references/workflow/reviewer-governance.md", "review authorization, reviewer policy, and human decision boundary")
        if review_like or risk_tier in {"high", "release"}:
            route_required.extend(("code_review.md", ".agents/references/workflow/reviewer-governance.md"))

    if release_like:
        add_unique(conditional_read, ".agents/skills/ship-check/SKILL.md", "core/release ship-check path")
        add_unique(conditional_read, ".agents/references/validator-map.md", "select release/evidence/reviewer validators without loading every validator")
        manifest_refs.append(ContextItem(".agent-state/runs/<run_id>/manifest.json", "read only run manifests referenced by progress/task_plan evidence fields"))
        route_required.extend(
            (
                ".agents/references/workflow/verification-evidence.md",
                ".agents/references/workflow/lifecycle-recovery.md",
                ".agents/skills/ship-check/SKILL.md",
                ".agents/references/validator-map.md",
            )
        )

    if contains_any(prompt, ("需求", "prd", "requirement", "验收", "acceptance")):
        add_unique(conditional_read, ".agents/skills/requirements-to-plan/SKILL.md", "requirements-to-plan only when requirements are supplied or requested")

    if contains_any(prompt, ("计划", "分阶段", "implementation plan", "handoff")) or complex_like:
        add_unique(conditional_read, ".agents/skills/planning-with-files/SKILL.md", "manual three-file maintenance when complex path is active")

    if contains_any(prompt, ("历史", "archive", "归档", "previous task", "长期知识", "knowledge")):
        history_queries.append(args.history_query or "<derive targeted query from task terms>")
        add_unique(conditional_read, ".agents/references/validator-map.md", "history search boundary and archive/run manifest validators")

    if task_class != "fast" and contains_any(prompt, ("graphify", "codegraph", "structural index", "调用链", "影响面", "全仓", "结构索引")):
        structural_index_decision = "explicit-read-only-query"
        add_unique(conditional_read, ".agents/references/tooling-map.md", "structural index read-only query class and tool boundaries")
        add_unique(conditional_read, ".agents/references/workflow/tooling-safety.md", "Structural Index Decision and stale/source-confirmation rules")

    tooling_route = task_class != "fast" and (
        task_class == "workflow"
        or contains_any(
            prompt,
            (
                "tool",
                "skill",
                "hook",
                "插件",
                "工具",
                "权限",
                "命令",
                "node_modules",
                "patch-package",
                "dom adapter",
                "browser patch",
                "浏览器补丁",
                "组件 adapter",
            ),
        )
    )
    if tooling_route:
        add_unique(conditional_read, ".agents/references/workflow/tooling-safety.md", "tool, skill, hook, command, and structural-index safety contracts")
        route_required.append(".agents/references/workflow/tooling-safety.md")

    evolution_route = task_class != "fast" and (
        task_class == "workflow"
        or contains_any(
            prompt,
            (
                "进化",
                "evolution",
                "candidate",
                "试点",
                "pilot",
                "收益",
                "负收益",
                "workflow value",
                "workflow effect",
                "workflow 效果",
                "真实项目 workflow",
                "task_epoch",
                "legacy migration current",
            ),
        )
    )
    if evolution_route:
        add_unique(conditional_read, ".agents/references/workflow/evolution-experiments.md", "workflow value, experiment, stale-assumption, and promotion boundaries")
        route_required.append(".agents/references/workflow/evolution-experiments.md")

    explicit_paths = [path.strip() for path in args.explicit_path if path.strip()]
    for path in explicit_paths:
        add_unique(must_read, path, "explicitly supplied by user/task")

    must_paths = {item.path for item in must_read}
    conditional_read = [item for item in conditional_read if item.path not in must_paths]

    required_paths = list(dict.fromkeys([item.path for item in must_read] + route_required))
    unresolved_required = [path for path in required_paths if not (root / path).is_file()]
    must_tokens = sum(file_estimated_tokens(root, item.path) for item in must_read)
    conditional_tokens = sum(file_estimated_tokens(root, item.path) for item in conditional_read)
    estimated_tokens = must_tokens + conditional_tokens
    budget_key = "fast" if task_class == "fast" and risk_tier in {"low", "standard"} else risk_tier
    budget = DEFAULT_BUDGETS.get(budget_key, DEFAULT_BUDGETS["standard"])
    required_stages = required_budget_stages(root, must_read, required_paths)
    over_budget_stages = [stage["stage"] for stage in required_stages if stage["tokens"] > budget]
    budget_status = "unresolved" if unresolved_required else ("within-budget" if not over_budget_stages else "over-budget")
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
        "required_when_reached": required_paths,
        "unresolved_required": unresolved_required,
        "budget": {
            "must_read_tokens": must_tokens,
            "conditional_read_tokens": conditional_tokens,
            "estimated_tokens": estimated_tokens,
            "budget_tokens": budget,
            "required_stages": required_stages,
            "over_budget_stages": over_budget_stages,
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
    print(f"Budget: {selection['budget']['status']} ({selection['budget']['must_read_tokens']}/{selection['budget']['budget_tokens']} required tokens est.)")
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
    return 1 if selection["unresolved_required"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
