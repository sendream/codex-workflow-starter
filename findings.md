# Findings

## Active Task
- Active task id: `20260707-workflow-noise-attribution`
- Status: validation.

## Context
- Trigger: real-project reviews showed recurring findings around archive/run manifests, sync drift, CodeGraph/Graphify pilot noise, and hook/environment failures.
- Boundary: source repo starter-pack only. This task does not sync projects, mutate `.agent-state`, edit Codex Home, install plugins, or repair project-specific files.

## Root Cause Notes
| issue | evidence | interpretation |
|---|---|---|
| Positive workflow signals were too coarse. | `workflow-value-report.py` previously counted structural artifacts and self-reported pilot summaries as generic positives. | A mechanism should only reach `keep` on current outcome-positive evidence, not because a table or manifest exists. |
| Legacy project debt could look like current negative ROI. | Unknown-epoch archive/run gaps appear in projects that ran older workflow versions. | These need `needs-epoch-data`, not immediate downgrade/removal. |
| Sync audit output was too flat. | All warnings were hard to triage together during active project execution. | Group warnings by actionability and add scan budgets so large projects stay bounded. |
| `.agent-state` can grow without a cheap summary surface. | Runs, backups, and missing manifests are spread across runtime evidence directories. | A report-only metadata summary helps decide whether cleanup/migration is worth a separate task. |
| Reference-only marker detection was too loose. | The phrase `No reference-only marker.` was treated as a valid marker. | Marker detection now ignores explicit negated marker notes. |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Split workflow value signals into structure, outcome, candidate, self-reported, current negative, and current cost buckets. | Prevents structure-only or self-reported evidence from proving positive ROI. |
| D2 | Require epoch attribution before downgrading mechanisms for historical debt. | Avoids repeating fixes for issues caused by old unsynced workflow deployments. |
| D3 | Add warning groups and scan budgets to sync audit. | Makes active-project audits more actionable and safer on large Linux/macOS/WSL trees. |
| D4 | Add `agent-state-noise-report.py` as report-only. | Gives low-tax visibility into runtime evidence growth without deleting or rewriting anything. |
| D5 | Keep all new diagnostics explicit and off default hooks. | Preserves fast path and avoids hidden workflow runtime behavior. |

## Red / Green Notes
| check | red signal observed | green result |
|---|---|---|
| behavior eval | Missing value-signal buckets and unknown-epoch guard failed. | Optional P2 behavior eval passed after implementation. |
| contract | Missing `agent-state-noise-report.py`, README docs, warning groups, scan budget, and `.codex` file robustness failed. | Starter-pack contract passed. |
| smoke | Agent-state noise JSON check failed due here-doc stdin collision. | Smoke passed after switching to temp-file JSON validation. |
| archive marker | Negated `No reference-only marker.` was misread as a marker. | Marker detection now filters negated marker lines. |

## Risks
| risk | mitigation | status |
|---|---|---|
| Reports may be mistaken for cleanup authorization. | Script and contract declare report-only / no writer / no runner / no state source. | mitigated |
| Outcome-positive evidence is still sparse in real projects. | Report emits `trial` / `needs-epoch-data` until current outcome evidence exists. | accepted |
| Business projects may still run older workflow files. | Sync audit groups drift but does not claim sync happened. | accepted |
| Large project scans may be expensive. | Added max dirs / max seconds / sample limit / `--deep` controls. | mitigated |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| `workflow-value-report.py` | promote | updates | updated | current task | high | mechanism value semantics change | workflow-value-behavior-20260707 | Mechanism ROI needs current outcome attribution, not structure-only evidence. |
| `workflow-sync-audit.py` | promote | updates | updated | current task | high | sync audit output changes | sync-audit-contract-20260707 | Active project audits need grouped warning categories and bounded scans. |
| `agent-state-noise-report.py` | promote | new | added | current task | high | agent-state retention policy changes | agent-state-noise-smoke-20260707 | Runtime evidence noise should be visible before proposing cleanup/migration. |
