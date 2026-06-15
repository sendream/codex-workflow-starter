# Task Plan

## Active Task Snapshot
- Active task id: `20260615-quant-feedback-closeout-hardening`
- Current task: harden workflow gaps found from recent quant project practice and multi-agent review.
- User request: verify which quant-exposed gaps still exist, implement generic workflow fixes, and re-check with subagents before final delivery.
- Current phase: validation complete.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes affect starter-pack validators, templates, behavior evals, and full profile hooks. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | A started role reviewer must leave a durable result artifact before strict closeout can pass. | `validate-task-closeout.py` requires `role-review-result.json` when reviewer start result is typed as started, including campaign packet paths. | behavior eval |
| R2 | Repeated waivers must stop being silent risk acceptance. | strict evidence validation requires same-class Tooling Gap Debt with repeat count >= 2 for repeated waiver signals. | behavior eval |
| R3 | External-content-derived commands must prove the external content boundary was applied. | strict closeout requires `external-content-boundary.json` for used `external-content-derived-command` rows in progress evidence or task plan contracts. | behavior eval |
| R4 | release UI/browser work must not ship with only non-UI evidence unless waived. | strict closeout requires passing durable Browser / UI Evidence or a ship-accepted matching waiver when release task has UI/browser signal. | behavior eval |
| R5 | CodeGraph trial indexing must prove source confirmation and pilot value/cost metrics before its output is used as workflow evidence. | Workflow Trace validator requires Structural Index Pilot Effect for `trial-index-codegraph`. | behavior eval |
| R6 | low-tax run manifest observability remains warning-only, not fast-path blocking. | run manifest eval confirms missing observability fields warn but do not fail otherwise-valid manifests. | behavior eval |
| R7 | full profile active task detection should handle current template heading style. | planning hook recognizes `# Active Task:` in addition to older key-value lines. | full profile apply smoke |
| R8 | Dynamic-agent campaign references must not bypass started reviewer result validation. | strict closeout validates referenced `multi-agent-campaign/campaign-manifest.json` with campaign validator. | behavior eval |
| R9 | Evidence artifacts for UI/browser and external-content boundaries must stay inside the project evidence boundary. | closeout rejects root-escaping UI/browser artifact paths and escaped external-content boundary paths. | behavior eval |
| R10 | CodeGraph query-only trial evidence must include explicit authorization, not only source confirmation and metrics. | Workflow Trace validator rejects query-only trial rows without explicit user authorization. | behavior eval |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/validate-role-review-packet.py`
  - `starter-pack/project/.agents/scripts/validate-evidence-waivers.py`
  - `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/role-review-packet.md`
  - `starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - business-project-specific fixes
  - broad all-validator parser migration
  - default dynamic runner or new runtime state source
  - changing CodeGraph from pilot to default core gate

## Negative Constraints
- Do not convert optional observability into a hard fast-path blocker.
- Do not make CodeGraph pilot metrics a standard task tax.
- Do not create a second state source.
- Do not modify business projects or global Codex Home in this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | release/high task with started reviewer | progress records `policy-auto-started` and packet exists under normal or campaign role-review path | strict closeout runs | closeout fails if `role-review-result.json` is missing | failure-path | R1 | validator | behavior eval | pass |
| S2 | release task with repeated browser waivers | two WAIVED ledger rows use repeated waiver language | evidence waiver validator runs strict | missing or unrelated Tooling Gap Debt fails; same-class Tooling Gap Debt with repeat count passes | boundary | R2 | validator | behavior eval | pass |
| S3 | task uses external content to derive a command | progress evidence or task_plan contracts record `external-content-derived-command` | strict closeout runs | missing or invalid boundary artifact fails | boundary | R3 | validator | behavior eval | pass |
| S4 | release task touches UI/browser behavior | Browser / UI Evidence is absent, failing, or lacks durable artifact | strict closeout runs | closeout fails unless passing evidence artifact or ship-accepted waiver is present | failure-path | R4 | validator | behavior eval | pass |
| S5 | CodeGraph trial indexing is used | Workflow Trace records `trial-index-codegraph` | trace consistency validator runs | missing Pilot Effect metrics fails; metrics with `source_confirmed=yes` pass | boundary | R5 | validator | behavior eval | pass |
| S6 | run manifest lacks optional observability fields | otherwise-valid manifest is strict current | run manifest validator runs | validator passes with warnings only | boundary | R6 | validator | behavior eval | pass |
| S7 | full profile task plan starts with `# Active Task:` | planning hook checks current task id | hook runs | active task id is detected, avoiding false missing-state warnings | positive | R7 | full profile | temp apply smoke | pass |
| S8 | started dynamic-agent campaign is cited by manifest only | progress references `multi-agent-campaign/campaign-manifest.json` | strict closeout runs | campaign validator runs and missing role result fails | failure-path | R8 | validator | behavior eval | pass |
| S9 | release UI/browser or external-content evidence uses escaped/outside path | evidence path leaves the project root or run boundary | strict closeout runs | closeout rejects the path as invalid evidence | failure-path | R9 | validator | behavior eval | pass |
| S10 | CodeGraph trial is declared only in query evidence | pilot metrics exist but authorization is not explicit | trace consistency validator runs | validator rejects the query-only trial evidence | failure-path | R10 | validator | behavior eval | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | failure-path | behavior eval | missing reviewer result artifact fails | block | pass |
| R2 | S2 | boundary | behavior eval | repeated waiver threshold enforced | block | pass |
| R3 | S3 | boundary | behavior eval | external content boundary artifact enforced | block | pass |
| R4 | S4 | failure-path | behavior eval | release UI/browser evidence enforced | block | pass |
| R5 | S5 | boundary | behavior eval | CodeGraph trial metrics enforced | block | pass |
| R6 | S6 | boundary | behavior eval | observability warning-only behavior retained | block | pass |
| R7 | S7 | positive | full profile smoke | planning hook compatibility verified | block | pass |
| R8 | S8 | failure-path | behavior eval | campaign manifest closeout validation enforced | block | pass |
| R9 | S9 | failure-path | behavior eval | evidence path boundary enforced | block | pass |
| R10 | S10 | failure-path | behavior eval | query-only CodeGraph trial authorization enforced | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | validator | role review packet / task closeout validators | added `--require-result` and strict closeout result artifact wiring | R1 | behavior eval | pass | yes |
| E2 | validator | evidence waiver validator | added repeated waiver signal detection and Tooling Gap Debt threshold | R2 | behavior eval | pass | yes |
| E3 | validator | task closeout validator | added external-content boundary and release UI/browser closeout checks | R3/R4 | behavior eval | pass | yes |
| E4 | validator | workflow trace consistency validator | added CodeGraph trial Pilot Effect metrics requirement and narrowed release artifact signal | R5 | behavior eval | pass | yes |
| E5 | compatibility | full profile planning hook | added Active Task heading fallback | R7 | full profile smoke | pass | yes |
| E6 | templates/evals | templates and behavior eval runner | documented new contracts and added positive/negative regression cases | R1-R10 | evals/smoke | pass | yes |

## Risks
- GitHub Actions cloud run was not checked in this task; validation is local source-repo smoke/eval/full-profile.
- CodeGraph remains trial-only; this change enforces evidence quality when trial output is used, not default daily indexing.
