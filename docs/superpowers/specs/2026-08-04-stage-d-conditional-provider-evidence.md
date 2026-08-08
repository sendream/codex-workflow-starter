# Stage-D 条件式 Provider Evidence Contract

状态：已批准进入实现；本规格只覆盖 Transport Canary 的材料和授权语义，不授权真实模型调用。

## 目的

OpenAI 公共 API/CLI 不提供可由项目独立验证的不可变 Provider Epoch，也不保证提供 Provider 签发的 Catalog Snapshot ID。此类字段不能继续以普通非空字符串作为 Canary 的硬门禁，否则会把“没有公开证据”变成永久阻塞，或诱导使用形式占位值。

本规格将：

- Provider 观测与本地运行授权分开；
- 允许 Canary 明确记录 Provider Epoch 不可获得；
- 保留模型、Bridge、argv、Sandbox、Home、源码、配置、资源和凭据边界；
- 让 Screen/Formal 继续要求更强的 Provider 漂移证据；
- 把一年期配置档案有效期与一次性短期 Canary 授权分开。

## Endpoint Contract v2

Endpoint artifact 使用以下封闭字段：

~~~json
{
  "record_type": "stage_d_endpoint_contract_v2",
  "endpoint": "openai-public-api-v1",
  "protocol": "stage-d-bridge-v1",
  "provider_id": "openai",
  "provider_observation": {
    "provider_epoch": {
      "availability": "unavailable",
      "value": null,
      "source": "openai-public-surface-does-not-expose-immutable-epoch"
    },
    "catalog_snapshot": {
      "availability": "operator_observed",
      "id": null,
      "digest": "sha256:40c30179bc6a1d20d3b4ae267950dbe7f59f2329caf2efd7dd8737dbe3be60bf",
      "observed_at_utc": "2026-08-04T09:26:57.138116Z",
      "source": "operator-observed"
    }
  },
  "profile_validity": {
    "valid_from_utc": "2026-08-04T14:00:00Z",
    "expires_at_utc": "2027-08-04T14:00:00Z",
    "semantics": "local-profile-administrative-window"
  },
  "credential_material": "excluded"
}
~~~

Endpoint 是逻辑标识，不是 URL。URL 可以作为非权威辅助备注，但不进入 Endpoint Contract canonical digest。protocol 固定为 stage-d-bridge-v1。

Provider Epoch 的 availability 只有 available 或 unavailable。不可获得时 value 必须为 null，且 source 必须明确说明原因。禁止使用字符串 unavailable 伪装成 Epoch。

Catalog Snapshot 的 availability 可以是 provider_issued、operator_observed 或 unavailable。操作员观察到的 Catalog digest 只能证明本地观察事实，不等于 Provider 签发证明。

## Phase 语义

Transport Canary 允许：

- Provider Epoch unavailable；
- Catalog ID unavailable；
- Token usage unavailable。

但必须保留状态、来源、观察时间和本地 Catalog digest（若有），并把结果主张限制为“受控 Bridge/运行边界可执行性”。不能据此声称 Provider 后端稳定、跨时间模型一致或获得性能结论。

本规格原先要求 Screen/Formal 拥有 `provider_epoch.availability=available`，或实现并独立验证等价的
Provider drift bundle。该 **Screen phase statement** 对 e4 已由
`2026-08-09-stage-d-e4-screen-shadow-design.md` 的 short-lived same-route operator risk acceptance 合同取代；
其 exact claim 只能是
`short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity`，900 秒只限制 operator risk
acceptance 的使用窗口，不表示 Provider freshness、backend identity 或 epoch 可得。Formal execution 仍然
blocked；e4 本轮只允许 dormant pure parse/validate。

## 本地授权窗口

profile_validity 只是本地配置档案的管理窗口，可以按用户要求设置一年；它不表示 Provider 合同一年不变。

真实 Canary 还必须有独立的：

~~~json
{
  "authorization_phase": "canary",
  "authorization_valid_from_utc": "2026-08-04T14:00:00Z",
  "authorization_expires_at_utc": "2026-08-05T14:00:00Z",
  "single_use_nonce": "generated-per-run",
  "max_model_calls": 1
}
~~~

Canary 授权窗口最长 24 小时、只能使用一次。它不包含凭据，也不授权 Screen、Formal 或 Production。
