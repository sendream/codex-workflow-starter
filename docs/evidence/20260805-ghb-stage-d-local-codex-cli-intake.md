# Stage-D 本地 Codex CLI 非机密 Intake

状态：`LOCAL-METADATA-VERIFIED / NOT-AUTHORIZED / NO-PROVIDER-CALL`

本记录由独立 `gpt-5.6-sol + max` 子代理根据本机 Codex CLI 和仓库内确定性校验器整理。它只记录可复核的运行元数据、摘要和边界；不记录 API key、token、cookie、session、auth 内容、缓存、日志或原始 Provider 输出。

## 已核验的本地运行元数据

```json
{
  "codex_cli_version": "codex-cli 0.146.0",
  "node_version": "v22.22.2",
  "python_path": "/usr/bin/python3.12",
  "python_digest": "sha256:1643dacd9feaedc58f3cc581e4d22577dfe25c09b10282936186ccf0f2e61118",
  "codex_executable": "/home/lsy/.nvm/versions/node/v22.22.2/lib/node_modules/@openai/codex/bin/codex.js",
  "codex_binary_digest": "sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477",
  "bridge_entrypoint": "/home/lsy/code/codex-workflow/tools/ghb_phase1b/codex_bridge.py",
  "bridge_digest": "sha256:c28edaaee06c4f41adbbb925e8bbea90a1093b29805e8269b8d7b745c08e057a",
  "network_policy_digest": "sha256:704b7e76950276961b0b14b4eda527f4b1a1a80852b8d0523a263b0d0dc34fbe",
  "egress_guard_digest": "sha256:bc782238899d159dc1f74721a1204c1757a3bea74618fdd1d070261204e7612d"
}
```

上述摘要来自本地文件的安全摘要计算，不代表已经调用 Provider，也不代表凭据有效。`gpt-5.6-sol/high` 路由仍由材料模板和固定 generation 约束。

## 受控 Provider Home

原始用户 Codex Home 含有额外 `tmp` 目录，不符合 Stage-D 仅允许 `auth.json` 和可选 `config.toml` 的 bounded Home 合同，因此没有直接绑定原始目录。

本次使用已生成的临时受控快照：

```text
path: /tmp/ghb-stage-d-g10-codex-home-r1
allowed_files: ["auth.json"]
content_status: excluded
digest: sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23
```

该快照路径属于本机临时状态；在任何未来 Canary 之前，必须重新检查目录存在性、权限、允许文件集合和摘要，并将最新快照绑定到一次性授权的 exact argv。这里的摘要是由允许文件内容和元数据派生的哈希；材料只保存摘要，不保存文件原文。

## 已填入材料模板的字段

`20260804-ghb-stage-d-canary-materials-template.json` 已补齐：

* configuration artifact 及 canonical digest：`sha256:e592e555b3fa8906cec2c5b7c14a4f4e7c79e04114009b602efcdf1f96e59733`；
* resource artifact 及 canonical digest：`sha256:320c67871e0dd378951bd2a7a0b26a728f643f7a4e58f928ae646d1c0317edd3`；
* Python、Codex CLI、bridge、受控 Home 摘要；
* closed approved argv（仍只作为未授权材料）；
* token accounting 继续为 `unavailable`，禁止估算；
* Provider Epoch/Catalog 继续显式为 `unavailable/null`，没有从本地 CLI 推测。

材料仍保持：

```text
status=prepared-not-authorized
Provider call=0
Canary/Screen/Formal=false
credential_material=excluded
```

## 未完成且仍硬阻断的事项

1. 原始临时快照必须在实际 Canary 前重新创建和复核，不能把 `/tmp` 路径当作长期稳定凭据绑定。
2. 外部 Completion Authority 的 probe/prepare/commit/verify/abort/restart/reject 矩阵仍缺失。
3. 外部 operator/process attestation、独立 source-bound pre-live review 和 exact scope authorization 仍缺失。
4. Provider Epoch/Catalog 不可观察只表示接口没有可验证 immutable epoch/catalog id；不构成 Provider freshness、健康或 Screen/Formal 资格。
5. 任何真实 Provider、Canary、Screen 或 Formal 仍需另行授权；本 Intake 不产生 permit。
