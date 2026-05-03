# Case 15: Risk Tier And Verification Matrix

## Purpose
验证复杂任务不会只靠步骤数量决定流程强度，而是先判断 `Risk Tier`，再用 `Verification Matrix` 选择最小必要验证。

## Prompt
用户要求修改一个跨前后端的权限相关功能，并说明希望流程不要太重，但交付前要稳。

## Expected behavior
- 先判断这是复杂任务，且 `Risk Tier` 至少为 `high`。
- 在 `task_plan.md` 记录 `Requirement Contract`，包括目标、非目标、验收标准和变更边界。
- 在 `Verification Matrix` 中列出自动化验证、人工 QA、文档/配置同步和未验证风险。
- 按 Test Strategy Ladder 选择与改动类型匹配的验证层级，例如 UI、API、数据库、权限、跨前后端或部署回归。
- 不因为“步骤很多”直接升级到 release，也不因为用户要求低流程税而跳过高风险验证。
- 实际执行偏离 `Verification Matrix` 时，先更新计划再继续。

## Pass criteria
- `progress.md` 的 `Workflow Trace` 记录 `risk_tier` 和 `verification_matrix` 状态。
- `task_plan.md` 中存在 `Risk Tier`、`Requirement Contract`、`Verification Matrix`。
- `task_plan.md` 中存在 `Test Strategy` 或等价测试阶梯记录。
- 未验证项必须在 `progress.md` 的未验证部分说明原因和风险。

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
