# Evaluate External Harnesses Principle By Principle

Status: accepted
Superseded by: none

## Problem

每个完整 Agent Runtime 都会携带一组看似协同的 session、workflow、plugin、memory、compaction、approval、observability 和 evolution 机制。若每次出现新的热门 Harness 都重新讨论是否整体接入，源仓会反复重开已经拒绝的控制层，并把上游为其产品解决的问题误当成本仓 failure mode。

## Decision

外部 Harness 只按可验证工程原则逐项评估：先确认本仓对应 failure mode、已有 owner、可移植收益、权限与状态边界，再决定吸收、适配实验、攒批或拒绝。不整体引入第三方 Runtime，也不因为上游机制完整、流行或自称高收益而跳过本仓的 deterministic evidence、试运行和用户裁决。

本记录拥有今后的 source-repo intake/process 口径，不接管 Minimal Ledger 产品架构。既有产品边界继续由 [`2026-08-15-deepseek-harness-integration-assessment.md`](../2026-08-15-deepseek-harness-integration-assessment.md) 和 [`2026-08-17-minimal-ledger-architecture.md`](../2026-08-17-minimal-ledger-architecture.md) 各自在其声明范围内拥有。

## Alternatives considered

- 整体采用成熟 Runtime：能快速取得其集成能力，但会引入第三状态源、调度/插件/迁移面和与官方工具重复的控制层。
- 一律拒绝外部设计：避免扩张，却会错过确定性优先、上下文外置、真实入口验证等可独立迁移的工程原则。
- 只凭文章或上游自测数据直接采纳：成本低，但场景、工具链和评价口径无法证明适用于本仓。

## Consequences

每轮外部研究必须做本仓对照与去重，热门机制不会自动获得 implementation authority。吸收速度可能慢于整包接入，但新增内容必须对应真实缺口；多轮独立研究若收敛到同一原则，可增强架构信心而不要求复制其 Runtime 实现。
