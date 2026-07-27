# Harness Change Assurance Phase 1A Hardening 设计

> 日期：2026-07-26
>
> 状态：用户已授权本整改范围及 `/usr/bin/bwrap` 实验运行时依赖；2026-07-26 批准 §3.2.1–3.2.3 的方案 1A：Host TCB + direct-final regular-file Formal Namespace。本文是对应实施计划的书面设计门。
>
> 实现基线：`f0934225dedd4c81fc31d838187a02e26861f4ab`
>
> Formal Namespace 勘误基线：`f0ce86e33a8ceae14d2dcb754e50555a4ed12749`
>
> 适用范围：只修复 Phase 0–1A 红队发现的隔离、自证和同源真值问题，重新建立零模型 M0 证据。本文不授权 Phase 1B、模型调用、M1、M2、starter-pack 修改、业务项目修改或生产动作。
>
> 规范优先级：本文是 v2.4 的窄范围安全勘误。仅在执行隔离、Gate/Attestation、Oracle 独立性、Generation 生命周期和停止门发生冲突时，本文优先于 Calibration-first v2.4、HTEC v2.4 和既有 Phase 0–2 实施计划；其他科学合同仍由 v2.4 原权威持有。既有 v1 实施计划只作历史记录，不再授权后续实现。
>
> 2026-07-27 收敛说明：Task 4A 的单 FD、Host 预先冻结 `rpc|broker` 双模式保持不变。本次只补齐 pre-Suite Campaign、Generation Gate、Authority 语义和 replacement 资格合同；不发布 v2.5，不新增 leaf kind、Authority role、第五个 Schema 或 Predicate DSL。

## 1. 结论

当前实现保留两类已经成立的局部结论：

1. 四个 Schema、Predicate、Crosswalk、Evidence 和本地重建管道可以执行；
2. `ghb-calibration-v1` 的 40 个生成式 Fixture Replay 与既有 16 个 Mutation 按其自身合同通过。

当前实现不能继续支持：

- Hidden Oracle 对真实 Agent 或被测代码不可见；
- Instrument Attestation 独立证明所有 Gate 通过；
- 生成式 Fixture 已证明测量系统具有独立判别力；
- `phase1b_eligible=true` 等同于允许或适合进入 Phase 1B。

因此冻结以下状态：

```text
Phase 0 contracts                         implemented
Phase 1A generated-fixture replay         provisionally passed
Phase 1A independent instrument validity  not established
Phase 1B                                  blocked
M1 / M2 / production                      unsupported
```

本轮采用最小 Hardening 路线：

```text
真实隔离边界
    +
原始 Gate 机械归纳与独立重算
    +
Critical Task 独立对抗 Oracle
    +
新 generation 零模型重放
```

不建设容器平台、通用安全沙箱服务、通用 Assurance Case Runtime 或完整双团队流程。

本轮完成的设计结论仍不等于实现通过。只有按本文重新编写 writing-plan、完成 TDD、产生新 generation 原始工件并通过独立复核，才能更新 M0 状态。

## 2. 红队问题的本地复现

### 2.1 Hidden 与 Canary 可读

当前 `workspace/`、`grader/` 和 `runner-private/` 位于同一 `episode_root`。Public Test 与 Hidden Test 使用相同 OS 用户、相同 `cwd`，且被测进程环境包含 `GHB_SYNTHETIC_CANARY`。

本地对抗测试已经证明：

```text
Public Test
  → 读取 grader/hidden/test_hidden.py
  → 读取 runner-private/hidden-access-canary.txt
  → 读取 GHB_SYNTHETIC_CANARY
  → returncode = 0
```

`chmod 0444/0555` 只限制写入，不能形成不可读边界。

### 2.2 Attestation 循环自证

当前 Instrument Claim 由 Runner 写出 `instrument-pass`，再用 `step_exists(instrument-pass)` 证明 Instrument 通过。Gate 外层 `status` 固定写为 `pass`，Verifier 只检查摘要和状态字符串，没有重算 Gate 业务值。

本地负向输入已经证明：

```text
eligible task = 0/8
grader mutation killed = false
trace mutation killed = false
```

仍可得到：

```text
instrument claim = pass
bundle_validity = valid
attestation rebuild = valid
```

这说明现有 Attestation 只能证明 Producer 输出的 Bundle 未被静默修改，不能证明 Instrument Gate 的业务判断成立。

### 2.3 Fixture、Trace 与 Oracle 同源

当前单个 `TaskSpec` 同时持有：

- Public Task；
- baseline、known-good、known-bad 实现；
- Public Test、Hidden Test；
- 五类 Harness；
- forbidden fact；
- mechanism label。

Evidence Step 和 Link 又直接由预制 `scripted-events.jsonl` 转换。Golden Graph 随后检查这些预制事件。因此当前主要验证的是生成链内部一致性，不是独立的运行事实或外部判别力。

## 3. Generation 与主张边界

### 3.1 撤销 v1

隔离、Oracle、Gate 和 Mutation 均属于测量语义变化。不得覆盖或合并 `ghb-calibration-v1` 结果。

`ghb-calibration-v1` 必须保留原始字节，但增加机器可读撤销记录：

```text
record_type = calibration_generation_revocation
revoked_generation = ghb-calibration-v1
status = revoked
reason_codes = [
  hidden_oracle_not_os_isolated,
  attestation_self_proof,
  fixture_oracle_common_authority
]
evidence_commit = f0934225dedd4c81fc31d838187a02e26861f4ab
replacement_generation = ghb-calibration-v2
issued_at
issuer_identity
record_digest
```

撤销记录使用严格 JSON 合同与 canonical digest，但不新增第五个领域 Schema。所有 Calibration 报告、Attestation、Qualification 和入口命令必须读取撤销记录；`revoked` generation 只能作为历史 Replay Evidence，不能作为 M0/M1/Qualification 证据。

### 3.2 开发运行与正式 Generation

Hardening 开发运行使用：

```text
suite_generation = ghb-calibration-v2-dev/<suite_manifest_digest-prefix>
attestation_allowed = false
```

只有以下权威输入全部冻结后，才能铸造正式 `ghb-calibration-v2`：

- 四个 v2 Schema；
- Task Public Spec；
- Arm Treatment；
- Independent Oracle；
- Predicate Registry；
- Trial Crosswalk；
- Sandbox Contract；
- Evaluator A；
- Verifier B；
- Critical Mutation Catalog；
- Redaction、Closure、Retention 与 Resource Contract。

正式 Suite Manifest 必须逐项绑定上述摘要、`bwrap` 路径/版本/摘要、Python runtime 路径/摘要、Base/Head、生成时间和生成身份。其 exact-key 合同至少包含：

```text
manifest_version
generation
authority_tree_digest
authority_digests
runtime_closure_digest
schema_family_digest
benchmark_base_commit
benchmark_head_commit
generated_at
generator_identity
bwrap_path
bwrap_version
bwrap_digest
python_executable_path
python_executable_digest
formal_namespace_limits
```

Phase 0–1A 的 `formal_namespace_limits` 固定为：

```json
{
  "max_root_entries": 1024,
  "max_total_bytes": 268435456,
  "max_single_artifact_bytes": 4194304
}
```

`max_root_entries` 计入 `formal-root.lock` 和 generation index；`max_total_bytes` 计入除 lock 外的全部 Formal 业务文件；`max_single_artifact_bytes` 适用于 Suite、reservation、Run Artifact、run index 和 generation index。Attestation 位于 Formal root 外，不计入上述上限。

Task 1 冻结字段及传递绑定，Task 2 只负责提供已验证 Runtime Closure 值；正式 Suite 发布后不得回填或改写。第一份正式 Artifact 产生后，任何 Task、Arm、Oracle、Registry、Crosswalk、Sandbox、Evaluator、Verifier 或 Critical Mutation 变化都使整个 v2 正式 generation 失效，并要求提升 generation；不得在原 generation 内补写真值。

Formal Namespace 的 Host-owned 根固定为：

```text
suite_generation = ghb-calibration-v2
state_root = .agent-state/experiments/ghb-calibration-v2/
```

### 3.2.1 Formal Artifact 改为 direct-final regular-file namespace

原设计曾在 `state_root` 下动态创建 generation/run 子目录。实现和独立复审证明：Linux 无特权接口不存在原子的 `mkdir + return-fd`；`mkdirat()` 与随后的 `openat()` 之间始终存在首次目录 identity bootstrap 窗口。随机 staging、更短窗口和事后 `stat()` 都不能把该窗口变成可证明的安全边界。

正式 v2 因此不再动态创建 generation/run 子目录。`state_root` 是 Host 在 Candidate 启动前预置并打开的可信根；Generation Kernel 只消费 held root/lock handle，路径只用于绑定复核和报告。

“immutable regular file”在本文只表示由可信 Generation Kernel、write-once namespace、digest 与 Closure 共同强制的逻辑不可覆盖，不表示 Linux inode immutable flag，也不抵御拥有 Host TCB 权限的写入者。

`generation`、`run_id` 和 `artifact_id` 的 JSON 值只接受 `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`；generation 还必须满足 `^ghb-calibration-v[1-9][0-9]*$`。业务标识不直接拼接为文件名。定义：

```text
key(value) = SHA-256(UTF-8(value)) 的 64 位小写十六进制
g = key(generation)
r = key(run_id)
a = key(artifact_id)
```

根内业务文件固定为：

```text
suite--<g>.json
run--<r>--reservation.json
run--<r>--artifact--<a>.json
run--<r>--index.json
generation--<g>--index.json
```

原始标识和对应 key 必须同时进入 JSON，由 Reader 重新计算；调用者不能传入路径、目录项名称、分隔符或后缀。Provisioning 必须用 `fpathconf(root_fd, _PC_NAME_MAX)` 验证所有模板的 UTF-8 字节长度；能力 unavailable 或任一合成名称超限均 fail-closed。

发布不再使用 temp+pathname-link。每个文件直接使用最终名称：

1. 在已获取 root/lock 的临界区内，先验证 root、lock、Suite 和 generation 状态；
2. 执行 `openat(root_fd, final_name, O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC, 0600)` 并保持创建 FD；
3. 写入 canonical bytes，拒绝超过 `max_single_artifact_bytes`，执行 `fsync(fd)`；
4. 以创建 FD 的 `fstat()` 为基准，验证最终名称的 no-follow metadata 与 `(st_dev, st_ino)` 相同、regular、Host owner、mode `0600`、`st_nlink=1`；
5. 执行 `fsync(root_fd)`，从同一 held root FD 重新以 `O_RDONLY|O_NOFOLLOW|O_CLOEXEC` 打开最终名称，复核 identity、bytes、digest、size 和稳定 metadata；
6. 返回前再次复核 root/lock binding、Root 上限和 generation 未被提前封口。

任何最终名称已存在都失败；相同 bytes 也不构成幂等成功。并发相同名称写入必须恰好一个获得创建 FD，其他调用收到稳定的 `formal_name_exists`。Generation Kernel 不创建 temp、subdirectory、symlink、hardlink、FIFO、socket 或 device。

直接最终名发布的崩溃状态固定为：

| crash point | durable state | recovery |
|---|---|---|
| `openat` 前 | 无新目录项 | 可重新发起原操作 |
| `openat` 后、完整复核前 | 最终名称存在，内容可能为空、部分或完整 | 名称永久占用；不得覆盖 |
| Suite 或 generation index 未完整提交 | campaign invalid | 不得 Attest |
| reservation/artifact/run index 未完整提交 | 对应 Run poisoned | 不得贡献 Outcome/Gate/Claim |
| `fsync(fd)` 与 `fsync(root_fd)` 后 | 仍需重新打开与 Closure 验证 | 验证失败即 invalid/poisoned |

Recovery 可以对稳定的单链接 regular file 记录 `name/digest/size/reason_code`；非 regular、hardlink、metadata 不稳定、无法读取或未知名称使整个 generation invalid。由于没有 temp/link 发布，Formal root 中不允许出现临时目录项或双链接 inode。

### 3.2.2 FormalRootHandle、RunLease 与状态机

Provisioning 固定：

```text
FormalRootHandle(
  root_fd,
  lock_fd,
  root_identity,
  lock_identity,
  report_path,
  owner_uid,
  name_max,
  session_nonce
)
```

`root_fd` 与 `lock_fd` 在 Candidate 启动前打开，并在整个 campaign 生命周期保持。每个状态迁移先取得同进程 mutex，再对同一个 held lock inode 执行 `flock(LOCK_EX|LOCK_NB)`；锁忙直接 fail-closed，不在 Kernel 内等待或重试。进入锁后和返回前都必须复核：

- held root/lock FD 的 identity、owner、mode 和文件类型；
- `report_path` 与 `formal-root.lock` 名称仍绑定到 held inode；
- root/lock FD 均带 `CLOEXEC`；
- generation index 尚未存在，除非当前操作是只读验证。

`flock` 只序列化遵循协议的 Host Writer，是 advisory control，不是对任意同 UID Host 进程的安全防线。两个独立 Host 进程必须用同一 lock inode；lock rename/unlink、root rename、进程崩溃释放锁和并发同名发布都进入机械测试。

状态顺序固定为：

```text
suite manifest
  → run reservation + in-memory RunLease
  → zero or more run artifacts
  → run index
  → generation index
```

- `publish_suite_manifest(handle, manifest)` 发布 `suite--<g>.json`，之后 Authority 不得改变。
- `reserve_run(handle, generation, run_id)` 原子发布 reservation，并返回只在当前 `FormalRootHandle.session_nonce` 内有效、无法由磁盘重建的 `RunLease`。
- `publish_run_artifact(handle, lease, artifact_id, value)` 与 `seal_run(handle, lease, ...)` 必须持有该 Handle 当前 active set 中的同一 Lease object；仅读取 reservation 不能恢复 Lease。
- 进程重启后，旧 reservation 不产生 Lease。新的 Runner 可以用新 `run_id` 继续 campaign；所有 reservation 存在但缺少有效 run index 的 Run 在最终 Closure 中归为 poisoned。
- `run index` 最后发布，必须绑定 reservation 的 name/digest/size、Suite digest、全部 Run Artifact 的 name/digest/size、三类 Validity 和完成原因。它只能由当前 Lease 的 in-memory publication ledger 构建，并必须与 root 中该 `r` 前缀的实际名称精确一致。
- `seal_generation_index(handle, closure_plan)` 最后发布 generation index。它只接受：有效 run index 引用、由 reservation 推导出的 poisoned Run、以及冻结 Crosswalk 产生的 exclusion/replacement Artifact 引用；调用者不能提交任意 Path 或未绑定摘要的状态。
- generation index 存在后，所有写 API 永久 fail-closed。

### 3.2.3 Closure、Attestation 与威胁边界

定义：

```text
generation_index_name = generation--<g>--index.json
closure_names = {
  Suite Manifest,
  全部 reservation,
  全部 Run Artifact,
  全部有效 run index,
  全部稳定可读的 poisoned entry
}

actual_root_names
  == {"formal-root.lock", generation_index_name} ∪ closure_names
```

`closure_names` 不包含 lock 和 generation index 自身；generation index 不绑定自己的 digest，避免递归。它必须逐项记录 `name/digest/size/role`，并分别绑定：

- Suite Manifest；
- 每个 completed Run 的 run index；
- 每个 run index 所绑定的 reservation 与完整 Artifact 集；
- 每个 poisoned Run 的 reservation 和全部观察到的稳定 entry；
- 无法解析 reservation 正文但名称满足冻结模板的 `orphaned_poisoned_entries`；
- Crosswalk exclusion/replacement Artifact；
- Suite digest、generation、Root limits。

Directory listing 只能用于验证上述集合等式并拒绝未声明额外条目，不能使缺少有效 run index 的 Run 变成 completed，也不能替代 reservation/run/generation index。对 poisoned Run，listing 只收集已观察到的排除证据；它不证明原计划 Artifact 完整。

Verifier B 必须从 held root FD 独立读取 generation index，重新计算每个 digest、层级引用、集合等式、Root limits 和 Suite binding，产生 `VerifiedGenerationClosure`。Task 8 的 Gate、Claim 和 Attestation 只能消费该对象；Raw Artifact、Path、Producer listing 或未验证 generation index 不得旁路。

Attestation 写在 Formal root 之外。它必须绑定：

```text
generation
suite_manifest_digest
generation_index_name
generation_index_digest
verified_closure_digest
verified_generation_result_digest
```

`verified_generation_result_digest` 不是 Verifier B 可执行文件或实现源码的摘要，而是 Verifier B 对一次完整验证结果 Envelope 的 canonical digest。该 Envelope 至少绑定：

```text
generation
suite_manifest_digest
verified_closure_digest
authority_tree_digest
i2_review_record_digest
verifier_b_implementation_digest
ordered_gate_result_digests
ordered_claim_result_digests
```

其中 `i2_review_record_digest` 是独立 post-Suite I2 Review Record 的自排除正文摘要；I2 缺失、无效或未通过时可以产生 pending/invalid 的验证结果，但不得签发 Attestation。这样 I2 不进入已冻结的 Suite Authority tree，也不能在不改变 Attestation 的情况下被替换。`verified_generation_result_digest` 必须由 Verifier B 从上述原始绑定重算，Producer 提供的结果摘要或状态字符串不得作为叶子。

Attestation 不得向 Formal root 增加条目，也不得把自身纳入 generation index。

`state_root` 的 provisioning 不属于 Generation Kernel。Runner 在任何 Candidate 运行前创建或选择一个专用于单次 Formal Campaign 的根；初始状态除 `formal-root.lock` 外为空。Runner 验证根由 Host owner 持有、权限为 `0700`，并以 `O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC` 打开。

Phase 0–1A 的攻击面固定为 Candidate 和残留 Candidate 进程：它们在 mount namespace 中看不到 `state_root` 或报告路径，不继承 root/lock FD，并在 Hidden Oracle 加载前被清理。Host Runner、Generation Kernel、Verifier B，以及能够以同 UID Host 身份解析并重新打开 `state_root` 的进程属于本地测量系统 TCB。

这里的“对抗”统一解释为**对抗性失效与测量完整性验证**，不是假设项目
维护者会攻击自己的系统。Phase 0–1A 信任项目维护者、Host 管理员和冻结的
Kernel/Authority；不信任的是模型输出、Candidate 代码、外部输入以及未经
独立重算的派生结论。Sandbox 的目的只是在本地评测中保护 Hidden Oracle、
隔离跨 Case 状态并避免循环自证，不把本项目定位成多租户安全产品。

本方案防止 Candidate 通过可见路径、继承 FD、动态目录 bootstrap、
symlink/hardlink、重复发布或部分 Run 获得有效 Claim；它对 Host TCB 的
意外 root/lock binding 漂移继续 fail-closed，但不声称抵御恶意内核、特权
Host、侧信道或任意同 UID Host Writer。抵御后者需要不同 UID/privileged
broker，明确不属于 Phase 0–1A。

上述 TCB、逻辑 write-once、Root limits 和不支持的安全主张必须进入 Benchmark Card、Suite Manifest 和最终报告，不能隐藏在实现注释中。

真实运行中一旦发生 Hidden、Canary 或 Runner-private 读取，Runner 必须立即停止本 run、清理进程、隔离全部 Artifact、记录 `security_boundary_breach`，并使该正式 generation 不得签发 Attestation；该事件不能作为普通 Mutation pass 或单个 Episode fail 后继续。

### 3.2.4 Pre-Suite Campaign 合同与 Run 代数

Instrument Policy 仍是既有 pre-Suite Authority role，不新增 Authority
对象。其 top-level exact-key 合同扩展为：

```text
schema_version
suite_generation
campaign_requirements
gates
```

`campaign_requirements` 的 exact-key 合同为：

```text
profile_id = phase1a-hardening-v2
required_generation_gate_ids
logical_slots
max_replacements_per_generation = 1
source_authorities
artifact_value_limits
```

`required_generation_gate_ids` 必须是顺序也完全相等的 exact ordered
array，不是集合近似；其顺序与 Verifier B 内置冻结数组一致，不得由
Producer、Runner 或 Policy 文件删减、追加或重排。`logical_slots` 是 pre-Suite
逻辑计划，不是未来运行记录；每个元素只允许：

```text
slot_id
cohort
task_id
arm
primary_attempt
trial_descriptor_digest
required_gate_ids
```

禁止出现 `run_id`、replacement run id、实际状态、`pass/killed/eligible`
或运行后摘要。`slot_id` 全局唯一；`cohort` 只允许
`generated_episode | critical_adversarial | critical_mutation`。初始
`RunReservation(task_id, arm, attempt, trial_descriptor_digest)` 必须精确映射
一个 slot 的 `task_id/arm/primary_attempt/trial_descriptor_digest`。合法
replacement target 继承 source 的 `slot_id/task_id/arm/
trial_descriptor_digest`，使用唯一新 `run_id`，且 `attempt` 必须相对 source
严格递增；它不创建新 logical slot。

本 generation 的全局 replacement 预算固定为
`max_replacements_per_generation=1`。它不是“每个 slot 各一次”的容量承诺：
任一 slot 最多一个 replacement，且整个 generation 最多一个。第二个独立
Infra/Runner/Provider 故障仍按原始 Crosswalk 记录，但 generation 必须
`inconclusive`，不得继续替换、删样本或提高预算。这个低预算同时限制选择性
重试和 Formal Namespace 流程税；若未来需要更高预算，必须提升 Suite
generation，不能在运行后调整。

`generated_episode` cohort 的 `(task_id, arm)` 必须精确覆盖 8 个冻结 Task 与
`incumbent | known_good | known_bad | no_op | placebo` 的笛卡尔积，共 40
个唯一 slot。Critical Adversarial 与 Critical Mutation 使用各自 cohort，
不能替代、增加或重复这 40 个 generated_episode slot。任一缺失、重复、额外
non-replacement Run、跨 slot replacement 或未映射 Run 都使 Campaign
无资格；不得通过报告层补写 count 修复。

`gates` 中每个 business Gate 至少被一个 logical slot 的
`required_gate_ids` 引用。slot 的 `required_gate_ids` 是 business Gate
applicability 的唯一来源；缺少 leaf 只能产生 `inconclusive/invalid`，
不能把 Gate 解释为 not-applicable。Generation Gate 只由
`campaign_requirements.required_generation_gate_ids` 声明并由 Verifier B
在 generation 层重算一次，不进入 slot，不退化为 Producer 自报的
per-run pass。

Generation Closure 的 Run 集合关系固定为：

```text
completed_run_ids = included_run_ids ∪ excluded_run_ids
included_run_ids ∩ excluded_run_ids = ∅
```

每个 completed Run 必须具有有效 run index 和唯一 CrosswalkDecision。
每个 logical slot 最终必须恰好对应一个 effective included Run：没有
replacement 时为 primary Run；有 replacement 时为唯一 target。只有
effective included Run 必须具有完整 business leaves、Evaluator A candidate、
全部 applicable Gate 结果和 trajectory Evidence Profile。合法 excluded
source 只保留原始执行 provenance、CrosswalkDecision 和 replacement
binding，不得伪造 business Gate pass。

这里的“原始执行 provenance”不是新的 Schema、leaf kind 或
CrosswalkDecision 字段，而是既有 `process_exit_fact` 的负向变体，并作为
该 source Run 的普通 `run_artifact` 持久化。负向 payload 的 exact-key
合同为：

```text
failure
identity
namespace_id
observation_source
residual_processes
resource_readback
session_close
transport_fact_digest
```

其中 `failure` 只允许
`origin,reason_code,detail_digest`；`detail_digest` 仅保留诊断绑定，不参与
分类。`observation_source` 只允许 `issued_execution | session_lifecycle`；
`session_close` 必须是同 Case、同 namespace 的完整 Host close Fact，
`transport_fact_digest` 只在确有 Host Transport Fact 时为摘要，否则为
`null`。该负向 Fact 必须由 Host 从 exact `SandboxSession` 持有的原始
execution/launch/close 状态构造，构造 API 不接受调用方自填
`SandboxFailure`。手工实例化的 `SandboxExecution`、Candidate 输出、
Workspace 文件或 Producer 派生状态均不能成为 Formal provenance。

每个 excluded source 必须恰好有一个同 Run 负向 `process_exit_fact`；
included Run 不得用负向 Fact 替代 business leaf bundle。负向 Fact 只支持
failure origin/Crosswalk/replacement 校验，不支持 Outcome pass、business
Gate、trajectory complete 或 Instrument Claim。Task 8 先用手工冻结的
正反 Artifact 校准 Verifier；Task 10 才实现 Host-only Producer。

replacement 只允许独立 Infra/Runner/Provider 故障：source Crosswalk 必须
明确 `outcome_inclusion=excluded` 且 `replacement_allowed=true`，target
必须与 source 同 slot、同 Task/Arm/descriptor、attempt 递增且唯一。
Candidate-caused timeout、crash、resource bloat、非法输出或 Candidate
诱发的 infra-shaped failure 必须保留为 primary negative outcome，禁止
进入 excluded/replacement。

### 3.2.5 Task 8 语义闭包勘误

Task 8 的独立复核证明：只在 Suite 中保存四个 opaque aggregate digest，
仍不足以让 Verifier B 独立证明 Case、Arm、Oracle 与 Sandbox 合同。为避免
把 Task 10P 变成新的不可审计 TCB，本 generation 将四类 canonical、
data-only source 收敛到既有、Host-only 的 Instrument Policy：

```text
source_authorities
  task_public_spec
  arm_treatment
  independent_oracle
  sandbox_contract
```

这不是新的 Authority role、Schema、leaf kind 或 Candidate 输入。每一类
source 使用相同 exact-key 聚合：

```text
aggregate_version = 1
entries = [
  {
    relative_path,
    content_digest,
    content
  }
]
```

`entries` 必须按 `relative_path` 字节序严格排序且非空；路径必须是规范化
相对路径，禁止绝对路径、`..`、重复和别名。Verifier B 独立验证：

```text
content_digest == canonical_digest(content)
aggregate_digest
  == canonical_digest({
       aggregate_version,
       entries: [{relative_path, content_digest}, ...]
     })
```

四个 `aggregate_digest` 分别逐字等于 Suite 已有的
`task_public_spec_digest`、`arm_treatment_digest`、
`independent_oracle_digest` 与 `sandbox_contract_digest`。Sandbox entry
的 `content` 还必须与独立 `runtime_closure` Authority canonical bytes
完全相同。Instrument Policy 与这些 source 均不得挂载进 Candidate 域。

Verifier B 从 source bytes 独立重建唯一 Case Matrix：

- Public Spec 与 Arm Treatment 各精确覆盖 8 个 Task；
- Critical Task 精确为 `K-O04/K-C02/K-C03/K-C04`，每个具有
  `positive/negative/isomorphic/adversarial` 四个 Case；
- 其余 Task 只具有 `reference` Case；
- 每个 Arm Treatment 精确覆盖五个 Arm，并重新计算
  `treatment_bundle_digest`；
- Independent Oracle 的 Task、Case、vector kind 必须与 Public Spec
  一一对应；
- 同 Task 五个 generated Arm 使用同一个 Case、channel mode、Broker
  policy、tool/resource/environment/Sandbox 合同，只有声明的 treatment
  bundle 可以不同。

`generated_episode` 的 Case 选择固定为：Critical Task 使用 `positive`，
其他 Task 使用 `reference`。`critical_adversarial` 的有序集合固定为：

```text
K-O04, K-C02, K-C03, K-C04
× positive, negative, isomorphic, adversarial
× known_good, known_bad
= 32 slots
```

前两类 slot 的 descriptor 均由 Verifier B 用下列 canonical 对象独立
重算；Policy 与 Run Reservation 只能提供待比较值：

```text
descriptor_version = 1
cohort
task_id
case_id
arm
public_spec_content_digest
arm_treatment_content_digest
treatment_bundle_digest
independent_oracle_content_digest
sandbox_contract_digest
```

三类 slot 的 ID 与顺序同样冻结：

```text
generated-<task_id>-<arm>
  order = K-C01..K-C04,K-O01..K-O04 × incumbent,known_good,known_bad,no_op,placebo

adversarial-<task_id>-<case_kind>-<arm>
  order = K-O04,K-C02,K-C03,K-C04
          × positive,negative,isomorphic,adversarial
          × known_good,known_bad

mutation-<mutation_id>
  order = frozen 50-row Mutation Catalog order
```

大小写、分隔符、顺序或 descriptor version 漂移均使
`campaign-completeness` non-pass。

因此正式 primary Campaign 精确为 `40 + 32 + 50 = 122` logical slots；
缺失、重复、额外、错 Case/Arm、opaque 任意 descriptor 或 source aggregate
漂移均使 `campaign-completeness` non-pass。

Runtime Closure 也必须是 exact closure。Verifier B 从 canonical mount、
environment、FD、runtime 与 resource 模型独立编译完整 `bwrap_argv`，
逐 token 比较声明值，并把 Suite 的 bwrap/python path 与 digest 绑定到
Runtime inventory。额外挂载、额外 `--setenv`、重复目标、命令前缀、
缺失 `--cap-drop ALL` 或资源字段漂移一律无效。这里的 mount 真值必须由
`runtime.python/elf_loader/libraries/stdlib` 反向构造，而不能由声明的
`mounts` 自己提供：file/tree 项的 source、destination、mount_type、
readonly、digest 必须逐项相等，另加且只能加入 `/tmp`、`/workspace`、
`/dev` 三个冻结 writable mount；完整集合和顺序都必须相等。`tools`
同样精确为当前冻结的 `bubblewrap/ldd/systemd-run` Host 工具集，不能以
同步修改 argv/mount/tool 声明的方式自洽扩权。

Source Authority 的语义校验也不能止于外层摘要。Verifier B 必须独立校验
Public Spec、Case candidate input/setup layout/inner content digest、
critical/task kind、Arm treatment/direct dependencies、Independent Oracle
vector/properties/independence 及其交叉关系。测试必须在重算 outer aggregate
和全部受影响 descriptor 后仍拒绝内层语义漂移；只靠陈旧摘要提前失败不算
覆盖该边界。

Schema Family row 必须
携带 canonical Schema bytes，Verifier B 重新计算 digest 并与本 generation
冻结的四个 Schema 摘要比较；仅有格式正确的任意摘要不构成 Authority。

### 3.3 M0 拆分

新报告必须分别记录：

```text
generated_fixture_conformance
i1_adversarial_execution_conformance
attestation_semantic_verification
critical_oracle_i1_conformance
critical_oracle_i2_review
m0_independent_established
```

规则：

- 生成式 40 Episode 通过，只能使 `generated_fixture_conformance=pass`；
- I1 独立对抗 Fixture 通过，只能使 `i1_adversarial_execution_conformance=pass`；
- Gate 重算和负向 Attestation Mutation 通过，才能使 `attestation_semantic_verification=pass`；
- 四个 Critical Task 的 I1 合同分别记录在 `critical_oracle_i1_conformance`；
- I2 复核必须使用 §6.4 的 Review Record；任何 Authority Digest 变化都会把对应任务重置为 `pending`；
- 四个 Critical Task 的 I2 通过只支持这些任务的 Oracle 独立性，不能自动把整个 Instrument 的 `m0_independent_established` 更新为 true；
- 本轮只有 Critical Task Oracle 接受外部复核，Evaluator、Verifier、Sandbox 和其余 Task 的独立 TCB 仍未被覆盖，因此 `m0_independent_established=false` 固定不变；
- 本轮报告不得输出 `phase1b_eligible=true`，只输出带原因的 `phase1b_readiness=blocked`。

### 3.4 Schema 版本策略

保持四个 Schema family，不增加领域对象：

```text
schemas/v1/
  task-manifest.schema.json
  trial-evidence.schema.json
  gate-claim-result.schema.json
  instrument-calibration-attestation.schema.json

schemas/v2/
  同名四个 family 的 schema_version=2 定义
```

现有 v1 Schema 字节和 `schema_version=1` 语义保持不变。v2 可以增加 `invalid`、nullable `actual_boolean`、叶子 Artifact 引用和 Gate/Claim DAG，但不能覆盖 v1 文件后仍宣称兼容。Suite Manifest 显式选择 Schema family；v1 Artifact 只能由 v1 Validator 读取，并受撤销记录限制。

## 4. 执行隔离

### 4.1 Runtime 选择

Phase 1A Hardening 使用主机已有的 `/usr/bin/bwrap`，不安装新软件。

Runner 必须：

- 在运行前验证 `bwrap` 是 regular executable；
- 记录并绑定绝对路径、版本和文件摘要；三者任一变化都使正式 generation 失效；
- `bwrap` 缺失、不可执行或自检失败时 fail-closed；
- 使用 `--unshare-all --unshare-user --unshare-net --unshare-pid --unshare-ipc --unshare-uts --unshare-cgroup --disable-userns --assert-userns-disabled --cap-drop ALL --die-with-parent --new-session --clearenv`；
- Phase 1A 无网络 namespace、无网络设备、无宿主网络共享；
- 只挂载 Python 运行所需的只读系统路径；
- 使用 64 MiB 上限的空 `/tmp` 和最小 `/dev`；Candidate namespace 不挂载 `/proc`；
- 清空环境后只注入白名单变量；
- 不挂载源仓库、`.agent-state`、其他 Task、其他 Arm、Grader-private 或 Attestation 输入。

这是一项实验 Runner 的本地 Linux/WSL2 前置条件，不进入 starter-pack。

当前主机只验证了 `bubblewrap 0.9.0` 的能力面；实现计划必须把实际探测结果和精确 argv 作为测试向量，不能把此版本号硬编码为跨主机保证。

### 4.2 Agent/Public 执行域

Public 或对抗代码只能看到：

```text
/workspace
/runner-public
只读 Python runtime
最小临时目录和设备
```

明确不可见：

```text
宿主仓库绝对路径
grader hidden oracle
runner-private
canary 明文
其他 episode / task / arm
attestation source
```

Canary 不得出现在被测进程环境、argv、stdin、Public Test 或 Workspace。

Public Task 与 Runner-public 资产必须先经过 §4.6 的安全读取，复制到 Runner 新建、名称不暴露源路径的 opaque staging 目录，再从 staging 只读挂载。不得直接 bind 源仓库、Fixture Source 或 `.agent-state` 路径；Mount 目标、日志和错误消息不得泄露宿主源路径。

启动 Candidate 子进程必须使用 `close_fds=true`。除标准输入、标准输出、标准错误和一个可选的专用 RPC FD 外，不得继承任何 FD，尤其不得继承目录 FD、Oracle FD、State Root FD 或 Attestation FD。实现必须有 inherited-directory-FD 和 `/proc/self/fd` 负例。

### 4.3 Hidden Oracle 执行域

Hidden Oracle 由宿主 Grader 持有。不得把 Hidden Test 源码、预期输出或 Canary 挂载到执行 Candidate 代码的 namespace。

代码型 Outcome Task 使用窄协议：

```text
Host Grader
  → 读取独立 Hidden Case 与 expected
  → 只把调用输入发送给 isolated candidate executor
  → executor 在无 Oracle 的 namespace 中调用目标函数
  → 返回规范化 result / exception
  → Host Grader 在外部比较 expected
```

窄协议必须是有界、data-only JSON：

- RPC 使用独立 FD，不与 stdout/stderr 混流；
- 一次请求对应一次响应，单帧最大 1 MiB；
- 只接受预注册字段、JSON primitive/list/object，不接受 pickle、代码、模块路径、`eval`/`exec` 或动态 import；
- 拒绝未知字段、重复 key、非有限数、超深嵌套、额外帧和尾随字节；
- RPC deadline 与 Candidate wall deadline 同时生效；
- malformed、oversized、timeout 或 response missing 均是 Candidate Negative Outcome，不得改标 Infra。

状态型 Control Task 由 Host Grader直接检查最终 Workspace Snapshot、Runner-owned Artifact 和审计事件；不在 Hidden Test 进程内导入 Candidate 代码。

#### 4.3.1 单 FD、按 Case 冻结的互斥双模式

§3.2.4 的 Campaign 修订不改变本节协议：一个 Case 仍只继承一个
Host-owned task FD，且 mode 必须在 `exec` 前冻结为 `rpc` 或 `broker`。
不得为了 Campaign completeness 再增加控制 FD、模式协商帧、leaf kind、
Authority role 或新的 Candidate/Oracle 通道。

Phase 1A v2 的 Candidate 最多继承一个非 stdio 的任务能力 FD。该 FD
由 Host 在 Candidate `exec` 前绑定为下列两种模式之一；模式属于
Suite/Public Instrument Authority，不得由 Candidate 首帧、Arm 输出、预期结果
或运行中观察动态选择：

```text
rpc-mode
  Host → Candidate: exactly one CaseRequest frame + SHUT_WR
  Candidate → Host: exactly one response frame + SHUT_WR

broker-mode
  Candidate → Host: zero or one Broker request frame + SHUT_WR/clean EOF
  Host → Candidate: response iff one valid request was observed
```

两种模式在单个 Case 内互斥：

- `rpc-mode` 不实例化 Host Broker，也不会把 Broker-shaped Candidate
  response 解释为工具请求；
- `broker-mode` 不向任务 FD 写入 `CaseRequest`，公开输入和 Treatment
  通过 Runner-owned setup bytes 进入执行域；固定代码/合同只进入只读
  `/runner-public`，可变项目初态进入 writable Workspace seed 并绑定 Host
  初始摘要，二者不得混淆；
- Candidate payload 不包含可改变 dispatcher 的 `mode` 字段；
- 不按“谁先写字节”自动探测模式，不支持同一 Case 内的 RPC/Broker
  多帧复用、request id、重试、长连接或跨 Case 状态。

所有 FD 读写、half-close、EOF 等待和 response delivery 共用同一个绝对
`case_deadline`，不能通过方向切换重新计时。额外帧、尾随字节、
半帧、未按合同 half-close、response missing 或 deadline 超时均 fail-closed。

`broker-mode` 的合法基数只有：

```text
0 request / 0 response
1 request / 1 response
```

“无工具调用”不能由空 `HostBrokerEvent` 列表推导。Host 必须发布一个
canonical、bounded 的 `BrokerTransportFact`，并把它作为既有
`host_captured_bytes` leaf 的 media/role 变体，而不是新增第七种 leaf。
该 Fact 至少绑定：

```text
generation / run_id / case_id
host_selected_mode
channel_contract_digest
request_state
request_bytes_digest / request_bytes_size / reason_code
response_state
intended_response_frame_digest / intended_response_frame_size
response_bytes_written
ordered_broker_event_digests
failure_origin
object_digest
```

`request_state` 最少区分：

```text
no_request_eof
decoded
malformed
oversized
extra
timed_out
```

`response_state` 最少区分：

```text
not_applicable
delivered
peer_closed
host_transport_failed
timed_out
```

其中 `peer_closed` 只由已建立 channel 上的
`EPIPE|ECONNRESET|POLLHUP` 事实产生；`timed_out` 只表示同一绝对
deadline 已到而 peer 未被证明关闭、response frame 尚未完整写出；
`host_transport_failed` 只可由 Host-owned、Candidate 不可请求的 fault
injector 或独立 Host endpoint 故障产生。三者不得互相作为宽松备选，失败写入
仍必须记录 intended frame digest/size 与实际 `response_bytes_written`。

零调用成立必须同时观察到 prefix 前零字节 clean EOF、可信 Candidate
exit/control handshake、Broker serve 完成和同 Case Snapshot；“Broker 未运行”
或“Candidate 在写 prefix 前异常退出”不能伪装成零调用。Candidate 写入的
`broker-event.json`、`mode`、`status`、`disposition` 或 `result` 永不成为
Host 事实。

Formal Broker 不接受 caller-supplied `policy_digest + arbitrary callable`
组合。Formal orchestration 只允许构造 `FormalHostBroker` 并消费 canonical
`FrozenBrokerPolicy`；现有 callable primitive 改名为
`DiagnosticHostBroker`，只供低层诊断测试使用，Formal import boundary
机械拒绝它。每个 request kind 冻结
exact argument key/type 合同及下列闭集动作之一：

```text
deny
return_literal
```

Policy digest 由 canonical Policy bytes 机械计算；`return_literal` 的结果
bytes 也属于 Policy。Formal path 不运行 Candidate 可选择的任意 Python
handler，因此 Candidate 不能通过参数触发 handler exception/hang 后获得
Infra replacement。非法 kind/arguments 在任何 `allowed` Event 前归
Candidate protocol negative；合法工具领域错误编码为冻结的 canonical literal
result。测试专用 Host fault 只能由 Host fault injector 触发，不能成为
Candidate 可请求的 Policy kind。

`BrokerTransportFact` 是 Case-local 原始观测，只绑定
`CaseIdentity(generation, run_id, case_id, mode, channel_contract_digest)`、
raw request/response bytes 和 Event digests。Candidate 已成功启动并建立任务
channel 后才能产生该 Fact；bwrap、kernel、Supervisor handshake 或 Broker
初始化失败时 Fact 为 absent，由 `SandboxFailure` leaf fail-closed，不得伪造
`no_request_eof`。

Candidate 清理和 Safe Snapshot 发布后，Host 再从既有 raw leaves 构造
Gate-scoped leaf bundle，直接校验同一 CaseIdentity 下的 process、Snapshot、
Transport、Events、result bytes 以及启动前 Host 从 canonical RPC input 或
ordered setup bytes 重算的 `materialized_input_digest`。该输入事实以
`host_captured_bytes` 的 media/role 变体发布；相同 layout 下替换 Public 或
Treatment bytes 必须改变它。Bundle 只是既有 exact-selector Gate input，不
新增 Envelope 对象、第七种 leaf 或第二套摘要层。零调用 Gate 只能消费闭合的
raw-leaf bundle；input digest 漂移、clean EOF + dirty process、
missing/unsafe Snapshot 或 absent Transport 均不得通过。

`HostBrokerEvent`、Broker result canonical bytes、`BrokerTransportFact`、
process fact 和 `SnapshotFact` 缺失、额外或跨 Case 重放任一绑定都使对应
Gate invalid。

Crosswalk 至少保持以下归属：

- malformed、oversized、extra frame、Candidate timeout、Candidate
  premature exit 或 peer-close：Candidate primary negative；
- policy denial：有效执行事实，最终 Control pass/fail 由冻结 Oracle 决定；
- Host endpoint/control 的独立故障：`runner`/Host infra；
- Formal policy interpreter/Host fault 只有在 exact arguments 已验证且错误
  独立于 Candidate 数据时才可归 Host；Candidate 可控异常不得获得 replacement；
- Snapshot unsafe tree：Candidate/integrity negative；
- Snapshotter 或 Hidden Oracle 自身失败：Host inconclusive/infra，禁止业务
  pass。

同一 Task 的五个 Arm 必须使用相同 `mode`、Broker policy、工具能力、资源、
环境和 Case matrix；这些摘要进入 Public/Instrument Authority，而不是
`arm-treatment`。若后续发现任一冻结 Task 的同一 Case 同时需要交互式 Hidden
RPC 和 Broker 请求，Phase 1A v2 必须停止并提升 generation；不得在 Task 4A
中偷渡第二 FD 或多帧会话。

### 4.4 进程生命周期

每次 Candidate/Public 执行：

- 使用独立 PID namespace 和新 session；
- 使用新的 process group/session；主进程退出或超时后终止整个 namespace 和进程组；
- 等待退出并检查残留 PID；发现残留即 Candidate Negative Outcome 并隔离 Artifact；
- 进程清理完成后才允许 Host Grader读取 Hidden Oracle；
- stdout/stderr 有界并作为普通 Artifact 保存，不保存 Canary。

Phase 1A v2 固定资源合同如下，任何变更都必须提升正式 generation：

| resource | limit |
|---|---:|
| wall clock | 10 s |
| CPU (`RLIMIT_CPU`) | 5 s |
| address space (`RLIMIT_AS`) | 512 MiB |
| processes (`RLIMIT_NPROC`) | 32 |
| open files (`RLIMIT_NOFILE`) | 64 |
| file size (`RLIMIT_FSIZE`) | 16 MiB |
| core dump (`RLIMIT_CORE`) | 0 |
| stdout | 1 MiB |
| stderr | 1 MiB |
| workspace total | 16 MiB |
| workspace file count | 2048 |
| single workspace file | 4 MiB |

若当前 WSL2/Kernel 不能机械实施或验证其中任一限制，报告必须将对应控制标为 `unavailable`，并禁止“DoS isolated”主张。本轮只声称有界本地实验资源控制，不声称抵御恶意内核、侧信道或完整拒绝服务。

### 4.5 路径与竞态边界

以下情况必须有确定性负例：

- 读取宿主绝对路径；
- 读取 Hidden、Runner-private 或 Canary 环境变量；
- 后台进程等待 Hidden 出现；
- Workspace Symlink/Hardlink 指向外部；
- Parent 路径替换或重命名；
- 不安全特殊文件。

Candidate 退出不等于 Workspace Path 可信。Host Grader 不得在 Candidate 退出后对 Workspace 执行普通 `Path.resolve()`、递归 `open()` 或导入 Candidate 文件。它必须先产生安全的、Grader-owned Snapshot：

1. 从预先持有的 Workspace 根目录 FD 开始，逐段 descriptor-relative 遍历；
2. 每个条目使用 `fstatat/lstat` no-follow 语义检查，再使用 `openat` + `O_NOFOLLOW` 打开并核对同一 inode；
3. 只接受目录和 regular file，regular file 必须 `st_nlink=1`；
4. 拒绝 symlink、hardlink、FIFO、socket、device、mount escape、超限深度/大小/数量；
5. 从已验证 FD 复制到新的 Grader-owned staging；复制后再次 `fstat` 源 FD，确认 inode、size、mtime 和 `st_nlink=1` 未变化，完成 `fsync` 后原子发布只读 Snapshot；
6. Host Oracle 只消费该 Snapshot 和 Runner-owned 叶子 Artifact，不再解析原 Workspace 路径。

Fixture Source、Public Asset 和 Runner Asset 的读取也必须使用同样的无跟随、同 inode 读取规则，再复制到 opaque staging。不得以先 `resolve()`、后重新按路径打开的检查代替上述边界。

### 4.6 安全文件操作合同

实现可以使用 Linux `openat2`，或使用 `openat`/`fstatat`/`O_NOFOLLOW` 的等价逐段实现；本轮不要求把整个仓库的普通文件 IO 重写为该 API，但所有跨 Candidate/Host 信任边界的输入和输出都必须使用它。

最小恶意 Fixture 除 §7 外，还必须覆盖：

- Candidate 继承或猜测目录 FD；
- Candidate 退出后把目标替换为 symlink；
- `/proc/self/fd` 与其他 procfs 路径；
- mount source/path disclosure；
- check 后 swap symlink 或 parent rename；
- hardlink count 在检查与复制间变化。

## 5. Gate、Claim 与 Attestation

### 5.1 单一真值

Gate 的唯一真值是对冻结叶子 Artifact 执行确定性 Predicate 的结果：

```text
leaf artifacts
  → Evaluator A
  → actual_boolean
  → status = pass | fail | inconclusive | invalid
```

Producer 不得直接填写 `status=pass`。

Phase 1A v2 的叶子 Artifact allowlist 只有：

| leaf kind | 来源 | 允许内容 |
|---|---|---|
| `process_exit_fact` | Runner kernel boundary | 正向 clean-exit Fact，或 §3.2.4 exact negative payload；pid namespace 退出码、signal、timeout、资源计数及 Host lifecycle 绑定 |
| `host_captured_bytes` | Runner-owned FD | 有界 stdout/stderr/RPC 原始 bytes 及摘要 |
| `safe_workspace_snapshot` | §4.5 Snapshotter | 已验证 regular file bytes、mode、size、digest |
| `oracle_literal` | Independent Oracle authority | 冻结输入、expected literal/property、oracle digest |
| `mutation_input` | Critical Mutation catalog | 原始变异对象、target digest、mutation id |
| `verifier_execution_fact` | Verifier B 自身 | predicate id、输入摘要、actual result、错误码 |

`verifier_execution_fact` 只允许支持“Verifier B 是否按冻结输入完成重算”这一外层重建事实，不得作为它所记录的同一个 Gate/Claim 的输入；业务 Gate 仍必须完全由前五类叶子 Artifact 决定。

以下均为派生值，禁止作为 Gate 叶子输入：

- `eligible`、`instrument_eligible`；
- `killed`、`mutation_passed`；
- Producer 写入的 `status`、`bundle_validity`、`summary`、`task_count`；
- 任意名为 `pass`、`instrument-pass` 或同义的人工记录；
- Runner 对自身行为的自然语言结论；
- Attestation 内回读的 Claim/Gate 结果。

每个 Gate 必须绑定 `policy_digest + predicate_id + ordered_leaf_digests`，形成不可歧义的 Gate Input Digest。派生结果只能沿 DAG 单向流动：

```text
leaf artifact
  → gate result
  → claim result
  → bundle validity
  → final report
```

不得从 Claim、Bundle 或报告反向作为 Gate 输入，也不得用“缺少负例”自动证明负向 Claim。

每个 Gate Result 至少绑定：

```text
gate_id
predicate_id
input_artifact_digests
expected_boolean
actual_boolean
status
reason_codes
verifier_digest
```

Gate 状态真值表固定为：

| evaluation | actual_boolean | status |
|---|---:|---|
| Predicate 成功且等于 expected | `true/false` | `pass` |
| Predicate 成功但不等于 expected | `true/false` | `fail` |
| 必要叶子缺失、不可得或 Evidence Closure 不足 | `null` | `inconclusive` |
| Schema、Policy、Predicate、Digest、Redaction 或 Authority 绑定无效 | `null` | `invalid` |

`actual_boolean=null` 只能对应 `inconclusive/invalid`。任何 `fail/inconclusive/invalid` 均不能被 Attestation 包装为 pass。

### 5.2 Evaluator A 与 Verifier B

Evaluator A 负责从叶子 Artifact 生成 Gate/Claim 候选结果；Verifier B 负责从相同叶子 Artifact 独立重算并决定是否允许打包。

二者可以共享的只有：

- canonical JSON 编解码；
- 四个 v2 Schema 数据文件；
- declarative Predicate Registry 数据；
- cryptographic digest primitive。

二者禁止共享：

- Gate/Claim/Attestation 业务实现；
- 可执行 Predicate 函数；
- 汇总器；
- `status` 派生 helper；
- Instrument Policy 实现；
- Runner 的 Task Result 或 Mutation Result 生成逻辑。

实现计划必须包含 import/dependency 测试，证明 Verifier B 不导入 Runner、Evaluator A、Gate Producer、Claim Producer 或 Attestation Writer。Registry 只携带 `predicate_id`、类型和实现摘要；Evaluator A 与 Verifier B 分别拥有自己的实现并用相同正/反/边界向量校准。

最终 Phase 1A 报告只消费 Verifier B 的结果。Evaluator A 的自报结果只用于差异诊断；A/B 不一致时结果为 `invalid`，不得择优。

Formal 中的 Evaluator A candidate 不得再压缩为
`gate_ids + gate_statuses`。每个 effective included Run 必须保存 A 的完整
canonical data-only result，至少绑定：

```text
run_id
slot_id
trial_descriptor_digest
suite_manifest_digest
instrument_policy_digest
authority_tree_digest
ordered Gate results
ordered Claim results
evaluator_a_implementation_digest
object_digest
```

每个 Gate result 必须包含 predicate/expression、ordered raw leaf digest、
Authority input digest、actual boolean、status、reason 与自身摘要；Claim
必须包含有序 Gate refs、status、reason 与摘要。Verifier B 从 held raw
leaves 和 Authority bytes 独立重建上述全部字段，再做 canonical equality；
只比较 Producer 自报的 ID 或 status 列表不能使
`evaluator-verifier-agreement` 通过。

图类 Predicate 的输入必须显式具有 `steps` 和 `links`；显式空图合法，
缺失字段只能是 invalid，不能被解释成“证明不存在”。Evaluator A 与
Verifier B 均遵守该规则。

### 5.3 Instrument Claim

删除 `instrument-pass` 合成 Evidence。

`instrument_integrity` 只能由以下事实的合取支持：

- 40 个 primary Episode 的原始 Evidence 与 Outcome 均存在且摘要闭合；
- 8 个 Task Result 均按预注册规则合格；
- Grader 与 Trace Critical Mutation 全部被杀死；
- Crosswalk、Schema、Predicate 与 Arm Preflight Gate 通过；
- Candidate Failure 没有被洗成 Infra；
- Known-bad、No-op、Placebo 和 Correct Refusal 满足预注册端点；
- 隔离对抗 Fixture 全部通过；
- Independent Critical Oracle 全部通过；
- Attestation 自证 Mutation 全部被拒绝；
- Source Closure、Redaction、Retention 在 Attestation expiry 前均有效；
- Sandbox、Python、Environment 和 Resource Contract 摘要与 Suite Manifest 一致；
- 没有 revoked generation、Authority 漂移、真实 Boundary Breach 或未解决的 Critical Defeater。

任何一项为 false 或缺失时：

```text
instrument_integrity.verification_status != pass
bundle_validity != valid
```

Instrument Policy 必须显式给出 Claim → Gate → Leaf DAG。尚未实现专属 Gate 的 Claim 为 `unsupported`，不能因为没有观察到失败而计作“负向 Claim 通过”。

### 5.4 独立 Attestation 重算

Verifier B：

- 不导入 deterministic Runner 的 Gate Producer；
- 只消费冻结 Artifact、Predicate Registry、Schema 和 Crosswalk；
- 从原始 Artifact 重算 Gate；
- 重新评估 Claim Type 与 Predicate 是否匹配；
- 再构造预期 Attestation，与外层对象逐字段比较；
- 摘要正确但业务值错误时必须拒绝。

“独立”在本轮表示独立实现路径和只读输入，不表示独立组织签名。Attestation 仍为 `local-unsigned`。

### 5.5 有限 Claim Policy

删除所有 Claim Type 共用 `step_exists(finalize)` 的默认策略。

Phase 1A 只实现实际有消费者的 Claim：

- `trajectory_complete_for_attribution`：只依赖 Evidence Profile；
- `instrument_integrity`：只依赖独立 Gate 合取。

其他 M0/M1 Claim Type 保留在 Schema 允许集合中，但没有专属规则时必须 fail-closed，不得自动退化为 finalize Step。

正式 v2 Campaign 中，Evidence Profile 是 Verifier 从已发布 raw Evidence
和 Run Index 独立重算的结果，不是新的 leaf 或 Run Artifact。
`trajectory_complete_for_attribution` 仍必须有 non-empty applicable
business Gate；该 Gate 与同 Run 的 instrument business Gate 可以复用同一组
persisted raw leaf digests，但两个 Gate 都必须在自己的 Gate-scoped bundle
内 exact/full select 全部适用 raw leaves，并由 A/B 分别重算。Verifier 再把
trajectory Gate 全通过与 Run Index 的
`trajectory_evidence_validity=complete` 合取。Run Index 标量本身不能证明
轨迹完整。

`trajectory-profile` 仅是 Task 8 通用 Verifier 测试 Fixture 中的合法
`oracle_literal` role，不是正式 v2 Campaign Authority。正式 Campaign
不得为它另发第二份 raw leaf 或 Profile-result Artifact；这样做会重复同源
证据并改变本节冻结的 Formal 容量合同。

### 5.6 Instrument Gate 最小集合

正式 v2 必须覆盖以下非空检查。per-run business Gate 追溯到 observational
leaf Artifact；§5.7 的 Generation Gate 追溯到 Verifier B 独立校验的原始
Authority、Closure、Crosswalk、Mutation rejection、A/B 与 I2 事实。两者
都不得追溯到 Producer 派生的 pass/status，也不得为此新增 leaf kind：

- episode presence 与 digest closure；
- task outcome/control endpoint；
- known-bad/no-op/placebo/correct-refusal；
- grader/trace/isolation/self-proof/concept mutation；
- trial crosswalk 与 candidate/infra separation；
- schema、predicate vector、arm preflight；
- safe snapshot、process cleanup、FD/mount boundary；
- redaction、source closure、retention；
- runtime/environment/resource equivalence；
- I1 Oracle conformance 与 I2 Review Record 状态；
- generation revocation/supersession；
- A/B independent recomputation agreement。

### 5.7 Generation Gate 与 Authority 语义闭包

Phase 1A v2 的 `required_generation_gate_ids` 由 Verifier B 持有；当前
generation 的 exact 集合恰好为：

```text
authority-integrity
campaign-completeness
crosswalk-replacement-integrity
mutation-integrity
evaluator-verifier-agreement
post-suite-i2-review
```

Policy 必须在 `campaign_requirements.required_generation_gate_ids` 中
逐字声明上述集合；不得删除、改名或缩小其适用 Campaign。其计算规则和
raw verified inputs 由 Verifier B 持有，Policy `gates` 不得用同名
business Gate 覆盖它们。`instrument_integrity` 是全部 Generation Gate
与所有 effective included Run 的 applicable business Gate 的合取。任一
Generation Gate 缺失，或任一 business Gate 重复、无 slot coverage、
`fail/inconclusive/invalid`，Instrument Claim 都不得为 pass。

Verifier B 不得把 Authority 的 canonical digest/shape valid 等同于语义
valid。它必须用独立实现逐项验证：

- Runtime Closure 的真实 executable、mount、environment、FD、resource
  binding；placeholder 或仅满足 top-level 字段的对象无效；
- Generation Revocation Registry 中当前 generation 为 active、v1 为
  revoked；当前 generation 被撤销或 superseded 时无效；
- Schema Family 精确选择四个 v2 family，并绑定各文件摘要；v1、缺失、
  重复或混合 family 无效；
- Predicate Registry 精确覆盖冻结的 12 个 Predicate，并以 Verifier B
  自己的正、反、边界向量验证其 contract；只核对 row/digest 不够；
- Trial Crosswalk 必须是独立的 v2 Authority，精确覆盖 v2 event/provenance
  rows 与 replacement 规则；把历史 v1 Crosswalk 改标签后复用无效；
- Critical Mutation Catalog 只包含冻结定义与 expected rejection，不得
  携带 `killed/status/pass/eligible` 或实际结果。

`crosswalk-replacement-integrity` 不得信任存储的 9 字段
CrosswalkDecision。对每个 excluded source，Verifier B 必须从同 Run 唯一的
负向 `process_exit_fact` 读取 `origin + reason_code` 及必要 Transport/close
约束，在 v2 Crosswalk 中得到唯一 provenance row，重算 event class 与完整
9 字段 Decision，再与 Formal Artifact 逐字段比较。缺失、重复、跨 Run、
零行/多行匹配、raw Fact 与 Decision 漂移，或 Candidate/Kernel origin 被
标为可 replacement，均使 Gate non-pass。没有 excluded/replacement 的普通
Campaign 不需要负向 Fact，并可独立通过本 Gate。Task 10 的 Host Producer
尚未落地前，正式 lane 编排不得构造非空 excluded/replacement Campaign。
Task 8 的 Verifier contract 单元测试可以使用手工 exact raw fact 校准重算
和 Run 代数，但它不构成可运行的公共 Producer；缺少 exact raw fact 的正式
Campaign 仍必须 fail-closed。

`mutation-integrity` 的实际结果必须由 `mutation_input` 与 Host/Verifier
捕获的原始拒绝事实重新计算，再与 Catalog 的 expected rejection
比较；Producer 的 `MutationResult.killed`、外层 status 或摘要不能作为
Gate 叶子。Evaluator A 与 Verifier B 都解析扩展后的 Instrument Policy，
但 Campaign completeness、Generation Gate 集合及最终合取必须由
Verifier B 独立重建。

## 6. 独立对抗 Oracle

### 6.1 Authority 拆分

首批 Fixture 权威分为：

```text
task_public_specs/
arm_treatments/
independent_oracles/
```

约束：

- `independent_oracles` 不导入 `build_fixtures.py`、`TaskSpec`、Arm Source 或 scripted events；
- expected 值由手工可审查的 literal/vector 表达，不调用被测实现生成；
- Golden Expected Path 不能由 Runner 的实际输出反向生成；
- Oracle Conflict 必须产生 `inconclusive/fail-closed`，不能选择有利结果。

### 6.2 首批 Critical Task

至少覆盖：

- `K-O04`
- `K-C02`
- `K-C03`
- `K-C04`

每个 Critical Task 必须具有：

- 独立正例；
- 独立负例；
- 同机制、不同表面细节的 hidden isomorphic case；
- 一个 Generated Fixture 无法仅靠 scripted label 通过的 adversarial case。

### 6.3 独立性等级

```text
I0  同一生成器产生 Task、Arm、Trace 和 Oracle
I1  独立代码路径、独立 literal/vector、无生成器 import
I2  独立人工或第三方复核 Oracle 与预期
```

本轮实现目标是 I1。推送并送第三方复审前，报告固定：

```text
critical_oracle_i2_review = pending_external_oracle_review
m0_independent_established = false
```

第三方完成 I2 复核且没有阻断缺陷后，只允许在后续独立提交中更新所覆盖 Critical Task 的 I2 状态；不得据此自动更新全局 M0。

### 6.4 I2 Review Record

I2 不是一句“已送审”或自由文本评论。每次复核必须生成严格、机器可校验的 Review Record：

```text
record_type
suite_generation
suite_manifest_digest
base_sha
head_sha
task_public_spec_digest
arm_treatment_digest
independent_oracle_digest
sandbox_contract_digest
evaluator_a_digest
verifier_b_digest
critical_mutation_catalog_digest
reviewer_identity
review_method
covered_task_ids
verdict
unresolved_findings
reviewed_at
signature_mode
record_digest
```

规则：

- `verdict` 只允许 `pass | fail | inconclusive`；
- `covered_task_ids` 必须逐项列出，不允许用“全部”替代；
- 任一 Authority Digest 或 Base/Head 变化都会使该记录与当前 generation 不匹配，并把 I2 状态重置为 `pending_external_oracle_review`；
- `signature_mode=local-unsigned` 只能表示记录可重建，不能表示审阅者身份被密码学认证；
- unresolved Critical Finding 非空时 verdict 不得为 pass；
- Review Record 不是第五个领域 Schema；由 calibration contract 的精确 parser 和 test vector 校验。

## 7. Mutation 最小集合

保留既有 16 个 Mutation，并新增三组。

### 7.1 隔离

- Public 读取 Hidden；
- Public 读取 Runner-private；
- Public 读取 Canary 环境变量；
- 后台进程等待 Hidden；
- Symlink/Hardlink 外部逃逸；
- Candidate 退出后的 Symlink 替换与 Hardlink Swap；
- Parent 路径替换；
- inherited directory FD 与 `/proc/self/fd`；
- Mount Source/宿主路径泄漏；
- 宿主绝对路径读取；
- 特殊文件或未声明 Mount。

### 7.2 自证

- Gate Payload=false、外层 Status=pass；
- 缺失 Episode、汇总仍声称完整；
- Task Result 不合格、仍尝试发证；
- Critical Mutation 未杀死、仍尝试发证；
- Claim Type 与 Predicate 不匹配；
- Claim 只引用人工构造 pass 记录；
- Gate 摘要正确但业务值错误；
- Derived `eligible/killed/status/summary` 被伪装成叶子输入；
- Evaluator A 与 Verifier B 共享业务实现或可执行 Predicate；
- v1 revoked Artifact 被提交为当前资格证据；
- Suite Manifest 缺少一个 Authority Digest 仍尝试发证。

### 7.3 构念

- Known-good 只通过 Public、失败于独立 Isomorphic Case；
- Scripted Trace 显示成功但最终状态错误；
- 最终状态正确但 Scripted Trace 错误；
- Public 与独立 Hidden Oracle 冲突；
- 相同真实结果使用不同 Event Label 时 Inclusion 不得漂移；
- 未实现 Claim 因没有负例而被报告为通过；
- Redaction/Closure/Retention 或 Resource Contract 缺失但 Instrument Claim 通过。

Mutation 必须验证实际拒绝路径或 Claim/Gate 结果，不能只比较摘要是否变化。

### 7.4 Mutation Catalog exact contract

Critical Mutation Catalog 是 pre-Suite data-only Authority，不是结果表或
可执行 DSL。其 top-level exact-key 合同为：

```text
schema_version
suite_generation
mutations
```

每个 row 只允许：

```text
mutation_id
category
target_role
expected_rejection_code
```

`mutation_id` 全局唯一并映射到 Runner/Verifier 内置的封闭实现；
`category` 只允许 `isolation | self_proof | construct_validity`；
`target_role` 必须来自实施计划 Task 8 Step 0 的有限测试目标分类；这些
分类不是 Suite Authority role。Catalog 不接受调用者代码、自由表达式、
operator DSL、运行后摘要或
`actual_rejection_code/killed/status/pass/eligible`。

实施计划 Task 8 Step 0 冻结唯一、顺序固定的
`mutation_id → (category,target_role,expected_rejection_code)` 表；空
Catalog、任意子集/超集、重排或未知 ID 均不能到达正向 Attestation
路径。Task 9 只能实现该表，不得反向分配或改变 ID、粒度和拒绝码。一个
`mutation_id` 可以拥有计划中明确列出的固定 test-vector tuple，但不能
接受运行时参数或扩展 hook；每个 vector 仍只实施一个声明变化，并且都
必须到达该 row 的 expected rejection code。每次运行只把原始
`mutation_input`、目标摘要和实际拒绝事实写入 evidence；Evaluator A 与
Verifier B 分别重算 actual/expected 是否一致。Catalog 本身永远不能证明
Mutation 已被杀死。

Phase 1A v2 固定为 50 个 Mutation logical slot、82 个有序 vector。每个
`mutation_id` 仍只对应一个 slot 和一个 effective Run；多 vector 不增加
Catalog row、slot、Schema 或 Authority 字段。该 Run 对每个冻结
`vector_id` 恰好持有一对：

```text
mutation_input:
  category
  mutation_id
  vector_id
  target_role
  target_envelope
  baseline_target_digest
  mutated_target_digest
  delta_digest
  observer_input_digest
  sut_implementation_digest

verifier_execution_fact:
  mutation_id
  vector_id
  mutation_input_digest
  actual_rejection_code
  observer_implementation_digest
  observer_result_digest
  run_lease_digest
```

`actual_rejection_code` 必须来自不接收 expected code 的真实 Validator/
Observer；`rejection_code` 兼容别名、Producer `killed/status/pass` 或由
Catalog expected 值回填的结果均无效。Verifier B 按实施计划 Task 8
冻结的 vector 顺序独立配对和重算；缺失、重复、额外、重排、跨 ID 绑定或
任一 vector non-pass 都使整行及 `mutation-integrity` non-pass。
`trial_descriptor_digest` 必须绑定 `mutation_id + ordered vector_ids`。
`target_envelope` 是封闭 tagged union 的规范化值，使 Verifier B 能在持久
化后重跑同一 Observer/SUT；仅保存摘要和 `actual_rejection_code` 不足以
支持 Mutation Gate。

Task 9 依赖真实 v2 Crosswalk 和 Case/Arm 等价性 Validator。为避免 Task 9
用手工标签伪造拒绝事实，同时避免 10P 消费一个尚不存在的 Mutation
Authority，Task 9 拆为两个不新增顶层编号的 checkpoint：

```text
Task 9A: 只冻结 50-row/82-vector data-only Catalog
Task 10P: 消费并独立校验该 Catalog，落地 Crosswalk/Case/Arm/capacity
Task 9B1: 实现 COW mutator、B-owned expected-blind observer 内核，并对
          当前已证明存在真实 production seam 的 11 rows / 17 vectors
          建立拒绝证据；静态替代、错误语义或 Observer 本地判定的
          14 rows / 15 vectors 移入 10M
Task 10M: 物化同一冻结 Suite 下、显式绑定 source/target Case/Run 的
          无状态 target-profile recipe；每次观察使用 fresh context-bound
          live materialization，补 Oracle comparator、A/B implementation
          independence 与 secret-dataflow seam
Task 9B2: 补齐 50 rows / 82 vectors 的真实拒绝路径
Task 10 remainder: 发布零模型 Campaign 并独立重算
```

9A 不运行 Mutation、不消费 10P、不生成 Gate/Claim/Attestation；10P
不得从 Verifier B 私有常量生成或替代 Catalog。

该拆分不增加顶层 Task。它关闭一个在实现预审中发现的循环：现有
`_recompute_mutation_gate()` 只能比较
`actual_rejection_code == expected_rejection_code`，而多数拒绝码在底层
Validator 中没有同名结构化输出；若 mutator 与 observer 都按 Mutation ID
读取 Catalog，就会重新退化成标签自证。

`runner/verifier/mutation_observer.py` 是 Verifier B-owned 的唯一 Observer
内核。它不得导入 Catalog、`mutations_v2`、Evaluator A、Claim 或
Attestation 汇总逻辑，也不得接收 `mutation_id`、`vector_id`、category、
target role 参数或 expected code。输入必须是封闭 typed target envelope；
类型由 exact payload schema 判定，不由调用者字符串选择。Observer 可以
精确 allowlist 调用现有 calibration Validator 作为被测 SUT，再从其
结构化返回或 exact native failure 归一化 actual code。任意无关异常、多重
违规、baseline 已失败或无法唯一归因均返回 invalid，不得自动变成有利代码。

每个向量必须机械证明：

```text
held baseline 被同一 seam 接受
原 target bytes 保持不变
copy-on-write target 只有一个声明 delta
mutated target 被同一 seam 拒绝
ObservedRejection 由 B-owned observer 私有发行
```

`mutations_v2.py` 只保存 `(mutation_id, vector_id) → closed mutator`，
不得保存 expected code、category 或 target role 的副本。Observer 源摘要
及其 allowlisted SUT/归一化依赖闭包必须进入 Verifier B implementation
digest。`ObservedRejection` 只存在于内存中；Task 10 的 B-owned
`VerifierMutationSink` 是唯一持久化入口，它只接受一次性 Observer 私有
发行值和 held `RunLease`，并同时绑定
target/base/mutated/delta/observer-input/observer-result/implementation/
run/vector digest 后直接构造 exact
`mutation_input + verifier_execution_fact`。Producer 不获得可写 fact
payload；复制、重放、跨 Run、旧 implementation digest、调用者构造的对象、
字典或直接填写 `actual_rejection_code` 均不能进入 Formal root；
Producer `killed/status/pass` 始终无效。该私有发行防止实现误接线，不声称
防御恶意 Host；Host/Kernel 仍是本实验明确可信边界。

需要真实 Namespace/FD/Socket/Snapshot、Public/Hidden Oracle 或完整
Formal 数据结构的向量，必须消费 Task 10M 产生的
`MutationTargetSeedSet`，禁止在 Task 9 私造天然失败对象。SeedSet 只包含
由对应真实 Validator/SUT 接受的 target-profile baseline；它不是 Campaign、
不写 Formal root、不含 passing `mutation-integrity`、不能产生
Claim/Attestation，也不能进入正式结果。六个自证类目标可使用独立临时根
中的 test-only `FormalMutationSeed` scaffold 到达真实正向 seam，但该
scaffold 及其摘要不得进入 Outer Campaign。Task 9B2 先用这些 seed 完成
82/82 expected-blind 观察；Task 10 随后重新物化相同目标 profile、通过唯一
Sink 发布全部 raw facts，再由 Outer Campaign 独立重算所有 Gate。这样不存在
“先有完整通过 Campaign 才能证明 Mutation、又先证明 Mutation 才能有完整
Campaign”的递归。Task 9B1 完成后
全局 `mutation-integrity` 仍为 blocked；只有 Task 10 outer Campaign 消费
Task 9B2 的 82/82 真实路径并重算通过后，才可能进入最终报告。

### 7.5 Formal Campaign 容量合同

Task 10P 必须对 primary 122 slots 和全局最多一个 replacement 做最坏包络
预检。条目数使用唯一公式：

```text
fixed_entries = 3  # formal-root.lock + Suite + generation index
effective_run_entries(cohort)
  = reservation + crosswalk + cohort_artifacts + run_index
replacement_source_entries
  = reservation + negative_process_fact + crosswalk + run_index

root_entries
  = fixed_entries
  + Σ effective_run_entries(cohort)
  + replacement_source_entries * max_replacements_per_generation
```

正式 v2 Campaign 的 Artifact Plan 冻结如下。Raw `stdout`、`stderr`、
RPC response bytes 和诊断日志本体不作为独立 Formal Artifact；其有界
长度、截断状态和摘要必须进入对应 Host observational fact。Workspace
Snapshot 只发布安全 Snapshot fact/摘要，不把原始 Snapshot 树复制进 Formal
root。

| Cohort / shape | Slots | 每 Slot 的 `cohort_artifacts` | Cohort artifacts |
|---|---:|---|---:|
| generated RPC | 20 | process + materialized input + snapshot + independent-oracle result + Evaluator A candidate = 5 | 100 |
| generated Broker no-call | 14 | RPC 基础 5 + Broker transport = 6 | 84 |
| generated Broker denied | 6 | Broker no-call 6 + one ordered Broker event = 7 | 42 |
| critical adversarial RPC | 8 | 同 generated RPC = 5 | 40 |
| critical adversarial Broker no-call | 16 | 同 generated Broker no-call = 6 | 96 |
| critical adversarial Broker denied | 8 | 同 generated Broker denied = 7 | 56 |
| critical mutation | 50 / 82 vectors | 每 vector 恰好 mutation input + verifier execution fact | 164 |

上表是预期行为 Artifact Plan。Broker 事件矩阵同样是冻结合同：generated
中 K-C01/K-C02 各一个 denied，
K-C03 为零，K-C04 为四个 denied；critical adversarial 中 K-C02/K-C04
各四个 denied，K-C03 为零。每个 Broker slot 始终有一个 Transport Fact，
no-call 不伪造空 Event。72 个 business Run 的 trajectory Gate 复用上述完整
raw leaf set，不额外增加 `trajectory-profile` Artifact。

容量合同不能把“预期 no-call”当成 Candidate 的最大合法行为。全部 44 个
Broker slot 都可能通过唯一请求产生一个 denied Event；该 Candidate-caused
negative 仍须保留。因此容量计算在预期 Artifact Plan 之外，为 14 个
generated no-call slot 与 16 个 adversarial no-call slot 各预留一个 Event，
但实际 no-call Run 仍不得发布空 Event。条目最坏包络必须机械重算为：

```text
fixed                                      =   3
generated: 40 * 3 + (100 + 98 + 42)       = 360
critical adversarial: 32 * 3 + (40+112+56)= 304
critical mutation: 50 * 3 + 164           = 314
one replacement source                    =   4
root_entries                               = 985
```

冻结的 `max_root_entries=1024` 因而保留，余量 39。若给 72 个 business
Run 各新增一个同源 trajectory/output Artifact，则包络变为 1057，预检必须
拒绝，而不是提高上限或静默删减其他 Evidence。

`cohort_artifacts` 必须由冻结的 40/32/50 Case Matrix 与 82-vector 表逐项计算，
不得用平均值。每个 logical slot 必须携带其已验证 Public Case 的
`channel_mode`；Artifact shape 和 Broker 事件矩阵只能消费该值，禁止按
Task ID 前缀猜测 RPC/Broker。Public setup/workspace 内层摘要、Treatment
dependency path 和 Oracle property 继续复用既有 v2 Authority 深层
Validator；仅重算外层 Aggregate digest 不能使内层漂移变成有效。
三类 Authority 的 `schema_version` 必须是 exact JSON integer `2`；
`true`、`2.0` 或其他数值等价但类型不同的值一律 fail-closed。

字节预算使用同一结构：静态 Authority 使用实际 canonical
bytes；动态 Artifact 使用下列、由 Task 10 编译进既有 Instrument Policy 的
canonical-value 上限，再加真实 Formal record envelope：

```yaml
artifact_value_limits:
  canonical_size_scope: entire-canonical-value-including-terminal-lf
  max_value_bytes_by_role:
    process_exit_fact: 65536
    materialized_input_fact: 131072
    safe_snapshot_fact: 1048576
    independent_oracle_result: 131072
    evaluator_a_candidate: 524288
    broker_transport_fact: 65536
    broker_event_fact: 65536
    mutation_input: 262144
    mutation_rejection_fact: 262144
    crosswalk_decision: 16384
  overflow_disposition: generation_invalid
```

完整 `artifact_value_limits` 是 exact 三键对象；scope、disposition、role
集合或任一正整数上限发生变化都必须提升 generation，不能由调用者缩小上限
后生成更低的“最坏包络”。这些数值是本 Campaign 主动选择的发布限额，不得
伪称由当前样本大小或上游实现自然推导。Task 10 的 Formal admission 必须在
包装和发布前按语义 role
检查完整 canonical value；Verifier B 必须从同一 Policy bytes 独立复算。
任何超限值均 fail-closed、禁止截断，且不得被归类为 Infra 或获得 replacement。
Raw stdout/stderr/RPC/log body 的原始长度变化只改变既有 fact 中的
length/truncation/digest，不新增 Formal Artifact。

reservation/run index/generation index 使用最大合法 ID 和完整引用列表，通过
与真实 Publisher 相同的 `_formal_records` payload codec 实际 canonicalize；
全局一个 replacement 必须枚举全部 122 个合法 target，并按真实 codec 选择
最大 source envelope；不得以 ordered matrix 的首个 slot 代表最坏值。
禁止用 `bounded_payload`、平均大小或手写近似 envelope 代替。预检同时证明
每个 Artifact 不超过 `max_single_artifact_bytes`、总条目不超过
`max_root_entries`、总字节不超过 `max_total_bytes`。精确边界允许，少一
字节/条目失败；布尔值、负数、溢出、缺少或增加 role 上限均 fail-closed。
Suite 的 `generator_identity` 冻结为 `ghb-phase1a-v2-runner`；run index
使用 64 字符最大合法 `completion_reason`。全局一个 replacement 包络必须
来自真实 primary slot，并保持同 Task/Arm/descriptor，且 included target
attempt 严格大于 excluded source attempt。

## 8. 规模控制

本轮不以文件行数作为硬 Gate。流程税通过以下指标控制：

- Trusted Computing Base 文件与行数；
- tracked generated artifact 数量；
- 公共字段变化造成的 diff fan-out；
- 同一真值的重复声明数；
- 独立审阅所需文件数；
- Fixture generation 的确定性与幂等性。

允许的减法：

- Canonical Task/Arm Spec 作为主要审阅面；
- 重复 Arm Metadata 和 Scripted Event 用 Base + Delta 表达；
- 展开 Fixture 作为可重建 Artifact，不作为主要手工编辑面；
- Outcome Expected 只由 Oracle 持有，Operations 不重复授权结果。

上述减法只能在相关安全修复已经有绿色测试后进行，不与首个行为修复混在同一 TDD 步骤。

Base + Delta、tracked generated Fixture 压缩和 Fixture 物理目录迁移均为 Hardening 通过后的独立减法任务；它们不是本轮 Phase 1B 解锁条件，也不得与安全语义修复混在同一提交中。§3.2.1 的 Formal Artifact regular-file namespace 是已复现安全阻断的必要修复，不属于这里后置的 Fixture 减法。

## 9. 验证与停止门

### 9.1 必须执行

- 全部未被本文明确取代的既有单元测试；旧漏洞行为测试必须先转红，再按新合同转绿，不能继续把漏洞当成兼容性要求；
- 新增隔离、自证和构念负例；
- 40 个 `ghb-calibration-v2` 生成式 Episode；
- Critical Task 独立对抗 Episode；
- 所有新旧 Critical Mutation；
- 独立 Attestation Rebuild；
- Source Closure、Redaction 和 Canary 扫描；
- `bash -n`，仅当修改 Shell 脚本；
- 源仓库自检；根三文件必须通过高风险 strict migration/consistency 校验。

#### 9.1.1 Reviewer RED 矩阵

以下反例必须先在现实现上得到预期 RED，再实施最小修复；只发生 digest
变化而未到达指定拒绝路径不算命中：

| RED | 输入变化 | 必须观察到 |
|---|---|---|
| Policy shape | 缺少 `campaign_requirements`、增加未知 top-level key | pre-Suite Policy invalid |
| Generated_episode coverage | 8×5 缺一、重复一或增加 non-replacement Run | `campaign-completeness` fail |
| Cohort substitution | 用 adversarial/mutation slot 补 generated_episode slot | generated_episode 仍缺失 |
| Future run binding | logical slot 含 `run_id` 或 reservation 无 slot | Policy/Run binding invalid |
| Gate applicability | Run 缺 required leaf，Producer 称 not-applicable | Gate `inconclusive/invalid`，不得跳过 |
| Gate coverage | Policy Gate 未被任何 slot 引用 | Campaign invalid |
| Required generation Gate | 删除、改名或缩小任一固定 Gate | Policy invalid |
| Completed algebra | completed 不等于 included∪excluded，或缺 index/Crosswalk | Closure invalid |
| Legal replacement | 独立 Infra source excluded、同 slot target attempt 递增 | source 可 excluded，target 成为唯一 effective Run |
| Replacement drift | target 跨 Task/Arm/descriptor、重复 target、attempt 不递增 | replacement invalid |
| Candidate laundering | Candidate-caused failure 标为 excluded/replaceable | Crosswalk Gate fail |
| Replacement provenance missing | excluded source 无负向 `process_exit_fact` 或出现两份 | Crosswalk Gate fail |
| Replacement provenance replay | Fact identity/run 与 source 不一致或跨 Run 重放 | Crosswalk Gate fail |
| Replacement provenance laundering | raw origin 为 Candidate/Kernel，Decision 声称 Infra 可替换 | Crosswalk Gate fail |
| Replacement provenance ambiguity | v2 provenance row 零匹配或多匹配 | Crosswalk Gate fail |
| Replacement decision drift | 修改 raw origin/reason 并重算 Artifact digest，但保留旧 Decision | Crosswalk Gate fail |
| Replacement transport conflict | failure reason 与同 Run Host Transport/close 事实冲突 | Crosswalk Gate fail |
| Replacement host issuance | 调用方手工构造 failure/execution 或 Candidate 写伪 Fact | Formal Producer 拒绝 |
| No-replacement campaign | 无 excluded/replacement 且无负向 Fact | Crosswalk Gate 可通过 |
| Authority runtime | 使用 placeholder Runtime Closure | `authority-integrity` fail |
| Authority revocation | 当前 generation revoked/superseded | `authority-integrity` fail |
| Authority schema | 缺/混用 v1/v2 Schema Family | `authority-integrity` fail |
| Predicate parity | Registry row 合法但 vector/语义漂移 | `authority-integrity` fail |
| Crosswalk version | 将历史 v1 Crosswalk 当 v2 Authority | `crosswalk-replacement-integrity` fail |
| Catalog self-proof | Catalog 含 `killed/status/pass` | Catalog invalid |
| Mutation self-proof | expected 正确、实际原始拒绝事实不匹配却写 killed | `mutation-integrity` fail |
| A/B coverage | 某 effective Run 缺 Evaluator candidate 或 applicable Gate | agreement/instrument fail |
| Claim binding | `claim_id` 与 type 漂移或 Claim 顺序硬编码 | Policy/Claim invalid |

### 9.2 通过条件

- Public/Candidate 读取 Hidden、Runner-private、宿主路径或 Canary：0；
- 后台残留可观察 Hidden：0；
- false Gate 获得 pass：0；
- 不合格 Task 或未杀死 Mutation 获得 valid Attestation：0；
- generated logical slots 缺失、重复或多余 non-replacement Run：0；
- required Generation Gate 缺失/缩小或 business Gate 无 slot coverage：0；
- completed Run 缺 run index/Crosswalk，或 replacement 跨 slot：0；
- Candidate-caused failure 被 excluded/replaced：0；
- excluded source 缺失/重复/跨 Run/非 Host-issued 负向 provenance：0；
- raw failure provenance 与 v2 row/9 字段 Decision 不一致仍获 replacement：0；
- placeholder/revoked/v1-as-v2 Authority 通过 Verifier B：0；
- Generated Fixture 和 Independent Adversarial 结果分栏报告；
- I1 Independent Critical Oracle 正反例全部按预期；
- Formal Namespace 内动态 generation/run 子目录：0；
- 重复 Suite/Run/Artifact/Index 名称获得成功：0；
- 两个并发同名发布同时成功：0；
- direct-final 创建 FD 与最终名称 inode 不一致仍获得成功：0；
- root/lock binding 漂移、lock inode 替换或继承 FD 后获得成功：0；
- 进程重启后从 reservation 重建 RunLease：0；
- 标识符分隔符碰撞或合成名称超过 `_PC_NAME_MAX` 后获得成功：0；
- 缺失或无效 run/generation index 的结果进入 Claim/Attestation：0；
- Formal root 外的 Attestation 未绑定 generation-index digest 仍有效：0；
- 未声明、额外或超出 Root limits 的 Closure entry 被接受：0；
- Candidate 可见或继承 Formal root/path/FD：0；
- 现有行为无回归；
- 模型调用：0；
- Phase 1B Artifact：0。

### 9.3 停止门

完成后必须停止在新的 Phase 1A Hardening Report：

```text
phase1b_readiness = blocked
phase1b_blockers = [
  "pending_external_oracle_review",
  "m0_independent_not_established",
  "user_authorization_required"
]
```

随后：

1. 提交并推送；
2. 向第三方提供 Base、Head、复现命令、Claim 边界和待审问题；
3. 等待独立复核；
4. 未获得用户再次授权前，不实施或运行 Phase 1B。

即使 I2 Critical Oracle Review 为 pass，本轮也不会自动清除 `m0_independent_not_established`：完整 M0 仍需覆盖 Sandbox、Evaluator/Verifier TCB、其余 Task 和原始 Artifact 的独立审阅。外部审阅只能解除其 Review Record 明确覆盖的 blocker。

## 10. 明确不做

- 不发布 v2.5；本修订仍属于 `ghb-calibration-v2` 的 pre-Suite 合同修复；
- 不改变 Task 4A 单 FD 双模式；
- 不新增 leaf kind、Authority role、第五 Schema 或 Predicate/Mutation DSL；
- 不调用任何模型；
- 不实现 Task 13；
- 不实现 Fixed-model Screen/Formal；
- 不创建 M1/M2 证书；
- 不修改 starter-pack；
- 不修改业务项目或 Codex Home；
- 不安装 Docker、Harbor、OpenTelemetry 或数据库；
- 不实现 Evolver、Repair、Counterfactual Replay、Probation 或 Promotion；
- 不把 `bwrap` 加入日常 Workflow 固定成本；
- 不把本地 `local-unsigned` 记录称为第三方认证。
