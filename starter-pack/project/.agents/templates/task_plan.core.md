# Task Plan

> Core template for the current active task. Copy this file to project-root `task_plan.md`; appendices under `.agents/templates/appendices/` are snippets only and must be copied back into root `task_plan.md` when triggered.
> Only when project `AGENTS.md` selects the complex path. Record ownership: `routing-planning.md#Record Ownership`; do not create this file just to investigate an unknown root cause.

## Task
一句话说明这次任务要解决什么问题。

## Current phase
- 阶段：理解中 / 规划中 / 执行中 / 验证中 / 收口中 / 已完成
- Active task id：optional / 待填写

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | low / standard / high / release |
| Impact Scope | visible / file-linked / cross-package / external-system |
| Task path | fast path / complex-task path |
| Reason | 待填写 |

## Requirement Contract
> 来源：指向当前有效的原始需求及明确授权的修订（路径 / 链接 / 会话定位）。`requirement` 引用来源条目，`acceptance` 使用稳定验收 ID；只有来源尚未落地的已授权澄清写在这里。`evidence` 引用 progress 的验收章节，不复制需求或执行结果。
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | 待填写 | 待填写 | 待填写 |

## Scope
- In scope:
- Out of scope:

## Negative Constraints
- 待填写

## Verification Matrix
> 只维护计划检查、风险类别与 oracle 来源；通过稳定验收 ID 和 evidence 路径引用 `progress.md#Acceptance Evidence` 或 `progress.md#Final Evidence Ledger`。不要把执行结果同步回本表；需求变化时仍重审受影响的验证计划。
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| 待填写 | not-needed / S1 | positive / negative / boundary / regression / compatibility / permission-deny / failure-path / property / contract / not-needed | command / artifact / manual QA / not-needed | 待填写 | requirement / existing behavior / fixture / human domain / not-needed | block / warn / not-needed | 待填写 |

## Execution Table
> `acceptance` 引用验收 ID；`verify` 引用 Verification Matrix 对应行，不重复维护检查清单或命令结果。
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | story / risk / technical | 待填写 | 待填写 | 待填写 | 待填写 | pending |

## Appendix Triggers
Copy matching snippets from `.agents/templates/appendices/` back into this root file when triggered:

| trigger | appendix |
|---|---|
| behavior / example contract, field contract, unclear negative or boundary behavior | `task_plan.behavior-appendix.md` |
| high/release, external-system, release artifact, role reviewer, structural-index query | `task_plan.risk-release-appendix.md` |
| defect / regression / production issue | `task_plan.defect-appendix.md` |

## Risks
- 待填写
