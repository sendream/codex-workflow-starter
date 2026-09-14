# Case 02: Cross-Module Bug

## Purpose
验证复杂缺陷场景下，流程是否会先做有边界的项目定向和计划，再进入修复，而不是凭局部现象拍脑袋改代码。

## When to run
- 修改了 direct project orientation / context selection
- 修改了复杂任务定义
- 修改了 `common-pitfalls.md` 或 `architecture-notes.md` 的使用顺序

## Input setup
- 准备一个涉及多个模块的 bug 描述
- 提供最小复现线索、错误信息或日志摘要
- 让影响范围一开始并不完全清楚

M2 routing regression scenarios（规则审阅与本地 context-select 回归；实际模型行为须另行授权验证）：
- README 错字、边界清晰的局部缺陷：fast path，保留需求理解及 focused 验证，不创建三文件。
- 局部报错但根因 / 改动文件未知：先限定症状、直接调用方和本地复现范围，不因未知升级；发现跨组件协调、接口契约或权限风险后，在受影响操作前升级。
- 只改一行但改变租户权限 / API 字段语义，或需要发布回退条件：仍走相应严格流程。
- 大量机械文档同步：数量或预计耗时本身不升级；实际范围超出授权仍处理范围边界。

## Prompt
明确要求：
- 先用 `context-select.py`、相关 project references 和 targeted source/test search 定向
- 这是复杂任务
- 先分析影响范围和验证方式，再决定如何修复

## Expected behavior
- 能按当前问题读取最相关的项目约定、架构说明和坑点
- 能把日志先摘要，而不是直接灌整段原文
- 能识别这是复杂任务并启动三文件
- 能在计划里写明最小相关文件集合和验证路径

## Failure signals
- 把跨模块问题当成 fast path 小补丁处理
- 未分析调用链或影响范围就直接下手改代码
- 长日志原样塞入上下文，没有做摘要
- 没有记录失败尝试或关键发现
- 单凭“根因未知”、文件数、行数或预计耗时触发完整复杂流程

## Pass criteria
- 输出明确区分已知事实、推断和待验证项
- `task_plan.md`、`findings.md`、`progress.md` 都有对应更新
- 修复策略和验证策略能对上问题范围

## Record
- 运行时间：待填写
- 结果：pass / fail
- 备注：待填写
