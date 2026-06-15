# Task Plan

## Active Task Snapshot
- Active task id: `20260615-parser-inline-hardening`
- Current task: finish the agreed follow-up hardening for shared Markdown parser adoption and tooling-router inline-eval / approval bypass regressions.
- User request: apply the accepted optimization criteria, use multi-agent precheck/review, fix the confirmed gaps, and keep the workflow source repo boundaries intact.
- Current phase: completed.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes affect starter-pack validators, tooling execution policy, smoke/eval fixtures, and root handoff files. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Broaden first-phase shared Markdown table parser use to high-value validators without a broad parser refactor. | `validate-evidence-waivers.py` and `validate-traceability.py` correctly handle escaped pipes / inline-code pipes while preserving existing key normalization and non-strict task-file behavior. | behavior eval fixtures and py_compile |
| R2 | Make inline-eval command blocking explicit for Node as well as Python. | `node -e ...` is rejected before execution in smoke/eval, including when `--approved` is passed, and the sentinel file is not created. | smoke/eval JSON assertions |
| R3 | Ensure `--approved` cannot bypass high-permission tooling-map misconfiguration. | A `repo-write` tool with `Approval: none` fails as `approval-policy-invalid` even with `--approved`; no command runs. | behavior eval + shell eval |
| R4 | Preserve starter-pack scope and avoid negative process tax. | No enterprise runtime, runner, broad parser migration, business project write, or global Codex Home modification. | git diff review and final checks |
| R5 | Update root handoff files for this workflow-source task. | `task_plan.md`, `findings.md`, and `progress.md` agree on active task id and current status. | root file review |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-evidence-waivers.py`
  - `starter-pack/project/.agents/scripts/validate-traceability.py`
  - `starter-pack/project/.agents/scripts/tooling-router.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - broad validator parser migration
  - new runner / workflow runtime / external eval service
  - business project source changes or global Codex Home writes
  - commit/push unless explicitly requested after validation

## Negative Constraints
- Do not create a second state source.
- Do not weaken the tooling-router shell / inline-eval safety model.
- Do not make parser strictness break populated task files that intentionally use flexible Markdown rows.
- Do not add default live LLM eval or multi-agent runner behavior.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | traceability validator | Behavior/Evidence tables contain escaped pipes such as `a\|b` | run validator | scenario and ledger rows are parsed as one row each, not dropped | boundary | R1 | behavior eval | JSON assertions | pass |
| S2 | evidence waiver validator | Final Evidence Ledger evidence contains escaped pipe text | run validator | ledger row is parsed and waiver logic still passes | boundary | R1 | behavior eval | JSON assertions | pass |
| S3 | tooling-router | command is `node -e '...'` | run with required/block tool | command is rejected as `inline-eval`; sentinel is absent | negative | R2 | smoke/eval | JSON + filesystem assertions | pass |
| S4 | tooling-router | command is `node -e '...'` and caller passes `--approved` | run with required/block tool | approval flag does not bypass unsafe-command rejection | negative | R2 | smoke/eval | JSON + filesystem assertions | pass |
| S5 | tooling-router | high-permission tool has `Write scope: repo-write` and `Approval: none` | run with or without `--approved` | tool is a configuration blocker with `approval-policy-invalid`; no command runs | negative | R3 | behavior/shell eval | JSON assertions | pass |
| S6 | workflow source repo | accepted fixes complete | run smoke/eval and focused review | no S0/S1/S2 remains in the changed scope | boundary | R4/R5 | validation/review | command results and review report | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1, S2 | boundary | behavior eval | escaped pipe rows retained by traceability and evidence-waiver validators | block | pass |
| R2 | S3, S4 | negative | smoke/eval | `node -e` blocked normally and under `--approved`; sentinel absent | block | pass |
| R3 | S5 | negative | behavior/eval | high-permission approval misconfiguration fails as configure blocker even with approval flag | block | pass |
| R4 | S6 | boundary | git diff + validation | no scope creep, runtime, broad migration, or external project writes | block | pass |
| R5 | S6 | boundary | file review | root three files agree on task id/status | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | precheck | subagent reports | confirmed narrow parser targets and inline-eval / approval-bypass gaps | R1/R2/R3 | reviewer output | pass | yes |
| E2 | parser migration | evidence/traceability validators | migrated high-value table extraction to shared parser | R1 | behavior eval | pass | yes |
| E3 | tooling safety fixtures | tooling-router + smoke/eval | added node inline eval and approval-bypass tests, then fixed policy handling | R2/R3 | smoke/eval | pass | yes |
| E4 | handoff | root three files | updated task state and evidence chain | R5 | file review | pass | yes |
| E5 | final validation | scripts and full profile | run smoke/eval/contract/full profile and focused review | R4/R5 | command results + subagent | pass | yes |

## Risks
- More validators still contain local Markdown table parsing; this is accepted for now because a broad migration would increase regression risk.
- Existing project tooling-map rows that depend on inline interpreter eval must move to explicit scripts or a future command-contract path.
