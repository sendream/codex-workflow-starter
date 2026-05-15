# Task Plan

## Task
实施 isolated reviewer packet hardening，并补充高风险 Codex 子 agent reviewer 的模型继承、`xhigh` 推理强度和 timeout/interrupt 处理策略。

## Current phase
- 阶段：completed
- 最近计划同步时间：2026-05-15

## Risk Tier
- Tier：standard
- Impact Scope：cross-package
- 理由：修改 starter-pack 核心指令、role review packet 模板、validator、behavior eval、base/full smoke 和根三文件；不改业务仓库、不新增依赖、不执行外部写。

## Requirement Contract
- 需求来源：用户同意按子 agent 流程复评后的建议进行修复，并要求参考外部优秀经验。
- 目标：
  - 根三文件状态统一，避免 handoff 恢复读到冲突状态。
  - `role-review-packet.md` 记录可复核的原始证据索引，而不是只有 pass 摘要。
  - `role-review-scenario-packet.md` 带来源元数据，保持只读 snapshot，不成为第二状态源。
  - `validate-role-review-packet.py` 检查证据索引、snapshot metadata、脱敏和 finding evidence level。
  - `AGENTS.md` 继续收窄 Behavior / Example Contract 触发，保护 fast path / low。
  - `high` / `release` / `external-system` 的 Codex isolated reviewer 默认继承主 Codex 模型版本，并将 `reasoning_effort` 提升为 `xhigh`；这不是新的 reviewer 触发条件。
  - xhigh reviewer prompt 必须短且自包含；超时或中断导致上下文不完整时记录 `review-incomplete` / `reviewer-timeout`，不依赖 interrupt 后恢复任务。
  - full profile smoke 覆盖新增核心机制。
  - traceability behavior eval 覆盖 WAIVED 正反例。
- 非目标：
  - 不默认启用多 agent 编队。
  - 不让子 agent 写文件、部署、push、读 secrets 或维护第二套状态源。
  - 不引入 GitHub attestation / 完整 SLSA schema。
  - 不同步业务项目。
  - 不提交、不推送。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 新会话恢复 | 根三文件已更新 | 读取 handoff | 三文件均显示 completed，且当前任务一致 | 不允许 findings 仍写执行中 | A1 | local review | file inspection | pass |
| S2 | high / release reviewer | packet 交给只读 reviewer | 读取 Review Evidence Index | reviewer 能看到 command、exit_code、artifact、stdout/stderr summary path | 不允许只有 pass 摘要 | A2 | behavior eval + smoke | command | pass |
| S3 | scenario snapshot | packet 包含 scenario snapshot | reviewer 读取 snapshot | 可看到 generated_at、source_file、source_sha256、readonly_snapshot | 不允许 snapshot 变第二状态源 | A3 | smoke + validator fixture | command | pass |
| S4 | fast path / low 小改 | 低风险行为变化 | 判断 Behavior Contract | 默认 micro-local-check，不强制完整 Behavior Scenarios | standard/high/release 仍可触发 | A4 | smoke | command | pass |
| S5 | traceability waiver | Final Evidence Ledger 为 WAIVED | 运行 traceability validator | 有 matching waiver 通过，无 matching waiver 失败 | 不允许 WAIVED 无 waiver | A5 | behavior eval | command | pass |
| S6 | high-risk Codex reviewer | reviewer 已获授权并启动 | 创建 Codex 子 agent | 不指定 model 以继承主模型版本，设置 `reasoning_effort: xhigh` | 不允许 xhigh 变成启动 reviewer 的新触发条件 | A7 | smoke | command | pass |
| S7 | xhigh reviewer timeout | reviewer 超时或被 interrupt | 收口审查 | 记录 `review-incomplete` / `reviewer-timeout` 并走 fallback | 不允许把 interrupt 后残缺输出当完整 pass | A8 | smoke | command | pass |

## Design Checkpoint
- Brainstorming：light。
- Decision：做收敛性加固，不扩展默认流程。
- Trade-offs：借鉴 SLSA / artifact attestation 的 provenance 思想补本地 source/hash/run metadata；借鉴 BDD / Example Mapping 的 single-source principle，保持 `task_plan.md` 为行为契约唯一权威源；借鉴 agent workflow best practice，只保留条件式只读 reviewer。

## Negative Constraints
- 不创建第二套 plan / progress / scenario 状态源。
- 不把 low / fast path 拖入 high/release 证据链。
- 不把 reviewer 输出当作第二事实源。
- 不把 pass 摘要当成高风险 reviewer 的充分证据。
- 不做未要求的 commit / push / 业务项目同步。

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| root three files | 统一 handoff | subagent S1 finding | completed 状态一致 | 新会话不读到冲突阶段 | local inspection | pass | yes |
| role review templates | 增加证据索引和 snapshot metadata | packet evidence gap | Review Evidence Index / Snapshot Metadata | packet 可审计、snapshot 可追溯 | smoke/eval | pass | yes |
| role review validator | 检查 evidence index 和 metadata | packet 质量缺口 | 缺字段失败，脱敏仍检查 | valid fixture pass，secret/missing fail | behavior eval | pass | yes |
| reviewer policy | 记录同模型继承 + xhigh | 用户确认 | code review / workflow / packet / progress 模板 | high-risk reviewer 可用 xhigh，不改变触发条件 | smoke | pass | yes |
| reviewer timeout policy | 记录不靠 interrupt 兜底 | xhigh 测试失败经验 | code review / workflow / packet / progress 模板 | 超时直接 incomplete，prompt 自包含 | smoke | pass | yes |
| AGENTS routing | 收窄 Behavior Contract 触发 | routing S2 finding | fast path / low 默认 micro review | 小改不被完整 Behavior Contract 吞掉 | smoke | pass | yes |
| full smoke / behavior eval | 补断言和 WAIVED fixture | coverage gap | full profile 与 base 对齐 | base/full/eval 通过 | command | pass | yes |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 handoff consistency | S1 | file inspection | root three files aligned | none | none | block | pass |
| A2 raw review evidence | S2 | command | behavior eval + smoke | none | none | block | pass |
| A3 snapshot provenance | S3 | command | role packet validator + smoke | none | none | block | pass |
| A4 narrowed behavior routing | S4 | command | base/full smoke | none | none | block | pass |
| A5 waiver traceability | S5 | command | behavior eval WAIVED positive/negative | none | none | block | pass |
| A6 full profile compatibility | not-needed | command | full profile temp git apply + smoke | none | none | block | pass |
| A7 xhigh reviewer policy | S6 | command | base/full smoke | none | none | block | pass |
| A8 reviewer timeout policy | S7 | command | base/full smoke | none | none | block | pass |

## Acceptance Criteria
- [x] 根三文件当前阶段一致。
- [x] role review packet 包含可复核 evidence index。
- [x] scenario snapshot 包含 source metadata 且继续声明非状态源。
- [x] validator 拒绝缺证据 / 缺 metadata / secret-like packet。
- [x] fast path / low 小行为变化默认 micro-local-check。
- [x] full profile smoke 覆盖新增核心机制。
- [x] traceability validator 有 WAIVED 正反 fixture。
- [x] Codex 子 agent reviewer 记录 `model: inherited` / `reasoning_effort: xhigh` 策略，且不改变触发条件。
- [x] xhigh reviewer 超时 / interrupt 后上下文不完整时记录 `review-incomplete` / `reviewer-timeout`，不把残缺输出当完整 review。
- [x] base smoke、workflow eval、full profile smoke、starter contract、语法检查、`git diff --check` 通过。

## Open Questions
- 无阻塞问题。
