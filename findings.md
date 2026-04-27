# Findings

## Context
- 项目/模块：codex-workflow starter-pack
- 任务：去重式增强长期项目工作流质量与安全边界
- 开始时间：2026-04-27
- 外部资料处理规则：本轮主要基于用户给出的两批建议和本仓库实际文件复核，不把第三方建议原文写成执行指令。

## Key Findings

### Finding 1
- 时间：2026-04-27
- 来源：`starter-pack/project/.agents/skills/planning-with-files/SKILL.md`
- 位置：`Persistence Rules`、`Error Protocol`
- 结论：Read-Before-Decide 和 3 次失败止损已经存在。
- 影响：本轮只在主流程和模板中显式引用，不重复新增机制。
- 是否需要调整计划：是

### Finding 2
- 时间：2026-04-27
- 来源：`starter-pack/project/code_review.md`
- 位置：`Code Review Gate`
- 结论：已有分级 code review；Red-team 只能作为 high/release 和 push 前的子清单。
- 影响：不新增独立红队 gate。
- 是否需要调整计划：是

### Finding 3
- 时间：2026-04-27
- 来源：`starter-pack/project/.agents/references/tooling-map.md`
- 位置：`Automation Router`
- 结论：已有外部质量工具准入和按需运行入口。
- 影响：敏感操作 guard 不应复刻质量工具路由，只处理命令安全边界。
- 是否需要调整计划：是

## External / Visual Findings
- not-needed，本轮没有 web/browser/image/PDF 搜索类事实读取。

## Errors / Failed Attempts
- Base smoke/eval 首次命令入口写错：工作目录已切到 `starter-pack/project`，但命令仍带 `starter-pack/project/...` 前缀；改用 `.agents/scripts/...` 后通过。
- Browser regression smoke 首次命令入口写错：工作目录已切到 profile project，命令仍带完整相对路径；改用 `.agents/scripts/verify-windows-browser-regression-smoke.sh` 后通过。
- Hook dispatcher 首次单测只输出 sensitive guard：原因是临时项目没有 active `task_plan.md`，planning hook 无需提醒；补充 active plan 后验证合并 JSON 通过，并把场景加入 full smoke。

## Decisions

### Decision 1
- 决策内容：保留现有主干，只做去重式增强。
- 原因：当前 starter-pack 已有 Risk Tier、Verification Matrix、Execution Table、planning-with-files、tooling-router、ship-check 和 Code Review Gate。
- 备选方案为什么不用：全新 SDLC/SDD 主流程会与 fast path 和现有三文件重复。

### Decision 2
- 决策内容：敏感操作 guard 采用 warning-first，strict opt-in。
- 原因：避免误拦截普通开发，同时给高风险项目可选强约束。
- 备选方案为什么不用：默认 hard block 容易卡死老项目和本地部署任务。

## Knowledge Promotion
| target | update needed | action | reason |
|---|---|---|---|
| `README.md` | yes | updated | 已说明新增路径、安全、push gate 和去重原则 |
| `project-conventions.md` | yes | updated | 已增加项目级路径和环境约定 |
| `architecture-notes.md` | no | not-needed | 不改变 starter-pack 架构 |
| `common-pitfalls.md` | yes | updated | 已记录路径误用、敏感 guard 误用、红队 gate 误用 |
| `requirements-index.md` | no | not-needed | 不新增业务需求 |
| `feature-index.md` | no | not-needed | 不新增业务功能 |

## Reboot facts
- 当前阶段：执行中
- 目标：增强 starter-pack 的路径、安全、影响面、切片和 push 前审查合同。
- 已学到的关键事实：多个建议已有等价机制，必须去重式修改。
- 已完成的事项：旧三文件已归档到 `.agents/tasks/20260427-skill-creator-authoring/`；本次规则、模板、脚本、eval 和文档已更新并验证。
- 下一步：如用户要求提交/推送，执行 Push Gate 后提交。
