# Codex 多项目工作流方案 V5

Status: design overview / canonical index
Runtime authority: none
Default loading: no
Canonical runtime sources:
- `starter-pack/global/AGENTS.md`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/references/workflow-details.md`
- `starter-pack/project/.agents/references/validator-map.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`

> 本文件解释方案设计和接入方式，不是项目运行时规则源。不要从本文件复制旧版 `AGENTS.md`、`code_review.md`、`workflow-details.md` 或三文件模板。实际内容只以 `starter-pack/` 下的 canonical 文件为准。

## 一句话定稿

这套方案是一个低依赖、repo-local、可审计的 Codex workflow harness：

- 用项目 `AGENTS.md` 做 fast path / complex path 分流、Risk Tier、强路由和硬边界。
- 用 `.agents/references/` 放长期项目知识和按需细则。
- 用三文件承载当前复杂任务状态。
- 用 `.agent-state/runs/` 保存运行证据和派生 artifact。
- 用 validators / smoke / behavior evals 约束证据、发布、reviewer、归档和 workflow 漂移。
- 用 Policy-Auto 内部只读 Role Reviewer 做高风险场景的独立 challenge。
- 保持 Graphify / CodeGraph / Structural Index 显式试点、只读查询、禁止自动 index/watch/refresh。

它不是：

- enterprise agent runtime；
- 默认 dynamic workflow runner；
- 默认多 agent worker team；
- memory/vector DB 系统；
- live LLM eval 默认 CI gate；
- 第二套 task state。

## 核心目标

1. **低常驻上下文**：根 `AGENTS.md` 保持 thin-root，细节按需读取。
2. **低流程税**：小任务走 fast path，复杂任务才展开三文件、ship-check、code_review 和 validators。
3. **证据可审计**：验证结果进入 run manifest / Final Evidence Ledger / waiver / release-source packet。
4. **状态单一**：当前 active task 只由根 `task_plan.md`、`findings.md`、`progress.md` 表达。
5. **高风险有独立挑战**：Role Reviewer 只读、packet 化、主 Codex 最终裁决。
6. **历史 summary-first**：已完成任务归档到 `.agents/tasks/<task-id>/`，恢复时先读 `summary.md`。
7. **运行证据 manifest-first**：大输出、日志、截图、trace、扫描报告都进入 `.agent-state/runs/<run_id>/`。
8. **工具可控接入**：确定性工具只通过 `tooling-map.md` 和 `tooling-router.py` 选择，不默认全量运行。
9. **发布来源可追溯**：Release Artifact Source Gate 区分 clean build、source manifest build、blocked risk acceptance 和 legacy packet audit。
10. **不让历史文档复活为规则**：`docs/*plan*.md` 是设计 / 决策 / backlog，不是 runtime source。

## Canonical 文件索引

| 目的 | canonical 文件 |
|---|---|
| 全局跨项目铁律 | `starter-pack/global/AGENTS.md` |
| 项目根任务分流、Risk Tier、强路由、硬边界 | `starter-pack/project/AGENTS.md` |
| 复杂任务执行细则 | `starter-pack/project/.agents/references/workflow/*.md`（`workflow-details.md` 仅作旧锚点兼容索引） |
| validator 选择入口 | `starter-pack/project/.agents/references/validator-map.md` |
| 项目约定 / Source Root / Structural Index policy | `starter-pack/project/.agents/references/project-conventions.md` |
| 常见坑 / known-bad / environment debt | `starter-pack/project/.agents/references/common-pitfalls.md` |
| 外部工具登记 | `starter-pack/project/.agents/references/tooling-map.md` |
| 代码审查 | `starter-pack/project/code_review.md` |
| 交付核对 | `starter-pack/project/.agents/skills/ship-check/SKILL.md` |
| 计划持久化 skill | `starter-pack/project/.agents/skills/planning-with-files/SKILL.md` |
| 需求转计划 skill | `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md` |
| 三文件模板 | `starter-pack/project/.agents/templates/task_plan.md` / `findings.md` / `progress.md` |
| Canonical templates | `starter-pack/project/.agents/templates/`；新任务优先从 `.core.md` 模板开始，按触发条件追加 `appendices/` 片段 |
| 只读 reviewer packet | `starter-pack/project/.agents/templates/role-review-packet.md` |
| reviewer 行为快照模板 | `starter-pack/project/.agents/templates/role-review-scenario-packet.md`，只是从 `task_plan.md` 派生的只读 snapshot，不是状态源 |
| 完成任务归档模板 | `starter-pack/project/.agents/templates/task_archive.md` |
| starter 应用脚本 | `starter-pack/scripts/apply-starter-pack.sh` |
| workflow source 自检 | `starter-pack/scripts/verify-workflow-self-check.sh` |

本总方案不再内嵌整份模板或 runtime 规则正文；只保留设计说明和 canonical 文件索引，避免旧片段在冷启动中复活。

## 分层架构

### 1. 全局层

全局层只放跨项目都成立的规则：

- Codex Home 的 `AGENTS.md`；
- 全局 skill / plugin 的使用边界；
- 个人环境、认证、缓存、日志等非项目事实。

全局层不放项目需求、项目路径、项目部署状态、项目技术坑或当前任务状态。

### 2. 项目层

每个业务项目复制 `starter-pack/project/` 后拥有自己的：

- 项目 `AGENTS.md`；
- `.agents/references/`；
- `.agents/skills/`；
- `.agents/templates/`；
- `code_review.md`；
- `.codex/hooks.json`；
- `.agent-state/` 运行证据目录。

项目层是项目协作事实的权威位置。不要依赖全局 memory 理解项目。

### 3. 复杂任务层

复杂任务使用：

- `task_plan.md`：目标、范围、行为契约、验证矩阵、执行切片；
- `findings.md`：事实、错误尝试、决策、知识沉淀候选；
- `progress.md`：当前状态、证据、waiver、review disposition、release source、handoff。

三文件只表达当前 active task。完成任务进入 `.agents/tasks/<task-id>/`，不要把根三文件变成项目历史流水。

### 4. 运行证据层

`.agent-state/runs/<run_id>/` 保存：

- command stdout/stderr；
- manifest；
- validator 输出；
- release-source packet；
- role-review packet / result；
- browser / UI / trace / HAR / screenshot artifact；
- workflow trace 派生 JSON。

这些都是证据 artifact，不是 task state。

## Task path

### Fast path

适合影响清晰、无需 handoff、无需复杂验证的小改动。原则：

- 最小合理改动；
- 最小必要验证；
- 不加载三文件、模板、tooling map、ship-check、Graphify/CodeGraph 或 code_review 细则；
- 最终回复说明改了什么、怎么验证、剩余风险。

### Complex-task path

满足跨模块、需求不清、风险较高、需要 handoff、需要交付核对或发布证据时进入 complex path。

Complex path 先判断：

- `Risk Tier`: `low / standard / high / release`
- `Impact Scope`: `visible / file-linked / cross-package / external-system`

再按强路由读取必要 references / skills / validators。

## Risk Tier 与验证

| Risk Tier | 默认强度 |
|---|---|
| `low` | focused validation / micro-local-check |
| `standard` | local checklist + focused tests |
| `high` | Requirement Contract、Verification Matrix、必要 validator、Role Reviewer assessment |
| `release` | Release Artifact Source Gate、Final Evidence Ledger、waiver、rollback、S0/S1 red-team、Git / delivery facts |

`Impact Scope` 只辅助判断，不替代 Risk Tier。

## Behavior / Example Contract

Behavior / Example Contract 只在以下场景触发：

- complex-task；
- standard 以上且用户可见 / 跨层 / 契约 / 边界不清的行为变化；
- 字段契约、权限 / 认证、导入导出；
- 需求容易误解；
- 负向 / 边界场景不清；
- high / release。

普通单点 bugfix 不因 bugfix 身份默认写 Behavior Scenarios；生产问题、回归、用户可复现、跨层行为 bugfix 才触发。

## Role Reviewer

Role Reviewer 是高风险场景的只读 challenge，不是默认多 agent 编队。

权威规则：

- 顶层触发和授权边界在 `starter-pack/project/AGENTS.md`；
- 详细语义在 `.agents/references/workflow/reviewer-governance.md`；
- 代码审查如何消费 finding 在 `code_review.md`；
- 交付核对是否缺 assessment 在 `ship-check`。

核心边界：

- 内部只读 reviewer 可走 Policy-Auto；
- 外部模型 reviewer 需要 external standing opt-in、任务授权或会话授权；
- reviewer 不写文件、不改三文件、不部署、不 push、不读 secrets、不创建第二状态源；
- 主 Codex 必须 disposition。

## Release Artifact Source Gate

新 release packet 的充分证据是：

- artifact sha256；
- `intended-source-files.json`；
- `source-manifest.json`；
- clean source evidence 或 dirty source disposition；
- explicit risk acceptance + waiver（仅 blocked / conditional path）。

`allowed-source-scope.txt` / `allowed_source_files` 只用于 legacy compatibility，不作为新任务主证据。

## Structural Index / Graphify / CodeGraph

Structural Index 是代码结构定位加速层，不是事实源、计划源或交付证据源。

默认：

- provider = `none`；
- 不自动刷新 Graphify；
- 不自动索引 CodeGraph；
- 不启用 watch；
- 不写 hook 自动 rebuild。

使用时必须记录 source root、provider、freshness 和 source confidence。`index-candidate / stale-candidate / unknown` 只能指导搜索，不能支撑 PASS、release evidence 或 reviewer final fact。

## Validators / Smoke / Evals

使用原则：

- `validator-map.md` 是选择入口，不是新 gate；
- fast path 不运行全量 validators；
- smoke 检查结构、入口、语法和廉价断言；
- behavior eval 检查 workflow 行为；
- live LLM eval 只作为显式实验，不进默认 CI；
- validator 结果进入 `.agent-state/runs/<run_id>/` 和 `progress.md` 摘要。

## 接入流程

1. 确认目标项目确实需要 workflow harness。
2. 用 `starter-pack/scripts/apply-starter-pack.sh` 复制或更新项目 overlay。
3. 先补 `.agents/references/` 的项目事实。
4. 默认从 core 三文件模板开始；触发 release / reviewer / evidence / structural-index 时再复制对应 appendix/snippet。
5. 首轮跑通 project-context、requirements-to-plan、planning-with-files、ship-check。
6. 复杂项目再试点 Structural Index / Graphify / CodeGraph。
7. 推广前跑 smoke / eval / validator。

## Profiles

| profile | 目的 |
|---|---|
| base project | 最小项目 workflow harness |
| full profile | hooks / smoke / stricter workflow assets |
| document-ingestion | 显式文档摄入工具，不默认启用 |
| windows-browser-regression | 显式浏览器回归支持，不默认启用 |

## 不采纳项

明确不做：

- 默认 dynamic workflow runtime；
- 默认 workflow runner；
- 默认 implementation worker；
- 默认多 agent team；
- 根目录 `workflow_state.json` / `workflow_trace.json` / `memory.md`；
- vector DB / remote memory / session-start memory injection；
- live LLM eval 默认 CI gate；
- 自动 Graphify / CodeGraph index/watch/refresh；
- 自动 skill creation / knowledge promotion。

## 维护原则

- 规则只写一次，其他文件引用。
- 默认可见模板保持轻，触发后再展开 appendix。
- 历史 docs 标记 reference-only，不参与 runtime 决策。
- legacy 兼容只用于读取旧包，不作为新任务推荐路径。
- 每次 workflow 改动都要跑相应 smoke/eval/validator，不能把“看起来合理”当验证。
