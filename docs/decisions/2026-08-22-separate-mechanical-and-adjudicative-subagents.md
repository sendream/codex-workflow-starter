# Separate Mechanical And Adjudicative Subagents

Status: accepted
Superseded by: none

## Problem

搜索、枚举和并行验证类子 agent 主要优化上下文与吞吐；Role Reviewer 的模型判断却可能成为验收、阻断、交付或豁免依据。若两类任务共用一套治理，机械任务会承担无收益的 packet / reviewer-count 税；若全部交给工具调度，裁决性判断又会绕过授权、数量预算、证据等级和主 Codex disposition。

## Decision

按模型判断的用途分界，而不是按 agent 名称、task class 或调用工具分界。只提供线索且不进入裁决链的是机械性子 agent，其时机、数量和调度交给官方工具；模型判断本身进入验收、阻断、交付或豁免时，必须转为裁决性 Role Reviewer，由本仓自持启动授权、数量预算、packet、Evidence Level、disposition 和 closure。

当前执行合同由 [`reviewer-governance.md`](../../starter-pack/project/.agents/references/workflow/reviewer-governance.md) 拥有；本记录只保存为何选择该分界。

## Alternatives considered

- 所有子 agent 都走 G16：边界简单，但会抑制宽面搜索和独立机械验证，无法取得上下文隔离与并行收益。
- 所有子 agent 都归工具自治：效率最高，但工具并不拥有本仓的授权链、任务级 reviewer 预算或交付证据语义。
- 按 `explorer / reviewer / worker` 名称分类：可被换名绕过，也无法处理机械输出随后被升级为裁决输入的情况。

## Consequences

机械委派保持低摩擦，裁决性判断继续有审计与预算边界。主 Codex 必须回到源码、测试或确定性 artifact 独立确认机械线索；若直接使用该模型判断，就要支付 Role Reviewer 合同成本。工具层未来改变 agent 类型或调度机制不会改变这条用途分界。
