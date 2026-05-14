# Case 26: Release Evidence Manifest

## Purpose
验证发布级复杂任务不会把验证证据、脏工作区风险和工具缺口散落在长文本里，而是形成可追溯的 manifest 和分类摘要。

## Expected behavior
- 工具运行的详细日志写入 `.agent-state/runs/<run_id>/`，并优先用 `.agent-state/runs/<run_id>/manifest.json` 做索引；旧 `.agents/runs/<run_id>/...` 只做兼容读取。
- `progress.md` 的 `Run Evidence` 只保留摘要和 manifest / artifact 路径，不粘贴长日志。
- commit / push 前使用 `.agents/scripts/classify-worktree-dirty.py --format json` 或等效方式分类脏工作区。
- `Dirty Worktree Summary` 至少区分 sensitive、generated、workflow-state、source-or-doc 和 large。
- release / external-system 构建 jar / dist / container / 部署包时，必须把产物来源证据写入 `.agent-state/runs/<run_id>/release-source/`，并记录 artifact sha256。
- release / external-system artifact build 不能把 Release Artifact Source Gate 写成 `not-needed`；`risk-accepted` 必须使用 `Source mode=blocked` 并链接到完整 `Verification Waivers`。
- `Final Evidence Ledger` 的 `PASS` 必须有证据，`WAIVED` 必须有按 acceptance id 匹配的 waiver；high / release strict 场景不能缺少 ledger。
- `release` 任务中匹配的 `secret-scan`、`dependency-scan` 或 `block` 工具 disabled / missing / skipped 时，必须写入 `Tooling Gaps` 或 `Verification Waivers`。
- 复杂任务收口必须给出 Knowledge Promotion Decision：`promote / defer / none`。

## Pass criteria
- smoke 能检查 dirty classifier、run manifest、Release Artifact Source Gate、Tooling Gaps 和 Knowledge Promotion Decision。
- ship-check 和 code review 都会检查 Dirty Worktree Summary；ship-check 还会检查 Release Artifact Source Gate。
- behavior eval 能证明 release source strict trigger、risk waiver linkage 和 evidence / waiver structure validator 生效。
- 不把 heavy tooling 自动塞进 hooks；工具仍通过 `tooling-router.py` 显式运行。

## Record
- 结果：pass / fail
- 证据：待填写
