# Task Plan

## Task
按最终评审意见优化 codex-workflow starter-pack：运行态迁移到 `.agent-state/`、补 workflow behavior eval、hooks runtime self-check、轻量化风险确认、Requirement Contract / Verification Matrix evidence / Code Review severity / External Skill Intake / Docs Freshness 等合同。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-05-05

## Goal
- [x] 审核已有工作流，避免重复造机制或引入负优化。
- [x] 将新写入的 flags、run evidence、active task scratch 迁到 `.agent-state/`。
- [x] 保留 `.agents/tasks` 为完成任务 handoff 归档，明确运行态不得依赖写入该目录。
- [x] 增加 hooks runtime self-check。
- [x] 将 workflow eval 从纯 Markdown 结构检查补强为最小 behavior eval。
- [x] 固化 Requirement Contract 四字段和 Verification Matrix evidence 规则。
- [x] Code Review findings 改为 `S0/S1/S2/S3`，避免和 `Risk Tier` 混淆。
- [x] External Skill Intake 增加 trigger eval / collision / permission / artifact / exit criteria。
- [x] Docs Freshness 只在 API / SDK / 云服务 / 依赖 / 部署 / 鉴权 / 浏览器自动化 / 新工具接入时触发。
- [x] 更新 README、方案文档和根三文件。
- [x] 跑通 base smoke、full profile smoke、document ingestion smoke、starter-pack contract。
- [x] 用户授权后修复 `verify-hooks-runtime.sh` trust 误报 degraded，并同步回业务项目。

## Traceability
- Task ID：task_20260505_final_workflow_hardening
- Run ID：run_20260505_agent_state_behavior_eval
- Trace ID：trace_final_workflow_hardening
- Requirement ID：workflow-final-hardening
- Feature ID：starter-pack-runtime-state-and-behavior-gates
- Issue ID：optional
- PR ID：optional
- Release note：建议记录“工作流运行态迁移到 `.agent-state`，新增 hooks runtime self-check、behavior eval、review severity 和外部 skill 准入 trigger eval”

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改 starter-pack 工作流模板、脚本、文档和验证合同；不修改业务项目，不同步 Codex Home。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 用户可见目标：最终版工作流更适合中大型长期项目，减少运行态写入保护目录的风险，并用行为验证证明关键路由/gate 正常工作。
- 非目标：不新增 LangGraph/OpenHands/CrewAI 等新运行层；不启用 Graphify 默认自动化；不安装外部 skill；不提交/推送/同步。
- 验收口径：base/full/document profile 和 contract 全部通过；文档不再把 `.agents/state` / `.agents/runs` 当新写入目标；普通 workspace 代码编辑无需确认，只有风险动作前确认。
- 负向约束：不扩大 hooks 权限；不把 docs-freshness 变成默认联网；不把 review severity 和 Risk Tier 混用；不引入第二套任务状态源。

## Design Checkpoint
- Brainstorming：light
- Decision：采用“轻量合同 + 运行态隔离 + behavior eval”的收口方案。
- Trade-offs：增加少量模板和 smoke 断言，但避免把所有任务拖入重流程；保留旧路径只读兼容，降低已初始化项目迁移风险。
- User approval：用户已同意开始优化。

## Scope
本次会改：
- `starter-pack/project/.agent-state/`
- `starter-pack/project/.agents/scripts/*`
- `starter-pack/project/.agents/evals/*`
- `starter-pack/project/.agents/references/*`
- `starter-pack/project/.agents/skills/*`
- `starter-pack/project/.agents/templates/*`
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/profiles/full/*`
- `starter-pack/profiles/document-ingestion/*`
- `starter-pack/README.md`
- `starter-pack/scripts/verify-starter-pack-contract.sh`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次不改：
- Codex Home。
- 业务项目。
- Git remote / branch / commit / push。
- Graphify 默认启用逻辑。

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| base starter 合同 | command | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | none | none | block | pass |
| full profile 初始化 | command | 临时 git repo apply full 后 smoke | none | none | block | pass |
| document ingestion 输出路径 | command | 临时 git repo apply document-ingestion 后 smoke | none | none | block | pass |
| manifest / README / hooks 合同 | command | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | none | none | block | pass |
| 文档一致性 | grep / diff review | `.agent-state` 新写入、旧路径只读兼容 | none | local review | warn | pass |

## Execution Table
| files | action | input | output | acceptance | verify | done |
|---|---|---|---|---|---|---|
| `.agent-state/` | 新增运行态目录模板 | final review | README + gitignore | 说明 flags/runs/tasks fallback | base/full smoke | yes |
| scripts | 迁移写入路径和 self-check | 旧 `.agents/state/runs` | `.agent-state/flags` / `.agent-state/runs` | 工具 evidence 不写保护目录 | smoke/eval | yes |
| hooks trust parsing | 修复误报 | Codex `config.toml` | trusted project 输出 healthy | 兼容 WSL / Windows 路径 | base/full smoke + business check | yes |
| eval/smoke | 补 behavior eval | final review | case-28/29 + deterministic runner | 能证明 router 写路径和 approval gate | base/full smoke | yes |
| templates/docs | 固化合同和证据规则 | final review | Requirement Contract / evidence / S0-S3 / Docs Freshness | 不新增重状态层 | contract + diff review | yes |
| document profile | 输出路径同步 | `.agents/runs` 旧路径 | `.agent-state/runs` | document smoke 通过 | document smoke | yes |

## Acceptance criteria
- [x] `.agent-state/` 成为新运行态写入入口。
- [x] `.agents/state` / `.agents/runs` 只做旧路径兼容读取。
- [x] `.agents/tasks` 只做完成任务归档，运行中 active task 有 `.agent-state/tasks/current/`。
- [x] behavior eval 覆盖 run evidence 路径和 approval-required。
- [x] hooks runtime self-check 存在且只诊断不改配置。
- [x] Code Review severity 使用 `S0/S1/S2/S3`。
- [x] External Skill Intake 具备 trigger eval。
- [x] Docs Freshness 条件触发，不默认联网。
- [x] 普通 workspace 编辑无需确认；提交/推送/外部写/破坏性/生产或敏感操作前确认。

## Risks
- 风险：旧项目仍可能有 `.agents/state` / `.agents/runs` 产物。
- 处理：保留只读兼容读取；新脚本不写旧路径。

## Open questions
- 无阻塞问题。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-05-05 | 直接在 full overlay 目录运行 smoke | 失败，overlay 本身不是完整项目 | 改用临时 git repo 先 apply full 再 smoke |
| 2026-05-05 | 业务项目 `verify-hooks-runtime.sh` 输出 degraded | 脚本未解析 `config.toml` 的 project trust，实际项目已 trusted | 解析 `[projects] trust_level` 并补 trusted 回归 |
