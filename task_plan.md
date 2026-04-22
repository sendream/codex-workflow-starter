# Task Plan

## Task
为多项目 Codex 工作流 starter pack 增加可选 `windows-browser-regression` profile：在 WSL 中显式控制 Windows 宿主机 Chrome 做页面回归，不进入默认 base/full；并补做真实 runtime 风险实证与源模板修复回写。

## Goal
- [x] `apply-starter-pack.sh` 支持多 profile 叠加
- [x] 新增 `windows-browser-regression` profile
- [x] profile 提供 Windows Chrome start / stop / cdp-check / regression runner / smoke
- [x] base 只加最小可选入口，不把该能力塞进默认流程
- [x] 文档明确前置条件、污染边界、CDP 安全边界和使用方式
- [x] 完成 base、full、browser-regression、full+browser-regression 四类验证
- [x] 实证验证 starter 源脚本是否存在 runtime 风险
- [x] 把真实项目已验证的 `windows-chrome-start.sh` 修复回写到 starter 源模板

## Scope
本次会改：
- `starter-pack/`
- `task_plan.md`
- `findings.md`
- `progress.md`

本次不改：
- 不改真实项目业务代码或部署资产
- 不修改 `/mnt/d/WSL/codex-home/AGENTS.md`
- 不自动重建 Graphify 图谱
- 不接入 Graphify 自动生成 hooks
- 不把 browser regression 放进默认 base/full 常驻流程
- 不创建分支或 worktree

## Workflow routing
- Task type：complex-task path
- Superpowers：using-superpowers、writing-plans、test-driven-development（配置/文档场景降级为先写验收再实现）、verification-before-completion
- planning-with-files：manual
- Graphify：保持现状 / no rebuild
- Browser regression：optional profile / explicit only
- ship-check：最终验证后收口

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| `task_plan.md` / `findings.md` / `progress.md` | 切换到新任务并同步状态 | 三文件指向同一任务 | done |
| `starter-pack/scripts/apply-starter-pack.sh` | 支持多个 `--profile` 叠加 | base/full/browser/full+browser 复制验证 | done |
| `profiles/windows-browser-regression/` | 新增 profile README、scripts、reference、eval、smoke | profile smoke 通过 | done |
| base `project-context` / README / checklist | 加 browser regression 可选入口 | grep 命中相关入口；base smoke 通过 | done |
| profile scripts | start / cdp-check / run / stop 行为可自检 | syntax + smoke + dry-run 风格验证 | done |
| `starter-pack/profiles/windows-browser-regression/project/.agents/scripts/windows-chrome-start.sh` | 复现并修复 PowerShell `ArgumentList` 空参数 bug | starter 临时目录 `start -> cdp-check -> stop` 通过 | done |

## Acceptance criteria
- [x] 可用 `--profile full --profile windows-browser-regression` 叠加应用
- [x] browser regression profile 不修改默认 hooks，不进入默认 smoke
- [x] profile 自带单独 smoke，可检查脚本与文档结构
- [x] base 仍可单独通过 smoke
- [x] full 仍可单独通过 smoke
- [x] full + browser regression 叠加后 base/full smoke 仍通过，profile smoke 通过
- [x] 文档清楚说明需要独立 Chrome profile、CDP 端口、Playwright 依赖边界
- [x] starter 临时应用目录里 `windows-chrome-start.sh` 不再因 WSL -> PowerShell 环境变量透传失败而启动异常

## Risks
- 风险 1：默认 browser regression smoke 仍以结构/边界验证为主，不会自动替代真实 Windows Chrome runtime 连通性回归；本轮已手工补做 runtime 实证。
- 风险 2：若项目没有 `playwright` 依赖，runner 只能给出明确缺口提示，不能自动补依赖。
- 风险 3：多 profile 叠加若未来继续增长，apply 顺序和文件冲突策略需要持续约束。
