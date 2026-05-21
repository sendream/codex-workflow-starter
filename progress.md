# Progress

## Current Status
- Active task id: `20260521-workflow-overlay-boundary-kxslyy-recovery`
- Task: local workflow overlay boundary + kxslyy workflow recovery.
- Status: completed.
- Current phase: verified.
- Last updated: 2026-05-21.

> Active task hard rule: `task_plan.md`、`progress.md`、`findings.md` 的 active task id 必须一致；不一致时不得继续 coding、deploy 或 ship-check。

## Workflow Trace
| step | status | evidence |
|---|---|---|
| project-context | used | starter-pack and kxslyy workflow state inspected |
| planning-with-files | manual | root three files updated |
| code_review | local-checklist | deterministic source and target validators |
| isolated_reviewer | assessment-only | no business code/deploy change |

## Changed Files Manifest
| category | files / source | status | notes |
|---|---|---|---|
| overlay validator | `starter-pack/project/.agents/scripts/validate-workflow-overlay-boundary.py` | added | blocks staged workflow overlay files/deletions and checks local exclude coverage |
| routing / ship-check | `starter-pack/project/AGENTS.md`, `ship-check/SKILL.md` | modified | delivery cleanup must exclude, not delete, local workflow overlay |
| eval / smoke | `case-43-workflow-overlay-boundary.md`, `run_behavior_evals.py`, `run-workflow-evals.sh`, `verify-workflow-smoke.sh` | modified/added | deterministic regression for overlay boundary |
| docs / contract | `starter-pack/README.md`, `codex_multi_project_final_total_v5.md`, `verify-starter-pack-contract.sh` | modified | documents workflow overlay boundary |
| kxslyy sync | `/mnt/c/users/admin/desktop/kaifa/kxslpt/kxslyy` workflow overlay, three files, refs | updated | local overlay restored, root active task fixed, project refs preserved |

## Validation
| check | result | command | exit code | artifact / log |
|---|---|---|---|---|
| source workflow evals | pass | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | 0 | `Workflow evals passed` |
| source workflow smoke | pass | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | 0 | `Smoke passed` |
| starter contract | pass | `bash starter-pack/scripts/verify-starter-pack-contract.sh` | 0 | `Starter pack contract passed` |
| source diff whitespace | pass | `git diff --check` | 0 | no output |
| kxslyy overlay boundary | pass | `python3 .agents/scripts/validate-workflow-overlay-boundary.py --root . --staged-only --require-local-exclude --format json` | 0 | no staged overlay, local exclude complete |
| kxslyy active migration | pass | `python3 .agents/scripts/validate-active-task-migration.py --root . --task-plan task_plan.md --progress progress.md --findings findings.md --format json` | 0 | active task consistent |
| kxslyy evidence / waivers | pass | `python3 .agents/scripts/validate-evidence-waivers.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | 0 | ledger rows 5, waiver rows 1 |
| kxslyy staged dirty classifier | pass | `python3 .agents/scripts/classify-worktree-dirty.py --root . --staged-only --fail-on-risk --format json` | 0 | staged risk counts zero |
| kxslyy workflow evals | pass | `sh .agents/scripts/run-workflow-evals.sh` | 0 | `Workflow evals passed` |
| kxslyy workflow smoke | pass | `bash .agents/scripts/verify-workflow-smoke.sh` | 0 | `Smoke passed` |

## Final Evidence Ledger
| acceptance id | scenario_id | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|
| WO-A1 overlay not staged | WO-S1 | PASS | source behavior eval + kxslyy overlay validator | PASS | terminal output | staged overlay files and staged deletions are blocked |
| WO-A2 no local deletion during cleanup | WO-S1 | PASS | AGENTS / ship-check / eval case / smoke | PASS | source files | cleanup guidance uses exclude or `git rm --cached`, not deletion |
| WO-A3 kxslyy overlay intact | WO-S2 | PASS | kxslyy overlay validator | PASS | terminal output | local exclude covers workflow overlay |
| WO-A4 kxslyy active task consistent | WO-S2 | PASS | kxslyy active migration validator | PASS | terminal output | current active task id is consistent |
| WO-A5 synced workflow executable | WO-S3 | PASS | kxslyy smoke + workflow evals | PASS | terminal output | project-specific refs and generic contract both pass |

## Verification Waivers
| check | reason | substitute evidence | allowed to ship | owner / follow-up |
|---|---|---|---|---|
| none | not-needed | not-needed | no | not-needed |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high workflow governance update; no business code, deployment, auth, DB, or release artifact write |
| Authorization scope | none |
| Start required | no |
| Start result | not-needed |
| Fallback | deterministic source and target validators |

## Handoff
- Current task completed.
- kxslyy business source was not modified or deployed; only local workflow overlay, three files, and project workflow references were restored/updated.
- Remaining risk: kxslyy still has a large historical worktree; future commit/push must keep using staged-only dirty classifier and overlay validator.
