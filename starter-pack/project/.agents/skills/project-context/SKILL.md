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
2. `README.md`，仅当进入陌生项目、新会话接手、用户询问“怎么开始项目”，或需要确认项目边界/启动入口时读取
3. `.agents/references/project-conventions.md`
4. `.agents/references/common-pitfalls.md`，仅当任务涉及 WSL / Windows、构建、测试、部署、SSH、浏览器、外部命令、重复失败或陌生模块时读取；命中已知坏路径时优先使用记录的稳定路径
5. `.agents/references/tooling-map.md`，仅当任务需要验证矩阵、工具辅助 review、安全扫描、语义搜索、上下文打包或发布检查时读取
6. `.agent-state/flags/workflow-dirty.flag`，仅当存在时读取；兼容读取旧 `.agents/state/workflow-dirty.flag`。存在则继续读取 `latest-smoke.log` 和 `workflow-smoke.last`，先暴露 workflow smoke 失败或过期风险
7. `.agent-state/runs/<run_id>/tooling-router-result.json`，仅当 `progress.md` 的 `Run Evidence` 指向该 artifact，且当前处于验证、review 或收口阶段时读取；兼容读取旧 `.agents/runs/<run_id>/...`
8. `.agent-state/flags/graphify-stale.flag`，仅当存在时读取；兼容读取旧 `.agents/state/graphify-stale.flag`。存在则把 Graphify provider 当作 `enabled-stale` 处理，除非本轮显式刷新成功
9. Structural Index artifact / query result，仅当 `project-conventions.md` 标记 provider 为 `graphify` / `codegraph` / `both` 且状态可用，当前任务又需要结构、依赖或影响范围分析时读取。代码结构定位优先 CodeGraph 显式只读查询摘要 / MCP 结果；Graphify 只读已有 fresh/legacy `graphify-out/GRAPH_REPORT.md` 或非代码 / 可审计报告，不默认读取 `.codegraph/` 原始缓存
10. `.agents/references/architecture-notes.md`
11. `.agents/references/requirements-index.md`，仅当任务涉及需求、PRD、功能说明或产品变更时
12. `.agents/references/feature-index.md`，仅当任务接近交付或需要交付核对时
13. `.agents/references/browser-regression.md`，仅当任务涉及浏览器回归、UI 自动化、WSL 控制 Windows 浏览器或宿主机 Chrome 调试，且该文件存在时读取
14. `.agents/references/document-ingestion.md`，仅当任务涉及 PDF、DOCX、PPTX、XLSX、HTML、图片、音频、ZIP、EPub 等外部资料摄取，且该文件存在时读取
15. `code_review.md`，仅在 review 或收口阶段读取

## Default search hygiene
- 默认搜索、上下文打包和外部 reviewer packet 应尊重 `.rgignore`、`.geminiignore`、`.repomixignore`、`.aiderignore`。
- `.agent-state/`、`.agents/tasks/`、`graphify-out/`、`.codegraph/`、`codegraph-out/`、pem、env 和 runtime data 不作为默认搜索入口；需要证据时通过 `progress.md` 指向的 manifest / artifact 精确读取。
- 大脏工作区先用 `.agents/scripts/classify-worktree-dirty.py --summary` 得到低噪声分组，再决定是否读取完整 status。

## Structural Index states
- Provider：`none / graphify / codegraph / both`；默认 `none`。`trial` 是 status，不是 provider。
- `disabled`：不使用 Structural Index，不要求生成图谱或索引。
- `missing`：适合中大型项目但尚未生成图谱 / 索引；遇到跨模块结构分析时，把“是否启用 provider”写入计划前置决策。
- `enabled-fresh`：代码结构优先使用已配置的只读 CodeGraph 查询结果；Graphify `graphify-out/GRAPH_REPORT.md` 只作为已有 fresh/legacy 报告、可审计报告或非代码图谱入口。
- `enabled-stale`：只能作为历史参考，不能替代源码和当前架构说明。
- `trial`：只允许项目级显式试点；不得默认全局安装 CodeGraph、启动 watch / index，或写入 hooks。试点建索引必须在计划中记录 `trial-index-codegraph`、source root、cache/ignore 边界和用户授权。
- CodeGraph `query-existing`：只读显式 query summary / MCP read-only result，并在源码或测试中二次确认；不得读取 `.codegraph/` 原始缓存，不得把 query 结果写成 PASS evidence。
- `.agent-state/flags/graphify-stale.flag` 或旧 `.agents/state/graphify-stale.flag` 存在时，即使 `project-conventions.md` 仍写 `enabled-fresh`，也必须先暴露 Graphify stale 风险。

## Task classification
- 先依据项目根 `AGENTS.md` 判断是 fast path 还是 complex-task path。
- 如果是复杂任务，严格按项目根 `AGENTS.md` 的顺序执行，不在本 skill 里重写规则。
- 复杂任务需要记录 `Risk Tier`；如果风险不清，先按更高一档规划，再通过事实确认降级。

## Known-bad path guard
- 对构建、测试、部署、SSH、浏览器、跨 WSL / Windows 或外部命令任务，先检查 `project-conventions.md` 和 `common-pitfalls.md` 是否已有失败路径和稳定路径。
- 如果已知坏路径与当前动作匹配，不把它作为默认首选；直接使用记录的稳定路径，或先说明本轮为什么要重新验证该坏路径。
- 发现新的重复失败路径时，先记录到 `findings.md` 的 `Errors / Failed Attempts`，收口时通过 `Knowledge Promotion` 决定是否提升到 `.agents/references/`。

## Environment Debt Gate
- 已知坏环境已有稳定替代方案时，生产开发 / 发布交付阶段默认走稳定替代方案；不把修环境混入当前交付。
- 这种情况记录为环境债务：坏环境 / 路径、稳定替代方案、生产阶段策略、修复触发条件、owner / refresh when。
- 已知坏环境没有稳定替代方案时，环境问题升级为当前 blocker，允许进入排障或修复环境流程。
- 用户明确要求修环境、当前任务就是环境修复，或需要验证坏路径已修复时，可以重试坏路径，但必须先写明原因和验证边界。

## Tooling map
- `.agents/references/tooling-map.md` 是外部工具登记入口，不是执行清单。
- 只在当前任务需要工具辅助验证、review、语义搜索、安全扫描、上下文打包或发布检查时读取。
- 不默认运行所有工具；只按 `Risk Tier`、改动类型和 tooling map 的阻断策略选择必要项。
- 需要自动选择或执行工具时，统一使用 `.agents/scripts/tooling-router.py --mode plan/run/validate`。
- router run 产物默认写入 `.agent-state/runs/<run_id>/`；旧 `.agents/runs/<run_id>/` 只做兼容读取。只在验证或收口需要 evidence 时读取对应 artifact，不全量读取日志目录。
- 未登记或未标记为 `block` 的工具不能阻断交付，只能记录为建议或风险。

## Workflow state
- `.agent-state/flags/workflow-dirty.flag` 存在时，说明 workflow 资产变更后还没有成功 smoke，或 Stop hook 自动 smoke 失败。
- `.agent-state/flags/latest-smoke.log` 只在 dirty flag 存在或用户要求排查 workflow smoke 时读取，不常驻塞入上下文。
- `.agent-state/flags/workflow-smoke.last` 只用于判断最近一次成功 smoke 时间，不替代实际验证。
- `.agents/state/*` 是旧路径，只读兼容；新写入必须进入 `.agent-state/flags/`。

## Context limits
- 只读取当前阶段直接相关的最小文件集合。
- 文件集合如果明显膨胀，先拆阶段，再继续。
- 长日志先摘要，再带入上下文。
- 不把无关历史、无关日志、完整大文件直接塞进上下文。
- 历史任务归档先读 `.agents/tasks/README.md`、归档目录 summary / index；没有 summary 时只读取当前问题相关片段，不直接加载 `progress.before*` 或 `findings.full*`。
- 外部资料需要先转成 artifact，再摘要稳定事实；不要把转换全文直接塞进上下文。
- `README.md` 只作为 onboarding 导航，不替代 `AGENTS.md` 或 `.agents/references/` 的权威规则。

## Handoff
- 进入新阶段、上下文过脏、准备移交时，优先读取 `progress.md` 的 `Handoff` 部分。
- 如果 handoff 信息不足，先补 `progress.md`，再继续下一阶段。
