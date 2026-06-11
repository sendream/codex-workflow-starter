# Task Plan

## Active Task Snapshot
- Active task id: `20260611-task-closeout-gate-hardening`
- Current task: `20260611-task-closeout-gate-hardening`
- User request: 基于多视角调研结论实施优化：让 high / release / external-system 收口 fail-closed，强化 manifest-first、summary-first、多 agent 可审计和真实失败回归候选。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: workflow-source-repo
- Reason: 修改 starter-pack base validators、templates、ship-check、eval fixtures 和根三文件，影响所有业务项目复制后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| TC-A1 | high / release / external-system 收口必须有一个 fail-closed 总闸，避免 agent 选择性漏跑 validator。 | 新增 `validate-task-closeout.py`，只编排现有 validators，不新增 runner / 状态源。 | behavior eval / smoke |
| TC-A2 | 被 `progress.md` 引用的 `.agent-state/runs/<run_id>/manifest.json` 必须在当前 strict closeout 中被验证。 | closeout validator 提取 manifest run id 并运行 `validate-run-manifest.py --strict-current`。 | behavior eval |
| TC-A3 | 缺 `Final Evidence Ledger` 的 high task 不能 closeout pass。 | behavior eval 反例失败。 | behavior eval |
| TC-A4 | Completed archive hygiene 只在显式 archive closeout 时执行，旧历史不默认阻断。 | closeout 支持 `--archive` / `--require-archive`，默认不扫旧 archive。 | script review / smoke |
| TC-A5 | 新入口必须挂到现有工作流而不增加流程税。 | validator-map、workflow-details、ship-check、progress template、case-52 和 smoke 均引用 closeout gate；fast/low 不默认触发。 | smoke / run-workflow-evals |
| TC-A6 | 根三文件和 tracked evidence summary 记录本轮实施与验证。 | 三文件 active id 一致，Final Evidence Ledger 指向 tracked evidence summary。 | root validators |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-task-closeout.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-52-task-closeout-gate.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - root `task_plan.md` / `findings.md` / `progress.md`
  - tracked evidence summary under `docs/evidence/`
- Out of scope:
  - Business project synchronization.
  - Dynamic workflow runner, live LLM eval, vector memory, or new runtime.
  - Changing full profile unless base smoke requires it.

## Negative Constraints
- Do not create a second state source.
- Do not start reviewers from `validate-task-closeout.py`.
- Do not make closeout mandatory for fast path / low.
- Do not retroactively fail legacy archives or old run directories by default.
- Do not replace semantic review or ship-check judgment with the closeout validator.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-S1 | high task closeout | valid ledger, reviewer assessment, knowledge promotion, and run manifest | run closeout validator | exits 0 | positive | none | TC-A1, TC-A2 | behavior eval | Python fixture | pass |
| TC-S2 | high task closeout | missing `Final Evidence Ledger` | run closeout validator | exits nonzero | negative | evidence-free closeout blocked | TC-A3 | behavior eval | Python fixture | pass |
| TC-S3 | high task closeout | progress references run evidence but manifest missing | run closeout validator | exits nonzero | negative | manifest-first enforced | TC-A2 | behavior eval | Python fixture | pass |
| TC-S4 | low / fast path | no high/release/external trigger | run closeout validator | focused validation is enough; no full bundle required | boundary | flow tax controlled | TC-A5 | behavior eval | validator behavior | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| TC-A1 closeout total gate | TC-S1 | positive | smoke / behavior eval | syntax, smoke, validator-map, workflow-details, ship-check | block | docs/evidence/20260611-task-closeout-gate-hardening.md |
| TC-A2 manifest-first closeout | TC-S1, TC-S3 | positive / negative | behavior eval | referenced run evidence manifest pass/fail | block | docs/evidence/20260611-task-closeout-gate-hardening.md |
| TC-A3 evidence-free closeout blocked | TC-S2 | negative | behavior eval | missing ledger fails | block | docs/evidence/20260611-task-closeout-gate-hardening.md |
| TC-A4 archive optional strictness | TC-S4 | boundary | script review / smoke | archive only explicit | block | docs/evidence/20260611-task-closeout-gate-hardening.md |
| TC-A5 no default runner / low flow tax | TC-S4 | boundary | smoke / diff review | no runner, no fast path default | block | docs/evidence/20260611-task-closeout-gate-hardening.md |
| TC-A6 root evidence | not-needed | regression | root validators | active id and evidence summary | block | docs/evidence/20260611-task-closeout-gate-hardening.md |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| closeout validator | add fail-closed bundle | research findings | deterministic orchestration script | TC-A1, TC-A2, TC-A3 | py_compile / behavior eval | docs/evidence/20260611-task-closeout-gate-hardening.md | done |
| behavior eval / case docs | add positive/negative fixtures | closeout scenarios | case-52 and Python fixtures | TC-A1-TC-A3 | run_behavior_evals / run-workflow-evals | docs/evidence/20260611-task-closeout-gate-hardening.md | done |
| workflow docs/templates | expose entry | closeout validator | validator-map, workflow-details, ship-check, progress row | TC-A4, TC-A5 | smoke | docs/evidence/20260611-task-closeout-gate-hardening.md | done |
| root three files/evidence | sync active task | current changes | durable task ledger | TC-A6 | root validators | docs/evidence/20260611-task-closeout-gate-hardening.md | done |

## Evidence required before done
- [x] Python syntax compile for new/modified Python files.
- [x] Base smoke from `starter-pack/project`.
- [x] Python behavior eval runner.
- [x] `run-workflow-evals.sh`.
- [x] `git diff --check`.
- [x] Root closeout/evidence validators after three-file sync.
- [x] Multi-agent review after implementation.

## Risks
- closeout bundle could become too heavy for standard tasks; mitigated by only strict-triggering high/release/external-system.
- closeout could duplicate active-task migration validator; mitigated by clearer purpose: delivery closeout, not workflow migration.
