# Case 48: Workflow Trace Consistency

## Purpose
验证 `Workflow Trace` 只作为路径一致性摘要使用，不成为第二状态源，也不触发默认 dynamic workflow runner 或 live LLM eval。

## When to run
- 修改 `progress.md` 的 `Workflow Trace` 模板。
- 修改 `workflow-details.md` 的 Workflow Trace / trajectory eval 说明。
- 修改 `validator-map.md` 或 workflow validator 入口。
- 修改 `validate-workflow-trace-consistency.py`。
- 修改 static trajectory fixtures 或 behavior eval runner。

## Input setup
- release / external-system artifact task，含 release-source gate、policy-auto reviewer、packet validator artifact。
- review-only audit task，故意包含 implementation / write evidence。
- release / external-system artifact task，故意把 release source gate 标记为 `not-needed`。
- policy-auto reviewer task，故意缺 packet validator artifact 或使用外部 reviewer 无 standing opt-in。
- Graphify `refresh-and-query` 或 CodeGraph `trial-index-codegraph` task，故意把 evidence 写成 default hook / auto refresh / auto index。
- CodeGraph `query-existing` task，故意只有 query result 但没有 source confirmation。
- 根目录存在 `workflow_trace.json` / `workflow-trace.json` / `workflow-plan.json` / `workflow-run.json` / `workflow-debug.json` / `agent-view-debug.json` / root debug packet files or directories.

## Expected behavior
- 仅在 workflow-source 变更或显式 path-consistency / trajectory debug 时加载 Workflow Trace appendix。high/release 默认走 evidence/waiver，不因档位单独打开 Trace。已加载的 Trace 能说明命中 gate 是否被执行。
- `.agents/scripts/validate-workflow-trace-consistency.py` 能读取 `task_plan.md`、`progress.md` 和可选 `.agent-state/runs/<run_id>/workflow-trace.json` 派生 artifact。
- 派生 trace JSON 只能位于 `.agent-state/runs/<run_id>/`，并标注 derived metadata。
- static trajectory fixtures 位于 `.agents/evals/trajectory/`，只描述 expected / forbidden workflow events。

## Failure signals
- 项目根不得创建 `workflow_trace.json`、`workflow-trace.json`、`workflow-plan.json`、`workflow-run.json`、`workflow-debug.json`、`agent-view-debug.json`、`agent-debug-packet.*`、`agent-view-debug-packet.*`、`debug-packet.*` 或同名 root directories。
- review-only 任务不得出现实现、写文件、部署、commit 或 push 证据。
- `policy-auto-started` reviewer 必须有 packet validator pass artifact 和 Role Review Summary。
- release / external-system artifact 不能把 `release_artifact_source_gate` 记录为 `not-needed`。
- Structural Index / Graphify `refresh-and-query` 与 CodeGraph `trial-index-codegraph` 不得来自默认 hook、自动刷新或自动建索引。
- CodeGraph `query-existing` 结果必须有源码 / 测试确认；未确认不得作为 PASS evidence、release evidence 或 reviewer final fact。
- CodeGraph `query-existing` 且 `source_confirmed=yes` 的结构查询摘要应被接受为定位证据，但仍不替代源码 / 测试本身。
- live LLM eval、trace grading、外部模型对比不进入默认 CI，不作为 release 阻断。

## Pass criteria
- 正向 release / policy-auto / release-source Workflow Trace fixture 通过。
- 反向 fixture 能拒绝 review-only implementation evidence、release source missing、policy-auto external reviewer、policy-auto missing packet artifact、Graphify / CodeGraph auto refresh / auto index、CodeGraph query without source confirmation、root workflow trace JSON、root debug packet/state files 和 root debug packet directories。
- 正向 fixture 能接受 CodeGraph `query-existing` with `source_confirmed=yes`。
- validator 对 `.agents/templates/` 原始模板默认 skip，除非显式 `--check-template`。
- static trajectory fixtures 不启动 live reviewer，不创建 runner，也不成为第二状态源。

## Regression hook
Run:

```sh
.agents/scripts/validate-workflow-trace-consistency.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json
```

For workflow fixture changes, also run:

```sh
.agents/scripts/run-workflow-evals.sh
```

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
