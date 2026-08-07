# Stage-D e3 ChatGPT Canary Remediation Design

## 结论

Stage-D 不重试已经终止的 e2 Generation。下一轮提升为
`ghb-stage-d-g10-gpt-5p6-sol-high-e3`，并将运行合同从“OpenAI Public API + API-key
假设”修正为“当前冻结 Codex CLI 的 ChatGPT 登录模式 + 精确 ChatGPT Host 路由”。

本轮同时修复两个证据缺口：失败的 Egress Guard 收据必须可重建；内层 Codex Bridge
已经产生的闭合诊断不得被外层重新压缩成 `unknown_nonzero_exit`。

这份规格只授权后续编写实施计划和本地 TDD。它不授权部署、Provider 调用、新 Canary、
Screen、Formal、M0、Instrument Attestation 或生产。

## 事件边界

e2 已经消费一次性授权并产生以下终态：

- attempt count：`1`
- conservative model-call-start count：`1`
- return code：`2`
- result：`passed=false`
- failure：`provider/unknown_nonzero_exit`
- retryable：`false`
- output：空
- positive Egress Receipt：缺失
- Generation：已写入 termination record，不得重试或重放

零模型检查又确认：bounded Codex Home 的安全元数据显示 `auth_mode=chatgpt`；冻结 Codex
CLI 字节中可观察到 `https://chatgpt.com/backend-api`；而 e2 Network Policy 和 Host Egress
Guard 只允许 `api.openai.com:443`。因此当前最强解释是身份模式和路由合同漂移，而不是
Provider 已确认的服务失败。

该解释仍有边界：e2 没有持久化失败 Egress Receipt，无法从现有工件精确证明被拒绝的
CONNECT/SNI。e3 必须先修复这一可观测性缺口，再允许新的 live 尝试。

## 备选方案与决定

### 方案 A：ChatGPT 登录路由（采用）

保持现有 bounded Home 的 `chatgpt` 登录模式，将 Network Policy 与 Host Egress Guard 精确
绑定到 `chatgpt.com:443`，同时冻结当前 CLI、Home 摘要、认证模式和运行 argv。

优点是与当前实际登录状态一致，不要求运维重新制作 API-key Home。代价是该路由不是
不可变的公开 Provider Epoch；任何 CLI、Home 认证模式、Host 或配置变化都必须提升
Generation 并重新审核。

### 方案 B：API-key 路由（本轮不采用）

重新制作只含 API-key 认证的 bounded Home，并继续绑定 `api.openai.com:443`。它的网络边界
更接近现有 e2 合同，但需要新的凭据配置和运维证据，不能假设现有 ChatGPT 登录可等价使用。

### 方案 C：同时开放两条路由（拒绝）

不允许动态尝试 `api.openai.com` 和 `chatgpt.com`，也不允许通配域名或任意 OpenAI 子域。
双路由会扩大攻击面，并使一次 Canary 无法回答究竟验证了哪条 Transport Contract。

## e3 Generation 合同

e3 必须是独立 Generation，不能继承 e2 的授权、nonce、termination、报告、Authority
Attestation、部署复核或 Canary 结果。

冻结字段至少包括：

```text
generation = ghb-stage-d-g10-gpt-5p6-sol-high-e3
model = gpt-5.6-sol
reasoning_effort = high
auth_mode = chatgpt
endpoint_contract = codex-chatgpt-backend
allowed_connect_host = chatgpt.com
allowed_connect_port = 443
allowed_sni = chatgpt.com
max_attempts = 1
max_model_call_starts = 1
timeout_seconds = 120
screen = false
formal = false
production = false
```

`model_call_starts` 是“已启动一次模型调用路径”的保守计数，不等于 Provider 接收、完成或
计费确认。报告不得把它改写为 successful provider call。

## 认证模式与路由绑定

### 安全元数据读取

运行时只允许从 bounded Home 读取以下派生元数据：

```text
auth_mode = chatgpt | api_key | unavailable
auth_metadata_digest
provider_home_digest
```

禁止输出 token、account id、email、credential bytes、token 长度或可用于恢复凭据的字段。
解析器必须使用封闭字段集合；未知结构、多个 auth mode、缺失文件或不可读文件均 fail closed。

### 机械对应关系

e3 只接受：

```text
auth_mode=chatgpt
  -> endpoint_contract=codex-chatgpt-backend
  -> CONNECT chatgpt.com:443
  -> SNI chatgpt.com
```

以下组合必须拒绝：

- `chatgpt` + `api.openai.com`
- `api_key` + e3 ChatGPT 合同
- `unavailable` + live admission
- 通配域名、额外域名、非 443 端口、SNI 不一致
- authorization、runtime、bridge 和 guard 之间的 auth/route digest 不一致

如果冻结 CLI 在实际运行中要求第二个 Host（例如刷新认证所需的独立 Host），e3 必须失败并
终止；不得在同一 Generation 中临时扩展 allowlist。新增 Host 只能通过新的设计、Generation
和独立复核引入。

### 路径主张限制

本地 CLI 字节可观察到 `/backend-api`，但 CONNECT Proxy 只能在不进行 TLS 解密时机械约束
Host、端口和 SNI，不能验证加密后的 HTTP path。因此 e3 只声称
`chatgpt.com:443 + SNI` 的网络边界，不声称 Guard 强制 `/backend-api` 路径。

## Network Policy 与 Egress Guard

Network Policy 和 Host Egress Guard 必须消费同一份版本化 Endpoint Contract，不能分别
硬编码不同 Host。Endpoint Contract 是封闭数据，不是通用代理策略：

```text
record_type
policy_id
auth_mode
endpoint_id
connect_host
connect_port
sni_host
path_observation
path_enforced=false
```

运行时必须保持：

- Candidate 网络 namespace 无直接外网；
- 只挂载 loopback proxy/Guard 必需通道；
- Guard 只接受一条精确 CONNECT/SNI 路由；
- 不允许 DNS/IPv4/IPv6/UDP/Unix Socket 绕过；
- 原有 worker、连接数、字节数和总时限配额继续生效；
- Guard 缺失、关闭中、receipt 不闭合或 Policy digest 漂移均阻止成功。

## 失败 Egress Evidence

### 问题

现有 Canary 成功路径要求 positive Egress Receipt；失败路径则可能只保存
`egress_receipt_digest=null`。这会丢失拒绝计数、连接终态和失败发生在 Guard 前后的区别。

### 新合同

每次已启动 live attempt 都必须持久化一个闭合 Egress Receipt Artifact，不论最终成功或失败。
报告至少绑定：

```text
egress_receipt_digest
egress_receipt_status = positive | denied | no_connection | upstream_failure | invalid
egress_connections_accepted
egress_connections_admitted
egress_connections_completed
egress_connections_rejected
egress_requests_denied
egress_tunnels_established
egress_upstream_failures
```

这些字段必须从 Guard 原始收据机械派生，不能由 Adapter/Runner 自报。失败报告可以保存上述
安全计数和摘要，但不得保存 CONNECT payload、HTTP body、token、cookie 或原始凭据。

成功仍要求 positive receipt；失败 receipt 只增强定位能力，绝不能被解释为 Provider 成功。
收据缺失或无效时报告必须明确 `egress_receipt_status=invalid`，并保持 Canary failure。

## 嵌套诊断透传

### 问题

内层 `codex_bridge.py` 已输出闭合 JSON 诊断；外层进程看到前缀文本后再次运行字符串分类，
最终把具体 stage/code 压缩为 `provider/unknown_nonzero_exit`。

### 新合同

外层只在匹配精确前缀、字节上限、封闭 Schema 和 self-consistent digest 时接受内层诊断。
允许透传字段仅为：

```text
schema_version
stage
code
retryable
return_code
byte_count
raw_digest
```

任何额外字段、非法类型、无效 digest、多个诊断、截断 JSON 或超限 stderr 均拒绝透传，并回退到
外层自己的闭合 `unknown_nonzero_exit`。不得透传原始 stderr、Provider body、argv 或环境。

最终报告必须同时区分：

- outer process return code；
- accepted inner diagnostic（如有）；
- Egress Receipt 派生状态；
- conservative model-call-start fact。

## 数据流

```text
bounded Home
  -> safe auth-mode metadata (chatgpt)
  -> e3 route/auth compatibility check
  -> exact argv + endpoint/network/guard digests
  -> zero-model source-bound review
  -> root-owned deployment
  -> independent deployment/live-binding review
  -> fresh Authority Attestation
  -> fresh one-time user authorization
  -> one e3 Canary attempt
  -> closed process fact + closed egress receipt + closed diagnostic
  -> generation termination
```

任一箭头失败都停止，不允许同 Generation 重试。

## TDD 验收

实施必须先添加会失败的测试，再写生产代码。最低测试集合如下。

### Generation

- e2 为 terminal，不允许新的 live authorization；
- e3 是唯一 live Generation；
- e1/e2 的 evidence、nonce、receipt、Attestation 不能作为 e3 predecessor；
- e3 失败后跨 root 或新 nonce 重试仍被拒绝。

### Auth/route

- `chatgpt` + `chatgpt.com:443` + exact SNI 通过；
- `chatgpt` + `api.openai.com` 拒绝；
- `api_key`、`unavailable`、未知 auth mode 拒绝；
- Candidate argv、环境和材料中不出现 credential 内容；
- Host/SNI/端口/Policy/Guard/authorization 任一漂移均拒绝。

### Egress evidence

- positive、denied、no-connection、upstream-failure 收据均可闭合重建；
- 只有 positive receipt 能支持 Canary success；
- denied/invalid/missing receipt 永远不能支持 success；
- 失败报告必须绑定 closed receipt digest 或明确 invalid 状态；
- receipt 计数守恒、Policy digest、limits、close state 和 Artifact digest 被独立复算。

### Diagnostic

- 合法内层闭合诊断能保留具体 stage/code；
- 伪造 prefix、额外字段、错误 digest、多段 JSON、超限和原始 secret 均被拒绝；
- 外层回退诊断仍闭合且不含原文；
- inner diagnostic 与 egress status 冲突时保持 failure，并标记 evidence conflict，不能自动改写
  Provider 结论。

### 回归

- Stage-D focused tests；
- Stage-D full discovery/Test Receipt；
- `python -m compileall`；
- repository self-check；
- e1/e2 historical artifacts 仍可读取但不可授权；
- 不修改 `experiments/generic-harness-benchmark/` 的 G10/R21 基线。

## 实施和发布顺序

1. 写实施计划，冻结文件和测试清单。
2. TDD 实现 e3 Generation、Endpoint/Auth Contract、失败 Receipt 和诊断透传。
3. 只运行本地与 fake-upstream 零模型验证。
4. 更新新的 e3 materials/readiness/run-manifest/Test Receipt；历史 e1/e2 工件保持不可变。
5. 提交并推送精确源码。
6. 对精确 HEAD 做隔离 source-bound review。
7. root-owned 部署新的 runtime，并做零模型 deployment/live-binding review。
8. 刷新 Completion Authority Attestation。
9. 由用户单独审核并授权一次 e3 Canary。
10. 最多执行一次、最多一个 model-call start；无论成功或失败都终止 e3。

在第 9 步之前不得创建可消费的 Canary permit；第 10 步之后不得自动进入 Screen。

## 非目标与剩余主张边界

本轮不实现或不授权：

- API-key 路由自动回退；
- 双 Host/通配域名；
- TLS interception 或 HTTP path enforcement；
- Provider Epoch、Catalog 或 Provider 健康证明；
- Screen、Formal、M0、M1、M2、Instrument Attestation；
- WorkBuddyBench、Evolver、Probation、Production；
- 自动重试或自动提升相位。

e3 Canary 即使成功，也只证明冻结客户端、bounded Home、精确 Host/SNI、当前运行环境和单次
Transport 路径在该时刻可用。它不证明模型质量、长期稳定性、跨 Provider 泛化或生产安全。
