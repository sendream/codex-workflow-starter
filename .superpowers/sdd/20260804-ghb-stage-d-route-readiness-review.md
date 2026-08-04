# Stage-D Route Readiness and Failure Observability Handoff

## Review scope

请对当前 `codex-workflow` 提交的 Stage-D-only 改造进行独立、只读、源码绑定审查。
不得把项目方的测试输出、旧 Screen 报告或本文档本身当作真实性证明；请从当前提交
重新计算源码摘要并检查 benchmark subtree 未变化。

Stage-D implementation head：`68274c3`（后续仅有文档提交；benchmark subtree 未变化）。
当前 Stage-D runtime source digest：
`sha256:76b9fc64e3961de69f72869fb3cca4be7db7d58ba627e99e1c72a57ad255ca20`。

## Independently inspect

1. `failure_taxonomy.py`、`adapter.py`、`coordinator.py`
   - 非零、超时、启动、输出超限和 bridge 错误是否映射到闭合 stage/code；
   - ledger/report 是否只保留安全字段、digest 和 retryable，不含原始 provider stderr。
2. `codex_bridge.py`、`manifest.py`、`authorization.py`、`live_boundary.py`
   - model、reasoning effort、experiment generation、argv、binary/home/source digest 是否精确绑定；
   - `latest`、测试 seam、route drift 是否 fail-closed；
   - 旧 Terra/xhigh generation 是否仍被当作新 generation 复用。
3. `route_readiness.py`
   - 是否完全零模型、零 Trial；
   - executable、Codex Home、Sandbox command、argv route 和 digest 检查是否确定性；
   - readiness report 是否独立于 Screen/Formal。
   - 真实 Codex symlink 是否被拒绝，并且 Provider Home 是否必须由
     `prepare_codex_home_snapshot()` 生成只含 `auth.json`/可选 `config.toml` 的有界目录；
     不得把完整历史、日志、session 或 cache 绑定进 live namespace。
4. `transport_canary.py` 与 coordinator admission
   - 是否只接受 sealed `AuthorizedCommandAdapter` 和同一 permit；
   - canary 是否为四 case RPC、独立 root、只生成 canary report；
   - report 是否绑定 generation、model、effort、manifest/boundary digest 和 authorization；
   - passed canary 是否才允许进入 authorized Screen；
   - raw stdout/stderr 是否只以摘要和 typed failure 形式出现。
5. `generation_contract.py`、根状态和 evidence docs
   - Sol/high generation 是否明确 `prepared-not-authorized`；
   - 旧 `task80-screen-r2` 是否 immutable；
   - M1/Formal/Production 边界是否没有被过度声称。

## Required adversarial checks

- route readiness 使用不存在 executable、`latest`、错误 effort、错误 argv route；不得产生
  Screen/Formal 状态，也不得调用模型；
- transport canary 使用错误 permit、stale generation、malformed output 和 non-zero bridge；
  必须 fail-closed，报告不得出现原始 stderr；
- canary report 修改 manifest/boundary/report digest 后，authorized Screen 必须零调用拒绝；
- 旧 Terra Screen ledger 不得被新 Sol/high manifest 接受；
- benchmark subtree 与冻结 G10 implementation commit 的 diff 必须为空。

## Claim boundary

当前改造最多证明：失败可诊断、路由绑定可验证、零模型 Sandbox/CLI 形状可检查、独立
transport canary 可作为 Screen 前置条件。它不证明 Sol/high 模型质量、M1 Harness
sensitivity、Formal、M2、B0–B3、Evolver、Probation、生产安全或 WorkBuddyBench 泛化。

在新的 source-bound pre-live review、明确授权 packet 和真实 canary 之前，禁止任何真实
Sol/high 模型调用。即使 canary 通过，也必须另行授权新的 40-trial Screen；Screen 失败则
Formal 继续 blocked。
