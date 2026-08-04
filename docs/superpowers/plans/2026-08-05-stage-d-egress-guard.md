# Stage-D 受控 egress guard TDD 实施计划

## 目标

把 live Stage-D bridge 从 `--share-net` 改为：

```text
Candidate / Codex
  └─ unshare-net
       └─ loopback-only HTTP CONNECT bridge
            └─ host-owned Unix socket
                 └─ host egress guard
                      └─ 仅 api.openai.com:443
```

Guard 默认拒绝所有非批准目标；网络策略、Guard 合同、Runtime Artifact 和
授权边界必须绑定摘要。此计划不调用 Provider、不读取凭据、不生成 Canary 授权。

## Phase 1：RED

1. 增加 Guard 合同与 digest 测试。
2. 增加目标校验测试：其他域名、端口、原始 IP、IPv6、绝对 URL、缺失 CONNECT 均拒绝。
3. 增加 Unix guard 实际拒绝测试。
4. 增加 live sandbox 没有 guard 时 fail-closed 测试。
5. 增加 `--unshare-net`、代理环境、socket mount 和策略漂移负例。

## Phase 2：GREEN

1. 实现 host-owned egress guard，仅解析并允许精确 `api.openai.com:443` CONNECT。
2. 实现 sandbox 内 loopback proxy bridge，经只读绑定的 Unix socket 转发到 host guard。
3. live bridge 强制 `--unshare-net`；缺失 Guard 不得启动。
4. 在 Manifest/Materials 的 configuration artifact 中绑定 Guard record 和 digest。
5. 将 Guard digest 接入 route readiness 和 source-bound materials。

## Phase 3：验证与收口

1. 运行全量 Stage-D 测试、compileall、diff-check 和 workflow self-check。
2. 重算 source/runtime/policy/guard/readiness digest。
3. 清理所有旧 HEAD、旧 digest 和旧 reviewer 文字。
4. 交给隔离 `gpt-5.6-sol + max` 做新的 source-bound review。
5. Review 明确通过前，保持 e2 Canary、Screen、Formal、M0 和 Attestation 阻断。

## 非目标

本计划不实现 Provider 调用、不构造真实授权包、不修改 WorkBuddyBench、不放行
Screen/Formal，也不把 Guard 的本地测试结果表述成真实网络已验证。
