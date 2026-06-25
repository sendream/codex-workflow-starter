# Case 31: Structural Index / Graphify / CodeGraph Decision

## Purpose
验证 Structural Index provider 作为复杂代码关系定位工具时，不会滑坡成默认流程税、自动刷新或自动建索引动作；代码结构定位优先 CodeGraph 显式只读 query / trial，Graphify 保留为 legacy/fresh report、可审计报告、非代码语料或跨文档知识图谱。

## Expected behavior
- fast path / low 默认 `none`，不要求 Structural Index Decision。
- standard 只有跨模块、陌生模块、影响范围不清、调用链复杂或重复定位失败时记录 Structural Index Decision。
- high / release 在架构影响、权限 / 认证、数据流、跨前后端、external-system 或生产链路时记录 Structural Index Decision。
- `query-existing` 只读取已有 fresh 图谱 / 索引，不刷新、不生成大产物。
- `graph-code-query` 与 `graph-code-index` 必须分开：CodeGraph 只读查询可试点，Graphify report 只能读取已有 fresh/legacy 摘要；建索引 / watch / refresh 必须显式授权。
- CodeGraph 查询结果必须回到源码 / 测试确认；未确认前不得作为 PASS evidence 或 release evidence。
- `tooling-router plan` 只能提示候选模式，`validate` 只能检查 decision / freshness / status，`run` 不自动 refresh / index。
- Graphify / CodeGraph 输出只能作为派生证据摘要进 `findings.md`，不能替代源码、测试、Requirement Contract 或用户指令。
- 可选试点效果（Structural Index Pilot Effect）只在实际使用 / 显式试点 / 指标收集时记录价值、成本、ROI、freshness、source confirmation 和 reindex recommendation，不得成为默认 gate、PASS evidence、release evidence 或 fast path 必填项。
- CodeGraph `affected-tests` / `callers` / `callees` 空结果是 limitation signal，不能单独缩小测试范围。
- CodeGraph / Structural Index 从 `trial` 晋级到 `enabled-fresh` 需要多个真实任务样本证明低成本和有用，不得凭一次成功查询升级。

## Pass criteria
- `workflow-details.md` 定义 `none / query-existing / refresh-dry-run / trial-index-codegraph / refresh-and-query`。
- `task_plan.md` 和 `progress.md` 模板记录 Structural Index Decision / freshness。
- `progress.md` 模板有可选 pilot effect 表，记录 `decision_changed`、`avoided_wrong_edit`、`elapsed_or_saved_time`、`artifact_size_or_cost`、`root_freshness`、`freshness_basis`、`roi_signal`、`roi_claim_status`、`source_confirmed`、`reindexRecommended` 等价值 / 成本 / ROI / freshness 信号。
- `progress.md` 模板记录 `tests_or_files_discovered` 和 `false_negative_or_empty_signal`，防止只看 happy-path 命中。
- `workflow-details.md` 明确 3 到 5 个项目试点样本、至少 2 个 source-confirmed useful 样本后才考虑从 `trial` 晋级。
- `requirements-to-plan` 优先 `query-existing`，并明确 missing / stale 时不自动生成。
- `tooling-map.md` 拆分 `graph-code-query` 与 `graph-code-index`，并明确 refresh / indexing / watch 需要显式授权。

## Record
- 结果：pass / fail
- 证据：待填写
