---
name: project-context
description: "将当前仓库特有的约定、架构、坑点、验证入口和 handoff 顺序带入上下文；在进入新仓库、陌生模块或复杂任务前使用。"
---

# Project Context

## Purpose
这个 skill 只补充仓库特有上下文，不替代全局规则，也不替代通用 superpowers skills。

## Read order
进入任务时，按最小必要原则读取：

1. 就近适用的 `AGENTS.md`
2. `.agents/references/project-conventions.md`
3. `.agents/state/workflow-dirty.flag`，仅当存在时读取；存在则继续读取 `.agents/state/latest-smoke.log` 和 `.agents/state/workflow-smoke.last`，先暴露 workflow smoke 失败或过期风险
4. `.agents/state/graphify-stale.flag`，仅当存在时读取；存在则把 Graphify 当作 `enabled-stale` 处理，除非本轮显式刷新成功
5. `graphify-out/GRAPH_REPORT.md`，仅当 `project-conventions.md` 标记为 `enabled-fresh`、不存在 stale flag，且当前任务需要结构、依赖或影响范围分析时
6. `.agents/references/architecture-notes.md`
7. `.agents/references/common-pitfalls.md`
8. `.agents/references/requirements-index.md`，仅当任务涉及需求、PRD、功能说明或产品变更时
9. `.agents/references/feature-index.md`，仅当任务接近交付或需要交付核对时
10. `.agents/references/browser-regression.md`，仅当任务涉及浏览器回归、UI 自动化、WSL 控制 Windows 浏览器或宿主机 Chrome 调试，且该文件存在时读取
11. `code_review.md`，仅在 review 或收口阶段读取

## Graphify states
- `disabled`：不使用 Graphify，不要求生成图谱。
- `missing`：适合中大型项目但尚未生成图谱；遇到跨模块结构分析时，把“是否生成图谱”写入计划前置决策。
- `enabled-fresh`：可读取 `graphify-out/GRAPH_REPORT.md` 作为结构理解入口。
- `enabled-stale`：只能作为历史参考，不能替代源码和当前架构说明。
- `.agents/state/graphify-stale.flag` 存在时，即使 `project-conventions.md` 仍写 `enabled-fresh`，也必须先暴露 stale 风险。

## Task classification
- 先依据项目根 `AGENTS.md` 判断是 fast path 还是 complex-task path。
- 如果是复杂任务，严格按项目根 `AGENTS.md` 的顺序执行，不在本 skill 里重写规则。

## Workflow state
- `.agents/state/workflow-dirty.flag` 存在时，说明 workflow 资产变更后还没有成功 smoke，或 Stop hook 自动 smoke 失败。
- `.agents/state/latest-smoke.log` 只在 dirty flag 存在或用户要求排查 workflow smoke 时读取，不常驻塞入上下文。
- `.agents/state/workflow-smoke.last` 只用于判断最近一次成功 smoke 时间，不替代实际验证。

## Context limits
- 只读取当前阶段直接相关的最小文件集合。
- 文件集合如果明显膨胀，先拆阶段，再继续。
- 长日志先摘要，再带入上下文。
- 不把无关历史、无关日志、完整大文件直接塞进上下文。

## Handoff
- 进入新阶段、上下文过脏、准备移交时，优先读取 `progress.md` 的 `Handoff` 部分。
- 如果 handoff 信息不足，先补 `progress.md`，再继续下一阶段。
