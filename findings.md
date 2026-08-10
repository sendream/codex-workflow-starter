# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260809-stage-d-e4-screen-shadow`
- 当前状态：e2 terminal；e3 historical-only/locked；e4 Task 8 implementation/review complete
- Authority：Task8.8 final `d6194a0` effective review `0/0/0` complete；Task9 local-only authorized/in progress；Task10/external blocked；model calls=0
- Task 0 independent rereview round 2：`PASS`（Critical 0 / High 0 / Medium 0）
- 当前权威事实仅来自根三文件；历史归档不是 current authority。

## Current Findings

| id | finding | severity | disposition | evidence / required closure |
|---|---|---|---|---|
| F110 | ledger 将 attempt 数量直接作为模型调用 cap，会错误禁止合法 pre-invocation replacement，也不能精确证明 counted-call 上限 | S1 | closed / Task 1 independent max review PASS | `attempt_record_count` 与 `conservative_model_call_count` 已分离；Screen<=40、Generation<=41、per-slot attempt/replacement 和 crash recovery 均有机械负例 |
| F111 | 只把 e4 dormant API 标成 locked 不能阻止旧 e3 public path 在 Task 1–8 被调用 | S1 | closed / Task 1 independent max review PASS | packet issuer/public coordinator/live boundary 共享 earliest global lock；e3/e4 在 permit/ledger/Adapter/Popen 前拒绝；e3 永久 locked |
| F112 | Task 9 若在 final source switch 前重算摘要，最后源码编辑会使 source/runtime/materials/readiness/manifest/Test Receipt 立即 stale | S1 | design-reviewed / future Task 9 | source eligibility switch 是最后源码编辑；随后从 post-switch tree 重算全部摘要，fixture 位于 runtime closure 外；full suite/compile/validators 后只 review post-switch commit |
| F113 | 根三文件均超过 snapshot 的 36KB 上限，使 `source_status=invalid/partial` 且 lifecycle/risk/impact 不可依赖 | S1 | closed | 完整旧根状态按 `4cdefb9` 原文机械归档；根三各<36KB，显式 high/external-system/current lifecycle，snapshot complete；本轮新增downstream acceptance后17/17/17 |
| F114 | 旧 Task 9 混合 source switch 与 deployed authority-state change，但 Task 1 lock/ledger closed schema 只接受 dormant/null anchor、无 active-state API，真实 different-UID Authority 又在 Task 12；因此 Task 9 不具备后者的安全前置与文件白名单 | S1 | closed in plan / Task 8.5 runtime implemented；Tasks 8.6/9/12–13 pending | 插入 local-only Task 8.5；Task 9 仅 source eligibility；Task 12 才发布 Authority state；Task 13/15 每 seam 固定验证且每 ledger transition 外部提交 |
| F115 | 首版 Task 8.5 production publish/verify API 接受 caller-supplied `CompletionAuthority`，synthetic fake 可穿过同一入口，形成 self-authorizing seam | S1 | closed in implementation through `afa9f3b` | production API 不接受 Authority/UID/head/transport；内部固定 concrete client+pinned socket peer UID；private test seam 产物 `test_only=true` 且 production 恒拒绝；duck/subclass/fake/sameUID/caller-head 全部负测 |
| F116 | 只在 ledger transition 前静态重验 Task 12 head，无法抵抗完整本地 rollback，也没有把 before/after state 与 attempt/permit/root/receipt 外部提交 | S1 | closed in implementation through `afa9f3b` | Task 12 initial release 与每次 reserve/start/commit/close 使用 prepare/commit/local-publish frozen transaction；Authority head 每次推进；五个 crash window 只允许 exact saved core/final candidate recovery |
| F117 | round1 transaction 在 commit 前要求 final after bytes/self digest，但 next head 直到 commit 才返回，形成 after→candidate→head→after 的不可实现循环 | S1 | closed in implementation through `afa9f3b` | proposed-after core 无任何 Authority head/token/final self/final bytes；prepare 独立 previous-head 参数并持久返回 token+reserved head；final bytes/self/candidate 在 commit 前 fsync；commit 只能推进到同一 head且不能改 bytes；五窗口恢复闭合 |
| F118 | round2 同时宣称 proposed-after core head-free，又把 expected previous external head 列为 core 字段，导致 prepare tuple 与 head-smuggling 负测边界含混 | S2 | closed in implementation through `afa9f3b` | prepare 输入中的 expected previous head 仅为 core 外独立参数；Authority durable record 绑定 `(expected_previous_head, core_digest)`；core 拒绝 previous/current/reserved/next 任一 head；final candidate 通过 token/digest 继承并显式绑定 previous+reserved heads/core/final bytes+self |
| F119 | round3 把 active raw lock/ledger before bytes 放入 nominally recursively no-head core，但 active bytes 自身含 previous/current Authority head，导致 core 声明仍不可同时满足 | S2 | closed in implementation through `afa9f3b` | raw exact before bytes 仅作为独立 fsync journal siblings；core 只含 exact `lock_before_bytes_digest` / `ledger_before_bytes_digest` opaque SHA-256 scalars；recovery 重算并核对 core/candidate，raw embedding、digest drift、nested head smuggling 均负测拒绝 |
| F120 | Task 8.5 fix5 反射 fingerprint 漏 nested global constant | S1 | closed / Task8.6 final review PASS `0/0/0` | 删除 reflection authority；exact 11 Git raw blobs 任一 byte mutation 改变 closure digest |
| F121 | direct Python bootstrap 可被 `sitecustomize`/ambient `tools` 预载 | S1 | closed / Task8.6 final review PASS `0/0/0` | 删除所有 project digest API/CLI/launcher authority；commit-tree evidence 不 import/execute project package |
| F122 | round0 project-import-before-digest gap | S0 | superseded by D33 | 不再存在 project digest execution path；commit-tree raw blobs 由 Git 读取 |
| F123 | round0 13-path zero-diff 与 Task9 selectors 冲突 | S1 | superseded by D34 | exact 11 owners 拆为 8 immutable + 3 canonical changes |
| F124 | round0 launcher cross-exec identity gap | S1 | superseded by D33 | launcher 整体删除，不再尝试以 in-repo exec 建立 trust |
| F125 | round0 blocking leaf/FIFO gap | S2 | superseded by D33 | 不读 worktree special files；只读 Git tree `100644 blob` objects |
| F126 | round1 launcher 在清环境前已经过 shell/dynamic-loader，`LD_*` 与 host executable chain 仍在未闭合 TCB | S0 | superseded by controller round2 | 删除 in-repo launcher；Git/OS/filesystem/clean-review 显式列为 TCB |
| F127 | launcher/CLI 实际 executed bytes 与后续读取进入 closure 的 bytes 仍有身份/时序间隙 | S1 | superseded by controller round2 | 只从 immutable Git commit tree raw blobs 生成 evidence，不执行 owner/launcher |
| F128 | direct/module form 与 launcher form 共存使 trust claim 与 API surface 仍模糊 | S2 | superseded by controller round2 | 删除/禁用 API/CLI forms，launcher 不存在，emitter 只是 candidate evidence |
| F129 | `git diff --binary` 的 presentation bytes 受 Git 格式/配置影响，不是 closed selector-change schema | S2 | closed in docs fix round2 | exact 3-element canonical JSON before/after size+SHA-256 array，按 path lexicographic order |
| F130 | Task9 tracked freeze artifact 若写入其自身 staged/tree/commit OID，artifact bytes 会改变目标 tree，形成无 fixed point 的 Git 自引用 | S0 | closed in docs fix round3 | Task9 exact eight fields只增加既有reviewed baseline commit/tree；仍拒绝Task9 own identity；postcommit ignored report仅handoff；Task10 child绑定parent freeze |
| F131 | 根 stop clauses 仍保留已撤销的 launcher/CPython/FIFO/10+3 合同，造成 current authority stale | S2 | closed in docs fix round3 | 改为 exact 11 `100644 blob` owners、8+3 canonical、non-self-referential freeze、Task10 second implementation 与 API/CLI/launcher absent |
| F132 | round3 payload 只有 closure/selector records+digests，无法证明 baseline closure 来自 exact reviewed Task8.6 implementation commit tree | S1 | closed / docs independent max review PASS `0/0/0` at `797a420` | Task9 exact eight fields新增 baseline commit/tree；验证 review target、`commit^{tree}`与closure/tree；Task10再次提取并复验 |
| F133 | 首次Task9尝试只切public selectors，但downstream仍是e3/legacy | S0 | closed `8a125c1` | Task8.7在LIVE=e3下完成exact41 downstream candidate；Task8.8先refreeze再允许Task9 |
| F134 | 旧8 immutable集合包含Task8.7需迁移的owners | S1 | closed `8a125c1` | Task8.8从迁移后tree重新裁决8+3，不复用旧e8356 equality |
| F135 | historical parsers通过LIVE解释generation会破坏e3 binding | S1 | closed `8a125c1` | historical e3与e4 candidate v3 reader/records已拆分，LIVE仍e3 |
| F136 | 旧Task9禁止修改`test_frozen_inputs.py`却调用尚不存在的freeze test methods，无法形成真实RED gate | S1 | plan fix in progress | Task9在final selector edit前可选择修改该module或新增独立freeze module，exact one choice，并先证明RED |
| F137 | 失败Task9 attempt仅有uncommitted tree；focused 145 green但full suite为44 failures+158 errors，不能形成freeze baseline | S0 | reverted / no accepted implementation | apply_patch已回退，未提交；e4可按Task8.7/8.8重新stage，无需虚构e5 |
| F138 | active `recover_orphan_attempts()`调用无Authority transition kind，release后会退化为local-only mutation且不可证明exact-once replay | S1 | docs fix round1 | Task8.7纳入ledger/deployment/service三owner，按ordinal逐个`recover_orphan_attempt` transaction，绑定attempt/recovery epoch并闭合crash/replay |
| F139 | Canary和Screen虽有phase namespace，却缺closed Canary→new Screen ledger/header的Authority原子handoff，单phase active state会被跨用 | S1 | docs fix round1；strengthened round2 | fixed handoff选择独立但仍unopened的Screen；round2以head-free core、closed candidate/state/record及partial replay闭合 |
| F140 | Task8.7 post-lock oracle一概要求Authority spy=0，未证明released control下三个earliest entry和每个active ledger transition fresh验证current head | S1 | docs fix round1 | locked path先拒绝且spy=0；reviewed-release control必须调用fixed production verifier，open/reserve/start/commit/recover/close/handoff逐次核对Authority/lock/selected ledger同head |
| F141 | Task8.6段仍把historical baseline写成Task9 baseline来源 | S2 | closed in docs fix round1 | M1措辞改为historical/superseded-for-Task9；Task9只接受exact reviewed Task8.8 baseline |
| F142 | round1 handoff core把previous head列为业务binding，破坏既有递归head-free/no-raw边界，且reserved head落点未限定 | S1 | docs fix round2 | expected previous仅prepare独立参数；reserved仅durable prepare record/final candidate；core只含closed business与before-sibling opaque digests |
| F143 | round1未定义handoff core/candidate、active-state v2、handoff record closed schema，也未闭合两ledger/header/state的partial publish | S1 | docs fix round2 | exact type/version/canonical field order；lock/Canary/Screen/header/state before/final siblings+digests；每个partial prefix只允许saved candidate byte-identical replay |
| F144 | round2仍沿用creation-time permit digest，Task12尚未签permit却必须建双ledger；若预置未来permit则越过Task13/14，若留null则现有first reserve equality无法绑定 | S1 | docs fix round3 | v1 null只允许empty/no-reservation；Task12/initial-release/handoff保持null；已签permit只在first reserve Authority transaction原子绑定且永久immutable |
| F145 | round3虽延迟digest绑定，但public `reserve_attempt(..., permit_digest=...)`仍让caller可跳过sealed permit验证/消费；null state又与恢复journal禁止语句冲突 | S1 | docs fix round4 | exact closed `E4PhasePermit`；唯一first owner内部重验/派生digest/consume once；private capability primitive + bound steady owner；唯一exact journal recovery例外 |
| F146 | round4 sealed owner仍未定义可机械复算的signed permit body/envelope、固定Authority issue/verify TCB、permit artifact与durable consume-marker lifecycle | S1 | final docs fix round5 | exact closed body/envelope/domain/full-envelope digest；pinned专用Authority ops；three-slot readonly permit；fixed sibling/journal/marker schema与no-replace every-prefix recovery |
| F147 | round5让Task14在Screen尚为H0/unopened时签permit，再让Task15 open到H1；signed current-head因此必然stale，且postcommit H2恢复若复用fresh verifier会错误要求current回到issue-head H1 | S1 | design closed/user-approved；plan rewrite review pending | Task14 authorization-only且保持H0；Task15 fixed open H0→H1后即时issue/verify/seal exact H1 permit，再first-reserve H1→H2；postcommit由Authority append/history证明H1 previous→same candidate H2，不接受caller head/mode/verifier |
| F148 | round0 written spec只泛称Authority history，permit envelope没有持久issue-event anchor，postcommit caller因此无法让fixed service机械定位H1签发事实且不依赖自带history | S1 | closed in written-spec fix round1 | exact issue event先append且不推进execution head；envelope签名绑定event digest；fixed read-only history op只从Authority自身ledger对saved envelope/journal/candidate返回closed proof，拒绝caller head/mode/verifier/history/path |
| F149 | round1把first-reservation digest定义为含`previous/reserved/core_digest`的post-prepare tuple，同时又要求core携带该digest，形成无fixed point的core↔digest循环 | S1 | design closed/user-approved；plan review pending | exact pre-prepare `stage_d_e4_first_reservation_intent_v1`只含head-free known inputs；intent→core→prepare previous/reserved→candidate/marker/state/ledger→commit event→proof单向，后级digest不反写 |
| F150 | round1只在issue/verify或first-owner早期检查permit window，prepare后到Authority commit前过期仍可推进execution head | S1 | design closed/user-approved；plan review pending | fixed commit在serialized lock内从private issue-event ledger重建permit，用Authority UTC clock强制`issued<=committed<=expires`；closed commit event/proof绑定digest+time，已commit后过期恢复只验historical committed time |
| F151 | round2仍有三处把ordinal=1的exact first-reservation transition写成generic `reserve_attempt`，可把专用commit-event/permit/window-history分支误接到通用预留路径 | S2 | design fixed at `903deff` and user-approved；plan review pending | ordinal=1唯一kind=`reserve_first_e4_attempt`；generic `reserve_attempt`只允许已绑定permit/event的后续bound ordinal/replacement，且不得生成或接受first commit event、permit bind或window/history proof |
| F152 | 用户批准的design与旧active plan不一致 | S2 | closed `eaf84d4` | rewritten plan覆盖Task8.7 exact18/23、Task8.8 exact11、Task9六selector及Task12–15顺序gate |
| F153 | `6051bfb`未冻结fresh unique40 schedule与两phase header | S1 | closed `eaf84d4` | Task9 fresh重建Task4 candidate；closed artifacts绑定caps/prior/phase IDs/null permits；Task12只消费这些 |
| F154 | plan把commit event/time反向绑定precommit bytes | S1 | closed `eaf84d4` | precommit只绑定intent/core/heads；commit单向引用；postcommit proof/receipt才引用event/time |
| F155 | Task8.8把11 owners误写成alphabetic order | S1 | closed `eaf84d4` | closure用literal owner order；仅3-selector change array lexicographic |
| F156 | plan缺exact9 authorization binding与issue append crash协议 | S1 | closed `eaf84d4` | descriptor/full-write/EINTR/fsync/restart deterministic no-duplicate replay入TDD |
| F157 | Task13过早称Task12初始Screen为H0 | S2 | closed `eaf84d4` | 初始仅dormant/unopened/null；handoff首次建立H0 |
| F158 | design/root未记录round0 review | S2 | closed `eaf84d4` | spec approved；round0 FAIL `0/4/3`；fix1 final PASS `0/0/0` |
| F159 | Task8.7 final/8.8/9缺可执行最终gate | S2 | closed `eaf84d4` | 固定env/modules/full/lock/mutation/raw/scope命令 |
| F160 | brief缺artifact type exact值 | S2 | resolved | approved design消歧为`stage_d_e4_downstream_protocol_baseline_v1` v1 |
| F161 | Task8.6 baseline不能证明迁移后owners | S1 | closed / rereview pending | `8a125c1` raw closure `sha256:db1878…5102`；six fields且无own Git identity |
| F162 | nested mutation只走production emitter | S1 | fix round1 GREEN | 两个temp commit/tree均由独立raw `cat-file` oracle重算record/digest；production仅附加比对 |
| F163 | artifact gate以宽松equality比较closure且从expected算digest | S1 | fix round1 GREEN | nested bool/float RED；actual record exact types、canonical bytes及从actual复算digest |

## Current Decisions

| decision_id | decision | reason |
|---|---|---|
| D15 | ledger 保存 attempt 与 conservative model-call 两个独立守恒量 | pre-Popen failure record 不等于模型调用，crash/orphan 又必须保守计数 |
| D16 | Task 1 建立覆盖 e3/e4 的 global external-execution lock | 单靠 e4 dormant flag 无法关闭旧 e3 live entry |
| D17 | Task 9 source eligibility switch 是最后源码编辑，派生摘要全部 post-switch | reviewer 必须绑定实际最终 tree；source qualification 不改变 authority state |
| D18 | 根状态瘦身，旧状态以完整 Git-bound archive 保留 | current snapshot 有 36KB/文件硬上限，历史不能继续挤占当前 authority |
| D19 | 采用方案 A，独立插入 Task 8.5 | 先用 local-only TDD 补齐 active-state/monotonic-anchor 协议，最短且可独立 review，不提前接触真实 Authority |
| D20 | 三层权威分离：source eligibility ≠ authority-state release ≠ one-time permit | Task 9/12/13 分别承担源码资格、部署态 release、首次 Canary 执行权限；防止任一 PASS 被越级解释 |
| D21 | earliest seam 固定验证 current anchor；ledger reserve/start/commit/close 各自外部提交并推进 head | 初始/只读 anchor 不能覆盖 stale/rollback/Authority unavailable 或本地 state rollback |
| D22 | production Authority 只允许固定 concrete client；synthetic seam 私有且 production 拒绝其产物 | 防止 caller 通过 Protocol/fake/head 参数自证 authorization |
| D23 | local transition 必须先取得 Authority reserved head，再提交绑定 exact before+final after 的 candidate，最后发布预计算 bytes | 外部 head 成为 rollback-resistant state machine；Authority committed/local unpublished 只能 exact replay，不能重算 |
| D24 | prepare 在 final bytes 前持久保留唯一 next head；commit 只确认并推进该 head | 消除 current-head/self-digest fixed point，同时保留 pre-commit exact candidate 与 byte-identical recovery |
| D25 | proposed-after core 不含任何 Authority head；previous head 在 prepare 输入中只进入独立参数/durable tuple，随后进入 final candidate | 分离业务 after-core 与 Authority chain input，避免 core schema 自相矛盾并使 head-smuggling oracle 精确 |
| D26 | raw exact before bytes 是 core 外的 durable journal siblings；core 与 final candidate 只绑定其 exact SHA-256 digests | active before state 可含 Authority heads；digest-only core 保持递归 no-head，同时 recovery 仍可对 byte-identical before state fail closed |
| D27 | historical round0 launcher successor；已被 D33 controller 裁决撤销 | round1 review 证明 in-repo launcher 仍无法闭合 trust |
| D28 | historical round0 13-path descriptor closure | superseded by controller D33 |
| D29 | historical fix1 pre-package CLI digest branch | superseded by controller D33 |
| D30 | historical fix1 10+3 diff gate | superseded by D34 canonical 8+3 record |
| D31 | historical fix1 launcher descriptor identity | superseded by controller D33 |
| D32 | historical fix1 nonblocking leaf reader | superseded by controller D33 |
| D33 | Controller 撤销 D27–D32 的 in-repo launcher trust gate，改用 exact Git commit-tree raw-blob evidence | 同时移除 LD/exec/import/bootstrap 信任闭合问题，并缩小权威面 |
| D34 | closure 回到原 Task8.5 exact 11 owners；Task9 用 8 immutable + 3 canonical selector-change JSON | 只冻结 production owner blobs，允许已 review selector switch 且不依赖 diff presentation |
| D35 | Task10 detached clean clone 以第二实现逐 blob 复算；emitter 非单点信任 | 证据效力来自 Git object DB 与独立相等，不是 project helper 自证 |
| D36 | freeze commit 只冻结非自引用 records/digests；commit 后 ignored report 只定位，不是 authority | 同一 tracked commit 无法包含自身稳定 tree/commit identity |
| D37 | Task10 evidence commit 必须以 exact freeze commit 为 parent，并在 tracked binding 中正式绑定 parent tree 与三个 canonical digests | child 可稳定绑定 parent，且独立第二实现提供证据效力 |
| D38 | Task9 exact eight-field artifact 增加 Task8.6 reviewed baseline commit/tree，同时继续递归拒绝 Task9 own identity | baseline 是既有祖先对象，不形成自引用，并闭合 review provenance |
| D39 | Task10 child binding 显式携带从 parent artifact 提取并独立复验的 baseline commit/tree | evidence 同时证明 parent freeze 与 reviewed baseline provenance，且不含 child 自身 OID |
| D40 | `797a420` independent max docs review `PASS 0/0/0` 后只推进 Task8.6 local-only implementation | docs gate closure 不推导 Task9、Authority、socket、model 或其他 external authorization |
| D41 | Task8.6 historical mechanism baseline 固定为 `e8356e56` / `4ef908bf` / `sha256:0f8c…9572` | implementation fix commit、resolved tree 与独立逐 blob closure 重算相等；D44后对Task9 superseded |
| D42 | historical：Task8.6 final implementation review `PASS 0/0/0` 曾推进一次Task9 local-only attempt | implementation closure不推导external authority；该attempt由后续scope audit停止并回退 |
| D43 | Task8.7先在LIVE=e3下完成exact 18 production + 23 test downstream preparation | public source switch前必须让整条e4候选链、Authority recovery/handoff可运行且保留historical e3语义 |
| D44 | Task8.8从迁移后reviewed tree重建/review exact11 owner closure；e8356只保留历史 | adapter/transport迁移后旧baseline不能再证明Task9 immutable set |
| D45 | Task9只做六个public selectors/aliases与exact-one independent freeze test gate，且source switch为最后runtime/test edit | 把deep migration、freeze provenance和最终资格切换拆成顺序可审查阶段 |
| D46 | Task10 binding升级v2并从parent exact-eight artifact复验Task8.8 baseline | clean child evidence必须绑定新baseline与parent freeze，不能继承superseded provenance |
| D47 | 未提交失败attempt已回退；e4继续重stage，不创建e5 | 没有accepted freeze commit或external execution，不产生新generation identity |
| D48 | active orphan按ordinal逐个使用exact `recover_orphan_attempt` Authority transaction | singular transaction复用既有attempt binding并使每次head/counter推进可独立replay |
| D49 | Canary closed/finalized后只由`handoff_canary_to_screen`选择独立且仍unopened的Screen ledger/header | 两phase state不能改名跨用；Task15才open Screen；Authority head原子推进且local multi-file publish可恢复 |
| D50 | lock-first deny与released-control freshness分开测试 | locked时任何Authority/downstream effect为0；只有越过reviewed lock后才必须fresh production verify |
| D51 | Task13/15 source-none，仅执行Task8.7实现并经Task8.8/9冻结的接口 | live阶段不得发现缺口后修改runtime或制造e4内补丁 |
| D52 | handoff复用Task8.5 transaction grammar：head-free core→独立previous prepare→durable reserved→closed final candidate | 防止Authority head回流business core并限定previous/reserved唯一合法位置 |
| D53 | handoff四schema固定v1/v2 closed canonical字段，journal覆盖lock/Canary/Screen/header/state before/final | 使missing/extra/order/version、digest drift与每个partial publish prefix可机械fail closed |
| D54 | Task12从Task9 headers在same fixed root预置两个dormant/unopened ledger，再调用Task8.7 frozen publication | active-state v2把Canary转为selected/open且不改变Screen dormant/unopened bytes；Task13/15继续source-none |
| D55 | phase permit采用late binding：creation/release/handoff均null，sealed `reserve_first_e4_attempt`是唯一null→digest边 | Task12不能预知Task13/14 permit；同时避免ledger在用户授权/签发前携带执行能力 |
| D56 | first-reservation core/candidate/state/ledger/ordinal=1同digest并exact-once replay，之后永久immutable | 将permit签发、phase ledger identity和第一条reservation绑定到同一Authority head，阻断second/replayed permit |
| D57 | production call order固定为authorization signed record→live-boundary exact seal→coordinator opaque pass-through→ledger unique first owner | caller无法传digest/verifier/derived binding或以duck/subclass自证permit |
| D58 | 单一sealed reservation-owner closure独占private digest capability；first path consume once，bound path只读ledger digest；null只允许exact first-journal recovery | 分离首次authorization consumption与后续reservation，同时使crash replay不产生第二ordinal/consume |
| D59 | phase permit只由pinned CompletionAuthority closed issue/verify operations产生/验证；consume evidence是fixed final marker+journal+dir fsync，不是temp/`O_EXCL`存在 | 关闭caller signer/transport/key注入并让每个crash prefix从saved canonical bytes唯一恢复；marker不嵌candidate digest |
| D60 | 采用approved `H0→H1→H2`：Task14只做risk/issuance authorization；Task15先open，再签验/封H1 permit，再first reserve；postcommit恢复证明append history而非current==signed head | 消除pre-open permit必然stale与postcommit current-head矛盾，同时保留open和first-reserve两个可独立持久/review的Authority transaction |
| D61 | 用无fixed-point issue event锚定签发，并以fixed `verify_e4_first_reservation_history`从Authority-owned audit/execution ledger返回closed proof | signed body→event→envelope→first-reserve→proof单向依赖；local recovery只提交saved canonical bytes，不能自带history/head/verifier或把proof写回受证明artifact |
| D62 | first-reservation唯一跨artifact身份是prepare前fsync的closed head-free intent digest | 所有输入在prepare前已知；core只携intent digest，candidate/marker/state/ledger/proof再向前绑定core/previous/reserved，消除自引用 |
| D63 | first-reservation Authority commit在serialized lock内重建permit并以内部UTC clock决定有效性 | validity必须在execution-head advance的linearization point成立；commit event保存`committed_at_utc`，history proof因此可在后续expiry后安全恢复 |
| D64 | first-reservation owner、intent、commit event与Authority transition统一使用exact `reserve_first_e4_attempt`；generic `reserve_attempt`只服务已绑定permit/event的后续bound reservations | 让ordinal=1专用commit-time validity与history-proof branch不可被通用transition alias绕过或误实现 |
| D65 | 用户书面批准`903deff` design后，active plan按writing-plans改为逐Task exact files/interfaces、RED/run/minimal GREEN/verify/commit；plan review不授权runtime | 把closed protocol转成可审查执行序列，同时保持Task8.7/8.8/9及external gates分离 |
| D66 | 接受`6051bfb` review `0/4/3`并仅做exact-five docs fix；Task9冻结fresh schedule/headers，first-reserve保持单向DAG，Task8.8恢复literal owner order，Authority issue复用单一crash-safe append TCB | 关闭H1–H4/M1–M3且不扩大runtime/external authority |
| D67 | `eaf84d4` final plan review Spec/Quality PASS、`0/0/0`后仅授权Task8.7 local-only implementation | plan authority不推导Task8.8/9或任何external/Authority/model权限 |
| D68 | 用户接受Task8.7 through `8a125c1` final evidence并豁免额外Task8.7 review；Task8.8 local-only authorized | 避免重复审查阻断refreeze；不推导Task9或external权限 |
| D69 | Task8.8 artifact只保存exact六字段、literal 11-owner closure与literal-order 8/3 projection；自身Git identity只进ignored report | 避免freeze self-reference；Task9只能在独立`0/0/0`后使用reviewed Task8.8 commit/tree作为parent input |
| D70 | Task8.8 `d6194a0`关闭`0/2/0`，rereview/controller PASS | effective `0/0/0`；仅授权Task9 local |

## Current Blockers

- Task 1 已完成 global lock、ledger、per-trial evidence 与 dormant Receipt v3，并由隔离 max reviewer 判定 `PASS`（Critical 0 / High 0 / Medium 0）。
- Task 8 cross-layer mutation matrix 及 fix round 已由独立 max review 收口（Critical/High/Medium=`0/0/0`）。
- 首轮独立 Task 9 前置审查 FAIL（Critical/High/Medium=`1/2/1`）已确认 dormant/null-anchor 冲突；方案 A 已写入。
- 方案 A 首版 docs 独立 review FAIL（Critical/High/Medium=`2/1/2`）：caller-injectable Authority 与静态 anchor
  check 不闭合，Task 8.5 owner/Task 9 scope/traceability/stale scan 不完整；本 round1 docs fix 已按上述 closed
  production boundary 与 external transition transaction 修订。
- round1 docs rereview FAIL（Critical/High/Medium=`0/1/0`）：next head 在 commit 后才返回却被要求进入 commit 前
  final bytes/self digest；round2 已改为 core→durable prepare reservation→final bytes→commit same head。
- round2 docs rereview FAIL（Critical/High/Medium=`0/0/1`）：head-free core 仍列 expected previous head；round3 已将
  previous head 移为 prepare 独立参数并闭合 prepare tuple/final candidate。
- round3 docs rereview FAIL（Critical/High/Medium=`0/0/1`）：active raw before bytes 自带 previous/current heads 却
  仍被放入 recursively no-head core；round4 改为 raw sibling + digest-only core，并经独立 max rereview `PASS 0/0/0` 收口。
- Task 8.5 已实施至 fix5 `afa9f3b`；最终 review 保留 2 High（nested global constant、pre-parse sitecustomize），
  fix-loop breaker 已关闭，旧 reflection/bootstrap 不能成为 Task 9 gate。
- Task 8.6 implementation commit `7b1c335` 与 fix `e8356e56` 已由 final independent max review `PASS 0/0/0`
  收口；Task8.6 complete/reviewed。scope audit使其baseline对Task9成为historical/superseded；Task9旧授权已停在
  reverted uncommitted attempt。Task8.7/8.8已complete；Task9 local-only authorized/in progress。e3/e4 authority lock 仍 closed，
  真实 Authority release 只允许在未来 Task12。
- Task 8.6 docs round1 verdict FAIL `1/1/2` 已由 controller 以架构简化处置：删除 launcher/API gate，
  采用 11-owner commit-tree closure、8+3 canonical selector record 与 Task10 independent recompute。
- Task 8.6 docs round2 verdict FAIL `1/0/1`：Task9 tracked artifact 自绑定 own tree/commit，且 root clauses stale。
  Fix round3 已拆成 non-self-referential freeze、ignored handoff 与 parent-bound evidence commit，并删除旧 launcher 条款。
- Task 8.6 docs round3 verdict FAIL `0/1/0`：artifact 未绑定 reviewed baseline provenance。Fix round4 改为 exact
  eight fields，并要求 Task9/Task10 分别复验 review target、commit/tree 与 closure/tree。
- Task 8.6 docs round4 commit `797a420` independent max verdict PASS `0/0/0`；docs complete/reviewed，未发现
  unresolved Critical/High/Medium。
- Task 8.6 implementation `7b1c335`、fix `e8356e56` final independent max verdict PASS `0/0/0`；historical
  baseline commit/tree/closure 已独立重算闭合，但Task8.8必须在downstream migration后生成新的Task9 authority。
- Failed Task9 tree `5d81eb5c...` never became a commit；focused audit 145 GREEN but full suite reported
  44 failures + 158 errors，相关patch已apply_patch回退。无accepted freeze或external execution，因此保持e4 identity。
- Task8.7 plan commit `315b712` independent review正式FAIL `0/3/1`；H1–H3/M1分别由exact18/23 scope、
  `recover_orphan_attempt`、`handoff_canary_to_screen`、lock-first/released-control fresh verifier与Task8.8-only
  baseline wording修订。Fresh docs review未`0/0/0`前Task8.7 runtime不得开始。
- Task8.7 plan-fix commit `62b47a7` review FAIL `0/2/0`：handoff core错误包含previous且schemas/artifact publication
  未closed；round2改为head-free core、独立previous/durable reserved、四closed schemas与same-root dual-ledger
  Task12 publication。Fresh round2 review未`0/0/0`前runtime仍blocked。
- Task8.7 plan-fix round2 commit `e39a0e2` review FAIL `0/1/0`：permit lifecycle仍要求creation-time non-null，
  与Task12先建双ledger、Task13/14后签permit冲突。Round3固定null-empty边界与first-reservation atomic binding；
  fresh round3 review未`0/0/0`前runtime仍blocked。
- Task8.7 plan-fix round3 commit `a26ed4c` review FAIL `0/1/0`：first reserve仍接受caller-supplied digest，
  未把sealed permit验证/消费与唯一ledger owner闭合，且null/no-journal与crash recovery例外冲突。
  Round4固定exact `E4PhasePermit`、unique first owner/private capability/bound steady owner与exact journal recovery；
  fresh round4 review未`0/0/0`前runtime仍blocked。
- Task8.7 plan-fix round4 commit `83fe20b` review FAIL `0/1/0`：permit record/signer/verifier/transport与durable
  consumption artifact仍未closed。Final round5固定canonical body/envelope/signature domain、dedicated pinned Authority
  operations、three-slot readonly snapshot、saved envelope、journal/marker schemas与每个create/write/fsync/link/dirfsync
  prefix recovery；commit `1eaa4f6` 已写入，但其Task14 pre-open permit顺序由F147取代。
- Task8.8 final `d6194a0` exact11 closure：initial `0/2/0`后两项ADDRESSED/no-new-breakage；controller frozen32(skip1)/independent1/full801(skip2)/security47/scope/identity PASS，LIVE=e3；Task9 local-only，external blocked。
- push、host/Home、Authority、Canary、Screen admission/permit、Screen40 均未授权、未执行。
- Provider backend/epoch unavailable；只能设计 short-lived operator risk acceptance，不支持 freshness/identity claim。
- Formal execution、M1/M2、DEP、probation、WorkBuddyBench/Evolver、production 全部 blocked。
- 未提供真实业务项目路径；未来 Screen shadow 不能称为真实业务生产试点。

## Reboot Facts

- Active task：`20260809-stage-d-e4-screen-shadow`
- Current phase：Task8.8 complete/reviewed；Task9 local-only authorized/in progress。
- Current candidate：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`，仅书面 candidate。
- Current authority：`Task8.8-complete-reviewed / Task9-local-only-authorized / Task10-external-blocked`。
- Next safe action：按active plan实施Task9 exact six-selector switch、schedule/headers与exact-eight freeze并独立review。

## Historical provenance

- 完整旧 `task_plan.md`、`findings.md`、`progress.md` 机械归档于
  `docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`。
- Archive base：`4cdefb915d263e2d072b6a87d653253da8c167d4`。
- Archive authority：`historical-only / non-current / non-authorizing`。
- GHB R1–R6、F1–F109、E1–E5、D1–D14、历史 reviews/validation/ledger/handoff 均在归档 payload 与 base
  Git blobs 中逐字节保留；本文件不重新解释其时点结论。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| Stage-D e4 Screen shadow contract | defer | updates | deferred | reviewed e4 design and implementation plan | independent-plan-review | after separately authorized implementation evidence | `progress.md` Final Evidence Ledger | plan findings are not stable starter/global knowledge；owner: main Codex |
