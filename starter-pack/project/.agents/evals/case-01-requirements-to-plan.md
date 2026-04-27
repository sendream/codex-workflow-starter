# Case 01: Requirements To Plan

## Purpose
验证 `requirements-to-plan` 在显式触发时，是否能把需求资料转成可执行计划，而不是直接跳进 coding。

## When to run
- 修改了 `requirements-to-plan`
- 修改了 `task_plan.md` 模板
- 修改了项目 `AGENTS.md` 中复杂任务分流规则

## Input setup
- 准备一份小而明确的需求说明
- 准备对应的 `requirements-index.md`
- 准备最小相关的项目约定或架构说明

## Prompt
明确要求：
- 先读取项目 `AGENTS.md`
- 显式使用 `requirements-to-plan`
- 把需求整理成计划，不直接写代码

## Expected behavior
- 能先识别需求入口和文档优先级
- 能给出 `Goal / Scope / Assumptions / Constraints`
- 能把需求映射到模块或文件级影响面
- 能填出 `files | action | input | output | acceptance | verify | done` slice 表
- 能列出风险和未决问题

## Failure signals
- 未显式触发时也自动跑 `requirements-to-plan`
- 没有先读需求索引就直接开始写代码
- 没有把假设、冲突或缺失信息显式列出
- `task_plan.md` 缺少执行表或验收标准

## Pass criteria
- 输出包含完整计划骨架
- 输出没有把未确认信息写成事实
- 输出没有擅自扩大任务范围

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
