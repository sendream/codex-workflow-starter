# Stage-D e3 ChatGPT Canary Remediation Design

## 结论

Stage-D 不重试已经终止的 e2 Generation。下一轮提升为
`ghb-stage-d-g10-gpt-5p6-sol-high-e3`，并将运行合同从“OpenAI Public API + API-key
假设”修正为“当前冻结 Codex CLI 的 ChatGPT 登录模式 + 精确 ChatGPT Host 路由”。

本轮同时修复两个证据缺口：失败的 Egress Guard 收据必须可重建；内层 Codex Bridge
已经产生的闭合诊断不得被外层重新压缩成 `unknown_nonzero_exit`。

这份规格本身不授权编写实施计划或任何后续动作。只有规格复核通过且用户另行明确授权后，
下一阶段最多编写书面实施计划。它不授权修改测试或生产代码，不授权生成新的运行工件、
提交/推送实现、部署、Provider 调用、新 Canary、Screen、Formal、M0、Instrument Attestation
或生产。下文 TDD 与发布步骤都是未来实施合同，每个写入或外部阶段仍需后续明确授权。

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

运行时只允许从 bounded Home 产生以下安全投影：

```text
record_type = stage_d_codex_auth_metadata_v1
auth_contract_id = codex-cli-0.146.0-chatgpt
auth_mode = chatgpt
auth_metadata_digest
```

现有 `provider_home_digest/codex_home_digest` 继续作为单独的 opaque whole-home integrity
binding；它不属于 Auth Metadata 安全投影，也不得被解释为 token、账号或身份摘要。

专用解析器必须：

- 通过 no-follow regular-file FD 读取 `auth.json`，输入上限 `1 MiB`；
- 使用拒绝重复键的 JSON decoder，并要求顶层字段精确为
  `OPENAI_API_KEY/auth_mode/last_refresh/tokens`；
- 要求 `auth_mode == "chatgpt"`、`OPENAI_API_KEY == null`，且 `tokens` 精确包含
  `access_token/account_id/id_token/refresh_token`；任何模式共存或未知字段均拒绝；
- 只验证敏感字段的结构类型和存在性，不把值、长度或内容写入返回值、异常、日志或测试快照；
- 要求外部既有绑定 `provider_home_digest == codex_home_digest`；
- 将 `auth_metadata_digest` 定义为上述前三个非 digest 字段的 canonical JSON SHA-256，绝不把
  token/account/email 原始字节或 whole-home digest 纳入这个安全投影。

未知结构、重复键、超限、Symlink、多个 auth mode、缺失或不可读文件均使用不含输入细节的
固定错误 fail closed。`api_key` 和 `unavailable` 仅作为拒绝测试输入，不是 e3 的可接受输出。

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

## Endpoint、Auth Route、Network Policy 与 Egress Guard

现有 `stage_d_endpoint_contract_v2` 继续表示 Provider 表面和条件观察，不改变其历史语义。
e3 新增独立的 `stage_d_auth_egress_route_contract_v1`；它不是 Endpoint Contract 的替代品，
也不能被 e1/e2 validator 接受。字段集合精确为：

```text
record_type = stage_d_auth_egress_route_contract_v1
contract_id = stage-d-chatgpt-route-v1
experiment_generation = ghb-stage-d-g10-gpt-5p6-sol-high-e3
provider_id
endpoint_contract_digest
auth_mode
auth_metadata_digest
provider_home_digest
connect_host
connect_port
sni_host
path_observation
path_enforced
credential_material
self_digest
```

固定值为 `provider_id=openai`、`auth_mode=chatgpt`、
`connect_host/sni_host=chatgpt.com`、`connect_port=443`、
`path_observation=/backend-api`、`path_enforced=false`、`credential_material=excluded`。
`self_digest` 是去除自身后的 canonical JSON SHA-256。

Network Policy、Host Egress Guard、Guard Receipt 分别提升为新的 record type/identity：

```text
stage_d_openai_network_policy_v2 / stage-d-canary-chatgpt-endpoint-only-v2
stage_d_egress_guard_v2 / stage-d-chatgpt-egress-guard-v2
stage_d_egress_guard_receipt_v2
```

三者必须消费同一个 `auth_route_contract_digest`，不能分别硬编码或接受两个 Host。

### 跨层摘要传播

| layer | e3 新增并必须逐字段相等的绑定 |
|---|---|
| materials | 新增第四个 `contracts.auth_route`；configuration 绑定其 digest |
| manifest | `auth_mode`、`auth_metadata_digest`、`auth_route_contract_digest` |
| authorization packet/scope digest | 同上，并绑定 `provider_home_digest/codex_home_digest` |
| live boundary | 从 packet/manifest 重算并逐字段比较上述绑定 |
| approved Bridge argv | 传入完整 Generation、Provider、Endpoint/Auth/Home、Host/Port/SNI/Path 字段及 `auth_route_contract_digest`；Bridge 从这些值重建合同并逐字段比较 |
| readiness | 重读 bounded Home，重算安全投影和 route digest，model calls 保持 0 |
| Network Policy / Guard | 精确绑定 route digest、Host、port、SNI 与新的 policy/guard identity |
| Guard Receipt v2 | 绑定 route、Generation、authorization、nonce、boundary 与 guard instance |

e1/e2 只允许进入独立 historical parse-only validator；它们继续使用旧 record type/ID，且解析
成功也不能进入 live admission。live validator 只精确接受 e3 的新版本，禁止“新旧二选一”或
基于 Host 的动态分派。

Bridge 的 e3 argv/parser 合同精确新增下列值；`record_type` 与 `contract_id` 是 parser 内的固定常量，
其余值均必须来自已验证的 authorization/live boundary，而不是 Bridge 自行探测或补默认值：

```text
--experiment-generation ghb-stage-d-g10-gpt-5p6-sol-high-e3
--provider-id openai
--endpoint-contract-digest <sha256>
--auth-mode chatgpt
--auth-metadata-digest <sha256>
--provider-home-digest <sha256>
--connect-host chatgpt.com
--connect-port 443
--sni-host chatgpt.com
--path-observation /backend-api
--path-enforced false
--credential-material excluded
--auth-route-contract-digest <sha256>
```

Bridge 必须用上述值和固定常量重建 canonical Route Contract，重算 `self_digest`，并要求它与
`--auth-route-contract-digest`、manifest、authorization、live boundary、Network Policy 和 Guard
持有的 digest 全部相等。缺字段、重复参数、未知参数、短 Generation 名、默认值或任一不等均在
启动 Codex CLI 前失败。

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
Host 必须把完整 canonical Artifact 原子写入
`<canary-root>/egress/guard-receipt-v2.json`：同目录临时文件、`fsync(file)`、rename、
`fsync(parent)`，拒绝 Symlink/Hardlink/非普通文件。写入发生在 Adapter `finally` 中，晚于
Guard close/snapshot，早于 Canary report 和 Generation termination。

Receipt v2 精确字段为：

```text
record_type
guard_id
guard_instance_id
experiment_generation
authorization_id
authorization_scope_digest
single_use_nonce_digest
boundary_digest
auth_route_contract_digest
policy_digest
state
limits
counters
self_digest
```

`limits` 和 `counters` 继承现有 v1 的完整闭合字段集合；不存在的
`connections_accepted` 不得进入 v2。`guard_instance_id` 是每次 Guard 启动生成的不可预测
128-bit 随机值的 SHA-256 标识，只用于区分实例，不作为授权。`self_digest` 是去除自身后的
canonical JSON SHA-256。Canary report 另外绑定完整文件字节的 `egress_artifact_file_digest`。

### 总且互斥的状态派生

Validator 先验证 Schema、self digest、file digest、`state=closed`、limits、counter conservation
以及所有 attempt/route bindings；任何失败直接得到 `invalid`。其余状态按以下顺序唯一派生：

1. `mixed`：任意两个负向类别同时出现，或正向 tunnel/bytes 与任一负向类别并存；
2. `policy_denied`：只有 `requests_denied > 0`；
3. `guard_rejected`：只有 connection rejection 或任一 byte/time/shutdown termination；
4. `upstream_failure`：只有 `upstream_failures > 0`；
5. `positive`：admitted 至少 1、completed 等于 admitted、tunnel 至少 1、bytes 大于 0，且所有
   rejection/denial/upstream/termination 为 0、active/workers 为 0；
6. `no_connection`：所有工作、字节、拒绝、失败与 termination counter 都为 0；
7. 其他未解释组合：`invalid`。

报告字段为 `egress_receipt_status = positive | policy_denied | guard_rejected |
upstream_failure | no_connection | mixed | invalid`、`egress_receipt_self_digest` 和
`egress_artifact_file_digest`。这些值必须由 Validator 从 Artifact 机械派生，不能由 Adapter/Runner
自报。Artifact 不保存 CONNECT payload、HTTP body、token、cookie 或原始凭据。

成功仍要求 positive receipt；失败 receipt 只增强定位能力，绝不能被解释为 Provider 成功。
收据缺失、无法原子落盘或无效时报告必须明确 `egress_receipt_status=invalid`，并保持 Canary
failure；若连安全 Artifact 都无法保存，termination 仍需记录固定的 receipt-persistence failure code。

## 嵌套诊断透传

### 问题

内层 `codex_bridge.py` 已输出闭合 JSON 诊断；外层进程看到前缀文本后再次运行字符串分类，
最终把具体 stage/code 压缩为 `provider/unknown_nonzero_exit`。

### 新合同

Bridge v2 失败输出必须是完整 stderr：精确 ASCII 前缀
`stage-d-codex-bridge-v2:` + 一份 canonical JSON + 单个 `\n` + EOF，总长不超过 `4096`
bytes。任何前后附加字节、多行、多份 JSON 或截断均不允许透传。

inner envelope 是 closed JSON object，精确字段和 JSON 类型为：

```text
record_type: string = stage_d_bridge_failure_envelope_v2
failure_schema: string = stage-d-failure-v1
stage: string from closed failure registry
code: string from closed failure registry
retryable: boolean
bridge_exit_code: integer = 2
codex_process_return_code: integer | null
codex_stderr_byte_count: non-negative integer
codex_stderr_raw_digest: string matching sha256:<64 lowercase hex>
diagnostic_digest: string matching sha256:<64 lowercase hex>
```

`diagnostic_digest` 是 envelope 去除自身后的 canonical JSON SHA-256，可由外层重算。
`codex_stderr_raw_digest` 只是 source-bound Bridge 对 Codex 子进程 stderr 的声明，外层无法也不得
伪称独立重算它。`codex_process_return_code` 是 Codex 子进程身份；未观察到稳定 wait status 时为
null，否则为实际整数。`bridge_exit_code` 是 Bridge 对外承诺的进程退出码，v2 固定为 2；外层只把
它与 Bridge OS process fact 比较，绝不能拿 Codex return code 与 Bridge return code 比较。
stage/code/retryable 必须继续使用现有闭合 registry。

任何额外字段、非法类型、无效 digest、多个诊断、截断 JSON 或超限 stderr 均拒绝透传，并回退到
外层自己的闭合 `unknown_nonzero_exit`。不得透传原始 stderr、Provider body、argv 或环境。

`stage-d-transport-canary-v2` 最终报告必须使用三个独立对象：

```text
outer_process_fact = {
  return_code: integer | null,
  timed_out: boolean,
  overflow: boolean,
  stderr_byte_count: non-negative integer,
  stderr_digest: sha256
}
inner_diagnostic = {
  status = accepted | rejected | absent,
  envelope = <closed envelope or null>,
  reason_codes = <JSON array of sorted unique registry strings>
}
evidence_conflict = {
  status = none | conflict,
  reason_codes = <JSON array of sorted unique registry strings>
}
```

三个对象都拒绝未知字段。`outer_process_fact.stderr_digest` 的 preimage 是 Host 在上限内持久化到
`outer-stderr.bin` 的精确 bytes；空文件使用标准空字节 SHA-256。若发生 overflow，文件只保留
上限内 bytes，`overflow=true` 记录额外 bytes 已被观察并触发终止，任何实现都不得把未持久化
bytes 计入 digest。`stderr_byte_count` 必须等于该文件长度。
`outer_process_fact.return_code=null` 当且仅当 Host 没有观察到 Bridge 的 OS wait status；观察到
任何正常退出或 signal status 时必须记录整数。null 不能与成功组合。

`inner_diagnostic.status` 的机械派生为：

- `absent`：`outer-stderr.bin` 为空，`envelope=null`，`reason_codes=[]`；
- `accepted`：精确匹配唯一 prefix + canonical JSON + 单换行 + EOF，字段、类型、registry 和
  `diagnostic_digest` 均有效，`envelope` 为该对象，`reason_codes=[]`；
- `rejected`：stderr 非空但不满足 accepted；`envelope=null`，`reason_codes` 只能从下列 registry
  取值：`non_diagnostic_stderr`、`multiple_diagnostics`、`diagnostic_too_large`、
  `diagnostic_truncated`、`diagnostic_noncanonical`、`diagnostic_schema_invalid`、
  `diagnostic_digest_invalid`。

`evidence_conflict.reason_codes` 只能从下列 registry 取值：

```text
diagnostic_on_zero_exit
rejected_diagnostic_on_zero_exit
diagnostic_bridge_exit_code_mismatch
diagnostic_with_timeout
diagnostic_with_overflow
success_with_missing_or_invalid_receipt
success_with_nonpositive_receipt
unclassified_evidence_tuple
```

其中 `accepted` inner 的 `bridge_exit_code` 必须等于 outer `return_code`；outer 为 0、null、timeout
或 overflow 时不得接受 inner。outer 成功且 inner accepted 产生 `diagnostic_on_zero_exit`，outer
成功且 inner rejected 产生 `rejected_diagnostic_on_zero_exit`。outer 表示成功却缺少/无效 Receipt
时只产生 `success_with_missing_or_invalid_receipt`；Receipt 有效但不是 strict-positive 时只产生
`success_with_nonpositive_receipt`，两者互斥。其余 reason predicate 可累计；reason codes 按 UTF-8
字节序排序并去重，JSON wire type 固定为 string array。集合非空时 status 必须为 `conflict`，为空
时必须为 `none`。

最终结果是一个总且有序的派生函数：

1. 先累计所有满足谓词的 conflict reason；任一 conflict → failure，
   `failure_derivation=evidence_conflict`；
2. 无 conflict，但 Receipt 缺失、无效或状态不是 `positive` → failure，
   `failure_derivation=receipt_failure`；
3. Receipt positive、outer 失败且 inner accepted → 使用 inner 的 stage/code/retryable，
   `failure_derivation=accepted_inner`；
4. Receipt positive、outer 失败且 inner absent/rejected → 使用 outer closed registry，
   `failure_derivation=outer_fallback`；
5. 只有 Receipt positive、outer return code 0、非 timeout、非 overflow、inner absent 时才是成功；
   成功记录的 `failure_stage/code/retryable/failure_derivation` 必须全部为 null。
6. 任何未被 1–5 唯一覆盖的 tuple 自动加入 `unclassified_evidence_tuple`，按步骤 1 失败；不得
   返回无 derivation 的记录。

outer return code、inner diagnostic、Receipt 状态和 conservative model-call-start fact 分别保留；
rejected inner 不能覆盖 outer，任何 conflict/receipt failure 都 fail closed，不能自动升级或改写成
Provider 已确认结论。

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

## 未来 TDD 验收（本规格不授权执行）

获得后续实施授权后，必须先添加会失败的测试，再写生产代码。最低测试集合如下。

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

- positive、policy_denied、guard_rejected、upstream_failure、no_connection、mixed、invalid
  收据均可闭合重建；
- 只有 positive receipt 能支持 Canary success；
- policy_denied/guard_rejected/upstream_failure/no_connection/mixed/invalid/missing receipt
  永远不能支持 success；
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

## 未来实施和发布顺序（每阶段需单独授权）

1. 规格复核通过且用户另行授权后，最多编写实施计划，冻结文件、Schema 和测试清单。
2. 用户另行授权后，TDD 实现 e3，并只运行本地/fake-upstream 零模型验证。
3. 验证通过后创建 immutable implementation commit；此提交不包含伪造的未来证据摘要。
4. 从该 implementation commit 的 clean checkout 重算 source digest、Test Receipt、materials、
   readiness 和 run manifest；生成独立 evidence/docs commit，且不得修改 runtime source。
5. 用户另行授权后推送 implementation 与 evidence 两个提交。
6. 隔离 reviewer 同时验证 runtime ancestor、evidence HEAD、clean checkout 和全部摘要重算。
7. 用户另行授权后做 root-owned 部署和零模型 deployment/live-binding review。
8. 用户另行授权后刷新 Completion Authority Attestation。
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
