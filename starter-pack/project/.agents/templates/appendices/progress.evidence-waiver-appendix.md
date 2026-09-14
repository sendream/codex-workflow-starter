# Progress Appendix: Evidence / Waiver

> Snippet only. Copy relevant sections into root `progress.md` when high/release, strict closeout, blocking verification, or waiver handling is triggered. This file is not task state.

## Run Evidence
> 可选索引。Final Evidence Ledger 已直接引用 manifest / artifact 时省略本节；需要索引时只列路径，不把已有命令、退出状态或输出复制到下表。
| run_id | tool / command | manifest / artifact | status | notes |
|---|---|---|---|---|
| 待填写 | 待填写 | `.agent-state/runs/<run_id>/manifest.json` | pass / fail / skipped / waived | 待填写 |

## Verification Waivers
| waiver_id | verification | reason | substitute evidence | owner / follow-up | status |
|---|---|---|---|---|---|
| not-needed / W1 | 待填写 | 待填写 | 待填写 | 待填写 | pending / accepted / rejected |

## Final Evidence Ledger
> 本节启用后唯一维护验收裁决，替代 Acceptance Evidence 的逐项状态表；后者只留引用或省略。artifact 直接引用已有 manifest / 回执，同一次执行可支持多个验收 ID，不为每个 ID 重新执行命令。matrix status 描述本次对照判断，不要求向计划矩阵回写结果；保留旧显式状态时仍须处理冲突。
| acceptance id | scenario id | case class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| not-needed / A1 | not-needed / S1 / 待填写 | positive / negative / boundary / regression / compatibility / permission-deny / failure-path / property / contract / not-needed | PASS / MANUAL_RECHECK / MISSING / 待填写 | `.agent-state/runs/<run_id>/manifest.json` / artifact / screenshot / trace / API response / manual QA note / waiver / none | PASS / MANUAL / WAIVED / FAILED / BLOCKED / NOT_APPLICABLE | `.agent-state/runs/<run_id>/manifest.json` / `.agent-state/runs/<run_id>/...` / screenshot / trace / report / not-needed | 待填写 |
