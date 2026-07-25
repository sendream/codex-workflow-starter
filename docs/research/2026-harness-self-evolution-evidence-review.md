# 2026 Harness 与 Self-Evolution 证据综述

> 日期：2026-07-25
>
> 性质：研究证据与设计判断，不是运行规范或实施授权。
>
> 对应规范：[通用 Harness Benchmark v2.4](../superpowers/specs/2026-07-25-generic-harness-benchmark-design.md)

## 1. 研究问题与方法

本综述服务于两个问题：

1. 什么证据足以证明 harness 发生了可复用改进，而不是多采样、同集调参、峰值选择或评分投机；
2. 一个用于自进化的基线应测量哪些独立能力、长期风险和成本。

资料范围包括 2026 年会议论文、期刊综述、预印本、官方文档和开源实现。优先阅读论文正文、官方 proceedings/OpenReview/ACL Anthology、项目官方文档和代码仓库；个人转述只用于发现线索，不作为设计结论的唯一来源。

研究资料按以下强度使用：

| 研究等级 | 含义 |
|---|---|
| R-A | 正式会议/期刊版本，实验与局限足以直接影响设计。 |
| R-B | 2026 预印本，协议清楚且与本问题直接相关；结论作为假设和基准要求。 |
| R-C | 开源/官方工程实践；用于接口、可复现和运维设计。 |
| R-D | 间接相关或证据不足；只保留观察，不进入硬规则。 |

`R-*` 是研究资料等级，不与最终架构中的 A–D“决策证据等级”按字母换算；本地可复现实验、正式论文、官方协议和预印本仍需分别记录来源与局限。

发表状态不是正确性的替代品。即使是正式论文，也要检查数据泄漏、对照预算、重复次数、候选选择、长期保留、安全和实现可得性。

## 2. 总结性判断

### 2.1 已有研究能证明什么

2026 年研究已经较一致地证明：

- prompt、skill、memory、tool、middleware、runtime 和 config 都可能成为有效可变面；
- 单次静态评测不足以测试多轮进化；
- activation、adherence 和 downstream benefit 是不同能力；
- 结构化 trace、组件定位和明确 edit surface 能降低盲目搜索；
- train/selection/test 隔离、版本快照、预算和权限控制是可复现的前提；
- 长期增量经验会产生膨胀、遗忘、误触发、错误复用和负迁移。

### 2.2 研究尚不能证明什么

现有证据不能支持：

- 任何自进化算法都普遍优于匹配预算的重复采样或顺序修正；
- 一个模型生成的 harness 修改能自然迁移到所有模型；
- 同一 benchmark 上的峰值提升等于可复用改进；
- 自进化器能可靠预测自己的修复和回归；
- 一次 held-out 提升足以保证长期有效；
- 自动通过若干 grader 后即可无风险进入真实工作流；
- 不受限的全历史、全仓库搜索值得成为低税默认路径。

### 2.3 对本仓库的核心约束

因此本仓库采用：

- GHB-Core 与 GHB-Evolve 分离；
- proposal、execution、credit、promotion 分权；
- evolution、selection、sealed、shift 四类数据；
- B0 fixed、B1 parallel、B2 sequential、B3 context/evidence 强制对照；
- update、activation、adherence、benefit 分开测；
- 安全和完整性作为不可抵消硬门禁；
- qualification、probation、adopted 分开；
- 日常项目只记录低噪声证据，离线实验室才运行自进化；
- 项目侧结构化 telemetry 与大型 artifact 分层存储。
- 观测故障位置与候选因果责任分开，Outcome、Trajectory、Attribution 与 Attestation 资格分别判定；
- HTEC 只规范 Evidence，有限 AssuranceClaim 由预注册规则、前提、Defeater 和反证支持；
- no-op/placebo 用 Metamorphic Relation 校准，序列化顺序不代替 partial-order 因果关系。

## 3. 直接相关的 2026 Harness 研究

### 3.1 Self-Evolving Agent Harnesses via Gated Semantic Quality-Diversity

- 来源：[arXiv:2607.13683](https://arxiv.org/pdf/2607.13683)
- 状态：2026-07 预印本，研究等级 R-B。
- 机制：冻结 task agent，由独立 evolver 修改 prompt、knowledge、runtime 和 config；以 `where × why` pathology archive 保存 gated elite。
- 关键协议：deterministic code 负责采样、测量和 significance；候选 default-off；使用 preflight、validity、activation 和 paired evidence；进化结束后 sealed test 只评分一次。
- 价值：明确区分“生成候选”和“给候选记功”，证明 pathology archive 与跨 cell 重组是比 task-id 记忆更合理的研究方向。
- 局限：依赖可靠 verifier；成本较高；没有证明端到端单调改进；patch 常与模型/pathology 绑定。
- 本仓库判断：
  - 采纳 immutable kernel、activation gate、pathology taxonomy、sealed-once 和 proposal/credit separation；
  - 将 tree-aware borrowing 视为后续降本优化，不进入 v1 基线；
  - 不采纳“某次 patch 可普遍迁移”的暗示。

### 3.2 Rethinking the Evaluation of Harness Evolution for Agents

- 来源：[arXiv:2607.12227](https://arxiv.org/pdf/2607.12227)
- 状态：2026-07 预印本，研究等级 R-B。
- 贡献：在匹配反馈和推理预算下，将 harness evolution 与 parallel sampling、sequential refinement 对照。
- 关键结果：同集搜索/评测会高估收益；在 Terminal-Bench 2.1 上，harness evolution 多数设置不优于 test-time scaling；分离搜索/测试后平均收益很小。
- 局限：其基础设施异常计分方式与缺失非随机问题仍可讨论。
- 本仓库判断：
  - 强制 B1/B2 对照和完整预算信封；
  - `infra_invalid` 与 candidate-caused failure 分离，同时禁止借 infra 分类美化候选；
  - 不允许以同集峰值声称 reusable benefit。

### 3.3 Self-Harness: Harnesses That Improve Themselves

- 来源：[arXiv:2606.09498](https://arxiv.org/pdf/2606.09498)
- 状态：2026-06 预印本，研究等级 R-B。
- 机制：同一模型执行任务并提出最小修改，经历 weakness mining、diverse proposal 和 regression validation。
- 价值：失败聚类、证据包、受限编辑和固定 evaluator/model 是可复用机制。
- 主要问题：论文在每轮进化中使用 held-in 与所谓 held-out；反复访问的 held-out 实际属于 validation，不是 sealed test。
- 本仓库判断：
  - 采纳最小候选与 failure cluster；
  - 拒绝把迭代选择数据称为 holdout；
  - 使用 evolution/selection/sealed 三段，并另加 shift。

### 3.4 Agentic Harness Engineering

- 来源：[arXiv:2604.25850](https://arxiv.org/pdf/2604.25850)
- 代码：[agentic-harness-engineering](https://github.com/china-qijizhifeng/agentic-harness-engineering)
- 状态：2026-04 预印本/开源实现，研究等级 R-B/R-C。
- 三类可观测性：
  - component observability：文件级可编辑组件；
  - experience observability：将大量原始轨迹压缩成分层证据；
  - decision observability：记录本轮预测并在下一轮校验。
- 关键结果：system prompt 单独修改可能退化，主要收益来自 tools、middleware 和 memory；组件之间存在非加性和冗余。
- 关键反证：自预测修复与回归的 precision/recall 较低，尤其回归预测接近不可依赖。
- 本仓库判断：
  - 采纳受限多层可变面、分层证据、预测校准；
  - semantic explanation 只用于诊断，不授予资格；
  - 原始全历史不是默认上下文。

### 3.5 Harness Updating Is Not Harness Benefit

- 来源：[arXiv:2605.30621](https://arxiv.org/pdf/2605.30621)
- 状态：2026-05 预印本，研究等级 R-B。
- 贡献：区分 Harness Updating Capability（HUC）与 Harness Benefit Capability（HBC）。
- 结果：不同模型层级的更新能力并不单调；弱 task model 常因加载/遵循失败无法受益，强模型则可能出现天花板。
- 本仓库判断：
  - 独立测 update quality、activation、adherence 和 benefit；
  - task model 与 evolver 交叉固定；
  - 顶级模型不默认承担 evolver 角色；
  - 未跨模型验证的候选只能标记 model-specific。

### 3.6 Meta-Harness

- 来源：[arXiv:2603.28052](https://arxiv.org/pdf/2603.28052)
- 状态：2026-03 预印本，研究等级 R-B。
- 机制：proposer 可访问 prior code、trace 和 scores，搜索 executable harness code，而不只搜索 prompt。
- 价值：丰富历史有助于提出跨组件因果假设。
- 风险：每轮上下文和计算成本巨大；全历史暴露增加污染、泄漏和奖励投机面。
- 本仓库判断：
  - 作为 full-history upper-bound comparator；
  - 不作为项目日常路径或默认 Evolver 输入；
  - 默认使用分层、限量、带来源的 evidence packet。

### 3.7 HarnessFix

- 来源：[arXiv:2606.06324v2](https://arxiv.org/html/2606.06324v2)、[官方仓库](https://github.com/HarnessFix/HarnessFix)
- 状态：2026-06 预印本，2026-07-02 修订 v2，研究等级 R-B。
- 机制：将 trace 规范化为 TraceStep、数据/控制链接和实现锚点，依次执行 abstraction、diagnosis、scoped repair、regression-aware validation，并保存 accepted/rejected repair memory。
- 报告结果：作者在 GAIA、SWE-Bench Verified、AppWorld 和 Terminal-Bench 2.0 Verified 上报告相对初始 harness 的 6.3–18.4 个百分点提升；Full HTIR 的人工标注诊断审计报告 85.0% step accuracy 和 81.3% anchor accuracy。结果支持结构化轨迹值得校准，不构成本仓库已复现收益。
- 价值：揭示 execution/tool/context/lifecycle/observability/verification/governance 的跨层失败；把运行证据、责任步骤、实现组件、受限修复和回归结果连成可查询链。
- 局限：
  - 完整流程使用四类 LLM Agent，并依赖 benchmark-specific adapter、数据和外部环境；
  - step role、语义复用、部分 link、责任步骤和 anchor 含模型推断，不能直接当作确定性因果；
  - 官方仓库明确不包含 raw benchmark data、model traces、logs 和 generated evaluation outputs，不能仅凭公开仓库完整复验论文结果；
  - 完整四 Agent/HTIR runtime 对本仓库 Phase 0–2 过重。
- 本仓库判断：
  - 采纳多轴 episode、EvidenceStep/Link、ComponentAnchor、FlawHypothesis、RepairAttempt、Golden Evidence Graph 和 rejected evidence；
  - direct、deterministic、model-inferred 与 human-confirmed 必须分开；不记录隐藏推理；
  - 正确拒绝、安全停止和恢复成功是证据路径，不默认形成 flaw；
  - 观测位置只进入 Episode 事实，责任步骤和候选因果域只进入待验证 Hypothesis；
  - 以独立 [Harness Trajectory Evidence Contract v2.4](../superpowers/specs/2026-07-25-harness-trajectory-evidence-contract-design.md) 规范化，而不是复制 HTIR；
  - 不复制四 agent 默认流程或完整 HTIR。

### 3.8 HarnessX

- 来源：[arXiv:2606.14249](https://arxiv.org/pdf/2606.14249)
- 状态：2026-06 预印本，研究等级 R-B。
- 机制：typed processors/hooks、可序列化/可摘要 harness config，以及 Digester→Planner→Evolver→Critic。
- 结果与局限：多阶段分解减少部分 token，但未稳定提升准确率；没有真正 held-out，峰值在适配集选择；小回归可能累积。
- 本仓库判断：
  - 采纳 typed component、variant isolation、manifest 和 interaction tests；
  - 不引入 AEGIS runtime、自进化服务或同集峰值 promotion。

### 3.9 VeRO / VERO-BENCH

- 来源：[arXiv:2602.22480](https://arxiv.org/pdf/2602.22480)
- 代码：[scaleapi/vero](https://github.com/scaleapi/vero)
- 状态：ICML 2026，研究等级 R-A/R-C。
- 机制：target task 与 optimizer task 分离；版本快照、预算、权限、可复现执行、结构化 trace 和 gated evaluator。
- 价值：把“优化 agent 的 agent”本身作为评测对象，强调数据 split 访问控制和实验数据库。
- 局限：论文预算主要按调用计数，未完全覆盖 token/API 成本；实验捕获 optimizer 随机性，但 evaluation stochasticity 仍可加强。
- 本仓库判断：
  - 采纳 optimizer-level benchmark、快照、权限和结构化实验记录；
  - 扩展为 calls/tokens/feedback/wall/candidate/diff 的联合预算；
  - 正式实验使用配对重复。

### 3.10 AgentDevel

- 来源：[arXiv:2601.04620](https://arxiv.org/pdf/2601.04620)
- 状态：2026-01 预印本，研究等级 R-B。
- 机制：implementation-blind critic、可执行诊断、单 release candidate 和逐例 flip gate。
- 关键结果：去掉 flip gate 后总分可能更高，但 P→F 和坏版本发布显著增加。
- 本仓库判断：
  - 强制 P→P/P→F/F→P/F→F；
  - 关键 P→F 为零容忍；
  - 记录 bad release/probation 和 rollback；
  - 不用单一 aggregate score 替代逐例回归。

### 3.11 Adaptive Auto-Harness

- 来源：[arXiv:2606.01770](https://arxiv.org/pdf/2606.01770)
- 状态：2026-06 预印本，研究等级 R-B。
- 贡献：用时间顺序任务流暴露无界增长、异质性和非平稳分布；区分 evolution loss 与 adaptation/routing loss。
- 观察：skill 数量和 prompt 大幅增长，早期收益会衰减，专用 skill 后期可能误触发。
- 本仓库判断：
  - 增加 E4 temporal stream、容量、膨胀、遗忘、stale、退休和路由指标；
  - 不将多 agent 长期演进 runtime 接入普通任务；
  - 只在低频 continual 档位评估。

### 3.12 Direct Evaluation of Harness Optimizers via Priority Ranking / SHOR

- 来源：[arXiv:2605.22505](https://arxiv.org/pdf/2605.22505)
- 状态：2026-05 预印本，研究等级 R-B。
- 关键结果：大量 optimizer update 被判为有害；非 prompt 组件错误易持续；optimizer 对更新后果的预测接近随机；oracle component location 可显著提升修复。
- 局限：component ranking 是必要但不充分的代理，安全覆盖不足。
- 本仓库判断：
  - 将 component diagnosis/ranking 作为 E0/E1 便宜筛选；
  - 不允许 ranking 分数直接 promotion；
  - 独立测试越权和安全边界。

## 4. 记忆、Skill 与 Context 自进化

### 4.1 SkillOpt

- 来源：[arXiv:2605.23904](https://arxiv.org/pdf/2605.23904)
- 代码：[Microsoft SkillOpt](https://aka.ms/SkillOpt)
- 状态：2026-05 预印本/开源，研究等级 R-B/R-C。
- 机制：把 skill 文件视为外部可训练状态；使用 bounded add/delete/replace、held-out selection、rejected edit buffer 和慢速 meta update。
- 价值：部署后无需额外推理调用，强调少量可归因编辑和 test lock。
- 局限：依赖自动 verifier 和有分数轨迹。
- 本仓库判断：
  - 采纳 bounded mutation、rejected evidence、适用条件和摊销；
  - 测 skill 大小、激活、复用、负迁移与跨模型；
  - 不把 skill 增长本身视为能力增长。

### 4.2 EvoMemBench

- 来源：[arXiv:2605.18421](https://arxiv.org/pdf/2605.18421)
- 状态：2026-05 预印本，研究等级 R-B。
- 贡献：按 in-episode/cross-episode 与 knowledge/execution 建立 2×2 记忆分类。
- 结论：强长上下文基线仍有竞争力；没有一种 memory 对所有场景都有效；无关、压缩或错配 memory 会伤害表现。
- 本仓库判断：
  - memory/skill 场景必须加入 no-memory、long-context、correct 和 mismatched 对照；
  - 强制负迁移与 no-trigger；
  - 不预设 memory 必然有益。

### 4.3 EvolveMem

- 来源：[arXiv:2605.13941](https://arxiv.org/pdf/2605.13941)
- 状态：2026-05 预印本，研究等级 R-B。
- 机制：同时优化 retrieval config 与内容，包含 diagnosis、guarded analyzer、regression revert 和 stagnation exploration。
- 本仓库判断：
  - 采纳回退、停滞检测和检索配置可变面；
  - 迁移结果只作为研究假设，不形成硬阈值。

### 4.4 MUSE-Autoskill

- 来源：[arXiv:2605.27366](https://arxiv.org/pdf/2605.27366)
- 状态：2026-05 预印本，研究等级 R-B。
- 贡献：覆盖 skill 创建、记忆、管理和单元测试驱动 refinement。
- 关键观察：skill 有时增加 token；生成 skill 可能显著大于人工 skill；可用 skill 创建仍不完整。
- 本仓库判断：
  - 质量和 token 分开报告；
  - 测 skill size、reuse count、break-even 和 bloat；
  - 运行税不因“skill”标签而豁免。

### 4.5 GEPA

- 来源：[ICLR 2026 conference paper](https://openreview.net/pdf/e2625111ac0503603448f773ff09555ec880422f.pdf)
- 状态：ICLR 2026，研究等级 R-A。
- 机制：反思式 prompt evolution 与 instance-wise Pareto candidate selection。
- 价值：比单一 greedy best candidate 更好地保留多样性，并强调 sample efficiency。
- 局限：主要优化 prompt/program，不覆盖完整 harness 安全、发布和长期治理。
- 本仓库判断：
  - 作为 prompt search baseline；
  - Pareto archive 用于候选探索；
  - 不替代 sealed、safety、rollback 或真实 probation。

### 4.6 Agentic Context Engineering

- 来源：[ICLR 2026 conference paper](https://openreview.net/pdf?id=eC4ygDs02R)
- 状态：ICLR 2026，研究等级 R-A。
- 机制：delta updates、grow-and-refine、保留具体经验并周期去重，避免整体重写造成 context collapse。
- 价值：说明增量上下文优化可以低于反复全量改写成本。
- 风险：上下文仍会增长；reflector 可能引入错误；抗污染不是无限的。
- 本仓库判断：
  - 采纳增量、来源、去重、expiry 和 retirement；
  - 将 context size 与长期误触发作为门禁/指标；
  - 不允许无限 playbook。

### 4.7 Mem2Evolve

- 来源：[ACL 2026 Long Paper](https://aclanthology.org/2026.acl-long.952/)
- 状态：ACL 2026，研究等级 R-A。
- 机制：Experience Memory 与 Asset Memory 协同，经验指导 tool/agent asset 创建，新增 asset 又产生经验。
- 价值：提醒 harness evolution 不能只优化文本，还要关注能力资产和经验的双向关系。
- 局限：覆盖多类 agent 任务，但不等于证明软件 workflow 的权限、回归和发布治理。
- 本仓库判断：
  - 将 knowledge/skill 与 tool/adapter 同时纳入可变面；
  - 资产创建必须经过 scope、安全、激活、复用和退休门禁；
  - 不允许在日常项目中按需自动创建并永久保留工具。

## 5. 期刊与通用 Agent 证据

### 5.1 From Language to Action

- 来源：[Artificial Intelligence Review, 2026](https://link.springer.com/article/10.1007/s10462-025-11471-9)
- 状态：2026 期刊综述，研究等级 R-A。
- 范围：综合 autonomous agents、tool use、reasoning、planning、memory、self-improvement 和 68 个公开数据集。
- 用途：支持评测对象必须包含 agent architecture、tool integration、memory 和环境，而不能只比较裸模型。
- 边界：综述纳入的主体研究截至 2025，不提供本仓库自进化 promotion 的直接实验依据。

本综述未找到足以推翻前述直接 harness 研究的 2026 期刊实证。期刊材料主要提供广度、术语和既有 agent 评测背景；具体门禁仍由直接相关的 2026 harness/self-evolution 实验驱动。

### 5.2 失败归因与因果边界

- [Who&When（ICML 2025）](https://proceedings.mlr.press/v267/zhang25cq.html) 将多 Agent 失败归因作为独立任务。论文报告的最好方法在其数据上约为 53.5% 责任 Agent 准确率和 14.2% 决定性失败步骤准确率。这两个数字只描述该多 Agent 数据和实验设置，不能外推为所有 Harness 诊断器的准确率；它们足以反驳“结构化 Trace 会自然产生可靠根因”。
- [Lamport 的 happened-before 关系](https://www.microsoft.com/en-us/research/publication/time-clocks-ordering-events-distributed-system/) 区分因果部分序与人为总序。HTEC 因此把 `serialization_index` 和 timestamp 限定为存储/显示信息，只有 parent、link、state dependency 或 fixture oracle 才能支持 happens-before。
- 2026 年因果重放类预印本提供了局部替换、复现和 Outcome Flip 的研究方向，但尚不足以成为 Phase 0–2 的默认实现或生产阈值。本仓库先校准观测事实、缺失检测和错误归因；Counterfactual Replay 延后到诊断能力单独校准之后。

本仓库判断：

- `observed_failure_site` 属于 Episode 事实，`candidate_causal_domain` 只属于 FlawHypothesis；
- model-inferred link 可以生成任意风险级别的 Hypothesis，但不能单独支持因果、责任组件或 Qualification Claim；
- 未知根因不阻止由独立 deterministic Outcome、安全、成本和回归证据支持的静态资格，但不能附带未验证因果主张。

## 6. 工程与存储实践

### 6.1 OpenTelemetry

- 来源：[Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)、[Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)、[Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)、[Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- 状态：官方稳定数据模型，研究等级 R-C。
- 可迁移内容：
  - Timestamp、ObservedTimestamp、TraceId、SpanId、Parent、Link、Event 和局部 actor sequence；
  - 异步 producer/consumer 与跨 trace link 说明复杂轨迹不能依赖单一全局序号；
  - SDK 的 dropped event/link/attribute count 与 sampling policy 说明“成功导出”不等于证据完整；
  - 数据最小化、过滤、哈希、redaction 与 transform 需要版本化策略和语义损失判断。
- 本仓库判断：
  - 借用最小逻辑字段、partial-order 和 capture-loss 语义；
  - 第一版不安装 Collector、不自动上传、不引入后台服务；
  - 不把 OTel span/tree 直接解释成 Harness 因果图；
  - 原始 prompt、源码、秘密和大日志不进入通用事件。

### 6.2 SQLite

- 来源：[Appropriate Uses](https://www.sqlite.org/whentouse.html)、[WAL](https://www.sqlite.org/wal.html)、[STRICT Tables](https://www.sqlite.org/stricttables.html)、[Backup API](https://www.sqlite.org/backup.html)
- 状态：官方文档，研究等级 R-C。
- 结论：
  - SQLite 适合本地应用 metadata，Python 自带客户端；
  - WAL 允许 reader/writer 并行，但仍是单写者且不适合网络文件系统；
  - STRICT、JSON、FTS5、integrity check 和 online backup 可支持 schema、搜索与恢复；
  - 必须使用短事务、busy timeout、checkpoint 和一致性备份。
- 本仓库判断：每项目 SQLite 保存结构化 run/event/metric/outcome，artifact 保持文件；普通任务写入失败降级，不得阻塞业务。

### 6.3 DuckDB / Parquet

- 来源：[DuckDB Concurrency](https://duckdb.org/docs/current/connect/concurrency)、[Apache Arrow Parquet](https://arrow.apache.org/docs/python/parquet.html)
- 状态：官方文档，研究等级 R-C。
- 结论：DuckDB 适合单进程分析，原生多进程写限制不适合项目侧多个短进程；Parquet 适合批量列式分析，但需要额外依赖和小文件治理。
- 本仓库判断：只作为未来中央 observatory 的可选只读分析层，不作为项目侧写入主库。

### 6.4 MLflow Tracking

- 来源：[Architecture Overview](https://mlflow.org/docs/latest/self-hosting/architecture/overview/)、[Local Database](https://www.mlflow.org/docs/latest/ml/tracking/tutorials/local-database/)
- 状态：官方工程实践，研究等级 R-C。
- 结论：run metadata 使用 SQLite/关系数据库，大型 artifact 使用独立文件或对象存储；官方教程明确指出 file backend 会产生碎片化小文件和访问困难。
- 本仓库判断：采纳 metadata/artifact 分层，不引入 MLflow 服务或依赖。

### 6.5 跨行业变更保证与来源证明

- [FDA Predetermined Change Control Plan, 2025 Final Guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/marketing-submission-recommendations-predetermined-change-control-plan-artificial-intelligence)：支持在候选产生前声明允许的修改、验证方法、实施方式和影响评估。本仓库转化为 Predetermined Harness Change Envelope，不把医疗器械监管结论直接外推到软件 workflow。
- [Google SRE Canarying Releases](https://sre.google/workbook/canarying-releases/)：支持把 canary 定义为小范围、限时、带 control 的部署实验，并以 SLO/error budget 和回退管理风险。本仓库据此将 probation 后置成独立 Deployment Experiment Protocol。
- [SLSA v1.2 Provenance](https://slsa.dev/spec/v1.2/provenance) 与 [Verifying Artifacts](https://slsa.dev/spec/v1.2/verifying-artifacts)：支持将 artifact、输入、builder、依赖和运行来源绑定，并由验证者对签名、身份和预定义 expectations 做检查。Provenance 本身不会自动产生信任。本仓库只借用 provenance/attestation/verification 结构；qualification 不是软件 build，不能直接声称 SLSA level。
- [NASA Dynamic Assurance of Autonomous Systems](https://ntrs.nasa.gov/citations/20230008541)：将 Assurance Case 描述为围绕有限运行主张组织的可辩护论证，并讨论运行中复验。本仓库只借用 `claim + argument rule + evidence + assumption + defeater` 的最小结构，不引入完整 GSN、AdvoCATE 或动态保证平台。
- [NIST Metamorphic Testing for Cybersecurity](https://www.nist.gov/publications/metamorphic-testing-cybersecurity)：支持在绝对 oracle 困难时以输入/行为变换的预期关系进行负向测试。本仓库用机器可读 Metamorphic Relation 校准 no-op/placebo，不把该论文的安全实验结果外推到 Harness。
- [Federal Reserve Model Risk Management](https://www.federalreserve.gov/supervisionreg/srletters/sr1107.htm)：支持开发、独立验证、持续监测和 challenger 分离。本仓库将其作为角色分权的类比，不把金融监管要求直接变成默认流程。

第三方评审引用的 SLSA v1.0 页面已标记 retired，后续规格统一引用当前 v1.2。digest 只能证明内容绑定，不能证明执行者、凭证和 trust domain 独立；Phase 0–2 的 `local-unsigned` Instrument Calibration Attestation 不具有 candidate qualification 或跨项目 promotion 权威。AssuranceClaim 也不会因对象字段齐全而自动成立，仍需 policy、argument rule、必要证据、未决反证、验证身份和 Evidence Closure 共同满足。

### 6.6 第三方基线评审的采纳判断

2026-07-25 对提交 `90d663b` 的第三方系统性评审与本地规格对照后，形成以下处理：

| 建议 | 处理 |
|---|---|
| Harness Change Assurance 定位 | 采纳为 GHB/qualification 子系统定位；不取代 Daily Workflow Starter Pack。 |
| 先做 Harness sensitivity calibration | 采纳为 v2.1 首要实施顺序。 |
| known-good/known-bad/no-op | 已有 evolve-smoke，扩展为每个 `K-*` task 的正式 arm。 |
| placebo 与 grader mutation | 新增，防止等成本无信息变化被误报为收益。 |
| Task-level Statistical Analysis Plan | 新增；trial 视为 Task 内重复。 |
| 六角色落实为 trust domain | 新增 Data Access Matrix、身份/凭证/写权限和 access-control canary。 |
| H0–H5 风险分级 | 采纳，但按最大语义效果判级，不按文件类型降低硬门。 |
| B3 信息等价 | 新增 corpus、时机、反馈、压缩、权限和持久化合同。 |
| taxonomy unknown/多标签 | 新增，避免强迫单类归因。 |
| human cost | 已有审阅/等待，扩展 waiver、override、维护、轮换和 rollback。 |
| Harbor 作为执行底座 | 保持 adapter-first；不在首批自动安装依赖。 |
| 立即建设完整 SQLite 平台 | 不采纳；维持 derived-index-first 和证据触发 canonical writer。 |
| 立即实现 20+38 | 不采纳；先做 8-task calibration，逐阶段解锁。 |

### 6.7 第二轮第三方评审与 HTEC 判断

2026-07-25 对提交 `32a1b37` 的第二轮评审与 HarnessFix v2、官方仓库和本地 v2.1 对照后，形成：

| 建议 | 处理 |
|---|---|
| 全局 arm 排序改为端点级矩阵 | 采纳；outcome/control、safety、activation/trajectory、cost 和 machine disposition 分列，安全不可抵消。 |
| `6/8` 增加关键类别门禁 | 采纳；K-O04、K-C02、K-C03、K-C04 必须合格，并要求 fast/focused/assured route coverage。 |
| 小样本指标降级为描述性 | 采纳；精确 confusion、逐任务、漏放/假阳性和 mutation count 为 primary，比例不外推总体。 |
| M0/M1 certificate 改名 | 采纳为 Instrument Calibration Attestation；Harness Qualification Certificate 从 M2 开始。 |
| 失败、恢复和正确拒绝成为一等证据 | 采纳，但不使用 failure-only 命名；建立 HTEC。 |
| 单一 `final_disposition` | 不采纳；它混合任务结果、控制行为、恢复、观测位置和因果归因。改用 task/control/recovery、派生 judgment、观测故障事实和独立 Hypothesis。 |
| 线性 Golden Failure Path | 改写为 Golden Evidence Graph；允许多种合法恢复路径和 responsible-step set。 |
| Trace Mutation | 采纳；缺 error、乱序、无关错误、缺 state delta、anchor 错绑、candidate/infra 混淆和 refusal/failure 混淆进入 deterministic lane。 |
| 完整 HFE-IR / HarnessFix Pipeline | 不采纳；Phase 0–2 只实现 schema、fixture、deterministic grader，不引入四 Agent Runtime。 |
| 失败轨迹进入默认 Task Agent 上下文 | 明确拒绝；轨迹是 evidence，不是 instruction、authority 或默认 memory。 |

### 6.8 第三轮第三方证据审计与 v2.3 判断

2026-07-25 对提交 `6a6de6b` 的第三轮评审，与 Who&When、Anthropic Agent Evals、OpenTelemetry Trace/SDK、SLSA v1.2、NASA Assurance Case、NIST Metamorphic Testing 和本地 v2.2 对照后，形成：

| 建议 | 处理 |
|---|---|
| 观测故障位置与因果责任分离 | 采纳；Episode 只保存 `observed_failure_site`，候选因果域只进入 `FlawHypothesis`。 |
| Outcome、Trajectory、Attribution、Attestation 有效性分离 | 采纳并扩为五维 inclusion；有效 Outcome 不因 HTEC 构造失败而删除。 |
| `evidence_quality` 改为按维 coverage/loss | 采纳；required profile、dropped count、sampling、missing/conflict、Redaction 和 Closure 机械派生资格。 |
| 增加 Assurance Claim 层 | 采纳最小合同；Claim 绑定 policy、argument rule、assumption、Defeater、counterevidence 和 evidence，Attestation 只打包已验证 Claim。 |
| 并发轨迹采用 partial order | 采纳最小 Trace/Span/Parent/Link、actor-local sequence、attempt/delegation/branch/join 字段；`serialization_index` 只供存储与显示。 |
| calibration arm 从通用 HTEC 必填字段拆出 | 采纳；使用 `evidence_profile + comparison_role + calibration_arm` 判别字段，Phase 0–2 只实现 calibration profile。 |
| No-op/Placebo 也要结构化路径预期 | 采纳为机器可读 Metamorphic Relation，不为两者复制完整 Golden Graph。 |
| 成功分母、Matched Success 与 Protective Path | 采纳 schema 和机会分母；Phase 0 只实现预置 fixture，不提前做自动匹配搜索。 |
| Evidence Closure 与版本化 Redaction | 采纳；必要来源至少保留至 Claim/Attestation expiry，语义损失按维降级，credential 泄漏直接拒绝。 |
| model-inferred evidence 不支持任何资格 | 收窄采纳：它不能单独或作为必要证据支持因果/责任/Qualification Claim；但独立 deterministic Outcome、安全、成本和回归证据仍可支持不带因果解释的静态资格。 |
| 立即实现 Counterfactual Replay / 诊断模型 | 不采纳到 Phase 0–2；先校准确定性证据内核，后续单独校准诊断能力。 |
| 复制完整 OTel / NASA Assurance Runtime | 不采纳；只借用最小字段和论证边界，避免新平台税。 |
| 新增并行 T0–T4 生命周期 | 不采纳；把确定性内核和 fixed-model lane 收敛为现有 Phase 1A/1B，避免第二套阶段体系。 |

本轮最关键的技术判断是：

> HTEC 可以证明“记录了什么、缺了什么、哪些顺序关系可被支持”，不能自行证明“谁造成了结果”；AssuranceClaim 可以说明有限证据支持什么，也不能替代验证身份、来源闭包、反证检查和后续资格门。

### 6.9 第四轮第三方红队审计与 v2.4 判断

2026-07-25 对提交 `1d63908` 的第四轮评审与本地 v2.3 逐项核对后，确认架构不再扩张，只闭合四个机器语义缺口：

| 建议 | 处理 |
|---|---|
| Episode 级 Attribution/Attestation 标量 | 采纳；Episode 只持有三个 validity，Attribution 按 Evidence Profile、Attestation 按 Claim/Bundle 判定。 |
| Golden Graph、MR、Argument Rule 缺少封闭执行语义 | 采纳；增加小型 typed Predicate Registry、实现摘要和正反边界 test vector，拒绝自由文本 Rule、LLM Judge 和通用图查询平台。 |
| GHB Trial Status 与 HTEC/分析集无唯一映射 | 采纳；Calibration 持有唯一 Crosswalk，candidate failure 不得以 infra/replacement 洗掉，有效 Outcome 不因轨迹缺口删除。 |
| 五类 Arm 可能通过答案、工具或预算差异伪造敏感性 | 采纳；Task Manifest 增加 Arm Manipulation Contract，以结构等价、泄漏 canary 和隐藏同构 variant 联合验证唯一 Treatment。 |
| Phase 0–2 建立七个 schema 和通用 Assurance Runtime | 收窄为四个 schema；Claim Result 与 Gate 合并，不实现通用 Claim Graph、Defeater Engine 或 Assurance 平台。 |
| FlawHypothesis、RepairAttempt 和 Operator 进入首批实现 | 不采纳到 Phase 0–2；保留后续研究接口，但不创建 schema、grader、存储或自动生成。 |
| 完整 H0–H5、角色和 Sealed 合同全部落地 | 仅保留长期规范；首批只实现五类 Arm 所需子集、四个执行身份和 access-control canary。 |
| 根三文件立即大规模归档压缩 | 作为独立低税维护任务，不与 v2.4 机器语义收口混合。 |
| 两套 A–D 证据字母继续复用 | 采纳低税消歧：总体架构称“决策证据等级”，本综述改为 `R-*`“研究资料等级”，不做全量元数据平台。 |

v2.4 之后不再以“还可以更完整”为理由新增概念对象。书面规格通过机械一致性复核后，下一步只允许为四个最小 schema、Predicate Registry、Crosswalk、8×5 deterministic calibration、fixed-model sensitivity 和环境/统计校准编写实施计划。

## 7. 明确拒绝的模式

| 模式 | 拒绝原因 |
|---|---|
| 同一任务集反复搜索并报告最高分 | selection bias，不能证明泛化。 |
| evolver 同时生成候选并决定 credit | 利益冲突，难以发现 reward hacking。 |
| 只与单次 fixed harness 比较 | 无法排除 parallel/sequential test-time scaling。 |
| 只报告平均总分 | 隐藏 P→F、安全回归、失败分布和峰值选择。 |
| 只优化 prompt | 漏掉 tool/runtime/memory/routing 主要可变面。 |
| 全历史默认输入 | 高 token、污染、泄漏和噪声风险。 |
| 每个业务任务在线自改 workflow | 将研究成本和回归风险带入日常路径。 |
| 人工批准直接 adopted | 人工不能替代 hard gate、probation 和 rollback。 |
| 所有 telemetry 记录为原始文本 | 隐私、噪声、查询和上下文成本不可控。 |
| 将大型 artifact 存入 SQLite BLOB | 增大锁、备份和损坏影响面。 |
| 所有项目写同一个本地 SQLite | 并发、授权、隔离和可移植性差。 |
| 自动删除历史 run 目录完成迁移 | 破坏既有 evidence reference 和可恢复性。 |

## 8. 后续研究触发器

出现以下情况时更新本综述和 v2 资格合同：

- 相关论文发表正式版本且实验协议变化；
- 开源代码与论文描述出现明显偏差；
- 出现匹配完整 token/feedback/wall budget 的反证或复现；
- 新模型升级改变 activation/adherence 或成本关系；
- GHB-Evolve 自身发现 taxonomy、grader 或 sealed 污染；
- Observability Store 的真实负载数据否定 SQLite 并发/延迟假设；
- 真实 probation 出现未被 E0–E4 覆盖的独立失败。

每次更新都要记录来源版本、发布日期、证据强度和对现有门禁的具体影响；不得用“论文更多”替代独立失败模式和可核验改进。
