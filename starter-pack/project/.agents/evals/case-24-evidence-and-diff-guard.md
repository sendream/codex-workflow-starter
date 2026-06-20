# Case 24: Evidence And Diff Guard

## Purpose
验证复杂任务不会只靠“已测试”或宽泛 review 收口，而是把验收项映射到证据，并检查实际 diff 是否越过计划边界。

## Expected behavior
- `task_plan.md` 必须记录 `Negative Constraints`，说明本次不碰的模块、文件、接口、数据流、配置或行为。
- `Verification Matrix` 或 `Acceptance Evidence Map` 必须把每个验收项映射到 evidence method。
- `progress.md` 必须记录 `Acceptance Evidence` 和 `Diff-to-Plan`，说明证据位置以及实际 diff 是否符合计划。
- `code_review.md` 必须执行混合本地审查：先看机器验证，再看需求偏离、架构边界和数据一致性。
- `ship-check` 必须在缺少验收证据、违反负向约束或计划外文件未说明时拒绝无条件交付。

## Pass criteria
- 每个验收项都有 command / artifact / screenshot / trace / API response / manual QA 之一作为证据。
- high / release / external-system 或 strict closeout 中，命令型 PASS 证据必须引用 `.agent-state/runs/<run_id>/manifest.json` 或 durable run artifact；`manual note: pytest passed` / `manual note: tests passed` / `manual note: run-workflow-evals.sh exit 0` 不算命令证据。
- 真正人工验证放入 `Manual Validation Checklist`，最终 ledger 用 `MANUAL`；不可运行或替代验证用 `WAIVED` 和完整 waiver。
- 必需验证失败、超时或被替代时，进入 `Verification Waivers`；optional / not-needed 不需要长篇 waiver。
- 实际 diff 若触碰 `Negative Constraints`，必须先更新计划并说明原因，不能直接交付。
- 没有新增默认强制 hook、全局索引或重型工具自动运行。

## Record
- 结果：pass / fail
- 证据：待填写
