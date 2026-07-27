# Progress

## Current Status

- Active task id: `20260726-harness-phase1a-hardening-implementation`
- Lifecycle state: `in_progress`
- Base: `957058bc0d0b0d5367a9571af21e84924445c7a5`
- Phase 1A v2 implementation: `task-9b2-real-mutation-observation`
- Phase 1B: `blocked`
- Model calls: `0`
- Next Action: 继续 Task 10R0 的生产路径闭合；Task 9B2 已完成 50 rows/82 vectors，全部具有唯一正式 handler 和真实 SUT/Verifier B 拒绝来源并通过独立终审。

## Workflow Trace

| step | status | evidence |
|---|---|---|
| review_intake | pass | 最新外部审核与上一轮独立复审已逐项交叉验证 |
| local_reproduction | pass | 旧 CLI/`phase1b_eligible` 和根状态漂移已本地确认 |
| prior_task_archive | pass | `.agents/tasks/20260726-harness-phase1a-hardening/` |
| implementation_plan | pass | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` |
| root_state_rollover | pass | 新 plan-only task id、风险、范围和验收矩阵 |
| plan_self_review | pass | 14 组规格覆盖、placeholder、destructive command 和接口依赖检查 |
| repository_validation | pass | `.agent-state/runs/20260726-phase1a-hardening-plan-selfcheck/manifest.json` |
| execution_selection | pass | 用户选择方案 1：subagent-driven development |
| implementation | in_progress | Tasks 0–8、Task 9A、Task 10P、Task 9B1、Task 10M complete；当前按 `9B2→10 remainder→11` 推进 |
| local_commit | authorized | 仅计划内本地检查点 commit |
| push | prohibited | 需要用户后续单独授权 |

## Changed Files Manifest

| path | change | reason |
|---|---|---|
| `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | update | 原 12 Tasks 加 Task 4A，共 13 个 TDD 任务单元；补 Tasks 8–10 Campaign/Mutation/v2 Crosswalk 修订 |
| `docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md` | clarify | 明确 post-Suite I2 传递绑定，并补 pre-Suite logical slots、Generation Gate、Authority 与 replacement 合同 |
| `.agents/tasks/20260726-harness-phase1a-hardening/` | add archive | 保存上一设计任务的参考历史 |
| `task_plan.md` | replace active state | 新 plan-only Requirement/Scenario/Verification |
| `findings.md` | replace active findings | 合并审核判断、实施决策和剩余风险 |
| `progress.md` | replace active progress | 记录计划产出与未授权边界 |
| `experiments/generic-harness-benchmark/` | authorized implementation | Tasks 0–8、Task 9A、Task 10P 完成；9B/10/11 仍在逐任务 TDD 与独立审查门后顺序执行 |

## Validation

| check | result | evidence |
|---|---|---|
| Plan scope | pass | 12 Tasks；无实现写入 |
| Spec coverage | pass | 14 组 Hardening/审核关键合同全部命中 |
| Placeholder scan | pass | 无 TBD/TODO/FIXME/模糊占位符 |
| Interface consistency | pass | Sandbox Context、RPC 前置和 Task consumes/produces 已校正 |
| Strict active-task migration | pass | task id 一致；risk=high；impact=file-linked；strict=true |
| Knowledge Promotion validator | pass | self-check 中 strict row=`none` |
| Source workflow self-check | pass | 127 tests、正反 eval、临时 full overlay 和 archive hygiene；仅既有 legacy warning |
| Markdown/diff checks | pass | self-check 内 `git diff --check` exit 0 |
| Task 0 TDD | pass | RED 4 failures + 5 errors；修复轮 RED 11 failures；GREEN 103/103 |
| Task 9B1 TDD | pass | 11 rows/17 vectors；focused 15/15、Verifier digest 1/1、完整 v2 399/399 |
| Task 9B1 independent review | pass | 三处构念替换移入 10M；最终真实 SUT/native rejection、expected-blind、private-issued、COW 与 blocked checkpoint 均 APPROVE |
| Task 10M-A partial TDD | pass | 2/10 real recipes、8 exact blocked prerequisites；focused 6/6、完整 v2 406/406、diff check pass |
| Task 10M-A dual review | pass-partial | 构念与范围两路均 APPROVE 诚实 partial；明确禁止据此声称 39/65 或 Task 10M 完成 |
| Task 10M-B TDD | pass-partial | 7/10 real roles；28 focused、Verifier B 72/72、相邻 Sandbox/Snapshot 回归通过 |
| Task 10M-B independent review | pass-partial | 两个 Important（失败 baseline、占位 A/B digest）修复后 APPROVE；Oracle/Instrument/Catalog 继续 blocked |
| Task 10M-C TDD | pass | Catalog 绑定 Verifier B 冻结权威；Oracle 真实 Sandbox execution + B comparator；Instrument Host-issued source + 真实 Broker exchange；10/10 baseline role |
| Task 9B2 Batch A1–A2 | pass-partial | 10 rows/10 vectors；7 assurance + 2 Snapshot + 1 Runtime；累计 21 rows/27 vectors，独立审查均 APPROVE |
| Task 9B2 A3/B/Lifecycle/Trial evidence | pass | A3/A3b/Batch B、Lifecycle/Response、Trial Evidence、Runtime/Mount、Snapshot/Crosswalk、Visibility、Outcome/Trajectory 与 Supervisor prechannel 全部接入；最终精确 50 rows/82 vectors，59 项终审测试通过，无 unsupported、重复 handler 或 expected-code 旁路 |
| Task 10R0 executable campaign contracts | pass | 50 mutation Runs 精确签发 82 个 Catalog vector receipts；VectorApplication seal、one-use rejection、B re-observe、direct publish cap、sole provenance_rows、真实 Gate/Oracle 与 production Suite builder 均通过独立终审；代表性 72/72、87/87、真实 Generation+Local Gate 2/2 RC=0 |
| Task 10R0 full Verifier regression | inconclusive | `tests.test_verifier_b_v2` 在受监督 900 秒上限内未完成，已安全清理且无残留；不能报 PASS/FAIL。Task 11 必须采用分片/更长监督窗口获得完整结论，并记录这一高流程税。 |
| Task 0 independent review | pass | 2 Important 在 round 1 全部 addressed；无新 finding |
| Task 1 preflight | pass | 补齐四个 v1 Schema 路径消费者及 type-union 验证器直接依赖 |
| Task 1 round 3 feasibility | blocked | Linux/WSL 无 unprivileged atomic directory create+fd；两个确定性替换负例仍 RED |
| Formal Namespace decision | pass | 用户批准 regular-file namespace；设计已写入 Hardening §3.2.1–3.2.3 |
| Formal Namespace fresh review | blocked | 5 个规格/计划阻断项：threat boundary、publisher/crash、Closure、Run Lease、Tasks 1/8 |
| Formal Namespace 1A decision | pass | 用户确认 Host TCB + direct-final publisher + RunLease + exact Closure |
| Formal Namespace 1A spec rereview | pass | 8 个规格 finding 全部 addressed；无新 Critical/Important |
| Tasks 1/8 writing-plans | pass | direct-final Formal Namespace 与 held-root Closure-only Attestation 已改写 |
| Formal Namespace plan review round 1 | blocked | Task 10 顺序、Verifier Authority/lock、并发入口、Crosswalk role 及 5 个精度问题 |
| Formal Namespace plan remediation | pass | Tasks 1/7/8/10/11 已按可达 public API、same-handle verification 和 exact contracts 修订 |
| Formal Namespace plan review round 2 | blocked | I2 post-Suite/Authority 循环、同进程 mutex、limits/I2 exact binding、Gate selector 时序 |
| Formal Namespace plan remediation round 2 | pass | I2 独立输入、共享 mutex、exact inner limits/Base-Head 与 ordered selector RED 已补齐 |
| Formal Namespace plan remediation round 2 closure | pass | 六字段 Attestation 改为传递绑定 `VerifiedGenerationResult`，从而覆盖 post-Suite I2 Record、Authority、Closure 与 Gate/Claim 结果 |
| Formal Namespace plan review round 3 | pass | `1becac3` 无上下文审查 APPROVE；无 Critical/Important 阻断项，可恢复 Task 1 TDD |
| Task 1 implementation | needs-fixes | `44d4c68`；主线程复验 focused 40/40、migration 14/14、full GHB 143/143，但独立 review 发现 7 Important、1 Minor |
| Task 1 review decision | pass | 用户选择方案 1；允许公共 facade + `_formal_records/_formal_io/_formal_closure` 三个私有内部模块 |
| Task 1 fix round 1 | needs-fixes | `b2045ed`；主线程复验 focused 49/49、migration 14/14、full GHB 152/152；scoped re-review 判定 5/7 addressed，2 个生命周期 finding 仍开放 |
| Task 1 fix round 2 | pass | `abbbf88`；真实 RED 覆盖 fork-held-mutex recovery 与 5 类 Suite drift；主线程复验 focused 51/51、migration 14/14、full GHB 154/154 |
| Task 1 scoped re-review | pass | 7/7 Important 经两轮修复全部 addressed；无新 Critical/Important；1 个原始 Minor 延后到最终整分支审查 |
| Task 2 implementation | needs-fixes | `73c0c29`；主线程复验 focused 23/23、full GHB 177/177、冻结 digest 与真实 Python bwrap probe均通过 |
| Task 2 independent review | blocked | 4 个 Important：stdlib 外部 symlink 可落入可写 namespace、root/symlink metadata 漂移不可见、`ldd` stderr 未 fail-closed、bwrap capability 未做真实启动；另有 FD 类型、malformed mount、freeze 生命周期 3 个 Minor |
| Task 2 fix round 1 | pass | `8465845`；RED 32 tests/10 failures；GREEN focused 33/33、full GHB 187/187；冻结 digest `sha256:f7dc3947ee5b794a8dc6652ac02afa2fe1c5cc1b9e45e63ca0f4bfac7492299f` |
| Task 2 scoped re-review | pass | I1–I4、M1–M3 全部 addressed；真实动态 setup 与相对路径规范化补充复现通过；无新增 Critical/Important |
| Task 3 implementation | needs-fixes | `4b778f6`；主线程复验 focused 14/14、full GHB 201/201、无残留 scope/process；独立 reviewer 的 warnings-as-errors 首轮实跑复现 focused 1 failure |
| Task 3 independent review | blocked | 6 个 Important：output cap 竞态、后台子进程负例丢失、`SNAPSHOT_DONE` 失败被吞、CLOSED→ACTIVE 重入泄漏、MemoryMax-only/信号退出归因不足、NaN wall policy |
| Task 3 fix round 1 | needs-fixes | `021ead2`；主线程复验 focused 22/22、full GHB 209/209；scoped re-review 判定 5/6 addressed，`setsid()` descendant/cgroup historical residual 仍开放 |
| Task 3 fix round 2 | pass | `3ebeb5f`；新 RED 捕获 detached operation 缺失和 unreadable `cgroup.procs` 空成功；GREEN focused 24/24、full GHB 211/211 |
| Task 3 scoped re-review | pass | 原 reviewer 独立复现 setsid/cgroup 两条路径；Finding 2 addressed，无新 Critical/Important，无 scope/cgroup/supervisor/bwrap 残留 |
| Task 4 implementation | needs-fixes | `0948a8c`；RED 14/14 missing modules；GREEN focused 14/14、full GHB 225/225 |
| Task 4 independent review | blocked | 1 Critical、6 Important、1 Minor；真实复现 Broker 脱线、O_PATH 失败、孤立 allowed、动态字节越界、发布后 raw failure、空目录宽度绕过 |
| Task 4 fix round 1 | needs-fixes | `ae6d617`；原 8 项主体关闭；focused 19/19、主线程 clean full 230/230；scoped re-review 新发现 2 个生命周期缺口 |
| Task 4 fix round 2 | pass | `7c8682c`；2 条 RED→focused 21/21；clean full 232/232；scoped 终审 2/2 addressed、无新 correctness finding |
| Task 4 integration audit | blocked | Snapshot→Task 3 O_PATH 实际探针通过；Broker 仅有独立 socketpair，Task 3 单 FD 的现有请求方向无法接入 |
| Task 4A design review | pass | 协议、安全证据、范围税三路 reviewer 均 conditional approve；Host 预选互斥模式、正面零调用 Fact、统一 deadline/provenance 和 Arm 等价进入规格/计划 |
| Task 4A specification and plan rereview | pass | protocol、assurance、scope/cost 三路 scoped re-review 全部 PASS；无第二 FD、无通用 Broker 平台、无第二 Evidence Envelope |
| Task 4A implementation | needs-fixes | `68a758c`；实现代理 focused 36/36 + 24/24、full 247/247；独立 reviewer 发现 2 个 Important：Broker `1/0` 与 completed envelope 上限 |
| Task 4A fix round 1 | pass | `036ded7`；RED 精确复现 4 个失败；GREEN focused 37/37 + 25/25、implementer full 249/249、主线程 full 249/249 |
| Task 4A scoped re-review | pass | 原 reviewer 判定两项 ADDRESSED，无新 Critical/Important，最终 APPROVED |
| Task 5 implementation | needs-fixes | `c00659a`；focused 27/27、full 280/280；独立 reviewer 发现 1 Critical + 3 Important，包含 OOB infra 洗白与 Crosswalk 语义篡改 |
| Task 5 fix round 1 | pass | `ee9c4e7`；真实 socket/parser/row mutation/Fact 组合 RED 后，focused 31/31、Sandbox 43/43、implementer full 286/286、主线程 full 286/286 |
| Task 5 scoped re-review | pass | 原 reviewer 判定四项 ADDRESSED，无新 Critical/Important，最终 APPROVED |
| Task 6 implementation | needs-fixes | `bf2afe3`；focused 32/32、Sandbox 49/49、full 325/325；独立 reviewer 发现真实输入/控制同源与 sealing/path/provenance/identity 等 7 项问题 |
| Task 6 fix round 1 | needs-fixes | `de44f14`；真实输入、32 个 Critical episode 和 FD/path/provenance 主体闭合，但 scoped re-review 发现 K-C02 假 Snapshot、workspace seed 只读和四个 I0 失配 |
| Task 6 fix round 2 | pass | `0b0c307`；同 workspace seed/snapshot、K-C03 config、I0 good/bad、runtime FD identity RED→GREEN；focused 101/101、implementer full 344/344、主线程 full 344/344 |
| Task 6 scoped re-review | pass | 原 reviewer 确认全部 finding addressed；无 Critical/Important，未越界 Task 7 |
| Task 7 implementation | needs-fixes | `ac75b3b`；focused 13/13、full 357/357；v2 Trial Schema/runtime leaf 分叉经多视角审核确认为直接依赖 |
| Task 7 schema fix | needs-fixes | `f89c082`；4 个精确 enum RED→focused 14/14、full 358/358；独立 review 发现 2 Critical + 4 Important Evidence/Claim/Registry 缺口 |
| Task 7 fix round 2 | needs-fixes | `0162160`；25+1 RED 关闭原六项，focused 22/22、full 366/366；scoped review 发现 execution copy 与 close 时序来源缺口 |
| Task 7 fix round 3 | pass | `a1f67d0`；exact issuance seal、Pending/CloseFact/closed-clean RED→GREEN；focused 88/88、implementer full 370/370、主线程 full 370/370 |
| Task 7 scoped re-review | pass | 原 reviewer 重放 execution copy、cross-session、mutation 与全部 close failure；无 Critical/Important，最终 APPROVED |
| Task 8 implementation | needs-fixes | `b51a0d1`；focused 23/23、独立快照 full 393/393；review 发现部分 Run/空 trajectory 自证及 Closure/Predicate/I2/Claim identity 漂移 |
| Task 8 fix round 1 | needs-fixes | `cfdc9dd`；focused 33/33、full 403/403；review 仍复现单 Run/任意 Gate、未杀死 Mutation、revoked v2、placeholder Runtime 可 Attest，并发现 applicability 与 excluded/replacement 合同缺口 |
| Task 8 blocker multi-agent review | pass | Assurance 与 scope/cost 两路一致：Task 4A 不变；不新增 leaf/Authority/Schema/DSL；用 Policy logical slots、B-owned Generation Gates、Authority exact semantics 和 replacement Run 代数窄修 |
| Task 8 campaign amendment | pass | Hardening §3.2.4/§5.7/§7.4/§9.1.1 与计划 Tasks 8–10 已同步；下一步按 reviewer RED 矩阵实现 |
| Task 8 replacement provenance amendment | pass | 不改 9 字段 Decision、Schema、leaf 或单 FD；Host negative `process_exit_fact` 作为同 Run 原始 provenance，B 独立重算 v2 row/event/Decision；Task 10 实现 exact Session-issued Producer |
| Task 9/10 dependency review | pass | 两路只读预审 + Task 8 实现接口复核一致：50 rows 下冻结 82 vectors；Task 10P 先落真实 Crosswalk/Case-Arm/capacity 合同，再实施 Task 9 |
| Task 8 fix round 2 | needs-fixes | `28d03a9`；focused 25/25 + 61/61、full 432/432；独立复核仍实际复现 90-Run Attestation、额外 Host root bind，并识别 A status 自报与 source opaque digest |
| Task 8 semantic-closure review | pass | assurance、scope/cost、合同综合三路完成；采用既有 Policy 内嵌四类 canonical source、B-owned 122-slot/descriptor、exact Runtime argv 与完整 A/B canonical result，不新增 Schema/Authority role/FD/DSL |
| Task 9A/10P dependency and capacity review | pass | readiness 与 assurance 两路确认 Catalog 循环及 1024-entry 冲突；冻结 `9A→10P→9B` 与 generation-global replacement=1，不新增顶层 Task/Schema/Authority |
| Task 8 semantic fix round 3 | needs-fixes | `a431fa1`；implementer focused 109/109、full 441/441，主线程 targeted 9/9、full 441/441；两路 scoped review 仍复现 self-consistent Runtime mount 扩权与 Source 内层漂移，进入 P-D22 fix round |
| Task 8 semantic fix round 4 | needs-fixes | `0a82ebc`；focused 112/112、冻结源 full 444/444；Source/Candidate/Graph/122-order 已闭合，但 readiness 复现重签 Suite 后伪 library Runtime 扩权 |
| Task 8 final Runtime binding fix | pass | `89114d9`；RED 4 methods/15 failures，targeted 6/6、Verifier 71/71、full 447/447；两路 scoped review APPROVE，Task 8 complete |
| Task 9A Catalog implementation | needs-fixes | `aa7a36b`；RED 7、focused 7/7、full 454/454；50 rows/82 vectors 与 data-only 范围正确，复审发现 `schema_version=2.0` 等值绕过 |
| Task 9A exact-int fix | pass | `22c6e83`；三条 parser RED 3 failures、targeted 3/3、focused 108/108、full 455/455；两路 scoped review APPROVE，Task 10P ready |
| Task 10P implementation and review | pass | Crosswalk/Preflight/Authority exact-int RED 5 failures；focused 67/67、full 483/483；三路复核确认 985-entry legal-max、122 replacement 枚举和 Task 10 caps handoff，无 blocker/major |

## Requirement Reconciliation

| check_id | planned | actual | disposition |
|---|---|---|---|
| P1–P3 | v1 Task 0、Runtime Closure、Fresh Executor | Tasks 0、2、3 complete，Fresh Executor 及 residual history 经独立复审通过 | satisfied-through-task-3 |
| P4–P6 | Authority/Gate/A-B、Generation、Host Evidence | Tasks 1–8 完成；Runtime/Source exact semantics、122-slot、A/B complete result 与 replacement=1 已由 `89114d9` 和两路复审关闭 | pass-through-task-8 |
| P7 | 保持低税、后置平台和 Phase 1B | 边界持续生效 | enforced |
| P8 | TDD、文件、接口、命令、预期、commit | 方案 1 已启动 | implementation-in-progress |

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message: 选择方案1 |
| Allowed write scope | implementation plan Task 0–11、Task 4A、根三文件、零模型 Phase 1A v2 Artifact |
| Prohibited actions | Phase 1B / benchmark model trial / starter-pack / business project / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | Task 8 原 Reviewer 已两轮阻塞并给出可复现 finding；两路 blocker reviewer 已完成协议收敛，修复后仍由原 Reviewer scoped re-review |
| Authorization scope | task |
| Authorization source | user message: 选择方案1 |
| Start required | no |
| Runtime policy status | not-needed |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Runtime-enforced budget | not-needed |
| Input package | not-needed |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Review focus | per-task-spec-and-quality |
| Secret handling | metadata-only |
| Verdict | not-needed |
| Disposition | not-needed |
| Fallback | not-needed |

## Final Evidence Ledger

| acceptance_id | scenario_id | case_class | final_status | artifact | supplemental_evidence | notes |
|---|---|---|---|---|---|---|
| P-A1 | P-S1 | negative | PASS | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | `findings.md` | v1 revocation 固定为 Task 0 |
| P-A2 | P-S2 | boundary | PASS | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | `findings.md` | Closure/Fresh Executor 已写 |
| P-A3 | P-S3 | negative | PASS | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | `findings.md` | 第三轮独立计划审查 `1becac3` 已批准；Tasks 1–3 继续按独立审查门执行 |
| P-A4 | P-S4 | negative | PASS | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | `findings.md` | Snapshot/Broker/RPC/resource 已写 |
| P-A5 | P-S5 | positive | PASS | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | `task_plan.md` | Oracle/Mutation/v2 blocked report 已写 |
| P-A6 | P-S6 | boundary | PASS | `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` | `progress.md` | 14 组覆盖与占位符/接口检查通过 |
| P-A7 | P-S1,P-S6 | positive | PASS | `.agent-state/runs/20260726-phase1a-hardening-plan-selfcheck/manifest.json` | `progress.md` | self-check exit 0；127 tests；Workflow source self-check passed |

## Diff-to-Plan

| item | disposition | reason |
|---|---|---|
| Runtime implementation | authorized | 仅限计划 Task 0–11 与新增 Task 4A |
| Base+Delta v1 Fixture migration | deferred | 与安全修复分开 |
| I2 external review | deferred | v2 Authority 尚未实现 |
| Phase 1B/model trial | prohibited | M0 未建立且无用户授权 |

## Handoff

- Plan completion is not M0 evidence.
- 当前执行授权固定指向本计划 Task 0–11 及新增 Task 4A，并保持 Phase 1B/模型 Trial 禁止。
- Push 和外部第三方复核仍需后续单独授权。
