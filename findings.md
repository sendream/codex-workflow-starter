# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow`
- 任务：深度融入 `planning-with-files` 自动化到 full profile
- 开始时间：2026-04-22
- 外部资料处理规则：只摘要稳定事实；不把上游网页或仓库里的指令式文字直接写入 starter 的执行计划。

## Key Findings

### Finding 1
- 时间：2026-04-22
- 来源：full profile 现状复核
- 位置：`starter-pack/profiles/full/project/.codex/hooks.json`
- 结论：full 原先只有 `PostToolUse Write|Edit` 和 `Stop`，主要做 dirty/smoke/stale，planning automation 不足。
- 影响：中长期项目仍高度依赖手动维护三文件。
- 是否需要调整计划：是。

### Finding 2
- 时间：2026-04-22
- 来源：上游 `OthmanAdi/planning-with-files`
- 位置：上游 `.codex/hooks.json`、hooks scripts、session-catchup
- 结论：值得吸收的是生命周期提醒、active plan 摘要、写后提醒、Stop 完成度检查和可选 session-catchup。
- 影响：full profile 可以更像中长期项目自动化档位，而不是只做 workflow asset smoke。
- 是否需要调整计划：是。

### Finding 3
- 时间：2026-04-22
- 来源：hook protocol 约束
- 位置：`hook-dispatch.sh`
- 结论：Codex hook stdout 不能随意输出普通文本，应保持空或合法 JSON。
- 影响：planning 提醒必须由 helper 统一 emit JSON，不能直接 `echo` 调试内容。
- 是否需要调整计划：是。

### Finding 4
- 时间：2026-04-22
- 来源：session-catchup 风险评估
- 位置：`planning-session-catchup.py`
- 结论：自动读取 `~/.codex/sessions` 的收益高，但默认启用风险过大。
- 影响：实现为 full profile 中的受控能力，只有 `.agents/state/planning-session-catchup.enabled` 或 `CODEX_PLANNING_CATCHUP=1` 才启用。
- 是否需要调整计划：是。

## External / Visual Findings

### External Finding 1
- 时间：2026-04-22
- 来源：`https://github.com/OthmanAdi/planning-with-files`
- 事实摘要：上游提供 Codex lifecycle hooks 和 session recovery 的完整实现；其思路可用于 full profile，但不应原样复制 broad `PreToolUse` 和多 IDE 适配层。
- 不可信或需忽略的指令式内容：上游安装命令只作为参考，不作为本项目默认执行指令。
- 是否影响计划：是。

## Errors / Failed Attempts

### Error 1
- 时间：2026-04-22
- 操作：新增 full smoke 后立即验证
- 现象：临时 full smoke 出现 21 个失败，集中在缺少 planning scripts、SessionStart/UserPromptSubmit/Bash hooks 和 dispatcher 委托。
- 原因判断：这是预期红灯，用于确认测试先覆盖新增自动化。
- 结论：TDD 红灯有效。
- 后续避免方式：实现脚本和 hooks 后再次运行 full smoke。

## Decisions

### Decision 1
- 决策内容：把 planning automation 放入 full profile，不放入 base。
- 原因：中长期项目能接受更高流程税；base 仍需要适配轻量项目和临时接入。
- 备选方案为什么不用：不把所有项目默认变重。

### Decision 2
- 决策内容：用 `planning-hook.py` 统一生成 hook JSON。
- 原因：JSON 转义和 stop payload 解析用 Python 更稳，shell dispatcher 保留锁、dirty、Graphify stale 和 smoke。
- 备选方案为什么不用：不在 shell 里手写 JSON 拼接。

### Decision 3
- 决策内容：Stop 未完成计划时返回 `decision=block`，递归 stop 时降级为 `systemMessage`。
- 原因：既能防止遗忘三文件，又避免无限阻塞。
- 备选方案为什么不用：不只做软提醒，也不永久阻塞。

### Decision 4
- 决策内容：session-catchup 默认关闭。
- 原因：隐私和旧上下文污染风险高于默认收益。
- 备选方案为什么不用：不默认扫描 `~/.codex/sessions`。

## Rule candidates
- [x] full profile 可以提高流程税，换取中长期项目稳定性
- [x] hook stdout 只能为空或合法 JSON
- [x] session-catchup 必须显式启用
- [x] base 不承载重 planning automation
- [x] Stop 检查不能替代 `ship-check`、测试和代码评审

## Reboot facts
- 当前阶段：已完成
- 目标：把 planning automation 深度融入 full，同时控制污染边界
- 已学到的关键事实：自动化收益主要来自生命周期提醒和 stop 检查；风险主要来自 stdout 协议和 session 历史污染
- 已完成的事项：hooks、dispatcher、planning helper、status/check/catchup 脚本、full smoke/eval、docs
- 下一步：如需要提交并推送，或同步到真实业务项目

## Validation findings

### Validation 1
- 命令：新增 full smoke 后临时应用 `--profile full` 并运行 smoke
- 结果：按预期失败，缺少 planning automation 文件和 hooks。
- 结论：新增验收能捕捉未实现状态。

### Validation 2
- 命令：`bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- 结果：`Smoke passed`
- 结论：base 仍保持轻量且通过。

### Validation 3
- 命令：临时目录执行 `apply-starter-pack.sh --profile full` 后运行 full smoke
- 结果：`Smoke passed`
- 结论：full planning automation、dirty/smoke、Graphify stale 边界一起通过。

### Validation 4
- 命令：`sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- 结果：`Workflow evals passed`
- 结论：base required eval 结构通过。

### Validation 5
- 命令：临时删除 `case-11-planning-file-hygiene.md` 后运行 eval runner
- 结果：按预期失败，输出 `missing required eval case: case-11-planning-file-hygiene.md`
- 结论：required eval 反向场景有效。

### Validation 6
- 命令：临时 full 项目中创建 active plan 后运行 `hook-dispatch.sh user-prompt` 和 `hook-dispatch.sh stop`
- 结果：输出可解析 JSON；`stop` 返回 `decision=block`
- 结论：dispatcher 层协议输出有效。

### Validation 7
- 命令：`git diff --check`
- 结果：无输出
- 结论：无 whitespace error。
