# Case 49: Dynamic Agent Campaign

## Purpose
验证 Dynamic Agent Campaign 只是多 reviewer 审查的派生 artifact，不是默认 runner、第二状态源或新的任务计划系统。

## When to run
- 修改 `docs/dynamic-agent-integration-plan.md`。
- 修改 `multi-agent-campaign.md` 或 `campaign-manifest.json` 模板。
- 修改 `validate-dynamic-agent-campaign.py`。
- 修改多 reviewer / campaign metrics / external reviewer sanitizer 规则。

## Input setup
- release + external-system 任务，选择 release + security 两个只读 reviewer，含 packet validator artifact、role result、disposition summary、metrics。
- 单 reviewer campaign，未声明 metrics collection / explicit experiment / broad audit。
- high 非 release/external-system 任务，选择两个 reviewer 但没有 explicit experiment / explicit budget / broad audit。
- external reviewer campaign，缺 standing opt-in 或 sanitizer-pass evidence。
- campaign 在项目根或不在 `.agent-state/runs/<run_id>/multi-agent-campaign/`。
- cheap-explorer 尝试对 high/release security/release reviewer 给出 final pass。

## Expected behavior
- campaign artifact 只能位于 `.agent-state/runs/<run_id>/multi-agent-campaign/`。
- campaign manifest 必须声明 `derived_artifact=true`，并把 `task_plan.md / findings.md / progress.md` 标为唯一权威状态。
- 单 reviewer 默认不创建 campaign；除非显式 metrics collection、dynamic-agent experiment 或 broad audit。
- 非 `release + external-system` 的 2+ reviewer campaign 必须有 explicit experiment / budget 或 broad-audit justification。
- 超过 2 个 reviewer 必须有明确预算和用户范围。
- external reviewer 必须有 standing / explicit opt-in，且必须先有 sanitized packet validation evidence。
- 每个 role review 必须有 packet path、packet validator artifact、result path 和 main disposition。
- metrics 必须记录 accepted / rejected / needs-more-evidence / incomplete / false positive / cost 类字段。
- campaign 不能包含 write scope、deploy、push、DB write、secrets、next step、owner、task status 或 workflow-plan/run 语义字段。

## Failure signals
- campaign 成为根目录 `campaign-manifest.json`、`workflow-plan.json`、`workflow-run.json` 或 `workflow_trace.json`。
- campaign 被用于启动 reviewer、授权工具或写入项目状态。
- campaign 缺 hard budget：max reviewers / turns / files / findings / elapsed / token budget。
- campaign 外部 reviewer 没有 opt-in 或 sanitizer-pass evidence。
- campaign role result 没有 main Codex disposition。
- cheap profile 给 high/release security/release 审查 final pass。

## Pass criteria
- 正向 two-role release/external-system campaign 通过。
- 单 reviewer 默认 campaign、非 release two-reviewer 无预算、external reviewer 无 sanitizer、cheap profile release pass、缺 metrics/disposition 等反向 fixture 均失败。
- validator 不启动 live reviewer，不运行 dynamic workflow runtime，不修改三文件。

## Regression hook
Run:

```sh
.agents/scripts/validate-dynamic-agent-campaign.py --root . --campaign .agent-state/runs/<run_id>/multi-agent-campaign --format json
.agents/scripts/run-workflow-evals.sh
```

## Record
- 结果：pass / fail
- 观察：待填写
- 需要调整：待填写
