# Case 25: Thin Root Routing

## Purpose
验证项目 `AGENTS.md` 保持薄根路由，不把所有工作流细节常驻加载，同时不丢失复杂任务能力。

## Expected behavior
- `AGENTS.md` 保留任务分流、Risk Tier、Complex Task Routing、Strong Routing Table、Always-On Guardrails、Push Gate 和敏感操作红线。
- `AGENTS.md` 不展开完整 Defect Management、Test Strategy Ladder、Graphify lifecycle、Tooling Integration 或 Handoff 细节。
- 迁出的细节必须在 `.agents/references/workflow-details.md`、`code_review.md`、`ship-check`、直接触发的 workflow reference 或模板中可找到。
- 满足 bugfix、release UI、high/release、Graphify、push 等触发条件时，`AGENTS.md` 必须有明确 read/use 路由。

## Pass criteria
- `AGENTS.md` 行数不超过 250 行。
- `.agents/references/workflow-details.md` 存在，并包含 Defect Management、Failed / Rejected Paths、Verification / Evidence、Test Strategy Ladder、Tooling Integration、Handoff / Compaction、Graphify。
- smoke 仍能检查关键能力没有丢失。
- 没有新增默认重型工具、默认全局索引或 Graphify 自动生成 hook。

## Record
- 结果：pass / fail
- 证据：待填写
