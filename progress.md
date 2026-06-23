# Progress

## Current Status
- Active task id: `20260623-workflow-dryness-template-cleanup`
- Lifecycle state: submitted

| item | value |
|---|---|
| active_task_id | `20260623-workflow-dryness-template-cleanup` |
| phase | post-submit-closeout |
| status | submitted-and-synced |
| active_slice_id | `canonical-docs-and-template-dryness` |
| rollover_state | not-needed |
| rollover_target | not-needed |
| last_updated | 2026-06-23 |
| summary | Consolidated duplicated workflow rules, lowered default template visibility, downgraded historical design docs, and fixed post-sync hooks merge preservation. |
| Task closeout status | submitted |
| Archive status | not-needed-yet |
| Next Action | none; closeout complete and known business projects synced |

## Workflow Trace
| step | status | evidence | notes |
|---|---|---|---|
| multi_agent_precheck | pass | read-only subagent review summaries in findings | three advisory reviewers agreed cleanup is needed; no runtime or second state source recommended |
| implementation | pass | git diff | docs, reviewer rules, templates, release validator/parser, and smoke/eval boundaries updated |
| validation | pass | `/tmp/workflow-smoke.out`, `/tmp/workflow-evals.out`, `/tmp/workflow-self-check.out` | smoke/evals/self-check pass after root state sync |
| post_sync_review | fixed | sync reviewer finding F11 + `/tmp/workflow-evals-hooks-preserve.out` | hooks copy-before-merge preservation gap fixed and covered by behavior eval |
| submit_and_sync | pass | commits `f4ac2a3`, `d3ffa11`; `/tmp/workflow-sync2-*.log`; `/tmp/workflow-sync2-audit-*.log`; multi-agent sync review | latest starter workflow pushed and synced to 7 known business projects |

## Source Roots / Repos Touched
| root_id | repo_id | vcs_root | source_root | status | dirty_status | commit_or_ref | evidence_manifest | notes |
|---|---|---|---|---|---|---|---|---|
| workflow-source | codex-workflow-starter | `.` | `.` | touched | clean-after-submit | `d3ffa11` | `/tmp/workflow-self-check-hooks-preserve.out` | workflow source repo only |
| business-sync | known-business-projects | multiple | workflow overlay paths | touched | clean-overlay-after-sync | synced-from-`d3ffa11` | `/tmp/workflow-sync2-*.log`; `/tmp/workflow-sync2-audit-*.log` | 7 project sync, no business code verification claimed |

## Changed Files Manifest
| path | type | reason |
|---|---|---|
| root `task_plan.md` / `findings.md` / `progress.md` | modified | switch active task and record cleanup plan / validation evidence |
| `codex_multi_project_final_total_v5.md` | modified | remove stale embedded runtime snippets and replace with canonical index |
| `starter-pack/project/AGENTS.md` | modified | compress reviewer routing details while preserving top-level authority |
| `starter-pack/project/.agents/references/workflow-details.md` | modified | make Role Reviewer / Policy-Auto details the execution authority |
| `starter-pack/project/code_review.md` | modified | remove duplicated reviewer startup mechanics and reference workflow-details |
| `starter-pack/project/.agents/skills/ship-check/SKILL.md` | modified | split inputs by core/high-risk/release and reduce default feature-index tax |
| `starter-pack/project/.agents/templates/*.core.md` + appendices | added | provide core-first templates and triggered appendix snippets |
| `starter-pack/project/.agents/templates/task_plan.md` / `findings.md` / `progress.md` | modified | mark full templates compatibility-only and point to core path |
| docs / eval follow-up files | modified | downgrade historical plans and record parser/eval follow-up boundaries |
| `starter-pack/scripts/apply-starter-pack.sh` | modified | prevent `.codex/hooks.json` from being copy-overwritten before `--merge-hooks` can preserve existing custom hooks |
| `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | modified | add regression proving full-profile hooks merge preserves existing custom hooks |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message approving cleanup implementation |
| Allowed write scope | workflow source repo files listed in Changed Files Manifest |
| Prohibited actions | business-code-write / deploy / push / external-write / default runtime creation |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer
| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | high workflow-source cleanup task; user explicitly authorized multi-agent precheck; no formal role-review packet needed because this is not release/external-system and the subagents were advisory precheck explorers, not formal Role Reviewers |
| Authorization scope | task |
| Authorization source | user message |
| Start required | no |
| Runtime policy status | not-needed |
| Start result | not-needed |
| Reviewer tool | not-started-as-formal-role-reviewer |
| Model policy | inherit-main |
| Reasoning effort | high |
| Timeout policy | bounded precheck |
| Runtime-enforced budget | not-needed |
| Input package | prompt-scoped read-only tasks |
| Packet validator status | not-needed |
| Review focus | docs / templates / scripts |
| Verdict | assessment-only / advisory precheck accepted |
| Disposition | accepted |
| Fallback | local implementation and validation |

## Role Review Summary
| role | trigger | packet | verdict | evidence_level | disposition |
|---|---|---|---|---|---|
| assessment-only | high workflow-source cleanup | not-needed | no formal packet-based Role Reviewer started; advisory precheck recorded in findings | direct | accepted |

## Validation
| command | exit_code | result | artifact |
|---|---:|---|---|
| `python3 -m py_compile starter-pack/project/.agents/scripts/validate-release-artifact-source.py starter-pack/project/.agents/evals/behavior/run_behavior_evals.py` | 0 | pass | local terminal output |
| `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh && git diff --check` | 0 | pass | local terminal output |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | `/tmp/workflow-evals.out` |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | pass | `/tmp/workflow-smoke.out` |
| `python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --format json` | 0 | pass | local terminal output |
| `starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass | `/tmp/workflow-self-check.out` |
| `python3 -m py_compile starter-pack/project/.agents/evals/behavior/run_behavior_evals.py && bash -n starter-pack/scripts/apply-starter-pack.sh && git diff --check` | 0 | pass | local terminal output |
| `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | 0 | pass | `/tmp/workflow-evals-hooks-preserve.out` |
| `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | 0 | pass | `/tmp/workflow-smoke-hooks-preserve.out` |
| `starter-pack/scripts/verify-workflow-self-check.sh` | 0 | pass | `/tmp/workflow-self-check-hooks-preserve.out` |
| temp `apply-starter-pack.sh --profile full --overwrite --merge-hooks` + `verify-workflow-smoke-fast.sh` | 0 | pass | `/tmp/full-apply-hooks-preserve.out` |
| sync all known business projects with `--profile full --overwrite --merge-hooks` | 0 | pass | `/tmp/workflow-sync2-*.log` |
| per-project fast smoke after sync | 0 | pass | `/tmp/workflow-sync2-audit-*.log` |
| read-only multi-agent sync review | 0 | pass | subagent results in conversation | no S1/S2 sync findings; one S3 evidence note accepted and covered by local grep audit |

## Final Evidence Ledger
| acceptance id | scenario id | case class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| R1 | S1 | boundary | pass | stdout: `/tmp/workflow-self-check.out` | PASS | `/tmp/workflow-self-check.out` | total design doc cleanup |
| R2 | S2 | boundary | pass | stdout: `/tmp/workflow-smoke.out` | PASS | `/tmp/workflow-smoke.out` | reviewer rule de-dup |
| R3 | S3 | boundary | pass | stdout: `/tmp/workflow-smoke.out` | PASS | `/tmp/workflow-smoke.out` | core-first templates |
| R4 | S4 | boundary | pass | stdout: `/tmp/workflow-evals.out` | PASS | `/tmp/workflow-evals.out` | release legacy downgrade, escaped-pipe fixture, and release appendix contract fixture |
| R5 | S5 | boundary | pass | stdout: `/tmp/workflow-self-check.out` | PASS | `/tmp/workflow-self-check.out` | docs/eval runtime boundary |
| R6 | S6 | boundary | pass | stdout: `/tmp/workflow-evals-hooks-preserve.out`; `/tmp/full-apply-hooks-preserve.out` | PASS | `/tmp/workflow-evals-hooks-preserve.out` | existing custom hook preserved during full-profile merge |
| R7 | S7 | boundary | pass | `/tmp/workflow-sync2-*.log`; `/tmp/workflow-sync2-audit-*.log`; multi-agent review | PASS | `/tmp/workflow-sync2-audit-*.log` | 7 known business projects synced from `d3ffa11`; hooks defer+merge observed |

## Execution Loop Health
| item | value |
|---|---|
| exit_reason | completed |
| failed_command_or_tool | none |
| failure_signature | none |
| retry_count | 0 |
| changed_strategy | not-needed |
| blocker | none |

## Handoff
- Current phase: submitted and synced.
- Remaining work: none for this task. Business projects were synced from `d3ffa11`; source-only closeout records this completion.
