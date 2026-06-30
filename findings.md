# Findings

## Active Task
- Active task id: `20260630-harness-evolution-human-decision`
- Status: implementation complete; validation and targeted multi-agent post-review passed.

## Context
- Trigger: user wants the workflow's fixed prompts/rules/skills to evolve from real project evidence, but only after proof and proactive human decision surfacing.
- Boundary: source repo starter-pack only; no business project changes, no global Codex Home writes, no automatic runner or default hook integration.

## Multi-Agent / Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| Governance review | Existing feedback/value/skill mechanisms are scattered but useful; do not add a new runtime. Add a common closeout surface for human decisions. | accepted |
| History/evidence review | Not all tasks preserve full raw history; use summary-first archives, run manifests, and root three files with epoch attribution. | accepted |
| Human-decision review | `Skill Curator Closeout` is already hard, but workflow-value/harness evolution decisions need the same proactive surface. | accepted |
| Metrics/eval review | Current samples are required for positive/negative claims; legacy/migration samples need epoch preflight. | accepted |
| External best practices | Agent eval/skills/loop-engineering patterns support trace-first, progressive disclosure, bounded edits, negative fixtures, and human gates. | used |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Reuse `workflow-value-report.py` as the report-only evolution artifact. | Avoids adding a runner, state DB, or second report pipeline. |
| D2 | Add `human_decisions` / `human_decision_required` to the value report. | Lets reports actively surface decisions without authorizing changes. |
| D3 | Extend `validate-task-closeout.py` to check only explicitly referenced value reports. | Keeps low/default tasks light while making closeout hard when the report is used. |
| D4 | Add `Human Decision Surface` as progress appendix and full template section. | Makes human decisions visible and auditable without becoming backlog or state. |
| D5 | Cover positive, negative, and boundary behavior fixtures. | Prevents report-only artifacts from drifting into state source or silent decision bypass. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Closeout may look like it now runs workflow-value-report by default. | Validator only checks reports already referenced in three files; smoke keeps hooks/ship-check/fast smoke free of the report. | mitigated |
| Human Decision Surface could become a backlog. | Template says closeout surface only; rows require bounded options/disposition, not owner/due-date state. | mitigated |
| Value report signals may be mistaken for ROI proof. | Report decision rules and docs keep recommendations as calibration signals; current cohort evidence still required. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | updated | current task | high | workflow evolution / human decision rules change | `marker:harness-evolution-human-decision-20260630` | Documents Human Decision Surface Gate and report-only evolution boundary. |
| `starter-pack/project/.agents/references/validator-map.md` | promote | updates | updated | current task | high | closeout/value report validators change | `marker:harness-evolution-human-decision-20260630` | Documents explicit value report and Human Decision Surface validation. |
| `starter-pack/README.md` | promote | updates | updated | current task | high | operator-facing workflow value report behavior changes | `marker:harness-evolution-human-decision-20260630` | Documents that human decisions from value reports must be surfaced proactively. |
