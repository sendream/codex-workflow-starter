# Task Plan

## Active Task Snapshot
- Active task id: `20260608-archive-memory-layer-p0`
- Current task: `20260608-archive-memory-layer-p0`
- User request: 按多 agent 收敛建议实施 archive / memory layer P0 优化。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 新增 completed task archive 和 run evidence manifest validators，调整 history search、knowledge promotion、reviewer heuristic 和 smoke/eval，影响后续多项目工作流治理。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| AMLP0-A1 | 修正 archive plan / template schema，分离 `task_path` 与 `risk_tier`。 | 文档和模板不再把 `fast path` 当 Risk Tier。 | doc / smoke |
| AMLP0-A2 | 新增 task archive hygiene validator。 | 新归档 strict 检查 summary-first、reference-only、必需三文件、禁放 raw logs/artifacts；legacy 可 warning。 | behavior eval |
| AMLP0-A3 | 新增 run manifest validator。 | 当前 run strict 检查 manifest schema、path boundary、sensitive reference；旧 run legacy warning。 | behavior eval |
| AMLP0-A4 | 增强 history search 与 knowledge promotion 边界。 | history 只搜 summary/manifest，snippet 标 reference-only；Knowledge Promotion 支持 `already-promoted` 且拒绝 tracker。 | behavior eval |
| AMLP0-A5 | 修 reviewer assessment preferred-signal heuristic。 | 不再从 Negative Constraints 全文误判 external-system reviewer preferred signals。 | behavior eval / active migration |
| AMLP0-A6 | 更新 validator-map、smoke、eval case。 | 新 scripts/templates/case 被 smoke/eval 覆盖。 | smoke / workflow eval |

## Scope
- In scope:
  - `docs/archive-memory-layer-refactor-plan.md`
  - `starter-pack/project/.agents/scripts/validate-task-archive-hygiene.py`
  - `starter-pack/project/.agents/scripts/validate-run-manifest.py`
  - `starter-pack/project/.agents/scripts/search-workflow-history.py`
  - `starter-pack/project/.agents/scripts/validate-knowledge-promotion.py`
  - `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-50-archive-memory-layer.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/tasks/README.md`
  - `starter-pack/project/.agents/templates/task_archive.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/profiles/full/project/.agents/templates/task_archive.md`
  - `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
  - root three files
- Out of scope:
  - Business repository migration.
  - Remote/vector memory.
  - Default runner or session-start historical memory injection.
  - Automatic knowledge promotion.
  - Codex Home changes.

## Negative Constraints
- Do not create root `memory.md`, `workflow-plan.json`, `workflow-run.json`, or authoritative archive index.
- Do not make derived indexes authoritative.
- Do not retroactively fail legacy archives or old runs during ordinary validation.
- Do not replace release artifact source provenance validator with run manifest validator.
- Do not modify business repositories in this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| AMLP0-S1 | workflow maintainer | archive summary schema exists | runs smoke/eval | schema has `task_path` and `risk_tier=low/standard/high/release` | `fast` in risk_tier | AMLP0-A1 | smoke | command | pass |
| AMLP0-S2 | archive maintainer | new archive is created | validates archive | valid archive passes; missing summary, active progress, raw log fail | legacy archive migration warning only | AMLP0-A2 | behavior eval | command | pass |
| AMLP0-S3 | evidence maintainer | run evidence exists | validates manifest | current valid manifest passes; missing field/path escape fail; legacy missing manifest warns | old run blocked by default | AMLP0-A3 | behavior eval | command | pass |
| AMLP0-S4 | history search user | query exists only in raw archive file | searches workflow history | raw-only content is not returned; summary snippets are reference-only | raw logs loaded into context | AMLP0-A4 | behavior eval | command | pass |
| AMLP0-S5 | knowledge maintainer | `already-promoted` or tracker-like KP row exists | validates findings | already-promoted passes with metadata; tracker row fails | KP becomes issue tracker | AMLP0-A4 | behavior eval | command | pass |
| AMLP0-S6 | release reviewer gate | Negative Constraints mention deploy/db/ssh only as prohibited actions | validates reviewer assessment | preferred signals come from structured sections, not arbitrary negative text | false external-system reviewer requirement | AMLP0-A5 | validator | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| AMLP0-A1 schema correction | AMLP0-S1 | command | smoke/template/doc grep | block | base/full smoke passed |
| AMLP0-A2 archive validator | AMLP0-S2 | command | behavior eval archive valid/missing-summary/active-progress/raw-log | block | behavior eval passed |
| AMLP0-A3 run manifest validator | AMLP0-S3 | command | behavior eval manifest valid/missing-field/path-escape/legacy-warn | block | behavior eval passed |
| AMLP0-A4 history/KP boundary | AMLP0-S4, AMLP0-S5 | command | behavior eval raw-only search, reference-only snippets, already-promoted, tracker rejection | block | behavior eval passed |
| AMLP0-A5 reviewer heuristic | AMLP0-S6 | command | reviewer assessment fixtures and root validator | block | behavior eval and root reviewer assessment validator passed |
| AMLP0-A6 smoke/eval map | not-needed | command | py_compile, shell syntax, base smoke, full smoke, workflow eval | block | syntax/base/full/workflow eval passed |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message `同意你的建议` after multi-agent review |
| Allowed write scope | `/home/lsy/code/codex-workflow` starter-pack archive/memory validators, templates, docs, evals, smoke, and root three files |
| Prohibited actions | business-code-write / Codex Home write / remote memory / default runner / project migration |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: not-needed.
- Start required: no.
- Reason: this implementation directly follows the immediately preceding multi-agent review and is covered by deterministic validators/evals.
- Fallback: behavior eval, smoke, workflow eval, root strict validators, `git diff --check`.
