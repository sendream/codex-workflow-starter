# Task Plan

## Active Task Snapshot
- Current task: `20260521-workflow-overlay-boundary-kxslyy-recovery`
- User request: protect workflow overlay files from business Git delivery and prevent delivery cleanup from deleting the local workflow; fix the exposed kxslyy workflow state issue.
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack + kxslyy workflow sync
- Reason: changes workflow rules, validators, evals, ship-check guidance, and kxslyy local workflow state; no business source or deployment changes.

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| WO-A1 | Business delivery must not stage local workflow overlay files by default. | overlay validator rejects staged workflow files and staged workflow deletions. | source eval + kxslyy validator |
| WO-A2 | “Do not upload agent files” must not mean deleting local workflow files. | AGENTS/ship-check document `git rm --cached` / local exclude, not worktree deletion. | smoke + docs inspection |
| WO-A3 | kxslyy must retain a usable local workflow overlay after cleanup. | required overlay files exist and local exclude covers them. | kxslyy overlay validator |
| WO-A4 | kxslyy root three files must describe the current active task, not stale historical tasks. | active migration validator passes. | kxslyy active migration validator |
| WO-A5 | kxslyy workflow sync must remain executable after project-specific references are restored. | kxslyy smoke and workflow evals pass. | target smoke/eval |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| WO-S1 | release operator | local workflow overlay exists in a business repo | commit/push/delivery cleanup is prepared | workflow files are excluded from staging/package and remain in worktree | staged overlay file or staged overlay deletion blocks | WO-A1, WO-A2 | validator | behavior eval + target validator | pass |
| WO-S2 | new Codex/Gemini session | kxslyy workflow was previously cleaned up incorrectly | session reads project root | `AGENTS.md`, `.agents/`, refs, validators, and three files are present | missing overlay blocks further coding/deploy | WO-A3, WO-A4 | validator | target smoke + active migration | pass |
| WO-S3 | workflow maintainer | starter pack changes are synced into a project with project-specific refs | smoke/eval is run | generic workflow contract and project-specific knowledge both survive | starter overwrite erases project knowledge | WO-A5 | smoke/eval | target smoke/eval | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| WO-A1 overlay not staged | WO-S1 | command | source behavior eval + target overlay validator | block | pass |
| WO-A2 no local deletion during cleanup | WO-S1 | smoke/docs | AGENTS + ship-check + eval case | block | pass |
| WO-A3 kxslyy overlay intact | WO-S2 | command | `validate-workflow-overlay-boundary.py --staged-only --require-local-exclude` | block | pass |
| WO-A4 kxslyy active task consistent | WO-S2 | command | `validate-active-task-migration.py` | block | pass |
| WO-A5 synced workflow executable | WO-S3 | command | kxslyy `verify-workflow-smoke.sh` and `run-workflow-evals.sh` | block | pass |

## Negative Constraints
- Do not delete local workflow overlay files to “clean” business delivery.
- Do not stage `AGENTS.md`, `.agents/`, `.agent-state/`, three files, ignore files, or `code_review.md` in business source commits without explicit authorization.
- Do not overwrite project-specific `project-conventions.md` / `common-pitfalls.md` content when syncing starter-pack updates.
- Do not modify kxslyy business source code or deploy business artifacts.

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Start result: not-needed.
- Reason: workflow governance and project overlay recovery; no business code, deploy, auth, DB, or external-system write.
- Fallback: deterministic source and target validators.
