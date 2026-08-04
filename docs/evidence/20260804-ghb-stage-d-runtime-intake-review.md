# Stage-D Runtime Intake Review

状态：`PARTIAL-PASS / INCOMPLETE / NOT-AUTHORIZED`

本记录只包含本地非机密 runtime 元数据；未读取、未哈希或提交 Provider Home 中的
`auth.json`/`config.toml` 内容，未访问 Provider，未生成 permit。

## Source binding

```text
review checkout: pending fresh review for 81f0049dc46391e06b4cb67dd4edbfbbf117e3fd
runtime implementation: 81f0049dc46391e06b4cb67dd4edbfbbf117e3fd
stage-d source digest: sha256:79bc3c9e47f2782a7c7a9c1b0b5f6ad6db2b6bf1fba11c7b8a3b2c51e221263f
```

## Locally verified executable identities

```json
{
  "outer_executable": {
    "invoked_path": "/usr/bin/python3",
    "proposed_resolved_path": "/usr/bin/python3.12",
    "regular": true,
    "executable": true,
    "single_link": true,
    "digest": "sha256:1643dacd9feaedc58f3cc581e4d22577dfe25c09b10282936186ccf0f2e61118"
  },
  "bridge": {
    "path": "/home/lsy/code/codex-workflow/tools/ghb_phase1b/codex_bridge.py",
    "regular": true,
    "single_link": true,
    "digest": "sha256:7f7c8d16e3549a8d6f59d409fbd4b010d389c17c9f51742165e3474470e7c718",
    "binding": "covered-by-stage-d-source-digest"
  },
  "codex_executable": {
    "invoked_path": "/home/lsy/.nvm/versions/node/v22.22.2/bin/codex",
    "invoked_path_is_symlink": true,
    "proposed_resolved_path": "/home/lsy/.nvm/versions/node/v22.22.2/lib/node_modules/@openai/codex/bin/codex.js",
    "regular": true,
    "executable": true,
    "single_link": true,
    "digest": "sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477"
  }
}
```

## Provider Home shape

`/home/lsy/.codex` 当前不是可绑定的 bounded Home：顶层存在 allowlist 之外的历史、session、
cache 或日志类条目。`auth.json` 与 `config.toml` 的文件类型和权限元数据符合单文件
约束，但其内容没有被读取或哈希；因此不能生成 `codex_home_digest`。

后续必须由受控流程创建一个只含 `auth.json` 和可选 `config.toml` 的新 snapshot，再在
单独权限和外部确认下计算 digest。原始完整 Home 不得挂载或写入 argv。

## Pending exact argv (not approved)

```text
/usr/bin/python3.12
/home/lsy/code/codex-workflow/tools/ghb_phase1b/codex_bridge.py
--codex-executable
/home/lsy/.nvm/versions/node/v22.22.2/lib/node_modules/@openai/codex/bin/codex.js
--codex-home <PENDING_BOUNDED_HOME>
--codex-binary-digest
sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477
--codex-home-digest <PENDING_SECURE_HOME_DIGEST>
--timeout-seconds 120
--model gpt-5.6-sol
--reasoning-effort high
```

`approved_argv` 必须继续为 `null`，直到 bounded Home、endpoint/provider observation、完整
configuration/resource 合同和用户对唯一 Canary scope 的授权全部具备。Canary 可以明确记录
Provider Epoch unavailable；这不解除 Screen/Formal 的更强 drift 要求。

## Still external / unavailable

```text
endpoint: null
provider_observation: null
configuration_artifact: null
approved_argv: null
codex_home_digest: null
authorization_id: null
authorization_scope_digest: null
single_use_nonce: null
user_authorized: false
screen: forbidden
formal: forbidden
production: forbidden
```

本地 runtime intake 不能证明 endpoint、Provider observation 的真实性或 freshness，也不能
替代用户授权。真实 Canary 继续保持 NO-GO。
