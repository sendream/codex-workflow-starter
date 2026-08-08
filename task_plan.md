# Task Plan

## Workflow Routing

- Risk Tier: `high`
- Impact Scope: `external-system`

## Current phase

- 阶段：e4 Task 0 独立 plan review `FAIL`（5 High / 3 Medium）；docs-only fix round 1 已编写，等待 fresh rereview；runtime 和全部外部阶段未授权
- Active task id: `20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`e2-terminal-failed / e3-superseded-before-live-historical-parse-only / e4-plan-fix-round1 / fresh-rereview-required / implementation-not-authorized / external-actions-not-authorized / formal-m1-m2-dep-probation-production-blocked`
- Local review stop：`plan-review-only / implementation-authorized=false / runtime-changes=false / model-calls=0 / external-actions=false`
- 当前目标 Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`（仅书面 candidate；尚无 e4 runtime/source freeze）；e3 只保留 `superseded-before-live / historical-parse-only`，不得新签 live authorization
- 历史已部署 e2 Runtime Commit：`bd619065577d2d4d5c6d6fb2b0d54161f9146d50`；其中 `tools/ghb_phase1b/` 与 runtime 实现提交 `698de2eba2f7f6da1d4e91639b0148a10499bc9f` 字节一致；e3 尚无 deployed runtime commit
- 历史 e2 Stage-D source closure：`sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a`；本地证据收口提交：`2a64782e9178f234e6088cacce1ef25ecc834e7e`
- 最新冻结 e2 测试证据：`360 total / 359 executed / 1 skipped`，完整 Test Receipt 重放 PASS；它是历史前置证据，不适用于当前已获 local source review PASS 的 e3
- Tasks 0–11 的旧 e2 前置链已闭合。Task 12 随后签发、验证并消费一次性 e2 授权；真实 Canary 启动一次，return code=`2`、`passed=false`、`failure_retryable=false`，e2 已写入 termination record，禁止重试。零模型诊断确认 bounded Home 为 `auth_mode=chatgpt`，而 e2 Network Policy/Guard 仅允许 `api.openai.com:443`；当前最强解释是认证模式与路由合同漂移，但由于失败 Egress Receipt 未持久化，不能宣称已精确证明被拒绝的 CONNECT。e3 随后完成本地/fake-upstream 实施与 source-only review，但因 Screen phase code、per-trial evidence root 和 Receipt v3 尚需改变，现由 e4 在任何新 Canary 前统一重冻结。

## e4 Screen shadow design and plan（Task 0 plan-only / implementation unauthorized）

- Design：`docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`
- Plan：`docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md`
- Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`
- e3 disposition：`superseded-before-live / historical-parse-only`；不是 terminal failure，也不再接受 live authorization
- 本轮终点：同一最终冻结 e4 上执行 1 Canary + 40-trial Screen shadow + 独立 Screen review 后强制 STOP；最多 41 次模型调用
- Canary 前置：Task 1–8 完成所有 runtime/phase/Receipt v3/per-trial root 变更，Task 9 最终冻结，Task 10 clean evidence，Task 11 push，Task 12 host/Authority
- Provider boundary：backend/epoch unavailable；只允许 closed short-lived operator risk acceptance，明确不支持 provider freshness/backend identity claim
- Execution accounting：generation+phase persistent ledger 原子 reserve/invocation-started/commit/recovery；Screen 40、generation total 41，closed phase 不可重开
- Formal：本轮所有 public/CLI/operator execution hard deny；只保留 dormant pure bundle/packet validator；M1/M2/DEP/probation/production blocked
- Implementation order：Task 1–8 始终 live-locked 且每 commit full Stage-D GREEN；Task 9 唯一冻结 schedule 并最后 switch/unlock e4
- Screen decision：40 slots 均绑定 arm-specific oracle input/exclusion/decision/threshold digests；Task 14 只 validate/bind Task 9 schedule
- 当前权限：fix round 只允许五个 tracked 文档与 ignored SDD report；不允许 runtime/starter/benchmark/evidence JSON、push、host/Home、Authority、Provider 或模型调用

## e3 Scheme A design and plan（local implementation complete）

- Design：`docs/superpowers/specs/2026-08-07-stage-d-e3-chatgpt-canary-remediation-design.md`
- Plan：`docs/superpowers/plans/2026-08-07-stage-d-e3-chatgpt-canary-remediation-implementation.md`
- Revised design commit：`6068e7ebc6402b98d071644a3026f57f436a4e81`
- Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e3`
- Auth/route：`chatgpt` → exact `chatgpt.com:443` / SNI `chatgpt.com`
- Claim boundary：Guard 不做 TLS 解密，因此不声称强制 `/backend-api` path
- Required fixes：auth-mode/route 机械绑定、失败 Egress Receipt 持久化、内层闭合诊断安全透传
- 实施结果：Task 0–11 的 runtime/tests 已按 TDD 和逐任务独立复核提交，最后一个源码/测试提交为 `2aee474ba90eb763d247eb704484df0d206369f4`。
- Task 12 本地验证：`compileall` exit 0；Stage-D full discovery `558/558 PASS`、`0 skipped`；traceability、active-task migration、repository self-check 均 exit 0；`git diff --exit-code 93f9997 -- experiments/generic-harness-benchmark` exit 0 且无输出。
- 行为边界：本轮 Provider/API/model calls=`0`，没有 push、部署、Authority 刷新/操作、授权签发、Canary、Screen、Formal、M0 或 Instrument Attestation。
- Source-only evidence：detached/no-remote/no-branch clean clone 生成并回放 Test Receipt `558 total / 557 executed / 1 skipped`；source digest=`sha256:7632b987…8d87`，manifest digest=`sha256:b10836b9…24ce`。独立 reviewer 已给出 `PASS`；该结论不构成 push、host-bound pre-live 或 live 资格。
- Historical next gate before e4 supersession：当时只可请求另行 e3 push 授权；该门现已关闭，e3 不再是 live candidate。

## Historical Task 12 e2 authorization and execution（terminal failure）

- Design：`docs/superpowers/specs/2026-08-07-stage-d-fresh-canary-authorization-design.md`
- Plan：`docs/superpowers/plans/2026-08-07-stage-d-fresh-canary-authorization.md`
- Operator：`docs/evidence/20260807-ghb-stage-d-e2-authorize-not-execute.sh`
- Current review digest：`sha256:cc1c2cd567f00b7b51ab802b8a4b82b4da0f49df307aa55e6f86821c0861fdd6`
- 最终授权范围：1 attempt / 1 conservative model-call start / 120 seconds / no retry。
- 最终状态：package 已签发、独立验证并消费；e2 Canary return code=`2`、失败且不可重试；
  Generation termination 已持久化。该历史包不能成为 e3 的授权来源。

## Historical Task 11 Canary authorization request（non-authorizing at creation time）

当时用户授权仅覆盖 Task 11 preparation review，不是 Canary 执行授权。该 request 创建时状态为
`prepared-not-authorized`，没有签发 permit、没有刷新 Authority Attestation、没有 Provider/model call。

| field | frozen request value |
|---|---|
| generation | `ghb-stage-d-g10-gpt-5p6-sol-high-e2` |
| route | `gpt-5.6-sol` / `high` |
| requested limit | exactly `1` Canary attempt / exactly `1` model call / `120` seconds / no retry |
| runtime / source | `bd619065577d2d4d5c6d6fb2b0d54161f9146d50` / `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a` |
| deployment / binding / argv | `sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8` / `sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f` / `sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e` |
| CLI / bounded Home / configuration | `sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477` / `sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23` / `sha256:e592e555b3fa8906cec2c5b7c14a4f4e7c79e04114009b602efcdf1f96e59733` |
| source review / host evidence / execution review | `sha256:f64e561ddd185cc54e2b1b1b5e019318d2553c8492d6a47c31627d197f5de457` / `sha256:541caabf585f4d49c6de658392cafb4cc5d2f85d19234007372e8ce70e5fafec` / `sha256:d8c3b1d9021046c340718bce6ee895fe11a3aeb66a4e49b69c06a8fda2a93928` |
| fresh Authority Attestation | required and absent at request creation |
| fresh one-time Canary package | not issued at request creation |
| fresh explicit user Canary authorization | required and absent at request creation |
| still denied | Provider call, Canary execution, Screen, Formal, M0, Instrument Attestation and production claims at request creation |

旧 `sha256:134b2b99…4bc0` permit 已过期且未消费，不能作为该 request 的 predecessor 或授权来源。

## Behavior Scenarios

以下表保留 e2/e3 历史映射并新增 e4 规划门。当前 Gate 以文件顶部 `e4-plan-fix-round1 / fresh-rereview-required` 为准；Task 0 不建立 runtime 或外部资格。

| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| S-local | host-only maintainer | Stage-D source and tests are present; no Provider credential is loaded | run the local unittest, compile, and diff checks | local contract evidence is reproducible; no external-system claim is granted | contract | expected local-only evidence boundary | local-stage-d-contracts | integration | command output | verified |
| S-scope | host-owned release boundary | runtime/authority source closure is frozen | compare source, runtime, guard, and policy digests before execution | any drift blocks live startup and requires a new review generation | boundary | test-only and docs-only drift are reported separately | runtime-immutability | contract | digest comparison | verified |
| S-zero-model | host-only readiness | e2 route is prepared but no model call is permitted | construct route readiness and sandbox arguments | model_call_count remains zero and the live path is not authorized by readiness alone | permission-deny | no Provider/API call and no credential read | route-readiness | integration | readiness artifact | verified |
| S-hardening | isolated fake upstream | candidate network namespace is unshared and only the guard socket is mounted | run positive relay plus wrong-authority and direct-bypass probes | approved fake relay works; disallowed destinations and direct host networking fail closed | failure-path | capacity, SNI, DNS, child/grandchild bypass remain hard gates | e2-pre-canary-hardening | integration | zero-model test artifacts | bounded-review-pass |
| S-private-deployment | client `997:988` private roots | source-bound Task 8 review and one authorized root-host verifier run completed | independently reconstruct the immutable root-owned evidence bundle from typed leaves | private Home shape, termination root, Authority probe and absent run targets are reconstructible without credential content | boundary | PASS closes F74 only for this deployment/run and does not authorize Canary | e2-private-deployment-evidence | external-system | source-bound verifier package plus independent review | Task 10 PASS / F74 closed-scoped / Canary preparation eligible |
| S-canary | external-system boundary | fresh Task 12 authorization was issued after the preparation-only checkpoint | execute the single authorized e2 Canary attempt | return code 2；failure non-retryable；Generation terminal；no Screen/Formal entry | failure-path | exactly one attempt；no replay or replacement authorization | e2-transport-canary | API response / termination record | execution summary plus Generation termination | failed-terminal |
| S-screen-formal | external evaluation boundary | no successful e2 Canary and no separate Screen/Formal authorization exist | attempt Screen or Formal entry | phase gate blocks the attempt and preserves generation separation | permission-deny | no model call until explicit phase authorization | screen-formal-gate | contract | coordinator state | blocked |
| S-e3-diagnostic | design reviewer | e2 lost failure Receipt detail and collapsed the inner diagnostic | inspect the frozen Diagnostic v2 wire types and derivation table | Bridge/Codex identities, null semantics, conflict registry and every evidence tuple have one fail-closed result | contract | no runtime claim；unclassified tuple must fail | e3-diagnostic-contract | design-review | e3 design plus isolated review record | review-passed |
| S-e3-auth-route | design reviewer | bounded Home is `chatgpt` while e2 allowed only the API Host | inspect the e3 Route Contract and cross-layer digest propagation | one full Generation/Host/SNI contract is reconstructed identically by Bridge, live boundary, Policy, Guard and Receipt | boundary | no dual Host or historical live admission | e3-auth-route-contract | design-review | e3 design plus isolated review record | review-passed |
| S-e3-plan-checkpoint | workflow coordinator | e2 is terminal；e3 design review passed；user authorized a written plan only | write and validate the detailed TDD plan | at that historical checkpoint the plan was complete and implementation/external authority were absent | permission-deny | later local implementation required and received a separate authorization | e3-plan-checkpoint | contract | plan artifact, active-task validator and root state | historical-verified-local |
| S-e3-local-implementation | local maintainer | the e3 design and Task 0–12 plan are authorized for local/fake-upstream zero-model work only | execute Tasks 0–12 and run the complete local closeout gates | runtime/tests/root state are committed locally; 558 tests pass with zero skips; benchmark baseline is unchanged; no external authority is created | contract | clean-checkout evidence and every live phase remain separately authorized and absent | e3-local-implementation | integration | fresh local commands and reviewed task commits | verified-local |
| S-e4-plan | workflow coordinator | e3 never entered live and Screen phase code still requires runtime changes | freeze the e4 design and Task 0–15 TDD route before any Canary | e4 is plan-only; e3 is historical-parse-only; runtime and all external phases remain unauthorized | permission-deny | no runtime write, push, host, Authority or model call | e4-plan-contract | design-review | design, plan, root-state validators and docs diff | planned-local |
| S-e4-screen-shadow | external evaluation boundary | one final e4 candidate, persistent ledger and frozen arm-specific schedule must precede every live result | after separate freeze/source/push/host/Canary/risk-acceptance gates, run at most 40 Screen trials and independently review them | the best claim is bounded same-route Stage-D Screen shadow evidence; total Canary+Screen calls are at most 41; ledger closes permanently; then STOP | boundary | no provider freshness/identity claim, adaptive retry or production claim | e4-screen-shadow | future external-system | execution ledger, per-trial Receipt v3, report and independent review | blocked-not-run |
| S-e4-post-screen-deny | release boundary | no real business path, Formal evidence, M2 protocol or probation evidence exists | attempt to infer later-phase eligibility from this design or future Screen result | e4 Formal execution and all later phases remain hard blocked；future Formal needs a new design/Generation review | permission-deny | pure Formal validator is not execution authority | post-screen-deny | contract | root state and mechanical entrypoint deny | blocked |

## Historical e2 pre-execution conclusion（non-authorizing）

以下段落记录 e2 执行前各轮修复和证据状态，不是当前 Gate。当前权威状态只在文件顶部的
`Current phase` 与 e3 Scheme A 小节；e2 后来已经消费授权、失败并 terminal。

最新修复进一步把材料校验拆成两条边界：`validate_materials_draft()` 只做无凭据、可在 clean clone
重放的结构校验；`validate_materials_runtime()` 才在明确的 live boundary 读取主机 CLI/Home
并重新计算内容摘要。测试回执不再触发 Home 读取，且模板、receipt、run manifest、readiness
历史模板、receipt、run manifest、readiness 曾绑定 `c7b7562d`、`sha256:fb03662c…` 与 `356/355/1`；E2H41–E2H43 修改 runtime 后这些绑定均已 stale。Stage-D 本地合同、失败证据、精确 Sol/high 路由、零模型 Route Readiness、相位化一次性
授权、运行时合同重算、bounded Provider Home、受限 stderr 和独立 Transport Canary
已实现；非机密 Canary 材料草案和 canonical 校验已落地。当前 `f01b574` 已补齐失败报告闭合、
permit-bound Generation lease、终止锁和历史证据投影。针对 `f985ddc` 的新 source-bound
route-contract review 已通过（仅本地运行边界，非授权），绑定 review checkout
`130abea`、runtime `f985ddc` 和 source digest `sha256:11524dfa…`；`f985ddc` 新增 Canary-only
route-contract 与 review scope 逻辑；Provider Epoch/Catalog
现使用带状态和来源的条件证据合同：Canary 可明确记录不可获得，Screen/Formal
仍需可用 Epoch 或未来的等价 drift bundle。独立 reviewer 对旧实现发现 live-gate
fail-open，当前已在新提交中修复授权窗口、Endpoint/Runtime 合同语义、外层摘要和持久
nonce registry；历史 e1 Generation 曾获得并消费一次 Transport Canary 授权；该调用返回
`provider/unknown_nonzero_exit`（return code 2），不进行重试；在该历史快照时 e2 尚未调用 Provider，且从未运行 Screen/Formal 或生成 M0/Instrument Attestation。
本轮新增 canonical failure report、diagnostic closure、verification source digest、公开 source-record 锚点、历史投影来源 digest
和脱敏 Generation termination record；e2 运行链、receipt 逐字段重建、authority-owned consumption registry 已完成。上一轮 max review 发现的活动 contract、e1 terminal 文档和 e2 readiness 证据漂移已在 `1c4c332` 修复。当前新增闭合 Codex network policy、Host-owned egress guard、runtime artifact digest 和统一 `--unshare-net` live boundary。Guard 只接受 `CONNECT api.openai.com:443`，缺失 guard 即拒绝启动。针对 `eda1e30` 的 max review 发现的配额、零模型 fake-upstream、credential boundary 和严格根状态问题已在本地以 TDD 修复；随后 E2H17–E2H24 继续收口为外部 Authority 前置探测、allowlisted UID/GID、socket `0660`、typed raw fact、统一 bundle verifier、live scope digest 和非授权 readiness。E2H27 又加入独立域、challenge、ledger head 和 source/runtime 绑定的 Completion Authority Attestation，并将 live admission 切换为外部 Attestation 必须存在。随后补齐了测试夹具对 runtime commit 的绑定，并将 receipt/readiness/run manifest/materials/e2 handoff 重新绑定到 `c7b7562dee370dd5e947a290416fa795d79da878` 与 `sha256:fb03662c0241437b27178e12ebe12ab9b0f2573472d5c10fc46b1da778c61528`；冻结测试为 `356 discovered / 355 executed / 1 skipped`。E2H38 又修复了 Authority 部署探针读取私有 Ledger 路径时把不可读误编码为 `<unavailable>` 的问题。2026-08-06 的 E2H25 operator bundle 与隔离 `gpt-5.6-sol/max` source-bound review 已关闭真实跨 UID/GID、Socket、Ledger、重启/重放和 rejection matrix 前置项；review digest=`sha256:5678a9f3…c043`。随后在 E2H40 时间点刷新同源 Authority Attestation，并机械签发、复核当时的一次性 e2 Canary authorization package：canonical digest=`sha256:134b2b99…4bc0`、file digest=`sha256:d436f627…166c`，上限为 1 次 Canary、1 次模型调用、120 秒，当时状态为 `authorized-not-executed`、Provider calls=0。该 E2H40 短时 permit 最终过期且未消费，不授权 Screen/Formal/M0/生产；它不是后来 Task 12 已消费并失败的另一份 fresh permit。

截至 `2026-08-06T04:43:07Z`，上述 permit 已于 `2026-08-06T04:42:29Z` 到期且未消费；
它只证明 E2H40 授权链可闭合，不再允许启动 Canary，也不授权 Screen/Formal/M0/生产。

实际启动前的零模型复现发现：Bridge 清空子进程环境后未恢复 bound Node PATH，也丢弃了
Sandbox 注入的 Egress Proxy 环境；同时 live client `997:988` 无法遍历用户目录，passwd Home
`/var/empty` 也不适合作为持久 Generation 根。E2H41–E2H44 已提交：闭合 PATH/Proxy 合同、
固定 UID-scoped `/var/lib` 状态根、局部 Git `safe.directory`、root-owned 部署手册和
`360/359/1` source-bound 本地证据。E2H25 review、旧 live 部署材料和 E2H40 permit 对新
runtime 均为 stale；E2H47 已完成新部署，Tasks 9–10 已闭合精确 UID 997 私有证据包及 bounded
deployment-bound PASS。该历史 PASS 当时只允许开始 Canary preparation review；它后来不能作为 e3 的授权来源。

## Historical e2 Requirement Contract

| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | 失败信息脱敏且可分类 | Ledger 只含 stage/code/digest/重试属性 | `tools/ghb_phase1b/failure_taxonomy.py` |
| R2 | Route Readiness 零模型 | resolved CLI/Node + bounded Provider Home/config/model/effort/Sandbox 检查，model calls=0 | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| R3 | 独立 Transport Canary | 独立 root、严格四 Case、绑定 permit，不进入 Screen ledger | `tools/ghb_phase1b/transport_canary.py` |
| R4 | 新 Generation 隔离 | Sol/high e2 不复用 Terra/xhigh；e1 historical-terminal | `docs/evidence/20260804-ghb-stage-d-sol-high-generation-e2.md` |
| R5 | Screen/Formal 门控 | Canary→Screen→独立复核→再次授权→Formal | `tools/ghb_phase1b/coordinator.py` |
| R6 | 非机密材料包 | 草案拒绝授权/凭据，合同 digest 可重算，硬停止可追踪 | `tools/ghb_phase1b/materials.py` |

## Current Scope

- Completed in current scope：仅 e4 design、Task 0–15 TDD implementation plan 与根状态同步；e3 本地实施/source review 作为历史证据保留。
- Out of current scope：e4 runtime/tests、starter-pack、G10/R21 benchmark、evidence JSON、push、host/Home、部署、Authority、permit、Provider/API/model 调用、Canary、Screen/Formal、M0/M1/M2、DEP、probation、WorkBuddyBench、Evolver、生产发布。

## Historical e2 Execution Table

| slice_id | slice_type | files | action | acceptance | done |
|---|---|---|---|---|---|
| E1 | technical | `tools/ghb_phase1b/failure_taxonomy.py` | typed/redacted failures | tests pass | done |
| E2 | technical | bridge/manifest/auth/live boundary | exact Sol/high binding | tests pass | done |
| E3 | technical | `route_readiness.py`, `codex_bridge.py` | zero-model checks and bounded Provider Home | synthetic + host-only probe pass, 0 calls | done |
| E4 | technical | `transport_canary.py`, coordinator | isolated canary and Screen gate | fake canary tests pass | done |
| E5 | docs | root state/evidence/handoff | compact active state and history links | diff/self-check pass | done |
| H1 | technical | authorization/live boundary | phase/nonce/predecessor and scope digest | tests pass | done |
| H2 | technical | manifest | endpoint/config/resource digest re-computation | tests pass | done |
| H3 | technical | bridge/readiness | bounded Provider Home, exact argv, bounded stderr | tests pass | done |
| H4 | technical | transport/coordinator | one-time receipt and report self-digest | tests pass | done |
| E6 | external-system | historical e1 authorization + real canary | exactly one historical e1 Canary; independent review required after provider failure; e2 was unrequested at this historical point | done-with-failure | done |
| MAT1 | technical/docs | materials template + canonical validator + hard-stop checklist | 5 TDD tests, docs/template validation | done |
| MAT2 | technical/docs | external pre-live intake and reviewer handoff | non-authorizing intake, current source binding, no live call | done |
| MAT3 | technical/runtime | close materials semantic fail-open paths | 172 tests, closed artifacts/token/generation/gates | done |
| MAT4 | technical/runtime | conditional Provider evidence and short phase window | 180 tests, explicit unavailable semantics, Screen/Formal fail-closed | done |
| LG1 | technical/runtime | close independent-review fail-open findings B1–B6 | TDD negative cases, new source digest | done |
| LG2 | docs/review | refresh non-authorizing materials and source-bound handoff | new HEAD/digest, no permit/model call | done |
| LG3 | technical/review | gate Authorized Adapter phase-start and startup source/outer recheck | 191 tests, no direct delegate bypass | done |
| LG4 | independent review | review `f985ddc` route-contract/Canary-only closure | historical source-bound PASS; no provider/model call; no permit | historical |
| E2H1 | technical | successor e2 runtime generation binding | authorization/manifest/readiness/live boundary all target e2; e1 rejected | done |
| E2H2 | technical | receipt canonical rehydration and authority consumption | forged PASS and copied-root replay rejected | done |
| E2H3 | docs/validation | refresh e2 materials and current root state | HEAD/source/tests bound; e2 readiness artifact; full local validation | done |
| E2H4 | independent review | review exact current hardening commit | no Provider call; fresh source-bound verdict | superseded-by-E2H8 |
| E2H5 | technical | closed Codex network policy and zero-model network separation | 239 tests; exact policy digest; generic probe unshares network | done |
| E2H6 | technical | source-bound Host-owned egress guard | 282 tests; default-deny CONNECT; live guard required; `--unshare-net` | done |
| E2H7 | docs/validation | rebind materials/readiness/root state to guard-enabled source | current source digest, guard digest, readiness digest and no Provider call | done |
| E2H8 | independent review | review exact guard-enabled checkout | no Provider call; fresh max source-bound verdict | superseded-by-E2H12 (pre-fix NO-GO) |
| E2H9 | technical/TDD | enforce guard connection/byte/time quotas | bounded workers, counters, shutdown and negative tests | done-locally |
| E2H10 | technical/TDD | zero-model end-to-end fake-upstream network test | bwrap/proxy/Unix/guard relay and bypass negatives | done-locally |
| E2H11 | technical/TDD | prove or remove bounded-home credential visibility | nested zero-model probe; no credential read | done-locally |
| E2H12 | docs/validation/review | strict root-state gate, push, remote source-bound review | task/run manifest, exact remote HEAD, fresh max verdict | done-with-no-go |
| E2H13 | technical/TDD | consume Canary Egress Receipt fail-closed and record explicit invocation fact | invalid/closing/infra receipt cannot produce success; model call count is adapter fact | done-locally |
| E2H14 | technical/TDD | bind every Receipt limit to current Egress Policy | all limit mutation vectors rejected after recomputed receipt digest | done-locally |
| E2H15 | docs/validation | refresh readiness, e2 templates, manifest and root state to current runtime | current source/runtime/credential-boundary/test digest; no authorization | done |
| E2H16 | independent review | source-bound max review of new pushed runtime | exact remote HEAD; no Provider/API; e2 remains blocked until PASS | no-go / rework |
| E2H17 | technical/TDD | bind persisted PASS Receipt to external Authority completion proof | process-local Authority rejected; reservation before Adapter; signed completion marker contract; external service deployment evidence still required | done-locally / deployment-pending |
| E2H18 | technical/TDD | remove ignored `.agent-state` dependency from source-bound tests | clean checkout runs the historical Generation contract without external state | done |
| E2H19 | technical/docs | canonical readiness/manifest closure | tracked manifest binds current runtime/source/test receipt/run manifest and non-authorizing state | done-local / clean-remote-pending |
| E2H20 | independent review | fresh source-bound max review after E2H17–E2H19 | exact remote HEAD; clean checkout; no Provider/API; e2 remains blocked until PASS | done-with-no-go |
| E2H21 | technical/TDD | close Completion Authority cross-UID deployment contract | allowlisted client UID/GID, socket 0660, peer UID/GID pin, fail-closed credential probe | done-locally / deployment-pending |
| E2H22 | technical/TDD | separate Authority service identity from client allowlist identity | service UID/GID validates socket/peer; client UID/GID validates allowlist/access; no field reuse | done-locally / review-pending |
| E2H23 | technical/TDD | make Authority evidence independently verifiable | derive status from immutable observed leaves; reject caller-supplied pass strings; add verifier and forged-pass mutations | done-locally / review-pending |
| E2H24 | docs/runtime | bind deployment evidence to live authorization boundary | e2 scope digest includes verified Authority deployment evidence; live admission re-verifies it | done-locally / review-pending |
| E2H25 | external-system | obtain operator-owned cross-UID/GID deployment evidence | real service/client identities, restart, rejection matrix and immutable evidence bundle | done / independently-reviewed-pass |
| E2H26 | independent review | review current pushed E2H22–E2H24 implementation | exact remote HEAD; no Provider/API; verify local closure and retain F49/F50/F51 gates | done-with-no-go |
| E2H27 | technical/TDD | domain-separate external Authority Attestation and bind live admission | challenge-bound attestation key, ledger-head replay protection, source/runtime binding, full regression and refreshed readiness evidence | done-locally / push-and-review-pending |
| E2H28 | test/docs | bind synthetic permits and active e2 evidence to final runtime commit | 347/346/1 receipt, clean-clone source/test-tree binding, updated e2 handoff and stale-generation references | superseded-by-E2H29 |
| E2H29 | technical/TDD | close Authority evidence top-level field contract | missing/extra evidence fields fail closed; tracked blocked evidence includes explicit null attestation; all receipt/readiness/run bindings refreshed | done-locally / push-and-review-pending |
| E2H30 | independent review | review exact pushed E2H29 runtime and evidence closure | source-bound `gpt-5.6-sol + max`, no Provider/API, no Canary; E2H25 remains a separate external gate | pending |
| E2H31 | docs/intake | bind supplied non-secret endpoint contract into materials draft | canonical endpoint digest `sha256:0206942b…`; Provider Epoch/Catalog unavailable remains Canary-only; no authorization | done-locally / E2H25 still blocked |
| E2H32 | docs/intake/tests | bind locally verified Codex CLI, bridge, bounded Home, configuration and resource metadata | closed canonical artifacts; exact non-authorizing argv; no credential content; Provider calls=0 | done-locally / push-and-review pending |
| E2H33 | technical/TDD | close materials approved-argv and runtime/home digest binding | exact closed argv, resolved bridge/CLI/Home paths, cross-bound runtime digests, regression coverage | done-locally / pushed-review-pending |
| E2H34 | docs/evidence | rebind materials, test receipt, readiness and run manifest to E2H33 | current runtime/source/test-tree digests are canonical; non-authorizing state remains closed | done-locally / pushed-review-pending |
| E2H35 | technical/TDD | reject unpopulated or non-existent materials runtime paths | argv and all executable/Home paths are mandatory, resolved, existing, non-symlink, digest-bound; negative tests cover null/escape/missing paths | done-locally / pushed-review-pending |
| E2H36 | docs/evidence | refresh materials and Stage-D receipts after E2H35 | template, receipt, readiness and run manifest bind `a0e0143`, current source, `352/351/1`, and canonical digests | superseded-by-E2H37 |
| E2H37 | technical/TDD + docs/evidence | separate credential-free draft validation from live host validation and rebind all evidence | `validate_materials_draft()` never reads Home; explicit runtime validator remains fail-closed; `353/352/1` receipt and canonical bindings | done-locally / code-review-local-pass / external-evidence-blocked |
| E2H38 | technical/TDD + docs/evidence | source Ledger heads from Authority Socket probe instead of private service Ledger path | remove `<unavailable>` fallback; socket-reported heads bind commit/abort evidence; `356/355/1` receipt and canonical bindings | pushed / fresh source-bound review required |
| E2H39 | external evidence / independent review | verify fresh Authority package as client `997:988` and review source/runtime closure | 15/15 canonical/link; 14/14 raw-fact projection; independent verdict PASS; no Provider call | done / bounded-pass |
| E2H40 | authorization-only | bind one fresh Authority package, current bounded Home, exact argv and short endpoint window into one e2 Canary packet | canonical `sha256:134b2b99…4bc0`; one attempt, one model call, no execution; Screen/Formal false | done / expired-unconsumed |
| E2H41 | technical/TDD | preserve only the closed Node PATH and loopback proxy contract across Bridge child launch | real env-shebang positive; hostile/empty environment rejected before Codex starts | done / `698de2e` |
| E2H42 | technical/TDD | move generation state to fixed UID-scoped `/var/lib` root and permit root-owned Git inspection without global config | UID-scoped root tests; `GIT_TEST_ASSUME_DIFFERENT_OWNER` real-repo test | done / `698de2e` |
| E2H43 | ops/docs | freeze `997:988` source/Node/Home/state/run deployment closure | root-only runbook, zero-model probes, no credential output, no Provider call | done / deployed through E2H47 |
| E2H44 | tests/evidence | refresh time-safe fixtures, test receipt, run manifest and readiness to the new source closure | `360/359/1`; receipt replay and canonical readiness validation pass; no Provider call | done / `f2c7fb6` + `2a64782` |
| E2H45 | external-system/ops | deploy the pushed runtime under root-owned paths for client `997:988` | exact remote anchor, readonly source/Node, private Home/state/run roots, zero-model probes | done / incorporated into E2H47 record |
| E2H46 | independent review | review exact pushed source for entry into operator deployment | isolated `gpt-5.6-sol/max`; source/digests/tests independently replayed; no Provider call | PASS for deployment entry only |
| E2H47 | external-system/ops | deploy exact `bd619065…` Runtime and create a public deployment record | 48 host checks; source/binding/argv/deployment digests closed; Provider calls=0; Canary unexecuted | done / operator-supplied and publicly rechecked |
| E2H48 | design | close the private-root evidence gap without changing the deployed Runtime | runtime-external runner/verifier, exact Linux identity, isolated network, stable FD/path evidence, root-owned evidence pack | design-confirmed / complete |
| E2H49 | implementation | execute E2H48 through TDD, source review, host execution, evidence review and non-authorizing Canary preparation gates | Tasks 0–11 complete；Task 9 immutable host run；Task 10 independent typed-leaf reconstruction；Task 11 bounded request only | historical row-time result: Task 11 preparation complete / Canary not authorized；later Task 12 result is recorded in Current phase |

## Historical e2 chronology and current e3 gate

1. 历史 E2H25 对旧 `c7b7562` runtime 的 bounded PASS 不适用于后续 runtime。
2. 历史 E2H41–E2H46 完成提交、重绑、推送并进入 operator deployment。
3. 历史 E2H47 部署了精确 `bd619065…`；公开部分通过，私有证据缺口随后由 E2H49 Tasks 9–10 关闭。
4. 历史 E2H49 Task 9 只执行一次 root-host 零模型 verifier，退出码 0、stderr 为空；Task 10 随后对精确 deployment/run 给出 bounded PASS。
5. 上述 Task 10 时间点仍未授权 Canary；该时间点状态后来由 Task 12 的新授权和唯一一次执行取代，不再是活动 Gate。
6. 历史 Task 11/12 后来完成 fresh Authority、一次性 package 与用户授权；e2 只运行一次并以 return code 2 失败，Generation 已 terminal，禁止任何重试或重放。
7. e3 Scheme A 书面规格、详细计划与 Task 0–12 本地/fake-upstream 零模型实施已完成；Task 12 以 `558/558`、`0 skipped`、仓库自检和 benchmark 零差异收口。
8. source-only clean-checkout evidence 已生成并获独立本地 `PASS`；仅可请求另行 push 授权。push、host-bound pre-live、部署、Authority、Canary 和后续阶段仍各自需要单独授权。
9. e3 在 live 前被 e4 取代，只保留 historical parse；不得再为 e3 请求或签发 Canary。
10. e4 必须先完成 Task 1–10 的 runtime 实施、最终冻结和 clean evidence，再依次请求 Task 11 push、Task 12 host/Authority、Task 13 Canary、Task 14 Screen admission 和 Task 15 Screen40；任一步不能推导下一步授权。

## Verification Matrix

以下矩阵保留 e2 历史证据映射；其中 e2 Canary 使用标准 `failure-path`，最终 Ledger 状态为
`FAILED` 且 notes 标明 terminal/no retry，不得作为新授权输入。

| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|---|---|
| local-stage-d-contracts | S-local | contract | command | full `360/359/1`; canonical readiness and Test Receipt replay; compile, diff-check and source self-check pass | contract-schema | none | none | block | local command output |
| runtime-immutability | S-scope | boundary | artifact | runtime/source closure is committed and locally rebound; old live deployment/review/permit are stale; fresh operator deployment and independent comparison remain required | independent digest comparison | secret-scan | none | block | source closure report |
| route-readiness | S-zero-model | permission-deny | artifact | e2 host artifact, Sandbox, 0 calls | host-only readiness oracle | none | none | block | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| e2-pre-canary-hardening | S-hardening | failure-path | command / artifact | quotas, fake-upstream relay, wrong authority, SNI, direct-bypass and credential visibility probes | independent fake upstream and host observer | sast | none | block | E2H9-E2H11 artifacts |
| e2-private-deployment-evidence | S-private-deployment | boundary | command / artifact | local zero-model TDD, exact source review, one immutable UID 997 verifier run, then independent evidence reconstruction | independent source reviewer plus typed-leaf evidence reviewer | none | root execution only after source-review PASS | block | `docs/superpowers/plans/2026-08-06-stage-d-private-deployment-evidence-closure.md` |
| e2-transport-canary | S-canary | failure-path | API response / termination record | one-time permit consumed；return code 2；failure non-retryable；Generation terminal | execution summary plus termination record | none | none | block | Current phase and historical Task 12 record |
| screen-formal-gate | S-screen-formal | permission-deny | artifact | e2 failure granted no Screen/Formal entry；e3 source-only evidence review passed locally；push、host-bound pre-live、deployment and phase authorization remain absent | coordinator state plus root current phase | none | none | block | current e3 gate |
| e3-diagnostic-contract | S-e3-diagnostic | contract | artifact | exact JSON types；Bridge/Codex rc identity；closed reason arrays；total ordered derivation | fresh isolated design reviewer | none | none | block | e3 design and final-review record |
| e3-auth-route-contract | S-e3-auth-route | boundary | artifact | fixed contract identity/full Generation；Bridge reconstructs all route inputs；cross-layer digest equality | fresh isolated design reviewer | none | none | block | e3 design and rereview records |
| e3-plan-checkpoint | S-e3-plan-checkpoint | permission-deny | command / artifact | the historical detailed TDD plan has equal traceability coverage and records that implementation needed separate authorization | deterministic repository validators plus plan self-review | none | none | block | e3 implementation plan and `progress.md` current Validation |
| e3-local-implementation | S-e3-local-implementation | contract | command | compileall exit 0；full discovery `558/558` with `0 skipped`；traceability/migration/self-check exit 0；G10/R21 baseline zero diff | fresh local closeout commands plus per-task independent reviews | none | none | block | Task 0–11 reports and `progress.md` current Validation |
| e4-plan-contract | S-e4-plan | permission-deny | command / artifact | exact e4 Generation；e3/readiness-v2 historical-only；dormant vertical commits；Task 9 last unlock；persistent ledger；Formal hard deny；docs-only scope | repository validators plus fresh independent design/plan rereview | none | none | block | e4 design and implementation plan |
| e4-screen-shadow | S-e4-screen-shadow | boundary | future API response / receipts | Task 9 unique schedule/freeze；Task 10 clean evidence；separate push/host/Canary/risk authorization；1 Canary + at most 40 ledger-bound Screen calls；independent review | independent source, host, risk, Canary and Screen reviewers | none | operator actions only after exact separate authorization | block | not yet produced |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | artifact | mandatory STOP after Task 15；Formal execution/M1/M2/DEP/probation/production cannot be inferred | phase state and explicit authorization absence | none | none | block | e4 design and root current phase |

## Risks and stop conditions

- `task80-screen-r2` Terra result is immutable candidate failure; do not reclassify or reuse it.
- Raw Provider stderr is intentionally unavailable; old failure's exact provider cause remains unknown.
- Missing fresh authorization is a stop condition, not permission to fabricate a manifest or pass.
- egress guard 本地合同、配额和零模型端到端负向矩阵已闭合；完整冻结测试为 `360/359/1`，Test Receipt 重放通过。operator 部署已完成；私有证据包和 fresh deployment-bound review 完成前，任何 live 启动仍必须拒绝。
- Historical e1 and e2 Sol/high Canaries each ended in a terminal failure; do not retry either generation. e3 local source evidence review passed, but it still has no push, host-bound pre-live, deployment, permit, or live execution authority.
- e3 is now `superseded-before-live / historical-parse-only`; all new runtime work targets e4 and all such changes must finish before the one e4 Canary, otherwise a new successor generation is required.
- 本轮最远只到 1 Canary + 40 Screen shadow + 独立复核并 STOP；没有真实业务项目路径，不得声称 production pilot。Formal execution、M1/M2、DEP、probation 和 production 均 blocked。
- Task 0 independent review 的 5 High / 3 Medium 在 fresh rereview 前保持 blocking；本 fix round 不能自报 PASS 或授权 Task 1。
- Phase-scoped authorization is local fail-closed execution evidence; it does not prove a successful Provider call or authorize later phases.
- Runtime artifact digests are recomputed from supplied contracts; no Provider credential or
  endpoint secret is stored in this repository.
- Materials draft is deliberately non-authorizing; `user_authorized=false` and null scope
  digests are mandatory until an exact external approval exists.
- phase permit nonce 已绑定私有 artifact-root 的原子 registry；receipt consumption 现在绑定
  authority-owned digest registry，Provider drift transition 仍不自动成立。
- Provider Epoch unavailable is an explicit Canary evidence state, not a provider-health claim;
  Screen/Formal remain blocked until stronger drift evidence exists.
- `model_digest_kind=route-contract` 只允许一次 Canary；它是精确路由合同摘要，不是模型文件摘要，
  不能用于 Screen/Formal/Production。新的 Canary-only review 也不得继承当前 M0/Attestation。
- M1/M2, WorkBuddyBench transfer, B0–B3, Evolver, Probation and Production remain unsupported.
- Typed raw fact、digest 和 bundle binding 只能证明本地结构校验路径；未绑定可信 operator instance、freshness、ledger head、签名和真实跨 UID/GID 运行前，不得解释为外部部署 PASS。

## Historical record

完整历史计划、r1–r21、g4–g10 审计条目已保留于
[`docs/history/task_plan-20260804.md`](docs/history/task_plan-20260804.md)。原始运行证据未删除。
