# Findings

## Active Task
- Active task id: `20260608-business-sync-overlay-boundary-fix`

## Findings
| finding | evidence | decision |
|---|---|---|
| 7 个已知业务项目均可同步 latest full workflow overlay。 | apply logs: `/tmp/codex-workflow-sync-20260608.log`, `/tmp/codex-workflow-resync-smoke-regex-fix-20260608.log`. | Accepted; all projects resynced after safety fix. |
| 7 个业务项目 workflow smoke 全部通过。 | `/tmp/codex-workflow-smoke-business-final-20260608.log`. | Accepted; sync completeness passes smoke. |
| Initial sync overwrote tracked business `.gitignore` files when using `--overwrite`. | Multi-agent overlay reviewer; git diffs showed kxslyy/fish_asr/taobao/quant root `.gitignore` replaced by starter template. | S1 accepted; restored business `.gitignore`, changed apply default to protect `.gitignore`, and wrote workflow excludes to `.git/info/exclude`. |
| `.graphifyignore` was not covered by overlay boundary validator local exclude requirements. | Multi-agent overlay reviewer; validator `LOCAL_EXCLUDE_PATTERNS` lacked `/.graphifyignore`. | S2 accepted; validator/eval/smoke now cover `.graphifyignore`. |
| kxslyy and fish_asr active tasks still use older evidence/reviewer schema. | `validate-active-task-migration.py` logs show strict failures unrelated to sync mechanics. | Deferred; business active task migration is a project-level follow-up, not fixed in this sync. |
| screen active release task lacks scenario_id traceability rows. | active migration log for `/home/lsy/screen`. | Deferred; project task migration follow-up. |
| intelligent_customer read-only research task appears to trigger active migration false positives. | active migration log and reviewer agent assessment. | Deferred; likely validator/read-only compatibility or project three-file formatting follow-up. |
| kxxwpt root has no active task three files. | active migration log: `task_plan.md` not found. | Deferred; initialize active task only when actual work begins. |
| `/home/lsy/screen` is not a Git root; nested `/home/lsy/screen/lg-screen` is the actual clean repository. | overlay reviewer result. | Record path boundary; future checks should target the actual Git root when Git semantics are needed. |

## Decisions
| decision | result | reason |
|---|---|---|
| Protect existing project `.gitignore` even when `--overwrite` is used | accepted | prevents workflow sync from erasing project-specific ignore rules |
| Add `--overwrite-gitignore` | accepted | keeps an explicit escape hatch for rare starter-template replacement |
| Write workflow overlay exclusions to `.git/info/exclude` | accepted | local overlay should stay local and not pollute tracked project ignore rules |
| Restore business `.gitignore` files to HEAD | accepted | undoes this sync's pollution without touching business source |
| Migrate business active tasks now | rejected | user requested sync/review; active task migration is separate project work and may require task-specific evidence |
| Commit or stage business projects | rejected | no user request to commit business repos; staged diffs must remain empty |

## Multi-Agent Findings Disposition
| reviewer | finding | severity | disposition |
|---|---|---|---|
| sync completeness | 7/7 apply and smoke passed, but governance state conditional | S2 | accepted; reported as conditional, not unconditional pass |
| active-task migration | kxslyy/fish_asr/screen need old active task migration; kxxwpt missing three files; intelligent_customer likely validator/read-only mismatch | S1/S2 | deferred as business project migration follow-up |
| overlay/business pollution | `.gitignore` overwrite is sync pollution; no staged files found | S1 | accepted and fixed immediately |
| overlay/business pollution | `git add -A` is unsafe in kxslyy due large dirty worktree | S1 | accepted as project risk; no staging performed |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `apply-starter-pack.sh` `.gitignore` protection | promote | updates | updated | business sync multi-agent review | high | apply script behavior changes | prevents project ignore pollution |
| `validate-workflow-overlay-boundary.py` `.graphifyignore` coverage | promote | updates | updated | overlay reviewer finding | high | overlay boundary rules change | ensures Graphify ignore overlay is not accidentally staged |
| Business active task migration | defer | not-needed | deferred | post-sync checks | high | per-project work starts | requires project-specific evidence migration |

## Reboot Facts
- 当前 active task：`20260608-business-sync-overlay-boundary-fix`。
- 当前阶段：completed.
- 已完成：all known business projects synced; all business workflow smoke passed; multi-agent review completed; `.gitignore` sync pollution fixed; Git projects overlay boundary passed.
- 待完成：not-needed.
- 禁止范围：不提交业务项目、不修改业务源码、不覆盖 references、不改 Codex Home。
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
