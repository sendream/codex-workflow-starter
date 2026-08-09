# Task Plan

## Workflow Routing

| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | external-system |
| Template scale | compact |
| Structural Index | not-needed; current work is bounded documentation state |

## Current phase

- Active task id：`20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`plan-review-only`
- Current gate：Task 8.6 docs review round 0 FAIL Critical/High/Medium=`1/2/1`；four findings accepted；docs fix round 1 authorized/in progress；implementation and Task 9 blocked
- Authorization：`planning-authorized=true / task8.6-implementation-authorized=false / external-actions-gate-blocked / model-calls=0`
- Target Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`
- e3 disposition：`superseded-before-live / historical-parse-only / permanently-execution-locked`
- Round endpoint：future 1 Canary + 40 Screen shadow + independent review，then mandatory STOP
- Blocked：push、host/Home、Authority、Provider/API/model、Canary、Screen、Formal、M1/M2/DEP/probation/production；这些阶段虽有本轮用户总授权，仍须对应前置证据与独立 reviewer gate PASS 后才能执行
- Next transition：完成 Task 8.6 docs fix round 1 并取得独立 max rereview `PASS 0/0/0`；之后才可实施 Task 8.6，implementation review 再 `PASS 0/0/0` 后才重启 Task 9

## Current design decisions

- Task 1 先在 packet issuer、public coordinator、live boundary 建立 authority-owned global
  external-execution lock；Task 1–8 同时拒绝 e3/e4，且拒绝早于 permit、ledger、Adapter 与 `Popen`。
- execution ledger 分离 `attempt_record_count` 与 `conservative_model_call_count`。Screen 仍固定 40 slots；
  每 slot 最多 2 attempts/1 replacement，replacement 仅允许持久证明 `invocation_started=false` 的原 attempt。
- Screen counted model-call cap=40；Generation counted total=Canary 1 + Screen 40 = 41。第 41 个 counted Screen
  call、第 42 个 counted total call、单 slot 第三个 attempt、第二个 replacement 均出站前拒绝。
- Task 8.5 先以 local-only TDD 建立 authority-backed active-state / external monotonic anchor 协议及完整负测；
  不调用真实 Authority、不发布 active state、不 release。
- Task 8.5 transition 把 raw exact lock/ledger before bytes 作为 core 外的 journal siblings 分别持久化并 fsync；
  proposed-after core 只含 exact `lock_before_bytes_digest` / `ledger_before_bytes_digest` opaque SHA-256 scalars，
  递归不含 raw bytes/object/tree、Authority head field/value、token、final self/final bytes。expected previous head 仅是
  prepare 独立参数；prepare 持久绑定 `(expected_previous_head, core_digest)` 并返回 token+reserved next head。
  recovery 重算 sibling digests 并与 core/candidate 相等；final candidate 显式绑定相同 before digests、previous+
  reserved heads、core digest、exact final bytes/self，commit 只能推进到同一 reserved head，随后原样发布。
- Task 8.5 fix round 5 的 reflection/bootstrap 权威 gate 因 nested global constants 与 pre-parse
  `sitecustomize`/ambient `tools` 两个 High 在 fix-loop breaker 停止。Task 8.6 successor A 固定 exact 13-path
  production source closure、canonical JSON/SHA-256、Linux shell/CPython 3.12 real-target binding、descriptor-relative
  nofollow/nonblock/cloexec single-link reads，并由无参 launcher 继承 root/CLI/interpreter fds；digest branch 在
  `__package__`/任何 project import/pyc 前 stdlib-only exit；B reflection/C manifest 均拒绝。
- Task 9 的最后源码编辑只切换 e4 source eligibility；相对 Task 8.6 closure commit，10 immutable owners zero diff，
  `authorization.py`/`live_boundary.py`/`coordinator.py` 只允许 exact reviewed selector diff。freeze 同时绑定
  Task 8.6 baseline digest、selector diff digest 与 Task 9 post-switch 13-path digest，不要求两个 tree digests 相等；状态精确为
  `e4-final-candidate-frozen / source-qualified / authority-execution-locked`，随后从 post-switch tree 重算摘要。
- Task 12 才由 exact pushed host 的 different-UID Completion Authority 原子发布部署态
  `locked=[e3] / permanently_locked=[e3] / dormant_only=false`；Task 13 首次允许 one-time Canary permit。
- source eligibility、authority-state release、one-time permit 是三层独立权威；每个 earliest seam 必须使用固定
  production verifier，每次 ledger reserve/start/commit/close 必须提交 frozen external transition transaction 并
  推进 Authority head。e3 永久 locked。
- Provider backend/epoch unavailable；Screen 前置只允许 short-lived operator risk acceptance，不证明
  provider freshness、backend identity、availability 或 continuity。
- Formal 只有 pure parser/validator；所有 public/CLI/operator execution entrypoint 本轮机械 hard deny。
- 根状态当前权威仅为本文件、`findings.md`、`progress.md`。完整旧状态机械归档到
  `docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`，该归档 historical-only/non-authorizing。

## Current Scope

- In scope：active design/implementation plan、根三与 ignored Task 8.6 plan report 的 docs review fix round 1。
- Out of scope：Task 8.6 runtime/tests/launcher implementation、Task 9+ runtime、starter-pack、benchmark、evidence JSON、push、host/Home、Authority/socket、live permit issuance/consumption、
  Provider/API/model call、Canary、Screen/Formal、M1/M2、DEP、probation、真实业务项目与 production。

## Behavior Scenarios

| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| S-local | host-only maintainer | Stage-D local source exists | run bounded local contract checks | local evidence is reproducible without external claim | contract | no live authority | local-stage-d-contracts | integration | historical receipt and command evidence | historical-pass |
| S-scope | source reviewer | an exact runtime closure is selected | compare source/runtime digests | any runtime drift blocks execution | boundary | docs and runtime scopes stay distinct | runtime-immutability | contract | digest comparison | historical-pass |
| S-zero-model | readiness reviewer | no model call is permitted | inspect readiness inputs | readiness alone never authorizes live | permission-deny | model_call_count remains zero | route-readiness | integration | readiness artifact | historical-local |
| S-hardening | fake upstream | network/guard contracts are isolated | run bounded attack matrix | disallowed routes fail closed | failure-path | synthetic evidence only | e2-pre-canary-hardening | integration | historical zero-model tests | historical-pass |
| S-private-deployment | evidence reviewer | e2 private evidence exists | reconstruct typed leaves | result is bounded to historical e2 | boundary | does not authorize e4 | e2-private-deployment-evidence | external-system | historical independent review | historical-pass |
| S-canary | external boundary | e2 authorization was consumed | execute its one Canary | return code 2 and terminal/no retry | failure-path | not reusable by e3/e4 | e2-transport-canary | external-system | termination record | historical-failed |
| S-screen-formal | phase boundary | no current live authorization exists | request Screen/Formal | execution is denied before side effects | permission-deny | no permit/ledger/Popen | screen-formal-gate | contract | root gate | blocked |
| S-e3-diagnostic | design reviewer | e3 local source evidence exists | parse e3 records | historical parse succeeds without execution | contract | e3 remains locked | e3-diagnostic-contract | design-review | historical review | historical-pass |
| S-e3-auth-route | route reviewer | e3 route contract exists | inspect cross-layer binding | contract is historical-only | boundary | no live admission | e3-auth-route-contract | design-review | historical review | historical-pass |
| S-e3-plan-checkpoint | workflow reviewer | e3 plan was completed | inspect old checkpoint | later implementation required separate authority | permission-deny | checkpoint grants no current rights | e3-plan-checkpoint | contract | archived state and plan | historical-pass |
| S-e3-local-implementation | local maintainer | e3 source-only work completed | replay local source evidence | local PASS does not imply push/live | contract | external gates remain absent | e3-local-implementation | integration | historical source review | historical-pass |
| S-e4-plan | workflow coordinator | round 2 fixes and independent rereview exist | record the bounded verdict | Task 0 is design-plan-reviewed without implementation authority | permission-deny | runtime and external writes remain absent | e4-plan-contract | design-review | docs gates plus independent rereview | reviewed-pass |
| S-e4-authority-anchor | local security reviewer | Task 8 dormant state and fixed production Authority boundary | run Task 8.5 candidate/transaction/recovery matrix | production APIs cannot accept caller Authority/head and every state transition advances the external head or fails before effects | permission-deny | no real Authority/release；`test_only` rejected in production | e4-authority-anchor-protocol | integration | focused TDD plus independent max review | implemented-digest-gate-blocked |
| S-e4-authority-source-closure | local source/security reviewer | Task 8.6 docs round0 FAIL `1/2/1` | fix pre-import branch、fd identity、nonblocking reads and Task9 10+3/dual-digest gate, then rereview | excluded project code cannot execute and intentional selectors do not contradict closure freeze | permission-deny | docs rereview `0/0/0` before implementation；implementation `0/0/0` before Task 9 | e4-authority-source-closure | integration | independent recompute plus hostile real subprocess/filesystem matrix | docs-fix-round1-in-progress |
| S-e4-screen-shadow | external evaluator | exact source-qualified e4, Authority release and one-time permits exist | run separately authorized Canary/Screen | at most 1+40 counted calls then independent review/STOP | boundary | no adaptive retry or production claim | e4-screen-shadow | future external-system | anchor/ledger/receipts/reviews | blocked-not-run |
| S-e4-post-screen-deny | release boundary | no business path/Formal/M2/DEP evidence exists | infer later eligibility | all later phases remain blocked | permission-deny | pure validator is not authority | post-screen-deny | contract | hard deny and root state | blocked |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | optional tooling | manual QA | blocking | evidence |
|---|---|---|---|---|---|---|---|---|---|
| local-stage-d-contracts | S-local | contract | artifact | historical local receipt remains parseable | canonical validator | none | none | block | `docs/evidence/20260805-ghb-stage-d-test-receipt.json` |
| runtime-immutability | S-scope | boundary | artifact | exact source/runtime closure and zero drift | independent digest comparison | none | none | block | historical source review |
| route-readiness | S-zero-model | permission-deny | artifact | readiness has zero calls and no authorization | host-only readiness oracle | none | none | block | historical readiness |
| e2-pre-canary-hardening | S-hardening | failure-path | artifact | guard/network negative matrix | fake-upstream oracle | none | none | block | archived history |
| e2-private-deployment-evidence | S-private-deployment | boundary | artifact | typed-leaf reconstruction bounded to e2 | independent reviewer | none | none | block | historical review |
| e2-transport-canary | S-canary | failure-path | artifact | one counted call, failed terminal, no retry | termination validator | none | none | block | historical termination |
| screen-formal-gate | S-screen-formal | permission-deny | command | global lock and Formal earliest deny | permit/ledger/Popen spies | none | none | block | planned Task 1/2 tests |
| e3-diagnostic-contract | S-e3-diagnostic | contract | artifact | historical parser separated from live | compatibility reviewer | none | none | block | e3 design/review |
| e3-auth-route-contract | S-e3-auth-route | boundary | artifact | e3 permanently locked | live mutation tests | none | none | block | planned Task 1/8 tests |
| e3-plan-checkpoint | S-e3-plan-checkpoint | permission-deny | artifact | archived plan remains non-authorizing | archive digest reconstruction | none | none | block | historical plan |
| e3-local-implementation | S-e3-local-implementation | contract | artifact | source-only claim remains bounded | historical independent review | none | none | block | e3 source review |
| e4-plan-contract | S-e4-plan | permission-deny | command | snapshot complete/high/external-system/plan-review-only；16/16/16；docs allowlist | validators plus independent rereview PASS | none | none | block | current design/plan/root state and review verdict |
| e4-authority-anchor-protocol | S-e4-authority-anchor | permission-deny | command | fixed pinned Authority；raw-before siblings + digest-only recursively no-head/no-raw core + separate previous-head arg→durable tuple/reserved head→pre-commit final candidate；raw-embed/digest-drift/nested-head-smuggling/tuple/rollback/five-window matrix；downstream zero | independent max reviewer reconstructs current head | none | none | block | Task 8.5 fix5 exists but authority-digest review has 2 High；Task 9 cannot use it |
| e4-authority-source-closure | S-e4-authority-source-closure | permission-deny | command | ordered 13 paths；pre-package stdlib branch；excluded init/generation/pyc markers zero；Linux shell/python real targets；inherited root/CLI fds；dirfd nofollow/nonblock/cloexec regular/single-link complete reads + full ancestor/leaf rewalk；Task9 10 immutable + 3 exact selectors + baseline/selector/post digests | round0 FAIL `1/2/1`；independent max docs rereviewer then fresh implementation reviewer each require `0/0/0`；independent byte/diff recompute | none | none | block | docs fix round1 in progress；implementation/evidence absent |
| e4-screen-shadow | S-e4-screen-shadow | boundary | future artifact | dual counters；40 slots；post-switch closure；Authority release；per-transition external-head commit；separate permits | independent source/host/risk/Canary/Screen reviews | none | explicit operator actions | block | not produced |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | artifact | Formal/M1/M2/DEP/probation/production hard blocked | phase state | none | none | block | current design/root state |

## Risks and stop conditions

- Task 8 与 Task 9 prerequisite docs fix round4 历史 docs gate 已 `0/0/0`；Task 8.5 fix5 commit 存在但最终 review
  仍有 2 High，已在 fix-loop breaker 停止，不能授权 Task 9。
- root snapshot 非 `complete`、任一根文件 `>=36000` bytes、16/16/16 不一致：停止。
- global lock 未在三个 earliest entry 同时拒绝 e3/e4，或拒绝晚于任何 side effect：停止。
- attempt/call 混算、无法证明 replacement 未启动、per-slot/Screen/Generation cap 不闭合：停止。
- Task 8.5 接触真实 Authority/release，Task 9 改 authority lock，或 Task 9 source switch 后任何 runtime/test 编辑：停止；后者新建 successor。
- Task 8.5 生产 API 可注入 Authority/head、production 接受 `test_only`、事务未绑定 before/after state 或 crash/
  rollback/replay 不闭合，或独立 review Critical/High/Medium 非 `0/0/0`：停止，不进入 Task 9。
- proposed-after core 嵌 raw before bytes/object/tree、含 raw-before/head-bearing nested field/value、任一 Authority
  head/token/final self/final bytes，或 exact before-bytes digest 不是独立 fsync sibling 的重算结果：停止。
  expected previous head 不是 prepare 独立参数、prepare 未持久绑定 exact tuple 或保留唯一 next head、final
  candidate 未显式绑定相同 before digests/`expected_previous_head`/`reserved_next_head`/`core_digest`/exact final
  bytes+self、commit 生成/替换 head 或修改 final bytes、任一五窗口恢复不唯一：停止。
- Task 8.6 docs review 未 `0/0/0` 就实施，implementation review 未 `0/0/0` 就进入 Task 9，closure owner/order/
  schema/Linux shell+CPython target binding 漂移，digest branch 执行 excluded project init/import/pyc，symlink/
  hardlink/FIFO/short-read/full ancestor/leaf/interpreter target drift fail open或hang，launcher 受参数/cwd/env/
  `PYTHON*`/`sitecustomize`/ambient `tools` 影响，Task9 10+3 partition/dual digest不闭合，或 reflection/manifest
  仍有 admission authority：停止。
- Task 12 anchor 未绑定 exact commit/source/runtime/lock revision+self digest/schedule/ledger header，或 Authority
  unavailable/stale/rollback/replay、e3 release、第二 allowlist：停止。
- Task 13/15 任一 earliest seam 未用固定 production verifier，或 ledger reserve/start/commit/close 未提交 frozen
  external transaction 并推进 current Authority head：停止。
- 任一外部动作缺少 exact 单独授权：不执行。
- Task 15 后无论结果均 STOP；不得进入 Formal/M1/M2/DEP/probation/production。

## Authoritative links

- Design：`docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`
- Implementation plan：`docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md`
- Historical root-state archive：`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`
- Archive base：`4cdefb915d263e2d072b6a87d653253da8c167d4`；historical-only/non-authorizing
- GHB R1–R6 and F1–F109 are retained byte-for-byte in the archive payload and base Git blobs.
