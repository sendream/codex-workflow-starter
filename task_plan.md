# Task Plan

## Active Task Snapshot
- Active task id: `20260613-harness-p2-optional-eval`
- Current task: P2 workflow harness optional reporting and live-eval profile hardening
- User request: 开始 P2 的修复优化，遵循“每块先子 agent 核对、修完再子 agent 核对、最终多 agent 复核”的规则。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: cross-package
- Repo Class: workflow-source-repo
- Reason: 修改 starter-pack 的 eval、脚本、references 和 smoke/eval 入口，会影响所有业务项目后续同步后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| P2-A1 | 工具/skill/plugin/MCP 可见面需要 report-only 预算报告。 | 可显式运行报告；默认不读 `$HOME/.codex`、不扫描业务源码、不授予权限、不进 hooks/ship-check/closeout/fast smoke/default eval。 | `tool-surface-budget-report.py` + explicit optional behavior eval + smoke negative checks |
| P2-A2 | Harness benchmark 需要静态 catalog 和 report-only 摘要，避免变成 runner。 | catalog 覆盖 P2 benchmark categories；脚本不执行 `signal_ref`、不写文件、不运行 live LLM、不成为 gate/default eval。 | `harness-benchmark-report.py` + optional case + explicit optional behavior eval |
| P2-A3 | Live eval / trace grading / external evaluator 只能作为显式实验 profile。 | profile report 不调用模型/命令/evaluator，不自动启动，不成为 release blocker/CI gate/第二状态源/default eval；外部 evaluator 必须 standing opt-in 和 sanitized input。 | `live-eval-profile-report.py` + optional case + explicit optional behavior eval |
| P2-A4 | P2 optional reports 必须保持零 fast-path 税。 | hooks、ship-check、task closeout、fast smoke 不调用 P2 reports；validator-map 标注 report-only/not gate。 | smoke markers |
| P2-A5 | 保持验证强度和补丁完整性。 | Python 编译、shell 语法、behavior eval、workflow eval、base smoke、diff check 通过；新增文件后续 commit 必须包含。 | validation table |

## Scope
- In scope:
  - `starter-pack/project/.agents/scripts/tool-surface-budget-report.py`
  - `starter-pack/project/.agents/scripts/harness-benchmark-report.py`
  - `starter-pack/project/.agents/scripts/live-eval-profile-report.py`
  - `starter-pack/project/.agents/evals/benchmark/harness-benchmark-suite.v1.json`
  - `starter-pack/project/.agents/evals/live/live-eval-experiment-profiles.v1.json`
  - `starter-pack/project/.agents/evals/optional/p2-tool-surface-budget-report.md`
  - `starter-pack/project/.agents/evals/optional/p2-harness-benchmark-suite.md`
  - `starter-pack/project/.agents/evals/optional/p2-live-eval-experiment-profile.md`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `docs/dynamic-agent-integration-plan.md`
  - root `task_plan.md` / `findings.md` / `progress.md`
- Out of scope:
  - business project sync, commit/push, global Codex Home writes.
  - default dynamic workflow runner, live LLM eval in CI, external evaluator auto-start, second state source, default multi-agent worker team.

## Negative Constraints
- 不默认扫描业务源码、`.agent-state` raw logs、Graphify/CodeGraph 输出、`$HOME/.codex`。
- 不把 P2 reports 接入 hooks、ship-check、task closeout、fast smoke 或默认 CI。
- 不执行 catalog/profile 中的命令、prompt、`signal_ref`、`experiment_ref`。
- 不让 external reviewer / external evaluator 在没有 standing opt-in 和 redacted/sanitized input 的情况下自动使用。
- 不创建 root `workflow_trace.json`、`workflow-plan.json`、`workflow-run.json` 或新的 workflow state。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| P2-S1 | workflow maintainer | repo-local skills/tools/plugins are visible | run tool surface report | report summarizes only explicit workflow/runtime manifests; no business scan or authority grant | boundary | P2-A1 | behavior eval | command | pass |
| P2-S2 | workflow maintainer | static benchmark catalog exists | run harness benchmark report | report covers benchmark categories and rejects runner/default/live/state/write flags | boundary | P2-A2 | behavior eval | command | pass |
| P2-S3 | workflow maintainer | live eval profiles exist | run live-eval profile report | report stays calibration-only and rejects auto-start/live/release/external-data/raw-input risks | boundary | P2-A3 | behavior eval | command | pass |
| P2-S4 | ordinary project task | fast path / ship-check / closeout runs | inspect smoke markers | optional P2 reports are absent from default paths | negative | P2-A4 | smoke | marker checks | pass |
| P2-S5 | workflow maintainer | implementation complete | run validation suite | py_compile, shell syntax, eval, smoke, diff check pass | positive | P2-A5 | validation | commands | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| P2-A1 | P2-S1 | boundary | behavior eval | report-only, no business scan, no implicit runtime authority | block | pass |
| P2-A2 | P2-S2 | boundary | behavior eval | static catalog coverage + no runner/gate/live/state/write execution | block | pass |
| P2-A3 | P2-S3 | boundary | behavior eval | explicit live-eval profile only + external opt-in/raw input rejection | block | pass |
| P2-A4 | P2-S4 | negative | smoke | no hooks/ship-check/closeout/fast-smoke wiring | block | pass |
| P2-A5 | P2-S5 | positive | validation commands | py_compile, shell syntax, eval, smoke, diff check | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| P2-E1 | optional-report | tool surface report/case/smoke/eval | add explicit tool-surface budget inventory | P2-A1/P2-A4 | behavior eval + smoke | pass; post-review pass | yes |
| P2-E2 | optional-benchmark | benchmark catalog/report/case/smoke/eval | add static harness benchmark suite report | P2-A2/P2-A4 | behavior eval + smoke | pass; S3 fixed | yes |
| P2-E3 | optional-live-eval | live profile catalog/report/case/smoke/eval | add explicit live-eval experiment profile scaffold | P2-A3/P2-A4 | behavior eval + smoke | pass; S3 fixed | yes |
| P2-E4 | review | subagents | pre/post review each P2 module and final multi-agent review | P2-A5 | subagent reports | final review PASS; security S2 redaction issue fixed and rechecked | yes |

## Risks
- New files are currently untracked in the worktree; if the user later requests commit/push, all P2 added files must be staged.
- P2-C intentionally does not run live eval; it only defines and validates the allowed experiment profile shape.
