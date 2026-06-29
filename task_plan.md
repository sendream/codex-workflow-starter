# Task Plan

## Active Task Snapshot
- Active task id: `20260629-agents-thin-root-hardening`
- Current task: implement the approved `AGENTS.md` thin-root optimization and routing smoke hardening.
- User request: optimize after multi-agent / best-practice review, following the fixed repair flow and using subagent review where useful.
- Current phase: validated.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | standard |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes canonical starter-pack routing instructions, workflow details, smoke checks, and root task state; no business project or global Codex Home changes. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Reduce default `starter-pack/project/AGENTS.md` context load while preserving top-level authority. | Project AGENTS stays under the 28 KiB thin-root budget and still contains gate IDs / routing anchors for Structural Index, Role Reviewer, Release Source, Policy-Auto, and no-auto-index. | smoke / byte check |
| R2 | Move detailed Push Gate execution rules out of project AGENTS without weakening blockers. | `workflow-details.md` owns dirty classifier, Red-team, tooling gaps, runtime data, waiver, and post-submit closeout details. | smoke / review |
| R3 | Add deterministic guardrails against root-rule drift. | `verify-workflow-smoke.sh` fails if project AGENTS exceeds the thin-root budget or loses key routing anchors. | smoke |
| R4 | Preserve prior unsubmitted skill/plugin governance work. | Existing unsubmitted files are not reverted; new changes are additive and tracked separately in `progress.md`. | git diff / status |
| R5 | Commit, push, and sync the latest workflow to known local business projects. | Source repo is pushed; known local business project workflow overlays are updated with full profile and audited. | git / sync audit |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - global Codex Home changes
  - full profile hook deployment to this source repo
  - changing Role Reviewer, CodeGraph, Release Source, or skill governance semantics beyond routing / documentation placement

## Negative Constraints
- Do not remove top-level trigger conditions, gate IDs, or authorization boundaries from project AGENTS.
- Do not turn `workflow-details.md` into a second state source or runtime runner.
- Do not weaken Review / Audit Read-Only Boundary, Policy-Auto limits, Release Artifact Source Gate, Structural Index no-auto-index, Push Gate blockers, or sensitive operation rules.
- Do not revert previous unsubmitted skill/plugin governance changes.

## Verification Matrix
| acceptance | verification method | command / evidence | status |
|---|---|---|---|
| R1 | byte / smoke | `wc -c starter-pack/project/AGENTS.md`; `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | pass |
| R2 | deterministic smoke + review | smoke anchors for workflow details and post-review | pass |
| R3 | smoke | `verify-workflow-smoke.sh` new AGENTS routing assertions | pass |
| R4 | diff review | `git status --short`; scoped diff review | pass |
| R5 | push + sync audit | `git push origin main`; `apply-starter-pack.sh --profile full --merge-hooks --overwrite`; sync audit script | pass |
