# Findings

## Active Task
- Active task id: `20260612-mimo-agent-prompt-p0-p1`

## Context
- Source: user requested multi-agent research after MiMo-Code / official / excellent AI project practice review.
- Decision: absorb durable harness ideas only: command contracts, evidence binding, exact literal preservation, trajectory over-claim checks, and closeout discipline.
- Boundary: do not adopt external runtime, model routing fields, subtask schema, inline command execution, persona prompts, or memory/state systems.

## Multi-Agent Findings
| id | reviewer perspective | finding | severity | disposition | notes |
|---|---|---|---|---|---|
| MC-F1 | reviewer evidence | Existing reviewer packets were strong but accepted findings could still be too loosely linked to slices and concrete evidence. | S1 | accepted | Added `linked_slice_id`, `case_class`, and evidence binding checks. |
| MC-F2 | trajectory / eval | Plan-only and review-only traces could over-claim by showing write/implementation evidence. | S1 | accepted | Validator now rejects write evidence for review-only and plan-only. |
| MC-F3 | closeout quality | Next Action could be vague, and strict closeout did not always force Execution Loop Health. | S2 | accepted | Added Next Action quality and execution-loop-health orchestration. |
| MC-F4 | prompt / command practice | Useful reusable prompt/command snippets need contracts, but must not become runners or hidden authorization paths. | S1 | accepted | Added optional command catalog, contract template, and validator. |
| MC-F5 | terminology / exact literals | External prompt/project practices highlight preserving exact literals for commands, fields, UI copy, and errors. | S2 | accepted | Added terminology reference and exact literal task-plan field. |
| MC-F6 | dynamic campaign | Campaign artifacts should require linked role results and concrete evidence before findings are accepted. | S2 | accepted | Campaign template/manifest/validator/eval fixtures updated. |
| MC-F7 | validator hardening | Shape-only evidence checks still allowed undeclared check ids, missing files, and `status=fail + exit_code=0` artifacts. | S1 | accepted | Added binding checks for declared evidence rows and explicit failing status precedence. |
| MC-F8 | process-tax wording | Tool Invocation Contract and terminology triggers were still broad enough to catch localhost/browser smoke or internal-only names. | S2 | accepted | Narrowed triggers and added smoke markers for local verification / internal terminology exclusions. |
| MC-F9 | archive closeout | Archive summary template and current archive could drift because hygiene checked fields but not required sections. | S2 | accepted | Added summary section validation and repaired the current archive summary. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| MC-D1 | Add optional command catalog, not a command runner. | Captures useful prompt/command contracts without creating runtime or second state source. |
| MC-D2 | Keep model/subtask fields out of workflow contracts. | Model routing/version selection is a later separate optimization and should not leak into task artifacts. |
| MC-D3 | Make accepted reviewer/campaign findings evidence-bound. | Reduces over-claiming and makes main Codex disposition auditable. |
| MC-D4 | Add terminology as on-demand reference only. | Improves literal preservation without loading glossary context by default. |
| MC-D5 | Archive previous completed root task before switching active task. | Maintains root three-file discipline and historical recoverability. |
| MC-D6 | Do not claim proven real-project ROI without metrics. | Real projects have surfaced concrete workflow defects and validation gaps, but positive net benefit still needs accepted finding rate, rework count, escaped defect, elapsed time, and token-cost trend evidence. |
| MC-D7 | Prefer deterministic evidence binding over string-shape checks. | Review and campaign findings should bind to declared check ids, packet files, or declared artifacts, not arbitrary `C999`/`*.md` text. |
| MC-D8 | Keep local verification and internal terminology out of heavy contracts. | Reduces process tax while preserving strict boundaries for external/open-world/private-data/write-risk tools and acceptance-affecting literals. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/AGENTS.md` | promote | updates | updated | MC-F4/MC-F5 | high | workflow routing changes | Adds concise routing for command contracts, terminology, exact literals, and Next Action quality. |
| `workflow-details.md` | promote | updates | updated | MC-F1-MC-F6 | high | workflow semantics change | Holds detailed command contract and tool invocation boundaries. |
| `command-catalog.md` / `command-contract.md` | promote | new | updated | MC-F4 | medium | repeated narrow prompt/command contract appears | Optional reference/template only. |
| `terminology.md` | promote | new | updated | MC-F5 | medium | project has terminology-sensitive UI/docs/API work | Optional exact-literal reference only. |
| validators/evals | promote | updates | updated | MC-F1-MC-F6 | high | validator/eval behavior changes | Makes P0/P1 rules deterministic. |

## Reboot Facts
- Current active task is `20260612-mimo-agent-prompt-p0-p1`.
- Previous completed active task was archived under `.agents/tasks/20260612-harness-quality-optimization/`.
- Implementation and post-review hardening are complete; final validation passed on 2026-06-13.
- No business projects, global Codex Home, deploy, push, DB, or external-write surfaces were modified.
- New command catalog and terminology reference are optional, on-demand, and not runners / hooks / skills / second state sources.
