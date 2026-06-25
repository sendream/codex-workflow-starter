# Task Plan

## Active Task Snapshot
- Active task id: `20260625-structural-index-audit-lens-refinement`
- Current task: refine Structural Index provider semantics and live project audit timeline fields after read-only multi-agent precheck.
- User request: implement the agreed workflow optimization using the established repair process.
- Current phase: closeout.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates canonical workflow references, templates, validators, eval fixtures, smoke checks, and root handoff state. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Structural Index docs must prefer CodeGraph for code-structure trial/query use while keeping Graphify as legacy/report/non-code-corpus support. | Canonical references, skills, README/bootstrap, tooling-map, templates, and eval docs no longer present Graphify and CodeGraph as equal default choices for code tasks. | diff + smoke/eval |
| R2 | Structural Index pilot evidence must capture ROI and freshness without becoming a gate or second state source. | Pilot Effect rows include ROI/freshness fields and validator/eval checks require non-placeholder values for CodeGraph trial metrics. | validator + behavior eval |
| R3 | Real project workflow audits must separate live active-task review from submitted/archive review and record project workflow sync timing. | Workflow docs/templates/validator/evals require `workflow_synced_at`; `unknown` samples cannot be recorded as feedback candidates. | validator + behavior eval |
| R4 | The fix must not introduce a runner, default watch/index/refresh, new `mechanism_epoch`, or business-project-specific rule. | No new runtime/state source; existing `task_epoch` / `mechanism_id` cohort model is reused. | diff + smoke |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | agent planning a code-structure query | project has no explicit provider | reads workflow guidance | defaults to `none`; if using code structure, treats CodeGraph as preferred trial/query provider and Graphify as legacy/report/non-code path | boundary | R1 | smoke/eval | text and fixture checks | pass |
| S2 | agent records CodeGraph trial value | CodeGraph was explicitly trial-indexed | fills Pilot Effect | records ROI, freshness, source confirmation, and disposition; missing fields fail validator/eval | boundary | R2 | validator/eval | behavior fixture | pass |
| S3 | agent audits a live business task | project is still executing or sync timing is unclear | prepares feedback candidate | uses active/submitted/archive lens; records `workflow_synced_at`; does not write `unknown` as a candidate row | boundary | R3 | validator/eval | behavior fixture | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | verification method | command / evidence | test_oracle | independence | status |
|---|---|---|---|---|---|---|---|
| R1 | S1 | boundary | smoke + workflow eval | `verify-workflow-smoke.sh`; `run-workflow-evals.sh` | docs and evals require CodeGraph-first / Graphify legacy wording and no auto refresh/index/watch | text assertions independent of implementation prose | pass |
| R2 | S2 | boundary | workflow trace validator + behavior eval | `validate-workflow-trace-consistency.py`; `run_behavior_evals.py` | CodeGraph trial metrics require ROI/freshness/source-confirmed fields | validator fixture independent of docs | pass |
| R3 | S3 | boundary | knowledge promotion validator + behavior eval | `validate-knowledge-promotion.py`; `run_behavior_evals.py` | feedback candidate rows require `workflow_synced_at`; invalid/unknown epoch is rejected | validator fixture independent of templates | pass |
| R4 | S1 | boundary | diff/smoke/self-check | `verify-workflow-smoke.sh`; `verify-workflow-self-check.sh`; `git diff --check` | no runner, second state, auto index/watch, or `mechanism_epoch` added | repo-wide search and smoke | pass |

## Scope
- In scope:
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/project-conventions.md`
  - `starter-pack/project/.agents/references/tooling-map.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
  - `starter-pack/project/.agents/skills/project-context/SKILL.md`
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/findings.md`
  - relevant appendix templates, eval docs, validators, behavior fixtures, smoke checks, README/bootstrap guidance
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - business project sync
  - default CodeGraph install, watch, index, or MCP runner
  - Graphify removal
  - new dynamic workflow runner
  - new memory/runtime state source
  - new `mechanism_epoch` field

## Negative Constraints
- Do not make Structural Index a default workflow step.
- Do not remove Graphify compatibility or its explicit controlled refresh scripts.
- Do not let CodeGraph / Graphify output become PASS evidence, release evidence, or reviewer final fact without source/test confirmation.
- Do not use legacy/migration/unknown real-project samples as direct current-mechanism defect proof.
- Do not write project-specific business facts into starter templates.

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E0 | precheck | subagents | read-only structural-index and audit-lens checks | R1-R4 | subagent summaries | done |
| E1 | root state | root three files | switch active task and record plan | handoff | diff | done |
| E2 | structural-index semantics | references/skills/templates/docs | CodeGraph-first, Graphify legacy/report/non-code semantics and ROI/freshness fields; appendix drift fixed | R1,R2 | smoke/eval | done |
| E3 | audit timeline | references/templates/validator/evals | add `workflow_synced_at`, require `audit_lens`, reject unknown sync timing | R3 | validator/eval | done |
| E4 | verification | scripts/evals | run syntax, smoke, evals, self-check, diff check | R1-R4 | command output | done |
| E5 | post-review | subagents | read-only review after implementation and follow-up recheck | R1-R4 | reviewer summaries | done |

## Risks
- Adding fields too aggressively could break legacy archives; keep strictness focused on active feedback candidates, not old archive scanning.
- CodeGraph-first wording must not imply default install or automatic indexing.
- Graphify downgrade must not remove its value for existing auditable reports or non-code corpus use.
