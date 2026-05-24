# Task Plan

## Active Task Snapshot
- Current task: `20260525-agent-brief-policy-auto`
- User request: adopt Agent Brief as a P0 prerequisite for Policy-Auto Read-Only Reviewer startup.
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: changes reviewer packet contract, validators, smoke checks, behavior evals, docs, and root three-file state.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| AB-A1 | Policy-Auto reviewer startup must require a bounded task contract. | `role-review-packet.md` includes `Agent Brief` with role, task class, goal, context, ownership, output format, and stop condition. | smoke / behavior eval |
| AB-A2 | Agent Brief must not duplicate Reviewer Policy permissions. | Docs distinguish Agent Brief as task contract, Reviewer Policy as permission contract, Output Contract as finding format. | smoke / grep |
| AB-A3 | High/release strict packet validation must reject invalid Agent Briefs. | Validator rejects missing brief, vague/missing stop condition, scoped ownership, scoped implementation, and missing evidence-level output format. | behavior eval |
| AB-A4 | Light reviewer packets must remain lightweight. | Non-strict light packet without Review Evidence Index / Agent Brief still passes. | behavior eval |
| AB-A5 | Policy-Auto invalid packet paths must have deterministic fallback wording. | Assessment validator accepts `packet-invalid` / `brief-invalid` as explicit unavailable paths with concrete packet and fallback. | behavior eval / syntax |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| AB-S1 | main Codex starts policy-auto reviewer | high/release packet is prepared | packet validator runs strict | valid Agent Brief is required before start | missing brief starts reviewer | AB-A1 | validator | behavior eval | PASS |
| AB-S2 | child reviewer receives packet | brief and policy both exist | reviewer reads packet | brief states task and stop condition; policy states read-only permissions | brief grants write power | AB-A2 | docs/smoke | grep | PASS |
| AB-S3 | invalid brief | stop condition is `finish review` or ownership is scoped writer | strict validator runs | validation fails | token sink / second state owner | AB-A3 | validator | behavior eval | PASS |
| AB-S4 | light reviewer packet | low/standard light packet omits strict tables | non-strict validator runs | validation passes | fast path gets high-risk packet tax | AB-A4 | validator | behavior eval | PASS |
| AB-S5 | policy-auto packet is invalid | assessment records `brief-invalid` / `packet-invalid` | assessment validator runs | fallback is explicit, not silent skip | invalid packet hidden as not-authorized | AB-A5 | validator | behavior eval | PASS |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| AB-A1 Agent Brief required | AB-S1 | behavior eval | strict valid/missing brief fixtures | block | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` |
| AB-A2 contract separation | AB-S2 | smoke | template/docs contain Agent Brief and Reviewer Policy separation | block | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/base-smoke.stdout`, `full-smoke.stdout` |
| AB-A3 invalid brief rejection | AB-S3 | behavior eval | invalid brief fixture matrix | block | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` |
| AB-A4 light packet compatibility | AB-S4 | behavior eval | light packet non-strict pass | block | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/python-behavior-evals.stdout` |
| AB-A5 explicit invalid fallback | AB-S5 | syntax / behavior eval | assessment validator supports packet/brief invalid states | block | `.agent-state/runs/20260525-agent-brief-policy-auto/outputs/py-compile.stdout`, `python-behavior-evals.stdout` |

## Negative Constraints
- Do not introduce implementation-worker support.
- Do not make subagents write files, update three-file state, deploy, push, read secrets, or become task owners.
- Do not make external model reviewers policy-auto by default.
- Do not make light reviewer packets carry high/release evidence tax.
- Do not add runtime dependencies.

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving this optimization and `Implement the plan` |
| Allowed write scope | /home/lsy/code/codex-workflow starter-pack workflow docs, templates, validators, smoke/eval, root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow governance update covered by deterministic validators and smoke/eval; no business code, deploy, DB, auth, or release artifact.
- Fallback: local validator / smoke / eval checks.
