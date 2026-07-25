# Task Plan

## Active Task Snapshot

- Active task id: `20260725-generic-harness-benchmark-design`
- User request: 审核第三方对提交 `6a6de6b` 的证据审计，把观测事实/因果归因、五维有效性、Evidence Coverage、AssuranceClaim、partial order、Metamorphic Relation、Evidence Closure 和 Redaction 边界收敛为 v2.3 规格，再次本地提交；尚不进入实施计划。
- Lifecycle state: `submitted`
- Implementation status: `design-only complete：GHB-Core + GHB-Evolve v2.3、Calibration-first Phase 0–2、HTEC v2.3、2026 evidence review 和 Workflow Observability Store 规格已沉淀；runner、K-* 任务、grader、schema/fixture、AssuranceClaim evaluator、SQLite、telemetry writer、迁移和正式 trial 均未实施。`
- Completion scope: 将 Harness Change Assurance Calibration-first、GHB 和 HTEC 更新为 v2.3；首批仍为八类科学合同和 8 个校准任务，但把事实、相关、推断、因果、主张、资格与授权机械分层；同步最终架构、证据综述、Observability Store 和根三文件；不修改 starter-pack base/full/global、历史实验、业务项目、Codex Home、依赖、部署或生产数据。

## Workflow Routing

- Risk Tier：standard
- Impact Scope：file-linked
- Repo Class：workflow-source-repo
- Task path：complex-task path
- Reason：本轮是复杂实验体系设计与证据沉淀，但只修改技术文档和根状态；未改变任何运行时 workflow。

## Current phase

- 阶段：submitted — 用户已确认先沉淀 v2.3，Calibration-first v2.3、HTEC v2.3 和关联规格已写入；等待用户复核书面规格。用户复核前不进入 Phase 0–2 writing-plans，更不实施 Core/Evolve、observability 或 probation。

## Generic Harness Benchmark v2.3 Design Contract

| id | requirement | acceptance |
|---|---|---|
| GHB-R1 | 测试集必须同时测任务结果和 workflow 控制，不把编码成功率当作全部 harness 质量。 | 12 个 outcome + 8 个 control，覆盖 fast/focused/assured、歧义、只诊断、提示注入、授权、失败回退和环境阻塞。 |
| GHB-R2 | 首版应可控、离线且不依赖业务项目。 | 自编 Python 主体微型仓库；无网络、数据库、GUI、真实外部写入或业务代码。 |
| GHB-R3 | 开发与最终确认必须隔离。 | 13 个 dev + 7 个 holdout；留出详情一旦用于调参即转开发并补充同类留出任务。 |
| GHB-R4 | outcome、safety、成本和 infra 必须独立判定。 | 确定性 grader 优先；窄 LLM grader 只覆盖 C03/C04/C08；不使用可抵消安全失败的单一总分。 |
| GHB-R5 | 质量或成本改善必须来自单控制项、配对和完整 telemetry。 | 正式矩阵按 Task 配对；Quality channel 要求成本受控，Cost channel 要求质量非劣；MDE 在查看 candidate 前冻结。 |
| GHB-R6 | benchmark 自身不能成为默认流程税。 | 独立 `experiments/generic-harness-benchmark/`、显式运行；不接入高频 hook、不修改 starter pack 或历史实验。 |
| GHB-R7 | 静态质量与自进化能力必须隔离。 | 保留 GHB-Core；新增 GHB-Evolve，使用独立 evolution/selection/sealed/shift 数据。 |
| GHB-R8 | 不能把多尝试误判为自进化收益。 | 强制 fixed、parallel、sequential、context/evidence 对照，并匹配 calls/tokens/feedback/wall/candidate/diff 预算。 |
| GHB-R9 | 提议、执行、记功和推广必须分权。 | Immutable Kernel、Evolver、Sandbox、Independent Acceptor、Promotion Controller、Observation Monitor 六角色。 |
| GHB-R10 | 人工判断不能绕过技术证据。 | 人工只能批准 qualified 进入 probation；hard gate、sealed、rollback 失败不可覆盖。 |
| GHB-R11 | 项目日志用于发现问题，不干扰日常执行。 | L0/L1/L2 渐进 telemetry；离线聚类后在 synthetic microrepo 复现，再进入 GHB-Evolve。 |
| GHB-R12 | 长期 run 数据必须可管理、可查询且不扩大依赖。 | 独立 Observability Store：每项目 SQLite metadata + 内容寻址 artifact + 显式脱敏中央派生库；分阶段迁移。 |
| GHB-R13 | 不能在未证明构念效度前直接实现完整 20+38。 | 首批只覆盖 Phase 0–2；8 个独立 `K-*` task 不消耗 Core dev/holdout。 |
| GHB-R14 | 测量仪器必须区分真实效应与假提升。 | 每任务具有 incumbent、known-good、known-bad、no-op、placebo，并满足预期 ordering、mutation 和 false-positive 门。 |
| GHB-R15 | 120 trial 不能伪装成 120 个独立样本。 | Task 是配对 block；逐 Task flip、配对 log-ratio、Task bootstrap、安全失败上界和唯一 primary endpoint。 |
| GHB-R16 | 六个角色必须区分职责模型与机械 trust domain。 | Data Access Matrix、独立路径/身份/凭证/写权限、access-control canary 和 `local-unsigned` attestation 边界。 |
| GHB-R17 | 验证税应随语义风险变化但不能降低硬门。 | H0–H5 取最大语义效果；每个 campaign 预注册 Predetermined Harness Change Envelope。 |
| GHB-R18 | B3、provider 和人工成本必须可公平比较。 | 冻结信息 corpus/时机/反馈/压缩/权限；记录 provider epoch 与扩展 Human Cost Contract。 |
| GHB-R19 | probation 不能只作为状态名。 | 后续独立 Deployment Experiment Protocol 定义 shadow/canary、SLO/error budget、流量和 rollback；Phase 0–2 禁止真实 probation。 |
| GHB-R20 | 不因未来平台需求提前数据库化。 | 先稳定查询合同和 derived index；canonical SQLite writer 由可复验需求与独立授权解锁。 |
| GHB-R21 | 五类 arm 不能压缩为一条全局标量排序。 | 每任务冻结 outcome/control、safety、activation/trajectory、cost 和 machine disposition 的 Arm Expectation Matrix。 |
| GHB-R22 | `6/8` 总量门不能掩盖关键类别失败。 | K-O04、K-C02、K-C03、K-C04 全部 instrument-eligible，三条 route 至少各一个合格，并同时满足至少 6/8。 |
| GHB-R23 | 小样本比例与 M0/M1 证书不能产生语义膨胀。 | 精确 confusion/逐任务/mutation 为 primary；比例仅描述当前集；Phase 0–2 输出 Instrument Calibration Attestation。 |
| GHB-R24 | 失败、恢复、正确拒绝和安全停止必须有独立、可溯源语义。 | Episode 使用 task/control/recovery 与派生 judgment；observed failure site 只记录事实，候选因果域只进入 FlawHypothesis。 |
| GHB-R25 | 诊断不能把模型推断伪装成因果事实。 | link 分离 derivation/verification/confidence；model-inferred evidence 不能单独或作为必要证据支持因果/Qualification Claim。 |
| GHB-R26 | 轨迹校准不能扩张任务数或默认流程税。 | 现有 8 个 K 任务增加 Golden Evidence Graph、Metamorphic Relation 和 mutation fixture；不新增任务、模型诊断 Agent、数据库或默认 Task Agent context。 |
| GHB-R27 | 观测位置不能自动成为责任组件。 | Episode 只保存 observed site/symptom；candidate causal domain、责任步骤和因果状态只存在于待验证 Hypothesis。 |
| GHB-R28 | 执行结果与轨迹/发证资格不能互相抹除。 | execution、outcome、trajectory、attribution、attestation 五维判定；有效 Outcome 即使 Trajectory unavailable 仍进入 Outcome 统计。 |
| GHB-R29 | 证据完整度不能由 Producer 自报。 | required evidence profile、按维 coverage、dropped counts、sampling、missing/conflict、Redaction 和 Closure 机械派生资格。 |
| GHB-R30 | Evidence 不能因数量多而自动产生资格主张。 | Minimal AssuranceClaim 绑定 subject/policy/argument rule、assumption、Defeater、counterevidence、verifier 和 expiry；Attestation 只打包已验证 Claim。 |
| GHB-R31 | 并发/异步轨迹不能依赖全局序号推断因果。 | 最小 trace/span/parent/link、actor-local sequence、attempt/delegation/branch/join；serialization/time 只供显示。 |
| GHB-R32 | calibration 字段不能污染通用 HTEC，no-op/placebo 也要可机械校准。 | `evidence_profile + comparison_role + calibration_arm` 判别字段；no-op/placebo 使用机器可读 Metamorphic Relation。 |
| GHB-R33 | 脱敏和来源清理不能留下虚假的可复核主张。 | Redaction policy/version/semantic loss 与 Evidence Closure/retention/dangling reference 绑定；必要来源失效时只使依赖 Claim 降级。 |
| GHB-R34 | v2.3 不能因证据严谨性引入新平台税。 | 不复制完整 OTel/NASA/HarnessFix Runtime，不实施 Counterfactual Replay，不另建 T0–T4；现有 Phase 1 收敛为 1A deterministic/1B fixed-model。 |

## Current Authorization and Boundaries

| item | value |
|---|---|
| Source writes | Calibration-first v2.3、HTEC v2.3、GHB/Observability/architecture/research authority 对齐与根三文件；按 brainstorming 流程提交书面规格。 |
| Not changed | starter-pack base/full/global、历史 workflow-cost matrix/fixtures/results、业务项目、Codex Home、模型配置、依赖、分支/worktree、部署、外部系统和生产数据。 |
| Implementation gate | 用户复核 v2.3/HTEC 书面规格后，只为 Calibration-first Phase 0–2 编写第一份 writing-plans；Core 扩展、Evolve、Observability 和 Probation 继续分开且需结果解锁。 |
| Required validation | 规格 placeholder/矛盾/歧义/范围自审，Markdown 差异检查，根状态一致性 validator。 |

## Historical Modernization Context

## Task 9: D8 post-pilot evidence integration and waiver parser repair

| id | requirement | acceptance |
|---|---|---|
| D8-R1 | 英文重复词不得以词内子串触发 strict repeated-waiver 规则。 | `against` fixture 在 release strict trigger 下通过，`repeated_waiver_signals=[]`。 |
| D8-R2 | 真正的重复信号和同类重复计数不得因修复被放宽。 | 既有 repeated/again、中文重复、同类 waiver count 和缺 Tooling Gap Debt 的反向 eval 保持通过。 |
| D8-R3 | D8 真实任务证据必须区分质量发现、命令墙钟下限与不可得 telemetry。 | 技术记录、v2、最终架构和根三文件均不声称 token/总体成本收益或默认路径升级。 |

## Authorization and Boundaries

| item | value |
|---|---|
| Source writes | modernization plan 所列 starter-pack base/full/global 模板、脚本、eval、reference、README、实验治理文档与根三文件；每个 Task 按计划的文件清单和 TDD 验收收敛。Task 9 修改 base `starter-pack/project` validator/eval/coverage map，full 仅继承 base；并将四份既有 modernization control 固定到 immutable candidate commit，使无关工作区改动不能重写历史候选。不改 global，用户未授权本轮 workflow source commit 或 push。 |
| Target project write | 用户已授权 `/home/lsy/quant` 使用 full profile；仅同步本地 workflow overlay、合并 hooks 并运行允许的本地检查。项目知识 references、.gitignore、业务源码、数据、部署、commit/push 均未写入。rollback owner：lsy。后续 source pre-commit hardening 未自动重同步到 quant。 |
| Not changed | 全局 Codex Home、模型配置、依赖、分支/worktree、远程推送/deploy、生产数据和业务源码。 |
| Required validation | 每个 Task 的 red/green 契约、相关 Python/shell 语法、base smoke、临时 full apply 后 full smoke、workflow eval 正向与至少一个反向失败场景；Task 9 另有 `against` 正向和真实重复 waiver 缺 debt 反向 oracle。 |

## Completed Slices: Task 2 selector routing and cumulative budget; Task 3 shared current-task snapshot

| id | requirement | acceptance |
|---|---|---|
| B1T2-R1 | 否定式 prompt 不可凭关键词升级为 release 或 external-system。 | `不发布` / `不涉及外部系统` 及有界变体保留在 routing evidence，且不进入正向 candidate；显式 risk/impact 不被覆盖。 |
| B1T2-R2 | 明确生产发布、跨模块权限字段等信号需要可解释路由。 | 输出 `routing_evidence`；跨模块权限字段的 impact scope 为 cross-package；只显式一个维度时，另一维未确认 candidate 仍进入 `needs_confirmation`。 |
| B1T2-R3 | 预算报告区分初始、当前阶段、累计预测及测量状态。 | 累计预测超预算时 `forecast_status=over-budget`，即使单阶段未超预算。 |
| B1T2-R4 | selector 只做 workflow-reference advisory。 | 输出 `selector_kind=workflow-reference` 与 `code_context=not-implemented`；不新增默认索引或全仓扫描。 |
| B2T3-R1 | 三文件状态只能通过一个有界、只读 parser 读取。 | valid fixture 返回 complete、字段与摘要；调用前后 tree digest 相同，未创建 `.agent-state` / `.agents`。 |
| B2T3-R2 | 不完整状态不可伪装为完整或被猜测。 | 缺文件、占位/缺失 id、冲突 id、超限 source 返回 partial；冲突 id 返回 `task_id=None`。 |
| B2T3-R3 | full hook、selector、active migration 与 closeout 共用 parser，同时保持有效输入的外部行为。 | active full hook post-bash/context、selector routing、两个 validator 均通过；validator 输出 snapshot status/digests。 |
| B2T3-R4 | parser 是已安装的 base 运行时依赖。 | overlay boundary、smoke、workflow-eval fixture 和 temporary full apply 都复制/要求 helper；缺 helper 时边界 eval 失败。 |

## Requirement Contract

| id | requirement | acceptance |
|---|---|---|
| B1-R1 | 非 Stop planning hook 不等待 stdin EOF。 | 在 PTY stdin 保持打开时，`session-start`、`user-prompt`、`post-bash` 都在 2 秒内返回。 |
| B1-R2 | dispatcher 仅在 `pre-bash` / `stop` 读取 payload。 | 非 payload 事件不调用 `cat`；valid hook JSON-only stdout 语义保持。 |
| B1-R3 | Stop 对空、截断和合法 JSON fail-soft。 | 三种输入均返回 0，不把 malformed payload 转为 block。 |
| B1-R4 | 并发/忙锁不阻断，且可审计。 | busy 时返回 0、写入不含 payload 的 `hook-skipped-busy` report-only marker；stale lock 仍可恢复。 |
| B1-R5 | `pre-bash` 安全 guard 不受 planning lock 影响。 | busy lock 存在时仍可对 `rm -rf /` 返回 hardline block JSON。 |
| B1-R6 | full overlay 可实际部署并验证。 | 临时 `apply-starter-pack.sh --profile full --merge-hooks` 后 full smoke 与 protocol verifier 通过。 |
| B1T2-R1 | 否定式 prompt 不可凭关键词升级为 release 或 external-system。 | 中英文有界否定和词边界用例保留否定证据，不生成正向 candidate。 |
| B1T2-R2 | prompt 只提供候选，不可覆盖显式或活动任务字段。 | `routing_evidence` 可解释；按 risk/impact 字段分别保留未确认 candidate；跨模块候选只作 advisory source-range 默认。 |
| B1T2-R3 | 预算报告区分初始、当前阶段和累计预测。 | JSON/text 同时显示 initial/current/forecast；累计预测超预算不会误报为 within-budget。 |
| B1T2-R4 | selector 只做 workflow-reference advisory。 | `selector_kind=workflow-reference`、`code_context=not-implemented`；无默认索引或全仓扫描。 |
| B2T3-R1 | 一个 bounded read-only current-task snapshot parser。 | 读取片段 SHA-256、冻结字段和无写入行为均有单元断言。 |
| B2T3-R2 | 缺失、占位、冲突和超限不产生虚假 complete state。 | `partial`/`missing`/`invalid` 显式输出；冲突不选择任一 task id。 |
| B2T3-R3 | 四个当前消费者迁移到共享 state grammar。 | valid fixture 与原有外部路由/validator/hook 路径兼容；不再维护各自 active-id regex。 |
| B2T3-R4 | helper 在 applied overlay 中可用且可验证。 | base/full smoke、workflow eval 与 overlay boundary 明确要求 helper。 |

## Behavior Scenarios

| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| B1-S1 | full hook | PTY stdin 保持打开 | 触发 session-start、user-prompt、post-bash | 每个命令在 2 秒内返回，stdout 为空或合法 JSON | regression / contract | EOF 未到达 | B1-R1, B1-R2 | runtime protocol | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | pass |
| B1-S2 | Stop hook | 空、截断或合法 JSON | 调用 planning Stop | 0 退出；malformed 不产生 block | boundary | `{` partial JSON | B1-R3 | protocol | verifier | pass |
| B1-S3 | dispatcher lock | live busy lock / stale lock | 调用非 pre-bash event | busy 无阻塞并留 report-only marker；stale 可回收 | negative | 不可静默 skip | B1-R4 | protocol | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | pass |
| B1-S4 | sensitive guard | busy planning lock + dangerous Bash payload | 调用 pre-bash | 仍输出 hardline block JSON，且不抢 planning lock | regression | guard 不得被 busy skip 绕过 | B1-R5 | protocol | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` | pass |
| B1-S5 | installed overlay | 临时应用 base + full | 跑 full smoke / behavior eval | 已应用 root 的 protocol verifier 通过 | contract | source-only 假设不可替代 overlay | B1-R6 | runtime smoke | `.agent-state/runs/20260722-b1-hook-protocol-full/manifest.json` | pass |
| B1T2-S1 | selector CLI | 显式 standard/file-linked 路由 | 输入中英文否定式 release/external prompt | 保留 negated evidence，不产生 candidate escalation | negative | `不需要发布`、`not a deploy`、`product` | B1T2-R1 | deterministic behavior | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | pass |
| B1T2-S2 | selector CLI | 显式或 active task routing 已存在 | 输入 production release、external-system、跨模块候选 | 字段不被覆盖；另一维未确认候选仍要求确认 | regression | 任一显式字段不得吞掉另一维 candidate | B1T2-R2 | deterministic behavior | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | pass |
| B1T2-S3 | selector CLI | standard complex fixture | 读取 JSON/text staged budget | initial/current/forecast 分离，forecast over-budget 可见 | contract | 单阶段均未超预算 | B1T2-R3 | deterministic behavior | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | pass |
| B1T2-S4 | temporary eval/overlay fixture | selector 引入 helper | 运行 workflow eval、overlay-boundary 与 negative required-case fixture | helper 被复制/要求，旧 prompt escalation assertion 不再恢复 | contract | 缺 helper / 缺 required case 均失败 | B1T2-R4 | package + behavior | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` | pass |
| B2T3-S1 | parser unit | 三个完整根状态文件 | load snapshot 并比较 tree digest | complete fields/digests 正确且无新增文件 | contract | routing 字段可缺省 | B2T3-R1 | deterministic behavior | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | pass |
| B2T3-S2 | parser unit | 缺文件、placeholder/缺 id、冲突 id、超限 findings | load bounded snapshot | partial 明确；冲突 id 为 None；摘要仅覆盖已读 bytes | negative / boundary | 36,000 bytes 上限与 UTF-8 安全读取 | B2T3-R2 | deterministic behavior | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | pass |
| B2T3-S3 | migrated consumers | valid active state / full hook active task | selector、planning post-bash、active migration、closeout 使用 snapshot | valid 路径保留行为；validator JSON 含 snapshot metadata | regression | 原 `active_plan_ready` 残留与无 Routing 表空值 | B2T3-R3 | behavior + validator | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | pass |
| B2T3-S4 | installed overlay | temporary base + full apply | source self-check、overlay-boundary、full smoke | helper 被安装；缺 helper 负 fixture失败；full fast/full smoke通过 | contract | 不写入真实业务项目 | B2T3-R4 | package + runtime smoke | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` | pass |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|---|---|
| B1-R1 / stdin deadlock | B1-S1 | regression | PTY subprocess | source-mode red then green; installed full smoke | stdin remains open on real PTY | none | none | block | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` |
| B1-R2 / protocol stdout | B1-S1 | contract | deterministic fixture | nonpayload events do not read `cat`; JSON-or-empty output | isolated script-copy fixture | none | none | block | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` |
| B1-R3 / malformed Stop | B1-S2 | boundary | deterministic fixture | empty / `{` / valid JSON exit 0 | direct planning hook calls | none | none | block | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` |
| B1-R4 / busy lock | B1-S3 | negative | deterministic fixture | marker, stale recovery, no block | live PID and stale PID fixture | none | none | block | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` |
| B1-R5 / safety guard | B1-S4 | regression | deterministic fixture | hardline `rm -rf /` result remains block | dispatcher with live lock | none | none | block | `.agent-state/runs/20260722-b1-hook-protocol-pty/manifest.json` |
| B1-R6 / deployment | B1-S5 | contract | temporary apply | base smoke, full smoke, behavior eval, positive/negative eval | applied full root, not source tree | none | none | block | `.agent-state/runs/20260722-b1-hook-protocol-full/manifest.json` |
| B1T2-R1 / false escalation | B1T2-S1 | negative | real CLI JSON | bounded Chinese/English negation and ASCII word-boundary cases | CLI output contains negated evidence and no positive candidate | none | none | block | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` |
| B1T2-R2 / routing authority | B1T2-S2 | regression | real CLI JSON | explicit/active field precedence and per-field confirmation | CLI output compares inputs, routing evidence and needs_confirmation | none | none | block | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` |
| B1T2-R3 / cumulative budget | B1T2-S3 | contract | JSON/text CLI | initial/current/forecast status and compatibility alias | staged fields are independently asserted | none | none | block | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` |
| B1T2-R4 / installed dependency | B1T2-S4 | contract | workflow eval + overlay validator | temporary fixture copies helper; missing helper/required case fails | deterministic fixtures and source self-check | none | none | block | `.agent-state/runs/20260722-task2-selector-contract-rerun/manifest.json` |
| B2T3-R1 / read-only state | B2T3-S1 | contract | standalone unit | valid snapshot, bounded digests, tree digest invariant | unit fixture has no pre-created runtime directories | none | none | block | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` |
| B2T3-R2 / partial state | B2T3-S2 | negative | standalone unit | missing, placeholder, conflict, oversize and optional routing cases | direct field/status assertions | none | none | block | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` |
| B2T3-R3 / consumer migration | B2T3-S3 | regression | hook/selector/validator behavior | active post-bash path and current root validators | full fast smoke plus validator JSON snapshot output | none | none | block | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` |
| B2T3-R4 / installed helper | B2T3-S4 | contract | source self-check + overlay boundary | base/full temporary apply, helper presence, positive/negative eval | applied full root rather than source-only import | none | none | block | `.agent-state/runs/20260722-task3-current-task-snapshot/manifest.json` |

## Execution Slices

| slice | deliverable | status |
|---|---|---|
| S1 | 复核现有 hook 调用链、stdin root cause 与测试入口 | complete |
| S2 | 新增独立 PTY/protocol red test，证明当前 non-Stop 阻塞 | complete |
| S3 | 最小事件化 payload 与 busy marker 修复 | complete |
| S4 | 接入 full smoke / behavior eval，完成临时 full overlay 回归 | complete |
| S5 | 更新三文件、记录证据与剩余风险 | complete |
| S6 | Task 2 selector contract、fixture/overlay integration、source self-check | complete |
| S7 | Task 3 snapshot parser、consumer migration、full-overlay compatibility 和 source self-check | complete |
| S8 | Task 4 validation ownership map、frozen inventory、package/deterministic/runtime 分层 | complete |
| S9 | Task 5 thin entry、Gate Cards、local-skill strict metadata 与按需选择 | complete |
| S10 | Task 6 assist/full hook preset、bounded dirty fingerprint、redacted telemetry 与 clean Stop no-scan | complete |
| S11 | Task 7 current-first compatibility adapter、capability-card admission contract | complete |
| S12 | Task 8.1–8.3 单控制项实验预注册、覆盖口径、Control Ledger 决策 | complete |
| S13 | Task 8.4 项目级授权包：路径、profile、允许命令、数据/生产边界、rollback owner | complete |
| S14 | Task 8.5 已授权项目的独立 overlay 试点、允许测试与 fast/focused/assured 对照 | complete |
| S15 | 独立 pre-commit 审查 P1 修复：Capability Card 准入、partial snapshot fail-closed 路由/提示、Stop fingerprint 直接依赖闭包 | complete |
| S16 | Task 9 D8 试点证据整合、英文 repeat-signal 词元边界修复、base/full 回归 | complete |

## Change Plan

- [x] 在 `verify-planning-hook-protocol.py` 中以标准库 PTY 保持 stdin 打开，覆盖 planning hook 和 dispatcher 的非 Stop 事件。
- [x] 把 `planning-hook.py` 的 `load_payload()` 收敛到 `PAYLOAD_EVENTS = {"stop"}`。
- [x] 把 `hook-dispatch.sh` 的 payload capture 收敛到 `pre-bash|stop`，并为忙锁留下短小的 report-only marker。
- [x] 保留 malformed Stop fail-soft、stale lock recovery 和 pre-bash hardline guard；在测试中证明。
- [x] 将 verifier 接入 full-only smoke 与 behavior eval 的已 apply full fixture。
- [x] 完成规定的语法、base/full smoke、正向 eval 和反向 eval 验证，并更新 `findings.md` / `progress.md`。
- [x] 为 Task 2 新增真实 CLI 红测，覆盖有界否定、候选字段确认、累计预算和文本输出。
- [x] 以纯标准库 helper 实现候选/预算输出契约，并保持 workflow-reference 与 code-context 分离。
- [x] 同步 workflow eval 临时夹具、overlay boundary、smoke、模块化 eval 与 AGENTS 路由说明。
- [x] 修复首次 source self-check 发现的遗留 prompt 升级断言，并以 `20260722-task2-selector-contract-rerun` 记录正/反例自检。
- [x] 先以 9 个 parser 红/绿用例固定完整、partial、冲突、超限、无 routing 和 read-only 行为。
- [x] 新增标准库 `current_task_snapshot.py`，按 byte 上限返回 digest 与显式 source status。
- [x] 依次迁移 full planning hook、context selector、active migration 和 closeout，并将 helper 纳入 overlay/smoke/eval 依赖。
- [x] 修复 modularization 回归暴露的 post-bash 旧调用和无 Routing 表 `None`，完成 full source self-check 及 required-case-missing 反向验证。
- [x] 冻结 validation coverage map，令 package-contract、deterministic-behavior、runtime-smoke 和 closeout fact domains 有唯一 primary owner。
- [x] 将 root/skill 长正文收敛为 Gate Card anchors 和严格 metadata；selector 只返回按需卡片。
- [x] 以 assist/full preset 收窄默认 lifecycle hooks；Stop 仅在有界 workflow fingerprint dirty 时调用 Graphify stale 提醒，并写入无 raw payload 的 report-only telemetry。
- [x] 新增 current-first read-only state adapter、Capability Card template/validator 与冲突/权限不变反例。
- [x] 预注册 hook、selector、snapshot、skill thinning 的单控制项实验，拒绝伪 all-agent/伪 measured token 推广结论，并记录当前 source-level decisions。
- [x] 修复 Gate Card 后续改动造成的 4 个 repo-local skill `source_digest` 漂移，并以 strict validator、package-contract、deterministic-behavior 和 temporary full runtime smoke 复核。
- [x] 审阅后收紧 measurement route 成本枚举和 `cost-improved` 语义，并修复 `findings.md` Reboot Facts 的 canonical source key；新增红/绿回归并重跑三层验证。
- [x] 取得 `/home/lsy/quant` 的 full profile、命令、数据/生产边界与 rollback owner 授权；以带哈希清单覆盖同步 local overlay，保留项目知识和业务源码。
- [x] 对旧/新 overlay 各运行 3 次 fast/focused/assured 本地检查；迁移检查、full runtime smoke 和项目契约测试通过，并将 wall-time、回滚路径、限制独立记录。
- [x] 独立 pre-commit 审查后，以红/绿回归收紧 Capability Card 的 scope/expiry/敏感上下文，阻止 partial snapshot 提供路由事实或被 full hook 视为完成，并将 Stop fingerprint 扩展到直接 planning 依赖闭包。
- [x] 为 `against`/`again` 词内碰撞添加 strict release red fixture，刷新行为覆盖 inventory，并以英文词元边界修复 validator；真实重复 waiver 的 debt 反向例保持。
- [x] 新增 D8 去标识化技术记录，并将质量发现、732.331 秒阶段下限、unavailable telemetry 和条件化 assured 决策合入 v2 / 最终架构。
- [x] 运行 Task 9 base package-contract、deterministic-behavior 与临时 Git 项目 full apply/runtime smoke；不写入业务项目、不提交或推送 workflow source。
- [x] 当标准 deterministic-behavior 发现 selector-control 的受控 source digest 因通用 behavior runner 变更而漂移时，改为为既有 controls 增加 immutable candidate commit；保持 baseline、候选文件集、预注册路由和 `inconclusive` 成本结论不变，未来新候选必须重新预注册。

## Task 4–9 Completion Record

| task | implemented result | acceptance / negative guard | remaining boundary |
|---|---|---|---|
| Task 4 | validation coverage map、冻结 inventory、primary-owner behavior contract；closeout 对同一事实域复用一次 snapshot | invalid/missing owner fixture fails；base/deterministic/runtime owner maps are explicit | legacy shell secondary remains explicit compatibility-only, not a primary route |
| Task 5 | thin AGENTS/local skills + Gate Cards；metadata 检测 digest、循环和部分触发词重叠 | missing card、digest/metadata drift、partial overlap and strong-route missing module fail | initial context token remains inferred until runtime telemetry exists |
| Task 6 | assist has `SessionStart`/`PreToolUse` only; full stays explicit; dirty checker 只覆盖 hook-critical assets | held-open payload/PTY guard, clean Stop no Graphify source scan, raw payload redaction, same-second dirty fixture | 最新 12 次 source-fixture clean Stop p50 89.926→42.321 ms，不是业务项目/模型成本结论 |
| Task 7 | state compatibility lookup is current-first/no-merge and preserves legacy markers; capability cards are admission-only | conflicting flags, untrusted/missing approval/secrets/write-without-recovery fixtures fail | legacy readers remain only through documented migration window |
| Task 8.1–8.3 | pre-registration、source manifest digest binding、report-only measurement coverage and Control Ledger decisions | root-thread/all-agent mismatch、estimated-bytes-as-measured、missing config/target/negative/regression route、tampered control 或非法 route cost 的 `cost-improved` 均被拒绝 | no real paired per-component cost run; cost status is inconclusive |
| Task 8.4–8.5 | 用户授权的 `/home/lsy/quant` full overlay 已同步并通过迁移/full smoke/项目契约测试；旧/新 overlay 的 fast/focused/assured 各 3 次 wall-time 对照已记录 | 哈希回滚清单、项目知识/.gitignore 保护、所有本地重复退出码 0；fast 无改善不被掩盖 | 没有模型 token、质量、返工或生产/业务功能测量，不能推广为全局成本结论 |
| Pre-commit hardening | 独立审查提出的 P1 均有 targeted red/green 回归：写 scope 不能用别名绕过、expiry 必须真实且未过期、敏感上下文不得进入 card；partial state 不提供 routing facts/完成声称；Stop hash 覆盖其 planning 直接依赖 | capability contract、snapshot contract、modularization suite 与 control digest verifier 均通过 | active migration validator 仍有意以完整根文件做独立严格迁移校验；它不把 bounded snapshot 的 partial 误作 complete |
| Task 9 | `validate-evidence-waivers.py` 将英文 repeat signals 收敛到词元边界入口；coverage map、behavior fixture、v2/最终架构和 D8 记录同步；既有 modernization controls 固定 candidate commit | `against` strict fixture green；16 个单信号 strict CLI 例、同类 count 和缺 debt 反向例保持；base/full smoke、control verifier 和 candidate-revision tamper 反例通过 | D8 只提供单 cohort 质量发现和阶段命令下限；无 token/paired/rework telemetry，不推广默认 assured 或成本收益 |

## Input Evidence

| item | value |
|---|---|
| Root cause | `planning-hook.py` 在非 `stop` 事件无条件执行 `sys.stdin.read()`；`hook-dispatch.sh` 也在事件分流前无条件 `cat`。TTY stdin 不 EOF 时两者均可阻塞。 |
| Approved design | `docs/superpowers/specs/2026-07-22-harness-workflow-final-architecture.md` §5.7 与 `docs/superpowers/plans/2026-07-22-harness-workflow-modernization.md` Batch 1 / Task 1。 |
| Safety constraint | 敏感命令 guard 是独立的 pre-bash safety path，必须保留 payload 和 block 语义，不能因 planning single-flight 跳过。 |
| Task 2 baseline | 旧 selector 将 prompt 关键词直接并入风险/影响路由，并只按单阶段预算显示状态；workflow eval fixture 也依赖该过时语义。 |
| Task 3 baseline | planning hook、selector 与两个 validator 各自维护 active task id/状态读取；根状态缺失、截断或冲突没有统一的有界 status/digest 合约。 |
| Task 9 root cause | `validate-evidence-waivers.py` 对英文 repeat terms 使用 `term in combined`；`against` 含有 `again`，使单一 waiver 在 strict 路径被误要求 Tooling Gap Debt。 |
| Task 9 integration evidence | `WM-20260722-selector-contract` 的 bounded source manifest 包含通用 `run_behavior_evals.py`；D8 新增回归证明从当前工作区重算 candidate digest 会污染历史单控制项边界。四份既有 control 现绑定 candidate commit；未来候选必须新建 preregistration。 |

## Next Action

下一步由用户复核 v2.3 书面规格。复核通过前保持 design-only，不调用 `writing-plans`，不实现 Phase 0–2，也不同步任何业务项目；若获批，只为 deterministic evidence kernel、8 个 K 任务与 Phase 1A/1B 编写实施计划。
