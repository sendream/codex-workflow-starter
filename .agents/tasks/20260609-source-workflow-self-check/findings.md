# Findings

## Active Task
- Active task id: `20260609-source-workflow-self-check`

## Review Findings
| id | finding | severity | disposition | notes |
|---|---|---|---|---|
| SC-F1 | Source repo should not receive the full business-project overlay. | S1 | accepted | Root `AGENTS.md` defines this repository as workflow source, not a business repo. |
| SC-F2 | A lightweight self-check wrapper would improve local validation consistency. | S2 | accepted | It should reuse existing CI/smoke/eval commands and validators. |
| SC-F3 | Full hooks in the source repo would add token cost and confuse root three-file semantics. | S2 | accepted | Self-check must remain explicit and non-hooked. |
| SC-F4 | Duplicating validators/evals into root `.agents/scripts` would create drift. | S2 | accepted | Wrapper calls `starter-pack/project/.agents/scripts/*` directly. |
| SC-F5 | Legacy task archives without `summary.md` or with active progress markers create self-check warnings. | S2 | accepted / fixed | Added summary-first entries, standardized the 20260517 archive filenames, and changed old active markers to archived. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| SC-D1 | Add `starter-pack/scripts/verify-workflow-self-check.sh`. | Gives maintainers a single local command without installing overlay. |
| SC-D2 | Do not create a root self-overlay. | Avoids second state source and hook confusion. |
| SC-D3 | Keep CI unchanged for now. | User requested local implementation only; wrapper should prove stable first. |
| SC-D4 | Do not commit or push. | User explicitly requested no git upload. |
| SC-D5 | Resolve legacy archive warnings now. | User prioritized remaining risk cleanup. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `AGENTS.md` | promote | new | updated | multi-agent assessment + local inspection | high | when self-check semantics change | Added stable source self-check boundary. |

## Reboot Facts
- This repository is not a business project and should not receive the full project overlay.
- The new self-check wrapper must remain explicit, local, and validation-only.
- Root three files remain the active task state for the workflow source repository.
- `.agents/tasks/20260609-test-evidence-diversity-hardening/` archives the previous completed task.
- No commit or push should be performed for this task unless the user later requests it.
