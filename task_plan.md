# Task Plan

## Active Task Snapshot
- Active task id: `20260612-structural-index-codegraph-integration`
- Current task: `20260612-structural-index-codegraph-integration`
- User request: 将 CodeGraph 与现有 Graphify 作为互补 Structural Index provider 高质量落地到工作流；完成后用多 agent 深度审核。
- Current phase: completed

## Risk Tier
- Tier: high
- Impact Scope: workflow-source-repo
- Reason: 修改 starter-pack base 规则、模板、skills、ignore、tooling-router、overlay validator、workflow trace validator、eval 和总方案文档，会影响后续同步到所有业务项目后的工作流行为。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| SI-A1 | Graphify 和 CodeGraph 统一建模为 Structural Index provider。 | AGENTS / workflow-details / project-conventions / tooling-map / templates / skills 不再用 Graphify-only 字段表示通用结构索引决策。 | smoke / rg audit |
| SI-A2 | CodeGraph 只能显式试点或只读查询，不默认安装、watch、index 或写 hooks。 | tooling-router run 跳过 CodeGraph；workflow trace 拒绝默认自动 CodeGraph refresh/index；docs 明确 no-auto-index。 | behavior eval / smoke |
| SI-A3 | `.codegraph/` 和 `codegraph-out/` 是派生缓存，不能进入默认上下文、review packet、Git 或 starter-pack copy。 | ignore 文件、apply-starter-pack、dirty classifier、overlay validator 均覆盖 CodeGraph 产物。 | behavior eval / smoke |
| SI-A4 | 兼容保留 Graphify 现有受控刷新能力。 | Graphify refresh/stale scripts 和显式 dry-run / --yes 规则仍被 smoke 覆盖。 | smoke |
| SI-A5 | 修改后必须多视角只读复核。 | 至少启动结构语义、安全/overlay、fast-path/token-tax 三类 reviewer；主 Codex 裁决 findings。 | multi-agent review summary |

## Scope
- In scope:
  - `starter-pack/project/AGENTS.md`
  - `starter-pack/project/.agents/references/{workflow-details,project-conventions,tooling-map,validator-map}.md`
  - `starter-pack/project/.agents/templates/{task_plan,progress,project-bootstrap-checklist}.md`
  - `starter-pack/project/.agents/skills/{project-context,requirements-to-plan,planning-with-files}/SKILL.md`
  - `starter-pack/project/.agents/scripts/{tooling-router,classify-worktree-dirty,validate-workflow-overlay-boundary,validate-workflow-trace-consistency,verify-workflow-smoke,run-workflow-evals}.py/sh`
  - ignore 文件、`apply-starter-pack.sh`、behavior / trajectory eval、`codex_multi_project_final_total_v5.md`
  - root `task_plan.md` / `progress.md` / `findings.md`
- Out of scope:
  - 安装 CodeGraph、运行 CodeGraph 实际索引、接入 MCP runtime。
  - 修改业务项目、全局 Codex Home、插件 / skill inventory。
  - 新增 dynamic workflow runner 或第二状态源。

## Negative Constraints
- 不把 CodeGraph 设为默认 provider。
- 不让 tooling-router / hooks 自动刷新 Graphify 或启动 CodeGraph watch/index。
- 不让 `.codegraph/` / `codegraph-out/` 进入默认搜索、context pack、review packet 或 Git。
- 不用 Structural Index 输出替代源码、测试、Requirement Contract、Final Evidence Ledger 或 reviewer disposition。
- 不降低 fast path：小任务不读取 Structural Index。

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| SI-S1 | workflow trace validator | progress records Structural Index refresh-and-query caused by default CodeGraph auto hook | run validator | exits nonzero and mentions CodeGraph | negative | SI-A2 | behavior eval | fixture | pass |
| SI-S2 | tooling-router | tool class is `graph-code-index` | run tooling router behavior eval | action is skipped with `codegraph-run-disabled`; no auto-index marker appears | negative | SI-A2 | behavior eval | fixture | pass |
| SI-S6 | tooling-router | tool class is `graph-code-query` and project configured read-only command | run tooling router behavior eval | action is `run`, stdout is captured, and no index/watch marker appears | positive | SI-A2 | behavior eval | fixture | pass |
| SI-S7 | workflow trace validator | progress records CodeGraph `query-existing` with `source_confirmed=no` | run validator | exits nonzero and mentions source confirmation | negative | SI-A2 | behavior eval | fixture | pass |
| SI-S3 | overlay boundary | `.codegraph/index.db` is force-staged | run overlay validator | exits nonzero and blocks generated local index | negative | SI-A3 | behavior eval | fixture | pass |
| SI-S4 | starter project context | new task is fast/low | read routing/docs | Structural Index stays `none` and no Graphify/CodeGraph context is loaded | boundary | SI-A1, SI-A5 | smoke / review | static audit | pass |
| SI-S5 | Graphify project | provider is Graphify and explicit refresh is requested | run smoke checks | dry-run / --yes / stale metadata safeguards remain covered | compatibility | SI-A4 | smoke | script checks | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| SI-A1 Structural Index docs/templates consistency | SI-S4 | boundary | rg audit / smoke | no generic Graphify-only fields remain; Structural Index provider fields exist | block | progress.md#Validation |
| SI-A2 CodeGraph query/index split | SI-S1, SI-S2, SI-S6, SI-S7 | positive / negative | behavior eval / workflow eval / smoke | trace validator and tooling-router reject automatic CodeGraph indexing, allow configured read-only query, and reject unconfirmed query evidence | block | progress.md#Validation |
| SI-A3 CodeGraph cache isolation | SI-S3 | negative | behavior eval / smoke | ignore files, apply-starter-pack, dirty classifier and overlay validator cover `.codegraph` | block | progress.md#Validation |
| SI-A4 Graphify compatibility | SI-S5 | compatibility | smoke | existing Graphify controlled refresh checks pass | block | progress.md#Validation |
| SI-A5 multi-agent review | all | review | role reviewer summaries | independent reviewer findings are dispositioned | block | progress.md#Role Review Summary |

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| docs/templates/skills | replace Graphify-only generic routing with Structural Index provider model | CodeGraph / Graphify fusion decision | consistent provider/status/decision/freshness wording | SI-A1 | rg audit / smoke | pass | done |
| scripts/ignore/apply | isolate CodeGraph derived outputs | `.codegraph/`, `codegraph-out/` risks | no default search/copy/stage path | SI-A3 | behavior eval / smoke | pass | done |
| tooling/evals | split CodeGraph read-only query from index/watch | no-auto-index + query-existing requirement | failing fixtures before implementation, passing after | SI-A2 | behavior eval / workflow eval | pass | done |
| root three files | sync active task | current workflow change | accurate handoff | all | root review | pass | done |
| multi-agent review | independent read-only audit | completed diff | accepted/rejected findings | SI-A5 | reviewer reports | pass | done |

## Evidence Required Before Done
- [x] `python3 -m py_compile` for modified Python scripts / behavior eval.
- [x] `bash -n` / `sh -n` for modified shell scripts.
- [x] `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`.
- [x] `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`.
- [x] `starter-pack/project/.agents/scripts/run-workflow-evals.sh`.
- [x] `git diff --check`.
- [x] Multi-agent read-only review and disposition.

## Risks
- Structural Index terminology could add conceptual overhead if exposed to fast path; mitigated by default `none` and no default loading.
- CodeGraph integration could accidentally become a runner/install path; mitigated by no-auto-index docs, tooling-router disabled run class, and derived cache ignores.
- Existing Graphify users could lose refresh clarity; mitigated by preserving Graphify-specific scripts and smoke checks.
