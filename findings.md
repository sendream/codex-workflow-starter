# Findings

## Active Task
- Active task id: `20260627-skill-evolution-management-plan`
- Status: ready to submit

## Context
- Trigger: user approved reducing manual intervention in skill evolution while keeping high-risk human decisions active at task closeout.
- Boundary: source workflow documentation only; no starter-pack runtime behavior changes in this task.
- Design direction: automatic evidence collection, candidate extraction, scoring, validation, and closeout escalation; no automatic skill writing / installation / promotion.

## Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| SkillOpt | Use bounded text edits, held-out validation, and rejected-edit buffer for skill updates. | incorporated into design plan |
| SkillLens | Judge skill usefulness by failure mechanism, actionable specificity, and high-risk blacklist; readable text is not enough. | incorporated into design plan |
| Reflexion / ExpeL / Voyager | Experience can be converted into reflections or skills, but utility depends on environment feedback. | incorporated into design plan |
| OpenAI / Anthropic / LangSmith / ADK practices | Skills should be progressively disclosed and evaluated by workflow / trajectory evidence; permissions stay in the harness. | incorporated into design plan |
| Current repo review | Existing workflow is safe but too manual; `skill-curator-report.py` should become a stronger report-only curator. | incorporated into design plan |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Write the plan as a deferred design document, not a runtime rule. | Prevents accidental second state source or automatic skill self-update. |
| D2 | Recommend report-only curator improvements as P0. | Reduces manual burden without granting write authority. |
| D3 | Require active closeout prompts for high-risk skill decisions. | Human judgment is still needed, but the user should not have to remember to ask. |
| D4 | Keep external skill discovery report-only. | External skills can be valuable but carry dependency, data, and permission risk. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Skill evolution plan could be misread as automatic skill authorization. | Document states runtime authority is none and lists negative controls. | mitigated |
| External skill discovery could become automatic install. | Document explicitly limits radar to report-only. | mitigated |
| Skill lifecycle labels could become a backlog. | Document states labels are report artifacts, not a tracker. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `docs/skill-evolution-management-plan.md` | promote | new | added | current task | high | skill workflow changes | Records the detailed skill evolution and management strategy. |
