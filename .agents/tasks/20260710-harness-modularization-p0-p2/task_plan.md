# Task Plan

## Active Task Snapshot
- Active task id: `20260710-harness-modularization-p0-p2`
- Current task: implement the approved P0/P1/P2 harness modularization, observability, portability, and safe-evolution refactor.
- User request: implement all approved P0/P1/P2 improvements under the established pre-review, test-first, post-review, and final multi-agent review process.
- Current phase: submitted and archived; implementation commit is `763b51c`, and business-project synchronization is the authorized follow-up operation.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes canonical workflow references, context routing, validators, eval orchestration, manifests, hooks, portability, and evolution governance. |

## Requirement Contract
| id | requirement | acceptance |
|---|---|---|
| R1 | Source closeout and CI must detect stale submitted root state without forcing post-commit rules during normal pre-commit work. | Explicit source-closeout mode has positive/negative fixtures; root-state validation is part of CI delegation. |
| R2 | Complex task context selection must be physically modular and executable within its own budget. | Real starter complex/workflow/release selections have no missing required file and each must-read stage fits the configured budget. |
| R3 | Shared Markdown and validator-result contracts must replace high-risk duplicated parsing/orchestration incrementally. | Characterization tests cover headings/tables/child-validator outcomes; migrated consumers retain compatible output and exit semantics. |
| R4 | Architecture modules and measurable mechanisms must be separate concepts. | Registry has a concise architecture-module table and mechanism table; `flow-tax` is a signal class, not an evolvable component. |
| R5 | Outcome-positive workflow value claims must require attributable, valid evidence. | Missing or mismatched evidence cannot produce `keep`; optional v2 attribution remains backward compatible with v1 manifests. |
| R6 | Full hooks and legacy migration helpers must work on Linux/macOS/WSL-compatible POSIX paths. | Portable time/mtime helpers, stale-lock and legacy-flag fixtures, read-only dry-run fixture, and macOS full runtime CI coverage pass. |
| R7 | Workflow evolution must have a safe between-run evidence chain. | Candidate, validation, pilot, decision, and rollback references are structurally validated; no runner, automatic apply, default live eval, or second state source is introduced. |

## Scope
- P0: source closeout, validation de-duplication, context modularization, shared contracts.
- P1: architecture/mechanism registry separation, attributed run evidence, value-report hardening, modular eval organization, portability and low-noise hook preset.
- P2: derived candidate/pilot/adoption/rollback evidence contract and held-out linkage boundary.
- Root three-file active task migration and prior-task archive.

## Negative Constraints
- No HarnessX/AEGIS runtime, graph state, workflow runner, automatic self-modification, default live LLM eval, vector DB, or second task state source.
- No changes to business projects, global Codex Home, branches, worktrees, external systems, or dependencies.
- Existing v1 run manifests and ordinary business tasks remain compatible.
- Human decisions cover business risk, permission, promotion scope, and rollout; technical candidate validation remains evidence-driven.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed |

## Execution Slices
| slice | deliverable | pre-review | post-review | status |
|---|---|---|---|---|
| S1 | source closeout + validation de-duplication | complete | complete | complete |
| S2 | context reference modules + bounded selector | complete | complete | complete |
| S3 | shared Markdown/validator contracts | complete | complete | complete |
| S4 | architecture/mechanism attribution + value evidence | complete | complete | complete |
| S5 | portable hooks + compatibility cleanup | complete | complete | complete |
| S6 | safe evolution evidence chain | complete | complete | complete |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| R1 | not-needed | regression | command + source inspection | source-closeout fixtures; combined self-check/CI delegation; strict-new archive split | focused deterministic fixture plus root-state validator | yes | `docs/evidence/20260710-harness-modularization.md` |
| R2 | not-needed | boundary | command | real starter routing for ordinary, dependency/browser, audit/evolution, release; missing required module failure | selector output and budget checks against physical files | yes | `docs/evidence/20260710-harness-modularization.md` |
| R3 | not-needed | compatibility | command | shared Markdown/result characterization; migrated validator regression | focused fixtures plus complete workflow eval | yes | `docs/evidence/20260710-harness-modularization.md` |
| R4 | not-needed | contract | command + source inspection | architecture/mechanism/signal separation; stable component IDs | registry validator and behavior fixtures | yes | `docs/evidence/20260710-harness-modularization.md` |
| R5 | not-needed | failure-path | command | outcome-positive value rejects missing/mismatched streams, contradictory status/exit, bool exit codes, and unbound candidate evidence | adversarial focused fixtures and optional P2 behavior suite | yes | `docs/evidence/20260710-harness-modularization.md` |
| R6 | not-needed | compatibility | command | full hook overlay; assist preset; legacy flag retirement; newline-safe freshness; shell syntax | Linux/WSL-compatible local fixtures plus CI macOS definition inspection | yes | `docs/evidence/20260710-harness-modularization.md` |
| R7 | not-needed | permission-deny | command | candidate digest chain; rollback references; held-out alias and self-declaration rejection; no automatic apply | structural validator positive/negative fixtures and source boundary inspection | yes | `docs/evidence/20260710-harness-modularization.md` |
