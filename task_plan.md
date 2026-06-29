# Task Plan

## Active Task Snapshot
- Active task id: `20260629-memory-layer-hardening`
- Current task: strengthen the workflow memory layer with explicit archive creation and Knowledge Promotion landing evidence.
- User request: after broad research and multi-agent review, implement the recommended memory-system improvements while following the fixed repair flow.
- Current phase: validated.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Adds starter-pack archive/knowledge validators, docs, and eval coverage; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Make completed task archive creation explicit and less error-prone. | A dry-run-first helper can generate a summary-first archive and copy the root three files only with `--apply`. | `create-task-archive.py`; behavior eval |
| R2 | Keep archive/search memory as derived evidence, not current task state. | Helper does not clear root state, read raw logs, run hooks, become closeout, or run by default. | smoke no-default checks |
| R3 | Ensure `promote` Knowledge Promotion rows point to landed knowledge. | Validator rejects promote rows unless the target is a landed long-term knowledge file and the row has explicit landing evidence. | validator + positive/negative eval |
| R4 | Preserve low flow tax for non-promote decisions. | `defer`, `none`, `not-needed`, and `already-promoted` keep existing behavior except existing metadata checks. | behavior eval |
| R5 | Document the workflow boundary. | README, task archive docs, workflow details, validator map, and case-50 describe helper/landing semantics. | docs + smoke/contract |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/create-task-archive.py`
  - `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-50-archive-memory-layer.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/templates/findings.md`
  - `starter-pack/project/.agents/templates/appendices/findings.knowledge-environment-appendix.md`
  - `starter-pack/project/.agents/templates/task_archive.md`
  - `starter-pack/project/.agents/tasks/README.md`
  - `starter-pack/README.md`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - automatic archive at stop/closeout time
  - vector DB, remote memory, session-start memory injection, or root `memory.md`
  - automatic reference writes or semantic judgment of promoted knowledge
  - business project sync or migration

## Negative Constraints
- Do not introduce a new memory runtime, state DB, root archive index, root `workflow_trace.json`, root `workflow-plan.json`, or root `workflow-run.json`.
- Do not read raw `.agent-state` logs, screenshots, traces, HAR files, dumps, packages, dependency caches, or generated release assets for archive creation.
- Do not make `create-task-archive.py` part of hooks, ship-check, closeout, fast smoke, or default CI gates.
- Do not make Knowledge Promotion a backlog / owner / due-date tracker.
- Do not relax `promote` landing evidence by accepting arbitrary source paths as knowledge targets.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | behavior eval | `cd starter-pack/project && python3 .agents/evals/behavior/run_behavior_evals.py --include-optional-p2-reports` | pass |
| R2 | smoke no-default checks | `cd starter-pack/project && .agents/scripts/verify-workflow-smoke.sh` | pass |
| R3 | behavior eval + self-check | Knowledge Promotion landing positive/negative/path-containment cases; root strict validator passed | pass |
| R4 | behavior eval | existing defer/already-promoted/feedback fixtures continue passing | pass |
| R5 | contract / docs smoke | `starter-pack/scripts/verify-starter-pack-contract.sh`; case-50 docs | pass |
