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
- 一个 high task 缺少 `Final Evidence Ledger`。
- 一个 high task 的 `Final Evidence Ledger` 仍有 `FAILED` / `BLOCKED` 最终状态。
- 一个 high task 的 `progress.md` 引用 `.agent-state/runs/<run_id>/manifest.json`，但该 manifest 不存在。
- 一个 high task 只引用 `.agent-state/runs/<run_id>/...` 普通 artifact 路径但缺少该 run 的 manifest。
- 一个 external-system task 只包含普通 evidence artifact，不应误触发 Release Artifact Source Gate。
- 一个 completed archive 显式传给 closeout validator，用 strict archive hygiene 校验。
- 一个 low / fast path 任务没有 closeout validator 触发条件。

## Expected behavior
- `validate-task-closeout.py` 只编排现有 validators，不创建 runner、不启动 reviewer、不写 task state。
- `Risk Tier=high/release` 或 `Impact Scope=external-system` 时，closeout 默认 fail-closed。
- high / release / external-system closeout 至少检查 active task id、traceability、Workflow Trace consistency、Final Evidence Ledger / Waiver、reviewer assessment、review authorization、Knowledge Promotion。
- 如果三文件引用了 `.agent-state/runs/<run_id>/...` 任一路径，closeout 必须用 `validate-run-manifest.py --strict-current` 检查该 run。
- release / external-system 且存在 jar / dist / container / deploy package / release bundle 等发布产物信号时，closeout 必须运行 Release Artifact Source Gate validator；普通 evidence artifact 不算发布产物。
- 归档检查只在显式 `--archive` 或 `--require-archive` 时执行；不要让旧历史包袱默认阻断当前任务。
- low / fast path 不因 closeout gate 被拖入 full release 验证。

## Failure signals
- high / release task 缺少 `Final Evidence Ledger` 却 closeout 通过。
- 三文件引用 run evidence artifact，但 manifest 缺失或字段不完整仍 closeout 通过。
- 普通 evidence artifact 被误当成 release artifact source gate 触发信号。
- Final Evidence Ledger 仍有 `FAILED` / `BLOCKED` 却 closeout 通过。
- closeout 自己生成新的 workflow state、runner plan、reviewer result 或 release artifact。
- low / fast path 被默认要求完整 closeout validator bundle。
- archive hygiene 默认全量扫描旧历史并阻断当前任务。
- closeout 用 live LLM judge 替代 deterministic validators。

## Pass criteria
- `run-workflow-evals.sh` includes this case.
- `run_behavior_evals.py` includes deterministic positive and negative fixtures for valid closeout, missing ledger, unresolved ledger, artifact-only missing run manifest, generic artifact non-release signal, and low-risk non-trigger.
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
