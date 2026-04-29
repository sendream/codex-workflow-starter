# Progress

## Status
- 当前阶段：已完成
- 更新时间：2026-04-28
- 结论：已完成现有工作流审计和低成本增强；只落地 IDs、evidence、`.agents/runs` 和 tooling-router 轻量策略网关，未引入重型运行时。

## Workflow Trace
| item | status | notes |
|---|---|---|
| Superpowers | used | `using-superpowers`、`brainstorming` 已读取；按项目规则轻量适配 |
| brainstorming | light | 用户已同意优化方向；本轮先审计再实现 |
| risk_tier | standard | starter-pack 工作流合同和脚本增强 |
| impact_scope | file-linked | 模板、router、smoke、README 联动 |
| read_before_decide | done | 修改前已读取当前 `task_plan.md`、核心模板、router、hooks |
| project-context | used | 已读取仓库 `AGENTS.md` 和 starter-pack 边界 |
| requirements-to-plan | not-needed | 不是业务需求转换 |
| planning-with-files | manual | 根三文件已切换到本任务 |
| tooling-map | read | 确认为轻量 policy 扩展点 |
| tooling-router | done | 已支持 approval-required、run artifact、ID payload 和旧表头兼容 |
| verification_matrix | drafted | 已写入 `task_plan.md` |
| Graphify | disabled | 不涉及刷新 |
| ship-check | done | 本地收口检查通过；无未验证阻断项 |
| code_review | done | local checklist + diff review 通过 |
| red_team | done | 未发现重型 runtime、hooks 自动扩张、Graphify 自动启用或状态双写 |
| sensitive_guard | not-needed | 本轮不执行敏感操作 |
| push_gate | not-needed | 用户本轮未要求 push |

## Completed
- [x] 审计当前三文件状态。
- [x] 审计 `tooling-router.py`。
- [x] 审计 full profile hooks。
- [x] 审计 Graphify 刷新和 stale 策略。
- [x] 确认不新增 workflow.yaml、LangGraph、CrewAI、OpenHands、OPA。
- [x] 更新 starter-pack 模板、router、runs 目录、README、方案文档和 smoke/eval。
- [x] 完成 base/full/browser/contract/eval/diff check 验证。

## In Progress
- none。

## Blocked By
- none。

## Changed Files Manifest
| repo | branch | base | path | type | notes |
|---|---|---|---|---|---|
| codex-workflow | main | 30b7795 | `task_plan.md` / `findings.md` / `progress.md` | workflow state | 本次任务状态、证据和收口结论 |
| codex-workflow | main | 30b7795 | `starter-pack/project/.agents/scripts/tooling-router.py` | script | 增加 approval/evidence/run artifact/ID payload，保持旧表头兼容 |
| codex-workflow | main | 30b7795 | `starter-pack/project/.agents/templates/task_plan.md` / `progress.md` | templates | 增加 IDs/evidence 和 Run Evidence |
| codex-workflow | main | 30b7795 | `starter-pack/project/.agents/references/tooling-map.md` | reference | 增加 Approval/Sandbox/Write scope/Network 轻量策略字段 |
| codex-workflow | main | 30b7795 | `starter-pack/project/.agents/runs/*` / `.graphifyignore` | local evidence contract | 新增 gitignored run evidence 目录并避免 Graphify 扫描 |
| codex-workflow | main | 30b7795 | `starter-pack/project/AGENTS.md` / `code_review.md` / skills | governance | 将 evidence、approval-required、Run Evidence 收口写入现有流程 |
| codex-workflow | main | 30b7795 | smoke/eval/README/方案文档 | docs/tests | 更新回归合同和使用说明 |

## Validation
| check | result | evidence |
|---|---|---|
| initial audit | pass | 已读取 `AGENTS.md`、三文件、router、hooks、Graphify、smoke/eval |
| shell syntax | pass | `bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh starter-pack/project/.agents/scripts/run-workflow-evals.sh starter-pack/scripts/apply-starter-pack.sh starter-pack/scripts/verify-starter-pack-contract.sh` |
| python syntax | pass | `python3 -m py_compile starter-pack/project/.agents/scripts/tooling-router.py starter-pack/project/.agents/scripts/validate-local-skills.py starter-pack/project/.agents/scripts/sensitive-command-guard.py` |
| base smoke | pass | `bash .agents/scripts/verify-workflow-smoke.sh` in `starter-pack/project` |
| workflow evals | pass | `sh .agents/scripts/run-workflow-evals.sh` in `starter-pack/project` |
| full profile smoke | pass | 临时 git repo 执行 `apply-starter-pack.sh --profile full --profile windows-browser-regression --merge-hooks --hook-root-strategy workspace-absolute` 后运行 `.agents/scripts/verify-workflow-smoke.sh` |
| windows browser regression smoke | pass | 同一临时 repo 运行 `.agents/scripts/verify-windows-browser-regression-smoke.sh` |
| starter-pack contract | pass | `bash starter-pack/scripts/verify-starter-pack-contract.sh` |
| diff whitespace | pass | `git diff --check` |
| legacy tooling-map compatibility | pass | 临时旧表头 `Tool Registry` 运行 `tooling-router.py --mode run`，验证默认 approval/sandbox、执行结果和 artifact |

## Run Evidence
| run_id | trace_id | tool / command | status | artifact | notes |
|---|---|---|---|---|---|
| run_smoke | trace_smoke | `tooling-router.py --mode run` smoke | pass | temp `.agents/runs/run_smoke/tooling-router-result.json` | base/full smoke 均覆盖 |
| run_approval | generated | `tooling-router.py --mode run` approval-required smoke | approval-required | temp `.agents/runs/run_approval/tooling-router-result.json` | 未传 `--approved` 时不执行命令，退出码 3 |
| run_legacy | trace_legacy | 旧 tooling-map 表头兼容验证 | pass | temp `.agents/runs/run_legacy/tooling-router-result.json` | 确认旧表头不崩、不误判审批 |

## Verification Waivers
- none。

## Browser / UI Evidence
- not-needed。

## Delivery Metadata
- Task ID：task_20260428_workflow_evidence_policy
- Run ID：run_20260428_current
- Trace ID：trace_workflow_evidence_policy
- Release note：建议记录“新增任务/运行 ID、证据化验证和 tooling-router 轻量策略网关”。
- Rollback：如验证失败，回退本次 starter-pack 模板、router、runs 目录和 smoke/eval 改动。

## Next Action
- 等用户确认是否需要提交、推送或同步到 Codex Home / 业务项目。

## Handoff
- 当前阶段：已完成。
- 已完成：现有工作流审计、模板/脚本/文档/smoke/eval 更新和完整本地验证。
- 正在做：none。
- 下一步：等用户确认提交、推送或同步。
- 必须先读的文件：`task_plan.md`、`findings.md`、`starter-pack/project/.agents/scripts/tooling-router.py`、`starter-pack/project/.agents/references/tooling-map.md`。
- 归档建议：完成后复制三文件到 `.agents/tasks/20260428-workflow-evidence-policy/`。
- 归档状态：not-archived
- 当前最大风险：未同步 Codex Home 和业务项目；这是有意等待用户确认，避免自动污染其他环境。
