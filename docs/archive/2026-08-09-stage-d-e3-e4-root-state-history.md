# Stage-D e3/e4 Root State History — 2026-08-09

**Authority status:** historical-only / non-current / non-authorizing

此文件是根三状态瘦身的机械归档，不是当前 task state、review authority、implementation authority、
push/host/Provider/model-call authorization 或任何 PASS 来源。当前状态只读取仓库根的
`task_plan.md`、`findings.md`、`progress.md`。

归档基线 commit：`4cdefb915d263e2d072b6a87d653253da8c167d4`。

| source | bytes | SHA-256 |
|---|---:|---|
| `task_plan.md` | 44623 | `782dd402bc8c5c35321d4ac78d458409ce9ddc7a81de6d36a80dbce11cb1b989` |
| `findings.md` | 44423 | `8d6e1960eb23d86f5f4e8850bcbd9465ce6088e7a89f4b0a905814fd5d4518bb` |
| `progress.md` | 52232 | `b64fb91fe56615d371429df1d69dde5835e6eceb5a29ca24290a2fc108355499` |

以下三个 fenced payload 是上述 commit 中对应文件的逐字节 UTF-8 内容。它们完整保留 GHB R1–R6、
F1–F109、历史验证、review authority、ledger、handoff 和失败记录。完整性检查必须从 Git blob 重算
byte count/SHA-256，并与本表比较；不得从归档 payload 推导当前授权。

## task_plan.md at 4cdefb915d263e2d072b6a87d653253da8c167d4

~~~~~markdown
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
~~~~~

## findings.md at 4cdefb915d263e2d072b6a87d653253da8c167d4

~~~~~markdown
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
~~~~~

## progress.md at 4cdefb915d263e2d072b6a87d653253da8c167d4

~~~~~markdown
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
~~~~~
