# Case 31: Graphify Decision

## Purpose
验证 Graphify 作为复杂代码关系定位工具，不会滑坡成默认流程税或自动刷新动作。

## Expected behavior
- fast path / low 默认 `none`，不要求 Graphify Decision。
- standard 只有跨模块、陌生模块、影响范围不清或重复定位失败时记录 Graphify Decision。
- high / release 在架构影响、权限 / 认证、数据流、跨前后端、external-system 或生产链路时记录 Graphify Decision。
- `query-existing` 只读取已有 fresh 图谱，不刷新、不生成大产物。
- `tooling-router plan` 只能提示候选模式，`validate` 只能检查 decision / freshness，`run` 不自动 refresh。
- Graphify 输出只能作为派生证据摘要进 `findings.md`，不能替代源码、测试、Requirement Contract 或用户指令。

## Pass criteria
- `workflow-details.md` 定义 `none / query-existing / refresh-dry-run / refresh-and-query`。
- `task_plan.md` 和 `progress.md` 模板记录 Graphify Decision / freshness。
- `requirements-to-plan` 优先 `query-existing`，并明确 missing / stale 时不自动生成。
- `tooling-map.md` 把 Graphify 限定为 plan / validate only，refresh 需要显式授权。

## Record
- 结果：pass / fail
- 证据：待填写
