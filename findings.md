# Findings

## Active Task
- Active task id: `20260625-structural-index-audit-lens-refinement`
- Status: validated

## Context
- Source: user approved implementing the follow-up repair after multi-agent precheck.
- Boundary: workflow source repo only; no business project writes in this task.
- Method: read-only subagent precheck, focused canonical docs/templates/validator/eval updates, then read-only post-review.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Graphify and CodeGraph are not default-enabled, but provider wording still presents them too symmetrically for code tasks. | S2 | accepted | structural-index precheck + source inspection |
| F2 | CodeGraph-first for code structure and Graphify legacy/report/non-code-corpus semantics are not explicit enough in canonical docs and skills. | S2 | accepted | structural-index precheck |
| F3 | Structural Index Pilot Effect records some value/cost fields but lacks stable ROI/freshness fields for CodeGraph trial evaluation. | S2 | accepted | structural-index precheck + validator inspection |
| F4 | Real project audit guidance has epoch preflight but lacks explicit `workflow_synced_at` candidate fields in templates and validators. | S2 | accepted | audit-lens precheck |
| F5 | `unknown` audit timing should remain a preflight state, not a candidate row value. | S2 | accepted | audit-lens precheck |
| F6 | Existing `task_epoch` / `mechanism_id` model is sufficient; adding `mechanism_epoch` would duplicate semantics. | S3 | accepted / no new field | audit-lens precheck + repo search |
| F7 | Structural Index appendix lagged behind the main template and workflow trace validator field contract. | S1 | accepted / fixed | post-review subagent `019efe4c-855a-7623-9881-33893af23660` |
| F8 | `common-pitfalls.md` still described fresh Graphify as a preferred code-structure entry point. | S3 | accepted / fixed | post-review subagent `019efe4c-855a-7623-9881-33893af23660` |
| F9 | Real task feedback candidates could omit `audit_lens` while still passing validation. | S1 | accepted / fixed | post-review subagent `019efe4c-9f90-7f00-bb1e-01b49faaa8a8` |
| F10 | `workflow_synced_at=unknown` could still be recorded in feedback candidate rows. | S1 | accepted / fixed | post-review subagent `019efe4c-9f90-7f00-bb1e-01b49faaa8a8` |
| F11 | Trace-to-Eval appendix field names drifted from the full template and validator contract. | S2 | accepted / fixed | post-review subagent `019efe4c-9f90-7f00-bb1e-01b49faaa8a8` |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Make CodeGraph the preferred explicit trial/read-only provider for code-structure queries, while keeping default provider `none`. | Matches current pilot direction without creating automatic index/watch behavior. |
| D2 | Keep Graphify as explicit legacy/report/non-code-corpus support and controlled refresh path. | Avoids breaking existing reports while reducing new-task confusion. |
| D3 | Add ROI/freshness fields to Structural Index Pilot Effect and validator/eval checks. | Lets real projects judge CodeGraph value without turning it into a gate. |
| D4 | Add `workflow_synced_at` and audit-lens wording; reject unclear `unknown` candidate rows. | Prevents old workflow samples from being misclassified as current mechanism failures. |
| D5 | Do not add runner, second state source, or `mechanism_epoch`. | Existing workflow harness and cohort fields are sufficient. |
| D6 | Make appendix snippets match validator contracts instead of keeping abbreviated tables. | Core templates point users to appendices, so appendix drift creates real workflow failures. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| Structural Index policy | promote | updates | applied | F1-F3 | high | Structural Index / CodeGraph / Graphify policy changes | Canonical docs/templates/skills now carry clearer provider semantics and value metrics. |
| Real Task Feedback / Trace-to-Eval | promote | updates | applied | F4-F6 | high | project audit or feedback loop semantics change | Sync timing and audit lens are now explicit in templates, validators, and evals. |

## Reboot Facts
- Current active task is `20260625-structural-index-audit-lens-refinement`.
- Do not modify business projects in this task.
- Do not introduce default CodeGraph install/index/watch, Graphify auto refresh, runner, second state source, or `mechanism_epoch`.
- Precheck and post-review agents completed; post-review fixes were rechecked with no remaining blocking findings.
