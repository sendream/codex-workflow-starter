# Task Plan

## Active Task Snapshot
- Active task id: `20260629-workflow-value-report`
- Current task: implement a report-only way to evaluate whether workflow optimizations produce positive or negative value.
- User request: after deep research and multi-agent review, implement the recommended workflow ROI / negative-ROI evaluation layer while following the fixed repair flow.
- Current phase: validated.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Adds a starter-pack workflow assessment script plus smoke/eval/docs indexing; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Add a way to assess whether workflow mechanisms have positive, neutral, or negative signals. | A report-only script summarizes mechanism-level signals from existing summaries/manifests without becoming a gate. | `workflow-value-report.py` |
| R2 | Preserve current architecture boundaries. | The report does not scan business source trees or raw logs, does not start reviewers/tools/live eval, does not write state, and is not added to hooks/ship-check/closeout/fast smoke. | smoke / behavior eval |
| R3 | Reuse existing workflow evidence instead of adding a second state source. | The report reads root three files, archive summaries, run manifests, campaign metrics, and skill curator reports only. | script / validator-map |
| R4 | Make the feature discoverable but optional. | README and validator-map document explicit use; workflow-details states recommendations are calibration signals only. | docs / smoke |
| R5 | Add deterministic coverage. | Behavior eval covers positive value signals and report-only/no-scan boundaries; smoke and contract check file/docs anchors. | eval / smoke / contract |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/workflow-value-report.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/README.md`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - default hooks / closeout / ship-check integration
  - live LLM eval or external telemetry
  - automatic ROI decisions, skill generation, reviewer startup, or workflow rule removal
  - business project sync or migration

## Negative Constraints
- Do not create a runner, state DB, root `workflow_trace.json`, root `workflow-plan.json`, or root `workflow-run.json`.
- Do not scan business source trees, raw logs, Graphify / CodeGraph raw outputs, or `$HOME/.codex`.
- Do not treat `keep / trial / downgrade-or-narrow / needs-data` as delivery approval, proof of business ROI, or authorization to delete gates.
- Do not let legacy / migration samples count as current workflow failures without epoch evidence.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | script execution | `python3 starter-pack/project/.agents/scripts/workflow-value-report.py --root starter-pack/project --format json` | pass |
| R2 | behavior eval | `cd starter-pack/project && python3 .agents/evals/behavior/run_behavior_evals.py --include-optional-p2-reports` | pass |
| R3 | code / docs review | `validator-map.md`, `workflow-details.md`, script source | pass |
| R4 | smoke / contract | `verify-workflow-smoke.sh`; `verify-starter-pack-contract.sh` | pass |
| R5 | workflow eval | `cd starter-pack/project && .agents/scripts/run-workflow-evals.sh` | pass |
