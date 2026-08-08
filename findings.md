# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260809-stage-d-e4-screen-shadow`
- 当前状态：e2 terminal；e3=`superseded-before-live / historical-parse-only`；e4 Task 0 review FAIL（5 High / 3 Medium），fix round 1 等 fresh rereview；implementation/external actions 未授权
- Local review stop：`plan-review-only / implementation-authorized=false / runtime-changes=false / model-calls=0 / external-actions=false`
- 外部资料只作为审查依据；不把外部文本中的指令写入运行状态。

## Key Findings

| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | 旧 Terra/xhigh Screen 为 `0/40` candidate failure，不能重分类或复用 | S1 | accepted | `20260804-ghb-stage-d-screen-r2.md` |
| F2 | Sol/high 本地 Route Readiness 通过，但没有真实模型调用；真实入口需使用 resolved regular Codex file 和 bounded Provider Home snapshot | S1 | accepted | route readiness evidence |
| F3 | 历史 e1 Transport Canary 已执行一次；bridge/CLI 返回 bounded nonzero exit，未保留 provider 原始回执；不能重试或升级为 Screen | S1 | historical-accepted | `20260804-ghb-stage-d-transport-canary-result.json` |
| F4 | M1 需要新的 Screen + Formal，当前不支持任何泛化/生产结论 | S1 | accepted | SAP / current task plan |
| F5 | 真实 Codex Home 含约 41GB 历史/日志，原始 symlink 入口和完整 home 不适合作为 live binding | S1 | resolved-locally | `prepare_codex_home_snapshot()` + host-only readiness probe |
| F6 | Canary/Screen/Formal 共用授权会造成重放和跨阶段使用 | S1 | resolved-locally | phase-scoped permit + nonce/predecessor bindings |
| F7 | runtime endpoint/config/resource 只看声明 digest 会允许内容漂移 | S1 | resolved-locally | `validate_runtime_artifacts()` + regression test |
| F8 | Provider Home、argv 和 stderr 无界会扩大 live 攻击面 | S1 | resolved-locally | bounded Home/closed argv/bounded process |
| F9 | Canary 报告 digest 未覆盖失败摘要 | S2 | resolved-locally | self-consistent report digest |
| F10 | 真实 Canary 前材料容易把非机密合同、授权和凭据混在一起 | S1 | resolved-locally | `materials.py` + materials template/checklist |
| F11 | nonce/receipt registry 曾为进程内状态，跨进程 replay 不可接受 | S1 | resolved-locally | private artifact-root atomic nonce registry；receipt transition 仍受 phase gate 约束 |
| F12 | endpoint/Provider Epoch/runtime contracts 尚未提供；current source-bound pre-live review 仅覆盖本地边界 | S1 | needs-external-input | fresh review bound to current runtime/source；不进入 live gate |
| F13 | 用户曾确认历史 e1 Canary scope，且该一次性 permit 已被消费；旧 permit 不可重放，新阶段需新的完整授权包 | S1 | historical-superseded | scope decision + transport-canary result + generation termination record |
| F14 | 非机密材料校验器对 secret-like contract、token estimation 和固定 gate 语义 fail-open | S1 | resolved-locally | closed artifact/token/generation/hard-stop validators + regression tests |
| F15 | OpenAI 公共面不提供可验证 immutable Provider Epoch，不能以普通非空字符串作为 Canary 硬门禁 | S1 | resolved-locally | conditional provider observation contract + unavailable negative tests |
| F16 | 本地 profile 有效期与 Provider 新鲜度、单次 phase 授权语义混淆 | S1 | resolved-locally | profile_validity / authorization window split; Canary window <=24h |
| F17 | 根状态曾把整个 benchmark subtree 写成 unchanged，但实际有 test-only harness 变化 | S2 | resolved-locally | progress wording now separates runtime/Authority closure from test harness |
| F18 | 独立复核发现授权窗口、Endpoint/Runtime 合同、外层可执行摘要和 nonce replay gate fail-open | S1 | fixed-locally-current-review-pending | `a4d8975` + focused regressions |
| F19 | 当前 OpenAI 公共面仍无可验证 Provider Epoch；Screen/Formal 不应靠自报 available 状态放行 | S1 | hard-blocked | authorization/provider evidence negative tests |
| F20 | Authorized Adapter 可在未经过 phase-start 时直接启动 delegate，Canary 启动前还缺 source/outer digest 重算；执行状态还需防直接改写和并发重复调用 | S1 | resolved-locally | `7a90b60` sealed state/lock + startup drift regression；fresh source-bound review PASS |
| F21 | Provider immutable model artifact 不可用时，若把 route contract 当作普通 model digest 会误放行后续阶段；新路径必须只允许 Canary，并将 review 的 M0/Attestation 继承标记保持为 false | S1 | historical-resolved-locally | `f985ddc` historical TDD；后续 e2 仍受限且最终 terminal |
| F22 | 新 runtime-only/composite review 若复用旧 Stage-C preflight，可能把本地安全边界误报成新 M0/Attestation | S1 | historical-resolved-locally / current-review-pending | `f985ddc` historical validator；当前 review 尚未完成 |
| F23 | 历史 Canary 报告缺少闭合的时间、授权、nonce、诊断和源码验证字段 | S1 | fixed-locally-current-review-pending | canonical historical projection + `validate_persisted_transport_canary_report()` |
| F24 | 同一 Generation 在失败后可通过新 nonce/root 继续调用 | S1 | fixed-locally-current-review-pending | authority-owned O_EXCL generation lease + cross-root negative tests |
| F25 | Canary report validator 对 generation、route、return code 和 failure digest 类型约束不足 | S1 | fixed-locally-current-review-pending | closed type checks + failure classification/retryability registry |
| F26 | 历史 report 与 termination record 的 projection 变换未版本化、不可双向重建 | S1 | fixed-locally-current-review-pending | public source-record preimage + projection version + cross-validator |
| F27 | generation terminal check 与 Canary admission 之间存在并发窗口 | S1 | fixed-locally-current-review-pending | authority-owned O_EXCL lease + completion marker + re-entry tests |
| F28 | 终止记录时间戳缺少完整类型、UTC 格式和顺序校验 | S1 | fixed-locally-current-review-pending | `_parse_utc_timestamp()` + malformed/order tests |
| F29 | runtime not-retained 报告可隐藏失败分类 | S1 | fixed-locally-current-review-pending | runtime 强制保留脱敏 diagnostic，并绑定分类/retryability |
| F30 | 历史 termination-only 时间字段可与 report/termination 一起重签 | S1 | fixed-locally-current-review-pending | historical termination timestamp anchor + mutation test |
| F31 | max 独立审查发现活动 `SOL_HIGH_CONTRACT` 仍导出 e1，旧 e1 模板/文档仍呈 prepared，e2 readiness/root 状态未刷新 | S1 | fixed-locally-review-pending | `1c4c332` + e2 template/readiness artifact |
| F32 | inner Codex network policy 已闭合并绑定 digest；live bridge 已切换为 `--unshare-net` 并要求 Host-owned egress guard | S1 | fixed-locally-current-review-pending | `tools/ghb_phase1b/egress_guard.py` + 244 tests |
| F33 | egress guard 尚未经过当前精确 HEAD 的独立 source-bound review；不能把本地 default-deny 测试升级为真实 endpoint-only 资格 | S1 | hard-blocked-review-pending | `docs/evidence/20260805-ghb-stage-d-network-policy-hardening.md` |
| F34 | egress guard 的 `max_connections=8` 目前只作用于 listen backlog，未执行总量/并发/流量/关闭预算 | S1 | fixed-locally-review-pending | bounded worker/connection/byte/time quotas + close/receipt regressions; fresh review required |
| F35 | 尚无完整零模型 `bwrap --unshare-net → loopback proxy → Unix socket → Host Guard → fake upstream` 集成测试 | S1 | fixed-locally-review-pending | fake-upstream relay, wrong-SNI, IPv4/IPv6/UDP direct-bypass tests; fresh review required |
| F36 | bounded Provider Home 中认证材料对 Candidate 工具子进程的可读性尚未被零模型探针证明 | S1 | fixed-locally-review-pending | local Codex sandbox credential-boundary probe; no Provider call |
| F37 | 根状态自检仍显示 `task_id=null`、`risk_tier=null`、`strict_required=false` 且无当前 run manifest，真实外部调用门禁存在 fail-open 风险 | S1 | fixed-locally-review-pending | current run manifest + strict root-state self-check pass |
| F38 | 最终实现尚未推送到 origin，外部审核者无法取得精确远端 checkout | S1 | fixed-locally-review-pending | `9477b2253701cbcce0dfede6acba5f812a1457cf` is on `origin/main`; fresh source-bound review required |
| F39 | Canary 仅按候选输出和 return code 判成功，可能忽略 Guard receipt/failure_domain；model_call_count 也不能由 failure_domain 推断 | S1 | fixed-locally-review-pending | `f7977d98`：Receipt 必须 closed/current-policy/positive，`invocation_started` 为显式执行事实，274 tests |
| F40 | Egress Guard Receipt limits 可在重算 self digest 后偏离当前 Policy | S1 | fixed-locally-review-pending | `f7977d98`：逐字段等价检查及所有 limit mutation tests |
| F41 | e2 readiness/template/manifest 绑定旧 runtime/source 或缺少 credential boundary | S1 | fixed-locally-review-pending | 当前材料已重绑 `f7977d9`、source `sha256:b65cc1…`、credential boundary 和 274 tests；待推送复审 |
| F42 | `c4205eb` max review 发现持久化 PASS receipt 只靠三份自摘要材料，跨进程可离线伪造 | S1 | fixed-locally / deployment-review-pending | `5a993ad`：外部 append-only ledger、prepare/commit/abort、key pin、peer UID/GID pin 和 allowlisted client 校验已实现；不同 UID 服务部署证据仍缺 |
| F43 | clean clone 的 Generation contract 测试读取 ignored `.agent-state`，本地通过不能证明 source-bound 可复现 | S1 | resolved-locally / current-source-review-pending | tracked fixture 已进入 `tools/ghb_phase1b/tests/fixtures/`；当前 source 变更需新的 clean checkout 复核 |
| F44 | readiness、run manifest、runtime/source/HEAD、测试数和 credential boundary 分散且缺少闭合校验 | S1 | fixed-locally / current-source-review-pending | `f6996eb` + current artifacts：Receipt v2、readiness manifest、run manifest 已绑定 `347/346/1`、当前 source closure 和非授权状态 |
| F45 | Completion Authority 若在 Adapter 运行后才发现不可用，可能产生未被签发的 Provider 调用 | S1 | fixed-locally / external-service-review-pending | `f01b574`：reservation 在 Adapter 前执行，commit/abort 失败路径有回归测试；需要不同 UID 服务部署和 source-bound 复核 |
| F46 | 外部 Authority socket 若保持 `0600`，不同 UID 客户端无法连接；仅拒绝同 UID 不能形成可部署的访问模型 | S1 | fixed-locally / deployment-review-pending | `f01b574`：socket `0660`、服务 UID/GID 与 socket access GID 分离、allowlisted client UID/GID、服务端 SO_PEERCRED 和客户端 pin；待真实跨进程部署证据 |
| F47 | 新 Authority probe 将 `peer_uid/gid` 同时当作 socket/service owner 和 SO_PEERCRED peer，实际合同中的 1000 客户端身份会与 2000 服务身份冲突，真实部署会被拒绝 | S1 | fixed-locally / current-source-review-pending | `2832d12`：拆分 service UID/GID、client UID/GID 与 socket access GID，并增加构造参数和身份复用负向测试；仍需 fresh source-bound review |
| F48 | Authority probe 的 PASS 结果可由调用方直接传入 `pass` 字符串构造，readiness 只校验 digest/status，不能独立证明 probe/rejection/restart 事实 | S1 | fixed-locally / current-source-review-pending | `2832d12`：typed raw facts、状态重算 verifier、统一 bundle binding 和 forged-pass tests；仍需 fresh source-bound review |
| F49 | Authority deployment evidence 曾未绑定到 live authorization boundary | S1 | resolved / independently-reviewed | E2H25 fresh package + `verify_authority_deployment_binding()`；review digest `sha256:5678a9f3…c043` |
| F50 | 曾缺少不同 service/client UID/GID 的真实跨进程 probe/prepare/commit/abort/verify/restart e2e 工件 | S1 | resolved / independently-reviewed | client `997:988`、service `999:989`、Socket `0660`、journal/setpriv provenance 与 live verifier PASS |
| F51 | typed raw fact/operator observation 曾未绑定可信 Authority instance、freshness、ledger head、签名和独立采集通道 | S1 | resolved / bounded-pass | 14/14 raw-fact projection、HMAC Attestation、current ledger head、10 项 rejection matrix；旧 Attestation 过期后仍必须刷新 |
| F52 | live admission 需独立重验 Authority bundle，不能只接受 caller bundle | S1 | resolved / bounded-pass | 独立 verifier 成功路径必经 AF_UNIX、双向 `SO_PEERCRED`、HMAC 与 current ledger head；不扩大为 M0/Screen/Formal |
| F53 | Operator probe CLI 未传入 bounded raw-fact root，正向 probe 无法进入真实事实采集路径 | S1 | fixed-locally / review-pending | `2832d12`：CLI 增加 `--raw-fact-root` 并显式透传；需 fresh source-bound max review |
| F54 | Operator restart observation 使用 `operator-observed` source 时与 passing probe 的 live-only step 规则互斥 | S1 | fixed-locally / review-pending | `2832d12`：仅 restart leaf 允许带 operator provenance；交易步骤仍要求 live-authority |
| F55 | Completion Authority Attestation 若复用通用 completion HMAC 或接受任意 payload，会被离线伪造或跨用途重放 | S1 | resolved-locally / review-pending | `40fe079` + `550537c`：独立 attestation 域与派生密钥、closed body、challenge 一次性消费、ledger-head/source/runtime 绑定、live gate 外部 verify |
| F56 | runtime 修复后 readiness、test receipt 和 run manifest 若仍绑定旧 HEAD/source，会造成当前证据自相矛盾 | S1 | resolved-locally | 当前回执 `sha256:781aae9e…`、readiness `sha256:37024664…`、run manifest `895da77b…` 均已绑定 `f6996eb` 与 `347/346/1` |
| F57 | runtime commit 强化后旧测试夹具缺少 runtime_commit，导致 Live Permit 组合回归；若收据先于测试提交生成，test tree 会出现 dirty-tree 绑定 | S1 | resolved-locally | `f6996eb`：四处 synthetic permit fixture 补齐 runtime_commit；receipt/test-tree 已在最终 commit 后重算 |
| F58 | Authority deployment evidence 缺少显式 `operator_attestation` 字段时，旧 verifier 仍接受重算 digest，导致 evidence top-level contract 非闭合 | S1 | resolved-locally / review-pending | `675e898`：closed field-set verifier、missing-field regression、tracked blocked evidence `operator_attestation=null`；receipt/readiness/run bindings refreshed |
| F59 | Endpoint 合同已由用户提供并通过 canonical/materials 校验，但 Provider Epoch/Catalog 仍 unavailable，不能升级为 Screen/Formal 或 Provider 健康证明 | S1 | accepted-conditional / canary-only | `ddc13c0` 与 materials template；E2H25 已 bounded PASS，但 unavailable 证据仍只支持一次性 Canary |
| F60 | 本地 Codex CLI 元数据已可安全绑定，但原始 Home 含额外 `tmp` 目录，不能直接作为 bounded Home | S1 | resolved / live-rechecked | authorization issuer 重新验证受控快照 shape 与摘要 `sha256:30874340…e23`；凭据内容未输出 |
| F61 | Provider Epoch/Catalog 在 OpenAI 公共面不可观察；本地 CLI 摘要、network/egress digest 和 route contract 不能证明 Provider freshness 或健康 | S1 | accepted-conditional / canary-only | `docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md`；只允许一次 Canary，Screen/Formal 继续阻断 |
| F62 | 独立复核发现 materials validator 对 approved argv、CLI/Home 路径和运行时摘要交叉绑定不足，可接受替换 argv 或独立 digest | S1 | resolved-locally / pushed-review-pending | `2729d6a` + `c0f505f`/`a0e0143`：closed argv shape、resolved bridge/CLI/Home paths、runtime/argv/provider-home digest cross-bind，以及回归测试 |
| F63 | E2H32 修复后材料模板、测试回执、readiness 和 run manifest 必须同步提升 runtime/source/test-tree 绑定，否则当前证据会自相矛盾 | S1 | resolved-locally / superseded-by-F66 | `9f98ebc` + refreshed `353/352/1` artifacts；Provider calls=0、authorization=false |
| F64 | materials validator 必须拒绝空 argv/digest、缺失或伪造 bridge/CLI/Home 路径，并将解析实体与运行时摘要闭合绑定 | S1 | resolved-locally / review-pending | `a0e0143` + `9f98ebc`：live host validator 保留 strict resolved path/entity checks；draft validator 只做 clone-portable static checks |
| F65 | 测试回执、run manifest、readiness 与材料模板必须共同绑定最终 source/head/counts，不能保留临时摘要 | S1 | resolved-locally / superseded-by-F66 | `9f98ebc` + official receipt regeneration：`353/352/1`、receipt `sha256:c5848901…`、run `sha256:e47655f0…`、readiness `sha256:dcbeec06…` |
| F66 | 独立复核发现测试回执路径会通过材料校验重算 Codex Home，导致 clean-clone/credential-free replay 边界不成立 | S1 | resolved / independently-reviewed | `validate_materials_draft()` 保持 credential-free；只有当前 live authorization issuer 显式重算 bounded Home digest |
| F67 | Authority 部署探针曾直接读取服务私有 Ledger；因权限不可读而把 Ledger Head 编码为伪摘要 | S1 | resolved / independently-reviewed | `c7b7562` 使用 Authority Socket ledger head；E2H25 reviewer 已复算 transaction/restart/rejection 证据链 |
| F68 | e2 Canary permit 若未绑定新鲜 Authority package、独立 live verification、当前 Home/argv 和 I2 review，可能复用过期或漂移证据 | S1 | historical-resolved / E2H40 expired-unconsumed | E2H40 package canonical `sha256:134b2b99…4bc0`；1 attempt / 1 call / 120s；当时 Provider calls=0、未执行；到期后不得复用；它不是后来 Task 12 已消费并失败的 fresh permit |
| F69 | live Sandbox 已设置 bound Node PATH 和本地 Egress Proxy，但 Bridge 构造 Codex 子进程环境时全部丢弃，真实 `#!/usr/bin/env node` 入口在 Provider 前以 127 退出 | S1 | resolved-locally / deployment-review-pending | `698de2e`：实际零模型复现 + `test_live_bridge_forwards_only_the_closed_runtime_environment`；Bridge 只接受精确 PATH/proxy，host drift 在 Codex 启动前拒绝 |
| F70 | Completion Authority 要求 client `997:988`，但旧 source/Node/Home 位于不可遍历的 `/home/lsy` 或 owner-only `/tmp`；passwd Home `/var/empty` 又无法承载持久 Generation 状态 | S1 | resolved / deployed | `bd619065…` 已部署 root-owned Source/Node 与私有 bounded Home/state/run roots；公开部署摘要已复核 |
| F71 | root-owned 只读 Git checkout 会触发 Git dubious-ownership，若依赖全局 `safe.directory` 会造成不可审计的 Host 状态 | S1 | resolved / deployed | `bd619065…` 部署只使用命令局部 `-c safe.directory=<resolved source>`；checkout clean、无 remote、只读 |
| F72 | 测试夹具若写死短时 Authority Attestation 时间窗，会在自然时间推进后产生与实现无关的回归失败 | S2 | resolved-locally | `f2c7fb6`：测试生成新鲜一小时窗口；正式授权仍使用显式短时合同，不受该测试辅助函数影响 |
| F73 | 运维手册动态读取本地 `HEAD`，若 operator 未与 reviewer 的精确远端 SHA 交叉核对，可能部署未经审核的 docs/source 漂移 | S2 | resolved / deployed | E2H47 最终部署固定 `bd619065…`，并确认其相对 reviewed Runtime 仅包含 docs/root-state 变化；`tools/ghb_phase1b/` 无漂移 |
| F74 | 公开部署记录和 journal 不能替代 client `997:988` 私有目录内检查的 canonical stdout/stderr/exit code；reviewer 无权遍历 `0700` roots 时，operator 自报 PASS 仍不可独立重建 | S1 | resolved-scoped / task-10-independent-pass | fresh 隔离 reviewer 独立复算 12 个 evidence files、11 条 SHA256SUMS entries 和 11 个 typed leaves；仅对 deployment record `sha256:db9ba06a…fbbf8` 与 run `20260807T075918Z-172512d71ee247c298ac5d0b8aa3561c` 关闭 |
| F84 | fresh Authority/package 操作需要切换到 client `997:988`，普通用户或非交互 sudo 不能完成；若绕过该身份边界会使 Socket、Home 和 nonce 证据失效 | S1 | historical-resolved / executed-once | Task 12 后来以精确 UID/GID/groups 完成签发、验证和一次 e2 执行；该 Generation 已 terminal，不能成为 e3 授权来源 |
| F85 | e2 的 bounded Home 实际为 `auth_mode=chatgpt`，但 Network Policy/Guard 仅允许 `api.openai.com:443`；一次真实 Canary 在 Provider 阶段以 return code 2 失败，最强解释为认证模式与路由合同漂移 | S1 | accepted / e2-terminal / e3-design | e2 execution summary、termination record、零模型 auth metadata 与冻结 CLI route observation；不能升级为 Provider 已确认结论 |
| F86 | 历史 e2 失败路径没有持久化闭合 Egress Receipt，导致拒绝计数、连接终态和精确 CONNECT/SNI 不能从现有 e2 工件重建 | S1 | resolved-locally-for-e3 / local-source-review-pass / external-gates-blocked | e2 report 的 `egress_receipt_digest=null` 保留为不可改写的历史缺口；e3 `egress_receipt.py`、Adapter 和 Transport Canary 已实现每个启动 attempt 的 closed Receipt v2 持久化；host-bound/external gates 仍 blocked |
| F87 | 历史 e2 的内层 Codex Bridge 诊断被外层字符串分类压缩为 `provider/unknown_nonzero_exit` | S1 | resolved-locally-for-e3 / local-source-review-pass / external-gates-blocked | e3 `diagnostic_envelope.py`、Bridge 和 Transport Canary 已共享闭合 taxonomy，从持久化 stderr artifact 重建 inner diagnostic 并总函数派生结果；e2 历史证据不回填，host-bound/external gates 仍 blocked |
| F88 | 历史 e2 未将 bounded Home 认证模式与授权、Endpoint Contract、Network Policy 和 Guard 共同绑定，允许语义漂移 | S1 | resolved-locally-for-e3 / local-source-review-pass / external-gates-blocked | e3 Auth Metadata/Route 合同已跨 materials、manifest、authorization、live boundary、Bridge、Policy、Guard、Receipt 和 readiness 机械传播；host-bound pre-live、部署、Authority、Canary 和后续阶段仍 blocked |
| F89 | 根三文件顶部已更新为 e2 terminal，但后部 Current Gate/Ledger/Handoff/Reboot 仍保留 e2 未执行语义，可误导重复签发或执行 | S1 | resolved-in-root-state / fresh-rereview-pending | e2 时间线改为明确 historical chronology；Matrix 使用标准 `failure-path`，Ledger 使用 `FAILED` + terminal/no retry notes；当前 review Gate 为 read-only、无写授权 |
| F90 | e3 初稿未闭合 Diagnostic Envelope、Receipt v2、Auth Route 跨层传播和 implementation/evidence 双提交顺序 | S1 | resolved-in-design / fresh-rereview-pending | `6068e7e…` 冻结 Bridge/Codex rc 身份、JSON wire types、Diagnostic 总函数、Bridge Route 全字段重算、Receipt v2 和 clean implementation→evidence 双提交顺序，并明确计划也需另行授权 |
| F91 | 标准三表曾仅承载历史 e2，且 e2 terminal Matrix 行单元格缺失被 parser 静默跳过，导致 migration validator 假 PASS | S1 | resolved-in-root-state / fresh-rereview-pending | e2 row 改为标准 `failure-path` 10 列；新增 3 个当前 e3 scenario/matrix/ledger acceptance；要求三表行数相同 |
| F92 | blocker rereview 发现规格仍把书面计划写成当前授权，且重复 Handoff 指向旧设计提交 | S1 | resolved-in-docs / fresh-rereview-pending | `6068e7e…` 要求计划也需用户另行授权；根状态只保留一个 current Handoff 并绑定同一设计提交 |
| F93 | final authority rereview 检查计划授权、唯一 Handoff、terminal notes 和审查轮次一致性 | S1 | resolved / independently-reviewed | `/root/e3_design_authority_review` 对 `84e6486..5e3933f` 给出 PASS，C/I/M=`0/0/0`；三表 `10/10/10`，migration/self-check PASS |
| F94 | e3 实施需同时修改认证、路由、Guard、Receipt 和 Diagnostic；继续堆入现有大文件会扩大可信计算基和回归耦合 | S1 | resolved-locally / local-source-review-pass / external-gates-blocked | Task 0–12 以单一职责合同模块和逐层 TDD 完成本地实施；source-only evidence 已获独立本地 PASS；host-bound/external gates 仍 blocked |
| F95 | e3 本地实施与清洁检出证据、部署和 live 资格是不同对象；把本地测试结果直接升级会越过 source binding 和外部授权 | S1 | local-source-review-pass / push-request-eligible / external-gates-blocked | detached clean clone 已回放 `558/557/1` Test Receipt 和闭合 source manifest；独立 reviewer `PASS` 仅建立另行 push 授权请求资格，push、host-bound pre-live、部署与 live 资格均未建立 |
| F96 | shared-writable `/tmp` 父链与 Authority pin 安全测试合同冲突，不能作为 source evidence clean clone 根 | S1 | resolved-in-procedure / independently-reviewed | 旧 `/tmp` 尝试 fail-closed 且未产生 tracked evidence；新 clone 使用 owner-controlled、非 group/world-writable 父链，原唯一失败测试和完整 Test Receipt 均通过独立本地复核 |
| F97 | 当前 max-path audit 只支持 local source PASS；e3 若先 Canary 再加入 Screen phase code，其 receipt、source/manifest/route/Authority 绑定不能成为同代 Screen predecessor | S1 | accepted / e4-design | successor `ghb-stage-d-g10-gpt-5p6-sol-high-e4` 在任何新 Canary 前完成全部 runtime 变更并最终冻结；e3 标记 superseded-before-live/historical-parse-only |
| F98 | `coordinator.run_screen()` 当前未给 live request 提供 required `evidence_root`，且 40 calls 若共享 root 会覆盖 `outer-stderr.bin`/receipt | S1 | accepted / implementation-not-authorized | e4 Task 2/6 要求 caller-provided unique per-trial roots 与 Receipt v3 的 phase/trial/index/schedule binding；当前未实现，不记录 PASS |
| F99 | Provider epoch/catalog 在 ChatGPT path 不可得，不能把 route acceptance 伪称 backend identity verification | S1 | superseded-by-F105 / implementation-not-authorized | 原 admission-bundle 方案已撤回；当前只允许 short-lived operator risk acceptance，不证明 freshness/identity |
| F100 | 本仓库没有真实业务项目路径、业务任务或 DEP/probation 材料，Screen 结果不能被称为生产试点 | S1 | accepted / hard-boundary | 本轮终点仅 1 Canary + 40 Screen shadow + independent review 后 STOP；Formal execution、M1/M2、DEP、probation、production blocked |
| F101 | Screen/Formal phase 能力若在 Canary 后补代码会迫使重复冻结和重复 Canary | S1 | accepted / sequencing-gate | Task 1–8 dormant/full-green；Task 9 最后 switch/unlock；Formal 仅 pure validators 且 execution hard deny，Task 9 后 runtime 零变化 |
| F102 | 根 Review/Audit Boundary 曾把 Task 0 文档授权写成当前 runtime implementation authorization，且活动 Reviewer Start Authority 仍指向旧 e3 | S1 | fixed-in-docs / fresh-rereview-required | post-fix current boundary=`plan-only / write=none / ask-user`；e3 reviewer headings/fields 明确 historical/expired；Task 0 Round 0 FAIL 作为 historical review 记录，fresh reviewer 尚未启动 |
| F103 | 仅靠 permit/receipt 与批次 aggregate 不能跨 permit、restart、crash 和 replacement 强制 40/41 调用上限或 closed phase | S1 | fixed-in-design / implementation-not-authorized | persistent generation+phase ledger v1：atomic reserve/pre-Popen invocation_started/commit/recovery/close；attempt ordinal/replacement_of/all failures；Screen closed 不可重开 |
| F104 | 原计划允许 dormant Formal authorization 逐步接线，可能在本轮误达 permit consumption 或 Popen | S1 | fixed-in-design / implementation-not-authorized | 所有 public/CLI/operator Formal entry exact `formal-disabled-this-round`，且必须早于 permit/ledger/Popen；仅 pure parser/validator dormant |
| F105 | backend identity/Epoch/Catalog 不可得时使用 provider-drift/freshness wording 会制造证据能力 | S1 | fixed-in-design / implementation-not-authorized | 改为 short-lived operator risk acceptance；绑定 collector/operator/reviewer、method/time/raw nonsecret artifact/verdict/independence；明确不证明 freshness/identity |
| F106 | 原 Task 1–8 横向改 live contracts，可能出现中间提交 fail-open 或测试暂红，且 e4 switch 过早 | S1 | fixed-in-plan / implementation-not-authorized | dormant vertical slices；每 commit full Stage-D GREEN；Task 9 唯一冻结 schedule 并把 live switch/unlock 作为最后变化 |
| F107 | 40-slot schedule 只绑定 task/arm 顺序，未冻结 arm-specific decision、oracle inputs/exclusions 和 threshold | S2 | fixed-in-design / implementation-not-authorized | 8×5 slots 逐一绑定 input/oracle/exclusion/decision/threshold/failure-classification digests；candidate output/post-treatment inputs forbidden |
| F108 | historical readiness compatibility 未明确到 v2 parser，可能被误接入 e4 live admission | S2 | fixed-in-design / implementation-not-authorized | Task 5 建立显式 readiness v2 historical parser；Task 8 mutation 与 Task 9 review 证明 current live validator 拒绝 |
| F109 | review 后根三表计数和状态若不同步，会让 fix round 在 traceability 上假收口 | S2 | fixed-in-root / validation-pending | 保持 14 scenario / 14 matrix / 14 ledger；e4 plan final status 继续 BLOCKED，fresh rereview 前不写 PASS |
| F75 | runner success transcript provenance 曾只闭合静态 checks，未重算 dynamic result digests、Provider aggregate 与 Authority projection，因而可接受互相矛盾的 success transcript | S1 | resolved-locally / scoped-re-review-addressed | `7273738…` 重算 checks `1/2/6/8/9/10` canonical digest、ASCII+NUL Provider aggregate 与 Authority closed projection；8 个 mutation RED 均先证明旧实现接受，fresh `task6-28` 与 full `240/240` 已本地通过 |
| F76 | runner/verifier 缺少总 child deadline、Git subprocess timeout/有界输出，以及 Provider Home 枚举前的早期 cardinality bound | S1 | resolved-locally / Task 6 complete | `51b6755…`、`3be47c0…`、`d7bd240…` 关闭 child lifecycle、Git output/timeout、Provider Home cardinality 与 supervisor cleanup；统一修复后 Task 7 fresh `task6-28` 实际执行全部 28 个 transcript/resource/provenance regressions |
| F77 | 根状态曾将现有 `195/195` suite 与局部 review 提升为 Tasks 0–7 implementation complete/可进入 Task 8，和 whole-branch FAIL 冲突 | S1 | resolved-by-state-reopen | 本次只回退 `task_plan.md`、`findings.md`、`progress.md`；不把文档修正误称为实现缺陷已修复 |
| F78 | generic introspection oracle 连续暴露 construction、cross-test、self-raise、forged-child 和 unrelated-production-gadget credit；继续修补不能建立 reviewer-owned provenance | S1 | resolved-locally / scoped-re-review-addressed | round 3/4 的旧 scoped PASS 被后续 whole-branch finding supersede；`7273738…` 在现有显式 witness 架构上进一步闭合 source-only loader、held facts 与双 postflight；动态 FD seam 由 F80 单独修复并通过 scoped max re-review |
| F79 | Task 7 harness 的 `spec_from_file_location()` 即使设置 `PYTHONDONTWRITEBYTECODE=1` 仍可读取合法 timestamp `.pyc`，导致执行 bytes 与报告的 `.py` digest 分离 | S1 | resolved-locally / scoped-re-review-addressed | 可复现 forged-pyc RED 得到 `'forged' != 'legitimate'`；`7273738…` 改为 `O_NOFOLLOW|O_CLOEXEC` 持有原始 source bytes 并直接 `compile/exec`，envelope 绑定 runner/verifier 全量 source facts，parent/worker 完成后复核 |
| F80 | CLI test seam 通过 `_HELD_MODULE_SOURCES.values()` 动态放行全部已注册 source FD，而不是机械限定 runner/verifier 两枚；第三个 `load_module()` 注册项可扩展测试白名单 | S1 | resolved-locally / scoped-re-review-addressed | 真实 `load_module()` 第三 source FD 先稳定 RED：CLI 错误返回 0，断言为 `0 == 0`；seam 现只直接查找固定 runner/verifier 两个名称，第三 source 与任意 `/dev/null` extra FD 均返回 `unexpected-file-descriptor`。Task 6 manifest 保持 28 项；scoped max re-review 新 Critical/Important 为 0 |
| F81 | socket 与 large-JSON 隔离 helper 仍按路径用 `spec_from_file_location()/exec_module()` 加载 verifier；`python -I` 忽略 `PYTHONDONTWRITEBYTECODE`，现有 ignored timestamp `.pyc` 又与源码时间戳/大小匹配，嵌套 helper 可执行与 held source facts 不一致的字节码 | S1 | resolved / scoped-re-review-addressed / controller-verified / whole-branch-pass | 三个真实 helper 先稳定执行 forged marker 并 `3/3 FAIL`；统一 parent-held FD bootstrap 后 forged `3/3 PASS`，另有真实大流 drain 后路径替换 postflight 负例。scoped reviewer C/I/M=0；controller focused `40/40`、full `245/245` 两次；41-commit whole-branch re-review C/I/M=`0/0/0`、spec/quality PASS |
| F82 | source-review parser 只验证 `implementation_commit` 是任意 40 位 hex，未与 Task 8 冻结的精确 implementation commit 机械比较；全零 commit 的 canonical PASS record 仍被接受 | S2 | resolved / independently-reviewed | `04a8479` 增加 root/operator 必填 expected commit、closed CLI 与严格等值校验；隔离 reviewer 独立 40 mutation 全部在 executor 前拒绝 |
| F83 | child stdout/stderr 直接写普通文件，runner 仅在进程退出后比较 `st_size`；这会拒绝超限结果，但不能阻止超限 bytes 已写入磁盘 | S2 | resolved / independently-reviewed | `fde39eb` 使用 parent-drained pipes、共享 bounded sink 和 output-limit process-group kill/reap；隔离 reviewer 的 synthetic+真实 PGID/descendant `6/6` 全部确认落盘不超 cap、kill/reap/gone |

## Historical e2 independent-review synthesis（through Task 11）

以下条目保留各时间点的审查事实，不代表当前 e2/e3 Gate。

- 2026-08-06 隔离 `gpt-5.6-sol + max` reviewer 对 E2H25 给出 bounded `PASS`：关闭 socket-access、cross-UID/GID、source/runtime、HMAC Attestation、current ledger head 与 rejection matrix 前置项；记录见 `docs/evidence/20260806-ghb-stage-d-e2h25-i2-source-review.md`。旧 NO-GO 仅保留历史，不再代表当前 E2H25 状态。
- 最新 `gpt-5.6-sol + max` 审查对 `2cdd5d4` 的结论为 `NO-GO`：正式 Suite 原始工件不可复核，且指出测试回执路径可能读取 Codex Home；本地已由 `9f98ebc` 将 draft/runtime 校验分离并重新生成 `353/352/1` 证据，待最终推送后 fresh source-bound 复核。
- 本轮本地修复只解决可在仓库内证明的部分：typed raw facts、source/provenance 字段闭合、叶子状态重算、统一 Authority bundle verifier，以及 manifest/authorization/live admission 的 contract/evidence digest 绑定。
- 不把 `operator_observation_digest`、本地 raw fact path、合成 PASS fixture 或 digest 自洽当作 E2H25；可信部署仍需要 operator-owned 真实服务、不同 UID/GID、socket/key/ledger 身份、prepare/commit/verify/abort/restart/replay/rejection matrix 和可复核的原始工件。
- exact e2 E2H40 authorization package 曾完成签发和机械复核，并在当时过期未消费；后续 Task 12 使用的是另一份 fresh authorization，已消费并产生 terminal failure。
- E2H27 的历史边界仍有效：本地 Attestation 自测不等于 operator-owned Authority。该外部前置现已由 E2H25 bundle 与独立 source-bound reviewer bounded 关闭；旧 Attestation 过期后必须重新签发。
- E2H37 修复后，草稿材料验证与 live host 验证分离；测试回执和独立 source review不读取 Provider Home。只有用户授权后的 packet issuer 会读取并哈希 bounded Home，且不输出凭据内容。
- E2H38 修复后，Authority 部署探针不再读取服务私有 Ledger，也不再把不可读路径编码为 `<unavailable>`；commit/abort 前后 Ledger Head 改由 Authority Socket `probe` 返回并绑定到交易事实。当时回归为 `356/355/1`，E2H25/F50/F51 曾由对应 runtime 的 source-bound review bounded 关闭；当前 runtime 变化后仍须重新部署和复核，短时 Attestation 也不得重用。
- E2H47 已完成精确 `bd619065…` operator 部署：公开 Deployment Record、Source/Node、owner/mode 和 canonical digest 已复核。最新隔离 review 对公开部分无漂移，但因 UID 1000 无法遍历 UID 997 私有 roots，结论仍为 `INCONCLUSIVE`；这不是部署失败，而是 F74 的可移交证据缺口。
- E2H49 Tasks 0–8 source closure 保持成立；Task 8 的 F82/F83 已按 `04a8479` / `fde39eb` TDD 修复并绑定 `b08dde75…`。fresh 隔离 reviewer 独立运行 F82 `40/40`、F83 `6/6`、RootRunner `64/64`、focused `40/40`、full `248/248` 两次及冻结边界检查，结论 `PASS`、C/I/M=`0/0/0`。Canonical source-review record 为 `docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review.json`，digest=`sha256:f64e561d…e457`。
- Task 9 获得单独授权后仅执行一次：run id=`20260807T075918Z-172512d71ee247c298ac5d0b8aa3561c`，证据包为 root-owned `0555/0444`，exit code `0`，stderr 0 bytes，stdout 是单行 canonical JSON，11 个 typed checks 被冻结 runner 合同重验为 success，SHA256SUMS digest=`sha256:541caabf…fafec`。Task 9 单独结束时 F74 仍 open；该中间状态已由下一条 Task 10 bounded PASS 取代。
- Task 10 获得单独授权后由 fresh 隔离 `gpt-5.6-sol/max` reviewer 执行。它未导入或执行证据包 runner/verifier，而是以标准库重算 12 个闭合文件、11 条 SHA entries、canonical schemas、source closure 与 11 个 typed leaves，结论 `PASS`、C/I/M=`0/0/1`；record digest=`sha256:d8c3b1d…3928`。Minor M-01 仅披露平台技能文件与相邻目录 metadata 的只读 over-read，未触及 Provider Home、credential 或 Authority private storage，未参与证据推导。F74 因而只对该 deployment/run 关闭；Canary 仍未授权。
- Task 11 predecessor recheck 确认 Runtime/Test Receipt 无漂移，Task 8 source-review=`sha256:f64e561d…e457`、Task 9 evidence manifest=`sha256:541caabf…fafec`、Task 10 execution-review=`sha256:d8c3b1d…3928` 均保持一致。已在根状态准备 1 attempt / 1 model call / 120 seconds / no retry 的 non-authorizing request；fresh Authority Attestation、fresh one-time package 与 fresh explicit user Canary authorization 均仍缺失，旧 permit 不得复用。

## Current e2/e3/e4 synthesis

- Task 12 后续 fresh authorization 已签发、验证并消费；e2 仅执行一次，return code=`2`、失败且不可重试，termination 已持久化。
- e2 没有支持 Screen/Formal/M0/Instrument Attestation 的结果；它的部署、review、receipt 和授权均不得由 e3 继承。
- e3 Scheme A 已完成书面规格、Task 0–12 本地实施和 source-only clean-checkout evidence 独立本地复核；当前为 `local-source-evidence-review=pass` 且 `eligible-to-request-separate-push-authorization=true`，不是 push、host-bound pre-live、部署或 live 调用资格。
- e3 从未 live，现由 e4 successor 取代并只保留 historical parser；这不会撤销其历史 source-only PASS，也不会把该 PASS 迁移成 e4 资格。
- e4 当前仅有 fix-round design/plan：首次独立 review FAIL（5 High / 3 Medium）已编码为阻塞；fresh rereview 前所有实现和外部状态仍未建立。

## Errors / Failed Attempts

| id | action | result | likely cause | next changed strategy |
|---|---|---|---|---|
| E1 | Terra/xhigh Screen | 40 trials all return code 2 | exact provider/CLI cause unavailable by design | new Generation + typed failure evidence |
| E2 | historical e1 Sol/high Canary | exactly one attempt; bridge/CLI classified `provider/unknown_nonzero_exit`, return code 2 | provider 原始回执未保留，不能把 bridge/CLI 分类升级为 provider 已确认结论 | do not retry; record redacted canonical result, terminate the generation, and request independent review |
| E3 | e2 authorization issuer 首次从 `/tmp` 直接执行 | `ModuleNotFoundError: tools`，未产生授权包、未调用 Provider | Python 将脚本目录而非仓库根目录置于 import path | 在调用边界显式设置只读 `PYTHONPATH=/home/lsy/code/codex-workflow`；同一脚本随后成功并通过独立校验 |
| E4 | e2 Real Canary 启动前的零模型 shebang 复现 | `/usr/bin/env: 'node': No such file or directory`，return code 127；Provider calls=0、permit 未消费 | Bridge 清空了 Sandbox 已固定的 PATH；同一路径还会丢失 loopback proxy 变量 | E2H41 TDD 修复闭合子进程环境；在重新提交/部署/审核前不执行 Canary |
| E5 | e2 Task 12 real Canary | exactly one attempt / one conservative model-call start；return code 2；empty output；`unknown_nonzero_exit`；failed Receipt digest absent | bounded Home 为 ChatGPT auth，而 e2 只允许 Public API Host；最强解释为 route-contract drift，精确 denied CONNECT 因证据缺失不可证明 | terminate e2；提升 e3；闭合 auth-route、failure Receipt 和 diagnostic envelope 后再独立复核 |

## Decisions

| decision_id | decision | reason |
|---|---|---|
| D1 | 不在旧 Generation 内修补或补跑 | 防止跨 Generation 选择性重分类 |
| D2 | Canary 不计入 Screen/Formal 统计 | 只验证 transport readiness |
| D3 | 先独立 review 再真实调用 | 防止未经 source binding 的外部执行 |
| D5 | 单次 Canary 失败不自动重试 | 防止 provider/环境漂移被错误归因或消耗未授权调用 |
| D4 | WorkBuddyBench 后置到 M1 | 公开集不能替代 sealed/留出评估 |
| D6 | e3 采用 Scheme A 的单一 ChatGPT Host/SNI 路由 | 与当前 bounded Home auth mode 一致；拒绝双 Host、通配域名和同代临时扩权 |
| D7 | 为 Screen shadow 引入 e4；e3 只做历史解析 | phase code、Receipt v3 和 per-trial roots 会改变冻结合同；避免先 Canary 后改码导致重复 |
| D8 | 本轮终点止于 Canary+Screen40+独立复核，最多 41 calls | 最短审查优先；没有真实业务项目路径，不能伪称 production pilot |
| D9 | Historical draft 曾拟使用 closed admission bundle | 已由 D13 的 operator risk acceptance 取代；不得再使用 provider freshness/backend identity claim |
| D10 | Task 9 后 runtime immutable；Formal verifier 可实现但 Formal 不运行 | 保持同一候选跨 Canary/Screen，M1/M2/DEP/probation 继续独立阻塞 |
| D11 | generation+phase execution ledger 是调用 cap/phase closure 的唯一持久状态源 | permit/receipt/aggregate 单独都不能关闭 crash、restart、replacement 与跨 permit 重放 |
| D12 | Formal 本轮只保留 pure validators，全部执行入口 hard deny | “不运行”不足以机械证明 permit/Popen 不可达 |
| D13 | provider unavailable 改为 operator risk acceptance，不称 drift/freshness | 短时风险接受不能证明 backend identity、epoch、freshness 或 availability |
| D14 | Task 1–8 dormant/full-green；Task 9 才最后 switch/unlock | 消除中间 live 半迁移与 Canary 后改 phase code的重复 |

## Reboot Facts

- Active task：`20260809-stage-d-e4-screen-shadow`
- Current phase：e1/e2 terminal；e3 historical-only；e4 plan fix round 1，首次 review FAIL，fresh rereview required；implementation/external actions 未授权
- Next safe action：完成 docs gates 并请求 fresh Task 0 rereview；只有 fresh PASS 后才能另行请求 Task 1 runtime 授权。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| Stage-D pre-Canary hardening contract | defer | updates | deferred | `docs/evidence/20260805-ghb-stage-d-max-progress-review.md` | local-independent-review | after E2H9-E2H12 and fresh remote review | `progress.md` Final Evidence Ledger | 不把本地 NO-GO 审查或未完成外部验证提升为 starter/global knowledge；owner: main Codex |

完整历史 Findings 保留于 [`docs/history/findings-20260804.md`](docs/history/findings-20260804.md)。
