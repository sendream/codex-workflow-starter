# Task Plan

## Current phase

- Active task id: `20260726-harness-phase1a-hardening`
- Lifecycle state: `submitted`
- 阶段：Phase 1A Hardening 规格已修订、提交、推送并完成独立复审；尚未编写或执行 v2 实施计划。

## Workflow Routing

| field | value |
|---|---|
| Risk Tier | high |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | 规格控制实验隔离、隐藏 Oracle、Gate/Attestation 和 generation 撤销；错误合同会使后续模型评测失真。 |

## Requirement Contract

| id | requirement | acceptance |
|---|---|---|
| H1 | Candidate 与 Hidden/Runner-private 形成 OS 级文件和进程隔离。 | Candidate namespace 只含 opaque public staging；无宿主路径、Oracle、Canary、继承目录 FD 或残留进程。 |
| H2 | Host 只消费安全快照。 | Workspace 使用 descriptor-relative、no-follow、same-inode 读取；拒绝 symlink、hardlink 和特殊文件。 |
| H3 | Gate 不循环自证。 | Gate 只消费白名单叶子 Artifact；Evaluator A 与 Verifier B 独立重算，最终报告只消费 B。 |
| H4 | v1 被机械撤销。 | 保留 v1 原始字节和撤销记录；资格入口拒绝 v1；正式 v2 绑定冻结 Suite Manifest。 |
| H5 | Oracle 独立性有明确等级。 | I1 与 I2 分开；I2 Review Record 绑定 Authority Digest；本轮全局 M0 固定为 false。 |
| H6 | Schema 与 Generation 不静默漂移。 | 四个 Schema family 分 v1/v2；正式 Artifact 后任一权威摘要变化都提升 generation。 |
| H7 | 保持范围克制。 | 不实现 Phase 1B、模型调用、数据库、Evolver、Repair、starter-pack 或业务项目修改。 |
| H8 | 高风险状态可机械恢复。 | 根三文件包含一致 task id、risk/impact、场景、验证矩阵、审阅判断和证据账本。 |

## Scope

- 修改 Hardening 规格及其权威导航。
- 标记旧 v1 实施计划为 historical/superseded。
- 修复根三文件的高风险机器字段。
- 运行文档差异、迁移一致性和源仓库自检。
- 通过后提交、推送并发起新的只读独立审核。

## Negative Constraints

- 不修改 `experiments/generic-harness-benchmark/` 实现或测试。
- 不执行 Phase 1A v2、Phase 1B 或任何模型 Trial。
- 不新增分支、worktree、依赖、服务或数据库。
- 不修改 starter-pack、业务项目、Codex Home、部署或生产数据。
- 不把外部审阅或 `local-unsigned` Artifact 表述为第三方认证。

## Behavior Scenarios

| scenario_id | acceptance_id | given | when | then / observable outcome | evidence_method | case_class |
|---|---|---|---|---|---|---|
| H-S1 | H-A1 | v1 具有已复现隔离与自证缺陷 | 读取修订后规格 | v1 被机械撤销，v2 只有冻结权威后可正式铸造 | 文档断言与链接检查 | positive |
| H-S2 | H-A2 | Candidate 可制造路径和进程竞态 | 检查隔离合同 | Host 只读安全快照，FD、mount、资源和 RPC 边界均有确定性负例 | 规格覆盖审计 | negative |
| H-S3 | H-A3 | Producer 可伪造 pass 派生字段 | 检查 Gate DAG | 派生字段不能成为叶子，Verifier B 独立重算且有四态真值表 | 规格覆盖审计 | negative |
| H-S4 | H-A4 | Critical Oracle 仅达到 I1/I2 局部复核 | 生成阶段报告 | `m0_independent_established=false` 且 Phase 1B 保持三项 blocker | 停止门文本检查 | boundary |
| H-S5 | H-A5 | 高风险根状态被任务恢复器读取 | 运行 strict migration validator | 三文件 task id 一致，Risk Tier=high，严格校验启用 | 机器校验 | positive |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | oracle / expected observable | status |
|---|---|---|---|---|---|
| H-A1 | H-S1 | positive | `rg`/文档审阅 | 存在 revocation、dev/formal generation 和 v1 入口拒绝合同 | pass |
| H-A2 | H-S2 | negative | `rg`/文档审阅 | 存在 safe snapshot、FD/mount/RPC/resource 及竞态负例 | pass |
| H-A3 | H-S3 | negative | `rg`/文档审阅 | 存在 leaf allowlist、forbidden derived input、A/B 边界和 truth table | pass |
| H-A4 | H-S4 | boundary | `rg`/文档审阅 | 停止门同时含 external review、global M0 和 user authorization | pass |
| H-A5 | H-S5 | positive | `validate-active-task-migration.py` | `status=pass`、`risk_tier=high`、`strict_required=true` | pass |
| H-A6 | H-S1,H-S5 | positive | 源仓库自检与 `git diff --check` | 命令退出 0 | pass |

## Execution Table

| step | status | output |
|---|---|---|
| 1. 逐项验证红队意见 | complete | 5 个 Critical 和 4 组 implementation-important 边界已确认 |
| 2. 修订 Hardening 与权威链 | complete | 规格、Calibration/HTEC 导航、旧计划状态 |
| 3. 修复根状态机器字段 | complete | `task_plan.md`、`findings.md`、`progress.md` |
| 4. 运行严格校验和自检 | complete | strict migration、127 tests、self-check、`git diff --check` |
| 5. 提交并推送 | complete | `d5fac953af11a64928ee10862ed0434925b413ed` 与 `origin/main` 一致 |
| 6. 独立复审 | complete | 无 Critical；有条件通过并允许进入新的 writing-plans |

## Reviewer Assessment

| review_id | base | verdict | accepted_findings | disposition |
|---|---|---|---|---|
| phase1a-hardening-spec-review-1 | `fc2dfc9937f36d010ae0b096e1f4780199ff8125` | not-ready-for-writing-plans | C1–C5、I1–I4 | 全部纳入本轮有限修订；不扩展实现范围 |
| phase1a-hardening-spec-review-2 | `fc2dfc9937f36d010ae0b096e1f4780199ff8125..d5fac953af11a64928ee10862ed0434925b413ed` | conditional-pass | I1–I5 必须进入新实施计划 | 无设计级 Critical；Phase 1B 继续 blocked |

## Final Evidence Ledger

该账本的可执行状态由 `progress.md` 持有；本文件只定义 acceptance 与 scenario。

## Authority

- 当前安全勘误：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`
- Phase 0–2 科学合同：`docs/superpowers/specs/2026-07-25-harness-change-assurance-calibration-design.md`
- Evidence 语义：`docs/superpowers/specs/2026-07-25-harness-trajectory-evidence-contract-design.md`
- 已撤销的历史 v1 计划：`docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md`

## Next Action

根据已确认的审查范围编写新的 Phase 1A Hardening implementation plan；不得直接进入实现或 Phase 1B。
