---
name: planning-with-files
description: "在复杂任务中用项目根三文件承载计划、发现、进度和 handoff；当项目 hooks 不负责写三文件时，按 manual 模式执行。仅在项目 AGENTS.md 要求或用户显式点名时使用。"
---

# Planning With Files

## Purpose
把复杂任务状态写入稳定文件，避免长会话丢上下文。

本 skill 不替代 `requirements-to-plan`、`ship-check` 或代码评审，只负责三文件状态承载。

## Files
- `task_plan.md`：目标、范围、假设、约束、执行表和验收标准
- `findings.md`：关键事实、错误尝试、决策和可沉淀规则
- `progress.md`：当前阶段、Workflow Trace、验证、Ship Check 和 Handoff

## Modes
- `hook`：hooks 只做轻量提醒或 smoke，不直接生成长内容。
- `manual`：由 Codex 在任务推进时显式维护三文件。
- `unavailable`：如果三文件不存在且不能创建，必须在回复中说明原因和风险。

## Workflow
1. 先读取项目根 `AGENTS.md`，确认当前任务是否属于复杂任务。
2. 如果根目录已有三文件，先读取当前状态；如果是已完成旧任务，按 `.agents/tasks/README.md` 归档后再开始新任务。
3. 如果三文件不存在，从 `.agents/templates/` 创建初版。
4. 在 `task_plan.md` 填写 `Workflow routing`、`Goal`、`Scope`、`Minimal file set`、`Assumptions`、`Constraints`、`Execution Table`。
5. 把关键事实、失败尝试和决策写入 `findings.md`。
6. 在 `progress.md` 写明 `Workflow Trace`，特别是 Superpowers、project-context、requirements-to-plan、planning-with-files、Graphify、ship-check、code_review 的实际状态。
7. 每次阶段切换、验证完成、遇到风险或准备 handoff 时同步 `progress.md`。
8. 任务完成或切换复杂任务前，把三文件归档到 `.agents/tasks/YYYYMMDD-short-slug/`。

## Guardrails
- 不把长期项目知识只留在三文件；稳定结论要提炼到 `.agents/references/`。
- 不把构建产物、截图、密钥、数据库导出、长日志放进三文件或归档目录。
- 不把 hooks 是否运行等同于三文件已同步；以文件内容实际更新为准。
- 不用三文件覆盖用户明确指令或项目根 `AGENTS.md`。
