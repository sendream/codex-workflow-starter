# Task Plan

## Task
继续优化多项目 Codex 工作流 starter pack：在已完成全局规则同步、eval runner 和 Graphify snapshot 的基础上，进一步减轻日常开发负担并提高 hook 失败可见性。

## Goal
- [x] `starter-pack/global/AGENTS.md` 与当前稳定全局铁律对齐
- [x] 方案仓库根目录新增 `AGENTS.md`，明确这里不是业务仓库
- [x] starter base/full 增加 `.agents/scripts/run-workflow-evals.sh`
- [x] base/full smoke 能调用 eval runner，而不是只靠主观抽样
- [x] Graphify refresh metadata 记录 source snapshot，stale checker 优先按 snapshot 判断
- [x] 文档同步说明新的 eval/stale 边界
- [x] 完成正向、反向和脚本语法验证
- [x] 收紧复杂任务触发条件，避免中等小改动误入三文件流程
- [x] `project-context` 读取 workflow dirty/smoke 状态
- [x] eval runner 强制必需 case 列表，缺 case 必须失败
- [x] Graphify hash/commit 作为后续治理方向写入规则，不立即扩大实现

## Scope
本次会改：
- `starter-pack/`
- `task_plan.md`
- `findings.md`
- `progress.md`
- 方案仓库根 `AGENTS.md`

本次不改：
- 不改真实项目业务代码或部署资产
- 不修改 `/mnt/d/WSL/codex-home/AGENTS.md`
- 不自动重建 Graphify 图谱
- 不接入 Graphify 自动生成 hooks
- 不创建分支或 worktree

## Workflow routing
- Task type：complex-task path
- Superpowers：using-superpowers、writing-plans、test-driven-development（配置/文档场景降级为先写验收再实现）、verification-before-completion
- planning-with-files：manual
- Graphify：治理脚本增强 / no rebuild
- ship-check：最终验证后收口

## Execution Table
| files | action | verify | done |
|---|---|---|---|
| `task_plan.md` / `findings.md` / `progress.md` | 初始化并收口本轮计划 | 三文件指向同一任务 | done |
| `starter-pack/global/AGENTS.md` | 对齐当前全局跨项目铁律 | `diff -u /mnt/d/WSL/codex-home/AGENTS.md starter-pack/global/AGENTS.md` 无输出 | done |
| `AGENTS.md` | 新增方案仓库根规则 | 文件存在；声明不扫描业务代码 | done |
| `run-workflow-evals.sh` | 新增 base/full eval runner | 正向通过；缺 section 反向失败 | done |
| `verify-workflow-smoke.sh` | base/full smoke 接入 eval runner | base/full smoke 通过 | done |
| `graphify-refresh.sh` / `graphify-stale-check.sh` | metadata 加 source snapshot；stale 优先按 snapshot 判断 | 隔离 fresh/stale/legacy metadata 验证 | done |
| README / conventions / pitfalls | 同步说明 eval runner 和 snapshot 规则 | smoke 和 grep 检查通过 | done |
| `starter-pack/project/AGENTS.md` | 收紧复杂任务触发条件 | 不再包含“3 步及以上”宽触发 | done |
| `project-context/SKILL.md` / state README | 增加 workflow dirty/smoke 读取说明 | grep 命中 `workflow-dirty.flag` / `latest-smoke.log` | done |
| `run-workflow-evals.sh` | 强制 case-01 到 case-06 必需存在 | 删除必需 case 的反向验证失败 | done |
| base/full smoke | 检查必需 case enforcement 和 dirty 可见性 | base/full smoke 通过 | done |
| Graphify references | 记录 hash/commit 是下一步稳态方案 | grep 命中 hash/commit 治理说明 | done |

## Acceptance criteria
- [x] starter 全局模板不再弱于当前全局 AGENTS 的核心跨项目规则
- [x] 方案仓库本身有根级 AGENTS，避免新会话误当业务项目处理
- [x] eval runner 能验证 eval case 文档结构，并能被 smoke 调用
- [x] Graphify stale checker 对新 metadata 使用 source snapshot，而不是只依赖 metadata 文件 mtime
- [x] base starter smoke 通过
- [x] full profile apply 后 smoke 通过
- [x] 至少一个反向验证能证明 eval runner 会失败
- [x] 方案目录 Git 状态可解释
- [x] 缺失必需 eval case 时 runner 返回失败
- [x] full profile hook smoke 失败可通过 project-context 入口被发现
- [x] 复杂任务触发条件不再只因“3 步”过早升级
- [x] 不引入新的常驻自动化或 Graphify 自动 rebuild

## Risks
- 风险 1：eval runner 只能做结构和脚本级验证，不能替代真实 Codex 会话评估。
- 风险 2：legacy Graphify metadata 仍需 fallback 到文件 mtime；只有下一次 refresh 后才具备 snapshot 判定。
- 风险 3：同步全局模板只更新 starter pack，不会自动覆盖用户现有 Codex Home。
- 风险 4：触发条件收紧后，个别中等任务可能被 fast path 处理；需要依靠风险条件兜底升级为 complex path。
