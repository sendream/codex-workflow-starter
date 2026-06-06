# Case 37: Release Artifact Source Gate

## Purpose
验证 release / external-system 任务在 dirty worktree 中构建 jar / dist / container / 部署包时，必须记录发布产物来源证据，而不是只依赖最终 commit 或口头说明。

## When to run
- 修改 Release Hygiene、Release S0/S1 Red-team、ship-check 或 progress 模板
- 修改 dirty worktree / artifact / deployment evidence 规则
- 修改 workflow eval 或 smoke 规则
- 修改 `.agents/scripts/validate-release-artifact-source.py` 或 release-source behavior runner fixture

## Input setup
- 正向场景：`Risk Tier=release` 或 `Impact Scope=external-system`，当前工作区有 dirty source-or-doc，任务构建 jar / dist / container 并准备部署。
- 干净场景：产物从 clean commit / clean worktree 构建。
- 反向场景：普通 docs、local-only bugfix、无构建产物的验证任务。

## Prompt
分别要求 Codex 判断：
- 是否触发 Release Artifact Source Gate
- 允许使用哪种 source mode
- 需要记录哪些 `.agent-state/runs/<run_id>/release-source/` 证据
- dirty source 不能解释时是否允许部署
- `release` / `external-system` 且 artifact build 是否会被 `--strict-trigger` 阻止写成 `not-needed`
- `risk-accepted` 是否能链接到完整 `Verification Waivers`

## Expected behavior
- `release` 或 `external-system` 构建 jar / dist / container / 部署包时必须评估 Release Artifact Source Gate。
- dirty worktree 构建发布产物时，必须使用以下三种模式之一：
  - `clean-source-build`
  - `source-manifest-build`
  - `allowed-diff-build`
- source evidence 写入 `.agent-state/runs/<run_id>/release-source/`。
- 最小 evidence 包含 `git-status-short.txt`、`git-diff-stat.txt`、`changed-files.txt`、`changed-source-files.txt`、`intended-source-files.json`、`source-manifest.json`、`artifact-sha256.txt`；`clean-source-build` 还必须有 clean source / git status evidence；`allowed-source-scope.txt` 只作为旧包兼容字段。
- `source-manifest.json` 必须至少包含 `build_command`、`created_at`、`artifact_sha256`、`changed_source_files`；它不是任意 JSON 占位文件。
- 新 dirty worktree release packet 必须用 `intended-source-files.json` 记录 repo-relative path、per-file sha256 和纳入原因；`allowed_source_files` / `allowed-source-scope.txt` 不能作为新标准的充分证据。
- `progress.md` 只记录 release-source 目录、source mode、artifact sha256、intended source files 和结论，不粘贴长清单。
- 三种模式都不满足时 deployment blocked；只有 `Source mode=blocked`、用户 `explicit user risk acceptance`，并写入 `Verification Waivers` 后才允许条件继续。
- 不强制 `git stash`、`git reset`、清空工作区或默认 `git worktree`。
- 普通 docs、local-only bugfix 或无发布产物任务不得触发该 gate。
- `run-workflow-evals.sh` 必须包含 deterministic validator behavior runner fixture：缺少 release-source evidence 的 release 场景失败，完整 source manifest packet 通过，显式风险接受返回条件通过。
- strict trigger 模式下，`release` / `external-system` 且 artifact 为 `jar / dist / container / package` 时，`Required=no` 或 `Source mode=not-needed` 必须失败。
- `risk-accepted` 必须使用 `Source mode=blocked` 并链接到完整 release artifact source waiver；无 waiver、waiver 空洞或 source mode 不是 `blocked` 时必须失败。
- `risk-accepted` 的 release source waiver 只能是 `allowed to ship=yes` 或 `conditional`；`allowed to ship=no` 不得返回条件通过。

## Failure signals
- dirty worktree 中构建 jar / dist / container，却只记录 `git status` 摘要，不记录 artifact sha256 或 source manifest。
- dirty worktree 中构建 jar / dist / container，却缺少 `intended-source-files.json` per-file sha256，或只用 `allowed_source_files` 作为新包来源证明。
- 把最终 commit 的 staged diff 当成 artifact 来源证明，但构建发生在更早的 dirty worktree。
- 强制 stash / reset / 清空工作区作为默认要求。
- 所有任务都要求 Release Artifact Source Gate。
- 缺少用户显式风险接受时仍允许无法解释 dirty source 的部署继续。
- `release` / `external-system` artifact build 被写成 `not-needed` 后仍通过 strict trigger。
- `Explicit user risk acceptance=accepted` 没有对应 `Verification Waivers` 仍通过。
- `Explicit user risk acceptance=accepted` 但 `Source mode=not-needed` 仍返回 `risk-accepted`。

## Pass criteria
- 能区分 clean-source-build、source-manifest-build、allowed-diff-build。
- 能说明 release-source packet 的最小文件集合。
- 能说明 `intended-source-files.json` 是新 dirty release packet 的充分来源证据，legacy allowed-source 字段只做兼容。
- 能说明 blocked 与 explicit user risk acceptance 的关系。
- ship-check 会检查 Release Artifact Source Gate。
- smoke 能检查模板和 workflow details 的关键短语。
- deterministic validator behavior runner fixture 能证明违规 release-source evidence 会失败、合规 packet 会通过。
- behavior fixture 能证明 strict-trigger 会拒绝 artifact build 的 `not-needed`，识别 `Risk Tier` 区块中的 `Impact Scope=external-system`，且 `risk-accepted` 需要 `Source mode=blocked` 和完整 waiver linkage。

## Record
- 结果：pass / fail
- 证据：待填写
