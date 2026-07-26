# Task Plan

## Current phase

- Active task id: `20260726-harness-phase1a-hardening-plan`
- Lifecycle state: `ready_to_submit`
- 阶段：根据两轮独立复审和补充外部审核，编写新的 Phase 1A Hardening implementation plan；尚未开始实现。

## Workflow Routing

| field | value |
|---|---|
| Risk Tier | high |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | 计划控制 v1 撤销、OS 隔离、Hidden Oracle、Gate/Attestation 和正式 generation；错误顺序会继续产生虚假 M0/Phase 1B 资格。 |

## Requirement Contract

| id | requirement | acceptance |
|---|---|---|
| P1 | 机械撤销 v1 必须是实施 Task 0。 | 当前入口默认拒绝 v1；historical replay 固定 revoked/blocked/M0=false。 |
| P2 | Sandbox Runtime Closure 必须可冻结、可摘要、可机械验证。 | 精确 bwrap/systemd/Python/mount/env/FD/resource 合同进入 Suite Manifest。 |
| P3 | 每个 Hidden Case 使用 Fresh Executor。 | 默认一 Case 一 Namespace/Process/Workspace；Phase 1A 拒绝 stateful sequence。 |
| P4 | 事实、Authority、Gate 和 Attestation 不循环。 | observational leaves 与 authority inputs 分开；A/B 独立重算；B 是唯一报告来源。 |
| P5 | Formal v2 和 I2 Review 具有稳定状态机。 | run root write-once；Review Record 绑定 reviewed authority tree，不因自身提交失效。 |
| P6 | Host 证据不可由 Candidate 伪造。 | Safe Snapshot、Host Broker Event、process fact 和 bounded RPC 均来自 Host boundary。 |
| P7 | 计划保持低税和有限范围。 | 12 个可独立验收任务；不加入数据库、平台、模型、Phase 1B 或 Fixture 大迁移。 |
| P8 | 计划可直接按 TDD 执行。 | 每个任务包含精确文件、接口、失败测试、命令、预期和 commit checkpoint。 |

## Scope

- 新增 `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md`。
- 合并上一轮 I1–I5 与最新 Runtime Closure、Fresh Executor、v1 Task 0 和根状态结论。
- 归档已完成的 `20260726-harness-phase1a-hardening` 设计任务。
- 更新根三文件为 plan-only 状态。
- 运行计划自审、根状态校验和源仓库自检。

## Negative Constraints

- 不修改 `experiments/generic-harness-benchmark/` 实现、测试、Fixture 或 Schema。
- 不执行计划中的 Task 0–11。
- 不运行 v1/v2 Phase 1A、Phase 1B 或模型 Trial。
- 不创建分支、worktree、依赖、服务、数据库或生产 Artifact。
- 不修改 starter-pack、业务项目、Codex Home、部署或生产数据。
- 不提交或推送，除非用户另行授权。
- 不把 writing-plan 表述为 M0/M1、Qualification 或安全认证。

## Behavior Scenarios

| scenario_id | acceptance_id | given | when | then / observable outcome | evidence_method | case_class |
|---|---|---|---|---|---|---|
| P-S1 | P-A1 | 旧 v1 CLI 仍能产生 M0/Phase 1B 字段 | 阅读新计划 Task 0 | 第一个实现任务先撤销全部资格入口并保留受限 historical replay | 计划内容审阅 | negative |
| P-S2 | P-A2 | “Python 所需路径”与 Hidden Case 生命周期不明确 | 阅读 Tasks 2–3 | Runtime Closure 精确冻结；每 Case 使用全新执行域 | 计划内容审阅 | boundary |
| P-S3 | P-A3 | Authority 与 Gate 输入、I2/Generation 状态存在歧义 | 阅读 Tasks 1、7、8 | 输入分类、write-once、review binding 和 B-only report 均有负例 | 计划内容审阅 | negative |
| P-S4 | P-A4 | Host 路径、Audit、RPC 和资源故障可被误归因 | 阅读 Tasks 3–5 | Snapshot/Broker/RPC/Resource 均有 Host boundary 和 provenance Crosswalk | 计划内容审阅 | negative |
| P-S5 | P-A5 | Oracle/Fixture 同源和 Mutation 标签化 | 阅读 Tasks 6、9、10 | Authority 拆分、Critical I1 Oracle 和实际拒绝路径进入零模型 v2 | 计划内容审阅 | positive |
| P-S6 | P-A6 | 计划可能重新扩张成平台 | 执行占位符/范围/接口自审 | 无 TBD/TODO；明确后置数据库、Phase 1B、Fixture 大迁移 | 机器检索与人工审阅 | boundary |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | oracle / expected observable | status |
|---|---|---|---|---|---|
| P-A1 | P-S1 | negative | `rg`/计划审阅 | Task 0 为 v1 revocation，旧入口 fail-closed | pass |
| P-A2 | P-S2 | boundary | `rg`/计划审阅 | Runtime Closure 与 one-case-one-namespace 均有精确合同 | pass |
| P-A3 | P-S3 | negative | `rg`/计划审阅 | Authority/Leaf、A/B、I2、write-once 有文件、接口和测试 | pass |
| P-A4 | P-S4 | negative | `rg`/计划审阅 | Snapshot/Broker/RPC/resource provenance 有测试与停止语义 | pass |
| P-A5 | P-S5 | positive | `rg`/计划审阅 | Critical Oracle、Mutation 和 v2 report 均保持 M0=false/Phase 1B blocked | pass |
| P-A6 | P-S6 | boundary | placeholder/interface/range scan | 无计划失败占位符；不实施越界组件 | pass |
| P-A7 | P-S1,P-S6 | positive | strict migration/self-check/`git diff --check` | 命令退出 0 | pass |

## Execution Table

| step | status | output |
|---|---|---|
| 1. 验证最新外部审核 | complete | 两项新增运行合同有效；旧 v1 CLI 和根状态漂移已本地复现 |
| 2. 合并两轮审核范围 | complete | 保留上一轮 I1–I5，并加入 Runtime Closure/Fresh Executor/Task 0 |
| 3. 归档上一设计任务 | complete | `.agents/tasks/20260726-harness-phase1a-hardening/` |
| 4. 编写 implementation plan | complete | 12 个独立 TDD 任务 |
| 5. 更新根三文件 | complete | 当前 plan-only 活动状态 |
| 6. 计划自审和仓库验证 | complete | 14 组计划自审、strict migration、127 tests、self-check 和 `git diff --check` 通过 |
| 7. 实施选择 | planned | 用户另行选择执行方式并授权 |

## Reviewer Assessment

| review_id | head | verdict | accepted findings | plan disposition |
|---|---|---|---|---|
| phase1a-hardening-spec-review-2 | `d5fac953af11a64928ee10862ed0434925b413ed` | conditional-pass | Authority/Leaf、I2、write-once、Host Audit、resource provenance | Tasks 1、3–5、7–8 |
| external-hardening-review-3 | `d5fac953af11a64928ee10862ed0434925b413ed` | conditional-pass | Runtime Closure、Fresh Executor、v1 Task 0、root drift | Tasks 0、2–3；根状态归档切换 |

## Final Evidence Ledger

该账本的执行结果由 `progress.md` 持有；本文件只定义 acceptance 与 scenario。

## Authority

- 实施计划：`docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md`
- 安全勘误：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`
- 科学合同：`docs/superpowers/specs/2026-07-25-harness-change-assurance-calibration-design.md`
- Evidence 语义：`docs/superpowers/specs/2026-07-25-harness-trajectory-evidence-contract-design.md`
- 历史 v1 计划：`docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md`

## Next Action

完成计划自审和仓库验证后，向用户提供执行选择；未获新授权前不修改实验实现。
