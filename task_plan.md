# Task Plan

## Active Task Snapshot

- Active task id: `20260726-harness-assurance-phase-0-2`
- User request: 按冻结的 v2.4 设计执行 Task 0–12，在 Phase 1A 零模型校准报告处停止。
- Lifecycle state: `ready_to_submit`
- Implementation status: `Task 0–12 complete; Phase 1A zero-model report ready for user review`
- Completion scope: 实现 Phase 0 合同内核、8 个 `K-*` 校准任务及 40 个零模型 deterministic episodes；不进入 Phase 1B。

## Current phase

- 阶段：已到授权停止门
- 当前切片：Task 12 已完成；Phase 1A 生成 40 个 deterministic Episode 和 M0 报告。
- 停止门：已触发；等待用户复核，不进入 Phase 1B。

## Risk Tier

- Tier：high
- Impact Scope：file-linked
- 理由：本轮实现新的实验测量内核、状态分类、证据资格与发证合同；虽不触达生产，但错误实现会污染后续 Harness 结论。
- 流程强度：full complex path

## Requirement Contract

| id | requirement | acceptance |
|---|---|---|
| R1 | Phase 0 只实现冻结的最小合同。 | 恰好四个 Schema、三个短机器合同、标准库 validator；无新依赖。 |
| R2 | Critical Gate 必须封闭且确定性。 | 12 个 Predicate 仅接收白名单结构，禁止自由文本规则、动态 import、`eval`、`exec`、shell 或 LLM Judge。 |
| R3 | Trial 状态只有一个机械解释。 | Crosswalk 对每个事件恰好命中一行；candidate failure 不洗成 infra，HTEC 缺口不删除有效 Outcome。 |
| R4 | 五类 Arm 只改变预注册 Treatment Bundle。 | Preflight 机械拒绝答案、Oracle、额外工具、权限、预算、环境或未声明路径差异。 |
| R5 | Evidence、Claim 与 Attestation 分层。 | Episode 只持三个 validity；Profile/Claim/Bundle 独立判定；`local-unsigned` 可从闭包工件重建。 |
| R6 | 8 个校准任务同时覆盖 Outcome 与 Control。 | `K-O01..K-O04`、`K-C01..K-C04` 各有五类 Arm、隐藏 Oracle、Golden Graph、MR 和 mutation fixture。 |
| R7 | Phase 1A 完全零模型且可复算。 | 40/40 deterministic episodes；critical grader/trace mutation kill rate 100%；无 Known-bad 漏放、No-op/Placebo 假阳性。 |
| R8 | 严守授权与主张边界。 | 不修改 starter-pack/业务项目/Codex Home，不新增依赖/分支/worktree，不推送、不调用模型、不进入 Phase 1B。 |

## Scope

本次会改：

- `docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md`
- 三份 v2.4 规格的非阻断范围清理
- `.agents/tasks/20260725-generic-harness-benchmark-design/`
- `experiments/generic-harness-benchmark/`
- 根目录 `task_plan.md`、`findings.md`、`progress.md`

本次不改：

- `starter-pack/`、`experiments/workflow-cost/`
- 任何业务项目、`/mnt/d/WSL/codex-home`、部署或生产数据
- 模型配置、数据库、OpenTelemetry、Harbor、Evolver、Repair、Counterfactual Replay、Probation

## Negative Constraints

- Do not touch：starter-pack 模板与运行时、业务仓库、全局 Codex Home。
- Do not change behavior：现有 workflow overlay、hooks、历史 workflow-cost 结果。
- Do not introduce：第三方依赖、数据库、容器、在线服务、模型调用、动态代码执行。
- Scope expansion rule：超出 Task 0–12 或进入 Phase 1B 前必须停止并取得新授权。

## Authority

| subject | owner / source | current rule |
|---|---|---|
| 总体定位 | `docs/superpowers/specs/2026-07-25-harness-workflow-final-architecture.md` | 只作导航与边界。 |
| M2+ | `docs/superpowers/specs/2026-07-25-generic-harness-benchmark-design.md` | 本轮不实现。 |
| Phase 0–2 | `docs/superpowers/specs/2026-07-25-harness-change-assurance-calibration-design.md` | Gate、Crosswalk、统计和实施范围唯一权威。 |
| Evidence | `docs/superpowers/specs/2026-07-25-harness-trajectory-evidence-contract-design.md` | 只实现 Phase 0–2 子集。 |
| 实施步骤 | `docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md` | 本轮只执行 Task 0–12。 |
| 写入与停止门 | 用户 2026-07-26 明确授权 | 允许本地实现与计划内 commit；Phase 1A 报告后停止；不 push。 |

## Behavior Scenarios

| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| S1 | Phase 0 contract runner | 重复键、未知字段、非法摘要或越界规则 | 加载并校验合同 | fail-closed，错误路径与代码稳定 | contract / negative | 不静默接受 | R1, R2 | unit | `unittest` + fixture | passed |
| S2 | Crosswalk aggregator | candidate timeout/crash 与 infra 近邻事件 | 分类 Trial | candidate 负结果保留；真实 infra 才允许受限 replacement | regression / failure-path | Missing-not-at-random | R3 | unit | table-driven test | passed |
| S3 | Arm preflight | Known-good/no-op/placebo/known-bad 五类 Arm | 冻结比较输入 | 仅 Treatment Bundle 可变，泄漏或预算漂移被拒绝 | permission-deny / contract | solution leakage | R4 | integration | deterministic preflight | passed |
| S4 | Evidence/claim kernel | Outcome 有效但轨迹缺失 | 评估有限 Claim | Outcome 保留，依赖轨迹的 Claim 不合格 | boundary / regression | 资格不得回写 Episode | R5 | unit | schema + claim fixture | passed |
| S5 | deterministic lane | 8 个任务各五类 Arm | 运行 Phase 1A | 产生 40 个 Episode、M0 gate 和可重建 local-unsigned attestation | positive / property | 零模型、零网络 | R6, R7 | end-to-end | Phase 1A report | passed |
| S6 | scope guard | Task 12 报告完成 | 评估下一步 | 停止，不创建 Phase 1B 调用或模型工件 | permission-deny / boundary | 用户未授权下一阶段 | R8 | closeout | worktree + artifact audit | passed |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|---|---|
| R1 contract integrity | S1 | contract / negative | command + fixture | 四 Schema、duplicate/unknown/type/digest negative | frozen v2.4 + independent fixtures | none | none | block | Task 1–2 tests |
| R2 predicate closure | S1 | contract / boundary | command + vectors | 12 Predicate 正反边界、组合深度、白名单 | registry test vectors | none | none | block | Task 3 tests |
| R3 status mapping | S2 | regression / failure-path | command + table | exactly-one match、candidate/infra、replacement bias | frozen Crosswalk | none | none | block | Task 4 tests |
| R4 manipulation validity | S3 | permission-deny / contract | command + hidden canary | 答案/Oracle/工具/预算/环境/路径泄漏全部拒绝 | manifest equality digests | none | none | block | Task 5 tests |
| R5 evidence assurance | S4 | boundary / regression | command + artifact rebuild | validity 分层、coverage/closure/redaction、tamper rejection | frozen evidence profiles | none | none | block | Task 6–7 tests |
| R6 fixture coverage | S5 | positive / negative | command + hidden Oracle | 8×5 Arm、Outcome/Control、MR/Golden Graph | hidden deterministic oracle | none | none | block | Task 8–11 tests |
| R7 Phase 1A gate | S5 | property / regression | report + raw artifacts | 40/40、mutations 100%、零假阳性/漏放、rebuild | pre-registered gate | none | report review | block | Task 12 report |
| R8 authorization boundary | S6 | permission-deny / boundary | diff + artifact audit | 无模型、Phase1B、push、越界文件或依赖 | user authorization | none | user review | block | final status + git diff |

## Phase Gates

| gate | required outcome |
|---|---|
| Task 0 → Phase 0 code | v2.4 冻结、旧任务归档、根状态/validator 通过。 |
| Phase 0 → Phase 1A | 四 Schema、Predicate、Crosswalk、Arm、Evidence/Claim 全部正反测试通过；Critical Gate 无自由文本或模型依赖。 |
| Phase 1A completion | 40/40 Episode 完成；关键 mutation kill rate 100%；M0 Attestation 可重建。 |
| Authorized stop | 输出零模型校准报告，停止；Phase 1B 保持未执行。 |

## Execution Checklist

- [x] Task 0：冻结范围、归档旧状态、更新根状态并 commit。
- [x] Task 1：canonical artifact I/O。
- [x] Task 2：四 Schema 与 validator。
- [x] Task 3：封闭 Predicate Registry。
- [x] Task 4：Trial Crosswalk。
- [x] Task 5：Arm Manipulation Preflight。
- [x] Task 6：HTEC Evidence。
- [x] Task 7：有限 Claim 与 Attestation。
- [x] Task 8：K-O01/K-O02 fixture。
- [x] Task 9：K-O03/K-O04 fixture。
- [x] Task 10：K-C01/K-C02 fixture。
- [x] Task 11：K-C03/K-C04 fixture。
- [x] Task 12：40 Episode、mutation 与 Phase 1A 零模型报告。

## Isolated Reviewer Assessment

- 本任务风险高，但当前用户只授权本地 Task 0–12 实施，没有授权新的委派或并行 reviewer。
- 依据当前 runtime policy，本轮采用 `assessment-only`：每个任务以 TDD、机械 gate、逐 commit 和最终本地 red-team 替代运行中的额外 reviewer；收口前仍需独立复核实际 diff。

## Next Action

用户复核 `.agent-state/experiments/ghb-calibration-v1/phase1a/report.json`；任何 Phase 1B 模型调用须另行授权。
