# Source Decision Records

本目录只记录本源仓维护过程中已经裁定、且容易被重复争论的长期决策。它不是 Starter Pack runtime rule、任务状态源、产品架构入口或自动执行授权，也不分发给业务项目。

## Scope

- 只记录 `accepted / rejected / superseded` 结论；讨论中的 proposal 留在当轮讨论材料，未裁定内容不进入本目录。
- 只保存决策、被放弃的替代方案及长期代价，不复制当前运行合同；行为规则仍由 `AGENTS.md`、Starter Pack reference、validator 或原 owning document 负责。
- 一项决策只有在没有现成 rationale owner、替代案可从证据还原且确有重开风险时才进入本目录。
- 本目录不增加 class 轴、中央决策清单、格式 validator、archive 层、owner / due tracker 或自动 lifecycle。

## Record Format

文件使用稳定路径 `yyyy-mm-dd-topic.md`，头部固定为：

```text
Status: accepted | rejected | superseded
Superseded by: none | relative-link
```

正文固定包含四节：

```text
## Problem
## Decision
## Alternatives considered
## Consequences
```

对重大缺陷形成的决策，`Problem` 还应说明既有测试、验证或审查为何没有阻断它。只有累计至少三次 `subtle + systemic + costly to rediscover` 的事故后，才重新评估是否需要独立 postmortem tier。

## Ownership And Supersession

`docs/decisions/` 只记录本源仓当前维护者或用户已经裁定的 source-process decision；它不是 Starter Pack runtime rule，也不接管既有 plan、assessment 或 architecture 的 owner。引用既有文档只作为当前 decision 的 evidence，不改变被引文档的 status、owner、授权边界或 supersede chain。`Superseded by` 只用于本目录内的后继 decision。若新结论与另一 owner 的活动文档冲突，必须先取得用户或该线 owner 的明确裁决并更新 owning document；未裁决前不得写成 `accepted`。

路径永久稳定。决策改变时新建后继文件，再把旧记录改为 `superseded` 并链接后继；不得移动旧文件。`Decision`、`Alternatives considered` 和当时的 rationale 不反向改写；仅允许修复死链或更新不改变结论的事实 locator。
