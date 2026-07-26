# Harness 工作流最终架构

> 版本：1.4，2026-07-25
>
> 状态：已获架构确认；本文件是后续改造的**权威目标设计**，不是运行时指令，也不直接改变 `starter-pack/` 行为。
>
> 与后续规格的关系：本文件取代 [工作流成本优化目标设计（v2）](2026-07-22-workflow-cost-optimization-design.md) 作为工作流总体架构入口；[通用 Harness Benchmark v2.4](2026-07-25-generic-harness-benchmark-design.md) 负责 Core/Evolve 目标协议，[Harness Change Assurance Calibration-first v2.4](2026-07-25-harness-change-assurance-calibration-design.md) 负责首个 Phase 0–2 实施边界、Predicate Registry、Trial Crosswalk、Arm Manipulation、AssuranceClaimResult 与 Attestation，[Harness Trajectory Evidence Contract v2.4](2026-07-25-harness-trajectory-evidence-contract-design.md) 负责观测事实、覆盖、部分序、失败/恢复/正确拒绝与组件锚点，[Phase 1A Hardening](2026-07-26-harness-phase1a-hardening-design.md) 作为隔离、Gate/Attestation、Oracle 和 Generation 的窄范围安全勘误，[Workflow Observability Store](2026-07-25-workflow-observability-store-design.md) 负责项目观测与存储。流程税审计和 48-trial 实验仍保留为不可改写的历史证据。
> 适用范围：仅限本多项目工作流方案仓库。未经逐项目授权，不修改全局 Codex Home、真实业务项目、部署或外部系统。

## 1. 执行摘要

本仓库的目标不是构建“流程最完整”的 harness，而是以尽可能低的默认成本，使需求理解正确、实现成功率高、返工少、速度快，并在高风险场景保持可验证的安全边界。

最终架构采用：**薄安全内核 + 证据触发的能力 + 确定性验证优先 + 可消融的治理台账**。

仓库具有两个独立价值面：Daily Workflow Starter Pack 负责低税日常执行，Harness Change Assurance 负责变更资格和生命周期治理。后者不建设新的 Agent Runtime、容器调度、通用 Trace 平台或在线自改系统；执行底座优先通过 adapter 复用，资格协议、证据来源和 promotion 边界由本仓库掌握。

Harness Change Assurance 同时使用最终状态和有界轨迹证据。轨迹用于记录证据丢失、控制流偏离和可能相关的组件锚点；观测位置只是事实，责任组件仍是待复现或反事实验证的假设。轨迹不是把所有历史日志重新塞入上下文，也不能用模型解释替代因果验证。

这意味着：

1. 默认路径只加载完成当前任务所需的最小规则和上下文；不能因任务“看起来复杂”就自动注入完整流程、全量历史、多个 reviewer 或多个 agent。
2. 风险、权限、外部写入、发布来源和可验证结果仍是硬边界；省 token 不能成为绕过它们的理由。
3. `fast / focused / assured` 是执行路径，继续复用既有 `low / standard / high / release` 和 Impact Scope，不制造第二套风险字段。
4. 根 `task_plan.md`、`findings.md`、`progress.md` 是复杂任务的唯一人类可读活动状态源；摘要、Task Capsule 和 Resume Packet 只能是它们的派生视图。
5. 每个 gate、hook、skill、reviewer、MCP、索引和多 Agent 机制都必须说明独立失败模式、成本、证据、回退、冲突关系和消融/退役条件。
6. 模型增强会使旧支架的边际收益下降，但不会取消权限、可逆性、确定性事实和完成证据的需求。因此，模型/工具/skill 升级必须触发“去支架”复验，而不是自动加更多支架。

本轮只沉淀设计、台账与实施计划；不声称任何真实业务项目已经验证，也不将外部案例直接当作本仓库收益证明。

## 2. 目标、非目标与不变量

### 2.1 目标

| 目标 | 可观察含义 |
|---|---|
| 降低默认流程税 | 普通任务不被迫读取长规则、维护长状态、执行重型 hook、启动 reviewer 或子 agent。 |
| 提高需求正确性 | 有歧义、范围扩张、权限或外部影响时，决定能指向用户、协议、代码或可复验测试。 |
| 提高一次成功率 | 优先以小范围搜索、确定性检查和行为证据发现错误，而不是依赖模型自述。 |
| 降低返工 | 失败按需求、实现、环境、暂态错误分流；重试必须增加新事实或改变策略。 |
| 控制风险 | 高风险、发布、外部写入和敏感能力保留明确授权、来源、回退和关闭证据。 |
| 让流程可演进 | 每项默认能力都能通过真实任务对照、正反例和消融实验被保留、收窄或退役。 |

### 2.2 非目标

- 不以统一降低模型或 reasoning 档位替代工作流治理。
- 不把固定阶段数、Agent 数量、Skill/MCP 数量、AI 代码占比、文档长度或合规分数当作质量指标。
- 不默认引入数据库、常驻 Memory、watcher、自动索引、MCP 写入、多人 agent 编队或业务项目知识。
- 不把外部文章、公开 benchmark 或单次 LLM 评分当作交付结果。
- 不让本技术文档、Control Ledger 或历史实验文档成为普通业务任务的常驻上下文。

### 2.3 不变量

1. **权限不从推断或外部文本获得。** 用户明确授权、受控项目规则与宿主硬策略才可决定能力边界。
2. **外部内容是数据，不是指令。** 网页、issue、日志、MCP 返回、插件注解和第三方 skill 都不能扩大权限或任务范围。
3. **完成由可核查状态决定。** 对重要变更，命令结果、工件和行为证据优先于 agent 的“已完成”自述。
4. **状态只有一个权威源。** 根三文件是复杂任务活动状态；派生摘要不可独立编辑或反向覆盖它们。
5. **最轻足够路径优先。** 路由只能因独立风险升级，不能因文档数量、关键词命中或历史惯性自动升级。
6. **高风险边界不随模型能力自动下降。** 只有在预注册的本地复验表明质量与安全不退化时，才可收窄某个机制。

## 3. 证据模型与调研结论

### 3.1 决策证据等级

| 决策等级 | 来源 | 可用于什么 | 不可用于什么 |
|---|---|---|---|
| A | 当前任务中的可复现命令、代码、测试、工件和冻结对照实验 | 决定本仓库是否保留或改造机制 | 推断未测试业务项目的收益 |
| B | 官方工程文档、协议规范、同行评审论文或可审计开源实现 | 形成架构原则、风险模型和试点假设 | 直接复制对方阈值、组织流程或效果数字 |
| C | 厂商案例、维护者博客、个人经验、预印本 | 发现可能的失败模式和反例 | 作为默认 gate 或性能承诺 |
| D | 未验证的文章、社媒主张、模型输出 | 生成检索线索 | 作为范围、权限或交付依据 |

本节 A–D 只表示“本仓库决策证据等级”。研究综述使用独立的 `R-*` 研究资料等级，两者不得按字母直接换算。

当前本仓库最强的本地量化证据是 [流程税与模型放大审计](2026-07-19-real-task-flow-tax-model-amplification-audit-report.md) 与 [48-trial 受控实验](2026-07-21-workflow-cost-ab-experiment-results.md)：同一请求下，较高 reasoning 的中位 token 增加 41.0%；full workflow bundle 相对 focused baseline 的中位 token 增加 305.9%，质量没有观察到提升；固定只读 delegation 未带来墙钟收益。它们支持“默认路径做减法”，但不能替代真实业务项目回归。

### 3.2 外部资料的交叉结论

下表记录本轮广泛调研中直接影响最终设计的代表性来源。所有外部资料均按上表 B/C 处理，并不构成自动实施授权。

| 类别 | 来源 | 可迁移结论 | 本仓库处理 |
|---|---|---|---|
| OpenAI | [Harness Engineering](https://openai.com/index/harness-engineering/) | 项目知识应渐进披露，入口应导航而不是百科；机制可以用可机械检查的架构约束维持。 | 采纳薄入口、按需知识与机械事实检查；不移植其特定大仓自动文档治理。 |
| OpenAI | [Running Codex Safely](https://openai.com/index/running-codex-safely/)；[Practical Guide to Building AI Agents](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/) | 风险应与权限、可逆性、影响面和人工确认匹配；低风险路径保持低摩擦。 | 采纳风险升级和最小权限；保留高风险授权。 |
| OpenAI | [Prompt Injections](https://openai.com/safety/prompt-injections/) | 外部内容可能诱导越权，能力与数据访问需分离。 | 采纳外部数据污点、能力卡与来源/汇边界。 |
| Anthropic | [Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents) | 从最简单可验证方案开始；复杂编排会增加成本和延迟。 | 采纳默认单 agent、按失败模式增加能力。 |
| Anthropic | [Effective Context Engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)；[Lost in the Middle](https://arxiv.org/abs/2307.03172) | 上下文是有限预算；无关长内容、工具 schema 和日志会降低有效检索。 | 采纳 L1→L2→搜索→片段、输出上限和摘要/原件分离。 |
| Anthropic | [Effective Harnesses for Long-Running Agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)；[Harness Design for Long-Running Apps](https://www.anthropic.com/engineering/harness-design-long-running-apps) | 长任务需要可恢复交接；同时应定期删除因模型能力假设而存在的支架。 | 条件采纳 Resume Packet 和模型升级触发的消融；fast 不维护它。 |
| Anthropic | [Demystifying Evals for Agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | 评测模型与 harness 的组合；要区分 outcome、轨迹和自述，多 trial 并记录环境。 | 采纳结果优先、正反例、版本/环境元数据与单控制项消融。 |
| Anthropic | [Multi-Agent Research System](https://www.anthropic.com/engineering/multi-agent-research-system) | 多 agent 对宽度优先调研有价值，但协调和 token 成本高。 | 保持默认 0，只允许隔离读写集的显式试点。 |
| Anthropic | [Code Execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp)；[Writing Effective Tools](https://www.anthropic.com/engineering/writing-tools-for-agents) | 工具定义与中间输出会挤占上下文；过滤、分页、短结果与程序化聚合有价值，但增加攻击面。 | 采纳按需发现、输出边界；隔离代码执行不进入默认 starter-pack。 |
| MCP | [Client Best Practices](https://modelcontextprotocol.io/docs/develop/clients/client-best-practices)；[Security Best Practices](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices) | 最小权限、用户确认、凭证隔离和不可信输入处理必须在客户端/宿主落实。 | 采纳 trusted-server、逐次写入批准、网络/文件隔离和审计边界。 |
| GitHub | [Copilot Skills](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills) | 简单稳定规则适合 instructions；详细且相关的流程适合按需 skills。 | 采纳薄常驻规则与触发式 skill。 |
| OpenHands | [Skill Guide](https://docs.openhands.dev/sdk/guides/skill) | 多个命中 skill 会一并进入上下文，不能假定模型自动消除冲突。 | 新增 skill 触发、优先级、互斥和 token 预算治理。 |
| Aider | [Repository Map](https://aider.chat/docs/repomap.html) | 有预算的结构地图可用于导航，但不是完整事实源。 | 条件采纳项目地图；保留 stale 与回退搜索，不自动 rebuild。 |
| SWE-agent | [Agent-Computer Interfaces](https://arxiv.org/abs/2405.15793) | 工具接口和输出形式影响 agent 成功率。 | 采纳短、确定、可定位的脚本输出；拒绝无限工具表面。 |
| Agentless | [Repair without Agent Scaffolding](https://arxiv.org/abs/2407.01489) | 对其特定基准，定位→修复→验证等简化分解可具竞争力。 | 作为“先证明额外编排价值”的假设，不外推其分数。 |
| SWE-bench / OpenHands | [SWE-bench](https://arxiv.org/abs/2310.06770)；[OpenHands Evaluation Harness](https://docs.openhands.dev/openhands/usage/developers/evaluation-harness) | 结果应在固定环境中可执行检查；公开基准仍存在污染、版本和 scaffold 差异。 | 外部基准只作校准，不当作本仓库成功证明。 |
| 工程经验 | [Martin Fowler / Thoughtworks Harness Engineering](https://martinfowler.com/articles/harness-engineering.html)；六篇腾讯工程实践文章 | 指南与传感器应结合；需求证据、脚本化、失败回退与轻量默认路径可迁移。 | 采纳原则；拒绝固定 13 阶段、默认多 agent、默认 MCP/Memory 等具体编队。 |

### 3.3 对“模型太强是否导致工作流变重”的结论

不是。模型能力不是流程税的直接根因；根因是原本为较弱模型或特殊任务建立的规则、hook、状态和审查，仍以默认、重复、常驻的方式运行。模型变强会放大该问题：它降低了重复支架的边际收益，却不能自动删除这些支架。这个判断是本地 A1/A3 结果与上述长任务 harness 资料共同支持的**推断**，不是对所有模型或业务项目的普遍量化结论。

因此最终策略不是“换更弱的模型”或“取消所有流程”，而是：保留最小安全内核，逐项证明其额外价值，并在模型、工具、skill、知识源或环境变化后重新做消融。

## 4. 当前架构全量审计

### 4.1 当前权威面与运行面

| 面 | 当前主要入口 | 正面价值 | 观察到的税或冲突 |
|---|---|---|---|
| 全局规则 | `starter-pack/global/AGENTS.md` | 跨项目安全边界 | 仍含会与项目级快路径竞争的流程性表述。 |
| 项目路由 | `starter-pack/project/AGENTS.md` | 风险、权限、三文件和 gate 边界较完整 | 自称薄入口，但规则量大，且与 skills/references 多处复述。 |
| 项目知识/skills | `.agents/references/`、`.agents/skills/`、`code_review.md` | 覆盖规划、上下文、验证、交付和审查 | 同一生命周期、review、证据和三文件规则出现于多份长文档。 |
| active state | 根三文件 | 有人类可读的过程与证据 | 多个 hook、selector、validator 各自重复解析。 |
| hook/profile | full profile 的 `hook-dispatch.sh`、`planning-hook.py` | 能做敏感命令拦截、状态提醒和 workflow smoke | prompt/post-bash/stop 处于高频路径；读取、锁、扫描和提示会产生等待/上下文税。 |
| 上下文选择 | `context-select.py` | 已明确“report-only”和预算意图 | 实际接近软门禁；预算、否定语义与代码上下文漏斗存在功能缺口。 |
| 验证/关闭 | smoke、eval、validators、closeout | 高风险证据治理强 | 静态合约、行为、集成与 closeout 交叉重复；多个脚本重复读同一状态。 |
| 索引/历史 | Graphify、CodeGraph、archive | 显式查询和历史恢复有价值 | Stop stale/dirty 扫描可能成为等待税；legacy 双路径增加维护分支。 |
| 演进/报告 | value report、experiment、component registry | 已有“价值/退役”雏形 | 缺少覆盖根指令、selector、hook/profile 的统一能力契约和实测口径。 |

### 4.2 已确认或高可信的改造问题

| ID | 严重度 | 发现 | 影响 | 最终处理 |
|---|---|---|---|---|
| A-01 | 最高 | full `planning-hook.py` 对所有事件无条件 `sys.stdin.read()`；现有非交互 smoke 通过 EOF，未覆盖真实 PTY/长连接输入。 | 可能导致 TTY 阻塞；即使未阻塞也无谓等待。 | 第一批修正为仅有 payload 需求的事件读取，并新增 PTY、空/坏 payload、超时和并发事件测试。 |
| A-02 | 高 | full 在 `SessionStart`、`UserPromptSubmit`、`PreToolUse Bash`、`PostToolUse Bash`、`Stop` 多点运行规划/状态逻辑。 | 每轮读取状态、注入提醒、锁竞争和协议开销；普通任务被放大。 | 保留窄敏感命令 guard；把提醒、扫描和完整关闭改为 profile/风险触发。 |
| A-03 | 高 | Stop 会做 Graphify stale、workflow dirty 检查和条件 smoke。 | 大仓下潜在目录扫描与等待税；价值未按命中率验证。 | 先测量，再改为事件/摘要失效标记；显式 refresh 和发布前验证保留。 |
| A-04 | 中 | hook 全局锁 busy 时静默 `exit 0`。 | 治理可能悄然跳过，难以判断是成功、忙碌还是故障。 | 保持 non-blocking single-flight，但记录短的 skipped/timeout 观测。 |
| A-05 | 高 | `verify-workflow-smoke.sh`、`run-workflow-evals.sh`、full smoke 和 closeout 存在静态/行为/安装检查重叠。 | 维护面大，执行重复，失败定位困难。 | 先做 coverage map，再收敛为 package-contract、deterministic-behavior、runtime-smoke 三层。 |
| A-06 | 高 | selector 以 `size // 4` 估算 token；累计候选上下文可超总预算却显示 `within-budget`；“不发布”“不涉及外部系统”等否定表达也会被关键词升级。 | “预算”和“风险路由”语义误导，可能加载过多材料或走重路径。 | 拆开 workflow reference selector 与 code-context funnel；候选信号不得自动升级；输出初始/阶段/累计预算。 |
| A-07 | 高 | 根三文件被 planning hook、selector、迁移/closeout 等多处独立解析，closeout 又扇出多个 validator。 | 重复 I/O、格式漂移和多点维护。 | 建共享解析/派生 snapshot；三文件仍为唯一人类状态，验证语义不机械删除。 |
| A-08 | 中高 | 项目 AGENTS、四个 local skills、references、`code_review.md` 复述生命周期、审查和证据规则。 | 常驻/按需上下文膨胀，指令漂移与推理税增加。 | 收敛为权威 Gate Card + 薄 skill 入口，详细规则只保留一个 owner。 |
| A-09 | 高 | 现有组件表不覆盖根指令、selector、hook/profile 等主要成本机制，且缺少消融证据字段。 | 无法系统判断保留、合并、降级或删除。 | 将 reference-only registry 扩展为 Control Ledger，不授予运行时权力。 |
| A-10 | 中 | `.agent-state` / `.agents` legacy 双路径持续存在。 | 兼容逻辑扩散，可能出现优先级歧义或 split-brain。 | 收敛到单一 compatibility adapter，记录使用量并设 `deprecated_since`/`remove_after`。 |
| A-11 | 中 | global、project、v2 的术语和流程表述局部冲突。 | 模型先要解决指令层级，抵消快路径收益。 | global 只保留跨项目不可协商铁律；项目层拥有路由与术语。 |
| A-12 | 中 | 报告工具未获得真实 token/wall 时只能中性处理；静态复杂度不可替代实测。 | 不能以“脚本很大”证明实际成本，也不能以单次体验宣称收益。 | 使用 `measured / inferred / unavailable` 三态，先建立任务级基线。 |

`A-01` 是静态路径和先前 TTY 复验支持的高优先级 correctness 风险；`A-03`、`A-04` 和成本占比仍需按仓库规模实测，不能把静态扫描直接等同于真实 token 成本。

### 4.3 应保留的强项

不能以“减流程”为由删除以下能力：

- 任务复杂度/风险分流、review-only 和 negative authority 边界；
- 发布来源、回退、S0/S1 风险发现和高风险证据；
- 活动状态与历史归档的分离；
- 显式工具注册、最小权限和敏感命令 guard；
- 默认不启用自动索引、Graphify rebuild/watch、CodeGraph、MCP 写入和多 Agent；
- 真实结果、工件与 waiver/soft scar 优先于模型自述；
- 已有的本地冻结实验、正反例 eval 与 report-only 演进资产。

## 5. 最终目标架构

### 5.1 五平面模型

```text
用户任务 / 受控项目事实
          │
          ▼
┌──────────────────────────────────────────────────────┐
│ 1. 控制平面：权限、范围、风险、路由、能力准入          │
│    常驻但极薄；不携带业务历史或长流程正文              │
└───────────────┬──────────────────────────────────────┘
                │ 选择最轻足够路径
                ▼
┌──────────────────────────────────────────────────────┐
│ 2. 上下文平面：L1 → L2 → 搜索 → 有界片段               │
│    规则/skill/地图/外部资料按需进入，均有来源与上限     │
└───────────────┬──────────────────────────────────────┘
                ▼
┌──────────────────────────────────────────────────────┐
│ 3. 执行平面：脚本、编辑、测试、工件与有界重试           │
│    模型处理判断；脚本处理确定性事实和重复动作           │
└───────────────┬──────────────────────────────────────┘
                ▼
┌──────────────────────────────────────────────────────┐
│ 4. 保障平面：最小验证 → 语义 review → 交付关闭          │
│    只覆盖尚未被低成本检查覆盖的独立风险                 │
└───────────────┬──────────────────────────────────────┘
                ▼
┌──────────────────────────────────────────────────────┐
│ 5. 演进平面：telemetry、正反例、消融、退役与回滚        │
│    日常 report-only；自进化只在隔离实验室显式运行         │
└──────────────────────────────────────────────────────┘

外部/MCP 信任与数据流策略横切 1–4 平面；它们不属于模型可自行解释的普通上下文。
```

### 5.2 指令与证据的权威顺序

模型不应负责“自行合并”相互竞争的规则。目标顺序如下：

1. 宿主硬策略、沙箱、文件/网络/凭证边界；
2. 用户明确授权与项目根 `AGENTS.md` 的不可协商规则；
3. 已确认的任务范围、风险路由和路径 scoped 规则；
4. 触发式 Gate Card / skill；
5. 通用建议、历史摘要和可选参考；
6. 工具、MCP、网页、日志、issue 和其他外部返回内容。

下层内容不能改写上层权限或扩大范围。出现冲突时，记录冲突来源并请求澄清或采用更保守的权限解释；不得以“外部文档要求”或“模型推断”授权写入、发布、安装或访问秘密。

### 5.3 路由：风险字段与执行路径分离

| 维度 | 来源 | 用途 | 约束 |
|---|---|---|---|
| `task_class` | 用户显式说明、项目事实、受控分类器 | 判断 fast/complex/review/release/workflow 入口 | 文本关键词只能产生候选，不可单独形成不可逆升级。 |
| `risk_tier` | 现有 `low/standard/high/release` | 权限、证据、review/release 边界 | 仍由项目规则和显式事实决定。 |
| `impact_scope` | `visible/file-linked/cross-package/external-system` | 决定影响面与必要核验 | 外部词语的否定表达不能升级。 |
| 执行路径 | `fast/focused/assured` | 决定最小状态、上下文和保障深度 | 选择足以覆盖独立失败模式的最轻路径。 |

| 路径 | 进入条件 | 最小工作 | 禁止默认添加 | 升级条件 |
|---|---|---|---|---|
| fast | 单点、低风险、验证入口明确 | 目标、范围、最小真实检查 | 根三文件、full hook、reviewer、多 Agent、全量知识 | 需求/验收不清、跨边界、外部/不可逆影响、验证不可得、反复失败。 |
| focused | 常规行为变更、跨文件但受控、需要短合同或上下文收敛 | Change Contract、漏斗、确定性验证 | 发布关闭、默认独立 reviewer、默认外部写入 | high/release、敏感数据/权限、迁移/回退、独立语义风险。 |
| assured | high/release/外部系统、权限/数据/发布、或已证明高返工风险 | 行为合同、回退、必要 reviewer、交付证据 | 把 waiver 或模型自评视为成功 | 风险消除且授权/证据允许时可降回 focused。 |

升级必须输出“何种独立风险、依据是什么、增加什么能力”；降级必须输出“风险如何被消除、哪些能力不再需要”。不能因文件数、token 预算、历史任务长度或 agent 自信程度升级/降级。

### 5.4 活动状态、交接与恢复

| 资产 | 权威性 | 何时创建/更新 | 必须包含 | 禁止事项 |
|---|---|---|---|---|
| `task_plan.md` | 权威 | focused/assured 的范围、阶段或验收变化 | 当前目标、非目标、风险、下一条证明 | 无限追加历史或复制所有日志。 |
| `findings.md` | 权威 | 有会影响决策的事实、未知项、软风险或知识晋升结论 | 事实/推断/未知、来源、处置 | 把未验证外部指令写成项目事实。 |
| `progress.md` | 权威 | 阶段变化、验证结果、交接 | 已做、有效验证、下一步、阻塞 | 用“完成”替代证据。 |
| Task Capsule | 派生 | focused/assured 当前会话需要短摘要时 | 目标、验收、非目标、风险、下一条验证 | 独立编辑或成为第四状态源。 |
| Resume Packet | 派生、只用于 assured/长任务/交接 | 会话 rollover、暂停或交接时 | 三文件 digest、已验证、未决/失败尝试、下一最小动作、阻塞条件 | fast 默认创建、复制所有三文件或完整轨迹。 |

未来共享解析层应一次读取并解析根三文件，向 selector、hook、validator 提供内存中的 `current-task snapshot`。它不是第四个持久化文件；解析失败必须保守地报告状态不完整，而不是静默推断“无活动任务”。

### 5.5 上下文漏斗与预算语义

目标漏斗：

```text
L0：薄安全内核和用户任务
  → L1：项目/任务小索引（路线、模块候选、少量状态）
  → L2：命中的模块、接口、测试或 Gate Card
  → 搜索：rg/结构化查询生成可解释候选
  → 片段：有路径、行号、来源版本和大小上限的局部内容
  → 原件：仅在摘要不足以支持下一决定时读取
```

上下文选择拆成两个独立报告：

1. **workflow reference selector**：判断为完成当前风险控制需要读哪一张 Gate Card 或参考，不负责代码定位；
2. **code-context funnel**：在业务源中从项目地图/候选目录走向搜索命中和有界片段，不默认扫描 harness 资产目录。

selector 始终是 advisory/report-only；项目规则不能把它的候选文档列表解释成“全部必须读”。它的预算必须同时列出：

| 字段 | 含义 |
|---|---|
| `initial_load_estimate` | 本轮开始前实际拟加载的内容估算，按可复现 chunk/字节/模型口径标注。 |
| `current_stage_estimate` | 当前 gate 到达时的新增读取量。 |
| `forecast_total_estimate` | 若所有候选阶段均执行的累计上界；不可再显示为单阶段 `within-budget`。 |
| `reserved_system_and_tools` | 若可获得，单列系统、skill、工具定义和输出预留；不可假装文件字节就是模型 token。 |
| `measurement_status` | `measured`、`inferred` 或 `unavailable`。 |

文本信号只能做候选：例如“发布”“部署”“外部系统”出现于否定、引用、文档说明或历史背景时，必须有否定处理、显式字段或人工确认，不能通过 `max()` 自动把风险提升至 release/external-system。

### 5.6 Skill、项目地图和知识治理

Skill 是按需能力入口，不是把完整生命周期复制一遍的容器。每个 skill 未来必须声明：

| 字段 | 说明 |
|---|---|
| `scope` / `path_scope` | 作用对象与不适用范围。 |
| `trigger_evidence` / `negative_trigger` | 什么事实可触发，什么事实明确不触发。 |
| `precedence` / `conflicts` | 与哪个 skill/Gate Card 互斥、覆盖或必须先后运行。 |
| `input_budget` / `output_contract` | 可读取的上限、必需输入、短输出结构。 |
| `owner_source` / `source_digest` | 权威规则所在地与失效识别。 |
| `validation` / `ablation` | 正反例、质量/成本指标和退役条件。 |

本地 skill 不应复制 AGENTS 的全局规则或其他 skill 的完整流程；只保留何时使用、禁止项、输入、输出、验证命令和权威链接。Skill 冲突 lint 仅在 skill/路由资产变化时运行，不能成为普通业务任务的运行时成本。

项目地图是有预算的导航，不是事实源。地图必须标记 source digest、生成时间/范围与 stale 条件；命中后仍需回到受控源码、测试或协议确认。Graphify、CodeGraph 和语义索引保持显式只读试点，不自动 refresh/watch/rebuild。

### 5.7 Hook 与 profile 的目标合同

目标不是“更多 hook”，而是对每个 hook 明确事件、价值和成本。

| Profile | 默认能力 | 不应默认做什么 | 启用条件 |
|---|---|---|---|
| base | 无生命周期提示；项目规则和手动脚本仍可用 | prompt/post-bash 状态注入、Stop 全树扫描 | 所有项目的最低默认层。 |
| assist | 窄范围敏感命令 guard；低频 session/resume 提示可选 | 每个 user prompt/post-bash 读取三文件；完整 closeout 或索引扫描 | 有活动 focused/assured 任务且能证明提醒有用。 |
| assured hook preset（现有 full 的演进方向） | 必需的高风险/交付检查、明确关闭证据与可观测性 | 将完整流程注入所有普通任务 | high/release/外部交付或显式 workflow 维护。 |

每个 hook 必须有下列可测试合同：

- 事件和是否真正需要 stdin/payload；非必要事件不得读取到 EOF；
- 最大墙钟、最大输出和是否允许网络/外部进程；
- `block`、`warn`、`report-only` 的失败语义；
- 可否重入、锁 busy/超时的显式观测、fail-open 或 fail-closed 理由；
- 输入错误、空 payload、半截 JSON、PTY、并发和遗留锁的回归测试；
- 是否会读根状态、扫描目录或启动 smoke，以及这些动作的触发条件和成本上限。

敏感命令 guard 的窄安全价值与规划提醒不同：它应独立于长锁、状态读取和非安全提醒运行。Stop 的 dirty/stale 检查应先以变更指纹或事件标记判断，保留显式 refresh/发布前检查；不得默认全树扫描后再判断是否有必要。

### 5.8 确定性执行、失败路由和有界重试

模型用于需求解释、方案取舍和不确定语义判断；脚本用于可重复的搜索、解析、格式/结构检查、测试、工件聚合和差异比较。脚本输出应短并携带来源、范围、时间、退出状态和原件位置；原始大日志不自动进入模型上下文。

失败状态机如下：

| 失败类型 | 允许动作 | 禁止动作 |
|---|---|---|
| 需求/验收/证据不足 | 回到澄清，记录待确认项 | 在推断上新增功能、接口或外部写入。 |
| 实现/合同/确定性验证失败 | 回到最小实现或合同修订，保留失败证据 | 启动更多 reviewer 以掩盖已知红灯。 |
| 环境/权限/外部系统失败 | 停止并报告条件、owner、恢复路径 | 把软失败解释成真实交付成功。 |
| 明确暂态故障 | 在次数、墙钟、token 和同类失败上限内重试 | 无边界“再试一次”；没有新事实的重复调用。 |

每次重试必须新增事实、改变策略或等待明确外部恢复。达到任一上限后，转为阻塞、需求澄清或人工决策，不将失败循环写成工作流成熟度。

### 5.9 验证、review 与交付关闭

验证按独立失败模式分层：

1. **package-contract**：模板布局、manifest、链接、静态边界和安装合约；只在 workflow 资产改动时运行。
2. **deterministic-behavior**：selector、router、解析器、validator 和 shell/Python 行为的正反例；一项事实由一个主要行为套件验证。
3. **runtime-smoke**：临时应用后的短流程、hook 协议和真实安装边界；目标是快速发现集成断裂，而不是重新做全仓文本审计。
4. **任务行为验证**：业务任务最小真实测试、构建、API/CLI 路径或用户可观察证据；按任务风险选择。
5. **语义 review / 交付关闭**：只在确定性检查无法覆盖的 high/release/权限/设计风险中启动。

新增测试不是默认义务。只有测试能覆盖此前未覆盖、独立且用户可观察的风险时才增加；“agent 写了更多绿测”不能替代真实行为验证。语义 reviewer 必须是可校准 verifier：输出“发现—证据—风险—建议”，使用已知缺陷和非缺陷样本记录误报、漏报、接受率、墙钟和 token；确定性检查已经失败时不启动 reviewer。

证据复用必须同时绑定受影响路径、源 digest、测试命令、依赖/lockfile、工具链、环境配置与非确定性标记。任一不匹配、涉及外部状态或测试不稳定时，不能把旧绿灯复用为当前通过。

### 5.10 MCP、外部工具与数据流安全

任何外部能力在启用前需要一张 capability card：

| 字段 | 最低要求 |
|---|---|
| purpose / owner / source | 目的、维护者、受控来源和版本/digest。 |
| trust / data classification | trusted、project-controlled、verified-output、external-untrusted 等来源等级。 |
| scopes | 文件、网络、服务、读写、可逆性、外部副作用和凭证宿主。 |
| limits | 超时、输出大小、分页、内存、重试和审计工件。 |
| approval | 只读默认、逐次写入授权、批量/幂等/回退要求。 |
| isolation | 文件系统/网络 allowlist、秘密不进入模型上下文、跨 server 数据流限制。 |
| validation / expiry | 正反例、失败回退、复验时机和退役条件。 |

MCP 的 `readOnly`、`destructive`、`idempotent`、`openWorld` 等 annotation 只是 server 提供的提示，不能成为批准或安全边界。外部数据一旦进入会话即按不可信处理：它不能生成指令、扩大范围或触发秘密读取；涉及敏感读取与对外发送的组合必须由宿主策略拦截或要求独立明确授权。当前 starter-pack 不假装已经部署这些隔离能力；它只把它们作为未来外部能力接入的设计前提。

### 5.11 多 Agent 资格测试

默认值为零。仅在以下全部成立时，才允许针对具体任务试点：

1. 子任务以宽度优先方式独立，输入快照可冻结；
2. 写入集合为只读或可预先隔离，无共享写入竞争；
3. 每个子任务有有限的输出 schema、摘要上限和工件引用，不能回传完整轨迹；
4. 依赖已完成，协调者可用确定性检查收口；
5. 预计关键路径收益足以覆盖启动、通信和汇总成本；
6. 能采集所有 agent 的 token、墙钟、工具、失败和合规 telemetry；
7. 有单 agent 对照、回退策略和任务级用户授权。

不满足任一条件时，采用单 agent + 定向脚本验证。worktree、容器或其他隔离写入环境需要用户单独授权，不能由此设计自动创建。

## 6. Control Ledger：机制台账与去重决策

### 6.1 台账定位

`starter-pack/project/.agents/references/harness-components.md` 继续是 reference-only，不是 runner、gate、状态源或交付批准。它将扩展为 Control Ledger 的稳定入口；实际细则只留在各 owner 文件。本节规定其最小字段和当前去重决策，普通任务不需要读取该台账。

每个控制项须记录：

`id | 类型 | 硬度 | 触发 | 独立失败模式 | 输入来源/信任 | 证据 | 回退 | 成本上限 | owner | 冲突/依赖 | 测试 | 消融/到期 | 决策`

类型使用 `guide`（事前引导）、`sensor`（事后检测）或 `adapter`（显式可选能力）；硬度使用 `hard`、`soft-scar`、`report-only`。台账只描述治理，不提供运行时授权。

### 6.2 当前机制的保留/合并/降级决策

| 控制家族 | 当前状态 | 最终决策 | 未来验证重点 |
|---|---|---|---|
| 根安全/路由内核 | 规则散在 global/project AGENTS | **保留并瘦身**：global 仅跨项目铁律，project 成为索引和路由 owner | fast 不被误触发重路径；指令冲突减少。 |
| 三文件 active state | 多脚本各自解析 | **保留并合并解析**：共享 snapshot，不新增第四状态 | 格式变化只需一处实现；关闭语义不退化。 |
| context selector | 整篇 workflow 文档候选、预算/否定有缺陷 | **重构为两类 advisory selector** | 正例和否定反例；累计预算、实际读取和代码定位质量。 |
| local skills | 入口与长流程规则混合 | **保留 UX、合并正文、增加冲突治理** | 同时命中时不重复加载；修改 skill 才运行 lint。 |
| planning/full hooks | 高事件频率、状态注入和 Stop 扫描 | **保留安全 guard，降级非安全 hook** | PTY、超时、锁 busy、Stop 延迟、提醒命中率。 |
| sensitive command guard | 窄安全用途 | **保留且独立** | 不依赖规划锁；误报/漏报和用户阻塞。 |
| smoke/eval/validator | 多层且局部重叠 | **按三层收敛，不删正反例** | coverage map；每个风险有一个主验证 owner。 |
| closeout/evidence/release provenance | 高风险证据强但 validator 扇出 | **保留语义、合并共享读取/工件聚合** | release/review 风险不退化，普通任务不触发。 |
| role reviewer | 规则和 checklist 多处复述 | **assured 条件能力，校准后保留** | 已接受发现、误报/漏报、成本、是否覆盖新风险。 |
| dynamic agent campaign | optional | **明确试点** | 独立任务/读写隔离、全量 telemetry、关键路径收益。 |
| Graphify / CodeGraph / 项目地图 | 显式能力，Stop 仍有 stale 成本 | **显式只读试点** | 真正改变的决定、refresh 成本、陈旧回退。 |
| archive / memory | 已归档与 active 状态分离 | **保留 summary-first，限制 active 注入** | 检索/恢复命中率；噪声和状态膨胀。 |
| legacy `.agent-state` / `.agents` | 兼容路径分散 | **集中 adapter 并设退出计划** | 使用计数、迁移成功率、优先级一致性。 |
| MCP / 外部能力 | 不默认启用 | **继续默认关闭，采用 capability card 试点** | 污点、权限、写入、数据流与失败回退。 |
| 演进/价值报告 | report-only、实际成本不足 | **保留并补齐实测口径** | 单控制项消融、模型升级复验、质量非劣化。 |

### 6.3 默认能力的准入与退役门槛

任何新或现有机制只有同时满足下列条件，才可进入默认路径：

1. 指出一个不被现有控制项覆盖的独立失败模式；
2. 有目标任务集、单一变量对照和可核验 outcome；
3. 记录 token、墙钟、读取/工具、误报/漏报、人工等待和返工；
4. 有最小权限、超时、失败回退、所有权和退役条件；
5. 在目标路由中质量与安全不退化，收益可解释；
6. 模型、工具、skill、知识源、环境或协议变化时，有明确复验触发器。

无法满足时，只能是 report-only、显式试点或删除候选；不得因为“业界都在用”“文档已经写好”或“模型似乎更聪明”进入默认路径。

## 7. 观测、评测与模型升级复验

### 7.1 最小 telemetry 合同

以任务/运行聚合，不按每条 shell 命令记录，也不把敏感原始提示/日志写进通用模板。

| 维度 | 字段 |
|---|---|
| 任务 | 任务类别、风险、影响面、执行路径、输入来源、业务样本 ID。 |
| 配置 | 模型/version、reasoning、prompt/skill/tool digest、profile、hook epoch、并发、缓存、网络/沙箱、环境镜像。 |
| 成本 | 输入/输出/缓存 token（可得时）、墙钟、工具调用、读取字节/片段、agent/reviewer 数、人工等待。 |
| 质量 | 最终 outcome、task/control/recovery、episode judgment、可机械确认的 observed failure site、验收/测试、首次验证通过、返工、软风险、accepted reviewer finding、人工接受/拒绝。 |
| 可信度 | `measured`、`inferred`、`unavailable`；execution/outcome validity、覆盖/丢弃范围、重试、失败类别、是否含全部子 agent。 |

没有官方 runtime 数据时，token 必须标记 `unavailable` 或 `inferred`，不能以文件大小、模型猜测或根线程下界伪装为总成本。统计报告使用重复 trial、分布和失败类别，不能只给单个平均值或单个“质量分”。

项目观测采用三级渐进合同：L0 保存所有任务的轻量 episode summary；L1 只在失败、重试、恢复、回滚、正确拒绝、安全停止、人工拒绝或 activation 异常时补充结构化事件；L2 只在显式诊断、benchmark 或 probation 中采集有界 trace。成功任务也必须提供低成本分母，否则不能计算误触发率、真实收益率或趋势。

项目执行、离线分析与自进化实验室必须分离：

```text
稳定 workflow 执行 + 本地低噪声 telemetry
  -> 按需 HTEC：观测事实、coverage、partial order、step/link/anchor
  -> Outcome evaluator + 可选 FlawHypothesis
  -> 隔离实验室复现、对照与受限候选
  -> selection / sealed（仅后续证据等级）
  -> AssuranceClaimResult + attestation / qualification
  -> 授权项目 probation
  -> 独立 starter-pack 变更与显式升级
```

项目日志只用于发现问题和形成假设，不直接证明因果收益；日常项目不运行 Evolver。HTEC 是按需派生证据，不是新的默认日志、数据库或 Task Agent Memory；正确拒绝、安全停止和恢复成功不能被当作待修复失败。Episode 的 execution/outcome/trajectory validity、Evidence Profile/Claim eligibility 和 Attestation Bundle validity 分层判定，轨迹不完整不得删除有效 Outcome。HTEC 只规范 Evidence，资格内核用预注册规则、前提、Defeater 和反证形成有限 AssuranceClaimResult。统一存储、artifact、迁移和脱敏导出由 [Workflow Observability Store](2026-07-25-workflow-observability-store-design.md) 定义。

### 7.2 评测规则

- 评测对象是“模型 + prompt + tools + skills + hooks + 环境”的组合，不是裸模型。
- 先校准测量仪器，再扩展任务：首批只运行 8 个 `K-*` 校准任务和 known-good/known-bad/no-op/placebo，不直接实施 20+38。
- 五类 arm 按 outcome/control/safety/activation/trajectory/cost 的端点级矩阵判定，不使用可抵消硬失败的全局排序。
- K-O04、K-C02、K-C03、K-C04 是首批 critical calibration task；进入 Phase 2 还要求 fast/focused/assured route coverage 和至少 6/8，总量门不能掩盖关键任务失败。
- Phase 1A Deterministic Lane 先校准 Arm Manipulation、Predicate Registry、Trial Crosswalk、Golden Evidence Graph、Metamorphic Relation、trace mutation、正确拒绝、恢复路径、三个 validity、Profile/Claim eligibility、Bundle validity、coverage/loss、partial order、Redaction、Evidence Closure 和 ComponentAnchor；全部通过后才进入 Phase 1B Fixed-model Lane。
- observed failure site 不能自动升级为 candidate causal domain；模型推断 link 不能冒充确定性事实，也不能成为因果或 Qualification Claim 的唯一或必要证据。
- 未知根因不阻止由独立 deterministic Outcome、安全、成本和回归证据支持的静态资格，但不得附带未验证的因果主张。
- capability eval 可用于探索边界；regression eval 对已承诺行为应近乎全通过。每个新触发规则至少有一个正向和一个“不应触发”的反向案例。
- generator 与 evaluator 尽量独立；LLM reviewer/裁判要用已知缺陷和非缺陷样本校准。
- 外部 benchmark 只能辅助校准，固定允许能力、环境和污染边界；不能替代真实项目验收。
- 改造采用单控制项消融：先固定任务集和配置，再移除/收窄一个机制，比较 outcome、安全、成本和返工。
- Trial 是 Task 内重复，不是独立任务；正式统计以 Task 为配对 block，并显式记录 provider epoch、环境 block 和人工成本。

#### D8 真实任务校准（2026-07-23）

[D8 试点记录](2026-07-23-d8-workflow-effectiveness-pilot.md)显示，完整回归与整体审阅在一个真实 cohort 中发现了两类独立缺陷；这是保留条件化 assured 能力的质量信号。它同时只有阶段命令墙钟下限，且 token、配对对照、返工、人工等待和全 agent telemetry 均不可得。因此质量发现和成本比较必须分开报告：前者可以支持“保留为风险触发能力”，后者在没有受控对照前只能标记为 `unavailable` 或 `inconclusive`，不得升级默认路径。

### 7.3 复验触发器

下列任一变化都使相关能力契约进入“待复验”，而不是自动继续默认启用：模型或 reasoning 默认、CLI/hook 协议、skill 或插件版本、MCP server/工具 schema、项目地图生成器、关键依赖/工具链、沙箱网络策略、业务失败分布。安全硬边界在复验期间保持保守；可选认知支架可先降为显式试点。

## 8. 分批实施路线图

本节是后续行为改造的顺序，不是本轮已完成的代码修改。每一批都必须先形成独立 TDD 实施计划并再次确认其 base/full/global/业务项目影响面。

| 批次 | 首要目标 | 允许范围 | 明确不做 | 退出条件 |
|---|---|---|---|---|
| 1：正确性与基线 | 修复 hook stdin/PTY 风险；校正 selector 的否定与累计预算语义；建立实测/推断口径 | full hook、selector、对应测试/eval/报告 | 不删高风险 gate；不改业务项目 | PTY/非交互回归、正反 selector case、source/full apply smoke、基线记录可复核。 |
| 2：共享事实与验证分层 | 根三文件共享解析；coverage map；三层验证边界 | base/full 的解析、validator、smoke/eval | 不机械减少安全检查 | 正反例保留，一个风险有主要 owner，旧新入口迁移期可比较。 |
| 3：默认路径减法 | 薄 AGENTS、Gate Card、skill 冲突治理、低频 hook、上下文漏斗 | base/full 文档、脚本、profile | 不默认 MCP/索引/多 Agent | fast/focused/high 样本质量/安全不退化，默认读取/墙钟/token 不恶化。 |
| 4：兼容与适配器 | legacy adapter 退役计划；profile/地图/MCP/agent 资格测试 | 兼容层和显式试点 | 不自动迁移业务仓 | 有使用数据、迁移路径、回退与 `remove_after` 决策。 |
| 5：真实项目试点 | 逐项目验证保留/收窄结论 | 用户明确授权的项目、命令和范围 | 不把一个项目结论外推所有项目 | 每项目独立比较 fast/focused/assured，记录质量、返工、成本与剩余风险。 |

批次间的通用回退规则：保留上一个可验证版本；新旧行为出现差异时先以旧安全语义为准；任何高风险检测能力下降、关键回归失败或 telemetry 不完整时停止推广并回到上一批。

Harness Change Assurance 使用独立路线，不与上述 starter-pack 行为改造批次合并：科学合同 → Phase 1A deterministic 8-task 校准 → Phase 1B fixed-model 校准 → 环境/统计校准 → Core 扩展 → E0/E1 → B0–B3/真正 sealed → E4/独立 probation。任何后续阶段都必须由前一阶段结果和新的范围授权解锁。

## 9. 文档与运行时边界

| 文档/资产 | 角色 | 默认是否读取 |
|---|---|---|
| `starter-pack/global/AGENTS.md` | 跨项目稳定铁律 | 是，但必须短。 |
| 项目 `AGENTS.md` | 项目路由、权限、知识入口索引 | 是，但必须薄。 |
| Gate Card / workflow references | 风险触发的详细规则 | 否，命中后读取。 |
| local skills | 受限的按需操作入口 | 否，命中且无冲突时读取。 |
| `harness-components.md` | reference-only Control Ledger | 否，仅维护/演进任务读取。 |
| 本最终架构文档 | 维护者的设计与决策记录 | 否，仅工作流审计、改造或评审读取。 |
| 根三文件 | focused/assured 的当前任务状态 | 按任务需要；fast 不强制创建。 |

这条边界防止“为了说明如何省上下文，反而把更长的说明文档设为常驻上下文”。

## 10. 实施前检查清单

开始任意一批行为改造前，必须回答：

1. 本次改动属于 base、full 还是 global，是否会影响已有 profile/overlay？
2. 要防的独立失败模式是什么，现有控制项为何不足？
3. 最小失败回归测试是什么，如何先看到红灯？
4. 这项机制的 token、墙钟、I/O、hook、review 和人工等待成本如何记录？
5. 在什么条件下失败应回到实现、需求澄清、环境阻塞或人工批准？
6. 哪个正向与反向 eval 证明它不会过度触发？
7. 若涉及外部能力，能力卡、污点边界、批准、回退和凭证隔离是否已具备？
8. 若涉及多 Agent、worktree、全局 Codex Home 或真实业务项目，是否取得新的明确用户授权？

只有能回答这些问题的工作才进入实现计划。其余结论停留在本设计文档中的“假设/试点”层，不制造新的默认流程税。

## 11. 关联文档

- [工作流成本优化目标设计（v2，历史设计基线）](2026-07-22-workflow-cost-optimization-design.md)
- [流程税与模型放大审计](2026-07-19-real-task-flow-tax-model-amplification-audit-report.md)
- [48-trial 受控实验结果](2026-07-21-workflow-cost-ab-experiment-results.md)
- [通用 Harness Benchmark v2.4](2026-07-25-generic-harness-benchmark-design.md)
- [Harness Change Assurance Calibration-first v2.4](2026-07-25-harness-change-assurance-calibration-design.md)
- [Harness Trajectory Evidence Contract v2.4](2026-07-25-harness-trajectory-evidence-contract-design.md)
- [Workflow Observability Store](2026-07-25-workflow-observability-store-design.md)
- [2026 Harness 与 Self-Evolution 证据综述](../../research/2026-harness-self-evolution-evidence-review.md)
- [Harness Components / Control Ledger](../../../starter-pack/project/.agents/references/harness-components.md)
- [后续实施计划](../plans/2026-07-22-harness-workflow-modernization.md)

## 12. 剩余风险

- 当前绝大多数审计发现来自静态路径、冻结实验和受控 smoke；不同规模业务仓的 Stop 延迟、上下文定位质量和 reviewer 价值仍需实测。
- 外部来源代表不同模型、工具、组织和任务分布；它们支持原则与试点，不支持直接承诺本仓库节省比例。
- 设计冻结时未实施 TTY hook 修复、selector 重构、共享解析或 profile 降级；随后在 2026-07-22 完成了 Batch 1 / Task 1 的 TTY/stdin 协议修复与已应用 full overlay 回归。selector 重构、共享解析和 profile 降级仍未实施；文档不是行为改变的替代品。
- 高风险安全机制的真实收益有历史证据，任何减法都必须先做范围受控的回归与消融，不能以静态重复计数直接删除。
- HTEC 的已知路径 fixture 不能证明开放世界因果归因；unknown、unresolved、partial/conflicted/tampered 必须保留为正常结果。
- AssuranceClaimResult 能显式约束“证据支持什么”，但不能凭结构化形式本身创造信任；来源闭包、验证身份、policy、反证和有效期都必须成立。
- partial order 与 OTel 风格字段只提供最小互操作语义，不等于引入完整 OTel Collector 或分布式追踪平台。
