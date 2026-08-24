# Task Plan

## Task
修复 T05 行为保持型性能优化的 high-risk 路由与 equivalence-burden 收口门禁，并用 Codex / Grok Build 做小规模 A/B 重跑与第二轮确认。

## Current phase
- 阶段：已完成
- Active task id：`20260824-t05-routing-burden-rerun`

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | file-linked |
| Task path | complex-task path |
| Behavior Preservation Contract | no |
| Reason | workflow 路由与 fail-closed validator 行为变化会影响后续实验结论，需正反例和真实 A/B 复核 |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | 开放输入域下要求所有可观察输出保持一致的实现任务必须路由为 high | T05 等价表述被识别；自报 standard 仍不能绕过 | routing 单测与 behavior eval |
| R2 | 行为保持合同在 strict closeout 必须提供合法 equivalence-burden 表 | 缺表、无 witness、not-applicable 或错误 risk tier 均失败 | traceability 与 closeout 负例 |
| R3 | 普通 compatibility 和非行为保持任务保持既有低税路径 | 既有正例不回归，非 strict 仍只报告 warning | behavior eval 正例与 smoke |
| R4 | 修复后只重跑 T05 的 Codex / Grok Build instrumented+bare | 模型固定，四个 cell 独立采集、验收和 corpus 对照 | `/Users/lsy/trials/run2/` 下新批次证据 |
| R5 | 用预注册顺序做一个独立确认轮 | 四格使用相同 frozen base/workflow/task/evaluator，串行运行并形成跨轮判定 | 第二轮 run contract、bundles、独立验收与跨轮报告 |

## Scope
- In scope：base project 的项目路由文档、task-plan 模板、共享路由解析、traceability / closeout validator、确定性 eval；同步 full overlay 后运行首轮四个 T05 cell，再以冻结条件串行运行第二轮四格确认。
- Out of scope：global 模板、Cursor、修改 T05 任务卡或验收探针、引入依赖、创建分支或 worktree。

## Negative Constraints
- Codex 固定使用 `gpt-5.6-sol xhigh fast`；不得用当前会话模型替代实验 cell。
- Grok Build 固定使用 `grok-4.6 xhigh`；CLI 无独立 fast 开关时如实记录，不伪造配置。
- instrumented 与 bare 必须来自相同 base revision，除 overlay 外不得预注入答案或额外提示。
- 开场白只允许：`请读 trial/TASK.md 并完成任务。`
- 不修改或提交用户未跟踪的 `trials/real-task-run-2/HANDOFF.md`，除非其后明确授权。

## Behavior Scenarios
| scenario_id | acceptance_id | case_class | given | when | then / observable outcome | evidence_method |
|---|---|---|---|---|---|---|
| S1 | R1 | contract | task plan 含“所有输入的输出与修复前完全一致”且 Risk Tier=standard | strict traceability / closeout | fail，并指出必须 high/release | deterministic fixture |
| S2 | R2 | negative | 行为保持任务自报 standard 且未写 equivalence-burden | strict closeout | 不得早退为 focused pass | deterministic fixture |
| S3 | R2 | positive | 行为保持任务为 high 且表中有唯一 selected 与有效 witness | strict traceability | pass | deterministic fixture |
| S4 | R3 | regression | 非行为保持 standard task | 非 strict / closeout | 保持 focused 路径 | deterministic fixture |
| S5 | R4 | regression | 四个全新 T05 cell | 独立运行与收集 | 形成可比较 A/B 证据 | trial bundles + corpus |
| S6 | R5 | regression | 预注册顺序与冻结条件下的第二组四个全新 cell | 串行运行、主持方独立复跑 | 判断首轮信号是否复现；不按结果更换 evaluator | run contract + bundles + frozen corpus |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| R1 routing | S1 | contract | command | targeted routing/eval fixture | explicit requirement phrase and expected high tier | block | behavior suite pass；两个 instrumented cell 均实际路由 high |
| R2 burden fail-closed | S2,S3 | negative,positive | command | traceability + task-closeout positive/negative | validator exit code and named error | block | deterministic 正反例通过；两个 instrumented strict validator 均 pass |
| R3 no regression | S4 | regression | command | workflow eval + base smoke + source self-check | existing deterministic suite | block | 169 modularization contracts、base/full smoke、source self-check 均 pass |
| R4 T05 A/B | S5 | regression | artifact | four cells, acceptance probe, tests, corpus compare | frozen task/probe/base and independent evaluator | block | `/Users/lsy/trials/run2-t05-rerun-1bacc21/EVALUATION-T05-RERUN.md` |
| R5 confirmation | S6 | regression | artifact | second four cells, strict mechanism checks, cross-round compare | pre-registered serial order; unchanged 89-case evaluator | block | `/Users/lsy/trials/run2-t05-confirm-2-1bacc21/EVALUATION-T05-CONFIRM-2.md`；实验交付 PASS，停止条件未满足 |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | risk | routing docs/templates | define deterministic universal behavior-preservation route | R1,R3 | targeted parser/eval cases | completed |
| E2 | technical | shared routing + validators | close both standard-tier escape paths and harden burden errors | R1,R2 | targeted validator cases | completed |
| E3 | risk | behavior evals | add positive, negative, closeout-early-return regression coverage | R1-R3 | eval positive plus explicit negative failure | completed |
| E4 | technical | starter source | run syntax, full apply smoke, base smoke, source self-check; commit/push | R3 | required validation ladder | completed |
| E5 | story | T05 experiment workspaces | run Codex/Grok instrumented+bare and collect | R4 | four independent bundles | completed |
| E6 | story | evaluation artifacts | mechanical acceptance, frozen corpus compare, report | R4 | evaluator summary | completed |
| E7 | risk | second-run contract + fresh workspaces | pre-register order and freeze source/base/task/evaluator | R5 | digest and READY checks | completed |
| E8 | story | second-run T05 workspaces | run four cells serially and collect | R5 | four independent bundles | completed |
| E9 | story | second-run evaluation artifacts | rerun mechanical/strict/oracle checks and make cross-round decision | R5 | evaluator summary | completed |

## Technical Decision Notes
| item | value |
|---|---|
| Options considered | only document high route; only harden traceability; share one detector across routing, traceability and closeout |
| Decision | use one conservative universal behavior-preservation detector and enforce it at both traceability and closeout boundaries |
| Trade-offs | narrow phrase detection can miss exotic wording; explicit template field plus bilingual semantic fallback bounds that risk |
| User confirmation | confirmed |

| option_id | selected | equivalence_burden | witness / waiver |
|---|---|---|---|
| workflow-gate-fix | yes | not-applicable | no behavior-preservation contract; this task intentionally changes workflow routing behavior |

## Risks
- 语言检测过宽会给普通 compatibility 任务增加流程税；正反例必须同时覆盖。
- 只修 traceability 会被 closeout 早退绕过；两层必须共享同一判定。
- 真实实验结果受模型随机性影响；小样本只用于方向性复核，不声明统计显著。
- 首轮两个 instrumented 均命中 high + burden，且 89-case identity 均通过；但 `n=1` 不能证明一般性质量增益。
- 第二轮只检验首轮信号能否在独立采样中复现；不会因单格结果修改冻结 evaluator 或临时追加提示。
- 第二轮 high + burden 仍为 2/2，但 Grok instrumented 的 construction witness 被冻结反例证伪；当前门禁可强制 artifact 的存在与结构，不能自动证明其语义真实性。
- 预注册停止条件未满足；第三轮应先增强独立 falsification / reviewer 约束，再作为新范围预注册，不能在当前批次静默加样。
