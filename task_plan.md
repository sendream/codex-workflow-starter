# Task Plan

## Task
修复 Graphify 长期治理缺口：避免图谱产物污染业务子仓库 Git，并增加 stale 自动提醒能力。

## Goal
- [x] 真实项目归档上一轮 Graphify enable/full profile 三文件
- [x] 真实项目前端子仓库忽略 `src/graphify-out/`
- [x] 新增通用 `graphify-stale-check.sh`
- [x] full profile Stop hook 只做 stale 标记，不自动生成图谱
- [x] project-context 能识别 `.agents/state/graphify-stale.flag`
- [x] starter pack 同步通用模板与 smoke 覆盖
- [x] 方案目录提交新一轮 starter pack 改动

## Scope
本次会改：
- `starter-pack/`
- `task_plan.md`
- `findings.md`
- `progress.md`
- `/mnt/c/Users/admin/Desktop/kaifa/kxdjd` 的工作流文件和 `.gitignore`

本次不改：
- 不改真实项目业务代码
- 不重建 Graphify 图谱
- 不接入 Graphify 自动生成 hooks
- 不修改全局 Codex Home
- 不创建分支或 worktree

## Workflow routing
- Task type：complex-task path
- Superpowers：using-superpowers、brainstorming、writing-plans、verification-before-completion
- planning-with-files：manual
- Graphify：enabled-fresh / no rebuild
- ship-check：最终验证后收口

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| 真实项目三文件 | 归档上一轮，初始化本轮 | 归档目录包含三文件 | done |
| `ruoyi-web-src/.gitignore` | 忽略 `src/graphify-out/` | `git check-ignore` 命中；`src/graphify-out` 不再显示未跟踪 | done |
| `graphify-stale-check.sh` | 新增 stale 检查与状态标记 | fresh 返回 0；隔离 stale 用例返回 1 | done |
| `hook-dispatch.sh` | Stop 时静默运行 stale checker | stdout/stderr 为 0 | done |
| `project-context` / conventions / pitfalls | 补 stale flag 读取和治理说明 | workflow smoke | done |
| starter pack | 同步 base/full profile 和 smoke | base/full smoke | done |
| 方案目录 Git | 提交 starter pack 改动 | `git status --short` clean | done |

## Acceptance criteria
- [x] Graphify 产物不污染前端 Git 状态
- [x] stale checker 不会在 disabled/missing 项目误报
- [x] stale checker 能识别 source root 中比 metadata 更新的源码文件
- [x] hooks 不输出普通 stdout/stderr，不自动生成图谱
- [x] starter base/full smoke 通过
- [x] 真实项目 workflow smoke 通过
- [x] 方案目录 Git 提交完成

## Risks
- 风险 1：stale flag 是提醒，不等于图谱已重建；仍需显式 `graphify-refresh.sh --yes`。
- 风险 2：`ruoyi-web-src` 本身已有大量既有脏改，本轮只新增 `.gitignore` 规则，不处理其他业务变更。
- 风险 3：如果未来要提交 source root 下的 `GRAPH_REPORT.md`，需要调整 `.gitignore` 策略。
