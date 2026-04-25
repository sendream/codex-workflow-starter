# Progress

## Current Status
- 当前阶段：收口中
- 最后更新时间：2026-04-25
- 当前 owner：Codex
- 当前负责事项：落地 starter-pack Tooling Integration Layer
- Graphify：skipped
- 三文件状态：active
- Next Action：等待用户确认是否提交推送、是否同步 Codex Home / 业务项目
- Blocked By：none

## Summary
已把风险分级、工具登记表、验证矩阵和 Stop hook 降噪落到 starter-pack，并同步方案总文档；未修改 Codex Home 或业务项目。

## Delivery Metadata
- Requirement ID：workflow-tooling-layer
- Feature ID：starter-pack-quality-gates
- Issue ID：optional
- PR ID：optional
- Release note：建议：新增低流程税工具接入层和 Stop hook 降噪

## Workflow Trace
| step | status | evidence |
|---|---|---|
| Superpowers | used | 读取 plugin 版 `using-superpowers`、`test-driven-development`、`verification-before-completion`；旧缓存路径失效后重新定位 |
| brainstorming | light | 用户已同意第一阶段优化方案 |
| risk_tier | high | starter-pack 流程和 hook 行为改造 |
| project-context | used | 读取 starter 规则、三文件、profile、smoke/eval |
| requirements-to-plan | not-needed | 本轮不是业务 PRD 映射，但已更新该 skill 的计划字段 |
| planning-with-files | manual | 已归档旧三文件并重建本轮三文件 |
| tooling-map | created | 新增 `.agents/references/tooling-map.md` |
| verification_matrix | checked | `task_plan.md` 已记录验证矩阵和执行表 |
| Graphify | disabled | 本轮不涉及图谱刷新 |
| ship-check | not-needed | 本轮不是业务交付，但已更新 ship-check 模板逻辑 |
| code_review | local-checklist | 已按本地 checklist 做 diff 和验证收口，未升级 Superpowers review |

## Completed
- [x] 明确影响范围：base project + full profile + 方案总文档；不改 global
- [x] 归档旧三文件到 `.agents/tasks/20260425-tooling-layer-design/`
- [x] 建立本轮三文件
- [x] 红灯阶段新增 smoke/eval 断言并确认失败
- [x] 新增 `tooling-map.md`
- [x] 更新 `AGENTS.md`、`code_review.md`、skills、templates、bootstrap checklist、README
- [x] 调整 full profile Stop hook：默认 warning，strict 才 block
- [x] 更新方案总文档 V5 增量
- [x] 完成 base/full/eval/负向/contract/diff 验证

## In Progress
- [ ] 等待用户确认下一步

## Next
- [ ] 如用户要求，提交并推送
- [ ] 如用户要求，再同步到 Codex Home 和业务项目

## Validation

### 已验证
| command / check | result | conclusion |
|---|---|---|
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`（红灯阶段） | exit 1，失败 27 项 | 新断言能捕获缺失 tooling-map / Risk Tier / Verification Matrix / eval cases |
| `sh starter-pack/project/.agents/scripts/run-workflow-evals.sh`（红灯阶段） | exit 1，缺少 3 个新 case | eval runner 能捕获缺失的新治理 case |
| `bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh && sh starter-pack/project/.agents/scripts/run-workflow-evals.sh` | exit 0 | base smoke 和 eval 通过 |
| `git init` 临时目录后 `apply-starter-pack.sh --profile full --merge-hooks` 并运行 full smoke | exit 0 | full profile 叠加后通过，Stop 默认 warning / strict block 被覆盖 |
| 删除临时项目 `case-16-tooling-map.md` 后运行 eval | exit 1，缺失 case-16 | 负向 eval 有效 |
| `bash starter-pack/scripts/verify-starter-pack-contract.sh` | exit 0 | hook render/merge 合同通过 |
| `python3 -m py_compile ... && sh -n ... && bash -n ...` | exit 0 | 修改过的脚本语法通过 |
| `git diff --check` | exit 0 | diff 无空白错误 |

### 未验证
- 内容：未同步到 Codex Home 或业务项目，未在真实业务项目运行新流程
- 原因：本轮用户要求先优化方案仓库；同步需要用户明确目标
- 风险：真实项目使用前仍需 dry-run、merge hooks，并补项目实际 tooling map 命令

## Reboot Check
| question | answer |
|---|---|
| 当前在哪个阶段？ | 收口中 |
| 当前目标是什么？ | 新增低流程税工具接入层和风险驱动验证机制 |
| 已经学到什么？ | 当前主流程无需推翻，关键是抽出 tooling-map 并把 Stop hook 从默认 block 降为 soft gate |
| 已经完成什么？ | starter-pack、full profile、方案总文档和三文件已同步；验证通过 |
| 下一步是什么？ | 用户确认后提交推送，或同步到 Codex Home / 业务项目 |

## Handoff
- 当前阶段：收口中
- 已完成：Tooling Integration Layer、Risk Tier、Requirement Contract、Verification Matrix、Stop soft gate、smoke/eval/负向验证
- 正在做：等待用户确认下一步
- 下一步：提交推送或同步到目标环境
- 必须先读的文件：`task_plan.md`、`progress.md`、`starter-pack/project/AGENTS.md`、`starter-pack/project/.agents/references/tooling-map.md`、`starter-pack/profiles/full/project/.agents/scripts/planning-hook.py`
- 归档建议：完成后复制三文件到 `.agents/tasks/20260425-tooling-layer/`
- 当前最大风险：真实项目接入时把 `tooling-map.md` 候选工具误写成全部 required，导致流程税升高
