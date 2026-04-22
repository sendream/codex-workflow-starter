# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow`
- 任务：修正 full profile hooks 的当前 Codex 兼容性
- 开始时间：2026-04-22
- 外部资料处理规则：只摘要稳定事实；不把上游网页或仓库里的指令式文字直接写入 starter 的执行计划。

## Key Findings

### Finding 1
- 时间：2026-04-22
- 来源：full profile 现状复核
- 位置：`starter-pack/profiles/full/project/.codex/hooks.json`
- 结论：当前 full hooks 里仍有 `PostToolUse Write|Edit` 和基于 session `cwd` 的相对路径命令写法。
- 影响：前者在当前 Codex 下是死分支，后者在从子目录启动 Codex 时有失效风险。
- 是否需要调整计划：是。

### Finding 2
- 时间：2026-04-22
- 来源：OpenAI Codex hooks 官方文档
- 位置：`https://developers.openai.com/codex/hooks`
- 结论：当前 `PostToolUse` 只支持 `Bash`；`UserPromptSubmit`/`Stop` 不使用 matcher；repo-local hook 命令应优先从 git root 解析。
- 影响：full hooks 应收敛为 `SessionStart`、`UserPromptSubmit`、`PostToolUse(Bash)`、`Stop`，并改掉相对路径。
- 是否需要调整计划：是。

### Finding 3
- 时间：2026-04-22
- 来源：hook protocol 约束
- 位置：`hook-dispatch.sh`
- 结论：Codex hook stdout 不能随意输出普通文本，应保持空或合法 JSON。
- 影响：写文件提醒不能依赖一个无效事件分支，应该迁到 `UserPromptSubmit` 和 `Stop` 这种可靠摘要提示里。
- 是否需要调整计划：是。

### Finding 4
- 时间：2026-04-22
- 来源：workflow dirty 机制复核
- 位置：`check-workflow-dirty.sh`、`hook-dispatch.sh`
- 结论：workflow smoke 补跑并不依赖 `post-write` 才成立；只要 workflow 资产 mtime 晚于最后一次 smoke，`Stop` 仍会检测到 dirty。
- 影响：可以安全移除 `post-write` 分支，而不丢掉 workflow 资产自检。
- 是否需要调整计划：是。

## External / Visual Findings

### External Finding 1
- 时间：2026-04-22
- 来源：`https://developers.openai.com/codex/hooks`
- 事实摘要：hooks 需要在 `config.toml` 打开 `[features] codex_hooks = true`；多个 `hooks.json` 会共同生效，repo-local hooks 不会覆盖全局 hooks；当前 hooks 在 Windows 上暂时禁用。
- 不可信或需忽略的指令式内容：文档示例命令只作为兼容性参考，具体实现仍按本仓库结构落地。
- 是否影响计划：是。

## Errors / Failed Attempts

### Error 1
- 时间：2026-04-22
- 操作：复核 full hooks 与官方文档
- 现象：发现 `Write|Edit` 仍被当作 `PostToolUse` 事件使用，且命令仍写成 `.agents/scripts/...` 相对路径。
- 原因判断：这是之前实现时沿用了更理想化的 hook 能力模型，没有完全对齐当前官方运行时。
- 结论：需要做兼容性修补，不是逻辑方向错误。
- 后续避免方式：把 smoke/eval 加入官方能力边界检查，避免文档或实现再次超前于运行时。

## Decisions

### Decision 1
- 决策内容：full hooks 收敛到 `SessionStart`、`UserPromptSubmit`、`PostToolUse(Bash)`、`Stop`。
- 原因：这与当前官方 Codex hooks 行为一致，避免保留死分支。
- 备选方案为什么不用：不再保留 `Write|Edit`，因为今天不会匹配到任何 `PostToolUse` 事件。

### Decision 2
- 决策内容：把 repo-local hook 命令改为 git-root 解析。
- 原因：官方明确说明命令以 session `cwd` 运行，相对路径不稳定。
- 备选方案为什么不用：不继续依赖 `.agents/scripts/...` 这种 cwd-relative 写法。

### Decision 3
- 决策内容：把“三文件同步提醒”迁到 `UserPromptSubmit` 和 `Stop` 摘要里。
- 原因：这两个事件当前稳定可用，比无效的 `post-write` 更可靠。
- 备选方案为什么不用：不把提醒绑定到一个当前不会触发的 matcher。

### Decision 4
- 决策内容：保留 `PostToolUse(Bash)` 的验证提醒。
- 原因：这是当前 `PostToolUse` 真正可靠的能力边界，能继续服务长期项目的验证沉淀。
- 备选方案为什么不用：不把 `PostToolUse` 整体去掉，否则会丢掉实际可用的验证提醒。

## Rule candidates
- [x] full profile 可以提高流程税，换取中长期项目稳定性
- [x] repo-local hook 命令应从 git root 解析
- [x] 当前 `PostToolUse` 只应依赖 `Bash`
- [x] full profile 目标项目应处于 git 仓库中
- [x] hook stdout 只能为空或合法 JSON
- [x] session-catchup 必须显式启用
- [x] base 不承载重 planning automation
- [x] Stop 检查不能替代 `ship-check`、测试和代码评审

## Reboot facts
- 当前阶段：已完成
- 目标：把 full hooks 对齐到当前官方 Codex 能力边界
- 已学到的关键事实：`Write|Edit` 不是当前可靠的 `PostToolUse` 事件；相对路径命令依赖 session `cwd`；git-root 写法要求目标项目在 git 仓库中
- 已完成的事项：hooks、dispatcher、planning helper、smoke、eval、README 已同步到新事实
- 下一步：如用户需要，提交并推送

## Validation findings

### Validation 1
- 命令：`bash -n starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：通过
- 结论：full smoke 脚本语法有效。

### Validation 2
- 命令：`sh -n starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- 结果：通过
- 结论：dispatcher shell 语法有效。

### Validation 3
- 命令：`python3 -m py_compile starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- 结果：通过
- 结论：planning hook Python 语法有效。

### Validation 4
- 命令：`读取官方 https://developers.openai.com/codex/hooks`
- 结果：文档明确 `codex_hooks = true`、repo-local command 应从 git root 解析、`PostToolUse` 当前只支持 `Bash`
- 结论：补丁方向成立。

### Validation 5
- 命令：`sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- 结果：`Workflow evals passed`
- 结论：base eval 正向通过。

### Validation 6
- 命令：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base smoke 正向通过，兼容性修补没有带坏轻量基线。

### Validation 7
- 命令：临时目录执行 `apply-starter-pack.sh --profile full`，随后 `git init` 并运行 full smoke
- 结果：`Smoke passed`
- 结论：full profile 在 git 仓库前提下可正常工作，且子目录 hook 命令解析通过。

### Validation 8
- 命令：临时 full 项目删除 `case-12-planning-automation.md` 后重新运行 full smoke
- 结果：按预期失败，命中 `missing file: .agents/evals/case-12-planning-automation.md`
- 结论：与本次补丁相关的反向 smoke 场景有效。

### Validation 9
- 命令：`git diff --check`
- 结果：无输出
- 结论：无 whitespace error。
