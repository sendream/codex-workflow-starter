# Findings

## Active Task
- Active task id: `20260629-memory-layer-hardening`
- Status: validated

## Context
- Trigger: user asked to deeply research memory-system improvements and then implement high-quality optimizations.
- Boundary: source repo starter-pack only; no business project changes, no global Codex Home writes, no default hook/closeout integration.

## Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| Multi-agent archive design review | Add an explicit archive helper, but keep it dry-run-first, manual, and outside hooks/closeout/default runner paths. | accepted |
| Multi-agent Knowledge Promotion review | `promote` should mean knowledge has landed or has an explicit evidence marker; only `promote` should pay this extra tax. | accepted |
| MemGPT/Letta, Mem0, A-MEM, Reflexion, ExpeL, Voyager, memory-layer papers/projects | Long-term agent memory works best when writes are selective, evidence-bound, summarized, and not injected wholesale into every session. | used |
| OpenAI / Anthropic / LangGraph / Google ADK practices | Keep current context, long-term knowledge, trace/evidence, and skills/tools as separate layers; use deterministic validators before live evaluators. | used |
| Prior quant/business-project audits | Repeated archive/run-manifest/knowledge landing gaps need stronger explicit helpers and validators, not a new memory runtime. | used |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add `create-task-archive.py` as an explicit helper. | Repeated manual archive misses need a concrete command, but automatic stop-time archive would create hidden state and flow tax. |
| D2 | Keep helper default mode as dry-run. | Prevents accidental archive writes and keeps closeout human-owned. |
| D3 | Make `promote` require a landed long-term knowledge target plus explicit landing evidence. | Prevents stable knowledge from being claimed while remaining only in `findings.md` or being routed to scripts/artifacts. |
| D4 | Do not make the validator judge knowledge semantics. | It should check structure/existence only; human/Codex remains responsible for deciding whether knowledge is valuable. |
| D5 | Add behavior evals before implementation and keep no-default-integration smoke checks. | Prevents the helper from drifting into hooks, ship-check, closeout, or fast smoke. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Archive helper could become a hidden closeout runner. | Smoke asserts it is absent from hooks, ship-check, closeout bundle, and fast smoke. | mitigated |
| Promote landing evidence could overburden low-value rows. | Extra check applies only to `promote`; other decisions retain existing behavior. | mitigated |
| Marker-based landing evidence proves an anchor, not semantic correctness. | Validator documentation states it does not judge business semantics. | accepted |
| Existing root task state may fail stricter Knowledge Promotion checks. | Root rows now include explicit landing evidence marker. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | updated | current task | high | archive / knowledge promotion policy changes | `marker:memory-layer-hardening-20260629` | Documents that archive/helper/search/index artifacts remain derived and non-authoritative. |
| `starter-pack/project/.agents/references/validator-map.md` | promote | updates | updated | current task | high | archive / knowledge promotion validators change | `marker:memory-layer-hardening-20260629` | Documents the explicit archive helper and Knowledge Promotion landing validator entry points. |
| `starter-pack/README.md` | promote | updates | updated | current task | high | starter archive closeout helper changes | `marker:memory-layer-hardening-20260629` | Documents operator-facing archive helper usage without turning it into an automatic closeout runner. |
