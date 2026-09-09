# Findings

## Context

- 项目/模块：`codex-workflow` / Harness Assurance Stage-D
- Active task id：`20260809-stage-d-e4-screen-shadow`
- 当前状态：e2 terminal；e3 historical-only/locked；Task9与Task10 local evidence均review PASS
- Authority：Task10 local complete-reviewed；仅eligible-to-request-push；Task11–15/external/model blocked/0；`LIVE=e4`、authority execution locked
- Task 0 independent rereview round 2：`PASS`（Critical 0 / High 0 / Medium 0）
- 当前权威事实仅来自根三文件；历史归档不是 current authority。

## Current Findings

| id | finding | severity | disposition | evidence / required closure |
|---|---|---|---|---|
| F110 | ledger 将 attempt 数量直接作为模型调用 cap，会错误禁止合法 pre-invocation replacement，也不能精确证明 counted-call 上限 | S1 | closed / Task 1 independent max review PASS | `attempt_record_count` 与 `conservative_model_call_count` 已分离；Screen<=40、Generation<=41、per-slot attempt/replacement 和 crash recovery 均有机械负例 |
| F111 | 只把 e4 dormant API 标成 locked 不能阻止旧 e3 public path 在 Task 1–8 被调用 | S1 | closed / Task 1 independent max review PASS | packet issuer/public coordinator/live boundary 共享 earliest global lock；e3/e4 在 permit/ledger/Adapter/Popen 前拒绝；e3 永久 locked |
| F112 | Task 9 若在 final source switch 前重算摘要，最后源码编辑会使 source/runtime/materials/readiness/manifest/Test Receipt 立即 stale | S1 | closed / Task9+10 | switch为最后runtime/test edit；Task9 post-tree与Task10 detached raw/receipt均从`25d0b3d`重算 |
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
| F135 | historical parsers通过LIVE解释generation会破坏e3 binding | S1 | reopened / Task8.7R | Task9 exact-nine `180 / 2F+23E` 证明public Auth Route consumers仍把historical e3 fixture送入current e4 validator；必须让explicit e3 v1/v2独立于mutable/current aliases |
| F136 | 旧Task9禁止修改`test_frozen_inputs.py`却调用尚不存在的freeze test methods，无法形成真实RED gate | S1 | plan fix in progress | Task9在final selector edit前可选择修改该module或新增独立freeze module，exact one choice，并先证明RED |
| F137 | 失败Task9 attempt仅有uncommitted tree；focused 145 green但full suite为44 failures+158 errors，不能形成freeze baseline | S0 | reverted / no accepted implementation | apply_patch已回退，未提交；e4可按Task8.7/8.8重新stage，无需虚构e5 |
| F138 | active `recover_orphan_attempts()`调用无Authority transition kind，release后会退化为local-only mutation且不可证明exact-once replay | S1 | docs fix round1 | Task8.7纳入ledger/deployment/service三owner，按ordinal逐个`recover_orphan_attempt` transaction，绑定attempt/recovery epoch并闭合crash/replay |
| F139 | Canary和Screen虽有phase namespace，却缺closed Canary→new Screen ledger/header的Authority原子handoff，单phase active state会被跨用 | S1 | docs fix round1；strengthened round2 | fixed handoff选择独立但仍unopened的Screen；round2以head-free core、closed candidate/state/record及partial replay闭合 |
| F140 | Task8.7 post-lock oracle一概要求Authority spy=0，未证明released control下三个earliest entry和每个active ledger transition fresh验证current head | S1 | docs fix round1 | locked path先拒绝且spy=0；reviewed-release control必须调用fixed production verifier，open/reserve/start/commit/recover/close/handoff逐次核对Authority/lock/selected ledger同head |
| F141 | Task8.6段仍把historical baseline写成Task9 baseline来源 | S2 | closed in docs fix round1 | M1措辞改为historical/superseded-for-Task9；Task9只接受exact reviewed Task8.8 baseline |
| F142 | handoff core误含previous head且reserved落点不明 | S1 | docs fix round2 | previous仅prepare参数；reserved仅prepare/final candidate；core head-free |
| F143 | handoff/active-state schema与partial publish未闭合 | S1 | docs fix round2 | closed canonical schemas、before/final digests及byte-identical prefix replay |
| F144 | creation-time permit与Task12 null双ledger冲突 | S1 | docs fix round3 | empty ledger permit null；first reserve原子late-bind并永久immutable |
| F145 | caller permit digest可绕过sealed验证/消费 | S1 | docs fix round4 | exact `E4PhasePermit`、unique first owner、private capability与closed recovery |
| F146 | signed permit及durable consume lifecycle未冻结 | S1 | final docs fix round5 | closed envelope/domain、pinned Authority ops、readonly permit、no-replace marker recovery |
| F147 | pre-open H0 permit在open到H1后必然stale | S1 | design closed/user-approved | Task15 H0→H1后issue，再first reserve H1→H2；postcommit查Authority history |
| F148 | permit缺持久issue-event anchor | S1 | closed in written-spec fix round1 | append issue event、signature绑定event digest、fixed read-only history proof |
| F149 | post-prepare digest反写core形成循环 | S1 | design closed/user-approved | head-free intent→core→prepare→candidate→commit→proof单向DAG |
| F150 | commit linearization point未重验permit window | S1 | design closed/user-approved | Authority内部UTC在serialized commit重建并验证window；event/proof绑定时间 |
| F151 | ordinal=1误用generic transition | S2 | design fixed `903deff` / approved | first专用`reserve_first_e4_attempt`；generic仅后续bound reservation |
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
| F164 | Task9 exact scope漏列两条LIVE=e3 oracle，切换后必然破坏full discovery与security47 | S1 | superseded by F168 | 两条oracle确属症状，但`180 / 2F+23E`与runtime-scope `FAIL 1/2/1`证明two-test-only修复不足，不能授权Task9 |
| F165 | active spec status与Task9 ignored report名仍停在旧plan round1 | S2 | docs-only plan fix / exact review pending | status/§11同步至Task8.8 complete与Task9 paused；报告名统一为`task-9-report.md`；不改变设计合同 |
| F166 | `7eef999` root review-only boundary含implementation token，started reviewer又缺valid packet/main disposition | S1 | historical / superseded by recovery | 旧scope-base reviewer-contract问题保留事实；Task9 scope-base本身已被F168 recovery chain取代，不再修补为runtime authority |
| F167 | ignored prerequisite report错误宣称full self-check PASS | S2 | corrected | 保留真实通过的scope/object/Task8.8 gates；明确full wrapper因F166 exit1并取代旧PASS claim |
| F168 | Task9公开Auth Route current/historical调用图未分流，错误传播远超两条LIVE oracle | S0 | historical closure superseded by F173 | old implementation/review remains truthful but non-authorizing for recovery/future Task9 |
| F169 | exact-six gate强迫已满足invariant的`frozen_inputs.py`产生无意义diff，且混用artifact/changed-path base | S1 | closed in reviewed scope plan | emitter==raw oracle，digest `sha256:7b44e963d63e9d132cd659476ece5e80ae5d57b274947957a3d039e6523b916f`；default exact5，仅post-artifact named production RED才conditional exact6 |
| F170 | `a28d7eb` endpoint gate无法拒绝中间runtime change+revert或merge/side branch | S1 | closed / fix1 fresh PASS `0/0/0` | `29aed14`增加ancestor、non-empty linear ancestry、exact parent/previous、per-commit nonempty docs subset及final equality；actual `9e552→4a8c→a28d→29aed` PASS |
| F171 | Task8.8必须重放RED且不得误入conditional6 | S1 | closed / replacement review PASS `0/0/0` | exact `bc6689c`/`dcd81def`；RED 32/2F/skip1→GREEN32/skip1；artifact `sha256:7b44…916f`，production zero diff |
| F172 | Task9 runtime前必须建立不替换Task8.8 evidence identity的fresh docs-only scope base | S1 | historical scope-base completed then superseded by F173 | `83bedc4`/`7ab3b914`满足当时docs boundary，但fresh selector probe证明其不能授权future Task9 |
| F173 | Public e3/e4 signatures/schema及mutable callers不兼容；first reopened plan又依赖旧identity、Auth Route映射含糊且scope oracle仍误用exact41 equality | S0/S1 | closed-reviewed `f67e6ef` / `29bd758` | fresh no-context Spec/Quality PASS `0/0/0`；exact six signatures/Auth Route exact five and 11/18、15/23 named-RED implementation evidence reviewed；`LIVE=e3` |
| F174 | Task8.8 rebuild需要一个不替代raw evidence identity的exact direct-parent docs scope base | S1 | closed-reviewed `2b627061` / `9fcb07f` | exact parent `f67e6ef`、root3 only；fresh Spec/Plan PASS `0/0/0`显式授权default5/conditional6 local rebuild |
| F175 | 旧artifact冻结`9e552f6`且不能证明current reviewed `f67e6ef` owner bytes | S1 | closed in current candidate / review pending | RED 32/2F/skip1 only old artifact；independent raw oracle与emitter相等；new digest `sha256:35d4…4571`；named PASS故default5、production zero diff |
| F176 | Task9旧scope oracle要求exact-six，但v3 scope base仅root3 | S1 | closed historical `50cde356` | exact-four linear docs oracle已reviewed；后被F177证明其runtime authority失效 |
| F177 | Task9 Transport real V3链缺sealed packet、pre-mark receipt/commit与exact ordinal闭合 | S0/S1 | closed / `923efcc` review PASS `0/0/0` | deep-freeze permit、early zero-receipt false/false commit、ordinal=1及fresh full837闭合 |
| F178 | Task9 paired generation oracle漂移；首审又发现generator import修改`sys.path` | S2 | closed by two pre-switch restarts | 加隔离导入负测并延迟project imports；最终RED `269/10F+4E`，GREEN269、full845(skip2)、security50 |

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
| D34 | closure保持exact 11 owners；final Task9用7 immutable + 4 canonical selector-change JSON | Transport成为第4 selector；closure仍只绑定production owner blobs且不依赖diff presentation |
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
| D45 | Task9只做七个public selectors/aliases与exact-one independent freeze test gate，且source switch为最后runtime/test edit | Transport deep migration必须在Task8.7R-T完成，Task9仅切public alias |
| D46 | Task10 binding升级v2并从parent exact-eight artifact复验Task8.8 baseline | clean child evidence必须绑定新baseline与parent freeze，不能继承superseded provenance |
| D47 | 未提交失败attempt已回退；e4继续重stage，不创建e5 | 没有accepted freeze commit或external execution，不产生新generation identity |
| D48 | active orphan按ordinal逐个使用exact `recover_orphan_attempt` Authority transaction | singular transaction复用既有attempt binding并使每次head/counter推进可独立replay |
| D49 | Canary closed/finalized后只由`handoff_canary_to_screen`选择独立且仍unopened的Screen ledger/header | 两phase state不能改名跨用；Task15才open Screen；Authority head原子推进且local multi-file publish可恢复 |
| D50 | lock-first deny与released-control freshness分开测试 | locked时任何Authority/downstream effect为0；只有越过reviewed lock后才必须fresh production verify |
| D51 | Task13/15 source-none以Task8.7R-T real V3 runner通过review并经final Task8.8/Task9/10冻结为前提 | live阶段不得发现缺口后改runtime或用fake V3包装 |
| D52 | handoff复用Task8.5 transaction grammar：head-free core→独立previous prepare→durable reserved→closed final candidate | 防止Authority head回流business core并限定previous/reserved唯一合法位置 |
| D53 | handoff四schema固定v1/v2 closed canonical字段，journal覆盖lock/Canary/Screen/header/state before/final | 使missing/extra/order/version、digest drift与每个partial publish prefix可机械fail closed |
| D54 | Task12从Task9 headers在same fixed root预置两个dormant/unopened ledger，再调用Task8.7R frozen publication | active-state v2把Canary转为selected/open且不改变Screen dormant/unopened bytes；Task13/15继续source-none |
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
| D69 | Task8.8 artifact只保存exact六字段、literal 11-owner closure与literal-order 7/4 projection；自身Git identity只进ignored report | 避免freeze self-reference；Task9只使用fresh reviewed final baseline |
| D70 | Historical Task8.8 identities/reviews remain truthful but non-authorizing | 不得授权recovery/future Task9或填充future baseline参数 |
| D71 | Future Task8.8 raw evidence identity与docs-only scope base架构分离且全部参数化 | raw source只接受future independently reviewed reopened Task8.7R commit/tree；docs successor只能作future direct parent/diff base |
| D72 | 采用Task8.7R-T→final Task8.8→one Task9 scope-base→Task9 scratch链 | bounded Transport closure保持LIVE=e3；final baseline改7+4；Task10 direct-parent语义不变 |
| D73 | Historical plan review曾只授权old Task8.7R local-only TDD | old target/package/PASS remains non-authorizing after F173 |
| D74 | Historical Task8.7R implementation review曾推进replacement Task8.8 scope evaluation | old implementation/tree/PASS remains truthful but non-authorizing |
| D75 | Task8.8分离raw evidence base与future reviewed docs-only scope base；default exact5，独立production RED才exact6 | `TASK8_7R_REVIEWED_*`只产artifact；`TASK8_8_SCOPE_BASE_*`是clean HEAD/direct parent；禁止manufactured production diff |
| D76 | scope-base docs chain同时验证每个commit和endpoint | net zero diff不能发现中间受保护字节change+revert；线性逐commitgate拒绝merge/side-branch与任何非docs step |
| D77 | `29aed14` review只授权mechanical scope-base successor，不直接启动实施 | successor必须parent=`29aed14`/root3-only；OID/tree只写ignored brief/report，tracked artifact不含identity；其fresh `0/0/0`后才启动default5/conditional6 |
| D78 | Historical `27542932` review曾选择old Task8.8 default exact-five | historical artifact/raw identity no longer authorizes recovery |
| D79 | Historical replacement Task8.8曾建立docs-only Task9 scope base | all involved identities are historical/non-authorizing；future chain must use future independently reviewed parameters |
| D80 | Historical `9a88e81`/`fc7e902` plan review只曾授权reopened Task8.7R local-only TDD | 该授权已由完成并reviewed的implementation successor消费，不单独授权Task8.8/9/10+或external/model action |
| D81 | 接受exact `f67e6effc18b186466cff02e279a14bed09aeaa8` / `29bd75868f30f361584d9e186d8f30e3a5518ffe` Task8.7R implementation为complete-reviewed `0/0/0` | 该identity是唯一future Task8.8 raw Git-object source；旧Task8.7R/Task8.8/Task9-scope identities继续historical/non-authorizing |
| D82 | 接受exact `2b627061`/`9fcb07f` scope base fresh Spec/Plan PASS `0/0/0` | 只授权Task8.8 default5/conditional6 local rebuild，不替代raw evidence identity |
| D83 | Historical Task8.8 `d3081a8`/`86a180e` review PASS `0/0/0` | closure `sha256:35d4…4571`真实但因F177 non-authorizing |
| D84 | Historical Task9 scope base `50cde356`闭合linear exact4 docs oracle | F177使其仅保留provenance，不授权runtime |
| D85 | explicit e3/v2 runner + sealed e4/v3 runner；public alias Task9前e3、第七selector切e4 | e4内部验证packet→permit、绑定reserved ledger digest；adapter final-pre-Popen mark；report/transport绑定committed digest；禁二次reserve/caller digest/dispatcher/fake result |
| D86 | 接受Task8.7R-T final `923efcc`/`3170af6` fresh Spec/Quality PASS `0/0/0` | 作为final Task8.8唯一raw Git-object source；旧`f67e6ef`与failed-review `99dd1f2`均必须拒绝 |
| D87 | 接受scope base `1d1c850`/`9cf6172` fresh Spec/Plan PASS `0/0/0` | 只授权final Task8.8 exact-six local freeze；Task9仍等待artifact exact-commit review |
| D88 | 接受final Task8.8 `a403161`/`dee41ec` fresh Spec/Quality PASS `0/0/0` | closure `sha256:870ab8…cc63b`、7+4；只授权Task9 exact-four docs scope-base准备，runtime仍blocked |
| D89 | 接受Task9 `25d0b3d`及Task10 `c92f701` fresh reviews `0/0/0`、`0/0` | binding `sha256:4afa3e…d852`、receipt845/842/3；仅eligible-to-request-push，push与Task11–15仍blocked |

## Current Blockers

- Historical Task8.8/Task9 identities与invalid patches只作diagnostic，never input/seed/authority。
- Task10 evidence/review complete；Task11–15留待下一期单独外部授权。
- push、host/Home、Authority、Canary/Screen、Provider/API/model、Formal、M1/M2、DEP、probation/production与真实业务项目验证均blocked/0。

## Reboot Facts

- Active task：`20260809-stage-d-e4-screen-shadow`
- Current phase：Task10 clean-source evidence complete-reviewed / local closeout。
- Current candidate：`ghb-stage-d-g10-gpt-5p6-sol-high-e4`，source-qualified candidate，authority execution locked。
- Current authority：`Task10-local-reviewed / push-not-authorized / Task11–15-external blocked / model-calls-0`。
- Next safe action：本地STOP；下一期先请求单独push/外部授权。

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

## 日常 Starter 审查修复（2026-09-09）

已复核全局审查 S1–S5 和普通 review 误路由，定位安装器、审计和 Hooks 诊断合同。PR #2 仍未合并，按本次 [修复计划](docs/plans/2026-09-09-workflow-audit-repairs.md) 定向修复，避免引入无关默认配置变更。


### 本次维护的确认结论

回归证实原问题来自 dry-run 分支、项目知识分类、安装合同、解析路径与 TOML 类型判断不一致。复核发现的备份子目录链接和 Windows Git 路径问题已补齐；source-only 回归由源仓自检负责。论文结果支持按任务取用必要指导，不能由更多规则或 agent 推导更高正确率；详见本次研究报告。

追加校验采用完整 base 与故意缺失一个必要文件作为正反例，检查去除误报后是否仍能识别真实故障；普通/显式角色审查作为流程简化的配套对照。预期不是模型正确率或账单改善，结论以本次实际 CLI 输出为准。

实际三次重复均显示：正常安装误报 85→0；真实缺失时报告 86→1，拒绝检查保留。普通审查 G16 误选消失，显式审查仍保留。两版都存在源码根登记占位元数据 warn，修复版并非零警告。见 [正反例效果报告](docs/research/2026-09-09-workflow-positive-negative-report.md)。
