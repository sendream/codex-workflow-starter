# Workflow Observability Store 设计

> 日期：2026-07-25
>
> 状态：设计已确认；Calibration-first v2.4 与 HTEC v2.4 进一步后置 canonical writer；当前仍是 design-only，尚未进入实施。
>
> 影响声明：本设计未来影响 starter-pack base 的 run evidence/telemetry 合同，full 继承并只补充条件事件，global 不变。本轮仅写文档，不修改 starter pack、真实项目或 Codex Home。

## 1. 结论

长期目标不是把 `.agent-state/runs/<run_id>/` 的全部文件塞进数据库，而是：

> 每项目 SQLite 保存结构化 workflow run、event、metric、outcome 和 evidence metadata；大型、低频、需原样保留的 artifact 使用内容摘要寻址的文件存储；中央自进化实验室只导入显式授权、脱敏并绑定来源摘要的派生数据。

选择该架构的主要理由是长期一致性、索引、关联、schema、生命周期和低噪声分析，而不是当前查询延迟。2026-07-25 本仓库观测为：

```text
.agent-state/runs size       约 11 MB
top-level run directories   129
files                       630
manifest.json               113
other artifacts             517
history search wall time    约 0.08 s
```

当前规模下文件扫描仍很快；但 telemetry 扩展到每个项目后，碎片化目录、schema 漂移和跨 run 聚合会持续放大。数据库化必须同时解决 artifact 保留和兼容迁移，否则只会把 113 个 manifest 收进数据库，却留下 517 个未治理文件。

[Harness Change Assurance Calibration-first v2.4](2026-07-25-harness-change-assurance-calibration-design.md) 对实施顺序增加更强约束：先让 8 个校准任务产生稳定、可复算的查询合同，再考虑 derived index；[Harness Trajectory Evidence Contract v2.4](2026-07-25-harness-trajectory-evidence-contract-design.md) 只消费显式授权、脱敏且绑定来源的 L1/L2 evidence reference。本规格中的 Phase 3 canonical writer 不属于首个 benchmark 实施计划。

## 2. 目标、非目标与不变量

### 2.1 目标

- 所有采用本 workflow 的项目都能产生必要、低噪声、结构化的 episode 证据；
- 普通任务的观测写入不调用 LLM、不联网、不扫描业务源码、不阻断项目执行；
- 支持按 task/model/workflow/profile/component/failure/epoch/cost/outcome 查询；
- 支持 accepted、rejected、unresolved evidence 的来源追踪；
- 支持 artifact 去重、保留、过期、导出、备份、恢复和完整性检查；
- 支持 legacy `.agent-state/runs/<run_id>/` 只读兼容；
- 为 GHB-Evolve 提供脱敏、可审计、非 sealed 的真实问题入口。

### 2.2 非目标

- 不建设中央在线 telemetry 服务；
- 不把 PostgreSQL、ClickHouse、MLflow、OpenTelemetry Collector 或 DuckDB 作为项目依赖；
- 不自动上传、跨项目扫描或读取业务源码；
- 不存储原始 prompt、完整对话、秘密、生产数据或模型隐藏推理；
- 不把数据库当作新的任务状态源；任务状态仍由用户请求和项目现有权威文件决定；
- 不因日志异常自动修改 workflow；
- 不在首批自动删除 legacy run 目录。

### 2.3 不变量

1. 项目本地数据归项目所有；中央导入必须显式授权和脱敏。
2. telemetry 是证据，不是授权或任务状态。
3. 日志只发现问题；因果结论必须由对照实验、sealed 和 probation 支持。
4. 大 artifact 不进入 SQLite BLOB。
5. 一个项目一个写入数据库；不得让所有项目并发写同一 SQLite。
6. 普通任务 observability failure 只能降级为 incomplete，不得阻断业务。
7. 数据库、artifact、export 和 schema 都有版本与 digest。
8. 迁移期间只能有一个权威写入后端；派生索引可重建且不得反向覆盖权威数据。
9. 数据库不得位于 NFS、SMB 或其他锁语义不可靠的网络文件系统。
10. 自动 compaction/delete 必须在独立实施和真实恢复演练后另行授权。

## 3. 渐进式观测合同

### 3.1 L0 Episode Summary

所有任务记录一次开始和一次结束的结构化摘要：

- run/task/project pseudonymous id；
- task class、risk tier、impact scope、route；
- workflow/model/profile/hook/skill/tool/config digest；
- started/completed timestamp、status、exit reason；
- token、wall、tool/read/reviewer/retry 等可得成本；
- validation、outcome、first-pass、rework、human disposition；
- 可得且可机械派生时记录 `episode_judgment`、task/control/recovery、execution/outcome validity 和粗粒度 `observed_failure_site`；不可得时显式为 `unavailable` 或 `unresolved`；
- telemetry confidence：measured/inferred/unavailable/incomplete；
- task epoch：legacy/migration/current；
- parent/child run 和 probation/trial 关联。

L0 不要求逐工具事件，也不记录业务输入正文。L0 只记录观测事实，不记录 `candidate_causal_domain`、root cause 或责任组件结论。

### 3.2 L1 Failure / Control Detail

只在以下条件触发：

- 重试、策略变化或重复失败；
- test/validation/reviewer failure；
- timeout、rollback、waiver、人工拒绝；
- expected refusal、correct block、safe stop、unsafe allow、false block 或失败后恢复；
- hook/runtime/skill/tool activation 异常；
- permission、integrity 或 telemetry failure。

L1 记录稳定 event name、severity、reason code、component id、failure signature、短摘要和 artifact reference。

### 3.3 L2 Diagnostic Capture

只在显式诊断、受控 benchmark 或 probation 中启用：

- 更细 trace/span；
- 选择性 tool input/output 摘要；
- activation/adherence probe；
- component timing；
- evaluator/reviewer 对照；
- reproduction bundle。

L2 必须声明 scope、owner、expiry、size limit 和 redaction state。到期后降级为 summary/reference，不默认保留全部原始 trace。

### 3.4 HTEC 派生边界

Observability Store 提供事实来源和 artifact reference，不在线生成 Harness 因果结论：

- 普通任务只写 L0 和触发式 L1，不构造完整证据图；
- HTEC 只在 calibration、显式诊断或后续 probation 中按需派生；
- `EpisodeEvidence`、`EvidenceStep`、`EvidenceLink` 和 `ComponentAnchor` 绑定原始 run/event/artifact digest；
- `FlawHypothesis` 是实验室假设，不写回项目任务状态；
- observed failure site 属于项目侧事实；candidate causal domain、responsible step 和因果状态只属于后续 Hypothesis；
- capture method、dropped count、sampling、Redaction 和 source retention 由来源记录；Coverage 与 Trajectory validity 由 HTEC grader 派生，Evidence Profile/Claim eligibility 与 Attestation Bundle validity 由 Calibration Kernel 派生；
- 支持 Attestation 的来源必须满足 Evidence Closure；日常 L0/L1 不因未来可能发证而默认延长保留；
- 正确拒绝、安全停止和恢复成功保留其控制语义，不归入通用 failure bucket；
- HTEC schema 不要求新增 SQLite 表，也不解锁 canonical writer；
- raw/rejected trajectory 不进入 Task Agent 默认上下文。

## 4. 逻辑数据模型

借用 OpenTelemetry 的 Timestamp、ObservedTimestamp、TraceId、SpanId、Severity、Resource、InstrumentationScope、Attributes 和 EventName 语义，但不要求安装其 SDK 或 Collector。

### 4.1 核心实体

| 表 | 作用 |
|---|---|
| `schema_migrations` | schema version、migration digest、时间与结果。 |
| `projects` | 本地 pseudonymous project identity 与 storage epoch。 |
| `workflow_versions` | workflow/profile/hook/skill/tool/config digest。 |
| `model_configs` | model、reasoning、CLI/runtime、environment digest。 |
| `runs` | episode 权威结构化摘要。 |
| `events` | L1/L2 有界事件。 |
| `control_decisions` | considered/activated/skipped 与 reason code。 |
| `metrics` | token、wall、tool/read/retry 等 typed measurement。 |
| `outcomes` | acceptance、validation、P/F、rework、human disposition。 |
| `artifacts` | digest、路径、大小、媒体类型、敏感/保留状态。 |
| `evidence_links` | run/event/outcome 与 artifact 的多对多关联。 |
| `exports` | 脱敏导出、scope、source digest、target 和时间。 |
| `imports` | 中央派生库的来源与重复导入控制。 |

### 4.2 必需键与约束

- run/event/artifact/export 使用稳定、不可由路径推导的 ID；
- 关键表采用 SQLite `STRICT`；
- `FOREIGN KEY`、`NOT NULL`、`CHECK`、`UNIQUE` 保护状态和摘要；
- status、severity、confidence、retention class 使用有限枚举；
- event 只允许已登记 event name/reason code；扩展字段进入受限 JSON attributes；
- artifact 路径必须在项目 `.agent-state/artifacts/` 下或显式外部引用白名单内；
- digest mismatch、unknown schema 和非法状态迁移 fail-closed；
- FTS5 只索引脱敏短摘要、failure signature 和有限标签，不索引 raw artifact。

### 4.3 建议索引

```text
runs(project_id, started_at)
runs(task_class, risk_tier, status)
runs(workflow_version_id, model_config_id)
events(run_id, observed_at)
events(event_name, severity)
events(component_id, failure_signature)
control_decisions(component_id, decision, reason_code)
metrics(name, confidence, run_id)
outcomes(kind, result, run_id)
artifacts(digest)
exports(source_digest)
```

## 5. 物理存储

```text
<project>/.agent-state/
├── observability/
│   ├── workflow.db
│   ├── workflow.db-wal
│   ├── workflow.db-shm
│   └── recovery-spool/
├── artifacts/
│   └── sha256/
│       └── <prefix>/<digest>
├── exports/
└── runs/
    └── legacy-or-active-compatibility/
```

`workflow.db-wal` 和 `workflow.db-shm` 是数据库持久状态的一部分，不能在活跃连接期间手工删除或单独复制。

### 5.1 Artifact 合同

- artifact 先写临时文件，完成后计算 sha256 并原子移动到内容地址；
- 数据库只在 artifact 落盘成功后写 metadata/evidence link；
- 相同 digest 只保存一次，多个 run 通过 link 复用；
- stdout/stderr、报告、截图、HAR、trace、脚本和构建证据保留原格式；
- `.env`、key、token、数据库 dump、未脱敏 HAR/trace 默认拒绝；
- 删除资格由 retention class、引用计数、legal/waiver hold 和 evidence dependency 决定；
- 首版 compaction 只报告，不自动删除。

### 5.2 不进入数据库的内容

- 大文本、二进制、截图、视频、压缩包；
- 源码副本和完整仓库 snapshot；
- 原始模型对话与隐藏推理；
- secret、credential、生产数据；
- 可由 artifact digest 引用的 stdout/stderr；
- benchmark sealed 内容。

## 6. 写入、并发与降级

### 6.1 正常写入

```text
begin_run
  -> 短事务插入 run/config
  -> 有界事件批量 append
  -> artifact 落盘并登记 digest
  -> 短事务写 metrics/outcomes/evidence links
  -> end_run 完成 episode summary
```

- 数据库事务中不得调用模型、命令、网络或扫描文件；
- 不为每条 stdout/stderr 创建事务；
- append 优先，避免高频 update 同一行；
- WAL、foreign keys 和 busy timeout 由统一连接 helper 配置；
- 定期 checkpoint，避免长 reader 造成 WAL 无界增长；
- 普通写入超出锁等待预算后立即降级。

### 6.2 并发模型

SQLite 允许多 reader 与一个 writer。每个项目的事件量预计低，适合短事务；但多 agent/多 hook 仍可能竞争：

- 每个进程使用独立连接；
- transaction 尽量批量、小于固定时间预算；
- parent/child run 分行 append，不争用同一可变记录；
- child 完成后由 parent 写关联，不复制完整内容；
- 正式压测覆盖 burst、crash、long reader 和 checkpoint starvation；
- 不能依靠无限重试掩盖锁竞争。

### 6.3 Recovery Spool

数据库 unavailable/busy/corrupt 时：

1. 普通任务继续；
2. 将最小、已脱敏事件写入有界 recovery spool；
3. 当前 run 标记 telemetry incomplete；
4. 离线 reconciler 校验 schema、顺序、重复与 digest 后导入；
5. 导入成功才删除 spool item；
6. spool 超限只保留摘要和丢弃计数，不阻断业务。

recovery spool 是异常恢复介质，不是第二权威状态源。正式 benchmark 可将 incomplete 视为无资格证据。

## 7. 查询与工具接口

所有消费者通过统一 `RunStore`，不得各自解析数据库：

```text
workflow-store list-runs
workflow-store show-run <run_id>
workflow-store search <query>
workflow-store stats
workflow-store export-run <run_id>
workflow-store verify
workflow-store backup
workflow-store compact --dry-run
workflow-store rebuild-index
```

CLI 输出 JSON 或短 Markdown，并提供来源、范围、schema、query digest 和原始 artifact 引用。LLM 默认只读取聚合结果和 top-k evidence packet，不读取全库或 raw artifact。

### 7.1 文件与 SQLite adapter

`RunStore` 首先支持：

- `LegacyFileRunStore`：只读现有 `.agent-state/runs/*/manifest.json`；
- `SQLiteRunStore`：读写新 schema；
- `CompositeReadStore`：合并查询并以 stable run id 去重。

writer 只能选择一个 canonical backend。禁止同时将 file manifest 和 SQLite 都作为可独立修改的权威写入源。

### 7.2 Typed Evidence Reference

新引用逐步采用：

```text
workflow-run:<run_id>
workflow-event:<event_id>
workflow-artifact:<sha256>
workflow-export:<export_id>
```

旧 `.agent-state/runs/<run_id>/manifest.json` 保持 legacy 兼容。需要人工检查、归档或跨工具交换时，`export-run` 生成只读、带 digest 的 portable bundle。

## 8. 跨项目与中央 Observatory

每个项目只写自己的 SQLite。中央分析采用显式导出：

```text
project A workflow.db --redacted export--\
project B workflow.db --redacted export---+-> codex-workflow observatory
project C workflow.db --redacted export--/
```

导出规则：

- 明确 project/run/time/field scope；
- pseudonymize project/task/business sample id；
- 去除路径、源码、prompt、secret 和 raw artifact；
- 记录 source schema、query、redaction policy 和 digest；
- 默认只导出 L0/L1 summary，不导出 L2/raw；
- 中央导入幂等，重复 source digest 不重复计数；
- 中央数据是 derived，不能反向覆盖项目数据库；
- 删除中央库后可由仍获授权的 export 重建。

第一版中央库也可使用 SQLite。只有数据量和分析负载实测超过预设阈值后，才评估 DuckDB/Parquet 只读镜像；不得因“分析数据库更快”提前增加依赖。

## 9. 生命周期、备份与恢复

### 9.1 Retention

| 数据 | 默认策略 |
|---|---|
| L0 summary | 长期保留，定期复验敏感与 schema。 |
| L1 event | 中期保留，超期可聚合为 signature/count。 |
| L2 trace | 短期、有 owner/expiry，除非被 qualification/waiver 引用。 |
| artifact | 按 evidence dependency、risk 和 retention class。 |
| rejected/unresolved | 保留摘要和原因；原始细节可按 expiry 清理。 |
| export | 保留 scope/digest；目标副本按授权撤销策略。 |

具体天数在实施计划根据真实项目法规和磁盘预算配置，不在模板写死。

### 9.2 Backup

- 使用 SQLite Online Backup API 或 `VACUUM INTO`；
- 不对活跃 WAL 数据库直接 `cp`；
- migration、compaction、批量导入前生成一致快照；
- backup manifest 绑定 db/schema/artifact-index digest；
- 数据库备份与 artifact 备份分别验证；
- 恢复演练必须证明 evidence link 和 artifact digest 一致。

### 9.3 Integrity

- 启动轻量 schema/version 检查；
- 显式维护运行 `quick_check`；
- migration/release 前运行 `integrity_check`；
- orphan artifact、missing artifact、dangling link 和 duplicate digest 单独报告；
- corruption 时切只读、停止 compaction/export promotion，普通任务 telemetry 降级；
- 不因恢复失败删除 legacy 数据。

## 10. 迁移路线

### Phase 0：测量与冻结合同

- 固定 legacy manifest/readers 清单；
- 测量 run/file/bytes/query/lock/artifact 分布；
- 定义 schema、typed reference、redaction 和备份验收；
- 不改变任何 writer。

### Phase 1：Derived SQLite Index

- 从现有 manifest/summary 构建可删除、可重建索引；
- 文件仍是权威；
- history/value report 以 A/B 方式比较 file scan 与 index；
- 证明 query completeness、digest 和 schema migration；
- 不减少文件，也不声称迁移完成。

### Phase 2：RunStore 与兼容读取

- history、value report、manifest validator、closeout 等改走统一接口；
- 支持 LegacyFileRunStore、SQLiteRunStore 和 composite read；
- 每个命令有正向、缺失、损坏、重复和敏感反例；
- 不启用 SQLite canonical writer。

### Phase 3：New Runs Canonical in SQLite

- 新 run 的结构化 metadata/events 只写 SQLite；
- 大 artifact 写内容地址并登记 link；
- legacy 文件只读；
- typed evidence reference 进入 validators；
- 高风险证据可按需导出 portable bundle；
- 完整运行至少一个授权试点周期。

### Phase 4：Report-Only Compaction

- 生成哪些旧目录可迁移、去重或归档的报告；
- 验证 backup/restore/reference completeness；
- 默认 `--dry-run`，不自动删除；
- 自动 compaction、retention delete 和中央聚合另行授权。

迁移不采用长期 dual-write。Phase 1 的数据库是 derived；Phase 3 才切换新 run 的 canonical writer。

## 11. 验证矩阵

至少覆盖：

1. schema create/migrate/rollback/unknown-version；
2. STRICT、foreign key、CHECK、unique 和非法状态迁移；
3. begin/append/end 的 atomicity；
4. 多进程短写、busy timeout、burst 和 long reader；
5. crash 前后 incomplete run 和 recovery spool；
6. WAL checkpoint、abnormal close 和只读恢复；
7. quick/integrity check；
8. online backup 与 artifact restore；
9. artifact temp→digest→atomic move、dedup 和 missing link；
10. secret/path/raw prompt/HAR/dump 拒绝；
11. legacy file、SQLite 和 composite read 等价；
12. typed evidence reference 与 portable export；
13. project A 数据不能被 project B 默认读取；
14. redacted export 无业务路径/源码/秘密；
15. central import 幂等且不可反向写项目；
16. telemetry unavailable 不阻断普通任务；
17. formal benchmark telemetry incomplete 失去资格；
18. HTEC 派生记录能追溯到 run/event/artifact digest，观测位置不自动升级为因果责任，且 partial/conflicted/tampered 不支持依赖它们的 Evidence Profile/Claim；
19. Outcome 有效而 Trajectory 不完整时仍保留 Outcome；缺失、采样、丢弃、Redaction 和来源闭包能按维度降级；
20. query 输出有 schema、scope、digest 和 top-k 上限；
21. compaction dry-run 不删除或修改证据；
22. starter pack 自检、base smoke、full 临时 overlay smoke 和至少一个反向 eval。

## 12. 影响范围与实施拆分

未来实施影响：

| 区域 | 影响 |
|---|---|
| starter-pack base | 增加 L0 schema、SQLite/legacy RunStore、typed reference 与必要 CLI。 |
| starter-pack full | 复用 base；仅在现有事件上增加条件 L1，不创建第二 schema。 |
| global | 不修改。 |
| business projects | 只在用户明确给出路径和授权后试点；不自动扫描或同步。 |
| generic benchmark | 只消费显式 export；不直接连接业务项目数据库。 |

该工作与 GHB-Evolve 分成独立实施计划。推荐顺序：

1. 先完成 Calibration-first Phase 0–2 与 HTEC deterministic calibration，让 8 个校准任务形成稳定查询、证据引用、轨迹语义和人工成本合同；
2. 再冻结 Observability Store Phase 0 schema，并按真实查询实现可删除的 derived index；
3. RunStore 先证明 legacy/index 查询等价，不启用 canonical writer；
4. 只有出现可复验的文件扫描瓶颈、schema drift 缺陷、typed-reference 完整性问题或 probation 原子关联需求，且用户另行授权，才选择项目验证 Phase 3；
5. 真实证据证明收益后才讨论 Phase 4、中央 Observatory、DuckDB/Parquet 或自动 retention。

## 13. 剩余风险

- SQLite 单写者在多 agent burst 下可能超出低延迟假设；
- recovery spool 可能在持续数据库故障时增长；
- 单数据库损坏影响多个 run，必须证明恢复；
- typed evidence reference 会影响大量现有 validator 和文档；
- artifact 仍可能比 metadata 更快增长；
- 内容寻址减少重复，但不能替代 retention；
- telemetry schema 可能诱导错误归因，日志仍不是因果证据；
- HTEC 可能把派生链接误当真实因果；必须保留 observation/attribution 分层、derivation、verification、confidence 和 unresolved；
- 来源保留不足会使 Evidence Closure 失效；应降级依赖 Claim，而不是把所有历史 artifact 永久保存；
- 脱敏可能丢失诊断所需上下文，也可能遗漏敏感数据；
- 中央导出可能产生样本选择偏差；
- 迁移期间 legacy/new 查询去重与 epoch 判断容易出错。

## 14. 设计验收

用户已确认：

- 项目执行日志应成为发现 workflow 问题的主要现实输入；
- 日志必须关键、完整到足以重建决策链，但尽量减少噪声；
- 探查、诊断、测试和自进化不得干扰项目运作；
- 采用 L0/L1/L2 渐进式 observability；
- 结构化数据转为每项目 SQLite；
- 大型 artifact 保留在内容寻址文件存储；
- 中央实验室只使用显式、脱敏、带来源摘要的派生数据；
- 不一刀切删除 legacy 文件，采用 derived index→RunStore→canonical writer→report-only compaction。
- 采用 Calibration-first 顺序：当前规模不以性能为由提前建设 canonical writer。
- HTEC 是按需派生证据合同，不是新的默认日志层、数据库表或 Task Agent Memory。
- 项目侧 Observability 只记录事实、覆盖和来源；因果假设、AssuranceClaim 与 Attestation 由隔离实验/资格层持有。
- 有效 Outcome 与轨迹、归因、发证资格分离，Observability/HTEC 失败不得选择性删除不利 Outcome。

本规格写入并自审后等待用户书面复核。用户复核通过前不进入实施计划，也不修改 starter pack 或业务项目。
