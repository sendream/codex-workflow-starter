# Deletion-first Minimal Harness 评审与实验方案

> 日期：2026-08-14  
> 状态：discussion-draft  
> 性质：对第三方评审意见的本地核验、外部调研与 Main Codex disposition  
> 授权边界：本文件不授权修改 Starter Pack、GHB、Codex Home 或真实业务项目  
> 关联备忘录：`docs/2026-08-14-harness-internal-convergence-assessment.md`

## 一、结论

接受第三方专家提出的主要方向：

> 下一阶段先做 Deletion-first Minimal Harness，不先建设 Kernel，也不先建设 Policy Compiler。

但不接受把所有删减项一次性落地。当前意见把“静态资产数量”“默认运行成本”“按需上下文成本”混在了一起。如果同时删除三文件、Gate、四个 Skill、Hooks、Validator 和 Superpowers 语义，即使结果变好，也无法知道收益来自哪里；如果质量退化，也无法知道应该恢复什么。

因此我们的正式建议是：

1. 把 Route D 提升为首选实验路线；
2. 将删除对象按状态、路由、能力、自动化四组逐步消融；
3. 以实际模型可见上下文、工具调用、耗时和质量衡量成本，不用磁盘文件大小代替运行成本；
4. Base 不引入 Kernel、Compiler、新 Agent 或新状态源；
5. V5.1 P1 只做无持久化 Shadow Test；
6. 只有删减后仍反复出现不可由简单规则解决的状态冲突，才重新评估 tiny Kernel。

## 二、本地核验结果

### 2.1 已确认的事实

| 项目 | 本地结果 | 判断 |
|---|---:|---|
| 根 `task_plan.md` | 34,213 bytes | 已明显超出“短期工作记忆”规模 |
| 根 `findings.md` | 35,710 bytes | 距 36,000-byte snapshot 上限仅 290 bytes |
| 根 `progress.md` | 34,736 bytes | 已明显超出“当前进度摘要”规模 |
| `current_task_snapshot.py` 默认上限 | 36,000 bytes | 超限后进入 `partial` 语义 |
| Gate Card 数 | 15 | 不是回复中概括的 13 个 |
| Base workflow Skill 数 | 4 | 与专家盘点一致 |
| 四个 Skill 总大小 | 11,389 bytes | 均把 authority 指回 Gate/refs，确有包装层特征 |
| 项目 `AGENTS.md` | 7,043 bytes | 已承担固定启动上下文，继续塞入规则有反向增税风险 |
| 完整 `progress.md` 模板 | 50,032 bytes | 模板/appendix 已成为维护复杂度来源 |
| behavior eval runner | 734,511 bytes | Harness 自测已形成大型单体 |
| modularization eval runner | 205,755 bytes | 与前者合计约 940KB |
| Base `.codex/hooks.json` | 空 hooks | Base 已经是 0 hooks |
| full profile hooks | 5 类事件 | Session/Prompt/Pre/Post/Stop 只属于 full overlay |
| assist profile hooks | 2 类事件 | SessionStart + PreToolUse:Bash |

### 2.2 对专家判断的重要修正

#### 修正 A：Base 不是五 Hook 默认运行

`starter-pack/project/.codex/hooks.json` 当前就是：

```json
{"hooks": {}}
```

五类 Hook 位于显式 opt-in 的 full profile。因而“Base 变成 0 hooks”已经成立。后续消融应比较：

```text
full
vs assist
vs none
```

而不是把已经不存在的 Base Hook 当作新删除收益。

#### 修正 B：Reviewer 和 Structural Index 已是非默认能力

当前项目已经规定默认 reviewer count 为 0，Structural Index 只允许显式查询或试点。因此下一步要删除的是它们在 Base 中造成的静态维护面、Gate/Validator/Eval 耦合，而不能把“改为 optional”计为新运行时收益。

#### 修正 C：磁盘资产大小不等于每次 Token 成本

104KB/168KB 的 Superpowers plan 和约 940KB 的 Eval runner 能证明文档文化和维护系统变重，但不能直接证明这些字节每轮进入模型上下文。实验必须记录实际读取和执行，不能把 repo size 当作 token proxy。

#### 修正 D：删除 Skill 不一定降低上下文

四个本地 Skill 确实存在纯路由包装问题，但把它们全部搬进 `AGENTS.md` 可能把按需成本变成每次固定成本。

OpenAI 官方文档说明，Codex 对 Skill 使用 progressive disclosure：启动时只提供名称、描述和路径，决定使用后才读取完整 `SKILL.md`。官方也把 Skill 推荐为“替代每次粘贴长 Prompt”的复用方式。

因此正确问题不是：

> Skill 文件是否存在？

而是：

> 这个 Skill 是否有独立、重复、边界清晰的工作；触发精度和加载收益是否大于维护成本？

## 三、线上调研结论

### 3.1 支持 Deletion-first 的证据

OpenAI 最新模型指导建议保持 lean prompt，声明每条规则一次，并按组删除 instructions/examples/tools 后在代表性任务上重新评测。官方给出的内部 coding-agent 方向性结果是：更精简的 system prompt 同时改善评测表现并显著降低 token，但明确要求以自己的 workload 验证。

来源：

- [OpenAI Model guidance — Favor leaner prompts](https://developers.openai.com/api/docs/guides/latest-model#favor-leaner-prompts)

Anthropic 的 agent engineering 指南同样建议从最简单方案开始，只在复杂度可测量地改善结果时增加机制；复杂框架会隐藏底层 prompt/response 并诱导不必要的抽象。

来源：

- [Anthropic — Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)

这两份一手资料支持：先删、分组消融、按真实任务评估，而不是先把规则搬入新 Kernel。

### 3.2 不支持“把规则全部塞回 AGENTS”的证据

OpenAI Codex 文档明确说明：

- `AGENTS.md` 会在每个 run 构建 instruction chain；
- 项目指令默认累计上限为 32KiB；
- Skill 采用 progressive disclosure，完整内容只在命中后加载；
- Skill 适合保存重复工作流，避免每次在 Prompt 中重复长规则。

来源：

- [OpenAI — Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [OpenAI — Build skills](https://learn.chatgpt.com/docs/build-skills)
- [OpenAI — Save workflows as skills](https://learn.chatgpt.com/use-cases/reusable-codex-skills)

OpenAI 的 Harness Engineering 文章也给出相同原则：给 Agent 一张 map，而不是一千页说明书；使用小而稳定的入口和 progressive disclosure；机械约束应聚焦 invariants，而不是微观管理实现。

来源：

- [OpenAI — Harness engineering](https://openai.com/index/harness-engineering/)

### 3.3 支持退出 Superpowers 默认生命周期的证据

Superpowers 官方 `writing-plans` 明确要求把复杂计划写成逐步、带代码和预期输出的详细实施资产，并继续进入 subagent/execution workflow。这种方法适合需要严格 handoff 的任务，但与当前目标“让 Main Codex 自主完成普通工程任务”存在明显成本冲突。

来源：

- [obra/superpowers — writing-plans](https://github.com/obra/superpowers/blob/main/skills/writing-plans/SKILL.md)

因此我们的 disposition 是：保留其 debugging、TDD、先设计等方法思想；退出 Base 默认 lifecycle；用户显式要求或任务确有独立失败模式时再调用外部 Skill。

### 3.4 Hook 的正确优化单位是输出和触发，而非数量

OpenAI Hook 文档说明，多 Hook/plugin 的 model-visible context 会累积并可能降低性能，建议保持输出精简。当前 Base 已无 Hook，所以优化重点是 full/assist 的实际触发频率、输出 token 和 wall time。

来源：

- [OpenAI — Hooks: large hook output](https://learn.chatgpt.com/docs/hooks#large-hook-output)

## 四、对第三方建议的逐项 disposition

| 建议 | Disposition | 原因 |
|---|---|---|
| 先删除机制，再谈 Kernel | ACCEPT | 当前主要矛盾是机制和状态数量，不是缺状态引擎 |
| 增加 Route D | ACCEPT | 作为首选实验路线 |
| Superpowers 退出 Base 默认流程 | ACCEPT | 保留思想和显式外部能力，不保留强制 lifecycle |
| 立即删除四个 workflow Skill | PARTIAL | 三个明显是 retire candidate；但 progressive disclosure 可能优于扩张 AGENTS，需逐个消融 |
| Gate 从 15 砍到 AUTH/TASK/VERIFY/DELIVER | PARTIAL | 同意取消 15 个运行时对象；不预设一定要再造四个命名对象 |
| 三文件变成一个短 `TASK.md` | ACCEPT-AS-EXPERIMENT | 不迁移历史任务，不立即宣布为最终状态模型 |
| Base hooks 清零 | ALREADY-TRUE | 当前 Base 已是空 hooks；实验 full/assist/none |
| Reviewer/Structural Index 改 explicit-only | ALREADY-TRUE/PARTIAL | 运行语义已如此；仍可删除 Base 静态耦合 |
| 大砍 Validator | ACCEPT | 先区分业务 runtime、release extension、Harness source CI |
| P1 只做 Shadow Test | ACCEPT | 不加 Contract、Gate、Validator、Agent 或状态字段 |
| 暂缓 Kernel | ACCEPT | 设置重新立项条件，而非永久禁止 |
| 一次删除全部机制 | REJECT | 无法归因，回归时无法最小恢复 |

## 五、我们的方案：Deletion-first 分组消融

### 5.1 实验原则

```text
删除一个机制族
    ↓
运行同一组代表性任务
    ↓
比较质量、Token、耗时和交互
    ↓
只有出现可复现的独立失败才恢复最小机制
```

不以“文档更短”或“文件更少”单独作为成功。

### 5.2 A0：冻结现状基线

选取 12–20 个任务，至少包含：

- fast typo / localized bug；
- 普通 bugfix；
- 小功能；
- 跨模块 complex；
- 权限或数据契约；
- 一个 high/release；
- no-trigger 样本。

固定 model、reasoning、任务输入、环境和工具能力。

### 5.3 D1：删除持续状态负担

只改变任务状态，不先改变 Skill/Hook/Validator 安装面：

```text
task_plan.md + findings.md + progress.md
                  ↓
               TASK.md
```

`TASK.md` 仅保留：

```text
Goal
Scope / Non-goals
Key decisions / assumptions
Acceptance / verification
Current status / next action
Residual risks
```

默认删除：

- Workflow Trace；
- Reviewer Assessment；
- Final Evidence Ledger；
- Diff-to-Plan；
- Human Decision appendix；
- Bounded Next-Step Loop；
- Trace-to-Eval Intake；
- 独立 findings/progress 生命周期。

长运行证据仍可进入 `.agent-state/runs/`，但普通任务不要求创建。

### 5.4 D2：删除默认流程对象

在 D1 结果可接受后：

- Base 不再向业务任务暴露 G00–G22 编号和 Gate Card 路由；
- `AGENTS.md` 只保留少量稳定 invariant；
- 不把 AUTH/TASK/VERIFY/DELIVER 实体化为新状态机；
- release、reviewer、structural index、document ingestion、browser 等成为显式 capability；
- Starter Pack upgrade/migration 从普通 task runtime 移到安装升级工具。

候选 invariant：

1. 用户要求的本地修改默认属于任务范围；review-only、external write、deploy、push、destructive action 例外；
2. 不静默扩大重要 Scope、权限或不可逆影响；
3. 行为改变必须有与风险相称的验证；
4. 没有新鲜证据不能声称完成。

### 5.5 D3：逐个消融 workflow Skill

不一次删除四个：

| Skill | 初始判断 | 实验顺序 |
|---|---|---|
| `planning-with-files` | D1 后大概率失去独立价值 | 先删 |
| `ship-check` | 普通任务包装层；release 可独立 optional | 第二 |
| `project-context` | 可能被短 AGENTS + targeted search 替代 | 第三 |
| `requirements-to-plan` | 当前是包装层，但可能承载未来 P1 shadow | 最后单独评估 |

删除 Skill 时不把全文复制进 `AGENTS.md`。只保留真正不可缺少的一句话 invariant；独立、重复、触发精确的能力允许继续以 Skill 存在。

### 5.6 D4：full/assist/none Hook 消融

Base 已是 none，不修改。

只对需要 full profile 的复杂任务比较：

```text
full
vs assist
vs none
```

记录每类 Hook 的触发次数、wall time、model-visible output 和实际避免的失败。没有证明价值的 Hook 从 full profile 移除；敏感 Bash guard 可作为安全型显式 overlay 单独保留。

### 5.7 D5：Validator 分层删除

先建立三个边界：

```text
Business task runtime
Release / sensitive extension
Harness source maintenance CI
```

普通业务任务候选只保留：

- 业务自身 test/lint/build；
- 必要时 focused safety check；
- release 时 provenance/delivery extension。

Reviewer、campaign、Structural Index、skill curator、workflow evolution、component registry、held-out 等验证不进入业务 Base 默认任务路径。属于 Harness 自身研发的 Eval 可以留在源码仓 CI，但不随 Base 业务运行时一起治理。

## 六、V5.1 P1 的处理

P1 继续沉淀，不集成 Starter Pack。

可以同步做一个完全无状态的 Shadow Test：

```text
A0：当前 requirement handling
A1：仅加入 targeted recovery prompt
```

不创建新 Requirement Contract，不增加 source/status 字段，不增加 Gate/Validator/Agent。只评价：

- requirement omission；
- invalid assumption；
- unnecessary question；
- human-decision miss；
- acceptance completeness。

这样既能判断 P1 的潜在价值，也不会污染 Minimal Harness 实验。

## 七、测量与保留标准

### 7.1 质量指标

- S0/S1 escaped defect；
- requirement omission；
- scope drift；
- permission/data boundary miss；
- evidence overclaim；
- 用户纠正次数；
- 最终验收完整度。

### 7.2 成本指标

- input/output tokens；
- wall time；
- clarification rounds；
- repo reads/search calls；
- model-visible workflow bytes；
- Skill/Gate/reference 实际读取次数；
- 状态写入次数和字节；
- Validator/Hook 调用次数与耗时。

磁盘上的总文档/Eval 字节只用于衡量维护面，不作为单次 Token 成本。

### 7.3 保留规则

机制只有同时满足以下条件才恢复或保留：

1. 删除后出现可复现的独立失败；
2. 失败具有足够严重度或频率；
3. 该机制确实能阻止失败，而不只是增加表格；
4. 收益高于 Token、延迟、交互和维护成本；
5. 可以用比原机制更小的形式恢复时，只恢复最小形式。

不允许新增 S0/S1 escaped defect。普通任务质量不能明显下降。目标是 workflow state bytes 至少下降 70%，默认 workflow validator 调用下降 60% 以上；这些是实验目标，不是预先承诺。

## 八、Kernel 重新立项条件

Deletion-first 完成前不建设 Kernel。

只有满足下列任一证据，才重新评估 tiny structured contract：

- 单一 `TASK.md` 在多个真实 complex task 中反复产生不可消除的状态冲突；
- 多进程/多会话并发确实需要原子 transition；
- release/recovery 需要 Markdown 无法可靠表达的 durable state；
- 简单 invariant + Git + tests 无法阻止重复的高严重度错误。

即使重新立项，也只承载已经证明不可删除的最小状态，不把旧 Gate 原样迁入。

## 九、候选终态

如果 D1–D5 通过，Minimal Harness 的候选形态是：

```text
AGENTS.md：少量稳定 invariant 和项目知识入口

复杂/跨会话任务：可选短 TASK.md

事实与验证：源码 + Git + tests / CI

长证据：按需 .agent-state/runs/

可选能力：
reviewer / release provenance / browser /
document ingestion / structural index / Superpowers
```

是否最终保留任何 repo-local workflow Skill、Hook 或 Harness Validator，由消融结果决定，不预先把“0”当成架构信仰。

## 十、对第三方专家的后续请求

下一份《Harness 减法清单》可以继续做，但请增加两列：

```text
runtime_tax_evidence
maintenance_tax_evidence
```

并区分：

- 已经是 no-trigger/optional 的机制；
- 真实进入模型上下文或执行路径的机制；
- 只造成源码维护/CI 成本的机制；
- 删除后已有独立失败证据的机制。

这样清单才能直接服务消融实验，而不是仅按文件数量进行删除。
