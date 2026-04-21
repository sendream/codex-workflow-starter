# Findings

## Context
- 项目/模块：`/home/lsy/code/codex-workflow` 与 `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
- 任务：Graphify Git 污染修复 + stale 自动提醒
- 开始时间：2026-04-22

## Key Findings

### Finding 1
- 时间：2026-04-22
- 来源：真实项目 Git 检查
- 位置：`ruoyi-web-src/src/graphify-out/`
- 结论：前端子仓库会把 Graphify 输出显示为未跟踪目录。
- 影响：长期开发中容易误提交 `graph.json` / `graph.html`。
- 处理：给 `ruoyi-web-src/.gitignore` 增加 `src/graphify-out/`。

### Finding 2
- 时间：2026-04-22
- 来源：Graphify policy 复核
- 位置：`.agents/references/project-conventions.md`
- 结论：已有 `Staleness rule`，但缺少自动提醒入口。
- 影响：`enabled-fresh` 可能在源码变化后失真。
- 处理：新增 `graphify-stale-check.sh`，只写 `.agents/state/graphify-stale.flag`，不重建图谱。

### Finding 3
- 时间：2026-04-22
- 来源：hooks 边界复核
- 位置：`.agents/scripts/hook-dispatch.sh`
- 结论：Stop hook 可静默运行 stale checker，不破坏 stdout 协议。
- 影响：能自动提醒图谱过期，同时保持轻量 hook 边界。
- 处理：Stop 中加入 `graphify-stale-check.sh --mark --quiet || true`。

### Finding 4
- 时间：2026-04-22
- 来源：真实项目前端 Git 状态
- 位置：`ruoyi-web-src`
- 结论：前端子仓库已有大量既有脏改。
- 影响：本轮不能把 `git status` 全量 clean 当验收标准，只能验证 `src/graphify-out/` 不再污染。
- 处理：只验证目标路径和 `.gitignore` 规则，不碰其他改动。

## Decisions

### Decision 1
- 决策内容：stale checker 只检查和标记，不运行 `graphify update`。
- 原因：自动生成图谱会带来耗时、上下文污染和 Git 污染。
- 备选方案为什么不用：不接入 Graphify 自动 rebuild hooks。

### Decision 2
- 决策内容：默认忽略 source root 下整个 `graphify-out/`。
- 原因：先防止误提交原始图数据；轻量报告是否提交应由项目策略单独决定。
- 备选方案为什么不用：不默认放行 `GRAPH_REPORT.md`，避免在策略未定时产生混合提交。

## Rule candidates
- [x] Graphify 产物目录应默认进入业务子仓库 `.gitignore`
- [x] stale checker 应纳入 smoke
- [x] hooks 可做 stale 标记，但不得自动重建图谱
