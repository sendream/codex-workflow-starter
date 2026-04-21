# Task Plan

## Task
按用户同意的建议继续完善多项目 Codex 工作流：补 full profile smoke、真实启用 Graphify、初始化方案目录 Git 管理，并完成最终验证。

## Goal
- [x] starter pack 有 `profiles/full`
- [x] full profile 包含 hooks、dirty checker、state、归档模板和专用 smoke
- [x] Graphify 刷新脚本有受控入口、PATH fallback、unsupported source root 预检和聚合报告
- [x] 真实项目 Graphify 状态升级为 `enabled-fresh`，范围只覆盖已生成图谱的 source roots
- [x] 方案目录初始化 Git 并提交当前工作流资产
- [x] 方案目录与真实项目状态文件同步完成

## Scope
本次会改：
- `starter-pack/`
- `.gitignore`
- `task_plan.md`
- `findings.md`
- `progress.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxdjd` 下的工作流文件和 Graphify 产物状态记录

本次不改：
- 不改真实项目业务代码
- 不接入 Graphify 自动 hooks
- 不扫描项目根目录 `.`
- 不把 `graph.json` 放进上下文
- 不修改全局 Codex Home
- 不创建分支或 worktree

## Workflow routing
- Task type：complex-task path
- Superpowers：using-superpowers、executing-plans、verification-before-completion
- planning-with-files：manual
- Graphify：explicit `--dry-run` / `--yes`
- ship-check：最终验证后收口

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| `starter-pack/profiles/full/` | 新增 full profile 和专用 smoke | full profile apply + smoke | done |
| `starter-pack/project/.agents/scripts/graphify-refresh.sh` | 增加 unsupported source root 预检和聚合报告 | base smoke + dry-run | done |
| 真实项目 Graphify | 显式生成后端/前端 source root 图谱 | 报告和 graph.json 存在；`db-migrate` 被拒绝 | done |
| 真实项目规则 | 更新 `project-conventions.md` 和 smoke/eval | workflow smoke | done |
| 方案目录 Git | `git init` 并提交当前资产 | `git status --short` clean | done |
| 三文件状态 | 同步本轮任务结果 | 人工核对最终汇报一致性 | done |

## Acceptance criteria
- [x] starter base smoke 通过
- [x] starter full profile smoke 通过
- [x] 真实项目 workflow smoke 通过
- [x] Graphify 后端/前端报告存在且非空
- [x] `db-migrate` 未被误标记为 Graphify 覆盖
- [x] 方案目录 Git 已可回退

## Risks
- 风险 1：Graphify 只能加速结构理解，不替代源码阅读、测试和 review。
- 风险 2：full profile 适合中大型项目；小项目可继续用 base profile，避免流程成本过高。
- 风险 3：既有项目从 base 升级到 full 时，默认不覆盖已有文件；需要先 dry-run，必要时显式 `--overwrite`。
