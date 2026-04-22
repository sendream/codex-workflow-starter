# Task Plan

## Task
修正 `sendream full profile` hooks 的当前 Codex 兼容性：去掉无效 `Write|Edit` matcher，改为 git-root 路径解析，并把三文件同步提醒收敛到可靠事件。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-04-22

## Goal
- [x] 把 full profile hooks 收敛到 `SessionStart` / `UserPromptSubmit` / `PostToolUse(Bash)` / `Stop`
- [x] 把 repo-local hook 命令改为 git-root 解析，避免依赖 session `cwd`
- [x] 移除 `post-write` 分支，并把三文件同步提醒迁到可靠事件
- [x] 更新 full smoke / eval / README，使其反映当前官方 Codex hooks 行为
- [x] 完成语法、smoke、eval、子目录命令解析验证

## Scope
本次会改：
- `starter-pack/profiles/full/`
- `starter-pack/README.md`
- 根目录三文件

本次不改：
- 不修改全局 Codex Home
- 不同步真实业务项目
- 不扩张 hook 事件种类
- 不启用 broad `PreToolUse`
- 不默认读取 `~/.codex/sessions`
- 不引入新依赖
- 不创建分支或 worktree

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/profiles/full/project/.codex/hooks.json`
- `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/evals/case-07-hooks-automation.md`
- `starter-pack/profiles/full/project/.agents/evals/case-12-planning-automation.md`
- `starter-pack/profiles/full/README.md`

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、brainstorming（设计已由用户批准）、writing-plans（本计划写入三文件）、verification-before-completion
- planning-with-files mode：manual
- Graphify status：skipped
- Graphify action：不使用

## Assumptions
- 当前官方 Codex hooks 文档仍以 `PostToolUse(Bash)` 为可靠事件边界。
- repo-local hook 命令若依赖相对路径，在从子目录启动 Codex 时会有失效风险。
- 现有 workflow dirty/smoke 机制可依赖 mtime 检测，不必绑定 `post-write` 才能成立。

## Constraints
- 不破坏 `.codex/hooks.json` 单一权威入口。
- 不引入 Graphify 自动生成。
- 不新增 standalone hook 体系或双入口配置。
- 保持 UTF-8（无 BOM）。

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| root three files | 切到本次 hooks 兼容性修正任务 | 人工复核 | done |
| full hooks | 去掉 `Write|Edit`，改 git-root 路径，保留 `Bash` | full smoke、子目录命令解析验证 | done |
| dispatcher/planning helper | 删除 `post-write` 分支，把同步提醒迁到可靠事件 | full smoke、planning hook JSON 验证 | done |
| docs/evals | 更新 README、case-07、case-12、smoke 预期 | full smoke、base eval、反向 smoke | done |
| final verification | 运行语法、smoke、eval、`git diff --check` | 见 `progress.md` Validation | done |

## Acceptance criteria
- [x] full hooks 不再依赖 `Write|Edit`
- [x] full hooks 命令从 git root 解析
- [x] `SessionStart` 命令在子目录也能成功执行
- [x] full smoke 和 eval 与新事实一致
- [x] `git diff --check` 通过

## Evidence required before done
- [x] 每个验收项都有对应验证记录
- [x] 每个 `Execution Table` 行都有 `verify` 结果
- [x] 未验证内容已写入 `progress.md` 的未验证部分

## Risks
- 风险 1：full profile 现在明确假设目标项目是 git 仓库；对非 git 目录不适用。
- 风险 2：当前官方 `PostToolUse` 仍只可靠覆盖 `Bash`；未来 Codex 若扩展事件类型，需要重新评估。
- 风险 3：真实业务项目还没同步本次补丁，旧项目仍可能保留旧 hooks 配置。

## Open questions
- 是否后续把这次 hooks 兼容性修正同步到真实业务项目。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-22 | 直接沿用 `Write|Edit` 作为 `PostToolUse` 事件 | 与当前官方 Codex hooks 行为不一致，存在死分支风险 | 收敛到 `PostToolUse(Bash)` 并把提醒迁到 `UserPromptSubmit` / `Stop` |
