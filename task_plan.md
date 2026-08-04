# Task Plan

## Current phase

- 阶段：Successor e2 网络边界硬化（Screen/Formal 继续阻塞）
- Active task id：`20260805-ghb-stage-d-egress-guard-hardening`
- Lifecycle state：`in_progress / phase1b-blocked / e2-not-authorized`
- 当前 Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e2`（prepared-not-authorized）

## 当前结论

Stage-D 本地合同、失败证据、精确 Sol/high 路由、零模型 Route Readiness、相位化一次性
授权、运行时合同重算、bounded Provider Home、受限 stderr 和独立 Transport Canary
已实现；非机密 Canary 材料草案和 canonical 校验已落地。当前 `6918890` 已补齐失败报告闭合、
permit-bound Generation lease、终止锁和历史证据投影。针对 `f985ddc` 的新 source-bound
route-contract review 已通过（仅本地运行边界，非授权），绑定 review checkout
`130abea`、runtime `f985ddc` 和 source digest `sha256:11524dfa…`；`f985ddc` 新增 Canary-only
route-contract 与 review scope 逻辑；Provider Epoch/Catalog
现使用带状态和来源的条件证据合同：Canary 可明确记录不可获得，Screen/Formal
仍需可用 Epoch 或未来的等价 drift bundle。独立 reviewer 对旧实现发现 live-gate
fail-open，当前已在新提交中修复授权窗口、Endpoint/Runtime 合同语义、外层摘要和持久
nonce registry；历史 e1 Generation 曾获得并消费一次 Transport Canary 授权；该调用返回
`provider/unknown_nonzero_exit`（return code 2），不进行重试；当前 e2 未授权、未调用 Provider，不运行 Screen/Formal，不生成 M0/Attestation。
本轮新增 canonical failure report、diagnostic closure、verification source digest、公开 source-record 锚点、历史投影来源 digest
和脱敏 Generation termination record；e2 运行链、receipt 逐字段重建、authority-owned consumption registry 已完成。上一轮 max review 发现的活动 contract、e1 terminal 文档和 e2 readiness 证据漂移已在 `1c4c332` 修复。当前新增闭合 Codex network policy、Host-owned egress guard、runtime artifact digest 和统一 `--unshare-net` live boundary。Guard 只接受 `CONNECT api.openai.com:443`，缺失 guard 即拒绝启动；本地 244 项测试通过。Guard 尚未经过新的独立 source-bound review，e2 Canary 继续硬阻断。

## Requirement Contract

| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | 失败信息脱敏且可分类 | Ledger 只含 stage/code/digest/重试属性 | `tools/ghb_phase1b/failure_taxonomy.py` |
| R2 | Route Readiness 零模型 | resolved CLI/Node + bounded Provider Home/config/model/effort/Sandbox 检查，model calls=0 | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| R3 | 独立 Transport Canary | 独立 root、严格四 Case、绑定 permit，不进入 Screen ledger | `tools/ghb_phase1b/transport_canary.py` |
| R4 | 新 Generation 隔离 | Sol/high e2 不复用 Terra/xhigh；e1 historical-terminal | `docs/evidence/20260804-ghb-stage-d-sol-high-generation-e2.md` |
| R5 | Screen/Formal 门控 | Canary→Screen→独立复核→再次授权→Formal | `tools/ghb_phase1b/coordinator.py` |
| R6 | 非机密材料包 | 草案拒绝授权/凭据，合同 digest 可重算，硬停止可追踪 | `tools/ghb_phase1b/materials.py` |

## Scope

- In scope：Stage-D runtime、bounded Provider Home staging、route readiness、canary contract、generation docs、根状态。
- Out of scope：修改 G10/R21 benchmark、Screen/Formal、WorkBuddyBench、M2、Evolver、生产发布；历史 e1 Canary 已执行，本轮 e2 不调用 Provider。

## Execution Table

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
| E6 | external-system | historical e1 authorization + real canary | exactly one historical e1 Canary; independent review required after provider failure; current e2 remains unrequested | done-with-failure | done |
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
| E2H4 | independent review | review exact current hardening commit | no Provider call; fresh source-bound verdict | in_progress |
| E2H5 | technical | closed Codex network policy and zero-model network separation | 239 tests; exact policy digest; generic probe unshares network | done |
| E2H6 | technical | source-bound Host-owned egress guard | 244 tests; default-deny CONNECT; live guard required; `--unshare-net` | done |
| E2H7 | docs/validation | rebind materials/readiness/root state to guard-enabled source | current source digest, guard digest, readiness digest and no Provider call | in_progress |
| E2H8 | independent review | review exact guard-enabled checkout | no Provider call; fresh max source-bound verdict | pending |

## Gate order

1. Fresh source-bound pre-live review for the current Stage-D implementation head（旧 review 不可复用）。
2. Explicit authorization packet for the exact Sol/high Generation.
3. Real Transport Canary in its own root; independent review. Canary 失败时停止且不得重试。
4. New 40-trial Screen. Failure stops the campaign.
5. Independent Screen review, then separate user authorization for at most 120 Formal trials.
6. Only successful Formal can support a bounded M1 claim.

## Verification Matrix

| acceptance / risk | scenario_id | required checks | evidence |
|---|---|---|---|
| local Stage-D contracts | S-local | 244 tests, compile, diff-check | latest command output after guard implementation |
| runtime immutability | S-scope | runtime/Authority closure diff is empty; test-only harness changes are separately reported | git diff check |
| route readiness | S-zero-model | e2 host artifact, Sandbox, 0 calls | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` |
| historical e1 endpoint | S-canary | historical auth + independent review | ran once; failed; e1 generation terminally closed |
| Harness sensitivity | S-screen/S-formal | Screen then Formal gates | not run |

## Risks and stop conditions

- `task80-screen-r2` Terra result is immutable candidate failure; do not reclassify or reuse it.
- Raw Provider stderr is intentionally unavailable; old failure's exact provider cause remains unknown.
- Missing fresh authorization is a stop condition, not permission to fabricate a manifest or pass.
- egress guard 本地合同已闭合，但必须经过 fresh source-bound review；任何 guard/policy/runtime drift 都应在启动前 fail closed。
- The historical e1 Sol/high Canary was classified by the bridge/CLI as provider/unknown_nonzero_exit (return code 2); do not retry the terminal e1 generation. Current e2 is unrequested and unexecuted.
- Phase-scoped authorization is local fail-closed evidence, not user approval by itself.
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

## Historical record

完整历史计划、r1–r21、g4–g10 审计条目已保留于
[`docs/history/task_plan-20260804.md`](docs/history/task_plan-20260804.md)。原始运行证据未删除。
