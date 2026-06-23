# Findings

## Active Task
- Active task id: `20260623-workflow-dryness-template-cleanup`
- Status: submitted-and-synced

## Context
- Source: user provided third-party cleanup recommendations and asked to implement after multi-agent verification.
- Boundary: workflow source repo only; no business project writes or sync in this task.
- Method: read-only multi-agent precheck, then focused implementation in canonical workflow docs/templates/scripts.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | `codex_multi_project_final_total_v5.md` still contains old copyable runtime snippets that can compete with canonical starter-pack files. | S1 | accepted | docs-authority reviewer + local file inspection |
| F2 | Role Reviewer / Policy-Auto startup details are repeated across `AGENTS.md`, `workflow-details.md`, `code_review.md`, `ship-check`, and `progress.md`. | S2 | accepted / consolidate authority | docs-authority reviewer + grep |
| F3 | Starter templates are logically scalable but physically full-first, especially `progress.md` and `findings.md`. | S2 | accepted / core + appendices | template-flow-tax reviewer |
| F4 | `ship-check` has a core path but its input list still reads like full release intake. | S2 | accepted / split inputs | template-flow-tax reviewer |
| F5 | Markdown parser migration and eval fixture relocation are started but incomplete. | S2 | accepted / follow-up and focused migration notes | scripts-eval-parser reviewer |
| F6 | Release-source legacy fields remain visible in active templates and can encourage old packet style. | S2 | accepted / downgrade to compatibility-only visibility | template-flow-tax reviewer |
| F7 | Some historical design docs are already marked non-runtime, but archive-memory plan/evidence docs need consistent reference-only headers. | S2 | accepted | docs-authority reviewer |
| F8 | Post-review found `progress.release-appendix.md` used `Required?` and missed clean-source evidence fields, diverging from release-source validator contract. | S1 | fixed | post-review + release appendix contract eval |
| F9 | Post-review found `planning-with-files` still listed full-template fields as default. | S2 | fixed | post-review + skill update |
| F10 | Post-review found Knowledge Promotion action values used `update` instead of validator-preferred `updated`. | S3 | fixed | post-review + root findings update |
| F11 | Business sync audit found `.codex/hooks.json` could be copied before merge, which could prevent preservation of existing custom hooks. | S2 | fixed | read-only sync reviewer + `apply starter pack merge-hooks preserves existing custom hooks` eval |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Keep architecture; do not introduce a runner, second state, default multi-agent team, or memory runtime. | The problems are rule duplication and flow tax, not missing capability. |
| D2 | Keep project `AGENTS.md` as top-level authority and `workflow-details.md` as triggered execution detail authority. | Preserves thin-root while keeping hard routing visible. |
| D3 | Split template presentation, not active state. | Three files remain canonical; appendices are snippets only. |
| D4 | Keep legacy compatibility in validators but lower default visibility in new-task templates. | Avoids breaking old archives while steering new work to current provenance. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `codex_multi_project_final_total_v5.md` | promote | updates | updated | F1 | high | canonical starter files change | Turn total doc into design/index documentation. |
| `workflow-details.md` | promote | confirms | updated | F2 | high | reviewer semantics change | Make Role Reviewer details authoritative after routing. |
| `code_review.md` / `ship-check` | promote | updates | updated | F2,F4 | high | review or ship-check semantics change | Keep these focused on their own gates. |
| starter templates | promote | updates | updated | F3,F6 | high | template scale changes | Reduce default flow tax without losing full capability. |
| docs/eval follow-up | promote | updates | updated | F5,F7 | medium | parser/eval migration changes | Keep historical docs and eval boundaries explicit. |
| release appendix contract fixture | promote | new | updated | F8 | high | release validator or release appendix changes | Prevent template/validator field drift. |
| `apply-starter-pack.sh` hooks merge boundary | promote | updates | updated | F11 | high | apply/sync safety changes | Existing hooks must be preserved by merge, not overwritten by profile copy. |

## Reboot Facts
- Current active task is `20260623-workflow-dryness-template-cleanup`.
- Do not modify business projects in this task.
- Core repair principle: reduce duplicated/default-visible rules while preserving all high-value gates.
- Implementation, validation, submit, push, business-project sync, and multi-agent sync review are complete.
- Starter workflow changes were synced to 7 known business projects from source commit `d3ffa11`; the final closeout commit only updates source repo handoff state.
