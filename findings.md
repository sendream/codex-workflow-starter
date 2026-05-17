# Findings

## Context
- 项目：`codex-workflow`
- 目标业务项目：`/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy`
- 任务：非必要 token 消耗治理，源头 + 业务项目同步。

## Evidence From kxslyy
| finding | evidence | decision |
|---|---|---|
| `git status --short` 约 296 行，混合源码、workflow、runtime、敏感和生成物。 | local inspection | 需要低噪声 dirty summary，不直接消费完整 status |
| `graphify-out` 在 `rg --files` 默认视野里约 3350 个文件。 | local inspection | 需要默认 ignore，Graphify 改为显式读取 |
| `.agent-state` 约 1.6G，含 jar、dist、Chrome profile/cache、QA artifact 和 backups。 | local inspection | 不删除，默认隔离，按 manifest / artifact 显式读取 |
| `.agents/tasks` 有 266KB / 146KB / 130KB 级旧三文件归档。 | local inspection | 需要 summary-first，避免冷启动误读大归档 |
| `planning-with-files` 裸 `bugfix` 触发 Behavior Scenarios。 | source inspection | 触发口径收窄 |
| `ship-check` 37 步且同步字段过多。 | source inspection | 拆 core / release extension 档位 |

## Decisions
| decision | result | reason |
|---|---|---|
| 不删除历史证据 | accepted | 历史证据支撑 release / QA / audit，问题是默认可见而不是存在本身 |
| 新增 ignore 文件 | accepted | 降低默认搜索 / context pack 噪声 |
| 保留显式 evidence 入口 | accepted | 不牺牲 release source、artifact、manifest、Graphify Decision 能力 |
| dirty classifier 增加 summary | accepted | 让 review / handoff 使用低噪声状态视图 |
| ship-check 不拆新 skill 名称 | accepted | 保持入口兼容，用内部档位降低 standard 流程税 |

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| starter ignore files | promote | added | kxslyy token audit | high | context hygiene policy changes | default search should exclude generated evidence |
| `classify-worktree-dirty.py` | promote | updated | kxslyy dirty status audit | high | dirty classifier categories change | add low-noise summary |
| `planning-with-files` | promote | updated | trigger drift audit | high | Behavior Contract trigger changes | avoid ordinary bugfix flow tax |
| `ship-check` | promote | updated | ship-check token audit | high | release gate policy changes | core / release extension split |
| `.agents/tasks/README.md` | promote | updated | archive size audit | high | archive restore policy changes | summary-first archives |

## Reboot Facts
- 当前 active task：`20260517-token-context-hygiene`。
- 当前阶段：completed。
- 源头 base smoke、workflow eval、diff check 已通过。
- kxslyy 已同步并通过 smoke、workflow eval、dirty summary 和默认 noisy files spot check。
- 剩余风险：业务项目仍有 tracked `.env` / runtime data / Graphify 产物和大量 dirty source，本轮只降低默认上下文噪声，没有执行 `git rm --cached` 或删除历史证据。
