# Findings

## Active Task
- Active task id: `20260701-agent-view-debugging-hardening`
- Status: implementation, validation, and targeted multi-agent post-review complete.

## Context
- Trigger: user asked to implement the next workflow optimization after deep research and multi-agent review.
- Boundary: source repo starter-pack only; no business project changes, no global Codex Home writes, no dynamic runner, no second state source.

## Multi-Agent / Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| Trajectory / eval review | Official agent eval practices support trace / trajectory checks, but default CI should stay deterministic and artifact-based. | accepted |
| Loop engineering review | Agent-view debugging is useful when it reveals missing feedback or verification, but should be a loop diagnostic, not a new runtime. | accepted |
| Workflow boundary review | A separate Agent-view Debug Packet would duplicate Workflow Trace, Run Evidence, Role Review Packet, Execution Loop Health, and Human Decision Surface. | accepted |
| Context / flow-tax review | Ordinary tasks should not pay new documentation cost; limit usage to high/release/external-system, replay/audit, workflow-source changes, repeated tool misuse/failure-loop, or explicit request. | accepted |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Do not add `agent-view-debug` packet, runner, state file, or validator. | Avoids second state source and template bloat. |
| D2 | Reuse `Workflow Trace.notes` for compact agent-view diagnostics. | Keeps trajectory insight close to the existing path consistency record. |
| D3 | Route real mechanism misses to `Trace-to-Eval Intake`. | Converts useful failures into explicit eval candidates without auto-generating evals. |
| D4 | Add validator coverage for root debug JSON / packets. | Prevents debug artifacts from becoming hidden state sources. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Agent-view debugging could become another required table. | Trigger text limits scope; templates use one compact note, not a new section; final post-review found no flow-tax issue. | mitigated |
| Debug evidence could leak raw logs or private data into three files. | Docs require artifact pointers and forbid raw logs / HAR / secrets / account / production data; final post-review accepted the boundary. | mitigated |
| Root debug JSON could become a second state source. | `validate-workflow-trace-consistency.py` rejects root agent-view/debug files. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | updated | current task | high | trajectory / agent-view debugging rules change | marker:agent-view-debugging-hardening-20260701 | Documents agent-view debugging as Workflow Trace intake only. |
| `starter-pack/project/.agents/references/validator-map.md` | promote | updates | updated | current task | high | validator map or trace consistency boundary changes | marker:agent-view-debugging-hardening-20260701 | Indexes the boundary without adding a new validator. |
| `starter-pack/README.md` | promote | updates | updated | current task | high | operator-facing workflow trace / run evidence boundary changes | marker:agent-view-debugging-hardening-20260701 | Documents that agent-view debugging reuses Workflow Trace and run artifacts. |
