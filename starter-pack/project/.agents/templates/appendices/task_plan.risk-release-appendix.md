# Task Plan Appendix: High-Risk / Release / Reviewer

> Snippet only. Copy relevant sections into root `task_plan.md` when triggered; this file is not task state.

## Affected Source Roots
| root_id | repo_id | source_root | reason | structural_index_provider | evidence expectation |
|---|---|---|---|---|---|
| 待填写 | 待填写 | `.` | 待填写 | none / graphify / codegraph / both | 待填写 |

## Technical Decision Notes
| item | value |
|---|---|
| Options considered | 待填写 |
| Decision | 待填写 |
| Trade-offs | 待填写 |
| User confirmation | confirmed / assumed / pending / not-needed |

> 行为保持型方案先答：对每个进入新路径的输入，能否不依赖样例执行、仅凭局部不变量
> 证明输出等价？若不能，输入/输出域是否由合同定义为有限闭集且逐项穷尽？
> 测试数量、当前 corpus、fuzz、branch coverage 都不构成闭集证明。

| option_id | selected | equivalence_burden | witness / waiver |
|---|---|---|---|
| 待填写 | yes / no | bounded-by-construction / bounded-by-suite / unbounded-enumeration / not-applicable | 待填写 |

witness / waiver 按 burden 取义：`bounded-by-construction` 写局部不变量；`bounded-by-suite` 写有限闭集定义与穷尽方式；`unbounded-enumeration` 的非选中行写开放域来源，选中行写开工 waiver 理由。

`Behavior Preservation Contract=yes` 时此表是 strict closeout 的强制项：必须且只能有一个 `selected=yes`，每行 burden 与 witness / waiver 都必须完整，所选行不得为 `not-applicable`。自报 `low / standard` 不会降级此门禁，反而会因 Risk Tier 不足而失败。

非行为保持任务固定写单行：`| not-applicable | yes | not-applicable | no behavior-preservation contract |`。

## Construction Invariant Map
> 仅当行为保持任务所选方案为 `bounded-by-construction` 时复制并填写。每行是一个可单独反证的证明义务；`invariant_id` 唯一，`option_id` 必须等于上表所选方案，`falsification class` 使用非正向 case class。有限 corpus 只能用于尝试证伪，不能代替 proof obligation。

| invariant_id | option_id | changed decision / skipped work | preserved observable | proof obligation | falsification class |
|---|---|---|---|---|---|
| 待填写 | 待填写 | 待填写 | 待填写 | 待填写 | negative / boundary / regression / compatibility / permission-deny / failure-path / property / contract |

每个 invariant 必须在 `progress.md#Equivalence Falsification Ledger` 至少有一个独立 attempt。若无法构造修改前可执行 baseline，改用受治理的 `role-reviewer`，或阻断收口；不得把 candidate 自测、当前 suite 或作者 summary 记为独立 oracle。

## Multi-Agent Planning Challenge
> Planning only: record whether a read-only challenge is needed and what it should ask. Results and main Codex disposition belong in `progress.md#Role Review Summary`.

| role | trigger | review_mode | start_intent | handoff_status | packet_intent | challenge question |
|---|---|---|---|---|---|---|
| not-needed / requirements / plan-consistency / architecture / qa / security / release / knowledge / docs-api / mixed | not-needed / high / release / field-contract / auth / data-flow / user-request | not-needed / assessment-only / policy-auto-readonly / explicit-delegation-required / external-opt-in | not-needed / preferred / required-if-policy-allowed / blocked | not-needed / to-progress / not-created / deferred / blocked | planned-under-progress / not-created / not-needed | 待填写 |

## Release / External-System Planning
| item | value |
|---|---|
| release artifact expected | yes / no |
| source mode candidate | clean-source-build / source-manifest-build / allowed-diff-build / blocked / not-needed |
| rollback point | 待填写 / not-needed |
| S0/S1 red-team focus | 待填写 / not-needed |
