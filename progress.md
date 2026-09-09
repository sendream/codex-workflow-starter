# Progress

## Current Status

- Active task id：`20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`deferred`
- Current phase：Task10 evidence `c92f701`/`a0a1931` fresh Spec/Quality PASS，Critical/Important=`0/0`；local closeout
- Task 8 independent max review：`PASS`（Critical 0 / High 0 / Medium 0）
- Risk/impact：`high / external-system`
- Authorization：`task10-local-complete-reviewed / eligible-to-request-separate-push-authorization / push-not-authorized / external-actions-gate-blocked`
- Runtime/starter/benchmark changes：Task10 zero diff；evidence/root-state only
- Provider/model calls：0
- Next Action：提交canonical review record后本地STOP；Task11–15留待下一期单独外部授权

## Round 2 fix state

- H1：ledger 设计已分离 attempt records 与 conservative model calls；40 slots 不变，每 slot 最多
  2 attempts/1 replacement，Screen counted calls<=40，Generation counted calls<=41。
- H2：Task 1 先建立 global external-execution lock，在三个 earliest entry 同时拒绝 e3/e4；Task 9 仅切 source eligibility，Task 12 才改变 deployed authority state。
- H3：F164/F168 historical selector问题已由reviewed Task8.7R关闭；F177证明Task9还需先闭合Transport real V3 runner，随后all paired/freeze tests与generator先于最后七selector edits。
- H4：旧根状态按 base commit 原文归档；当前根三仅保留 current authority，目标各<36KB 且 snapshot complete。
- H5：fresh Task9 direct-rebinding evidence是`183/3F+112E`，independent selector conflict review为`1/2/0`；
  exact historical symbols、callable signature/schema matrix、all-public-alias+LIVE poisoning、non-paired caller
  migration和future-selector simulation已成为reopened Task8.7R load-bearing gates。
- H6：reopened selector implementation/fix exact `f67e6ef`/`29bd758` fresh no-context review PASS `0/0/0`；
  exact six historical APIs、Auth Route exact-five mapping、11/18 production、15/23 tests、26/26 named RED and `LIVE=e3`
  are complete-reviewed；the exact tree is the sole future Task8.8 raw source.
- H7：fresh Task9 local exact gate `195/195`后full `1F+44E`全部落在Transport old V2 chain；independent architecture
  review `1/2/0`要求explicit e3/v2 runner、sealed e4/v3 runner、7+4 freeze与第七selector，旧Task8.8/scope降为historical。
- Task 9 前置冲突已按方案 A 修订：Task 8.5 local-only anchor protocol，Task 9 source eligibility，Task 12
  Authority state release，Task 13/15 per-seam fixed verification/per-ledger-transition external commit。
- Docs round1 closes independent review Critical/High/Medium=`2/1/2`：production API 无 caller Authority/head，
  Task 8.5 冻结 prepare/commit/exact-local-publish/recovery transaction 并补齐 adapter/Canary/operator CLI owners；
  Task 9 仅保留 source selector owners。其旧 Task 8.5 reflection digest gate 后续因 fix-loop breaker 被 Task 8.6
  historical isolated-launcher proposal 取代；round0/fix1 后该方案又被 round1 review 与 controller D33 撤销。
- Docs round1 rereview `FAIL 0/1/0` 发现 final bytes/self digest 依赖 commit 才返回的 next head。Round2 改为先
  fsync head-free/token-free/self-free core，prepare 持久返回 token+reserved head，再 fsync exact final bytes/
  self/candidate；commit 只能推进到同一 reserved head且不得改 bytes，并闭合五个 crash windows。
- Docs round2 rereview `FAIL 0/0/1` 发现 core 仍列 expected previous head。Round3 明确 core 不含
  previous/current/reserved/next 任一 Authority head；previous head 在 prepare 输入中仅为 core 外独立参数，
  durable record 绑定 `(expected_previous_head, core_digest)`，final candidate 继承并显式绑定 tuple/reserved head/
  final bytes+self。
- Docs round3 rereview `FAIL 0/0/1` 发现 active raw before bytes 自身含 previous/current Authority head，却仍被
  放入 recursively no-head core。Round4 将 raw exact lock/ledger before bytes 改为独立 fsync journal siblings；
  core 只含 exact `lock_before_bytes_digest` / `ledger_before_bytes_digest` opaque SHA-256 scalars，恢复时重算并与
  core/candidate 相等，负测拒绝 raw embedding、digest drift 与 nested head smuggling；五窗口与 rollback 保持。
- Task 8.5 implementation/fix rounds 1–3 closed transaction defects；fix4 added reflection-based digest；fix5 hardened
  owner reflection/direct bootstrap at `afa9f3b`。最终 review 仍为 FAIL（2 High）：nested global constants 逃逸
  fingerprint；`sitecustomize` 可在 direct Python package parsing 前预载 ambient regular `tools`。fix-loop breaker
  已触发，旧 digest 不再可作为 Task 9 authority。
- Controller 在 round1 verdict 后撤销 in-repo launcher successor：Task8.6 使用 exact 11-owner Git commit-tree
  raw-blob evidence；docs review `0/0/0` 前不实施；implementation review `0/0/0` 前不重启 Task9。
- Task 8.6 docs round0 against `8067ec3` FAIL `1/2/1`：digest path 仍先执行 excluded project imports/pyc；13-path
  zero-diff 与 Task9三个 selector 必改冲突；launcher 未跨 exec 固定 root/CLI/interpreter identity；blocking leaf
  open 可挂住 FIFO。Fix round1 将 authority branch 移到 pre-package stdlib-only CLI，Task9 gate 拆 10 immutable+
  3 reviewed selector diff 并绑定 baseline/post-switch digests，launcher 继承 fixed fds/full rewalk，leaf 加
  NONBLOCK/CLOEXEC。
- Task 8.6 docs round1 against `e8e7598` FAIL `1/1/2`；in-repo launcher 仍有 `LD_*`/executed-bytes trust gap，
  direct/module form 模糊，selector diff 不 canonical。Controller 授权 fix round2 删除整个 launcher/API-digest
  gate；新合同从 exact Git commit tree 重建原 Task8.5 11 owner raw blobs，Task9 使用 8 immutable+
  3 canonical selector-change JSON，Task10 detached clean clone 第二实现逐 blob 复算。
- Task 8.6 docs round2 against `47df8ee` FAIL `1/0/1`：Task9 tracked freeze artifact 不能稳定嵌入自身 staged/
  post-switch tree 或 commit OID；根 stop clauses 仍误留 launcher/CPython/FIFO/10+3。Fix round3 令 freeze commit
  移除 Task9 own identity，postcommit ignored report 只作 handoff；Task10 child evidence commit 以第二实现重算并
  正式绑定 parent freeze commit/tree/closure，同时清除 stale root 条款。
- Task 8.6 docs round3 against `229d0ee` FAIL `0/1/0`：freeze artifact 未证明 baseline closure 来自 exact reviewed
  Task8.6 implementation target。Fix round4 将 Task8.6 baseline commit/tree 加入 exact eight fields，并要求 baseline
  commit==review target、tree==commit`^{tree}`、closure从该tree重算；Task10 child binding再次携带并复验，仍拒绝
  Task9/Task10 own identity。
- Task 8.6 docs round4 commit `797a420` independent max review PASS `0/0/0`；docs complete/reviewed。Controller
  据此只授权 local-only Task8.6 implementation；Task9及external/Authority/socket/model gates没有变化。
- Task 8.6 implementation commit `7b1c335` 与 fix `e8356e56` final independent max review PASS `0/0/0`。
  Authoritative baseline exact 为 commit `e8356e56d0abd83c9d1a20c6801282117af14e67`、tree
  `4ef908bf9d410a661877ba0c8e026c6fed77bc43`、closure
  `sha256:0f8c0e7b9eb772680d0c5c84c4acad15d684a011f09b91dde2d01c2d6b5b9572`；Task8.6 complete/reviewed。
- Task9 scope audit发现六个public selector之后仍连接legacy e3 downstream；失败attempt focused 145 GREEN但full suite
  44 failures + 158 errors，未提交且已回退。Task8.7现负责LIVE=e3下完整downstream candidate，Task8.8迁移后refreeze，
  Task9才执行最后public alias switch；e8356 baseline历史保留但`superseded-for-Task9`。
- Task8.7 plan commit `315b712` review FAIL `0/3/1`：active orphan无Authority transaction、Canary/Screen缺phase
  handoff、fresh verifier测试错误地一概要求Authority spy=0、Task8.6 baseline wording stale。Round1用exact18/23
  scope、`recover_orphan_attempt`、`handoff_canary_to_screen`与lock-first/released-control oracle闭合；runtime未实施。
- Task8.7 plan-fix round1 commit `62b47a7` review FAIL `0/2/0`：handoff core错误包含previous Authority head，且
  core/candidate、active-state v2、handoff-record与multi-artifact partial publish未closed。Round2固定head-free/no-raw
  core、独立previous prepare参数、reserved仅durable prepare/final candidate、四schema canonical field order、same-root
  dual-ledger Task12 preload及每prefix crash/replay；runtime仍未实施。
- Task8.7 plan-fix round2 commit `e39a0e2` review FAIL `0/1/0`：ledger creation-time permit与Task12先建双ledger、
  Task13/14后签permit冲突。Round3令null仅适用于dormant/active empty且无reservation，initial release/handoff保持
  null；Task13/15 first reserve是唯一null→signed permit Authority transaction，exact-once且绑定后immutable。
- Task8.7 plan-fix round3 commit `a26ed4c` review FAIL `0/1/0`：first reserve仍允许caller直接传
  `permit_digest`，未强制sealed permit全binding重验/消费与唯一owner；null/no-journal又未区分唯一
  first-reserve recovery transitional state。Round4固定exact `E4PhasePermit`、authorization→boundary→coordinator→
  ledger call order、unique first owner/private capability/bound steady owner、consume-once与exact journal/head recovery。
- Task8.7 plan-fix round4 commit `83fe20b` review FAIL `0/1/0`：closed permit body/envelope、signer/verifier TCB及
  durable consumption artifact/prefix recovery仍未定义。Final round5固定canonical schemas/domain/full-envelope digest、
  pinned dedicated Authority operations、three-slot readonly `E4PhasePermit`、saved envelope、closed journal/marker、
  hard-link no-replace publication与每个create/write/fsync/link/dirfsync prefix recovery；18/23 scope不变。
- Round5 commit `1eaa4f6` 虽闭合 permit artifacts，却让 Task14 在 Screen unopened head `H0` 预签 permit，
  Task15 随后 open 到 `H1` 使 signed current-head 必然 stale；postcommit recovery 又不能在 current=`H2` 时要求
  signed issue-head=`H1` 仍等于 current。用户已 conceptually approve 两事务状态机：Task14 authorization-only；
  Task15 open `H0→H1`，即时 issue/verify/seal exact `H1` permit，再 first reserve `H1→H2`；postcommit 从
  Authority history 证明同 chain。Active plan 未改且已标 stale，written spec 待用户 review。
- Permit-after-open written design commit `ac3cbe8` 的scoped review `FAIL 0/1/0`：仅泛称Authority history，缺少
  可持久定位签发事实的issue event与fixed proof contract。Round1按D61冻结exact
  `stage_d_e4_phase_permit_issue_event_v1`、envelope signature对event digest、first-reserve event/permit/history
  bindings、fixed read-only `verify_e4_first_reservation_history` request/response/proof及Canary mirror；依赖链单向且
  postcommit不走fresh verify。Active plan/runtime/tests仍未修改。
- Historical-proof round1 commit `88a0ec2` scoped review `FAIL 0/2/0`：first-reservation digest含
  previous/reserved/core又要求core携带它，存在fixed point；permit window未在Authority commit
  linearization point重验。Round2冻结exact pre-prepare head-free intent、intent→core→prepare→candidate→commit
  event→proof DAG，并在serialized commit内从private issue-event ledger重建permit、以Authority UTC clock验证
  `issued<=committed<=expires`；commit event/proof绑定digest+time，后续expiry不破坏已commit publish recovery。
- Reservation-history round2 commit `f5cb5c0` scoped review `FAIL 0/0/1`：三处first-reservation prose仍混用
  generic `reserve_attempt`，使ordinal=1可能绕过专用commit event/permit binding/window-history branch。本fix统一
  exact `reserve_first_e4_attempt`，把generic kind限定为已绑定permit/event的后续bound reservations。
- Task9 rejected candidate exact-nine returned `Ran 180 tests` / `FAILED (failures=2, errors=23)`；fresh runtime-scope
  review returned `FAIL 1/2/1`。Candidate已按scope-base恢复且只以ignored patch保留；旧Task8.7/Task8.8成功证据
  仍truthful但future Task9 authority失效，安全序列改为Task8.7R→replacement Task8.8→new Task9 scope-base→Task9 scratch。
- Task8.7R implementation commit `9e552f68d8bf192b6200a5ac181b6b2c79894a0d`、tree
  `c8138802fb7a9c82eb8befee6bd461d0c507c6b5`、BASE `ce5777ec78fa833704c0092287eab62c54e0265e`已经fresh no-context independent review：Spec/Quality PASS，C/H/M=`0/0/0`。Package SHA-256
  `054cea8e203e37d5578a005f6cdeb928927f7683e4b3f28d2e613156cb0ae97b`；focused585/full809(skip2)/security47/targeted8/side-effect3/compile7/static all PASS。仅replacement Task8.8 local freeze被解锁。
- Replacement Task8.8 scope reviewer returned `FAIL 0/2/1`：existing emitter已与independent raw oracle对
  `9e552f6`/`c813880` exact相等，closure `sha256:7b44e963d63e9d132cd659476ece5e80ae5d57b274947957a3d039e6523b916f`；
  old exact-six gate却强迫`frozen_inputs.py`无意义改动。Saved RED patch保持ignored/non-authoritative且未重放。
- Scope-plan commit `a28d7eb` first review returned `FAIL 0/1/0`：endpoint net/protected zero-diff不能证明中间
  commits没有runtime change+revert，也不能拒绝merge/side branch。Fix round1 `29aed14`增加逐commit线性ancestry gate并保留endpoint gates；fresh reviewer Spec/Plan PASS、C/H/M=`0/0/0`。Package SHA-256 `41b2f37bd843d6979d7c9a31718bea1ab6f1df2a0d6abd22a8f77503c0eebd6d`；actual `9e552→4a8c→a28d→29aed` 逐提交PASS；controller full self-check exit0且以`Workflow source self-check passed`结束。
- Mechanical scope base `27542932`/`35836fb` fresh Spec/Quality PASS、C/H/M=`0/0/0`后，saved patch `f3df…2730`以apply_patch重放；fresh RED 32 tests/2 failures/skip1 only old artifact。Artifact更新为`sha256:7b44…916f`后named independent 1/1 PASS，无production RED，故default exact-five且`frozen_inputs.py` zero diff。
- Replacement Task8.8 exact `bc6689c44095b16e76aa6f7f06a693df21728698` / `dcd81defbb610558aacb0fdeafd4befff87f88d4` completed fresh independent Spec/Quality PASS、C/H/M=`0/0/0` with findings none；closure digest `sha256:7b44e963d63e9d132cd659476ece5e80ae5d57b274947957a3d039e6523b916f`，review package SHA-256 `b8e9814e78174dbff06ef0cce0e45a25aa0edb49ab65b2a8f012549b3f7ac4ff`。
- Fresh Task9 runtime-v2 pre-switch diagnostic at clean `83bedc4`/`7ab3b914` preserved patch SHA-256
  `d23a8d3c…906f` and report SHA-256 `0560081e…d2f2`；exact-nine RED `190/8F+11E`、in-memory direct mapping
  `183/3F+112E`。Independent verdict `FAIL 1/2/0` reopened Task8.7R；production/artifacts/external actions stayed zero。
- Reopened Task8.7R implementation/fix exact `f67e6effc18b186466cff02e279a14bed09aeaa8` / tree
  `29bd75868f30f361584d9e186d8f30e3a5518ffe` received fresh no-context Spec/Quality PASS、C/H/M=`0/0/0`；
  findings none；fixed implementation report/package SHA-256 `aa7e2233…b035` / `92c48092…778`。
- Task8.8 scope base `2b627061`/`9fcb07f` fresh Spec/Plan PASS `0/0/0`；fixed report/package SHA-256
  `9fac1be6…9410` / `0a62bfb9…fdc`。Current TDD RED 32/2F/skip1 only stale artifact；new exact-six artifact
  digest `sha256:35d4eccc1553aa9ee59fdd339bb4ea4e7a0bd10512aedb1efd005d9488a74571`；named oracle PASS，default5 locked。

## Current gate state

- e1/e2：历史 terminal failure，不重试、不复用。
- e3：`superseded-before-live / historical-parse-only / permanently-execution-locked`。
- e4：历史证据保留；`d3081a8`/`86a180e` review PASS仍真实但因F177 non-authorizing。
- Current：Task10 exact `c92f701` fresh source/evidence review PASS `0/0`；receipt845/842/3稳定复现。
- Formal：pure validators only；execution hard deny。
- M1/M2/DEP/probation/production：全部 blocked。
- 本轮最远未来终点：1 Canary + 40 Screen shadow + independent review 后 STOP；不是生产试点。

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| Current operation | Task10 canonical review record materialization and local closeout |
| External execution boundary | external-live-blocked |
| Write authorization | task |
| Authorization source | Task10 evidence `c92f701` fresh independent Spec/Quality PASS `0/0` |
| Allowed write scope | one Task10 review JSON + root three；ignored Task10 report |
| Prohibited actions | runtime/tests、starter、benchmark、Task9 artifacts、external-write、push、Host/Home/Authority/socket、Provider/API/model、Canary/Screen/Formal |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

本边界只授权Task10 review record与本地收口；PASS仅允许请求单独push授权，不授权push或live。

## Reviewer Start Authority

| item | value |
|---|---|
| Authority mode | task-authorized |
| Authority source | 用户要求无上下文独立角色审查；Task10 requires fresh source/evidence review |
| Run ID | `20260811-stage-d-task10-source-evidence-review` |
| Repo path | `/home/lsy/code/codex-workflow` |
| Scope | read-only reviewer |
| External model allowed | no |
| Max reviewers | 1 |
| Expires | consumed after exact `c92f701` source/evidence review disposition |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | Task11 cannot start until Task10 exact evidence receives fresh independent review |
| Authorization scope | task |
| Authorization source | Task9 `25d0b3d` fresh Spec/Quality PASS `0/0/0` |
| Start required | yes |
| Runtime policy status | allowed-local-only |
| Start result | task-authorized-started |
| Reviewer tool | fresh isolated Codex subagent |
| Review mode | direct-local-isolated |
| Model policy | inherit-main-model |
| Reasoning effort | inherited |
| Timeout policy | review-incomplete on controller timeout |
| Runtime-enforced budget | hard-file-limit exact5 docs plus fixed read-only code/diagnostic inputs；hard-turn-limit one verdict |
| Input package | `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review-handoff.md` |
| Packet validator status | not-needed |
| Packet validator command | not-needed |
| Packet validator exit code | not-needed |
| Packet validator artifact | not-needed |
| Packet retention | not-needed |
| Durable review summary | `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json` |
| Review focus | exact parent/tree；raw11 7+4；v2 binding；receipt replay；mutation fail；runtime/external zero |
| Secret handling | metadata-only |
| Verdict | pass |
| Disposition | accepted |
| Fallback | not-needed |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| Task10 clean-source reviewer | task-authorized | `docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json` | raw Git objects/receipt/mutations/root gates；Spec/Quality PASS、C/I=0/0；main Codex disposition recorded | pass | accepted | none |

## Historical review summary

- Round 0 commit `c8f9098668a9957b168533649b54d677d74806de`：FAIL（High 5 / Medium 3）。
- Fix round 1 commit `4cdefb915d263e2d072b6a87d653253da8c167d4`：subsequent scoped review FAIL（High 4）。
- Fix round 2 commit `976bd47dea2dad3756b856db5822ddaa12ba88d2`：independent rereview PASS（Critical 0 / High 0 / Medium 0）。
- Task 8.5 commits through `afa9f3b` preserve the local anchor implementation history；final fix5 review remained
  FAIL with 2 High and triggered the breaker。This does not erase earlier passing task/fix evidence and does not
  authorize Task 9。
- Task 8.6 docs round0 commit `8067ec3`：independent max verdict FAIL（Critical 1 / High 2 / Medium 1）；fix round1
  preserves this verdict and requires fresh `0/0/0` rereview。
- Task 8.6 docs round1 commit `e8e7598`：independent max verdict FAIL（Critical 1 / High 1 / Medium 2）；fix round2
  replaced the launcher architecture。
- Task 8.6 docs round2 commit `47df8ee`：scoped verdict FAIL（Critical 1 / High 0 / Medium 1）；fix round3
  removes freeze self-reference and stale root clauses。
- Task 8.6 docs round3 commit `229d0ee`：scoped verdict FAIL（Critical 0 / High 1 / Medium 0）；fix round4
  binds reviewed baseline commit/tree provenance。
- Task 8.6 docs round4 commit `797a420`：independent max verdict PASS（Critical 0 / High 0 / Medium 0）；docs gate closed，
  only Task8.6 local implementation authorized。
- Task8.6 implementation commit `7b1c335` and fix `e8356e56`：final independent max verdict PASS（Critical 0 /
  High 0 / Medium 0）；implementation gate closed；its then-current Task9 authorization was later stopped by the
  reverted prerequisite audit，and the baseline is now `superseded-for-Task9`。
- Task8.7 plan commit `315b712`：independent verdict FAIL（Critical 0 / High 3 / Medium 1）；round1必须闭合active
  orphan Authority transaction、Canary→Screen handoff、fresh verifier seams与Task8.8-only baseline措辞。
- Task8.7 plan-fix round1 commit `62b47a7`：independent verdict FAIL（Critical 0 / High 2 / Medium 0）；round2必须
  恢复head-free core边界并固定四schema/artifact publication/recovery。
- Task8.7 plan-fix round2 commit `e39a0e2`：independent verdict FAIL（Critical 0 / High 1 / Medium 0）；round3必须
  固定permit null-until-first-reservation lifecycle与crash/replay immutability。
- Task8.7 plan-fix round3 commit `a26ed4c`：independent verdict FAIL（Critical 0 / High 1 / Medium 0）；round4必须
  以exact sealed type/unique owner/private capability取代caller-supplied digest，并闭合consume-once与first-journal recovery。
- Task8.7 plan-fix round4 commit `83fe20b`：independent verdict FAIL（Critical 0 / High 1 / Medium 0）；final round5
  必须闭合permit signed body/envelope、fixed pinned Authority issue/verify与durable marker every-prefix recovery。
- Task8.7 final plan-fix round5 commit `1eaa4f6`：permit artifact schemas已写入，但Task14 pre-open permit ordering
  后续被F147/D60 successor取代；该commit及旧active plan不授权runtime。
- Permit-after-open written design commit `ac3cbe8`：scoped verdict FAIL（Critical 0 / High 1 / Medium 0）；round1必须
  以persisted issue event锚定签发，并冻结无caller history/head/verifier的fixed historical proof operation。
- Historical-proof written design round1 commit `88a0ec2`：scoped verdict FAIL（Critical 0 / High 2 / Medium 0）；
  round2必须以prepare前head-free intent取代循环transaction digest，并在Authority commit linearization point重验
  permit window。
- Reservation-history written design round2 commit `f5cb5c0`：scoped verdict FAIL（Critical 0 / High 0 / Medium 1）；
  transition-alias fix必须让ordinal=1只使用`reserve_first_e4_attempt`，并禁止generic `reserve_attempt`生成专用
  commit event、permit bind或window/history proof。
- Transition-alias design commit `903deff` 后用户书面批准current spec。Plan rewrite round0 commit `6051bfb`
  independent review FAIL `0/4/3`；fix1按F153–F159关闭schedule/header、DAG、owner order、Authority append、
  H0 naming、status与executable gate缺口。Fix1 commit `eaf84d4` independent final review Spec/Quality PASS、
  Critical/High/Medium=`0/0/0`；plan authoritative/reviewed，只推进Task8.7 local-only implementation authority。
- Task8.7 commits `a3ac9c5..8a125c1`完成exact18/23 implementation；final targeted115/focused577/full795(skip1)/
  security47/scope41/LIVE=e3 PASS。用户接受该证据并豁免额外Task8.7 review；该流程不再阻断Task8.8。
- Task8.8 final `d6194a0`/`32cdbb6` effective review `0/0/0`及Task9 scope-base reviewer `FAIL 0/2/1`
  保留为历史。随后Task9 candidate exact-nine `180 / 2F+23E`、fresh runtime-scope `FAIL 1/2/1`使旧baseline/
  scope-base对future Task9 superseded；`adapter.py`与`transport_canary.py`是需修复的immutable owners；preserved
  patch仅ignored diagnostic evidence。
- Task8.7R docs plan exact target `27a68d1eb84b88cfbeaa14de718950ea9bf0104e`、tree
  `562a16796d64abf6f9ad7d984950e5da67ef41e2` fresh review Spec/Quality PASS、Critical/High/Medium=`0/0/0`；
  package SHA-256 `704fc50083237ba3a1d46ffdd33afe5692ef9d6726aed7e83689c920ec48522e`；只授权Task8.7R local-only TDD。
- Task8.7R implementation `9e552f68d8bf192b6200a5ac181b6b2c79894a0d`、tree
  `c8138802fb7a9c82eb8befee6bd461d0c507c6b5` fresh no-context review Spec/Quality PASS、Critical/High/Medium=`0/0/0`；package SHA-256 `054cea8e203e37d5578a005f6cdeb928927f7683e4b3f28d2e613156cb0ae97b`；只授权replacement Task8.8 local freeze。
- Replacement Task8.8 scope review `FAIL 0/2/1`；其default5/conditional6修订已纳入后续scope plan。
- Task8.8 scope-plan `a28d7eb` first review `FAIL 0/1/0`；fix1 exact target `29aed14dbe2b35493c759f63e19fd97ec7fe0ded`、tree `e17552b5baf50cbd85462b3de249ac16b7afe1f8`已fresh Spec/Plan PASS、Critical/High/Medium=`0/0/0`；package SHA-256 `41b2f37bd843d6979d7c9a31718bea1ab6f1df2a0d6abd22a8f77503c0eebd6d`。
- 旧 e3 reviewer authority/records 与完整结果只在历史归档中保留，全部 expired/non-current。
- 历史记录不能启动 reviewer、implementation、push、host、Authority 或 live execution。

## Final Evidence Ledger

| acceptance id | scenario_id | case_class | matrix status | supplemental evidence | final status | artifact | notes |
|---|---|---|---|---|---|---|---|
| local-stage-d-contracts | S-local | contract | HISTORICAL PASS | local test receipt and source checks | PASS | `docs/evidence/20260805-ghb-stage-d-test-receipt.json` | local-only；no live authority |
| runtime-immutability | S-scope | boundary | HISTORICAL PASS | source/runtime closure review | PASS | `docs/evidence/20260806-ghb-stage-d-e2-runtime-deployment-source-review.md` | bounded historical evidence |
| route-readiness | S-zero-model | permission-deny | HISTORICAL LOCAL | model calls=0 | BLOCKED | `docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json` | readiness never authorizes e4 |
| e2-pre-canary-hardening | S-hardening | failure-path | HISTORICAL PASS | zero-model hardening | PASS | `docs/evidence/20260805-ghb-stage-d-network-policy-hardening.md` | later e2 outcome still failed |
| e2-private-deployment-evidence | S-private-deployment | boundary | HISTORICAL PASS | typed-leaf reconstruction | PASS | `docs/evidence/20260806-ghb-stage-d-e2-private-state-execution-review.md` | scoped to old deployment/run |
| e2-transport-canary | S-canary | failure-path | TERMINAL FAIL | one conservative call start；return code 2 | FAILED | generation termination record | no retry；not reusable |
| screen-formal-gate | S-screen-formal | permission-deny | TASK 1/2 DENY PASS | earliest e3/e4 lock and Formal-specific deny spies=0 | BLOCKED | commits through `be7908c` plus independent max reviews | no execution |
| e3-diagnostic-contract | S-e3-diagnostic | contract | HISTORICAL REVIEW PASS | diagnostic contract review | PASS | `docs/evidence/20260807-ghb-stage-d-e3-design-authority-review.md` | design/history only |
| e3-auth-route-contract | S-e3-auth-route | boundary | HISTORICAL REVIEW PASS | route contract review | PASS | `docs/evidence/20260807-ghb-stage-d-e3-design-authority-review.md` | e3 permanently locked |
| e3-plan-checkpoint | S-e3-plan-checkpoint | permission-deny | HISTORICAL PASS | validated written plan | PASS | `docs/superpowers/plans/2026-08-07-stage-d-e3-chatgpt-canary-remediation-implementation.md` | no current authority |
| e3-local-implementation | S-e3-local-implementation | contract | LOCAL SOURCE PASS | source-only evidence review | PASS | `docs/evidence/20260808-ghb-stage-d-e3-source-review.json` | no push/live qualification |
| e4-plan-contract | S-e4-plan | permission-deny | REVIEW PASS | independent rereview Critical/High/Medium=`0/0/0` | PASS | current e4 design/plan/root state plus review verdict | Task 0 only；no implementation authority |
| e4-authority-anchor-protocol | S-e4-authority-anchor | permission-deny | IMPLEMENTED THROUGH FIX5 | transaction suites/reports exist；authority digest gate final review has 2 High | BLOCKED | `afa9f3b` and ignored Task 8.5 report | local protocol history retained；old reflection/bootstrap cannot authorize Task 9 |
| e4-authority-source-closure | S-e4-authority-source-closure | permission-deny | FINAL 7+4 REVIEWED | exact `a403161`/`dee41ec`；digest `sha256:870ab8…cc63b` | PASS | `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json` | sole Task9 evidence baseline；scope-base identity remains separate |
| e4-downstream-preparation | S-e4-downstream-preparation | permission-deny | TASK9 COMPLETE-REVIEWED | exact `25d0b3d`/`e6e5011`；post closure `sha256:caa109…31f46` | PASS | Task9 exact-eight/four freezes + independent review | source eligibility only |
| e4-screen-shadow | S-e4-screen-shadow | boundary | TASK10 LOCAL REVIEW PASS | detached/no-remote raw11 + receipt845/842/3；binding `sha256:4afa3e…d852` | BLOCKED | Task10 evidence + canonical review | push/external not authorized |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | DENY BY DESIGN | later phases out of round | BLOCKED | current e4 design/root state | no later-phase inference |

## Validation

- Task8.8 final validation：baseline RED及H1/H2 RED均按预期失败；controller GREEN frozen32(skip1)、independent raw recompute1、full801(skip2)、security47、scope/recursive identity/commit-tree均PASS；review chain effective`0/0/0`；LIVE=e3、side effects=0。
- Task9 rejected candidate：exact-nine `180 cases / 2 failures + 23 errors`；fresh runtime-scope review
  `FAIL 1/2/1`；20 cached paths restored，tracked index/worktree clean，ignored patch SHA-256 preserved。
- Task8.7R plan review verified exact target `27a68d1eb84b88cfbeaa14de718950ea9bf0104e` / tree
  `562a16796d64abf6f9ad7d984950e5da67ef41e2`，Spec/Quality PASS、C/H/M=`0/0/0`，package SHA-256
  `704fc50083237ba3a1d46ffdd33afe5692ef9d6726aed7e83689c920ec48522e`。本successor仅记录已完成的独立授权，未扩大scope。
- Task8.7R implementation evidence verified exact commit/tree `9e552f68d8bf192b6200a5ac181b6b2c79894a0d` / `c8138802fb7a9c82eb8befee6bd461d0c507c6b5`，BASE `ce5777ec78fa833704c0092287eab62c54e0265e`，package SHA-256 `054cea8e203e37d5578a005f6cdeb928927f7683e4b3f28d2e613156cb0ae97b`，fresh Spec/Quality PASS、C/H/M=`0/0/0`；focused585/full809(skip2)/security47/targeted8/side-effect3/compile7/static PASS。
- Task8.8 scope review evidence：`FAIL 0/2/1`后由reviewed default5/conditional6合同关闭；saved RED patch SHA `f3df…2730`已重放，fresh RED 32/2F/skip1。
- Task8.8 scope-plan fix1 evidence：exact target/tree `29aed14dbe2b35493c759f63e19fd97ec7fe0ded` / `e17552b5baf50cbd85462b3de249ac16b7afe1f8`；package SHA-256 `41b2f37bd843d6979d7c9a31718bea1ab6f1df2a0d6abd22a8f77503c0eebd6d`；fresh Spec/Plan PASS、C/H/M=`0/0/0`；actual full ancestry `9e552→4a8c→a28d→29aed` 逐提交PASS。
- Scope base `27542932`/`35836fb` fresh Spec/Quality PASS、C/H/M=`0/0/0`；actual full ancestry `9e552→4a8c→a28d→29aed→27542932`与protected zero-diff PASS。
- Post-artifact named independent 1/1 PASS，无production RED；closure digest `sha256:7b44e963d63e9d132cd659476ece5e80ae5d57b274947957a3d039e6523b916f`。
- Replacement Task8.8 final local gates：exact-env frozen32(skip1)、named independent1、focused6、full809(skip2)、security47、literal11 raw `100644 blob`、8+3、historical rejection、nested mutation、recursive identity、LIVE=e3、production/forbidden diff0、traceability17/17/17、focused root validators、root-state与`--all` self-check全部PASS；side effects/actions=0。
- Replacement Task8.8 independent review：exact `bc6689c44095b16e76aa6f7f06a693df21728698` / `dcd81defbb610558aacb0fdeafd4befff87f88d4`，Spec/Quality PASS、C/H/M=`0/0/0`、findings none；package SHA-256 `b8e9814e78174dbff06ef0cce0e45a25aa0edb49ab65b2a8f012549b3f7ac4ff`。
- Fresh Task9 selector conflict review：clean `83bedc4625d12db67f2b5321ecb6d11ca316350f` / `7ab3b9147b7751f5c64f933774a26758c05c95f2`；patch/report SHA-256 `d23a8d3c…906f` / `0560081e…d2f2`；Spec/Plan FAIL、C/H/M=`1/2/0`；production/artifacts/external actions=0。只授权本docs repair。
- Fresh Task8.7R implementation review：exact `f67e6ef`/`29bd758`；fixed report/package `aa7e2233…b035` / `92c48092…778`；Spec/Quality PASS、C/H/M=`0/0/0`。
- Current Task8.8 v3：scope base exact `2b627061`/`9fcb07f` reviewed PASS `0/0/0`；RED 32/2F/skip1 only old artifact；GREEN exact-env32(skip1)+named1、full825(skip2)、security50、schema/raw/scope/compile/static/LIVE/side-effects、root-state与`--all` PASS；digest `sha256:35d4…4571`。
- Fresh Task9 Transport diagnostic：pre-switch historical/future mapping PASS；selector RED符合预期；post-switch exact
  gate `195/195 OK`；full discovery `835`得到`1 failure + 44 errors`，均由public Transport runner进入旧e3/v2链。
  Candidate exact paths已恢复，HEAD `50cde356` tracked clean；两份invalid patch仅ignored diagnostic。
- Task9 final：exact `25d0b3d`/`e6e5011`、fresh review `0/0/0`；exact-ten269、full845(skip2)、security50；post closure
  `sha256:caa109…31f46`、selector `sha256:8f9677…26b31`。Task10 independent raw verifier RED4→GREEN5；detached/no-remote/no-branch
  receipt `845/842/3`，source `sha256:c352ad…1005`，binding `sha256:4afa3e…d852`；external/model/actions=0。
- Task10 evidence exact `c92f701`/`a0a1931` fresh review：Spec/Quality PASS，C/I=`0/0`；raw-object chain、receipt845/842/3、mutation6、root validators17/17/17与root-state PASS；push/external actions=0。
- `f2c5008` plan review：Spec/Plan FAIL、C/H/M=`0/1/1`；承重接口已闭合，仅通用Receipt-v3 field list与
  active top status未同步；fix2不改变任何runtime/TDD设计。
- Validation and Task 1 review prove only the local dormant execution-state boundary。它不建立 external 或 production PASS。

## Handoff

- Current artifacts：final Task8.8 `a403161` baseline + four current Task9 canonical freezes；older artifacts remain historical/non-authorizing。
- Current authority：Task10 local complete-reviewed；仅eligible-to-request-push，push/Task11–15/external/model/live blocked/0。
- Historical archive：`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`，base=`4cdefb9`，
  historical-only/non-current/non-authorizing。
- Next transition：canonical review record commit后本地STOP；下一期先取得单独push/外部授权。

## 日常 Starter 修复进度（2026-09-09）

已从 070c71b 创建独立修复分支与工作目录，完成日常工作流修复、回归和论文的效果、速度、成本与易用性比较。详见 [修复计划](docs/plans/2026-09-09-workflow-audit-repairs.md)。


### 维护任务验证进展

S1–S5、普通审查路由和 profile 合同修复完成；独立 Standards/Spec 复核均无未关闭问题。Windows 针对性与 linked-worktree 回归通过，Linux 169 项既有合同、11 项新增回归、正负向 eval、full/root-state 分层检查通过。七篇论文研究及配对 CLI 测量已完成；记录见 docs/research/2026-09-09-workflow-audit-validation.md。

修复提交 `d8c716d` 已发布到 `codex/workflow-audit-repairs-20260909`，原 `jins` 也已发布；GitHub API 回读确认提交与本地一致。远程 CI 因账户付款或 spending limit 限制未启动，详细 run 链接和验证边界见上述验证记录。

用户追加要求正反例效果校验。已冻结原版 070c71b 与候选 3d2b79d，预先记录通过标准；在独立临时目录运行完整安装、单文件缺失和恢复，再验证普通/显式角色审查。

追加校验执行完成：两个版本各一次全新安装，各状态三次交替重复，恢复后再次审计；26 次观测的只读性和原始输出均已核验。正反例及分流满足候选验收，报告保留共同的源码根登记 warn；无额外模型基准调用。脚本语法、Markdown 链接、根状态自检与 whitespace 检查通过；报告、复跑脚本及结果随本次校验记录交付。
