# GHB Stage-D Route Readiness and Failure Observability Design

> 状态：已由当前任务授权实施。该设计只扩展 Stage-D 执行边界和证据记录，不修改冻结的 `experiments/generic-harness-benchmark/` G10/R21 内容。

## Goal

把一次真实模型 Screen 的“快速、同质、不可诊断失败”变成可分层验证、可安全重试的执行流程，并为新的固定模型 Generation 提供不可复用的绑定边界。

## Scope

本次只覆盖四项：

1. Candidate 执行失败的脱敏阶段、错误码、摘要 digest 和可重试性；
2. 零模型 Route Readiness 检查与一次独立 transport canary；
3. `gpt-5.6-sol/high` 新 Experiment Generation 的 Manifest/Authorization 绑定；
4. 根三文件的当前状态收敛，历史证据保留在原路径。

不实现 WorkBuddyBench Adapter、M2、B0–B3、Evolver、Probation、生产 Canary、SQLite 或新的通用 Assurance Runtime。

## Design

### 1. Failure evidence

`AgentRun` 增加以下可选字段：

```text
failure_stage: launch | cli_argument | model_route | authentication |
                provider | output_schema | protocol | candidate_output | none
failure_code: stable lowercase code
failure_summary_digest: sha256 of bounded diagnostic bytes
failure_retryable: boolean
```

完整 provider stderr 不进入 ledger。Bridge 只输出一条 canonical diagnostic JSON；其中包含阶段、稳定 code、return code、bounded byte count、raw digest 和 retryable，不包含原文。未知错误归入 `provider/unknown_nonzero_exit`，不自动重试。

### 2. Route Readiness

Route Readiness 分两层：

* `zero_model_preflight`：校验绝对 CLI、可执行权限、Codex Home digest、Node runtime、精确 model/effort、argv 形状、Sandbox 可用性和输出 Schema；不调用模型。
* `transport_canary`：独立 Experiment Generation 的一次授权调用，使用非 Benchmark 的最小结构化输入，只验证 endpoint 能返回合法 Stage-D envelope。它写入独立 canary root，不进入 Screen/Formal ledger，不支持 M1。

Canary 失败时不得启动 40-trial Screen；Screen 失败时不得启动 Formal。Canary 与正式实验使用同一精确 model/effort、CLI、配置和资源绑定，但拥有独立 `experiment_generation` 和 `authorization_id`。

### 3. Model and generation binding

Stage-D runtime 不再硬编码唯一模型。每个 Manifest/Authorization 必须声明：

```text
experiment_generation
requested_model
accepted_model
reasoning_effort
```

禁止空模型、`latest`、隐式 fallback 和测试 seam。当前新候选 Generation 使用 `gpt-5.6-sol` + `high`；旧 Terra/xhigh Screen 工件保持 immutable，不得合并、补跑或重分类。

### 4. Active state

根 `task_plan.md`、`findings.md`、`progress.md` 只保留当前状态、当前阻塞、下一步和权威证据链接。历史 GHB generations、旧审查和失败尝试继续保留在 `.superpowers/sdd/`、`.agent-state/` 和 `docs/evidence/`，不删除、不改写。

## Acceptance gates

1. 新失败分类对 launch、model-route、provider、output-schema、protocol 和 candidate-output 至少有正反测试；完整错误正文不会出现在 ledger。
2. Route Readiness 零模型路径不创建 Trial、不修改 frozen benchmark、不调用模型。
3. Transport canary 使用新 generation、独立 root 和独立授权；失败时 Screen 入口 fail-closed。
4. `gpt-5.6-sol/high` Manifest 与 Authorization 能通过精确 argv、model、effort、source digest 和 configuration digest 绑定。
5. 旧 Terra/xhigh Screen 的 digest、trial count、0/40 结果保持不变。
6. Stage-D 全套测试、Python compile、`git diff --check` 和仓库 self-check 通过。

## Claim boundary

本设计完成后仍只支持：执行失败可诊断、路由可预检、Screen 可安全启动。它不支持 M1、M2、跨模型泛化或生产安全。只有新的 40-trial Screen 通过并经独立复核、用户再次授权后，才可进入 Formal。
