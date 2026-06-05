# Task Plan

## Active Task Snapshot
- Active task id: `20260605-workflow-trace-consistency`
- Current task: `20260605-workflow-trace-consistency`
- User request: 按收敛后的 Dynamic Workflow / Agent Eval 方案实施优化：吸收 trajectory / tool-use eval，不引入默认 runner、第二状态源或 live LLM CI。
- Current phase: validation complete.

## Risk Tier
- Tier: high
- Impact Scope: starter-pack workflow governance
- Reason: 修改 starter-pack validator、模板、reference、eval/smoke；影响后续 high/release workflow path 校验。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| WTC-A1 | 新增 deterministic Workflow Trace consistency validator。 | 能检查 `progress.md` Workflow Trace 与 reviewer、release-source、review-only、Graphify 等现有 section/artifact 的一致性。 | behavior eval / smoke |
| WTC-A2 | 不引入默认 dynamic workflow runner 或第二状态源。 | 文档和模板明确 root `workflow_trace.json` / `workflow-plan.json` / `workflow-run.json` 禁止；派生 trace 只能在 `.agent-state/runs/<run_id>/`。 | validator / eval |
| WTC-A3 | 增加静态 trajectory fixtures。 | `.agents/evals/trajectory/` 记录 expected / forbidden events，不启动 live LLM。 | smoke / eval |
| WTC-A4 | 接入现有 validator map、smoke 和 workflow eval。 | `verify-workflow-smoke.sh` 与 `run-workflow-evals.sh` 通过，且至少包含反向失败场景。 | command |

## Scope
- In scope: `/home/lsy/code/codex-workflow/starter-pack/project` scripts, templates, references, eval cases, behavior runner, smoke/eval shell; root three files.
- Out of scope: business repos, Codex Home, commits/pushes, external model setup, live LLM eval, new workflow runtime/runner.

## Negative Constraints
- Do not add Claude Dynamic Workflows / LangGraph / CrewAI / AutoGen runtime.
- Do not create root workflow trace / plan / run JSON state files.
- Do not make live LLM eval part of default CI.
- Do not let trace artifacts replace Final Evidence Ledger, Verification Waivers, Release Artifact Source Gate, or Role Review Summary.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| WTC-S1 | release task | policy-auto reviewer and release-source gate are recorded | trace consistency validator runs | validator passes with packet artifact and Role Review Summary | trace says started but packet evidence missing | WTC-A1 | behavior eval | command | pass |
| WTC-S2 | review-only task | progress contains implementation evidence | trace consistency validator runs | validator fails | accepted finding becomes write authorization | WTC-A1 | behavior eval | command | pass |
| WTC-S3 | release artifact task | release-source gate is required but trace says not-needed | validator runs | validator fails | release artifact provenance skipped | WTC-A1 | behavior eval | command | pass |
| WTC-S4 | policy-auto reviewer | reviewer tool is external Gemini/Claude without standing opt-in | validator runs | validator fails | internal policy-auto leaks to external model | WTC-A1 | behavior eval | command | pass |
| WTC-S5 | Graphify | refresh-and-query evidence says default auto hook | validator runs | validator fails | Graphify auto-refresh returns | WTC-A1 | behavior eval | command | pass |
| WTC-S6 | derived trace artifact | trace JSON lives under `.agent-state/runs/<run_id>/` with metadata | validator runs with `--trace-artifact` | validator passes | root trace JSON becomes state source | WTC-A2 | behavior eval | command | pass |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| WTC-A1 release positive path | WTC-S1 | behavior eval | valid release trace fixture passes | block | `bash starter-pack/project/.agents/scripts/run-workflow-evals.sh` |
| WTC-A1 review-only write rejection | WTC-S2 | behavior eval | review-only implementation evidence fixture fails | block | `bash starter-pack/project/.agents/scripts/run-workflow-evals.sh` |
| WTC-A1 release source missing rejection | WTC-S3 | behavior eval | release source missing fixture fails | block | `bash starter-pack/project/.agents/scripts/run-workflow-evals.sh` |
| WTC-A1 policy-auto external rejection | WTC-S4 | behavior eval | policy-auto external reviewer fixture fails | block | `bash starter-pack/project/.agents/scripts/run-workflow-evals.sh` |
| WTC-A1 Graphify auto refresh rejection | WTC-S5 | behavior eval | Graphify auto refresh fixture fails | block | `bash starter-pack/project/.agents/scripts/run-workflow-evals.sh` |
| WTC-A2 no second state source | WTC-S6 | behavior eval + docs smoke | root JSON negative fixture; template/reference wording | block | workflow eval / smoke |
| WTC-A3 trajectory fixtures | WTC-S6 | file/smoke | static JSON fixture files exist and are referenced | block | `verify-workflow-smoke.sh` |
| WTC-A4 integration | WTC-S1 | command | py_compile, shell syntax, base smoke, workflow eval | block | commands listed in progress |

## Review / Audit Boundary
| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message "开始实施优化" |
| Allowed write scope | `/home/lsy/code/codex-workflow` starter-pack workflow files and root three files |
| Prohibited actions | business-code-write / deploy / external-write / commit / push |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer Assessment
- Required assessment: yes.
- Trigger decision: assessment-only.
- Authorization scope: none.
- Start required: no.
- Reason: implementation is bounded to deterministic validator/eval integration; prior multi-perspective review already converged on the plan.
- Fallback: py_compile, shell syntax, base smoke, workflow eval, and direct negative validator scenario.
