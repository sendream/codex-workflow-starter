# Findings

## Active Task
- Active task id: `20260617-experience-harness-feedback-loop`
- Status: completed

## Context
- Source: user-approved integration of EmbodiSkill / SkillEvolver style feedback-loop ideas after multi-agent research.
- Boundary: workflow source repo only.
- Decision: reuse existing `Workflow Trace`, `Trace-to-Eval Intake`, `Real Task Feedback Loop`, `Knowledge Promotion`, and `Local Skill Candidate Log`; do not introduce a new runner, memory system, or second state source.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Current workflow already has Trace-to-Eval, Real Task Feedback, Knowledge Promotion, and ROI report-only mechanics. | S2 | accepted as already-covered | subagent repo audit |
| F2 | Skill invocation / silent-bypass audit remains weak. | S1 | accepted and fixed | subagent repo audit |
| F3 | Execution-lapse feedback can still be structurally routed to skill/reference/template updates. | S1 | accepted and fixed | subagent repo audit + EmbodiSkill research |
| F4 | Eval candidates do not yet require positive/negative guard evidence. | S2 | accepted and fixed | subagent repo audit + OpenAI/ADK/LangSmith practice |
| F5 | `progress.md#Trace-to-Eval Intake` is not parsed by the current knowledge promotion validator. | S2 | accepted and fixed | subagent repo audit |
| F6 | ROI/campaign metrics are already report-only and should not be expanded into hard gates in this task. | S3 | already covered | subagent repo audit |
| F7 | Final review found enum drift and a bypass where Workflow Trace intake claims could be satisfied by findings-only feedback. | S1 | accepted and fixed | final multi-agent review |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add attribution and eval-guard fields to existing feedback tables instead of creating a new feedback state file. | Preserves the three-file source of truth and derived artifact boundary. |
| D2 | Enforce execution-lapse routing restrictions in `validate-knowledge-promotion.py`. | Avoids rewriting valid skill/rule bodies when the agent simply failed to follow guidance. |
| D3 | Validate local skill candidate audit fields only for strong recommendations. | Keeps fast path and ordinary tasks low-tax. |
| D4 | Keep external / live eval and skill self-evolution as explicit experiments only. | Prevents runtime dependence, hidden state, and automatic self-modification. |
| D5 | Require progress `Trace-to-Eval Intake` rows whenever Workflow Trace marks trace intake as candidate / recorded. | Keeps progress trace structurally auditable and prevents free-text or findings-only bypass. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `workflow-details.md` | promote | updates | updated | F2-F5 | high | feedback-loop policy changes | Clarifies attribution, eval guard, and skill audit boundaries. |
| `findings.md` template | promote | updates | updated | F2-F5 | high | feedback table schema changes | Adds structured attribution and skill audit fields without new state source. |
| `validate-knowledge-promotion.py` | promote | updates | updated | F2-F5 | high | validator rules change | Enforces structure while avoiding semantic judgment. |
| external memory/runtime | none | not-needed | not-needed | external research | high | not-needed | Absorb pattern only; no new runtime or memory system. |

## Real Task Feedback Loop
| signal | decision | target | attribution_type | source evidence | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline | eval guard | candidate artifact | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| workflow miss | validator-candidate | validator | validator-gap | subagent audit | feedback candidates should be attribution-aware | validator only checked source/cohort | current | knowledge-promotion-validator | 2026-06-17 | current task | current audit | positive+negative+failure-oracle | not-created | no tracker fields |

## Local Skill Candidate Log
| item | type | trigger | evidence | invocation evidence | silent-bypass check | overfit check | trigger eval guard | decision | notes |
|---|---|---|---|---|---|---|---|---|---|
| not-needed | none | not-needed | none | not-needed | not-needed | not-needed | not-needed | none | This task changes workflow governance, not a repo-local skill. |

## Reboot Facts
- Active task `20260617-experience-harness-feedback-loop` is completed.
- Current scope was workflow source repo only.
- Subagents confirmed existing ROI and campaign metrics are already report-only; avoid expanding that into hard gates.
- Final review findings about enum drift and progress intake bypass were fixed.
- Next action: final response or commit/push only if explicitly requested.
