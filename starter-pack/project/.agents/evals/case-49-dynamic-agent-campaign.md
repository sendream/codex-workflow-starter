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
- external reviewer campaign，缺 standing opt-in、sanitizer-pass artifact，或 sanitizer artifact 未报告 pass。
- campaign manifest 的 `selected_roles` 与 `role_reviews` 不一致。
- campaign role review 缺 `result_path`、结果文件、packet validator pass artifact 或 main disposition。
- campaign `disposition-summary.md` 含 next action / owner / task status 等 tracker 字段。
- campaign 在项目根或不在 `.agent-state/runs/<run_id>/multi-agent-campaign/`。
- cheap-explorer 尝试对 high/release security/release reviewer 给出 final pass。

## Expected behavior
- campaign artifact 只能位于 `.agent-state/runs/<run_id>/multi-agent-campaign/`。
- campaign manifest 必须声明 `derived_artifact=true`，并把 `task_plan.md / findings.md / progress.md` 标为唯一权威状态。
- 单 reviewer 默认不创建 campaign；除非显式 metrics collection、dynamic-agent experiment 或 broad audit。
- 非 `release + external-system` 的 2+ reviewer campaign 必须有 explicit experiment / budget 或 broad-audit justification。
- 超过 2 个 reviewer 必须有明确预算和用户范围。
- `token_budget_class` 必须是 `low / medium / high / exact` 或数字预算；`unavailable` 不是预算。
- external reviewer 必须有 standing / explicit opt-in，且必须先有 sanitized packet validation artifact，artifact 必须存在于 `.agent-state/runs/...` 并报告 pass。
- 每个 role review 必须有 packet path、packet validator artifact、result path 和 main disposition；packet validator artifact 必须存在并报告 pass。
- `selected_roles` 必须与 `role_reviews[].role` 对齐。
- campaign disposition summary 只能链接回主 `progress.md#Role Review Summary` 的裁决，不得变成后续任务 tracker。
- metrics 必须记录 accepted / rejected / needs-more-evidence / incomplete / false positive / cost 类字段。
- campaign 不能包含 write scope、deploy、push、DB write、secrets、next step、owner、task status 或 workflow-plan/run 语义字段。

## Failure signals
- campaign 成为根目录 `campaign-manifest.json`、`workflow-plan.json`、`workflow-run.json` 或 `workflow_trace.json`。
- campaign 被用于启动 reviewer、授权工具或写入项目状态。
- campaign 缺 hard budget：max reviewers / turns / files / findings / elapsed / token budget。
- campaign 外部 reviewer 没有 opt-in、sanitizer-pass artifact 或 sanitizer artifact 未报告 pass。
- campaign packet validator artifact 不存在或未报告 pass。
- campaign selected roles 与 role reviews 不一致。
- campaign role result 没有 main Codex disposition。
- campaign disposition summary 变成 owner / next action / task status tracker。
- campaign token budget 写成 unavailable。
- cheap profile 给 high/release security/release 审查 final pass。

## Pass criteria
- 正向 two-role release/external-system campaign 通过。
- 单 reviewer 默认 campaign、非 release two-reviewer 无预算、external reviewer 无 opt-in / sanitizer-pass、packet validator fail、missing result/disposition、selected role mismatch、three reviewers no budget、cheap profile release pass、缺 metrics、root state file、disposition tracker 等反向 fixture 均失败。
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
