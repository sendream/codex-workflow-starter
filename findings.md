# Findings

## Active Task
- Active task id: `20260629-workflow-value-report`
- Status: validated

## Context
- Trigger: user asked how to judge whether workflow optimization has real positive value and whether past optimization could have produced negative value, then approved implementing the recommended assessment layer.
- Boundary: source repo starter-pack only; no business project changes, no global Codex Home writes, no default hook/closeout integration.

## Research Synthesis
| source / area | useful point | disposition |
|---|---|---|
| Multi-agent source-repo review | Existing Workflow Trace, Structural Index Pilot Effect, campaign metrics, reviewer calibration, and Real Task Feedback are enough for a first report-only aggregator. | accepted |
| Multi-agent real-project review | Strongest current positive signals are evidence governance, release-source, run manifests, known-bad path, and review gates; main negative signals are long active tasks, stale closeout, and flow tax. | accepted |
| Multi-agent negative-ROI review | No evidence of default multi-agent or auto CodeGraph/Graphify runaway; remaining risk is gate stacking in high/release/full-profile scenarios. | accepted |
| OpenAI / Google ADK / LangSmith agent eval practices | Evaluate trajectory/tool-use and final outcome; turn real traces into repeatable evals; separate deterministic checks from live evaluation. | used |
| Anthropic effective agents / eval guidance | Keep workflow simple and add complexity only when measurable reliability outweighs cost. | used |
| SPACE / DevEx / DORA practices | Do not judge productivity or ROI with one metric; pair outcome, cost, flow, and stability metrics. | used |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add `workflow-value-report.py` as a report-only optional tool. | It creates an evidence-backed way to inspect mechanism value without making a new gate. |
| D2 | Aggregate existing summaries/manifests only. | Avoids second state source and prevents raw log / business source scanning. |
| D3 | Use mechanism-level recommendations: `keep`, `trial`, `downgrade-or-narrow`, `needs-epoch-data`, `needs-data`. | Matches the practical decision needed for workflow tuning without pretending to prove business ROI. |
| D4 | Put deterministic coverage under `--include-optional-p2-reports`. | Keeps default eval/fast path light while still testing the report boundary. |
| D5 | Document recommendations as calibration signals only. | Prevents the report from authorizing delivery, gate deletion, reviewer expansion, or workflow rewrites. |
| D6 | Treat post-review findings as workflow hardening requirements, not optional polish. | The initial read-only review found real gate-boundary, enum, placeholder, and symlink issues; all were fixed before closeout. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Report recommendations could be overread as proof of ROI. | README / workflow-details / script limitations state counts are signals, not proof. | mitigated |
| Report could become another workflow gate. | Smoke asserts hooks, ship-check, closeout, and fast smoke do not run it. | mitigated |
| Report could scan private/business data. | Script only reads root three files, summary/manifest paths, campaign metrics, skill curator reports; behavior eval uses sentinels. | mitigated |
| Current/legacy attribution could still be imprecise. | Report preserves unknown/legacy/migration/current counts and recommends `needs-epoch-data` when attribution is insufficient. | accepted |
| Business ROI still requires matched cohorts. | Documented as limitation; first implementation is mechanism calibration, not statistical proof. | accepted |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `starter-pack/project/.agents/scripts/workflow-value-report.py` | promote | new | report-only mechanism value aggregator | current task | medium | workflow ROI fields change | Provides explicit audit path for positive/negative workflow value. |
| `starter-pack/project/.agents/references/validator-map.md` | promote | updates | optional workflow value report index | current task | high | report-only scripts change | Keeps discoverability without default gate semantics. |
| `starter-pack/project/.agents/references/workflow-details.md` | promote | updates | workflow value report boundary | current task | high | Real Task Feedback / ROI process changes | Clarifies calibration-only status. |
