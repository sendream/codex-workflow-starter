# Findings

## Active Task
- Active task id: `20260615-harness-context-routing-hardening`

## Context
- Source: Harness audit and multi-agent review found context selection, validator enum drift, tooling-router run behavior, and history filter coverage gaps.
- Boundary: workflow source repo only until the user explicitly requested commit/push and business project sync.
- Decision: improve the starter-pack harness without adding a dynamic runner, memory runtime, or second state source.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| F1 | prompt/schema precheck | Reviewer/release/evidence/waiver enums were repeated across validators. | S2 | accepted | Added shared constants in `workflow_routing.py`; validators now import them. |
| F2 | context precheck | There was no machine-readable context selector; existing reports were inventory-only. | S1 | accepted | Added report-only `context-select.py` and documented boundaries. |
| F3 | harness precheck | `tooling-router --mode run` could pass with selected required/block tools whose command was placeholder/unconfigured. | S1 | accepted | Added run blockers and exit code 4 for unconfigured required/block tools. |
| F4 | technical post-review | Release review prompts could be inferred as ordinary review and miss release context. | S2 | accepted | Changed inference priority and added release-review smoke/eval assertions. |
| F5 | flow-tax post-review | Fast tasks could be upgraded by stale `task_plan.md`. | S2 | accepted | Fast tasks default to `used_active_task_routing=false`; `--use-active-task` is explicit. |
| F6 | flow-tax post-review | Doc-only deploy wording could trigger release/external-system flow. | S1 | accepted | Added doc-only guard and regression tests. |
| F7 | flow-tax post-review | Fast budget status was noisy because conditional reads counted as required. | S2 | accepted | Budget status now evaluates `must_read` only; conditional tokens are reported separately. |
| F8 | flow-tax post-review | Gate ID diverged between root and details. | S2 | accepted | Unified on `G01_TASK_ROUTE`. |
| F9 | eval post-review | `search-workflow-history.py --after/--before` had implementation but no regression tests. | S2 | accepted | Added date in-range, out-of-range, and undated exclusion behavior fixtures. |
| F10 | final technical review | New helper was untracked and could be missed during commit. | S3 | accepted | Commit step must stage `context-select.py`; final status keeps this as a packaging reminder. |
| F11 | final eval review | Release-review test should explicitly assert `code_review.md`. | S3 | accepted | Added assertion to smoke/eval. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Keep `context-select.py` report-only. | It helps reduce context load without adding a runner, gate, or second source of truth. |
| D2 | Prompt/current CLI hints outrank active task state in context selection. | Prevents stale root three-file state from polluting new fast tasks. |
| D3 | Required/block tools must fail closed if selected but unconfigured. | A pass manifest without an executed blocking check is an over-claim. |
| D4 | Date filters in history search exclude undated summaries. | A date-constrained query should not silently pull timeless archives into context. |
| D5 | Optional structural index tools remain disabled by default. | Graphify/CodeGraph should be explicit query/index decisions, not automatic hooks. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `.agents/scripts/context-select.py` | promote | new | updated | F2/F4/F5/F6/F7 | high | context routing rules change | Bounded context selection is durable harness infrastructure. |
| `.agents/scripts/workflow_routing.py` | promote | updates | updated | F1 | high | validator enum/routing schema changes | Shared constants reduce validator drift. |
| `tooling-router` run blockers | promote | updates | updated | F3 | high | tooling-router run semantics change | Prevents evidence over-claiming. |
| history date filter fixtures | promote | updates | updated | F9 | medium | history search filter semantics change | Keeps summary-first history search precise. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline |
|---|---|---|---|---|---|---|---|---|---|
| workflow-friction | already-covered | static-eval | F4-F7 | context-select fast/doc-only/release fixtures | current | context-selection | 20260615 | 20260615 | no selector / stale task state risk |
| evidence gap | already-covered | behavior eval | F3 | unconfigured required/block tooling-router fixture | current | tooling-router-run-blocker | 20260615 | 20260615 | run mode could return pass |
| verification-gap | already-covered | behavior eval | F9 | date filter fixtures | current | history-summary-search | 20260615 | 20260615 | filters existed without regression |

## Reboot Facts
- Active task is `20260615-harness-context-routing-hardening`.
- Final validation passed: smoke, workflow eval, py_compile, and diff check.
- Final multi-agent review found no remaining S0/S1/S2.
- Before commit, stage the new `starter-pack/project/.agents/scripts/context-select.py` file explicitly.
