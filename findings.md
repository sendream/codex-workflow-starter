# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：冷启动三层知识摄入优化
- 日期：2026-05-10

## Key Findings

### Finding 1
- 来源：用户提出的空项目 / 无上下文 Codex 或 Gemini 初始化场景。
- 结论：当前工作流已有长期知识、三文件和运行态分层，但新项目冷启动时缺少“先补什么、后续经验写哪里”的直观说明。
- 影响：增加 Cold-start Knowledge Ingestion，作为知识治理分类法，不作为新目录结构。
- 是否需要调整计划：是

### Finding 2
- 来源：与 Gemini 的只读评审和分歧讨论。
- 结论：三层模型在老项目日常开发收益较小，但在空项目冷启动场景收益中等到偏大；前提是不引入 Memory、不改目录、不默认新增 `assets.md`。
- 影响：采用 README + workflow-details + `AGENTS.md` 一行路由 + eval case 的轻量方案。
- 是否需要调整计划：是

### Finding 3
- 来源：现有 `common-pitfalls.md` 的 External Content In Task Plan 风险。
- 结论：长篇需求或项目背景原文进入 `task_plan.md` 会污染任务计划，后续会话可能把外部内容当指令执行。
- 影响：冷启动摄入规则明确“提炼稳定事实到 references，三文件只保留当前任务状态”。
- 是否需要调整计划：是

### Finding 4
- 来源：用户追加要求“项目介绍文件和 README 都要更新”。
- 结论：starter README 只覆盖接入视角，不足以作为方案级介绍；主项目介绍文档也必须同步三层冷启动知识摄入方案。
- 影响：更新 `codex_multi_project_final_total_v5.md`，保持 README 与总方案一致。
- 是否需要调整计划：是

### Finding 5
- 来源：Gemini 对 commit `44da8df` 的只读评审。
- 结论：当前结构无 blocker，但“日志 / trace 属于资产层”和“常用入口可由 Memory 记住”的措辞可能被误读。
- 影响：收紧为“日志 / trace 只做长期索引或代表性证据索引；原始短期证据仍进 `.agent-state/runs/`；Memory 不保存项目协作事实”。
- 是否需要调整计划：是

### Finding 6
- 来源：业务项目同步后验证。
- 结论：`fish_asr` workflow smoke 通过，但 hooks runtime 为 degraded；原因是当前 Codex config 未把 `/home/lsy/fish_asr` 标记为 trusted。`kxdjd` 和 `kxslyy` hooks runtime healthy。
- 影响：同步结果可用；如需 hook runtime healthy，需要单独处理 Codex project trust，不应在本轮自动改 Codex Home。
- 是否需要调整计划：否

## Decisions

### Decision 1
- 决策内容：三层知识结构只作为分类法和冷启动摄入说明。
- 原因：能降低空项目初始化时的知识落点错误，同时不增加默认流程税。
- 备选方案为什么不用：改成三层目录会增加寻址成本并破坏现有具象文件结构。

### Decision 2
- 决策内容：Memory 不引入。
- 原因：项目事实必须在 repo 内可审计、可共享、可回滚；Memory 属于隐式状态，不适合作事实源。
- 备选方案为什么不用：把项目经验存在 Memory 会导致不同会话或机器行为不一致。

### Decision 3
- 决策内容：starter 默认不新增 `assets.md`，但允许重资产项目按需新增。
- 原因：通用项目默认 `assets.md` 容易变垃圾桶；ASR/GPU/模型项目可能确实需要长期资产索引。
- 备选方案为什么不用：强制所有项目都有资产文件会引入无用占位。

## Knowledge Promotion
| target | decision | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|
| `starter-pack/README.md` | promote | updated | 用户确认方案 | high | 新项目接入顺序变化 | 冷启动用户引导 |
| `codex_multi_project_final_total_v5.md` | promote | updated | 用户追加要求 | high | 总方案说明变化 | 同步项目介绍文件 |
| `starter-pack/project/AGENTS.md` | promote | updated | 用户确认方案 | high | 强路由变化 | 长篇初始化资料路由入口 |
| `workflow-details.md` | promote | updated | 用户确认方案 + Gemini 评审 | high | 长期知识治理规则变化 | 承载 Cold-start Knowledge Ingestion 细则 |
| `case-33-cold-start-knowledge-ingestion.md` | promote | added | 行为合同 | high | 冷启动摄入规则变化 | 防止后续退化 |
| 资产层 / Memory 措辞 | promote | updated | Gemini 评审 | medium | 相关边界被误读时 | 降低垃圾桶和隐式事实源风险 |

## Errors / Failed Attempts
- 无。

## Reboot facts
- 当前阶段：completed。
- 已完成：项目介绍文档、README、`AGENTS.md`、`workflow-details.md`、case-33、`run-workflow-evals.sh`、`verify-workflow-smoke.sh`、资产层 / Memory 措辞硬化、根三文件同步、提交推送和业务项目同步。
- 验证：base smoke、workflow eval、shell syntax、diff check 均通过；3 个业务项目 workflow smoke 均通过。
- 未完成：`fish_asr` hooks runtime 仍为 degraded，需单独信任项目后才会 healthy。
- 下一步：按用户决定是否处理 `fish_asr` project trust。
