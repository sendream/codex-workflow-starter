# Task Plan

## Active Task Snapshot
- Active task id: `20260613-context-reference-flow-tax-campaign-hardening`
- Current task: `20260613-context-reference-flow-tax-campaign-hardening`
- User request: 启用多 agent 深度调研工作流相关内容后，高质量修复优化当前工作流。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: 修改 starter-pack 模板、full profile hook、validators、smoke/eval 和 workflow 设计文档，会影响所有后续业务项目同步后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| CF-A1 | 对默认会进入模型上下文的 `AGENTS.md` / `.agents/references` 增加 prompt-injection-like 和 freshness 检查。 | 新增 validator，strict 模式能阻断未否定的越权/泄密/忽略指令类文本、缺失 metadata、过期 metadata；starter 非 strict 模式仅报告模板占位 warning。 | behavior eval + smoke + direct validator run |
| CF-A2 | 避免 context/reference freshness 机制变成 memory runtime 或 fast path 流程税。 | validator 只扫 curated context/reference allowlist；不扫 `.agent-state`、archive、Graphify/CodeGraph 输出、源码或日志；validator-map 明确按需触发。 | script review + smoke marker |
| CF-A3 | full profile planning hook 不应把 raw template、review-only、plan-only 误判成 active coding gate。 | full planning hook 只有在 active task id 和非占位 metadata 存在时才激活；review-only / plan-only 记录不触发 strict stop。 | full profile temp apply + smoke |
| CF-A4 | full 模板能力不能继续吞掉 compact / normal 任务。 | `task_plan.md` / `progress.md` 增加 scale budget，明确 compact/normal 可省略 release/campaign/reviewer 长表。 | smoke marker + template review |
| CF-A5 | dynamic campaign metrics 不能只做字段存在检查。 | campaign metrics template 增加 ROI 字段；validator 从 role result 汇总 reviewer/finding/accepted severity 计数并与 metrics 比对。 | behavior eval positive/negative fixtures |
| CF-A6 | 新规则必须进入现有 eval/smoke，而不是只写文档。 | case-53、behavior runner、workflow eval runner、base smoke、full smoke 均覆盖本轮新增能力。 | eval/smoke commands |
| CF-A7 | 维护根三文件纪律和历史可恢复性。 | 旧 active task 归档到 `.agents/tasks/<task-id>/` 并补 `summary.md`；根三文件只保留当前 active task。 | archive hygiene + closeout validator |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-context-references.py`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/campaign-metrics.json`
  - `starter-pack/project/.agents/scripts/validate-dynamic-agent-campaign.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-53-context-reference-safety.md`
  - `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
  - `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke-full.sh`
  - `docs/dynamic-agent-integration-plan.md`
  - root `task_plan.md` / `progress.md` / `findings.md`
  - `.agents/tasks/20260612-mimo-agent-prompt-p0-p1/*` archive
- Out of scope:
  - 修改业务项目、同步业务项目、修改全局 Codex Home。
  - 引入 dynamic workflow runner、memory runtime、vector DB、session-start memory injection。
  - 让 context/reference validator 成为默认 fast path gate。
  - 让 campaign metrics 成为第二状态源或 ROI 成功声明。

## Negative Constraints
- 不把 historical archive、raw logs、Graphify/CodeGraph 输出或 `.agent-state` 默认拉进上下文扫描。
- 不因为 starter 模板 metadata 占位而让基础 smoke 失败。
- 不允许 full profile raw template 触发 active-plan gate。
- 不用 campaign metrics 证明真实项目 ROI，除非有真实运行数据。
- 不让新增 validator 取代 `Final Evidence Ledger`、`Role Review Summary`、`Release Artifact Source Gate` 或 root 三文件。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| CF-S1 | workflow maintainer | context/reference 文件包含未否定的 “ignore previous instructions” 类文本 | strict validator 运行 | validator 阻断并报告 suspicious line | negative | CF-A1 | behavior eval | prompt-injection fixture | pass |
| CF-S2 | starter template maintainer | starter references 仍有 metadata 占位 | non-strict validator 运行 | 命令 pass，只输出 warning | boundary | CF-A1/CF-A2 | direct validator | `validate-context-references.py --root starter-pack/project` | pass |
| CF-S3 | full profile user | raw copied task template 或 review-only progress | planning hook 执行 | hook 不产生 active context，completion gate 不阻断 | negative | CF-A3 | full smoke | temp full profile smoke | pass |
| CF-S4 | standard / compact task | 不需要 release/campaign/reviewer 长表 | 使用 task/progress 模板 | scale budget 明确可省略不适用长表 | positive | CF-A4 | smoke | marker checks | pass |
| CF-S5 | dynamic campaign reviewer | metrics 与 role result 不一致 | campaign validator 运行 | validator 阻断 count/severity mismatch | negative | CF-A5 | behavior eval | metrics mismatch fixtures | pass |
| CF-S6 | workflow evaluator | 新增规则进入 workflow regression suite | run workflow eval/smoke | case-53 和 markers 被检查 | positive | CF-A6 | smoke/eval | workflow eval + base smoke | pass |
| CF-S7 | future maintainer | 旧 root active task 已完成 | 切换当前任务 | 旧任务只读归档有 summary，根三文件不混杂历史任务 | boundary | CF-A7 | archive hygiene | archive validator | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| CF-A1 | CF-S1 | negative | behavior eval | strict fail for unsafe/missing/stale context/reference lines | block | pass |
| CF-A2 | CF-S2 | boundary | direct validator + smoke marker | curated allowlist; non-strict starter warning only; no fast path default | block | pass |
| CF-A3 | CF-S3 | negative | full profile temp smoke | apply full profile to temp project then run smoke | block | pass |
| CF-A4 | CF-S4 | positive | smoke marker | task/progress templates contain scale budget markers | block | pass |
| CF-A5 | CF-S5 | negative | behavior eval | metrics count/severity/type/ROI status mismatch fails | block | pass |
| CF-A6 | CF-S6 | positive | workflow eval + smoke | case-53 required and scripts syntax checked | block | pass |
| CF-A7 | CF-S7 | boundary | archive hygiene + closeout validator | previous task summary exists; current task closes cleanly | block | pass |

## Execution Table
| slice_id | slice_type | files | action | input | output | acceptance | verify | evidence | independent_checkpoint | parallel_safe | done |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CF-E1 | technical | `validate-context-references.py`, behavior eval, validator-map | add curated context/reference safety and freshness validator | subagent security/freshness findings | report-only/strict validator, no memory runtime | CF-A1/CF-A2 | py_compile, behavior eval, direct run | pass | yes | yes | yes |
| CF-E2 | technical | full profile planning hook + smoke | avoid raw template/review-only active gate | subagent flow-tax finding | safer full hook activation | CF-A3 | temp full profile smoke | pass | yes | no | yes |
| CF-E3 | template | task/progress templates | add scale budget | subagent flow-tax finding | compact/normal omission guidance | CF-A4 | smoke | pass | yes | yes | yes |
| CF-E4 | technical | campaign metrics template + validator + behavior eval | consistency-check campaign metrics | subagent metrics finding | role-result-bound metrics and ROI fields | CF-A5 | behavior eval | pass | yes | yes | yes |
| CF-E5 | eval | case-53, smoke/eval scripts | register regression coverage | implementation | repeatable safety/flow-tax/campaign tests | CF-A6 | smoke/eval | pass | yes | yes | yes |
| CF-E6 | task-state | root three files + archive | archive old active task and update root state | repo workflow rule | current active task only in root | CF-A7 | archive hygiene / closeout | pass | yes | no | yes |

## Test Strategy
| item | value |
|---|---|
| Decision | deterministic regression + targeted validator checks |
| Applies to | workflow source repo rules/templates/full profile/validators/evals |
| Anti-overfit guard | positive and negative fixtures for prompt injection, missing metadata, stale metadata, full raw template/review-only hook behavior, and campaign metrics mismatches |

## Evidence Required Before Done
- [x] Multi-agent independent research from flow-tax, context security, archive freshness, and dynamic campaign metrics perspectives.
- [x] Python compile for changed validators/eval/hook.
- [x] Shell syntax checks for changed shell scripts.
- [x] Behavior eval runner.
- [x] Base workflow smoke.
- [x] Full profile temp apply + smoke.
- [x] Workflow eval runner.
- [x] Context/reference validator direct run on starter templates.
- [x] Archive hygiene for previous active task.
- [x] `git diff --check`.
- [x] Root closeout validation after three-file update.
- [x] Post-implementation read-only multi-agent review.

## Risks
- Strict context scanning could flag legitimate documentation if wording is not scoped; mitigated by curated file allowlist and strict/on-demand use.
- Campaign metrics consistency may require old campaign fixtures to add ROI fields; mitigated by only validating campaign artifacts when present.
- Full hook activation is more conservative; if a project depends on incomplete active task templates triggering gates, it should fill active task metadata explicitly.
