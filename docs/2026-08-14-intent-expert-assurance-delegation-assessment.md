# 需求共识—专家认证—委托实施：融合设计评估

> 日期：2026-08-14  
> 状态：semantic-freeze-candidate  
> 性质：对用户目标、第三方评审、V5.1 P1、Context Engineering 文章和现有 Reviewer 机制的融合设计  
> 当前影响：仅更新讨论分支文档；不修改 Starter Pack base/full/global，不触碰 GHB  
> 实施边界：本文件不授权新增 Gate、Runtime、Worker、状态源或默认多 Agent

关联文档：

- `docs/2026-08-14-harness-internal-convergence-assessment.md`
- `docs/2026-08-14-r0-failure-mode-inventory-revision.md`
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

第三方提出的五条语义可以进入冻结候选：

1. Requirement Agreement 锁产品意图，不锁技术实现。
2. Main 是技术方案 owner；Reviewer 是技术 certifier，不是授权主体。
3. Router 默认选择 0 或 1 个 Reviewer；第二个 Reviewer 只服务独立风险面或证据化争议。
4. Evidence-backed `BLOCK` 不能被 Main 以意见覆盖，只能通过修改方案或证伪 evidence 解除。
5. 技术分歧在 Main、Reviewer 和 evidence 之间解决；只有产品选择、风险接受和新增权限回到用户。

但必须同时增加四个防膨胀约束：

1. **专业角色不等于专业真相。** Reviewer 的结论必须落到可证伪 claim 和证据，不能靠“架构师/安全专家”角色名称获得权威。
2. **Requirement Agreement 不是新文件。** 它是当前活动任务中的一个有界产品合同；D1 前可只存在于 shadow transcript，D1 后优先落入唯一 `TASK.md`。
3. **Plan Review brief 默认是 transient context。** 不新增 packet 模板、packet validator、review ledger 或第二状态源。
4. **Brainstorming 是普通 Skill。** 它不受保护、不形成 Gate；只有 A/B 证明净收益后才保留为默认触发能力。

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

LLM-as-a-judge 研究还观察到 self-preference bias：模型可能更偏好自己或同类模型更熟悉的表达。因此“同模型换一个专家提示词”只能提供独立注意力视角，不能自动提供独立真相：

- <https://arxiv.org/abs/2410.21819>

NIST AI RMF 支持明确区分 human-AI roles、按风险容忍分配治理强度，并在需要时引入未参与一线开发的内部专家或独立 assessor；最终风险责任仍属于具有相应授权的主体：

- <https://airc.nist.gov/airmf-resources/airmf/5-sec-core/>

这些证据共同支持：

> Reviewer 可以增强技术判断，但认证强度必须来自上下文隔离、专业 lens、直接证据、清晰标准和可证伪性，而不是来自 Agent 数量或角色标题。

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
| 单一活动表示 | Requirement Agreement 只在一个当前载体中；Reviewer 读取 canonical section，不再复制一份合同 |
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

## 五、技术认证层

### 5.1 Router 不是新组件

`Router` 只是 Main 的一次本地判断，不持久化、不评分、不建立矩阵状态。它回答：

> Main 的方案是否存在一个值得独立专业判断、且普通测试不能充分提前消除的 material risk？

```text
0 Reviewer
  成熟模式、局部可逆、验证充分、无特殊专业风险

1 Reviewer
  一个主要 material risk：security / data / migration / concurrency /
  performance / public API / complex UI state / architecture boundary 等

2 Reviewer
  仅当两个风险面真正独立，或证据化争议在第一 Reviewer 后仍不能解决
```

第二个 Reviewer 不是默认“委员会”，也不因为第一个 Reviewer 返回 PASS 自动启动。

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

Plan-stage brief 默认动态生成，不创建 `review-packet.md`：

```text
Agreement
  canonical path/section OR exact bounded excerpt（二选一）
  non-negotiable constraints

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
- 同一 Agreement 的 summary + full + preview；
- 无关 workflow 文档；
- 写入工具、secret 或交付权限。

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

### 5.5 BLOCK 的严格含义

`BLOCK` 必须满足：

```text
falsifiable claim
+
direct evidence
+
material impact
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
second specialist tie-breaker（最多一个）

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

- Reviewer 使用隔离上下文，不继承 Main 的结论作为事实；
- 评价依据绑定 Agreement、repo contract 和明确 review focus；
- findings 必须带 evidence level；
- BLOCK 单独统计 overturn rate；
- 第二 Reviewer 只处理具体争点，不重审全案；
- deterministic oracle 优先于 Reviewer 投票。

## 七、委托实施层

授权语义是：

```text
User asks to change/build/fix
  ↓
Requirement Agreement is clear or confirmed
  ↓
User grants bounded implementation delegation
  ↓
if Router selected Reviewer: TECHNICAL_PASS
  ↓
delegation becomes executable within its existing boundary
```

Reviewer 不创造授权，只满足预授权的一个 activation condition。

建议 Base 默认委托只覆盖：

- repo read/search；
- agreed scope 内本地文件修改；
- 新增或修改测试；
- test/lint/typecheck/build；
- 必要的临时 artifact；
- Main 与只读 Reviewer 的技术迭代。

以下能力只能通过项目级明确 standing extension 加入：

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

1. Requirement Agreement 是产品意图的唯一活动表示；
2. Reviewer brief 只增加 review-specific context，不复制 Agreement；
3. 原始证据留在 repo、Git、tests、official source 或 `.agent-state/runs/`；
4. 活动任务最多记录一个有界 assurance 结论和 evidence pointer；
5. reviewed approach 出现 material technical delta 时，原认证失效并重新 route；普通代码细节变化不触发 re-review；
6. 不为这些规则增加 parser、validator、trace row 或 lifecycle enum。

D1 尚未决定 `TASK.md` 最终字段，因此本轮不预先规定 `Requirement Agreement` 或 `Technical Assurance` 的 Markdown heading。先冻结语义，载体由 D1 结果决定。

## 九、接入顺序

不把本设计直接焊到当前 V5：

```text
现在
  冻结语义候选，不改 Runtime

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

Plan Reviewer shadow
  保存 Main Plan0，Reviewer 不阻断实施，只测潜在收益与误报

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
- user correction；
- acceptance completeness；
- post-implementation mismatch。

成本：

- questions / rounds；
- unnecessary question rate；
- decision-changing question precision；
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

### 10.3 Review Tax

- review token / wall time；
- extra context reads；
- review rounds；
- no-op review rate；
- false `REQUEST_CHANGE`；
- false `BLOCK` / block overturn rate；
- second-reviewer rate；
- user escalation rate。

不新增常驻 telemetry Runtime；从 shadow transcript、tool usage、A0 outcome 和离线标注采集。

### 10.4 晋升原则

- fast/no-trigger 基本零成本；
- Reviewer 必须在目标 cohort 产生可重复的 meaningful benefit；
- BLOCK 低频、高精度、高严重度；
- 不得增加 critical requirement miss、false PASS 或权限越界；
- 任一 task class 出现高 no-op/false-change，应收窄 Router；
- 如果单 Main + deterministic verification 等价，则 Reviewer 不进入默认路径。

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

## 十二、语义冻结条件

本方案进入正式实施前还需要用户确认一项产品边界：

> 项目级 standing delegation 是否只覆盖 repo-local edit + test/build，还是还默认覆盖 local commit、指定 feature branch push 或 PR update？

在用户未扩大边界前，采用最窄默认：

```text
repo-local edit + non-destructive verification only
```

除此之外，本轮不建议继续扩展总体架构。第三方若继续评审，应只挑战：

- Reviewer 认证的证据阈值；
- Router 的 material-risk 触发精度；
- shadow eval 是否足以证明净收益；
- D1 后的唯一活动表示是否被破坏。
