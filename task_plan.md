# Task Plan

## Active Task Snapshot
- Active task id: `20260620-closeout-manifest-hardening`
- Current task: harden workflow closeout and command-evidence capture so completed-task archives and run manifests stop being repeatedly skipped.
- User request: implement the agreed repair after multi-agent root-cause analysis of repeated missing task archive and missing run manifest problems.
- Current phase: ready-to-submit.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates core workflow gates, validators, templates, repo-local skills, evals, and smoke checks. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Stop repeated missed closeout/archive decisions. | Complex-task routing, planning, ship-check, code review, and closeout validator all require an explicit G21 closeout decision when closing, committing, pushing, archiving, or switching tasks. | closeout validator + smoke/eval |
| R2 | Stop command PASS evidence from being recorded as unreplayable manual notes. | Command/terminal PASS rows must reference a run manifest or durable artifact; `manual note:` is only valid for true manual QA or human confirmation. | evidence validator negative eval |
| R3 | Provide a low-friction run manifest path. | `capture-run-command.py` captures safe argv commands into `.agent-state/runs/<run_id>/manifest.json` with stdout/stderr artifacts and low-tax observability fields. | manifest validation |
| R4 | Preserve fast path / ordinary standard task ergonomics. | Ordinary standard tasks without closeout/post-submit signals do not trigger strict closeout; high/release/post-submit paths do. | behavior eval |
| R5 | Lock the behavior with deterministic checks. | Smoke and behavior evals cover closeout triggers, command evidence rejection, capture helper manifest validation, and ordinary standard non-trigger. | smoke/eval manifests |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/scripts/validate-evidence-waivers.py`
  - `starter-pack/project/.agents/scripts/capture-run-command.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - behavior eval and closeout/evidence case docs
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - default dynamic workflow runner
  - default reviewer runner
  - business project edits or sync
  - changing release provenance semantics
  - making strict closeout mandatory for fast path or ordinary standard tasks
  - automatically archiving legacy tasks in business repos

## Negative Constraints
- Do not turn `.agent-state` run manifests into a second task state source.
- Do not require full closeout bundle for fast path or ordinary standard tasks with no closeout/post-submit signal.
- Do not let `manual note:` stand in for command execution evidence.
- Do not add hooks that auto-run closeout, archive, or capture helpers.
- Do not modify business project files from this workflow source task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | main Codex | complex task is being closed, submitted, archived, committed, pushed, or switched away | closeout validator runs | strict closeout requires lifecycle and task_closeout evidence | positive | R1 | behavior | eval / validator | pass |
| S2 | main Codex | ordinary standard task has no closeout/post-submit signal | closeout validator runs without strict trigger | strict closeout is not required | boundary | R4 | behavior | eval | pass |
| S3 | main Codex | Final Evidence Ledger records command PASS using `manual note: ... exit 0` | evidence validator runs | row fails and asks for run manifest or durable artifact | negative | R2 | behavior | eval | pass |
| S4 | main Codex | safe argv command is captured with helper | manifest validator runs | manifest, stdout/stderr artifacts, exit code, and observability fields validate | positive | R3 | behavior | eval / manifest validator | pass |
| S5 | maintainer | workflow smoke/eval contract is checked | smoke/eval run | new scripts and regression cases are present and pass | regression | R5 | smoke/eval | captured command manifests | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | positive | closeout validator / eval | completed/submitted/push/archive signals cannot skip closeout decision | block | `.agent-state/runs/20260620-closeout-workflow-evals-v5/manifest.json` |
| R2 | S3 | negative | evidence validator / eval | manual-note command PASS fails | block | `.agent-state/runs/20260620-closeout-workflow-evals-v5/manifest.json` |
| R3 | S4 | positive | capture helper + manifest validator | generated run manifest validates in strict current mode | block | `.agent-state/runs/20260620-closeout-manifest-validation-v5/manifest.json` |
| R4 | S2 | boundary | closeout validator / eval | ordinary standard no-trigger remains non-strict | block | `.agent-state/runs/20260620-closeout-workflow-evals-v5/manifest.json` |
| R5 | S5 | regression | smoke/eval/syntax/diff | smoke, eval, syntax, py_compile, and diff check pass | block | captured run manifests |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | root-cause review | subagent reports | identify repeated archive/manifest misses as routing/template/eval gaps, not only individual execution lapses | R1-R4 | multi-agent review | findings | done |
| E2 | closeout routing | AGENTS / workflow-details / planning / ship-check / code_review | add G21 closeout and post-submit closeout expectations without broadening fast path | R1,R4 | smoke/eval | pass | done |
| E3 | validators | validate-task-closeout / validate-evidence-waivers | detect post-submit strict triggers and reject manual-note command PASS evidence | R1,R2,R4 | py_compile / eval | pass | done |
| E4 | run evidence helper | capture-run-command.py / manifest validation | provide safe argv command capture and manifest output | R3 | manifest validator | pass | done |
| E5 | templates/evals | progress template / case docs / behavior runner / smoke | lock new behavior and update user-facing guidance | R1-R5 | smoke/eval | pass | done |
| E6 | handoff | root three files | align active task and use manifest-backed evidence | R1-R5 | closeout validation | pass | done |

## Risks
- Existing business repositories may still have historical completed tasks without summaries or manifests until they explicitly sync and run migration/closeout checks.
- The command-capture helper intentionally rejects shell `-c` patterns; complex commands must move into reviewed scripts or explicit command-contract work later.
- Manual QA can still use `manual note:`, but command/terminal execution evidence now needs a manifest or durable artifact.
