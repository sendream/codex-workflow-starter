# Stage-D e2 Runtime Deployment Source Review

## Review identity

- Reviewer: isolated Codex subagent, `gpt-5.6-sol`, reasoning effort `max`
- Mode: read-only, source-bound, zero-model
- Reviewed remote HEAD: `8bb6bc30ad3c42e5b36819efde3542aa5a06494e`
- Runtime source closure: `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`
- Provider/API/model calls: `0`
- Credential content read: `false`

## Verdict

`REVIEWER_VERDICT: PASS`

该 PASS 只表示精确远端 HEAD 可以进入 operator root deployment。它不是 live deployment PASS，
不授权 Canary、Screen、Formal、M0、Instrument Attestation 或生产，也不替代部署后的
source/deployment-bound review。

未发现 S0/S1 阻断项。

## Independently reproduced evidence

- `HEAD`、`origin/main`、remote `main` 均为 `8bb6bc30ad3c42e5b36819efde3542aa5a06494e`；工作树 clean。
- `698de2e -> f2c7fb6 -> 2a64782 -> 8528eb1 -> 8bb6bc3` 祖先链成立。
- 上述提交的 36 文件 Stage-D runtime closure 均为
  `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`。
- `698de2e..8bb6bc3` 无非测试 runtime 变化；`f2c7fb6..8bb6bc3` 无测试树变化。
- Test Receipt、Readiness Manifest 和 Run Manifest 的 canonical digest 独立重算匹配。
- 重点六模块回归：`88 tests / OK`。
- 完整 Readiness/Test Receipt 重放：`360 discovered / 359 executed / 1 skipped / PASS`。
- 重放保持 `provider_calls=0`、`canary_authorized=false`，工作树仍 clean。

## Reviewed controls

- Bridge 只构造并转发闭合 Node PATH 和 loopback proxy 环境，不继承 host 环境。
- Generation state 固定在 `/var/lib/ghb-stage-d/client-state/<uid>/termination`，拒绝 Home/env 覆盖。
- root-owned Git 读取只使用命令局部 `safe.directory=<resolved source>`。
- 运维手册覆盖 root-owned source、Node/Codex、bounded Home、state/replay/run roots 和零模型 probe。
- Readiness 会重算 runtime/source、Test Receipt、route/run/authority 工件，并保持非授权状态。

## Non-blocking finding

`S2`: 运维手册从本地 `HEAD` 动态取得 `RUNTIME_COMMIT`，未在命令本身硬编码 reviewer HEAD。
本次执行前 operator 必须将部署输入固定为 `8bb6bc30ad3c42e5b36819efde3542aa5a06494e`
并重新核对 local HEAD、`origin/main` 和 remote `main`。任一漂移使本 review 失效。

## Still unverified

- 未执行 sudo/root deployment。
- 未验证真实 `997:988` 访问、目录 owner/mode、只读 checkout、Node/Codex 版本和新路径摘要。
- 未验证部署后的 Completion Authority Socket、跨 UID/GID、重启状态或 bounded Home 认证可用性。
- 未运行部署后的完整 bwrap/egress/live Codex 路径。
- 旧 E2H25 review、旧材料、旧 Attestation 和过期 permit 不适用于当前 runtime。

## Claim boundary

本记录只支持：以 reviewed HEAD `8bb6bc30...` 和上述 source closure 开始 operator root
deployment。提交、源码、路径、UID/GID、Runtime/Home digest 或部署事实漂移时必须停止并重新审查。
