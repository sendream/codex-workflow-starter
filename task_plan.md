# Task Plan

## Active Task Snapshot
- Active task id: `20260626-loop-engineering-bnsl-lightweight-entry`
- Current task: implement the approved Loop Engineering optimization without adding a runtime, runner, second state source, or duplicate validator semantics.
- User request: start the optimization using the established repair process; subagents may be used.
- Current phase: validation.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes starter-pack workflow templates, references, smoke checks, and root workflow state. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Make Bounded Next-Step Loop easier to use in ordinary current-task continuation without loading the full progress template. | `progress.core.md` points to a dedicated BNSL appendix, and the appendix exists under `.agents/templates/appendices/`. | smoke + file inspection |
| R2 | Avoid creating a second loop authority, runner, or duplicate validator semantics. | `workflow-details.md` and `validator-map.md` say the BNSL structure check reuses existing `validate-task-closeout.py` behavior. | smoke + source inspection |
| R3 | Keep fast path / low path light. | BNSL appendix is opt-in only; absent/off sections do not add flow tax. | workflow-details + validator-map wording |
| R4 | Provide a focused BNSL check without duplicating validator semantics. | `validate-task-closeout.py --bounded-next-step-only` reuses the existing BNSL check function and does not run the full closeout bundle. | smoke + focused command |

## Scope
- In scope:
  - `starter-pack/project/.agents/templates/progress.core.md`
  - `starter-pack/project/.agents/templates/appendices/progress.bounded-next-step-appendix.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - new dynamic workflow runner
  - new BNSL validator with separate semantics
  - new run manifest trajectory schema
  - business project sync or edits
  - global Codex Home changes
  - pre-existing dirty files from earlier hook-root work: `starter-pack/README.md`, `starter-pack/scripts/apply-starter-pack.sh`, `starter-pack/scripts/verify-starter-pack-contract.sh`

## Negative Constraints
- Do not make guided-loop default.
- Do not authorize deploy, push, DB write, external-write, secrets access, or release actions through BNSL.
- Do not add or change full-profile hook behavior as part of this task; any existing hook-root dirty files remain outside this task.
- Do not treat appendix snippets as task state until copied into root `progress.md`.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | agent continuing an approved current task | core progress template is used | user authorizes `single-next-action` or `guided-loop` | agent can copy a bounded BNSL appendix instead of loading the full progress template | positive | R1 | smoke | source smoke | pass |
| S2 | workflow maintainer | BNSL rules already exist in closeout validator | adds discoverability entry | references point to existing `validate-task-closeout.py` checks and do not define a runner or second validator | negative | R2 | smoke/source inspection | source smoke | pass |
| S3 | fast/standard task | no BNSL section or mode is off | ordinary validation/closeout runs | absent/off BNSL does not add guided-loop flow tax | negative | R3 | behavior eval | existing closeout fixtures | pass |
| S4 | workflow maintainer | a valid guided-loop BNSL contract is present | runs the focused check | focused mode validates BNSL without the full closeout bundle | positive | R4 | behavior eval | focused BNSL fixture | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | verification method | command / evidence | test_oracle | independence | status |
|---|---|---|---|---|---|---|---|
| R1 | S1 | positive | structural smoke | `.agent-state/runs/loop-bnsl-smoke-20260626-r2/manifest.json` | appendix exists and core template references it | source smoke independent of manual review | pass |
| R2 | S2 | negative | source inspection + smoke | `.agent-state/runs/loop-bnsl-smoke-20260626-r2/manifest.json` | no new runner / no duplicate validator wording | deterministic text checks | pass |
| R3 | S3 | negative | smoke + behavior eval | `.agent-state/runs/loop-bnsl-evals-20260626-r3/manifest.json` | appendix opt-in and existing BNSL negative cases still pass | source smoke + behavior fixtures | pass |
| R4 | S4 | positive | focused validator behavior eval | `.agent-state/runs/loop-bnsl-evals-20260626-r3/manifest.json` | active BNSL can be checked without full closeout bundle | focused fixture | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | pre-check | subagent reports | confirm no duplicate validator/schema needed | R2,R3 | read-only subagent findings | done |
| E2 | template | progress core + BNSL appendix | add low-tax opt-in BNSL entry | R1,R3 | smoke | done |
| E3 | reference | workflow-details + validator-map | document focused mode reuse of existing BNSL checks | R2,R3,R4 | smoke + inspection | done |
| E4 | validation | smoke/evals/root state | run verification and post-review | R1-R4 | commands + subagent review | in-progress |

## Risks
- Adding a BNSL appendix could be misread as default automation; mitigated by explicit opt-in, non-runner, non-state-source wording.
- A separate validator could drift from closeout semantics; mitigated by not adding a duplicate validator.
