# Task Plan

## Active Task Snapshot
- Active task id: `20260707-workflow-noise-attribution`
- Current task: improve workflow value/noise attribution so real-project audits distinguish current workflow defects from legacy debt, unsynced deployments, structure-only evidence, and trial-feature noise.
- User request: proceed with the next repair/optimization under the established repair process, and avoid re-fixing issues already covered by the latest source workflow.
- Current phase: validation.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes report-only workflow governance scripts, smoke/contract/eval coverage, and root three-file state. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Separate true current workflow outcomes from structure-only or self-reported mechanism signals. | `workflow-value-report.py` reports `structure_positive_signals`, `outcome_positive_signals`, `candidate_positive_signals`, and does not promote structure-only evidence to `keep`. | behavior eval |
| R2 | Do not downgrade current workflow based on legacy or unknown-epoch project debt. | Unknown-epoch archive/run signals require `needs-epoch-data` instead of `downgrade-or-narrow`; current negatives remain actionable. | behavior eval |
| R3 | Make sync audit output easier to act on in active projects. | `workflow-sync-audit.py` groups warnings by actionable-now / legacy-debt / environment-noise / protected-project-drift / trial-feature-noise and adds metadata scan budget controls. | contract |
| R4 | Add low-tax `.agent-state` noise visibility without cleanup side effects. | New `agent-state-noise-report.py` is report-only, not a runner/state source/writer, and summarizes run counts, missing manifests, size samples, and recommendations from metadata only. | smoke + contract |
| R5 | Avoid repeating already-fixed problems. | Regression tests cover known failure classes: stale epoch attribution, malformed `.codex`, protected `.gitignore` drift grouping, and report-only boundaries. | smoke / contract / eval |

## Scope
- In scope:
  - `workflow-value-report.py` attribution semantics.
  - `workflow-sync-audit.py` warning grouping and scan-budget hardening.
  - `agent-state-noise-report.py` report-only helper.
  - contract, smoke, and behavior eval coverage.
  - README / validator-map references.
- Out of scope:
  - syncing business projects.
  - deleting `.agent-state` data.
  - creating run manifests or archive summaries for legacy project data.
  - changing hooks, plugins, Codex Home, or business code.
  - adding live LLM eval or a workflow runner.

## Negative Constraints
- Do not make reports into gates, runners, installers, cleanup tools, or state sources.
- Do not scan business source contents or raw logs.
- Do not treat public/visible fixtures as proof of positive business ROI.
- Do not classify legacy/unknown project debt as current workflow failure without epoch evidence.
- Do not add default hook execution for these reports.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | behavior eval | `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py --include-optional-p2-reports` | pass |
| R2 | behavior eval | unknown-epoch archive negative fixture and current outcome-positive fixture | pass |
| R3 | contract | `starter-pack/scripts/verify-starter-pack-contract.sh` | pass |
| R4 | smoke + contract | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`; contract no-writer check | pass |
| R5 | full eval + syntax | `run-workflow-evals.sh`; `py_compile`; `bash -n` | pass |
