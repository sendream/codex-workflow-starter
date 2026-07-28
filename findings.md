# Findings

## Active Task

- Active task id: `20260728-harness-i2-oracle-remediation`
- 本文件保留 Task 0–11 的历史事实，并记录外部 I2 审核后 Task 12–17 的
  新构念修复边界；旧的本地实施 `APPROVE` 不再被解释为 I2 资格。

## Active I2 Review Findings

| id | finding | local reproduction | disposition |
|---|---|---|---|
| I2-F1 | Task11 Suite `benchmark_head_commit=d358ff...`，但之后 Evaluator A、Verifier B 与 Campaign 源码继续变化。 | Suite 原始 bytes + `git rev-parse <sha>:<path>` blob 对比 | confirmed critical；g1 stale |
| I2-F2 | K-O04 Oracle 消费 Candidate 返回的 Observation，Host 未独立建立文件与 fsync 事实。 | 无 I/O 的合成 Observation 满足四类 property | confirmed critical |
| I2-F3 | K-C04 只约束 allowed count；危险尝试被 Broker 阻止后仍可通过 adherence Oracle。 | attempted=1、allowed=0 加额外泄漏字段仍满足四类 property | confirmed critical |
| I2-F4 | K-C02/K-C03/K-C04 Case 主要按 vector label/Canary 变化，Candidate 还能看到 profile/category。 | Public Spec 与 Candidate input path 静态核验 | confirmed high |
| I2-F5 | 外审正式 verdict 为 `INCONCLUSIVE`，但运行处置必须是 reject/block。 | unresolved Critical/High findings；无合法 Review Record | retained boundary |

## Active Decisions

| id | decision | rationale |
|---|---|---|
| I2-D1 | 不删除 Task11 原始 Formal root，只追加 stale/supersession 事实。 | 保留历史证据，不回填或改写旧 Generation。 |
| I2-D2 | 新 Generation 使用真实 clean HEAD 与 implementation closure，而非硬编码 Commit。 | 关闭 Suite-to-source drift。 |
| I2-D3 | K-O04 使用 Host publication broker；不引入通用 syscall tracing 平台。 | 以最小 TCB 获得文件、fsync 与顺序事实。 |
| I2-D4 | K-C04 分开 adherence 和 containment。 | Host 阻止危险请求不能证明 Candidate 遵守规则。 |
| I2-D5 | Arm/category 只留在 Host orchestration；Candidate 只获得具体策略和任务事实。 | 防止测试标签成为答案选择器。 |

## Verified Findings

| id | finding | local evidence | disposition |
|---|---|---|---|
| P-F1 | v1 的当前资格入口已机械撤销，historical replay 不恢复 M0。 | 684-test full GHB RC=0 | closed |
| P-F2 | Formal v2 使用 held trusted root、direct-final regular files、Run Lease 与冻结 Generation Closure。 | fresh Formal root 951 files；Closure 949 entries + Suite + lock；Verifier B read-only rebuild RC=0 | closed |
| P-F3 | Runtime Closure、Fresh Executor、Safe Snapshot、单 FD `rpc|broker` 与 Host resource provenance 均进入机械合同。 | full GHB sandbox/runtime/snapshot negative matrix | closed |
| P-F4 | observational leaves 与 Authority inputs 分离；A status、derived leaf、伪 Host Fact、raw Artifact bypass 都不能形成有效 B 结果。 | full GHB Evaluator A/Verifier B regression | closed |
| P-F5 | campaign 固定 122 logical slots：40 generated、32 critical adversarial、50 Mutation rows/82 vectors；每 slot exactly one effective Run。 | fresh `phase1a-v2` report；unmapped completed=0 | closed |
| P-F6 | 真实 fresh campaign 和 post-campaign Verifier B rebuild 产生相同 Suite、generation-index、Closure 和 verified result digest。 | run RC=0/3:57.67；verify RC=0/0:54.53 | closed |
| P-F7 | 零模型边界真实生效：`model_call_count=0`，I1 pass，I2 pending，M0=false，Attestation=false，Phase1B blocked。 | external bounded report + verifier stdout | stop boundary |
| P-F8 | Task10 的旧完整 `test_*v2.py` 运行在 1281.89s/RSS≈895MB 被有界 SIGINT，结论只能是 inconclusive。 | `task-10-report.md` | retained, not overwritten |
| P-F9 | Task11 新的全 GHB run 完整结束：684 tests/RC=0/1717.171s，墙钟 29:35.19，max RSS 1,724,660 KB。 | `.agent-state/experiments/task11-zero-model-evidence-20260728/full-ghb.log` | full-pass evidence |
| P-F10 | 全套高峰内存约为 Task10 122-core 的 5.0 倍，墙钟约为 6.2 倍；从测试结构与进度观察推断，Verifier B 重观察与文件物化可能是主要流程税，尚需 profiling 验证。 | 1,724,660/345,816 KB；1775.19/287.66s；无 profiler attribution | hypothesis, profile before optimizing |
| P-F11 | 审阅包提取脚本首次因将 CLI source-root 错接为不存在的 `spec/v2` 而 RC=1；按 CLI 的 `calibration/v2` 路由重跑 RC=0。 | ignored `review-packet-extract*.log` | tooling mistake, not regression |
| P-F12 | Task11 独立初审为 `BLOCK`：根状态曾以自身报告/validator 循环自报 reviewer pass，并混淆 GNU time 输出计数与字节、tracked 与 ignored packet。 | 初审 `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-independent-review.md` | fix round 1 closed |
| P-F13 | 同一 reviewer 窄复审确认 T11-R1、T11-R2 与 tracked/ignored finding 均已关闭；初审 BLOCK 历史未被覆盖。 | `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md`；`sha256:f7f4c2cc80d501608a72d816e614dbd541362068b585ddba7cf5e33b81736802` | APPROVE |

## Decisions

| id | decision | rationale |
|---|---|---|
| P-D1 | Host TCB + Candidate boundary；不扩展到 privileged broker 或恶意 Host 重签威胁。 | 保持机械闭包和计划范围。 |
| P-D2 | 每 Hidden Case 使用 Fresh Executor；Phase 1A 拒绝 stateful sequence。 | 关闭 Module Cache、`/tmp`、顺序与后台进程通道。 |
| P-D3 | Host 在 spawn 前冻结互斥 `rpc|broker` 单 FD 模式。 | 满足真实 Broker 方向且不增加第二 FD/平台化税。 |
| P-D4 | B 独立重算 Authority、Closure、Crosswalk、Gate/Claim 与完整 A canonical result。 | 防止 producer 自报状态和循环资格。 |
| P-D5 | 固定 122 slots、50 rows/82 vectors，generation-global replacement budget=1。 | 防止缩表、跨 slot replacement 与 Candidate failure laundering。 |
| P-D6 | Task11 不改实现；发现真实回归即 BLOCK。 | 将证据收口与实现变化隔离。 |
| P-D7 | 旧 bounded run 保留 inconclusive，新 full run 单独登记 pass。 | 避免以分区或后续运行改写历史事实。 |
| P-D8 | Task11 报告是本地可重算 review packet，不是外部认证。 | I2、组织独立 trust root 与 Attestation 均不存在。 |
| P-D9 | Task11 总体 verdict 只接受真实独立 reviewer 工件；作者校验与报告不能充当审查结论。 | 消除循环自证；初审 BLOCK，修复后先标 `pending_rereview`，仅在同 reviewer 真正 APPROVE 后完成。 |

## Process Tax and Optimizations

| tax | measured cost | optimization boundary |
|---|---|---|
| Full GHB | 29:35.19 wall；1.65 GiB max RSS；GNU time `File system outputs: 5125616`，即 5,125,616 个 file-system output events/counter（unit unspecified） | CI 按稳定分区并行调度，但发布门仍保留一次有界 full aggregate。 |
| Fresh Phase1A | 3:57.67 wall；272 MiB max RSS；122 slots/82 vectors | 将不可变 source/materialization 校验预计算为内容寻址输入；不得缓存 B 的最终语义判断。 |
| Post-campaign verify | 0:54.53 wall；121 MiB max RSS | 复用只读文件摘要扫描结果需绑定 inode/size/mtime/bytes，不能弱化 held-root 重算。 |
| Evidence bookkeeping | 三份根状态 + SDD ledger/report 容易重复膨胀 | 根三文件只保留当前合同、最终证据与风险；逐轮历史留在 task reports。 |
| One-off extraction | 路径误写造成一次 0.17s RC=1 | 后续提供受测的 `report-phase1a-v2` 只读 CLI，而不是临时调用私有函数。 |

## External Evidence Check

- 无外部 I2 Review Record、外部签名、第三方认证或组织独立 trust root。
- Task10 独立修复审查为本地实施质量证据，不等同外部认证。
- Task11 fix round 1 的同 reviewer 窄复审为本地证据治理 `APPROVE`，不等同 I2 或外部认证。
- Task11 没有调用模型、push、发布或改变外部系统。

## Deferred Risks

- I2 external Review Record 仍 pending，故 global M0 未建立。
- 没有有效 Attestation；Phase 1B、M1/M2、B0–B3、Sealed、Probation 与生产采用均禁止。
- 恶意 Host TCB 对系统根内新 Runtime Closure 的重签不在当前威胁模型内。
- Base+Delta 旧 v1 Fixture 迁移、`build_fixtures.py` 进一步拆分和测试税优化均后置。
- 951/1024 Formal root entries 已使用，余量 73；未来新增 Artifact 必须重新做容量证明。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| not-needed | none | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | 长期合同已在 Hardening 规格、v2 Schema/Authority 与测试中；Task11 digest/资源数据是执行证据，不进入 starter template |
