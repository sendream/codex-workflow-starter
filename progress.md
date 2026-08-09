# Progress

## Current Status

- Active task id：`20260809-stage-d-e4-screen-shadow`
- Lifecycle state：`implementation-in-progress`
- Current phase：Task 8 implementation/review complete；Task 9 prerequisite docs fix round4 independent rereview `PASS 0/0/0`；Task 8.5 local-only TDD authorized/in progress
- Task 8 independent max review：`PASS`（Critical 0 / High 0 / Medium 0）
- Risk/impact：`high / external-system`
- Authorization：`implementation-authorized=true / external-actions-gate-blocked`
- Runtime/starter/benchmark/evidence JSON changes：none
- Provider/model calls：0
- Next Action：执行 Task 8.5 local-only anchor protocol TDD；Provider/model calls、外部/Authority/socket/host actions 保持 0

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
  Task 9 仅保留 source selector owners，且必须对 Task 8.5 protocol closure zero diff/API digest。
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

## Current gate state

- e1/e2：历史 terminal failure，不重试、不复用。
- e3：`superseded-before-live / historical-parse-only / permanently-execution-locked`。
- e4：Task 0 design/plan review PASS；Task 1–8 implementation/review PASS；Task 9 prerequisite docs fix round4 independent max rereview PASS；Task 8.5 local-only TDD authorized/in progress；freeze/source review 未建立。
- Task 8.5：依据用户总授权进入 local-only TDD；本状态切换提交尚无 runtime/test 变更，完成后仍须独立 max review `PASS 0/0/0`；Task 9–15 仍由顺序前置和独立 review gate 阻塞。
- Formal：pure validators only；execution hard deny。
- M1/M2/DEP/probation/production：全部 blocked。
- 本轮最远未来终点：1 Canary + 40 Screen shadow + independent review 后 STOP；不是生产试点。

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| Current operation | docs-only authorization transition into Task 8.5 local-only anchor protocol TDD |
| External execution boundary | external-live-blocked |
| Write authorization | task |
| Authorization source | current user goal plus Task 9 prerequisite docs fix round4 independent max rereview PASS 0/0/0 |
| Allowed write scope | root three、ignored SDD progress and existing docs-fix report only |
| Prohibited actions | runtime/tests/starter/benchmark/evidence JSON, push, host/Home, deploy, Authority, active-state release, live permit issuance/consumption, Provider/API/model call, Canary, Screen/Formal execution, M1/M2/DEP/probation/production |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Isolated Reviewer

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | fresh independent max docs rereview completed against Task 9 prerequisite round4 commit `3eccd82` |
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
| Review focus | round4 raw-before journal siblings, digest-only recursively head-free core, recovery and traceability closure |
| Secret handling | not-needed |
| Verdict | PASS（Critical 0 / High 0 / Medium 0） |
| Disposition | Task 9 prerequisite docs fix complete / Task 8.5 local-only TDD authorized in progress |
| Fallback | Task 8.5 implementation/review must fail closed；external execution stays locked |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| independent docs round4 reviewer | assessment-only | controller-supplied review result | raw-before sibling/core digest binding, recursive head exclusion, recovery and 15/15/15 traceability | PASS（Critical 0 / High 0 / Medium 0） | accepted | main Codex authorizes Task 8.5 local-only TDD；external/Authority/socket/host/model execution remains denied |

## Historical review summary

- Round 0 commit `c8f9098668a9957b168533649b54d677d74806de`：FAIL（High 5 / Medium 3）。
- Fix round 1 commit `4cdefb915d263e2d072b6a87d653253da8c167d4`：subsequent scoped review FAIL（High 4）。
- Fix round 2 commit `976bd47dea2dad3756b856db5822ddaa12ba88d2`：independent rereview PASS（Critical 0 / High 0 / Medium 0）。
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
| e4-authority-anchor-protocol | S-e4-authority-anchor | permission-deny | AUTHORIZED / NOT RUN | Task 8.5 runtime/review absent at authorization commit | BLOCKED | not produced | task is in progress；acceptance remains blocked until implementation and independent max review Critical/High/Medium=`0/0/0` |
| e4-screen-shadow | S-e4-screen-shadow | boundary | NOT RUN | no runtime/freeze/external evidence | BLOCKED | not produced | future maximum then STOP |
| post-screen-deny | S-e4-post-screen-deny | permission-deny | DENY BY DESIGN | later phases out of round | BLOCKED | current e4 design/root state | no later-phase inference |

## Validation

- Required before commit：root byte counts `<36000` each；snapshot `source_status=complete` with task/lifecycle/risk/
  impact exact；traceability `15/15/15`；active-task state validator PASS；archive base blobs reproduce recorded bytes/SHA-256；
  one full repository self-check；diffcheck and forbidden-scope zero diff。
- Validation and Task 1 review prove only the local dormant execution-state boundary。它不建立 external 或 production PASS。

## Handoff

- Current artifacts：e4 design、Task 0–15 implementation plan、compact root state、historical root archive。
- Current authority：Task 9 prerequisite docs fix round4 review complete；Task 8.5 local-only implementation authorized/in progress；external/live actions remain blocked。
- Historical archive：`docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`，base=`4cdefb9`，
  historical-only/non-current/non-authorizing。
- Next transition：执行 Task 8.5 local-only anchor protocol TDD；未完成实现与独立 max review `PASS 0/0/0` 不进入 Task 9。
