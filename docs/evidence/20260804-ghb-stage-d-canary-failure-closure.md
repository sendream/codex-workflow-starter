# Stage-D Canary failure closure

本文件只描述已经消耗的一次 Canary，不授权重试，也不把失败解释为 provider 已确认故障。

## Canonical evidence

- 规范化历史报告：[`20260804-ghb-stage-d-transport-canary-result.json`](20260804-ghb-stage-d-transport-canary-result.json)
- Generation 终止记录：[`20260804-ghb-stage-d-generation-termination.json`](20260804-ghb-stage-d-generation-termination.json)
- 原始报告摘要：`sha256:58912c99d53b4cc14566bedd4163dc80b2bb697be66badf588865ffea56aa84a`
- 历史运行源码摘要：`sha256:11524dfa0916f3916db08da9c6810ed966ab2ea99140ba84ad3812797d8ec2c5`
- 当前验证源码摘要：由规范化报告的 `verification_source_digest` 绑定；历史报告不是当前运行时证明。

## Failure semantics

- `attempt_count=1`、`model_call_count=1`、`return_code=2`。
- `failure_stage=provider`、`failure_code=unknown_nonzero_exit` 是 bridge/CLI 的脱敏分类；没有保留 provider 原始 stdout/stderr，因此不声称 provider 返回了可复用的错误回执。
- `failure_retryable=false`，`failure_diagnostic_status=not-retained`，`failure_diagnostic_closure=summary-digest-only`。
- 失败后写入 Generation 级原子终止记录；新 nonce、新 permit 或新 root 不能绕过同一 Generation 的终止状态。

## Gate consequence

当前 Generation 不再接受 Canary 调用。Canary 不计入 Screen/Formal，Screen、Formal、M0、Attestation 和生产使用均保持阻断。任何后续调用必须创建新 Generation，并重新完成当前源码绑定的独立复核和一次性用户授权。
