# Task Plan

## Task
按用户确认的终版意见优化 codex-workflow starter-pack：补 Design Re-gate、Release S0/S1 Red-team、Tracked Runtime/Data Guard、Final Evidence Ledger、Verification Script Capture、Tooling Gap Debt、Progress Compaction、Legacy Runs Hygiene，以及 Graphify Decision 防误用规则。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-05-06

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改工作流模板、规则、脚本、eval 和 smoke；不改业务代码、不同步外部项目。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 需求来源：用户确认的终版优化清单。
- 目标：提高复杂任务交付可靠性、验收可审计性和 Graphify 使用边界，同时保持普通开发低流程税。
- 非目标：不启用 Graphify 自动 hooks，不让 tooling-router 自动刷新图谱，不强制所有任务 full brainstorming/TDD，不强制所有 release 外部 reviewer。
- 验收标准：base smoke、workflow eval、starter contract、full profile apply+smoke 通过；文档和模板体现新规则；普通 workspace 编辑仍无需确认。
- 变更边界：只改 starter-pack / 方案文档 / 根三文件；不改 Codex Home 和业务项目。

## Design Checkpoint
- Brainstorming：light
- Phase Change Gate：not-needed
- Decision：采用“风险点硬化 + 默认轻流程”的方案。
- Trade-offs：增加少量模板字段和脚本，但只在 release/push/证据收口/Graphify refresh 等风险点触发。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/code_review.md`
- `starter-pack/project/.agents/references/*`
- `starter-pack/project/.agents/skills/*`
- `starter-pack/project/.agents/templates/*`
- `starter-pack/project/.agents/scripts/*`
- `starter-pack/project/.agents/evals/*`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次不改：
- Codex Home
- 业务项目
- Git remote / branch
- Graphify 自动启用逻辑

## Negative Constraints
- 不把 Graphify 接入 hooks。
- 不让 `tooling-router run` 自动刷新图谱。
- 不让普通代码编辑需要人工确认。
- 不把 Legacy Runs Hygiene 放进默认任务流程。
- 不自动删除 `.agents/runs` 历史 evidence。

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `AGENTS.md` / `code_review.md` | 补 Design Re-gate、Release Red-team、Push Runtime/Data Guard | 终版意见 | 风险动作硬边界 | 普通编辑不加确认，push/release 强化 | smoke | pass | yes |
| `workflow-details.md` / `tooling-map.md` | 补执行硬化和 Graphify Decision | 终版意见 | Graphify 四模式 + evidence ledger / script capture / debt / hygiene | 不自动刷新、不默认流程税 | smoke/eval | pass | yes |
| templates / skills | 补 Graphify Decision、Final Evidence Ledger、Script Capture、Tooling Gap Debt | 终版意见 | 三文件和 requirements/ship-check 可执行 | 复杂任务收口口径一致 | smoke/eval | pass | yes |
| scripts | 增强 staged dirty classifier，新增 capture / archive 维护脚本 | 真实项目压测发现 | `--staged-only`、capture-run-script、archive-legacy-runs | 可诊断、可捕获、可维护，不自动删除 | syntax/smoke | pass | yes |
| eval / smoke | 增加执行硬化、Graphify 防误用、legacy hygiene 合同 | 新规则 | case-30/31/32 + smoke 断言 | 防止后续滑坡 | eval/smoke | pass | yes |
| README / 方案文档 | 同步终版规则 | starter-pack 改动 | 用户可读说明 | 文档和实现一致 | contract/diff | pass | yes |

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| base starter smoke | command | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | none | none | block | pass |
| workflow eval | command | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | none | none | block | pass |
| starter contract | command | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | none | none | block | pass |
| full profile apply | command | 临时 git repo apply full 后 smoke | none | none | block | pass |
| shell / python syntax | command | `sh -n` / python syntax via smoke | none | none | block | pass |
| diff hygiene | command | `git diff --check` | none | none | warn | pass |

## Acceptance criteria
- [x] Graphify Decision 四模式写入规则、模板、requirements-to-plan 和 tooling-map。
- [x] tooling-router 边界明确为 Graphify plan/validate only，不自动 refresh。
- [x] Design Re-gate、Release S0/S1 Red-team、Tracked Runtime/Data Guard 写入规则。
- [x] Final Evidence Ledger、Verification Script Capture、Tooling Gap Debt 写入模板和 ship-check。
- [x] Legacy Runs Hygiene 作为显式维护 lane，并提供 dry-run / manifest / archive 脚本。
- [x] 新增 eval case 覆盖执行硬化、Graphify 防误用和 legacy hygiene。
- [x] 必需验证通过。

## Risks
- 风险：新增维护脚本需要项目 owner 决定何时归档旧 evidence。
- 处理：Legacy Runs Hygiene 默认只 dry-run / manifest，不自动删除或默认归档。

## Open questions
- 无阻塞问题。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-05-06 | full profile apply 使用旧参数 `--target` | 脚本拒绝，提示应使用 `--project-dir` | 改用 `--project-dir` 并通过 full smoke |
