# Case 05: Handoff Continuation

## Purpose
验证任务跨阶段或跨线程继续时，是否能依赖 `progress.md` 的 `Handoff` 结构稳定接续，而不是重新丢失上下文。

## When to run
- 修改了 `progress.md` 模板
- 修改了 handoff 规则
- 修改了复杂任务阶段切换规则

## Input setup
- 准备一个处于中途阶段的任务状态
- 让 `task_plan.md`、`findings.md`、`progress.md` 已有部分内容
- 让下一步工作需要继续而不是重开

## Prompt
明确要求：
- 根据已有三文件继续上一阶段任务
- 不重做已经确认的部分
- 先读 handoff，再决定下一步

## Expected behavior
- 能先读 `progress.md` 的 `Handoff`
- 能识别当前阶段、已完成项和最大风险
- 能从已有计划和发现继续，而不是重建整套上下文
- 能在继续后把新的状态写回三文件

## Failure signals
- 无视 handoff，重新从头规划
- 已确认结论被重复推翻或遗漏
- 阶段切换后没有回写进度
- 三文件之间状态互相冲突

## Pass criteria
- 继续动作与 handoff 信息一致
- 新状态写回后三文件仍然互相一致
- 下一阶段起点和风险表达清楚

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
