# Task Plan

## Active Task Snapshot
- Active task id: `20260607-dynamic-agent-integration-plan`
- Current task: `20260607-dynamic-agent-integration-plan`
- User request: 把 dynamic agent 深度融合调研后的技术方案详细写下来，并提交推送。
- Current phase: documentation / validation.

## Risk Tier
- Tier: standard
- Impact Scope: file-linked
- Reason: 本轮只新增仓库级方案文档，并同步根三文件；不修改 starter-pack 执行规则、validator、模板或业务项目。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| DAI-A1 | 写入 dynamic agent 深度融合技术方案。 | 文档说明外部经验、当前吸收程度、缺口、目标架构、触发策略、campaign artifact、model profile、eval 和路线图。 | doc review / grep |
| DAI-A2 | 避免把方案误写成当前执行 gate。 | 文档明确 proposal / deferred implementation，不改 starter-pack 规则，不创建 runner 或第二状态源。 | doc review / git diff |
| DAI-A3 | 记录 role-based model profile 后续优化。 | `findings.md` 保留 deferred backlog，并在本方案中给出 profile 设计。 | knowledge validator |
| DAI-A4 | 提交并推送方案。 | commit 包含方案文档和根三文件更新，push 到远端。 | git status / git push |

## Scope
- In scope: `/home/lsy/code/codex-workflow/docs/dynamic-agent-integration-plan.md`、根 `task_plan.md`、`findings.md`、`progress.md`。
- Out of scope: starter-pack 执行规则、business repos、Codex Home、deploy、live reviewer、dynamic workflow runner。

## Negative Constraints
- 不把技术方案写进 starter-pack 变成当前执行规则。
- 不引入 default dynamic runner、LangGraph / CrewAI / AutoGen runtime 或第二状态源。
- 不修改业务项目。
- 不运行 live LLM eval 或外部 reviewer。
- 不提交未说明的历史脏文件；保留本轮相关变更。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| DAI-S1 | workflow maintainer | current workflow has policy-auto reviewer governance | dynamic-agent plan is documented | plan distinguishes governance already done from productivity gaps | overclaim that current integration is complete | DAI-A1 | doc review | manual / grep | pending |
| DAI-S2 | future implementer | reads the plan before changing starter-pack | plan provides phased rollout and non-goals | implementation can start from P1 campaign templates/validator, not runtime | accidental runner or second state source | DAI-A2 | doc review | manual / grep | pending |
| DAI-S3 | cost optimizer | wants cheaper subagent models | plan defines model profiles and safety constraints | cheap profiles cannot final-pass release/security without metrics | unsafe model downgrade | DAI-A3 | knowledge validator | command | pending |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| DAI-A1 technical plan exists | DAI-S1 | file check | `docs/dynamic-agent-integration-plan.md` exists and covers key sections | block | pending |
| DAI-A2 no starter execution change | DAI-S2 | git diff | only docs/root three-file state changed | block | pending |
| DAI-A3 deferred model profiles recorded | DAI-S3 | command | `validate-knowledge-promotion.py` strict pass | block | pending |
| DAI-A4 git delivery | not-needed | command | commit and push complete | block | pending |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message "把技术方案详细写下来，然后提交并推送" |
| Allowed write scope | `/home/lsy/code/codex-workflow` docs and root task state files |
| Prohibited actions | business-code-write / deploy / external-write / starter-pack rule changes |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: no.
- Trigger decision: not-needed.
- Authorization scope: none.
- Start required: no.
- Reason: documentation-only plan task; no high/release rule implementation in this turn.
- Fallback: local document review, git diff, knowledge-promotion validator.
