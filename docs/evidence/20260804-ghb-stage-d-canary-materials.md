# Stage-D Canary 非机密材料包

## 当前基线

本材料包只描述真实 Canary 前的合同和检查，不构造授权、不读取凭据、不调用
Provider。当前固定基线：

```text
Runtime/evidence binding commit: 675e898cc341173b0f68e69b2cc3568a2838ceb2
Review checkout HEAD is supplied separately by the source-bound handoff.
Stage-D source digest: sha256:9e23f6cc41c178c62c28a2a55708ab996ccfa054ed26032f209eafd0c0096887
Generation: ghb-stage-d-g10-gpt-5p6-sol-high-e2
Route: gpt-5.6-sol / high
Frozen benchmark: 021ed4e0196d7149084f905453fae443510cf14e
Screen/Formal caps: 40 / 120
Local Stage-D tests: 348 discovered / 347 executed / 1 skipped (`installed Codex and bubblewrap are required` under the frozen minimal PATH)
Model calls so far: 0
Status: prepared-not-authorized / successor-generation-preflight / phase1b-blocked

The active e2 route-readiness artifact is
[`20260805-ghb-stage-d-e2-route-readiness.json`](20260805-ghb-stage-d-e2-route-readiness.json);
it is host-only, zero-model (`model_call_count=0`) and does not authorize a
Provider call.

The predecessor `ghb-stage-d-g10-gpt-5p6-sol-high-e1` consumed its one Canary
attempt and is terminal after `provider/unknown_nonzero_exit`; it must not be
reused. This document and its JSON template describe the fresh e2 draft only.
```

机器可校验的草案位于
[`20260804-ghb-stage-d-canary-materials-template.json`](20260804-ghb-stage-d-canary-materials-template.json)。
草案中的三个 phase 都固定为 `user_authorized=false`、`authorization_scope_digest=null`，
因此不能直接进入 live gate。

## 材料目录建议

```text
00-identity/       当前提交、source closure、冻结 benchmark 摘要
10-contracts/      endpoint、configuration、resource、token accounting
20-review/         source-bound pre-live review 及其上下文
30-runtime/        exact argv、runtime digest、Provider Home shape
40-manifest/       canonical manifest、artifact digest index
50-authorization/  三个 phase 的非执行草案和外部批准凭据摘要
60-execution/      Canary/Screen review 与 stop-decision 模板
```

这些目录应放在独立的 artifact root，不应放进 Provider Home、Task Agent workspace、
`.agent-state` 正式 Trial root 或仓库内的授权运行目录。

## 字段来源边界

### 本地自动生成

- Git HEAD 和 Stage-D source digest；
- frozen benchmark digest；
- resolved Codex/Node/Bubblewrap runtime digest；
- endpoint/configuration/resource canonical digest；
- manifest、schedule、report 和 authorization scope digest；
- zero-model readiness 与本地测试结果。

### 外部系统或用户提供

- 非机密 endpoint 标识和 protocol；
- Provider identity、带状态和来源的 Provider observation；Canary 可记录 Epoch unavailable，Screen/Formal 需要更强 drift evidence；
- 资源预算和 token accounting 决策；
- exact approved argv 的语义批准；
- 独立 reviewer 的身份和 source-bound 结论；
- 当前 phase 的明确批准、批准时间和失效/撤销边界。

### 联合生成

外部先提供语义合同和运行路径，本地再用统一 canonical JSON 重新计算 digest。任何
字段漂移都必须废弃当前 generation，不能在旧 scope 内回填。

### 永不进入材料包

API key、token、`auth.json` 内容、完整 Codex Home、session/cache/log、请求 header/query、
原始 Provider stderr 和模型输出正文。材料包只保存形状、来源、摘要和 digest。

## Canonical contract

所有 artifact 使用同一规则：

```text
UTF-8(json.dumps(value, sort_keys=true, separators=(",", ":"),
                 ensure_ascii=false, allow_nan=false))
→ sha256:<hex>
```

`tools.ghb_phase1b.materials` 提供 `canonical_material_bytes`、
`canonical_material_digest`、`validate_materials_draft` 和显式的
`validate_materials_runtime`。前者只验证非机密草案的结构、摘要绑定和安全路径语法，
不得打开 Codex Home 或读取凭据，因而可在 clean clone 中重放；后者只允许由 live
boundary 显式调用，用于重新检查当前主机上的 bridge、CLI 和 bounded Home 实体及内容摘要。
测试回执、独立 source review 和普通材料预检只能调用 draft validator；二者都不是
`validate_authorization_packet` 的替代品。

`token_accounting` 当前只能选择：

```json
{
  "mode": "unavailable",
  "source": "provider-explicit-only",
  "estimation_allowed": false,
  "missing_usage_action": "record-unavailable"
}
```

若要声明 `measured`，必须先有独立、可复核的 usage channel；不能从 wall time、日志或
模型自述推算。

### Model digest 的可选语义

Canary 材料可以记录两种互斥的模型绑定：

```text
immutable-artifact  → 有可独立验证的不可变模型/Provider artifact
route-contract      → Provider 不提供该 artifact 时，仅绑定一次 Canary 的精确路由合同
```

当前 OpenAI 公共接口只能使用第二种语义：`provider_epoch` 保持明确的
`unavailable`，并由 `route_contract_digest` 绑定 provider、endpoint、精确 model、
reasoning effort 和观察记录。它不是模型文件摘要，也不能支持 Screen、Formal 或
Production。任何把 `unavailable` 改成猜测的 epoch、`latest` 或模型名哈希的做法都应
被拒绝。

若把历史 G10 结果与当前 runtime review 组成 Canary composite，必须同时保留当前
runtime review 的 canonical record bytes，并由 validator 重新计算其 digest；只提供一个
无法重建的 review digest 不得生成 permit。

## Phase 草案边界

| Phase | 前置证据 | 本材料包中的状态 |
|---|---|---|
| Canary | 无前置 receipt/review | 未授权、nonce 为空 |
| Screen | Canary receipt | 等待真实 Canary |
| Formal | Screen receipt + 独立 Screen review | 等待 Screen |

每个 phase 必须使用独立 authorization id、一次性 nonce 和独立用户批准。当前模板只
保存占位符，不生成任何可执行 permit。

## 执行前硬停止

以下任一项成立，都必须停止：

1. source、manifest、argv、runtime 或 Provider Home digest 漂移；
2. 缺少 endpoint、Provider observation 或 configuration/resource 合同；Screen/Formal 缺少 available Epoch 或等价 drift bundle；
3. 没有 fresh source-bound pre-live review；
4. `user_authorized` 不是针对精确 phase scope 的明确批准；
5. 任何 credential、session、cache、log 或 raw provider output 进入材料包；
6. Canary 超时、零调用、格式错误、绑定不一致或非 clean exit；
7. Screen 不是恰好 40 个唯一且通过的 Trial；
8. 未完成独立 Screen review 就尝试 Formal；
9. 试图复用 Terra/xhigh、旧 generation、旧 nonce、旧 receipt 或旧授权。

## 仍需在真实执行前决定的编排问题

phase permit nonce 使用固定、持久且权限受控的 authority root；Canary
receipt 现在同时写入无明文 nonce 的持久化 receipt 和 source-record，Screen
可以在新的进程中重新加载并一次性消费它。任何 receipt、source、generation
或 authorization digest 漂移都会 fail-closed。

## 正确的下一步

1. 由外部系统补齐非机密 contracts，并由本地重新计算 digest；
2. 获取针对当前 HEAD/source digest 的独立 pre-live review；
3. 由用户批准唯一 Canary scope；
4. 只运行一次 Transport Canary，并独立复核；
5. Canary 通过后再创建独立 Screen authorization；
6. Screen 失败即停止，不能进入 Formal；
7. Formal 需要新的用户批准和独立 Screen review。

任何阶段都不能据此自动推出 M0、M1、M2、生产安全或跨项目泛化结论。
## 外部 Completion Authority

真实 Canary 仍需要独立服务进程和跨 UID/GID 运行合同；当前仅完成代码合同，尚未部署。详细要求见
[`20260805-ghb-stage-d-completion-authority-deployment-contract.md`](20260805-ghb-stage-d-completion-authority-deployment-contract.md)。
