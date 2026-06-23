# Task Plan

## Active Task Snapshot
- Active task id: `20260623-workflow-dryness-template-cleanup`
- Current task: consolidate duplicated workflow rules, reduce default template flow tax, downgrade historical design docs, and keep canonical runtime authority in starter-pack source files.
- User request: implement the agreed cleanup plan after multi-agent verification of third-party recommendations.
- Current phase: submitted and synced.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates canonical workflow docs, starter templates, reviewer/release guidance, smoke/eval boundaries, and root handoff state. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Old embedded runtime snippets must not compete with canonical starter-pack files. | `codex_multi_project_final_total_v5.md` becomes design/index documentation and does not embed old `AGENTS.md` / `code_review.md` bodies. | diff + smoke |
| R2 | Role Reviewer / Policy-Auto semantics must have one execution authority. | `AGENTS.md` keeps routing and hard boundaries; `workflow-details.md` owns detailed reviewer semantics; `code_review.md` and `ship-check` reference instead of duplicating. | diff + smoke |
| R3 | Default task templates must support progressive disclosure without creating second state sources. | Core template guidance and appendices/snippets make release/reviewer/structural-index sections triggered-only; three files remain canonical active state. | diff + smoke |
| R4 | Release-source legacy evidence must be visibly compatibility-only. | Active docs/templates prefer `intended-source-files.json` and source manifest; legacy `allowed-source-scope.txt` is not presented as the new-task primary path. | diff + eval/smoke |
| R5 | Parser/eval/documentation cleanup must be recorded without adding a runner or new state. | Follow-up docs and smoke/eval boundaries identify migration work; historical docs are marked reference-only. | diff + smoke |
| R6 | Starter-pack sync must preserve existing project hooks while merging workflow hooks. | `apply-starter-pack.sh --profile full --overwrite --merge-hooks` does not copy-overwrite `.codex/hooks.json` before merge; behavior eval proves a custom hook survives. | behavior eval + full profile smoke |
| R7 | Latest starter workflow must be synchronized to known business projects without workflow overlay pollution. | Seven known projects receive full profile sync from `d3ffa11`, hooks are deferred then merged, fast smoke passes, and workflow overlay paths remain clean. | sync logs + audit logs + multi-agent review |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | new user or cold-start agent | opens total design document | looks for runtime rules | sees canonical file index instead of copyable stale rule blocks | boundary | R1 | documentation | diff/smoke | pass |
| S2 | high/release workflow task | Role Reviewer is considered | reads routing and details | top-level routing and detailed semantics do not conflict or duplicate | boundary | R2 | smoke | template/reference assertion | pass |
| S3 | standard complex task | uses starter templates | creates three files | core path is visible first; release/reviewer appendices are triggered-only | boundary | R3 | smoke | template assertion | pass |
| S4 | release task with dirty worktree | release source packet is required | records source evidence | new packet path uses intended source files; legacy allowed scope is compatibility-only | boundary | R4 | eval/smoke | validator/doc assertion | pass |
| S5 | maintainer reviewing docs/evals | opens plan/evidence docs and runners | decides what is runtime | historical docs and eval fixtures are not mistaken for runtime authority | boundary | R5 | smoke | doc assertion | pass |
| S6 | project with existing custom hooks | applies full starter pack with `--merge-hooks` | workflow hooks are merged | existing non-workflow hooks are preserved and workflow hooks are added | boundary | R6 | eval/smoke | behavior fixture + full apply smoke | pass |
| S7 | known business project set | latest starter workflow is available | full profile sync runs | all seven projects pass fast smoke and show no workflow overlay dirty state | boundary | R7 | sync audit | sync logs + multi-agent review | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | verification method | command / evidence | test_oracle | independence | status |
|---|---|---|---|---|---|---|---|
| R1 | S1 | boundary | source self-check + smoke | `starter-pack/scripts/verify-workflow-self-check.sh` | contract asserts canonical templates and no embedded templates | source contract independent of implementation notes | pass |
| R2 | S2 | boundary | smoke assertions | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | Role Reviewer detail authority lives in `workflow-details.md`; code review references it | smoke checks separate files | pass |
| R3 | S3 | boundary | smoke assertions | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | core templates and appendices exist; appendices are not task state | template structure check independent of prose intent | pass |
| R4 | S4 | boundary | behavior eval + release validator | `starter-pack/project/.agents/scripts/run-workflow-evals.sh` | escaped-pipe release gate fixture passes; legacy path warning remains | eval fixture exercises validator behavior | pass |
| R5 | S5 | boundary | source self-check + smoke | `starter-pack/scripts/verify-workflow-self-check.sh` | historical docs marked non-runtime/reference-only | contract checks doc boundary | pass |
| R6 | S6 | boundary | behavior eval + full profile apply smoke | `run-workflow-evals.sh`; temp `apply-starter-pack.sh --profile full --overwrite --merge-hooks` + fast smoke | custom hook remains after merge and full profile still installs cleanly | behavior fixture checks real apply path | pass |
| R7 | S7 | boundary | sync audit + read-only multi-agent review | `/tmp/workflow-sync2-*.log`; `/tmp/workflow-sync2-audit-*.log` | full profile applied, hooks deferred then merged, fast smoke passes, no overlay dirty state | sync evidence independent of source diff | pass |

## Scope
- In scope:
  - `codex_multi_project_final_total_v5.md`
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/templates/findings.md`
  - optional template appendix files under `starter-pack/project/.agents/templates/`
  - relevant smoke/eval follow-up docs and historical design docs
  - root `task_plan.md`, `findings.md`, `progress.md`
  - `starter-pack/scripts/apply-starter-pack.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
- Out of scope:
  - business project sync
  - default dynamic workflow runner
  - new memory/vector/runtime state source
  - full migration of every remaining Markdown parser in one slice
  - changing core gates or reviewer authorization model

## Negative Constraints
- Do not remove core gates: fast/complex routing, Risk Tier, Policy-Auto read-only reviewer, Release Artifact Source Gate, Evidence/Waiver, Task Closeout, Workflow Trace, summary-first archive, or run manifest.
- Do not split root three files into multiple active state files.
- Do not introduce a runner, workflow DB, default multi-agent team, live LLM CI gate, or automatic Graphify/CodeGraph refresh.
- Do not delete compatibility handling for legacy archives or old release packets; only lower their default visibility.

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | docs | total plan + historical docs | remove stale embedded snippets; add reference-only / runtime authority headers | R1,R5 | smoke + diff | done |
| E2 | reviewer rules | AGENTS / workflow-details / code_review / ship-check | make Role Reviewer semantics single-authority and referenced | R2 | smoke + diff | done |
| E3 | templates | progress / findings + appendices | expose core-first template path and triggered appendices | R3,R4 | smoke + diff | done |
| E4 | eval/parser follow-up | smoke/eval docs or fixtures | clarify migration boundaries and keep behavior checks out of default template path | R5 | smoke/eval | done |
| E5 | root state | root three files | record active cleanup task and validation evidence | handoff | diff check | done |
| E6 | sync safety | apply script + behavior eval | preserve existing hooks during full-profile merge and prove with fixture | R6 | eval + full apply smoke | done |

## Risks
- Over-aggressive doc deletion could remove useful design context; keep concise architecture summary and canonical index.
- Template appendix split must not create a second task state source; appendices are snippets only.
- Smoke assertions may currently expect full template sections; update only if necessary and preserve key coverage.
