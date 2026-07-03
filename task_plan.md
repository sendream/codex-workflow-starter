# Task Plan

## Active Task Snapshot
- Active task id: `20260703-harness-components-p0`
- Current task: implement the narrowed HarnessX component-decoupling P0 slice after third-party feedback and local/multi-agent review.
- User request: proceed with the recommended next step.
- Current phase: validated.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes starter-pack references, eval docs, smoke/eval checks, and a report-only benchmark catalog validator; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | HarnessX component decoupling must land as a lightweight static index, not a runtime. | `harness-components.md` is reference-only and explicitly not a gate, runner, state source, validator, or delivery approval. | smoke; file review |
| R2 | P0 component registry must be narrow and include `flow-tax`. | Initial registry uses high-value component IDs and includes `flow-tax` without copying full trigger/routing rules. | smoke; registry file |
| R3 | Stale assumptions must be attributable to components. | Harness Stale-Assumption Register includes `component_id` and remains reference-only. | smoke |
| R4 | Public/advisory benchmarks must not masquerade as held-out evidence. | Benchmark report rejects external advisory entries claiming held-out status. | behavior eval |
| R5 | Existing default task templates must not gain new component-attribution tax. | No change to `progress.core.md`; workflow-source attribution remains P1 appendix-only in the design plan. | diff review |
| R6 | Required eval coverage must know about case-60. | `run-workflow-evals.sh` requires `case-60-harness-component-registry.md`. | workflow evals |
| R7 | Component/report mappings must remain truthful. | `release-provenance` is present in `workflow-value-report.py` before the registry points at that report, and live eval assumptions are not attributed to campaign artifacts. | file review; behavior eval |

## Scope
- In scope:
  - `docs/harnessx-component-decoupling-plan.md` P0 narrowing
  - new `starter-pack/project/.agents/references/harness-components.md`
  - stale-assumption `component_id` attribution
  - public benchmark / held-out boundary rule
  - case-60 eval doc
  - smoke / behavior / workflow eval coverage
  - root three-file sync
- Out of scope:
  - HarnessX runtime, AEGIS evolver, replay buffer, training bridge, dynamic registry, or live LLM eval
  - changing default `progress.core.md` or business task templates
  - business project sync
  - global Codex Home changes

## Negative Constraints
- Do not create root `component-registry.json`, `workflow-state.json`, or `change-manifest.json`.
- Do not let the registry authorize deploy, push, reviewer startup, plugin/MCP enablement, external writes, DB writes, secrets, hooks, or workflow state changes.
- Do not make public benchmarks, smoke, or visible behavior fixtures into held-out evidence.
- Do not revert unrelated dirty worktree changes.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | smoke + file review | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | pass |
| R2 | smoke | registry boundary and component ID checks | pass |
| R3 | smoke | stale-assumption `component_id` check | pass |
| R4 | RED/GREEN behavior eval | `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`; optional P2 behavior eval | pass |
| R5 | diff review | `git diff -- docs/... starter-pack/project/.agents/...` | pass |
| R6 | full eval | `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | pass |
| R7 | post-review fix + syntax/behavior | `workflow-value-report.py` static ID alignment; behavior eval remains green | pass |
