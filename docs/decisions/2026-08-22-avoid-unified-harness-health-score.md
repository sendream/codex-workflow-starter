# Avoid A Unified Harness Health Score

Status: accepted
Superseded by: none

## Problem

源仓有多个 report-only 工具，分别观察 workflow value、state noise、skill surface、tool surface 等机制。把这些异质信号压成统一健康分会隐藏失败类型、权重选择和证据质量，并可能从诊断入口演化为优化 KPI 或第二观察面。

## Decision

报告保持按机制分解、report-only、非授权。不得用统一 aggregate health score、排行榜或单一 KPI 替代逐机制事实、真实回归和 owner 裁决。报告可以共享 locator 或被同一次 source-assurance 调用，但不能因聚合而获得 gate、ship 或自动退役权限。

本决策不裁定现有报告数量，也不承诺保留某个具体报告；各报告的去留继续由试运行、真实消费者、成本和 retirement signal 分别判断。现有设计背景见 [`harnessx-component-decoupling-plan.md`](../harnessx-component-decoupling-plan.md)。

## Alternatives considered

- 建立统一健康分：便于展示趋势，但权重会掩盖不同 failure mode，也容易被当成成功 KPI。
- 删除全部报告：维护面最小，但会失去对分发噪声、状态污染和机制价值的定向诊断。
- 让聚合分自动触发机制升降级：响应更快，却把 report 变成未经授权的控制面和自优化循环。

## Consequences

诊断输出保持可解释，主 Codex 或仓库 owner 必须读取具体信号后再决定保留、修复或退役。无法获得单一“健康度”数字是有意代价；若某个报告没有真实消费者或决策价值，它仍应独立删除，而不是靠 aggregate 分续命。
