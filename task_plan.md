# Task Plan

## Active Task Snapshot
- Active task id: `20260630-harness-evolution-human-decision`
- Current task: harden the workflow evolution mechanism so value reports and human-needed decisions are surfaced proactively at closeout.
- User request: implement the final evidence-driven evolution mechanism with multi-agent review, history usage, and active human decision surfacing.
- Current phase: ready_to_submit.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes starter-pack templates, closeout validation, value reporting, docs, and behavior evals; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Workflow evolution must remain evidence-driven and report-only. | `workflow-value-report.py` emits human-decision metadata without becoming a runner, state source, writer, live eval, or business source scanner. | py_compile; behavior eval |
| R2 | Human decisions must be actively surfaced when required. | Referenced workflow value reports with `surface-required` decisions fail closeout unless `progress.md#Human Decision Surface` records bounded options / disposition. | behavior eval |
| R3 | Low-risk tasks must not pay default flow tax. | Referenced workflow value report without human decisions passes focused closeout; no default hooks/ship-check integration is added. | behavior eval; smoke |
| R4 | Templates must expose the surface without making it default state. | `progress.human-decision-appendix.md` exists, is snippet-only, and is referenced from `progress.core.md`; full progress template includes the section. | smoke |
| R5 | The rule must be documented in canonical workflow references. | `workflow-details.md`, `validator-map.md`, README, and case-52 describe the boundary. | smoke; docs review |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/workflow-value-report.py`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/progress.core.md`
  - `starter-pack/project/.agents/templates/appendices/progress.human-decision-appendix.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/evals/case-52-task-closeout-gate.md`
  - `starter-pack/README.md`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - workflow runner / dynamic runtime
  - automatic eval generation
  - automatic skill / plugin / hook install or promotion
  - business project sync
  - global Codex Home changes

## Negative Constraints
- Do not make workflow value report part of hooks, ship-check, fast smoke, or default closeout execution.
- Do not create root `workflow_trace.json`, `workflow-plan.json`, `workflow-run.json`, memory DB, vector DB, or second state source.
- Do not let `record-only` become write, install, deploy, push, DB, plugin/MCP, hook, or global workflow authorization.
- Do not use legacy or migration samples as proof of current workflow benefit or defect.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | syntax + behavior eval | `python3 -m py_compile ...`; `run_behavior_evals.py --include-optional-p2-reports` | pass |
| R2 | behavior eval | workflow value missing surface fails; surfaced decision passes | pass |
| R3 | behavior eval | no-human-decision referenced report passes focused closeout | pass |
| R4 | smoke | full smoke passed | pass |
| R5 | smoke / review | smoke, workflow eval, source self-check, diff check, and targeted multi-agent post-review passed | pass |
