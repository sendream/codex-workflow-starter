# Stage-D network-policy hardening (non-authorizing)

这是当前 e2 运行链的本地实现证据，不是 Canary 授权，也不是 Provider 调用证明。

- Runtime implementation commit: `2729d6ae7405016467a1585474445715d045d76b`
- Documentation/state binding: this record is committed separately and must be checked against the exact remote HEAD by the next source-bound reviewer.
- Stage-D source digest: `sha256:aec1ff994617a0c4204fc0d73cc6951284365d94d3448337e389e62ec7c9558b`
- Network policy digest: `sha256:704b7e76950276961b0b14b4eda527f4b1a1a80852b8d0523a263b0d0dc34fbe`
- Egress guard digest: `sha256:bc782238899d159dc1f74721a1204c1757a3bea74618fdd1d070261204e7612d`
- Local test result: `350 discovered / 349 executed / 1 skipped`
- Provider/API calls: `0`
- Credentials read: `false`

## 已实现

1. `codex exec` 的网络配置采用闭合、版本化的 OpenAI 域名 allowlist；缺失、重复或增加域名的 `-c` 覆盖会在 bridge 边界拒绝。
2. Configuration runtime artifact 绑定 `network_policy` 和其 digest；Manifest、Materials 和 runtime drift 校验都会重新计算该 digest。
3. 非 live 的 Bubblewrap 探针默认使用 `--unshare-net`；不会因为零模型探针而共享宿主网络。
4. live bridge 现在缺少 Host-owned egress guard 时 fail-closed，并统一使用 `--unshare-net`。
5. Host guard 只接受规范化 `CONNECT api.openai.com:443`；sandbox 内只通过 loopback→Unix socket relay 访问它。
6. 本机仅执行 Codex `--help` 配置解析探针和本地拒绝测试，确认当前 CLI 接受这些配置键；没有发送 Provider 请求。

## 尚未证明、因此继续硬阻断

- 受控 egress guard、配额、关闭语义和零模型端到端负向矩阵已通过本地测试，但尚未由新的独立 source-bound reviewer 审查；因此尚未把它升级为 live Canary 资格。
- 本地测试尚未、也不会调用真实 Provider；它们只验证 default-deny、Unix socket、`--unshare-net` 和策略摘要绑定。
- e2 尚未生成授权 packet，未读取凭据，未调用 Canary；Screen、Formal、M0、Attestation 和生产发布均保持阻断。

下一步应先完成材料/根状态 digest 收口，并由新的独立 `gpt-5.6-sol + max` reviewer 审查当前精确 HEAD；在 reviewer 明确通过且用户提供精确的一次性授权前，不得运行 e2 Canary。
