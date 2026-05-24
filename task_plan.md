# Task Plan

## Active Task Snapshot
- Current task: `20260524-multi-agent-role-assessment`
- User request: implement the approved optimization that makes multi-subagent support more useful while keeping a single main Codex owner.
- Current phase: validation complete after fish_asr sync false-positive fix.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: modifies `AGENTS.md`, `workflow-details.md`, `code_review.md`, templates, validators, smoke checks, behavior evals, and eval cases.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| MA-A1 | Multi-agent capability must remain single-main-line, read-only, and conditional. | Workflow docs define `Multi-Agent Role Assessment` as role-aware isolated review, not a default worker system. | smoke |
| MA-A2 | Reviewer roles must support different perspectives without becoming a second state source. | Supported roles are documented; task/progress templates record challenge and disposition only. | smoke |
| MA-A3 | Session reviewer authorization must be scoped and expiring. | Progress template records active task, run id, repo path, role scope, expiry, and grant source. | smoke |
| MA-A4 | Low/fast path and ordinary high tasks must not spawn excessive reviewers. | Validator rejects low unauthorized reviewer, authorized preferred limbo, missing disposition, and reviewer count over policy. | behavior eval |
| MA-A5 | Review packets must declare read-only reviewer policy. | Packet template and validator require `write_scope=none`, allowed read actions, prohibited write/deploy/push/secret actions, and no second state source. | behavior eval |
| MA-A6 | Review/audit authorization guard must not confuse normal implementation gates with review-only tasks. | Normal release implementation tasks containing `Isolated Reviewer Assessment` do not require `Review / Audit Boundary` unless user intent requests review/audit. | behavior eval |
| MA-A7 | Review/audit authorization guard must ignore stale historical task headings. | Current implementation task is not blocked by old archived `## Task` / `## Goal` sections that contain review/audit language. | behavior eval |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| MA-S1 | main Codex in high/release task | risk warrants independent challenge | assessment runs | main Codex remains owner; reviewer only produces findings | reviewer creates second plan | MA-A1 | docs/smoke | grep + smoke | PASS |
| MA-S2 | planning phase | requirements/security/QA perspective may help | role challenge is recorded | `Multi-Agent Planning Challenge` stores role, packet, verdict, disposition | challenge becomes second plan | MA-A2 | docs/smoke | grep + smoke | PASS |
| MA-S3 | user grants session reviewer authorization | active task/run/repo are known | reviewer may start | authorization expires on task/path/permission/session changes | session auth becomes global | MA-A3 | docs/smoke | grep + smoke | PASS |
| MA-S4 | low task without authorization | reviewer is marked started | validator runs | validation fails | fast path gets hidden flow tax | MA-A4 | behavior eval | command | PASS |
| MA-S5 | unsafe reviewer packet | packet allows writes or progress edits | packet validator runs | validation fails | reviewer writes code or state | MA-A5 | behavior eval | command | PASS |
| MA-S6 | release implementation task | progress includes implementation evidence and isolated reviewer assessment | review authorization validator runs | validator does not treat the workflow assessment as review/audit intent | normal implementation blocked by review-only guard | MA-A6 | behavior eval | command | PASS |
| MA-S7 | current implementation task with stale history | old archived task sections mention review/audit | review authorization validator runs | validator ignores stale historical `## Task` / `## Goal` sections | stale history blocks current task migration | MA-A7 | behavior eval | command | PASS |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| MA-A1 single-main-line | MA-S1 | smoke | base/full smoke content checks | block | `.agent-state/runs/20260524-multi-agent-role-assessment/outputs/base-smoke.stdout`, `full-smoke.stdout` |
| MA-A2 role challenge only | MA-S2 | smoke | task/progress templates and docs | block | `.agent-state/runs/20260524-multi-agent-role-assessment/outputs/base-smoke.stdout` |
| MA-A3 scoped authorization | MA-S3 | smoke | progress template assertions | block | `.agent-state/runs/20260524-multi-agent-role-assessment/outputs/base-smoke.stdout` |
| MA-A4 reviewer trigger limits | MA-S4 | behavior eval | reviewer assessment negative fixtures | block | `.agent-state/runs/20260524-multi-agent-role-assessment/outputs/python-behavior-evals.stdout` |
| MA-A5 reviewer packet policy | MA-S5 | behavior eval | packet policy negative fixture | block | `.agent-state/runs/20260524-multi-agent-role-assessment/outputs/python-behavior-evals.stdout` |
| MA-A6 review auth false positive | MA-S6 | behavior eval | implementation task with isolated reviewer assessment fixture | block | `.agent-state/runs/20260524-review-auth-false-positive/outputs/workflow-evals.stdout` |
| MA-A7 stale history false positive | MA-S7 | behavior eval | implementation task with stale historical review headings fixture | block | `.agent-state/runs/20260524-review-auth-false-positive/outputs/workflow-evals.stdout` |

## Negative Constraints
- Do not introduce a default multi-agent worker system.
- Do not let subagents write files, update three-file state, deploy, push, read secrets, or become implementation owners.
- Do not add runtime dependencies or connect Hermes/AutoGen/LangGraph as a workflow engine.
- Do not add flow tax to fast path / low tasks.

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message: “同意你的意见，开始优化。” and “Implement the plan.” |
| Allowed write scope | /home/lsy/code/codex-workflow starter-pack workflow docs, templates, validators, smoke/eval, root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow governance update; deterministic validators and smoke/eval cover the change, no business code or external-system release.
- Fallback: local smoke/eval validation.
