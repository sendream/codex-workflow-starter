# Progress

> Core template for the current active task. Copy this file to project-root `progress.md`; appendices under `.agents/templates/appendices/` are snippets only and must be copied back into root `progress.md` when triggered.
> Record ownership: `routing-planning.md#Record Ownership`. Keep actual scope and acceptance here; link requirements and existing command receipts instead of copying them.

## Current Status
- 当前阶段：未开始 / 理解中 / 规划中 / 执行中 / 验证中 / 已完成
- Active task id：`待填写`
- Lifecycle state：planned / in_progress / verifying / ready_to_submit / submitted / archived / blocked / deferred / cancelled
- Template scale：compact / normal / full
- Current focus：待填写
- Next Action：待填写
- Blocked By：none / 待填写

## Changed Files Manifest
> 可直接引用已有实际 diff / 文件清单；有未提交修改时注明对应工作区或已有校验和，不能仅用 HEAD 声称唯一绑定当前代码。下表只在没有可复用清单或需要解释差异时填写。
| path | type | reason |
|---|---|---|
| 待填写 | source / test / docs / config / generated / workflow | 待填写 |

## Validation
> 已有回执 / manifest 保存命令、退出码和结果时，验收表直接引用该路径，本节可省略或只留引用；不要再填写一份命令结果表。仅无可复用记录的必要人工结果在这里维护一次。缺失或无效证据不能成为 PASS，命令 PASS 仍遵守既有 manifest 合同。
| command | exit_code | result | artifact |
|---|---:|---|---|
| 待填写 | 待填写 | pass / fail / skipped / waived | `.agent-state/runs/<run_id>/manifest.json` / manual QA note only / not-needed |

## Acceptance Evidence
> 常规验收状态的唯一维护处。严格流程启用 `Final Evidence Ledger` 后，本节只写“见 Final Evidence Ledger”或省略，不维护第二张状态表。evidence 直接引用已有回执 / manifest，不复写命令结果。
| acceptance_id | scenario_id | evidence | status | notes |
|---|---|---|---|---|
| R1 | not-needed / S1 | command / artifact / manual QA note only / not-needed | PASS / FAIL / WAIVED / NOT-RUN | 待填写 |

## Diff-to-Plan
| check | status | evidence / notes |
|---|---|---|
| changed files match Scope | pending / pass / fail | 待填写 |
| Negative Constraints respected | pending / pass / fail | 待填写 |
| unexpected files explained | pending / pass / fail / not-needed | 待填写 |

## Appendix Triggers
Copy matching snippets from `.agents/templates/appendices/` back into root `progress.md` when triggered:

| trigger | appendix |
|---|---|
| workflow-source change, or explicit path-consistency / trajectory debug | `progress.workflow-trace-appendix.md` |
| high/release evidence, strict closeout, command PASS evidence | `progress.evidence-waiver-appendix.md` |
| release artifact / external-system deploy package | `progress.release-appendix.md` |
| Role Reviewer assessment / policy-auto reviewer | `progress.reviewer-appendix.md` |
| Structural Index / Graphify / CodeGraph used | `progress.structural-index-appendix.md` |
| real project workflow feedback / trajectory candidate | `progress.trace-to-eval-appendix.md` |
| derived report / gate / review requires explicit human decision | `progress.human-decision-appendix.md` |
| workflow-source mechanism, validator, eval, template, or evolution candidate changes | `workflow-source-change-attribution.md` |

## Handoff
> 阶段末维护一次：引用已有 diff / 回执，省略空项。已授权的下一阶段直接继续；局部完成不等于整个任务完成。
- Current phase:
- Completed:
- Location / decisions:
- Validation: 见本文件既有证据位置或回执
- Remaining:
- Risks:
- 下一步：具体起点、动作和验证/停止条件；新增授权单列
