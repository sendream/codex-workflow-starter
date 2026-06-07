# Task Plan

## Active Task Snapshot
- Active task id: `20260607-dynamic-agent-campaign-hardening`
- Current task: `20260607-dynamic-agent-campaign-hardening`
- User request: 根据多 agent 审查发现，全面修复 dynamic agent campaign 方案和实现中的 validator / eval / 文档一致性问题。
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 这次修改加硬 multi-agent campaign、role packet、trajectory fixture 和 smoke/eval 规则，影响后续高风险 reviewer campaign 的边界和回归判断。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| DACH-A1 | campaign validator 必须验证外部 reviewer sanitizer 与 packet validator artifact 不是形式字段。 | 外部 sanitizer / packet validator artifact 必须存在、位于 `.agent-state/runs/...`，并报告 pass。 | behavior eval / smoke |
| DACH-A2 | campaign validator 必须约束 role review 输出、selected roles、disposition 和预算字段。 | `selected_roles` 与 `role_reviews` 对齐；每个 role 有 result 和 main disposition；disposition summary 不可变成 tracker；token budget 不接受 `unavailable`。 | behavior eval |
| DACH-A3 | role review packet validator 必须检查 role-review-result 输出契约和状态源语义。 | result role 与 Agent Brief 对齐；finding 包含 linked ids / claim / disposition；state_source_policy 必须表达禁止第二状态源。 | behavior eval |
| DACH-A4 | trajectory fixture 必须被 deterministic eval 消费。 | behavior runner 校验 `.agents/evals/trajectory/*.json` schema 和 dynamic campaign 关键 expected / forbidden events。 | behavior eval |
| DACH-A5 | 文档、模板、case、smoke 与当前实现一致。 | case-49 / dynamic-agent plan / role packet / campaign templates / smoke 字符串与硬化规则一致。 | smoke / workflow eval / diff review |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/validate-dynamic-agent-campaign.py`
  - `starter-pack/project/.agents/scripts/validate-role-review-packet.py`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-49-dynamic-agent-campaign.md`
  - `starter-pack/project/.agents/templates/role-review-packet.md`
  - `starter-pack/project/.agents/templates/multi-agent-campaign.md`
  - `starter-pack/project/.agents/templates/campaign-manifest.json`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/profiles/full/project/.agents/scripts/verify-workflow-smoke.sh`
  - `docs/dynamic-agent-integration-plan.md`
  - root `task_plan.md` / `progress.md` / `findings.md`
- Out of scope:
  - Default dynamic workflow runner.
  - Live LLM eval.
  - Business repo sync.
  - Codex Home changes.
  - Real reviewer spawning.
  - Role model profile implementation.

## Negative Constraints
- Do not create root `workflow-plan.json`, `workflow-run.json`, `workflow_trace.json`, or root `campaign-manifest.json`.
- Do not make campaign artifacts authoritative task state.
- Do not let campaign artifacts grant write, deploy, push, DB write, external-write, or secrets access.
- Do not weaken external reviewer standing opt-in, sanitizer-pass artifact, packet validator artifact, or main disposition requirements.
- Do not make campaign required for single reviewer or ordinary high tasks.
- Do not modify business repositories in this task.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| DACH-S1 | external reviewer path | campaign selects Gemini / Claude / third-party reviewer | validates campaign | opt-in plus sanitizer artifact must exist and report pass | opt-in alone / sanitizer fail | DACH-A1 | behavior eval | command | pass |
| DACH-S2 | multi-reviewer campaign | release + external-system campaign selects release/security reviewers | validates campaign | selected roles match role reviews; each packet validator artifact and result exist; each has main disposition | selected role mismatch / missing result / missing disposition | DACH-A2 | behavior eval | command | pass |
| DACH-S3 | future cost optimization | campaign records token budget | validates campaign | token budget is low/medium/high/exact or numeric, not unavailable | unavailable as fake budget | DACH-A2 | behavior eval | command | pass |
| DACH-S4 | role reviewer output | reviewer returns result JSON | validates packet | role and required finding fields match Agent Brief / Output Contract | missing linked ids / claim / disposition | DACH-A3 | behavior eval | command | pass |
| DACH-S5 | trajectory fixture maintainer | trajectory JSON files exist | runs behavior eval | static fixture schema and dynamic campaign expected/forbidden events are consumed | fixture file exists but no eval consumes it | DACH-A4 | behavior eval | command | pass |
| DACH-S6 | workflow maintainer | reads docs/templates/case/smoke | runs smoke/eval | wording matches current implementation; no hidden runner or second state source | stale case / smoke drift | DACH-A5 | smoke / workflow eval | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| DACH-A1 sanitizer and packet artifacts are real pass artifacts | DACH-S1 | command | behavior eval external-no-sanitizer / no-opt-in / sanitizer-fail / packet-validator-fail fixtures | block | PASS |
| DACH-A2 campaign role, disposition, and budget consistency | DACH-S2, DACH-S3 | command | behavior eval missing-result / missing-disposition / selected-role-missing / three-no-budget / disposition-tracker fixtures | block | PASS |
| DACH-A3 role packet output and state-source semantics | DACH-S4 | command | behavior eval invalid result contract and reversed state_source_policy fixtures | block | PASS |
| DACH-A4 trajectory fixtures are consumed | DACH-S5 | command | behavior runner schema check over `.agents/evals/trajectory/*.json` | block | PASS |
| DACH-A5 docs/templates/smoke/eval aligned | DACH-S6 | command | py_compile, shell syntax, base smoke, full profile smoke, workflow eval, root strict validators | block | PASS |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message `全部开始修复` after multi-agent review findings |
| Allowed write scope | `/home/lsy/code/codex-workflow` starter-pack campaign validators/evals/templates/docs and root three files |
| Prohibited actions | business-code-write / deploy / external-write / live-reviewer / default-runner / Codex Home write |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: not-needed.
- Start required: no.
- Reason: this implementation directly remediates the immediately preceding multi-agent review findings; no new independent factual scope appeared after the fixes.
- Fallback: deterministic behavior eval, base/full smoke, workflow eval, root strict validators, and `git diff --check`.
