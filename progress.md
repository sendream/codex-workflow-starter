# Progress

## Current Status

- 当前阶段：Successor e2 网络边界硬化（Screen/Formal 继续阻塞）
- Active task id：`20260805-ghb-stage-d-egress-guard-hardening`
- Lifecycle state：`in_progress / phase1b-blocked / e2-not-authorized`
- Template scale：compact
- Current focus：完成 egress guard 的 source-bound 材料绑定并等待新的独立 review，再决定是否准备 e2 Canary
- Next Action：先完成当前 docs/materials/root digest 收口，再做 max 独立 source-bound review；不调用 Provider、不重试历史 e1、不运行 Screen/Formal
- Blocked By：e1 已 terminal；Provider Epoch 不可验证；e2 仅为 prepared-not-authorized，必须等待 fresh review 和一次性授权

## Completed

- 脱敏失败 taxonomy 和 Adapter/Coordinator Ledger 字段。
- `gpt-5.6-sol/high`、Generation、Manifest、Authorization、Bridge、Permit 精确绑定。
- 相位化一次性授权：Canary → Screen → Formal，带 scope digest、nonce 和 predecessor 证据。
- 授权 scope digest 覆盖 pre-live review 证据；bridge 底层拒绝非当前 Sol/high route。
- endpoint/configuration/resource 运行时合同重新计算，拒绝内容漂移。
- 零模型 Route Readiness（resolved CLI/Node、bounded Provider Home/config/model/effort/Sandbox）。
- 独立 Transport Canary、报告自洽 Digest 和 Screen admission gate。
- Provider stderr 超限立即终止 process group；旧 Terra route 在 bridge 边界也被拒绝。
- 新 Generation 模板、根状态压缩、历史文件归档和第三方审核交接。
- 非机密 Canary 材料模板、草案校验器和执行前硬停止清单。
- 当前提交对应的外部 pre-live intake 与独立 reviewer 交接要求。
- 用户已确认 Transport Canary scope；该决定不等于可执行 permit。
- 独立审查发现的材料校验 fail-open 已修复，并增加合同语义、token accounting、generation、schedule、hard-stop 和空 authorization 回归。
- Provider Epoch/Catalog 现在是带 availability/source 的条件证据；Canary 可记录 unavailable，
  Screen/Formal 仍要求 available Epoch 或未来的等价 drift bundle。
- profile_validity 与 phase authorization window 已分离；Canary 授权窗口最长 24 小时且一次性。
- 历史 fresh source-bound review 曾绑定 review checkout `130abea` / runtime `f985ddc` /
  `sha256:11524dfa…`；仅覆盖旧本地运行边界，不能替代当前 `1c4c332` review。
- 历史 `f985ddc` 路径将 `model_digest_kind=route-contract` 限制为 Canary，并保留 `global_m0=false`、`attestation=false`；当前 e2 继续继承这些边界。
- 历史提交 `3120356` 仅新增 runtime-only Canary admission 的 test-only 回归，未改变当时的 Stage-D runtime source closure；该提交当时为 `200/200 PASS`，不代表当前计数。
- 独立 source-bound reviewer 对 `f985ddc` route-contract/Canary-only closure 的历史结论为 `PASS`；该结论不覆盖当前 e2 运行链。
- 授权前对 review record 做了 schema-normalization：顶层字段已闭合，`validate_canary_prelive_review`
  通过，当前 review digest 为 `sha256:9f9207ff…`；这仍是非授权本地证据。
- 新独立复核对 `fa051ff` 返回 FAIL/NO-GO；已用 TDD 修复授权窗口、Endpoint/Runtime 合同语义、外层可执行摘要、持久 nonce registry，以及 Authorized Adapter 的 phase-start/source recheck gate；Screen/Formal 暂时继续硬阻断。
- 历史 e1 Generation 曾获得一次、且仅一次 Transport Canary 授权；该授权已消费，e1 调用返回 `provider/unknown_nonzero_exit`、return code `2`，同代已 terminal，不重试；当前 e2 未授权、未调用 Provider。
- 历史 e1 Canary 记录：`attempt_count=1`、`model_call_count=1`、`passed=false`；没有生成 M0/Attestation，也不为当前 e2 提供授权。
- Canary 结果仅保留脱敏字段和摘要：`docs/evidence/20260804-ghb-stage-d-transport-canary-result.json`；原始 provider stdout/stderr 未进入仓库。
- 失败报告已补齐执行时间、授权 scope digest、nonce digest、不可重试标记、诊断闭合状态、验证源码 digest 和历史投影来源 digest；原始报告只作为摘要来源，不被重新解释为 provider 证明。
- 同一 Experiment Generation 的失败现在写入私有原子终止记录；即使更换 nonce、permit 或 root，也不能在同代再次调用。
- 终止记录的脱敏副本已纳入 `docs/evidence/20260804-ghb-stage-d-generation-termination.json`。
- Canary admission 现在在 authority-owned 的唯一状态根上原子获取 generation lease；packet 不能通过更换 replay registry root 绕过同代终止锁，并覆盖跨 root 回归。
- 历史报告与终止记录现在有版本化 projection、独立公开 source-record preimage、当前 verifier/source digest 和双向 provenance 重建校验。
- 失败分类采用闭合 stage/code/retryability registry；终止记录的三个 UTC 时间戳均进行类型、格式和顺序校验。
- Successor e2 已贯通 `authorization`、`manifest`、`route_readiness` 和 live Canary admission；e1 仅保留为历史/撤销 Generation。
- Receipt rehydration 现在从 canonical report 重建，不接受 receipt 自报 `passed`、return code 或 failure 字段；对应伪造失败报告为成功 receipt 的负向测试已加入。
- Receipt consumption marker 现在写入 authority-owned、digest-keyed registry；复制 receipt/report/source 到另一目录不能重置一次性消费状态。
- Authority root 由 OS operator home 解析，不受 `HOME` 或 packet 路径控制，并检查 root 权限与父链安全性。
- 上一轮 max 独立进度审查结论为 `NO-GO`：本地实现验证通过，但根状态仍有 review 目标和活动 Generation 链接漂移；这些问题已在本轮状态修订中处理，等待对当前 checkout 的下一次精确复核。
- 已新增闭合 OpenAI network policy：精确 `codex exec -c` allowlist、policy digest、configuration/materials/manifest drift 校验，以及 Host-owned egress guard。live bridge 缺少 guard 即 fail-closed，并统一使用 `--unshare-net`；Guard 只接受 `CONNECT api.openai.com:443`，本地合同不等于 Provider 已验证。

## Validation

| command | result | evidence |
|---|---|---|
| Stage-D unittest discovery | PASS (`245/245`) | `tools/ghb_phase1b/tests/` |
| `python3 -m compileall -q tools/ghb_phase1b` | PASS | local command output |
| `git diff --check` | PASS | local command output |
| runtime/Authority closure comparison | PASS / unchanged | `tools/ghb_phase1b` closure |
| benchmark test harness comparison | changed (test-only, 2 files) | `experiments/generic-harness-benchmark/tests/` |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | PASS | `/tmp/ghb-final-self-check.log` |
| synthetic + host-only Sol/high Route Readiness | PASS, `model_call_count=0`, network policy string/contract check only | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| source-bound pre-live review | 历史 review PASS；最近 max review 为 NO-GO，已完成状态修订，等待当前 checkout 复审 | `docs/evidence/20260804-ghb-stage-d-route-contract-review.json` |
| historical e1 Sol/high Transport Canary | FAIL（一次、不可重试；bridge/CLI `provider/unknown_nonzero_exit`，return code 2） | `docs/evidence/20260804-ghb-stage-d-transport-canary-result.json` |

## Current gate state

- e1 Canary：历史上已运行一次并失败；同代已终止，不重试。
- e2 Canary：未运行、未授权；仅有零模型 host-only readiness。
- 新 40-trial Screen：未运行。
- Formal：Screen 前置条件未满足，阻塞。
- M1/M2/WorkBuddyBench/Evolver/Production：未建立或未开始。
- e2 live endpoint-only egress：Guard 已实现并通过本地负向测试；fresh source-bound review 尚未完成，Canary 继续阻断。

## Handoff

- Current runtime implementation commit：`8d9b2cf9d408aa8ef504f17dff390e42f10dc992`
- 旧 route-contract review 绑定 `f985ddc` / `sha256:11524dfa…`，已标为历史参考，不能替代当前 `1c4c332` reviewer。
- Current implementation source digest：`sha256:7bba962afa85201f55ff681703530c3ba16c1a4c55213d7213d3c0c567668c6b`
- Network policy digest：`sha256:704b7e76950276961b0b14b4eda527f4b1a1a80852b8d0523a263b0d0dc34fbe`
- Egress guard digest：`sha256:3a05ae8be4daf7a6a6bd1381e0b328141e60867feffd414ef2cf9ab58cb93778`
- Historical route-contract review record（non-authorizing）canonical digest：`sha256:9f9207ffa45220e0e652aa2a486afe5177565151a9b49ac5e8afef09758eb828`
- Conditional provider evidence spec：`docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md`
- Canary materials template：`docs/evidence/20260804-ghb-stage-d-canary-materials-template.json`
- Canary materials contract：`docs/evidence/20260804-ghb-stage-d-canary-materials.md`
- External pre-live intake：`docs/evidence/20260804-ghb-stage-d-canary-prelive-intake.md`
- Canary scope decision：`docs/evidence/20260804-ghb-stage-d-canary-scope-decision.md`
- Previous Source-bound I2 review：`docs/evidence/20260804-ghb-stage-d-prelive-review-g10.md`（因实现变更已 stale）
- External material intake：`docs/evidence/20260804-ghb-stage-d-canary-external-material-intake.md`
- Runtime intake review：`docs/evidence/20260804-ghb-stage-d-runtime-intake-review.md`
- Review handoff：`.superpowers/sdd/20260804-ghb-stage-d-live-gate-hardening-review.md`
- Sol/high e2 Generation：`docs/evidence/20260804-ghb-stage-d-sol-high-generation-e2.md`
- Sol/high e1 historical terminal：`docs/evidence/20260804-ghb-stage-d-sol-high-generation.md`
- Terra historical Screen：`docs/evidence/20260804-ghb-stage-d-screen-r2.md`
- Remaining：由 `gpt-5.6-sol + max` 对 guard-enabled 当前 checkout 做 fresh source-bound review；只有 review 明确通过且有精确 e2 一次性授权，才可讨论 Canary。Screen/Formal/M0/Attestation 继续阻断。

完整历史进度保留于 [`docs/history/progress-20260804.md`](docs/history/progress-20260804.md)。
