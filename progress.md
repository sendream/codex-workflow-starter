# Progress

## Current Status
- Active task id: `20260707-workflow-noise-attribution`
- Lifecycle state: active

| item | value |
|---|---|
| active_task_id | `20260707-workflow-noise-attribution` |
| phase | validation |
| status | validation-pass |
| active_slice_id | noise-attribution |
| rollover_state | not-needed |
| rollover_target | not-needed |
| last_updated | 2026-07-07 |
| summary | Added report-only noise and value attribution hardening so audits distinguish current outcomes from legacy debt, structure-only signals, and trial-feature noise. |
| Task closeout status | pending-final-summary |
| Archive status | not-needed |
| Next Action | final response with validation evidence; commit/sync only if user explicitly requests it |

## Workflow Trace
| step | status | evidence | notes |
|---|---|---|---|
| intake | pass | user request | User approved next optimization and emphasized avoiding duplicate fixes for already-fixed source workflow issues. |
| red checks | pass | contract/smoke/behavior failures | Missing report helper/docs, stale epoch attribution, and smoke JSON pipe bug failed before fixes. |
| implementation | pass | Changed Files Manifest | Updated report-only scripts, smoke/contract/eval coverage, README, and validator map. |
| regression repair | pass | behavior eval output | Fixed loose reference-only marker detection and smoke JSON validation. |
| validation | pass | Run Evidence | Syntax, contract, smoke, behavior eval, and workflow eval orchestrator passed. |

## Changed Files Manifest
| path | type | reason |
|---|---|---|
| `task_plan.md` | workflow state | current task contract and verification matrix |
| `findings.md` | workflow state | root-cause notes and decisions |
| `progress.md` | workflow state | progress and evidence |
| `starter-pack/project/.agents/scripts/workflow-value-report.py` | source script | split signal classes, epoch-aware recommendations, stricter archive marker detection |
| `starter-pack/scripts/workflow-sync-audit.py` | source script | warning groups, scan budgets, unreadable `.codex` handling, bounded samples |
| `starter-pack/project/.agents/scripts/agent-state-noise-report.py` | source script | new report-only `.agent-state` metadata/noise summary |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | eval | regression coverage for value attribution and epoch handling |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | smoke | require and validate agent-state noise report |
| `starter-pack/scripts/verify-starter-pack-contract.sh` | contract | require report helper/docs and sync-audit grouped output |
| `starter-pack/README.md` | docs | document agent-state noise report |
| `starter-pack/project/.agents/references/validator-map.md` | reference | index optional noise report |

## Run Evidence
| run_id | command | status | artifact / output | notes |
|---|---|---|---|---|
| noise-pycompile-20260707 | `python3 -m py_compile starter-pack/project/.agents/scripts/workflow-value-report.py starter-pack/scripts/workflow-sync-audit.py starter-pack/project/.agents/scripts/agent-state-noise-report.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | pass | terminal output | Python syntax passed. |
| noise-bash-syntax-20260707 | `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/scripts/verify-starter-pack-contract.sh` | pass | terminal output | Shell syntax passed. |
| noise-contract-20260707 | `starter-pack/scripts/verify-starter-pack-contract.sh` | pass | `/tmp/codex-workflow-contract.out` | Contract checks passed. |
| noise-smoke-20260707 | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | pass | `/tmp/codex-workflow-smoke.out` | Full starter project smoke passed. |
| noise-behavior-20260707 | `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py --include-optional-p2-reports` | pass | `/tmp/codex-workflow-behavior.out` | Optional P2 behavior evals passed. |
| noise-workflow-evals-20260707 | `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | pass | `/tmp/codex-workflow-evals.out` | Workflow eval orchestrator passed. |

## Validation Matrix Status
| acceptance | status | evidence |
|---|---|---|
| R1 | pass | behavior eval confirms structure/candidate/outcome signal separation |
| R2 | pass | unknown-epoch archive negative fixture returns `needs-epoch-data`; current outcome-positive fixture can return `keep` |
| R3 | pass | contract confirms warning groups and scan budget fields |
| R4 | pass | smoke confirms report-only agent-state noise JSON and contract checks no writer/deleter/shell runner calls |
| R5 | pass | contract/smoke/eval regression coverage passed |

## Remaining Risk
| risk | status | next handling |
|---|---|---|
| Business projects are not synced by this source task. | accepted | Sync/deployment remains a separate user-directed operation. |
| Reports show evidence signals, not definitive business ROI. | accepted | Use matched current task cohorts before removing or promoting workflow mechanisms. |
| Agent-state cleanup is not automated. | accepted | Cleanup/migration requires a separate explicit task and evidence review. |
