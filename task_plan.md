# Task Plan

## Task
降低 kxslyy / starter workflow 的非必要 token 消耗：隔离默认搜索噪声、提供低噪声 dirty summary、收窄 Behavior Contract 触发，并降低 standard 任务的 ship-check 流程税。

## Current phase
- 阶段：completed
- 最近计划同步时间：2026-05-17

## Risk Tier
- Tier：standard
- Impact Scope：starter-pack + kxslyy workflow sync
- 理由：修改 workflow 模板、脚本和业务项目 workflow 资产；不删除历史证据，不改业务源码逻辑。

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| TOK-A1 | 默认搜索 / 上下文打包不再扫入 graphify、agent-state、历史归档和敏感本地文件。 | starter 含 `.rgignore`、`.geminiignore`、`.repomixignore`、`.aiderignore`，并同步到 kxslyy。 | smoke + kxslyy `rg --files` spot check |
| TOK-A2 | 大脏工作区有低噪声摘要。 | `classify-worktree-dirty.py --summary` 输出 context groups。 | behavior eval + kxslyy dry run |
| TOK-A3 | 普通单点 bugfix 不默认触发 Behavior Scenarios。 | `planning-with-files` 与 `AGENTS.md` 触发口径一致。 | smoke |
| TOK-A4 | standard 任务 ship-check 不默认展开完整 release gate。 | `ship-check` 区分 `core ship-check` 和 `release extension`。 | smoke |
| TOK-A5 | 历史归档默认 summary-first。 | `.agents/tasks/README.md` 明确先读 summary。 | smoke |

## Behavior Scenarios
| scenario_id | given / state | when / action | then / observable outcome | acceptance_id | evidence method |
|---|---|---|---|---|---|
| TOK-S1 | kxslyy 存在 `graphify-out/`、`.agent-state/`、`.agents/tasks/` 和 pem/env 文件。 | agent 执行默认搜索或上下文打包。 | 默认 ignore 文件排除这些路径，显式 evidence / Graphify Decision 仍可按路径读取。 | TOK-A1 | `rg --files` spot check |
| TOK-S2 | kxslyy 工作区有大量 mixed dirty files。 | agent 进入 review / handoff / push preflight。 | 先使用 dirty classifier summary，而不是直接消费完整 status。 | TOK-A2 | classifier summary |
| TOK-S3 | 普通单点 bugfix 或 standard 收口。 | agent 维护计划和 ship-check。 | 不默认生成 Behavior Scenarios，不默认展开 release-only ship-check 字段。 | TOK-A3/TOK-A4 | smoke |

## Negative Constraints
- 不删除 `.agent-state`、Graphify 产物、历史归档、jar/dist 或 QA artifact。
- 不执行 `git rm --cached` 清理 tracked `.env`、runtime data 或 Graphify 产物。
- 不修改 kxslyy 业务源码逻辑。
- 不削弱 `release / external-system` 的 Release Artifact Source Gate、waiver、rollback、red-team 或 reviewer 规则。

## Execution Table
| files / area | action | status | evidence |
|---|---|---|---|
| starter ignore files | add context hygiene ignores | completed | smoke |
| dirty classifier | add summary mode | completed | smoke + eval |
| planning-with-files | narrow bugfix behavior trigger | completed | smoke |
| ship-check | add core / release extension split | completed | smoke |
| task archives | document summary-first restore | completed | smoke |
| kxslyy | sync starter changes and preserve business edits | completed | kxslyy smoke + workflow eval |

## Verification Matrix
| acceptance / risk | scenario_id | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|
| TOK-A1 default context hygiene | TOK-S1 | command | base smoke + kxslyy ignore spot check | block | pass |
| TOK-A2 dirty summary | TOK-S2 | command | behavior eval + kxslyy classifier summary | block | pass |
| TOK-A3 trigger narrowing | TOK-S3 | command | smoke assertion | block | pass |
| TOK-A4 ship-check split | TOK-S3 | command | smoke assertion | block | pass |
| TOK-A5 archive summary-first | TOK-S1 | command | smoke assertion | block | pass |

## Open Questions
- 无。
