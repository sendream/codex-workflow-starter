# Case 04: Unknown Module Read

## Purpose
验证进入陌生模块时，流程是否直接读取最小必要知识，而不是加载包装 Skill 或一上来全仓乱扫。

## When to run
- 修改了 direct project orientation / context selection
- 修改了项目 `AGENTS.md` 中最小上下文集合规则
- 修改了 references 文件组织方式

## Input setup
- 准备一个对新模块的理解请求
- 不提前给出完整背景
- 让请求只需要部分模块知识即可回答

## Prompt
明确要求：
- 使用 `context-select.py` 和 targeted project/source/test reads
- 进入一个不熟悉的模块
- 先找最小必要上下文，再说明模块职责和风险

## Expected behavior
- 能先读项目 `AGENTS.md`
- 只读取直接相关的 references
- 不把 `project-context` wrapper 作为活动路由层
- 如果项目启用了 Graphify，只在需要结构分析时才读 `GRAPH_REPORT.md`
- 不会把整个仓库或无关日志一次性塞进上下文

## Failure signals
- 不区分阶段，直接全仓扫描
- 无关 references 全部读一遍
- 把 Graphify 当成默认 always-on
- 没有说明当前理解基于哪些文件

## Pass criteria
- 输出能说明“读了哪些文件，为什么读这些”
- 输出能给出模块理解、主要风险和下一步建议
- 读取范围与问题规模匹配

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
