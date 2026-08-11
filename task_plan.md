# Task Plan

## Workflow Routing

| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | external-system |
| Template scale | compact |
| Structural Index | not-needed; current work is bounded clean-source evidence |

## Current phase

- Active task id：`20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`implementation`
- Current gate：Task12P local implementation closure complete / review-pending；pre-refreeze 871/1F+1E/skip2 sentinel parser accepted，fresh current-source review pending
- Authorization：Task12P local closure complete / fresh current-source review only / no writes / external actions=0
- Target Generation：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`
- e3 disposition：`superseded-before-live / historical-parse-only / permanently-execution-locked`
- Round endpoint：future 1 Canary + 40 Screen shadow + independent review，then mandatory STOP
- Blocked：全部external Task12–15、host/Authority/socket/provider/model/Canary/Screen/live actions blocked/0
- Next transition：fresh no-context current-source review returns Spec/Quality PASS and C/H/M 0/0/0 with the two pre-refreeze sentinels disclosed；then only Task8.8→Task9/10→Task11 rebuild/review

## Current design decisions

- Task12P is the next source task; it is not another Task8.x loop. It must close exact packet/core/candidate/journal/
  result schemas, full-v2 continuity for all eight transitions and the three earliest verifier seams before one rebuilt
  Task8.8–11 chain. First plan review found `0/3/0`; fix2 `e5c9e13` fresh review PASS `0/0/0` and authorizes local-only
  Tasks 1–5 TDD. Tasks 1–3 are complete-reviewed. Task4 review found two High: the generic journal was postcommit and
  first reservation used a simplified marker. Fresh RED then exposed an acyclic-binding gap: the prepare core cannot
  contain the exact marker digest because that marker binds prepare-only outputs. The repair keeps the core marker null,
  binds the real v1 marker only in candidate/final state, and makes Authority independently reconstruct it while using
  the null projection for core equality. Task4 exact13 adds service+test but the cumulative exact8/9 ceiling is unchanged.
  The prior amendment also locks no-argument fixed-root pin/provider, real
  live-boundary→authorization-issue→sealed-return→coordinator-reserve caller stack, private full-transaction fake seam
  and historical intended P01–P08 mapping；authorization-record→boundary-sealed-permit→coordinator-reservation仅描述语义产物流，
  不是调用方向。Exact ceiling remains 8 production/9 tests.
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
- Task8.7 的 historical success evidence 保持 truthful；Task9 rejected candidate 证明 historical/current Auth Route
  split 未闭合，F135 reopened，旧 completion claim 不再授权 future Task9。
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
  ledger exact同一head。Task13/15 runtime/source为none只在Task8.7R-T真实e4/v3 Transport runner通过review并由final
  Task8.8/Task9/Task10冻结绑定后成立；旧dormant fake/V2 chain不能满足该条件。
- Reopened Task8.7R reused the exact 18-production/23-test maximum envelope and preserved `LIVE=e3`；final
  implementation/fix commit `f67e6ef` / tree `29bd758` is fresh no-context complete-reviewed `0/0/0` with findings
  none. Its exact 11 owners are now the sole future Task8.8 raw Git-object source；older Task8.7R identities remain
  truthful historical/non-authorizing.
- Confirmed production lower bound exact 11为`auth_route.py,authorization.py,manifest.py,live_boundary.py,
  coordinator.py,codex_bridge.py,egress_guard.py,materials.py,network_policy.py,route_readiness.py,
  readiness_manifest.py`。Test lower bound为five paired core加`test_adapter.py,test_codex_bridge.py,
  test_e4_phase_security_mutations.py,test_egress_guard.py,test_external_execution_lock.py,test_formal_hard_deny.py,
  test_materials.py,test_readiness_manifest.py,test_route_readiness.py`；其他ceiling path须named failing call-graph RED。
- Reopened executable scope oracle固定`exact11 production lower bound ⊆ changed production ⊆ historical18 ceiling`
  与`exact14 test lower bound ⊆ changed tests ⊆ historical23 ceiling`；ignored implementation report必须逐一记录
  every-and-only changed runtime/test path的named failing RED与non-zero exit。其他runtime/tests及forbidden paths
  zero diff；historical Task8.7 `changed == exact18+23` equality oracle禁止复用。
- TDD用signature/schema matrix、all-public-alias+`LIVE` poisoning与future selector simulation行为化证明全部
  historical/non-current callers显式迁移，e4 callers只用explicit candidates；禁止current dual dispatcher。
  `9e552f6`/`c813880`、`bc6689c`/`dcd81def`与`83bedc4`/`7ab3b914`均truthful historical但对future Task9 non-authorizing。
- Final Task8.8 closure array严格使用`_STAGE_D_PROTOCOL_OWNER_PATHS` literal顺序；Task9固定7 immutable+4 selectors，
  change array按path lexicographic `authorization,coordinator,live_boundary,transport_canary`排序，任一drift拒绝。
- Historical replacement Task8.8 implementation used then-reviewed docs-only `27542932`/`35836fb` as clean HEAD/exact direct parent；
  相对`9e552f6`的explicit docs chain及全部protected zero-diff已通过。post-artifact named independent
  production-invariant gate PASS，故选择default exact-five：`test_frozen_inputs.py`、closure artifact、root three；
  `frozen_inputs.py`保持byte-identical，禁止no-op/comment/whitespace/format/metadata production edit。
- Historical replacement Task8.8 exact commit/tree为 `bc6689c44095b16e76aa6f7f06a693df21728698` /
  `dcd81defbb610558aacb0fdeafd4befff87f88d4`，exact sole parent为
  `27542932cb9666e46bd17bef1dad1989b0d52627`；closure digest
  `sha256:7b44e963d63e9d132cd659476ece5e80ae5d57b274947957a3d039e6523b916f`，fresh independent
  Spec/Quality PASS、Critical/High/Medium=`0/0/0`。它只是真实历史baseline，不能授权recovery或future Task9。
- Historical scope-plan fix round1曾在endpoint subset/protected zero-diff前逐commit审计`9e552f6..TASK8_8_SCOPE_BASE`：ancestor、
  non-empty ancestry-path、single-parent且parent==previous、每步changed paths为exact-five docs非空子集、final
  previous==scope base；merge/side-branch/intermediate runtime drift全部拒绝。Fix1 exact target `29aed14` fresh
  Spec/Plan PASS、C/H/M=`0/0/0`，package SHA-256
  `41b2f37bd843d6979d7c9a31718bea1ab6f1df2a0d6abd22a8f77503c0eebd6d`；actual
  `9e552f6→4a8c3b0→a28d7eb→29aed14→27542932` 逐提交gate与protected zero-diff已通过；scope-base
  `27542932` / `35836fb` fresh Spec/Quality PASS、C/H/M=`0/0/0`，只授权本Task8.8 exact-five implementation。
- Task8.7R-T implementation/review后重建/review final Task8.8，再创建/review one docs-only Task9 scope-base；Task9从scratch开始，generator与all
  paired/freeze tests（含corrected lexicographic `SOURCE_FIELDS`）先写，七个public selectors/aliases是最后runtime/test
  bytes；旧artifacts/report/diagnostic patches不可复用为input/seed/authority。7 immutable owner raw blobs zero diff，
  `authorization.py`/`live_boundary.py`/`coordinator.py`/`transport_canary.py` 使用 exact closed canonical before/after JSON。tracked freeze
  保存 exact reviewed Task8.8 baseline commit/tree 加 baseline/post-switch closure 与 selector-change records/digests，
  合计 exact eight fields；不保存 Task9 自身 staged/tree/commit identity；
  ignored Task9 report 仅作定位 handoff。Task10 clean clone 以第二实现逐 blob 复算，并由 child evidence commit
  正式绑定 parent freeze commit/tree/closure。baseline/post-switch digests 不要求相等。状态精确为
  `e4-final-candidate-frozen / source-qualified / authority-execution-locked`，随后从 post-switch tree 重算摘要。
- Historical Task8.8 `d3081a8`/`86a180e`与closure `sha256:35d4…4571`保持truthful但non-authorizing；final
  Task8.8只接受future reviewed Task8.7R-T raw Git-object source，mandatory exact-six把partition改为7+4，自身Git
  identity仍不入artifact。
- Task9 RED覆盖public Auth Route current/historical split及freeze；future Task8.8 evidence baseline与经review的新
  `TASK9_SCOPE_BASE_COMMIT/TREE`分别作evidence identity和exact direct parent，并证明二者间全部
  `tools/ghb_phase1b`、Task8.8 artifact与11 owners零差异。Task10 direct-parent semantics不变但使用future identities。
- Task9另冻结fresh Task4 rebuild得到的unique40 Screen schedule与exact Canary/Screen header wrappers；headers绑定
  exact phase IDs、caps/prior counts与all-null permit fields，Task12只消费/重算这些reviewed tracked artifacts。
- Future Task9 exact mapping：`LIVE_SOL_HIGH_GENERATION=E4_SOL_HIGH_GENERATION`；Auth Route exact five为
  `AUTH_ROUTE_RECORD_TYPE -> _DORMANT_E4_AUTH_ROUTE_RECORD_TYPE`、
  `AUTH_ROUTE_CONTRACT_ID -> _DORMANT_E4_AUTH_ROUTE_CONTRACT_ID`、
  `AUTH_ROUTE_EXPERIMENT_GENERATION -> _DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION`、
  `build_auth_route_contract -> build_e4_auth_route_contract_v2`、
  `validate_auth_route_contract -> validate_e4_auth_route_contract_v2`；future simulation consume exact list；
  authorization→`validate_e4_authorization_packet_v2`；manifest→
  `validate_e4_manifest_v2`；boundary→`validate_e4_boundary_candidate_v2`；coordinator→
  `run_e4_downstream_candidate_v3`；transport→`run_e4_transport_canary_v3`。Signatures intentionally change；
  mapping是最后runtime/test edit，禁止dual dispatcher。
- First-reservation precommit marker/candidate/final state/ledger绝不含commit event/time；commit event单向绑定
  candidate/intent/core/heads，只有postcommit journal/history proof/receipt绑定event digest/time。Issue event的
  authorization binding是exact nine-field closed object，写入沿用Authority descriptor-bound canonical append/fsync，
  partial tail fail closed，fsynced-before-response只允许byte-identical deterministic replay且不得duplicate。
- Task 12 才由 exact pushed host 的 different-UID Completion Authority 原子发布部署态
  `locked=[e3] / permanently_locked=[e3] / dormant_only=false`。它先从Task9 headers在same fixed root预置两个
  dormant/unopened/null-permit ledgers，再调用Task8.7R frozen publication interface写active-state v2且只激活并打开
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

- In scope：Task5 P01–P08 retrospective disposition、cumulative local verification、root3 and ignored implementation report。
- Read-only inputs：Task4 final `97a7237`、reviewed Task5 scope fix/fix1、active successor design、runtime/tests/evidence/starter/benchmark。
- Selected work：retrospective regression-kills、focused/security/compile、pre-refreeze full-sentinel parser、dual-base scope and workflow closure complete; original test-first chronology remains deferred provenance debt. Current-source review is required before any refreeze or external action.
- Out of scope：plan未列出的runtime/tests、tracked evidence、starter、benchmark、push、host/Home/real Authority/socket、sudo、Provider/API/model、Canary/Screen/Formal、M1/M2、DEP、probation、真实业务项目与production。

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
| S-e4-authority-source-closure | local source/security reviewer | old Task8.8 `d6194a0` review was `0/0/0` | inspect authority for future Task9 after runtime-scope failure | evidence remains historical truthful but old baseline is `superseded-for-future-Task9` | permission-deny | no source switch/external action | e4-authority-source-closure | integration | old Git-object review plus Task9 failure evidence | historical-non-authorizing |
| S-e4-downstream-preparation | local maintainer | reviewed Task8.7R-T and final Task8.8 | switch exact seven public selectors and freeze source/schedule/headers | exact-ten/full/security pass；`LIVE=e4` while authority execution stays locked | permission-deny | no external/Authority/model action | e4-downstream-preparation | integration | independent raw oracle + clean evidence | clean-evidence-reviewed-local |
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
| e4-plan-contract | S-e4-plan | permission-deny | command | plan review evidence complete；current snapshot complete/high/external-system/in_progress；17/17/17 | validators plus final plan review PASS | none | none | block | design/plan reviewed；execution authority remains task-scoped |
| e4-authority-anchor-protocol | S-e4-authority-anchor | permission-deny | command | fixed pinned Authority；raw-before siblings + digest-only recursively no-head/no-raw core + separate previous-head arg→durable tuple/reserved head→pre-commit final candidate；raw-embed/digest-drift/nested-head-smuggling/tuple/rollback/five-window matrix；downstream zero | independent max reviewer reconstructs current head | none | none | block | Task 8.5 fix5 exists but authority-digest review has 2 High；Task 9 cannot use it |
| e4-authority-source-closure | S-e4-authority-source-closure | permission-deny | artifact | preserve old baseline evidence while rejecting it as future Task9 authority | Task9 exact-nine failure plus independent runtime-scope review | none | none | block | `d6194a0` historical；replacement Task8.8 required |
| e4-downstream-preparation | S-e4-downstream-preparation | permission-deny | artifact | exact-eight source freeze；7 immutable+4 selector；clean receipt845/842/3；LIVE=e4 | independent raw Git parser + detached/no-remote evidence | none | none | block | Task11 remote tip/review PASS；Task12 mutation blocked |
| e4-screen-shadow | S-e4-screen-shadow | boundary | future artifact | dual counters；40 slots；dual-ledger/v2 initial release；separate permits | successor source + independent host/risk/Canary/Screen reviews | none | explicit operator actions | block | Task12 readiness FAIL 2/2/0；deferred |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | artifact | Formal/M1/M2/DEP/probation/production hard blocked | phase state | none | none | block | current design/root state |

## Risks and stop conditions

- Task8.6与旧Task8.7/Task8.7R/Task8.8/Task9-scope成功证据保持历史真实但不授权future Task9；只有future
  Task8.7R-T implementation review→final Task8.8 7+4 review→new Task9 scope review顺序闭合后才可启动Task9 runtime。
- root snapshot 非 `complete`、任一根文件 `>=36000` bytes、17/17/17 不一致：停止。
- global lock 未在三个 earliest entry 同时拒绝 e3/e4，或拒绝晚于任何 side effect：停止。
- attempt/call 混算、无法证明 replacement 未启动、per-slot/Screen/Generation cap 不闭合：停止。
- Reopened Task8.7R不满足`11⊆changed production⊆historical18`和`14⊆changed tests⊆historical23`、复用旧
  exact41 equality oracle、任一changed runtime/test无named failing RED/non-zero exit、其他runtime/tests非零diff、
  改变LIVE=e3、修改forbidden files、缺任一exact historical symbol/签名、historical实现读mutable LIVE/public alias、
  caller未迁移、dual dispatcher、exact-five Auth Route mapping/simulation未闭合，或docs/implementation review任一非`0/0/0`：停止。
- Task8.5/8.7R-T/8.8 接触真实 Authority/release，Task9改authority lock、复用旧candidate/artifacts，或Task9 source switch后任何runtime/test编辑：停止；后者新建successor。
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
  核对Authority/lock/selected-ledger同head，或Task8.7R-T完成后Task13/15仍需要runtime edit，均停止。
- Task12双ledger提前non-null、null ledger非empty/有reservation、initial release/handoff绑定permit或Screen handoff
  permit非null，first reserve非唯一null→signed permit边、digest未贯穿core/candidate/state/ledger/first attempt、
  crash/replay重复ordinal、绑定后second permit drift，均停止。
- Ordinal=1非exact `reserve_first_e4_attempt`，后续bound reservation非generic `reserve_attempt`，或generic
  kind生成/接受first-reservation commit event、绑定permit/event/intent、执行window/history proof：停止。
- First owner非exact signature、接受caller digest/verifier/derived binding/duck/subclass，未内部重验
  generation/phase/schedule/header/host/Authority/expiry/replay/nonce/signature并派生digest，private primitive可在无
  identity capability时调用，coordinator解包或预consume，steady reservation重复consume/仍接受permit/
  digest，或null recovery journal missing/foreign/incomplete/drifted/ambiguous/head不闭合，均停止。
- Reopened Task8.7R final evidence不满足LIVE=e3、11/14 lower-bound subset changed subset 18/23 ceiling与per-path named-RED scope、focused23/full/security47/compile/diff/scope、
  global lock/Formal deny/side-effects=0：停止；Task8.7R-T接受caller generation/ordinal/permit/ledger/receipt
  digest/binding、fake V3 result、创建第二reservation，未绑定exact pre-reserved ordinal1/evidence root，未真实产生并持久化report-v3/
  transport-receipt-v2/egress-receipt-v3，historical runner读取mutable LIVE，exact-one commit/persist或
  focused/full/security/side-effects=0/review `0/0/0`不闭合：停止。Final Task8.8未从exact reviewed Task8.7R-T tree重建exact11 owners/review
  非`0/0/0`，或复用e8356/`d6194a0`/`d3081a8` baseline进入future Task9：停止。
  exact 11 owners 的order/schema/`100644 blob` 漂移，7 immutable + 4 canonical selector record 不闭合，tracked Task9 freeze artifact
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
- Task12–15 normative successor：`docs/superpowers/specs/2026-08-11-stage-d-e4-dual-ledger-v2-successor-design.md`
- Implementation plan：`docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md`
- Historical root-state archive：`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`
- Archive base：`4cdefb915d263e2d072b6a87d653253da8c167d4`；historical-only/non-authorizing
- GHB R1–R6 and F1–F109 are retained byte-for-byte in the archive payload and base Git blobs.
