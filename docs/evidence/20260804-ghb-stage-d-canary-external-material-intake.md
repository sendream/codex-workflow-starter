# Stage-D Canary External Material Intake

本记录保留原始 intake 形状；Provider Epoch/Catalog 的当前规范已由
conditional provider observation contract supersede。Canary 可以显式记录 unavailable，
但不能把该状态当作 Provider freshness 或 Screen/Formal 资格。

状态：`FOR-USER-REVIEW / NOT-AUTHORIZED / NO-PERMIT`

说明：本文是早期外部事实收集模板；本地 Codex CLI、configuration/resource 和受控 Home
字段已在 [`20260805-ghb-stage-d-local-codex-cli-intake.md`](20260805-ghb-stage-d-local-codex-cli-intake.md)
中重新核验。本文保留的 `null`/`pending` 只表示当时尚未收到材料，不能覆盖后续记录；
Provider Epoch/Catalog 仍按条件合同保持 unavailable/null。

该文件只收集待外部确认的非机密事实，不是授权包，不含凭据，不触发 Provider
调用。绑定基线：

```text
review checkout: 2da820d8276761f7394db3d1edc2e71317071948
runtime implementation: 2878a5c91fee32c1f739627044c2f46e7d64bf55
stage-d source digest: sha256:f83bdbb7c2a5ee30e33c5070d1326fbd9e1ac9161686f41c149bb6cbd10d3577
generation: ghb-stage-d-g10-gpt-5p6-sol-high-e1
route: gpt-5.6-sol / high
```

## 需要用户或外部 Provider/control plane 提供

以下字段不得从日期、CLI 版本、模型名、旧实验或本地推测：

```json
{
  "endpoint": null,
  "protocol": null,
  "provider_id": null,
  "provider_epoch": null,
  "provider_epoch_source": null,
  "catalog_snapshot_id": null,
  "valid_from_utc": null,
  "expires_at_utc": null,
  "credential_material": "excluded"
}
```

`endpoint` 只能是非机密逻辑标识，不能含 URL、query、header 或 token。Provider
Epoch 必须来自外部权威 catalog/control plane，并带有效期或撤销边界。

## 本地固定的 configuration/resource 合同

Configuration 的固定部分：

```json
{
  "record_type": "stage_d_configuration_contract_v1",
  "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e1",
  "model": "gpt-5.6-sol",
  "reasoning_effort": "high",
  "endpoint_contract_digest": null,
  "argv_mode": "closed",
  "codex_exec": {
    "ignore_user_config": true,
    "ephemeral": true,
    "skip_git_repo_check": true,
    "sandbox": "read-only",
    "approval_policy": "never"
  },
  "outer_sandbox": "bubblewrap-read-scope-v1",
  "environment_allowlist": [],
  "provider_home_policy": {
    "allowed_files": ["auth.json", "config.toml"],
    "content_status": "excluded"
  }
}
```

Resource/token 合同固定为：

```json
{
  "record_type": "stage_d_resource_contract_v1",
  "canary_attempt_cap": 1,
  "canary_model_call_cap": 1,
  "canary_timeout_seconds": 120,
  "screen_trial_cap": 40,
  "formal_trial_cap": 120,
  "trial_timeout_seconds": 900,
  "adapter_stdout_max_bytes": 1048576,
  "adapter_stderr_max_bytes": 1048576,
  "provider_stderr_max_bytes": 65536,
  "prompt_max_bytes": 4194304,
  "response_max_bytes": 262144,
  "provider_home_file_max_bytes": 67108864,
  "provider_home_total_max_bytes": 134217728,
  "retry_same_permit": false,
  "token_accounting": {
    "mode": "unavailable",
    "source": "provider-explicit-only",
    "estimation_allowed": false,
    "missing_usage_action": "record-unavailable"
  }
}
```

当前 resource artifact 的本地 canonical digest 为：

```text
sha256:320c67871e0dd378951bd2a7a0b26a728f643f7a4e58f928ae646d1c0317edd3
```

不得用 wall time、日志、文本长度或模型自述推算 token；在独立 usage channel 出现前只能
使用 `unavailable`。

## Runtime argv / Provider Home 待补材料

```text
outer_executable_path: null
outer_executable_digest: null
bridge_entrypoint: null
codex_executable_path: null
codex_binary_digest: null
bounded_codex_home_path: null
codex_home_digest: null
```

符号化 argv 仅是待审模板，不是批准命令：

```text
<OUTER_EXECUTABLE>
<ABSOLUTE_REVIEW_CHECKOUT>/tools/ghb_phase1b/codex_bridge.py
--codex-executable <RESOLVED_REGULAR_CODEX_FILE>
--codex-home <BOUNDED_NON_SYMLINK_HOME>
--codex-binary-digest <LOCAL_SHA256>
--codex-home-digest <LOCAL_SHA256>
--timeout-seconds 120
--model gpt-5.6-sol
--reasoning-effort high
```

Provider Home 只允许 `auth.json` 和可选 `config.toml`，要求私有权限、regular file、无
symlink、无额外目录或历史文件；内容、token、session、cache、日志和 raw Provider 输出
永不进入本仓库。

## Canary-only authorization draft

该草案故意不能通过 live authorization validator：

```json
{
  "authorization_phase": "canary",
  "requested_model": "gpt-5.6-sol",
  "accepted_model": "gpt-5.6-sol",
  "reasoning_effort": "high",
  "stage_d_source_digest": "sha256:f83bdbb7c2a5ee30e33c5070d1326fbd9e1ac9161686f41c149bb6cbd10d3577",
  "resource_contract_digest": "sha256:320c67871e0dd378951bd2a7a0b26a728f643f7a4e58f928ae646d1c0317edd3",
  "screen_trial_cap": 40,
  "formal_trial_cap": 120,
  "authorization_id": null,
  "authorization_scope_digest": null,
  "single_use_nonce": null,
  "user_authorized": false
}
```

Scope guard：

```text
Canary: at most 1 attempt / 1 model call, not yet authorized
Screen: forbidden by this packet
Formal: forbidden by this packet
Production: forbidden by this packet
```

## Local completion checks after external facts arrive

本地只能在收到外部脱敏材料后重算 canonical digest、检查闭合字段、固定 generation/route、
验证 source/benchmark binding、argv/Home shape、zero-model readiness 和授权草案的空值
状态。它不能证明 endpoint/Provider Epoch 的真实性、凭据有效性或用户批准真实性。

在外部字段、fresh source-bound review 和用户对 exact Canary scope 的明确授权齐备前，
不得生成 phase permit、运行真实 Provider、启动 Screen/Formal 或宣称 M0/M1/M2。
