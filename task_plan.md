# Task Plan

## Active Task Snapshot
- Active task id: `20260703-harness-components-p1-p2`
- Current task: finish the lightweight P1/P2 HarnessX component-decoupling follow-up without introducing a runtime or second state source.
- User request: continue and complete P1/P2.
- Current phase: validated.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes starter-pack workflow references, templates, report-only scripts, eval docs, and smoke/behavior coverage. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Add workflow-source component attribution without increasing ordinary task template tax. | A separate appendix template exists; `progress.core.md` is not extended with component-attribution columns. | smoke; diff review |
| R2 | Let workflow value reports optionally read the component registry. | `workflow-value-report.py --component-registry .agents/references/harness-components.md` parses registry metadata, stays report-only, and fails closed on unsafe or malformed registry input. | behavior eval |
| R3 | Define a private held-out manifest boundary. | A metadata-only held-out manifest schema/report exists, rejects public/advisory suites and answer leakage, and does not run live eval or become CI/default gate. | behavior eval; smoke |
| R4 | Keep public benchmarks/advisory catalogs separate from held-out proof. | Public/advisory benchmark reports cannot be represented as held-out manifests or delivery evidence. | behavior eval |
| R5 | Keep P2 component evolution experimental only. | Docs describe HarnessX-style component evolution as explicit experiment metadata/reporting only, not automatic evolver, variant router, replay buffer, training bridge, or live LLM default. | docs review; smoke |

## Scope
- In scope:
  - workflow-source attribution appendix template
  - optional component-registry read mode for `workflow-value-report.py`
  - held-out manifest metadata report/validator
  - static behavior eval fixtures for registry and held-out boundaries
  - docs and validator-map updates
  - root three-file sync
- Out of scope:
  - HarnessX runtime, AEGIS evolver, automatic variant routing, replay buffer, model training bridge
  - live LLM eval, external benchmark execution, or default CI benchmark run
  - root `workflow-state.json`, root `component-registry.json`, root `change-manifest.json`
  - business project sync or global Codex Home changes

## Negative Constraints
- Do not make the component registry a source of truth, gate, runner, or authorization surface.
- Do not store held-out answers, expected outputs, private samples, raw logs, secrets, account data, production data, or benchmark credentials in starter-pack templates.
- Do not let public benchmarks, visible fixtures, smoke, or advisory catalogs count as held-out evidence.
- Do not add new dependencies.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | RED/GREEN smoke and file review | `workflow-source-change-attribution.md`; `verify-workflow-smoke.sh` | pass |
| R2 | RED/GREEN behavior eval | `workflow-value-report.py --component-registry`; optional P2 behavior eval | pass |
| R3 | RED/GREEN behavior eval | `held-out-manifest-report.py`; held-out manifest fixtures | pass |
| R4 | behavior eval | default held-out advisory negative fixture + held-out report public-source fixture | pass |
| R5 | docs/smoke | `docs/harnessx-component-decoupling-plan.md`; smoke default-path exclusions | pass |
