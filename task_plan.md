# Task Plan

## Active Task Snapshot
- Current task: `20260525-validator-map`
- User request: add a lightweight validator map as the next small structural optimization.
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: adds a workflow reference used to choose deterministic validators and updates smoke / root routing.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| VM-A1 | Add a canonical validator index without creating a new gate. | `.agents/references/validator-map.md` exists and explicitly says it is an index, not a new gate. | smoke |
| VM-A2 | The map must cover current high-value validators. | Map includes active migration, traceability, evidence/waiver, release source, reviewer assessment, role packet, review authorization, overlay, execution loop, knowledge promotion, local skills, dirty classifier, tooling router, smoke, and workflow evals. | smoke / grep |
| VM-A3 | Root routing should expose the map only when validator choice is unclear or workflow assets change. | `AGENTS.md` routes validator-selection questions to `validator-map.md` without making fast path run all validators. | smoke / grep |
| VM-A4 | Workflow details should reference the map as an index, not duplicate validator rules. | `workflow-details.md` points to `validator-map.md` inside tooling / validator selection wording. | smoke |
| VM-A5 | Base and full smoke should protect the new reference. | base/full `verify-workflow-smoke.sh` require the file and key entries. | base/full smoke |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| VM-S1 | main Codex is unsure which validator applies | high/release or workflow gate changed | reads validator map | chooses targeted validator instead of loading all details | runs all validators for fast path | VM-A1 | docs/smoke | grep | PASS |
| VM-S2 | workflow author edits reviewer/release/evidence gate | needs regression entry | checks validator map | finds corresponding validator and strict mode | validator list scattered across files | VM-A2 | docs/smoke | grep | PASS |
| VM-S3 | ordinary fast path task | no matching risk | sees map use rules | does not run full validator suite | validator map becomes default gate | VM-A3 | docs/smoke | grep | PASS |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| VM-A1 map exists and is index-only | VM-S1 | smoke | file exists and non-gate wording | block | `.agent-state/runs/20260525-validator-map/outputs/base-smoke.stdout` |
| VM-A2 validator coverage | VM-S2 | smoke | representative validators present | block | `.agent-state/runs/20260525-validator-map/outputs/base-smoke.stdout` |
| VM-A3 routed without fast-path tax | VM-S3 | smoke / grep | AGENTS says map is index and not all validators | block | `.agent-state/runs/20260525-validator-map/outputs/base-smoke.stdout` |
| VM-A4 workflow details link | VM-S1 | smoke | workflow-details references map | block | `.agent-state/runs/20260525-validator-map/outputs/base-smoke.stdout` |
| VM-A5 full profile protection | VM-S2 | full smoke | apply full profile then smoke | block | `.agent-state/runs/20260525-validator-map/outputs/full-smoke.stdout` |

## Negative Constraints
- Do not add a validator runner or new mandatory gate.
- Do not require fast path / low tasks to run validator suites.
- Do not duplicate full validator logic or failure criteria inside the map.
- Do not split `workflow-details.md`, `code_review.md`, or `ship-check` in this task.
- Do not modify business projects, Codex Home, or global templates.

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving validator-map optimization |
| Allowed write scope | `/home/lsy/code/codex-workflow` starter-pack workflow docs, smoke scripts, root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow documentation/index change with deterministic smoke/eval coverage; no business code, deploy, DB, auth, or release artifact.
- Fallback: local smoke / eval checks.
