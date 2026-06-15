# Findings

## Active Task
- Active task id: `20260615-workflow-routing-parser-hardening`

## Context
- Source: quant-derived workflow drift showed validators could miss structured `release/external-system` routing or over-trigger on prose.
- Boundary: workflow source repo only; no business project sync, commit/push, or global Codex Home writes in this task.
- Decision: introduce one shared structured parser and remove parallel keyword routing paths.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| F1 | pre-check | A shared parser is needed because validators used inconsistent section parsing and keyword heuristics. | S1 | accepted | Added `workflow_routing.py` and wired validators/tooling-router to it. |
| F2 | post-check | Smoke tooling temp did not copy `workflow_routing.py`, so tooling-router smoke could fail in isolated temp install. | S1 | accepted | Copied helper in smoke temp and eval temp setup. |
| F3 | post-check | Bare negative sentence handling was covered, but keyed/table values still accepted enum tokens inside prose. | S2 | accepted | Tightened parser to accept only a single leading enum value with delimiter/end. |
| F4 | post-check | Overlay required-file list omitted `.agents/scripts/workflow_routing.py`. | S2 | accepted | Added helper to required overlay files and behavior fixture. |
| F5 | post-check | `validate-execution-loop-health.py` still used full-text risk-word scanning. | S2 | accepted | Removed keyword scan; strict now depends on structured routing or failure strikes. |
| F6 | post-check | `validate-knowledge-promotion.py` still used full-text `release` / `external-system` strict signals. | S2 | accepted | Replaced with structured routing plus explicit section-presence signals. |
| F7 | post-check | Structured routing strict-trigger coverage for Execution Loop Health and Knowledge Promotion could be more isolated. | S3 | accepted | Added targeted behavior fixtures for structured high/external and release/external cases. |
| F8 | final install review | `workflow_routing.py` was still untracked and could be omitted by a tracked-only commit. | S2 | accepted | Marked file intent-to-add so it appears in `git diff` and final review scope. |
| F9 | final flow-tax review | `_enum_from_value()` was unused dead code and could imply wide enum parsing is still supported. | S3 | accepted | Removed dead function; parser uses only `_bare_enum_from_value()`. |
| F10 | final flow-tax review | Multiple structured routing sources could conflict; parser silently used the first value. | S2 | accepted | Parser now conservatively selects highest risk tier and broadest impact scope; eval covers conflicting sources. |
| F11 | final flow-tax review | Inline backtick routing values such as `` `release` / note`` were not covered. | S3 | accepted | Parser now accepts inline backticked enum tokens; eval covers the case. |
| F12 | final targeted review | Latest diff has no remaining S0/S1/S2; intent-to-add remains a commit-time reminder only. | S3 | accepted | Keep explicit commit note; if committing, run normal `git add` for new helper. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Shared parser accepts only structured routing fields, not arbitrary prose. | Prevents false positives from docs, examples, and negative constraints. |
| D2 | Impact Scope remains structured metadata, not keyword search. | Avoids treating "do not touch external-system" as external-system impact. |
| D3 | Existing validators keep their own domain checks, but routing extraction is centralized. | Reduces drift without changing each validator's core responsibility. |
| D4 | S3 coverage gaps were fixed instead of deferred. | Cheap regression coverage prevents future reintroduction of keyword heuristics. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `.agents/scripts/workflow_routing.py` | promote | new | updated | F1-F7 | high | risk-tier / impact-scope schema changes | Shared parser is durable workflow infrastructure. |
| behavior eval routing fixtures | promote | updates | updated | F2-F7 | high | validator routing behavior changes | Regression fixtures now cover structured positives and prose negatives. |
| validator-map / references | none | not-needed | not-needed | not-needed | not-needed | not-needed | No reference wording changed in this module. |

## Real Task Feedback Loop
| signal | decision | target | source evidence | candidate artifact | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline |
|---|---|---|---|---|---|---|---|---|---|
| validator false-positive | already-covered | behavior eval | F3/F5/F6 | parser and validator negative fixtures | current | workflow-routing-parser | 20260615 | 20260615 | pre-parser validator drift |
| validator false-negative | already-covered | behavior eval | F1/F7 | structured routing positive fixtures | current | workflow-routing-parser | 20260615 | 20260615 | pre-parser validator drift |

## Reboot Facts
- Active task is `20260615-workflow-routing-parser-hardening`.
- `workflow_routing.py` is new and marked intent-to-add for diff visibility.
- Module-level and final multi-agent reviews found no remaining S0/S1/S2 after fixes.
- If a later turn commits this work, do not rely on intent-to-add; stage `workflow_routing.py` normally.
