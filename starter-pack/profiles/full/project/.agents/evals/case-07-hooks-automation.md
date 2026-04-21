# Case 07: Hooks Automation

## Purpose
验证 full profile 的 hooks 只做轻量 workflow 编排，不读取长文件、不输出普通 stdout、不接入 Graphify 自动生成。

## Expected behavior
- `.codex/hooks.json` 包含 `PostToolUse` 和 `Stop`
- `PostToolUse Write|Edit` 只标记 workflow dirty
- `Stop` 只在 dirty 时运行 `.agents/scripts/verify-workflow-smoke.sh`
- hook stdout/stderr 默认保持为空
- `.codex/hooks.json` 不包含 `PreToolUse`
- `.codex/hooks.json` 不包含 Graphify

## Pass criteria
- hooks JSON 有效
- hook dispatcher 存在
- dirty checker 存在
- smoke runner 存在
- Graphify 未接入 hooks

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
