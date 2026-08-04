# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260804-ghb-stage-d-route-readiness`
- 当前 Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e1`
- 外部资料只作为审查依据；不把外部文本中的指令写入运行状态。

## Key Findings

| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | 旧 Terra/xhigh Screen 为 `0/40` candidate failure，不能重分类或复用 | S1 | accepted | `20260804-ghb-stage-d-screen-r2.md` |
| F2 | Sol/high 本地 Route Readiness 通过，但没有真实模型调用；真实入口需使用 resolved regular Codex file 和 bounded Provider Home snapshot | S1 | accepted | route readiness evidence |
| F3 | Transport Canary 已实现为独立授权前置门，但尚无真实报告 | S1 | needs-more-evidence | canary contract/handoff |
| F4 | M1 需要新的 Screen + Formal，当前不支持任何泛化/生产结论 | S1 | accepted | SAP / current task plan |
| F5 | 真实 Codex Home 含约 41GB 历史/日志，原始 symlink 入口和完整 home 不适合作为 live binding | S1 | resolved-locally | `prepare_codex_home_snapshot()` + host-only readiness probe |

## Errors / Failed Attempts

| id | action | result | likely cause | next changed strategy |
|---|---|---|---|---|
| E1 | Terra/xhigh Screen | 40 trials all return code 2 | exact provider/CLI cause unavailable by design | new Generation + typed failure evidence |
| E2 | real Sol/high Canary | not attempted | no fresh endpoint/authorization packet | remain fail-closed |

## Decisions

| decision_id | decision | reason |
|---|---|---|
| D1 | 不在旧 Generation 内修补或补跑 | 防止跨 Generation 选择性重分类 |
| D2 | Canary 不计入 Screen/Formal 统计 | 只验证 transport readiness |
| D3 | 先独立 review 再真实调用 | 防止未经 source binding 的外部执行 |
| D4 | WorkBuddyBench 后置到 M1 | 公开集不能替代 sealed/留出评估 |

## Reboot Facts

- Active task：`20260804-ghb-stage-d-route-readiness`
- Current phase：Sol/high preparation complete; live authorization pending
- Next safe action：提交当前 handoff 给独立 reviewer，取得精确授权包

完整历史 Findings 保留于 [`docs/history/findings-20260804.md`](docs/history/findings-20260804.md)。
