# Findings

## Active Task
- Active task id: `20260618-sag-history-search-recall`
- Status: completed-local-validation

## Context
- Source: user requested implementation of the agreed SAG-inspired lightweight workflow optimization.
- Evidence basis: multi-agent SAG review found useful ideas in event/entity recall, search trace, MCP scope binding, and negative evals, but rejected SAG runtime/database/MCP defaults for this workflow.
- Boundary: workflow source repo only; no business project sync, global Codex Home change, SAG install, MCP server, database, hook, watch, auto-index, or external model dependency.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Current archive summaries did not have a stable optional `event/entities/source_refs` recall metadata shape. | S2 | accepted / added optional template section and README boundary | pre-change subagent review + template diff |
| F2 | `search-workflow-history.py` was safe but used simple substring matching and lacked ranking trace. | S2 | accepted / added field-weighted lexical ranking and `query_trace` | script diff + behavior eval |
| F3 | `source_refs` could create second-state or raw-read confusion if not explicitly bounded. | S2 | accepted / documented metadata-only and tested no dereference | case-50 + behavior eval |
| F4 | Initial post-change tests did not prove optional metadata could be omitted or that query trace satisfied the documented contract. | S2 | accepted / added no-metadata pass fixture and structured query_trace assertions | post-change subagent review |
| F5 | `source_refs` weight should not equal `event/entities` because path-like terms can dominate retrieval. | S3 | accepted / lowered `source_refs` weight below `event/entities` | post-change subagent review |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Absorb SAG as a lightweight archive/history-search pattern only. | Preserves existing harness boundary and avoids RAG runtime dependencies. |
| D2 | Keep `event/entities/source_refs` optional. | Avoids new archive tax and protects fast path / standard tasks. |
| D3 | Add query trace as search output, not as task state. | Improves explainability without creating another source of truth. |
| D4 | Keep search allowlist limited to archive summaries and run summaries/manifests. | Prevents raw artifact context pollution and token waste. |
| D5 | Use behavior eval and smoke rather than a new validator/gate. | Locks behavior without adding workflow tax. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `task_archive.md` | promote | updates | updated | F1-F3 | high | archive summary schema changes | Adds optional recall metadata without changing required archive hygiene. |
| `search-workflow-history.py` | promote | updates | updated | F2-F4 | high | history search ranking/trace changes | Improves long-project historical recall and explainability. |
| `case-50-archive-memory-layer.md` | promote | updates | updated | F3-F4 | high | archive-memory eval contract changes | Prevents source_refs/raw-read and second-state regressions. |
| `run_behavior_evals.py` | promote | updates | updated | F2-F4 | high | behavior eval coverage changes | Covers weighted ranking, trace contract, optional metadata, and no raw dereference. |

## Real Task Feedback Loop
| signal | decision | target | attribution_type | source evidence | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline | eval guard | candidate artifact | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| knowledge drift | already-covered | behavior eval | template-gap | SAG multi-agent review + current search script inspection | Historical search should find relevant summaries by structured fields and explain why | Prior script was safe but substring-only with no query trace | current | sag-history-search-recall | 2026-06-18 | current task | summary/manifest-only search | already-covered:case-50-archive-memory-layer.md | not-needed | no runtime, no vector DB, no second state |

## Reboot Facts
- Current active task is `20260618-sag-history-search-recall`.
- Scope is workflow source repo only.
- The optimization adds optional archive recall metadata and field-weighted, traceable history search.
- It does not add SAG runtime, pgvector, MCP defaults, hooks, automatic indexing, or session-start memory injection.
- Local validation passed for py_compile, shell syntax, workflow evals, smoke, and whitespace checks.
- Post-change subagent findings were accepted and fixed.
