# Task Plan

## Active Task Snapshot
- Current task: `20260530-reviewer-start-authority-hardening`
- User request: optimize the workflow so multi-agent reviewer startup is useful, bounded, auditable, and does not increase ordinary standard task flow tax.
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: changes project workflow templates, reviewer validators, behavior evals, review guidance, and delivery guidance.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| RSH-A1 | Make reviewer startup authority deterministic. | `validate-reviewer-assessment.py` checks policy-auto/task/session/external-standing authority, active reviewer paths, max reviewers, external reviewer boundaries, and packet validator evidence. | behavior eval / smoke |
| RSH-A2 | Keep external model reviewers outside internal policy-auto. | External Gemini / Claude / third-party reviewers cannot be started with plain `policy-auto`; they require standing opt-in or explicit task/session authorization. | behavior eval |
| RSH-A3 | Harden role-review packets. | Strict high/release packet validation rejects large raw files and validates optional `role-review-result.json`. | behavior eval |
| RSH-A4 | Reduce standard task flow tax. | Behavior / Example Contract and ship-check wording no longer drag ordinary standard behavior changes into heavy scenario / ledger work. | smoke / grep |

## Clarification Check
| item | value |
|---|---|
| Requirement clarity | clear |
| Blocking questions asked | not-needed |
| Options provided | not-needed |
| Recommended defaults marked | not-needed |
| User answers captured | yes |
| Assumptions accepted | yes |
| Impact on scope / acceptance | user approved the recommended optimization plan |

## Scope
- In scope: starter-pack project AGENTS, workflow-details, progress/task templates, role-review packet template, reviewer validators, behavior evals, ship-check, code_review, README, smoke scripts, root three files.
- Out of scope: business repositories, Codex Home, deployment targets, plugin installs, external model configuration, release artifacts, branch/worktree creation, commit/push.

## Scope Control
| item | value |
|---|---|
| Modifiable files / areas | `/home/lsy/code/codex-workflow` starter-pack workflow files and root three files |
| Protected files / areas | business repositories, `/mnt/d/WSL/codex-home`, generated artifacts, deploy packages, Git history |
| Expected source file count | 10-15 workflow/template/script files |
| Expected module count | 3 |
| Pause trigger | not-needed |
| Split decision | continue-with-reason |
| Reason / mitigation | this is one coherent workflow hardening pass; deterministic smoke/eval cover the affected validators and templates |

## Negative Constraints
- Do not introduce a multi-agent runtime or default agent team.
- Do not allow subagents to write code, edit three files, deploy, push, access secrets, or create a second state source.
- Do not make ordinary standard tasks run full release/reviewer gates.
- Do not make external model reviewer equivalent to internal Codex policy-auto.
- Do not modify business projects or Codex Home in this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| RSH-S1 | main Codex starts internal read-only reviewer | high/release assessment is preferred and packet is valid | reviewer starts or is unavailable | progress records authority, packet validator evidence, start result, and Role Review Summary disposition | no packet validator evidence | RSH-A1 | behavior eval | command | pass |
| RSH-S2 | main Codex considers external reviewer | reviewer tool is Gemini / Claude / third-party | assessment uses policy-auto | validator rejects and requires standing opt-in / explicit authorization | external model sees packet without opt-in | RSH-A2 | behavior eval | command | pass |
| RSH-S3 | high/release packet contains raw large log | packet validator runs strict mode | large file is present | validator fails unless summarized outside packet | token-heavy raw logs enter reviewer context | RSH-A3 | behavior eval | command | pass |
| RSH-S4 | ordinary standard work changes behavior slightly | planning / ship-check reads workflow | no field contract / boundary ambiguity exists | Behavior Scenarios and full ledger are not default required | standard becomes release-lite | RSH-A4 | smoke | grep | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| RSH-A1 reviewer authority | RSH-S1 | behavior eval | reviewer assessment validator accepts valid starts and rejects missing/invalid paths | block | pass: `python3 starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` |
| RSH-A2 external model boundary | RSH-S2 | behavior eval | policy-auto external reviewer rejection remains covered | block | pass: behavior eval |
| RSH-A3 packet hardening | RSH-S3 | behavior eval | strict packet rejects large raw files and invalid role result | block | pass: behavior eval |
| RSH-A4 flow-tax reduction | RSH-S4 | smoke | AGENTS / templates / skills / ship-check contain narrowed triggers | block | pass: base and full smoke |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving optimization |
| Allowed write scope | `/home/lsy/code/codex-workflow` workflow/starter-pack files and root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: high workflow governance edit with deterministic validator/eval/smoke coverage; no release artifact, production system, auth/DB, or business code write.
- Fallback: local smoke / behavior eval / full profile smoke.
