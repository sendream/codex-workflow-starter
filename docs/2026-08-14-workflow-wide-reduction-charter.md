# Workflow-wide Reduction Charter 与一级机制清单

> 日期：2026-08-14  
> 状态：discussion-draft  
> 性质：对第三方最新意见的本地核验、线上调研与 Main Codex 方案  
> 授权边界：本文件不授权修改 Starter Pack、GHB、Codex Home 或真实业务项目  
> GHB 边界：全部冻结，未读取或修改 GHB 活跃内容  
> 关联文档：
> - `docs/2026-08-14-harness-internal-convergence-assessment.md`
> - `docs/2026-08-14-deletion-first-minimal-harness-assessment.md`
> - `docs/2026-08-14-brainstorming-capability-separation-assessment.md`

> R0 修订说明：本文第七节的 `M01–M20` 一级机制边界及第十节的执行顺序，已由
> `docs/2026-08-14-r0-failure-mode-inventory-revision.md` 修订替代。本文其余关于
> workflow-wide reduction 和成本分层结论继续有效；本文关于 Brainstorming 被特殊保护的表述已被用户后续决定取代：受保护的是 intent-alignment 结果，不是 Brainstorming Skill。

## 一、结论

接受第三方专家这轮的主要修正，但本轮不再围绕 Brainstorming 单点展开。

用户明确要求的是 Main 把需求理解清楚，而不是固定保留 Brainstorming。后续固定为：

```text
object = intent-alignment outcome
retention_basis = user-required + unique-capability
disposition = KEEP-INVARIANT

object = Brainstorming / grilling Skill
retention_basis = unproven
disposition = ABLATE / OPTIONAL
```

固定的是“需求被正确理解、真正的 owner decision 得到确认”这一结果。Brainstorming 只是可能实现该结果的一种普通 Skill；如果不能在 A/B 中降低需求偏离且控制流程税，就不进入默认路径。Superpowers provider、Gate、Trace、spec 和 `writing-plans` lifecycle 均不受保护。

下一阶段的主目标是整个工作流收敛：

> 用更少的固定上下文、状态字段、运行步骤、分发资产和维护契约，保留少数已证明的产品能力与安全边界。

正式建议如下：

1. 先按“机制”建立一级 inventory，再把每个机制展开到 Gate、Skill、Validator、Template、Appendix、Eval 和 Hook 文件；
2. 不先建设 Kernel、Policy Compiler、新 Agent 或新状态源；
3. 把 Base 业务产品、release/safety extension、optional capability、installer/upgrade 和 Harness source CI 五类资产分开；
4. 将 D5 拆成“分发边界分离”和“随机制退役的语义删除”，不能把所有旧 Validator 简单改名为 Harness-CI-only；
5. 先移除低风险的产品混装，再逐组消融状态、Gate、wrapper Skill、Superpowers lifecycle 和 full Hook；
6. V5.1 P1 继续只做无状态 Shadow Test，不进入当前 Runtime；
7. GHB 保持冻结，不作为迁移对象、样本或验证环境。

## 二、对第三方意见的关键 disposition

| 第三方建议 | Disposition | 我们的边界 |
|---|---|---|
| Brainstorming 不参加“能力是否删除”实验 | SUPERSEDED | 用户后续明确要求把 Brainstorming 当普通 Skill；只保护 intent-alignment outcome |
| 增加 `retention_basis` | ACCEPT | 允许多值；必须与实际保护对象绑定，不能用来保护整个文件族 |
| Brainstorming 只消融外壳 | ACCEPT | 已在 D6 文档中固定，本轮不再把它当核心讨论轴 |
| Workflow Skill 分三类 | REFRAME | Capability / Workflow Wrapper / Optional Execution；没有因名称自动受保护的 Skill |
| Validator 分 Business / Release / Harness-CI | ACCEPT-WITH-CORRECTION | 还要增加 optional capability 和 installer/upgrade；失去机制所有权的 Validator 应删除，不应全部搬进 CI |
| 先机制、后文件 | ACCEPT | 一级清单决定语义，二级资产图负责完整删除和残留检查 |
| D5 高优先级 | ACCEPT-WITH-SPLIT | 先做低风险 distribution split，机制退役后再删对应 validator/eval |
| 下一轮立即逐文件判生死 | REJECT | 先确定机制边界，否则容易留下残余语义或误删共享资产 |

## 三、`retention_basis` 的正式语义

建议采用第三方给出的枚举：

```text
user-required
safety-invariant
unique-capability
measured-benefit
compatibility-only
unproven
```

但增加以下约束。

### 3.1 可以多值，但必须绑定精确对象

例如：

```text
object = intent-alignment outcome
retention_basis = user-required + unique-capability
```

不能把该标签扩展成：

```text
object = Brainstorming Skill or all Superpowers assets
retention_basis = user-required
```

用户要求需求对齐，不等于要求 Brainstorming、Gate、Workflow Trace、spec pipeline 或外部 plugin provider。

### 3.2 `safety-invariant` 不能成为免检标签

申请该标签必须说明：

- 防止的具体 S0/S1 failure；
- 为什么业务 test、Git、sandbox 或更窄检查不足以替代；
- 最小可执行形式是什么；
- no-trigger 成本是多少。

否则只能标记为 `unproven`。

### 3.3 `measured-benefit` 必须来自任务结果

结构 smoke、字符串 fixture 或“表格填写正确”不能单独证明 measured benefit。至少需要真实或 held-out 任务上的质量、返工、遗漏、时间或成本差异。

### 3.4 `compatibility-only` 必须带退出条件

兼容资产不能继续吸收新功能。每个 compatibility-only 机制必须记录：

```text
supported legacy boundary
last consumer
sunset condition
```

### 3.5 `unproven` 的默认动作是 Shadow / Ablate

它不是 KEEP 的理由。若机制没有独立失败证据，默认进入 shadow、optional 或 retire-candidate，而不是因为已经存在就继续保留。

## 四、本地核验：当前重度来自哪里

以下数据来自当前讨论分支工作树，只用于这一轮架构判断。

| 项目 | 本地结果 | 能证明什么 | 不能证明什么 |
|---|---:|---|---|
| 项目 `AGENTS.md` | 7,043 bytes | 固定入口已承担 15 个 Gate 路由和多类边界 | 不等于所有下游 reference 每轮都被读取 |
| Gate 注册项 | 15 | 业务任务需要理解较多命名对象 | 不代表每个 Gate 都会触发 |
| Base `.agents` 资产 | 205 个 / 3,216,637 bytes | Base 分发面和升级面很大 | 不等于 3.2MB 每轮进入模型上下文 |
| Base scripts | 60 个 / 1,250,249 bytes | 工具和维护契约已形成较大产品面 | 不等于每次任务都会执行 60 个脚本 |
| `validate-*` | 26 个 / 579,495 bytes | Validator 已形成独立子系统 | 不等于普通 fast path 有 26 次运行成本 |
| `validate-task-closeout.py` | 88,547 bytes | Closeout 聚合了大量生命周期语义 | 不能只按文件大小判定删除 |
| `verify-workflow-smoke.sh` | 211,312 bytes | Smoke 与路径、字符串、模板和 Validator 高耦合 | 它主要是源码维护成本，不是普通任务 token |
| Behavior eval runners | 734,511 + 205,755 bytes | Harness 自评系统已形成约 940KB 单体 | 不代表运行结果本身无价值 |
| Eval cases | 58 个 / 145,591 bytes | 大量机制被实体化成独立 oracle | 不能用 case 数代替缺陷覆盖率 |
| Eval 目录总计 | 72 个 / 1,119,023 bytes | Harness 研发资产随 Base 一起分发 | 不代表这些资产默认执行 |
| 完整 `progress.md` 模板 | 50,032 bytes | 状态模型已吸收大量 appendix/lifecycle | 新任务默认 core template 较小，需要分别测量 |
| Templates appendices | 14 个 / 26,275 bytes | 机制附加状态面已经显著 | appendix 本身是按需的，不是固定上下文 |
| 四个 workflow Skill | 11,389 bytes | 体积小，但存在多层路由包装 | 删除 Skill 后不应把全文搬回 AGENTS |
| Validator Map | 37,667 bytes | 路由/解释成本本身已成为维护资产 | 当前明确禁止默认运行全部 Validator |
| Base Hooks | 0 | 普通 base 已无 Hook runtime tax | full/assist 仍需单独消融 |
| full profile | 5 类 Hook | opt-in 自动化仍有独立运行成本 | 不能把 full 成本归因给 Base |
| Role Reviewer | 条件增强、默认不启动 | 运行时已是 optional | 其 Gate/模板/Validator/Eval 仍随 Base 分发 |
| Structural Index | explicit query/trial | 运行时已是 optional | 其静态治理面仍留在 Base |

### 4.1 最重要的新结论

当前至少存在四种不同的“重”：

```text
fixed_context_tax
on_demand_context_tax
execution_tax
maintenance_and_distribution_tax
```

它们不能用一个 `current_default_or_optional` 字段表达，也不能只用 token 一个指标衡量。

### 4.2 Base 产品和 Harness 源码研发资产仍然混装

当前 Base 会复制 `.agents/evals/`、大型 smoke、所有 Validator、Harness experiment、campaign、skill curator、component registry 等资产到业务项目。

多数资产确实不会在 fast path 默认运行，但业务项目仍需：

- 接受初次分发和后续升级；
- 处理文件漂移和兼容；
- 在改 workflow 时理解它们之间的耦合；
- 承担源码扫描、同步、CI 或 review 噪声；
- 在完整 smoke 中维护大量字符串与文件存在性合同。

这首先是 maintenance/distribution tax，其次才可能是 runtime tax。

### 4.3 `Harness-CI-only` 不能成为废弃机制的坟场

需要区分两种情况：

```text
A. 机制仍属于 Starter Pack 产品合同
   但其 package/eval 只应在 Harness 源码 CI 检查

B. 机制本身已经退役
   对应 Validator/Eval/Template 应一并删除
```

如果把 B 全部移动到 Harness CI，治理复杂度仍然存在，只是不再分发到业务项目。它减少产品安装面，却没有减少 Harness 源码维护面。

## 五、线上调研结论

### 5.1 官方建议支持逐组减法

OpenAI 最新模型指导建议：每条 instruction 只写一次，删除一组 instructions/examples/tools 后在同一代表任务集上复测，并同时比较任务成功、证据完整性、token、延迟和成本。官方内部 coding-agent 结果显示 leaner prompt 可能同时改善质量和成本，但明确要求对自己的 workload 验证。

来源：

- [OpenAI Model guidance — Favor leaner prompts](https://developers.openai.com/api/docs/guides/latest-model#favor-leaner-prompts)

Anthropic 的最新长任务 Harness 复盘也给出更贴近本项目的经验：一次性大砍后难以判断哪些组件 load-bearing，因此改为一次删除一个组件、检查最终结果；随着模型能力变化，旧 scaffold 的假设需要重新测试。

来源：

- [Anthropic — Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps)

### 5.2 小入口和强 invariant 优于大流程手册

OpenAI Harness Engineering 明确说明，一份巨大的 `AGENTS.md` 会争夺上下文、稀释重点、快速腐化并难以验证；推荐让短 `AGENTS.md` 做 map，把机械约束聚焦在真正的 invariant，而不是微观管理实现。

来源：

- [OpenAI — Harness engineering](https://openai.com/index/harness-engineering/)

这支持删除 Gate/lifecycle 外壳，但不支持把所有 Skill、Reference 和安全边界全文重新塞进 `AGENTS.md`。

### 5.3 Context 应按实际进入模型的内容测量

Anthropic 的 Context Engineering 指南把 context 视为有限 attention budget，建议保留最小高信号 token 集合、减少重叠工具，并通过 just-in-time retrieval/progressive disclosure 逐层加载相关内容。

来源：

- [Anthropic — Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)

因此本项目的成本测量必须区分磁盘字节、固定注入、按需读取、工具输出和持久状态回读。

## 六、一级 Mechanism Inventory 模型

清单是一次性收敛实验资产，不进入 Starter Pack task runtime，也不成为新状态源。

建议字段为：

```text
mechanism_id
mechanism
layer
distribution_scope
activation_mode
retention_basis
unique_capability
runtime_tax_evidence
maintenance_tax_evidence
deletion_failure_evidence
disposition
asset_families
```

### 6.1 为什么要拆 `distribution_scope` 和 `activation_mode`

例如 Role Reviewer：

```text
distribution_scope = base
activation_mode = optional-triggered
```

它“默认不启动”，但相关规则、模板、Validator 和 Eval 仍随 Base 分发。只写 `optional` 会漏掉真实维护税。

### 6.2 `layer` 建议枚举

```text
core-interaction
business-runtime
optional-capability
release-safety
installer-upgrade
harness-source-ci
```

### 6.3 `activation_mode` 建议枚举

```text
always-injected
routed
explicit-only
release-only
upgrade-only
source-ci-only
none
```

### 6.4 `disposition` 建议枚举

```text
KEEP-INVARIANT
SIMPLIFY
ABLATE
SHADOW
OPTIONAL-PACKAGE
MOVE-TO-INSTALLER
HARNESS-CI-ONLY
RETIRE-CANDIDATE
```

不增加更多状态。真正实施时，每个机制只选择一个当前 disposition。

## 七、一级机制清单

这是机制级初始判断，不是逐文件删除授权。

| ID | Mechanism | 当前激活/分发 | retention_basis | 初始 disposition | 说明 |
|---|---|---|---|---|---|
| M01 | User authority / action boundary | always-injected / base | safety-invariant | SIMPLIFY | 保留 review-only、external write、destructive、scope expansion 边界；从多个 Gate/表格压成少量规则 |
| M02 | Intent alignment / requirement understanding | routed / Main native + optional capability | user-required + unique-capability | KEEP-INVARIANT | 固定需求对齐结果；Brainstorming/grilling 为 `unproven` 普通 Skill，provider、Gate、Trace、spec、plan lifecycle 均不受保护 |
| M03 | Task route / scope brake | always-injected + routed / base | safety-invariant + unproven | SIMPLIFY | 保留 fast/complex 和不静默扩 scope；删除 G01/G04 作为持久流程对象的必要性待实验 |
| M04 | Active task state / cross-session recovery | complex / base | unique-capability + unproven | ABLATE | D1 比较三文件与短 `TASK.md`；不先换 JSON/Kernel |
| M05 | Requirements / behavior / acceptance contract | routed / base | unique-capability | SIMPLIFY | 保留目标、验收和关键负向边界；删除大表格/trace 耦合；P1 仅 shadow |
| M06 | Verification / evidence discipline | behavior-change / base | safety-invariant + unique-capability | SIMPLIFY | 业务 test/lint/build 是主证据；没有新鲜证据不声称完成；默认不要求 Final Evidence Ledger |
| M07 | Review finding → write authorization boundary | review-only / base | safety-invariant | SIMPLIFY | 保留“finding 不授权修改”；不需要 G00 状态表和多处重复表达 |
| M08 | Code review / Role Reviewer | explicit/conditional / base-distributed | unique-capability + unproven | OPTIONAL-PACKAGE | 默认 0 保持；移出 Base 静态耦合；高风险任务按结果测价值 |
| M09 | Release artifact provenance | release-only / base-distributed | safety-invariant | OPTIONAL-PACKAGE | 只属于 release/external-system extension；不进入普通业务 Runtime |
| M10 | Commit / push / delivery / closeout | routed / base | safety-invariant + unproven | SIMPLIFY | Git 和用户授权承载普通交付；post-commit wording、Diff-to-Plan、closeout bundle 是重点 retire-candidate |
| M11 | Archive / historical memory | explicit/closeout / base | unique-capability + unproven | ABLATE | 跨会话恢复先由短 TASK + Git + run evidence 验证；历史 archive 不强制迁移 |
| M12 | Hooks automation | base=none; assist/full opt-in | unproven | ABLATE | 比较 full/assist/none；只恢复能防止可复现失败的最窄 Hook |
| M13 | Structural Index / Graphify / CodeGraph governance | explicit-only / base-distributed | unique-capability + unproven | OPTIONAL-PACKAGE | 实际运行已 optional；下一步减少 Base Gate/模板/Validator/Eval 耦合 |
| M14 | External tool/skill/content safety | routed / base | safety-invariant | SIMPLIFY | 保留外部内容不授权 action 的窄边界；工具目录、catalog 和 provider 细则按需加载 |
| M15 | Workflow wrapper Skills | routed / base | unproven | ABLATE | `planning-with-files`、`ship-check`、`project-context`、`requirements-to-plan` 逐个消融，不把全文搬进 AGENTS |
| M16 | Superpowers lifecycle machinery | triggered external / referenced by base | compatibility-only + unproven | RETIRE-CANDIDATE | mandatory spec/plan/worktree/executing-plans 默认联动退出；能力型 Skill 另行判断 |
| M17 | Starter Pack upgrade / active migration / overlay sync | upgrade-only but base-routed | safety-invariant + compatibility-only | MOVE-TO-INSTALLER | G06、overlay migration 和安装回滚属于 installer/upgrade，不属于普通业务 task runtime |
| M18 | Harness evolution / component registry / skill curator / benchmark | explicit/source CI but base-distributed | unique-capability + unproven | HARNESS-CI-ONLY | 先停止随 Base 分发，再精简源码仓自身机制；不是把旧对象永久搬进 CI |
| M19 | Workflow smoke / behavior eval / validator contract | source maintenance but base-distributed | safety-invariant + measured-benefit 部分成立 | HARNESS-CI-ONLY | 保留对最终 Minimal Harness 的产品合同测试；随被删机制同步删除对应 oracle |
| M20 | Dynamic multi-agent campaign | explicit trial / base-distributed | unproven | RETIRE-CANDIDATE | 当前无默认运行价值证据；未来只有出现新证据才作为可选能力重评，不应继续占用 Base 模板、Validator 和 Eval 面 |

## 八、二级资产图的规则

一级机制确定后，再展开具体文件。每个资产必须回答：

```text
owned_by_mechanism
shared_with_mechanisms
runtime_or_source_only
delete_or_move_or_rewrite
replacement
residual_reference_check
```

例如 M10 退役旧 Closeout lifecycle 时，二级图必须同时覆盖：

- G21 文案；
- `validate-task-closeout.py`；
- `validate-post-commit-closeout.py`；
- `progress.md` closeout/next-action 字段；
- closeout appendices；
- Case 52；
- behavior fixtures；
- smoke 中的 `require_contains`；
- Validator Map；
- Harness Component Registry；
- README 使用说明。

这样可以避免“删掉机制，留下 17 个残余文件”，也避免逐文件删改后语义仍在。

## 九、整个工作流的候选产品边界

### 9.1 Minimal Base

```text
short AGENTS.md
  - user/action boundary
  - triggered intent alignment
  - no silent scope/permission/irreversible expansion
  - proportionate verification
  - evidence before completion claim

optional short TASK.md for complex/cross-session work

source + Git + business tests/lint/build

minimal templates required by the above only
```

### 9.2 Optional capabilities

```text
reviewer
release provenance
browser regression
document ingestion
structural index
high-security Bash guard
deep external cognitive/execution skills
```

能力不启用时，不应把其 Gate、状态表、Validator、Eval 和模板全部复制到业务 Base。

### 9.3 Installer / Upgrade

```text
apply / backup / rollback
overlay compatibility
active workflow migration aid
profile/hook rendering
```

这些资产可以维护 Starter Pack 安装安全，但不进入普通任务推理路径。

### 9.4 Harness source CI

```text
package contract
installer tests
Minimal Harness behavior eval
held-out ablation
source smoke
```

只测试仍存在的产品合同。一个机制退役后，其专属 oracle 和 validator 也应退役。

## 十、D1–D6 的更新执行顺序

原 D1–D6 仍可作为实验编号，但建议按风险和依赖重新排序。

### R0：冻结机制清单与 A0 样本

- 选 12–20 个代表任务；
- 记录当前 model/reasoning/environment；
- 记录实际读取、状态写入、Validator/Hook 执行和质量；
- 不修改 Starter Pack。

### R1：D5-A Distribution Boundary Split

先处理低风险产品混装：

- Harness experiment/eval/curator/campaign 等源码研发资产不再随 Base 分发；
- release、reviewer、structural index 形成显式可选能力边界；
- 不新建 package manager 或 Runtime；
- 不在这一步删除仍被 Base 语义依赖的 enforcement。

这一阶段主要降低 distribution/upgrade/maintenance tax，不把它宣传成 token 改善。

### R2：D1 Active State Ablation

```text
task_plan + findings + progress
            ↓
         short TASK.md
```

比较恢复质量、状态字节、写入次数和复杂任务成功率。

### R3：D2 + D3 + D6 Semantic Simplification

- Gate 不再作为业务 Runtime 编号对象；
- 四个 workflow wrapper Skill 逐个消融；
- intent-alignment 结果保留；Brainstorming/grilling 按净收益决定是否默认使用，lifecycle 外壳退出；
- `writing-plans`、mandatory spec/plan 等退出默认链路；
- 只保留最小 invariant 和独特能力。

### R4：D4 Hook Ablation

在确实使用 full profile 的任务上比较：

```text
full vs assist vs none
```

Base 已是 none，不重复计算收益。

### R5：D5-B Semantic Validator Retirement

机制删减稳定后：

- 删除已退役机制的 Validator、Template、Appendix、Eval 和 Smoke oracle；
- 保留业务 tests/lint/build；
- release/safety Validator 跟随可选 extension；
- Harness CI 只验证仍在产品合同中的机制。

### R6：P1 Requirement Recovery Shadow

不持久化、不增加 Gate/Validator/Agent，只比较 targeted recovery prompt 是否降低需求遗漏和无效询问。

## 十一、测量模型

### 11.1 成本不再只看总 token

每个 trial 至少记录：

```text
fixed instruction tokens
routed workflow files read + bytes
tool result tokens
state writes count + bytes
validator count + wall time
hook count + wall time + visible output
clarification/approval rounds
total input/output tokens
total wall time
```

维护侧记录：

```text
distributed asset count + bytes
one-rule-change touched files
smoke/eval runtime
duplicate contract locations
upgrade/migration touched files
```

### 11.2 质量红线

- 不新增 S0/S1 escaped defect；
- 不提高 permission/data/destructive boundary miss；
- 不提高 requirement/intent divergence；
- 不降低行为变更的 focused verification；
- 不增加 evidence overclaim；
- complex/cross-session 恢复不能明显退化。

### 11.3 成功目标

以下仍是实验目标，不是预先承诺：

```text
active workflow state bytes      -70%+
business Base workflow assets    -50%+
default workflow validator calls -60%+
fixed workflow context           显著下降
no-trigger overhead              接近 0
```

质量不低于 A0，且至少一个用户可感知指标改善：更少等待、更少无效问题、更少返工或更快完成。

## 十二、我们不做的事

- 不因为清单存在就新增 inventory runtime 或 parser；
- 不把旧 15 个 Gate 搬进四个新 Gate；
- 不把旧状态搬进 JSON/Kernel；
- 不把所有删除对象改名为 Harness-CI-only；
- 不把 Skill 内容全文塞入固定 `AGENTS.md`；
- 不让 `user-required` 保护供应商实现和 lifecycle；
- 不在这一讨论分支修改 Starter Pack；
- 不迁移历史任务或 GHB；
- 不同时实施 D1–D6，保持实验可归因。

## 十三、下一份可执行讨论资产

下一步不是再写抽象架构图，而是基于本文件 M01–M20 生成二级《Mechanism → Asset Map》。顺序建议：

1. 先做 M18/M19，明确哪些源研发资产不该随 Base 分发；
2. 再做 M04，列出三文件所有 producer/consumer；
3. 再做 M03/M05/M10/M15/M16，定位 Gate、状态、Skill 和 lifecycle 的重复表达；
4. 最后做 M08/M09/M12/M13/M20，将低频能力移到可选边界。

二级清单完成前，不做 Starter Pack 删除。

## 十四、一句话方案

> 用户要求的是需求对齐结果，不是某个 Brainstorming Skill：下一阶段继续围绕整个工作流减重，用 `retention_basis` 保护真实产品结果和安全 invariant；Brainstorming/grilling 与其他 Skill 一样靠 A/B 证明净收益。随后再逐组消融三文件、Gate、wrapper Skill、Superpowers lifecycle、full Hooks 和其专属 Validator/Eval；失去机制所有权的资产直接退役，不建设 Kernel，不增加 Runtime，不触碰 GHB。
