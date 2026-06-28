# Findings

## Active Task
- Active task id: `20260628-skill-curator-v2`
- Status: validation

## Context
- Trigger: user approved implementing the report-only skill evolution / skill management plan after third-party review and multi-agent assessment.
- Boundary: starter-pack skill governance only; no business project sync, no global Codex Home changes, no external skill install, no automatic skill write / promotion.
- Design direction: automate evidence classification and closeout questions, not skill self-modification.

## Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| SkillOpt | Use bounded text edits, held-out validation, and rejected-edit buffer for skill updates. | incorporated into design plan |
| SkillLens | Judge skill usefulness by failure mechanism, actionable specificity, and high-risk blacklist; readable text is not enough. | incorporated into design plan |
| Reflexion / ExpeL / Voyager | Experience can be converted into reflections or skills, but utility depends on environment feedback. | incorporated into design plan |
| OpenAI / Anthropic / LangSmith / ADK practices | Skills should be progressively disclosed and evaluated by workflow / trajectory evidence; permissions stay in the harness. | incorporated into design plan |
| Current repo review | Existing workflow is safe but too manual; `skill-curator-report.py` should become a stronger report-only curator. | incorporated into design plan |
| Post-implementation reviewer pass | Initial implementation missed new External Skill Intake semantic / permission columns, repo-write/external-read risk terms, auto_safe filtering, and validator cross-summary checks. | fixed before final validation |
| Strict skill quality audit | The 4 repo-local skills had valid frontmatter but lacked explicit Forbidden Actions, Validation, and References Boundary sections. | fixed with minimal per-skill sections |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Implement curator v2 as report-only JSON classification, not a runner. | It reduces manual review burden while preserving explicit approval for changes. |
| D2 | Treat external skill semantic / permission / data exposure risk as human-needed or rejected. | External skill text is operational prompt surface and can be supply-chain risk. |
| D3 | Keep `validate-local-skills.py` backward compatible by default and strict only under `--strict-quality`. | Avoids breaking existing projects while enabling stronger starter-pack checks. |
| D4 | Require generator and validator to agree that `auto_safe` excludes defer, high-risk, and semantic-high candidates. | Prevents high-risk skill candidates from being summarized as safe. |
| D5 | Add strict-quality sections to existing skills instead of weakening the validator. | The validator encoded the right target shape; the skill bodies were the gap. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Curator report could be misread as authorization to create/update/promote/install skills. | `validate-skill-curator-report.py` enforces report-only mode and rejects unsafe auto-safe actions. | mitigated |
| External skill risk could be hidden in new intake columns. | `skill-curator-report.py` now reads source/trust, permissions/data exposure, and semantic risk columns. | mitigated |
| Strict skill quality checks could break legacy projects. | Strict quality is opt-in; default validator remains compatible. | mitigated |
| New sections could duplicate AGENTS or workflow-details. | Added only concise forbidden actions, validation, and reference boundaries; kept trigger logic in project AGENTS. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `docs/skill-evolution-management-plan.md` | promote | updates | updated | current task | high | skill workflow changes | Records the implemented report-only curator and semantic supply-chain boundary. |
| `starter-pack/project/.agents/scripts/skill-curator-report.py` | promote | new | added curator v2 behavior | current task | high | skill curator changes | Report-only classifier for skill candidates and external skill risk. |
