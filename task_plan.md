# Task Plan

## Task
实施 workflow trigger convergence remediation：统一 Behavior / Example Contract 触发口径，清理总方案旧 skill 片段，收窄 Known-Bad Path Guard，并增强 role-review packet validator 的 strict / risk-tier 伸缩和 source hash 校验。

## Current phase
- 阶段：completed
- 最近计划同步时间：2026-05-15

## Risk Tier
- Tier：standard
- Impact Scope：cross-package
- 理由：修改 starter-pack 核心指令、总方案文档、validator、behavior eval、smoke、README 和根三文件；不改业务仓库、不新增依赖、不执行外部写。

## Requirement Contract
- 需求来源：用户要求按已评估的第三方审查建议开始修复。
- 目标：
  - Behavior / Example Contract 触发条件在 `AGENTS.md`、`workflow-details.md`、`requirements-to-plan`、`task_plan.md` 模板和 `code_review.md` 中保持一致。
  - 总方案文档不再内嵌过期 `requirements-to-plan` / `ship-check` 长片段，只指向 canonical 文件。
  - Known-Bad Path Guard 不吞掉普通 fast path 的单次 lint / test / build 验证。
  - `validate-role-review-packet.py` 默认允许 light packet，`--strict` 或 `--risk-tier high|release` 才强制 Review Evidence Index。
  - `source_sha256` 至少校验为 64 位 hex。
  - 新增行为回归覆盖 light packet、strict packet、invalid source hash。
- 非目标：
  - 不做 shell behavior eval 全量迁移到 Python。
  - 不实现 source excerpt hash 复算。
  - 不创建 compact 物理模板。
  - 不默认多 agent 编队。
  - 不同步业务项目。
  - 不提交、不推送。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | fast path 小改 | 用户只做低风险小型行为变化 | 读取 workflow 触发规则 | 默认 micro-local-check，不强制完整 Behavior Contract | standard/high/release 仍可触发 | A1 | smoke + grep | command | pass |
| S2 | 冷启动新会话 | 读取总方案文档 | 查找 skill 说明 | 看到 canonical 文件索引，不读到旧 skill 长片段 | 不允许旧 skill 示例覆盖 starter-pack | A2 | grep | command | pass |
| S3 | 普通验证命令 | fast path 只运行一次 test/build | 读取 Known-Bad guard | 不触发长上下文，失败/重复失败/known-bad 才升级 | release/external-system 仍强制 guard | A3 | smoke + grep | command | pass |
| S4 | light reviewer packet | packet 没有 Review Evidence Index | 运行 validator 默认模式 | 通过基础脱敏/文件/metadata 检查 | strict/high/release 不能通过 | A4 | behavior eval | command | pass |
| S5 | high-risk reviewer packet | packet 缺 Review Evidence Index | 运行 `--strict` | validator 失败并报告缺 evidence index | 不允许 high/release 缺硬证据 | A5 | behavior eval | command | pass |
| S6 | scenario snapshot hash | source_sha256 非 64 hex | 运行 validator | validator 失败 | 64 hex 通过 | A6 | behavior eval | command | pass |

## Design Checkpoint
- Brainstorming：light。
- Decision：做收敛补丁，保留现有架构。
- Trade-offs：先修触发口径和确定性校验；shell behavior eval 迁移、source excerpt hash 复算和 compact 模板后续再做。

## Negative Constraints
- 不把 low / fast path 拖入完整 Behavior Contract。
- 不把总方案文档变成第二套 skill / template 来源。
- 不让 light reviewer packet 承担 high/release evidence 标准。
- 不降低 high/release reviewer packet 的证据要求。
- 不做未要求的 commit / push / 业务项目同步。

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| trigger docs | 统一 Behavior Contract 触发词 | S1 finding | canonical wording | fast path 不被宽触发吞掉 | smoke/grep | pass | yes |
| total doc | 删除旧 skill 长片段 | S2 finding | canonical index | 冷启动不读旧规则 | grep | pass | yes |
| AGENTS guard | 收窄 Known-Bad guard | S3 finding | 与 Strong Routing 一致 | 普通验证命令不触发长上下文 | smoke/grep | pass | yes |
| role packet validator | 增加 strict/risk-tier/hash 校验 | S4/S5/S6 finding | 默认 light，strict high | 行为 eval 正反例通过 | behavior eval | pass | yes |
| README/smoke/eval | 更新目录树和断言 | onboarding + regression | smoke 覆盖新边界 | base/full/eval 通过 | command | pass | yes |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|
| A1 trigger convergence | S1 | command | base/full smoke + grep | none | none | block | `.agent-state/runs/20260515-trigger-convergence/base-smoke.log`, `trigger-grep.log` |
| A2 canonical total doc | S2 | command | grep old section removed | none | none | block | `.agent-state/runs/20260515-trigger-convergence/total-doc-grep.log` |
| A3 known-bad guard convergence | S3 | command | base/full smoke + grep | none | none | block | `.agent-state/runs/20260515-trigger-convergence/base-smoke.log`, `full-smoke.log` |
| A4 light packet default | S4 | command | Python behavior eval | none | none | block | `.agent-state/runs/20260515-trigger-convergence/behavior-runner.log` |
| A5 strict packet evidence | S5 | command | Python behavior eval | none | none | block | `.agent-state/runs/20260515-trigger-convergence/behavior-runner.log` |
| A6 source hash format | S6 | command | Python behavior eval | none | none | block | `.agent-state/runs/20260515-trigger-convergence/behavior-runner.log` |
| A7 full profile compatibility | not-needed | command | temp git full smoke | none | none | block | `.agent-state/runs/20260515-trigger-convergence/full-smoke.log` |

## Acceptance Criteria
- [x] Behavior Contract 触发口径跨文件一致。
- [x] 总方案文档不再内嵌旧 skill 长片段。
- [x] Known-Bad Path Guard 不再与 fast path 单次验证命令冲突。
- [x] `validate-role-review-packet.py` 支持 `--strict` / `--risk-tier`。
- [x] `source_sha256` 需要 64 位 hex。
- [x] behavior eval 覆盖 light packet、strict packet、invalid source hash。
- [x] base smoke、workflow eval、full profile smoke、starter contract、语法检查、`git diff --check` 通过。

## Open Questions
- 无阻塞问题。
