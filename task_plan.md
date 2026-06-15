# Task Plan

## Active Task Snapshot
- Active task id: `20260615-harness-context-routing-hardening`
- Current task: harden context selection, shared workflow enums, tooling-router run behavior, and history search filters.
- User request: use multi-agent review, implement the agreed harness upgrades, then commit/push and sync workflow to known business projects.
- Current phase: completed; awaiting commit/push and business project sync.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Starter-pack scripts, validators, smoke, and evals affect every synced business project. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Add a report-only context selector that recommends bounded reads without becoming a gate, runner, or second state source. | `context-select.py` exists, is required by smoke, and fast/doc-only tasks stay bounded. | smoke/eval context-select fixtures |
| R2 | Centralize repeated validator enums and routing constants. | Validators import shared constants from `workflow_routing.py` instead of duplicating local sets. | py_compile, smoke/eval |
| R3 | Make `tooling-router --mode run` fail closed when selected required/block tools are unconfigured. | Unconfigured required/block tools exit non-zero with run blockers; Graphify/CodeGraph disabled classes remain non-running and non-blocking. | smoke/eval negative and compatibility fixtures |
| R4 | Make history search date filters real and tested. | `--after/--before` match dated summaries and exclude out-of-range or undated summaries. | behavior eval fixtures |
| R5 | Keep fast path and docs-only edits low-tax. | Stale high/external task_plan does not upgrade fast tasks; doc-only deploy wording does not trigger release/ship-check/planning-with-files. | smoke/eval negative fixtures |
| R6 | Use multi-agent review before and after repair. | Reviewer findings are dispositioned; final multi-agent review has no remaining S0/S1/S2. | subagent reports in current session |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/context-select.py`
  - `workflow_routing.py` constants and validators that use them
  - `tooling-router.py`
  - `search-workflow-history.py`
  - smoke/eval coverage and workflow references
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - new workflow runner or dynamic runtime
  - business project source changes
  - global Codex Home writes
  - PR creation

## Negative Constraints
- Do not let context selection auto-run tools, reviewers, Graphify, CodeGraph, or validators.
- Do not read `.agent-state/**` raw logs or `.agents/tasks/**` full archives by default.
- Do not let old root three-file state upgrade a new fast path task.
- Do not treat docs-only deploy wording as release delivery.
- Do not make optional structural index tools auto-index or auto-watch.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | maintainer | release review prompt with external-system and CodeGraph terms | run `context-select.py` | bounded read plan includes workflow details, code review, ship-check, tooling map, and cold-data exclusions | positive | R1 | smoke/eval | JSON assertions | pass |
| S2 | maintainer | stale `task_plan.md` says high/external-system | run fast context-select for a tiny rename | output remains fast/low/visible and `used_active_task_routing=false` | negative | R5 | smoke/eval | JSON assertions | pass |
| S3 | maintainer | prompt says "修复部署文档错别字和 subscription plan label" | run context-select | output remains fast/low/visible; no ship-check or planning-with-files | negative | R5 | smoke/eval | JSON assertions | pass |
| S4 | tooling-router | required/block tool has placeholder command | run `--mode run` | exit 4, failed manifest, no tool results | negative | R3 | smoke/eval | JSON assertions | pass |
| S5 | tooling-router | Graphify/CodeGraph indexing classes are required/block but run-disabled | run router | disabled structural index classes remain non-running and non-blocking | compatibility | R3 | behavior eval | existing fixtures | pass |
| S6 | history search | archive summary has `completed_at=2026-06-08` | query with matching and non-matching date filters | in-range returns, out-of-range excludes, undated summaries exclude under date filters | positive/negative | R4 | behavior eval | JSON assertions | pass |
| S7 | validators | shared enum constants are used across validators | run smoke/eval/py_compile | validator scripts compile and pass regression coverage | boundary | R2 | smoke/eval | command output | pass |
| S8 | workflow maintainer | multi-agent review requested for a high-impact workflow-source task | run precheck, postcheck, and final confirmation reviewers | S0/S1/S2 findings are fixed or dispositioned before commit | boundary | R6 | subagent review | reviewer reports | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | positive | smoke/eval | context selector emits bounded, report-only plan | block | pass |
| R2 | S7 | boundary | py_compile + smoke/eval | shared constants import cleanly | block | pass |
| R3 | S4, S5 | negative/compatibility | smoke/eval | required/block unconfigured fails; structural index disabled behavior preserved | block | pass |
| R4 | S6 | positive/negative | behavior eval | date filters work and exclude undated matches | block | pass |
| R5 | S2, S3 | negative | smoke/eval | fast/doc-only prompts stay low-tax | block | pass |
| R6 | S8 | boundary | multi-agent reports | no remaining S0/S1/S2 | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | context | `context-select.py`, `workflow-details.md`, `AGENTS.md`, `validator-map.md` | add report-only bounded read selector and docs | R1/R5 | smoke/eval | pass | yes |
| E2 | parser/constants | `workflow_routing.py`, validators | centralize shared enums/constants | R2 | py_compile + smoke/eval | pass | yes |
| E3 | tooling | `tooling-router.py` | fail closed for unconfigured selected required/block tools | R3 | smoke/eval | pass | yes |
| E4 | history | `search-workflow-history.py`, behavior evals | implement and test date filters | R4 | behavior eval | pass | yes |
| E5 | review | subagents | precheck, postcheck, targeted final review | R6 | subagent reports | pass | yes |

## Risks
- `context-select.py` is a new file and must be staged during commit.
- `AGENTS.md` still exceeds the 28 KiB soft budget; current smoke treats this as non-blocking, but future thin-root cleanup remains useful.
