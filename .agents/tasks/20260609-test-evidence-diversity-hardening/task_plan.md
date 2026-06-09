# Task Plan

## Active Task Snapshot
- Active task id: `20260609-test-evidence-diversity-hardening`
- Current task: `20260609-test-evidence-diversity-hardening`
- User request: 根据多 agent 和外部官方实践调研，优化 workflow 的先写测试、用例类别和防测试过拟合机制。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: workflow-starter-pack
- Reason: 修改 starter-pack 模板、skills、validator、eval 和 smoke，影响所有后续业务项目任务的验证与收口行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| TED-A1 | 不把工作流改成所有任务强制 TDD。 | 文档明确 TDD 是可选策略，Test Evidence Gate 按风险触发。 | docs / skill diff |
| TED-A2 | 防止只写一组 happy path 测试造成过拟合。 | Behavior / Example / Verification / Evidence 链路支持 `case_class`，strict validator 能拒绝 high/release happy-path-only。 | behavior eval |
| TED-A3 | 不新增第二套测试矩阵状态源。 | 所有字段落在现有 `Behavior Scenarios`、`Example Table`、`Verification Matrix`、`Acceptance Evidence`、`Final Evidence Ledger`。 | template diff / smoke |
| TED-A4 | review 和 ship-check 能识别测试过拟合。 | `code_review.md` 和 `ship-check` 增加 anti-overfit / positive-plus-risk-case 检查。 | smoke / text checks |
| TED-A5 | 回归用例覆盖正反场景。 | 新增 case-51；behavior eval 覆盖正向、happy-path-only 反向和 must_verify 示例缺口反向。 | run-workflow-evals |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/README.md`
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/skills/requirements-to-plan/SKILL.md`
  - `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/scripts/validate-traceability.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-51-test-evidence-diversity.md`
  - root three files and archive summary for previous completed task
- Out of scope:
  - Business project sync.
  - Business project code/test changes.
  - New test runtime, TDD framework, Cucumber/Gherkin generation, mutation/property default gate.
  - New `test_matrix.md` or second evidence ledger.

## Negative Constraints
- Do not force TDD globally.
- Do not add a second task/test state source.
- Do not make property-based testing, mutation testing, contract testing, browser E2E, or coverage score a default hard gate.
- Do not increase fast path / low task flow tax.
- Do not modify business repositories in this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| TED-S1 | workflow user | high/release task with behavior evidence | planner fills scenarios and matrix | `case_class` links behavior, matrix and ledger | positive | normal path recorded | TED-A2 | validator | command | pass |
| TED-S2 | workflow user | high/release task has only positive scenario | strict traceability validator runs | validator rejects happy-path-only coverage | boundary | no risk-class evidence | TED-A2 | behavior eval | command | pass |
| TED-S3 | workflow user | Example Table has `must_verify=yes` | strict traceability validator runs | missing oracle or covered_by verification id fails | negative | incomplete test oracle | TED-A2, TED-A5 | behavior eval | command | pass |
| TED-S4 | reviewer / ship-check | code changes include tests | review or ship-check runs | overfit tests are flagged as risk, not accepted as sufficient evidence | regression | tests mirror implementation | TED-A4 | smoke / review text | command | pass |

## Example Table
| rule_id | example_id | case_type | input / state | oracle / expected observable | expected result | invalid / edge case | source | linked scenario | covered_by acceptance/risk id | must_verify |
|---|---|---|---|---|---|---|---|---|---|---|
| TED-R1 | TED-E1 | boundary | high/release only has positive case | validator error text | happy-path-only rejected | missing risk class | external research / subagent review | TED-S2 | TED-A2 | yes |
| TED-R2 | TED-E2 | negative | must_verify lacks oracle | validator error text | oracle/coverage rejected | missing oracle | external research / subagent review | TED-S3 | TED-A5 | yes |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| TED-A1 no global TDD | not-needed | not-needed | diff / smoke | docs and skills state TDD is risk-scaled | block | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` |
| TED-A2 case class strict validator | TED-S1, TED-S2 | positive, boundary | command | behavior eval positive + happy-path-only / unverified-risk negative fixtures | block | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` |
| TED-A3 no second test matrix | not-needed | not-needed | diff / smoke | no new `test_matrix.md`; fields in existing tables | block | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` |
| TED-A4 review/ship anti-overfit | TED-S4 | regression | command | smoke checks text in code_review / ship-check | block | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` |
| TED-A5 behavior eval case | TED-S2, TED-S3 | negative | command | run-workflow-evals positive and expanded negative fixtures | block | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` |

## Test Strategy
### Test-first decision
| item | value |
|---|---|
| Decision | characterization-before-code |
| Applies to | workflow rule / validator change |
| Reason | 当前是 workflow 机制加硬；先用外部调研和子 agent findings 刻画期望，再补 deterministic behavior eval。 |
| Pre-code evidence | subagent research + official docs summary |
| Anti-overfit guard | positive-plus-risk-case backed by Final Evidence Ledger / behavior eval negative fixtures |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| templates/docs/skills | add case_class and test-first decision language | external research + subagent findings | updated workflow guidance | TED-A1..TED-A4 | smoke / grep | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` | yes |
| validate-traceability.py | enforce ledger-backed case coverage | current validator | strict case_class / must_verify / Final Evidence Ledger checks | TED-A2, TED-A5 | behavior eval | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` | yes |
| run_behavior_evals.py + case-51 | add positive and expanded negative fixtures | validator changes | regression coverage | TED-A5 | run-workflow-evals | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` | yes |
| root three files | switch active task and archive old task | completed previous task | active task consistency | TED-A3 | root validators | `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json` | yes |

## Evidence required before done
- [x] Python/shell syntax checks pass.
- [x] Base behavior eval passes and includes new negative fixtures.
- [x] `run-workflow-evals.sh` passes with case-51.
- [x] Base workflow smoke passes.
- [x] Full profile apply + smoke passes.
- [x] Root validators pass or have explicit, scoped waiver.
- [x] `git diff --check` passes.

## Risks
- Validator may be too strict for legacy high/release plans without `case_class`; mitigate by template skip and strict use only for current high/release / behavior-contract tasks.
- More fields can increase standard task flow tax; mitigate by not triggering Behavior / Example Contract for fast path / low and ordinary single-point bugfix.

## Open questions
- None for implementation; future project rollout may need business-project sync after this repo change is committed.
