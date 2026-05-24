# Task Plan

## Active Task Snapshot
- Current task: `20260524-policy-auto-reviewer`
- User request: implement Policy-Auto Read-Only Reviewer so main Codex may start internal read-only subagents for high/release/external-system without per-start authorization, while preserving hard read-only and quantity limits.
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: modifies `AGENTS.md`, `workflow-details.md`, `code_review.md`, templates, validators, smoke checks, behavior evals, and eval cases.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| MA-A1 | Multi-agent capability must remain single-main-line, read-only, and conditional. | Workflow docs define `Multi-Agent Role Assessment` as role-aware isolated review, not a default worker system. | smoke |
| MA-A2 | Reviewer roles must support different perspectives without becoming a second state source. | Supported roles are documented; task/progress templates record challenge and disposition only. | smoke |
| MA-A3 | Reviewer start authority must be scoped and expiring. | Progress template records policy-auto/task/session authority, active task, run id, repo path, role scope, expiry, and grant source. | smoke |
| MA-A4 | Low/fast path and ordinary high tasks must not spawn excessive reviewers. | Validator rejects low unauthorized reviewer, authorized preferred limbo, missing disposition, and reviewer count over policy. | behavior eval |
| MA-A5 | Review packets must declare read-only reviewer policy. | Packet template and validator require `write_scope=none`, allowed read actions, prohibited write/deploy/push/secret actions, and no second state source. | behavior eval |
| MA-A6 | Review/audit authorization guard must not confuse normal implementation gates with review-only tasks. | Normal release implementation tasks containing `Isolated Reviewer Assessment` do not require `Review / Audit Boundary` unless user intent requests review/audit. | behavior eval |
| MA-A7 | Review/audit authorization guard must ignore stale historical task / contract / summary text. | Current implementation task is not blocked by old archived `## Task` / `## Goal` / `## Requirement Contract` sections or stale progress summary text that contain review/audit language. | behavior eval |
| MA-A8 | Internal read-only reviewers may use policy-auto for high/release/external-system. | `validate-reviewer-assessment.py` accepts policy-auto started reviewer and two role reviewers only for release+external-system. | behavior eval |
| MA-A9 | Policy-auto must not bypass external-model or write boundaries. | Validator rejects no-authorization excuses under policy-auto and rejects policy-auto external reviewer without standing opt-in. | behavior eval |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| MA-S1 | main Codex in high/release task | risk warrants independent challenge | assessment runs | main Codex remains owner; reviewer only produces findings | reviewer creates second plan | MA-A1 | docs/smoke | grep + smoke | PASS |
| MA-S2 | planning phase | requirements/security/QA perspective may help | role challenge is recorded | `Multi-Agent Planning Challenge` stores role, packet, verdict, disposition | challenge becomes second plan | MA-A2 | docs/smoke | grep + smoke | PASS |
| MA-S3 | policy-auto reviewer authority | active task/run/repo are known | internal read-only reviewer may start | authority expires on task/path/permission/session changes | policy-auto becomes global write permission | MA-A3 | docs/smoke | grep + smoke | PASS |
| MA-S4 | low task without authorization | reviewer is marked started | validator runs | validation fails | fast path gets hidden flow tax | MA-A4 | behavior eval | command | PASS |
| MA-S5 | unsafe reviewer packet | packet allows writes or progress edits | packet validator runs | validation fails | reviewer writes code or state | MA-A5 | behavior eval | command | PASS |
| MA-S6 | release implementation task | progress includes implementation evidence and isolated reviewer assessment | review authorization validator runs | validator does not treat the workflow assessment as review/audit intent | normal implementation blocked by review-only guard | MA-A6 | behavior eval | command | PASS |
| MA-S7 | current implementation task with stale history | old archived task / contract sections and progress summary mention review/audit | review authorization validator runs | validator ignores stale historical `## Task` / `## Goal` / `## Requirement Contract` sections and stale Summary | stale history blocks current task migration | MA-A7 | behavior eval | command | PASS |
| MA-S8 | release external-system with policy-auto | internal Codex reviewer is read-only and packet path exists | reviewer assessment validator runs | policy-auto started reviewer passes; two different roles pass only for release+external-system | hidden multi-agent flow tax | MA-A8 | behavior eval | command | PASS |
| MA-S9 | policy-auto boundary abuse | reviewer is external model without opt-in or uses no-authorization excuse | reviewer assessment validator runs | validation fails | policy-auto silently sends code to external model or skips reviewer | MA-A9 | behavior eval | command | PASS |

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
| MA-A8 policy-auto reviewer pass | MA-S8 | behavior eval | policy-auto started reviewer and release two-role fixtures | block | `.agent-state/runs/20260524-policy-auto-reviewer/outputs/python-behavior-evals.stdout` |
| MA-A9 policy-auto boundary failures | MA-S9 | behavior eval | no-authorization excuse and external reviewer without opt-in fixtures | block | `.agent-state/runs/20260524-policy-auto-reviewer/outputs/python-behavior-evals.stdout` |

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
