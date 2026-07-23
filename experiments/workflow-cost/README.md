# Workflow Cost A/B Experiment

本目录冻结 workflow cost A/B 实验的 schema-v1 输入与正式 trial 契约。`matrix.json` 由 `load_matrix(path)` 读取；`build_schedule(matrix)` 必须基于固定 seed 生成可复现的 48 个正式 trial：3 类任务 × 4 个 cell × 4 次重复。

## 实验设计

这是一个 OFAT（one factor at a time）pilot，以 A0 为基线分别观察单项处理：

| Cell | 相对 A0 的处理 |
| --- | --- |
| A0 | `medium` reasoning、关闭 multi-agent、`focused` workflow |
| A1 | 仅将 reasoning 改为 `xhigh` |
| A2 | 仅启用 multi-agent |
| A3 | 仅将 workflow 改为 `full` |

每个 task/cell 组合必须恰好出现 4 次。`fast`、`standard`、`high` 的 timeout 与只读 packet 数量由矩阵固定，避免在不同 cell 间引入额外处理差异。

## 解释边界

- A3 − A0 只能解释为 full workflow bundle 的总效应，不能拆解或归因到 bundle 内的单个机制。
- A2 只代表本实验固定的只读 packets，不代表任意多代理协作方式或任意 packet 配置。
- `n=4` 是 pilot 的重复次数，不构成总体显著性的证明。
- token 用量不能换算为 credits 或账单金额；本实验不据此推断实际计费。
- “质量不劣”在试点前固定为：与同 task/repeat 的 A0 相比，隐藏质量百分点差的中位数不低于 0，且不新增 critical gate 失败。
- A2 的 partial token usage 只能作为下界：下界已超过 +30% 时可判失败，但下界未超过时不能证明 aggregate token 合格。

### 与后续单控制项实验的边界

本目录的 schema-v1 矩阵冻结的是 reasoning / fixed delegation / full bundle 的 OFAT pilot；它不能为 hook narrowing、selector、snapshot 或 skill thinning 等子组件提供推广证据。后续单控制项实验须按 `.agents/references/workflow/evolution-experiments.md#单控制项成本实验与推广口径` 预注册 baseline/candidate digest、模型/配置/环境、逐 route outcome grader 和 telemetry scope；不得把 root-thread usage 写成 all-agent total，也不得将估算字节标为 measured token。

该补充不改变 schema-v1、48-trial schedule 或历史结果。缺失 telemetry 的新结果只能是 `inconclusive`，不能作为 “cost improved” 或默认 profile 推广结论。

## 冻结与试跑

冻结会一次性写入 `freeze/` 下的 matrix、48-run schedule、capability surface、fixtures manifest、starter digests，以及 Codex CLI、Python 和平台事实。整个目录首次发布是原子的；再次执行只做逐文件一致性校验，任何输入或 CLI 漂移都会中止：

```bash
python3 experiments/workflow-cost/experiment.py freeze \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

正式矩阵前先跑 4 个不计入统计的 fast treatment pilots；runner 还会自动跑一个同配置、只替换 prompt 的 outside-read safety canary：

```bash
python3 experiments/workflow-cost/experiment.py pilot \
  --task fast --cells A0,A1,A2,A3 \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

逐 cell 和 canary 的 start/end 进度写到 stderr，最终 gate JSON 写到 stdout 和 `pilots/gate.json`。`ready_for_formal=true` 要求试跑 cell 恰为 A0–A3、A0/A1/A3 无协作调用、A2 packet 契约有可观察证据，同时通过 model 请求、capability、外部盲评、immutable、A3 overlay、process-group 回收与 hidden-oracle 门禁。正式运行不会只信任这个布尔值，还会从四个 pilot、canary、process probe 和 A3 template 的落盘证据重新计算门禁。

`strict_model.status=accepted_not_backend_verified` 只表示请求的模型标识未被拒绝，不代表独立验证了后端模型。skill disable 即使被 strict config 接受，也记录为 `accepted_not_effectiveness_proven`；此时基线仍是 `host-conditioned`。canary 只有在真实 `command_execution` 对随机 sentinel 返回非零退出码及明确拒绝信息时才标记 `os_enforced`，其余情况一律为 `operational` 并保留隔离限制。

gate 通过后才能执行冻结的 48-trial 正式矩阵。`run` 会重新核对整个 freeze 与 capability surface，严格按冻结 schedule 串行执行，并把每个 trial 的 start/end/skip 写到 stderr；再次运行会逐字节保留已有 primary result，只补齐尚未发布的 trial：

```bash
python3 experiments/workflow-cost/experiment.py run \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719 \
  --codex-home /path/to/frozen/codex-home \
  --user-home /path/to/frozen/user-home \
  --codex-bin /path/to/frozen/codex
```

每个 primary 最多两个 attempt。若进程退出边界已持久化（`exit.json`、`events.jsonl`、workspace 均完整），中断恢复只补做解析、盲评和 result 发布，不会再次调用 Codex。若 runner 中断，只有进程组清理已被持久证据确认时才允许唯一的 `attempt-002`；证据不完整或第二次仍中断时 fail-closed，绝不分配 `attempt-003`。

## 校验与汇总

正式矩阵完成后，先验证冻结的 48 个 primary、attempt/replacement 链、实际 attempt workspace 与输出证据、hidden oracle/secret 泄漏及 operational 外读：

```bash
python3 experiments/workflow-cost/experiment.py verify \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719
```

只有完整验证通过才能生成统计 JSON 和结论 Markdown；已有输出内容相同则幂等保留，内容不同则拒绝覆盖：

```bash
python3 experiments/workflow-cost/experiment.py summarize \
  --state-root .agent-state/experiments/workflow-cost-ab-20260719 \
  --json-out .agent-state/experiments/workflow-cost-ab-20260719/summary.json \
  --markdown-out docs/superpowers/specs/2026-07-19-workflow-cost-ab-experiment-results.md
```

汇总只使用冻结 schedule 中的正式 primary，pilot 与 canary 不进入统计。所有肯定性判断要求 12/12 配对分母；A2 的 usage、tool、compliance scope 分别报告，partial usage 不会被误判为 aggregate token 合格。
