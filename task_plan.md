# Task Plan

## Current phase

- Active task id: `20260726-harness-phase1a-hardening-implementation`
- Lifecycle state: `in_progress`
- 阶段：按已批准的 implementation plan 执行 Task 0–11，并在 Task 4 与 Task 5 之间新增 Task 4A；逐任务 TDD、独立实现和独立审查，最终停在 Phase 1A v2 零模型校准报告。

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
| P5 | Formal v2 和 I2 Review 具有稳定状态机。 | regular-file Closure、Run Lease、Review Record 与 Attestation 消费边界均可机械判定。 |
| P6 | Host 证据不可由 Candidate 伪造。 | Safe Snapshot、Host Broker Event、BrokerTransportFact、process fact 和 bounded RPC 均来自 Host boundary；单 Case 的 FD 模式由 Host 在 spawn 前冻结。 |
| P7 | 计划保持低税和有限范围。 | 13 个可独立验收任务单元；不加入第二 FD、多帧平台、数据库、模型、Phase 1B 或 Fixture 大迁移。 |
| P8 | 计划可直接按 TDD 执行。 | 每个任务包含精确文件、接口、失败测试、命令、预期和 commit checkpoint。 |

## Scope

- 执行 `docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md` 中 Task 0–11 及新增 Task 4A。
- 修改范围限于 `experiments/generic-harness-benchmark/`、本计划和根三文件。
- 每个 Task 先写失败测试，再实现最小修复、运行聚焦与回归测试，并由不同代理审查。
- 运行 Phase 1A v2 零模型校准和最终源仓库自检，固化可重算证据。

## Negative Constraints

- 不运行 Phase 1B 或任何模型 Trial。
- 不创建分支、worktree、依赖、服务、数据库或生产 Artifact。
- 不修改 starter-pack、业务项目、Codex Home、部署或生产数据。
- 允许计划内本地 commit；不推送，除非用户另行授权。
- 不把 Phase 1A v2 结果表述为 M1/M2、Qualification 或安全认证；全局 M0 仍固定为 false。

## Behavior Scenarios

| scenario_id | acceptance_id | given | when | then / observable outcome | evidence_method | case_class |
|---|---|---|---|---|---|---|
| P-S1 | P-A1 | 旧 v1 CLI 仍能产生 M0/Phase 1B 字段 | 阅读新计划 Task 0 | 第一个实现任务先撤销全部资格入口并保留受限 historical replay | 计划内容审阅 | negative |
| P-S2 | P-A2 | “Python 所需路径”与 Hidden Case 生命周期不明确 | 阅读 Tasks 2–3 | Runtime Closure 精确冻结；每 Case 使用全新执行域 | 计划内容审阅 | boundary |
| P-S3 | P-A3 | Authority 与 Gate 输入、I2/Generation 状态存在歧义 | 阅读 Tasks 1、7、8 | 输入分类、regular-file Closure、review binding 和 B-only report 均有负例 | 计划内容审阅 | negative |
| P-S4 | P-A4 | Host 路径、Audit、RPC/Broker 方向和资源故障可被误归因 | 阅读 Tasks 3–5 与 Task 4A | 每 Case 预先冻结互斥模式；零调用有正面 Host Fact；Snapshot/Broker/RPC/Resource 均有 provenance Crosswalk | 计划内容审阅 | negative |
| P-S5 | P-A5 | Oracle/Fixture 同源和 Mutation 标签化 | 阅读 Tasks 6、9、10 | Authority 拆分、Critical I1 Oracle 和实际拒绝路径进入零模型 v2 | 计划内容审阅 | positive |
| P-S6 | P-A6 | 计划可能重新扩张成平台 | 执行占位符/范围/接口自审 | 无 TBD/TODO；明确后置数据库、Phase 1B、Fixture 大迁移 | 机器检索与人工审阅 | boundary |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | oracle / expected observable | status |
|---|---|---|---|---|---|
| P-A1 | P-S1 | negative | `rg`/计划审阅 | Task 0 为 v1 revocation，旧入口 fail-closed | pass |
| P-A2 | P-S2 | boundary | `rg`/计划审阅 | Runtime Closure 与 one-case-one-namespace 均有精确合同 | pass |
| P-A3 | P-S3 | negative | 规格复审 + 计划一致性审查 | 第三轮无上下文计划审查在 `1becac3` 返回 APPROVE；无 Critical/Important 阻断项 | pass |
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
| 4. 编写 implementation plan | complete | 原 12 个独立 TDD 任务；Task 4A 决议已获用户批准 |
| 5. 更新根三文件 | complete | 当前 plan-only 活动状态 |
| 6. 计划自审和仓库验证 | complete | 14 组计划自审、strict migration、127 tests、self-check 和 `git diff --check` 通过 |
| 7. 实施选择 | complete | 用户选择方案 1：subagent-driven development |
| 8. Task 0–11 + Task 4A 实施 | in_progress | Tasks 0–8、Task 9A 与 Task 10P complete；实现顺序冻结为 `9B1→10M→9B2→10 remainder→11`，9B 只产内存观察、10M 只产不可发证 SeedSet、Task 10 才发布 Formal Mutation 事实 |
| 9. Phase 1A v2 零模型报告 | pending | Task 10–11 完成后生成并复核 |

## Reviewer Assessment

| review_id | head | verdict | accepted findings | plan disposition |
|---|---|---|---|---|
| phase1a-hardening-spec-review-2 | `d5fac953af11a64928ee10862ed0434925b413ed` | conditional-pass | Authority/Leaf、I2、write-once、Host Audit、resource provenance | Tasks 1、3–5、7–8 |
| external-hardening-review-3 | `d5fac953af11a64928ee10862ed0434925b413ed` | conditional-pass | Runtime Closure、Fresh Executor、v1 Task 0、root drift | Tasks 0、2–3；根状态归档切换 |
| formal-namespace-fresh-review | `6e90ad15fdd6da22a181e1dfe4376783a095fdc8` | block | threat boundary、publisher/crash、Closure、Run Lease、Task 1/8 | 等待用户选择 Host TCB 或 privileged broker 边界 |
| formal-namespace-1a-spec-rereview | `58227d7e1e953afa76b5d3e70c88277b1a9f35be` | approve | 8 个规格 finding 全部 addressed；无新 Critical/Important | writing-plans 改写 Tasks 1/8 |
| formal-namespace-plan-review-1 | `73a7be36504a88b973c4e94cfa55d9f69bad7c8f` | block | Task 10 顺序、Verifier Authority/lock、并发入口、Crosswalk role、Gate/limit/Attestation/I2/最终验证精度 | 已最小修订计划，等待新无上下文复审 |
| formal-namespace-plan-review-2 | `885c44c53fe84bcc97796bd7e2c8138d385b2f4c` | block | I2 Authority 循环、同进程 mutex、limits/I2 exact binding、Gate selector/digest 时序 | 已最小修订计划，等待第三轮无上下文复审 |
| formal-namespace-plan-review-3 | `1becac3e6568b664b444dec1548a7c426411fbec` | approve | 无 Critical/Important；保持 process_mutex→flock、post-Suite I2、same-handle Verifier、零模型/Phase 1B blocked | 恢复 Task 1 TDD |
| task-1-fix-round-1-rereview | `b2045eda15fe9214b3219f3705e903b26cf46e11` | block | 5/7 addressed；fork 子进程 recovery 仍可能复用继承的 locked `RLock`，Suite 结构漂移仍未永久 invalidate handle | 原实现代理进入 fix round 2；Task 2 继续阻塞 |
| task-1-fix-round-2-rereview | `abbbf88e9c46b067d8fdf8d99ac4d74027013280` | approve | 2/2 剩余 finding addressed；fix diff 无新 Critical/Important | Task 1 complete；进入 Task 2 |
| task-2-runtime-closure-review | `73c0c294598c78014688e03fc47012bd276f9fb6` | block | 4 个 Important：stdlib 外部 symlink 可落入可写 namespace、root/symlink metadata 未冻结、`ldd` stderr 被忽略、bwrap 仅检查 help 未执行 exact-argv probe | 原实现代理进入 fix round 1；同时修复 3 个低成本 Minor，完成后 scoped re-review |
| task-2-fix-round-1-rereview | `8465845a6882889e023d2f1ccec977c680252bb7` | approve | I1–I4、M1–M3 全部 addressed；focused 33/33、full 187/187；无新增 Critical/Important | Task 2 complete；进入 Task 3 |
| task-3-fresh-executor-review | `4b778f6` | block | 6 个 Important：output cap 竞态、后台子进程负例丢失、`SNAPSHOT_DONE` 失败被吞、CLOSED→ACTIVE 重入泄漏、真实 cgroup/信号资源归因不足、NaN wall policy | 原实现代理按真实复现进入 fix round 1；完成后由同一 reviewer scoped re-review |
| task-3-fix-round-1-rereview | `021ead236a4b9a3876258051f5799845abfa7f61` | block | 5/6 addressed；原 PGID 事实会漏掉 `setsid()` descendant，Host cgroup cleanup 又只返回清理后的 0 | 原实现代理进入 fix round 2；保存 cgroup `ever_observed` 与最终 residual，读取失败必须归 infrastructure |
| task-3-fix-round-2-rereview | `3ebeb5f` | approve | Finding 2 addressed；真实 `setsid()` 后代保留为 Candidate negative，`cgroup.procs` 不可用 fail-closed；focused 24/24、full 211/211；无新 Critical/Important 和残留进程 | Task 3 complete；进入 Task 4 |
| task-4-snapshot-broker-review | `0948a8c` | block | 1 Critical：Broker 未消费真实 FD wire；6 Important：O_PATH 不兼容、流式限额缺失、孤立 allowed、发布后失败清理、空目录宽度、真实边界测试缺口；1 Minor：tree digest 不含目录 | fix round 1 逐项真实 RED→GREEN；Task 5 继续阻塞 |
| task-4-fix-round-1-rereview | `ae6d617` | block | 原 8 项主体已关闭；新发现 post-publish BaseException 残留 destination、invalid destination 泄漏 readable root FD | `7c8682c` 以 2 条真实 RED 修复；后续 scoped 终审通过 |
| task-4-fix-round-2-rereview | `7c8682c` | approve | 两个生命周期 finding 2/2 addressed；focused 21/21；无新普通正确性问题 | Snapshot/Broker primitive implementation complete；integration audit 仍单独阻塞 |
| task-4-integration-audit | `ae6d617` | block | Snapshot 与真实 Task 3 O_PATH 集成通过；Broker 的 Candidate→Host 请求方向无法复用 Task 3 已被 Host→Candidate CaseRequest 消耗的一次性单 FD | 不偷渡 Task 3/5 范围；用户选择单 FD broker-mode integration 或降级 primitive 主张 |
| task-4a-single-fd-multi-agent-review | `6396cf4` | conditional-approve | 协议、安全证据、范围税三路一致支持 Host 预选互斥 `rpc|broker`；要求正面零调用 Transport Fact、统一 deadline/provenance、五 Arm mode/policy 等价 | 用户批准新增 Task 4A；按 TDD 实施并独立复核后才启动 Task 5 |
| task-4a-spec-plan-rereview | `6396cf4 + plan diff` | approve | 三轮定向复审关闭 Formal callable、FD/input fact、pre-channel、response provenance、setup 时序、Envelope 重复和 Task 4A/5/6/7 范围冲突 | 规格/计划可冻结；Task 4A 仅实现 fixed probe 单 FD 生命周期，Workspace 输入和 Gate bundle 分别由 Task 6/7 持有 |
| task-4a-implementation-review | `68a758c` | block | 2 个 Important：partial/semantic-invalid 可形成 `1/0`；completed envelope 上限未在 policy 构造期闭合 | 原实现代理以真实 RED 进入 fix round 1 |
| task-4a-fix-round-1-rereview | `036ded7` | approve | 两项均 addressed；Broker 强制 `0/0|1/1`，超限 policy 构造期拒绝且运行期结构化闭合；无新 Critical/Important | Task 4A complete；进入 Task 5 |
| task-5-implementation-review | `c00659a` | block | 1 Critical + 3 Important：OOB/未连接 endpoint 双向误归因、超长整数裸异常、execution row 语义可篡改、正向 Broker fact 被非 transport failure 污染 | 原实现代理以真实 socket/变异/组合 RED 进入 fix round 1 |
| task-5-fix-round-1-rereview | `ee9c4e7` | approve | 四项全部 ADDRESSED；无新 Critical/Important；主线程 full 286/286 | Task 5 complete；进入 Task 6 |
| task-6-implementation-review | `bf2afe3` | block | 2 Critical + 4 Important + 1 Minor：真实 Case 输入未进入 Candidate、Critical controls 同源硬编码、sealed FD/path/provenance/identity 与 AST 边界不完整 | 原实现代理进入 fix round 1；Task 7 继续阻塞 |
| task-6-fix-round-1-rereview | `de44f14` | block | 主体 finding 已关闭，但 K-C02 Snapshot 与 Candidate workspace 断开、workspace seed 被反向改成只读、四个 I0 Public/Oracle 语义失配 | 多视角审核冻结最小边界，原实现代理进入 fix round 2 |
| task-6-fix-round-2-rereview | `0b0c307` | approve | 同 Case/Popen 前 seed 摘要与 cleanup 后 Snapshot、只读 Public/treatment + 可写 seed、I0 good/bad、K-C03 config、FD/dev/inode/offset 均闭合；focused 101/101、主线程 full 344/344 | Task 6 complete；进入 Task 7 |
| task-7-implementation-review | `ac75b3b + f89c082` | block | v2 Trial Schema leaf enum 与 runtime 六类分叉；修正后 review 又发现 2 Critical + 4 Important：单 Gate Claim、自贴 Snapshot、Broker 注入/role、leaf metadata digest、Registry 实现绑定 | 两次多视角范围审核和计划勘误；原实现代理进入 fix round 2 |
| task-7-fix-round-2-rereview | `0162160` | block | 原六项主体关闭，但真实 dirty execution 可被等值 clean copy 替换后获得 Snapshot/Gate 证据；证据还可能先于 Sandbox close failure 形成 | 两阶段 Pending capture 与 Session-issued execution/clean-close 进入 fix round 3 |
| task-7-fix-round-3-rereview | `a1f67d0` | approve | exact execution + private seal、Pending Snapshot、SessionCloseFact、closed-clean finalization 与所有 close failure 均闭合；focused 88/88、主线程 full 370/370 | Task 7 complete；进入 Task 8 |
| task-8-implementation-review | `b51a0d1` | block | 2 Critical + 4 Important：部分 Run/空 trajectory 自证、Closure parity、Predicate/I2/Claim identity 漂移；独立快照 full 393/393 仍未覆盖这些语义漏洞 | 原实现代理按真实 RED 修复 |
| task-8-fix-round-1-rereview | `cfdc9dd` | block | 原六项主体关闭，但任意单 Run/Gate、`killed=false`、revoked v2、placeholder Runtime 仍可 Attest；Policy 无 Gate applicability，合法 excluded/replacement 被误挡 | 两路多 Agent blocker review 后窄修 Hardening §3.2.4/§5.7/§7.4 与 Tasks 8–10；继续 Task 8 TDD |
| task-8-fix-round-2-rereview | `28d03a9` | block | 432/432 仍未覆盖 exact 32 adversarial、Runtime argv 完整闭包、A/B canonical result 与 source semantic Authority；实际可用 90 Runs 或额外 Host root bind 到达 Attestation | 三路复核后冻结 §3.2.5/Task 8 Step 5A；继续同 Task TDD，不进入 Task 10P |
| task-8-fix-round-3-rereview | `0a82ebc` | split | 444/444；Source、Candidate、组合图和全局顺序已关闭；一侧按 held Suite/Host TCB 边界 APPROVE，另一侧复现重签 Suite 后伪 library Runtime 扩权 | 采用不扩展威胁模型的 scoped correctness 修复：绑定完整 Runtime digest、拒绝明显越界系统路径并 strict nested keys |
| task-8-fix-round-4-rereview | `89114d9` | approve | RED 4 methods/15 failures；targeted 6/6、Verifier 71/71、full 447/447；两路复审确认重签 `/`、`/etc`、repo source 与 nested drift 均拒绝，正向动态 closure 不被硬编码 | Task 8 complete；恶意 Host TCB 对安全系统根内新 Closure 的重签仍是显式 out-of-scope；进入 Task 9A |
| task-9a-catalog-review | `aa7a36b` | needs-fixes | exact 50 rows/82 vectors、三文件 data-only 范围均正确；一侧复审发现 JSON `schema_version=2.0` 可沿 loader/A/B 三条数值等值路径通过 | 原实现代理以三条独立 RED 做 exact-int scoped fix |
| task-9a-exact-int-rereview | `22c6e83` | approve | RED 3 failures；targeted 3/3、focused 108/108、full 455/455；两路复审确认 Catalog 与 API 无漂移 | Task 9A complete；Task 10P ready |
| task-10p-final-multi-agent-review | working tree before local commit | approve | 三路复核确认 expected plan/legal-max 分离、122 replacement 全枚举、三类 Authority exact-int、Task 10 cap handoff；focused 67/67、full 483/483 | Task 10P complete；进入 Task 9B |

## Final Evidence Ledger

该账本的执行结果由 `progress.md` 持有；本文件只定义 acceptance 与 scenario。

## Authority

- 实施计划：`docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md`
- 安全勘误：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`
- 科学合同：`docs/superpowers/specs/2026-07-25-harness-change-assurance-calibration-design.md`
- Evidence 语义：`docs/superpowers/specs/2026-07-25-harness-trajectory-evidence-contract-design.md`
- 历史 v1 计划：`docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md`

## Next Action

执行 Task 10M-C：10M-B 已将真实 target 推进到 7/10；继续闭合 `critical_mutation_catalog`、`independent_oracle`、`instrument_policy`。Oracle 必须绑定冻结 Suite Authority 与真实 execution provenance；Instrument 必须绑定 Host-issued forbidden source 与真实 Broker exchange。39 rows/65 vectors 的 exact mutation/observe 仍归 Task 9B2。
