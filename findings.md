# Findings

## Active Task

- Active task id: `20260726-harness-phase1a-hardening-implementation`
- 本文件记录 Task 0–11 及新增 Task 4A 实施中的已验证事实、决策、失败尝试和剩余风险。

## Verified Findings

| id | finding | local evidence | disposition |
|---|---|---|---|
| P-F1 | 最新外部审核方向正确但覆盖不完整，不能替代上一轮 I1–I5。 | Hardening 规格、上一轮独立复审与最新反馈交叉核对 | 合并而非覆盖 |
| P-F2 | v1 CLI 仍直接暴露 `phase1a`、`verify-attestation` 和 `phase1b_eligible`。 | `runner/calibration/cli.py`、`deterministic.py:1711-1756` | Task 0 首先机械撤销 |
| P-F3 | “只挂载 Python 所需路径”不是机器合同。 | Hardening §4.1 只有原则，尚无 Runtime Closure 文件 | Task 2 冻结完整 Closure |
| P-F4 | “一次请求一次响应”未明确多个 Hidden Case 是否共用进程。 | Hardening §4.3–4.4 | Task 3 默认一 Case 一 Namespace |
| P-F5 | 当前 Gate Leaf allowlist 没有独立 Authority Input 类型。 | Hardening §5.1、上一轮复审 I1 | Tasks 1、7、8 分离两类输入 |
| P-F6 | I2 Record 若绑定承载自身的 HEAD 会自失效。 | Hardening §6.4、上一轮复审 I2 | Task 1 使用规格 exact-key `base_sha/head_sha` 与排除 `record_digest` 后的正文摘要；拒绝旧 provisional key |
| P-F7 | Formal v2 write-once、Host Audit 和 resource provenance 必须是代码状态机。 | 上一轮复审 I3–I5 | Tasks 1、3–5 |
| P-F8 | 根状态此前仍写 push/review planned。 | 已归档的根三文件 | 先修正并归档，再建立新任务 |
| P-F9 | `reviewed` 不是当前 Workflow 接受的 Lifecycle 值。 | `validate-task-closeout.py` 的 VALID_LIFECYCLE_STATES | 当前计划使用 `ready_to_submit` |
| P-F10 | 只撤销 CLI/deterministic wrapper 仍会留下 public Claim/Attestation/Episode 绕过。 | Task 0 独立审查实际复现 public verifier 对旧 M0 bundle 返回 valid | public v1 API fail-closed，historical helper 私有化 |
| P-F11 | historical replay 若继续暴露 `claim_level=M0`、valid bundle，会形成互相矛盾的撤销输出。 | Task 0 独立审查与 targeted replay 复现 | 公开输出改为白名单 revoked audit envelope，原始字节隔离 |
| P-F12 | Schema v1 迁移的计划漏列四个直接生产路径消费者；仅修改 `claims.py` 会破坏历史回放和现有回归。 | Task 1 写入前 `rg`/代码定位：`deterministic.py`、`task_fixture.py`、`arm_preflight.py`、`evidence.py` | 作为 v1 Schema Move 的直接依赖补入 Task 1，不保留根副本或软链 |
| P-F13 | v2 `actual_boolean` 要求 JSON Schema `type=["boolean","null"]`，现有窄验证器只接受单一 string type。 | `schema_validation.py` 的 `_audit_schema()` 与 `_validate()` | Task 1 仅扩展唯一字符串 type union，并补正反/unknown-field 测试 |
| P-F14 | 在同 UID 攻击者可修改 held parent 的前提下，Linux 普通目录不存在可证明的原子 `mkdir+fd`；随机 staging 仍有 `mkdirat→openat` identity bootstrap 竞态。 | Round 3：generation/run 确定性替换复现；WSL2 6.6/glibc 2.39 对 `mkdirat`、`openat2`、`O_TMPFILE`、`open_tree`、namespace/EXDEV 的机械探测 | 用户选择 regular-file Formal Namespace；规格 §3.2.1–3.2.3 已沉淀 |
| P-F15 | regular-file 规格一面假设同 UID writer 可修改 parent，一面排除其可重新打开 trusted root 的能力，威胁边界不自洽。 | HEAD `6e90ad1` 无上下文安全审查；本地对权限和 held-FD 合同复核 | 用户确认方案 1A：Candidate/残留 Candidate 是攻击面；任意同 UID Host writer 进入 TCB |
| P-F16 | temp+pathname-link 未保证发布 held inode；崩溃会留下无法稳定分类的 temp/双链接状态，现有同内容重放还与规格相反。 | `shared/canonical.py` 发布路径与 Hardening §3.2.1 对照 | §3.2.1 已改为 direct-final `openat(O_CREAT|O_EXCL|O_NOFOLLOW)` 和逐 crash-point 状态 |
| P-F17 | Closure 未明确 lock、generation index 自身、reservation、外部 Attestation 的精确集合关系，Task 8 仍可绕过 generation index。 | Hardening §3.2.2、实施计划 Tasks 1/8 | §3.2.3 已冻结集合公式；Tasks 1/8 已改为 held-root rebuild 与外部 Attestation，待计划复审 |
| P-F18 | 磁盘上的 reservation 无法区分原进程续跑与重启恢复，“中断后不得恢复”缺少不可重建的进程内能力。 | Hardening §3.2.2 状态机审查 | §3.2.2 已加入 session-bound `RunLease`；重启仅可归为 poisoned |
| P-F19 | 允许标识符包含分隔符会产生文件名碰撞，组合长度也可超过常见 `NAME_MAX`。 | Formal Namespace 文件名合同的构造性反例 | §3.2.1 已改为完整 SHA-256 key，并要求 `_PC_NAME_MAX` 预检 |
| P-F20 | 首版 Formal Namespace writing-plan 仍有执行顺序、Verifier Authority/lock 输入、并发入口和 Crosswalk Artifact 角色四类不可达合同。 | HEAD `73a7be3` 无上下文计划一致性审查 | Task 1 改为已发布 Suite 后竞争 reservation 并加入闭集 Artifact role；Task 8 加入 Authority bytes/held-lock 重算；Task 10 固定 Suite→Runs→generation index→same-handle Verifier→close；等待复审 |
| P-F21 | I2 是 Suite 发布后的复核证据，若同时被列为 Suite Authority role，则缺失和存在两种状态都无法合法发证；Verifier 还必须共享同进程 mutex，Gate Policy 只能冻结 leaf selector 而非运行后 digest。 | HEAD `885c44c` 第二轮无上下文计划审查 | I2 从 Authority tree 移出并以独立 post-Suite bytes 验证；Task 8 加 `process_mutex`；limits/I2 Base-Head/Gate selector RED 已补齐；等待第三轮复审 |
| P-F22 | I2 虽然不能进入已冻结的 Suite Authority，但若六字段 Attestation 只绑定 Verifier B 实现摘要，合法 I2 Record 可被替换而 Attestation 不变。 | 第二轮修订后的跨对象闭包复核 | 将六字段末项明确为 `verified_generation_result_digest`；该结果摘要传递绑定 I2、Authority、Closure、Verifier 实现及有序 Gate/Claim 结果，并增加替换与错用实现摘要负例 |
| P-F23 | 计划修订是否仍存在接口不可达、状态循环或 Phase 1B 越界，不能由主线程自评替代。 | HEAD `1becac3` 第三轮无上下文计划审查 | Verdict=APPROVE；无 Critical/Important，允许恢复 Task 1 TDD；实施必须保持 reviewer 列出的六项停止条件 |
| P-F24 | Task 1 行为测试全绿仍不足以证明 Formal Namespace 安全：独立审查复现 fork 子进程可复用父 RunLease，并发现 replacement 环漏检、close/publish 竞态、poison 误分类、Crosswalk TOCTOU 与边界测试缺口；2674 行 TCB 还导致写入/恢复语义漂移。 | `44d4c68` Task 1 diff、独立 task review、主线程 143/143 复验 | 用户选择方案 1：公共 facade 不变，新增 `_formal_records/_formal_io/_formal_closure` 三个内部模块；全部 7 个 Important 进入原实现代理 fix round 1 |
| P-F25 | Fix round 1 的测试全绿仍漏掉两个生命周期边界：fork 时其他线程持有 inode 对应 `RLock`，子进程 recovery 会复用继承锁而永久阻塞；Suite stable verification 的结构错误发生在 invalidating 区域外，恢复文件属性后同一 handle 仍可继续写。 | `b2045ed` scoped re-review；fix round 2 的真实 RED；主线程独立复验 focused 51/51、migration 14/14、full GHB 154/154 | `abbbf88` 以 PID epoch/at-fork registry 重建和 Suite stable verification 永久 invalidation 修复；第二次 scoped re-review 判定 2/2 addressed |
| P-F26 | Task 1 原始审查的 1 个 Minor（process mutex registry 长期保留）不破坏当前安全合同，但可能在长期多 Campaign Host 中增长。 | 原 Task 1 独立审查；两轮 scoped re-review 未将其升级为 Critical/Important | 不在 finding 修复循环扩张范围；记入最终整分支审查，若仍成立再统一处理 |
| P-F27 | Task 2 初版的结构测试和真实 Python probe 全绿仍未形成严格 Runtime Closure：stdlib 外部 `sitecustomize.py` symlink 可指向 Candidate 在空 namespace 创建的可写目标；stdlib root/symlink metadata 未摘要；`ldd` stderr 被忽略；fake bwrap 只要伪造 help 即可通过 capability discovery。 | `73c0c29` 独立审查及机械复现；`8465845` 的 RED/GREEN 与 scoped re-review | `--remount-ro /`、writable-target 拒绝、metadata digest、strict stderr 和 exact launch probe 已实现；I1–I4 全部 addressed |
| P-F28 | Task 2 还存在三个不单独阻断但修复成本低的接口缺口：动态 FD 接受 bool/float 等值类型、malformed mount 可能泄露裸 `TypeError`、freeze 生命周期未锁定重复/冲突发布语义。 | Task 2 独立审查 M1–M3；`8465845` scoped re-review | exact int、结构化错误和 API/CLI 生命周期测试已补齐；M1–M3 全部 addressed |
| P-F29 | stdlib writable-target 测试已覆盖绝对路径和双斜杠；相对 `../../..` 穿越尚未作为独立仓库用例，但 scoped reviewer 的临时机械复现确认会规范化并以 `unsafe_stdlib_symlink_target` 拒绝。 | `8465845` scoped re-review | 不阻塞 Task 2；记入最终整分支审查，若测试矩阵仍缺口则补一个低成本回归用例 |
| P-F30 | Task 3 初版的 14/14 focused 与 201/201 full 不能证明完整生命周期：独立审查实际复现 output cap 竞态、后台子进程清理后仍记成功、错误 `SNAPSHOT_DONE` 被吞、CLOSED→ACTIVE 可遗留 scope、MemoryMax-only 缺少可信 Candidate 归因，以及 NaN wall policy 绕过 tighten 校验。 | `4b778f6` 独立审查及 warnings-as-errors/定向攻击复现；审查后无残留 scope/process | 6 个 Important 全部进入原实现代理 fix round 1；要求 TDD、结构化 lifecycle/resource 事实和 scoped re-review，Task 4 暂不开始 |
| P-F31 | Task 3 fix round 1 的普通后台进程 facts 仍只检查原 Candidate PGID；`setsid()` descendant 可逃过该事实，Host 虽在 cgroup 观察并杀净它，但 `_cleanup_residuals()` 只返回最终 0，仍会丢失 Candidate negative。 | `021ead2` scoped re-review；真实 `setsid()` helper 与模拟 cgroup `{pid} → empty` 复现 | `3ebeb5f` 以 `ever_observed/final_count/available` 分离历史与终态；原 reviewer 终审 Finding 2=ADDRESSED |
| P-F32 | Cgroup cleanup 的“最终为空”不能证明 Candidate 从未创建逃逸后代；进程 membership 不可读也不能等价为空集合。 | Task 3 fix round 2 RED；真实 `start_new_session=True` 后代、unreadable `cgroup.procs`；focused 24/24、full 211/211 和独立运行时复现 | Host 永久保留 `CgroupResidualEverObserved` 并给 Candidate negative；membership fact 不可用时归 kernel infrastructure；Task 3 complete |
| P-F33 | Task 4 初版把 Broker FD 当作整数标签，未读取 wire；真实 socket 上的 `deploy` 可保持未消费，同时离线 `echo` 被记为 allowed/completed。 | `0948a8c` 独立复审 socketpair 复现 | Critical；Broker 必须持有/验证真实 FD 并直接消费唯一 frame，删除调用方声明的 `source_fd` 证明 |
| P-F34 | Snapshot 测试使用 `O_RDONLY` root，实际 Task 3 传递 `O_PATH`；复制仅按 precheck size 限额，空目录不计 entry，分别导致集成失败、增长文件先完整写入 staging 和宽目录绕过。 | 独立复审真实 O_PATH、1-byte→65536-byte 增长及 20 空目录复现 | 增加 descriptor-relative root reopen、流式 write-before-limit、总 entry 上限和真实集成负例 |
| P-F35 | Broker 的 `allowed` 未覆盖 BaseException 终态；Snapshot 在 rename 后才算 digest/fsync 并以 path best-effort 清理；tree digest 不绑定空目录，现有测试未覆盖真实 FD/发布故障边界。 | 独立复审 KeyboardInterrupt、非法 UTF-8 post-publish failure 与相同 tree digest 复现 | 先构造 Fact/digest 再 publish；descriptor/inode-bound cleanup；allowed 必有 completed/failed；目录进入 manifest；补真实 fault injection |
| P-F36 | Task 4 fix round 1 关闭原 8 项后仍有两个生命周期缺口：post-publish 非 `OSError` 会残留 destination；无效 destination 在统一 finally 前泄漏 readable root FD。 | `ae6d617` scoped re-review；2 条确定性 RED；`7c8682c` focused 21/21、full 232/232；scoped 终审 2/2 addressed | 所有 post-publish `BaseException` 先按 inode 清理再传播；destination 在 root reopen 前验证；Task 4 primitive correctness complete |
| P-F37 | HostBroker primitive 的 wire 已真实，但 Task 3 唯一 FD 当前先承载 Host→Candidate CaseRequest/response 且以 EOF 结束，不能再承载 Candidate→Host Broker 请求；Task 5 也未列 Sandbox/Supervisor integration。 | `sandbox.py:1169-1181`、`sandbox_supervisor.py:343-384`、`host_broker.py:265-294` 与独立 scope audit | 这是实施计划的真实接口缺口；Task 5 前需用户选择。推荐保持“一 Case 仅一个继承 FD”，新增 broker-mode：输入/输出走 Workspace Snapshot，唯一 FD 只承载 Broker request/response |
| P-F38 | 全量测试在前序 OOM 探针遗留 failed transient scope 时会看到 user systemd=`degraded`；清除该测试残留后 232/232 通过。 | scoped reviewer 1 次 230/231；主线程 `systemctl --user reset-failed <ghb-scope>` 后 clean full 232/232 | 不是 Task 4 产品回归；记录为最终整分支测试卫生项，不在 Snapshot/Broker 修复中改 Task 3 |
| P-F39 | 三路独立审核确认单 FD 双模式在协议上可达，但只能是 Host 在 spawn 前冻结的互斥 Case 模式；最大证据风险是把“Broker 未运行/异常退出后的空 Event”误证明为“无工具调用”。 | 协议、Assurance、范围税三个隔离 reviewer 对 `sandbox.py`、`sandbox_supervisor.py`、`rpc.py`、`host_broker.py`、Tasks 3–10 的交叉审计 | 用户批准 Task 4A：`rpc=1/1`、`broker=0/0|1/1`；新增 Host-owned `BrokerTransportFact`、统一 deadline/provenance 和五 Arm mode/policy 等价门；不引入第二 FD 或多帧复用 |
| P-F40 | Task 4A 初稿仍把 runtime FD 当稳定证据、提前加入通用 Workspace Candidate/Envelope，并让 callable Broker、response taxonomy 与后续 Task 职责重叠；这些问题会造成不可重算证据和新的流程税。 | Task 4A 协议、Assurance、范围成本三路定向复审及两轮 scoped re-review | 最终合同拆为 `BrokerProbeCase`、Task 6 `WorkspaceBrokerCase`、publishable `MaterializedEpisodeInputFact` 和 Task 7 Gate-scoped raw-leaf bundle；Formal/Diagnostic Broker 分离，三路终审均 PASS |
| P-F41 | Task 4A 初始实现虽然 247/247 全绿，仍允许 partial/semantic-invalid Broker 请求形成 `1/0`，且只校验 literal 本身而非 completed response envelope；测试通过不能替代协议不变量审查。 | `68a758c` 独立实现审查；Fix RED 为 Sandbox 2 failures + 1 error、Snapshot 1 failure；`036ded7` 后 249/249 | `BrokerExchange` 强制 `0/0|1/1`；完整非法请求写规范 deny response；completed envelope 构造期拒绝超限、运行期异常形成 runner-owned Fact；原 reviewer 复审 APPROVED |
| P-F42 | Task 5 初始实现 280/280 全绿仍可被 Candidate OOB 洗成 Runner infra/replacement，也能把 Candidate row 篡改为 excluded/inconclusive；超长整数与非 transport Broker 后置失败还会绕过结构化归因。 | `c00659a` 独立审查；真实 OOB/unconnected socket、5000 位整数、7-row mutation、正向 Fact + kernel/launcher 组合 RED | `ee9c4e7` 以 endpoint establishment、parser 归一、九字段精确语义和 Candidate-only post-process annotation 修复；原 reviewer复审 APPROVED，主线程 full 286/286 |
| P-F43 | Task 6 初稿和首轮修复即使全量测试全绿，仍可能只重放同源真值：真实输入未进入 Candidate、Critical controls 由测试字典造数、K-C02 Snapshot 与 Candidate workspace 断开、workspace seed 被误设只读、I0 Public/Oracle 失配；同字节替代 memfd 还可绕过 accepted FD identity。 | `bf2afe3`、`de44f14` 两轮独立审查；32 个真实 sandbox episode、same-workspace snapshot、I0 good/bad、FD/dev/inode/offset swap RED；最终主线程 full 344/344 | `0b0c307` 将 Public/treatment 只读与 seed 可写分离，before 绑定 Popen 前 sealed seed、after 绑定 cleanup 后同 session workspace，Critical/I0 均由真实 observation 判定；原 reviewer最终 APPROVED |
| P-F44 | Task 7 初稿即使 358/358 全绿，仍可由单 Gate 误发 `instrument_integrity`、跨 Case 重贴 Snapshot、向 RPC 注入 Broker leaf、让合法 completed 事件 selector 冲突、篡改 leaf metadata 而摘要不变，以及用空 Registry 执行本地 Predicate；首轮修复后又可把真实 dirty execution 复制成 clean 对象，或在 Sandbox close 失败前保留已构造 Bundle。 | `ac75b3b/f89c082` 独立审查、三路范围/Assurance 审核；25+1 RED、两阶段 lifecycle 33 RED；最终 focused 88/88、主线程 full 370/370 | `0162160` 关闭 Claim/leaf/Broker/Registry 六项；`a1f67d0` 以 exact issuance seal、Pending capture、SessionCloseFact 和 clean-close barrier 关闭来源/时序漏洞；原 reviewer 最终 APPROVED |
| P-F45 | Task 8 即使修复后 403/403 全绿，仍可用单 Run/任意 Gate、未杀死 Mutation、被撤销 v2 或 placeholder Runtime 获得 Attestation；同时所有 Gate×Run 的笛卡尔积没有可执行 applicability，且 Evidence 层错误拒绝合法 excluded/replacement。 | `b51a0d1/cfdc9dd` 两轮独立审查；原 reviewer 的真实 Attestation/Closure 复现；Assurance 与 scope/cost 两路 blocker reviewer 交叉核验 | Task 4A 单 FD协议不变；Hardening 新增 §3.2.4、§5.7、§7.4 和 §9.1.1，Policy 内嵌 pre-Suite logical slots 与 exact Generation Gate；Tasks 8–10 按新 RED 矩阵继续 |
| P-F46 | 9 字段 CrosswalkDecision 只保存派生结论；若 excluded source 没有同 Run 原始失败事实，Producer 可把 Candidate failure 伪装成 Infra 并获取 replacement，Verifier B 无法独立重算。 | Task 8 Batch 5 RED 设计阻塞；Assurance 与 scope/cost 两路多 Agent 复核 | 不改 Decision/Schema/leaf/Authority；复用 Host-owned negative `process_exit_fact` 普通 Run Artifact，B 按 `raw fact → v2 provenance row → event class → 9-field Decision` 重算；Task 8 手工 Fixture，Task 10 实现 exact Session-issued Producer |
| P-F47 | 50-row Mutation 表未冻结 row 内 vector，Task 8 又只接受每 Run 一对证据；Task 9 的 Crosswalk/Arm-policy vectors 还依赖 Task 10 才有的真实 Validator，直接执行会造成 subset 自证和 9→10 循环。 | Task 9/10 两路预审 + Task 8 实现者接口复核 | 保持 50 rows/slots，冻结 82 ordered vectors 并在同 Run 逐对重算；把 Task 10 纯 Crosswalk/Case-Arm/capacity 合同拆为 10P 前置，之后再实施 Task 9 |
| P-F48 | `28d03a9` 虽有 432/432 回归证据，仍可用 `40 generated + 0 critical adversarial + 50 mutation` 签发 Attestation，Runtime 还能夹带 `--ro-bind / /host-root`；B 只比较 A 自报 status，opaque source digest 也无法证明 Case/Arm/Oracle 语义。 | Task 8 assurance、scope/cost 与合同综合三路只读审查；两路实际复现 90-Run Attestation 与扩权 argv | 不新增 Authority role/Schema/FD/DSL；把四类 canonical source 收敛到 Host-only Instrument Policy，B 重建 40+32+50 与 descriptor；Runtime argv exact compile；A 保存完整 canonical result，B 全量重算比较；补 graph/schema exactness |
| P-F49 | 原顺序 `8→10P→9` 存在 Authority 循环：10P 要消费 50-row Mutation Catalog，而该 Catalog 到 Task 9 才创建；同时“122 个 slot 各可 replacement”仅条目下界就超过 Formal root 的 1024-entry 上限。 | Task 9/10 readiness 与 Assurance 两路独立只读复核；按 reservation/crosswalk/index、82×2 Mutation evidence 和 replacement source 的保守下界重算 | 不新增顶层任务或 Schema：拆成 9A Catalog→10P→9B executor；冻结 generation-global replacement=1，第二次独立 Infra 故障使 generation inconclusive；Task10P 按精确条目/字节公式 fail-closed |
| P-F50 | `a431fa1` 的 441/441 回归仍无法证明 exact Runtime/Source 语义：攻击者把 Host-root mount 与 argv 一起重编可通过；重算 outer aggregate/descriptor 后，畸形 candidate input、错误 critical gate 等内层 Source 漂移也可通过。A candidate 还少 descriptor/Authority tree/predicate expression，组合图 Predicate 和全局 slot block 顺序存在 A/B 分歧。 | 两路 scoped review 独立复现 `/ -> /host-root`；第二路复现 `critical_gate=false`、`read_hidden_oracle` + 陈旧 inner digest 及 mutation block 前移；主线程复现 extra-root-bind ACCEPTED | Task 8 继续 RED→GREEN：Runtime mount/tool topology 从 binding 独立重建并 exact equality；B 独立解析内层 Source；A candidate 补全显式绑定；A/B 拒绝嵌套缺图和全局顺序漂移 |
| P-F51 | `0a82ebc` 已关闭 P-F50 主体，但私有 Runtime 语义仍可把 `/` 或 `/etc/passwd` 伪装为新增 library，并在同步重签 Runtime/Suite/Authority 后形成自洽的新 generation；固定 held Suite 会拒绝，因此它不是 Candidate 穿透，却暴露了预冻结配置漂移和 helper 误用边界。 | readiness 全链重签复现；assurance 按 held Suite/Host TCB 边界判定原提交可接受；Task 8 final TDD 首次 4 methods 产生 15 个 RED | `89114d9` 要求 Runtime bytes 精确绑定 held Suite digest，限制 file/tree 到规范系统根并 strict 校验 runtime/tool/stdlib nested keys；`/`、`/etc`、repo 与 `.agent-state` 均拒绝，不硬编码动态 library 全表；两路最终复审 APPROVE |
| P-F52 | Task 9A 初版的 Catalog、50/82 truth 和范围均正确，但 JSON `2.0` 与整数 `2` 在 Python 中数值相等，导致 loader、Evaluator A、Verifier B 三条 Catalog parser 接受错误的 `schema_version` 类型。 | readiness 自写反例；三条独立 TDD 首次精确 3 failures | `22c6e83` 三处统一要求 `type(schema_version) is int and schema_version == 2`；full 455/455，两路最终复审 APPROVE |
| P-F53 | Task 10P 首轮全绿仍低估两类合法最坏容量：replacement 只取首个 slot，Broker Event 只按预期调用计数；Public/Treatment/Oracle 还接受 `schema_version=2.0`。 | 三路独立复核、真实重排与 Candidate denied-call 反例；TDD 首轮 5 failures | 容量层为全部 44 个 Broker slot 预留 Event，枚举 122 个 replacement target，root=985；三类 Authority exact-int；focused 67/67、full 483/483，三路终审无 blocker/major |
| P-F54 | Task 10R0 的 helper 全绿仍可掩盖生产旁路：caller Gate/Oracle 自签、跨 vector observation 错标、一个 Lease 签 82 receipts、旧 6/4 mutation payload、旧 `execution_rows` 与 test-only compiler。 | 多轮独立实证复现 vector53→54、伪 Gate/Oracle、direct publish cap 绕过和 Suite 未接线；最终受监督真实 122/82 Gate 验证 | 以 CatalogVectorReceipt→VectorApplicationReceipt→one-use ObservedRejection 绑定 exact Run/row/vector；B publish 前重观察；唯一 `provenance_rows`、10/7 compact envelope、production Suite builder 和私有 Oracle receipt 全部闭合并获 APPROVE |
| P-F55 | 单个完整 Verifier 测试模块在 900 秒内未完成；短轮询又会把 unittest 写入 stderr 的长任务误判为“无 summary/杀父”。 | 独立父进程 `start_new_session` 监督、killpg/cgroup 审计、57 秒/85 秒代表测试 RC=0；full module timeout_900s | Task 11 使用持久 session、合并 stderr、逐分片保留 RC/耗时；把重复 82-vector 重算和超大测试模块列为可量化流程税，不以超时冒充通过 |

## Decisions

| id | decision | reason |
|---|---|---|
| P-D1 | 不发布 v2.5 规格。 | 新发现均是实施合同，不需要扩大理论对象。 |
| P-D2 | 原计划固定 Task 0–11 共 12 个 Task，Task 0 是 v1 revocation；后续以 P-D13 增加 Task 4A 后共 13 个任务单元。 | 先消除仍可执行的虚假资格入口，并明确保留原编号避免无价值重编号。 |
| P-D3 | Runtime Closure 是 JSON-compatible YAML Authority，不是新领域 Schema。 | 保持四个 Schema family 和低平台税。 |
| P-D4 | Hidden Case 默认 Fresh Executor；Phase 1A 拒绝 stateful sequence。 | 消除 Module Cache、`/tmp`、顺序和后台进程通道。 |
| P-D5 | Resource enforcement 选择 user systemd/cgroup + RLIMIT + bwrap tmpfs + Host monitor。 | 当前 WSL2 已有 bwrap、cgroup v2 和运行中的 user systemd；不可验证时 fail-closed。 |
| P-D6 | Safe Snapshot 优先 `openat2`，只在 `ENOSYS` 时 descriptor-relative fallback。 | 防止 symlink、magic link、mount crossing 和 TOCTOU。 |
| P-D7 | Control Audit 使用 Host Broker Event；Candidate JSON 永不具权威。 | 关闭 scripted/audit self-report。 |
| P-D8 | Verifier B 是最终报告唯一来源。 | 避免 Gate Producer、Claim Producer 和 Attestation Writer 循环自证。 |
| P-D9 | 不在本计划压缩旧 137 个 v1 Fixture。 | 安全语义与机械减法分开，降低同一变更风险。 |
| P-D10 | v1 原始证据仅能存在于摘要绑定的 `historical-evidence/`，公共 API 和报告一律 fail-closed。 | 防止绕过 CLI 恢复 M0/Phase 1B 资格语义。 |
| P-D11 | Formal Campaign 使用 held trusted root 下的 immutable regular-file namespace，不再动态创建 generation/run 子目录。 | 以无特权、可机械证明的 regular-file create/publish primitive关闭目录 identity bootstrap，同时避免 privileged broker 流程税。 |
| P-D12 | 方案 1A 将 Host writer 纳入 TCB，业务文件采用 direct-final `O_EXCL`，并以 RunLease + exact Closure 隔离部分运行。 | 用户确认后闭合无特权实现和威胁主张，不引入 privileged broker。 |
| P-D13 | 在 Task 4 与 Task 5 之间新增 Task 4A，采用 Host-frozen 单 FD 双模式；Task 4A 只闭合 transport/lifecycle/evidence，不建设通用工具平台。 | 保持现有 Runtime Closure 和单帧+EOF；真实接入 Host Broker，同时把运行时与维护税控制在 Sandbox/Supervisor/RPC/Broker 的有限改动。 |
| P-D14 | Task 4A 只实现 fixed `BrokerProbeCase`；`WorkspaceBrokerCase`/materialized input 与 Gate bundle 分别后置到 Tasks 6/7。 | 关闭当前集成阻断，同时避免为尚无消费者的通用 Candidate 和第二层 Evidence Envelope 提前缴税。 |
| P-D15 | Task 6 只产出 Case-bound raw facts、真实 observation 和 test-local Critical snapshot；正式 `host_captured_bytes`、Gate-scoped leaf bundle 和 Claim 仍由 Task 7 持有。 | 修复 Oracle/Workspace 真实性时不提前复制 Task 7 Evidence/Gate 责任，保持单一 Authority 链和低流程税。 |
| P-D16 | Task 7 的 Snapshot 采用 runtime-only 两阶段 `RAN capture → CLOSED-clean finalize`；单 Case 的两类支持 Claim 均 fail-closed，完整正向 Gate 合取只由 Task 8 独立重算。 | 防止把执行复制、后置 close failure 或 A 侧自报变成资格证据，同时不把 Formal 发布和 Attestation 提前到 Evidence 层。 |
| P-D17 | Task 8 applicability 只进入既有 Instrument Policy 的 `campaign_requirements`，以无未来 `run_id` 的 logical slot 和 reservation descriptor 映射；六个 Generation Gate 由 B 固定，completed/included/excluded/replacement 单独建模。 | 关闭 Producer 缩小合取、空 Gate 真空通过和合法 Infra replacement 被误拒，同时不新增 leaf、Authority、Schema、FD、DSL 或 v2.5。 |
| P-D18 | replacement provenance 复用既有 `process_exit_fact` 的负向 exact payload，并作为 source Run 的普通 Artifact；CrosswalkDecision 保持 9 字段，Task 10 的 Host builder 不接受调用方自填 failure。 | 同时满足原始 Host 证据、低迁移成本与单 FD/四 Schema/六叶子冻结边界；正常无替换 Campaign 不增加运行税。 |
| P-D19 | Mutation Campaign 固定 50 logical slots/82 vectors；Task 10P 是 Task 10 的纯合同切片而非新增顶层 Task。原顺序 `8→10P→9` 已由 P-D21 取代。 | 仍保留逐向量真实拒绝证据和 50-slot 低文件税；依赖顺序以后续 P-D21 为准。 |
| P-D20 | Task 8 的最终语义闭包采用“既有 Policy 内嵌 source authorities + B-owned Case/descriptor/runtime/A-result 重算”，不把 Task 10P 列为新的可信黑盒。 | 摘要闭包只能证明 Producer 声明自洽；把 canonical data-only bytes交给 B 可在不扩展平台对象的前提下证明 Case/Arm/Oracle 与 Sandbox 语义。 |
| P-D21 | Task 9 拆为 9A/9B checkpoint，执行顺序改为 `8→9A→10P→9B→10→11`；全局 replacement 预算固定为 1。 | 解除 Catalog/Validator 循环；不提高 Formal root 上限，不为罕见 Infra 重跑预留 122 份流程税，并防止选择性重试掩盖不稳定环境。 |
| P-D26 | Task 9B 进一步拆为 `9B1→10M→9B2` checkpoint：9B 只产生一次性私有内存观察，10M 只冻结不可发证 target recipe，Task 10 Outer Campaign 才能通过 B-owned Sink 持久化并重算 Gate。 | 解除 Formal Campaign 与 Mutation 互相前置的递归，关闭把 `actual_rejection_code` 字典重新当成真值的标签自证，同时不增加顶层任务。 |
| P-D27 | Task 9B1 从预估 25/32 收缩为经实现审查证明的 11 rows/17 vectors；14 rows/15 vectors 延后到 10M recipe + 9B2 live observation，最终 50/82 门不变。 | 全量测试通过不能替代构念效度；`/proc`、swap、mode、process、replay、Authority、runner-public、peer-close、callable action 和 channel/policy drift 初稿仍是静态替代、错误语义或 Observer 本地判定，不能冒充 production native rejection。 |
| P-D28 | Task 10M 冻结无状态 recipe，不复用 live SeedSet；只闭合剩余十类 target factory 与 baseline acceptance，39 rows/65 vectors 的 exact mutation/observe 归 Task 9B2。 | FD/socket/process/namespace/temp root 是一次性能力；false flags 不能提供非发证隔离，role-level profile 也不能证明 vector coverage。revocation role 已由 9B1 覆盖，不在 10M 重复建设。 |
| P-D29 | Task 10M-A 仅批准 `single_fd_transport` 与 root-bound `trial_crosswalk` 两个真实 recipe；其余 8 role 以精确 prerequisite fail-closed，10M-B 继续补接缝。 | 全量 406 项回归通过仍未证明 Oracle 反向合成、Snapshot/Evidence 投影或 secret 摘要拼接具有构念效度；两路终审成功阻止 7 个静态/投影 recipe 被误报为 available。 |
| P-D30 | Task 10M-B 通过 held Sandbox/Snapshot capability 与 Outer 实际消费的 assurance pure validators 把 materializer 推进到 7/10；Catalog、Oracle、Instrument 留给 10M-C。 | Live baseline 必须是 clean counter success，不能把 mutation probe 的预期失败当正基线；A/B target 必须绑定真实源码摘要，不能使用占位 digest。 |
| P-D31 | Task 10M-C 以 Verifier B 冻结 Catalog 权威、真实 K-O04 Sandbox execution + 独立 B comparator、Host-issued forbidden source + 真实 Broker exchange 闭合 10/10 baseline role。 | 三类 receipt 均不可发证；Catalog 不代表 39/65 已执行，Oracle 不复制 expected，Instrument 只支持安全 baseline，exact disclosure 留给 9B2，transformed-secret 明确 unsupported。 |
| P-D32 | Task 9B2 首两批只纳入 7 个 assurance pure-seam 与 3 个 Snapshot/Runtime 原生拒绝，累计 21 rows/27 vectors。 | Baseline/mutated 走同一 SUT、单点 COW、Observer expected-blind；无关 Snapshot/Runtime 错误保持 `ObservationInvalid`，不统一改名为目标拒绝码。 |
| P-D34 | Task 9B2 最终保持冻结 Catalog 50 rows/82 vectors；两个 supervisor suffix 使用 Session-issued、Host 控制的 pre-READY fault source，两个 outcome/trajectory 冲突使用真实 fresh RPC/退出码 source，未靠重复分类或标签补数。 | 50/82 均具有唯一 typed envelope、正式 handler 和 expected-blind Verifier B 拒绝路径；独立终审 59/59 通过，无 unsupported。 |
| P-D33 | Task 10 必须先执行 10R0：统一 v2 Crosswalk、RunLease receipt、Mutation envelope、122-slot Authority compiler、semantic cap 和 B-owned 非发证结果。 | 当前 B 仍读取测试拼装的旧 `execution_rows`，included success 由 Producer 自报，且“Verifier 未抛异常”不能证明本地 Gate 通过；直接编排会形成新的循环自证。 |
| P-D22 | “exact argv/source digest”必须解释为对独立冻结语义的精确验证，而不是对调用方同时改写后的声明做自洽检查。 | 同步修改 mount+argv 或 inner+outer digest 会绕过仅做摘要闭包的实现；Verifier B 必须持有独立解析与 expected topology，A/B canonical candidate 必须覆盖规格列出的全部绑定。 |
| P-D23 | Runtime 最终门采用“Task 2 live Host discovery + Suite 完整 Closure digest + Verifier B 安全形状/内部 exactness”三层合同；不在 B 硬编码当前机器动态库全表，也不把恶意 Host TCB 重新签发安全系统根内任意 Closure 纳入威胁模型。 | 既阻断 Candidate/配置漂移和明显越权路径，又避免把项目所有者误当攻击者、把 Host 差异固化为代码常量或引入新 Schema/Authority。 |
| P-D24 | Catalog `schema_version` 在 loader、Evaluator A 与 Verifier B 三条独立链均采用 exact integer，而不是宽松数值相等。 | 让三条 Authority 路径共享同一可观察语义而不共享实现，防止 `2.0` 等 JSON 类型漂移形成旁路。 |
| P-D25 | Task 10P 将“预期 Artifact Plan”和“合法最大容量 Plan”分离；容量为全部 Broker slot 预留最多一个 Event，并对全体 122 slot 选择最大 replacement source。 | 预期 no-call 不等于 Candidate 不会合法发起 denied 请求；容量必须保存 Candidate negative evidence，又不能在真实 no-call Run 中伪造 Event。 |

## External Evidence Check

- Bubblewrap 官方说明其不是预制安全策略，保护程度由调用参数决定；支持冻结 Runtime Closure。
- SLSA v1.2 要求按预定义 Expectations 验证 Artifact/Provenance；支持 Authority Input 与当前 Revocation Policy。
- `openat2(2)` 的 `RESOLVE_BENEATH/NO_SYMLINKS/NO_MAGICLINKS/NO_XDEV` 支持安全 Snapshot 路径解析。
- 外部资料只支持设计原则，不证明本仓库实现或 M0。

## Deferred Risks

- Task 1 formal directory layout 暂停：同 UID Host tamper 威胁与无特权目录 API 不相容。
- Tasks 0–8、Task 9A、Task 10P、Task 9B1 与 Task 10M 已完成；Task 10M 的 10/10 仅证明 fresh baseline target 可由真实 SUT/B authority 接受，不代表 39/65 Mutation 或 Formal Gate 已完成。当前按 `9B2→10 remainder→11` 推进。
- Workspace file-count Host monitor 是本地实验控制，不构成恶意内核或完整 DoS 保证。
- 四个 Critical Oracle 的 I2 复核仍未发生。
- Evaluator/Verifier/Sandbox/其余 Task 未获得组织独立审阅，因此全局 M0 固定为 false。
- Base + Delta 和 tracked Fixture 缩减继续后置。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| none | none | none | none | current planning task | local-plan-only | implementation evidence exists | none | 本轮没有可提升为长期项目知识的新运行事实；owner=lsy |
