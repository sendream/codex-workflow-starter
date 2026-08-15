# Harness 内部收敛评估与后续讨论备忘录

| 项目 | 内容 |
|---|---|
| 状态 | `discussion-draft` |
| 用途 | 保存当前诊断、候选方向和对外讨论问题 |
| 结论效力 | 非设计批准、非实施计划、非写入或执行授权 |
| 诊断快照 | `bab4d8f389d289805210ea74ca32c20e5afdf7a5` |
| 工作分支 | `docs/harness-internal-convergence-assessment` |
| GHB 边界 | 全部冻结，不在本备忘录范围内 |
| Starter Pack 边界 | 本轮不修改 base、full 或 global |

## 1. 为什么先写这份备忘录

这个仓库已经不只是 Codex 提示词模板。它包含任务路由、状态维护、授权、证据、审查、Hooks、评估和演化治理，更接近一套 local-first 的 AI 软件工程 Harness。

现阶段的问题也随之改变了。仓库并不缺机制。机制数量、重复语义、状态体积和维护成本已经成为主要压力。继续增加 Gate、Validator、Markdown section 或 Reviewer contract，可能让 Harness 更严谨，却更难理解和使用。

因此，当前决定是：

1. 暂不实施 V5.1 P1，也不增加 Reviewer、Agent 或 Runtime。
2. 先讨论 Harness 自身如何收敛，优先处理状态、语义权威和验证系统的复杂度。
3. 把 Harness Kernel 视为候选方向，不提前把它认定为最终答案。
4. 待内部模型清楚后，再决定 V5.1 P1 应该落在 Markdown、Policy，还是结构化任务模型中。

这份文档用于保存讨论起点，也可以直接交给第三方专家评审。它不要求专家认同当前判断；更希望对方指出反例、过度设计和可删除部分。

## 2. 事实边界与置信度

本备忘录使用三类材料：

| 类型 | 含义 | 使用方式 |
|---|---|---|
| snapshot-confirmed | 可从 `bab4d8f...` 仓库内容直接复核 | 可以支撑当前诊断 |
| supplied-observation | 用户或第三方对 GitHub、分支或外部状态的观察 | 保留，但后续决策前重新核实 |
| design-hypothesis | 对根因和未来架构的判断 | 只作为讨论输入 |

`bab4d8f...` 是诊断快照，不代表后续 `main` 永远停在该提交。正式设计前必须重新选择并冻结基线，不能把本文数字当作持续不变的事实。

本地复核到的快照数据包括：

| 项目 | 数值 |
|---|---:|
| `task_plan.md` | 34,213 bytes |
| `findings.md` | 35,710 bytes |
| `progress.md` | 34,736 bytes |
| `current_task_snapshot.py` 默认单文件读取上限 | 36,000 bytes |
| `run_behavior_evals.py` | 734,511 bytes |
| `run_harness_modularization_evals.py` | 205,755 bytes |

由此可以确认：`findings.md` 距离 snapshot 的单文件上限只剩 290 bytes，这个上限已经迫近。

GitHub Issues、PR、Releases、Tags 和真实 Windows/WSL 运行状态属于外部事实。本文保留相关问题，但不把快照时期的外部观察写成永久结论。

## 3. 项目现在是什么

项目根 [AGENTS.md](../AGENTS.md) 将仓库定位为多项目 Codex 工作流方案仓库，主要产物是 `starter-pack/` 和总体设计，而不是业务源码。

当前责任模型可以概括为：

```text
用户
  ↓
Main Codex
  ├─ 理解需求与路由任务
  ├─ 维护任务状态
  ├─ 制定计划并实施
  ├─ 组织验证与审查
  ├─ disposition reviewer findings
  └─ 做最终交付判断
       │
       ├─ Deterministic Validators
       │    └─ 检查结构、边界和证据一致性
       ├─ Read-only Reviewer Agents
       │    └─ 产生 findings 和 evidence
       ├─ Hooks
       │    └─ 提供轻量运行期提醒或硬边界
       └─ Repo-local State / Evidence
            ├─ task_plan.md
            ├─ findings.md
            ├─ progress.md
            ├─ .agent-state/runs/
            └─ .agents/tasks/
```

[Dynamic Agent Integration Plan](dynamic-agent-integration-plan.md) 明确把 Main Codex 设为 owner，把动态 Agent 设为 bounded evidence producer。Implementation worker 默认禁用。这个责任分工仍然值得保留。

## 4. 当前四层结构

| 层次 | 主要内容 | 职责 |
|---|---|---|
| Harness 源码仓 | 根规则、`docs/`、`experiments/`、根三文件 | 开发和验证 Harness 本身 |
| Starter Pack | `starter-pack/project/`、`global/`、`profiles/` | 复制到业务项目的产品资产 |
| Runtime Governance | 项目 `AGENTS.md`、Gate Cards、workflow refs、skills、hooks、validators | 约束 Codex 的任务执行方式 |
| Evaluation / Evolution | eval、benchmark、component registry、value report | 判断机制的正确性、成本和保留价值 |

这套分层是合理的。问题主要出在层与层之间重复表达同一语义，而不是目录本身。

## 5. 一个任务当前如何运行

[项目 AGENTS.md](../starter-pack/project/AGENTS.md) 先把任务路由为 fast path、complex task、review-only 或 plan-only。Complex task 再记录 Risk Tier 和 Impact Scope，然后只读取命中的 Gate Card 和细则。

当前优先级是：

```text
用户授权
  ↓
项目 AGENTS.md 路由
  ↓
Gate Card
  ↓
workflow 细则
  ↓
deterministic validator
```

Validator 只能拒绝或报告一致性问题，不能反向授予写入、发布或外部执行权限。这条边界由 [Gate Cards](../starter-pack/project/.agents/references/workflow/gate-cards.md) 明确规定，应继续作为硬约束。

## 6. 三文件与证据层

复杂任务当前使用：

```text
task_plan.md
  = 目标、范围、负向约束、需求、场景、验证和执行计划

findings.md
  = 调查事实、缺陷、失败尝试、风险和架构发现

progress.md
  = 生命周期、授权、证据、审查状态、改动与下一步
```

运行证据放入 `.agent-state/runs/<run_id>/`，完成后的摘要归档放入 `.agents/tasks/<task-id>/`。概念上，这是“当前状态、运行证据、历史归档”三层模型。

问题在于根三文件逐渐同时承担当前状态、解释文本、审查过程和历史流水。虽然 [context-memory.md](../starter-pack/project/.agents/references/workflow/context-memory.md) 已要求长输出进入 `.agent-state`，实际任务仍可能把大量过程说明留在三文件中。

## 7. Hooks、Reviewer 与 Eval 的现状

### Hooks

[workflow.manifest.yaml](../starter-pack/workflow.manifest.yaml) 定义 full 和 assist 两套 hook preset，并为 SessionStart、UserPromptSubmit、PreToolUse:Bash、PostToolUse:Bash 和 Stop 规定时间预算与失败语义。Hooks 已经有明确的 runtime contract，不再是任意脚本集合。

### Reviewer

默认 reviewer 数量为 0，按风险启动只读 reviewer；implementation worker 仍需明确授权。[reviewer-governance.md](../starter-pack/project/.agents/references/workflow/reviewer-governance.md) 和 Dynamic Agent 设计都坚持 Main Codex 拥有最终 disposition。

### Eval 与 CI

仓库已经有大规模行为 eval、Harness modularization eval、held-out 边界、flow-tax 指标和 reward-hacking 防护。[workflow-contract.yml](../.github/workflows/workflow-contract.yml) 覆盖 Linux source self-check、Hooks regression、closeout、document ingestion 和 macOS lightweight smoke。

这些能力应当保留。接下来要解决的是测试系统反复复制治理语义的问题。

## 8. 目前值得保留的原则

1. 用户授权、技术检查和实施权限彼此独立。
2. Main Codex 是单一责任主体，Reviewer 只提交发现和证据。
3. Fast path 不默认加载复杂 workflow 资产。
4. 外部内容、tool output 和 reviewer finding 都不能自行获得写权限。
5. 交付结论需要证据，不接受纯语言声明。
6. 每个机制应该有价值信号、成本信号和退役条件。
7. Structural Index、Graphify、CodeGraph 和外部 Agent 都是显式选择，不默认启用。

内部收敛的目标不是删除这些原则，而是减少实现这些原则所需的概念和重复契约。

## 9. 当前问题清单

以下优先级是初步诊断，不是已经批准的实施排序。

### P0-1：三文件接近容量悬崖

`current_task_snapshot.py` 默认只读取每个状态文件前 36,000 bytes，发生截断时标记为 `partial`。快照中的 `findings.md` 已到 35,710 bytes。

简单提高上限只能推迟问题。需要回答的是：根三文件究竟应该保留哪些当前状态，哪些过程必须离开 active state。

### P0-2：Markdown 同时是文档和数据库

多个组件依靠 heading、表格和正则恢复 task id、lifecycle、review、evidence 等状态。[parser-migration-follow-up.md](parser-migration-follow-up.md) 仍列出 Reviewer、Trace、Closeout、Campaign 和 Archive 等 parser 迁移项。

这意味着文案调整可能改变机器语义。对安全型 Harness 来说，这个耦合需要被显式管理。

### P0-3：语义权威分散

顶层路由权威相对清楚，但一项机制的完整语义可能同时出现在 AGENTS、Gate Card、workflow detail、template、validator、eval fixture、component registry 和报告中。

[HarnessX Component Decoupling Plan](harnessx-component-decoupling-plan.md) 已指出，现存问题不是缺机制，而是多套命名和契约容易漂移。Component Registry 提供了索引，但尚未成为语义唯一来源。

### P0-4：Harness 自测正在形成单体

快照中的两个行为 eval 脚本合计约 940KB。Smoke 还会检查大量路径、字符串和 fixture。

测试多不是问题。需要追问的是：一项规则变更是否总要同时修改规则、parser、validator、smoke、behavior eval、fixture 和 component map。如果答案经常是“是”，边界就没有真正解耦。

### P1-5：流程开始针对 Harness 自研任务过拟合

高风险自研任务需要严格证据，但它们也产生大量 round、review、commit/tree/hash 和 authority 记录。若这些实践直接下沉到普通业务任务，成本可能超过收益。

需要把“极端 Harness 自研安全流程”与“业务项目默认流程”进一步分开，而不是让前者持续塑造所有模板。

### P1-6：缺少统一生命周期内核

项目刻意拒绝新增 `workflow-state.json`，避免出现第四状态源。这个顾虑合理。

副作用是 lifecycle 和 authorization 由多个 Markdown 字段与 validator 共同还原。目前有很多状态检查器，却没有明确的：

```text
transition(old_state, event) -> new_state | deny
```

是否需要统一状态内核，仍需讨论；但现有分散状态语义已经产生实际维护成本。

### P1-7：目录组件化不等于语义解耦

[harness-components.md](../starter-pack/project/.agents/references/harness-components.md) 已定义 trigger、failure mode、value signal、retirement signal 和 cost class。多数组件仍共享三文件字段、Markdown 表格和 closeout logic。

如果替换一个组件仍会影响多个公共 parser 和 validator，它还不是可独立替换的组件。

### P1-8：产品组装概念偏多

安装层有 base、profile、overlay；Hooks 层又有 full/assist preset；组件层还有 component 和 gate。`--profile full --hook-preset assist` 技术上合理，但用户需要同时理解四套组装概念。

后续应确认这些概念是否真的代表不同维度，还是可以合并或重命名。

### P1-9：内部 contract 证据强，真实 ROI 证据弱

仓库能证明大量结构规则被遵守，但尚缺足够的真实业务任务数据来证明净收益。[Dynamic Agent Integration Plan](dynamic-agent-integration-plan.md) 也明确记录了 accepted-finding、真实项目成本和 campaign 价值证据不足。

内部自测不能替代真实业务结果。任何内核重构或 P1 改造都需要同时设计 no-trigger 成本与 real-task 评估。

### P1-10：平台覆盖不完整

CI 覆盖 Ubuntu 和 macOS，但 Linux job 只声明 WSL-compatible semantics，不是 WSL runtime verification。Windows/WSL 相关 profile 的真实运行覆盖仍需单独确认。

### P2-11：GitHub 外层治理可能弱于仓库内治理

输入材料指出，当时缺少 Issue/PR 历史，很多变化直接进入 `main`。该事实需要在正式设计前重新从 GitHub 核实。

如果仍然成立，就需要讨论内部 review/evidence 与外部 branch/PR/release governance 是否失衡。

### P2-12：缺少清晰的发行与升级版本模型

`workflow.manifest.yaml` 有 `manifestVersion: 1`，apply 脚本也支持 backup/rollback，但 Starter Pack 的 semantic version、兼容矩阵、installed version 和 migration version 仍不清晰。

多项目铺开前，这会成为升级和故障定位问题。

## 10. 复杂性拐点

项目早期的演化路径很自然：Codex 太自由，于是增加范围、状态、验证、Reviewer 和 closeout。

现在出现了递归治理：

```text
规则会冲突
  -> 增加 rule ownership

validator 会漂移
  -> 增加 validator map

机制名称会漂移
  -> 增加 component registry

eval 可能被优化或投机
  -> 增加 reward-hacking / held-out boundary

状态可能不一致
  -> 增加 snapshot / migration validator

validator 本身继续增长
  -> 增加更多 smoke 与 eval
```

每个修复都在新增一个需要继续治理的对象，递归由此产生。

## 11. 下一轮内部讨论的候选目标

后续目标建议从“补齐更多能力”改为：

> 用更少的核心概念保留主要安全能力，降低状态量、规则量、Token、延迟和维护成本，并为未来 Agent 能力留下稳定接口。

在决定具体架构前，至少比较三种路线：

### 路线 A：继续使用 Markdown，只做严格瘦身

- 不引入结构化 canonical state。
- 强制 active 三文件只保留当前状态和短摘要。
- 合并 Gate、Validator 和重复表格。
- 通过 archive/rollover 控制体积。

优点是迁移小。风险是 parser 和语义重复问题可能继续存在。

### 路线 B：引入最小结构化 Kernel，Markdown 变成 View

- Kernel 保存最小 Task、State、Authorization、Gate 和 Evidence contract。
- Markdown 由同一模型生成或校验，服务人类阅读。
- Validator 只检查 Kernel contract，不再分别解释多套文案。

优点是语义集中。风险是形成新的状态源、迁移成本和 runtime 复杂度。

### 路线 C：先建立 Policy/Contract 编译层，不立即建立完整状态机

- 继续使用三文件作为当前任务入口。
- 把 Gate、enum、required section、validator ownership 和 eval mapping 收敛到单一机器可读 contract。
- 从 contract 生成索引、模板约束和 validator 配置。
- 观察能否在不引入 task-state runtime 的情况下消除大部分重复。

这条路线介于 A 与 B 之间，适合先验证“重复契约”是否比“缺状态机”更接近根因。

当前倾向是先评估路线 C，再决定是否需要路线 B，而不是直接重写 Runtime。

## 12. Kernel / Policy / Agent / Adapter / Evidence 五层候选框架

下面只是讨论框架，不是已批准架构。

```text
Policy
  └─ 风险、Gate、授权和退化规则

Kernel
  ├─ Task Model
  ├─ State Transition
  ├─ Authorization
  ├─ Gate Evaluation
  └─ Evidence Contract

Agent
  ├─ Main Codex owner
  └─ bounded reviewers / future workers

Adapter
  ├─ Hooks
  ├─ CLI / validator adapter
  ├─ Git / CI adapter
  └─ external tool adapter

Evidence
  ├─ run artifacts
  ├─ review findings
  ├─ manifests
  └─ archive summaries
```

在这个框架中：

- Markdown 是人类可读 View，不重复定义状态机。
- Validator 检查同一份 contract，不再各自推断核心语义。
- Eval 测 Kernel/Policy 行为和真实任务结果，不以特定 Markdown 措辞为主要 oracle。
- Agent 只消费明确接口，不获得隐式授权。
- Hooks 是 Adapter，不是第二个 Policy owner。

请第三方专家重点判断：这套分层究竟能减少复杂度，还是只把现有复杂度搬进一个新 Runtime。

## 13. V5.1 P1：暂存的 Requirement Recovery 方案

V5.1 P1 仍然有价值，但暂不实施。它解决的是 Main Codex 在进入设计前如何恢复已有契约、区分事实与假设，并减少无效询问。

### 13.1 目标流程

```text
用户意图
  ↓
Understand
  ↓
Targeted Recovery
  ↓
Classify
  ↓
Decision Frontier
  ↓
每轮 1–3 个真正属于用户的问题
  ↓
Requirement Ready
  ↓
设计与计划
```

### 13.2 核心规则

- 不扫描全仓；每次调查必须绑定一个会改变实现的问题。
- `repo-contract` 可以驱动计划和验收。
- `repo-observed` 只能作为 candidate，不能自动晋升为正式需求。
- Agent assumption 必须安全、保守、可逆，且不能扩大权限或数据访问。
- 用户要求与旧契约冲突时记录 Contract Delta，不静默覆盖任一方。
- 无法靠聊天判断的问题进入 `needs-evidence`。
- 依赖问题按 Frontier 分轮出现，同一轮问题互不依赖。
- 用户回答必须落入 Requirement Contract、Acceptance 和 Verification。

### 13.3 倾向的数据字段

```text
id
requirement
source_type
source_ref
status
acceptance
```

`source_type` 候选枚举：

```text
user-explicit
repo-contract
repo-observed
agent-assumption
external-official
unknown
```

`authority` 暂不重复存储，优先从来源和冲突规则推导。新 contract 应有显式 schema/version，避免历史任务被整体强制迁移。

### 13.4 三类权威继续分开

```text
Technical Assurance
!= Human Decision
!= Implementation Authorization
```

- Main 负责普通技术决策和本地技术检查。
- 产品判断与风险接受才进入 Human Decision Surface。
- Requirement Ready 或技术检查通过不授权写代码。
- G00 保持不变。

### 13.5 P1 不做什么

- 不新增 Requirement Reviewer。
- 不修改 G16。
- 不增加 Architecture、Security 或 QA Agent。
- 不新增 Runtime、Worker 或 Approval Agent。
- 不持久化 Decision Tree。
- 不默认启用全仓索引、Graphify 或 CodeGraph。
- 不给 fast path 增加固定成本。

### 13.6 验证边界

确定性 validator 只检查 schema、枚举、非法状态组合、必要 source reference、未解决 human decision 和 traceability。

它不能判断某项测试是否真的代表产品契约。语义质量需要 held-out task 和独立评审。

实验仍采用：

```text
A0 = 当前基线
A1 = 基线 + P1 Requirement Recovery
```

主要观察需求遗漏、错误晋升、静默默认、无效询问、no-trigger 成本和后置 Requirement Reconciliation mismatch。

## 14. 内部收敛与 P1 的先后关系

当前建议顺序是：

```text
现状复核与机制清点
  ↓
确认语义重复、状态膨胀和 parser 耦合的根因
  ↓
选择 A / B / C 收敛路线
  ↓
建立更小的任务与授权契约
  ↓
重新评估 P1 的落点
  ↓
再做 A/B 试点
```

原因很直接：如果现在先扩展 Requirement Contract，可能继续扩大 Markdown 状态面；如果未来再引入 Kernel，又要迁移一次。先确定状态和 Policy 边界，可以减少返工。

P1 没有被否定。它被暂存为一项需求层能力，等待内部模型确定后再落地。

## 15. 给第三方专家的讨论说明

希望第三方专家对本备忘录做 Spec/Architecture Challenge，而不是直接提供实施清单。

请将反馈区分为：

```text
repo-confirmed
supplied-observation
expert-inference
unverified
```

对每个 finding，建议包含：

```text
Claim
Evidence
Severity
Why it matters
Alternative
Migration impact
How to falsify
```

### 重点讨论问题

1. 三文件接近 36KB 上限，根因是归档纪律不足，还是状态模型本身不合适？
2. 在不产生“第四状态源”的前提下，能否让 Markdown 退出机器数据库角色？
3. 路线 C 的 Policy/Contract 编译层能否解决大部分语义漂移，还是最终仍需要状态机 Kernel？
4. 最小 Task Model 应包含哪些字段？哪些字段必须继续只留在人类文档中？
5. 哪些 Gate 可以合并、降级为观察器或删除？请给出具体候选，而不是只建议“简化”。
6. Validator 的边界应如何定义，才能避免 validator 与 eval 继续复制规则？
7. Evidence Model 应保存事实、证明还是授权？三者应该如何隔离？
8. 如何保留 G00 的授权边界，同时减少 Review Authorization、Human Decision 和 Closeout 之间的重复表达？
9. V5.1 P1 应该在内核收敛前独立试点，还是等待任务模型稳定？请说明可归因性和返工成本。
10. 如何为每个保留机制建立真实业务 ROI，而不是只证明 contract 自洽？
11. 从现有系统迁移时，怎样避免一次性重写所有历史任务和模板？
12. 如果 Kernel 方案属于过度修正，最小可行的替代方案是什么？

### 希望专家提供的输出

- 对当前 12 项问题的同意、反对或重新分级。
- 至少两种替代架构及各自失败模式。
- 一份明确的 merge / retire / observe-only 候选清单。
- 对路线 A、B、C 的推荐及反证条件。
- P1 的建议时序。
- 一个可以在 2–4 周内验证方向、但不实施大规模 Runtime 的最小实验。

## 16. 当前明确不做

- 不修改冻结的 GHB 内容、状态、证据、分支或服务。
- 不修改 Starter Pack base、full 或 global。
- 不增加 Gate、Validator、Hook、Reviewer 或 Agent。
- 不创建 Kernel Runtime、workflow runner 或结构化 task state。
- 不重写三文件。
- 不把本文转成自动授权。
- 不用当前极端 Harness 自研任务直接证明普通业务 ROI。

## 17. 进入正式设计前的条件

满足以下条件后，才开始写内部收敛设计：

1. 在选定的新基线上重新核实文件体积、parser 分布、Gate/Validator ownership 和 CI/GitHub 状态。
2. 收到至少一轮独立架构挑战，并完成 Main Codex disposition。
3. 明确先走路线 A、B、C，或一个更小的替代方案。
4. 为保留、合并和删除分别定义衡量指标。
5. 明确 migration、backward compatibility 和 rollback 边界。
6. 用户再次批准设计范围和实施授权。

在此之前，本分支只用于讨论和备忘录修订。

## 18. 可直接转发给第三方专家的说明

> 我们暂时停止继续扩展 Starter Pack，并把 V5.1 P1 Requirement Recovery 放入候选队列。附件是基于 `bab4d8f...` 快照形成的内部诊断，不是已经批准的重构方案。
>
> 请重点挑战三个判断：第一，当前主要矛盾是否真的是状态和语义分散；第二，Policy/Contract 编译层或最小 Kernel 是否比继续瘦身 Markdown 更合适；第三，P1 应该现在独立试点，还是等待内部模型收敛。
>
> 请不要默认接受 Kernel 方案。希望你给出反例、可删除机制、至少两种替代路线、迁移风险和一个低成本验证方法。请区分 repo-confirmed、supplied-observation、expert-inference 和 unverified。你的结论只作为评审意见，不会直接授权实现。

第三方反馈返回后，先由 Main Codex 做逐项 disposition，再决定是否更新本备忘录或进入正式设计。

## 19. 后续设计候选：需求共识—专家认证—委托实施

用户进一步明确了目标：只参与产品需求、产品选择和风险接受；技术方案由 Main 负责，并在 material risk 存在时交给只读专业 Reviewer 认证。Reviewer 不创造用户权限，只使一份已有边界的用户委托满足实施条件。

用户同时确认：默认 standing delegation 只覆盖 agreed scope 内的 repo-local 修改与非破坏性验证；branch、commit、push、PR、deploy、外部写入和高影响动作不随技术认证自动获得授权。

融合设计、证据边界、Context Engineering 约束、shadow rollout 和评估指标见：

- `docs/2026-08-14-intent-expert-assurance-delegation-assessment.md`

该设计同时修正此前 Brainstorming 的定位：受保护的是需求理解结果，不是 Brainstorming Skill。具体 Skill 只有在 A/B 证明能降低需求偏离且不造成明显流程税时才进入默认路径。

该设计现已冻结为未来 shadow experiment contract：Reviewer Router 以 material technical risk 而非任务复杂度触发；BLOCK 采用高证据阈值；Reviewer shadow 分 Observation 与 Paired Intervention 两阶段，并同时测收益与 review-induced regression。

冻结后补充了一项必要的窄语义：`Requirement Alignment Ready` 不能由 Main 的主观置信度或 Agreement 长度决定。Shadow 使用 `Product Divergence Witness` 作为反例 oracle：若两个结果都满足 Agreement 与 known contract，却在尚未被合同决定的 user-owned material dimension 上不同，且必须由 product/risk/authority judgment 选择，则尚未 Ready；纯技术实现差异不阻断对齐。该术语是本项目的实验抽象，不新增 Runtime 对象，也不要求正式流程每次生成两个方案。

本节不改变当前执行顺序：先完成 M05 ownership、D1 与既定 R3–R5 收敛，冻结 Minimal Harness baseline 后再进行无状态 P1 shadow、Reviewer Shadow-1，并只在精度达标后进入 Shadow-2；不修改 Starter Pack，不重新打开 GHB。
