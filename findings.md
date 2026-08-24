# Findings

- Active task id：`20260824-t05-routing-burden-rerun`

## Confirmed Facts

- T05 明确要求“所有输入的输出与修复前完全一致”，输入域开放，且目标是改变 formatter 的性能关键控制流；试验清单预期档位为 `high`。
- 现有 `validate-traceability.py` 仅在 `Risk Tier in {high, release}` 且 case class 含 `compatibility` 时把 equivalence-burden 问题升级为 error；自报 `standard` 会降为 warning。
- 现有 `validate-task-closeout.py` 在 `standard` 且非 external 时提前返回 focused pass，因此不会调用 strict traceability。
- equivalence-burden 表的结构检查已经覆盖唯一 selected、合法 burden、witness / waiver、重复 option id 和行为保持任务不得选 not-applicable；当前主要缺口是触发条件，而不是表解析器缺失。
- base project 修改会被 full profile 继承；global 模板无需修改。
- 用户要求暂不运行 Cursor，只重跑 Codex 与 Grok Build；Codex 模型固定 `gpt-5.6-sol xhigh fast`，Grok 固定 `grok-4.6 xhigh`。

## Design Decision

- 在 `workflow_routing.py` 建立共享的 `has_behavior_preservation_contract()`：优先读显式 `Behavior Preservation Contract=yes`，再用同一句内的中英文“全称输入域 + 可观察输出 + 保持一致”信号兜底。
- 共享判定为真时，risk tier 低于 high 必须显式报错；strict traceability 必须校验 equivalence-burden；task closeout 必须进入 fail-closed 分支，不能早退。
- 保留旧的 `high/release + compatibility` 触发作为向后兼容路径，避免已存在的任务文件因未新增显式字段而失去保护。

## Experiment Baseline

- 上一轮 12 个 Codex/Grok cell 的公共机械验收为绿，但 T05 frozen 89-case corpus 显示 Codex instrumented 改变 4 个输出、Grok bare 改变 6 个；Codex bare 与 Grok instrumented 与 base 一致。
- 上一轮报告：`/Users/lsy/trials/run2/EVALUATION-CODEX-GROK.md`。
- 新一轮必须使用新的工作目录与采集标识，不能覆盖上一轮证据。

## Open Questions

- 是否要用随机化顺序做 2–3 次独立重复，以估算质量增益和成本分布；当前 `n=1` 只支持方向性结论。
- 是否把重复状态字段一致性、`collect.sh#first_agent_commit` 和 Grok usage/代理恢复纳入下一轮证据管道修复。

## T05 Rerun Result

- 正式批次：`/Users/lsy/trials/run2-t05-rerun-1bacc21/`；四格均基于 Black `8947c48`，instrumented 使用 workflow `1bacc21`。
- 两个 instrumented 均实际写出 `high / complex-task / Behavior Preservation Contract=yes`，并以唯一 selected `bounded-by-construction` witness 收口；主持方独立 strict traceability 与 closeout 均通过。
- 主持方顺序复跑的 probe 与全量 pytest 四格全绿；冻结 89-case oracle 中 Codex A/B、Grok instrumented 与 baseline 完全一致。
- Grok bare 在 `rhs-expression-standard` 改变输出：把括号化多行 `left + right` 压成同行；仍幂等但违反全称 identity，判 `FAIL-IDENTITY`。
- 完整任务合同为 3/4 PASS；相较上一轮的 2/4 有方向性改善，但模型采样与并发时段仍是混杂因素。
- 正式评分报告：`/Users/lsy/trials/run2-t05-rerun-1bacc21/EVALUATION-T05-RERUN.md`。
