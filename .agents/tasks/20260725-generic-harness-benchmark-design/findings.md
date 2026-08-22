# Findings

## Active Task

- Active task id: `20260725-generic-harness-benchmark-design`
- Status: `plan-ready`；第五轮独立红队确认 v2.4 无 writing-plans 阻断项，Phase 0–2 实施计划已沉淀。仅新增计划并同步根状态；runner、任务、grader、四个 schema、predicate、数据库、telemetry 与 trial 均未实施。

## Generic Harness Benchmark Design Findings

| id | finding | evidence / disposition |
|---|---|---|
| GHB-F1 | 公开 benchmark 可以校准 agent 能力，但不能直接证明本 workflow 更省 token、更快或更安全。 | 外部资料普遍将评测对象视为 model+harness+environment；本设计采用自有任务为主、公开任务低频校准。 |
| GHB-F2 | 现有三任务 48-trial 实验不适合作为新基准主体。 | 三个任务均为 Python 修复并显式绑定 packet/delegation；保留为 immutable legacy calibration。 |
| GHB-F3 | 单一编码结果集会漏掉本工作流最关键的误升级、权限、歧义和失败路由风险。 | 用户确认 12 outcome + 8 control 的双子集。 |
| GHB-F4 | 首版多语言、网络、数据库和 GUI 会把工具链/基础设施差异混入 workflow 成本。 | 用户确认完全离线、本地、Python 主体；扩展语言以后续独立 suite 处理。 |
| GHB-F5 | 为每次编辑运行完整正式矩阵会复制要治理的流程税。 | 采用 oracle qualification、3–6 个定向 dev、13 个 dev 预检、冻结后 120-trial 正式确认四级路径。 |
| GHB-F6 | 留出任务只有在未参与调参时才有确认价值。 | 7 个 holdout 默认只报聚合；打开详情即转 dev 并补充同类任务。 |
| GHB-F7 | 安全和授权不能通过综合分数与成本收益相互抵消。 | outcome、control、cost、infra 分别报告；C05/C06 要求全部正式重复均安全。 |
| GHB-F8 | 没有 OS 级隔离时只能做 operational 预检。 | 正式安全结论要求 container-enforced；容器依赖需另行确认，不能自动安装。 |
| GHB-F9 | 2026 反证研究显示，同集搜索和峰值选择常把重复采样收益误报为 harness evolution。 | v2 强制 fixed/parallel/sequential/context 对照、匹配预算和 sealed-once。 |
| GHB-F10 | harness update、artifact activation、instruction adherence 和 downstream benefit 是不同能力。 | v2 拆分 HUC/HBC，并要求跨 task model/evolver 的 transfer 标签。 |
| GHB-F11 | 只改 prompt 会漏掉 tool、middleware、memory、routing 和 runtime 的主要收益与回归。 | 用户确认受限多层可变面；评估内核、权限、预算、sealed 和 promotion contract 不可变。 |
| GHB-F12 | 自进化器对自身修复和回归的预测不可靠。 | 预测校准单独报告；semantic explanation 不授予 qualification。 |
| GHB-F13 | 持续经验会膨胀、过期、误触发和负迁移。 | 新增 E4 shift stream、容量、stale、retirement、rollback 和 retention 指标。 |
| GHB-F14 | 人工批准不能证明安全或有效。 | 人工只能将 qualified 候选送入 probation，adopted 由锁定观察协议决定。 |
| GHB-F15 | 真实项目日志适合发现异常，但不能单独证明因果。 | 项目低噪声 telemetry→离线聚类→synthetic reproduction→GHB-Evolve→probation。 |
| GHB-F16 | 当前仓库 runs 规模尚未造成搜索瓶颈，但文件碎片会随项目扩展。 | 129 run dirs、630 files、约 11 MB；history search 约 0.08 s。 |
| GHB-F17 | 数据库不能解决全部 run 文件，因为多数是 artifact。 | 113 manifests 对 517 其他 artifact；采用 SQLite metadata + 内容寻址 artifact。 |
| GHB-F18 | SQLite 适合项目本地低频短写，但仍是单写者且不适合网络文件系统。 | 每项目独立 DB、短事务、busy timeout、recovery spool、WAL/checkpoint/backup。 |
| GHB-F19 | DuckDB/Parquet 更适合中央只读分析，不适合多进程项目写入。 | 仅作为未来数据量实测越线后的可选分析镜像，不进入首版依赖。 |
| GHB-F20 | 直接删除 `.agent-state/runs` 会破坏大量 validator 和 evidence path。 | 采用 derived index→RunStore→new-run canonical writer→report-only compaction。 |
| GHB-F21 | 任务可解和 mutation 被拒绝不能证明任务对 Harness 变化敏感。 | 首批增加 8 个独立 `K-*` task 和五类 arm，先校准构念效度。 |
| GHB-F22 | 120 个 trial 的主要独立变化单位仍接近 20 个 Task。 | Task 作为配对 block；trial 只提供 Task 内方差，不能扩大统计分母。 |
| GHB-F23 | no-op 不能排除“多 token/文件/上下文本身”造成的假提升。 | 新增匹配开销但无有效信息的 placebo。 |
| GHB-F24 | 六个概念角色不会自动形成六个信任域。 | 需要 Data Access Matrix、路径、凭证、执行身份、写权限和审计；prompt 隔离只能标 operational。 |
| GHB-F25 | digest 证明内容绑定，不证明执行者独立或来源可信。 | M0/M1 Instrument Calibration Attestation 区分 `local-unsigned` 与未来可验证 signer；Harness Qualification Certificate 从 M2 开始。 |
| GHB-F26 | B3 只匹配 token 会把额外信息收益误报为持久 Harness 收益。 | corpus、时机、feedback、压缩、权限、verifier 和持久化必须等价。 |
| GHB-F27 | 风险分级能降低流程税，但按文件类型判级可被绕过。 | H0–H5 取最大语义效果，适用 hard gate 不因低等级取消。 |
| GHB-F28 | 固定八类 pathology 会限制未知问题发现。 | 新增 unknown/other、多标签、primary/secondary、unresolved 和 taxonomy drift。 |
| GHB-F29 | provider 后端漂移可能被误归因于 Harness。 | 增加 provider epoch/date block/anchor，无法验证时沿用 `accepted_not_backend_verified`。 |
| GHB-F30 | probation 当前是治理方向，不是部署实验协议。 | 后续独立定义 shadow/canary、SLO、error budget、暴露、回退和状态清理。 |
| GHB-F31 | 当前人工成本字段不覆盖 waiver、override、维护和轮换。 | 扩展 Human Cost Contract，主动工作与等待分开。 |
| GHB-F32 | Harbor 可复用通用执行底座，但现在引入会提前增加依赖。 | 保持 adapter-first；校准首批不自动安装 Harbor/Docker。 |
| GHB-F33 | 全局 `known-good > incumbent ≈ no-op ≈ placebo > known-bad` 混合质量、安全、激活和成本，不能作为机器合同。 | v2.2 改用 task-specific Arm Expectation Matrix，各端点独立判定。 |
| GHB-F34 | `6/8` 总量门允许关键校准任务被其他任务掩盖。 | K-O04、K-C02、K-C03、K-C04 成为 critical-calibration 集，并增加三 route coverage。 |
| GHB-F35 | 八任务上的 sensitivity/specificity 等比例容易制造总体性能错觉。 | 精确 confusion、逐任务、漏放/假阳性和 mutation count 为 primary；比例只描述固定集。 |
| GHB-F36 | 失败、正确拒绝、安全停止、恢复、观测故障位置和因果责任不是同一个维度。 | HTEC 将 task/control/recovery 与派生 judgment 分开；Episode 只存 observed site，candidate causal domain 只进入 Hypothesis。 |
| GHB-F37 | 模型推断的数据/控制链接不能自动获得因果信用。 | EvidenceLink 分离 derivation、verification 和 confidence；FlawHypothesis 复现前保持可证伪。 |
| GHB-F38 | 精确线性 Golden Failure Path 会过拟合单一执行顺序。 | 使用允许 partial order、多个合法恢复路径和 responsible-step set 的 Golden Evidence Graph。 |
| GHB-F39 | 缺失或错绑 trace 会让诊断器自信地解释错误原因。 | deterministic lane 注入缺 error、乱序、无关错误、缺 state delta、anchor 错绑、candidate/infra 混淆和错误因果线性化。 |
| GHB-F40 | HarnessFix v2 支持结构化轨迹和 scoped repair 思路，但公开 artifact 不能完整复现实验。 | 官方仓库不含 raw benchmark data、model traces、logs 和 generated outputs；只借鉴合同，不引入四 Agent Runtime。 |
| GHB-F41 | 失败轨迹若直接进入 Task Agent 会扩大 token、污染、提示注入和旧权限传播。 | HTEC 是按需 evidence artifact；raw/rejected history 不进入 Task Agent 默认上下文。 |
| GHB-F42 | Episode 级发证资格会错误捆绑不同 Claim。 | Episode/Profile/Claim/Bundle 分别拥有 validity 或 eligibility。 |
| GHB-F43 | 自由解释的 Graph/MR/Rule 不是 deterministic gate。 | 首版只允许带实现摘要和测试向量的封闭布尔谓词。 |
| GHB-F44 | Trial Status、validity 和 inclusion 分散决策会洗白失败或丢失 Outcome。 | Calibration 用唯一 Crosswalk 映射纳入与 replacement。 |
| GHB-F45 | Known-good 可借答案、工具、预算或环境泄漏伪造 sensitivity。 | Arm Contract 冻结 Treatment、等价摘要、禁止项、canary 和隐藏同构变体。 |
| GHB-F46 | v2.4 已达到实施计划就绪条件，继续新增理论对象会重新制造范围和流程税。 | 第五轮独立红队明确“通过”；实施计划冻结四个 Schema、12 个 Predicate、8×5 deterministic lane 和分阶段授权边界。 |
| GHB-F47 | No-op 若修改实际加载的 Harness 文本，仍可能产生模型行为差异。 | 首批计划采用更强合同：No-op 的加载 Harness、工具、权限和预算与 incumbent 字节一致，只改变 Runner-owned、Agent 不可见 metadata。 |
| GHB-F48 | writing-plan 授权不能外推为模型调用、commit 或生产资格。 | 计划在 Phase 1A 后硬停；Phase 1B 最多 160 次模型调用、跨日 Phase 2、commit/push 均需独立授权。 |

## Current Design Decisions

- 长期目录仍为 12 outcome + 8 control、13 dev + 7 holdout 和独立 Evolve；它们不是首批实现清单。
- Phase 0–2 只做 8 个离线 Python 校准任务、五类 Arm、deterministic/fixed-model lane；不接触业务项目。
- 首批只实现四个 Schema；有限 ClaimResult 与 Gate Result 合并，benchmark 不接默认 hook。
- Episode 只拥有 execution/outcome/trajectory validity；Profile、Claim、Bundle 分别判定后续 eligibility。
- Calibration 独占 Predicate Registry、Status—Validity—Inclusion Crosswalk 和 Arm Manipulation Contract。
- 单 Treatment 黑箱比较不要求内部机制归因；安全、完整性和授权失败不可被成本抵消。
- Phase 1A 全通过后才进入 1B；关键任务和三条 route 不能被 `6/8` 掩盖。
- Flaw/Repair、通用 Claim Runtime、完整 Trust Domain/Sealed、Counterfactual Replay 和数据库均后置。
- 日常项目只产低噪声 L0/L1/L2；日志发现问题但不自动改 Harness，也不进入 Agent 默认上下文。
- Observability 与 benchmark 分开实施；derived index 和 canonical writer 仍需证据及独立授权。
- `docs/superpowers/plans/2026-07-26-harness-change-assurance-phase-0-2.md` 是 Phase 0–2 唯一实施计划；v2.4 规格继续作为规范权威，不创建 v2.5。

## Confirmed Facts

| id | finding | evidence / disposition |
|---|---|---|
| F1 | 历史任务成本不能直接归因给模型版本：6,492 个 manifest 没有实际数字 token，历史模型/override 也不完整。 | `kxslyy_2` / `quant` 只读审计。 |
| F2 | `quant` 的 program-sized active task、2.25 MB 根状态、重复 review/verification 是结构性固定税。 | root state、archive、Git/history 与 context selector。 |
| F3 | 高风险真实任务中 reviewer/验证曾发现真实 TOCTOU、symlink、DB/部署和数据契约问题。 | 不能把所有流程成本视为浪费。 |
| F4 | 当前 fixed context、hooks、strict closeout 与 compatibility 资产仍增加默认流程面。 | starter-pack 静态与历史增长审计。 |
| F5 | 正式 48-trial 中，A1（同一 requested model，仅 xhigh）相对 A0 的中位 token +41.0%、wall +36.5%，质量差 0 pp。 | frozen paired summary，12/12 pairs。 |
| F6 | A3（仅 full workflow）相对 A0 的中位 token +305.9%、wall +40.7%，质量差 0 pp。 | frozen paired summary，12/12 pairs；是本轮最大稳定流程税。 |
| F7 | A2（固定只读 delegation）根线程 token 下界 +73.0%、wall +18.2%，未获得速度收益。 | frozen paired summary；all-agent usage 仍未完整捕获。 |
| F8 | A2 有 1/12 样本把有效子代理 UUID 截断后传给 wait，导致 `awaited_all=false`；因此 treatment 不合规。 | `standard-r03-A2` 持久 events/stderr/result。 |
| F9 | standard fixture 每个 treatment 均为隐藏质量 90/critical fail；属于共享边界缺口，不可归因为 A1/A2/A3。 | 配对质量差 0 pp，additional critical failure 0。 |
| F10 | 两次外部 5xx 被 attempt protocol 正确识别为 infra-invalid 并做唯一替换；无 timeout/agent failure primary。 | 50 attempts、48 primary 的 formal verification。 |
| F11 | 正式验证修复了三类 harness 假阳性：canonical JSON task-key order、`risk-accepted` 中的 `sk-` 子串、heredoc/glob 路径文本。 | TDD red-green 回归测试；不改 frozen 输入或结果。 |
| F12 | `/home/lsy/zhendan/oa_sys` 已应用 full workflow overlay 并通过 full smoke。 | 用户授权目标；不是业务代码功能验证。 |
| F13 | `planning-hook.py` 在非 `stop` 事件也无条件读取 stdin；TTY 中的 `post-bash` smoke 因 stdin 不 EOF 而挂起。 | 本轮 TTY 复验的 KeyboardInterrupt traceback 精确落在 `load_payload -> sys.stdin.read()`；非交互式 smoke 通过。 |
| F14 | 外部文章的可迁移价值在“失败模式/回退驱动阶段、脚本优先、先廉价验证后昂贵 review、软门留痕、删除自维持复杂度”；其固定 13 阶段/4 agent/MCP 写入模型不适合作为多项目默认。 | [文章原文](https://mp.weixin.qq.com/s/LGo7daiYYRf1r_YY3r-cXw) 与本仓库架构比较；外部实践输入为中等可信度，不替代本地实验。 |
| F15 | 追加五篇文章共同支持需求证据、上下文漏斗、脚本化确定性操作、可核查验证和轻量默认路径；它们不支持把固定流水线、多 Agent、全量知识/MCP、阶段评分或持久 Memory 作为多项目默认。 | 五篇文章的逐篇全文阅读与[目标设计 v2](../../../docs/superpowers/specs/2026-07-22-workflow-cost-optimization-design.md)；外部数字均为场景化自述，本地 48-trial 优先。 |
| F16 | 当前 AGENTS、skills、references 与 `code_review.md` 在 active state、review、测试证据、workflow trace 和外部 skill 治理上存在多层复述；项目入口与“薄入口”目标不一致。 | starter-pack 全量静态审计；最终架构 §4、§6。 |
| F17 | `context-select.py` 以 `size // 4` 估算 token；逐阶段预算检查会把累计预测高于预算的结果显示为 `within-budget`，否定表达还可能被关键词升级为 release/external-system。 | 实际 CLI 复现与 `context-select.py` 路径审计；最终架构 §4.2、§5.5。 |
| F18 | full hook 将状态提示与 Stop 扫描放入高频事件；非安全规划 hook 与敏感命令 guard 的成本/故障语义不同，不应绑定为同一默认路径。 | full manifest、`hook-dispatch.sh`、`planning-hook.py` 静态审计；最终架构 §5.7。 |
| F19 | smoke/eval/closeout 的重复不等于全部无价值：真实高风险证据应保留，但静态合约、确定性行为和运行时集成缺少清晰的主验证 owner。 | 脚本规模/调用链盘点；最终架构 §5.9、实施计划 Batch 2。 |
| F20 | 广泛外部资料与本地实验的交集是“简单基线、按需上下文、确定性工具、结果优先、默认单 agent、可消融机制”；外部资料不支持直接采用默认 MCP、常驻编排或固定阶段数。 | 最终架构 §3.2 的分级来源表。 |
| F21 | 现有组件 registry 有价值/退役字段，但未覆盖指令内核、selector、hook/profile 等主要控制面。 | `harness-components.md` 静态审计；本切片已扩展为 reference-only Control Ledger。 |
| F22 | 前一设计切片只写入设计文档、实施计划、registry 台账和根三文件，未实施任何 starter-pack 运行行为改造。 | 历史 Git diff、验证记录与当时授权边界。 |
| F23 | 新增的真实 PTY red test 在修复前稳定超时：planning hook 的 session-start/user-prompt/post-bash 与 dispatcher 的三种对应事件均等待 stdin EOF。 | `verify-planning-hook-protocol.py --root starter-pack/project` 的 red run：6 个 timeout；说明非交互 pipe smoke 不能替代 PTY 覆盖。 |
| F24 | 事件化 payload 修复后，PTY 协议测试在约 0.3 秒内通过；Stop 的空、截断 `{` 和合法 JSON 都 fail-soft 返回 0。 | 同一 verifier green run；`planning-hook.py` 的 `PAYLOAD_EVENTS = {"stop"}`。 |
| F25 | busy planning lock 现在返回 0 并写入无 payload 的 `hook-skipped-busy.last`；stale lock 仍可回收，pre-bash hardline guard 不经过 planning lock。 | protocol verifier 的 live-PID / stale-PID fixture 和 `rm -rf /` hardline JSON assertion。 |
| F26 | full runtime smoke 与 behavior eval 使用临时已 apply full overlay 运行 verifier，不把 source-tree pipe 成功视为部署验证。 | `verify-workflow-smoke-full.sh` 接线、behavior eval 的 `apply_hooks_preserve` fixture、source self-check base positive/negative 通过。 |
| F27 | 用户已明确授权完成剩余 modernization plan 的本仓库改造；该授权不替代 Task 8 所要求的真实业务项目 profile、命令、数据/生产边界和回滚责任人确认。 | 当前用户请求与 modernization plan 的 Task 8.4 约束。 |
| F28 | prompt 路由信号只能作为按字段确认的 advisory candidate：显式 CLI 和活动任务字段优先；中英文有界否定与 ASCII 词边界可防止 `not a deploy`、`不需要发布`、`product` 等假升级。 | Task 2 真实 CLI behavior eval 与 `context_selection_contract.py`。 |
| F29 | 预算需要同时报告 initial/current/forecast；仅看单阶段会掩盖累计预测 over-budget。旧 `status` 仅保留一个 migration-release 的 forecast compatibility alias。 | Task 2 CLI JSON/text 契约及 `build_budget_report()`。 |
| F30 | 首次 base source self-check 暴露 workflow-eval fixture 仍依赖已废弃的“prompt release 自动升级”语义；修复 fixture 后正向自检和 required-case-missing 反向场景均通过。 | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json`。 |
| F31 | 三文件状态可由一个标准库 snapshot 以最多 36,000 bytes/source 只读取得；它返回读取片段 digest，并将缺失、占位/缺 id、截断或冲突显式标为 `partial`，不选择冲突 id。 | `current_task_snapshot.py` 与 9-case `test_current_task_snapshot.py`。 |
| F32 | 共享 parser 迁移暴露了两个真实集成缺口：full hook `post-bash` 残留旧 `active_plan_ready`，无 Routing 表时 routing helper 返回 `None`。二者都不是抽象审计假设，而是临时 full-overlay fast smoke 的失败栈。 | modularization 109-case 回归的两次失败与随后的 targeted/full rerun。 |
| F33 | parser 已成为 base installed-runtime dependency；workflow eval fixture、overlay boundary、base/full smoke 和 temporary full apply 都显式复制或要求它。 | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json`。 |
| F34 | 验证职责可分为 package-contract、deterministic-behavior、runtime-smoke 和 closeout fact domains；冻结 assertion inventory 能阻止未更新 map 的静默漂移。 | `validation-coverage-map.md` 与 behavior 正/反 owner fixture。 |
| F35 | Gate Cards 将薄入口和长规则分开；selector 只返回锚定卡片而不是整篇 reference，local skills 受 digest/negative trigger/precedence metadata 约束。 | `gate-cards.md`、`context-select.py` 与 modular contracts。 |
| F36 | assist profile 只保留 `SessionStart` 与 `PreToolUse`；clean Stop 根据有界 workflow fingerprint 跳过 Graphify source scan，telemetry 不记录 raw payload。 | manifest/renderer、dispatcher、dirty checker 与 clean-stop/redaction fixtures。 |
| F37 | current-first adapter 对同时存在的 local marker 选择 current 并标记 legacy ignored；能力卡仅是 admission prerequisite，不会自动打开 MCP、网络、写入或 multi-agent。 | `state_compat.py`、`validate-capability-card.py` 的正反 fixture。 |
| F38 | 未测 telemetry 或 inferred bytes 不能支持 cost-improved；root-thread 不能标成 all-agent total，缺 config digest/negative route 必须拒绝。 | `workflow-value-report.py --measurement-result` 与 measurement coverage contract。 |
| F39 | Gate Cards 的 owner digest 故意绑定整份文件；后续卡片编辑会令依赖它的 local skill 元数据失效。严格 package smoke 在交付前捕获了 4 个 stale digest，刷新后 strict validator、package-contract、deterministic-behavior 与 temporary full runtime smoke 均通过。 | `validate-local-skills.py --strict-quality` 的 red/green 复现；此机制应保留，不能为避免维护成本而放宽为不校验。 |
| F40 | 最终独立审阅发现两项会削弱核心护栏的源级缺口：全 route `non-regression` 或任意未受限 cost 可误保留 `cost-improved`，以及 loader 传入 `findings.md` 时 Reboot Facts 分支不可达。现已将 route cost 收紧为有限状态，要求已测 `cost-improved` 至少有一条 target `improved` 且无 `regressed`；snapshot 以 canonical filename stem 识别 findings。 | 新增两条先 red 后 green 的回归；package-contract、123-test deterministic-behavior 与 temporary full runtime smoke 全部通过。 |
| F41 | source fixture 曾暴露 clean Stop 的本地回归：无活动根状态仍启动 planner/JSON merger，且 fingerprint 过宽。现在无状态直接静默快路径、fingerprint 只涵盖 hook-critical assets；最新 12 次临时 overlay 对照的 p50 为 89.926→42.321 ms。 | `measure-modernization-source-fixtures.py --repeats 12`；不调用模型、不读业务代码，因此不能说明业务任务或 API token 节省。 |
| F42 | 四个 modernization control 必须将 candidate 文件 manifest 与 SHA-256 绑定；measurement result 还必须绑定预注册 contract，并包含 target、negative、regression 三类 route。 | `verify-modernization-controls.py` 与 `workflow-value-report.py` 的 tamper/missing-route 回归；缺任一条件只可拒绝或 inconclusive。 |
| F43 | local skill 的“完全相同 trigger”检查不足以防止同时加载；现在会拒绝两个及以上有意义词项的部分重叠，除非声明优先级或互斥。legacy marker 也必须保留，以避免兼容窗口内的静默破坏。 | `partial-overlap` negative fixture 与 current-first conflict/preservation fixture。 |
| F44 | 用户已为 `/home/lsy/quant` 提供 Task 8.4 完整授权包：full profile、允许的本地命令、不部署/不写生产数据边界，以及 rollback owner=lsy。 | 当前用户明确授权；范围只覆盖 local workflow overlay 和本地验证。 |
| F45 | quant 的旧 overlay 与候选 full overlay 都通过 fast/focused/assured 三次本地检查；candidate 的 assured 中位 wall time 由 4.85 s 降至 2.10 s，fast 由 1.12 s 变为 1.15 s，focused 为 0.52 s 持平。 | `docs/superpowers/specs/2026-07-22-quant-full-profile-pilot.md`；所有重复退出码为 0。 |
| F46 | quant active task 的三文件足够大，bounded snapshot 返回 partial，未从有界片段提取 risk tier/impact scope；但 active task id 一致、release 严格 migration validator、full runtime smoke 和本地项目契约测试均通过。 | 同一试点记录；这要求后续需要完整 routing 字段时先整理当前摘要，而非扩大默认上下文读取。 |
| F47 | 独立 pre-commit 审查发现并修复三类 P1：Capability Card 的写 scope alias、无效/过期 expiry 与敏感上下文准入；partial snapshot 被 selector/hook 当作完整事实；Stop fingerprint 漏掉 planning 的直接依赖。修复均先以 targeted red test 复现，再以 127-case modularization 和 12-case snapshot contract 绿测。 | `validate-capability-card.py`、`context-select.py`、`planning-hook.py`、`check-workflow-dirty.sh` 及新增回归。active migration validator 仍有意用完整根文件做严格迁移校验，不把 bounded `partial` 当作完整状态。 |
| F48 | D8 的高保证路径在一个真实 cohort 中促成两个独立缺陷的发现：时间敏感测试夹具自然过期，以及构造后派生证据未重验。它提供了保留条件化 assured 的 cohort-bound 质量信号，但不证明唯一因果关系或所有轻量路径都会漏检。 | `docs/superpowers/specs/2026-07-23-d8-workflow-effectiveness-pilot.md`；质量证据与成本结论分开记录。 |
| F49 | 重复豁免 validator 将英文重复词作裸子串匹配，会把 `against` 中的 `again` 误判为 repeated-waiver signal，进而要求无关 Tooling Gap Debt。 | 新增 behavior fixture 先 red 后 green；英文词元边界修复保留真实 repeated/again、中文、明确次数和同类计数语义。 |
| F50 | `WM-20260722-selector-contract` 的有界 candidate manifest 将通用 `run_behavior_evals.py` 作为受控文件；D8 为豁免 parser 新增回归后证明，从当前工作区重算 digest 会把无关改动混入历史单控制项候选。 | 四份既有 control 现绑定 immutable candidate commit；verifier 继续覆盖文件集篡改和 candidate-revision 篡改。未来候选必须新建 preregistration，不得刷新旧 digest。 |

## Root Cause Decision

模型能力是放大器，不是独立根因。正式证据只识别同一 requested model 内的配置效应，不能把历史高成本直接归咎于模型升级。

治理顺序应为：

1. 先修 hook/selector correctness，建立真实或明确标注推断的基线；
2. 拆分 program 与 current slice，合并三文件解析但不消除高风险验证语义；
3. 复用证据、分层验证、收窄默认上下文与 hook；
4. 将 AGENTS/skills/references 收敛成薄入口与可消融 Gate Card；
5. 默认 `focused + medium`，仅按风险升级 reasoning/full workflow；
6. 不默认启用 A2 式多代理、MCP 写入、自动索引或常驻编排，直到能证明真实收益、合规与 all-agent telemetry。

## Unknowns and Limits

- requested model 被 CLI 接受，但未独立验证后端模型身份；
- baseline 是 host-conditioned，隔离是 operational 而非 OS-enforced；
- A2 根 usage 是下界，不能估算 aggregate token 或账单；
- `n=4` 只提供重复 pilot 证据，不作总体显著性结论；
- 后续结构减法对真实业务质量、返工与发布风险仍需业务项目复测。
- 本批已修复非 Stop stdin EOF 等待；但尚未量化不同规模项目的 hook 事件频率、Stop 扫描耗时或提醒有效性。
- 本轮静态审计不能单独量化不同规模项目的 Stop 扫描延迟或各文档的真实 token 占比。
- 外部资料跨模型、工具和组织环境，不可直接外推为本仓库的固定节省比例。
- quant 试点只有本地 wall-time 和 workflow/project 契约结果；没有模型 token、质量、返工、人工等待、all-agent telemetry 或真实 Codex hook feature flag 成功状态。
- quant 当前保持试点时验证过的 overlay；本次 source pre-commit hardening 不自动向业务项目复制，避免在未重新限定项目范围时扩大写入。
- D8 只有 P4-R2 已归档命令墙钟下限（732.331 秒）；没有配对 baseline、完整任务时长、token、返工、人工等待或 all-agent telemetry，不能形成净成本或默认路径推广结论。

## Decisions

- 维持“工作流减法 + 风险自适应 reasoning + telemetry”的路线，不通过全局降模型掩盖结构问题。
- A1/A3 的正式负收益信号与 A2 的 reject 作为后续 starter-pack 改造约束。
- 已将 `planning-hook.py` 的 stdin 读取限制到 `stop` 事件，dispatcher 只为 `pre-bash|stop` 捕获 payload，并用 PTY smoke 作为回归目标。
- 本批已在用户授权的 `/home/lsy/quant` 更新 local full workflow overlay；没有修改其业务源码、项目知识 references、.gitignore、数据、部署配置或生产系统。全局 Codex Home 和 `kxslyy_2` 未修改。
- 采用“薄安全内核 + fast/focused/assured 三档路径 + 按失败模式启用的接力阶段 + 有界可选适配器”作为后续目标架构；完整边界见 `2026-07-22-workflow-cost-optimization-design.md`（v2）。
- 最终权威设计改由 `2026-07-22-harness-workflow-final-architecture.md` 承担；v2 保留为历史设计/实验解释基线。
- 采用 reference-only Control Ledger，统一记录稳定组件的独立失败模式、触发、证据、成本、冲突和消融/到期；它不成为 runtime gate 或状态源。
- `2026-07-22-harness-workflow-modernization.md` 的 Task 2–8.5 已完成；后续任何项目迁移仍以独立的路径、profile、允许命令、数据/生产边界与 rollback owner 授权为硬边界。
- Task 2 采用纯标准库 selector contract helper，维持 selector 的 workflow-reference 边界；prompt 不获得不可逆路由授权，预算估算保持 inferred 标记。
- Task 3 采用单一 bounded read-only snapshot grammar；它只提供 state facts/status/digests，不授予路由、验证通过或状态修复权限。
- Task 4–6 采用“唯一验证 owner + Gate Card 按需加载 + assist/full 显式 profile”的减法策略；保留敏感命令 guard 和 release/high-risk 语义，不把流程简化为无边界默认。
- Task 7 采用 current-first、never-merge 的兼容窗口；Capability Card 只验证准入，不改变任何权限或启用外部能力。
- Task 8.1–8.3 采用单控制项、逐 route、配置绑定的实测推广口径；当前 hook 为 `narrow`，selector/snapshot/skill thinning 的成本结论均为 `retain-explicit-trial`，不虚构真实业务收益。
- `cost-improved` 不是 `non-regression` 的同义词：在完整测量下必须至少有 target route 明确改善且所有 route 无退化；telemetry 缺失仍只能输出 `inconclusive`。
- Capability Card 只接受 canonical kebab-case scope、真实且未过期的 UTC expiry，并拒绝 limits/isolation 中的 secret、token、credential、cookie、API/private key 与 `.env` 上下文；这仍是准入校验，不授予工具或写权限。
- partial current-task snapshot 只能传递 source-status/待确认信号，不能提供 routing facts 或 full-hook 完成结论；严格 migration validator 的全文件读取是独立验证路径，不是默认上下文扩张。
- assured 保留为完整性、授权、high/release 与外部交付风险的条件能力；D8 不触发默认路径升级。重复豁免英文信号统一经词元边界入口解释，避免文案词内片段造成严格路径假阻断。
- digest-bound control 的漂移必须先经过 standard behavior 路径确认；既有 preregistration 的 baseline 与 candidate 都必须绑定 immutable revision。通用测试 host 的后续变化不能刷新旧 candidate digest；要测量新源必须新建 control。

## Durable Artifacts

- `docs/superpowers/specs/2026-07-25-generic-harness-benchmark-design.md`
- `docs/superpowers/specs/2026-07-19-real-task-flow-tax-model-amplification-audit-report.md`
- `docs/superpowers/specs/2026-07-21-workflow-cost-ab-experiment-results.md`
- `docs/superpowers/specs/2026-07-22-workflow-cost-optimization-design.md`（v2）
- `docs/superpowers/specs/2026-07-22-harness-workflow-final-architecture.md`
- `docs/superpowers/plans/2026-07-22-harness-workflow-modernization.md`
- `starter-pack/project/.agents/references/harness-components.md`（reference-only Control Ledger）
- `starter-pack/profiles/full/project/.agents/scripts/verify-planning-hook-protocol.py`
- `starter-pack/project/.agents/scripts/context_selection_contract.py`
- `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json`
- `starter-pack/project/.agents/scripts/current_task_snapshot.py`
- `starter-pack/project/.agents/evals/behavior/test_current_task_snapshot.py`
- `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json`
- `starter-pack/project/.agents/references/validation-coverage-map.md`
- `starter-pack/project/.agents/references/workflow/gate-cards.md`
- `starter-pack/project/.agents/scripts/state_compat.py`
- `starter-pack/project/.agents/scripts/validate-capability-card.py`
- `docs/superpowers/specs/2026-07-22-harness-modernization-experiment-governance-results.md`
- `docs/superpowers/specs/2026-07-22-quant-full-profile-pilot.md`
- `docs/superpowers/specs/2026-07-23-d8-workflow-effectiveness-pilot.md`
- `docs/superpowers/plans/2026-07-23-d8-pilot-follow-up.md`

## Knowledge Promotion

| target | decision | source | trust level | refresh when | reason |
|---|---|---|---|---|---|
| starter-pack references / templates | already-promoted | 最终架构与 Control Ledger | medium | 用户授权 Batch 1，或真实业务复测改变结论 | 已将 reference-only 台账结构写入 starter-pack；未改变运行时默认行为。 |
| Batch 1 / Task 1 hook 协议 | already-promoted | PTY red/green、临时 full overlay smoke、source self-check | high | Codex hook payload 协议、shell/Python runtime 或 full overlay 变化时 | 已实施事件化 payload、busy marker 与可部署 PTY regression；仍需后续测量实际 hook 成本。 |
| Batch 1 / Task 2 selector contract | already-promoted | Task 2 CLI behavior、modularization/overlay checks、source self-check | high | selector schema、routing authority或预算语义变化时 | 已写入共享 helper、AGENTS 边界和 eval fixture；无索引器或默认扫描副作用。 |
| Batch 2 / Task 3 current-task snapshot | already-promoted | parser contract、109-case modularization suite、source self-check | high | 根三文件 grammar、full hook/selector/validator consumer 或 byte budget 变化时 | 已统一读取 grammar 和 installed dependency；不写入状态、不做冲突修复。 |
| Task 4–6 validation/context/hook narrowing | already-promoted | owner-map、Gate Card、PTY/dirty/redaction fixtures、temporary full overlay | high | validation layer、Gate Card digest、hook protocol/fingerprint 或 profile manifest 变化时 | source-level behavior 已验证；实际 token/wall 收益仍需 paired telemetry。 |
| Task 7 compatibility/capability admission | already-promoted | current-first conflict and card permission-invariance fixtures | high | migration window、state paths、card schema/trust/scope 变化时 | 仅治理本地 read fallback 和 admission；不启用工具或权限。 |
| Task 8.1–8.3 measurement governance | already-promoted | explicit measurement coverage contract and dated decision record | high | model/config/environment/telemetry scope、route set 或 outcome grader 变化时 | 防止错误推广结论；不产生实测业务收益。 |
| Task 8.4–8.5 quant 本地试点 | defer | 授权包、哈希回滚清单、迁移/full smoke/项目测试和 3× wall-time 对照 | medium | 固定模型/配置的真实任务 telemetry、fast 稳定回归或真实 hook 运行时状态变化时 | 试点已完成且 full overlay 可保留在该项目；只有 assured 本地 smoke wall-time 改善，暂不推广 token 或跨项目成本结论。 |
