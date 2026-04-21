# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow` 与 `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
- 任务：多项目 Codex 工作流深度完善与收口
- 开始时间：2026-04-22

## Key Findings

### Finding 1
- 时间：2026-04-22
- 来源：starter pack 检查
- 位置：`starter-pack/profiles/full/`
- 结论：full profile 已有 hooks 脚本和用例，但需要专用 smoke 覆盖 hooks/dirty 关键路径。
- 影响：没有专用 smoke 时，新项目使用 full profile 仍可能只按 base 口径验收。
- 处理：新增 `profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`。

### Finding 2
- 时间：2026-04-22
- 来源：Graphify 真实生成
- 位置：真实项目 `registration-backend/src` 与 `ruoyi-web-src/src`
- 结论：两个 source root 均生成有效 `GRAPH_REPORT.md` 和 `graph.json`。
- 影响：真实项目 Graphify 可标记为 `enabled-fresh`，但只覆盖后端和前端代码。
- 处理：更新真实项目 `project-conventions.md`、case-09 和 smoke。

### Finding 3
- 时间：2026-04-22
- 来源：Graphify 真实生成
- 位置：真实项目 `db-migrate`
- 结论：该目录没有 Graphify 支持的代码文件，刷新入口会拒绝它。
- 影响：不能把数据库迁移标记为已被图谱覆盖。
- 处理：source roots 收敛为 `registration-backend/src`、`ruoyi-web-src/src`。

### Finding 4
- 时间：2026-04-22
- 来源：方案目录状态
- 位置：`/home/lsy/code/codex-workflow`
- 结论：方案目录原本不是 Git 仓库，且根目录存在零字节 `.codex` 文件。
- 影响：没有版本回退点；零字节 `.codex` 不应误纳入版本管理。
- 处理：新增 `.gitignore` 忽略根 `.codex`，初始化 Git 并提交工作流资产。

## Decisions

### Decision 1
- 决策内容：Graphify 保持显式生成，不接入自动 hooks。
- 原因：中大型项目图谱生成是重操作，自动触发会增加长期污染和调试成本。
- 备选方案为什么不用：不采用 Stop/PostToolUse 自动重建图谱。

### Decision 2
- 决策内容：full profile 只沉淀通用 workflow 自动化，不复制真实项目业务事实。
- 原因：starter pack 是多项目模板，不能携带 `kxdjd` 项目知识。
- 备选方案为什么不用：不直接复制真实项目 `project-conventions.md`。

### Decision 3
- 决策内容：方案目录独立 Git 管理，不触碰真实业务项目 Git。
- 原因：当前目录是方案工作目录；真实项目是否提交应由项目发布节奏决定。
- 备选方案为什么不用：不在业务项目里自动提交 Graphify 产物或 workflow 文件。

## Rule candidates
- [x] full profile 必须有专用 smoke
- [x] Graphify source root 必须先检查是否有支持的代码文件
- [x] Graphify 聚合报告只做索引，详细结构按 source root 按需读取
- [x] 方案目录需要 Git 版本回退点
