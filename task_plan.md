# Task Plan

## Active Task Snapshot
- Active task id: `20260617-bounded-next-step-loop`
- Current task: add a lightweight Bounded Next-Step / guided-loop mechanism to reduce repeated manual "continue" prompts without creating a runner or second state source.
- User request: implement the agreed repair plan following the workflow optimization rules; multi-agent may be used.
- Current phase: validation / ready_to_submit.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes affect starter-pack workflow references, progress template, closeout validator, behavior evals, smoke checks, and root handoff files. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Define a lightweight loop contract for user-approved continuation. | `workflow-details.md` documents Bounded Next-Step Loop modes, authority, verification, stop conditions, and non-goals. | smoke / review |
| R2 | Make the loop visible in progress without turning it into default flow tax. | `progress.md` template has an optional Bounded Next-Step Loop section and scale budget says it is triggered only. | smoke |
| R3 | Add deterministic checks only when the loop is explicitly enabled. | `validate-task-closeout.py` checks active loop rows and ignores absent/off loop sections. | behavior eval |
| R4 | Prevent regressions with positive, negative, and boundary evals. | behavior eval covers valid guided-loop, missing stop condition, too many iterations, and self-authorization. | workflow eval |
| R5 | Keep thin-root and no-runner boundaries. | `AGENTS.md` and `validator-map.md` route guided-loop without creating runner, automation, root JSON, or second state source. | smoke |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - default workflow runner, automation, hook loop, or root workflow JSON
  - global Codex Home changes
  - business project sync or modification
  - release / deploy / DB / push / external-write authorization changes
  - reverting pre-existing uncommitted closeout/archive/manifest hardening work

## Negative Constraints
- Do not make fast path / low tasks fill guided-loop tables by default.
- Do not allow Codex to self-authorize a loop.
- Do not interpret "continue" as permission to expand scope, deploy, push, write DB, call external systems, or bypass review/audit boundaries.
- Do not create a new state source outside the existing three files and `.agent-state/runs/` derived artifacts.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | maintainer | user approves continuing current active task | guided-loop is enabled | Codex can execute bounded next actions with verification and stop conditions | positive | R1,R2 | docs/eval | smoke + behavior eval | pass |
| S2 | maintainer | guided-loop row is absent or off | strict closeout runs | validator does not add flow tax or fail ordinary tasks | boundary | R2,R3 | validator | behavior eval | pass |
| S3 | maintainer | guided-loop is missing stop conditions | strict closeout runs | validator fails with a clear stop-condition error | negative | R3,R4 | validator | behavior eval | pass |
| S4 | maintainer | guided-loop allows too many iterations | strict closeout runs | validator rejects iterations above the bounded limit | negative | R3,R4 | validator | behavior eval | pass |
| S5 | maintainer | Codex self-authorizes loop authority | strict closeout runs | validator rejects self-authorization | negative | R3,R4 | validator | behavior eval | pass |
| S6 | maintainer | someone weakens no-runner boundary | smoke runs | smoke catches missing Bounded Next-Step Loop boundary terms | boundary | R5 | smoke | smoke | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | positive | smoke | workflow details contains Bounded Next-Step Loop and authority/stop-condition language | block | `verify-workflow-smoke.sh` exit 0 |
| R2 | S1 | positive | smoke | progress template includes optional triggered loop section and scale budget | block | `verify-workflow-smoke.sh` exit 0 |
| R2 | S2 | boundary | behavior eval | absent/off loop sections do not add closeout flow tax | block | `run-workflow-evals.sh` exit 0 |
| R3 | S2 | boundary | behavior eval | closeout validator accepts off/valid loop contracts | block | `run-workflow-evals.sh` exit 0 |
| R3 | S3 | negative | behavior eval | closeout validator rejects missing stop conditions | block | `run-workflow-evals.sh` exit 0 |
| R3 | S4 | negative | behavior eval | closeout validator rejects unbounded iteration counts | block | `run-workflow-evals.sh` exit 0 |
| R3 | S5 | negative | behavior eval | closeout validator rejects self-authorization | block | `run-workflow-evals.sh` exit 0 |
| R4 | S3 | negative | behavior eval | behavior runner covers missing stop condition | block | `run-workflow-evals.sh` exit 0 |
| R4 | S4 | negative | behavior eval | behavior runner covers too many iterations | block | `run-workflow-evals.sh` exit 0 |
| R4 | S5 | negative | behavior eval | behavior runner covers self-authorization | block | `run-workflow-evals.sh` exit 0 |
| R5 | S6 | boundary | smoke | AGENTS / validator-map / smoke preserve no-runner and no-second-state boundaries | block | `verify-workflow-smoke.sh` exit 0 |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | reference | `workflow-details.md`, `AGENTS.md`, `validator-map.md` | add bounded loop rules and no-runner routing | R1,R5 | smoke | `verify-workflow-smoke.sh` exit 0 | done |
| E2 | template | `.agents/templates/progress.md` | add optional Bounded Next-Step Loop section and scale budget note | R2 | smoke | `verify-workflow-smoke.sh` exit 0 | done |
| E3 | validator | `validate-task-closeout.py` | validate active loop contract only when present/enabled | R3 | py_compile + behavior eval | `py_compile` + `run-workflow-evals.sh` exit 0 | done |
| E4 | eval/smoke | `run_behavior_evals.py`, `verify-workflow-smoke.sh` | add positive/negative/boundary checks | R4,R5 | workflow eval + smoke | `run-workflow-evals.sh` + `verify-workflow-smoke.sh` exit 0 | done |
| E5 | root state | root three files | align active task handoff | R1-R5 | active migration / closeout | active migration pass; closeout pass | done |

## Risks
- A structured loop section could become flow tax if copied into compact tasks unnecessarily.
- A loose continuation rule could be misread as deploy / push / external-write authorization.
- Existing uncommitted closeout/archive/manifest hardening changes remain in the worktree and must not be reverted.
