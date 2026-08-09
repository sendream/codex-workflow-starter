# Progress

## Current Status

- Active task id：`20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`in_progress`
- Current phase：Task 8.6 docs round4 commit `797a420` independent max review PASS Critical/High/Medium=`0/0/0`；local-only implementation authorized/in progress；Task 9 blocked
- Task 8 independent max review：`PASS`（Critical 0 / High 0 / Medium 0）
- Risk/impact：`high / external-system`
- Authorization：`planning-authorized=true / task8.6-local-implementation-authorized=true / task9-authorized=false / external-actions-gate-blocked`
- Runtime/starter/benchmark/evidence JSON changes：none
- Provider/model calls：0
- Next Action：严格按 active plan 实施 Task 8.6 local-only source closure，完成 focused/full tests 与 independent implementation review `PASS 0/0/0`；Provider/model calls、外部/Authority/socket/host actions 保持 0

## Round 2 fix state

- H1：ledger 设计已分离 attempt records 与 conservative model calls；40 slots 不变，每 slot 最多
  2 attempts/1 replacement，Screen counted calls<=40，Generation counted calls<=41。
- H2：Task 1 先建立 global external-execution lock，在三个 earliest entry 同时拒绝 e3/e4；Task 9 仅切 source eligibility，Task 12 才改变 deployed authority state。
- H3：Task 9 source eligibility switch 是最后一次源码编辑；全部派生摘要从 post-switch tree 重算，fixture 在 runtime closure 外。
- H4：旧根状态按 base commit 原文归档；当前根三仅保留 current authority，目标各<36KB 且 snapshot complete。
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

## Current gate state

- e1/e2：历史 terminal failure，不重试、不复用。
- e3：`superseded-before-live / historical-parse-only / permanently-execution-locked`。
- e4：Task 0 design/plan review PASS；Task 1–8 implementation/review PASS；Task 8.5 fix5 digest gate blocked；Task 8.6
  docs round4 `797a420` reviewed `PASS 0/0/0`；local-only implementation authorized/in progress；freeze/source review 未建立。
- Task 8.6：docs complete；local-only implementation authorized。implementation review 必须 `PASS 0/0/0`；
  Task 9–15 仍由顺序前置和 review gate 阻塞。
- Formal：pure validators only；execution hard deny。
- M1/M2/DEP/probation/production：全部 blocked。
- 本轮最远未来终点：1 Canary + 40 Screen shadow + independent review 后 STOP；不是生产试点。

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| Current operation | Task 8.6 local-only source-closure implementation in progress |
| External execution boundary | external-live-blocked |
| Write authorization | task |
| Authorization source | controller authorization after independent max review of `797a420` returned `PASS 0/0/0` |
| Allowed write scope | exact Task 8.6 implementation paths/tests named by active plan plus ignored implementation report；this transition commit only root three + ignored plan report |
| Prohibited actions | Task9 runtime/switch, active design/plan, other runtime/tests, starter/benchmark/evidence JSON, push, host/Home, deploy, Authority/socket, active-state release, live permit issuance/consumption, Provider/API/model call, Canary, Screen/Formal execution, M1/M2/DEP/probation/production |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

这里的 validator enum `implementation-authorized / implement-authorized` 只授权 active plan 中的 Task 8.6
local-only implementation；不授权 Task9、launcher、外部动作或其他文件。

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | independent max Task 8.6 docs round4 review against `797a420` completed |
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
| Review focus | exact 11-owner closure、eight-field baseline provenance、Task9 own-identity rejection、Task10 revalidation |
| Secret handling | not-needed |
| Verdict | PASS（Critical 0 / High 0 / Medium 0） |
| Disposition | Task 8.6 docs complete/reviewed；local-only implementation authorized/in progress；Task9/external remain blocked |
| Fallback | implementation review non-`0/0/0` keeps Task 9 blocked；external execution stays locked |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| independent Task 8.6 docs reviewer round4 | assessment-only | controller-supplied verdict against `797a420` | exact commit-tree closure and reviewed baseline provenance | PASS `0/0/0` | accepted | implementation evidence/review absent；Task9/external remain blocked；main Codex records local-only implementation authorization |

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
| e4-authority-source-closure | S-e4-authority-source-closure | permission-deny | DOCS PASS / IMPLEMENTATION IN PROGRESS | independent max C/H/M=`0/0/0` at `797a420`；implementation evidence absent | BLOCKED | `797a420` plus current root authorization state | local-only implementation authorized；implementation review `0/0/0` before Task 9 |
| e4-screen-shadow | S-e4-screen-shadow | boundary | NOT RUN | no runtime/freeze/external evidence | BLOCKED | not produced | future maximum then STOP |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | DENY BY DESIGN | later phases out of round | BLOCKED | current e4 design/root state | no later-phase inference |

## Validation

- Required before commit：root byte counts `<36000` each；snapshot `source_status=complete` with task/lifecycle/risk/
  impact exact；traceability `16/16/16`；active-task state validator PASS；archive base blobs reproduce recorded bytes/SHA-256；
  one full repository self-check；diffcheck and forbidden-scope zero diff。
- Validation and Task 1 review prove only the local dormant execution-state boundary。它不建立 external 或 production PASS。

## Handoff

- Current artifacts：Task 8.6 reviewed design/plan at `797a420`、compact root state、historical root archive、ignored Task 8.6 plan report。
- Current authority：Task 8.6 local-only implementation authorized/in progress；Task 9 and external/live actions remain blocked。
- Historical archive：`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`，base=`4cdefb9`，
  historical-only/non-current/non-authorizing。
- Next transition：完成 Task 8.6 local-only implementation、测试与 independent review；review `PASS 0/0/0` 后才可请求进入 Task 9。
