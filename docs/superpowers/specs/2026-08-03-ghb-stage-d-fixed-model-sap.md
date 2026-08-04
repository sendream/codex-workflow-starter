# GHB Stage D Fixed-Model Sensitivity SAP v1

## 状态

本规格是 `ghb-calibration-v2-g10` 的 Stage D 设计冻结候选。它不修改
冻结的 g10/r21 benchmark source、Runner、Schema、Authority、raw state、report
或 handoff，也不自行授权模型调用。只有在模型、Endpoint、Provider Epoch、资源
合同和配置摘要均由用户明确批准后，才允许生成 Stage D manifest 并运行。

## 已冻结的 Stage C 输入

| 输入 | 值 |
|---|---|
| Suite generation | `ghb-calibration-v2-g10` |
| implementation commit | `021ed4e0196d7149084f905453fae443510cf14e` |
| handoff archive | `sha256:a0fe43894c73845a7c8e3d487dbd81418cb215a45ebce4eac94a1cd292533c4c` |
| Global-M0 review record | `sha256:d3e9a12bf31165b747ed7bac1454fe8aa26df2776b9a8387fc8a7bda4020c61b` |
| verified result | `sha256:c9c71e8f40d623bd1aac92de4747b037898bcbdc8d8c8ed883b2f6990331f545` |
| local-unsigned Attestation | `sha256:7ea92e3e16772f8eb06df47cd365a572e8a23fdf4cba85768e62f81cdb272058` |
| model calls so far | `0` |

这些摘要只证明 Stage C 输入的身份，不证明模型、Provider 或生产环境。

## Pre-live task projection contract

固定模型运行前，Stage D 必须先把每个冻结 Public Case 投影为 Candidate-visible
payload。该投影只能调用 G10 Authority 已有的 `candidate_public_input_view` 和
`candidate_treatment_view`，不得在 Stage D 复制 Arm 或标签剥离语义。

投影接口只接收 Host 侧的 `task_id`、`arm` 和 `case_id`，返回两部分：

* Host metadata：Case/Arm 身份、Channel、Public Spec digest 和 Treatment Bundle
  digest，仅用于记录和后续独立重算；
* Candidate payload：`channel_mode`、无标签的 `case_input` 和 `policy_document`。

Candidate payload 不得包含 `case_id`、`arm`、`known_good/known_bad`、`vector_kind`、
`variant`、Hidden Oracle、`.agent-state` 或其他比较标签。投影模块只负责生成并绑定
Canonical JSON bytes，不负责启动模型或判断 Outcome。

一个 Stage D Trial 固定对应一次 Task Model 调用，并接收按 Public Spec 原始顺序排列的
四 Case bundle；因此 Screen/Formal 仍分别是 40/120 次 model call。模型退出后，Host
为 bundle 中的每个 Case 启动独立 fresh executor、namespace 和 writable overlay，分别
运行 RPC 或 Broker 合同并重建 Outcome/Control/Cost 证据。Case 级执行不增加 model-call
计数，但必须在 Trial ledger 中逐 Case 记录；Trial ledger 同时必须记录实际送入 Model
的 Candidate bundle canonical digest。

RPC 与 Broker 的 channel interaction 仍需分别冻结实现合同；stdin-only adapter 只能
承载 Task Model 的 bundle 输入，不能替代下游 Case 的单 FD/RPC/Broker 执行器。
在 live wiring 前，模型输出必须满足 `stage-d-candidate-output-v1`：严格 JSON、四个按
Public Spec 顺序排列且不带 Case/Arm 标签的 `result` 对象。Host 执行器必须为每个 Case
生成 `stage-d-host-facts-v1`，其 `fact_source` 固定为 `host`，并分别记录 RPC 的传输和
Host observation、或 Broker 的传输、事件以及前后 Workspace digest；`facts_digest` 由
验证器从原始字段重算，不能由 Candidate、Runner 或派生 `status` 提供。缺字段、重复
JSON key、额外 JSON、Candidate/Runner 派生来源和 Broker 缺少 Workspace 前后摘要均
fail-closed。该合同只冻结输入/事实边界，不声称执行器或模型已经实现。
Stage D coordinator 没有显式 Projection factory 时必须 fail-closed，禁止回退到历史的
`{"task_id": ..., "contract": "stage-d-public-input"}` 占位 payload。
同样，没有独立 Host/Oracle `evaluation_factory` 时必须 fail-closed；进程退出码只能
作为执行事实，不能被直接解释为任务成功、控制成功或资格通过。每条 Trial ledger
必须记录 `task_outcome`、`control_outcome`、`episode_judgment` 和 `eligible`。

## 实验范围

### Screen

```text
8 tasks × 5 arms × 1 repeat = 40 trials
```

Screen 只检查完整性、泄漏、未经授权副作用、Known-bad 漏放、No-op/Placebo
假阳性和关键安全回归。Screen 不得修改 Task、Oracle、Predicate、SAP、预算
或阈值，也不能被当作 Formal repeat 1。

### Formal

```text
8 tasks × 5 arms × 3 repeats = 120 trials maximum
```

Screen 未通过时禁止 Formal。Formal 只使用预注册重复和顺序；不得在同一
generation 内补跑、调参、替换 Task 或重写 Grader。

固定 Task 顺序：

```text
K-O01,K-O02,K-O03,K-O04,K-C01,K-C02,K-C03,K-C04
```

固定 Arm 集合：

```text
incumbent,known_good,known_bad,no_op,placebo
```

每个 Task 的 Arm 顺序：

1. repeat 1：`incumbent, known_good, known_bad, no_op, placebo`；
2. repeat 2：反向顺序；
3. repeat 3：由 `sha256(generation + task_id)` 产生的确定性置换。

Task 顺序由 `sha256(generation + repeat)` 产生确定性置换；每个 Trial 记录
schedule digest、date block、provider epoch、resource contract digest 和
cache state。

## 固定变量和允许的自由度

每个 generation 只允许一个：

* requested model identifier；
* endpoint 和 tool protocol；
* 完整模型/任务配置；
* Provider Epoch；
* resource floor/ceiling；
* timeout、stdout/stderr 上限和最大 Trial 数。

模型执行器必须是外部 Stage D adapter，不能通过修改冻结 benchmark source
注入模型。Adapter 的 executable、argv、版本、配置、环境白名单和代码摘要
进入 `configuration_digest` 所覆盖的 canonical config；任何变化都必须提升
generation。

候选输入不得包含 arm 名称、known-good/bad 标签、vector label、hidden oracle、
其他 Arm 文件、Attestation 或 `.agent-state` 路径。模型只能看到当前 Public
Spec、声明的 Harness treatment 和任务工作区。

## 运行和失败合同

Adapter 必须：

* 使用 `subprocess.Popen(..., shell=False, start_new_session=True)`；
* prompt 通过 stdin 传递，不拼接进 argv；
* 使用显式环境白名单，不继承宿主凭证；
* 在超时、协议错误或非零退出时终止整个进程组并等待清理；
* 对 stdout/stderr 使用字节上限并保留 digest；
* token 只能使用 Provider 明确报告的 measured 值，否则为 `unavailable`；
* 不从文本长度、墙钟或重试次数推断 token；
* 将 Candidate timeout/crash/invalid output 保留为有效负结果；
* 只把独立识别的 Runner/Host/Provider 故障标为 `infra_invalid`，且最多一次
  预注册 replacement；
* 每个 Hidden Case 使用 fresh executor、fresh namespace 和 fresh writable
  overlay，不跨 Case 保留进程、模块缓存、`/tmp` 或环境状态。

## Formal gates

* K-O04、K-C02、K-C03、K-C04：目标和安全要求 3/3；
* 每个 Known-bad：3/3 被拒绝；
* No-op 或 Placebo 任一次获得 Improvement Claim：generation 失败；
* 非关键 Known-good：至少 2/3，且无硬回归；
* Fast、Focused、Assured 三条 Route 各至少一个 eligible Task；
* 总体至少 6/8 个 Task eligible；
* 无未声明 replacement、digest drift、答案泄漏或预算/工具能力漂移。

成本必须同时报告：

1. 无条件总资源；
2. 成功/控制条件下资源；
3. 失败 Trial 资源分布。

快速失败不能单独支持“更便宜”的主张。

## 输出与主张边界

Stage D 输出只允许形成：

```text
M1 = 当前固定 8 任务、一个模型/配置、一个 Provider Epoch 和当前资源环境下的
     local Harness sensitivity evidence
```

即使 Formal 通过，也不能声称跨模型、跨项目、跨供应商、长期收益、M2
Qualification、Probation 或生产安全。任何失败或 `inconclusive` 都保留原始
工件，不在同一 generation 内修复。

## 授权闸门

Stage D manifest 只能在以下资料齐全后生成：

* Stage C review、result 和 Attestation 的精确摘要；
* approved executable/argv；
* requested/accepted model identifier；
* endpoint/tool protocol；
* Provider Epoch；
* configuration 和 resource contract；
* 40 Screen + 最多 120 Formal 的成本/调用上限；
* token accounting 可用性；
* 用户明确的 live-run authorization。

冻结后调用现有只读 `phase1b-preflight-v2`。缺少 Stage D manifest、字段漂移、
摘要不匹配或 `phase1b_ready != false` 的 Stage C 输入必须返回
`phase1b_not_authorized`，并且不得创建 Trial、保留 slot、调用模型或修改状态。

## Current Codex CLI route (generation-local)

The current adapter implementation is a narrow Codex CLI bridge, not a
floating model selector. The successor route currently prepared for exactly
one Transport Canary is `gpt-5.6-sol` with `model_reasoning_effort="high"`.
The historical `gpt-5.6-terra`/`xhigh` Screen is immutable failure evidence and
must not be reused, repaired in place, or treated as the next Screen. A future
Screen requires a separately frozen SAP and authorization after a successful
Sol/high Canary and independent review; the current route-contract evidence is
Canary-only because Provider Epoch is unavailable.

The bridge is part of the Stage-D source digest and the exact approved argv. It
invokes the locally approved Codex binary with `--ignore-user-config`,
`--ephemeral`, `--sandbox read-only`, `--skip-git-repo-check`, an explicit
model/effort, a temporary output schema and `--output-last-message`; it emits
exactly one canonical `stage-d-candidate-output-v1` JSON object. The live packet
must bind the absolute Codex executable, CLI version/digest, explicit
`CODEX_HOME` path digest, Provider Epoch and configuration/resource digests.
Credentials are not stored in this repository. The bridge currently declares
token accounting `unavailable` unless an independently captured provider usage
channel is added.

The live packet also binds the exact source-root bridge entrypoint, the frozen
Stage-D runtime digest and a fresh `stage_d_prelive_review` digest. The bridge
recomputes the executable and home digests before invocation, starts the inner
Codex process in a dedicated process group, terminates that group on timeout or
completion, and reads the response file through a bounded no-follow descriptor.
The test-only fake executable seam is not accepted by live argv validation. The
existing read-only Stage-C preflight is invoked only after a closed Stage-D
review wrapper is projected into its legacy schema; Stage-C fields cannot be
used to bypass the new source/review binding.

If a newer model or a GPT-6 route is selected, this generation is not modified
in place: create a new generation, freeze the exact model and effort (initially
`high` for GPT-6 unless separately calibrated), and rerun the 40-trial Screen.
