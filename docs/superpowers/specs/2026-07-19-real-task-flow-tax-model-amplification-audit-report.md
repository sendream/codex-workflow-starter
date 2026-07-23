# 真实任务流程税与模型放大器改造设计

> 状态：审计与 48-trial 正式实验已完成；starter-pack 改造仍待用户后续授权。
>
> 本文是设计与审计记录，不是 runner、任务状态源或实施授权。当前只固化结论，不修改 starter-pack、业务项目、Codex Home、模型配置或 hooks。

## 结论

当前确实存在模型放大问题，但“模型太强”不是首要根因。

更准确的因果关系是：超长 active task 和历史迁移债提供了巨量上下文，starter-pack 为高风险任务叠加 planning、证据、review、closeout 和 hooks，当前默认的 `gpt-5.6-sol + xhigh` 又让模型更充分地推理、检查和执行这些要求；启用子代理后，每个线程还会独立消耗模型与工具 token。三者相乘，任务就会变慢。

模型能力增强本来可以减少试错。现在的问题是工作流没有利用这种能力做减法，反而让更强、更听从约束的模型执行了更多历史上累积的规则。换弱模型可能暂时少消耗一些，但也可能只是漏掉流程，不能算真正优化。

现有证据支持以下排序：

1. 真实业务和外部系统复杂度是 release 类任务的必要成本。
2. 超长任务不 rollover、根三文件持续累积，是 `quant` 最大的结构性固定税。
3. SDD、TDD、逐轮 reviewer、fresh verification 和全量回归相互叠加，是主要乘法成本。
4. starter-pack 的静态上下文、strict closeout 和 full hooks 构成稳定流程税。
5. `Sol + xhigh` 与多代理是高置信放大器；同一模型下的正式对照已确认 reasoning 与 full workflow 的成本税，但“模型版本演进本身是历史成本首因”仍无识别证据。

## 审计边界

本轮只读检查了：

- workflow 源仓库及最近演化历史；
- `kxslyy_2` 和 `quant` 的根三文件、archive、run manifest、reviewer result 与代表任务链；
- 当前本地 Codex 的非敏感模型、reasoning、feature 配置；
- 2026-07-19 获取的官方 Codex 手册中关于模型选择、reasoning 和 subagent 的说明。

没有读取或记录密钥、业务账号和私有凭据，也没有修改全局 Codex Home。用户后来明确授权将 full workflow overlay 同步到 `/home/lsy/zhendan/oa_sys`；该目录完成 full smoke，未作为本次成本实验的业务代码样本。由于历史 manifest 没有实际 token 数，本文用上下文字节、run/manifest 数、review 轮次、工具 wall-time 和重复验证作为代理指标，不把这些代理值冒充账单 token。

## 直接证据

### 模型与运行时

2026-07-19 的本地默认配置快照是：

| 项目 | 当前值 | 影响 |
|---|---|---|
| model | `gpt-5.6-sol` | 面向复杂、开放式、高价值任务的深度模型 |
| model reasoning | `xhigh` | 对所有任务使用特别高的推理强度 |
| plan reasoning | `high` | planning 也使用高推理强度 |
| service tier | `default` | 当前默认不是 fast service tier |
| features | `multi_agent=true`、`hooks=true`、`fast_mode=true` | 能力可用不等于每次都应触发；fast 可用也不等于当前启用 |
| agent role override | 未配置 | reviewer/subagent 默认继承主模型与 effort 的可能性较高，历史实际参数不可重放 |

官方 Codex 手册给出的边界很明确：

- `medium` 是多数 agent 的平衡默认，`xhigh` 用于特别困难的推理；reasoning 越高，响应时间和 token 使用越多。
- 默认 Power 组合是 `gpt-5.6-sol + medium`，应使用能达到目标的最低 reasoning effort。
- 每个 subagent 都会独立执行模型和工具工作，因此比可比的单 agent 运行消耗更多 aggregate token；并行主要优化可并行任务的墙钟时间。
- Fast mode 提高速度并增加 credits 消耗，不是降低 token 或流程重量的办法。

来源：

- [OpenAI Codex Models](https://learn.chatgpt.com/docs/models)
- [OpenAI Codex Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [OpenAI Codex Speed](https://learn.chatgpt.com/docs/agent-configuration/speed)
- [OpenAI Codex Best Practices](https://learn.chatgpt.com/guides/best-practices)

当前 Linux 配置文件在本次审计当天有更新时间，但没有同一路径的历史快照。挂载的另一套旧 Codex Home 使用 `gpt-5.5 + high`，它不能证明历史任务实际采用了哪个模型。不能把今天的默认配置倒推成所有历史 run 的有效参数。

### 工作流静态上下文

`context-select.py` 使用 `bytes / 4` 做粗估。该值不是账单 token，但足以比较相对重量。

| 路径 | 初始必读估算 | 全生命周期候选估算 | 说明 |
|---|---:|---:|---|
| fast / low | 6.6k | 6.6k | 仅项目 `AGENTS.md` 已占 fast 预算的大部分；另有全局 AGENTS 和系统指令未计入 |
| standard complex | 10.1k | 41.5k | planning 初始只算两份文件，验证、review、三文件和 skills 被放到 conditional |
| high / cross-package | 10.1k | 41.5k | review 阶段强路由累计约 21.3k；常见端到端静态审计约 52.4k |
| release / external-system | 11.9k | 52.9k | 常见端到端静态审计约 69k，尚未计业务源码和 evidence artifacts |
| `quant` 当前 high slice | 11.9k | 614.3k | 主要来自 2.25 MB 根三文件 |

selector 当前按“单阶段峰值”判断 `within-budget`，不看一个任务跨 planning、implementation、review、verification、closeout 的累计读取，也不限制动态三文件。因此 release 的累计必读面和 `quant` 的 614k 候选上下文仍会显示阶段内预算通过。

工具面报告显示，业务项目单个 project `AGENTS.md` 约 6.6k token，按需 workflow references、skills 和 code review 约 50k–57k；再叠加全局 AGENTS 约 1.7k。典型复杂 bug 若同时触发 `using-superpowers`、project-context、planning-with-files、systematic-debugging、TDD 和 verification，光这些规则正文粗估就可接近 28k token，尚未读取业务代码。

### 工作流自身增长

从 starter-pack 初始提交到当前版本：

| 指标 | 2026-04-22 初始 | 当前 |
|---|---:|---:|
| project `AGENTS.md` | 124 行 / 6,049 B | 208 行 / 26,229 B |
| `progress.md` 兼容模板 | 41 行 / 912 B | 573 行 / 50,032 B |
| scripts | 2 | 55 |
| references | 5 | 18 |
| eval assets | 6 | 71 |
| templates | 4 | 29 |
| AGENTS 中规则性词语粗略计数 | 11 | 79 |

最近的 modularization 确实把旧的单体 `workflow-details.md` 拆成按阶段模块，降低了单阶段峰值；但 compatibility index、旧模板和旧 eval runner 都保留了。最近 15 个提交里，修改 starter-pack 的 8 个提交全部是 LOC 净增加，新增 26 个 starter-pack 文件、删除 0 个。当前全量 eval 仍顺序保留旧 shell runner、主 Python runner和 modularization runner。

这说明工作流已经有“减少流程税”的设计意识，但缺少退出机制和净成本约束。新机制多为显式或 report-only，不一定增加普通业务 gate，却持续增加源仓维护、同步、扫描和全量验证成本。

### 真实项目样本

| 样本 | 规模与耗时代理 | 判断 |
|---|---|---|
| `kxslyy_2` 三端手册 | 约 27 分钟、4 slices、1 manifest、2 个显式验证、0 reviewer、0 deploy | 标准任务没有自动膨胀到上百 run；业务产物本身是 1,232 行和 488 项映射 |
| `kxslyy_2` S1 remediation | 约 17 小时 manifest 窗口、13 slices、41 summary manifests、9 次有界部署、至少 6 次 reviewer 线索 | 外部环境和真实缺陷是主成本，review/closeout 进一步放大 |
| `kxslyy_2` seven-defect | 约 5 小时 41 分、同一 reviewer 约 4 轮 | finding 有价值，但逐轮修复和复审造成串行成本 |
| `quant` 根任务 | 2026-06-20 至 7-18、180 commits、跨 25 次 workflow apply；根三文件 13,593 行 / 2.25 MB | 名义上的一个 task 实际是 program/epic，rollover 规则没有落地 |
| `quant` S207 | 98 run/command、14 fail、至少 7 个持久 reviewer result、约 6.56 小时至提交 | reviewer 找到真实 TOCTOU、symlink 和数据契约缺陷；多轮复审成本也真实存在 |
| `quant` S208-D7 | 18 个交付文件、7,124 行新增；8 个 SDD tasks、保守计数 22 manifests，约 15.94 小时下界 | 用户明确选择逐 task implementer/reviewer/TDD；成本不是模型单方面扩展 |

`quant` D7 的三个 aggregate/final evidence run 分别约 719 秒、765 秒和 793 秒。它们证明完整测试和 evidence 封装本身就有显著工具时间。后续若只改 review/evidence 元数据而 source、tests、toolchain digest 不变，仍重新运行全套，会产生可以避免的重复成本。

两个项目共检查到 6,492 个 manifest，没有一个记录实际数字 token。`kxslyy_2` 有 27 个、`quant` 有 62 个 `role-review-result.json`，但没有对应 campaign `metrics.json`。因此 reviewer 的质量收益有事实案例，aggregate token 和 accepted-finding rate 却无法计算，workflow-value report 也得不到 current cohort。

## 根因分析

### 模型能力是放大器，不是独立根因

存在以下交互效应：

1. 更强的模型更容易识别并严格执行嵌套规则，而不是像较弱模型那样漏掉 gate。
2. `xhigh` 让每一次规划、review、边界检查和返修使用更多 reasoning。
3. Policy-Auto reviewer、Superpowers SDD 和主动并行规则会创建额外模型线程；每个线程重新读取 packet、规则和 diff。
4. 大上下文窗口让 2.25 MB 根状态“还能继续读”，反而延迟了 rollover。能装下不等于应该装下，长上下文仍会产生污染、重复输入和 context rot。

模型升级也可能减少尝试次数、发现更深缺陷。因此不能用“更强模型输出更多”直接推导负收益；必须比较相同任务下的质量、时间和 aggregate token。

### 工作流已经知道流程税，但没有形成闭环

现有设计已经包含 flow-tax、stale-assumption、context budget 和 reviewer metrics 等概念，问题在执行层：

- `workflow-value-report` 没有 current epoch 样本；generic business manifest 还可能被错误归到 workflow outcome。
- manifest 的 `token_usage` 几乎全部是 `unavailable/missing`。
- context budget 只看阶段峰值，不看任务累计和动态状态体积。
- `progress.md` 接近 300 行时应 rollover，但 `quant` 已到 7,273 行，仍只是软提醒。
- reviewer 有 89 个持久结果样本，却没有统一成本与 finding disposition 指标。
- full hook 对 tier 不敏感。`quant` 的 user-prompt hook 当前只能解析出 active plan，却输出 `Task/Current phase=未填写`；每次 Bash 后继续注入通用提醒。
- 本轮在 TTY 中复验 full smoke 时，`planning-hook.py` 对 `post-bash` 事件仍无条件执行 `sys.stdin.read()`；交互式 stdin 不会 EOF，因此 smoke 会在模板用例永久等待。这是可复现的 hook 正确性与流程税问题，不是模型行为。
- strict closeout 固定启动 orchestrator 和 8 个 child validators，多次解析相同 Markdown；artifact 越多，后续 packet/run/archive 校验进程线性增加。
- compatibility assets 没有删除版本，新的 runner、模板、validator 只进不出。
- report-only 授权验证器把路径中的独立单词 `and` 也当成多路径分隔符。本报告原文件名因此被误判，产生了一轮额外诊断和重跑；这是 validator 自身制造流程税的直接样本。

### 任务粒度错误比单个字段更昂贵

`quant` 的根任务跨 28 天、180 commits 和 25 次 workflow apply。这个对象应该是 program，而不是一个持续追加的 active task。所有新 slice 都重新背负旧 lifecycle、waiver、manifest 缺口和 closeout 债务。

优先把 program 和 current slice 分开，比删几个 manifest 字段收益更大。权威 active state 仍只保留根三文件；program 历史通过 reference-only archive summary 和一个 aggregate evidence index 查询，不新增第二状态源。

## 方案比较

### 方案 A：只降低模型或 reasoning

做法：全局从 `xhigh` 调到 `high/medium`，或换更快模型。

优点是实施快，能直接降低部分延迟和 reasoning token。缺点是 2.25 MB 状态、重复 review、9 进程 closeout 和 hooks 仍在；高风险任务还可能损失缺陷发现能力。它适合作为实验变量，不适合作为唯一修复。

### 方案 B：只瘦身 starter-pack

做法：缩短 AGENTS、合并 validators、减少模板、收窄 hooks、强制 rollover。

它能修复结构性固定税，但所有任务继续用 `Sol + xhigh`，子代理也继承同样成本。工作流变轻以后仍可能在普通任务上过度推理。

### 方案 C：自适应工作流与模型配置一起改

这是推荐方案：先建立成本基线，再同时处理任务粒度、上下文预算、review/验证批处理和按风险选择 reasoning。高风险安全 gate 保留，普通任务不再默认支付 release 成本。

用户本轮要求“后面一起改造”，本文按方案 C 固化后续范围。真正修改 starter-pack 或 Codex Home 前仍需单独实施授权。

## 目标设计

### 按风险选择模型与 reasoning

建议先作为可回退实验，不直接改全局默认：

| 任务类型 | 默认候选 | 升级条件 |
|---|---|---|
| fast / 明确单点 | capable model + low/medium | focused 验证失败、影响面不清才升级 |
| standard | Sol/Terra + medium | 跨层推理、重复失败、重要 review 才到 high |
| high | Sol + high | 安全、密码学、复杂并发、证据完整性确有需要时到 xhigh |
| release / external | 主 agent high；关键 reviewer 可 xhigh | 不让所有探索、提取、文档和只读 scan 继承 xhigh |

不能在 starter template 中写死本地 model slug。实现应使用 Codex profile 或任务启动参数；修改全局 Codex Home 必须另获用户授权。

### 累计上下文预算

把 `context-select` 从“单阶段峰值”升级为同时报告：

- always-visible tokens；
- current-stage required tokens；
- end-to-end cumulative workflow tokens；
- active-state tokens；
- reviewer packet tokens；
- projected aggregate agent tokens。

首轮试验目标：

| 指标 | 当前 | 目标 |
|---|---:|---:|
| global + project always-on | 约 8.3k | ≤5.5k |
| tier 累计强路由 | standard 10.1k / high 21.3k / release 46.4k | ≤12k / ≤20k / ≤30k |
| 常见端到端静态面 | 35.9k / 52.4k / 69.0k | 至少降低 35% |
| mandatory template sections | 24 / 38 / 40 | ≤12 / ≤24 / ≤28 |
| active progress rollover | 规则提示约 300 行 | 达阈值必须产生明确 rollover decision，不再静默累积 |

这些是 trial acceptance，不是永久硬编码。若质量下降，应按具体机制恢复，不回到全量默认。

### program 与 current slice 两级收口

- 根三文件只保留当前 active slice 和单一 Next Action。
- major phase、明确交付点或状态超预算时，归档当前 task，下一 slice 使用新 active task id。
- current-slice closeout 只消费该 slice 的 aggregate manifest 和当前 waiver。
- program final closeout 才扫描历史债务；历史缺失只声明，不伪造。
- `.superpowers/sdd/progress.md` 只能是 derived/disposable scratch，不与根三文件共同承载权威状态。

### 证据、review 和全量回归批处理

- 每个 slice 只公开一个 aggregate evidence manifest；summary 引用该入口和计数，不展开几十到上百条路径。
- exploratory run 默认不生成交付 manifest。保留首次 RED、最终权威 PASS 和改变结论的关键失败。
- reviewer 在实现前做一次有边界的风险预审，修复按 finding family 批处理；默认只允许一次 closure re-review。出现新 S0/S1、范围变化或证据失效时才增加 review epoch。
- reviewer result 自动生成 started、findings、accepted/rejected、plan_changed、elapsed、token status 等派生指标，不要求手工再写一套表。
- 完整测试 evidence 绑定 source、tests、lockfile/toolchain 和命令 digest。仅文档、packet 或 evidence metadata 变化且这些 digest 不变时，允许复用已验证的 full-suite manifest，只重跑受影响 validator。
- 完成语义拆成 `task_execution_status`、`release_verdict`、`delivery_status`、`completion_scope` 和 `open_blockers`。

### closeout、hooks 与兼容资产

- strict closeout 复用一次 Markdown parse，将固定 9 个进程降至不超过 4 个，同时保持检查覆盖。
- full hooks 不再每次 Bash 注入通用 evidence 提醒；只在验证命令、状态真正变化或 stop 时给一次有信息量的提醒。
- `planning-hook.py` 只在 `stop` 事件读取 JSON stdin；`session-start`、`user-prompt` 与 `post-bash` 必须不读 stdin，并补一个 TTY smoke 回归用例。
- hook parser 无法识别 Task/Phase 时不输出 `未填写` 噪声，改为 report-only diagnostic。
- report artifact 路径应按 Markdown 单元格或反引号 token 精确解析，不能再用自然语言 `and/和` 无条件拆分文件名。
- dirty scan 排除 Git ignored、`__pycache__` 和 runtime state，减少重复目录遍历。
- workflow 兼容模板、compatibility index 和旧 eval runner必须有退役版本；新增机制需要说明 replace/merge/remove 关系。
- 每个 workflow-source commit 报告 default/explicit/reference-only、token delta、validator process delta 和 hook-event delta；滚动窗口要求 default-path cost 不净增长。

### 分发、epoch 与存储

保留上一轮审计建议：

- apply receipt 增加 source revision、tree digest 和 `workflow_synced_at`；任务与 archive 派生 `task_epoch`。
- generic business manifest 没有显式 workflow attribution 时保持中性。
- archive apply 后立即 strict hygiene；manifest 原子写入，坏 JSON 标成 `capture-incomplete` 并隔离。
- Source Root Registry 校验真实 Git root；sync audit 精确解析 Structural Index current status。
- ignored/local/external artifact 记录 delivery disposition。
- `.agent-state` 先做只读热度与 retention 报告；任何压缩或删除必须另获授权。

## 可证伪实验

在冻结的同一 commit、prompt、验收、权限和缓存条件下运行小规模 2×2/分因素试验。不要直接拿真实生产发布做首轮样本。

| 组 | reasoning | agent | workflow | 用途 |
|---|---|---|---|---|
| A0 | Sol + medium | single | focused | 基线 |
| A1 | Sol + xhigh | single | focused | 单独测 reasoning 放大 |
| A2 | Sol + medium | 仅真正独立的 2–4 个只读子任务 | focused | 单独测并行的墙钟/aggregate token |
| A3 | Sol + medium | single | full | 单独测 workflow 固定税 |

任务集至少包括：明确 fast 修复、普通 standard bug、高风险跨层任务。每格至少 3 次并随机顺序；使用 `codex exec --ephemeral --json` 和显式 config override，避免修改全局配置。

统一记录：

- 主线程和子线程 input/cached/output/reasoning token；
- wall time、工具调用、子代理数和 turn 数；
- 读取文件数/字节、manifest 数/字节、重复命令；
- 一次通过率、accepted S0/S1、后续返工；
- business test time 与 agent time 分开。

预注册试验口径：质量相同时，时间或 aggregate token 增加超过 30% 视为负收益信号；多代理只有在墙钟至少下降 25%、aggregate token 增幅不超过 30% 时保留。这是本项目的初始实验阈值，不是 OpenAI 官方标准。

用户随后明确批准“不限制 token 预算”的实验，已按 r2 冻结协议完成。正式结果见 [48-trial 汇总](2026-07-21-workflow-cost-ab-experiment-results.md)。

## 正式实验结果（2026-07-21）

实验在冻结的 `gpt-5.6-sol` 请求、Codex CLI `0.144.6`、同一 fixture/prompt/权限面下完成 48 个 primary（fast / standard / high × A0–A3 × 4 repeat）；两个 5xx 基础设施首尝试按预注册规则各完成一次替换，共 50 attempts。formal verify 扫描了 4,628 个 workspace 文件，确认 frozen schedule、attempt chain、hidden oracle、secret pattern 和可观察外部路径审计均通过。

| 对比 | 根报告 token 中位变化 | 墙钟中位变化 | 质量配对中位差 | 预注册结论 |
|---|---:|---:|---:|---|
| A1（仅 xhigh）−A0 | +41.0% | +36.5% | 0 pp | negative signal |
| A2（固定只读 delegation）−A0 | +73.0% 下界 | +18.2% | 0 pp | reject by current evidence |
| A3（full workflow）−A0 | +305.9% | +40.7% | 0 pp | negative signal |

- A1 与 A3 在 12/12 配对中均没有额外 critical gate 失败；fast/high 隐藏质量均为 100，standard 各条件均为 90，因此 standard 的同一边界缺口不能归因给任何 treatment。
- A2 没有达到“墙钟至少改善 25%”的保留条件，根线程 token 下界已经超过允许的 +30%，且 1/12 样本将一个有效子代理 UUID 截断后传给 wait，导致 `awaited_all=false`。A2 的 all-agent usage/tool/compliance telemetry 仍是 partial，不能把根线程 token 当成 aggregate 账单。
- 这识别的是同一 requested model 下 reasoning、固定 delegation 与 full workflow bundle 的处理效应；不比较旧/新模型版本，也不证明后端模型身份。baseline 仍为 host-conditioned，隔离为 operational，`n=4` 是重复 pilot，不作总体显著性主张。

因此，“模型进化太强”不成立为独立根因；更准确的结论是：更高 reasoning 会显著放大成本，而 full workflow 是本轮最大的稳定成本源。多代理在这个固定 packet 方案下既没有速度收益，也引入了协议与观测边界，不能作为默认路径。

## 文章启发与批准的架构取舍（2026-07-22）

已阅读腾讯技术工程的[《从 Vibe Coding 到 Harness——一套大仓 AI 工程化实战》](https://mp.weixin.qq.com/s/LGo7daiYYRf1r_YY3r-cXw)。该文面向稳定的大型业务仓，提出由失败模式驱动的接力阶段、脚本优先、低成本验证先于高成本 review、少量人工确认、软门留痕和删除自我维持复杂度等做法。它是中等可信度的外部实践输入，不替代本地实验，也不构成修改业务项目、全局环境或 starter-pack 的授权。

本仓库是跨项目治理框架，不能照搬其固定 13 阶段、4 专业 agent、业务交付脚本或 MCP 写入模型。批准吸收的内容是原则：每个 gate 必须有独立失败模式、触发条件、回退点、门类型、证据和默认成本；可由脚本确定完成的工作不交给 agent；昂贵 review 在廉价验证通过后才启动；可继续但不完整的状态留下可审计 soft scar；默认删除不能量化证明价值的常驻协调机制。保留本仓库现有的跨项目安全边界、风险分流、显式权限和“不默认多代理/索引/watch/外部写入”。

该选择的完整目标架构、分批范围、验收与回退条件见[工作流成本优化目标设计](2026-07-22-workflow-cost-optimization-design.md)。该设计已经获方向确认，但 `starter-pack` 行为改造仍待实施计划和逐批执行。

## 后续实施批次

下列历史批次建议保留为审计时的细化输入；后续实施以[工作流成本优化目标设计](2026-07-22-workflow-cost-optimization-design.md)的 P0–P4、gate 准入契约和授权边界为准。

### 第一批：先让成本可见

影响：base project、starter distribution scripts、report/eval；不改 global。

- 修正 epoch/source provenance。
- 扩展 context selector 的累计预算和 active-state 体积报告。
- aggregate manifest 自动记录 wall-time、tool calls、agent/review epochs、token status。
- 修正 workflow-value 的因果归因和坏 manifest 隔离。
- 增加 positive、negative、boundary/no-trigger eval。

### 第二批：无争议的结构减法

影响：base project；full 只更新对应 smoke/eval，不增加 hook。

- current slice/program 两级 closeout。
- root state rollover 和 aggregate evidence。
- archive strict self-check、manifest 原子写入。
- 合并 strict closeout 解析/进程。
- 完成语义、delivery disposition 和 reviewer metrics。

### 第三批：降低默认路径成本

影响：base + full；global/profile 改动必须单独授权。

- 缩短 always-on AGENTS，把唯一 owner 之外的重复规范降为索引引用。
- 收窄 skill/reviewer/ship-check 触发，限制 review epoch。
- 降低高频 hook 注入和 dirty scan。
- 建立 full-test evidence reuse contract。
- 合并 eval runners，并为 compatibility assets 设置退役版本。
- 通过临时 profile 做 medium/high/xhigh A/B，再决定是否调整本地默认。

### 第四批：业务项目迁移与复测

- 先在临时目录 full apply + smoke/eval。
- `quant` 以独立 migration task rollover，不补造历史 A70 evidence。
- `kxslyy_2` 在当前业务任务边界后原子同步，不把 DED/488/Git delivery 状态混入 starter 模板。
- 两项目分别跑一组 fast、standard、high/release 样本，对比改造前后质量、时间和 aggregate token。

## 验收标准

后续改造完成必须同时满足：

1. fast/standard 的静态和实测 workflow token 显著下降，且不触发额外 reviewer、full template 或 strict release closeout。
2. high/release 保留 review-only 边界、release source、negative authority、rollback 和 S0/S1 发现能力。
3. 同一 source/test/toolchain digest 不再因纯 evidence 文案修订重复跑完整测试。
4. 一个 task 不再跨数十天和数百 commit 持续追加根三文件。
5. workflow-value 能区分 legacy/migration/current，普通业务 PASS/FAIL 不再被当成机制收益。
6. reviewer 有质量和成本指标，不能只凭“发现过问题”无限增加轮次。
7. full hooks、strict closeout 和 eval runner 的进程/注入/文件数量有可复验下降。
8. source smoke、full 临时 apply smoke、正向 eval 和至少一个反向失败场景通过。

## 保留边界

- 不删除高价值安全、权限、发布来源和回退 gate。
- 不新增默认 runner、memory DB、Graphify watch、CodeGraph 自动索引或默认多 agent 编队。
- 不把 token 下降置于正确性之上；比较必须同时记录质量和返工。
- 不自动修改 `/mnt/d/WSL/codex-home` 或其他全局 Codex Home。
- 不自动清理两个业务项目的 `.agent-state`。
- 不用当前默认配置倒推历史模型参数；没有 telemetry 的地方明确保持未知。

## 最终判断

“模型进化太强”这个感觉抓到了一个真实现象：更强模型和更高 reasoning 会把一套重工作流执行得更完整，也更贵。但需要修的不是模型能力，而是模型与任务风险不匹配、工作流缺少累计预算、长任务不 rollover，以及 review/验证没有批处理和复用。

后续应采用方案 C：让强模型继续处理真正困难的部分，同时把普通路径、重复上下文和重复验证削掉。基于正式结果，后续实施应以 `focused + medium` 作为默认候选、把 `xhigh` 设为风险/失败升级项、禁止默认 A2 delegation，并把 full workflow 限于明确高风险或 release 触发；这些是待授权的改造建议，尚未改写 starter-pack 行为。
