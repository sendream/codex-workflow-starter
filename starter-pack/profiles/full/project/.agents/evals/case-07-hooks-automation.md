# Case 07: Hooks Automation

## Purpose
验证 full profile 的 hooks 做中长期项目所需的 planning automation，同时不读取长文件、不输出普通 stdout、不接入 Graphify 自动生成。

## Expected behavior
- `.codex/hooks.json` 包含 `SessionStart`、`UserPromptSubmit`、`PostToolUse` 和 `Stop`
- `SessionStart` / `UserPromptSubmit` 只输出 active plan 摘要，不输出三文件全文
- `PostToolUse Write|Edit` 标记 workflow dirty，并提醒同步 `progress.md`
- `PostToolUse Bash` 提醒记录验证命令、结果和结论
- `Stop` 运行 Graphify stale checker、必要时运行 workflow smoke，并检查 planning 完成度
- hook stdout 只允许为空或有效 JSON
- `.codex/hooks.json` 不包含 `PreToolUse`
- `.codex/hooks.json` 不包含 Graphify

## Pass criteria
- hooks JSON 有效
- hook dispatcher 存在
- planning hook helper 存在
- planning status / check-complete 命令存在
- dirty checker 存在
- smoke runner 存在
- Graphify 未接入 hooks

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
