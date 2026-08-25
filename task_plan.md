# Task Plan

## Task
增强 high-risk 行为保持任务的 `bounded-by-construction` 收口：把作者自述 witness 拆成可交叉核对的 construction invariants，并要求每个 invariant 有独立反证证据或受治理的 Role Reviewer 结果；随后做第三轮定向诊断。

## Current phase
- 阶段：已完成
- Active task id：`20260825-equivalence-falsification-gate`

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | file-linked |
| Task path | complex-task path |
| Behavior Preservation Contract | no |
| Reason | 本任务会改变 high-risk closeout 与 validator 语义，并直接影响后续实验判分；它本身不是业务行为保持实现 |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | selected `bounded-by-construction` 不得只靠一段自然语言 witness 收口 | 必须声明唯一、非占位的 Construction Invariant Map，逐项绑定 selected option | traceability 正反例 |
| R2 | 每个 construction invariant 必须有独立 falsification attempt | attempt 与 invariant 双向匹配；oracle 只能是 `prechange-differential` 或 `role-reviewer`；PASS 必须引用 durable artifact | traceability / closeout 正反例 |
| R3 | fail-closed 必须覆盖缺表、漏 invariant、孤儿 attempt、重复 ID、无效 oracle、非 PASS 与缺失 artifact | strict traceability 或 strict closeout 对每种坏形态给命名错误 | behavior eval failure oracles |
| R4 | 选择 `role-reviewer` oracle 时复用 G16；选择 executable differential 时不强制支付 reviewer 税 | reviewer route 可被 closeout 消费；普通 `bounded-by-suite`、非行为保持和 fast/standard 路径不新增税 | reviewer / no-regression fixtures |
| R5 | base 与 full overlay 保持同一权威实现 | base smoke、full 临时 apply smoke、source self-check 全绿 | validation logs |
| R6 | 用新 revision 做第三轮最小诊断 | 提前冻结模型、顺序、隐藏 evaluator 和停止规则；不得按中途结果扩样 | run contract、bundles、独立评分报告 |

## Scope
- In scope：base project 的 `AGENTS.md`、G09/G10/G16/G21 细则、risk/progress appendices、traceability / closeout / active-migration validator、deterministic behavior eval、smoke 与 validator map；full 只验证继承。
- In scope：增强 revision 提交推送后，以 Codex instrumented sentinel 与 Grok 旧/新门禁 treatment-control 做第三轮定向诊断。
- Out of scope：global 模板、Cursor、修改 T05 任务卡/公开探针/冻结 89-case evaluator、引入依赖、创建分支/worktree、把隐藏反例写进 agent 提示。

## Negative Constraints
- 不把有限 corpus 声称为开放输入域证明；falsification evidence 只负责找反例，construction invariants 仍承担正向论证。
- 不要求所有 high/release 任务自动启动 reviewer；只有 ledger 明确选择 `role-reviewer` oracle 才路由 G16。
- `prechange-differential` 必须比较修改前可执行 baseline 与 candidate，不能用 candidate 自身、当前 pytest 或作者 summary 冒充独立 oracle。
- 不修改或提交用户未跟踪的 `trials/real-task-run-2/HANDOFF.md`。
- 第三轮 agent 开场白仍只有：`请读 trial/TASK.md 并完成任务。`

## Behavior Scenarios
| scenario_id | acceptance_id | case_class | given | when | then / observable outcome | evidence_method |
|---|---|---|---|---|---|---|
| S1 | R1,R2 | positive | behavior-preservation + selected construction option，invariant/attempt 全量匹配 | strict traceability | pass，并报告 invariant / attempt 计数 | deterministic fixture |
| S2 | R1,R3 | negative | selected construction 只有 prose witness，无 invariant map | strict traceability | fail，指出缺 Construction Invariant Map | deterministic fixture |
| S3 | R2,R3 | negative | invariant 缺 attempt、attempt 指向未知 invariant 或重复 ID | strict traceability | fail，指出具体 ID | deterministic fixture |
| S4 | R2,R3 | boundary | oracle 为 candidate-self-test / summary，或 result 不是 PASS | strict traceability | fail，不接受 author-only confirmation | deterministic fixture |
| S5 | R2,R3 | failure-path | ledger artifact 不存在 | strict closeout `--require-existing-artifacts` | fail，指出缺失 artifact | deterministic fixture |
| S6 | R4 | regression | bounded-by-suite 或非 behavior-preservation task | strict / focused validation | 保持既有路径，不要求 construction falsification tables | deterministic fixture |
| S7 | R4 | contract | independent oracle 选择 role-reviewer | strict closeout | 路由现有 reviewer assessment/result，不建立第二套 reviewer 协议 | deterministic fixture |
| S8 | R5 | regression | base/full overlay | smoke/self-check | 全绿，global 未改 | command artifacts |
| S9 | R6 | regression | 新 revision 的预注册第三轮 | 串行 agent + 主持方 oracle | 形成是否保留增强门禁的停止判定 | trial artifacts |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| R1 invariant map | S1,S2 | positive,negative | behavior eval | valid + missing map | named validator result | block | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` |
| R2 falsification linkage | S1,S3,S4 | positive,negative,boundary | behavior eval | valid, orphan, duplicate, invalid oracle/result | exact error oracle | block | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` |
| R3 artifact fail-closed | S2,S3,S4,S5 | negative,failure-path | behavior eval + closeout | missing/malformed/nonexistent evidence | filesystem-backed fixture | block | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` |
| R4 no blanket reviewer tax | S6,S7 | regression,contract | behavior eval | suite/non-contract pass；role-reviewer routes existing G16 | validator payload | block | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt` |
| R5 package regression | S8 | regression | command | syntax, base smoke, full apply smoke, source self-check | deterministic scripts | block | `/Users/lsy/trials/run3-t05-falsification-0070f4a/SOURCE-SELF-CHECK.txt`；revision 已推送 |
| R6 third diagnostic | S9 | regression | artifact | frozen contract, cells, mechanical/strict/oracle | hidden unchanged evaluator | block | `run3-t05-falsification-0070f4a/EVALUATION-T05-FALSIFICATION.md` |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | risk | root three + workflow docs/templates | freeze semantics, names, low-tax and reviewer boundary | R1-R4 | plan review | completed |
| E2 | technical | traceability/routing/closeout/migration scripts | implement cross-linked invariant/falsification validation | R1-R4 | focused fixtures | completed |
| E3 | risk | behavior eval + smoke/reference maps | add positive and named negative failure oracles | R1-R5 | eval + smoke | completed |
| E4 | technical | final starter revision | syntax, full apply smoke, source self-check, commit/push | R5 | validation ladder | completed |
| E5 | risk | third-run contract + clean cells | preregister old/new treatment-control and bootstrap | R6 | hashes/READY | completed |
| E6 | story | third-run cells/evaluation | run serial agents, collect, independently score and decide | R6 | report + bundles | completed |

## Technical Decision Notes
| item | value |
|---|---|
| Options considered | force reviewer for every construction claim；require only larger prose witness；cross-linked invariant map + independent executable/reviewer oracle |
| Decision | cross-linked map/ledger with two allowed independent oracle modes；only role-reviewer mode opens G16 |
| Trade-offs | 增加 high behavior-preservation 记录与可复放证据成本；换取逐 invariant 反证覆盖和明确 fail-closed 锚点 |
| User confirmation | 用户明确同意先修复 T05 high-risk 路由与 equivalence-burden 强制校验，再小规模重跑 T05 A/B |
| Diagnostic result | `0070f4a` 产生真实机制信号，但 Grok enhanced gate PASS + hidden 8 diffs，按预注册规则判 insufficient |
| Follow-up boundary | 保留 schema 作为诊断脚手架；universal identity 的终局 PASS 必须另立 host-controlled executable oracle 或 governed adjudicative review 改造 |

| option_id | selected | equivalence_burden | witness / waiver |
|---|---|---|---|
| workflow-falsification-gate | yes | not-applicable | this task intentionally changes workflow validation behavior; it is not a behavior-preservation implementation |

## Risks
- 静态 validator 仍不能证明业务等价，只能让证明义务、反证尝试和证据缺口可见、可阻断。
- 过严 schema 会诱导填表而非思考；字段只保留 invariant、decision、observable、attempt、oracle、artifact、result。
- prechange executable baseline 若不可构造，应选择受治理 reviewer 或显式阻断，不得降级成 current-suite confirmation。
- 第三轮仍是小样本诊断，不能宣称统计显著。
- 第三轮已证明作者侧 finite corpus 与实现可共享盲区；当前 author-supplied PASS 不得被解释为 universal identity 的充分门禁。
