# DeepSeek Harness 对 Minimal Harness 收敛的整合裁决

> 日期：2026-08-15
> 状态：source research complete; integration disposition frozen for current experiments
> 上游基线：`deepseek-ai/deepseek-harness@47f943859bef60e4160492346772ded9b24f765a`
> 授权边界：只更新讨论分支；不修改 Starter Pack、GHB、Codex Home 或真实业务项目
> R0 边界：不新增 Mxx；所有外部候选回到已冻结的 M01–M26 / C01–C02 owner

## 一、结论

DeepSeek Harness 值得吸收，但只能吸收少数可验证的工程原则，不能整体引入。

它是一个完整 Agent 产品 Runtime：模型、工具、Session、Agent loop、Plan、Goal、Compaction、Approval、Sandbox、Subagent、Workflow、Web UI 和持久化都进入插件树。它解决的是“如何建设一个可组合 Agent 产品”，而本项目当前解决的是“如何让已有 Codex 软件工程工作流减少固定上下文、状态、流程和维护税”。两者问题域不同。

本轮最终裁决为：

```text
ADOPT-PRINCIPLE
  单一活动表示
  大结果外置 + bounded preview/ref
  确定性裁剪优先于 LLM summary
  capability/Skill progressive disclosure
  fresh reviewer context
  context inheritance != authority inheritance
  verify the world, not self-report

ADAPT-AS-EXPERIMENT
  D1 reference recovery
  D3 action-surface ablation
  Reviewer tool/context isolation
  M26 lightweight repeat reminder（仅在问题仍存在时）

REJECT-FOR-MINIMAL-HARNESS
  Cordis / Everything-is-a-Plugin Runtime
  event-sourced Session persistence（SQLite/JSONL）及 projection/cache machinery
  logged Plan Mode / Goal lifecycle / Workflow worker
  persistent or continuable subagent Runtime
  自建 compaction、spill、prompt registry、skill watcher
  per-action Approval Runtime
  大型 generated catalog / invariant / Agent Note 治理体系
```

DeepSeek Harness 不改变当前路线：

```text
M05
→ D1
→ R3–R5
→ Minimal Harness baseline
→ P1 Shadow
→ Reviewer Shadow-1
→ Reviewer Shadow-2（只有 Shadow-1 达标时）
```

它只让各阶段的实验约束更具体，不提供跳过实验的理由。

## 二、上游事实边界

本轮使用官方仓库和源码，而不是第三方介绍：

- 官方仓库：[deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness)
- 核验提交：[47f9438](https://github.com/deepseek-ai/deepseek-harness/commit/47f943859bef60e4160492346772ded9b24f765a)
- 根包版本：`0.1.0-rc.5`
- 默认分支：`master`
- README 状态：Developer Preview，明确允许 compatibility-breaking changes
- 许可证：[MIT, Copyright © 2026 DeepSeek](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/LICENSE)

本地浅克隆在该提交包含 7,412 个 tracked files 和 226 个 tracked `packages/**/package.json`（其中包含 test-support 与 fixture 资产），只能确认它是大型产品 Runtime/monorepo，不能解释单任务成本。官方 [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/BENCHMARK.md) 只有运行说明，没有公开的 Harness ablation、token、延迟或编码质量结果。因此不能用“官方项目采用了它”代替本项目 A/B。

## 三、源码确认的可迁移内容

### 3.1 一个事实只保留一个活动表示

上游 [`architecture.md`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/docs/architecture.md) 使用 append-only Session log 作为模型历史的 source of truth，并从它派生模型上下文；启用独立 persistence seam 后，事件日志才由相应 backend 持久化。这个具体 Runtime 不适合本项目，但其信息原则适合 D1。

本项目的“单一活动表示”只约束 **per-agent / per-model-invocation 的模型活动上下文**，不要求系统全局或磁盘上只能存在一个载体。Main 与隔离 Reviewer 可以分别读取同一 canonical Agreement；同一次调用中则不应同时注入 Agreement 全文、不同摘要和重复副本：

```text
一个事实
→ 一个当前权威表示
→ 其余位置只引用或派生
```

本项目的适配不是新建 Event Log，而是：

- 活动 Goal、Agreement、Current、Decision、Acceptance 不在多个 workflow 文件重复；
- Git、test、artifact 保存精确事实；短 carrier 只保留结论和 locator；
- 不增加 JSON 投影、Markdown renderer、兼容双写层或第四状态源；
- Requirement Agreement 若位于活动 carrier，TASK 不再复制它；若位于外部当前载体，TASK 只引用它。

### 3.2 大结果外置，确定性裁剪先于摘要

上游 [`spill-policy`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/spill/spill-policy/README.md) 保存完整纯文本结果，只把有界 head/tail、遗漏字节数、locator 和 retrieval hint 暴露给模型。其 [`tool-result-pruner`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/compaction/compaction-tool-result-pruner/README.md) 先做无模型裁剪，并保证替换严格小于原内容。

本项目现在吸收的是：

```text
完整证据
→ Git / test output / file / .agent-state/runs / artifact

模型活动上下文
→ bounded conclusion + exact locator + retrieval hint
```

限制：

- 不能只保留不可恢复的 head/tail；关键中段必须可通过 locator 搜索或分段读取；
- 不建设 SpillStore、DataBus、Reference Registry 或自动 Compactor；
- D1 carrier 不复制完整 diff、schema、benchmark 或 test log；
- 先删除重复数据和确定性噪声，再考虑 LLM 摘要；摘要若没有显著收缩，不应成为第二份活动表示。

### 3.3 Progressive Disclosure 需要同时控制说明文本和 action surface

上游 [`system-prompt`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/core/system-prompt/README.md) 明确指出 tool schema 在每次请求重复计费，限制工具会删除该 agent 的 schema 成本。其 [`tool-skill`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/skill/tool-skill/README.md) 只先暴露 skill 名称和短描述，正文按需加载，并避免将同一正文再注入一份。

这支持当前 R3：

- 保留真正 capability Skill 的 progressive disclosure；
- 继续消融 `Skill → Gate → reference → validator` 包装链；
- Skill 正文同一次调用只加载一次；
- 不把删除的 Skill 全文回填到固定 `AGENTS.md`；
- Brainstorming、grilling 与其他 Skill 一样是可替换实现，不获得特殊 Runtime 地位；
- D3 测量实际可见 tool schema、Skill descriptor 和已加载正文，而不是只数 Skill 文件。

上游也暴露了 progressive disclosure 的成本：catalog 仍随条目数增长，完整 Skill body 没有 size cap，catalog 变化可能整表替换。因此“按需加载”不是自动免检标签。

### 3.4 Reviewer 默认使用 fresh context，不继承完整 Main transcript

上游 [`subagent`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/subagent/subagent/README.md) 明确区分：spawn/out-of-process one-shot 不继承 parent conversation，fork 才继承已完成历史；`inheritsParentContext` 只描述对话可见性，不表示继承工具、服务或权限。

这直接固化 Reviewer Shadow 的输入：

```text
fresh one-shot child
  Requirement Agreement（canonical block/excerpt）
  + technical-only Review Brief
  + precise evidence refs
```

不传：

- 完整父对话；
- Main 的长推理或说服性摘要；
- 三文件；
- 另一个 Reviewer 的全文；
- 与 review focus 无关的 repo 或 workflow context。

Reviewer 只返回有界 verdict/findings；它不是新的任务 owner、状态源或持续运行 worker。

### 3.5 Action-space restriction 与 authority enforcement 必须分开

这是本轮最重要的安全修正。

上游 [`tools`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/core/tools/README.md) 的 per-agent restriction 会共同过滤已注册 inherited/global tools 的 presentation、lookup 与 dispatch，所以它不只是 UI 隐藏；但上游仍明确将其定义为 live visibility/composition，而不是完整 authority boundary，因为 scope-local registrations、保留 transport 与非工具通道并不由这一层完整覆盖。另一方面，上游 [`subagent delegated policy`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/subagent/subagent/README.md#delegated-policy) 只明确保证两个 in-process delegation paths 会固定父级显式 sandbox override，并把 approval 设为 `never`；out-of-process provider 仍需逐个核验自己的 enforcement。

因此本项目必须同时满足两层：

```text
Action-space layer
  只给 Reviewer 看 review 所需的 read/search/evidence 工具
  目的：减少 schema token、错误选择和无关行为

Authority layer
  由真实 sandbox / adapter / tool dispatcher 强制 read-only、no escalation
  目的：防止写入或权限扩大
```

只写“你是只读 Reviewer”、只隐藏写工具或只使用 persona，都不能宣称形成强制安全边界。

当前 Codex 子代理若无法在平台层强制限制写工具，Reviewer 可以用于 Shadow 观察，但必须标为 `advisory-only isolation`；不得因 prompt compliance 良好就晋升为具有强制只读保证的默认认证路径。正式激活前必须证明：

- repo write、external write、secret 和 approval escalation 在执行层不可达；
- capability mismatch fail loud，不静默退化成宽权限；
- Reviewer 不能直接调用用户问答通道，只能将 `REVIEW_INCOMPLETE` 或真实 owner question 返回 Main；
- denied capability 不能被后续环节重新放行。

### 3.6 PASS、自报和 snapshot 都不是结果证明

上游 [`testing.md`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/docs/testing.md) 要求重新执行命令或读取外部世界，不使用 agent 自己输出中的关键词证明成功。其两个 postmortem 分别记录了“178 个绿测试和 100% coverage 仍漏掉真实 Loader 回归”以及“刷新 snapshot 把 `UNKNOWN_TOOL` 接受成新预期”的失败：

- [ACP default export regression](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/docs/postmortem/0001-acp-default-export-drops-inject.md)
- [Snapshot accepted disabled tools](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/docs/postmortem/0002-js-expression-disabled-filesystem-tools.md)

这加强当前 C02/R5 与 Reviewer 设计：

- `TECHNICAL_PASS` 只表示 review scope 内没有发现未解决的 material objection；
- 它不证明实现正确、测试通过或可以交付；
- outcome 继续优先使用 deterministic acceptance、hidden oracle 和真实 artifact；
- snapshot、Markdown oracle、模板结构和模型自报不能单独证明收益；
- Reviewer Shadow-2 的 paired intervention 不能被 Shadow-1 评论质量替代。

### 3.7 Capability seam 只作为 optional extraction 检查，不建设插件内核

上游把一个 capability seam 分成 Definition、Provider、Consumer 三个角色。这对 R3.5 的价值不是引入 Cordis，而是防止 optional package 抽离后留下半套产品合同。

一个 optional capability 只有在以下关系闭合时才可抽离或保留：

```text
它提供什么能力？
谁真正实现？
谁在 Base / optional 路径消费？
不存在时 Base 是否还有 dangling route？
启用后如何验证真实入口？
```

这只是一次 asset ownership 检查，不增加 manifest、registry、plugin loader 或 Runtime detection state。

## 四、落到当前路线的具体改造

### 4.1 D1：短 carrier 不是缩小版数据库

D1 Arm B 固定增加以下实验约束：

1. 一个活动事实只出现一次；
2. raw evidence 留在权威来源，carrier 只放有界结论和 exact ref；
3. `Tried / Rejected` 只保存可能再次误走的 material path；
4. recovery trial 必须验证 Main 能通过 ref 找回必要证据，而不是只看 locator 存在；
5. Agreement、测试全文、聊天摘要和历史 diff 不得同时复制进 carrier；
6. 冻结 A0 和两臂工具面不因 DeepSeek 研究改变。

现有 D1 supplement 的“大验证结果 = conclusion + exact artifact pointer”继续作为主要场景，并增加一个 outcome：指针可解析、目标证据可被正确分段读取，且恢复后的判断与原结论一致。

不为此增加全局 context instrumentation。仍使用现有 read/visible-char/state-write/recovery proxy；工具输出 retention 若改变两臂共同环境，必须另做独立实验，不能混入 D1 归因。

### 4.2 R3：测 action surface，而不是把 Skill 全删或全留

R3 对每个 wrapper/capability Skill 记录：

```text
visible descriptor chars/tokens
loaded body chars/tokens
load count
duplicate load count
invocation precision
task outcome delta
```

工具侧在平台可观测时记录：

```text
visible tool count
tool schema chars/tokens
unused visible tools
wrong-tool / unavailable-tool calls
```

这些是实验字段，不进入 Starter Pack task state。若平台拿不到 schema token，只记可重复获得的 descriptor/schema chars，不制造伪精确。

### 4.3 R3.5：optional capability 必须完整闭合

Reviewer、Release、Structural Index、browser/document capability 的抽离必须同时处理：

- Base route/reference；
- capability implementation；
- model-visible description；
- activation entry；
- focused real-entry verification；
- absent-capability behavior。

能力不存在时，不新增复杂 detection/fallback state，也不能让 Base 指向不存在的路径。

### 4.4 Reviewer Shadow：隔离 Context，收窄能力，另行证明权限

现有冻结合同增加以下实现门槛，不改变权力模型：

- 默认 spawn/fresh context，不 fork 全历史；
- Requirement Agreement + technical delta + evidence refs 是唯一输入；
- Reviewer action surface 只包含 review 所需能力；
- Reviewer 不拥有直接用户通道；
- persona/tool visibility 不被当作 read-only 证明；
- Shadow 记录 write/escalation/user-channel attempt；
- 只有平台层 enforceable read-only 后，才可把“只读 Reviewer”作为激活保证；
- Reviewer PASS 继续不是 implementation correctness 或 delivery proof。

DeepSeek Harness 没有 Requirement Alignment + Specialist Plan Certification 的公开实证；其 [`goal-round-driver`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/goal/goal-round-driver/README.md) 与 [`tool-ralph`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/workflow/tool-ralph/README.md) 也明确把 independent evaluator 作为 deferred work，而不是现成保证。因此它只能支持这些实现边界，不能证明 Reviewer 本身有净收益。

### 4.5 R5：真实结果 oracle 优先于 assurance 自证明

随机制退役，保留测试的判断顺序为：

```text
业务/产品真实失败是否会被它捕获？
它是否走真实安装/执行/交付入口？
删除该机制后，测试是否仍保护一个存活合同？
它是否只是证明自己或同族文件存在？
```

本地只跑相称 focused checks；完整平台矩阵、package contract 和 source assurance 留给 CI。不能通过重复运行同一组 Harness smoke 给普通任务制造“更多证据”。

### 4.6 M26：只保留一个未来 Shadow 候选

上游 [`repeat-tool-reminder`](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/guard/repeat-tool-reminder/README.md) 使用内存态 exact-match，在第 3/5/8 次重复时给 advisory reminder，不阻断、不写持久状态。这个思路只有在 D1 后仍观察到 material repeated-tool loop 时，才可以作为 M26 的轻量对照：

```text
no loop governance
vs
one advisory reminder
```

它不能直接进入 Base。exact-match 绕过、正常轮询误报和缺少公开收益数据都构成 retirement evidence。

## 五、明确不吸收的内容

| 上游机制 | 不吸收原因 |
|---|---|
| Cordis / Everything is a Plugin | 会引入插件装载、配置、版本、事件和扩展点治理；当前没有独立失败证据 |
| append-only Session + SQLite/JSONL persistence + projection/cache | 会把三文件数据库换成更重的事件数据库与派生视图体系 |
| `model-visible → logged/reconstructable` 的完整 Runtime invariant | 单向原则有价值，但完整实现会新增日志协议、投影和迁移面；大量 log-only event 本来也不进入模型历史 |
| logged Plan Mode | 仍是持久 lifecycle，并要求人类批准技术计划；与当前 Agreement + bounded delegation 语义不合 |
| Goal/Todo/Workflow Engine/Ralph loop | 会重新引入状态机、轮次预算和执行治理 |
| continuable subagent/activation manager | Reviewer 只需稀有 one-shot；持久子代理会创造第二生命周期 |
| per-action one-shot Approval Runtime | 当前用户已定义窄 standing repo-local delegation；逐工具审批会恢复流程税 |
| 自建 Compaction/Spill/DataBus | 平台已有文件、artifact、检索和 native compaction；先用现有能力 |
| Code Mode / `run_code` Runtime | 不是当前 Starter Pack 独立 failure mode |
| 每 package invariant / 100% coverage / mandatory snapshot / Agent Note 体系 | 对上游大型 Runtime 有其理由，但会直接复制当前正在删除的治理递归 |

拒绝不是判断上游设计错误，而是判断它不适合当前 deletion-first 的产品边界。

## 六、实验判据与退出条件

| 候选 | 收益假设 | 主要成本 | 最小实验 | 退出条件 |
|---|---|---|---|---|
| 单一短 carrier | 减少重复上下文和状态写入 | 可能丢失恢复信息 | D1 paired recovery | recovery correction / repeated path 明显增加 |
| conclusion + ref | 降低大 evidence 的活动上下文 | 可能找不回关键中段 | 大验证结果 recovery supplement | ref 无法解析或恢复判断错误 |
| wrapper Skill ablation | 减少路由层和重复读取 | 可能损失 task-specific scaffold | D3 per-Skill A/B | 质量下降且无法用更小说明替代 |
| scoped reviewer input | 提高 finding precision、降低同源说服偏差 | 可能漏必要上下文 | Shadow-1 context variants | incomplete/false finding 明显增加 |
| reviewer action surface | 减少无关工具选择和 schema 成本 | 配置与 enforcement 成本 | Shadow tool/context variants | 无质量收益或 capability mismatch 频繁 |
| enforceable read-only reviewer | 防止 Reviewer 越权写入 | 平台能力/适配成本 | negative capability probes | 只能依赖 prompt compliance |
| lightweight repeat reminder | 降低真实重复失败循环 | 误报、额外 token | 只在 M26 问题仍存在时 Shadow | 无 material loop reduction |
| real-entry/world oracle | 减少 false green | 测试时间/维护成本 | 少量高价值 regression | 不能对应真实产品失败 |

## 七、当前最终路线

本轮研究已完成，下一工程产物仍是 D1 state-ablation experiment contract。DeepSeek 相关原则进入该 contract 的信息约束与恢复 oracle，但不增加第三实验臂、不修改冻结 A0、不提前接入 Reviewer。

随后按既定次序执行：

```text
D1
  one active representation
  bounded conclusion + exact ref
  reference recovery oracle

R3
  wrapper Skill ablation
  descriptor/body/action-surface measurement

R3.5
  optional capability closure

R5
  real-entry/world oracle
  self-referential assurance retirement

Minimal Harness baseline
  ↓
P1 Shadow
  ↓
Reviewer Shadow
  fresh context + narrow action surface
  + separately proven read-only enforcement
```

> 最终裁决：DeepSeek Harness 提供的是几条可靠的实现边界，不是本项目应复制的新架构。用它帮助我们删重复表示、外置大证据、缩小 action surface、隔离 Reviewer context，并把可见能力与真实权限分开；不引入其 Runtime、状态机或治理体系。
