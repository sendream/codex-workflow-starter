# Case 52: Task Closeout Gate

## Purpose
High / release / external-system tasks need one fail-closed closeout entry point so agents cannot selectively skip Workflow Trace, Evidence Ledger, reviewer assessment, run manifest, or archive hygiene checks while claiming the task is done.

## When to run
- 修改 `validate-task-closeout.py`。
- 修改 `validator-map.md`、`ship-check`、`progress.md` closeout / evidence / archive 相关规则。
- 修改 `validate-run-manifest.py`、`validate-task-archive-hygiene.py`、`validate-workflow-trace-consistency.py` 或 high / release 收口规则。
- 修改 behavior eval / workflow eval / smoke。

## Input setup
- 一个 high task，三文件 active task id 一致，Workflow Trace、Final Evidence Ledger、Isolated Reviewer assessment、Knowledge Promotion 和 run manifest 都完整。
- 一个 ordinary standard task，没有 high/release/external-system 触发条件，缺少 `task_closeout` 也不应进入 strict bundle。
- 一个 ordinary standard task 已经出现 `push_gate=done` / submitted / commit-push claim，即使不进入 full strict bundle，也必须运行 lightweight post-submit stale wording check。
- 一个 high task 缺少合法 `Lifecycle state` 或缺少 `Workflow Trace.task_closeout`。
- 一个 high task 缺少 `Final Evidence Ledger`。
- 一个 high task 的 `Final Evidence Ledger` 仍有 `FAILED` / `BLOCKED` 最终状态。
- 一个 high task 的命令型 PASS 证据只写 `manual note: run-workflow-evals.sh exit 0`，但没有 run manifest。
- 一个 high task 的 `progress.md` 引用 `.agent-state/runs/<run_id>/manifest.json`，但该 manifest 不存在。
- 一个 high task 只引用 `.agent-state/runs/<run_id>/...` 普通 artifact 路径但缺少该 run 的 manifest。
- 一个 high task 已进入 `Lifecycle state=submitted` 或 Workflow Trace 声称 push/commit done，但 `progress.md` 仍保留 “commit/push if user asks” 或下一步提交推送。
- 一个 external-system task 只包含普通 evidence artifact，不应误触发 Release Artifact Source Gate。
- 一个 completed archive 显式传给 closeout validator，用 strict archive hygiene 校验。
- 一个 low / fast path 任务没有 closeout validator 触发条件。
- 一个 low / standard task 显式引用 `.agent-state/runs/<run_id>/harness-evolution/workflow-value-report.json`，报告没有 `human_decision_required`。
- 一个显式引用的 workflow value report 含 `human_decision_required` / `surface-required`，但 `progress.md` 没有 `Human Decision Surface`。
- 一个显式引用的 workflow value report 含 `surface-required`，且 `Human Decision Surface` 主动列出 bounded options / disposition。
- 一个显式引用的 workflow value report 含畸形 `human_decisions`、truthy 边界字段、非空 `errors`，或 `Human Decision Surface` 行把 `source` / `level` / evidence 写错。

## Expected behavior
- `validate-task-closeout.py` 只编排现有 validators，不创建 runner、不启动 reviewer、不写 task state。
- `Risk Tier=high/release` 或 `Impact Scope=external-system` 时，closeout 默认 fail-closed。
- strict closeout 必须看到合法 `Lifecycle state` 和 `task_closeout` decision；ordinary standard / fast path 不强制。
- high / release / external-system closeout 至少检查 active task id、traceability、Workflow Trace consistency、Final Evidence Ledger / Waiver、reviewer assessment、review authorization、Knowledge Promotion。
- 命令型 PASS 证据必须引用 `.agent-state/runs/<run_id>/manifest.json` 或 durable run artifact，不能只靠 manual note。
- 如果三文件引用了 `.agent-state/runs/<run_id>/...` 任一路径，closeout 必须用 `validate-run-manifest.py --strict-current` 检查该 run。
- post-submit 信号存在时，closeout 必须纳入 `validate-post-commit-closeout.py`，拒绝陈旧 pre-commit wording。
- standard post-submit 信号存在时，只运行 post-submit wording check，不运行 full strict closeout bundle。
- release / external-system 且存在 jar / dist / container / deploy package / release bundle 等发布产物信号时，closeout 必须运行 Release Artifact Source Gate validator；普通 evidence artifact 不算发布产物。
- 归档检查只在显式 `--archive` 或 `--require-archive` 时执行；不要让旧历史包袱默认阻断当前任务。
- low / fast path 不因 closeout gate 被拖入 full release 验证。
- workflow value report 仍是 report-only；closeout 不运行该报告、不把它变成 gate，只在三文件显式引用时检查其边界和 `Human Decision Surface`。
- 显式引用的 workflow value report 如果要求人工裁决，`progress.md#Human Decision Surface` 必须主动列出 decision id、保守默认建议、bounded options、disposition、authorization scope 和 evidence。
- `Human Decision Surface` 行必须 row-level 引用对应 report，不能把 workflow value report 写成其它 source，不能把 `surface-required` 降级为 `record-only`，也不能用 `record-only` disposition 满足 surface-required decision。

## Failure signals
- high / release task 缺少 `Final Evidence Ledger` 却 closeout 通过。
- high / release task 缺少 closeout decision 或合法 lifecycle 却 closeout 通过。
- 命令型 PASS 被写成 `manual note` 且无 manifest，却 closeout 通过。
- 提交 / 推送后根三文件仍保留 commit/push next action，却 closeout 通过。
- 三文件引用 run evidence artifact，但 manifest 缺失或字段不完整仍 closeout 通过。
- 普通 evidence artifact 被误当成 release artifact source gate 触发信号。
- Final Evidence Ledger 仍有 `FAILED` / `BLOCKED` 却 closeout 通过。
- closeout 自己生成新的 workflow state、runner plan、reviewer result 或 release artifact。
- low / fast path 被默认要求完整 closeout validator bundle。
- archive hygiene 默认全量扫描旧历史并阻断当前任务。
- closeout 用 live LLM judge 替代 deterministic validators。
- 显式引用的 workflow value report 声称 `state_source=true`、`runner=true`、`writes_default=true`、扫描业务源码或 raw logs，却 closeout 通过。
- workflow value report 要求人工裁决，但没有 `Human Decision Surface` 仍 closeout 通过。
- workflow value report 的 `human_decisions` 畸形、`human_decision_required` 非布尔、`errors` 非空、或 boundary 字段为字符串 `"true"` 却 closeout 通过。
- `Human Decision Surface` 行 source 错误、level 降级、缺少 report evidence、或 `user-approved` 没有授权范围却 closeout 通过。

## Pass criteria
- `run-workflow-evals.sh` includes this case.
- `run_behavior_evals.py` includes deterministic positive and negative fixtures for valid closeout, missing closeout decision, missing ledger, unresolved ledger, command manual-note evidence, artifact-only missing run manifest, post-submit stale wording, standard post-submit lightweight check, generic artifact non-release signal, low/standard non-trigger, referenced workflow value report without human decision, referenced workflow value report missing `Human Decision Surface`, surfaced workflow value human decision, malformed report schema, weak surface rows, missing authorization scope, and unsafe workflow value report boundaries.
- `verify-workflow-smoke.sh` asserts `validate-task-closeout.py` exists, has syntax, is listed in `validator-map.md`, and is documented in `workflow-details.md`.
- `validate-task-closeout.py` returns nonzero on missing high-risk ledger, unresolved `FAILED` / `BLOCKED` ledger rows, and missing referenced run manifest.

## Regression hook
Run:

```sh
.agents/scripts/validate-task-closeout.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --require-existing-artifacts --format json
.agents/scripts/run-workflow-evals.sh
```

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
