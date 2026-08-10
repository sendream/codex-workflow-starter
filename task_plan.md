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
- Current gate：用户已书面批准`903deff` design；active plan round0 `6051bfb` independent review正式FAIL `0/4/3`，当前仅docs fix round1 authorized/in progress，仍是non-authorizing candidate
- Authorization：`written-spec-user-approved=true / plan-fix-round1-authorized=true / active-plan-review-pending=true / task8.7-implementation-authorized=false / task8.8-authorized=false / task9-runtime-authorized=false / external-actions-gate-blocked / model-calls=0`
- Target Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`
- e3 disposition：`superseded-before-live / historical-parse-only / permanently-execution-locked`
- Round endpoint：future 1 Canary + 40 Screen shadow + independent review，then mandatory STOP
- Blocked：Task8.7/8.8/9 runtime/tests/evidence、push、host/Home、Authority、Provider/API/model、Canary、Screen、Formal、M1/M2/DEP/probation/production；这些阶段虽有本轮用户总授权，仍须对应前置证据、顺序授权与独立 reviewer gate PASS 后才能执行
- Next transition：先完成本轮exact-five docs fix与验证，再由fresh independent max reviewer对修订plan达到`0/0/0`；通过后仍须单独授权Task8.7 local implementation，未通过则只修plan且runtime保持blocked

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
- Task 8.5 reflection/bootstrap gate 已被 controller 废弃。Task 8.6 删除/禁用 round4/5 API/CLI/reflection
  与 bootstrap-only `tools/__init__.py`，不创建 launcher；从 exact Git commit tree raw blobs 生成原 Task8.5
  11-owner canonical JSON/SHA-256 record。Git/OS/filesystem/clean-review 是显式 TCB，emitter 非单点信任。
- Task 8.6 historical baseline exact 为 commit `e8356e56d0abd83c9d1a20c6801282117af14e67`、tree
  `4ef908bf9d410a661877ba0c8e026c6fed77bc43`、closure
  `sha256:0f8c0e7b9eb772680d0c5c84c4acad15d684a011f09b91dde2d01c2d6b5b9572`；历史证据保留，但对Task9为`superseded-for-Task9`。
- Task 8.7 在 `LIVE=e3` 下按exact production/test allowlist完成完整e4 downstream candidate，显式历史e3绑定，
  V3/ledger/readiness-v3/canary-v3+receipt-v2，且 full GREEN/global lock/Formal deny/side-effects=0。
- Task8.7 exact allowlist现为18 production/23 tests。Active orphan recovery按ordinal逐个使用
  `recover_orphan_attempt` Authority transaction；Canary closed/finalized后只通过
  `handoff_canary_to_screen`原子选择独立但仍unopened的Screen ledger/header。Handoff core递归head-free/no-raw，
  previous只作prepare独立参数，reserved只在durable prepare record/final candidate；四个closed canonical schemas
  exact绑定lock、Canary、Screen、header、state、handoff before/final artifacts及partial-publish replay。
- Ledger v1 permit/issue-event在Task12双ledger创建/initial release/handoff均为null，且null仅允许dormant/active empty无reservation。
  Phase permit使用exact closed canonical body/issue-event/envelope与fixed `external-hmac-sha256-v1` domain；只能由pinned
  different-UID CompletionAuthority专用issue/verify operations签验，production不接受caller signer/verifier/
  transport/key/socket或`test_only`。`E4PhasePermit`只有exact canonical bytes/digest/deep-readonly snapshot三槽；
  `authorization` 验exact signed record、`live_boundary` 封exact built-in closed `E4PhasePermit`、`coordinator`
  只opaque透传；唯一production first owner exact为`execution_ledger.reserve_first_e4_attempt(*,
  phase_permit, lock_root, ledger_root, slot_id, evidence_root_digest)`，不接受digest/verifier/duck/subclass或其他
  derived bindings，内部fresh重验全套binding/派生permit+issue-event digests/consume once并原子绑定ordinal=1。
- Digest-only mutation是带unforgeable identity capability的module-private primitive；仅模块内单一sealed
  reservation-owner closure持有/调用capability，public first/bound front doors均不接受它。后续reservation只调用无
  permit/digest参数的`reserve_bound_e4_attempt` 引用已绑digest且不再consume。Steady/new null ledger必须
  no journal；唯一恢复例外要求fixed namespace envelope/intent siblings、journal/consume marker、null/empty before、core/
  prepare/candidate/publication bitmap与phase-aware Authority history全闭合：precommit current等于signed issue/
  previous head；postcommit只调用fixed read-only `verify_e4_first_reservation_history`，从Authority自身descriptor-bound
  ledger证明issue event/head exact是该transaction previous、same intent/core/candidate commit至reserved/current head。
  Recovery无caller head/mode/verifier。Marker用transaction-bound
  temp full-write/fsync + hard-link no-replace + directory fsync；temp/`O_EXCL`存在不代表consumed，每个prefix只按
  saved exact bytes恢复，否则fail closed。
- Authority transition kind对first/bound预留不共享alias：每phase ordinal=1唯一使用
  `reserve_first_e4_attempt`并可生成专用commit event、绑定permit/event/intent及执行commit-time window/history proof；
  后续已绑定ordinal/replacement才由`reserve_bound_e4_attempt`产生generic `reserve_attempt`，该generic kind不得进入
  任一first-reservation commit/recovery分支。
- 正常locked earliest path先拒绝且Authority/downstream spies=0；synthetic reviewed-release control及每个active
  open/reserve/start/commit/recover/close/handoff seam都调用fixed production fresh verifier核对Authority/lock/selected
  ledger exact同一head。Task13/15 runtime/source为none，只执行Task8.7完成、Task8.8/9冻结的接口。
- Task 8.8 从迁移后reviewed tree重建/review exact 11 owners；重新裁决8 immutable（含迁移后的adapter/transport_canary）
  +3 selectors，建立Task9唯一可接受的新baseline。
- Task8.8 closure array严格使用`_STAGE_D_PROTOCOL_OWNER_PATHS` literal顺序；只有Task9的3-selector change array
  按path lexicographic `authorization,coordinator,live_boundary`排序，任一owner-order drift均拒绝。
- Task 9 的最后runtime/test编辑只切换六个public selectors/aliases；8 immutable owner raw blobs zero diff，
  `authorization.py`/`live_boundary.py`/`coordinator.py` 使用 exact closed canonical before/after JSON。tracked freeze
  保存 exact reviewed Task8.8 baseline commit/tree 加 baseline/post-switch closure 与 selector-change records/digests，
  合计 exact eight fields；不保存 Task9 自身 staged/tree/commit identity；
  ignored Task9 report 仅作定位 handoff。Task10 clean clone 以第二实现逐 blob 复算，并由 child evidence commit
  正式绑定 parent freeze commit/tree/closure。baseline/post-switch digests 不要求相等。状态精确为
  `e4-final-candidate-frozen / source-qualified / authority-execution-locked`，随后从 post-switch tree 重算摘要。
- Task9另冻结fresh Task4 rebuild得到的unique40 Screen schedule与exact Canary/Screen header wrappers；headers绑定
  exact phase IDs、caps/prior counts与all-null permit fields，Task12只消费/重算这些reviewed tracked artifacts。
- First-reservation precommit marker/candidate/final state/ledger绝不含commit event/time；commit event单向绑定
  candidate/intent/core/heads，只有postcommit journal/history proof/receipt绑定event digest/time。Issue event的
  authorization binding是exact nine-field closed object，写入沿用Authority descriptor-bound canonical append/fsync，
  partial tail fail closed，fsynced-before-response只允许byte-identical deterministic replay且不得duplicate。
- Task 12 才由 exact pushed host 的 different-UID Completion Authority 原子发布部署态
  `locked=[e3] / permanently_locked=[e3] / dormant_only=false`。它先从Task9 headers在same fixed root预置两个
  dormant/unopened/null-permit ledgers，再调用Task8.7 frozen publication interface写active-state v2且只激活并打开
  Canary、保持两phase permit null和Screen bytes不变。Task13仅在Canary已open后即时签Canary permit并以`C1→C2`
  first reserve绑定。Canary handoff后Screen位于`H0` unopened/null；Task14仅完成risk/issuance authorization并保持
  `H0`，Task15先`open_execution_phase H0→H1`，再即时issue/verify/seal exact `H1` Screen permit，first reserve
  prepare/commit `H1→H2`。
- Pre-open/old-`H0` permit在Screen open后必须以Authority与全部downstream effects=0拒绝。Issue先持久append不推进
  execution head的exact event，envelope signature绑定event digest；first-reserve core/candidate/journal/marker/state/
  ledger绑定same head-free intent/core/previous/reserved/event/permit。Intent只包含prepare前closed inputs，不含
  core/head/candidate/final/commit/proof；Authority first commit在serialized lock内从private issue-event ledger重建permit，
  以内部UTC clock强制`issued<=committed<=expires`，并持久closed commit event digest/time。Postcommit recovery
  不得要求current等于signed issue-head `H1`；fixed historical op从自身audit+execution history返回closed
  proof，证明`H1`是same intent/core/candidate exact previous、reserved/current=`H2`、commit time在signed window内且saved
  envelope/intent/journal/marker/final bytes全部相等，不接受caller head/time/mode/verifier/history/path。
- source eligibility、authority-state release、one-time permit 是三层独立权威；每个 earliest seam 必须使用固定
  production verifier，每次 active ledger open/reserve/start/commit/recover/close/handoff 必须提交 frozen external transition transaction 并
  推进 Authority head。e3 永久 locked。
- Provider backend/epoch unavailable；Screen 前置只允许 short-lived operator risk acceptance，不证明
  provider freshness、backend identity、availability 或 continuity。
- Formal 只有 pure parser/validator；所有 public/CLI/operator execution entrypoint 本轮机械 hard deny。
- 根状态当前权威仅为本文件、`findings.md`、`progress.md`。完整旧状态机械归档到
  `docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`，该归档 historical-only/non-authorizing。

## Current Scope

- In scope：active implementation plan、active design仅status/§11 plan-authority wording、root three与ignored Task9 prerequisite plan-fix report的review fix。
- Read-only/authoritative input：用户已批准design其余内容；runtime/tests/starter/benchmark/evidence均保持字节不变。
- Out of scope：Task8.7/8.8/9 runtime/tests/evidence implementation、Task 10+、starter-pack、benchmark、push、host/Home、Authority/socket、live permit issuance/consumption、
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
| S-e4-authority-source-closure | local source/security reviewer | implementation `7b1c335` + fix `e8356e56` exist | independently review exact commit-tree closure | final `PASS 0/0/0` and historical mechanism baseline triple are recorded | permission-deny | does not authorize external actions or become the post-migration Task9 baseline | e4-authority-source-closure | integration | Git object DB plus independent max review | implemented-reviewed-pass |
| S-e4-downstream-preparation | local downstream reviewer | approved design at `903deff`, round0 plan review FAIL `0/4/3`, LIVE remains e3 | review fix1 against exact interfaces/order/artifact gates | 18/23 TDD precedes literal-order 11-owner refreeze；Task9 fresh unique40+two headers then six-selector final switch；first-reserve DAG/Authority append closed；Task13 only calls Screen H0 after handoff | permission-deny | plan review grants no runtime/external authority；generic kind cannot bind first permit/event/intent/proof | e4-downstream-preparation | design-review | spec coverage/type/order/scope/command review | plan-fix-round1-review-pending |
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
| e4-plan-contract | S-e4-plan | permission-deny | command | snapshot complete/high/external-system/plan-review-only；17/17/17；authorization scope exact | validators plus independent rereview PASS | none | none | block | current design/plan/root state and review verdict |
| e4-authority-anchor-protocol | S-e4-authority-anchor | permission-deny | command | fixed pinned Authority；raw-before siblings + digest-only recursively no-head/no-raw core + separate previous-head arg→durable tuple/reserved head→pre-commit final candidate；raw-embed/digest-drift/nested-head-smuggling/tuple/rollback/five-window matrix；downstream zero | independent max reviewer reconstructs current head | none | none | block | Task 8.5 fix5 exists but authority-digest review has 2 High；Task 9 cannot use it |
| e4-authority-source-closure | S-e4-authority-source-closure | permission-deny | command | exact 11 `100644 blob` owners；API/CLI/bootstrap removal；canonical Git-tree closure；no external effects | implementation `7b1c335` + fix `e8356e56` final review PASS `0/0/0`；historical baseline independently recomputed | none | none | block | PASS historical mechanism；baseline superseded-for-Task9 |
| e4-downstream-preparation | S-e4-downstream-preparation | permission-deny | command | exact18/23 + executable final gate；Task8.8 literal-order exact11 + raw recompute；Task9 only6 selectors + exact-eight + fresh unique40/two headers；precommit DAG one-way；authorization binding exact9 + crash-safe append；Task13 H0 only after handoff | fresh plan review `0/0/0`, then separate Task8.7 implementation authorization/review | none | none | block | approved design + fix1 plan candidate；runtime blocked |
| e4-screen-shadow | S-e4-screen-shadow | boundary | future artifact | dual counters；40 slots；post-switch closure；Authority release；per-transition external-head commit；separate permits | independent source/host/risk/Canary/Screen reviews | none | explicit operator actions | block | not produced |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | artifact | Formal/M1/M2/DEP/probation/production hard blocked | phase state | none | none | block | current design/root state |

## Risks and stop conditions

- Task 8.6 implementation/fix final independent max review 已 `PASS 0/0/0`，但其baseline对Task9已superseded。
  HEAD `903deff` written spec已获用户批准；rewritten active plan仍待fresh `0/0/0` review。Task8.7/8.8/9
  runtime均blocked，必须先关闭plan review gate、再单独授权Task8.7并按序推进。
- root snapshot 非 `complete`、任一根文件 `>=36000` bytes、17/17/17 不一致：停止。
- global lock 未在三个 earliest entry 同时拒绝 e3/e4，或拒绝晚于任何 side effect：停止。
- attempt/call 混算、无法证明 replacement 未启动、per-slot/Screen/Generation cap 不闭合：停止。
- Task 8.5/8.7/8.8 接触真实 Authority/release，Task 9 改 authority lock，或 Task 9 source switch 后任何 runtime/test 编辑：停止；后者新建 successor。
- Task 8.5 生产 API 可注入 Authority/head、production 接受 `test_only`、事务未绑定 before/after state 或 crash/
  rollback/replay 不闭合，或独立 review Critical/High/Medium 非 `0/0/0`：停止，不进入 Task 9。
- proposed-after core 嵌 raw before bytes/object/tree、含 raw-before/head-bearing nested field/value、任一 Authority
  head/token/final self/final bytes，或 exact before-bytes digest 不是独立 fsync sibling 的重算结果：停止。
  expected previous head 不是 prepare 独立参数、prepare 未持久绑定 exact tuple 或保留唯一 next head、final
  candidate 未显式绑定相同 before digests/`expected_previous_head`/`reserved_next_head`/`core_digest`/exact final
  bytes+self、commit 生成/替换 head 或修改 final bytes、任一五窗口恢复不唯一：停止。
- Task8.7超出exact18 production/23 tests，active orphan未逐ordinal执行`recover_orphan_attempt` transaction或
  exact-once replay，Canary/Screen共用active state、缺`handoff_canary_to_screen`、handoff core含Authority head/raw、
  previous/reserved越界、四schema/canonical order/sibling digests/partial replay不闭合、Screen被handoff直接open、
  Task12未same-root预置双ledger并以frozen interface写state v2，locked path调用Authority、任一transition未fresh
  核对Authority/lock/selected-ledger同head、Task13/15需要runtime edit，均停止。
- Task12双ledger提前non-null、null ledger非empty/有reservation、initial release/handoff绑定permit或Screen handoff
  permit非null，first reserve非唯一null→signed permit边、digest未贯穿core/candidate/state/ledger/first attempt、
  crash/replay重复ordinal、绑定后second permit drift，均停止。
- Ordinal=1非exact `reserve_first_e4_attempt`，后续bound reservation非generic `reserve_attempt`，或generic
  kind生成/接受first-reservation commit event、绑定permit/event/intent、执行window/history proof：停止。
- First owner非exact signature、接受caller digest/verifier/derived binding/duck/subclass，未内部重验
  generation/phase/schedule/header/host/Authority/expiry/replay/nonce/signature并派生digest，private primitive可在无
  identity capability时调用，coordinator解包或预consume，steady reservation重复consume/仍接受permit/
  digest，或null recovery journal missing/foreign/incomplete/drifted/ambiguous/head不闭合，均停止。
- Task 8.7 未在LIVE=e3下完成exact allowlists/full GREEN/global lock/Formal deny/side-effects=0或review非`0/0/0`，
  Task 8.8 未从其reviewed tree重建exact 11 owners/review非`0/0/0`，或错误复用e8356 baseline进入Task9：停止。
  exact 11 owners 的order/schema/`100644 blob` 漂移，8 immutable + 3 canonical selector record 不闭合，tracked Task9 freeze artifact
  非 exact eight fields、baseline commit 不是 reviewed Task8.8 target、baseline commit/tree 或 closure/tree mismatch、
  含Task9自身 staged/tree/commit identity，Task10 未以第二实现重算/复验 baseline 并由 child evidence commit 绑定
  parent freeze commit/tree/closure，或 API/CLI/launcher/reflection 仍有 admission authority：停止。
- Task 12 anchor 未绑定 exact commit/source/runtime/lock revision+self digest/两phase schedule+headers，未从Task9
  headers在same fixed root预置两个dormant/unopened ledger，initial publication非active-state v2或改变Screen bytes，
  或 Authority unavailable/stale/rollback/replay、e3 release、第二 allowlist：停止。
- Task 13/15 任一 earliest seam 未用固定 production verifier，或 ledger open/reserve/start/commit/recover/close/
  handoff 未提交 frozen
  external transaction 并推进 current Authority head：停止。
- Task14调用open/permit issue，Task15在`H0→H1`完整发布前issue，issue event/envelope不exact绑定`H1`，event
  未fsync或错误推进execution head，signature/permit未绑定event digest，first reserve的core/candidate/journal/marker/
  state/ledger未绑定same head-free intent/core/previous/reserved/event/permit，intent嵌入head/core/candidate/final/
  commit/proof或digest cycle存在，Authority commit未在serialized lock内重建issue event/permit并以内部UTC
  验证signed window，或commit event/proof未绑定digest/time：停止。Old/pre-open permit非all-effects-zero
  拒绝，postcommit调用fresh verify/current=`H1`，fixed history op接受caller head/mode/verifier/history/path、未从自身
  audit+execution ledger证明issue-event H1→same prepare/candidate/commit H2、proof schema/digest不闭合，或Canary未镜像：停止。
- 任一外部动作缺少 exact 单独授权：不执行。
- Task 15 后无论结果均 STOP；不得进入 Formal/M1/M2/DEP/probation/production。

## Authoritative links

- Design：`docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`
- Implementation plan：`docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md`
- Historical root-state archive：`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`
- Archive base：`4cdefb915d263e2d072b6a87d653253da8c167d4`；historical-only/non-authorizing
- GHB R1–R6 and F1–F109 are retained byte-for-byte in the archive payload and base Git blobs.
