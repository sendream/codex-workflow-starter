# Task Plan

## Active Task Snapshot
- Active task id: `20260701-agent-view-debugging-hardening`
- Current task: fold agent-view / trajectory debugging into existing Workflow Trace and forbid root-level debug state files.
- User request: implement the approved workflow optimization after research and multi-agent review, keeping the fixed repair process and avoiding negative flow tax.
- Current phase: ready_to_submit.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes starter-pack workflow references, templates, validator behavior, eval fixture, smoke, README, and root three files; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Agent-view debugging must reuse existing Workflow Trace / Run Evidence / Trace-to-Eval surfaces. | Canonical docs and templates explain compact notes format without adding a packet, runner, memory, or second state source. | smoke; docs review |
| R2 | Root-level agent-view debug artifacts must be rejected. | `validate-workflow-trace-consistency.py` rejects root `agent-view-debug.json` / debug packet files. | behavior eval |
| R3 | Ordinary fast / low / standard tasks must not pay new flow tax. | Trigger wording limits this to high/release/external-system, replay/audit, workflow-source changes, repeated tool misuse/failure-loop, or explicit request. | docs review |
| R4 | Real workflow misses must enter the existing feedback loop. | `workflow-details.md` directs true misses to `Trace-to-Eval Intake` with epoch / attribution, not automatic eval generation. | docs review |
| R5 | Regression coverage must guard the new boundary. | Case 48, behavior eval, smoke, and workflow eval cover root agent-view debug rejection and notes convention. | behavior eval; smoke; workflow eval |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-workflow-trace-consistency.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/progress.core.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/evals/case-48-workflow-trace-consistency.md`
  - `starter-pack/README.md`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - budget accounting / token-cost enforcement
  - workflow runner / dynamic runtime
  - new agent-view packet template or validator
  - live LLM eval in default CI
  - business project sync
  - global Codex Home changes

## Negative Constraints
- Do not create root `agent-view-debug.json`, `agent-debug-packet.md`, `workflow_trace.json`, `workflow-plan.json`, `workflow-run.json`, memory DB, vector DB, or second state source.
- Do not add a default dynamic workflow runner, reviewer runner, or loop engine.
- Do not force ordinary fast / low / standard tasks to fill agent-view fields.
- Do not store raw chat history, raw logs, HAR, secrets, account data, production data, or large tool output in three files.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | smoke / docs review | `verify-workflow-smoke.sh` checks docs/template markers | pass |
| R2 | behavior eval | root `agent-view-debug.json` fixture fails | pass |
| R3 | docs review | trigger boundary in `workflow-details.md` | pass |
| R4 | docs review | Trace-to-Eval Intake linkage in `workflow-details.md` | pass |
| R5 | syntax + behavior eval + workflow eval | py_compile; behavior eval; run-workflow-evals; self-check | pass |
