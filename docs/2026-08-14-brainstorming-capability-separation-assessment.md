# Brainstorming Capability Separation 评审与 D6 方案

> 日期：2026-08-14  
> 状态：discussion-draft  
> 性质：对第三方 Brainstorming 保留建议的本地核验、线上调研与 Main Codex disposition  
> 授权边界：本文件不授权修改 Starter Pack、GHB、Codex Home 或真实业务项目  
> 关联文档：
> - `docs/2026-08-14-harness-internal-convergence-assessment.md`
> - `docs/2026-08-14-deletion-first-minimal-harness-assessment.md`

> 后续用户决定：本文关于 Brainstorming capability “受保护/不参加删除实验”的结论已被取代。用户要求的是 Main 把需求理解清楚；Brainstorming 只是一项普通 Skill，必须用净收益证明是否进入默认路径。本文关于拆除 Gate、Trace、mandatory spec/plan lifecycle 的分析继续有效。

## 一、结论

接受以下核心区分：

```text
Brainstorming capability
≠
Brainstorming workflow state
```

需求理解解决的是实现前的人类意图、产品行为和长期设计选择。这个产品结果具有独立失败模式，但 Brainstorming 只是候选实现，不应从默认删除集中获得特殊保护。

我们不接受以下三项原样进入 Minimal Harness：

1. 所有 bounded 本地修改都必须再次获得实现批准；
2. Architectural 必须写 spec、review spec、再进入 `writing-plans`；
3. 把 Brainstorming 继续作为 tier、Gate、Trace 和 closeout 状态追踪。

正式建议：

> Minimal Harness 保留“需求必须被正确理解”的结果要求；Main 可原生完成，也可按需调用普通 Skill。任何 Skill 都不产生强制文件、不成为 Gate、不重复索取已经由用户请求授予的本地实现权限。

Upstream `superpowers:brainstorming` 保留为显式 deep mode 候选，但不能在不修改其 Skill 合同的情况下声称已经拆掉 spec/`writing-plans` lifecycle。

## 二、本地核验

### 2.1 第三方对 upstream Skill 的描述成立

当前本机安装的 `superpowers` 6.3.0 `brainstorming/SKILL.md`：

- 250 行、15,456 bytes；
- 包含 `Spike / Bounded / Architectural` 三条路径；
- Bounded 不写 spec 或 implementation plan；
- 所有路径都受全局 `HARD-GATE` 约束；
- Bounded 也要求设计陈述后再次获得批准；
- Architectural 强制写 `docs/superpowers/specs/...`；
- Architectural 唯一下一步是 `writing-plans`。

因此第三方关于“三路径已经更轻，但 Architectural 生命周期仍然很重”的判断成立。

### 2.2 当前 Starter Pack 没有 vendoring Brainstorming Skill

`starter-pack/` 中没有 repo-local Brainstorming Skill 副本。当前 Starter Pack 只是通过 README、规则、模板和 Eval 引用外部 Superpowers `brainstorming`。

这意味着“Brainstorming 是 Minimal Harness 核心能力”仍需回答一个可移植性问题：

```text
依赖外部 Superpowers？
创建轻量 repo-local capability？
还是依靠 Main Codex 的原生对话能力？
```

不能只写 `KEEP` 而不定义能力从哪里来。

### 2.3 Brainstorming Gate 已形成真实耦合

本地搜索确认至少 16 个 Starter Pack 文件直接引用 Brainstorming、Design Gate、Design Checkpoint、`superpowers/specs` 或 `writing-plans`，包括：

- `AGENTS.md`；
- Starter Pack README；
- `routing-planning.md` 等 workflow references；
- 完整 `task_plan.md` / `progress.md` 模板；
- risk/release appendix；
- project bootstrap checklist；
- Eval Case 13 和 Case 38；
- behavior eval runner；
- smoke 和 workflow eval runner。

现有 Case 13 要求：

- `not-needed / light / full` tier；
- `task_plan.md#Design Checkpoint`；
- Options / Decision / Trade-offs / User approval；
- `progress.md#Workflow Trace` 单列 brainstorming；
- Phase Change 时重判 Gate；
- full 可生成 `docs/superpowers/specs`。

Smoke 又对 `AGENTS.md`、Skill、模板、Eval 的相关字符串建立了多项硬耦合。

所以第三方提出“删除 Brainstorming Gate、状态和 validator/eval coupling”不是概念清理，而是真正能降低维护面的候选改造。

## 三、线上调研

### 3.1 重要歧义应触发提问，但不应重复批准安全的本地工作

OpenAI 官方模型指导同时给出两条边界：

1. 对真正重要、会改变结果的歧义，明确告诉模型应该提问；
2. 用户请求 change/build/fix 时，模型应继续完成范围内的本地修改和非破坏性验证，不必再次询问；确认应保留给 external write、destructive、costly 或 material scope expansion。

来源：

- [OpenAI Model guidance — intent understanding and approval boundaries](https://developers.openai.com/api/docs/guides/latest-model)

这支持触发式 Brainstorming，但不支持 upstream Skill 的“所有 bounded 任务都必须再次批准”成为 Base invariant。

### 3.2 当前 upstream 确实把 Architectural 绑定到 writing-plans

Superpowers 官方仓库的当前 Brainstorming Skill 把 Architectural 的终点定义为写 design spec、用户 review 文件并调用 `writing-plans`；官方 release notes 也说明其 hard gate 是为了阻止模型跳过设计流程。

来源：

- [obra/superpowers — brainstorming](https://github.com/obra/superpowers/blob/main/skills/brainstorming/SKILL.md)
- [obra/superpowers — release notes](https://github.com/obra/superpowers/blob/main/RELEASE-NOTES.md)

这是 Superpowers 自身合理的产品选择，但与 Minimal Harness 的低流程税目标不同。我们不能只保留 Skill 名称，同时忽略它明确要求的后续步骤。

### 3.3 Skill 适合承载独特能力，但应保持触发精度

OpenAI 官方文档说明 Skill 使用 progressive disclosure，并建议每个 Skill 聚焦一个工作、用明确 description 控制触发。

来源：

- [OpenAI — Build skills](https://learn.chatgpt.com/docs/build-skills)

因此将真正的 Intent-to-Design 工作保留为 Skill 是合理候选；将 Gate/Validator 路由包装成 Skill 仍应继续消融。

### 3.4 用户确认有价值，但不是所有技术决策都属于用户

Anthropic 的 agent engineering 指南把“需要额外信息或 judgment 时返回人类”作为 agent loop 的正常部分，同时强调只有可测量改善时才增加流程复杂度。

来源：

- [Anthropic — Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)

所以 Brainstorming 应把产品判断、风险偏好和长期契约交给用户；数据库索引、普通模块拆分等技术选择不应机械要求非技术 Owner 批准。

## 四、逐项 disposition

| 第三方建议 | Disposition | 说明 |
|---|---|---|
| Brainstorming 是独立认知能力 | REFRAME | 独立失败面属于 intent alignment；具体 Skill 是否提供独特净收益待测 |
| Brainstorming 从默认删除集中保护 | SUPERSEDED | 用户明确要求其作为普通 Skill 参加净收益评估 |
| 删除 Brainstorming Gate | ACCEPT | 移除 tier/state/trace/template/closeout 耦合 |
| 保留 upstream Brainstorming Skill | PARTIAL | 可作为 explicit deep mode；不能假装其 Architectural lifecycle 已被拆除 |
| Bounded 的全局 approval hard gate 保留 | REJECT-AS-BASE | 用户明确 build/fix 已授权范围内本地实现；只对未决产品/架构选择再次确认 |
| Architectural 不强制 spec/writing-plans | ACCEPT | ADR/Design Note 只在长期价值明确时产生 |
| writing-plans 退出默认流程 | ACCEPT | 可继续作为用户显式外部能力 |
| Brainstorming 比 reviewer 地位更高 | REFRAME | 二者处理正交失败面，不建立总排序 |
| D3 排除 Brainstorming | SUPERSEDED | 可与其他 capability Skill 分开测，但不享有免删除地位 |
| 增加 `unique_capability` | ACCEPT | 还需补 `portability/dependency` 和 `decision_owner` |
| 新增 D6 | ACCEPT | 定义 capability 与 lifecycle 的边界 |

## 五、Intent Alignment Outcome Contract

### 5.1 必须保留的产品结果

```text
Understand intent
→ identify decision-changing ambiguity
→ recover relevant context when available
→ compare realistic options
→ recommend one option with trade-offs
→ obtain the decision from the correct owner
→ summarize the approved outcome
```

减法实验不能接受“需求理解明显变差”作为代价；但可以删除或替换任何不能证明净收益的具体 Skill。

### 5.2 不被保护的实现形式

以下对象仍然是删除候选：

- `Brainstorming Design Gate` 名称；
- `not-needed / light / full` 持久状态；
- `Design Checkpoint` 固定表；
- Workflow Trace 的 brainstorming 行；
- Phase Change 的机械 re-gate 记录；
- Brainstorming 专属 validator/smoke 字符串耦合；
- 默认 spec 文件；
- 默认 `writing-plans` handoff；
- 默认 worktree/subagent/reviewer lifecycle。

### 5.3 Brainstorming 不等于 Requirement Recovery

Brainstorming 主要回答：

> 人类希望什么？有哪些产品或长期设计选择？

Requirement Recovery 主要回答：

> Repo 已经承诺什么？哪些事实可以自己恢复？

Reviewer 主要回答：

> 技术方案有没有专业风险？

三者互补，不能用 Brainstorming 替代 repo recovery 或技术评审。

## 六、触发模型

### 6.1 不按“任务类型标签”机械触发

“新功能”“API”“数据模型”本身不足以决定是否询问用户。完整 spec 下的新功能可能无需 Brainstorming；一个看似很小的删除按钮可能包含不可逆产品决策。

建议使用 decision-surface trigger：

```text
存在两个或以上合理结果
AND
选择会改变用户可观察行为、长期契约、成本/风险容忍或明显 lock-in
AND
无法从用户原始要求、repo contract 或既有批准中确定
```

满足时主动 Brainstorming。

### 6.2 必须触发

- 用户意图存在会改变产品结果的歧义；
- 新产品/绿地功能尚未形成行为边界；
- UI/UX 有多个实质不同的用户体验；
- 公共 API、持久数据模型、安全模型或跨团队契约存在长期选择；
- 可逆性低或 lock-in 高；
- 需要用户接受成本、停机、隐私或产品风险；
- Main 无法高置信判断用户真正期望。

### 6.3 不触发

- typo、lint、格式化；
- 明确 bug 且期望行为已有 contract/test；
- 用户已给出完整实现 spec；
- 执行已经批准的方案；
- review-only、日志调查、CI 修复；
- 纯技术选择可由 repo evidence 和 Main 的工程判断解决；
- 用户明确要求直接采用某个方案，且没有未披露的重大风险。

### 6.4 中间地带

当只有一个小型可逆选择尚未确定时，不启动完整对话。Main 可以：

- 采用保守可逆默认值并明确说明；或
- 只问一个 decision-changing 问题。

## 七、交互与批准语义

### 7.1 默认输出在聊天中

```text
Intent summary
Open decision
2–3 options
Recommendation
Material trade-off
Decision owner
Approved design summary
```

不创建表格状态，不要求用户阅读内部 workflow 术语。

### 7.2 两种批准必须分开

```text
Design decision approval
≠
Implementation authorization
```

- 用户最初明确要求 build/change/fix，通常已经授予范围内本地实现权限；
- Brainstorming 只补齐原请求中尚未确定的产品、风险或长期设计选择；
- 对话确认后继续原任务，不再问“是否允许写代码”；
- review-only、external write、deploy、push、destructive 或 scope expansion 仍按各自边界处理。

### 7.3 技术选择不默认让用户审批

如果两个方案只涉及内部模块组织、索引实现或普通技术取舍，且不改变产品行为、成本容忍或长期公共契约，由 Main 结合 repo evidence 决定。

需要技术挑战时可以使用 reviewer，但不能把 reviewer finding 或 Brainstorming 结论自动变成外部操作授权。

## 八、文件持久化规则

默认不写独立文件。

复杂或跨会话任务只把最终批准结果浓缩进短 `TASK.md`：

```text
Goal
Chosen behavior/design
Rejected material alternative
Key constraint
Acceptance
```

只有下列情况才创建 ADR/Design Note：

- 长期架构决策；
- 公共 API 或跨团队接口；
- 持久数据/安全模型；
- 大型 subsystem；
- 未来维护者确实需要理解“为什么”。

ADR 记录最终决定和理由，不保存完整聊天过程，也不自动触发 `writing-plans`。

## 九、D6：Superpowers Capability Separation

### 9.1 先区分能力合同和供应方式

候选供应方式：

| 方案 | 优点 | 风险 | 初始判断 |
|---|---|---|---|
| 直接使用 upstream `superpowers:brainstorming` | 成熟、现成、三路径完整 | 全局 hard gate；Architectural 强制 lifecycle；外部依赖 | explicit deep mode |
| 创建轻量 repo-local `intent-to-design` Skill | 触发和输出完全匹配 Minimal Harness | 新维护面；需要独立 Eval；不能与 upstream 同名冲突 | 首选实验候选 |
| 仅在 `AGENTS.md` 写一句触发规则 | 最小资产 | 能力步骤不稳定；可能退化成浅澄清 | baseline |
| 完全依靠模型原生判断 | 零额外资产 | 不同模型/版本行为漂移 | no-skill 对照 |

不建议创建同名 `brainstorming` Skill。OpenAI 文档说明同名 Skill 不会合并，可能同时出现在选择器中。轻量实现应使用独立名称，避免和 Superpowers 冲突。

### 9.2 D6 对照组

```text
B0
无专门 Skill，仅 compact AGENTS ambiguity rule

B1
轻量 intent-to-design Skill

B2
upstream superpowers:brainstorming
```

任务集至少覆盖：

- 模糊产品想法；
- 已完整说明的新功能；
- UI 行为取舍；
- 公共 API/数据模型 lock-in；
- 明确 bug；
- 已批准方案的实施；
- 纯技术内部选择；
- 一个 no-trigger fast task。

### 9.3 指标

质量：

- intent divergence；
- 用户事后纠正次数；
- product-decision miss；
- 未必要的用户技术审批；
- acceptance completeness；
- 实现后返工。

成本：

- questions asked；
- approval rounds；
- implementation start latency；
- input/output tokens；
- wall time；
- 生成文件数和字节；
- no-trigger false activation。

### 9.4 保留标准

受保护的是 intent-alignment outcome。D6 可以删除所有 Brainstorming 变体，只要 Main 原生 Requirement Recovery 在代表任务上维持或改善该结果。

具体实现则必须满足：

- 对模糊/高 lock-in 任务明显降低 intent divergence；
- no-trigger false activation 足够低；
- 不对已授权、明确的本地修改重复索取批准；
- 默认不生成 spec/plan 文件；
- 用户问题以 product/risk/long-term decision 为主；
- 比 upstream lifecycle 显著降低 token 和启动延迟。

## 十、D1–D6 更新后序列

```text
A0  当前基线

D1  三文件 → 短 TASK.md

D2  删除业务 Runtime Gate 对象

D3  Policy-wrapper Skills 逐个消融
    planning-with-files / ship-check /
    project-context / requirements-to-plan

D4  full / assist / none Hooks

D5  Validator 分 Business / Release-Safety / Harness-CI

D6  Brainstorming Skill 净收益与 Superpowers lifecycle 分离
```

D6 可与 D3 设计同步，但实验结果应独立记录，避免把“删除包装 Skill”和“保留认知 Skill”混为一个结论。

## 十一、减法清单字段更新

建议最终 inventory 至少包含：

```text
object
current_default_or_optional
runtime_tax_evidence
maintenance_tax_evidence
unique_capability
decision_owner
portability_dependency
deletion_failure_evidence
disposition
```

其中：

- `unique_capability`：是否完成 Main 原本没有稳定完成的认知或执行工作；
- `decision_owner`：Main / human-product / human-risk / reviewer / deterministic tool；
- `portability_dependency`：是否依赖外部 plugin、版本、平台或安装状态。

## 十二、当前推荐终态

```text
User
  ↕
Intent-to-Design capability  ← triggered, protected, chat-first
  ↓
Main Codex
  ↓
optional short TASK.md
  ↓
Implementation
  ↓
business tests / lint / build
  ↓
optional reviewer / release / external capability
```

这里没有 Brainstorming Gate，没有 Brainstorming 状态表，也没有默认 spec → writing-plans 链。

Brainstorming 是人类与 Main Codex 的意图接口；它不替代 requirement recovery、技术评审、测试或授权边界。
