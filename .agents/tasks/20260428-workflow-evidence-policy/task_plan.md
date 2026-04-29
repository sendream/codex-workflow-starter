# Task Plan

## Task
审计现有 Codex 多项目工作流后，低流程税融入“任务/运行 ID、证据化验证、轻量工具策略网关”增强。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-04-28

## Goal
- [x] 审计现有三文件、tooling-router、hooks、Graphify 和 starter-pack 边界，确认不重复建设。
- [x] 在模板中加入复杂任务可用的 `task_id / run_id / trace_id` 与 evidence 字段。
- [x] 让 tooling-router 支持轻量策略字段、审批判断和本地 run artifact。
- [x] 增加 `.agents/runs/` 本地证据目录约束，避免污染 git。
- [x] 更新 README、eval 和 smoke，保证新合同可回归。
- [x] 完成 base/full/browser profile 验证和 diff check。

## Traceability
- Task ID：task_20260428_workflow_evidence_policy
- Run ID：run_20260428_current
- Trace ID：trace_workflow_evidence_policy
- Requirement ID：workflow-evidence-policy
- Feature ID：starter-pack-long-project-quality
- Issue ID：optional
- PR ID：optional
- Release note：建议记录“新增任务/运行 ID、证据化验证和 tooling-router 轻量策略网关”

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改 starter-pack 模板、脚本、文档和回归合同；不改业务项目，不引入外部运行时。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 需求来源：用户同意低流程税优化方案，并要求优化前先审核已有工作流再决定融入方式。
- 目标：保留当前 `AGENTS.md + 三文件 + tooling-router + hooks` 主干，只补强可追踪 ID、验证证据和工具策略边界。
- 非目标：不新增 `.agents/state/workflow.yaml` 作为状态源；不接 LangGraph、CrewAI、OpenHands、OPA；不让 hooks 启动重型 agent；不让 `progress.md` 完全生成化。
- 验收标准：starter-pack smoke/eval/contract/full profile/browser profile 验证通过；新字段不破坏旧项目缺省 tooling-map；run artifacts 默认 gitignored。
- 变更边界：本方案仓库 starter-pack、根三文件和方案文档；不自动同步 Codex Home 或业务项目。

## Design Checkpoint
- Brainstorming：light
- Options：
  1. 平台化重构：新增 workflow.yaml、runtime 和 policy engine；能力强但流程税高，暂不采用。
  2. 只写文档规则：风险低但不可验证，暂不采用。
  3. 在现有三文件和 tooling-router 上做低成本增强：采用。
- Decision：采用方案 3。
- Trade-offs：需要扩展 tooling-router 和 smoke，但不改变 fast path，不引入第三方依赖。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/skills/ship-check/SKILL.md`
- `starter-pack/project/.agents/skills/project-context/SKILL.md`
- `starter-pack/project/.agents/evals/case-18-tooling-router.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/project/.agents/runs/README.md`
- `starter-pack/project/.agents/runs/.gitignore`
- `starter-pack/README.md`
- 根三文件

本次不改：
- 不改 Codex Home。
- 不改业务项目。
- 不新增外部 agent runtime。
- 不修改 `.codex/hooks.json` 自动启动重型工具。
- 不改变 Graphify 默认显式触发策略。

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/project/.agents/scripts/tooling-router.py`
- `starter-pack/project/.agents/references/tooling-map.md`
- `starter-pack/project/.agents/templates/task_plan.md`
- `starter-pack/project/.agents/templates/progress.md`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/README.md`

## Architecture Impact
- Impact：none
- 影响边界：增强工作流合同和验证证据，不改变 starter-pack 分层。
- 决策：not-needed
- 是否更新 `architecture-notes.md`：not-needed

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、brainstorming(light)、planning-with-files(manual)、verification-before-completion
- planning-with-files mode：manual
- Graphify status：disabled
- Graphify action：不使用
- Tooling map：read
- Tooling router：done

## Assumptions
- 当前三文件继续作为人类和 Codex 的权威状态源。
- `.agents/runs/` 只保存本地运行证据和日志，默认不提交。
- 轻量策略字段可以通过 tooling-map 表格扩展完成，不需要单独 OPA/Rego。

## Constraints
- 不引入第三方依赖。
- 新字段必须兼容旧 tooling-map 表头。
- 默认不要求 fast path 填写 task/run/trace ID。
- 只有工具表明确要求 approval 时，router 才阻止直接执行。

## Verification Matrix
| change type | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|
| starter-pack 模板和脚本 | `git diff --check`、base smoke、eval、full profile smoke、browser smoke、contract | none | diff review | block | 命令输出和临时 full profile smoke |
| tooling-router 行为 | smoke 中覆盖 plan/run/validate/artifacts/approval-required | none | JSON payload review | block | `/tmp/tooling-router-*.json` 与 `.agents/runs/<run_id>/tooling-router-result.json` |

## Execution Table
| files | action | input | output | acceptance | verify | done |
|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/scripts/tooling-router.py` | 扩展 | 现有 router | policy 字段、approval、run artifact | 旧表头兼容；新表头可阻止未批准工具 | smoke + py syntax + legacy schema check | done |
| `starter-pack/project/.agents/templates/*.md` | 更新 | 现有模板 | IDs/evidence 字段 | 复杂任务可记录 task/run/trace 和证据路径 | smoke grep | done |
| `starter-pack/project/.agents/references/tooling-map.md` | 更新 | 现有 registry | 轻量策略字段 | 不新增第二套 policy 文件 | smoke grep | done |
| `starter-pack/project/.agents/runs/*` | 新增 | 运行证据需求 | README + gitignore | 运行产物不污染 git | smoke + graphifyignore check | done |
| smoke/eval/README | 更新 | 新合同 | 回归覆盖 | base/full/browser 验证通过 | commands | done |

## Acceptance criteria
- [x] `tooling-router.py` 兼容旧 `Tool Registry` 表头。
- [x] `tooling-router.py --mode run` 默认写入 `.agents/runs/<run_id>/` 证据。
- [x] approval-required 工具未传 `--approved` 不会执行。
- [x] 模板包含 `Task ID`、`Run ID`、`Trace ID` 和 evidence。
- [x] `.agents/runs/` 默认只提交 README 和 `.gitignore`。
- [x] 不新增默认 LangGraph / CrewAI / OpenHands / OPA / workflow.yaml。

## Evidence required before done
- [x] 每个验收项都有对应验证记录。
- [x] 每个 `Execution Table` 行都有 `verify` 结果。
- [x] 未验证内容已写入 `progress.md`。
- [x] `Changed Files Manifest` 已写入 `progress.md`。
- [x] Red-team checklist 结论已写入 `progress.md`。

## Risks
- 风险 1：tooling-router 扩展过度，导致旧项目表格解析失败。处理：已补旧表头兼容验证。
- 风险 2：run artifact 默认生成可能产生本地文件噪声。处理：新增 `.agents/runs/.gitignore` 并加入 `.graphifyignore`。

## Open questions
- 无阻塞问题；按低成本方案执行。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
