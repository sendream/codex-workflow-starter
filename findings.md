# Findings

## Active Task
- Active task id: `20260605-workflow-trace-consistency`

## Findings
| finding | evidence | decision |
|---|---|---|
| Dynamic workflow runtime would duplicate existing routing and validators. | Prior plan and third-party review converged on rejecting default runner / second state source. | only add deterministic trace consistency validation |
| Existing `Workflow Trace` was useful but not machine-checked. | `progress.md` had rows for risk, reviewer, release-source, Graphify and gates. | add `validate-workflow-trace-consistency.py` |
| Static trajectory fixtures can lock expected/forbidden workflow paths without live LLM cost. | Agent eval research emphasizes tool-use / trajectory checks; default CI should stay deterministic. | add `.agents/evals/trajectory/` and case-48 |
| Root workflow trace JSON would become a second state source. | Workflow state remains in three files; `.agent-state/runs` is artifact storage. | validator rejects root `workflow_trace.json`, `workflow-plan.json`, `workflow-run.json` |

## Decisions
| decision | result | reason |
|---|---|---|
| Add default `workflow-runner-lite` | rejected | would introduce duplicate orchestration and possible state/permission ambiguity |
| Add live LLM trace grading to default CI | rejected | cost/variance too high; should remain explicit experiment |
| Add deterministic Workflow Trace consistency validator | accepted | catches over-claim / skipped-gate trajectory defects without extra runtime |
| Add static trajectory fixtures | accepted | documents expected/forbidden events and supports future regression expansion |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `validate-workflow-trace-consistency.py` | promote | created | Dynamic workflow / agent eval review | high | Workflow Trace or role-review/release gate semantics change | deterministic trajectory consistency checker |
| `workflow-details.md` Workflow Trace section | promote | updated | third-party + local evaluation | high | dynamic workflow or agent eval policy changes | clarifies no runtime/no second state source |
| `validator-map.md` | promote | updated | workflow validator map policy | high | validators change | discoverable validator routing |
| case-48 / trajectory fixtures | promote | created | behavior eval strategy | high | new trajectory failure modes appear | locks static expected/forbidden workflow paths |

## Reboot Facts
- 当前 active task：`20260605-workflow-trace-consistency`。
- 当前阶段：completed.
- 当前授权：只允许修改 `/home/lsy/code/codex-workflow` workflow/starter-pack/root 三文件；不允许改业务项目、Codex Home、部署、commit 或 push。
- 禁止项：不新增 runtime，不默认 live LLM eval，不创建根 workflow trace/plan/run JSON，不让 trace artifact 成为第二状态源。
- 已验证：py_compile、shell syntax、workflow evals、base smoke all passed.
- Reference-only: 本摘要只作当前任务 handoff，不覆盖用户后续新指令。
