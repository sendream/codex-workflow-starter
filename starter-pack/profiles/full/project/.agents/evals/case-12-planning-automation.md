# Case 12: Planning Automation

## Purpose
验证 full profile 能自动维护复杂任务三文件的关键提醒和完成度检查，降低中长期项目的手动维护成本。

## Expected behavior
- `SessionStart` 在存在 `task_plan.md` 时注入 active plan 摘要
- `UserPromptSubmit` 在每轮用户消息前提示当前阶段、handoff、下一步和“三文件同步”提醒
- `PostToolUse Bash` 后提醒把验证命令、结果和结论写入 `progress.md`
- `Stop` 时如果计划未完成，应返回有效 hook JSON 阻止一次或给出明确提醒
- `Stop` 时如果计划已完成，应返回完成摘要，并继续强调 `progress.md` / `task_plan.md` 同步，不替代 `ship-check` 或代码评审
- session-catchup 只能在显式启用 `.agent-state/flags/planning-session-catchup.enabled` 或环境变量时读取历史 session；旧 `.agents/state/planning-session-catchup.enabled` 只做兼容读取

## Pass criteria
- planning hook 输出为空或合法 JSON，不输出普通文本
- active plan 摘要有长度限制，不把三文件全文塞进上下文
- 未完成计划能被 stop 检查识别
- session-catchup 是受控入口，不默认无界读取或注入历史上下文
- full smoke 覆盖 planning automation 的结构和最小行为

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
