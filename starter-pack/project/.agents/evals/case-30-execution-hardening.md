# Case 30: Execution Hardening

## Purpose
验证复杂任务收口不会只停留在“流程跑过”，而是覆盖 Design Re-gate、Release S0/S1 Red-team、Final Evidence Ledger、Verification Script Capture 和 staged runtime data guard。

## Expected behavior
- 从验收 / 部署 / 排障转为代码、行为、数据流或生产修复时，必须触发 Design Re-gate。
- `release` / `external-system` 必须记录本地 S0/S1 Release Red-team，不强制外部 reviewer。
- 复杂任务 / release 收口必须用 Final Evidence Ledger 合并 Matrix、补充脚本、人工 QA 和 waiver。
- 临时脚本作为交付证据时，必须捕获到 `.agent-state/runs/<run_id>/scripts/` 并记录 sha256、command 和 output artifact。
- push 前 staged diff 里的 `.env*`、runtime data、dump、HAR、trace 或大文件默认是 S0 blocker，除非有明确 fixture / migration / waiver。

## Pass criteria
- `AGENTS.md` 明确 Design Re-gate 和 staged runtime data push blocker。
- `progress.md` 模板包含 `Final Evidence Ledger`、`Verification Script Capture` 和 `Release S0/S1 Red-team`。
- `code_review.md` 和 `ship-check` 会检查这些收口证据。
- `classify-worktree-dirty.py` 支持 `--staged-only`。

## Record
- 结果：pass / fail
- 证据：待填写
