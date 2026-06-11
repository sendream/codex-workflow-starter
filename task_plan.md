# Task Plan

## Active Task Snapshot
- Active task id: `20260611-reviewer-closeout-hardening`
- Current task: `20260611-reviewer-closeout-hardening`
- User request: 开始高质量实施和优化；收敛多 agent reviewer 触发语义，避免 high / release / external-system 下 reviewer 启动记录漂移，并让 closeout 能复核 reviewer packet。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: workflow-source-repo
- Reason: 修改 starter-pack base `AGENTS.md`、reviewer/closeout validators、progress template、workflow reference、code review guide 和 behavior eval，影响所有业务项目复制后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| RC-A1 | `Trigger decision` 只能表示 assessment 结果，不承载 runtime start / non-start 结果。 | template/docs/eval/validator 都只允许 `not-needed / assessment-only / preferred`，旧 runtime 值在 strict 模式失败。 | behavior eval / smoke |
| RC-A2 | `Start result` 承载启动、阻断、packet invalid、validator failed、timeout、budget exceeded 等结果。 | docs/template 枚举补齐；validator 用 typed start result 判断 fallback、budget、packet validator。 | behavior eval / smoke |
| RC-A3 | Policy-Auto 只适用于 `high / release / external-system` 内部只读 reviewer。 | low-risk policy-auto 启动 fixture 必须失败。 | behavior eval |
| RC-A4 | closeout 收口必须验证已引用的 role-review packet，不能只相信 progress 文字。 | `validate-task-closeout.py` 提取 `.agent-state/runs/<run_id>/role-review/<role>` / legacy isolated-review 引用并运行 packet validator；缺 packet 反例失败。 | behavior eval |
| RC-A5 | 根路由和 code review 文档减少 fast path 流程税。 | `AGENTS.md` 仅在“正式代码 review”时路由 code_review，fast/low reviewer 仍需用户明确要求和 start authority。 | diff review / smoke |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/scripts/validate-reviewer-assessment.py`
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - root `task_plan.md` / `progress.md` / `findings.md`
  - tracked evidence summary under `docs/evidence/`
- Out of scope:
  - Business project synchronization.
  - Creating a dynamic workflow runner or new state source.
  - Starting subagents unless the current runtime policy and user wording explicitly allow it.
  - Changing global Codex Home or plugin/skill inventory.

## Negative Constraints
- Do not let `Trigger decision` become a mixed status field again.
- Do not make policy-auto valid for fast path / low or ordinary standard tasks.
- Do not make closeout start reviewers; it only validates referenced artifacts.
- Do not require full closeout for fast path / low.
- Do not use external reviewers without standing opt-in.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| RC-S1 | high/release reviewer assessment | trigger decision contains a runtime result such as `started` | run reviewer assessment validator strict | exits nonzero | negative | mixed-state field blocked | RC-A1 | behavior eval | fixture | pass |
| RC-S2 | release/external reviewer assessment | `Trigger decision=preferred`, `Start result=policy-auto-started` | run reviewer assessment validator strict | exits zero when packet validator evidence and disposition exist | positive | typed start result path | RC-A1, RC-A2 | behavior eval | fixture | pass |
| RC-S3 | low task | policy-auto reviewer is recorded as started | run reviewer assessment validator | exits nonzero | negative | fast path/low protected | RC-A3 | behavior eval | fixture | pass |
| RC-S4 | high closeout | progress references a role-review packet that is missing | run task closeout validator with existing artifacts required | exits nonzero | negative | packet provenance enforced | RC-A4 | behavior eval | fixture | pass |
| RC-S5 | workflow routing | task is ordinary verification, not formal review | read root routing | code_review is not over-routed by generic “review” wording | boundary | flow tax reduced | RC-A5 | smoke / diff review | static check | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| RC-A1 trigger decision canonical | RC-S1, RC-S2 | negative / positive | py_compile / behavior eval / smoke | reviewer validator and template assertions | block | docs/evidence/20260611-reviewer-closeout-hardening.md |
| RC-A2 typed start result complete | RC-S2 | positive | behavior eval / smoke | typed start result enum, budget, fallback, packet validator checks | block | docs/evidence/20260611-reviewer-closeout-hardening.md |
| RC-A3 policy-auto low rejection | RC-S3 | negative | behavior eval | low policy-auto fixture fails | block | docs/evidence/20260611-reviewer-closeout-hardening.md |
| RC-A4 closeout packet validation | RC-S4 | negative | behavior eval / closeout validator | missing packet fixture fails | block | docs/evidence/20260611-reviewer-closeout-hardening.md |
| RC-A5 flow-tax control | RC-S5 | boundary | smoke / diff review | formal review routing and fast/low wording | block | docs/evidence/20260611-reviewer-closeout-hardening.md |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| reviewer docs/templates | update enum semantics | third-party + local findings | canonical trigger/start wording | RC-A1, RC-A2, RC-A5 | smoke | docs/evidence/20260611-reviewer-closeout-hardening.md | done |
| reviewer assessment validator | harden strict checks | mixed status problem | legacy trigger values fail; low policy-auto fails | RC-A1-RC-A3 | behavior eval | docs/evidence/20260611-reviewer-closeout-hardening.md | done |
| task closeout validator | add packet validation | closeout packet gap | referenced packet paths validated | RC-A4 | behavior eval | docs/evidence/20260611-reviewer-closeout-hardening.md | done |
| behavior eval | add / update fixtures | new failure modes | low policy-auto and missing packet regressions | RC-A1-RC-A4 | run_behavior_evals | docs/evidence/20260611-reviewer-closeout-hardening.md | done |
| root three files/evidence | sync active task | current changes | durable handoff | all | root validators | docs/evidence/20260611-reviewer-closeout-hardening.md | done |

## Evidence Required Before Done
- [x] Python syntax compile for modified scripts / behavior eval.
- [x] Python behavior eval runner.
- [x] Base smoke.
- [x] `run-workflow-evals.sh`.
- [x] `git diff --check`.
- [x] Root evidence / reviewer / workflow trace / closeout validators after three-file sync.

## Risks
- closeout packet path extraction could over-match validator artifact paths; mitigated by canonical role-review directory matching and behavior eval.
- strict trigger rejection may break legacy active tasks; mitigated by only failing strict high/release/external paths while legacy wording is still compatibility-readable.
