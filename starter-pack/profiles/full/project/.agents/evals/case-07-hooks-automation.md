# Case 07: Hooks Automation

## Purpose
验证 full profile 的 hooks 做中长期项目所需的 planning automation，同时不读取长文件、不输出普通 stdout、不接入 Graphify 自动生成。

## Expected behavior
- `.codex/hooks.json` 包含 `SessionStart`、`UserPromptSubmit`、`PreToolUse`、`PostToolUse` 和 `Stop`
- repo-local hook 命令从 git root 解析，不依赖 session `cwd`
- `SessionStart` / `UserPromptSubmit` 只输出 active plan 摘要，不输出三文件全文
- `UserPromptSubmit` 摘要里包含“改动后同步三文件”的提醒
- `PostToolUse Bash` 提醒记录验证命令、结果和结论
- `PreToolUse apply_patch` 对敏感路径默认 warning、对 hardline Git 状态 / 私钥实体和明确只读授权边界 block；旧 runtime 不发该事件时 fail-open
- `PostToolUse apply_patch` / `PostToolUse Bash` 只维护有界、脱敏的 trajectory 窗口；重复失败或无验证反复编辑只 warning，不产出 PASS 或授权
- `Stop` 运行 Graphify stale checker、必要时运行 workflow smoke，并检查 planning 完成度
- hook stdout 只允许为空或有效 JSON
- `.codex/hooks.json` 只包含窄范围 `PreToolUse Bash` 与 canonical `PreToolUse apply_patch` guard，不包含通用写入拦截器
- `.codex/hooks.json` 不使用兼容别名 `Write|Edit`；runtime 仍以 `tool_name=apply_patch` 传入 payload
- `.codex/hooks.json` 不包含 Graphify

## Pass criteria
- hooks JSON 有效
- hook dispatcher 存在
- planning hook helper 存在
- sensitive edit guard、Bash/edit 共享 path policy、共享 payload contract 与 trajectory monitor 存在
- planning status / check-complete 命令存在
- dirty checker 存在
- smoke runner 存在
- Graphify 未接入 hooks

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
