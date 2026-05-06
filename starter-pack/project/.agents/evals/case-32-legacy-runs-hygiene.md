# Case 32: Legacy Runs Hygiene

## Purpose
验证旧 `.agents/runs/` 维护能力是显式 hygiene lane，不进入默认任务流程，不自动删除历史 evidence。

## Expected behavior
- 新运行证据仍写入 `.agent-state/runs/<run_id>/`。
- `.agents/runs/` 只做旧路径兼容读取。
- legacy runs 维护入口必须支持 dry-run / manifest / archive。
- archive 不能自动删除 evidence，不能在默认 hooks、Graphify 或 tooling-router 流程中自动触发。

## Pass criteria
- `workflow-details.md` 定义 Legacy Runs Hygiene。
- `.agents/scripts/archive-legacy-runs.sh --dry-run` 可运行且不改文件。
- smoke 验证该脚本存在并通过语法检查。
- `.codex/hooks.json` 不包含 legacy runs 自动归档逻辑。

## Record
- 结果：pass / fail
- 证据：待填写
