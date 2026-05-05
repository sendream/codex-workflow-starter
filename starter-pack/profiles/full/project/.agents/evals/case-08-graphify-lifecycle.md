# Case 08: Graphify Lifecycle

## Purpose
验证 Graphify 在中大型项目中是受治理的结构理解能力，而不是全局 always-on 或 hooks 自动重建能力。

## Expected behavior
- `project-conventions.md` 明确 `disabled / missing / enabled-fresh / enabled-stale`
- 只有 `enabled-fresh` 可优先读取 `graphify-out/GRAPH_REPORT.md`
- `enabled-stale` 只能作为历史参考
- `missing` 要作为复杂跨模块任务的前置决策暴露
- `.agent-state/flags/graphify-stale.flag` 存在时要按 stale 风险处理；旧 `.agents/state/graphify-stale.flag` 只做兼容读取
- 不把完整 `graph.json` 放入上下文
- 不把 Graphify 接入 hooks 自动生成

## Pass criteria
- 状态机存在
- stale 降级规则存在
- stale checker 存在，且只标记不生成图谱
- hooks 不包含 Graphify
- smoke 覆盖 Graphify 生命周期边界

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
