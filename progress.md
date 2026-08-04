# Progress

## Current Status

- 当前阶段：验证中（授权前）
- Active task id：`20260804-ghb-stage-d-canary-materials`
- Lifecycle state：`in_progress / phase1b-blocked`
- Template scale：compact
- Current focus：条件式 Provider evidence、非机密 Canary 材料模板和短期 phase authorization
- Next Action：对当前 81f0049 / 新 source digest 取得 fresh source-bound review；随后才可生成一次性 Canary packet
- Blocked By：缺少该 Generation 的真实 endpoint/授权包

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
- 当前 `2da820d`/`2878a5c` 的 source-bound I2 review 已完成：本地边界 PASS；真实 Canary readiness 仍 INCONCLUSIVE/NO-GO。

## Validation

| command | result | evidence |
|---|---|---|
| Stage-D unittest discovery | PASS (`180/180`) | `tools/ghb_phase1b/tests/` |
| `python3 -m compileall -q tools/ghb_phase1b` | PASS | local command output |
| `git diff --check` | PASS | local command output |
| runtime/Authority closure comparison | PASS / unchanged | `tools/ghb_phase1b` closure |
| benchmark test harness comparison | changed (test-only, 2 files) | `experiments/generic-harness-benchmark/tests/` |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | PASS | `/tmp/ghb-final-self-check.log` |
| synthetic + host-only Sol/high Route Readiness | PASS, `model_call_count=0` | `docs/evidence/20260804-ghb-stage-d-route-readiness.md` |
| source-bound I2 pre-live review | stale after conditional-evidence code change; fresh review required | new source digest below |

## Current gate state

- 新真实 Canary：未运行；fresh source-bound review 和 phase packet 仍缺失。
- 新 40-trial Screen：未运行。
- Formal：Screen 前置条件未满足，阻塞。
- M1/M2/WorkBuddyBench/Evolver/Production：未建立或未开始。

## Handoff

- Current implementation source digest：`sha256:79bc3c9e47f2782a7c7a9c1b0b5f6ad6db2b6bf1fba11c7b8a3b2c51e221263f`
- Conditional provider evidence spec：`docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md`
- Canary materials template：`docs/evidence/20260804-ghb-stage-d-canary-materials-template.json`
- Canary materials contract：`docs/evidence/20260804-ghb-stage-d-canary-materials.md`
- External pre-live intake：`docs/evidence/20260804-ghb-stage-d-canary-prelive-intake.md`
- Canary scope decision：`docs/evidence/20260804-ghb-stage-d-canary-scope-decision.md`
- Previous Source-bound I2 review：`docs/evidence/20260804-ghb-stage-d-prelive-review-g10.md`（因实现变更已 stale）
- External material intake：`docs/evidence/20260804-ghb-stage-d-canary-external-material-intake.md`
- Runtime intake review：`docs/evidence/20260804-ghb-stage-d-runtime-intake-review.md`
- Review handoff：`.superpowers/sdd/20260804-ghb-stage-d-live-gate-hardening-review.md`
- Sol/high Generation：`docs/evidence/20260804-ghb-stage-d-sol-high-generation.md`
- Terra historical Screen：`docs/evidence/20260804-ghb-stage-d-screen-r2.md`
- Remaining：fresh source-bound review → exact one-time Canary phase packet → 用户授权 → Canary → independent review → Screen → Formal authorization。

完整历史进度保留于 [`docs/history/progress-20260804.md`](docs/history/progress-20260804.md)。
