# Progress

## Current Status

- 当前阶段：e4 Task 0 独立 plan review `FAIL`（5 High / 3 Medium）；docs-only fix round 1 等待 fresh rereview
- Active task id：`20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`e2-terminal-failed / e3-superseded-before-live-historical-parse-only / e4-plan-fix-round1 / fresh-rereview-required / implementation-not-authorized / external-actions-not-authorized / formal-m1-m2-dep-probation-production-blocked`
- Local review stop：`plan-review-only / implementation-authorized=false / runtime-changes=false / model-calls=0 / external-actions=false`
- Template scale：compact
- Current focus：机械关闭 Task 0 review 的 5 High / 3 Medium，保持 plan-only 与零外部动作
- Next Action：完成 docs gates 后请求 fresh Task 0 rereview；Task 1 runtime 仍需另行授权

## 2026-08-09 e4 Screen shadow Task 0

- 目标 Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`；e3 记为 `superseded-before-live / historical-parse-only`。
- 设计终点：同一最终冻结 candidate 上 1 Canary + 40 Screen shadow + independent review，最多 41 模型调用，随后 mandatory STOP。
- Fix round：persistent execution ledger、Formal pre-permit/Popen hard deny、short-lived operator risk acceptance、dormant/full-green Task 1–8、Task 9 last unlock，以及 arm-specific decision/readiness-v2 historical contracts 已写入。
- Task 14 只能 validate/bind Task 9 唯一 schedule；Formal 只有 pure validators，本轮无 executable Formal permit。
- 当前只改设计、计划、根三文件与 ignored SDD report；没有 runtime、starter、benchmark、evidence JSON 或外部动作。
- Fresh rereview 未完成；e4 plan ledger 行保持 BLOCKED，不记录 PASS。

## 2026-08-07 e2 terminal result and e3 decision

- e2 一次性 authorization 已消费；真实 Canary 只启动 1 次，保守记录 1 次 model-call start，return code=`2`，结果失败且不可重试。
- e2 已写入 Generation termination；任何新 nonce、root 或 package 都不能重放同代。
- bounded Home 安全元数据显示 `auth_mode=chatgpt`；冻结 CLI 可观察到 ChatGPT backend 路由，而 e2 只允许 `api.openai.com:443`。
- 由于失败 Egress Receipt 未持久化，现有证据支持“路由合同漂移”为强解释，但不支持精确 denied CONNECT 或 Provider 服务失败主张。
- 用户选择方案 A：提升 e3，精确绑定 `chatgpt.com:443` / SNI、认证模式、失败收据与诊断透传。
- e3 设计终局复核 `PASS`（C/I/M=`0/0/0`）；Task 0–11 已逐任务 TDD 实现并完成独立复核，Task 12 已执行全量本地收口。
- Blocked By：push 尚未授权；host-bound pre-live、部署、Authority、新 Canary、Screen、Formal、M0 均继续阻塞

## Historical e3 Completed

- e4 design 与 Task 0–15 implementation plan 已形成可验证草案；Task 0 validators/commit/review 在完成前不记 PASS。
- e3 书面设计、五轮隔离设计审查、Task 0–12 详细 TDD 计划与本地/fake-upstream 零模型实施均已落地。
- Task 0–11 的 Auth Metadata/Route、Network Policy/Guard、Receipt v2、Diagnostic Envelope/total derivation、readiness 与跨层变异闭包已逐任务独立复核；最后源码/测试提交为 `2aee474ba90eb763d247eb704484df0d206369f4`。
- Task 12 fresh local closeout：`compileall` exit 0；`558/558 PASS`、`0 skipped`；traceability、active-task migration、repository self-check 和 G10/R21 benchmark 零差异检查均 exit 0。
- source-only clean-checkout evidence：detached/no-remote/no-branch clone 中 Test Receipt emit + replay PASS，`558 total / 557 executed / 1 skipped`；source digest=`sha256:7632b987…8d87`，manifest digest=`sha256:b10836b9…24ce`；独立 reviewer `PASS`，review digest=`sha256:8361ba3f…7aba0`。
- 本轮 Provider/API/model calls=`0`；没有 push、部署、Authority 刷新/操作、授权签发、Canary、Screen、Formal、M0 或 Instrument Attestation。

## Historical Completed

以下是按发生时间保留的历史完成记录；其中“未执行”“Provider calls=0”只描述对应步骤当时的
状态，不覆盖文件顶部的当前 Gate。

- 脱敏失败 taxonomy 和 Adapter/Coordinator Ledger 字段。
- `gpt-5.6-sol/high`、Generation、Manifest、Authorization、Bridge、Permit 精确绑定。
- 相位化一次性授权：Canary → Screen → Formal，带 scope digest、nonce 和 predecessor 证据。
- 授权 scope digest 覆盖 pre-live review 证据；bridge 底层拒绝非当前 Sol/high route。
- endpoint/configuration/resource 运行时合同重新计算，拒绝内容漂移。
- 零模型 Route Readiness（resolved CLI/Node、bounded Provider Home/config/model/effort/Sandbox）。
- 独立 Transport Canary、报告自洽 Digest 和 Screen admission gate。
- Provider stderr 超限立即终止 process group；旧 Terra route 在 bridge 边界也被拒绝。
- 新 Generation 模板、根状态压缩、历史文件归档和第三方审核交接。
- 非机密 Canary 材料模板、草案校验器和执行前硬停止清单。
- 当前提交对应的外部 pre-live intake 与独立 reviewer 交接要求。
- 用户已确认 Transport Canary scope；该决定不等于可执行 permit。
- 独立审查发现的材料校验 fail-open 已修复，并增加合同语义、token accounting、generation、schedule、hard-stop 和空 authorization 回归。
- Provider Epoch/Catalog 现在是带 availability/source 的条件证据；Canary 可记录 unavailable，
  Screen/Formal 仍要求 available Epoch 或未来的等价 drift bundle。
- profile_validity 与 phase authorization window 已分离；Canary 授权窗口最长 24 小时且一次性。
- 历史 fresh source-bound review 曾绑定 review checkout `130abea` / runtime `f985ddc` /
  `sha256:11524dfa…`；仅覆盖旧本地运行边界，不能替代当前 `1c4c332` review。
- 历史 `f985ddc` 路径将 `model_digest_kind=route-contract` 限制为 Canary，并保留 `global_m0=false`、`attestation=false`；后续 e2 在执行前继承了这些边界。
- 历史提交 `3120356` 仅新增 runtime-only Canary admission 的 test-only 回归，未改变当时的 Stage-D runtime source closure；该提交当时为 `200/200 PASS`，不代表当前计数。
- 独立 source-bound reviewer 对 `f985ddc` route-contract/Canary-only closure 的历史结论为 `PASS`；该结论未覆盖后续 e2 运行链。
- 授权前对 review record 做了 schema-normalization：顶层字段已闭合，`validate_canary_prelive_review`
  通过，当前 review digest 为 `sha256:9f9207ff…`；这仍是非授权本地证据。
- 新独立复核对 `fa051ff` 返回 FAIL/NO-GO；已用 TDD 修复授权窗口、Endpoint/Runtime 合同语义、外层可执行摘要、持久 nonce registry，以及 Authorized Adapter 的 phase-start/source recheck gate；Screen/Formal 暂时继续硬阻断。
- 历史 e1 Generation 曾获得一次、且仅一次 Transport Canary 授权；该授权已消费，e1 调用返回 `provider/unknown_nonzero_exit`、return code `2`，同代已 terminal，不重试；e2 的 E2H40 permit 后来也曾过期未消费，这与最终 Task 12 permit 不同。
- 历史 e1 Canary 记录：`attempt_count=1`、`model_call_count=1`、`passed=false`；没有生成 M0/Attestation，也不为后续 e2/e3 提供授权。
- Canary 结果仅保留脱敏字段和摘要：`docs/evidence/20260804-ghb-stage-d-transport-canary-result.json`；原始 provider stdout/stderr 未进入仓库。
- 失败报告已补齐执行时间、授权 scope digest、nonce digest、不可重试标记、诊断闭合状态、验证源码 digest 和历史投影来源 digest；原始报告只作为摘要来源，不被重新解释为 provider 证明。
- 同一 Experiment Generation 的失败现在写入私有原子终止记录；即使更换 nonce、permit 或 root，也不能在同代再次调用。
- 终止记录的脱敏副本已纳入 `docs/evidence/20260804-ghb-stage-d-generation-termination.json`。
- Canary admission 现在在 authority-owned 的唯一状态根上原子获取 generation lease；packet 不能通过更换 replay registry root 绕过同代终止锁，并覆盖跨 root 回归。
- 历史报告与终止记录现在有版本化 projection、独立公开 source-record preimage、当前 verifier/source digest 和双向 provenance 重建校验。
- 失败分类采用闭合 stage/code/retryability registry；终止记录的三个 UTC 时间戳均进行类型、格式和顺序校验。
- Successor e2 已贯通 `authorization`、`manifest`、`route_readiness` 和 live Canary admission；e1 仅保留为历史/撤销 Generation。
- Receipt rehydration 现在从 canonical report 重建，不接受 receipt 自报 `passed`、return code 或 failure 字段；对应伪造失败报告为成功 receipt 的负向测试已加入。
- Receipt consumption marker 现在写入 authority-owned、digest-keyed registry；复制 receipt/report/source 到另一目录不能重置一次性消费状态。
- Authority root 由 OS operator home 解析，不受 `HOME` 或 packet 路径控制，并检查 root 权限与父链安全性。
- 上一轮 max 独立进度审查结论为 `NO-GO`：本地实现验证通过，但根状态仍有 review 目标和活动 Generation 链接漂移；这些问题已在本轮状态修订中处理，等待对当前 checkout 的下一次精确复核。
- 已新增闭合 OpenAI network policy：精确 `codex exec -c` allowlist、policy digest、configuration/materials/manifest drift 校验，以及 Host-owned egress guard。live bridge 缺少 guard 即 fail-closed，并统一使用 `--unshare-net`；Guard 只接受 `CONNECT api.openai.com:443`，本地合同不等于 Provider 已验证。
- 针对 `eda1e30` max review 的本地修复已完成：Guard close/receipt/SNI 计数和 proxy worker/connection/byte/time 上限、bwrap fake-upstream/wrong-SNI/IPv4/IPv6/UDP 直连负向矩阵、真实本地 Codex credential-boundary 零模型 probe、run manifest 与严格根状态 gate 均已加入；E2H13–E2H38 当时冻结为 `356/355/1` 与 `c7b7562d`，现已由 E2H41–E2H44 的新 runtime/evidence binding 取代。
- 上一轮独立 max 审查为 `NO-GO`：外部 Completion Authority 尚未部署，旧证据闭包和 clean-clone 复核此前不成立；E2H21 已修复本地跨 UID/GID 权限模型，新的 source-bound 复核仍待完成。
- E2H17/E2H21 已在代码和聚焦测试中收口：成功 Receipt 绑定 completion marker、lease digest 和 report digest；进程内 Authority 不能通过公开安装入口，reservation 在 Adapter 前执行，commit/abort 具备幂等协议；服务端要求 allowlisted client UID/GID，socket 使用 `0660`，客户端固定校验 peer UID/GID；真正的不同 UID 服务部署与跨进程证据仍未配置。
- E2H18 已完成：历史 Generation 测试不再读取 ignored `.agent-state`，改用 tracked fixture；E2H19 已加入 GHB 专用 canonical readiness manifest，绑定 implementation/runtime commit、Stage-D source digest、route-readiness/run-manifest digest、测试数、credential boundary 和非授权状态。
- readiness/test receipt 已进一步绑定当前 Stage-D source closure、测试树、Runner、净化环境和稳定化输出摘要；旧 ancestor source digest 会被拒绝。当前 Receipt v2 记录 `360/359/1`，skip 原因为冻结最小 PATH 下未暴露 Codex+bubblewrap 组合探针。材料草稿路径只做无凭据结构校验；运行时路径必须显式调用 host-artifact validator。
- 已实现外部 Completion Authority 部署合同、零模型 synthetic probe、跨 UID/GID/拒绝矩阵接口和 blocked 证据；该实现仍未获得真实部署资格，且 max 审查发现身份字段和 PASS 证据来源需先修复。
- E2H22 已完成本地修复：服务端 socket/peer 使用独立 service UID/GID，客户端 allowlist 与当前进程使用独立 client UID/GID；合同拒绝身份复用，并由测试锁定构造参数。
- E2H23 已完成本地修复：Authority probe 只接受带 digest 的 typed raw fact leaf；状态由叶子重算，拒绝裸 `pass`、状态伪造和不完整 rejection matrix；readiness 现在重新执行 Authority evidence verifier。该证据仍是本地结构证明，不等于可信 operator 部署。
- E2H24 已完成本地修复：`verify_authority_deployment_binding()` 作为单一 bundle 校验入口，contract/evidence digest 同时进入 manifest、authorization scope 和 live admission；无 passing external bundle 时 admission 继续 fail-closed。
- E2H31 已接收并校验用户提供的非机密 endpoint 合同，canonical digest 为 `sha256:0206942bb879ba6f366bf59d5c6d0fb44afcedb7430e300820aa0766cae21044`；Provider Epoch/Catalog 明确为 unavailable，仍只允许作为 Canary 条件证据，不能支持 Screen/Formal。
- E2H32 已由独立 `gpt-5.6-sol + max` 子代理只读核验本地 Codex CLI：版本 `0.146.0`、Python/CLI/bridge 摘要、network/egress policy 摘要和受控 Home 摘要均已写入材料；原始 Home 的额外 `tmp` 目录未被绑定，材料改用仅含允许文件的临时受控快照，凭据内容仍排除。
- E2H27 已完成本地修复：Completion Authority Attestation 使用独立签名域和派生密钥，challenge 一次性消费并绑定 ledger head；Attestation body 绑定 contract/evidence/source/runtime，live admission 通过外部服务重新验证，不接受任意 payload 或通用 completion 签名。
- 历史 e2 runtime 代码提交为 `698de2eba2f7f6da1d4e91639b0148a10499bc9f`，Stage-D source closure 为 `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`；Test Receipt 绑定 `f2c7fb6`，冻结测试为 `360/359/1`，其生成时 readiness 为 `prepared-not-authorized`。
- 最近一次隔离 `gpt-5.6-sol + max` E2H25 review 对旧 HEAD `92a5132…` 与 runtime `c7b7562…` 给出 bounded `PASS`；它是历史证据，不覆盖当前 `698de2e` runtime，必须重新部署和复核。
- E2H40 已在 client `997:988` 的新鲜 Authority package 和独立 live verification 上签发 exact e2 Canary authorization package；canonical digest=`sha256:134b2b99870abe687cd36f5144d5f5d26b40e5b13deea751196b74337dca4bc0`，file digest=`sha256:d436f62706220da0530383d06fff7b7068c3368081d37286cfb2ba92714e166c`。独立重算确认 Generation/model/review/source/runtime/Home/argv/contract/evidence 全部闭合，Provider calls=0、Canary executed=false；一次性 nonce 只保留在 `/tmp` 未跟踪包中。
- E2H41 已在 `698de2e` 用真实 `#!/usr/bin/env node` 测试证明并修复 Bridge 环境断链：live 子进程只接受 bound Node + fixed system PATH 与 `127.0.0.1:18080` proxy；host/empty environment 在 Codex 启动前 fail-closed。
- E2H42 已在 `698de2e` 把 Generation 持久状态移到固定 `/var/lib/ghb-stage-d/client-state/<uid>/termination`，并以局部 `safe.directory=<resolved source>` 支持 `997:988` 读取 root-owned checkout；不写全局 Git 配置。
- E2H43 已提交 root-only 运维手册，覆盖独立 Git checkout、只读 Node Runtime、私有 bounded Home、state/replay/run roots 和 UID 997 零模型探测；对应 operator 部署已在 E2H47 执行，未调用 Provider。
- E2H44 已在 `f2c7fb6` / `2a64782` 将测试夹具、Test Receipt、run manifest 和 readiness 重绑当前源码：`360/359/1`，静态清单验证与完整 Test Receipt 重放均 PASS。
- E2H46 隔离 `gpt-5.6-sol/max` reviewer 独立确认四方 HEAD、36 文件 source closure、canonical evidence 和 `360/359/1` 重放，结论为 `PASS` 进入 operator deployment；未执行 sudo、未调用 Provider，不能外推为 live PASS。
- E2H47 operator 部署已完成：Runtime Commit `bd619065…`、Source Digest `sha256:23831d1d…472a`、Binding Set `sha256:df5c5551…464f`、Exact Argv `sha256:5a7787e6…b67e`、Deployment Record file digest `sha256:db9ba06a…bbf8`；48 项 host checks 和 Authority probe 通过；“Provider calls=0 / Canary 未执行”只描述该部署检查时点。
- 对 E2H47 的隔离 deployment-bound review 已复核公开 checkout、Node、record、摘要和 owner/mode；由于 reviewer UID 无法进入 UID 997 私有 roots，最终仅为 `INCONCLUSIVE`。方案 A 已获用户批准，书面规格规定以 Runtime 闭包外的零模型 verifier 闭合该证据缺口；该工作不授权 Canary。
- E2H49 Tasks 0–1 的 implementer-observed 本地原子 TDD：implementer 先观察 verifier 不存在的 import RED，再实现 canonical JSON、SHA-256、bounded exact JSON FD reader、closed Input Binding 和逐层 field-set equality 的真实嵌套 Deployment Record parser；review 修复后为 `37/37 PASS`。该 RED→GREEN 序列尚未独立复核，也不是独立 source review、root host execution 或私有部署证据 PASS。
- E2H49 Task 6 已由 `eed2916…`、`51b6755…`、`3be47c0…`、`d7bd240…` 完成本地返工：关闭 success transcript result semantics、总 child deadline、Git subprocess output/timeout、Provider Home early cardinality 与 supervisor cleanup；最终 scoped max review 0 Critical/Important/Minor，full suite `215/215`。
- E2H49 Task 7 round 3 删除 generic unittest/stack/subprocess introspection oracle，改为 16 个显式代表性 row witnesses 和 fresh regressions；round 4 再闭合 wait-before-drain、worker 环境继承和 alternate-test-source 自证：parent 持有 source FD/bytes/digest，child 只从该 FD 执行，双流有界 drain、总 deadline、process-group kill/reap/gone 与精确三键 env。focused `14/14`、full `229/229`，隔离 max scoped review 0 Critical/Important/Minor、`READY_FOR_TASK7_CLOSE=YES`。claim 仍不外推为逐 code witness、Task 8、私有主机证据或 M0。
- 后续 whole-branch review 推翻了上述 round-4 最终性：runner 未重算 dynamic success provenance，Task 7 顶层 module loader 仍可读取 forged timestamp `.pyc`。统一修复 commit `7273738…` 先取得 9 个真实 RED，再重算 checks `1/2/6/8/9/10`、Provider aggregate、Authority projection，并以 held source bytes 直接 compile/exec runner/verifier；source facts、parent/worker postflight 和 parent FD lifecycle 已闭合。当前本地 full `240/240`；scoped re-review 关闭这些原 finding，但新开 F80。
- 用户授权的 F80-only 第二修复波通过真实 `load_module()` 注册第三 source FD；旧 seam 错误返回 0，focused RED 为 `AssertionError: 0 == 0`。GREEN 将 CLI harness 例外集机械收窄为固定 `stage_d_private_state_runner` / `stage_d_private_state_verifier` 两枚 FD；第三 source 与原 `/dev/null` 负例均 fail closed。Task 6 manifest 保持精确 28 项；scoped max re-review 判定 addressed 且新 Critical/Important 为 0。
- 用户授权的 F81-only 修复波覆盖 AF_UNIX/INET、AF_PACKET audit 与 large-JSON 三个真实隔离 verifier helper：matching timestamp-pyc RED `3/3 FAIL` 且均出现 forged marker；GREEN 统一为 parent-held verifier FD/source bytes bootstrap，child 有界 regular-file 校验后直接 `compile/exec`，parent drain/exit 后复核 FD/path/stat/bytes。已精确清理相关 ignored verifier pyc；Task 6 manifest 保持 28；后续 whole-branch re-review 已 PASS。

## Historical Validation

| command | result | evidence |
|---|---|---|
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py RootRunnerTests.test_process_check_source_digest_is_recomputed RootRunnerTests.test_network_check_source_digest_is_recomputed RootRunnerTests.test_termination_check_source_digest_is_recomputed RootRunnerTests.test_replay_check_source_digest_is_recomputed RootRunnerTests.test_canary_check_source_digest_is_recomputed RootRunnerTests.test_claim_check_source_digest_is_recomputed RootRunnerTests.test_provider_aggregate_is_recomputed_from_credential_fact RootRunnerTests.test_authority_projection_digest_is_recomputed -v` | PASS (`8/8`) | 统一 final-review dynamic provenance GREEN |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py RowWitnessArchitectureTests -v` | PASS (`8/8`) | source-only loader、held source facts、parent FD/drain/postflight 与 supervisor |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py AdversarialMatrixCoverageTests -v` | PASS (`8/8`) | 16 row witnesses、fresh regressions、`task6-28` |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS (`240/240`; `18.576s`; zero failures/errors/skips) | unified final-review fresh full suite；scoped re-review found F80 outside this run's negative coverage |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py VerifierCliTests.test_cli_rejects_a_third_registered_held_module_source_descriptor -v` | RED before seam fix: FAIL (`1/1`; `AssertionError: 0 == 0`); GREEN after fix: PASS (`1/1`) | 真实 `load_module()` 第三 held source FD 不得扩展 CLI audit 例外集 |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py VerifierCliTests -v` | PASS (`16/16`; `0.190s`) | 固定 runner/verifier FD pair；第三 source 与任意 extra FD 均拒绝 |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py RowWitnessArchitectureTests AdversarialMatrixCoverageTests -v` | PASS (`16/16`; `12.142s`) | Task 7 held-source digest/fresh-worker/matrix；包含 fresh `task6-28` 且 manifest 数量不变 |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS twice (`241/241`; `21.633s` / `19.739s`; zero failures/errors/skips) | F80-only 第二修复波 fresh full suite and final pre-commit repeat |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS twice (`241/241`; `19.555s` / `20.308s`; zero failures/errors/skips) | controller fresh serial repeats after F80 scoped review |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py VerifierCliTests.test_cli_rejects_a_third_registered_held_module_source_descriptor -v` | PASS (`1/1`) | controller focused F80 verification |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py IsolatedVerifierHelperSourceOnlyTests -v` | RED before handoff: FAIL (`3/3`; forged marker in every helper; `0.228s`); final GREEN class: PASS (`4/4`; `0.197s`) | three F81 real timestamp-pyc regressions plus drain/postflight path-drift regression |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py SourceOnlyModuleLoaderTests SocketAuditHookTests IsolatedVerifierHelperSourceOnlyTests -v` | PASS (`8/8`; `0.408s`) | source-only loader, every isolated socket helper, and parent postflight |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py VerifierCliTests -v` | PASS (`16/16`; `0.198s`) | CLI and large-JSON isolated helper |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py RowWitnessArchitectureTests AdversarialMatrixCoverageTests -v` | PASS (`16/16`; `11.030s`) | Task 7 fresh-worker/matrix；fresh Task 6 remains exactly 28 |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS twice (`245/245`; `18.713s` / `19.298s`; zero failures/errors/skips) | F81 final fresh full suite repeats |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py IsolatedVerifierHelperSourceOnlyTests SourceOnlyModuleLoaderTests SocketAuditHookTests VerifierCliTests RowWitnessArchitectureTests AdversarialMatrixCoverageTests -q` | PASS (`40/40`; `11.848s`) | controller F81/source/socket/CLI/architecture/matrix focused verification |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS twice (`245/245`; `18.692s` / `18.823s`; zero failures/errors/skips) | controller fresh full repeats after F81 scoped review |
| F82/F83 exact regressions | RED: mismatched commit interface absent；65-byte synthetic stream froze 65 bytes；1 MiB real child reached deadline. GREEN: PASS (`4/4`; `0.069s`) | exact commit equality、shared stream cap、real process-group kill/reap |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py RootRunnerTests -v` | PASS (`64/64`; `6.090s`) | F82/F83 root runner and lifecycle suite |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py IsolatedVerifierHelperSourceOnlyTests SourceOnlyModuleLoaderTests SocketAuditHookTests VerifierCliTests RowWitnessArchitectureTests AdversarialMatrixCoverageTests -q` | PASS (`40/40`; fresh source digest rebound) | F82/F83 post-change source/socket/CLI/architecture/matrix |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS twice (`248/248`; `21.209s` / `19.921s`; zero failures/errors/skips) | F82/F83 controller fresh full repeats |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | PASS / exit 0 | F82/F83 controller repository self-check |
| fresh isolated Task 8 source review against `b08dde75…` | PASS（C/I/M=`0/0/0`；F82 mutation `40/40`；F83 synthetic/real PGID `6/6`；RootRunner `64/64`；focused `40/40`；full `248/248` twice） | canonical record `docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review.json`；SHA-256 `f64e561d…e457`；`TASK9_ENTRY_ELIGIBLE=YES`；该行时间点 Task 9 尚未执行 |
| one authorized Task 9 root-host zero-model verifier run | PASS-unreviewed（run `20260807T075918Z-172512d71ee247c298ac5d0b8aa3561c`；exit `0`；stderr `0` bytes；canonical stdout；11 typed checks；SHA256SUMS all OK） | root-owned evidence directory；SHA256SUMS digest `sha256:541caabf585f4d49c6de658392cafb4cc5d2f85d19234007372e8ce70e5fafec`；no retry；Task 10 still required |
| fresh isolated Task 10 typed-leaf evidence reconstruction | PASS（C/I/M=`0/0/1`；12 closed files；11 SHA entries；11 typed leaves；source/FD/argv/identity/network/private-state/stdout-stderr-exit all reconstructed） | `docs/evidence/20260806-ghb-stage-d-e2-private-state-execution-review.md`；SHA-256 `d8c3b1d9021046c340718bce6ee895fe11a3aeb66a4e49b69c06a8fda2a93928`；F74 closed only for exact deployment/run；该行时间点 Canary 尚未授权 |
| Task 11 predecessor recheck and Canary request preparation | PASS-preparation-only（Runtime/Test Receipt zero drift；Task 8/9/10 digests current；request=`1 attempt / 1 model call / 120s / no retry`） | request recorded in `task_plan.md`；fresh Attestation missing；package not issued；fresh user Canary authorization missing；Provider/model calls=0 |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py RowWitnessArchitectureTests AdversarialMatrixCoverageTests -v` | PASS (`14/14`; `10.620s`) | Task 7 round 4：16 representative witnesses、fresh regressions、source/env/supervisor regressions；scoped max review PASS |
| `PYTHONDONTWRITEBYTECODE=1 python3 docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q` | PASS twice (`229/229`; `0 failures/errors/skips`; `17.619s` / `17.328s`) | controller fresh serial repeats after Task 7 state closure |
| `python3 -m py_compile docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py` | PASS | runner/verifier/test syntax check |
| `git diff --exit-code bd619065577d2d4d5c6d6fb2b0d54161f9146d50 -- tools/ghb_phase1b docs/evidence/20260805-ghb-stage-d-test-receipt.json` | PASS / zero diff | deployed Runtime closure 与冻结 Test Receipt 未改变 |
| public Deployment Record `sha256sum` | PASS (`db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8`) | 仅核对已批准的公开记录 schema/digest；测试仍为 synthetic |
| Stage-D focused TDD suites | PASS (`131/131`; Bridge/environment、Sandbox/Guard、Generation state、foreign-owner Git、Canary boundary) | `tools/ghb_phase1b/tests/` |
| Stage-D full discovery / Test Receipt replay | PASS (`360 total / 359 executed / 1 skipped`) | official Test Receipt replay；skip 仅为冻结 PATH 下未安装 Codex+bubblewrap 的组合探针 |
| `python3 -m compileall -q tools/ghb_phase1b` | PASS | local command output |
| `git diff --check` | PASS | Task 7 local command output |
| runtime/Authority closure comparison | COMMITTED / local evidence rebound / old live binding stale | `698de2e` runtime、`f2c7fb6` test binding、`2a64782` evidence；新 deployment/review 前禁止 live |
| benchmark implementation comparison | PASS / unchanged in this worktree | `experiments/generic-harness-benchmark/` |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | PASS | F81 controller fresh serial run；exit 0；内置缺失 eval case 为预期反向用例，wrapper 最终成功 |
| synthetic + host-only Sol/high Route Readiness | PASS, `model_call_count=0`, network policy string/contract check only | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| source-bound pre-live review | PASS（E2H25 bounded；不授权 Screen/Formal/M0/生产） | `docs/evidence/20260806-ghb-stage-d-e2h25-i2-source-review.md` |
| historical e1 Sol/high Transport Canary | FAIL（一次、不可重试；bridge/CLI `provider/unknown_nonzero_exit`，return code 2） | `docs/evidence/20260804-ghb-stage-d-transport-canary-result.json` |
| Local Codex materials canonical validation | PASS（configuration/resource/runtime 摘要与 closed materials 校验；Provider calls=0） | `docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md` |

## Historical e3 Validation

| command | result | evidence |
|---|---|---|
| `PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q tools/ghb_phase1b` | PASS / exit 0 | empty output |
| `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v` | PASS / exit 0 | `558/558`；`0 skipped`；skip reason: none；`29.963s` |
| clean-clone `emit_test_receipt()` + `validate_test_receipt_against_root()` | PASS / exit 0 | `558 total / 557 executed / 1 skipped`；canonical digest `sha256:03bf0b0f…16b0` |
| `python3 starter-pack/project/.agents/scripts/validate-traceability.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json` | PASS / exit 0 | `11/11/11` scenario/verification/ledger rows；zero errors/warnings |
| `python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --format text` | PASS / exit 0 | all seven migration checks pass |
| `bash starter-pack/scripts/verify-workflow-self-check.sh` | PASS / exit 0 | final root-state rerun；`Workflow source self-check passed` |
| `git diff --exit-code 93f9997 -- experiments/generic-harness-benchmark` | PASS / exit 0 | zero output；G10/R21 baseline unchanged |

## Current gate state

- e1 Canary：历史上已运行一次并失败；同代已终止，不重试。
- e2 Canary：后来签发并消费了新的 Task 12 一次性授权；仅运行一次，return code=`2`、`passed=false`、不可重试，Generation termination 已持久化。E2H40 的更早 permit 仍是历史过期未消费工件。
- e3：从未进入 live，现为 `superseded-before-live / historical-parse-only`；不得再签发 live authorization。
- e4 runtime/freeze/source review：未实现、未建立。
- e4 push/host/Authority/Canary/Screen：均未授权、未运行；总模型调用为 0。
- Task 0 plan review：`FAIL`（High 5 / Medium 3）；fix round 1 已写入，fresh rereview 前保持 BLOCKED。
- Formal：本轮所有 public/CLI/operator execution 设计为 pre-permit/ledger/Popen hard deny；仅 pure validators 可 dormant，Formal 120 不可签发/消费。
- M1/M2/DEP/probation/WorkBuddyBench/Evolver/Production：未建立，全部阻塞。
- e2 live endpoint-only egress：历史 Guard 只允许 `api.openai.com:443`，但实际 bounded Home 为 `auth_mode=chatgpt`；该路由漂移是 e2 失败的最强解释，因失败 Receipt 未持久化而不能升级为精确 denied CONNECT 结论。
- Task 10 fresh 隔离 reviewer 已从 typed leaves 独立重建 Task 9 bundle 并给出 bounded PASS。F74 只对精确 deployment/run 关闭；这不建立 M0/Attestation，不授权 Canary，也不支持 Provider health 或 host-global call history。
- e4 最远终点：未来在各自独立授权和 gate 下完成 1 Canary + 40 Screen shadow + 独立 review 后强制 STOP；这不是实际业务生产试点。

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | plan-only |
| Current operation | review revised Task 0 e4 design/plan after fix round 1; hold before implementation |
| External execution boundary | external-live-blocked |
| Write authorization | none |
| Authorization source | Task 0 independent review FAIL accepted for docs-only fix; no runtime implementation authorization |
| Allowed write scope | none after fix commit; fresh rereview is read-only |
| Prohibited actions | runtime/starter/benchmark/evidence JSON, push, host/Home, deploy, Authority, permit, Provider/API/model call, Canary, Screen, Formal, M1/M2/DEP/probation/production |
| Finding disposition policy | accepted-as-finding-only |
| Transition decision | ask-user |

## Historical Task 0 Reviewer Start Authority（Round 0 FAIL / Expired）

| item | value |
|---|---|
| Authority mode | task-authorized |
| Authority source | controller-requested independent Task 0 plan review |
| Scope | read-only reviewer |
| Active task id | `20260809-stage-d-e4-screen-shadow` |
| Run ID | `e4_task0_plan_review_round0` |
| Repo path | `/home/lsy/code/codex-workflow` |
| Authorized roles | architecture / security / execution-accounting / state-consistency |
| Max reviewers | 1 |
| External model allowed | no |
| Expires | expired at review completion |
| Runtime policy status | completed-fail / no implementation authority |
| Runtime-enforced budget | hard-timeout 720 seconds；hard-turn-limit；hard-file-limit；no external actions |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | fix round 1 needs a fresh independent rereview, but this docs-fix authorization did not authorize starting that reviewer |
| Authorization scope | none |
| Authorization source | not-needed |
| Start required | no |
| Runtime policy status | not-needed |
| Start result | not-needed |
| Reviewer tool | not-needed |
| Review mode | not-needed |
| Model policy | not-needed |
| Reasoning effort | not-needed |
| Timeout policy | not-needed |
| Runtime-enforced budget | not-needed |
| Input package | not-needed |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Packet retention | not-needed |
| Durable review summary | not-needed |
| Review focus | fresh fix-round rereview after commit |
| Secret handling | not-needed |
| Verdict | not-needed |
| Disposition | accepted |
| Fallback | controller must separately authorize/start the fresh reviewer |

## Historical e3 Reviewer Start Authority

| item | value |
|---|---|
| Authority mode | historical task-authorized / consumed |
| Authority source | user confirmed source-only Scheme A, including isolated local review |
| Scope | read-only reviewer |
| Active task id | `20260805-ghb-stage-d-pre-canary-hardening` |
| Run ID | `e3_local_source_review` |
| Repo path | `/home/lsy/code/codex-workflow` |
| Authorized roles | source binding / evidence boundary / state consistency |
| Max reviewers | 1 |
| External model allowed | no |
| Expires | expired at e3 reviewer completion |
| Runtime policy status | historical completed / no current authority |
| Runtime-enforced budget | hard-timeout 720 seconds；hard-turn-limit；hard-file-limit |

## Historical e3 Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | source-only evidence required independent replay before any bounded PASS or push-eligibility claim |
| Authorization scope | task |
| Authorization source | user-confirmed source-only Scheme A |
| Start required | yes |
| Runtime policy status | allowed-local-only |
| Start result | task-authorized-started |
| Reviewer tool | fresh isolated Codex subagent |
| Review mode | direct-local-isolated |
| Model policy | `gpt-5.6-sol` |
| Reasoning effort | `max` |
| Timeout policy | reviewer-timeout |
| Runtime-enforced budget | hard-timeout 720 seconds；hard-turn-limit；hard-file-limit；no external actions |
| Input package | `docs/evidence/20260808-ghb-stage-d-e3-test-receipt.json` (`sha256:eed128f09cae5b4c7b8863e7828dd3d0b4e8d363a9a8584719bb426ad165bbd7`)；`docs/evidence/20260808-ghb-stage-d-e3-source-evidence.json` (`sha256:39406583d38c35db8cffc669db85ad2197befb0868bd1550c1df9003857c85fd`)；`docs/evidence/20260808-ghb-stage-d-e3-source-review-handoff.md` (`sha256:8fdddcb29144e3e12fd01e0805fba849e54699531fece723482004a421a77c2c`)；local-only |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Packet retention | not-needed |
| Durable review summary | `docs/evidence/20260808-ghb-stage-d-e3-source-review.json` |
| Review focus | direct parent / source binding / Test Receipt replay / path whitelist / non-authorizing state |
| Secret handling | metadata-only |
| Verdict | `PASS` |
| Disposition | accepted |
| Fallback | not-needed |

## Historical e3 Direct Blocker Review

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | preferred |
| Reason | Scheme A design and root-state consistency review |
| Authorization scope | task |
| Authorization source | explicit user request: 请子代理审核 |
| Start required | yes |
| Runtime policy status | allowed |
| Start result | task-authorized-started |
| Reviewer tool | isolated Codex subagent `/root/e3_design_blocker_review` |
| Model policy | `gpt-5.6-sol` |
| Reasoning effort | `max` |
| Timeout policy | reviewer-timeout |
| Runtime-enforced budget | hard-timeout: 720 seconds；prompt scope-limited |
| Input package | Git range `b7cb7f7..84e6486` plus named Stage-D source files |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Packet retention | not-needed |
| Durable review summary | `docs/evidence/20260807-ghb-stage-d-e3-design-blocker-review.md` |
| Review focus | architecture / security / state consistency |
| Secret handling | metadata-only |
| Verdict | `WITH_FIXES`（C/I/M=`0/2/2`） |
| Disposition | accepted；plan-authority/Handoff/notes fixes recorded in `6068e7e…` and the subsequent root-state commit；fresh rereview pending |
| Fallback | not-needed |

## Historical private-deployment Design Review

- Record：`docs/evidence/20260806-ghb-stage-d-private-deployment-design-review.md`
- Verdict：`CHANGES_REQUIRED`
- Runtime/Test Receipt drift：none observed
- Disposition：four S1 findings accepted into revised spec
- Transition：该历史 review 只支持当时的 Task 11 preparation；后续 e2 execution 已完成并 terminal，不适用于 e3

## Historical Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | preferred |
| Reason | external-system / security / release-risk |
| Authorization scope | task |
| Authorization source | user message explicitly requesting a gpt-5.6-sol + max independent review; standing opt-in for this task |
| Start required | yes |
| Runtime policy status | allowed |
| Start result | task-authorized-started |
| Reviewer tool | Codex subagent |
| Model policy | `gpt-5.6-sol` |
| Reasoning effort | max |
| Timeout policy | review-incomplete / reviewer-timeout |
| Runtime-enforced budget | hard-timeout + hard-turn-limit + hard-file-limit |
| Input package | `.agent-state/runs/20260805-stage-d-max-review/role-review/security/` |
| Packet validator status | pass |
| Packet validator command | `starter-pack/project/.agents/scripts/validate-role-review-packet.py --root . --packet .agent-state/runs/20260805-stage-d-max-review/role-review/security --risk-tier high --strict --require-result` |
| Packet validator exit code | 0 |
| Packet validator artifact | `.agent-state/runs/20260805-stage-d-max-review/role-review/security/packet-validator.json` |
| Packet retention | retained-during-active-task |
| Durable review summary | `docs/evidence/20260805-ghb-stage-d-max-progress-review.md` |
| Review focus | mixed / security / release-risk |
| Secret handling | metadata-only / redacted |
| Verdict | `NO-GO` |
| Disposition | accepted |
| Fallback | not-needed |

## Historical Reviewer Start Authority（Superseded / Complete）

| item | value |
|---|---|
| Authority mode | historical `task-authorized`；consumed and no longer current |
| Authority source | historical explicit user request: 请子代理审核 |
| Scope | read-only reviewer |
| Active task id | `20260805-ghb-stage-d-pre-canary-hardening` |
| Run ID | `e3_design_rereview`（historical / superseded） |
| Repo path | `/home/lsy/code/codex-workflow` |
| Authorized roles | architecture / security / state-consistency |
| Max reviewers | 1 |
| External model allowed | no；isolated local Codex subagent only |
| Expires | expired at reviewer completion |
| Runtime policy status | historical run completed；no current authority |
| Runtime-enforced budget | hard-timeout + hard-turn-limit + hard-file-limit |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| not-needed | assessment-only | not-created | fresh fix-round reviewer not started in this authorization | not-needed | accepted | controller authorization/start required |

## Historical Task 0 Role Review Summary（Round 0 FAIL）

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| e4-plan | assessment-only | Task 0 commit `c8f9098668a9957b168533649b54d677d74806de` | authority / accounting / Formal deny / provider claim / migration / decisions | FAIL (H=5, M=3) | accepted | fix round 1 authored；fresh rereview required |

## Historical e3 Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| source-evidence | assessment-only | `docs/evidence/20260808-ghb-stage-d-e3-source-review.json` | direct parent / source binding / Test Receipt replay / non-authorizing state | PASS | accepted | none |

## Final Evidence Ledger

以下 Ledger 保留 e2/e3 历史结果并新增 e4 plan-only 门。e4 runtime 和外部 evidence 尚不存在；不得把计划状态记为相应 PASS。

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| local-stage-d-contracts | S-local | contract | PASS | full `360/359/1`；Test Receipt replay、compile、diff-check、self-check PASS | PASS | `docs/evidence/20260805-ghb-stage-d-test-receipt.json` | 仅支持本地合同；不授权 live |
| runtime-immutability | S-scope | boundary | PASS / independently-reviewed | current source/runtime closure and canonical evidence replay | PASS | `docs/evidence/20260806-ghb-stage-d-e2-runtime-deployment-source-review.md` | 仅支持进入 operator deployment；live 仍阻塞 |
| route-readiness | S-zero-model | permission-deny | PASS-local | zero-model readiness artifact; model_call_count=0; bounded-home credential probe | BLOCKED | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` | readiness 不是 Canary 授权；独立复核仍待完成 |
| e2-pre-canary-hardening | S-hardening | failure-path | DEPLOYED / TASK 10 PASS | E2H47 public deployment record plus independent private-state evidence reconstruction | PASS | `docs/evidence/20260806-ghb-stage-d-e2-private-state-execution-review.md` | 该行是执行前历史证据；后续 e2 Canary 已执行失败并 terminal |
| e2-private-deployment-evidence | S-private-deployment | boundary | TASK 10 INDEPENDENT PASS | Task 9 immutable run plus fresh independent reconstruction of 12 files / 11 SHA entries / 11 typed leaves；C/I/M=`0/0/1` | PASS | `docs/evidence/20260806-ghb-stage-d-e2-private-state-execution-review.md` | historical row-time result：F74 closed-scoped；Canary preparation eligible but not yet authorized；later superseded by Task 12 terminal failure |
| e2-transport-canary | S-canary | failure-path | TERMINAL FAIL | exactly one consumed authorization；1 attempt / 1 conservative model-call start / no retry；return code 2 | FAILED | private execution report + Generation termination | terminal；no retry；no Screen/Formal/M0/Attestation；failure Receipt unavailable；not reusable by e3 |
| screen-formal-gate | S-screen-formal | permission-deny | MISSING | coordinator state; no authorization | BLOCKED | `task_plan.md` | Screen/Formal 继续硬阻断 |
| e3-diagnostic-contract | S-e3-diagnostic | contract | DESIGN REVIEW PASS | exact JSON types, rc identities, reason registries and total derivation independently reviewed | PASS | `docs/evidence/20260807-ghb-stage-d-e3-design-authority-review.md` | design-only；no runtime or later-phase claim |
| e3-auth-route-contract | S-e3-auth-route | boundary | DESIGN REVIEW PASS | fixed route identity/full Generation and cross-layer equality independently reviewed | PASS | `docs/evidence/20260807-ghb-stage-d-e3-design-authority-review.md` | design-only；no live admission |
| e3-plan-checkpoint | S-e3-plan-checkpoint | permission-deny | PLAN COMPLETE / VALIDATOR PASS | historical Task 0–12 TDD plan；traceability, reviewer assessment and active migration were machine-valid | PASS | `docs/superpowers/plans/2026-08-07-stage-d-e3-chatgpt-canary-remediation-implementation.md` | historical checkpoint；the later local implementation used a separate explicit authorization and is now complete |
| e3-local-implementation | S-e3-local-implementation | contract | LOCAL SOURCE REVIEW PASS | Task 0–11 reviewed commits；Task 12 fresh `558/558`、`0 skipped`；source-only receipt `558/557/1` independently replayed | PASS | `docs/evidence/20260808-ghb-stage-d-e3-source-review.json` | source-only；eligible to request separate push authorization；no push or external authorization |
| e4-plan-contract | S-e4-plan | permission-deny | REVIEW FAIL / FIX ROUND 1 | 5 High + 3 Medium accepted into revised ledger/Formal/risk/migration/decision/readiness contracts | BLOCKED | e4 design, implementation plan and ignored Task 0 report | fresh rereview required；no runtime or external qualification |
| e4-screen-shadow | S-e4-screen-shadow | boundary | NOT RUN | no e4 freeze, push, host, Authority, Canary, risk acceptance, persistent ledger results, receipts or review exists | BLOCKED | not produced | maximum future endpoint is Screen shadow review then STOP；not production |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | DENY BY DESIGN | Formal execution/M1/M2/DEP/probation/production remain outside this round | BLOCKED | e4 design and root state | no later-phase inference from plan or future Screen result |

## Historical e2 Handoff

- Historical deployed e2 Runtime Commit：`bd619065577d2d4d5c6d6fb2b0d54161f9146d50`；Stage-D runtime bytes 继承实现提交 `698de2e`；e2 已 terminal，不再是 live candidate。
- Historical row-time candidate：e3 当时只有 local source evidence review `PASS`；现已在 live 前被 e4 取代，不得使用该历史 handoff 请求 push 或 permit。
- Current written e3 design commit：`6068e7ebc6402b98d071644a3026f57f436a4e81`；只修改规格，不改变 Stage-D source closure。
- 旧 route-contract review 绑定 `f985ddc` / `sha256:11524dfa…`，已标为历史参考，不能替代当前 e3 fresh design rereview。
- Historical e2 source digest：`sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`（只适用于已终止 e2）
- Network policy digest：`sha256:704b7e76950276961b0b14b4eda527f4b1a1a80852b8d0523a263b0d0dc34fbe`
- Egress guard digest：`sha256:bc782238899d159dc1f74721a1204c1757a3bea74618fdd1d070261204e7612d`
- Historical route-contract review record（non-authorizing）canonical digest：`sha256:9f9207ffa45220e0e652aa2a486afe5177565151a9b49ac5e8afef09758eb828`
- Conditional provider evidence spec：`docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md`
- Canary materials template：`docs/evidence/20260804-ghb-stage-d-canary-materials-template.json`

## Historical e2 Handoff References

- Canary materials contract：`docs/evidence/20260804-ghb-stage-d-canary-materials.md`
- External pre-live intake：`docs/evidence/20260804-ghb-stage-d-canary-prelive-intake.md`
- Canary scope decision：`docs/evidence/20260804-ghb-stage-d-canary-scope-decision.md`
- Previous Source-bound I2 review：`docs/evidence/20260804-ghb-stage-d-prelive-review-g10.md`（因实现变更已 stale）
- External material intake：`docs/evidence/20260804-ghb-stage-d-canary-external-material-intake.md`
- Local Codex CLI intake：`docs/evidence/20260805-ghb-stage-d-local-codex-cli-intake.md`
- Runtime intake review：`docs/evidence/20260804-ghb-stage-d-runtime-intake-review.md`
- Review handoff：`.superpowers/sdd/20260804-ghb-stage-d-live-gate-hardening-review.md`
- Sol/high e2 Generation：`docs/evidence/20260804-ghb-stage-d-sol-high-generation-e2.md`
- Sol/high e1 historical terminal：`docs/evidence/20260804-ghb-stage-d-sol-high-generation.md`
- Terra historical Screen：`docs/evidence/20260804-ghb-stage-d-screen-r2.md`
- Historical e2 Test receipt：`docs/evidence/20260805-ghb-stage-d-test-receipt.json`，冻结命令计数 `360/359/1`；其中 `prepared-not-authorized` 只描述生成时状态，不是当前 Gate。
- E2H25 independent review：`docs/evidence/20260806-ghb-stage-d-e2h25-i2-source-review.md`；record digest `sha256:5678a9f35c04b28c0eaf7b2698cf1493663ff749251a2fa6f47fbc15c846c043`。
- Historical E2H40 authorization package：canonical `sha256:134b2b99870abe687cd36f5144d5f5d26b40e5b13deea751196b74337dca4bc0`；它在当时过期未消费，不能与后来已经消费并失败的 Task 12 authorization 混淆。
- Live-client deployment runbook：`docs/evidence/20260806-ghb-stage-d-e2-live-client-runtime-runbook.md`。
- Current deployment-entry source review：`docs/evidence/20260806-ghb-stage-d-e2-runtime-deployment-source-review.md`；reviewed HEAD `8bb6bc30...`，verdict PASS，仅限进入 operator root deployment。
- Historical row-time remaining：当时的 e3 push/host/Canary 门现已由 e4 successor 关闭；当前 e4 的 Task 1 implementation 到 Task 15 Screen STOP 均按新设计分别阻塞。

完整历史进度保留于 [`docs/history/progress-20260804.md`](docs/history/progress-20260804.md)。

## Handoff

- Current artifact: e4 design/Task 0–15 plan fix round 1 plus synchronized root state；e3 source evidence is historical-only.
- Current gate: `e4-plan-fix-round1 / fresh-rereview-required / implementation-not-authorized / external-actions-not-authorized`.
- Current authority: plan review only；`runtime=false / push=false / host=false / Authority=false / Canary=false / Screen=false`.
- Next transition: run docs gates and fresh independent Task 0 rereview；only a fresh PASS may make Task 1 authorization request eligible.
