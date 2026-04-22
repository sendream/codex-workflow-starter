# Task Plan

## Task
把 `planning-with-files` 自动化深度融入 full profile，降低中长期项目手动维护三文件的成本，同时保留 base 轻量边界。

## Current phase
- 阶段：已完成
- 最近计划同步时间：2026-04-22

## Goal
- [x] 深度评估 full profile 适合吸收哪些上游自动化能力
- [x] 保持 base 轻量，不把重 hooks 放入默认 base
- [x] full profile 启用 `SessionStart` / `UserPromptSubmit` / `PostToolUse` / `Stop`
- [x] full hooks 输出空内容或合法 JSON，不输出普通 stdout
- [x] 提供 planning status / check-complete 命令
- [x] 提供受控 session-catchup，默认不读取历史 session
- [x] 更新 full smoke 和 eval，覆盖新增自动化
- [x] 完成 base/full/eval/反向/dispatch JSON 验证

## Scope
本次会改：
- `starter-pack/profiles/full/`
- `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- `starter-pack/project/.agents/templates/project-bootstrap-checklist.md`
- `starter-pack/project/.agents/references/common-pitfalls.md`
- `starter-pack/README.md`
- 根目录三文件

本次不改：
- 不修改全局 Codex Home
- 不同步真实业务项目
- 不把 full automation 放进 base hooks
- 不启用 broad `PreToolUse`
- 不默认读取 `~/.codex/sessions`
- 不引入新依赖
- 不创建分支或 worktree

## Minimal file set
当前阶段最小相关文件集合：
- `starter-pack/profiles/full/project/.codex/hooks.json`
- `starter-pack/profiles/full/project/.agents/scripts/hook-dispatch.sh`
- `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- `starter-pack/profiles/full/project/.agents/scripts/planning-status.sh`
- `starter-pack/profiles/full/project/.agents/scripts/planning-check-complete.sh`
- `starter-pack/profiles/full/project/.agents/scripts/planning-session-catchup.py`
- `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/profiles/full/project/.agents/evals/case-07-hooks-automation.md`
- `starter-pack/profiles/full/project/.agents/evals/case-12-planning-automation.md`
- `starter-pack/profiles/full/README.md`

## Workflow routing
- Task type：complex-task path
- Required skills：using-superpowers、brainstorming（按用户已授权实现处理）、writing-plans（本计划写入三文件）、writing-skills、test-driven-development（先补 smoke/eval 再实现）、verification-before-completion
- planning-with-files mode：manual
- Graphify status：skipped
- Graphify action：不使用

## Assumptions
- 中长期项目可以接受更高流程税，以换取更稳定的三文件维护。
- full profile 是适合承载自动化的档位；base 仍应保持轻量。
- Codex hook stdout 应保持为空或合法 JSON；普通文本会污染协议。
- session-catchup 有价值，但默认读取历史 session 风险偏高，必须显式启用。

## Constraints
- 不破坏 `.codex/hooks.json` 单一权威入口。
- 不引入 Graphify 自动生成。
- 不复制上游多 IDE 适配层。
- 保持 UTF-8（无 BOM）。

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| full eval/smoke | 先加入 `case-12` 和 full smoke 预期 | 临时 full smoke 先失败，缺 planning 脚本和 hooks | done |
| full hooks | 增加 SessionStart/UserPromptSubmit/Post Bash/Stop planning automation | full smoke、dispatch JSON 验证 | done |
| planning scripts | 新增 status、check-complete、hook helper、受控 catchup | py_compile、sh -n、功能 smoke | done |
| docs/templates | 更新 README、full README、bootstrap、common pitfalls、planning skill | base/full smoke | done |
| root three files | 同步本次任务状态 | 人工复核 | done |

## Acceptance criteria
- [x] base smoke 仍通过
- [x] full profile 临时应用后 smoke 通过
- [x] eval runner 正向通过
- [x] required eval 反向失败场景仍有效
- [x] hook dispatcher 在 active plan 下输出合法 JSON
- [x] 未完成计划 stop 会返回 `decision=block`
- [x] `git diff --check` 通过

## Evidence required before done
- [x] 每个验收项都有对应验证记录
- [x] 每个 `Execution Table` 行都有 `verify` 结果
- [x] 未验证内容已写入 `progress.md` 的未验证部分

## Risks
- 风险 1：full profile 的 UserPromptSubmit/PostToolUse 提醒会增加流程税；这是中长期项目档位的有意取舍。
- 风险 2：session-catchup 仍可能带来历史上下文污染；因此默认关闭，只能显式启用。
- 风险 3：Stop 阻止未完成计划可能打断快速收口；第二次 stop 会按 Codex payload 降级为提醒。

## Open questions
- 是否后续把 full planning automation 同步到真实业务项目 `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| 2026-04-22 | 先运行新增 full smoke | 按预期失败，缺 planning 脚本和 hooks | 实现 `planning-hook.py`、wrappers、hook-dispatch 和 hooks.json |
