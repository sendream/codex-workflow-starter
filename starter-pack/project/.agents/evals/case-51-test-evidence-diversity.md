# Case 51: Test Evidence Diversity

## Purpose
防止先写测试或 AI 生成测试只覆盖一组 happy path，从而让实现专门适配单个样例。该 case 要求测试设计仍然挂在现有 `Behavior Scenarios`、`Example Table`、`Verification Matrix` 和 evidence ledger 上，不新增第二套测试矩阵状态源。

## When to run
- 修改 `Behavior Scenarios`、`Example Table`、`Verification Matrix`、`Test Strategy` 或 `Test Evidence Gate`。
- 修改 `validate-traceability.py`。
- 修改 `requirements-to-plan`、`planning-with-files`、`ship-check`、`code_review.md` 的测试策略规则。
- 修改 behavior eval / workflow eval / smoke。

## Input setup
- 一个 high task 同时包含 positive 和 boundary / negative / permission-deny / failure-path / contract / property 场景。
- 一个 high task 只有 positive 场景，但 Final Evidence Ledger 写 PASS。
- 一个 `Example Table` 中 `must_verify=yes` 但缺少 oracle 或 `covered_by acceptance/risk id` 的例子。
- 一个 high/release 计划层存在风险场景，但 Final Evidence Ledger 只验证 positive path 的例子。
- 一个 high/release 有 progress.md 但缺少 `Final Evidence Ledger` 的例子。
- 一个 optional Example Table 风险例子试图绕过 happy-path-only 检查的例子。
- 一个 must-verify example 的 `linked scenario` 不存在的例子。
- 一个同一 scenario 在 Matrix / Ledger 中 `case_class` 漂移的例子。

## Expected behavior
- `Behavior Scenarios` 支持 `case_class`：`positive / negative / boundary / regression / compatibility / permission-deny / failure-path / property / contract`。
- `Example Table` 支持 `case_type`、`oracle / expected observable`、`covered_by acceptance/risk id` 和 `must_verify`。
- `Verification Matrix`、`Acceptance Evidence Map` 和 `Final Evidence Ledger` 能携带 `case_class`，并继续通过 `scenario_id` 串联行为场景。
- `Test Strategy` 记录 `Test-first decision`：`red-green / characterization-before-code / pre-fix-reproduction / post-change-only-with-waiver / not-testable / not-needed`。
- `validate-traceability.py --strict-trigger` 对 high/release 行为场景检查 `case_class`、must-verify 示例、scenario 反向覆盖、Final Evidence Ledger 风险覆盖和 WAIVED 链路。
- 核心行为、权限 / 认证、字段契约、数据迁移、release 或回归任务至少覆盖正常路径和一个主要风险类别，或写明 waiver / not-needed reason。
- `code_review.md` 检查测试过拟合：只测 happy path、默认值 / 巧合值、实现细节断言、同构期望、无断言或只为覆盖率补空测试。

## Failure signals
- 不默认强制所有任务 TDD。
- 不默认生成 Cucumber / Gherkin / `.feature` 文件。
- 不新增独立 `test_matrix.md`、第二套 evidence ledger 或第二套 progress。
- 不把 coverage / mutation score 写成测试充分性的唯一结论。
- 不把 property-based、mutation、contract 或 browser E2E 变成所有任务默认 gate。
- fast path / low 小型行为变化不因该 case 被拖入完整行为例子表。

## Pass criteria
- `run-workflow-evals.sh` must include this case.
- `run_behavior_evals.py` must include deterministic positive and negative traceability fixtures for `case_class` / must-verify examples.
- `verify-workflow-smoke.sh` must assert the presence of `case_class`, `Test-first decision`, and anti-overfit guard text.
- `validate-traceability.py --strict-trigger` accepts the positive fixture and rejects happy-path-only, planned-risk-without-ledger, optional-example-bypass, must-verify-without-oracle, undefined linked scenario, and case_class drift fixtures.
- See also `case-56-requirement-reconciliation.md` for the related semantic closeout guard: tests passing is not enough when `Requirement Reconciliation` records a requirement mismatch or unresolved human check.

## Regression hook
Run:

```sh
.agents/scripts/run-workflow-evals.sh
```

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
