# Findings

## Active Task
- Active task id: `20260703-harness-components-p1-p2`
- Status: implementation in progress.

## Context
- Trigger: user asked to continue and finish P1/P2 after P0 component registry guards were committed and pushed.
- Boundary: source repo starter-pack only; no business project sync, no global Codex Home changes, no HarnessX runtime, no second state source.

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Implement workflow-source component attribution as an optional appendix. | Keeps ordinary fast/standard tasks from seeing another default table. |
| D2 | Add optional component-registry read mode to `workflow-value-report.py`. | Enables component-aware reporting without making the registry dynamic runtime state. |
| D3 | Add held-out manifest metadata boundary as report-only P2. | Lets projects document private held-out sets without exposing answers or making public benchmarks held-out proof. |
| D4 | Keep component evolution as explicit experiment metadata/reporting. | Avoids automatic evolver, variant routing, replay buffers, training bridge, and live eval by default. |

## Confirmed Gaps Before Implementation
| gap | evidence | disposition |
|---|---|---|
| No workflow-source attribution appendix exists. | RED file check failed. | fixed with optional appendix and smoke marker |
| `workflow-value-report.py` has no `--component-registry` option. | RED CLI run returned unrecognized argument. | fixed with optional non-authoritative parser and behavior fixtures |
| No held-out manifest metadata report script exists. | RED file checks failed. | fixed with report-only script, example manifest, and behavior fixtures |
| P2 held-out boundary exists only as prose. | docs plan described manifest shape but no deterministic check. | fixed with case-61, smoke checks, and static schema checks; no live eval |

## Risks
| risk | mitigation | status |
|---|---|---|
| P1/P2 could create workflow tax for normal tasks. | New attribution is appendix-only; held-out manifest is optional/explicit; smoke checks default-path exclusions. | mitigated |
| Component registry optional parsing could make it look authoritative. | Report output marks `authoritative=false`; parser is optional and errors do not grant authority. | mitigated |
| Held-out manifest could leak answers or private samples. | Report rejects answer/expected-output/sample fields and public/advisory sources. | mitigated |
| P2 could drift into runtime/evolver semantics. | Docs keep component evolution explicit/report-only; no runtime/evolver/variant router added. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/harness-components.md` | none | confirms | not-needed | current task | high | component registry schema changes | p1p2-smoke-20260703 | This task extends usage boundaries, not component identity. |
| `docs/harnessx-component-decoupling-plan.md` | promote | updates | updated | current task | high | P1/P2 implementation boundary changes | p1p2-workflow-evals-20260703 | The design plan now reflects implemented P1/P2 scope and non-goals. |
