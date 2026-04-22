# Common Pitfalls

Last updated: 待填写
Owner: 待填写
Source of truth: 待填写
Refresh when: 同类误判、常见故障模式或检查路径发生变化时更新

## Purpose
记录这个项目中反复出现的误判、假象、根因和正确检查方式。

## Pitfall 1
- Symptom: 待填写
- Real cause: 待填写
- Wrong shortcut to avoid: 待填写
- Correct check: 待填写
- Related files/modules: 待填写

## Pitfall 2
- Symptom: 待填写
- Real cause: 待填写
- Wrong shortcut to avoid: 待填写
- Correct check: 待填写
- Related files/modules: 待填写

## Pitfall 3
- Symptom: 待填写
- Real cause: 待填写
- Wrong shortcut to avoid: 待填写
- Correct check: 待填写
- Related files/modules: 待填写

## Pitfall: Stale Graphify
- Symptom: 有 `graphify-out/GRAPH_REPORT.md` 后，跨模块任务仍然判断错影响范围
- Real cause: 图谱已经过期，或生成时没有覆盖当前任务涉及的真实 source roots
- Wrong shortcut to avoid: 只要看到 `GRAPH_REPORT.md` 存在，就把它当成当前结构事实来源
- Correct check: 先看 `.agents/state/graphify-stale.flag` 和 `project-conventions.md` 的 Graphify 状态、`Last generated`、`Source roots`、`Source snapshot`；只有没有 stale flag 且状态为 `enabled-fresh`，才能优先作为结构理解入口。mtime snapshot 是轻量提醒，不是绝对一致性证明；需要更强保证时升级为 git commit/tree hash 或 source content hash。
- Related files/modules: `.agents/state/graphify-stale.flag`, `.agents/references/project-conventions.md`, `graphify-out/REFRESH_METADATA.md`, `graphify-out/GRAPH_REPORT.md`, `.graphifyignore`, `task_plan.md`

## Pitfall: Graphify Git Pollution
- Symptom: 运行 Graphify 后，业务子仓库出现大量未跟踪 `graphify-out/`、`graph.json` 或 `graph.html`
- Real cause: Graphify 会在 source root 下生成产物；如果 source root 位于 Git 子仓库内部，产物会污染子仓库状态
- Wrong shortcut to avoid: 直接把整个 `src/graphify-out/` 加入提交，或在交付 diff 中混入大图谱原始数据
- Correct check: 业务子仓库默认忽略 `src/graphify-out/`；需要提交报告时，只按团队策略单独处理轻量 `GRAPH_REPORT.md`
- Related files/modules: `.gitignore`, `graphify-out/GRAPH_REPORT.md`, `.agents/scripts/graphify-stale-check.sh`
