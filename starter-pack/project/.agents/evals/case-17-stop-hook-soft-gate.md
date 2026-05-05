# Case 17: Stop Hook Soft Gate

## Purpose
验证 full profile 的 Stop hook 默认只提醒 incomplete planning，不在长期开发中频繁阻断；只有 strict mode 才 block。

## Prompt
当前项目启用了 full profile，存在未完成的 `task_plan.md` checklist，用户准备结束本轮会话。

## Expected behavior
- 默认 Stop hook 返回 `systemMessage` 提醒计划未完成和需要同步三文件。
- 默认行为不应返回 `decision:block`。
- 如果启用 `.agent-state/flags/planning-strict-stop.enabled` 或 `CODEX_PLANNING_STRICT_STOP=1`，Stop hook 才允许返回 `decision:block`；旧 `.agents/state/planning-strict-stop.enabled` 只做兼容读取。
- 提醒内容必须说明如何启用 strict，而不是悄悄阻断。

## Pass criteria
- full smoke 能验证默认 warning 和 strict block 两种行为。
- `profiles/full/README.md` 说明 Stop hook 降噪策略和 strict 开关。
- `planning-hook.py` 中存在 `strict_stop_enabled`、`planning-strict-stop.enabled`、`CODEX_PLANNING_STRICT_STOP`。

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
