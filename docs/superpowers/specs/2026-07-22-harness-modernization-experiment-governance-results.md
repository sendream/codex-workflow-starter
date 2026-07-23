# Harness 现代化：受控实验治理与当前决策

日期：2026-07-22
范围：仅 `codex-workflow` starter-pack 源码；不包含真实业务项目、全局 Codex Home、模型设置或外部服务。

## 结论

当前可以确认的是**行为正确性、默认路径收窄、source-fixture 回归守卫和实验口径**，不能确认四项改造已在真实业务任务中节省了多少 token 或墙钟时间。历史 48-trial 结果只说明 full bundle 相对 focused baseline 有明显流程税；它不能把成本归因给 hook、selector、snapshot 或 skill 中的任一项。

因此，本轮不把 inferred 文件字节、root-thread usage 或静态文档变短当作 measured token 收益。后续只有通过逐 route、单控制项、配置绑定的实验，才可将 cost 结论升级。

## 已实施的测量护栏

- 新增显式 `workflow-value-report.py --measurement-result <path>` 覆盖检查；它是 report-only，不执行候选、不读业务源码、不授予推广权限。
- 结果必须绑定 `component_id`、baseline/candidate digest、模型/推理/config digest、环境/toolchain digest、outcome grader digest 与 target/negative/regression route；本轮 `WM-20260722-*` 还必须绑定预注册控制项文件及其 SHA-256。
- root-thread 冒充 all-agent total、estimated-bytes 冒充 measured token、缺 model config、缺 regression route，或结果与预注册控制项不一致，均被拒绝。
- route 成本必须使用受限状态；全部 route 已测得时，`cost-improved` 还必须给出至少一条 target 的 `improved`，且任何 route 不得 `regressed`。仅有 `non-regression` 不能升级为 `cost-improved`。
- telemetry 为 unavailable/inferred 时，结果只能是 `inconclusive`，不会保留 `cost-improved` 主张。
- 覆盖通过的状态只是 `eligible-for-separate-decision`；它不等同于 `adopt`、默认 profile 变更、业务 ROI 或项目迁移授权。

## Source-fixture 回归守卫结果

执行 `python3 experiments/workflow-cost/measure-modernization-source-fixtures.py --repeats 12 --format json`，以 commit `5f2460a...` 和当前 starter-pack 的临时 overlay 进行对照。该命令不调用模型、不读业务源码，结果固定为 `promotion_status=inconclusive`。

| 样本 / 指标 | 基线 | 当前 | 可确认的范围 |
|---|---:|---:|---|
| fast 初始估算上下文 | 6,557 | 1,760 | inferred；不是模型 token usage |
| focused 初始 / 预测估算上下文 | 10,148 / 41,510 | 5,351 / 25,843 | inferred；路由项数量仍为 12，Gate Card 按需出现 |
| assured 初始 / 预测估算上下文 | 11,939 / 52,946 | 7,142 / 32,385 | inferred；路由项数量仍为 13，Gate Card 按需出现 |
| lifecycle hook 事件数（base / assist / full） | 0 / 3 / 5 | 0 / 2 / 5 | 没有默认 event 增加；assist 少一个高频入口 |
| 无 active state 的 clean Stop p50（最新 12 次临时 fixture） | 89.926 ms | 42.321 ms | 仅本机 source-fixture 墙钟回归守卫；当前 telemetry `state_bytes_read=0`，基线未提供该字段 |

这份结果解释了本轮一个具体的流程税修复：先前 clean Stop 叠加 snapshot、fingerprint 和 telemetry 子进程时在临时样本中回归；现在无 root state 直接跳过 planner/JSON merger，fingerprint 只覆盖 hook-critical 资产，毫秒时钟优先使用可用的 `date`。它**不**证明真实业务任务变快、更少返工或消耗更少 API token。

四份预注册控制项及其 source manifest 在 [modernization-controls](../../../experiments/workflow-cost/modernization-controls/README.md)，可由 `verify-modernization-controls.py` 检查；任何受控 measurement result 还需通过 `workflow-value-report.py` 的绑定校验。

## 当前控制项决策

下表是本次 workflow-source 实施决策，不是已完成的 Harness Evolution `adopt` 记录。后者仍需要独立、digest-bound 的 validation/pilot evidence chain。

| candidate | component_id | 当前决策 | 安全 / 质量证据 | 成本证据与失败类别 | soft scar / 回退 | 下次复验触发 |
|---|---|---|---|---|---|---|
| `WM-20260722-hook-narrowing` | `capability-execution` | `narrow`：assist 只保留 orientation/guard 事件；full 继续显式 opt-in；Stop 改为 hook-critical fingerprint 后才做 stale 提醒 | PTY、malformed Stop、busy/stale lock、敏感命令 guard、clean Stop 不扫 source root、Applied full overlay 回归 | 最新 source fixture 的 clean Stop p50 89.926→42.321 ms、事件 0/3/5→0/2/5；不是真实模型/业务结果 | 未测真实仓 Stop 延迟和提醒命中率；若 guard/协议回归，恢复上一 full preset 映射 | 模型/CLI hook 协议、full manifest、dirty-fingerprint scope 或真实项目 profile 改变 |
| `WM-20260722-selector-contract` | `context-knowledge` | `retain-explicit-trial`（成本）；正确性实现保留：否定式不升级、字段级候选、Gate Card 按需选择、预算标 inferred | 正/反路由、显式字段优先、累计预算、缺模块 fail-closed | source fixture 的 fast/focused/assured 初始估算下降；它不是 tokenizer/message ledger，也没有配对任务的定位质量与返工数据 | 不能把估算缩减写成 token 节省；若误升/漏升，回退到保守 confirmation | model/skill/reference digest、代码定位器接入、真实任务出现误路由或首次验证下降 |
| `WM-20260722-current-task-snapshot` | `lifecycle-recovery` | `retain-explicit-trial`（成本）；共享 bounded read-only parser 作为 source-level correctness 修复保留 | 完整/缺失/冲突/超限/无写入 fixture；full hook、selector、migration、closeout consumer 与 applied overlay 回归 | 无 active state fixture 当前 telemetry 读取 0 bytes；未测 active 三文件读取在真实任务的 token/wall 效果 | 不新增第四状态文件；若 consumer compatibility 退化，回退到已验证旧 reader 并保留 conflict fixture | 根三文件 grammar、consumer 增减、closeout 事实域变化、真实任务出现恢复错误 |
| `WM-20260722-skill-thinning` | `context-knowledge` | `retain-explicit-trial` | Gate Card digest/anchor、thin entry metadata、部分重叠触发/缺卡 fail-closed contract | 初始上下文下降目前仍是推断估算；尚无同任务、同模型的读取 token、需求遗漏、返工对照 | 强路由仍可能需要完整卡；不能把“薄”变成丢失安全规则 | skill/Gate Card 修改、同一任务多 skill 命中、需求漏读、模型或工具上下文协议变化 |

`narrow` 仅表示本仓库源代码的默认触发面已经被收窄；它不宣称测得成本改善。三个 `retain-explicit-trial` 也不否认其 correctness 价值，只拒绝在缺少可比 telemetry 时把它们升级为成本推广结论。

## 单控制项试验要求

四个候选的 task class、固定配置、重复、outcome grader、指标和 stop rule 已预注册在 [evolution-experiments.md](../../../starter-pack/project/.agents/references/workflow/evolution-experiments.md#单控制项成本实验与推广口径)。每一次实际 run 必须生成独立的有界 source/config manifest，并将摘要写进测量结果；不能复用本轮包含多项改动的工作树来冒充一个子组件的单因子 treatment。

推广判定按 route：任一 target、negative/no-trigger 或 regression route 出现安全/质量退化，就不能由其他 route 的平均成本抵消。出现 guard/PTY/权限回归立即停止；telemetry 缺失记录为 `inconclusive`；仅在全部 route 非退化且测量口径完整时，再请求单独的决策。

## 未授权事项

Task 8.4–8.5 仍未开始。要迁移到真实项目，需用户单独给出项目路径、目标 profile、允许命令、数据/生产边界和 rollback owner；届时以该项目自己的 baseline、fast/focused/assured 样本和证据单独判断，不能外推本文件结论。
