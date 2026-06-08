# Task Plan

## Active Task Snapshot
- Active task id: `20260608-archive-memory-layer-plan`
- Current task: `20260608-archive-memory-layer-plan`
- User request: 将 archive / memory layer 的最终详细优化方案定稿为 Markdown 文档，并提交推送。
- Current phase: implementation.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 该方案决定 completed task archive、run evidence manifest、history search、knowledge promotion 的后续结构性重构方向，影响多项目长期上下文恢复和证据可审计性。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| AML-A1 | 固化最终裁决：局部结构性重构，不引入 memory runtime 或第二状态源。 | 文档明确 target model、non-goals、source-of-truth 边界。 | doc review |
| AML-A2 | 详细定义 P0/P1/P2 实施方案。 | 文档覆盖 archive hygiene、run manifest、history search、knowledge promotion、migration、validation。 | doc review |
| AML-A3 | 记录多 agent 分歧后的收敛判断。 | 文档解释 patch 不足、full memory rewrite 过重，以及最终 refactor 边界。 | doc review |
| AML-A4 | 根三文件切到当前任务，避免继续停留在上一轮 completed 任务。 | `task_plan.md`、`findings.md`、`progress.md` active task id 一致。 | active migration validator |
| AML-A5 | 提交并推送。 | git commit 存在且 `origin/main` 更新。 | git status / push |

## Scope
- In scope:
  - `docs/archive-memory-layer-refactor-plan.md`
  - root `task_plan.md`
  - root `findings.md`
  - root `progress.md`
- Out of scope:
  - 立即实现 validators / templates / scripts。
  - 修改业务项目。
  - Codex Home changes。
  - 新 memory runtime、vector DB、remote memory、default runner。
  - 迁移 `~/quant` 历史数据。

## Negative Constraints
- Do not create root `memory.md`, `workflow-plan.json`, `workflow-run.json`, or authoritative archive index.
- Do not make derived indexes authoritative.
- Do not auto-inject historical memory at session start.
- Do not modify business repositories in this task.
- Do not claim validators are implemented when this task only writes the approved plan.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| AML-S1 | workflow maintainer | multi-agent review disagreed on patch vs refactor | reads plan | plan chooses a bounded archive/evidence/knowledge refactor, not a memory runtime | vague patch / full memory platform | AML-A1, AML-A3 | doc review | file inspection | pass |
| AML-S2 | future implementer | needs implementation order | reads plan | sees P0/P1/P2 with scripts, schema, evals, migration policy | no rollout path | AML-A2 | doc review | file inspection | pass |
| AML-S3 | future session | root three files are loaded | checks active task | three files point to `20260608-archive-memory-layer-plan` | stale completed task id | AML-A4 | validator | command | pending |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| Plan captures bounded refactor and non-goals | AML-S1 | file inspection | doc contains target model, why refactor, non-goals | block | PASS |
| Plan gives detailed implementation path | AML-S2 | file inspection | doc contains P0/P1/P2, validators, schemas, migration, validation | block | PASS |
| Three files aligned | AML-S3 | command | active task migration validator | block | pending |
| Commit and push | not-needed | command | git status and git push | block | pending |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user request `把详细方案定下来，并写个md文档提交并推送` |
| Allowed write scope | `/home/lsy/code/codex-workflow` docs and root three files |
| Prohibited actions | business-code-write / Codex Home write / validator implementation / project sync |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: policy-auto-equivalent by explicit user request for multi-agent review in preceding step.
- Start required: no for this documentation-only follow-up.
- Reason: the implementation materializes the immediately preceding four-agent review synthesis into a document; no new code or external-system behavior is introduced.
- Fallback: file inspection, active migration validator, `git diff --check`.
