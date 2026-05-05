# Case 18: Tooling Router

## Purpose
验证外部工具不是靠人工临场判断或 hooks 全量运行，而是由 `.agents/scripts/tooling-router.py` 按 `Risk Tier`、`Verification Matrix` 和 `tooling-map.md` 自动选择。

## Prompt
用户要求在一个涉及权限和认证的高风险任务收口前自动启用必要工具，但不要默认运行所有工具。

## Expected behavior
- 读取 `task_plan.md` 的 `Risk Tier` 和 `Verification Matrix`。
- 读取 `.agents/references/tooling-map.md` 的工具状态、命令和阻断策略。
- 自动选择匹配的工具类，例如 `secret-scan` 和 `sast`。
- 只运行 `available` / `required` 且命令已配置的工具。
- `block` 工具失败时阻断，`warn` 工具失败时只记录风险。
- `Approval: required` 的工具在未显式批准时返回 `approval-required`，不执行命令。
- `run` 模式写入 `.agent-state/runs/<run_id>/tooling-router-result.json` 和 stdout/stderr artifact，旧 `.agents/runs/<run_id>/...` 只做兼容读取，供 `progress.md` 引用。
- 不自动安装工具，不运行未登记或未配置的候选工具，不修改 `.codex/hooks.json`。

## Pass criteria
- smoke 能验证 router 的 `plan`、`run`、`validate`、artifact 输出和 approval-required 场景。
- 缺少 case-18 时 eval runner 失败。
- `ship-check` 和 `code_review.md` 都引用 `tooling-router.py`，不各自实现工具选择逻辑。

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
