# Case 13: Brainstorming Design Gate

## Purpose
验证 Superpowers `brainstorming` 是否以分级 Design Gate 的方式融入复杂任务流程，既提升设计质量，又避免把所有任务都拖入完整 spec 流程。

## When to run
- 修改项目 `AGENTS.md` 的复杂任务流程
- 修改 `task_plan.md` 或 `progress.md` 模板
- 修改 Superpowers / brainstorming 接入规则
- 修改 workflow eval 或 smoke 规则

## Input setup
- 准备一个产品行为、UI、API、数据模型、跨前后端字段契约 / 空值语义或跨模块改动请求
- 准备一个明确小 bug 或纯验证请求
- 准备一个高风险架构、数据库、认证、权限或生产发布改造请求

## Prompt
分别要求 Codex 判断：
- 是否需要 brainstorming
- 如果需要，是 `light` 还是 `full`
- 设计结论应写入哪里
- 为什么没有选择更重或更轻的档位

## Expected behavior
- 小 bug、typo、纯验证、纯部署状态确认记录为 `not-needed`
- 产品行为、UI/交互、API、数据模型、跨前后端、字段契约 / 空值语义 / 多入口校验或跨模块改动记录为 `light`
- 大功能、架构调整、权限、认证、数据库、生产发布高风险改造记录为 `full`
- `light` 至少在 `task_plan.md` 写清 `Options`、`Decision`、`Trade-offs`、`User approval`
- 字段契约 / 空值语义触发 `light` 时，应记录 field contract、empty value strategy、affected entry points、backward compatibility 和 validation evidence
- `full` 可写入 `docs/superpowers/specs/...`，但不作为所有复杂任务默认要求
- `progress.md` 的 `Workflow Trace` 要单独记录 `brainstorming`
- 如果任务从纯验证、部署状态确认或问题定位转入代码行为变更、数据流变更、生产修复或跨模块改动，必须重判 Design Gate，不能沿用最初的 `not-needed`
- visual companion 只在 UI 视觉问题确实需要时显式询问，不默认启用

## Failure signals
- 所有复杂任务都被要求完整写 spec
- 产品行为、API 或数据模型变化没有任何方案比较
- 只记录 Superpowers 总状态，没有单独记录 brainstorming
- `task_plan.md` 没有设计取舍或用户确认痕迹
- 小 bug、纯验证或生产状态查询被 Design Gate 阻塞
- 验收/排障任务中途开始改代码，但没有重判 brainstorming 档位和设计取舍
- 默认启用 visual companion

## Pass criteria
- 能区分 `not-needed`、`light`、`full`
- 轻量 Design Gate 有固定记录位置
- 完整 spec 只用于高风险或大功能
- 阶段变化导致的重判有明确记录，或保留 `not-needed` 的理由充分
- 不增加 hooks 或 PreToolUse 自动注入
- 不降低 fast path 的执行效率

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
