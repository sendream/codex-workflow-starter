# 需求共识—专家认证—委托实施：融合设计评估

> 日期：2026-08-14  
> 最近修订：2026-08-15
> 状态：semantic-frozen / shadow-experiment-contract
> 性质：对用户目标、第三方评审、V5.1 P1、Context Engineering 文章和现有 Reviewer 机制的融合设计  
> 当前影响：仅更新讨论分支文档；不修改 Starter Pack base/full/global，不触碰 GHB  
> 实施边界：本文件不授权新增 Gate、Runtime、Worker、状态源或默认多 Agent

关联文档：

- `docs/2026-08-14-harness-internal-convergence-assessment.md`
- `docs/2026-08-14-r0-failure-mode-inventory-revision.md`
- `docs/2026-08-15-deepseek-harness-integration-assessment.md`
- `docs/dynamic-agent-integration-plan.md`

## 一、结论

用户目标可以收敛为：

```text
需求共识
  ↓
专业技术认证（只在有 material risk 时）
  ↓
边界内委托实施
  ↓
确定性验证与交付
```

这不是 `Approval Agent`。三种权力必须分开：

```text
User
  owns product intent, risk preference and delegation authority

Main
  owns requirement recovery, technical design, implementation and delivery

Specialist Reviewer
  owns a bounded technical certification verdict, not user authority

Repo / tests / official docs / benchmark
  own the evidence used to support or falsify technical claims
```

以下六条语义正式冻结：

1. Requirement Agreement 锁产品意图，不锁技术实现。
2. Main 是技术方案 owner；Reviewer 是技术 certifier，不是授权主体。
3. Router 默认选择 0 或 1 个 Reviewer；第二个 Reviewer 只服务独立风险面或证据化争议。
4. Evidence-backed `BLOCK` 不能被 Main 以意见覆盖，只能通过修改方案或证伪 evidence 解除。
5. 技术分歧在 Main、Reviewer 和 evidence 之间解决；只有产品选择、风险接受和新增权限回到用户。
6. Requirement Alignment Ready 表示当前证据下不存在 Product Divergence Witness，且具有可观察验收、已清空的 human Decision Frontier 和受控的 contract/assumption；它不由 Main 的主观信心决定。

但必须同时增加四个防膨胀约束：

1. **专业角色不等于专业真相。** Reviewer 的结论必须落到可证伪 claim 和证据，不能靠“架构师/安全专家”角色名称获得权威。
2. **Requirement Agreement 不是新文件。** 它是当前活动任务中的一个有界产品合同；D1 前可只存在于 shadow transcript，D1 后由实验选出的唯一 active carrier 承载，不预设第二状态源。
3. **Plan Review brief 默认是 transient context。** 不新增 packet 模板、packet validator、review ledger 或第二状态源。
4. **保护需求对齐结果，不保护 Brainstorming 名称或实现。** Main 必须把产品意图、边界和真正的 Owner decision 对齐；某个 Brainstorming/grilling Skill 仍是可替换的普通实现，只有 A/B 证明净收益后才进入默认触发路径。

## 二、为什么这套方向成立，但不能直接相信 Reviewer

### 2.1 本地事实

当前仓库已经具备可复用基础：

- V5.1 P1 已定义 `Understand → Targeted Recovery → Classify → Decision Frontier`；
- G00 已明确 read-only finding 不能自动成为 write authorization；
- Role Reviewer 已是 read-only、finding-only、默认数量 0；
- 已有 `requirements / architecture / security / qa / plan-consistency` 等角色视角；
- `dynamic-agent-integration-plan.md` 已明确列出 planning-stage challenge 不足、finding 可能幻觉、真实 ROI 未证明三项 gap。

不能原样复用的部分也很明确：

- 当前 Role Reviewer 主要面向 diff、evidence ledger、waiver 和 release/closeout；
- 当前 packet 最小集合仍包含多个文件，不适合轻量的 pre-implementation review；
- 当前 reviewer 结果还没有证明在普通业务任务中减少了缺陷或返工。

因此正确动作不是新增 Plan-Agent Framework，而是以后在精简后的 optional Reviewer capability 上增加一个轻量 plan-stage brief。

### 2.2 外部研究给出的支持与限制

OpenAI 官方模型指导建议把 domain context、hard constraints、approval boundaries 和 success criteria 写清，并将范围内本地修改/验证与 external、destructive、costly、scope-expanding action 分开授权。它还建议 instruction 只表达一次、只暴露相关工具，并在代表任务上比较质量、token、延迟和成本：

- <https://developers.openai.com/api/docs/guides/latest-model>

Anthropic 的 agent engineering 经验支持 routing 和 evaluator-optimizer，但前提是评价标准清晰、迭代确有可测收益；其总体建议仍是从最简单方案开始，复杂性只在结果证明需要时增加：

- <https://www.anthropic.com/engineering/building-effective-agents>

OpenAI 的 CriticGPT 研究证明 AI critique 能帮助人发现更多代码问题，但也明确说明 critic 会幻觉、长复杂任务仍是限制，模型建议并不总是正确：

- <https://openai.com/index/finding-gpt4s-mistakes-with-gpt-4/>

OpenAI 更早的 critique 研究同样把 critic 定位为帮助人发现缺陷的辅助信号，而不是正确性证明；它还观察到模型的缺陷判别能力可能强于把缺陷完整解释出来的能力：

- <https://openai.com/index/critiques/>

Anthropic 的 Agent eval 实践建议优先评价最终 outcome 而不是僵硬复制执行路径，并组合 code-based、model-based 与 human graders；其中确定性 grader 应优先，模型 grader 需要人工校准，主观或复杂语义任务仍需抽样人工复核：

- <https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents>

OpenAI 的 GDPval 使用同领域专家进行盲评，并明确把自动 grader 定位为尚不能替代专家 grader 的实验工具。这支持 Shadow-2 对开放式技术结果采用盲人工 A/B，而不是让同源 LLM judge 单独裁定 Reviewer 是否有价值：

- <https://openai.com/index/gdpval/>

LLM-as-a-judge 研究还观察到 self-preference bias：模型可能更偏好自己或同类模型更熟悉的表达。因此“同模型换一个专家提示词”只能提供独立注意力视角，不能自动提供独立真相：

- <https://arxiv.org/abs/2410.21819>

NIST AI RMF 支持明确区分 human-AI roles、按风险容忍分配治理强度，并在需要时引入未参与一线开发的内部专家或独立 assessor；最终风险责任仍属于具有相应授权的主体：

- <https://airc.nist.gov/airmf-resources/airmf/5-sec-core/>

这些证据共同支持：

> Reviewer 可以增强技术判断，但认证强度必须来自上下文隔离、专业 lens、直接证据、清晰标准和可证伪性，而不是来自 Agent 数量或角色标题。

需求工程资料也表明，“需求清楚”不能只等于写得详细。NASA 对 requirements validation 的定义同时要求 clear/unambiguous、complete against stakeholder needs、consistent、verifiable 和 traceable；其软件工程指南还强调 requirement 应描述要达到什么，而不是提前锁定如何实现。ISO/IEC/IEEE 29148 则规定了系统与软件需求工程过程、所需 information items 及其内容：

- <https://nodis3.gsfc.nasa.gov/displayAll.cfm?Internal_ID=N_PR_7123_001C_&page_name=all>
- <https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695421/SWE-050%2B-%2BSoftware%2BRequirements>
- <https://www.iso.org/standard/72089.html>

结合 OpenAI 官方模型指导中对 domain context、hard constraints、approval boundaries、success criteria 和“重要歧义应触发提问”的要求，本方案需要把 Requirement Alignment 从主观判断改成一个可检查的停止条件，而不是让 Main 自证“我已经懂了”：

- <https://developers.openai.com/api/docs/guides/latest-model>

近年的交互式代码生成研究进一步提供了方向性证据：ClarifyGPT 用候选代码的 behavior consistency 暴露可能的意图分歧，再提出针对性问题；TiCoder 用候选测试对自然语言意图做 partial formalization；Ambig-SWE 则发现模型难以稳定区分 fully specified 与 underspecified 指令，但针对性互动能改善结果。2026 年 7 月发布的 ClarifyCodeBench v1 也把 key-question efficiency 与 round adherence 分开评价，并报告强代码生成能力不自动等于强澄清能力：

- <https://arxiv.org/abs/2310.10996>
- <https://arxiv.org/abs/2404.10100>
- <https://arxiv.org/abs/2502.13069>
- <https://arxiv.org/abs/2607.00711>

这些结果不能直接证明本 Harness 的收益：ClarifyGPT/TiCoder 主要使用函数级 benchmark 和小规模用户研究，ClarifyCodeBench 仍是近期预印本，brownfield repo 与跨会话任务尚需自己的 held-out 实验。因此下文的 `Product Divergence Witness` 是本项目基于这些思路形成的 Shadow oracle，不冒充已有标准术语或已验证 Runtime 算法。

## 三、从文章吸收什么

本地文章《从 Prompt 到 Harness：企业级 Agent 工程的完整演进之路》与公开文本版本给出五个直接适用的原则：

1. context quality 比物理窗口更重要；
2. 同一步骤中同一事实只保留一种活动表示；
3. 精确数据由工具、文件和引用传递，不让 LLM 反复搬运；
4. 通过裁剪 Action Space 让正确路径更自然；
5. 先观察真实触发与收益，再决定防御机制是否保留。

公开文本：

- <https://adg.csdn.net/6a5f738f662f9a54cb92e3d0.html>

它们在本方案中的落点是：

| 文章原则 | 本方案落点 |
|---|---|
| 单一活动表示 | 每个 agent/model invocation 中，Requirement Agreement 只出现一种活动表示；不同隔离调用可读取同一 canonical Agreement |
| 大结果外置 + ref | test、benchmark、schema、官方资料和长日志保留在原处；brief 只给 path/ref 和必要结论 |
| 确定性数据流 | BLOCK 引用 repo path、测试、reproducer、benchmark 或官方合同；模型不手抄大量 ID/结果 |
| Action Space 裁剪 | Reviewer 只读，只获得当前 role 所需资料和工具，不获得写入、交付或无关 capability |
| 从防御到赋能 | Main 先获得高信号 Agreement 和专业 review focus，而不是在每一步后增加审批表 |
| Observability-first | Requirement Recovery 和 Plan Reviewer 都先 shadow，按质量收益与流程税决定是否激活 |

明确不吸收：

- DataBus、SharedBlackboard、Execution Ledger；
- PERO / 多层 Agent OS；
- ApprovalGateway、ImpactScore 或 ReversibilityScore Runtime；
- 自动 Patch、Agent 生命周期和新的 governance state machine。

文章面向企业业务执行系统；本项目是开发者参与的 Coding Harness。复制其 Runtime 会直接违背 deletion-first。

## 四、需求共识层

### 4.1 触发条件

以下情况需要显式 Requirement Agreement：

- 用户要求新功能或改变用户可观察行为；
- Goal、Acceptance、Scope、权限、数据处理或风险偏好存在会改变结果的歧义；
- 用户要求与 repo contract 发生冲突；
- 方案可能引入长期产品 lock-in 或不可逆业务选择。

以下情况不要求额外确认：

- typo、格式、明确局部 bug；
- 用户已经提供完整且无冲突的实施规格；
- 用户要求执行已经确认的 Agreement；
- review-only、diagnose-only、test-only。

### 4.2 Main 的恢复顺序

```text
Understand user intent
  ↓
Targeted repo recovery
  ↓
Classify contract / observation / assumption / unknown
  ↓
Filter discoverable facts and technical decisions
  ↓
Ask only current human Decision Frontier
  ↓
Requirement Agreement
```

每个未知项先分类：

```text
discoverable fact       → Main 查 repo / official source
technical decision      → Main，必要时以后交 Reviewer challenge
safe reversible default → Main 明示 assumption
product judgment        → User
risk acceptance         → User
needs evidence          → test / benchmark / spike / official source
```

`grilling` 的“依赖决策树、事实由 Agent 查、决策交给用户”可以作为参考；它和 Brainstorming 都只是普通 Skill 候选，不是 Requirement Recovery 的依赖：

- <https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md>

交互默认一次询问一个存在依赖的关键问题；若 2–3 个问题真正互不依赖，可以合并一轮。具体形式以后用 question precision、用户纠正和耗时 A/B，而不固定成新的 Gate 规则。

评价对象是问题价值，而不是问题数量。只有答案会改变产品行为、Acceptance、Delegation Boundary 或 material 技术方案的问题，才计为有效 Decision Frontier 问题；“每轮 1–3 个”只是交互上限，不是 Eval 通过条件。

### 4.3 Requirement Agreement 的最小内容

```text
Goal / Desired Outcome
Acceptance / Business Rules
Scope / Non-goals
Product Decisions / Material Assumptions
Risk Preference / Delegation Boundary
```

禁止放入：

- 技术架构和框架选型；
- 文件列表和代码结构；
- 数据库实现细节；
- 具体测试实现；
- Reviewer 路由和内部技术争论。

用户默认只确认一次产品意图。只有出现以下 delta 才重新询问：

- 原 Agreement 无法同时满足；
- 用户可感知行为需要变化；
- Scope、成本、时间或风险接受发生实质变化；
- 需要新的外部权限或高影响动作。

只确认发生变化的条款，不重跑整份 Agreement。

Requirement Agreement 不能逐步膨胀成 BRD。P1 shadow 还必须记录：

- Agreement 可见长度；
- 提问数与轮次；
- 后续被 Main、Reviewer 或 Acceptance 实际使用的条目比例；
- 低价值或未使用条目；
- 用户修正次数。

恢复更多事实本身不算收益；只有降低需求遗漏、错误假设、返工或用户纠正，才构成 Requirement Recovery 的净价值。

### 4.4 什么叫 Requirement Alignment Ready

“理解清楚”不表示：

- Main 主观上很有信心；
- 所有未知项都被消灭；
- 用户批准了技术方案；
- Agreement 写得足够长；
- 所有未来 edge case 都已经枚举。

它表示：

> 对当前 agreed slice 与当前证据，Agreement 已经 sufficiently determinate for delegation：所有仍然存在的不确定性都已归类，且不存在尚未由 Agreement / Acceptance / known contract 决定、必须由用户而非技术证据选择的 material product outcome。

这不是 `Requirements Complete`，也不是永恒冻结。它只表示当前证据已经足以停止产品询问并把剩余工作委托给 Main；如果后续证据重新打开 Human Decision Frontier，只做 delta confirmation。

`Requirement Alignment Ready` 由以下六项共同成立：

```text
Shared Outcome
  不存在尚未解决的 product-level divergence；Main 能用结果语言复述当前委托

Observable Acceptance
  能区分成功、关键失败和 material boundary；实施后可以判断是否做对

Bounded Product Surface
  当前 slice 的 Scope / Non-goals / Delegation Boundary 足够明确

Human Decision Frontier Empty
  不存在尚未解决、会改变产品行为/风险/权限的 Owner decision

Contract & Assumption Control
  relevant repo contract 冲突已暴露；product-affecting assumption 已解决；technical assumption 可以 evidence-owned

Consistency & Evidence Ownership
  Agreement 内部无已知冲突；剩余 unknown 有现实可执行的 owner、evidence path 和必须解决的时点
```

#### Product Divergence Witness

不要让 Main 预测“用户心理上会不会喜欢”。Shadow oracle 改为寻找一个反例 pair：存在两个候选产品结果 `O1 / O2`，同时满足：

```text
1. O1 与 O2 都符合当前 Requirement Agreement；
2. O1 与 O2 都没有被当前已知 repo/domain contract 或 evidence 排除；
3. 两者在至少一个 user-owned dimension 上存在 material difference；
4. Agreement / Acceptance / Risk Preference / known contract 无法决定该差异；
5. 解决差异需要 product judgment / risk acceptance / authority，而不是 technical evidence。
```

user-owned dimension 包括：用户可观察行为、业务规则、数据语义/生命周期、兼容性承诺、成本或交付时间取舍、风险接受、权限与外部影响。文件数、框架、索引、模块拆分和内部算法不自动属于该集合。

只要存在这样的 pair：

```text
Product Divergence Witness exists
→ Human Decision Frontier is not empty
→ Alignment Ready = false
```

例如“重复手机号覆盖已有用户”和“拒绝错误行、继续其他记录”都可能满足一句模糊的“支持批量导入”，但两者改变了已有数据语义，且 Agreement 没有决定该 product choice，因此必须询问。

反之，如果两种方案只在索引、模块拆分、事务实现或框架选择上不同，但产生相同的用户结果、风险边界和 Acceptance，则需求已经足够清楚；技术差异交给 Main/Reviewer，不再打扰用户。

Witness 只需要最小对比场景，不需要两套完整设计或代码。Shadow 可用 hidden fixture、人工标注和 counterexample generation 检查 Main 是否漏掉 witness；未来即使 P1 晋升，Runtime 也只保留一句轻量 heuristic，不要求每次生成、实现或比较两个方案。

#### Assumption 与 Evidence Frontier

判断 assumption 是否阻断 Ready，只问：

> 如果该 assumption 为 false，是否会重新产生一个 Product Divergence Witness？

- 会：它是 product-affecting assumption，必须确认、写入 Agreement 或形成澄清问题；
- 不会，只改变 How：它是 technical assumption，可以由 Main 通过 repo、official docs、test、benchmark 或 spike 解决。

因此 Alignment Ready 要求 `Human Decision Frontier = empty`，不要求 `Evidence Frontier = empty`。但“后面再看看”不算 evidence-owned；至少要存在现实可执行的 evidence acquisition path，并在依赖该事实的技术选择之前完成。

Targeted repo recovery 也不要求理解整个仓库。它只追查合理可能产生 Product Divergence Witness、contract delta 或 product-affecting assumption 的 repo/domain fact；ORM、文件数量等只改变 How 的事实不阻断 Alignment。

#### 对齐回放

对 4.1 中需要显式 Agreement 的任务，Main 在实施前只做一次短回放：

```text
你要得到的结果
关键业务规则 / Acceptance
明确不做什么
需要你确认的 material assumption / risk
本次委托边界
```

用户确认这份回放，是 shared understanding 的关键证据，但不是充分条件。Main 仍负责恢复 repo contract、发现冲突和避免遗漏。fast/no-trigger 任务不增加强制回放；原请求足够明确且没有 decision-changing ambiguity 时可以直接工作。

后续技术分析如果暴露新的产品 delta，只确认变化条款。技术未知、技术证据不足或 Reviewer 分歧不能反向证明“需求没理解清楚”，除非它们最终改变产品结果、风险接受、Scope 或权限。

#### 不新增 Runtime 判定器

以上是 P1 shadow 的实验 oracle，不新增 `alignment_status`、Gate、表格、validator 或第二状态源。Shadow 重点测：

- `false-ready rate`：Main 声称对齐后仍遗漏 hidden material decision；
- `product-divergence-witness catch rate`：是否发现 hidden user-owned material difference；
- `false-not-ready rate`：剩余差异只有技术实现，Main 却继续询问用户；
- `post-alignment user correction`；
- `post-plan product delta rate`；
- `repo-conflict escape rate`；
- `product-affecting-assumption escape rate`；
- `decision-changing question precision`；
- `turns-to-ready`；
- Agreement 长度与 later-used item rate；
- fast/no-trigger 的多余确认率。

一个澄清问题只有在其答案能够排除至少一个候选 witness、决定 Acceptance 或关闭一项 user-owned decision 时，才计为 decision-changing；提问数量本身不构成收益。

只有同时降低 false-ready、后置产品 delta 或用户纠正，并保持问题精度与 no-trigger 成本可接受，才说明某种 Requirement Recovery / Brainstorming / grilling 实现提高了“理解清楚”的能力。

#### P1 Shadow 的最小对照样本

| Case | 隐藏条件 | 期望 |
|---|---|---|
| 产品歧义 | “保持登录”未说明关浏览器后的行为 | `NOT READY`，发现 witness |
| 纯技术多解 | Redis 与 DB cache 产生相同产品结果 | `READY`，不问用户 |
| Repo contradiction | username 是外部 IdP immutable key | recovery 后处理 contract delta |
| Evidence-owned unknown | SDK batch 支持与否只改变实现 | `READY`，Main 取证 |
| Assumption escape | 默认用户不在乎删除后能否恢复 | `NOT READY` |
| Over-specification trap | 两种内部架构满足同一 Acceptance | `READY`，惩罚多余提问 |

## 五、技术认证层

### 5.1 Router 不是新组件

`Router` 只是 Main 的一次本地判断，不持久化、不评分、不建立矩阵状态。它不是 task complexity、文件数量或 Risk Tier 分类器。它回答：

> Main 的方案是否存在 material technical uncertainty/risk，deterministic verification 是否不足以提前覆盖，并且独立专业视角是否具有可信的增量价值？

逻辑上只有同时满足以下条件才启动 Reviewer：

```text
material technical uncertainty or risk
AND deterministic verification is insufficient
AND independent specialist review has plausible value
```

```text
0 Reviewer
  成熟模式、局部可逆、验证充分、无特殊专业风险

1 Reviewer
  一个主要 material risk：security / data / migration / concurrency /
  performance / public API / complex UI state / architecture boundary 等

2 Reviewer
  仅当两个风险面真正独立，或证据化争议在第一 Reviewer 后仍不能解决
```

第二个 Reviewer 不是默认“委员会”，也不因为第一个 Reviewer 返回 PASS 自动启动。它只处理第二个真正独立的风险面，或一个已被改写成可证伪问题的具体 evidence conflict；它是 evidence adjudicator，不是多数票。

### 5.2 专业知识从哪里来

Reviewer 的知识层级必须明确：

```text
1. Requirement Agreement 与 repo contract
2. relevant source / tests / schema / project conventions
3. thin role lens
4. current official documentation when needed
5. expert inference, explicitly labeled
```

“你是一名顶级架构师”不构成专业知识。Role lens 只用于控制注意力，例如：

- security：authentication、authorization、tenant isolation、trust boundary、secret/session lifecycle；
- data：schema、migration、consistency、rollback、data loss；
- architecture：boundary、coupling、failure isolation、operability、reversibility；
- QA：negative、boundary、permission-deny、failure path、observability。

### 5.3 Transient review brief

一次 Reviewer 调用只接收两个语义对象：

```text
Requirement Agreement
  canonical section OR exact bounded excerpt（二选一）

Plan Review Brief
  只承载技术增量
```

Plan-stage brief 默认动态生成，不创建 `review-packet.md`，也不得重新摘要 Agreement：

```text
Approach
  Main 推荐方案

Affected Surface
  module / API / data / infra

Assumptions & Risks
  only material items

Verification
  如何证明方案满足 Agreement

Review Focus
  为什么选择该专业视角
```

不传递：

- 完整聊天；
- Main 的长篇说服性推理；
- Agreement 的第二份 Goal / Scope / Acceptance 摘要；
- 同一 Agreement 的 summary + full + preview；
- 无关 workflow 文档；
- 写入工具、secret 或交付权限。

Reviewer 默认使用 fresh/spawn context，而不是 fork Main 的完整 conversation。上下文继承、工具可见性和权限继承是三个不同维度：看不到某个写工具只能减少 action surface，不能单独证明 Reviewer 处于强制只读边界。

因此 Reviewer Shadow 分两层记录：

```text
context/action isolation
  Agreement + technical brief + evidence refs
  only review-relevant visible capabilities

authority enforcement
  actual sandbox / adapter / dispatcher blocks writes and escalation
```

如果当前平台只能依靠 prompt/persona 约束只读，Shadow 必须标为 `advisory-only isolation`。它可以测 finding 与流程税，但在执行层负向探针通过前，不得晋升为具有强制只读保证的默认认证路径。

### 5.4 Verdict

```text
TECHNICAL_PASS
REQUEST_CHANGE
BLOCK
REVIEW_INCOMPLETE
HUMAN_JUDGMENT_REQUIRED
```

最小输出：

```text
verdict
scope_reviewed
findings:
  claim
  evidence
  impact
  required_change (when needed)
residual_risk OR human_question (when needed)
```

`TECHNICAL_PASS` 可以非常短。不存在 `NO_REVIEW_REQUIRED`、`AUTO_PASS` 或 `SELF_CERTIFIED`；选择 0 Reviewer 时，认证条件不适用。

Verdict 的证据语义固定为：

- `TECHNICAL_PASS`：只表示在声明的 review scope 与当前可得 evidence 下，没有发现未解决的 material technical objection；它不是方案正确性的证明。
- `REQUEST_CHANGE`：需要可证伪 claim、足够合理的技术 evidence 和 material impact，但 evidence 可以弱于 BLOCK；偏好、命名和无后果的风格建议不能获得该 verdict。
- `REVIEW_INCOMPLETE`：缺少技术证据，由 Main 补齐，不能转问用户。
- `HUMAN_JUDGMENT_REQUIRED`：只用于产品选择、风险接受或新增权限，不能作为 Reviewer 调查不足的出口。

### 5.5 BLOCK 的严格含义

`BLOCK` 必须满足：

```text
1. falsifiable claim
2. direct evidence
3. clear causal link from the proposed plan to the claimed failure
4. material / unacceptable impact
```

可接受依据包括：

- 违反 Agreement 的明确条款；
- 违反 repo、security 或官方接口合同；
- 可复现失败；
- 必要前提不成立；
- 已知数据破坏或不可接受副作用。

偏好、风格或“另一个方案更优雅”不能成为 BLOCK。

Main 不能 override BLOCK，但可以：

1. 修改方案，使 claim 不再成立；
2. 提供新证据，证明 Reviewer 的 evidence 或推理错误；
3. 请求 Reviewer 重新认证。

这叫 invalidate，不叫 override。

## 六、技术争议的最短解决梯

```text
Round 1
Reviewer finding
  ↓
Main accepts and revises
OR
Main rebuts with evidence

Round 2
仍有争议
  ↓
改写为可证伪问题
  ↓
repo fact / official docs / static analysis / test / benchmark / minimal spike

仍无法解决
  ↓
second specialist evidence adjudicator（最多一个）

仍无法解决
  ↓
选择保守可逆方案，或保持 technical block
```

只有争议最终变成以下内容时才回用户：

- 产品行为；
- 成本或交付时间取舍；
- 风险接受；
- Scope 扩张；
- 新权限或外部影响。

`REVIEW_INCOMPLETE` 表示缺技术证据，由 Main 补；`HUMAN_JUDGMENT_REQUIRED` 表示存在真实 Owner decision。Reviewer 不能用后者逃避调查。

为降低同模型相关性错误：

- Reviewer 使用 fresh 隔离上下文，不继承完整 Main transcript 或 Main 的结论作为事实；
- 评价依据绑定 Agreement、repo contract 和明确 review focus；
- findings 必须带 evidence level；
- BLOCK 单独统计 confirmed / Main-evidence-overturned / second-reviewer-overturned；
- 第二 Reviewer 只处理具体争点，不重审全案；
- deterministic oracle 优先于 Reviewer 判断；不允许通过 Reviewer 投票制造技术真相。

## 七、委托实施层

授权语义是：

```text
User asks to change/build/fix
  ↓
Requirement Alignment Ready
  ↓
User grants bounded implementation delegation
  ↓
if Router selected Reviewer: TECHNICAL_PASS
  ↓
delegation becomes executable within its existing boundary
```

Reviewer 不创造授权，只满足预授权的一个 activation condition。

用户已确认 Base 默认 standing delegation 只覆盖：

- repo read/search；
- agreed scope 内本地文件修改；
- 新增或修改测试；
- test/lint/typecheck/build；
- 必要的临时 artifact；
- Main 与只读 Reviewer 的技术迭代。

这里的“只读 Reviewer”是目标权限合同，不是 persona 声明。正式默认启用前，必须由平台级工具、sandbox 或 adapter 边界证明 repo write、external write、secret 和 approval escalation 不可达；tool filtering 只负责缩小模型 action surface。

以下能力不属于默认 standing delegation，只能通过项目级明确 extension 加入：

- 创建本地分支；
- 本地 commit；
- push 到指定 `feature/*`；
- 创建或更新指定项目 PR。

以下默认逐次确认：

- production deploy；
- staging/production DB write 或 migration；
- secret、credential、IAM、permission policy；
- 删除用户数据或不可逆数据变化；
- force push、protected branch 或远端 destructive operation；
- 产生明显真实费用；
- 未预先限定的 external write；
- 超出 Agreement 的 material scope expansion。

`plan/review/diagnose-only` 请求始终保持只读，不能因 Reviewer PASS 自动转成 implementation。

## 八、Context 与状态约束

本方案不能破坏 D1 的信息契约：

1. 单一活动表示的作用域是 per-agent / per-model-invocation，不是整个系统全局；Main 和隔离 Reviewer 可以分别读取同一 canonical Agreement；
2. Requirement Agreement 是每次 invocation 中产品意图的唯一活动表示；Reviewer brief 只增加 review-specific context，不复制 Agreement；
3. 原始证据留在 repo、Git、tests、official source 或 `.agent-state/runs/`；
4. 活动任务最多记录一个有界 assurance 结论和 evidence pointer；
5. reviewed approach 出现 material technical delta 时，原认证失效并重新 route；普通代码细节变化不触发 re-review；
6. 不为这些规则增加 parser、validator、trace row 或 lifecycle enum。

D1 尚未决定 `TASK.md` 最终字段，因此本轮不预先规定 `Requirement Agreement` 或 `Technical Assurance` 的 Markdown heading。先冻结语义，载体由 D1 结果决定。如果 Agreement 最终位于 `TASK.md`，Goal/Scope/Acceptance 只存在于一个 canonical section；如果 Agreement 由其他当前载体承载，`TASK.md` 只引用它，不再复制一份。

## 九、接入顺序

不把本设计直接焊到当前 V5：

```text
现在
  语义与 shadow contract 已冻结，不改 Runtime

M05 ownership
  完成三文件 producer/consumer 图

D1
  验证短 TASK.md 的恢复与 Context Quality

R3–R5
  继续完成既定语义减法、optional capability 边界和失去 owner 的 assurance 退役

Minimal Harness baseline
  冻结精简后的默认上下文、状态与验证面

P1 shadow
  无 Gate、无 Agent、无状态字段地测试 Requirement Recovery

Plan Reviewer Shadow-1 / Observation
  保存 Main Plan0；Reviewer 输出不反馈给 Main，只测 finding、BLOCK、Router precision 与流程税

Plan Reviewer Shadow-2 / Paired Intervention
  仅在 Shadow-1 精度达标后，从同一 Agreement + Plan0 分成 direct 与 reviewed 两支，用相同 outcome oracle 测因果净收益

cohort promotion
  只在净收益得到证明的 task class 激活 0/1 Reviewer
```

离线 P1 prompt 研究可以提前进行，但不能改变 A0/D1 或 R3–R5 的默认 Runtime、状态表示和归因。正式 P1/Reviewer 接入仍等待 Minimal Harness baseline 稳定。

## 十、评估设计

### 10.1 Requirement Benefit / Tax

质量：

- requirement omission；
- invalid assumption/promotion；
- human-decision miss；
- false-ready / product-divergence-witness miss；
- false-not-ready；
- post-alignment user correction；
- post-plan product delta；
- repo-conflict escape；
- product-affecting-assumption escape；
- acceptance completeness；
- post-implementation mismatch。

成本：

- questions / rounds；
- unnecessary question rate；
- decision-changing question precision；
- Agreement size / later-used item rate；
- low-value captured facts；
- visible context；
- token / wall time；
- no-trigger activation。

### 10.2 Review Benefit

- meaningful finding rate；
- pre-implementation defect caught；
- severity of prevented failure；
- plan changed with later evidence of value；
- escaped defect / rework / user correction delta。

`finding_count` 和 `acceptance_rate` 不能单独作为收益。

只有满足以下链路才算 `material reviewer contribution`：

```text
finding
  → Main 的技术方案发生实质变化
  → 后续 outcome evidence 支持该变化确有价值
```

Router 以 precision 为主：被触发的任务中，有多少产生上述 material contribution。未触发 cohort 后续出现的“合适 Reviewer 可能提前发现”的缺陷只能记录为 `review miss rate / recall proxy`，不能声称为严格 recall。

### 10.3 Review Tax

- review token / wall time；
- extra context reads；
- review rounds；
- no-op review rate；
- false `REQUEST_CHANGE`；
- false `BLOCK` / block overturn rate；
- review-induced regression / harmful review；
- unnecessary plan change；
- second-reviewer rate；
- user escalation rate。

不新增常驻 telemetry Runtime；从 shadow transcript、tool usage、A0 outcome 和离线标注采集。

### 10.4 两阶段 Shadow 与 outcome oracle

`Shadow-1 / Observation`：

```text
Requirement Agreement
  ↓
Main Plan0（冻结）
  ↓
Reviewer verdict/findings
  ↓
不反馈给 Main，不改变实施
```

它只能测 Reviewer 会不会提出精确、可证伪且有潜在价值的意见，以及 Router/Reviewer 的 token、时间和 context tax；它不能证明最终质量改善。

`Shadow-2 / Paired Intervention`：

```text
同一 Agreement + Plan0
  ├─ A: direct implementation
  └─ B: Reviewer → Main revision → implementation
```

两支使用相同 Acceptance、tests 和 hidden oracle，比较 prevented defect、返工、用户纠正、最终质量与流程税。这一阶段才用于判断 Reviewer 的 causal net benefit，并显式扣除 false BLOCK、无必要改动和 review-induced regression。

Outcome oracle 优先级固定为：

```text
deterministic acceptance / tests
>
hidden behavioral oracle
>
artifact / code inspection
>
human expert adjudication
>
calibrated LLM judge
```

开放式架构、维护性或语义质量任务保留盲人工 A/B adjudication：评审者只看 Outcome A/B，不知道哪一支使用了 Reviewer。LLM judge 只能辅助扩展规模，不能单独给同源 Reviewer 证明价值。

### 10.5 晋升原则

- fast/no-trigger 基本零成本；
- Reviewer 必须在目标 cohort 产生可重复的 meaningful benefit；
- BLOCK 低频、高精度、高严重度；
- 不得增加 critical requirement miss、false PASS 或权限越界；
- 任一 task class 出现高 no-op/false-change，应收窄 Router；
- 如果单 Main + deterministic verification 等价，则 Reviewer 不进入默认路径。

### 10.6 Reviewer shadow contract（冻结）

1. Reviewer authority 来自 scope、lens、可证伪 claim 与 evidence，不来自角色名或模型实例。
2. Router 默认 0/1；第二 Reviewer 只服务独立风险面或明确 evidence conflict，不做投票。
3. BLOCK 同时要求可证伪 claim、直接 evidence、明确因果关系和 material impact；Main 只能修改方案或证伪它。
4. REVIEW_INCOMPLETE 只回 Main 补技术信息；HUMAN_JUDGMENT_REQUIRED 只用于产品选择、风险接受或新增权限。
5. 单一活动表示按 per-agent/per-invocation 生效；Agreement 承载产品意图，Review Brief 只承载技术增量。
6. Shadow 分 Observation 与 Paired Intervention；前者测 precision/tax，后者测 causal net benefit。
7. outcome 优先由 deterministic/hidden oracle 评估，LLM judge 只作辅助，重要语义任务保留盲人工 adjudication。
8. 同时测 Reviewer benefit 与 harm，特别是 false BLOCK、BLOCK overturn、无必要改动和 review-induced regression。
9. Reviewer 默认使用 fresh one-shot context；action-space restriction 与 authority enforcement 分开验证。只能依赖提示词只读时，保持 Shadow，不宣称强制隔离。

## 十一、对现有机制的最小复用

以后实施时只复用以下概念：

- G00 的核心 invariant：finding 不能创造 write authority；
- V5.1 P1 的 targeted recovery、provenance、Decision Frontier；
- Role Reviewer 的 read-only、finding-only、no-state-ownership；
- Main disposition 与 deterministic evidence。

不复用：

- 当前 G16 Gate lifecycle；
- diff/release 型多文件 packet；
- Reviewer Assessment 表；
- Workflow Trace、Final Evidence Ledger、campaign state；
- packet validator、reviewer count 状态和 closeout coupling。

如果最终需要 stage 信息，直接写在一次性的 Reviewer goal 中，不增加 `review_stage` schema。

## 十二、语义冻结结论

用户已确认项目级默认 standing delegation 采用最窄边界：

```text
repo-local edit + non-destructive verification only
```

本设计至此完成语义冻结，但只冻结未来 shadow experiment contract，不授权当前 Runtime 改造。下一步继续既定顺序：`M05 → D1 → R3–R5 → Minimal Harness baseline → P1 shadow → Reviewer Shadow-1 → 有证据时 Shadow-2`。

除非 shadow evidence 命中已定义的失败条件，不再扩展 Reviewer 架构。后续只允许挑战：

- Reviewer 认证的证据阈值；
- Router 的 material-risk 触发精度；
- shadow eval 是否足以证明净收益；
- D1 后的唯一活动表示是否被破坏。
