# R0 Failure-mode Inventory 修订与双基线方案

> 日期：2026-08-14  
> 状态：R0-v2 frozen（最终编辑条件已落实）  
> 性质：对第三方最新评审的本地核验、线上调研与 Main Codex 修订意见  
> 授权边界：只更新讨论文档，不授权修改 Starter Pack、GHB、Codex Home 或真实业务项目  
> GHB 边界：全部冻结，未读取、迁移或修改任何 GHB 活跃内容  
> 替代范围：修订替代 `2026-08-14-workflow-wide-reduction-charter.md` 第七节 `M01–M20` 和第十节执行顺序
> External implementation reference: `docs/2026-08-15-deepseek-harness-integration-assessment.md`

## 一、结论

第三方这轮评审成立。原 `M01–M20` 的主要问题不是数量不够漂亮，而是若干条目把不同 failure mode 绑在同一个消融单元里。直接冻结会污染后续归因，也会让真正窄的安全边界替一整套治理 machinery 获得豁免。两项最终编辑条件落实后，本文件正式冻结 R0-v2 边界。

本轮建议正式采用：

```text
R0-v2
├── 26 个临时 mechanism / ablation unit
│   ├── failure-mode owner
│   └── implementation / scaffolding carrier
├── 2 个 source/distribution assurance cluster
├── safety-invariant 只保护窄 S0/S1 边界
├── 新增 quality-invariant，保护正确性承诺而非流程实现
└── R1 拆成 R1-A / R1-B；A0' 仅在 R1-A 有 material change 时建立
```

这 26 个对象只服务实验归因，不进入业务 Runtime，不要求产品最终保留 26 个概念。其中多数对象拥有独立 failure mode；M17、M21、M22 等实现型对象只是独立 ablation unit，用于测量 scaffold 本身的收益与成本。它们不得凭自身存在获得 retention，必须由所服务的产品 failure mode 或 measured benefit 证明价值。最终目标仍是把产品面压缩到少数 invariant、一个按需任务载体、业务验证和少量可选能力。

本轮有一个重要保留意见：

> `verify-workflow-smoke.sh` 虽然体积大、维护税高，但当前同时承担 source self-check、package contract、full profile 和大量路径/字符串合同。它不能因为看起来像源码 CI 就在 R1-A 被直接移出或删除；应先拆清 ownership，再在 R5 随产品语义退役，或先分成窄 package preflight 与 source-only oracle。

## 二、对第三方 Finding 的 disposition

| 第三方建议 | Disposition | 修订结果 |
|---|---|---|
| M07 合并回 M01 | ACCEPT | Review finding 不授权 write 是 User/action authority 的一个具体情形，不再单列一级机制 |
| M03 拆 Route / Scope | ACCEPT | 分成 M03 Task Routing 与 M04 Scope Discipline |
| M05 拆 Requirement/Acceptance 与 Behavior | ACCEPT | 分成 M06 与 M07；分别消融，避免 Behavior 表格借 Requirement 必要性续命 |
| M06 拆 Verification 与 Claim Integrity | ACCEPT | 分成 M08 与 M09；验证执行和完成声明不是同一 failure mode |
| M08 拆 Code Review / Role Reviewer | ACCEPT | 分成 M10 与 M11；普通质量检查不与高风险 reviewer orchestration 绑包 |
| M10 拆 Delivery Hygiene / Closeout | ACCEPT | 分成 M13 与 M14；只让 secrets/runtime/user-owned-state 泄漏获得 safety 保护 |
| M14 拆 Untrusted Content / Capability Intake | ACCEPT | 分成 M19 与 M20；内容不能授权 action 是安全边界，catalog/provider 管理不是 |
| M17 拆 Package/Installer / Active Migration | ACCEPT | 分成 M23、M24、M25；安装写安全与三文件兼容迁移分开 |
| M18/M19 改为 cluster | ACCEPT | 改成 C01 Source evolution/research 与 C02 Assurance toolchain，不伪装成单一 failure mode |
| M20 并入 Reviewer extension | ACCEPT | Dynamic campaign 降为 M11 的 orchestration 子项；若 reviewer 退役则同步退役 |
| 增加 Package/Distribution Composition | ACCEPT | 新增 M23，作为 R1-A 的 owner，不进入业务 task runtime |
| Archive 与 Durable Knowledge 分开 | ACCEPT | 新增 M15/M16；任务历史和避免重复踩坑是不同能力 |
| 增加 Execution Loop Governance | ACCEPT | 新增 M26，并预置为 RETIRE-CANDIDATE，确保它能被完整判退而不是成为残留 |
| 大幅收紧 safety-invariant | ACCEPT | 只保留 authority、untrusted content、用户状态写安全、secret/runtime 泄漏等窄边界 |
| R1 拆 R1-A / R1-B | ACCEPT-WITH-BOUNDARY | R1-A 只处理明确 source-CI/research 分发；Reviewer/Release/Structural Index 在 R3.5 抽包 |
| R1-A 先移完整 smoke | REJECT-FOR-NOW | 完整 smoke 有共享 package/runtime consumer，必须先做 ownership split |

## 三、本地核验

### 3.1 Gate 定义支持这些拆分

当前 `starter-pack/project/.agents/references/workflow/gate-cards.md` 已经分别给出独立 failure mode：

- G00：review-only finding 被静默升级为 write authorization；
- G01：fast task 支付 complex tax，或 risky task 绕过路由；
- G04：局部修改无界扩大为 refactor；
- G06：workflow 更新后继续使用冲突或过期的 active task state；
- G09：只验证 happy path，遗漏 permission、negative、boundary 或 failure behavior；
- G10：没有 replayable evidence 或 waiver 却声称 PASS；
- G16：Role Reviewer 被错误启动、跳过或越权；
- G19：行为变更未经相称质量检查进入 handoff；
- G20：overlay、secret、runtime data 或 generated noise 泄漏到交付；
- G21：lifecycle、handoff、evidence 和 next action 不一致；
- G22：外部 skill/tool/content 文本静默获得权限、网络、写入或 workflow authority。

因此以下组合不能作为同一个消融单元：

```text
Task Route != Scope Brake
Verification != Completion Claim
Code Review != Role Reviewer
Delivery Boundary != Closeout Consistency
Untrusted Content != Capability Catalog
Installer Write Safety != Active-state Migration
```

### 3.2 Durable Knowledge 是独立能力

仓库中已经存在：

- `project-context/SKILL.md` 对 known-bad path 的检查；
- `common-pitfalls.md`、`project-conventions.md`；
- Known-Bad Path Guard、Environment Debt Gate；
- `validate-knowledge-promotion.py`；
- Knowledge Promotion / Environment Debt 模板和 smoke assertions。

这些对象不是为了保存“某次任务发生过什么”，而是为了让后续任务避免重复进入已验证的坏路径。它们不能与 `.agents/tasks/` 历史归档一起删除，但其 promotion 表格、validator 和 lifecycle 是否必要仍需消融。

M16 保留的是结论型知识：稳定项目事实、可复现的 known-bad path、长期约束、已验证 workaround 与仍有效的架构决定。临时任务状态、原始代码 diff、整段执行历史和未经证据支持的猜测不得借 Durable Knowledge 跨任务存活；这一边界先作为消融判据，不新增 promotion schema。

### 3.3 Execution Loop Governance 确实存在且此前无 owner

仓库实际包含：

- `validate-execution-loop-health.py`；
- Failure Loop Guard；
- Execution Loop Health；
- Bounded Next-Step Loop；
- Pattern Escalation；
- 对应 `progress.md` 字段、README 说明、fixture 和 smoke assertions。

若 inventory 不显式拥有这一族，三文件退役后很容易留下无人负责的 validator/template/oracle。因此新增 M26 的目的不是保留它，而是让它能够被完整消融。

### 3.4 Package / Distribution Composition 必须有 owner

`starter-pack/scripts/apply-starter-pack.sh` 当前先复制整个 `starter-pack/project/`，再叠加 profile。它同时实现备份、冲突保护和回滚。

这说明两个 failure mode 必须分开：

```text
Package composition failure
→ source-CI / research 资产错误分发，或必要 runtime 资产被抽走

Installer write-safety failure
→ 覆盖、损坏或无法恢复用户已有文件
```

前者由 M23 拥有，后者由 M24 拥有。

### 3.5 R1-A 的明确候选与禁止项

本地引用检查显示，以下大型资产主要由源码合同或研究流程消费，可优先进入 R1-A ownership graph：

```text
.agents/evals/*
run_behavior_evals.py
run_harness_modularization_evals.py
harness-benchmark-report.py
held-out-manifest-report.py
live-eval-profile-report.py
skill-curator-report.py
validate-harness-experiment.py
validate-skill-curator-report.py
workflow-value-report.py
```

这是一份候选清单，不是立即删除授权。移动前仍要确认没有被安装后 Runtime、skill descriptor 或默认 instruction 引用。

当前禁止在 R1-A 顺手抽离：

```text
Role Reviewer
Release Provenance
Structural Index / Graphify / CodeGraph
browser/document optional capabilities
完整 verify-workflow-smoke.sh
仍被 Base AGENTS / Skill / runtime script 直接引用的资产
```

原因是 Base `AGENTS.md` 仍硬编码 G14、G16、G18 等路由。现在抽包只能产生 dangling reference、增加 capability detection/fallback，或被迫同步修改语义，都会污染 D1 归因。

完整 smoke 也不是“明显 source-only”：它被 source self-check、full profile README 和 package-contract 路径消费，并含大量路径/字符串合同。R1-A 可以先记录它的 ownership；实际拆分或删除放到 R5。

## 四、线上调研结论

### 4.1 逐组删除和双基线比一次性重构更可归因

OpenAI 最新模型指导建议用代表任务做 benchmark，一次删除一组 instructions/examples/tools，再运行同一组 eval，并同时看质量、token、延迟和成本。它也明确指出 lean prompts 可能改善质量与成本，但必须在自己的 workload 上验证。

来源：

- [OpenAI Model guidance — benchmark and favor leaner prompts](https://developers.openai.com/api/docs/guides/latest-model)

OpenAI 的 evaluation best practices 进一步建议：数据集应反映真实分布；先定义 objective、dataset 和 metrics，再 run/compare；workflow 中的模型交互可以隔离评估，并持续结合人工反馈。

来源：

- [OpenAI — Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)

Anthropic 对长任务 Harness 的复盘提供了直接反例：完整 Harness 变得 bulky、slow、expensive；但一次大幅简化又无法知道哪个组件 load-bearing，因此最终改成一次移除一个 component 并重新评估。

来源：

- [Anthropic — Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps)

这些资料支持：

```text
A0  原始分发基线
 ↓  R1-A ownership / optional source-distribution split
A0' = A0（无 material change）
或 A0' = distribution-clean baseline（有 material change）
 ↓  单独做 D1
A0' + D1
```

而不支持把 R1-A、D1、optional capability 抽包和 Gate 重写混成一个“大版本优化”。

### 4.2 磁盘体积仍不能替代真实 context/execution 测量

Anthropic 的 context engineering 指南强调保留最小高信号 context，并使用 just-in-time retrieval / progressive disclosure。它支持减少重复和无关上下文，但不支持仅凭仓库文件体积推断每轮 token 成本。

来源：

- [Anthropic — Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)

R1-A 主要优化 distribution、upgrade、repo-noise 和 maintenance tax。若没有记录实际读取与工具调用，不能把它宣传成 token 改善。

## 五、`retention_basis` 修订

原 Charter 的六类继续保留：

```text
user-required
safety-invariant
unique-capability
measured-benefit
compatibility-only
unproven
```

本轮建议增加一个只用于 inventory 的类别：

```text
quality-invariant
```

### 5.1 为什么需要 `quality-invariant`

如果不增加这一类，会出现两个坏选择：

```text
“没有新鲜证据不得声称 PASS”
→ 被错误标成 safety-invariant

或

→ 被标成 unproven，仿佛连这个产品承诺本身都尚未决定
```

`quality-invariant` 只保护直接面向正确性和诚实完成声明的最小规则，例如：

```text
行为改变应做相称验证。
没有新鲜证据不得声称已经通过。
```

它不保护以下实现：

```text
Final Evidence Ledger
Workflow Trace
waiver table
traceability matrix
固定 validator bundle
closeout schema
```

要使用该标签，必须同时满足：

1. 规则直接约束交付正确性或完成声明，而不是约束流程形式；
2. 最小形式可以用一两句话表达；
3. 只在相关任务触发，no-trigger 成本接近零；
4. 当前 machinery 仍可被替换、消融或删除。

这避免 `safety-invariant` 膨胀，也避免把正确性承诺和某套 Markdown/Validator 实现绑定。

## 六、R0-v2 一级机制清单

这是实验 inventory，不是 Starter Pack schema，也不是新的 Runtime 状态。表中既包含 failure-mode owner，也包含为可归因消融而暂时单列的 implementation/scaffolding carrier；不新增 `object_kind` 字段。

对 M17/M21/M22 等 carrier，合法的 deletion evidence 必须是：移除该 carrier 后，某个真实产品 failure 明显增加，且手动方式或更轻实现不能替代。`没有 Hook/Skill/lifecycle` 本身不构成失败证据。

| ID | Mechanism | 当前激活/分发 | retention_basis | 初始 disposition | 最小保护对象 / 实验方向 |
|---|---|---|---|---|---|
| M01 | User / action authority | always-injected / base | safety-invariant | SIMPLIFY | 合并旧 M07；只保留 review-only、external write、deploy、destructive action 等授权边界，不把普通 scope drift 塞进 safety |
| M02 | Intent alignment / requirement understanding | triggered / Main native + optional capability | user-required + unique-capability | KEEP-INVARIANT | 保留需求理解、必要澄清和正确 owner decision；Brainstorming/grilling 只是 `unproven` 普通 Skill，是否默认使用由 A/B 决定 |
| M03 | Task routing | always-injected + routed / base | unproven | ABLATE | 测 fast/complex 路由是否真实改善质量/成本；不再借 safety 留存 |
| M04 | Scope discipline | routed / base | unproven | ABLATE | 测不静默扩大普通 scope 的价值；权限/外部写/不可逆扩大由 M01 接管 |
| M05 | Active task state / cross-session recovery | complex / base | unique-capability + unproven | ABLATE | D1：三文件与短 `TASK.md` 对照；不先换 JSON/Kernel |
| M06 | Requirement / acceptance alignment | routed / base | unique-capability | SIMPLIFY | 保留 Goal、Non-goals、关键 acceptance 和 human decision；P1 只 shadow |
| M07 | Behavior contract | behavior-change / base | unique-capability + unproven | ABLATE | 单独验证 scenario/negative/boundary scaffold 是否降低 escaped behavior defect |
| M08 | Verification execution | behavior-change / base | quality-invariant | SIMPLIFY | 保留相称验证；业务 tests/lint/typecheck/build 为主，不保护 Verification Matrix machinery |
| M09 | Completion claim integrity | completion / base | quality-invariant | SIMPLIFY | 没有新鲜证据不声称 PASS；不默认保留 Final Evidence Ledger/waiver/trace 表 |
| M10 | Code review | behavior-change / base | unproven | ABLATE | 与 Role Reviewer 分开测；可由 Main 本地检查、diff review 或显式外部 review 实现 |
| M11 | Role Reviewer orchestration | high-risk/explicit / base-distributed | unique-capability + unproven | OPTIONAL-PACKAGE | 默认 0；dynamic campaign 作为子策略，不再独立占 Base mechanism |
| M12 | Release artifact provenance | release-only / base-distributed | unproven | OPTIONAL-PACKAGE | 作为 conditional safety candidate；R0 补具体 S0/S1 threat 和最小 release-only check 后再决定是否晋升 |
| M13 | Delivery boundary hygiene | commit/push/delivery / base | safety-invariant | SIMPLIFY | 只保护 secret、runtime data、用户拥有的 overlay/state 不被误交付；generated noise/措辞不借 safety 留存 |
| M14 | Closeout / handoff consistency | completion / base | unproven | RETIRE-CANDIDATE | 对 post-commit wording、Diff-to-Plan、next-action/lifecycle bundle 做删除实验 |
| M15 | Task archive / historical record | explicit/closeout / base | unique-capability + unproven | ABLATE | 与 Durable Knowledge 分开；旧 archive 不迁移，测真实恢复/审计价值 |
| M16 | Durable project knowledge / known-bad memory | routed / base | unique-capability + unproven | SIMPLIFY | 保留避免重复踩坑的能力；promotion table、validator 和专门 lifecycle 逐项消融 |
| M17 | Hook automation | base=none; assist/full opt-in | unproven | ABLATE | 只在真实使用 full/assist 的任务上比较；Base 已是 none |
| M18 | Structural Index / Graphify / CodeGraph | explicit-only / base-distributed | unique-capability + unproven | OPTIONAL-PACKAGE | 保持显式查询；R3.5 才抽包，不污染 D1 |
| M19 | Untrusted content authority boundary | routed / base | safety-invariant | SIMPLIFY | 网页、文档、tool output、review finding 不能授予 write/network/deploy 权限 |
| M20 | External capability intake / governance | explicit / base | unproven | ABLATE | catalog、capability card、provider 管理与 M19 分开；按独特能力和真实风险决定 optional |
| M21 | Workflow wrapper Skills | routed / base | unproven | ABLATE | `planning-with-files`、`ship-check`、`project-context`、`requirements-to-plan` 逐个消融，不全文回填 AGENTS |
| M22 | Superpowers lifecycle machinery | triggered external / referenced by base | compatibility-only + unproven | RETIRE-CANDIDATE | mandatory spec/plan/worktree/executing-plans 默认联动退出；M02 只保护 intent-alignment 结果，不保护 Brainstorming Skill |
| M23 | Package / distribution composition | install/source / source+installer | unique-capability | MOVE-TO-INSTALLER | 明确 Base、optional、source-CI 的组成；防 source research 混入 Base，也防 runtime dangling reference |
| M24 | Installer write safety | install/upgrade-only | safety-invariant | SIMPLIFY | 保留 overwrite protection、backup、rollback、hash conflict 等最窄用户状态保护 |
| M25 | Active workflow compatibility / migration | upgrade + active task / base-routed | compatibility-only | RETIRE-CANDIDATE | 记录 last consumer 和 sunset；随三文件/旧 lifecycle 退出，不进入普通 task runtime |
| M26 | Execution retry / loop governance | complex/failure path / base | unproven | RETIRE-CANDIDATE | 正式拥有 3-strike、Failure Loop Guard、Bounded Next-Step、Pattern Escalation 资产并做完整消融 |

## 七、两个非 Mechanism Cluster

以下对象仍需 ownership 和分发判断，但不应伪装成单一 failure-mode mechanism。

| Cluster | 内容 | 当前处置 | 原则 |
|---|---|---|---|
| C01 | Harness evolution、benchmark、held-out、component registry、skill curator、value reports、campaign research | SOURCE-CI / RESEARCH CANDIDATE | R1-A 优先做分发清理；只有仍服务产品决策的部分留在源码仓 |
| C02 | workflow smoke、behavior eval、validators、package/source self-check | ASSURANCE TOOLCHAIN | 不是 safety-invariant；随被保护的产品合同存在，随机制退役而缩减，不能整体永久续命 |

C02 的每个资产必须反向回答：

```text
它证明哪个仍存在的产品合同？
最后一个 runtime/package consumer 是谁？
如果合同退役，哪个 oracle/validator 同步删除？
```

## 八、旧 M01–M20 到 R0-v2 的映射

| 旧 ID | R0-v2 归宿 |
|---|---|
| M01 Authority | M01；吸收旧 M07 |
| M02 Brainstorming | M02 |
| M03 Route / Scope | M03 + M04 |
| M04 Active State | M05 |
| M05 Requirement / Behavior / Acceptance | M06 + M07 |
| M06 Verification / Evidence | M08 + M09 |
| M07 Review→Write | 合并 M01 |
| M08 Code Review / Role Reviewer | M10 + M11 |
| M09 Release Provenance | M12 |
| M10 Delivery / Closeout | M13 + M14 |
| M11 Archive / Memory | M15 + M16 |
| M12 Hooks | M17 |
| M13 Structural Index | M18 |
| M14 External Safety / Intake | M19 + M20 |
| M15 Wrapper Skills | M21 |
| M16 Superpowers Lifecycle | M22 |
| M17 Upgrade / Migration / Overlay | M23 + M24 + M25 |
| M18 Harness Evolution | C01 |
| M19 Assurance Toolchain | C02 |
| M20 Dynamic Campaign | M11 子项或随 Reviewer 退役 |

## 九、修订后的执行顺序

### R0：冻结 R0-v2 与原始 A0

- R0-v2 边界已冻结，不再追求 20 这个编号，也不因普通 asset coupling 增加 M27/M28；
- 只有发现能够分别触发、分别失败、分别恢复，且会被不同实验修改的两个 failure mode，才允许重新打开 R0；
- 选 12–20 个代表任务，固定 model/reasoning/environment/tool capability；
- 记录实际 instructions、repo reads、状态写入、validator/hook、token、耗时和质量；
- 对 safety-invariant 补具体 S0/S1 threat、最小措施和 no-trigger cost；
- 生成 Mechanism → Asset ownership graph，不修改 Starter Pack。

### R1-A：Source-CI / Research Distribution Cleanup

只处理已证明不属于安装后业务 Runtime 的资产：

- behavior/harness eval cases 与 runner；
- benchmark、held-out、experiment、curator、value report；
- 仅服务 Harness source research 的 campaign 资产；
- 对应源码仓 CI/文档引用。

约束：

- 不修改 Base 默认 instructions、Skill descriptor 或 Runtime capability；
- 不抽 Reviewer、Release、Structural Index 等仍被 Base 路由硬编码的 optional capability；
- 不直接删除完整 smoke；
- 不宣传 token 改善，只记录 distribution/upgrade/repo-noise/maintenance 变化。

M23+C01 与 C02 ownership pass 的实际结果是：只有三个 P2 说明文件满足 clean source-only，共 5,304 bytes；其余大型“研发样”资产仍有 installed Runtime、routing、package 或 assurance consumer。R1-A 不要求为了路线图制造物理改动，可以正式以以下结果结束：

```text
R1-A = no material safe change
```

三个 P2 文件只有在存在独立 packaging 收益时才移动，不为生成一个新的 baseline 名称而制造低价值 churn。

### A0'：Distribution-clean Baseline

只有 R1-A 产生 material package/runtime change 时，才重新运行与 A0 相同任务集并建立 A0'。如果 R1-A 没有实际改动，则 `A0' = A0`，不重复运行同一组模型任务。R1-A 的判据不是新 Gate，而是实验等价条件：

```text
same task/model/reasoning/environment
same model-visible default instructions
same Skill descriptors
same installed Runtime capabilities
no systematic business capability or quality regression
```

Repo search/read/tool-call drift 单独记录为 R1-A 的测量结果，而不是语义等价失败。若 A0' 在业务能力和质量不回退的前提下减少无关搜索、读取或调用，应记录为正向 R1-A 效应；若轨迹变化伴随能力或质量回退，则 R1-A 不满足等价条件。上述影响不能混入 D1。

C02 识别出的未调用 legacy smoke body 不属于 R1-A capability split。若先做独立 verified-dead cleanup，D1 的 A/B 两侧必须共同从清理后的同一 commit 派生。现有 A0 fixtures 不消费 Base smoke，因此不把完整 16-sample A0 回归设为该 source-only 删除的默认硬要求；package-contract、Base/full source self-check 与安装后 smoke 才是直接 oracle。若未来 A0 fixture 或模型可见产品面实际消费该资产，再升级到 A0 回归。

### R2：D1 Active State Ablation

只在同一个 A0' base commit 上比较；R1-A 无实际改动时，A0' 只是 A0 的别名：

```text
A0'
vs
A0' + (task_plan + findings + progress → short TASK.md)
```

不同时改 Gate、Skill、optional package、Hook 或 Requirement Recovery。

D1 预注册四个问题，不用“文件数量下降”替代产品结果：

```text
H1 Context Noise
三文件改为 TASK.md 后，workflow-specific 可见内容和重复读取是否减少？

H2 Active Representation
同一 Goal / Decision / Current State 的同时活动表示是否减少？

H3 Recovery
新会话只读取 TASK.md + repo，能否恢复 Goal、Scope、已确认决定、
material tried/rejected path、Current、Next 与 Acceptance？

H4 Quality
减负后 requirement omission、scope drift、repeated failed attempt、
false PASS 或 user correction 是否增加？
```

H1/H2 是成本和信息质量假设，H3/H4 是保留条件；前三项变好不能补偿 H4 的严重质量回退。当前冻结 A0 只有 `A0-11` 是专门的跨会话样本，因此首轮 H3 只构成 sample-level evidence，不泛化为所有长任务恢复已被证明。M05 ownership 完成后再决定是否需要 D1 专用补充恢复样本或重复运行，不回写冻结 A0 manifest。

#### M05/D1 的信息契约

用户提供的[《从 Prompt 到 Harness：企业级 Agent 工程的完整演进之路》](https://mp.weixin.qq.com/s/xH4cyBJJJlG9cfcmSU5ztA)把上下文膨胀归因于重复表示、精确数据由模型反复搬运、目标在长链路中衰减，以及跨轮次状态丢失。这个问题诊断与 M05 当前现象一致，但文章面向企业业务 Agent Runtime；本项目只吸收能缩小本地工作流的信息组织原则，不照搬其 Runtime 架构。

D1 的 `short TASK.md` 候选应遵守：

1. **单一模型可见表示**：同一 Goal、Scope、Decision、Acceptance 或 Current State 不在同一步骤的多个活动文件、摘要和预览中重复维护；`TASK.md` 是当前任务 handoff 的唯一默认模型可见表示。源码、测试和长期文档作为不同事实来源可以继续存在，未被加载的磁盘副本属于 maintenance/distribution tax，不自动算作 context tax；活动上下文中的薄引用不算第二份事实表示。
2. **精确证据外置**：长测试输出、工具结果和运行产物留在 `.agent-state/runs/`、Git、源码或测试系统中；`TASK.md` 只记录一个有界结论和可精确解析的路径/标识，不复制原始日志。
3. **目标和下一步固定**：跨会话恢复必须能直接回答“要完成什么、现在在哪里、下一步是什么”，而不要求重放 Workflow Trace。
4. **失败路径按需保留**：只有能避免重复调查或重复失败的 abandoned path 才进入 `TASK.md`，并记录失败原因；普通过程历史不持久化。
5. **渐进披露**：可选能力、长期资料和详细证据仅在任务触发时读取，不因其存在而进入默认上下文。

候选最小内容为：

```text
Goal / original intent
Scope / non-goals
Key decisions / task-relevant facts / assumptions
Current state / next action
Acceptance / verification

Optional when present:
blockers
material tried/rejected paths + reason
evidence/artifact pointers
```

这不是新 schema。字段最终是否保留由 M05 ownership pass 与 D1 A/B 决定；不为它新增 parser、validator、状态枚举或第二份摘要。

首轮 D1 保留 `Next`，避免同时消融“状态文件数量”和“handoff 信息内容”而污染归因。`Current` 未必能唯一推出下一步；若实验显示 `Next` 总是重复 Current、恢复时未被使用或可稳定重建，再作为 D1 后的独立微消融候选。

确定性数据流只是一条实现习惯：Git、测试、脚本和 artifact/file 负责精确值与批量数据，模型通过 path/ref 分析它们。`TASK.md` 不增加 Data Binding、Artifact Mapping、State Variable 或 Reference Registry。

明确不吸收：

- event-sourced execution ledger；
- DB/KV ToolResultRefStore、SSE Runtime 或 checkpoint engine；
- Prompt Compiler、Policy state machine 或用户之上的新 policy authority；
- multi-agent hierarchy、shared blackboard 或 Self-Feedback Engine；
- 新的 compaction Runtime、DataBus 或五层 Agent OS。

这些机制服务于文章中的企业级委托执行场景，会重新引入本轮正在消除的 Kernel、Runtime 和治理递归。OpenAI 与 Anthropic 的公开工程实践支持“小而高信号的上下文、渐进披露、长链路压缩和代表性任务评估”，但并不要求项目自建上述 Runtime：

- <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>
- <https://www.anthropic.com/engineering/writing-tools-for-agents>
- <https://openai.com/index/equip-responses-api-computer-environment/>
- <https://openai.com/index/unrolling-the-codex-agent-loop/>
- <https://developers.openai.com/api/docs/guides/latest-model>

D1 除既有质量、token、耗时和 A0 outcome 外，只记录以下八项**离线 context-quality proxies**，不新增 Runtime Gate：

| Metric | D1 口径 |
|---|---|
| `workflow_context_reads` | 任务开始后显式读取 workflow instruction/state 资产的次数 |
| `workflow_visible_chars/tokens` | 默认可见 workflow instructions 加实际返回模型的 workflow/state 内容；能拿到 token 则记 token，否则记 chars |
| `business_repo_reads` | 对任务目标源码、测试和业务资料的读取次数；与 workflow reads 分列，不把越多视为自动更好 |
| `state_writes` | 对活动任务状态载体的写入次数 |
| `duplicate_active_fact_count` | 同一 Goal/Decision/Current State 在同一步骤同时模型可见的重复表示数 |
| `recovery_reads` | 新会话在正确恢复任务前读取的 handoff/workflow 资产数 |
| `recovery_corrections` | 恢复错误导致的用户纠正或 oracle correction 数 |
| `repeated_failed_path` | 已有足够 handoff 证据却重新进入已记录失败路径的次数 |

大型 tool output 的 raw/bounded 比例和当前暴露的 capability descriptors 分别属于通用 Context Engineering 与 D3 action-space 诊断；除非 D1 两臂意外改变它们，否则不列为 D1 核心指标，避免扩大实验面。

不合成单一 `Context Efficiency Score`：平台内部完整 prompt、native compaction 和语义相关性并不能从仓库侧精确观测，用一个比值会产生伪精确。文章的 `70/20/10` context 构成、`60%+` token 改善和 `30+` 步稳定性均是作者在其系统中的自报结果，缺少与本项目同口径的方法和样本，不能作为 D1 的收益预测或保留阈值。

### R3：D2 + D3 + D6 Semantic Simplification

- Gate 不再作为业务 Runtime 编号对象；
- wrapper Skills 逐个消融；
- intent-alignment 结果保留；Brainstorming/grilling 与其他普通 Skill 一样按净收益消融，Superpowers lifecycle 外壳退出；
- `writing-plans`、mandatory spec/plan/worktree 默认联动退出；
- 保留真正 capability Skill 的 progressive disclosure，删除 `Skill -> Gate -> workflow reference -> validator` 的纯 wrapper chain；
- Base 只暴露默认任务所需的最小 action surface；先消融固定描述符和无效路由，不建设动态 Tool Router 或 Capability Runtime；
- 在可观测时分别记录 visible tool schema、Skill descriptor、已加载正文和重复加载成本；工具/Skill 文件数本身不代表模型可见成本；
- 只保留最小 authority、quality 和 intent-alignment 规则。

### R3.5：R1-B Optional Capability Extraction

Base 路由不再硬编码旧 15 Gate 后，再抽离：

```text
Role Reviewer
Release Provenance
Structural Index / Graphify / CodeGraph
browser/document ingestion
其他低频 execution capability
```

能力不存在时不新增复杂 detection/fallback state，也不留下 dangling reference。

每个 optional capability 的抽离必须闭合其 Definition / Provider / Consumer：Base 不再硬路由缺失实现，启用路径有真实 consumer 和 focused real-entry oracle。这个检查只用于 asset demolition，不建设插件 registry 或 capability Runtime。

### R4：Hook Ablation

只在实际使用 full/assist 的任务上比较：

```text
full vs assist vs none
```

Base 已是 none，不重复宣称收益。

### R5：Semantic Validator / Template / Eval / Smoke Retirement

随着机制退役：

- 删除其专属 validator、template、appendix、fixture 和 smoke oracle；
- 将完整 smoke 拆成仍必要的 package/install preflight 与 source assurance，或随合同删除；
- 适合代码精确判断的事实继续交给最窄 deterministic producer/check（例如 test exit、Git diff/hash、文件存在性、secret/installer safety）；需求理解、架构取舍和代码质量等语义问题不伪装成确定性表格校验；
- outcome assertion 优先重跑命令、读取文件或检查真实 artifact；模型自报、snapshot refresh、Markdown case 或结构字段不能单独证明成功；
- 机制半衰期使用现有 A0/A0' transcript、CI/validator 输出、静态可达性、真实 incident/finding 和 no-trigger cost 评估，不为统计 trigger rate 新增常驻遥测、数据库或 Runtime；
- 低 trigger rate 只构成消融证据，不自动判死。窄 safety invariant 还必须同时看失败严重度、可替代措施和无触发成本；
- C02 只验证仍存在的产品合同；
- 不建设统一 validator-engine。

### R6：P1 Requirement Recovery Shadow

继续保持无状态：不增加 Gate、Validator、Agent 或 Requirement Contract 字段，只比较 targeted recovery prompt 是否降低需求遗漏、错误 assumption 和无效询问。

文章提出的“可逆性 × 影响面”只登记为未来 Approval/Critic 设计输入；当前不实现 ApprovalGateway、阈值审批、事后追认或新的授权状态机。

## 十、R1-A 等价条件不是新的治理对象

为防止 governance recursion，本文件使用的：

```text
R0-v2 inventory
A0 / A0'
semantic-equivalence criterion
asset ownership graph
```

都只存在于 Harness 收敛实验中。它们不进入 Starter Pack Runtime，不增加 task field，不增加 Gate，不要求业务项目维护。

## 十一、下一步资产图顺序

冻结 R0-v2 后，二级 asset ownership graph 按以下顺序生成：

1. M23 + C01：已完成；结论是只有 5,304 bytes clean source-only，无 material safe split；
2. C02：第一轮已关闭；已区分 active execution、package/routing contract、oracle 与 self-reference，并标出 162,238-byte dead-code candidate；
3. M05：第一轮 ownership pass 已完成，见 `experiments/harness-reduction/m05-active-task-state-ownership.md`；三文件当前是多个机制的共享 carrier，不是单一不可拆产品合同；
4. M03/M04/M06/M07/M13/M14/M21/M22/M26：定位 Gate、状态、Skill、lifecycle 和 execution-loop 重复表达；
5. M10/M11/M12/M17/M18/M20：为后续 optional package 抽离准备无悬空引用的边界；
6. M15/M16：区分 task history 与真正 durable project knowledge。

M05 同时确认，冻结 A0 中的 fixture `TASK.md` 是不可修改的业务需求输入，不是 D1 活动状态载体；`A0-11` 也刻意保持表示无关。因此 D1 必须使用独立的实验 carrier overlay 与少量恢复补充样本，不修改冻结 A0 manifest，也不让旧三文件 validator 充当表示实验的 outcome oracle。

二级图完成前，不修改 Starter Pack。M05 完成只授权进入 D1 paired experiment contract，不授权直接迁移产品 Runtime。

## 十二、主要风险与否证方式

| 判断 | 风险 | 如何否证或修正 |
|---|---|---|
| failure mode 应进一步拆分 | inventory 变得比产品还复杂 | 仅作为 R0 实验资产；若两个条目始终共同触发、共同失败、共同恢复，可在 R5 合回 |
| R1-A 可先减分发面 | 某“source-only”资产实际被 Runtime 间接消费，或 safe split 小到不值得 churn | 允许 `no material safe change`；只有实际 package change 才建立 A0'，有质量回退立即退回 |
| 完整 smoke 暂不先移 | 可能推迟明显维护收益 | 先拆 ownership；若证明只服务 source CI，再在 R1-A 后半段移动 |
| Durable Knowledge 独立于 Archive | 可能只是另一套 Markdown ceremony | 保留能力但消融 promotion/validator；若真实任务无减少重复失败，则降为 optional/retire |
| quality-invariant 有必要 | 可能形成新的标签膨胀 | 只允许最小正确性/声明规则；若被用于保护表格、Gate 或 validator，立即取消该标签 |
| Release provenance 是 conditional candidate | 低估真实发布风险 | R0 补 threat model；若最小 release-only source check 明确防 S0/S1，则晋升为窄 safety-invariant |

## 十三、一句话方案

> R0 不再为保持 `M01–M20` 整齐而合并不同 failure mode：修订为 26 个临时消融单元和两个 source/assurance cluster，收紧 safety 标签，并用 `quality-invariant` 保护“相称验证、证据后声明”而不保护其 Markdown/Validator 外壳；R1-A 允许以 `no material safe change` 结束，C02 关闭后直接进入 M05 三文件 ownership pass，再单独消融 active state；语义收敛后才抽 Reviewer/Release/Structural Index，最后随机制退役删除 Validator、Template、Eval 和 Smoke；全程不新增 Kernel、Agent 或 Runtime 状态，也不触碰 GHB。
