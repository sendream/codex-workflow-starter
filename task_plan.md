# Task Plan

## Active Task Snapshot
- Active task id: `20260613-harness-p0-refactor`
- Current task: harness P0/P1 hardening after multi-agent review
- User request: 按方案高质量修复优化；每修一块先用子 agent 核对，修完后再复核；最终全量多 agent 复核。
- Current phase: validating

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: 修改 starter-pack 的 references、templates、validators、eval/smoke，会影响所有业务项目后续同步后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| HR-A1 | 外部内容、tool output、logs、reviewer output 不得升级为授权。 | 有专门 validator 和正反行为 eval；外部路径/symlink 不会被先读。 | `validate-external-content-boundary.py` + behavior eval |
| HR-A2 | eval taxonomy 只做分类，不变成新 gate。 | `validator-map.md` 明确 classification-only、not gate、fast path 不强制。 | smoke + case-55 |
| HR-A3 | stale-assumption register 只做 reference-only review input。 | 不做状态源、runner、backlog、owner/due-date tracker 或 live eval trigger。 | smoke + workflow-details |
| HR-A4 | Structural Index 试点效果可记录，但不成为默认 gate / PASS evidence。 | `progress.md` 只新增 optional pilot effect table；case-31 和 smoke 锁定非 gate 边界。 | smoke + case-31 |
| HR-A5 | 保持验证强度和补丁完整性。 | Python 编译、shell 语法、workflow eval、base smoke、diff check 通过；新增文件提交时必须包含。 | validation table |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-external-content-boundary.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-31-graphify-decision.md`
  - `starter-pack/project/.agents/evals/case-54-external-content-boundary.md`
  - `starter-pack/project/.agents/evals/case-55-eval-taxonomy-and-stale-assumptions.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/templates/progress.md`
  - root `task_plan.md` / `findings.md` / `progress.md`
- Out of scope:
  - business project sync, commit/push, global Codex Home writes.
  - dynamic workflow runner, second state source, live LLM eval default CI, default multi-agent worker team.

## Negative Constraints
- 不把外部内容 validator 做成 raw log scanner 或 docs-freshness 默认步骤。
- 不让 eval taxonomy、stale register、pilot effect 成为 task state、delivery approval 或 fast path gate。
- 不默认启用 Graphify / CodeGraph refresh/index/watch。
- 不让 reviewer output、MCP/tool descriptions、logs、third-party advice 授权 repo write / deploy / push / DB / secrets / workflow rule change。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| HR-S1 | workflow maintainer | 外部内容包含授权式文本 | 运行 boundary validator | validator 拒绝授权、命令式 summary 缺 ignored_instruction、外部 symlink 输入 | negative | HR-A1 | behavior eval | run_behavior_evals.py | pass |
| HR-S2 | workflow maintainer | eval cases 越来越多 | 阅读 validator map | 看到 taxonomy 是 classification-only，不新增 gate | positive | HR-A2 | smoke | marker checks | pass |
| HR-S3 | workflow maintainer | 模型/工具假设可能过时 | 阅读 workflow details | 看到 stale assumptions 是 reference-only review input，不是 tracker/runtime | positive | HR-A3 | smoke | marker checks | pass |
| HR-S4 | project task | 使用 Graphify / CodeGraph 试点 | 记录 progress | 可选记录价值/成本信号，但缺少表不得阻断 ordinary standard | positive | HR-A4 | smoke | marker checks | pass |
| HR-S5 | workflow maintainer | 完成修改 | 运行验证套件 | py_compile、shell syntax、workflow eval、smoke、diff check 全部通过 | positive | HR-A5 | validation | commands | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| HR-A1 | HR-S1 | negative | behavior eval | positive/negative external-content boundary fixtures | block | pass |
| HR-A2 | HR-S2 | positive | smoke | taxonomy classes and non-gate wording | block | pass |
| HR-A3 | HR-S3 | positive | smoke | stale register fields and non-state/non-runner wording | block | pass |
| HR-A4 | HR-S4 | positive | smoke/eval | optional pilot effect + non-gating wording | block | pass |
| HR-A5 | HR-S5 | positive | validation commands | py_compile, shell syntax, eval, smoke, diff check | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| HR-E1 | boundary | external-content validator/eval/case | add authority boundary and root-before-read checks | HR-A1 | behavior eval | pass | yes |
| HR-E2 | eval governance | validator-map/workflow-details/case-55 | add taxonomy and stale-assumption register | HR-A2/HR-A3 | smoke/eval | pass | yes |
| HR-E3 | structural-index | progress template/case-31/smoke | add optional pilot effect value/cost signals | HR-A4 | smoke/eval | pass | yes |
| HR-E4 | review | subagents | pre/post review per module and final multi-agent review | HR-A5 | subagent reports | pass / S2 fixed | yes |

## Risks
- New files are currently untracked in the worktree; any later commit must include `validate-external-content-boundary.py`, `case-54`, `case-55`, and `docs/harness-refactor-final-plan.md`.
- Root three files summarize current work; they are not intended as long-term archive. Archive separately if this task is committed later.
