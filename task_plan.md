# Task Plan

## Active Task Snapshot
- Active task id: `20260617-experience-harness-feedback-loop`
- Current task: integrate experience-to-harness feedback safeguards into the workflow starter.
- User request: use multi-agent review and external practice research, confirm which gaps still exist after recent fixes, then implement high-quality workflow fixes without duplicating existing mechanisms.
- Current phase: validation complete.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes affect starter-pack templates, validators, behavior evals, and workflow references. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Real task feedback candidates must classify the cause before suggesting harness changes. | Feedback rows require a valid attribution type for candidate decisions. | behavior eval |
| R2 | Execution lapses must not be routed into skill/reference/template rewrites. | Validator rejects `execution-lapse` rows targeting local skill, reference, template, or knowledge promotion. | behavior eval |
| R3 | Eval candidates must carry positive and negative guard evidence. | Validator rejects eval-candidate rows missing positive fixture, negative fixture, or failure oracle / already-covered evidence. | behavior eval |
| R4 | Progress Trace-to-Eval Intake must be structurally consistent, not just free text. | Validator parses `progress.md#Trace-to-Eval Intake` and applies the same source/cohort/attribution/eval guard rules. | behavior eval |
| R5 | Local skill candidates must include invocation/silent-bypass and overfit audit evidence before recommend-create/promote/update. | Validator rejects local skill rows with strong decisions and missing invocation evidence, silent-bypass check, overfit check, or trigger eval guard. | behavior eval |
| R6 | The new loop must remain candidate-only and not become a runner, tracker, auto-promoter, or second state source. | Templates and workflow-details keep no-auto-generation/no-tracker boundaries; smoke checks key text. | smoke/eval |

## Scope
- In scope:
  - `starter-pack/project/.agents/templates/findings.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-41-knowledge-promotion-validator.md`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - automatic skill self-editing
  - global Codex Home or global skills
  - business project changes
  - default live LLM eval or external memory/runtime integration
  - new workflow runner or second state source

## Negative Constraints
- Do not create root `workflow_trace.json`, `workflow-run.json`, `memory.md`, or a new task state file.
- Do not make skill invocation audit mandatory for fast path / low tasks.
- Do not convert ROI metrics into a delivery gate.
- Do not auto-create evals, skills, references, or promotions from feedback rows.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | workflow maintainer | findings feedback row is a candidate | validator runs | missing or invalid attribution fails | failure-path | R1 | validator | behavior eval | pass |
| S2 | agent made an execution lapse | feedback row targets local skill/rewrite | validator runs | execution-lapse to rewrite target fails | failure-path | R2 | validator | behavior eval | pass |
| S3 | workflow miss becomes eval candidate | row lacks positive/negative guard | validator runs | eval-candidate without guards fails | boundary | R3 | validator | behavior eval | pass |
| S4 | progress trace claims candidate intake | progress row lacks source/cohort/attribution | validator runs with progress | missing structured intake fails | boundary | R4 | validator | behavior eval | pass |
| S5 | skill promotion is recommended | local skill row lacks invocation or silent-bypass audit | validator runs | strong skill recommendation fails | failure-path | R5 | validator | behavior eval | pass |
| S6 | normal candidate-only feedback | rows contain no tracker or auto-generation semantics | validator runs | valid feedback and local skill audit pass | positive | R1-R6 | validator | behavior eval | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | failure-path | behavior eval | attribution enum enforced | block | pass |
| R2 | S2 | failure-path | behavior eval | execution-lapse target restriction enforced | block | pass |
| R3 | S3 | boundary | behavior eval | positive/negative/failure oracle required for eval-candidate | block | pass |
| R4 | S4 | boundary | behavior eval | progress Trace-to-Eval Intake rows parsed | block | pass |
| R5 | S5 | failure-path | behavior eval | local skill audit fields enforced for strong decisions | block | pass |
| R6 | S6 | positive | smoke/eval | candidate-only/no tracker/no auto-generation retained | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | research/review | subagents + web | confirm current practice and repo gaps | R1-R6 | subagent summaries | complete | yes |
| E2 | templates/docs | findings/progress/workflow-details/validator-map | add attribution, eval guard, skill audit boundaries | R1-R6 | smoke | pass | yes |
| E3 | validator | validate-knowledge-promotion.py | enforce candidate attribution, progress intake, eval guards, skill audit | R1-R5 | behavior eval | pass | yes |
| E4 | eval/smoke | run_behavior_evals.py, case docs, smoke | add positive/negative regression coverage | R1-R6 | eval/smoke | pass | yes |

## Risks
- The validator must not overreach into semantic judgment; it should only validate structure, boundaries, and obvious invalid routing.
- Local skill audit fields could add flow tax if applied to every task; enforcement must only trigger for strong skill recommendations.
