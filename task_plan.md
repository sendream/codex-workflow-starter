# Task Plan

## Active Task Snapshot
- Active task id: `20260618-sag-history-search-recall`
- Current task: absorb low-cost SAG-inspired archive/history-search improvements without adding a RAG runtime or second state source.
- User request: implement the agreed lightweight optimization after multi-agent SAG review.
- Current phase: completed-local-validation.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates starter-pack archive template, history search script, eval fixtures, smoke checks, and root handoff files. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Keep SAG integration lightweight and non-runtime. | No PostgreSQL, pgvector, MCP server, default index, hook, or second state source is added. | diff / smoke |
| R2 | Improve archive summary recall metadata without increasing archive hygiene tax. | `event / entities / source_refs` are optional and missing metadata still passes strict archive hygiene. | behavior eval |
| R3 | Improve history search quality and explainability. | `search-workflow-history.py` uses field-weighted lexical ranking and emits `query_trace`, `matched_fields`, score, and source hash. | behavior eval |
| R4 | Preserve raw artifact boundary. | History search still searches only summary/manifest allowlist and does not dereference `source_refs` into raw files. | behavior eval |
| R5 | Keep regression coverage concise. | Case 50, behavior eval, and smoke lock the new behavior without adding a new gate. | smoke / eval |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/search-workflow-history.py`
  - `starter-pack/project/.agents/templates/task_archive.md`
  - `starter-pack/project/.agents/tasks/README.md`
  - `starter-pack/project/.agents/evals/case-50-archive-memory-layer.md`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - installing or running SAG
  - adding PostgreSQL, pgvector, embedding, rerank, or external LLM dependencies
  - adding default MCP, hooks, watch, auto-index, or session-start memory injection
  - changing business projects
  - converting archive metadata into a graph, tracker, or second state source

## Negative Constraints
- Do not add a RAG runtime.
- Do not search raw logs, full archived task files, screenshots, traces, HAR, DB dumps, or large artifacts by default.
- Do not make `event / entities / source_refs` mandatory.
- Do not let `source_refs` cause recursive reads.
- Do not create root `memory.md`, `archive-index.json`, `workflow-plan.json`, `workflow-run.json`, or `workflow_trace.json`.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | maintainer | completed archive has optional recall metadata | strict archive hygiene runs | archive passes and metadata remains optional | positive | R2 | behavior | eval | pass |
| S2 | maintainer | completed archive omits recall metadata | strict archive hygiene runs | archive still passes | boundary | R2 | behavior | eval | pass |
| S3 | maintainer | history query matches body-only and metadata-field summaries | history search runs | metadata-field match ranks above body-only match | positive | R3 | behavior | eval | pass |
| S4 | maintainer | query token exists only in raw file referenced by `source_refs` | history search runs | no match is returned and raw content is not leaked | negative | R4 | behavior | eval | pass |
| S5 | maintainer | history search emits JSON | query completes | `query_trace` contains ranking mode, allowlist, skipped raw policy, searched count, and field weights | boundary | R3 | behavior | eval | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1,S2,S3,S4,S5 | boundary | diff / smoke | no runtime or second-state files introduced | block | smoke / diff |
| R2 | S1,S2 | positive/boundary | behavior eval | optional recall metadata passes and missing metadata passes | block | `run-workflow-evals.sh` |
| R3 | S3,S5 | positive/boundary | behavior eval | field-weighted ranking and trace contract pass | block | `run-workflow-evals.sh` |
| R4 | S4 | negative | behavior eval | raw-source-ref-only token does not match | block | `run-workflow-evals.sh` |
| R5 | S1,S2,S3,S4,S5 | regression | smoke / eval | case-50 and smoke assertions present | block | `verify-workflow-smoke.sh` |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | search | `search-workflow-history.py` | add field-weighted lexical ranking and query trace | R3,R4 | py_compile / eval | pass | done |
| E2 | template | `task_archive.md`, `.agents/tasks/README.md` | add optional recall metadata and boundaries | R1,R2 | smoke / eval | pass | done |
| E3 | eval | case-50, behavior runner, smoke | add positive, boundary, and negative fixtures | R2-R5 | eval / smoke | pass | done |
| E4 | review | subagents | pre-check and post-change review | R1-R5 | subagent findings disposition | pass | done |
| E5 | handoff | root three files | align current task state | R1-R5 | active migration / closeout | pending final closeout | done |

## Risks
- `source_refs` matches may still rank high when users search path-like terms, but it remains lower than `event/entities` and never dereferences raw files.
- Existing unrelated dirty workflow files from earlier CodeGraph work remain in the worktree and were not reverted.
