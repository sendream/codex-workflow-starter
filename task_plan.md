# Task Plan

## Active Task Snapshot
- Active task id: `20260627-skill-evolution-management-plan`
- Current task: document the workflow's skill evolution / skill management design and optimization plan; source updates have been submitted.
- User request: write the skill workflow and optimization plan as an MD technical plan, then submit it.
- Current phase: submitted.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Adds a workflow design document and updates source repo task state; no runtime starter-pack behavior change. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Capture the current skill evolution / skill management workflow and its optimization direction. | New docs file explains current baseline, research inputs, target loop, boundaries, and roadmap. | file inspection |
| R2 | Keep the plan non-runtime and avoid authorizing automatic skill self-modification. | Document marks runtime authority as none and forbids automatic write/install/promote/globalize. | file inspection |
| R3 | Commit and push the documentation update. | Git commit exists on current branch and is pushed to upstream. | git status / git log |

## Scope
- In scope:
  - `docs/skill-evolution-management-plan.md`
  - root `task_plan.md`
  - root `findings.md`
  - root `progress.md`
- Out of scope:
  - starter-pack runtime rule changes
  - skill script implementation
  - external skill installation
  - business project sync
  - global Codex Home changes
  - automatic skill creation / update / promotion

## Negative Constraints
- Do not turn the design into a runner or second state source.
- Do not authorize automatic skill self-update, automatic install, or automatic global promotion.
- Do not copy third-party skill content into the starter pack.
- Do not write business project facts, hosts, accounts, or deployment details into the plan.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | document inspection | `docs/skill-evolution-management-plan.md` | pass |
| R2 | document inspection | runtime authority / negative controls in plan | pass |
| R3 | git verification | `git status --short`, `git log -1`, `git push` | pass |
