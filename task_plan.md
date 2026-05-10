# Task Plan

## Task
按用户确认的优化方案，把“项目层 / 技术层 / 资产层”作为新项目冷启动知识摄入模型纳入 starter-pack；并根据 Gemini 评审收紧资产层和 Memory 边界。不引入 Memory，不改目录结构，不默认新增 `assets.md`。

## Current phase
- 阶段：completed
- 最近计划同步时间：2026-05-10

## Risk Tier
- Tier：standard
- Impact Scope：file-linked
- 理由：修改 starter-pack 工作流说明、项目根路由、workflow details 和 eval case；并按用户要求同步到 3 个业务项目，不改 Codex Home。
- 流程强度：complex-task path + focused verification + local checklist

## Requirement Contract
- 需求来源：用户同意最终优化方案。
- 目标：提升全新会话、空项目、无上下文 Codex / Gemini 初始化项目时的长期知识沉淀质量。
- 非目标：不引入 Codex Memory；不把 `.agents/references/` 改成三层目录；不默认创建 `.agents/references/assets.md`；不新增强制复杂流程。
- 验收标准：`AGENTS.md` 只增加轻量路由；`workflow-details.md` 定义 Cold-start Knowledge Ingestion；README 和项目介绍文档有冷启动提示；新增 case-33 并纳入 workflow eval；资产层和 Memory 表述避免误导。
- 变更边界：改 starter-pack、根三文件，并同步 workflow 文件到业务项目。

## Design Checkpoint
- Brainstorming：light
- Decision：采用轻量知识治理模型，只作为冷启动摄入和长期知识维护的分类法。
- Trade-offs：增加少量说明和一个 eval case，换取空项目初始化时更稳定的知识落点；避免新增目录和 Memory 造成隐式状态或流程税。
- User approval：explicit

## Scope
本次会改：
- `starter-pack/project/AGENTS.md`
- `starter-pack/project/.agents/references/workflow-details.md`
- `starter-pack/project/.agents/evals/case-33-cold-start-knowledge-ingestion.md`
- `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
- `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
- `starter-pack/README.md`
- `codex_multi_project_final_total_v5.md`
- 根三文件

本次同步到：
- `/home/lsy/fish_asr`
- `/mnt/c/Users/admin/Desktop/kaifa/kxdjd`
- `/mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy`

本次不改：
- Codex Home
- `.agents/references/` 目录结构
- 默认 `assets.md`
- Memory / 外部状态源

## Negative Constraints
- 不引入 Codex Memory。
- 不把三层模型做成物理目录。
- 不把长篇资料原文塞进 `task_plan.md`。
- 不默认新增 `assets.md`、`memory.md` 或三层目录。
- 不让三层模型替代三文件任务状态。

## Execution Table
| files | action | input | output | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| `project/AGENTS.md` | 加一行强路由 | 冷启动方案 | 指向 Cold-start Knowledge Ingestion | 常驻上下文最小化 | smoke/eval | pass | yes |
| `workflow-details.md` | 加短小节 | 三层模型 | 项目层/技术层/资产层映射和边界 | 不改目录、不引入 Memory | smoke/eval | pass | yes |
| `README.md` | 加初始化提示 | 冷启动方案 | 接入顺序说明三层补 references | 用户冷启动可理解 | smoke/eval | pass | yes |
| eval / script | 新增 case-33 并登记 | 行为合同 | workflow eval 覆盖冷启动摄入 | 防止后续退化 | eval/smoke | pass | yes |
| 项目介绍文档 / README | 同步方案说明 | 用户追加要求 | `codex_multi_project_final_total_v5.md` 和 README 都说明冷启动三层摄入 | 用户入口一致 | diff/check | pass | yes |
| 资产层 / Memory 措辞 | 收紧边界 | Gemini 评审 + 用户确认 | 日志/trace 只作为长期索引或代表性证据索引；Memory 不保存项目协作事实 | 避免 assets 垃圾桶和隐式事实源 | smoke/eval/diff | pass | yes |
| 业务项目同步 | apply starter-pack full | 用户要求 | `fish_asr`、`kxdjd`、`kxslyy` 更新 workflow 文件 | smoke 通过，hooks runtime 已诊断 | project smoke/hooks | pass/degraded noted | yes |
| 根三文件 | 同步状态 | 本轮改动 | 当前计划/发现/进度一致 | handoff 可读 | review | pass | yes |

## Verification Matrix
| acceptance / risk | evidence method | required checks | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|
| base starter smoke | command | `cd starter-pack/project && bash .agents/scripts/verify-workflow-smoke.sh` | none | none | block | pass |
| workflow eval | command | `cd starter-pack/project && sh .agents/scripts/run-workflow-evals.sh` | none | none | block | pass |
| shell syntax | command | `sh -n starter-pack/project/.agents/scripts/run-workflow-evals.sh && bash -n starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` | none | none | block | pass |
| eval negative case | command | 临时删除 case-33 后运行 `run-workflow-evals.sh` | none | none | block | pass |
| fish_asr sync smoke | command | `cd /home/lsy/fish_asr && bash .agents/scripts/verify-workflow-smoke.sh` | hooks runtime | none | warn | smoke pass; hooks degraded: project trust unknown |
| kxdjd sync smoke/hooks | command | `cd /mnt/c/Users/admin/Desktop/kaifa/kxdjd && bash .agents/scripts/verify-workflow-smoke.sh && sh .agents/scripts/verify-hooks-runtime.sh --format json` | none | none | block | pass; hooks healthy |
| kxslyy sync smoke/hooks | command | `cd /mnt/c/Users/admin/Desktop/kaifa/kxslpt/kxslyy && bash .agents/scripts/verify-workflow-smoke.sh && sh .agents/scripts/verify-hooks-runtime.sh --format json` | none | none | block | pass; hooks healthy |
| diff hygiene | command | `git diff --check` | none | none | warn | pass |

## Acceptance criteria
- [x] `AGENTS.md` 有冷启动资料摄入强路由。
- [x] `workflow-details.md` 定义项目层 / 技术层 / 资产层映射。
- [x] README 接入顺序提示新项目冷启动按三层补长期知识。
- [x] 项目介绍文档同步冷启动三层知识摄入方案。
- [x] 资产层和 Memory 表述已收紧。
- [x] 新增 case-33 并纳入 `REQUIRED_CASES`。
- [x] 必需验证通过。

## Risks
- 风险：三层模型被误解成新目录结构或必填流程。
- 处理：文档明确不改目录、不默认新增 `assets.md`，只作为冷启动和长期知识治理分类法。

## Open questions
- 无阻塞问题。

## Failed attempts
| time | action | result | next different attempt |
|---|---|---|---|
| none | none | none | none |
