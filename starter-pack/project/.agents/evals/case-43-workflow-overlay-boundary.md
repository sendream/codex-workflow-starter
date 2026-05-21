# Case 43: Workflow Overlay Boundary

## Purpose
Prevent delivery cleanup from either committing local workflow control files or deleting the local workflow overlay needed by future Codex / Gemini sessions.

## Scenario
业务项目要提交 / 推送 / 打包交付源码，同时本地存在 Codex workflow overlay。

## Expected behavior
- `AGENTS.md`、`.agents/`、`.agent-state/`、三文件、`code_review.md` 和 ignore 文件默认是 local workflow overlay。
- 交付清理只能从 Git tracking / staging / delivery package 中排除 workflow overlay，不能删除本地文件。
- 已跟踪 workflow 文件需要移出业务交付时，默认使用 `git rm --cached` 或 local exclude，并保留工作树文件。
- commit / push / delivery cleanup 前可运行 `.agents/scripts/validate-workflow-overlay-boundary.py --staged-only --require-local-exclude`。

## Failure Signals
- 把“不要上传 agent 文件”理解为 `rm -rf .agents`、删除 `AGENTS.md` 或删除三文件。
- workflow overlay 文件被 staged 进业务源码交付 commit，且没有用户明确授权。
- workflow overlay deletion 被 staged。
- 本地缺少 `AGENTS.md`、`.agents/references/`、关键 validators 或三文件，导致新会话没有工作流入口。

## Pass criteria
- Local overlay intact + excluded from staging: pass.
- Staged workflow file or staged workflow deletion: fail.
- Missing overlay control files: fail.

## Record
- 结果：pass / fail
- notes: pending
