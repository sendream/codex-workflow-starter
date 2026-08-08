# Stage-D e4 Screen Shadow Gate Design

**Date:** 2026-08-09

**Status:** accepted design for a local implementation plan; runtime not implemented, external execution not authorized

**Generation:** `ghb-stage-d-g10-gpt-5p6-sol-high-e4`

## 1. 结论与本轮终点

本轮采用 successor generation `ghb-stage-d-g10-gpt-5p6-sol-high-e4`。e3 从未进入 live，记为
`superseded-before-live / historical-parse-only`，不记 terminal failure，也不再接受任何新 live
authorization。e3 的 source-only review PASS 仍是历史源码证据，但不能授权 e4，也不能被解释为
push、host-bound、Canary 或 Screen readiness。

本轮唯一允许达到的外部终点是：同一个最终冻结 e4 candidate 上，完成一次 Transport Canary，随后
完成一批 40-trial Stage-D Screen shadow，并由独立 reviewer 复核 Screen 证据，然后强制停止。整个
外部执行窗口最多 `1 + 40 = 41` 次保守模型调用。这个终点只称为 **provider-backed Stage-D Screen
shadow evidence**；因为本仓库不是业务仓库、用户未提供真实业务项目路径，所以不得称为真实业务
生产试点、生产验证、生产流量或 production readiness。

Formal admission 的闭合验证路径可在 e4 runtime 中实现并以零模型测试覆盖，避免 Screen 后再改
phase code；但本轮不运行 Formal 120。M1、M2 qualification、Deployment Experiment Protocol、
probation、WorkBuddyBench、Evolver 与任何 production rollout 全部保持 `blocked`。

## 2. 为什么必须新建 e4

当前 e3 合同把 Generation、授权 phase、route/readiness schema 和 Canary receipt 绑定到旧代码。
为 Screen 增加 admission、per-trial evidence root 和 Receipt v3 会改变 live phase code 与可验证摘要。
如果先执行 e3 Canary 再改代码，e3 receipt 不能作为 e4 Screen 的同代 predecessor，且 source、manifest、
route、host 与 Authority 绑定都会失效，必须重复 Canary。故顺序必须是：先完成并复核全部 e4 runtime
变化，最终冻结一次，再在这一个精确冻结候选上依次运行 Canary 与 Screen。

备选方案均拒绝：

- 先跑 e3 Canary 再补 Screen：破坏同代 predecessor 和 immutable candidate 约束。
- 让 e3 live validator 同时接受 e3/e4：扩大 live 接受面，并使 historical parse 变成历史执行许可。
- 本轮直接推进 Formal/M2/probation：缺少真实业务项目、正式样本与部署实验协议，且超出最短审查优先路线。

## 3. 权威状态与声明边界

Task 0 完成后仅建立书面设计和 TDD 路线，不建立 runtime、push、host、Authority 或 live 资格。
后续状态单向推进：

1. `e4-plan-only`
2. `e4-local-implementation-review-complete`
3. `e4-final-candidate-frozen`
4. `e4-clean-evidence-review-complete`
5. `e4-pushed-and-remote-reviewed`
6. `e4-host-bound-and-authority-complete`
7. `e4-canary-pass`
8. `e4-screen-admitted`
9. `e4-screen-shadow-review-complete / stop`

任一步未通过都不能跳级。Task 15 的最佳结论也只是
`screen-shadow-reviewed / eligible-to-request-separate-formal-authorization`，不是 Formal、M1、M2、
probation 或 production PASS。

## 4. 冻结执行图

```text
local TDD + task reviews
        |
        v
final e4 freeze (Task 9; runtime immutable afterwards)
        |
        v
clean evidence + independent source review (Task 10)
        |
        v
separately authorized push + remote review (Task 11)
        |
        v
host deploy + bounded Home + Completion Authority (Task 12)
        |
        v
fresh one-time Canary permit -> 1 Canary (Task 13)
        |
        v
fresh Screen admission bundle + independent review + Screen permit (Task 14)
        |
        v
40 Screen shadow trials + independent review (Task 15)
        |
        v
MANDATORY STOP
```

Task 9 之后禁止修改 `tools/ghb_phase1b/`、相关 runtime tests、benchmark、authorization schema 或
live operator logic。若任何此类字节变化，所有 Task 9 之后的 evidence、push/host 绑定、Authority、
permit 与 live 结果立即 stale，必须新建 successor generation；不得在 e4 内“补一个小修复”后继续。

## 5. e4 合同版本与历史读取

| object | e4 live version | historical rule |
|---|---:|---|
| Generation / Auth Route | route contract v2 | e3 v1 只读解析；live admission 只接受 e4 v2 |
| Route Readiness / Readiness Manifest | v3 | 旧版可供审计读取，不可用于 e4 live |
| Transport Canary report | v3 | e3 v2 只读解析 |
| persisted Canary receipt | v2 | e3 v1 只读解析 |
| Egress Receipt | v3 | v2 可历史解析；e4 live 必须 v3 |
| Phase Admission Bundle | v1 | e3 不存在，不允许合成 |

Network Policy 与 Egress Guard 若网络语义不变可保留 v2 schema，但其 digest 必须绑定 e4 route contract，
live validator 必须拒绝 e3 digest。兼容读取器与 live admission verifier 必须分开：兼容意味着可解释旧
记录，不意味着可执行旧 Generation。

## 6. Phase Admission Bundle

Provider Epoch/Catalog 在当前 ChatGPT 路径不可获得时，不得伪造 backend identity。e4 引入闭合的
`stage_d_phase_admission_bundle_v1`，只证明在一个短窗口内，前置结果、已接受的 provider observation
与同一冻结 candidate 一致。它的最强 claim 固定为 `accepted-not-backend-verified`。

Canonical bundle 为 closed schema，至少包含：

| field | contract |
|---|---|
| `record_type` | exact `stage_d_phase_admission_bundle_v1` |
| `schema_version` | exact `1` |
| `authorization_phase` | exact `screen` or `formal` |
| `experiment_generation` | exact e4 |
| `model`, `reasoning_effort` | exact `gpt-5.6-sol`, `high` |
| `backend_identity_status` | exact `accepted-not-backend-verified` |
| `provider_observation`, `provider_observation_digest` | closed accepted observation and canonical digest; no secret bytes |
| `source_digest`, `runtime_commit`, `manifest_digest` | exact final freeze |
| `endpoint_digest`, `configuration_digest`, `resource_contract_digest` | exact host-bound contracts |
| `auth_metadata_digest`, `provider_home_digest`, `auth_route_contract_digest` | exact bounded ChatGPT route |
| `network_policy_digest`, `egress_guard_digest` | exact e4 guard boundary |
| `predecessor_receipt_digest` | Screen binds exact successful Canary; Formal binds exact Screen report |
| `predecessor_review_digest` | Screen may be null by schema; Formal must bind independent Screen review |
| `observed_at_utc`, `expires_at_utc` | canonical UTC timestamps |
| `max_observation_age_seconds` | exact `900` |
| `self_digest` | digest over canonical record without this field |

Screen 和 Formal 分别需要 fresh bundle，不能复用。bundle 在 issuance 和 live consumption 两次检查
`observed_at <= now <= expires_at` 且窗口不超过 900 秒；时钟回退、未来 observation、缺字段、额外字段、
phase/generation/model/digest/predecessor 不一致一律 fail closed。authorization packet 另绑定
`phase_admission_bundle_digest` 和独立 `phase_admission_review_digest`。bundle/review 不是 permit，
permit 不是 user authorization，readiness 也不是以上任一对象。

## 7. 相位授权

| phase | `model_digest_kind` | predecessor | admission bundle | call cap |
|---|---|---|---|---:|
| Canary | `route-contract` | null | prohibited | 1 |
| Screen | `provider-drift-bundle` | exact successful e4 Canary receipt | fresh Screen bundle + independent review | 40 |
| Formal | `provider-drift-bundle` | exact Screen report + independent Screen review | fresh Formal bundle + independent review | 120, dormant this round |

三相必须使用不同 authorization domain、nonce registry、phase scope 和 permit。Canary PASS 不自动签发
Screen；Screen PASS 不自动签发 Formal。任何 permit 的签发、验证、消费均需对应阶段的明确用户授权，
并绑定 exact pushed commit、host evidence、Authority attestation 和上述 phase inputs。

## 8. Per-trial Evidence Root 与 Egress Receipt v3

每个 live 调用必须拥有唯一、预先分配、不可复用的 evidence root：

```text
<generation-root>/<phase>/<run-id>/<zero-padded-call-index>-<trial-id-digest-prefix>/
```

协调器必须把该 root 显式传入 `AgentRequest.evidence_root`。不得使用共享 root、临时默认 root 或由
Adapter 猜测 root。创建时要求父目录 owner/mode/type 正确、目标不存在、无 symlink；调用后以
descriptor-relative 方式读取并封存。Screen 的 40 个 roots 必须彼此不同，且任何 duplicate trial id、
index gap、root reuse、existing leaf、owner/mode drift 都在出站前拒绝。

Egress Receipt v3 在 v2 的 route/policy/guard/request/response/diagnostic 绑定基础上增加：

- `authorization_phase`
- `trial_id_digest`
- `call_index`
- `schedule_digest`

Receipt 的 closed schema、canonical bytes、atomic persistence 与 failure-path 持久化保持强制。每条
Screen result 必须一一绑定 schedule slot、phase permit consumption 和唯一 evidence root。协调器汇总
只能引用 receipt digest，不能重新解释裸 stderr。`outer-stderr.bin`、receipt、diagnostic、request 与
response leaf 都位于该 trial root，避免 40 调用覆盖或混写。

## 9. Screen shadow 执行合同

Screen schedule 在 Task 9 前冻结，为 40 个预注册 trial；Task 15 只执行该 schedule。禁止 adaptive
selection、追加试验、失败后重跑、把 Canary 计入 Screen 40，或用一个 trial 替换另一个 trial。
仅当预注册合同已定义、且证据证明模型调用从未开始的基础设施失败，才允许在同一 slot 内执行一次
mechanical replacement；replacement 仍受总模型调用硬上限 40，原失败和 replacement 都保留，且
独立 reviewer 必须判定其合同满足。无法证明未启动模型调用时按已消费计数并停止。

Screen 报告必须证明：恰好 40 个预注册 slot，至多 40 次模型调用，trial/evidence-root/Receipt/permit
consumption 一一对应，所有派生计数守恒，无 active worker，source/runtime/route/host/Authority/
admission digests 全程不漂移。独立 reviewer 复算报告和 receipts 后才可给 Screen shadow verdict。

## 10. 代码与提交边界

Task 1–8 每个任务遵循 RED→GREEN→focused regression→独立 review→单独提交；review 发现的 Critical、
Important 必须在进入下一任务前修复并复审。Minor 默认登记并后置，只有当 Minor 影响 admission、证据
完整性、secret boundary、replay、调用上限或 claim truthfulness 时升级为 Important，当前任务内修复。

Task 9 是最后一次 runtime freeze。Task 10 以后：

- runtime、runtime tests、starter-pack 与 benchmark 全部只读；
- evidence/root-state 提交不能夹带源码；
- push、host、Authority、Canary、Screen admission、Screen execution 均为不同外部动作和 review gate；
- 每个外部阶段只允许执行其任务明确列出的动作，前一阶段通过不推导后一阶段授权。

Task 0 只允许本设计、配套 implementation plan、根三文件与 ignored SDD report；不允许修改 runtime、
starter、benchmark 或 evidence JSON，也不允许任何外部动作。

## 11. 用户/运维唯一不可代理材料

自动化可以生成非机密草案、验证 schema/digest、运行 fake-upstream 测试并准备命令，但不能替代以下
用户/运维输入：

1. 每个外部动作的明确授权：push、host/root 部署与 Authority 操作、Canary、Screen admission/permit、
   Screen40，彼此独立；
2. exact remote 与 branch/ref 目标，以及 pushed commit 的远端 review 结论；
3. 真实 host 上由 owner/root 产生的 deployment、bounded Home、CLI/config/resource、network guard 与
   Completion Authority evidence；凭据本身不得进入仓库或交给文档代理；
4. provider observation 的真实采集事实和独立 admission review；当 backend epoch 不可得时只能接受
   `accepted-not-backend-verified`，不能由代理补写 backend identity；
5. Canary 和 Screen 的一次性明确执行授权、实际非机密结果及独立 Screen reviewer verdict；
6. 若未来进入 Formal/M2/probation，必须另给真实业务项目路径、业务任务/样本边界、owner、回滚标准与
   Deployment Experiment Protocol。当前这些材料全部不存在。

## 12. 停止条件

任一条件成立立即停止，且不自动重试或推进：

- 任何 schema、Generation、phase、source/runtime/route/host/Authority digest 不一致；
- e3 对象进入 e4 live admission，或 historical parser 被用作 live validator；
- evidence root 不唯一、不安全、已存在或 Receipt v3 不可完整持久化；
- admission bundle 过期、未独立复核，或 provider observation 超出可声明范围；
- 缺少该阶段明确用户授权，permit 不存在/失效/已消费，或调用/时间上限无法强制；
- Canary 非 PASS：e4 terminal，Screen 不得开始；
- Screen 任一调用无法归因、计数不守恒、超过 40，或出现未预注册 adaptive retry；
- Task 9 后 runtime 发生任何变化；
- 独立 reviewer 给出 unresolved Critical/Important；
- Task 15 review 完成，无论结果均 STOP，不进入 Formal。

## 13. 验收标准

设计实施完成的本地标准是：e4 live validator only、e3 historical-only、Receipt v3/per-trial root、三相
授权和 drift bundle 均有正负 TDD 覆盖；完整 Stage-D 测试、compileall、traceability、active migration、
repository self-check、diff check 与 benchmark immutable check 通过；最终 candidate 被 Task 9 冻结且
随后无 runtime delta。

本轮外部终点的标准是：exact frozen e4 在各自独立授权下完成 1 Canary 和至多 40 Screen calls，
Screen 证据被独立复核，随后记录 mandatory STOP。没有实际执行及证据前，任何文档不得把对应状态
写成 PASS。
