# Task Plan

## Active Task Snapshot
- Active task id: `20260606-workflow-audit-hardening`
- Current task: `20260606-workflow-audit-hardening`
- User request: 全部修复优化最新多视角工作流审计发现，重点消除规则漂移、证据弱校验、references 覆盖风险和上下文污染。
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 修改 starter-pack validators、templates、references、eval/smoke 和同步脚本，会影响多个业务项目后续工作流执行。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| WAH-A1 | 收紧 release artifact source gate。 | risk-accepted 不能用 `allowed to ship=no` 放行；source manifest 有 schema；clean-source-build 有 clean evidence。 | workflow eval / smoke |
| WAH-A2 | 收紧 evidence / waiver / traceability。 | WAIVED 精确匹配 acceptance id；可显式检查 PASS 本地 artifact 存在；A1 不误匹配 A10。 | behavior eval |
| WAH-A3 | 收紧 reviewer / workflow trace。 | external-system 进入 reviewer assessment strict；trace artifact hash 可比对 `progress.md#Workflow Trace`。 | behavior eval / smoke |
| WAH-A4 | 收紧知识沉淀和历史检索。 | Knowledge Promotion 支持 strict trigger；历史检索报告缺 summary 的冷归档。 | behavior eval / py_compile |
| WAH-A5 | 保护项目长期知识和上下文边界。 | apply 同步默认不覆盖 `.agents/references/*`；根 repo 和 starter ignore 排除冷数据、Graphify、HAR/trace/browser artifact。 | shell syntax / smoke / contract |
| WAH-A6 | 同步文档和 eval。 | case-14、case-37、workflow-details、validator-map、总方案文档与当前规则一致。 | smoke / contract |

## Scope
- In scope: `/home/lsy/code/codex-workflow` starter-pack base files, root ignore files, root three files.
- Out of scope: business repos, Codex Home, commit/push, deployment, live LLM eval, new workflow runtime.

## Negative Constraints
- Do not introduce a dynamic workflow runner or second state source.
- Do not make live LLM eval part of default CI.
- Do not overwrite business project references by default.
- Do not make artifact existence checks retroactively fail old archives unless explicitly requested.
- Do not broaden fast path / standard workflow tax.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| WAH-S1 | release owner | release source is blocked and waiver says allowed to ship=no | release-source validator runs | validator fails | risk acceptance becomes fake pass | WAH-A1 | behavior eval | command | pass |
| WAH-S2 | evidence validator | ledger row A1 is WAIVED but waiver row is A10 | validator runs | validator fails | substring acceptance id match | WAH-A2 | behavior eval | command | pass |
| WAH-S3 | evidence validator | PASS artifact path is missing and strict artifact check is requested | validator runs | validator fails | pass summary hides missing artifact | WAH-A2 | behavior eval | command | pass |
| WAH-S4 | reviewer gate | external-system task has reviewer signals | reviewer assessment validator runs | strict assessment is required | external-system standard task skips review assessment | WAH-A3 | behavior eval / smoke | command | pass |
| WAH-S5 | trace artifact | derived trace hash differs from `progress.md#Workflow Trace` | trace consistency validator runs | validator fails | stale artifact claims provenance | WAH-A3 | py_compile / behavior coverage | command | pass |
| WAH-S6 | project sync | target has existing `.agents/references/*` and sync uses `--overwrite` only | apply script runs | reference file is skipped unless `--overwrite-references` is set | workflow sync overwrites long-term knowledge | WAH-A5 | shell syntax / contract | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| WAH-A1 release source hardening | WAH-S1 | command | run workflow eval release-source scenarios | block | `cd starter-pack/project && .agents/scripts/run-workflow-evals.sh` |
| WAH-A2 waiver / evidence hardening | WAH-S2, WAH-S3 | command | behavior eval exact waiver + artifact existence scenarios | block | `cd starter-pack/project && .agents/scripts/run-workflow-evals.sh` |
| WAH-A3 reviewer / trace hardening | WAH-S4, WAH-S5 | command | py_compile, behavior eval, smoke keywords | block | commands listed in `progress.md` |
| WAH-A4 knowledge / history hardening | WAH-S5 | command | py_compile + knowledge strict behavior eval | block | commands listed in `progress.md` |
| WAH-A5 context / sync boundary | WAH-S6 | command | shell syntax, starter contract, smoke ignore checks | block | commands listed in `progress.md` |
| WAH-A6 docs/eval sync | WAH-S1, WAH-S2, WAH-S3, WAH-S4, WAH-S5, WAH-S6 | command | base smoke + starter contract | block | commands listed in `progress.md` |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message "全部修复优化" |
| Allowed write scope | `/home/lsy/code/codex-workflow` workflow/starter-pack/root files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: current implementation follows completed multi-perspective audit findings; verification is deterministic and bounded.
- Fallback: py_compile, shell syntax, workflow eval, base smoke, starter contract.
