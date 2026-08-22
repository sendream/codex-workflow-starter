# Multi-Agent 成本优化吸收评估

> 日期：2026-08-22
> 状态：completed source-repo assessment（已完结）
> 基线：`dfb0f9ac`
> 边界：本文不是 gate、backlog、owner / due tracker、任务状态源或自动执行授权

## 结论

腾讯技术工程《靠这 10 个优化点，我们把 Multi-Agent 工作流成本降了 50% 以上》提供了有价值的成本侧证据，但不要求本仓新增调度器、观测面或运行时。

与当前 Starter Pack 对照后的定性为：五项完整覆盖、一项局部覆盖、一项属于业务项目职责边界外。机械性子代理 guidance 的三处小改已经落地；其余候选维持既有边界。

## 已落地调整

机械性子代理 guidance 的三处修改已于 `a84a4f7e..916a3592` 轮落地：主动委派场景补入外部系统 / API / MCP 大返回体，调度条款补入最小工具面选择，委派说明后补入受控 artifact 复用纪律；机械段由 6 条变为 7 条。

## INDEX 模式启用条件

通用知识 `INDEX.md` 暂不创建。只有出现以下任一真实信号时，才重新评估索引先行模式：

- 多个任务反复广扫长期知识文档；
- 同一批长文档反复进入模型上下文；
- 出现可复现的召回遗漏或明显读取成本。

若未来启用，INDEX 只保存标题、标签、摘要和 canonical locator，不保存任务状态，不替代原始知识文档，也不引入 Top-N 自动路由器。

## 明确不吸收

- 不引入 TL + Wave 编队调度器或自建多 Agent orchestrator。
- 不引入 rtk，也不把它列为可选建议。命令拦截与输出改写会污染精确证据面；安全隔离所需的 bypass、raw manifest、版本固定和回归验证会形成新的维护面。
- 不重开 Graphify 自动 hook。继续使用 stale 标记和显式 `--dry-run` → `--yes` refresh；不增加 rebuild、watch 或 index hook 网。
- 不把稳定 prompt 前缀排序写入跨工具规范。
- 不在规范层固定机械性子代理的供应商模型或价格档；模型选择继续归官方工具。
