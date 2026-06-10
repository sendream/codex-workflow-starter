# Task Plan

## Active Task Snapshot
- Active task id: `20260611-workflow-rule-convergence`
- Current task: `20260611-workflow-rule-convergence`
- User request: 修复本轮多视角审查指出的工作流冲突、validator 漏洞、full profile 漂移和流程税问题。
- Current phase: completed.

## Risk Tier
- Tier: high
- Impact Scope: workflow-source-repo
- Reason: 修改 starter-pack base/full 模板、validators、eval fixtures、ship-check 和 root handoff，影响所有业务项目复制后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| WC-A1 | review-only / plan-only 必须先于 complex-task 和 planning-with-files，避免审查任务误写三文件。 | `AGENTS.md` 和 `planning-with-files` 都明确只读优先。 | smoke |
| WC-A2 | Risk Tier / Impact Scope 触发口径统一，`external-system` 不再被写成 Risk Tier。 | high/release 或 Impact Scope=external-system 的表述统一。 | smoke / diff review |
| WC-A3 | reviewer / campaign 权限与预算校验更硬。 | allowed_actions 不得含写入/部署/secret；runtime_enforced_budget 必填；external sanitizer 需 schema/hash。 | behavior eval |
| WC-A4 | Evidence/Waiver validator 不把命令文本或模板占位误判为有效证据。 | 命令中的 `tests/foo.py` 不算 artifact；模板默认 skipped。 | behavior eval |
| WC-A5 | full profile 不再覆盖 base smoke。 | full 只新增 `verify-workflow-smoke-full.sh`，临时 full 安装后 base+full smoke 通过。 | full profile smoke |
| WC-A6 | ship-check 降低 standard 流程税但保留协作、commit granularity、Push Gate 基础检查。 | Core / High-risk Addendum / Release Extension 分层，smoke 通过。 | base smoke |
| WC-A7 | root 三文件同步当前任务。 | task_plan/findings/progress active id 一致，且最终证据使用持久 artifact。 | active migration validator / evidence validator |
| WC-A8 | `report-write-only` 必须只允许写指定报告 artifact，不能被误判为实现授权。 | review authorization validator 接受 report-only artifact scope，并拒绝源代码/三文件写入范围。 | behavior eval / root validator |
| WC-A9 | Knowledge Promotion 模板和 validator 不能漂移。 | `reason / owner`、`reason` 都能被解析；`none/not-needed` 作为决策值不被当成占位。 | behavior eval / validator |
| WC-A10 | 多 reviewer 自动或显式启动必须有真实预算/范围，不能靠字段名或 `scope` 误过。 | 显式多 reviewer 无预算失败；policy-auto brief-invalid fallback 不被 runtime budget 误伤。 | behavior eval |
| WC-A11 | self-check / CI 必须覆盖 full-only smoke，防止 full profile 再次漂移。 | workflow self-check 和 GitHub workflow 都运行 base smoke + full-only smoke，并拒绝 stale full-profile fork。 | self-check / diff review |
| WC-A12 | replayable evidence 和 campaign runtime budget 规则要支持真实 artifact 写法。 | 嵌入式 local artifact path 通过；单值 runtime budget 通过；campaign manifest 模板含 runtime budget。 | behavior eval / role packet validator |
| WC-A13 | `Impact Scope=external-system` 即使 Risk Tier=standard 也必须触发 strict evidence/waiver gate。 | standard external-system 缺 Final Evidence Ledger 时 validator 失败。 | behavior eval |
| WC-A14 | 根三文件的最终证据必须能在 clean checkout 复核，不依赖 ignored `.agent-state` 原始日志。 | Final Evidence Ledger 指向 tracked evidence summary。 | root validators / tracked evidence |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
  - `starter-pack/project/.agents/skills/ship-check/SKILL.md`
  - `starter-pack/project/.agents/templates/*`
  - `starter-pack/project/.agents/scripts/validate-*.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/profiles/full/*`
  - root `task_plan.md` / `findings.md` / `progress.md`
- Out of scope:
  - Business project synchronization.
  - Git commit / push unless separately requested.
  - Adding a dynamic runner, new memory runtime, external reviewer default, or second state source.

## Negative Constraints
- Do not weaken read-only reviewer boundaries.
- Do not make full profile a forked copy of base smoke.
- Do not make templates fail populated-task validators by default.
- Do not allow command text to satisfy replayable evidence requirements.
- Do not restore release-level flow tax for ordinary standard tasks.
- Do not write business-project facts into starter templates.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| WC-S1 | reviewer task | user asks review/audit/plan-only | route task | no three-file creation/update unless explicit write authorization | boundary | review-only preempts complex-task | WC-A1 | smoke | shell smoke | pass |
| WC-S2 | workflow validator | role packet allowed_actions includes write/push/secrets | validate role packet | validator fails | negative | read-only boundary | WC-A3 | behavior eval | Python runner | pass |
| WC-S3 | workflow validator | external reviewer sanitizer only says status=pass | validate campaign | validator fails without schema/hash fields | negative | external reviewer safety | WC-A3 | behavior eval | Python runner | pass |
| WC-S4 | evidence validator | PASS row only has `pytest tests/test_api.py -q` | validate evidence ledger | validator fails as evidence-free PASS | negative | command text not artifact | WC-A4 | behavior eval | Python runner | pass |
| WC-S5 | full starter profile | apply base+full to temp project | run full-only smoke | base smoke remains authoritative and full-only checks pass | regression | no full fork | WC-A5 | smoke | temp install | pass |
| WC-S6 | report-only audit | user asks for a report artifact, not implementation | validate review authorization | only report artifact scope is allowed; task/source writes fail | boundary | no accidental implementation authorization | WC-A8 | behavior eval | Python runner | pass |
| WC-S7 | knowledge promotion | findings template uses `reason / owner` or `reason` | validate knowledge promotion | validator accepts real decisions including none/not-needed | regression | template/validator drift | WC-A9 | behavior eval | Python runner | pass |
| WC-S8 | multi-reviewer assessment | explicit multi-reviewer request lacks budget/time/token signal | validate reviewer assessment | validator fails instead of treating field names or `scope` as budget | negative | uncontrolled fan-out | WC-A10 | behavior eval | Python runner | pass |
| WC-S9 | CI/self-check | full profile smoke changes | run workflow self-check / CI definition review | base smoke and full-only smoke are both required; stale fork is rejected | regression | stale full fork | WC-A11 | self-check | saved artifact | pass |
| WC-S10 | evidence and campaign metadata | PASS row cites local artifact path or role packet uses `hard-timeout` | validate evidence / role packet | valid embedded artifact path and normalized runtime budget pass | regression | false negative prevention | WC-A12 | behavior eval | Python runner | pass |
| WC-S11 | evidence strict trigger | Risk Tier=standard and Impact Scope=external-system | validate evidence waivers | missing Final Evidence Ledger fails | negative | external-system cannot bypass strict evidence | WC-A13 | behavior eval | Python runner | pass |
| WC-S12 | handoff evidence | root progress cites evidence artifacts | validate with require-existing-artifacts | tracked evidence summary exists in repo | regression | ignored `.agent-state` cannot be sole evidence | WC-A14 | root validators | tracked artifact | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| WC-A1 read-only routing | WC-S1 | boundary | smoke | AGENTS + planning-with-files checks | block | pass |
| WC-A3 reviewer/campaign hardening | WC-S2, WC-S3 | negative | behavior eval | unsafe allowed_actions, shallow sanitizer, nested forbidden fields fail | block | pass |
| WC-A4 evidence validator precision | WC-S4 | negative | behavior eval | command text fails; template skipped | block | pass |
| WC-A5 full profile no fork | WC-S5 | regression | temp full install | base smoke and full-only smoke pass | block | pass |
| WC-A6 ship-check tiering | WC-S1 | boundary | base smoke | core/addendum/release sections and required signal words | block | pass |
| WC-A2 trigger wording alignment | WC-S1 | boundary | smoke / diff review | Risk Tier and Impact Scope wording stays distinct | block | pass |
| WC-A7 root handoff sync | not-needed | regression | active migration + evidence validators | root active id and evidence artifacts are durable | block | pass |
| WC-A8 report-write-only boundary | WC-S6 | boundary | behavior eval / validator | report-only scope accepted; implementation scope remains blocked | block | pass |
| WC-A9 knowledge promotion drift | WC-S7 | regression | behavior eval / validator | template headers and decisions parse consistently | block | pass |
| WC-A10 reviewer budget strictness | WC-S8 | negative | behavior eval | no-budget multi-reviewer request fails | block | pass |
| WC-A11 full smoke in self-check / CI | WC-S9 | regression | self-check / diff review | full-only smoke is run in source self-check and CI; stale fork rejected | block | pass |
| WC-A12 evidence/runtime budget precision | WC-S10 | regression | behavior eval | embedded artifact path and normalized budget pass | block | pass |
| WC-A13 external-system strict evidence | WC-S11 | negative | behavior eval | standard external-system without ledger fails | block | pass |
| WC-A14 tracked root evidence | WC-S12 | regression | root validators | ledger artifact is tracked evidence summary | block | pass |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `AGENTS.md`, `planning-with-files` | add review-only pre-routing | audit finding | no write unless explicit implementation authorization | WC-A1 | smoke | pass | yes |
| reviewer/campaign validators | harden policy, budget, sanitizer, nested forbidden fields | audit finding | stricter deterministic validators | WC-A3 | behavior eval | pass | yes |
| evidence validator | template skip and command-path precision | audit finding | fewer false positives / overclaims | WC-A4 | behavior eval | pass | yes |
| full profile | replace forked smoke with full-only smoke | full profile drift | base smoke preserved | WC-A5 | temp install smoke | pass | yes |
| ship-check | split core/high-risk/release sections | process-tax finding | lower standard task overhead with key gates retained | WC-A6 | smoke | pass | yes |
| review authorization / knowledge promotion / reviewer assessment | close follow-up S1 drift | multi-agent review findings | report-only mode, header-compatible promotion, strict multi-reviewer budget | WC-A8, WC-A9, WC-A10 | behavior eval / validators | pass | yes |
| self-check / CI / evidence precision | close follow-up S1/S2 drift | multi-agent review findings | full-only smoke in source checks; embedded artifact evidence accepted | WC-A11, WC-A12 | self-check / behavior eval | pass | yes |

## Evidence required before done
- [x] Python syntax compile for modified validators and behavior runner.
- [x] `bash -n` for modified smoke scripts.
- [x] Base smoke from `starter-pack/project`.
- [x] Python behavior eval runner.
- [x] `run-workflow-evals.sh`.
- [x] Full profile temp install + `verify-workflow-smoke-full.sh`.
- [x] `git diff --check`.
- [x] Root active task validators after three-file sync.

## Risks
- Stricter packet/campaign validators may surface legacy campaign artifacts; intended as current artifact hardening, not legacy migration blocker.
- Evidence validator command-path precision may require users to capture stdout/stderr artifacts instead of relying on terminal summaries.
