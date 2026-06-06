# Task Plan

## Active Task Snapshot
- Active task id: `20260606-policy-auto-reviewer-runtime-policy-hardening`
- Current task: `20260606-policy-auto-reviewer-runtime-policy-hardening`
- User request: 全部修复多子 agent / Policy-Auto reviewer 规则中“用户明确要求子代理才可启动”的旧口径漂移。
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 修改多 agent 启动语义、reviewer assessment validator、role packet template、workflow details、code review 和 eval/smoke，会影响所有业务项目后续高风险、发布和外部影响任务的审查行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| PAR-A1 | 统一 Policy-Auto reviewer 语义。 | high / release / external-system 的内部只读 reviewer 不再因“缺少逐次用户授权”被跳过；项目级 policy-auto 是有效 start authority。 | behavior eval / smoke |
| PAR-A2 | 明确运行时工具政策阻断。 | 如果 system/developer/tool policy 不允许本轮调用 subagent，记录 `runtime-policy-blocked` 或 `explicit-delegation-required`，不得写成 `tool-unavailable` 或 no-auth skip。 | behavior eval |
| PAR-A3 | 强化 reviewer assessment validator。 | strict 模式拒绝 release/external-system preferred reviewer 的 no-authorization fallback；runtime-policy typed non-start 必须有 fallback 和 Role Review Summary。 | behavior eval |
| PAR-A4 | 收敛 reviewer packet 权限边界。 | packet 使用 `repo_write_scope=none` 和 packet-scoped result artifact，避免把 reviewer result artifact 误读成 repo 写权限。 | role packet validator / smoke |
| PAR-A5 | 清理旧术语和误导性测试标签。 | starter 文档、case-47、smoke 不再把内部 Policy-Auto reviewer 描述成必须逐次显式用户授权。 | rg / smoke |

## Scope
- In scope: `/home/lsy/code/codex-workflow` root workflow files and `starter-pack/project` base workflow files.
- Out of scope: business repos, Codex Home, deploy, commit, push, live external reviewer execution.

## Negative Constraints
- Do not make low / fast path use policy-auto reviewer.
- Do not allow external model reviewer under internal policy-auto.
- Do not allow implementation worker, write, deploy, DB write, push, external-write, or secrets access without explicit user authorization.
- Do not introduce a new workflow runner or second state source.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| PAR-S1 | release owner | release/external-system has preferred reviewer signals | assessment validator runs | no-authorization fallback fails | old "no user authorization" skip | PAR-A1, PAR-A3 | behavior eval | command | pass |
| PAR-S2 | main Codex | internal reviewer is policy-auto but runtime tool policy blocks subagent call | progress records assessment | result is `explicit-delegation-required` or `runtime-policy-blocked` with local fallback | mislabel as `tool-unavailable` | PAR-A2 | behavior eval | command | pass |
| PAR-S3 | reviewer packet validator | reviewer packet declares result artifact but no repo writes | packet validator runs | `repo_write_scope=none` is accepted | old `write_scope` ambiguity | PAR-A4 | smoke / behavior eval | command | pass |
| PAR-S4 | low-risk task | fast path task has no reviewer authorization | reviewer assessment validator runs | policy-auto reviewer start is rejected | multi-agent flow tax on low tasks | PAR-A1 | behavior eval | command | pass |
| PAR-S5 | maintainer | docs / eval / smoke are searched for old terms | residual scan runs | obsolete `explicit-user`, `Granted by`, old no-auth phrases are absent except allowed task/session authorization wording | cold-start learns old rule | PAR-A5 | rg / smoke | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| PAR-A1 Policy-Auto start authority | PAR-S1, PAR-S4 | command | reviewer assessment behavior eval | block | `cd starter-pack/project && .agents/evals/behavior/run_behavior_evals.py` |
| PAR-A2 runtime policy typed fallback | PAR-S2 | command | behavior eval runtime-policy blocked fixture | block | `cd starter-pack/project && .agents/evals/behavior/run_behavior_evals.py` |
| PAR-A3 validator strictness | PAR-S1, PAR-S2 | command | py_compile + workflow evals | block | commands in `progress.md` |
| PAR-A4 packet scope split | PAR-S3 | command | role packet validator + smoke | block | commands in `progress.md` |
| PAR-A5 terminology cleanup | PAR-S5 | command | rg residual scan + smoke | block | commands in `progress.md` |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message "全部修复" |
| Allowed write scope | `/home/lsy/code/codex-workflow` workflow/starter-pack/root files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: the user requested full remediation after a multi-agent audit; this implementation is deterministic workflow hardening and is verified by validators/evals/smoke.
- Fallback: py_compile, shell syntax, behavior eval, workflow eval, base smoke, starter contract, residual term scan.
