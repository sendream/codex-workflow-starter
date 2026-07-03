# Findings

## Active Task
- Active task id: `20260703-harness-components-p0`
- Status: validated.

## Context
- Trigger: user accepted the narrowed HarnessX component-decoupling next step.
- Boundary: source repo starter-pack only; no business project sync, no global Codex Home changes, no runtime, no second state source.
- Existing workspace note: the repository already had unrelated dirty changes from prior approved workflow work. This task worked with them and did not revert them.

## Review Synthesis
| source / area | useful point | disposition |
|---|---|---|
| Third-party feedback | Do component index, not component system; keep P0 schema minimal; add reward-hacking / held-out guard. | accepted |
| Local multi-agent review | Current design doc schema was too wide for P0 and missed `flow-tax`; Source Root Registry must not carry workflow components. | accepted |
| External practice check | HarnessX supports componentized harness thinking, while OpenAI/Anthropic/Inspect-style practice supports trace/eval/sandbox boundaries over default runtime expansion. | accepted |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Implement only a static reference registry in P0. | Avoids creating a second `validator-map.md` or workflow runtime. |
| D2 | Include `flow-tax` as a first-class P0 component. | Existing `workflow-value-report.py` already treats it as a mechanism. |
| D3 | Keep changed-file component attribution as P1 appendix-only. | Prevents default template/process tax. |
| D4 | Treat public benchmark held-out claims as invalid. | Prevents visible benchmark/catalog results from becoming false proof of generalization. |
| D5 | Put the held-out advisory negative fixture in the default behavior eval, not only optional P2. | Public/advisory benchmark misuse is a baseline reward-hacking boundary, not a live benchmark run. |

## Confirmed Issues
| issue | evidence | disposition |
|---|---|---|
| P0 registry schema in the design plan was too broad. | review feedback and doc inspection | narrowed P0 schema; deferred broad fields to P1/P2 |
| Initial component list missed `flow-tax`. | `workflow-value-report.py` mechanism IDs | added `flow-tax` to registry and plan |
| Stale-assumption register could not attribute assumptions to stable mechanisms. | workflow-details table lacked `component_id` | added `component_id` column and mappings |
| External advisory benchmarks could still claim held-out status through prose. | RED behavior eval failed on `external-held-out-claim` | benchmark report now rejects held-out claims |
| Default behavior eval did not exercise the held-out advisory negative fixture. | post-review found `external-held-out-claim` only under `--include-optional-p2-reports`; RED default run reported `heldout_checked:no` | moved a local static held-out advisory negative check into default behavior eval |
| `release-provenance` registry row referenced `workflow-value-report.py`, but the report lacked the mechanism ID. | post-review compared `harness-components.md` with `workflow-value-report.py#MECHANISM_IDS` | added `release-provenance` to the report and release-source signal extraction |
| Live eval stale assumption was attributed to `dynamic-agent-campaign`. | post-review found live eval is an explicit experiment surface, not a campaign artifact | reassigned the assumption to `flow-tax` |

## Risks
| risk | mitigation | status |
|---|---|---|
| Registry could grow into a second semantic authority. | P0 file explicitly says reference-only and keeps rules in owner files. | mitigated |
| Smoke/eval surface grows further. | Added narrow structural checks only; no new runner or dynamic parser. | accepted |
| Existing unrelated dirty files remain. | Did not revert them; final status must distinguish this task's touched files from prior work. | open |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/harness-components.md` | none | not-needed | created | current task | high | component registry scope changes | smoke:harness-components-p0 | Implementation asset, not long-term project knowledge. |
| `docs/harnessx-component-decoupling-plan.md` | none | already-promoted | updated | current task | high | HarnessX interpretation changes | plan doc | Design proposal already stores this reasoning. |
