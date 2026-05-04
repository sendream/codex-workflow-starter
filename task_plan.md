# Task Plan

## Task
复盘真实复杂任务完成流程，提炼并落地低流程税的工作流优化；本轮补充外部 skill catalog 接入边界、高风险 Grill Check 和 Test Evidence Gate。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-05-04

## Goal
- [x] 归档上一轮 MarkItDown 任务三文件。
- [x] 读取真实项目三文件、任务归档和 workflow trace。
- [x] 判断哪些优化值得进入 starter-pack，避免重复和负优化。
- [x] 优化 starter-pack 的 Design Gate、测试策略和上下文压缩规则。
- [x] 用 smoke/eval/contract 验证优化没有增加默认重流程。
- [x] 调研缺陷管理最佳实践并评估是否适合融入。
- [x] 以低流程税方式补齐缺陷记录、关闭条件和交付状态。
- [x] 用 smoke/eval/contract/full profile 验证缺陷管理规则可回归。
- [x] 结合本周高热 AI 工程项目和 Gemini 复核，二次确认高收益优化项。
- [x] 落地 Negative Constraints、Acceptance Evidence、Diff-to-Plan、Failure Loop Guard 和 Hybrid Local Review。
- [x] 基于 Gemini 反方辩论和外部证据，完成项目 `AGENTS.md` thin-root 常驻上下文瘦身。
- [x] 新增 `.agents/references/workflow-details.md` 承接按需细节，并用 smoke/eval 固化不降级。
- [x] 让 Gemini 对 thin-root 变动做严格挑刺，并修复认可的流程税反弹、状态漂移和验证缺口。
- [x] 根据 Gemini 最终验收修复 sensitive guard 的 `PostToolUse` 伪阻断问题，改为窄 `PreToolUse Bash` 事前检查。
- [x] 基于 `kxslyy` release 任务复盘，落地 evidence manifest、dirty classifier、Tooling Gaps、Phase Change Gate 和 Knowledge Promotion Decision。
- [x] 按用户确认的最终方案，落地 External Skill Intake、Grill Check 和 Test Evidence Gate，避免默认安装外部 skill 或增加 fast path 流程税。

## Traceability
- Task ID：task_20260502_real_task_workflow_retrospective
- Run ID：run_20260502_workflow_retro
- Trace ID：trace_real_task_workflow_retro
- Requirement ID：workflow-retro-real-complex-tasks
- Feature ID：starter-pack-quality-flow-tax-optimization
- Issue ID：optional
- PR ID：optional
- Release note：建议记录“基于真实复杂任务复盘优化 Design Gate、测试阶梯、缺陷闭环和压缩触发”

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：只修改 starter-pack 工作流模板、规则和回归合同；不修改业务项目，不同步 Codex Home。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 需求来源：用户要求深入 `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy`、`/mnt/c/Users/admin/Desktop/kaifa/kxdjd`、`/mnt/c/Users/admin/Desktop/kaifa/kxslpt/` 的复杂任务完成流程，评估是否能优化工作流。
- 目标：提高代码质量、降低不必要流程税、提高自动化程度、验证并改进 `brainstorming` 设计前置和软件测试概念融入。
- 非目标：不扫描无关业务代码；不修改业务项目；不提交/推送；不新增重型工具或新默认 hook。
- 验收标准：优化点来自真实任务证据；starter-pack smoke/eval/contract 通过；不把所有任务强制升级为 full brainstorming、完整 TDD 或默认外部 skill。
- 变更边界：本方案仓库 `starter-pack/`、方案文档、根三文件。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 不改 starter，只给复盘建议：流程税最低，但同类问题会重复出现。
  2. 增加新的重型流程/工具：自动化强，但会明显增加流程税。
  3. 在现有规则内做轻量收敛：阶段变化重判 Design Gate、模板内置测试阶梯、轻量缺陷闭环、压缩触发提前化。
- Decision：采用方案 3。
- Trade-offs：增加少量规则文本和 smoke 检查，换取真实任务中已暴露问题的稳定改进；不新增默认工具、不扩大 hooks、不强制绑定外部缺陷系统。
- User approval：inherited；用户要求评估并优化工作流。

## Scope
本次会改：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/references/workflow-details.md`
- `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
- `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- `starter-pack/profiles/full/project/.codex/hooks.json`
- `starter-pack/scripts/merge-hooks.py`
- `starter-pack/scripts/verify-starter-pack-contract.sh`
- `starter-pack/workflow.manifest.yaml`
- `starter-pack/profiles/full/README.md`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/evals/case-13-brainstorming-design-gate.md`
- `starter-pack/project/.agents/evals/case-15-risk-tier-and-verification-matrix.md`
- `starter-pack/project/.agents/evals/case-23-defect-management.md`
- `starter-pack/project/.agents/evals/case-24-evidence-and-diff-guard.md`
- `starter-pack/project/.agents/evals/case-25-thin-root-routing.md`
- `starter-pack/project/.agents/evals/case-27-external-skill-intake.md`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次不改：
- 不改 Codex Home。
- 不改 `kxslyy`、`kxdjd`、`kxslpt` 业务项目。
- 不新增默认 hooks、CI 依赖或工具安装。
- 不把 `enhanced-review` 变成默认强制项。
- 不安装 `awesome-codex-skills` 或任何外部 skill。
- 不强制所有任务 Grill / TDD，只对高风险条件触发轻量 gate。

## Minimal file set
- 真实项目证据：两个项目的 `task_plan.md`、`findings.md`、`progress.md` 和 `.agents/tasks/**/progress.md` / `task_plan.md`
- starter 规则：`AGENTS.md`、三个 repo-local skill、模板、smoke/eval

## Architecture Impact
- Impact：none
- 影响边界：只调整 workflow 规则和模板，不改变 starter-pack 分层。
- 决策：不新增新的状态层或工具层。
- 是否更新 `architecture-notes.md`：not-needed

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、planning-with-files、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：not-needed
- Tooling router：not-needed
- External skill intake：catalog-only / not-installed

## Assumptions
- 三文件和任务归档基本可信，能代表真实任务流程。
- 本次优化应服务中大型长期项目，但默认仍保持 fast path。
- 高质量不是更多流程，而是更早暴露设计取舍、更准选择测试、更好控制上下文膨胀。
- 缺陷管理应该服务 bugfix / 回归 / 生产问题闭环，不应让所有任务都变成缺陷流程。

## Constraints
- 不引入新依赖。
- 不新增默认自动化 hook。
- 不把所有复杂任务强制 full brainstorming。
- 不要求所有代码改动先写完整 TDD；按风险和测试可行性分层。
- 不强制所有任务创建缺陷记录；不强制绑定 Jira/GitHub Issues。
- 外部 skill catalog 只能作为候选来源；接入前必须检查重复、状态源、权限、验证、项目规则和回退。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|
| starter 规则/模板 | base smoke、base eval、contract、diff check | none | diff review | block | 命令输出 |
| full profile smoke | 临时目录 apply full 后 smoke | none | none | block | 命令输出 |
| 复盘结论 | 真实任务 evidence 对照 | none | 本地 review | warn | findings/progress |
| 缺陷管理规则 | base/full smoke、eval case-23、contract | none | diff review | block | 命令输出 |

## Execution Table
| files | action | input | output | acceptance | verify | done |
|---|---|---|---|---|---|---|
| `.agents/tasks/20260429-markitdown-document-ingestion/*` | 归档上一任务 | 根三文件 | 历史归档 | 新任务三文件不混写旧状态 | 文件存在检查 | done |
| `findings.md` / `progress.md` | 记录复盘证据 | 真实任务三文件与归档 | 可追溯复盘结论 | 结论对应证据路径和统计 | grep/python 统计 | done |
| starter 规则/skill/template | 轻量优化 | 真实任务缺口 | Design Gate 重判、测试阶梯、压缩触发 | 不增加默认重流程 | smoke/eval/contract | done |
| smoke/eval/README/方案文档 | 更新回归合同 | 新规则 | 自动检查关键规则存在 | base/full 通过 | commands | done |
| defect management | 轻量补强 | 调研结果和现有缺口 | Defect Records、Defect Closure Criteria、Defect Status | 只在缺陷类任务触发 | smoke/eval/contract/full smoke | done |
| evidence/diff guard | 轻量补强 | 高热 skills 项目和 Gemini 复核 | Negative Constraints、Acceptance Evidence、Diff-to-Plan、Failure Loop Guard、Hybrid Local Review | 不新增默认 hook / 重工具 | smoke/eval/full smoke | done |
| thin-root routing | 常驻上下文瘦身 | Gemini 反方辩论 + OpenAI/Claude/long-context 证据 | `AGENTS.md` 降到 108 行，细节迁入 `workflow-details.md` | 保留强路由和否决规则 | smoke/eval/full smoke | done |
| gemini strict review | 挑刺后修复 | `gemini-3.1-pro-preview` 评审 | 收窄 code review 强路由、Step 7 服从模板伸缩、补高危止损、补 no-repro/waived 状态、修复方案文档列表缩进 | 不恢复大百科式 AGENTS | smoke/eval/contract/full smoke | done |
| sensitive guard lifecycle | 必修修复 | Gemini 最终验收 Critical | 增加窄 `PreToolUse Bash` 运行 sensitive guard；`PostToolUse Bash` 只保留执行后记录提醒；文档和 smoke 同步 | 不启用 broad PreToolUse，不做路径改写或长上下文注入 | smoke/eval/contract/full smoke + Gemini 定向复审 | done |
| release evidence hygiene | 轻量补强 | `kxslyy` release 任务复盘 + Gemini CLI 只读评审 | 新增 dirty classifier、run manifest、Tooling Gaps、Phase Change Gate 和 Knowledge Promotion Decision | 不把 tooling-router 放进 hook，不新增动态模板引擎 | smoke/eval/contract/full smoke | done |
| external skill intake gates | 轻量补强 | 用户确认 + Gemini 负收益复核 | External Skill Intake、Grill Check、Test Evidence Gate、CI/Sentry/Web 候选工具边界 | 不安装外部 skill，不新增默认 hook，不强制所有任务 TDD | smoke/eval/contract/full smoke | done |

## Acceptance criteria
- [x] 验证任务转代码修复时需要重判 Design Gate。
- [x] `Verification Matrix` 模板包含轻量测试阶梯，而不是只靠自由文本。
- [x] 长会话/超大上下文有明确压缩与开新会话触发建议。
- [x] `brainstorming` 仍分级，不把纯验证、纯部署状态确认强制升级。
- [x] smoke/eval/contract 通过。
- [x] bugfix / 回归 / 生产问题具备复现、期望/实际、环境、严重度/优先级、关闭条件和回归证据入口。
- [x] 非缺陷任务可写 `not-needed`，不增加固定流程税。
- [x] 每个验收项必须映射 evidence method，但不强制全部 shell 化。
- [x] 实际 diff 需要对照 Scope / Negative Constraints / Execution Table，不靠文件数或行数硬限制。
- [x] local review 先看机器验证，再做短语义审查，不把 linter 当完整 code review。
- [x] `AGENTS.md` 行数不超过 250 行，且复杂能力仍能通过按需路由找到。
- [x] thin-root 修复后没有重新引入小任务默认加载 code review 细则或强填表税。
- [x] sensitive guard 的 strict block 运行在 Bash 命令执行前，不再依赖 `PostToolUse` 事后伪阻断。
- [x] release 级任务有结构化 dirty 分类、run manifest 和工具缺口记录入口。
- [x] 外部 skill catalog 明确为候选来源，不作为默认依赖或全局安装项。
- [x] high / release 风险任务有轻量 Grill Check 与 Test Evidence Gate 入口，并允许 waiver。

## Evidence required before done
- [x] 每个验收项都有对应验证记录。
- [x] 每个 `Execution Table` 行都有 `verify` 结果。
- [x] 未验证内容已写入 `progress.md`。
- [x] Red-team checklist 结论已写入 `progress.md`。
- [x] 新增 case-24 覆盖 evidence 与 diff guard。
- [x] 新增 case-25 覆盖 thin-root routing。

## Risks
- 风险 1：规则加太多会提高流程税。
- 风险 2：过度强调 brainstorming 可能让明确 bugfix 变慢。
- 风险 3：测试阶梯如果写成强制全跑，会拖慢长期开发。

## Open questions
- 无阻塞问题；按轻量规则优化执行。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
