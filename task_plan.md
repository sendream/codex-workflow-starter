# Task Plan

## Active Task Snapshot
- Active task id: `20260607-dynamic-agent-campaign-p1`
- Current task: `20260607-dynamic-agent-campaign-p1`
- User request: 继续优化 dynamic agent integration，将 campaign artifact / validator / eval 从方案落到 starter pack。
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 新增 dynamic-agent campaign 模板、validator 和 eval，会影响 future multi-reviewer campaign 的结构边界、外部 reviewer 安全前置和工作流回归入口。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| DACP1-A1 | 增加 dynamic agent campaign 派生 artifact 模板。 | 模板明确只位于 `.agent-state/runs/<run_id>/multi-agent-campaign/`，不是 runner、不是状态源、不是授权模型。 | smoke / file review |
| DACP1-A2 | 增加 campaign manifest 模板。 | manifest 包含 hard budgets、selected roles、external sanitizer、metrics path、disposition summary、role packet validator artifact。 | smoke / file review |
| DACP1-A3 | 增加 campaign 结构 validator。 | validator 能接受 release+external 双 reviewer 正例，拒绝单 reviewer 默认 campaign、非 release 双 reviewer 无预算、external reviewer 无 sanitizer、cheap release pass、缺 metrics、禁止字段。 | behavior eval |
| DACP1-A4 | 把 campaign validator 纳入 validator-map、smoke 和 workflow eval。 | `validator-map.md` 有入口，`verify-workflow-smoke.sh` 和 `run-workflow-evals.sh` 覆盖 case-49 / 新脚本 / 新 fixture。 | smoke / workflow eval |
| DACP1-A5 | 保持非目标边界。 | 不引入 default runner、不创建根 workflow state、不启动 live reviewer、不修改业务项目。 | diff review |

## Scope
- In scope:
  - `starter-pack/project/.agents/templates/multi-agent-campaign.md`
  - `starter-pack/project/.agents/templates/campaign-manifest.json`
  - `starter-pack/project/.agents/scripts/validate-dynamic-agent-campaign.py`
  - `starter-pack/project/.agents/evals/case-49-dynamic-agent-campaign.md`
  - `starter-pack/project/.agents/evals/trajectory/case-dynamic-agent-campaign.json`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - root `task_plan.md` / `progress.md` / `findings.md`
- Out of scope:
  - Default dynamic workflow runner.
  - Live LLM eval.
  - Business repos / Codex Home sync.
  - Real reviewer spawning.
  - Role model profile implementation.

## Negative Constraints
- Do not create root `workflow-plan.json`, `workflow-run.json`, `workflow_trace.json`, or root `campaign-manifest.json`.
- Do not make campaign artifacts authoritative task state.
- Do not let campaign artifacts grant write, deploy, push, DB write, external-write, or secrets access.
- Do not require campaign for a single reviewer unless metrics / experiment / broad audit explicitly applies.
- Do not weaken external reviewer opt-in or sanitizer-pass requirements.
- Do not change fast path / low behavior.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| DACP1-S1 | main Codex | one policy-auto reviewer selected | records reviewer output | existing `role-review/<role>/` packet is used; no campaign is required | single reviewer campaign flow tax | DACP1-A1, DACP1-A3 | behavior eval | command | pass |
| DACP1-S2 | release owner | release + external-system has release/security risk faces | creates campaign artifact | two-role campaign passes with hard budgets, role packet validation, metrics, and disposition | >2 reviewers without budget | DACP1-A2, DACP1-A3 | behavior eval | command | pass |
| DACP1-S3 | high task owner | non-release task wants two reviewers | validates campaign | validator requires explicit experiment / budget or broad audit | silent reviewer broadening | DACP1-A3 | behavior eval | command | pass |
| DACP1-S4 | external reviewer path | Gemini / Claude / third-party reviewer is selected | validates campaign | standing/explicit opt-in and sanitizer-pass evidence are required | standing opt-in alone | DACP1-A3 | behavior eval | command | pass |
| DACP1-S5 | future maintainer | campaign machinery is present | runs smoke/eval | campaign files are required by smoke and deterministic eval, not by a runtime | hidden runner introduction | DACP1-A4, DACP1-A5 | smoke / workflow eval | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| DACP1-A1 campaign template boundary | DACP1-S1 | smoke / review | template exists and states not runner / not state source | block | PASS |
| DACP1-A2 manifest template completeness | DACP1-S2 | smoke / review | template exists with hard budget / sanitizer / metrics / disposition fields | block | PASS |
| DACP1-A3 structural validator behavior | DACP1-S1, DACP1-S2, DACP1-S3, DACP1-S4 | command | py_compile + behavior eval positive/negative fixtures | block | PASS |
| DACP1-A4 starter-pack integration | DACP1-S5 | command | smoke + run-workflow-evals | block | PASS |
| DACP1-A5 non-goals preserved | DACP1-S5 | diff review | no runner, no business repo, no live eval | block | PASS |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message "继续优化" after prior dynamic-agent campaign plan approval |
| Allowed write scope | `/home/lsy/code/codex-workflow` starter-pack campaign templates/scripts/evals/docs and root three files |
| Prohibited actions | business-code-write / deploy / external-write / live-reviewer / default-runner |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: this is implementation of the immediately preceding multi-agent review consensus; deterministic behavior eval and smoke provide stronger regression coverage than another duplicate reviewer.
- Fallback: behavior eval positive/negative fixtures, base smoke, workflow eval, strict root validators.
