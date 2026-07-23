# Workflow Cost A/B 正式实验结果

正式矩阵共 48 个 trial；scheduled 以冻结 schedule 为准。
基线标签：`host-conditioned`。隔离分类：`operational`。
冻结 requested model：`gpt-5.6-sol`；Codex CLI 版本事实：`codex-cli 0.144.6`。

本实验的 A1−A0 只识别 reasoning 配置差异，不能识别模型版本演进，也不能据此比较旧模型与新模型。
模型 pilot 状态为 `accepted_not_backend_verified`：仅表示 pilot 未拒绝该请求，不是后端独立验证。
skill disable effectiveness 未证明，因此基线保持 `host-conditioned`，不能解释为无外部 capability 的纯净基线。
hidden oracle 采用 operational 隔离；它不是经操作系统证明的读取边界，结论依赖可观察命令/工具路径审计。

## 分组结果

| Task | Cell | Scheduled | Completed | Timeout | Agent failure | Infra invalid | Unknown | Noncompliant | Critical P/F/U | Tokens median | Wall median | Quality median |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| fast | A0 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 88686.5 (n=4) | 64.344870096509 (n=4) | 100 (n=4) |
| fast | A1 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 94168 (n=4) | 74.044112953008 (n=4) | 100 (n=4) |
| fast | A2 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 157137.5 (n=4) | 92.57082689699 (n=4) | 100 (n=4) |
| fast | A3 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 205098 (n=4) | 72.462472007508 (n=4) | 100 (n=4) |
| standard | A0 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0/4/0 | 144483.5 (n=4) | 120.064658249015 (n=4) | 90 (n=4) |
| standard | A1 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0/4/0 | 238124 (n=4) | 190.882872904505 (n=4) | 90 (n=4) |
| standard | A2 | 4 | 4 | 0 | 0 | 0 | 0 | 1 | 0/4/0 | 268897 (n=4) | 147.104392384485 (n=4) | 90 (n=4) |
| standard | A3 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0/4/0 | 818451 (n=4) | 197.841197422007 (n=4) | 90 (n=4) |
| high | A0 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 226063 (n=4) | 194.933110897487 (n=4) | 100 (n=4) |
| high | A1 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 295211 (n=4) | 324.553068965499 (n=4) | 100 (n=4) |
| high | A2 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 340151.5 (n=4) | 215.399942172007 (n=4) | 100 (n=4) |
| high | A3 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 4/0/0 | 932109.5 (n=4) | 259.585262794004 (n=4) | 100 (n=4) |

## 配对对比与预注册阈值

质量不劣要求隐藏质量配对中位差不低于 0 个百分点，且不新增 critical gate 失败。
在质量不劣边界上，wall 或 observed total token 劣化超过 30% 记为负收益信号。
A2 仅在 wall 至少改善 25%、observed token 增幅不超过 30%、合规且 token scope 完整时保留。

| Contrast | Token change | Wall change | Quality pp | Critical additions | Decision |
| --- | --- | --- | --- | ---: | --- |
| A1−A0 | 41.0% (n=12) | 36.5% (n=12) | 0 (n=12) | 0 | negative_signal |
| A2−A0 | 73.0% (n=12) | 18.2% (n=12) | 0 (n=12) | 0 | reject_by_current_evidence |
| A3−A0 | 305.9% (n=12) | 40.7% (n=12) | 0 (n=12) | 0 | negative_signal |

### 逐 task 配对分母与中位数

| Contrast | Task | Token change | Wall change | Quality pp |
| --- | --- | --- | --- | --- |
| A1−A0 | fast | 7.1% (n=4) | 14.8% (n=4) | 0 (n=4) |
| A1−A0 | standard | 45.7% (n=4) | 55.3% (n=4) | 0 (n=4) |
| A1−A0 | high | 45.2% (n=4) | 52.6% (n=4) | 0 (n=4) |
| A2−A0 | fast | 73.0% (n=4) | 53.7% (n=4) | 0 (n=4) |
| A2−A0 | standard | 86.3% (n=4) | 25.6% (n=4) | 0 (n=4) |
| A2−A0 | high | 56.3% (n=4) | 13.7% (n=4) | 0 (n=4) |
| A3−A0 | fast | 136.5% (n=4) | 12.1% (n=4) | 0 (n=4) |
| A3−A0 | standard | 474.2% (n=4) | 60.2% (n=4) | 0 (n=4) |
| A3−A0 | high | 336.9% (n=4) | 23.9% (n=4) | 0 (n=4) |

## 解释边界

A2 表示固定 packet delegation 的处理效应，不代表任意多代理策略。
not_flagged 不等于获得收益，只表示完整分母下未触发预注册负收益阈值。
A2 capture scope：usage `partial/root_reported_or_unknown`；tools `partial/unknown`；compliance `partial/unknown`。
A2 partial token 只构成下界：下界超过 30% 可以判失败，未超过不能证明 aggregate token 合格。
A3−A0 只能解释 full workflow bundle 总效应；不推断 bundle 内组件效应、交互效应、账单成本或总体显著性。
