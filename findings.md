# Findings

## Active Task
- Active task id: `20260617-bounded-next-step-loop`
- Status: submitted

## Context
- Source: user agreed to implement the lightweight loop repair plan and allowed multi-agent use.
- Boundary: workflow source repo only; no business project sync, global Codex Home change, runner, automation, root workflow JSON, or second state source.
- Pre-existing worktree note: prior closeout/archive/manifest hardening edits remain in the worktree and are not reverted by this task.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Existing workflow had Next Action, Failure Loop, Execution Loop Health, Workflow Trace, and Harness Repair Protocol, but no explicit contract for user-approved continuation loops. | S2 | accepted / fixing | multi-agent research + local file inspection |
| F2 | Treating "continue" as open-ended authorization could cause scope drift, review-only write-through, or release/deploy/push overreach. | S2 | accepted / mitigated by Bounded Next-Step Loop authority and stop conditions | risk-review agent |
| F3 | Adding a runner, hook loop, root JSON, or mandatory loop table would create flow tax and second-state risk. | S2 | accepted / mitigated by no-runner boundary and optional triggered section | workflow-fit agent |
| F4 | Validator coverage should be deterministic and only active when guided-loop is explicitly enabled. | S2 | accepted / fixing | behavior eval plan |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add Bounded Next-Step Loop to `workflow-details.md` and optional `progress.md` section. | Gives Codex a concrete continuation contract without inventing a runner. |
| D2 | Keep root `AGENTS.md` thin with one guardrail sentence. | Prevents root prompt bloat while preserving the hard boundary. |
| D3 | Enforce active loop rows in `validate-task-closeout.py`, not a new validator. | Reuses existing closeout path and keeps absent/off loop sections free. |
| D4 | Add positive/negative/boundary behavior evals. | Prevents overfitting to one happy path and blocks self-authorization / unbounded loops. |
| D5 | Do not modify global, full hooks, business projects, or automations in this task. | Keeps change repo-local and avoids runtime expansion. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `workflow-details.md` | promote | updates | updated | F1-F3 | high | continuation / loop rules change | Adds durable bounded continuation rules. |
| `progress.md template` | promote | updates | updated | F1,F2 | high | task handoff template changes | Provides optional visible loop contract. |
| `validate-task-closeout.py` + behavior eval | promote | updates | updated | F4 | high | closeout validator changes | Makes guided-loop boundaries testable. |

## Real Task Feedback Loop
| signal | decision | target | attribution_type | source evidence | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline | eval guard | candidate artifact | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| workflow-friction | eval-candidate | behavior eval | routing-gap | repeated development loops where user says continue | Codex should continue only within bounded, verified next steps | existing rules were distributed across handoff guidance and failure-loop guidance but not a single continuation contract | current | bounded-next-step-loop | 2026-06-17 | current task | current workflow-source maintenance | positive fixture + negative fixture + failure oracle | behavior eval fixtures | no runner or second state source added |

## Reboot Facts
- Active task `20260617-bounded-next-step-loop` is submitted after local validation.
- Scope is workflow source repo only.
- Bounded Next-Step Loop must remain optional / triggered-only and cannot authorize release, deploy, push, DB write, external-write, secrets access, or second state.
- Validation has passed for syntax, workflow evals, base smoke, active migration, task closeout, and whitespace checks.
- Independent read-only review completed with Conditional Pass and no S1/S2 findings; S3 findings were accepted and fixed.
- Next action: no further workflow-source action; task closed.
