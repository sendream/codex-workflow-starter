# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260805-ghb-stage-d-pre-canary-hardening`
- 当前 Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e2`（prepared-not-authorized）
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
| F21 | Provider immutable model artifact 不可用时，若把 route contract 当作普通 model digest 会误放行后续阶段；新路径必须只允许 Canary，并将 review 的 M0/Attestation 继承标记保持为 false | S1 | historical-resolved-locally / current-review-pending | `f985ddc` historical TDD；当前 e2 继续受限 |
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
| F49 | Authority deployment evidence 曾未绑定到 live authorization boundary；当前源码已完成 contract/evidence digest 绑定，但仍需独立复核和真实 E2H25 证据 | S1 | fixed-locally / external-evidence-pending | `2832d12`：统一 bundle verifier、manifest/authorization/live scope 绑定；可达服务不能替代完整 rejection/restart matrix |
| F50 | 尚无不同 service/client UID/GID 的真实跨进程 probe/prepare/commit/abort/verify/restart e2e 工件 | S1 | open / blocks-review | independent max audit：本地 Mock/contract tests 不能替代 operator-owned service deployment and restart evidence |
| F51 | typed raw fact 文件和 operator observation digest 目前仍由本地 probe/调用方提供，未绑定可信 Authority instance、freshness、ledger head、签名或独立采集通道 | S1 | open / blocks-review | `2832d12` 只完成结构化来源与 digest 校验；不能把自提交 raw fact 解释为外部部署证明，需 E2H25 operator evidence |
| F52 | E2H24 已将 Authority contract/evidence digest 纳入 authorization scope、manifest 和 live admission，但 admission 仍只能验证提供的 bundle，不能替代 E2H25 的真实跨 UID/GID、重启和拒绝矩阵 | S1 | fixed-locally / external-evidence-pending | `manifest.py` 的统一 `verify_authority_deployment_binding()`；无合格 external bundle 时仍 fail-closed |
| F53 | Operator probe CLI 未传入 bounded raw-fact root，正向 probe 无法进入真实事实采集路径 | S1 | fixed-locally / review-pending | `2832d12`：CLI 增加 `--raw-fact-root` 并显式透传；需 fresh source-bound max review |
| F54 | Operator restart observation 使用 `operator-observed` source 时与 passing probe 的 live-only step 规则互斥 | S1 | fixed-locally / review-pending | `2832d12`：仅 restart leaf 允许带 operator provenance；交易步骤仍要求 live-authority |
| F55 | Completion Authority Attestation 若复用通用 completion HMAC 或接受任意 payload，会被离线伪造或跨用途重放 | S1 | resolved-locally / review-pending | `40fe079` + `550537c`：独立 attestation 域与派生密钥、closed body、challenge 一次性消费、ledger-head/source/runtime 绑定、live gate 外部 verify |
| F56 | runtime 修复后 readiness、test receipt 和 run manifest 若仍绑定旧 HEAD/source，会造成当前证据自相矛盾 | S1 | resolved-locally | 当前回执 `sha256:781aae9e…`、readiness `sha256:37024664…`、run manifest `895da77b…` 均已绑定 `f6996eb` 与 `347/346/1` |
| F57 | runtime commit 强化后旧测试夹具缺少 runtime_commit，导致 Live Permit 组合回归；若收据先于测试提交生成，test tree 会出现 dirty-tree 绑定 | S1 | resolved-locally | `f6996eb`：四处 synthetic permit fixture 补齐 runtime_commit；receipt/test-tree 已在最终 commit 后重算 |
| F58 | Authority deployment evidence 缺少显式 `operator_attestation` 字段时，旧 verifier 仍接受重算 digest，导致 evidence top-level contract 非闭合 | S1 | resolved-locally / review-pending | `675e898`：closed field-set verifier、missing-field regression、tracked blocked evidence `operator_attestation=null`；receipt/readiness/run bindings refreshed |
| F59 | Endpoint 合同已由用户提供并通过 canonical/materials 校验，但 Provider Epoch/Catalog 仍 unavailable，不能升级为 Screen/Formal 或 Provider 健康证明 | S1 | accepted-conditional / external-review-pending | `ddc13c0` 与 `docs/evidence/20260804-ghb-stage-d-canary-materials-template.json`；Canary-only 条件证据，E2H25/F50/F51 仍硬阻断 |
| F60 | 本地 Codex CLI 元数据已可安全绑定，但原始 Home 含额外 `tmp` 目录，不能直接作为 bounded Home | S1 | resolved-locally / snapshot-recheck-required | `docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md`；临时受控快照摘要已绑定，实际 Canary 前必须重新检查快照 |
| F61 | Provider Epoch/Catalog 在 OpenAI 公共面不可观察；本地 CLI 摘要、network/egress digest 和 route contract 不能证明 Provider freshness 或健康 | S1 | hard-blocked | `docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md`；Canary-only，Screen/Formal/E2H25 继续阻断 |
| F62 | 独立复核发现 materials validator 对 approved argv、CLI/Home 路径和运行时摘要交叉绑定不足，可接受替换 argv 或独立 digest | S1 | resolved-locally / pushed-review-pending | `2729d6a` + `c0f505f`/`a0e0143`：closed argv shape、resolved bridge/CLI/Home paths、runtime/argv/provider-home digest cross-bind，以及回归测试 |
| F63 | E2H32 修复后材料模板、测试回执、readiness 和 run manifest 必须同步提升 runtime/source/test-tree 绑定，否则当前证据会自相矛盾 | S1 | resolved-locally / superseded-by-F66 | `9f98ebc` + refreshed `353/352/1` artifacts；Provider calls=0、authorization=false |
| F64 | materials validator 必须拒绝空 argv/digest、缺失或伪造 bridge/CLI/Home 路径，并将解析实体与运行时摘要闭合绑定 | S1 | resolved-locally / review-pending | `a0e0143` + `9f98ebc`：live host validator 保留 strict resolved path/entity checks；draft validator 只做 clone-portable static checks |
| F65 | 测试回执、run manifest、readiness 与材料模板必须共同绑定最终 source/head/counts，不能保留临时摘要 | S1 | resolved-locally / superseded-by-F66 | `9f98ebc` + official receipt regeneration：`353/352/1`、receipt `sha256:c5848901…`、run `sha256:e47655f0…`、readiness `sha256:dcbeec06…` |
| F66 | 独立复核发现测试回执路径会通过材料校验重算 Codex Home，导致 clean-clone/credential-free replay 边界不成立 | S1 | resolved-locally / code-review-local-pass / external-evidence-blocked | `9f98ebc`：`validate_materials_draft()` 仅做结构/摘要/安全路径语法校验；`validate_materials_runtime()` 才显式读取主机 CLI/Home；新增无凭据回归测试；receipt/readiness/run/template 已重绑 `353/352/1`；最新独立 max review 确认本地边界通过，但 E2H25/F50/F51 仍未闭合 |
| F67 | Authority 部署探针曾直接读取服务私有 Ledger；因服务目录权限不可读而将 Ledger Head 编码为 `sha256("<unavailable>")`，造成交易事实的假证据 | S1 | resolved-locally / fresh-source-review-pending | `c7b7562`：删除私有文件 digest fallback，commit/abort 前后统一使用 Authority Socket `probe.ledger_head`，并加入禁止 `_file_digest` 的回归测试；E2H25/F50/F51 仍未闭合 |

## Current independent-review synthesis

- 最新 `gpt-5.6-sol + max` 审查对 `2cdd5d4` 的结论为 `NO-GO`：正式 Suite 原始工件不可复核，且指出测试回执路径可能读取 Codex Home；本地已由 `9f98ebc` 将 draft/runtime 校验分离并重新生成 `353/352/1` 证据，待最终推送后 fresh source-bound 复核。
- 本轮本地修复只解决可在仓库内证明的部分：typed raw facts、source/provenance 字段闭合、叶子状态重算、统一 Authority bundle verifier，以及 manifest/authorization/live admission 的 contract/evidence digest 绑定。
- 不把 `operator_observation_digest`、本地 raw fact path、合成 PASS fixture 或 digest 自洽当作 E2H25；可信部署仍需要 operator-owned 真实服务、不同 UID/GID、socket/key/ledger 身份、prepare/commit/verify/abort/restart/replay/rejection matrix 和可复核的原始工件。
- 因此当前允许进入的是“推送 → 精确 source-bound max review”，不允许生成 e2 permit、调用 Provider、运行 Transport Canary、Screen 或 Formal。
- E2H27 后仍保持同一边界：本地 Attestation 验证闭合不等于 operator-owned Authority 已部署；必须先推送并完成新的精确 source-bound max review，再由 operator 提供真实跨 UID/GID、重启、拒绝矩阵和可信 ledger/签名证据。
- E2H37 修复后，草稿材料验证与 live host 验证已分离；测试回执和独立 source review 不应调用 `validate_materials_runtime()`，也不应读取 Provider Home。该修复不改变 E2H25/F50/F51 的外部阻断。
- E2H38 修复后，Authority 部署探针不再读取服务私有 Ledger，也不再把不可读路径编码为 `<unavailable>`；commit/abort 前后 Ledger Head 改由 Authority Socket `probe` 返回并绑定到交易事实。当前本地回归为 `356/355/1`，fresh source-bound review 仍待推送后执行；E2H25/F50/F51 继续阻断。

## Errors / Failed Attempts

| id | action | result | likely cause | next changed strategy |
|---|---|---|---|---|
| E1 | Terra/xhigh Screen | 40 trials all return code 2 | exact provider/CLI cause unavailable by design | new Generation + typed failure evidence |
| E2 | historical e1 Sol/high Canary | exactly one attempt; bridge/CLI classified `provider/unknown_nonzero_exit`, return code 2 | provider 原始回执未保留，不能把 bridge/CLI 分类升级为 provider 已确认结论 | do not retry; record redacted canonical result, terminate the generation, and request independent review |

## Decisions

| decision_id | decision | reason |
|---|---|---|
| D1 | 不在旧 Generation 内修补或补跑 | 防止跨 Generation 选择性重分类 |
| D2 | Canary 不计入 Screen/Formal 统计 | 只验证 transport readiness |
| D3 | 先独立 review 再真实调用 | 防止未经 source binding 的外部执行 |
| D5 | 单次 Canary 失败不自动重试 | 防止 provider/环境漂移被错误归因或消耗未授权调用 |
| D4 | WorkBuddyBench 后置到 M1 | 公开集不能替代 sealed/留出评估 |

## Reboot Facts

- Active task：`20260805-ghb-stage-d-pre-canary-hardening`
- Current phase：e1 已 terminal；e2 运行链、零模型材料和受控 egress guard 已刷新，Screen/Formal 继续阻塞
- Next safe action：推送 `f6996eb` 及证据/根状态提交，先做 code-only source-bound max review；随后补齐 E2H25 operator-owned Authority 工件，再做最终 source-bound review。未完成两步且未精确授权前不调用 Provider。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| Stage-D pre-Canary hardening contract | defer | updates | deferred | `docs/evidence/20260805-ghb-stage-d-max-progress-review.md` | local-independent-review | after E2H9-E2H12 and fresh remote review | `progress.md` Final Evidence Ledger | 不把本地 NO-GO 审查或未完成外部验证提升为 starter/global knowledge；owner: main Codex |

完整历史 Findings 保留于 [`docs/history/findings-20260804.md`](docs/history/findings-20260804.md)。
