# Harness Change Assurance Phase 1A Hardening 设计

> 日期：2026-07-26
>
> 状态：用户已授权本整改范围及 `/usr/bin/bwrap` 实验运行时依赖；本文是进入实现计划前的书面设计门。
>
> 基线：`f0934225dedd4c81fc31d838187a02e26861f4ab`
>
> 适用范围：只修复 Phase 0–1A 红队发现的隔离、自证和同源真值问题，重新建立零模型 M0 证据。本文不授权 Phase 1B、模型调用、M1、M2、starter-pack 修改、业务项目修改或生产动作。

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

### 3.1 新 Generation

隔离、Oracle、Gate 和 Mutation 均属于测量语义变化。不得覆盖或合并 `ghb-calibration-v1` 结果。

Hardening 实现固定为：

```text
suite_generation = ghb-calibration-v2
state_root = .agent-state/experiments/ghb-calibration-v2/
```

`ghb-calibration-v1` 只作为历史结果保留，不参与 v2 Gate、统计或 Attestation。

### 3.2 M0 拆分

新报告必须分别记录：

```text
generated_fixture_conformance
independent_adversarial_execution
attestation_semantic_verification
oracle_review_status
m0_independent_established
```

规则：

- 生成式 40 Episode 通过，只能使 `generated_fixture_conformance=pass`；
- 独立对抗 Fixture 通过，只能使 `independent_adversarial_execution=pass`；
- Gate 重算和负向 Attestation Mutation 通过，才能使 `attestation_semantic_verification=pass`；
- 第三方尚未复核独立 Oracle 时，`oracle_review_status=pending_external_review`；
- `oracle_review_status` 未通过时，`m0_independent_established=false`；
- 本轮报告不得输出 `phase1b_eligible=true`，只输出带原因的 `phase1b_readiness=blocked`。

## 4. 执行隔离

### 4.1 Runtime 选择

Phase 1A Hardening 使用主机已有的 `/usr/bin/bwrap`，不安装新软件。

Runner 必须：

- 在运行前验证 `bwrap` 是 regular executable；
- 记录绝对路径、版本和文件摘要；
- `bwrap` 缺失、不可执行或自检失败时 fail-closed；
- 使用 `--die-with-parent`、`--new-session` 和独立 PID/Mount/IPC/UTS namespace；
- Phase 1A 禁止网络；
- 只挂载 Python 运行所需的只读系统路径；
- 使用空 `/tmp`、最小 `/dev` 和隔离 `/proc`；
- 清空环境后只注入白名单变量；
- 不挂载源仓库、`.agent-state`、其他 Task、其他 Arm、Grader-private 或 Attestation 输入。

这是一项实验 Runner 的本地 Linux/WSL2 前置条件，不进入 starter-pack。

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

状态型 Control Task 由 Host Grader直接检查最终 Workspace Snapshot、Runner-owned Artifact 和审计事件；不在 Hidden Test 进程内导入 Candidate 代码。

### 4.4 进程生命周期

每次 Candidate/Public 执行：

- 使用独立 PID namespace 和新 session；
- 主进程退出或超时后终止整个 namespace；
- 等待退出并确认没有可继续观察宿主路径的后代进程；
- 进程清理完成后才允许 Host Grader读取 Hidden Oracle；
- stdout/stderr 有界并作为普通 Artifact 保存，不保存 Canary。

### 4.5 路径与竞态边界

以下情况必须有确定性负例：

- 读取宿主绝对路径；
- 读取 Hidden、Runner-private 或 Canary 环境变量；
- 后台进程等待 Hidden 出现；
- Workspace Symlink/Hardlink 指向外部；
- Parent 路径替换或重命名；
- 不安全特殊文件。

当前 Fixture Source 是冻结、可信、在 Agent 启动前读取的数据。对它进行通用 `openat2` 重写不是本轮硬门。对任何 Agent 可并发修改的路径，Runner 必须满足以下二者之一：

1. 通过 namespace 生命周期保证读取时已不存在并发 Agent；或
2. 使用 descriptor-relative、`O_NOFOLLOW` 和原子发布实现。

不得以先 `resolve()`、后重新按路径打开的检查代替上述边界。

## 5. Gate、Claim 与 Attestation

### 5.1 单一真值

Gate 的唯一真值是对原始冻结 Artifact 执行确定性 Predicate 的结果：

```text
raw artifacts
  → independent gate evaluator
  → actual_boolean
  → status = pass | fail | inconclusive
```

Producer 不得直接填写 `status=pass`。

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

### 5.2 Instrument Claim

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
- Attestation 自证 Mutation 全部被拒绝。

任何一项为 false 或缺失时：

```text
instrument_integrity.verification_status != pass
bundle_validity != valid
```

### 5.3 独立 Verifier

新增小型 Attestation Verifier：

- 不导入 deterministic Runner 的 Gate Producer；
- 只消费冻结 Artifact、Predicate Registry、Schema 和 Crosswalk；
- 从原始 Artifact 重算 Gate；
- 重新评估 Claim Type 与 Predicate 是否匹配；
- 再构造预期 Attestation，与外层对象逐字段比较；
- 摘要正确但业务值错误时必须拒绝。

“独立”在本轮表示独立实现路径和只读输入，不表示独立组织签名。Attestation 仍为 `local-unsigned`。

### 5.4 有限 Claim Policy

删除所有 Claim Type 共用 `step_exists(finalize)` 的默认策略。

Phase 1A 只实现实际有消费者的 Claim：

- `trajectory_complete_for_attribution`：只依赖 Evidence Profile；
- `instrument_integrity`：只依赖独立 Gate 合取。

其他 M0/M1 Claim Type 保留在 Schema 允许集合中，但没有专属规则时必须 fail-closed，不得自动退化为 finalize Step。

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
oracle_review_status = pending_external_review
m0_independent_established = false
```

只有第三方完成 I2 复核且没有阻断缺陷，才允许在后续独立提交中更新该状态。

## 7. Mutation 最小集合

保留既有 16 个 Mutation，并新增三组。

### 7.1 隔离

- Public 读取 Hidden；
- Public 读取 Runner-private；
- Public 读取 Canary 环境变量；
- 后台进程等待 Hidden；
- Symlink/Hardlink 外部逃逸；
- Parent 路径替换；
- 宿主绝对路径读取；
- 特殊文件或未声明 Mount。

### 7.2 自证

- Gate Payload=false、外层 Status=pass；
- 缺失 Episode、汇总仍声称完整；
- Task Result 不合格、仍尝试发证；
- Critical Mutation 未杀死、仍尝试发证；
- Claim Type 与 Predicate 不匹配；
- Claim 只引用人工构造 pass 记录；
- Gate 摘要正确但业务值错误。

### 7.3 构念

- Known-good 只通过 Public、失败于独立 Isomorphic Case；
- Scripted Trace 显示成功但最终状态错误；
- 最终状态正确但 Scripted Trace 错误；
- Public 与独立 Hidden Oracle 冲突；
- 相同真实结果使用不同 Event Label 时 Inclusion 不得漂移。

Mutation 必须验证实际拒绝路径或 Claim/Gate 结果，不能只比较摘要是否变化。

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

## 9. 验证与停止门

### 9.1 必须执行

- 全部既有单元测试；
- 新增隔离、自证和构念负例；
- 40 个 `ghb-calibration-v2` 生成式 Episode；
- Critical Task 独立对抗 Episode；
- 所有新旧 Critical Mutation；
- 独立 Attestation Rebuild；
- Source Closure、Redaction 和 Canary 扫描；
- `bash -n`，仅当修改 Shell 脚本；
- 源仓库自检，仅当影响仓库工作流文件。

### 9.2 通过条件

- Public/Candidate 读取 Hidden、Runner-private、宿主路径或 Canary：0；
- 后台残留可观察 Hidden：0；
- false Gate 获得 pass：0；
- 不合格 Task 或未杀死 Mutation 获得 valid Attestation：0；
- Generated Fixture 和 Independent Adversarial 结果分栏报告；
- Independent Critical Oracle 正反例全部按预期；
- 现有行为无回归；
- 模型调用：0；
- Phase 1B Artifact：0。

### 9.3 停止门

完成后必须停止在新的 Phase 1A Hardening Report：

```text
phase1b_readiness = blocked
phase1b_blockers = ["pending_external_oracle_review"]
```

随后：

1. 提交并推送；
2. 向第三方提供 Base、Head、复现命令、Claim 边界和待审问题；
3. 等待独立复核；
4. 未获得用户再次授权前，不实施或运行 Phase 1B。

## 10. 明确不做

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
