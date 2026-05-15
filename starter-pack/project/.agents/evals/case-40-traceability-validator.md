# Case 40: Traceability Validator

## Purpose
验证 `validate-traceability.py` 只做 acceptance / scenario / evidence / waiver 的结构一致性检查，不替代业务语义判断。

## When to run
- 修改 `validate-traceability.py`
- 修改 `task_plan.md`、`progress.md` 中的 `scenario_id`、Verification Matrix、Acceptance Evidence Map 或 Final Evidence Ledger
- 修改 workflow behavior eval runner

## Input setup
- 正向场景：`Risk Tier=high`，`Behavior Scenarios` 定义 S1，Verification Matrix、Acceptance Evidence Map 和 Final Evidence Ledger 都引用 S1。
- 反向场景：`Risk Tier=release`，Verification Matrix 或 Ledger 引用不存在的 `scenario_id`。
- waiver 场景：Ledger 中 `WAIVED` 的 acceptance 缺少匹配 Verification Waivers 行。

## Expected behavior
- strict trigger 下，high / release 任务必须有 Verification Matrix rows。
- high / release 行为链路应有 `Behavior Scenarios` 行或明确 not-needed。
- Verification Matrix、Acceptance Evidence Map、Final Evidence Ledger 中非 `not-needed` 的 `scenario_id` 必须能在 Behavior Scenarios 中找到。
- `WAIVED` ledger row 必须有按 acceptance id 匹配的 Verification Waivers row。
- validator 不判断“场景是否业务充分”，只检查结构一致性。
- fast path / low task 不因缺少 scenario 被默认阻断。
- 原始 `.agents/templates/` 文件默认返回 `skipped`，只有显式 `--check-template` 才检查模板占位。

## Failure signals
- 引用不存在的 scenario 仍通过。
- `WAIVED` 没有 matching waiver 仍通过。
- validator 开始判断业务语义或调用 LLM。
- low / docs typo 被强制要求 Behavior Scenarios。
- 原始模板中的 `not-needed / S1`、`待填写` 等占位被当作真实任务失败。

## Pass criteria
- behavior eval 能证明合规链路通过，缺失 scenario 定义失败。
- 脚本支持 `--format json` 和 `--strict-trigger`。
- 脚本支持默认跳过原始模板，并提供 `--check-template`。
- smoke 能检查脚本和模板关键字段存在。

## Record
- 结果：pass / fail
- 证据：待填写
