# Stage-D e4 Screen Shadow Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or
> `superpowers:executing-plans` to execute one authorized Task at a time with its review checkpoint.

> **Execution rule:** 本计划不是实施或外部执行授权。每个 Task 都需要覆盖其exact scope的明确授权；Task 11–15
> 还必须由仍有效且精确覆盖该动作/target的用户umbrella或逐项授权、对应前置证据与独立review共同放行。
> 实施时严格使用 TDD 和逐任务独立 review。

**Goal:** 在唯一最终冻结的 e4 candidate 上建立可审计的 1 Canary + 40 Screen shadow 路径并强制停止。

**Architecture:** Task 1 先在三个最早入口建立同时锁住 e3/e4 的 global external-execution lock，再以
dormant APIs 建立 execution ledger、evidence、Formal deny、operator risk acceptance 与 arm-specific decision
contracts；每个提交保持完整 Stage-D GREEN。Task 8.5 以 local-only TDD 建立 authority-backed active-state /
external monotonic anchor 协议而不调用真实 Authority、不 release。Task 8.5 reflection/bootstrap digest 在最终
review 留下两个 High 后触发 fix-loop breaker；Task 8.6 删除该 in-repo trust gate，改用 exact Git commit-tree
raw-blob protocol closure evidence。Task 9 scope audit 证明原六个 selector 无法把 legacy e3/v1/v2 downstream
直接变成 e4 live；被拒 candidate 的 exact-nine 运行得到 `Ran 180 tests`、`FAILED (failures=2, errors=23)`，
fresh runtime-scope review 为 Critical/High/Medium=`1/2/1`。历史 Task8.7/Task8.8 对未来 Task9 不再授权。
Fresh Task9 selector probe further showed incompatible public callable signatures/schemas and mutable-public caller
leakage (`1/2/0`)；Task 8.7R 因而再次在 `LIVE=e3` 下重开 historical e3 compatibility 与 current e4 调用图闭合，
随后 Task 8.8 从新的 reviewed recovery tree 重新冻结/review exact 11 owners。第二次 Task9 candidate 的
exact-ten 前身局部 gate 已达到 `195/195`，但 full discovery 得到 `1 failure + 44 errors`，证明
`transport_canary.py` 的 public selector 下方仍只有 historical e3/v2 runner、v2 egress binding 与旧 receipt
持久化链，不能产生 Task13 所需的真实 e4/v3 evidence。独立 architecture review 判定
Critical/High/Medium=`1/2/0`。因此仅重开一个 bounded Transport Canary closure：保留 explicit historical
e3/v2 runner，新增 sealed e4/v3 runner，public alias 仍指向 e3；随后 Task8.8 按 7 immutable + 4 selectors
重建一次，Task9 再从 scratch 切七个 public selectors/aliases 与非自引用 freeze，Task 10 的
child evidence commit 才正式绑定 parent freeze commit/tree/closure；authority lock 继续拒绝。Task 12 才在 exact pushed host 发布 different-UID Authority 锚定的部署态
release，Task 13/15 在每个 earliest seam 固定验证 current anchor，并为每个 ledger transition 提交和推进
Authority external head。

**Current execution status (2026-08-11):** Task9 freeze `25d0b3d`、Task10 evidence `c92f701` / local review `bab4d8f`
and Task11 exact non-force remote source review are complete；remote `refs/heads/main` is the reviewed `bab4d8f`.
Fresh no-context Task12 readiness review is `FAIL`, Critical/High/Medium=`2/2/0`: the frozen production initial-release
surface is single-ledger/v1, has no non-injectable Task12 operator entry, and cannot atomically publish the required
same-root dual-ledger + active-state v2 contract. Task12–15 are therefore deferred to a successor-generation phase；
no host、Authority、socket、sudo、Provider/model、Canary or Screen mutation occurred. Binding evidence:
`docs/evidence/20260811-ghb-stage-d-e4-task12-readiness-review.json`. Successor fix3 `8322174f` received fresh/no-context
Spec/Plan PASS `0/0/0`, findings none. First executable-plan candidate `25af28d` then failed fresh review `0/3/0`:
fixed-root and the real three-seam call graph were unspecified, the public transaction had no legal private Authority
test path, and P05/late mutation could not prove TDD. The successor design/plan are under one docs-only amendment;
runtime remains unauthorized until that amended exact plan review is `0/0/0`.

**Tech Stack:** Python standard library、`unittest`、Git object database、canonical JSON/SHA-256、POSIX lock/fsync/atomic rename。

**Design:** `docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`

**Task12–15 normative successor:**
`docs/superpowers/specs/2026-08-11-stage-d-e4-dual-ledger-v2-successor-design.md`. It supersedes old frozen
single-ledger publisher/pseudo-v2 wording only after exact independent `0/0/0`; before that, stricter STOP applies.

**Authoritative pre-switch execution amendment (2026-08-13):** The old direct Task8.8/Task9 instructions below are
historical/non-authorizing wherever they conflict with
`docs/superpowers/plans/2026-08-13-stage-d-e4-preswitch-restoration-implementation.md`. The only permitted sequence is
its eight independently reviewed tasks: (1) exact-19 selective current-source e4→e3 restoration with TDD, commit and
actual `871/skipped=2` phase-sentinel review; (2) one exact-three docs-only Task8.8 scope base and combined review;
(3) exact-nine Task8.8 hardening/refreeze from `TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE`, with a distinct
`TASK8_8_SCOPE_BASE_COMMIT/TREE` direct parent and a newly observed phase sentinel; (4) one exact-four docs-only Task9
scope base and combined review; (5) tests/generator RED, exact 11 e4 assignments as the last runtime/test edit, real
18-input staging, one fresh-empty-directory four-artifact build, independent validation, exact-four replacement,
GREEN/commit/review; (6) Task10 detached clean-clone second implementation/evidence/review; (7) Task11's already
authorized exact non-force push and remote source review; (8) fresh unfiltered exact `871/skipped=2/exit=0` plus
security/compile/side-effect/workflow gates, then handoff to the unchanged Task12–15 contracts.

The combined plan/amendment commit becomes `TASK9_RESTORATION_SCOPE_BASE_COMMIT/TREE` only after fresh no-context
Spec/Plan/Quality PASS `0/0/0`; until then implementation, Task8.8 and all external actions remain blocked. Old
Task8.7R-T raw-source names, exact-five/exact-six Task8.8 scopes and direct-Task8.8 ordering remain historical evidence,
not executable authority. The authoritative Task8.8 scope is five hardening files + one closure artifact + root3
(exact nine), and every one of the four selector owners must change raw bytes. Existing Task12–15 steps and their
separate authorization/security/external gates are not rewritten or relaxed.

**Target generation:** `ghb-stage-d-g10-gpt-5p6-sol-high-e4`

**Round endpoint:** 1 Canary + 40 Screen shadow + independent Screen review, then STOP

**Maximum model calls:** 41

**Not in this round:** Formal execution, M1, M2, DEP, probation, production

## 0. 全局执行协议

### 0.1 TDD 与提交纪律

Task 1–9 必须按以下顺序执行，不能把 RED 和 GREEN 合并为事后补测：

1. 只改该 Task 的测试，运行精确 focused command，保存预期失败输出；
2. 只改该 Task 允许的最小实现，运行 focused command 至 GREEN；
3. 运行该 Task 的相邻回归、negative/mutation tests；
4. 检查禁止路径和 `git diff --check`；
5. 独立 reviewer 审查当前 Task diff；
6. Critical/Important 清零后单独提交。

Minor 默认写入 follow-up ledger 并后置；若影响 admission、evidence integrity、secret boundary、replay、
call cap 或 claim truthfulness，必须升级 Important 并在本 Task 内修复、复审。不得以“只是测试/文档”
为由跨 Task 扩大修改范围。

### 0.2 Generation 与不变量

- Task 1–12 authority-state release 前，global external-execution lock 同时拒绝 e3/e4；Task 9 仅使 e4 source-qualified。
- e3 可被历史 parser 读取，但任何 live validator、permit、manifest、readiness、policy 或 receipt 都不得
  接受 e3 作为当前 Generation。
- Task 9 是最终 runtime freeze，精确状态为
  `e4-final-candidate-frozen / source-qualified / authority-execution-locked`。Task 10 起源码、runtime tests、
  starter-pack、benchmark 均只读。
- Canary 前完成 execution ledger、Receipt v3、per-trial root、Screen risk/decision contracts 与 dormant e4 wiring。
- Formal 只保留 pure bundle/packet parser/validator；所有 execution/CLI/operator entrypoint 机械 hard deny，
  本轮不存在可消费的 Formal 120 permit。
- 未提供真实业务项目路径；任何阶段都不得声称真实业务 production pilot。
- Task 2–9 的每个 RED/GREEN/review gate 都继承 Task 1 global lock oracle：packet issuer、public coordinator、
  live boundary 对 e3/e4 均在 permit/ledger/Adapter/Popen spies 前拒绝；任一提交缺少该 full-suite 证明即停止。
- 三层权威严格分离：source eligibility ≠ authority-state release ≠ one-time permit。e3 永久 locked，Formal deny、
  Screen 40 / Generation 41 cap 不变；任何层不能替代下一层。
- Task 8.5 的旧 reflective fingerprint/direct Python bootstrap 不再是 authority。Task 8.6 实现/review 只证明
  commit-tree closure 机制；其 `e8356e56` baseline 为 `superseded-for-Task9 / historical-retained`。
- Task 8.7 的成功证据保持历史真实，但 Task9 rejected candidate 证明 historical/current Auth Route split 未闭合；
  F135 已重新打开，旧 Task8.7 completion claim 不授权未来 Task9。
- Reopened Task 8.7R 全程保持 `LIVE_SOL_HIGH_GENERATION=E3_SOL_HIGH_GENERATION`，复用原 Task8.7 exact
  18-production/23-test maximum envelope；每个 changed path 必须由 named failing RED 证明。先补 exact historical
  public compatibility symbols并迁移全部非Task9 callers，再用alias poisoning与future-selector simulation证明两代
  generation-closed；docs review 与 implementation review 必须依次各自达到 `0/0/0`。
- Task 8.8 不建立 launcher/API digest；从 exact reviewed Task8.7R transport-closure implementation tree 重新冻结/review exact
  11 owners。旧 `d6194a0`/`32cdbb6` 与 `d3081a8`/`86a180e` 均为
  `superseded-for-future-Task9 / historical-retained`。Task 9 对新 Task 8.8 baseline 固定 7 immutable raw blobs
  zero diff + 4 canonical selector changes，分别绑定 baseline/
  post-switch records/digests，不要求两者相等。
- 未提交失败 tree `5d81eb5c44936b71cede64c0d527162559579ec6` 与其两个过早 artifacts 只有诊断意义；
  full suite `44 failures + 158 errors`、无 commit/external effect，故可在 e4 重新 stage，不构成 e5 条件。

### 0.3 每阶段授权与停止

本地写入、push、host/root 操作、Authority、Canary、Screen admission/permit、Screen40 是不同权限。
前一 Task 完成不推导后一 Task 授权。任何命令非零、digest drift、意外路径变化、Critical/Important、
secret exposure、调用上限不可证明或缺少明确授权，立即停止。

## Task 0：冻结 e4 设计与实施路线（本提交）

**Files**

- Create: `docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`
- Create: `docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Create ignored report: `.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-0-report.md`
- Create non-authoritative archive: `docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md`
- Forbidden: `tools/ghb_phase1b/**`, `starter-pack/**`, `experiments/generic-harness-benchmark/**`,
  existing/new `docs/evidence/*.json`

**RED**

在文档存在前，用 `test ! -e` 和 `rg` 固定缺少 e4 Generation、41-call ceiling、Task 9–15 顺序、
e3 historical-only、Formal/M2/probation blocked 等事实；缺任一项即失败。RED 只证明规划缺口，不修改测试。

**GREEN**

写入本设计、Task 0–15 TDD 计划和根三文件 active state；状态只能是
`e4-plan-only / implementation-not-authorized / external-actions-not-authorized`。不得提前记录 runtime 或
external PASS。

**Commands**

```bash
python3 starter-pack/project/.agents/scripts/validate-traceability.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
PYTHONPATH=starter-pack/project/.agents/scripts python3 -c 'from pathlib import Path; from current_task_snapshot import load_current_task_snapshot; s=load_current_task_snapshot(Path(".")); assert s.source_status=="complete" and s.lifecycle_state=="plan-review-only" and s.risk_tier=="high" and s.impact_scope=="external-system" and s.task_id=="20260809-stage-d-e4-screen-shadow"'
bash starter-pack/scripts/verify-workflow-self-check.sh
wc -c task_plan.md findings.md progress.md
test "$(wc -c < task_plan.md)" -lt 36000
test "$(wc -c < findings.md)" -lt 36000
test "$(wc -c < progress.md)" -lt 36000
python3 - <<'PY'
from pathlib import Path
import hashlib, subprocess
base = "4cdefb915d263e2d072b6a87d653253da8c167d4"
archive = Path("docs/archive/2026-08-09-stage-d-e3-e4-root-state-history.md").read_bytes()
for name in ("task_plan.md", "findings.md", "progress.md"):
    marker = f"## {name} at {base}\n\n~~~~~markdown\n".encode()
    archived = archive.split(marker, 1)[1].split(b"~~~~~\n", 1)[0]
    assert archived == subprocess.check_output(["git", "show", f"{base}:{name}"])
PY
git diff --check
git status --short
git diff --name-only 4cdefb915d263e2d072b6a87d653253da8c167d4
git diff --exit-code 4cdefb915d263e2d072b6a87d653253da8c167d4 -- tools/ghb_phase1b starter-pack experiments/generic-harness-benchmark docs/evidence
```

另以 allowlist 检查 changed paths 只含设计、计划、根三文件和一个历史归档；根三文件各 `<36000` bytes；
归档 header 的 base commit/file digest/byte count 与 `4cdefb9` blobs 完全一致；检查
runtime/starter/benchmark/evidence JSON 相对 round 2 base 零差异。

**Commit**

`docs(stage-d): plan e4 screen shadow gate`

**Review gate**

独立 design/plan review 要确认 Critical/Important=`0`，Task/phase 顺序、声明边界、调用上限和唯一外部
材料完整；若 review 在本提交之后执行，修复必须单独 docs-only 提交，不能改写 Task 0 历史。

Round 0 对 `c8f9098668a9957b168533649b54d677d74806de` 的 verdict 为 `FAIL`（High 5 / Medium 3）。
Fix round 1 关闭 persistent ledger、Formal mechanical deny、operator risk claim、dormant migration order、
arm-specific decisions、readiness v2 historical parser 与 root authority/count consistency；其独立提交为
`docs(stage-d): harden e4 screen shadow plan`。Round 1 scoped review verdict 仍为 FAIL（High 4）：attempt/call
accounting、global e3/e4 execution lock、post-final-source-edit digest order、bounded root snapshot。Fix round 2 的独立提交
为 `docs(stage-d): close e4 plan review gaps`；fresh rereview 前 Task 1 不可请求授权。

**Allowed external actions**

无。禁止 push、host/Home/Provider、Authority、permit、模型调用和任何真实业务项目操作。

**Stop conditions**

任一 validator 失败、出现非 allowlist path、状态提前 PASS，或需要改变 runtime 才能完成 Task 0。

## Task 1：先建立全局 execution lock、持久 ledger、per-trial evidence 与 Receipt v3

**Files**

- Create: `tools/ghb_phase1b/external_execution_lock.py`
- Create: `tools/ghb_phase1b/execution_ledger.py`
- Create: `tools/ghb_phase1b/trial_evidence.py`
- Modify: `tools/ghb_phase1b/egress_receipt.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Create: `tools/ghb_phase1b/tests/test_external_execution_lock.py`
- Create: `tools/ghb_phase1b/tests/test_execution_ledger.py`
- Create: `tools/ghb_phase1b/tests/test_trial_evidence.py`
- Create: `tools/ghb_phase1b/tests/test_egress_receipt_v3.py`
- Forbidden: e4 authority-state release/source-generation switch、Adapter/Guard invocation、benchmark、evidence artifacts、starter-pack

**RED**

先证明 packet issuer、public coordinator、live boundary 的现有 e3/e4 路径尚未共享 authority-owned earliest
execution lock。三个入口分别注入 permit/ledger/Adapter/Popen spies，e3/e4 都必须在所有 spy 前拒绝。
再固定 ledger v1：测试分离 `attempt_record_count` 与 `conservative_model_call_count`，覆盖 generation+phase
唯一性、Screen `unopened→open→closed` 不可逆、40 counted Screen/41 counted generation-total cap、跨
permit/restart、reserve 后 crash、`invocation_started`/orphan 保守计数、单调 ordinal、所有 failure 留痕、
每 slot 最多 2 attempts/1 replacement、replacement 仅允许持久 proof 的 `invocation_started=false` 原 attempt、
第 41 个 counted Screen call、第 42 个 counted total call、第三个 attempt 和第二个 replacement。Receipt v3 与 unique evidence root 测试覆盖
phase/trial/index/schedule/ledger-attempt binding。确认新模块/字段不存在而 RED；现有 full suite 保持 GREEN。

**GREEN**

先实现 global lock，并在三个最早入口同时接入；Task 1–8 lock set exact `{e3,e4}`，拒绝必须早于任何
permit verify/consume、ledger reserve、Adapter/Guard 或子进程。record exact type
`stage_d_external_execution_lock_v1`，含 locked/permanently-locked sets、source/runtime digest、revision/self
digest，并用 owner/mode/inode checks、lock、fsync、atomic rename 更新；三个入口共享
`assert_generation_execution_allowed()` 与 exact `generation-execution-locked`。再实现 side-effect-bounded ledger API：
同一锁内 reserve、pre-Popen `mark_invocation_started`、commit failure/
success、crash recovery、irreversible close，使用 inode/owner/mode checks、file+directory fsync 与 atomic rename。
orphan reservation 不能证明未启动时增加 conservative call count；attempt records 单独计数。仅 committed
`invocation_started=false`、`failure_stage=pre-popen`、`popen_attempted=false` 且具 persistent proof digest 的
预注册 infra failure 可建立唯一 replacement。
实现 dormant Receipt v3/parser 和 evidence-root allocator；除 earliest deny 外不接入 live execution。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_external_execution_lock tools.ghb_phase1b.tests.test_execution_ledger tools.ghb_phase1b.tests.test_trial_evidence tools.ghb_phase1b.tests.test_egress_receipt_v3 -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): lock external execution and add dormant ledger`

**Review gate**

独立 concurrency/evidence reviewer 先证明三个 earliest-entry spies 全为 0，再从 crash snapshots 重放 ledger；
确认 attempt/call 双计数、per-slot cap、failure retention、replacement 和 closed phase 在 restart/permit change
后均 fail closed。Critical/Important=`0`。

**Allowed external actions**

仅本地 owner-controlled 临时目录与 synthetic records；模型调用=0。

**Stop conditions**

任何入口在 lock deny 前产生 side effect、e3/e4 任一可执行、ledger 更新非原子、attempt/call 混算、orphan
不保守计数、单 slot 可第三次 attempt/第二次 replacement、failure 可丢失或 closed 可重开。

## Task 2：机械 hard-deny 本轮所有 Formal 执行入口

**Files**

- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/__init__.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/materials.py`
- Create: `tools/ghb_phase1b/tests/test_formal_hard_deny.py`
- Modify: `tools/ghb_phase1b/tests/test_coordinator.py`
- Forbidden: Formal permit issuer/consumer、e4 Generation switch、benchmark、evidence artifacts、starter-pack

**RED**

对 `run_formal`、`run_authorized_formal`、package exports、live boundary、materials/operator dispatch 与任何
CLI-like phase selector 注入 spies：即使传入结构有效的 Formal packet/permit，也必须返回 exact
`formal-disabled-this-round`，且 permit verify/consume、ledger reserve、Adapter begin、`subprocess.Popen` 调用
次数全部为 0。确认当前 coordinator 会到达 Formal execution path 而 RED。

**GREEN**

把 Formal execution deny 放在每个 public/operator dispatch 的第一条 phase branch，并从公开 export 移除
可执行 Formal helper。只保留后续 Task 可调用的 side-effect-free Formal record/packet parser/validator
边界；本 Task 不创建 permit issuer、consumer 或 operator command。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_formal_hard_deny tools.ghb_phase1b.tests.test_coordinator -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`fix(stage-d): hard deny formal execution this round`

**Review gate**

独立 authorization reviewer 用 monkeypatch/call-order proof 确认拒绝发生在 permit consumption、ledger
reservation 和 Popen 前；Critical/Important=`0`。

**Allowed external actions**

本地 unit/fake-only；模型调用=0。

**Stop conditions**

任何 public/CLI/operator Formal 入口可触达 permit、ledger、Adapter 或子进程；或新增 Formal issuer/consumer。

## Task 3：实现闭合 short-lived operator risk acceptance（dormant）

**Files**

- Create: `tools/ghb_phase1b/operator_risk_acceptance.py`
- Create: `tools/ghb_phase1b/tests/test_operator_risk_acceptance.py`
- Modify: `tools/ghb_phase1b/provider_evidence.py`
- Modify: `tools/ghb_phase1b/tests/test_provider_evidence.py`
- Modify if required for normative consistency: `docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md`
- Forbidden: authorization consumption、coordinator/live wiring、provider freshness/backend identity claim、benchmark、live evidence JSON

**RED**

新增 closed schema 测试，exact status 为 `backend-and-epoch-unavailable`，exact claim 为
`short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity`。覆盖 collector/operator/
reviewer identity digests、closed collection method、collection/acceptance/not-after time、raw non-secret artifact
digest、acquisition/review record digests、`accept-risk` verdict、reviewer independence、900 秒 acceptance window、
route/source/host/predecessor bindings。删除/新增/换值、future/rollback/expired、身份相同都 RED。

**GREEN**

实现纯 builder/parser/verifier；900 秒只表示 operator risk acceptance 有效期，不表示外部系统 freshness。
raw artifact 必须是 retained non-secret acquisition record 的 digest，禁止凭据/原文 secret。
Screen record 可构建；Formal 仅允许 dormant pure parse/validate。模块不被 live path import/use。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_operator_risk_acceptance tools.ghb_phase1b.tests.test_provider_evidence -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): define dormant operator risk acceptance`

**Review gate**

独立 contract reviewer 逐字段重建 identity/method/time/raw artifact/verdict/independence 和 bindings；扫描
不得出现 provider freshness/backend identity 升级。Critical/Important=`0`。

**Allowed external actions**

仅 synthetic non-secret acquisition record 和冻结时钟；真实 Provider/credential 访问禁止。

**Stop conditions**

存在开放字段、窗口超过 900 秒、reviewer 不独立、raw artifact 不可重建、record 自授权或 claim 超界。

## Task 4：实现 arm-specific Screen decision contract（dormant）

**Files**

- Modify: `tools/ghb_phase1b/schedule.py`
- Create: `tools/ghb_phase1b/decision_contract.py`
- Modify: `tools/ghb_phase1b/tests/test_schedule.py`
- Create: `tools/ghb_phase1b/tests/test_decision_contract.py`
- Forbidden: coordinator/live wiring、Task 9 schedule artifact、authorization、evidence JSON、benchmark

**RED**

为 8 task × 5 arm = 40 个 Screen slot 增加 closed decision contract。每个 slot 必须绑定 input schema
digest、approved evaluator/oracle input digests、明确 exclusion digest（hidden answers、candidate output、
post-treatment facts）、arm-specific decision rule、threshold digest、failure classification 和 schedule digest。
测试 oracle 读取 candidate output、运行后改 threshold、跨 arm rule、少/多/重复 slot、排序漂移全部 RED。

**GREEN**

实现 side-effect-free schedule/decision builders 和 closed validators，仍不接入 coordinator。threshold 与
oracle inputs 必须来自 Task 9 前可审查的预注册数据，不能由同批 candidate output 生成。只生成 canonical
candidate schedule bytes/digest；唯一正式冻结留给 Task 9。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_schedule tools.ghb_phase1b.tests.test_decision_contract -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): preregister screen decision contracts`

**Review gate**

独立 evaluation reviewer 逐 arm 证明 oracle input/exclusion/threshold 在结果前冻结，且 40 slots 完整唯一。

**Allowed external actions**

仅本地 deterministic fixtures；模型调用=0。

**Stop conditions**

任何 threshold/oracle 依赖 candidate output、schedule 在此 Task 被宣称最终冻结，或 dormant builder 被 live 调用。

## Task 5：建立 dormant e4 Generation/schema 与 historical parsers

**Files**

- Modify: `tools/ghb_phase1b/generation_contract.py`
- Modify: `tools/ghb_phase1b/auth_route.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/readiness_manifest.py`
- Modify: `tools/ghb_phase1b/transport_canary.py`
- Modify: generation/route/readiness/manifest/Canary focused tests
- Forbidden: current live-generation constant/allowlist、authorization/coordinator/Adapter live wiring、benchmark、evidence

**RED**

测试 dormant e4 Route Contract v2、Readiness/Manifest v3、Canary report v3、persisted Canary receipt v2；
e3/v2 records 由明确 historical parser 读取。特别覆盖 readiness v2 historical parse 可读但任何 current
live validator 拒绝。测试此提交后 e3/e4 public live entry 仍因 global external-execution lock 拒绝。

**GREEN**

实现名称显式为 `parse_historical_*` 与 `validate_dormant_e4_*` 的 side-effect-free APIs。e3 compatibility
只用于审计读取，不能进入 live validation。不得改动现行 live allowlist/switch；Formal hard deny 保持。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_generation_contract tools.ghb_phase1b.tests.test_auth_route tools.ghb_phase1b.tests.test_route_readiness tools.ghb_phase1b.tests.test_readiness_manifest tools.ghb_phase1b.tests.test_transport_canary -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): add dormant e4 record parsers`

**Review gate**

独立 compatibility reviewer 证明 historical-read 不等于 live-admit，尤其 readiness v2/e3 mutation 全部拒绝。

**Allowed external actions**

纯 parser/validator 与 fake fixtures；模型调用=0。

**Stop conditions**

任何 e3/e4 authority-state release、historical parser 被 live 调用、readiness v2 被 current validator 接受或 full suite 非 GREEN。

## Task 6：建立 dormant Canary/Screen packet validators

**Files**

- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Modify: `tools/ghb_phase1b/tests/test_manifest.py`
- Modify: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Forbidden: permit issuance/consumption、coordinator/Adapter execution、live-generation authority-state release、Formal execution、benchmark/evidence

**RED**

建立 pure packet validation matrix：Canary=route-contract/no predecessor/no risk record/cap 1；Screen=exact
successful e4 Canary + operator-risk-acceptance/review + frozen decision/schedule digest + cap 40。覆盖 cross-phase
nonce/replay、wrong cap/predecessor/risk identity/review/schedule/ledger header/e3 inputs。Formal packet只允许
pure parse/validate，且任何 issuance/consumption spy 为 0。

**GREEN**

实现 side-effect-free `validate_dormant_e4_packet(...)`；不得签发、consume 或触发 ledger。所有 validation
通过仍返回 `execution_locked=true`。Formal validator 只能验证 schema/digest，不能返回 executable permit。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_authorization_packet tools.ghb_phase1b.tests.test_manifest tools.ghb_phase1b.tests.test_live_boundary -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): validate dormant e4 phase packets`

**Review gate**

独立 authorization reviewer 证明 validation 无 side effects、e3/e4 仍 locked、Formal 不可签发/消费。

**Allowed external actions**

本地 synthetic packets/keys only；模型调用=0。

**Stop conditions**

validator 有外部副作用、产生 executable permit、e3/e4 任一 authority-state released 或 Formal hard deny 被绕过。

## Task 7：在 live lock 后纵向接入 dormant e4 Canary/Screen

**Files**

- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Modify: `tools/ghb_phase1b/egress_guard.py`
- Modify: `tools/ghb_phase1b/materials.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/readiness_manifest.py`
- Modify: `tools/ghb_phase1b/config.example.json`
- Modify: coordinator/adapter/guard/materials/readiness integration tests
- Forbidden: live-generation authority-state release、Task 9 schedule freeze、real host evidence/credentials、authorization issuance、benchmark

**RED**

在 internal locked harness 中纵向覆盖：packet validate→ledger reserve→unique root→pre-Popen invocation mark→
Adapter/Guard→Receipt v3→ledger commit/close。覆盖 40 roots/slots、all failures、crash recovery、permit change、
restart、replacement、cap conservation、readiness v3、risk/decision digests、secret corpus。所有 public live
entry 对 e3/e4 仍返回 global lock deny；Formal 仍先返回 hard deny。

**GREEN**

完成 dormant internal wiring 和 non-secret draft/runtime validators。coordinator 必须显式传 evidence root 与
ledger attempt ordinal；aggregate 只引用 receipt/ledger digests。对外 live switch 保持未改；模板只含待
运维填写字段，不含凭据、current PASS、provider freshness 或 backend identity。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_coordinator tools.ghb_phase1b.tests.test_adapter tools.ghb_phase1b.tests.test_egress_guard tools.ghb_phase1b.tests.test_materials tools.ghb_phase1b.tests.test_route_readiness tools.ghb_phase1b.tests.test_readiness_manifest -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): wire e4 runtime behind live lock`

**Review gate**

独立 vertical security review 重放 success/failure/crash，证明 ledger/receipt/root 一一对应、public e3/e4 仍 locked、
Formal deny 最先执行。

**Allowed external actions**

本地 internal locked harness 与 fake upstream；不得读取真实 Host/Home、刷新 Authority 或签发 permit。

**Stop conditions**

任何 public e3/e4 execution 可达、root/ledger/receipt 不一一对应、模板越界或 Formal spy 非零。

## Task 8：封闭 dormant e4 跨层 mutation，保持 live locked

**Files**

- Modify: `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`
- Create if isolation is clearer: `tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py`
- Modify implementation only in Task 1–7 files when a new RED exposes a defect
- Forbidden: new feature scope, operator/evidence files, benchmark, starter-pack

**RED**

构造跨层 matrix：generation/route/source/runtime/host/Authority/risk identity+method+time+artifact+review/
predecessor/schedule/arm oracle inputs+exclusions+threshold/trial/root/receipt/ledger/cap/nonce 任一 mutation；e3
injection、readiness v2 live injection、global lock bypass、cross-permit/restart/crash/replacement、第 41 个
counted Screen call、第 42 个 counted generation call、单 slot 第三个 attempt/第二个 replacement、closed
phase reopen、Formal public/CLI/operator call。每个 mutation 必须触达具体 fail-closed branch。

**GREEN**

只做关闭 mutation 所需的最小修复；不新增行为。所有攻击在出站前失败；orphan/不确定 invocation 按
已调用计入 conservative model-call counter。attempt records 独立守恒；所有 e3/e4 public paths 仍 locked，
Formal permit/ledger/Popen spies 为 0。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_stage_d_security_regressions tools.ghb_phase1b.tests.test_e4_phase_security_mutations -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
git diff --check
```

**Commit**

`test(stage-d): close e4 phase mutation matrix`

**Review gate**

独立 max-path security review；Critical/Important=`0`，Minor 按全局升级规则处理。

**Allowed external actions**

本地 zero-model only。

**Stop conditions**

任一 mutation fail open、完整 suite 不绿、e4 提前 authority-state release、Formal side effect 或修复要求改变已接受设计。

## Task 8.5：建立 local-only Authority active-state / monotonic-anchor 协议

**Purpose and authority boundary**

Task 1 的 lock/ledger closed schema 只接受 `dormant_only=true` 与 null anchor，且没有 release API；不同 UID
检查只是纯 prerequisite。Task 8.5 补齐后续 Task 12 所需的协议与本地负测，但仍保持 e3/e4 authority lock
closed。它不调用真实 Completion Authority，不读取 operator host，不向部署路径发布 active state，不对真实
generation 执行 release，
不签发 permit。

**Files**

- Modify: `tools/ghb_phase1b/external_execution_lock.py`
- Modify: `tools/ghb_phase1b/execution_ledger.py`
- Modify: `tools/ghb_phase1b/generation_termination.py`
- Modify: `tools/ghb_phase1b/completion_authority_service.py`
- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Modify: `tools/ghb_phase1b/authority_deployment_cli.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Modify: `tools/ghb_phase1b/transport_canary.py`
- Modify: `tools/ghb_phase1b/tests/test_external_execution_lock.py`
- Modify: `tools/ghb_phase1b/tests/test_execution_ledger.py`
- Modify: `tools/ghb_phase1b/tests/test_generation_termination.py`
- Modify: `tools/ghb_phase1b/tests/test_completion_authority_service.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment_cli.py`
- Modify: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Modify: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Modify: `tools/ghb_phase1b/tests/test_coordinator.py`
- Modify: `tools/ghb_phase1b/tests/test_adapter.py`
- Modify: `tools/ghb_phase1b/tests/test_transport_canary.py`
- Forbidden: any other runtime/test path、starter-pack、benchmark、`docs/evidence/**`、operator/host state、real
  Authority socket/ledger、permit issuance/consumption、Adapter/Popen/model/network action

**Interfaces**

- Produce one closed active-state binding containing exact generation, exact 40-hex runtime commit,
  source/runtime digest, lock before/after revision+self digest, schedule digest, ledger-header digest, different-UID
  Authority UID, ledger before/after revision+self digest, attempt ordinal, permit digest, evidence-root digest,
  receipt digest, previous/current external monotonic head, transition kind, state revision, publication status,
  `test_only=false`, and self digest. Nullable transition fields are closed by transition kind, not caller discretion.
- Produce pure `build_authority_execution_state_candidate(binding: Mapping[str, object]) -> dict[str, object]` and
  `validate_authority_execution_state(value: object, *, expected_binding: Mapping[str, object]) -> dict[str, object]`.
- Production exposes only `publish_authority_execution_state(*, lock_root: Path, ledger_roots: tuple[Path, ...],
  binding: Mapping[str, object]) -> dict[str, object]` and
  `verify_current_external_execution_anchor(*, lock_root: Path, ledger_root: Path,
  expected_binding: Mapping[str, object]) -> dict[str, object]`. Neither accepts an Authority object, UID, claimed head,
  transport, callback, protocol implementation, or verifier. Both obtain the single concrete
  `ExternalCompletionAuthority` from `get_completion_authority()`, connect to the pinned socket, and trust only the
  kernel peer UID plus the Authority service's current committed execution head. `binding`/`expected_binding` are closed
  source/runtime/schedule inputs only; they reject Authority UID, previous/current head, prepare token, `test_only`, or
  any unknown key, and the wrapper derives those Authority fields internally.
- Synthetic success tests may use only private `_publish_authority_execution_state_for_test(...)` /
  `_commit_authority_transition_for_test(...)` helpers with exact built-in `allow_test_seam is True`, an internal
  `_TestCompletionAuthority` concrete type, and roots created by that test. Their records carry `test_only=true`;
  every production validator and deployment/CLI path unconditionally rejects `test_only=true`. These private helpers
  are absent from `__all__`, and no production caller imports them.
- Extend lock/ledger validators to accept only two explicit modes: existing dormant/null-anchor state, or an active state
  whose external head and Authority proof satisfy the closed protocol. There is no caller-controlled bypass/second allowlist.
- `completion_authority_service.py` owns the closed socket operations `execution_anchor_current`,
  `execution_anchor_prepare`, and `execution_anchor_commit` and the append-only Authority execution-head ledger;
  `authority_deployment.py`, `external_execution_lock.py`, and `execution_ledger.py` own the concrete client and
  production transaction wrapper; `authority_deployment_cli.py` owns exact operator subcommands
  `execution-anchor-current`, `execution-anchor-prepare`, and `execution-anchor-commit`. `prepare` accepts only the
  closed proposed-after core whose before-state references are exact `lock_before_bytes_digest` and
  `ledger_before_bytes_digest` opaque canonical SHA-256 scalars. The core contains no raw before bytes/object/tree,
  Authority head of any kind（previous/current/reserved/next）、token、final self digest or final bytes; every nested field
  name and scalar value is recursively rejected if it smuggles a raw-before payload or Authority head. At prepare input,
  `expected_previous_head` is a separate argument outside the core. Prepare durably records exact tuple
  `(expected_previous_head, core_digest)` and returns an opaque token plus one reserved next head;
  `commit` accepts the token and final candidate and may advance only to that reserved head. The service derives
  peer UID from the socket, checks it against the pinned operator/Authority identities, and never accepts caller UID as proof.
- Wire the then-existing generic `reserve_attempt`, `mark_invocation_started`, `commit_attempt`, and
  `close_execution_phase` through the frozen production transaction wrapper. Task8.7 supersedes ordinal-1 use with
  dedicated `reserve_first_e4_attempt`; generic `reserve_attempt` remains only for later bound reservations. Wire the existing Canary owner in `transport_canary.py` and the earliest
  issuer/coordinator/live-boundary/adapter semantics to those transaction-enabled operations. Rename active Task 9
  “unlock” identifiers/docstrings in `external_execution_lock.py` and `adapter.py` to the three-layer source eligibility /
  authority-state release / one-time permit terminology. All production e3/e4 paths still hit
  `generation-execution-locked` first in Task 8.5.

**Frozen external transition transaction**

Every Task8.5-era `initial-release`, generic later-bound `reserve_attempt`, `mark_invocation_started`,
`commit_attempt`, and `close_execution_phase` uses one transaction, never a standalone “fresh check” or a
commit-time head patch. Task8.7 adds the separately closed ordinal-1 transaction described in §8.7.4–8.7.5:

1. Under the owner/mode/inode-checked local mutex, read the exact local lock and ledger before bytes and recovery journal,
   then call `execution_anchor_current`. Authority unavailable or a current head/binding different from the local expected
   head fails before any local lock/ledger transition, permit continuation, Adapter, `Popen`, or model effect.
2. Compute exact `lock_before_bytes_digest = sha256(lock_before_bytes)` and
   `ledger_before_bytes_digest = sha256(ledger_before_bytes)`, then purely compute `proposed_after_core`. The core binds
   only those two opaque canonical SHA-256 scalars, transition kind, proposed after business fields and next revisions,
   attempt ordinal, permit/evidence-root/receipt digests, schedule/header, and commit/source/runtime. It contains no raw
   before bytes/object/tree, Authority head of any kind（previous/current/reserved/next）、prepare token、final self digest
   or final canonical bytes. The two exact digest names and values cannot be aliases/wrappers/serializations of a head;
   recursively reject head-bearing/raw-before names or scalar values at any nesting depth. At prepare input,
   `expected_previous_head` is a separate argument and is not a core field. Persist the exact raw lock and ledger before
   bytes as two core-external journal sibling payloads and fsync each independently; then persist/fsync the core and
   `prepare_attempted=false`. These records are recovery metadata and do not publish the transition. Immediately before
   any outbound prepare, fsync `prepare_attempted=true`.
3. Call `execution_anchor_prepare(expected_previous_head, proposed_after_core)` with the head as a separate parameter. The
   Authority validates and durably records exact tuple `(expected_previous_head, core_digest)`, returning an opaque prepare
   token and unique `reserved_next_head`. Exact tuple replay returns the same pair; a different core for that expected head
   is rejected. Fsync the token, reserved head, and prepare-record digest.
4. Re-read both saved raw-before sibling payloads and recompute their SHA-256 digests; require equality with the exact
   `lock_before_bytes_digest` / `ledger_before_bytes_digest` in the saved core. From those verified siblings, the saved
   core, prepare record, and reserved head, build exact final lock/ledger after canonical bytes and self digests, then the
   final candidate. Through the prepare token/digest it inherits the exact previous-head/core tuple, and it explicitly
   contains the same two before-bytes digests, `expected_previous_head`, `reserved_next_head`, `core_digest`, token digest,
   exact final bytes+self digests, exact final-after digests, and all transition fields; it never embeds raw before bytes.
   Fsync final bytes and candidate before commit; neither may be recomputed or patched afterward.
5. Call `execution_anchor_commit(prepare_token, final_candidate)`. The Authority requires the unique prepared core/token/
   reserved-head relation and exact final candidate, append-records the commit, and atomically advances current execution
   head to that same reserved head. Exact replay is idempotent; commit never creates or substitutes a head.
6. Only after Authority commit, publish the byte-identical journaled final after bytes using atomic rename plus file/directory
   fsync. Re-query `execution_anchor_current`, require exact candidate/reserved-head/local-byte equality, then atomically mark
   the journal finalized.

Recovery is closed across five crash windows. Before any re-prepare, final-byte derivation, commit, local publication, or
finalize, recompute both raw-before sibling digests and require equality with the saved core and, once present, the saved
candidate; a missing sibling or any digest drift fails closed. After core fsync/before prepare, discard is allowed only with
durable proof `prepare_attempted=false`; otherwise exact re-prepare is mandatory. After prepare/before final-byte fsync,
idempotently recover the same token+reserved head and derive final bytes only from verified siblings plus the saved core;
after final-byte fsync/before commit, commit only the saved candidate; after Authority commit/before local publish, publish
only byte-identical saved final bytes; after local publish/before finalize, finalize only on exact local/current/candidate
equality. A crash after one or both sibling fsyncs but before a complete core leaves local state at before; those orphan
siblings cannot authorize prepare and may be discarded only after proving no complete core exists. Missing/ambiguous
journals, local-ahead state, complete local rollback, old head replay, raw-before/core/candidate digest drift,
token/reserved-head/core/candidate drift, or unavailable Authority fail closed.

**RED**

1. Add focused tests proving current dormant lock/ledger cannot represent a valid active external anchor and no release
   transaction exists.
2. Add exact negative matrix: null anchor; same-UID Authority; caller-supplied UID/head; caller-injected duck type,
   subclass, fake, transport, or verifier; production use of either private test seam; `test_only=true`; stale revision/head;
   complete restore of all local lock/ledger snapshot/head/history/journal files; old external head replay; raw before
   bytes/object/tree embedded in proposed-after core; missing/changed raw-before sibling or drift between its recomputed
   digest, core, and candidate; any nested field name/value smuggling previous/current/reserved/next or another Authority
   head; token/final self/final bytes smuggled into core; prepare tuple/token/reserved-head/core drift; final candidate
   missing or changing `lock_before_bytes_digest`/`ledger_before_bytes_digest`/`expected_previous_head`/
   `reserved_next_head`/`core_digest`/exact final bytes+self; missing/rollback of
   `prepare_attempted`; crash after core fsync/before prepare, after prepare/before final-byte fsync, after final-byte
   fsync/before commit, after Authority commit/before local publish, and after local publish/before finalize; e3 removal;
   second allowlist; active record not bound to exact commit/source/runtime/lock before+after revision+self digest/schedule/
   ledger header/ledger before+after revision+self digest/attempt/permit/root/receipt;
   Authority unavailable.
3. For every failure assert permit issue/consume, ledger reserve/start/commit/close continuation, Adapter, `Popen`, network,
   and model spies are all 0. The initial focused run must fail because the closed active-state/anchor interfaces do not exist.
4. Add private-seam positive tests for `initial-release` and all four ledger operations, proving exact before/after binding;
   recursively walk core and prove its only before-state references are exact `lock_before_bytes_digest` /
   `ledger_before_bytes_digest` opaque SHA-256 scalars alongside the already-defined head-free semantic fields—no raw
   before bytes/object/tree and no Authority head field or value at any depth. Prove each sibling
   raw-before payload is independently fsynced and its recomputed digest equals core and candidate; prepare exact tuple
   replay returns the same durable token+reserved head; final candidate inherits the tuple through prepare token/digest and
   explicitly binds the same before digests, previous+reserved heads, core digest, and exact final bytes+self; final
   bytes/self digests exist and are fsynced before commit; commit advances exactly once to that reserved head without
   changing final bytes; all five crash windows recover byte-identically. Assert the same records are rejected through
   every production validator because `test_only=true`.

**GREEN**

Implement the closed production boundary and frozen transaction above with canonical bytes, exact built-in scalar/type
validation, monotonic revision/head linkage, pinned different-UID peer proof, one mutex, append-only Authority records,
file+directory fsync and atomic rename. No digest/head fixed point or commit-time byte patch is permitted. A full local
rollback is detected by the Authority current head. e3 remains in both
locked and permanently-locked sets. Keep deployed records dormant/null and public e3/e4 execution denied; no test may
emulate release by patching the earliest lock assertion away. Production APIs must be mechanically incapable of accepting
caller Authority/head evidence.

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_generation_termination \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_authority_deployment_cli \
  tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_coordinator \
  tools.ghb_phase1b.tests.test_adapter \
  tools.ghb_phase1b.tests.test_transport_canary -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q tools/ghb_phase1b
git diff --check
git diff --name-only HEAD -- tools/ghb_phase1b | sort
git diff --exit-code HEAD -- starter-pack experiments/generic-harness-benchmark docs/evidence
```

Changed runtime/test paths must be a subset of the Files allowlist above. Independently scan for any socket connect,
subprocess, permit, Adapter, or model spy count above 0.

**Commit**

`feat(stage-d): define authority anchored execution state`

**Review gate**

Independent max concurrency/authority review reconstructs the protocol from the Task 8.5 commit and runs every negative
case above. Critical/High/Medium=`0/0/0` is required. The reviewer must explicitly confirm local-only behavior, no release,
no real Authority contact, e3 permanent lock, single allowlist, and zero downstream effects.

**Allowed external actions**

None. Only local temporary directories, inert fake transcripts, zero model calls.

**Stop conditions**

Any real Authority/socket/host access; non-temporary/deployed active-state publication or real-generation release;
null/same-UID/caller assertion or injectable production Authority accepted; production validator accepts `test_only`;
proposed core embeds raw before bytes/object/tree, contains a raw-before/head-bearing nested name/value or any Authority
head/token/final self/final bytes, either before-bytes digest is not the recomputed digest of its independently fsynced
journal sibling, prepare does not durably bind exact `(expected_previous_head, core_digest)` or reserve one next head,
final candidate does not inherit the prepare binding and explicitly bind the same before digests/
`expected_previous_head`/`reserved_next_head`/`core_digest`/exact final bytes+self, commit changes that head/final bytes,
full local rollback or old-head replay accepted; any of five crash windows ambiguous; e3 removable; second allowlist; incomplete exact
binding; failure path reaches permit/ledger continuation/Adapter/Popen/model; scope exceeds the Files allowlist.

## Task 8.6：以 Git commit-tree protocol closure 替换 in-repo digest gate

**Purpose and prerequisite gate**

Task 8.5 fix5 后 reflection/bootstrap 留下两个 High。Docs round0 对 `8067ec3` 为 `1/2/1`；round1 对
`e8e7598` 为 `1/1/2`，暴露 launcher `LD_*`/executed-bytes trust、direct/module ambiguity 与 selector diff
不 canonical。Controller 的 fix round2 裁决是删除整个 in-repo launcher/API-digest gate，以 Git commit tree
raw blobs 建立可由第二实现复算的 evidence。Round2 review 对 `47df8ee` 为 `1/0/1`：Task9 tracked artifact
若写入自身 tree/commit OID 会产生 Git 自引用，且根 stop clauses 仍残留 launcher 合同。Fix round3 拆分 freeze 与
evidence commit，并清除 stale root。Round3 review 对 `229d0ee` 为 `0/1/0`：previous artifact 未绑定 exact reviewed
Task8.6 baseline provenance。Fix round4 增加 baseline commit/tree，形成 exact eight fields。Docs 与 implementation
review 必须依次 `0/0/0` 才能重启 Task9。本轮 docs commit target：`docs(stage-d): bind reviewed baseline provenance`。

**Files for the separately authorized implementation**

- Delete: `tools/__init__.py` — read-only scan 已确认只由 round5 digest bootstrap 引入；若实施时发现其他用途则停止
- Modify: `tools/ghb_phase1b/authority_deployment.py` — 删除 `authority_protocol_api_digest`、reflection/surface helpers/export
- Modify: `tools/ghb_phase1b/authority_deployment_cli.py` — 删除/禁用 `protocol-api-digest`，其他 Authority 命令不变
- Modify: `tools/ghb_phase1b/frozen_inputs.py` — 增加纯 Git-tree record/digest 函数；emitter 不构成 trust root
- Modify paired tests: `test_authority_deployment.py`、`test_authority_deployment_cli.py`、`test_frozen_inputs.py`
- Must remain absent: `tools/ghb_phase1b/protocol-api-digest`
- Forbidden: 其他 runtime/tests、starter-pack、benchmark、`docs/evidence/**`、Task9 switch/schedule、任何外部动作

**Exact interfaces and records**

`_STAGE_D_PROTOCOL_OWNER_PATHS` 是原 Task8.5 Files allowlist 的 literal exact order：

```text
tools/ghb_phase1b/external_execution_lock.py
tools/ghb_phase1b/execution_ledger.py
tools/ghb_phase1b/generation_termination.py
tools/ghb_phase1b/completion_authority_service.py
tools/ghb_phase1b/authority_deployment.py
tools/ghb_phase1b/authority_deployment_cli.py
tools/ghb_phase1b/authorization.py
tools/ghb_phase1b/live_boundary.py
tools/ghb_phase1b/coordinator.py
tools/ghb_phase1b/adapter.py
tools/ghb_phase1b/transport_canary.py
```

新增纯函数 `stage_d_protocol_closure_record_at_tree(source_root: Path, tree_oid: str)`、
`stage_d_protocol_closure_digest(record: object)` 和
`stage_d_protocol_selector_change_record(source_root: Path, before_tree_oid: str, after_tree_oid: str)`。`tree_oid`
必须 exact lowercase 40-hex 且 resolve 为显式仓库中的 tree。每个 literal path 只接受 exact `100644 blob`
tree entry，并以 `git cat-file blob <tree_oid>:<path>` 读 raw bytes；拒绝 missing/duplicate、
symlink/submodule/tree、abbreviated/ambiguous OID、Git error，禁止 index/worktree/import bytes 替代。

**Exact closure schema and digest**

Closure record top-level exact `record_type,schema_version,files`；type exact
`stage_d_authority_protocol_commit_tree_closure_v1`，version exact integer 1，files exact 11-owner order；每项 exact
`path,size,sha256`，size 为 raw byte length 的非负 built-in int（拒绝 bool），sha256 为
`sha256:<64-lowercase-hex>`。拒绝 unknown/missing keys、非 built-in tree、order/count/type drift。Canonical bytes
为 UTF-8 JSON `sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False`、无 LF；digest 为
`sha256:` + lowercase SHA-256。commit/tree OID 不混入 content record。Task8.6 implementation commit/tree
association 只在 commit 后写入 ignored report，供后续任务定位；该 report 是 non-authoritative handoff，不能由同一
tracked commit 自证，也不能替代 Task10 的独立重算。

Task8.6 baseline 只从 exact implementation commit tree 生成并保留为 historical mechanism evidence；它对Task9
明确 `superseded-for-Task9`。Task9不得读取或接受该baseline，只接受Task8.8迁移后exact reviewed baseline。
Task9 precommit 从 `git write-tree` staged tree生成，postcommit 从 exact Task9 commit tree 重算；两份 post-switch
records exact equal。Final 7 immutable owners要求Task8.8 baseline/post raw blob size+SHA256 exact equal；authorization/
coordinator/live_boundary/transport_canary生成lexicographic exact 4-element selector array，每项 exact keys
`path,before_size,before_sha256,after_size,after_sha256`，使用相同canonical JSON/SHA256。Task8.8 baseline、
selector-change、post-switch evidence分别绑定，不要求前后 closure digests相等。

现有 `stage_d_source_digest_at_commit()` 只复用只读 Git-object模式，不能冒充11-owner record。任何 emitter 输出
仅在Task10 detached clean clone以Git object DB和第二实现逐blob复算相等后才有效；Git/OS/filesystem/clean-review
是显式TCB，不声明项目代码执行前的信任。

**RED / GREEN**

1. RED：现有API、CLI script/module branch、reflection helpers、`tools/__init__.py`存在，新纯函数不存在。
2. RED：临时Git repo覆盖11-order/schema/digest、独立逐blob oracle、每一owner/nested constant mutation。
3. RED：拒绝missing/reorder/duplicate/unknown/bool/malformed digest、非`100644 blob`、short/ambiguous OID、Git
   failure；dirty worktree/index、cwd/env/`PYTHON*`/`LD_*`/sitecustomize/ambient tools/pyc不影响selected tree。
4. RED：7 immutable equality；4-selector canonical array拒绝fifth/omitted/wrong order/key/size/hash/non-selector
   drift，禁止`git diff` presentation text作为authority。
5. GREEN：删除API/CLI/reflection/bootstrap marker，不创建launcher；只加入纯Git-tree函数与paired tests；生成
   baseline commit/tree/record/digest并由不同代码路径重算；e3/e4 locked、side effects=0。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_frozen_inputs \
  tools.ghb_phase1b.tests.test_authority_deployment tools.ghb_phase1b.tests.test_authority_deployment_cli -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
/usr/bin/python3 -I -S -m compileall -q tools/ghb_phase1b
test ! -e tools/__init__.py
test ! -e tools/ghb_phase1b/protocol-api-digest
! rg -n 'authority_protocol_api_digest|protocol-api-digest|_protocol_code_record|_protocol_owner_validator' \
  tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/authority_deployment_cli.py
TASK8_6_IMPLEMENTATION_COMMIT="${TASK8_6_IMPLEMENTATION_COMMIT}" python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_independent_task8_6_commit_recompute -v
git diff --check
git diff --exit-code HEAD -- starter-pack experiments/generic-harness-benchmark docs/evidence
```

Implementation paths exact为上述4 runtime（含deletion）+3 tests。ignored report记录commit/tree OIDs、canonical
bytes/digests、independent recompute、test counts与zero side effects；该 ignored association 不构成 tracked authority。

**Commit**

`fix(stage-d): use commit-tree protocol closure`

**Review gate and stop**

Round3 `0/1/0`。Fix round4后independent max docs rereview必须Spec/Quality PASS、C/H/M=`0/0/0`；实施后fresh
reviewer只从exact Task8.6 commit tree独立重建11-owner record、核验删除面与全套测试并返回`0/0/0`。否则Task8.7
停止。Owner/schema/canonical drift、非raw Git blob、API/CLI/launcher仍可用、`tools/__init__.py`有其他用途、
emitter未独立复算即受信、selector record或7 immutable equality失败、e3/e4解锁、side effect、scope越界均停止。
外部动作始终为0，不重开Task8.5 fix-loop。

## Task 8.7：在 `LIVE=e3` 下实现完整 e4 downstream 与首 reservation 协议（historical）

**Boundary**

本 Task 只做 local-only runtime/tests。整个 Task 中
`LIVE_SOL_HIGH_GENERATION == E3_SOL_HIGH_GENERATION`，global lock 对 e3/e4 均保持 closed，
Formal execution hard deny，Adapter/Popen/provider/network/model side effects 均为0。只有本节列出的exact
18 production files与exact 23 tests可写；`generation_contract.py`、`frozen_inputs.py`、
`test_frozen_inputs.py`及Task9七个selector的最终切换均只读。Task8.7 fresh independent review
Critical/High/Medium=`0/0/0`前不得进入Task8.8。

**Files — production allowlist exact 18**

1. `tools/ghb_phase1b/auth_route.py`
2. `tools/ghb_phase1b/authorization.py`
3. `tools/ghb_phase1b/manifest.py`
4. `tools/ghb_phase1b/live_boundary.py`
5. `tools/ghb_phase1b/coordinator.py`
6. `tools/ghb_phase1b/adapter.py`
7. `tools/ghb_phase1b/egress_guard.py`
8. `tools/ghb_phase1b/egress_receipt.py`
9. `tools/ghb_phase1b/transport_canary.py`
10. `tools/ghb_phase1b/route_readiness.py`
11. `tools/ghb_phase1b/readiness_manifest.py`
12. `tools/ghb_phase1b/codex_bridge.py`
13. `tools/ghb_phase1b/network_policy.py`
14. `tools/ghb_phase1b/materials.py`
15. `tools/ghb_phase1b/config.example.json`
16. `tools/ghb_phase1b/execution_ledger.py`
17. `tools/ghb_phase1b/authority_deployment.py`
18. `tools/ghb_phase1b/completion_authority_service.py`

**Files — test allowlist exact 23**

1. `tools/ghb_phase1b/tests/test_generation_contract.py`
2. `tools/ghb_phase1b/tests/test_auth_route.py`
3. `tools/ghb_phase1b/tests/test_authorization_packet.py`
4. `tools/ghb_phase1b/tests/test_manifest.py`
5. `tools/ghb_phase1b/tests/test_live_boundary.py`
6. `tools/ghb_phase1b/tests/test_coordinator.py`
7. `tools/ghb_phase1b/tests/test_adapter.py`
8. `tools/ghb_phase1b/tests/test_codex_bridge.py`
9. `tools/ghb_phase1b/tests/test_egress_guard.py`
10. `tools/ghb_phase1b/tests/test_egress_integration.py`
11. `tools/ghb_phase1b/tests/test_egress_receipt_v2.py`
12. `tools/ghb_phase1b/tests/test_egress_receipt_v3.py`
13. `tools/ghb_phase1b/tests/test_materials.py`
14. `tools/ghb_phase1b/tests/test_route_readiness.py`
15. `tools/ghb_phase1b/tests/test_readiness_manifest.py`
16. `tools/ghb_phase1b/tests/test_transport_canary.py`
17. `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`
18. `tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py`
19. `tools/ghb_phase1b/tests/test_external_execution_lock.py`
20. `tools/ghb_phase1b/tests/test_formal_hard_deny.py`
21. `tools/ghb_phase1b/tests/test_execution_ledger.py`
22. `tools/ghb_phase1b/tests/test_authority_deployment.py`
23. `tools/ghb_phase1b/tests/test_completion_authority_service.py`

**Interfaces and exact artifacts**

- Historical e3 continues through explicit `*_v2` / `historical_e3_*` parsers; new e4 candidates use explicit
  `*_v3` / `e4_*` builders and validators. No helper may branch on `LIVE` to reinterpret an e3 object as e4.
- Execution ledger keeps two same-root ledgers. `open_execution_phase` opens exactly one unopened ledger;
  `handoff_canary_to_screen` closes/finalizes Canary and atomically publishes the unopened Screen header/state.
  `recover_orphan_attempt` recovers one exact ordinal through one Authority transition; the plural scan may only
  enumerate and call that exact operation.
- The permit signed body is exact `stage_d_e4_phase_permit_body_v1` with lexicographic fields
  `authority_contract_digest, authority_current_head, authorization_phase, authorization_record_digest,
  experiment_generation, expires_at_utc, host_binding_digest, issued_at_utc, ledger_header_digest, permit_id,
  record_type, schedule_digest, schema_version, single_use_nonce, test_only`.
- The append-only audit record is exact `stage_d_e4_phase_permit_issue_event_v1` with fields
  `algorithm, authorization_binding, event, issue_head, issued_at_utc, key_id, permit_id, previous_digest,
  record_digest, record_type, schema_version, signer_identity, single_use_nonce, unsigned_body_digest`.
  It does not advance the execution head. `issue_event_digest == record_digest`.
- Its nested `authorization_binding` is an exact nine-field closed object in this lexicographic order and with
  these exact types: `authority_contract_digest` (`sha256:` + 64 lowercase hex string),
  `authorization_phase` (string `canary|screen`), `authorization_record_digest` (SHA-256 string),
  `experiment_generation` (exact e4 string), `expires_at_utc` (UTC whole-second string
  `YYYY-MM-DDTHH:MM:SSZ`), `host_binding_digest` (SHA-256 string), `ledger_header_digest` (SHA-256 string),
  `schedule_digest` (SHA-256 string), `test_only` (exact bool, false in production). Missing/extra/reordered keys,
  bool/int confusion, non-NFC strings and any drift from the signed body are rejected.
- Issue-event persistence extends the existing `CompletionAuthorityLedger._serialized()` newline-delimited
  canonical ledger protocol, not a parallel file writer. Under the fixed service-owned absolute parent it opens
  the mutex and ledger descriptor-relative with `O_CLOEXEC|O_NOFOLLOW`, requires parent/leaf owner exact service
  UID, modes 0700/0600, regular leaf, `st_nlink==1` and stable fd/name device+inode, reconstructs the complete
  digest chain, and identifies the unique generation+phase+authorization namespace before append. The append is
  the exact canonical event plus one LF; a complete-write loop retries `EINTR`, advances on short writes, rejects
  zero progress, fsyncs the leaf, rechecks identity and exact size delta, and fsyncs the parent when the leaf is
  first created. Crash before append leaves no event/permit; a partial/non-fsynced record makes restart validation
  terminal fail-closed; a fully fsynced event before signing/response is recovered by namespace and reconstructs
  the byte-identical body/envelope/id/nonce/time. Exact retry/replay returns that one event and envelope without a
  duplicate append; foreign binding, second event or any event/id/nonce/head/key/signer drift is rejected.
- The full `stage_d_e4_phase_permit_v1` envelope has exact fields
  `algorithm, issue_event_digest, key_id, record_type, schema_version, signature, signed_body, signer_identity`.
  Signature input is
  `b"stage-d-e4-phase-permit-signature-v1\\0" + canonical_json({algorithm, issue_event_digest, key_id,
  signed_body, signer_identity})`; `permit_digest` is SHA-256 of exact canonical envelope bytes.
- `completion_authority_service.py` plus module-private wrappers in `authority_deployment.py` own fixed
  `issue_e4_phase_permit`, `verify_e4_phase_permit`, and
  `verify_e4_first_reservation_history`. Production uses the pinned socket, exact concrete
  `ExternalCompletionAuthority`, kernel peer UID and pinned key. No caller-supplied signer, key, head, clock,
  mode, verifier, Authority, transport, socket, history, path or duck-typed object is accepted.
- Issue wire request exact fields are `authority_contract_digest, authority_current_head, authorization_phase,
  authorization_record_digest, expires_at_utc, experiment_generation, host_binding_digest, ledger_header_digest,
  operation, protocol, schedule_digest`; service creates issued time/id/nonce and permits at most 900 seconds.
  Issue response exact fields are `algorithm, authority_current_head, authority_id, canonical_envelope,
  issue_event_digest, key_id, ledger_head, permit_digest, status`. Verify request is exactly
  `canonical_envelope, operation, protocol`; verify response exact fields are `algorithm, authority_current_head,
  authority_id, issue_event_digest, key_id, ledger_head, permit_digest, status, verified`.
- `E4PhasePermit` is an exact frozen+slots read-only type with only
  `_canonical_envelope_bytes, _permit_digest, _snapshot`; only fixed verified wrapper output can construct it.
- First reservation public interface is exact:

  ```python
  reserve_first_e4_attempt(
      *,
      phase_permit: E4PhasePermit,
      lock_root: Path,
      ledger_root: Path,
      slot_id: str,
      evidence_root_digest: str,
  ) -> dict[str, object]
  ```

  Authorization, live-boundary and coordinator call it in that order after fresh current
  Authority/lock/ledger-head checks. Later reservations use
  `reserve_bound_e4_attempt(*, lock_root, ledger_root, slot_id, evidence_root_digest,
  replacement_of=None)`; callers never supply a digest/verifier/capability.
- Pre-prepare exact `stage_d_e4_first_reservation_intent_v1` fields are
  `active_state_before_bytes_digest, attempt_ordinal, authority_contract_digest, authorization_phase,
  authorization_record_digest, evidence_root_digest, experiment_generation, host_binding_digest,
  issue_event_digest, ledger_before_bytes_digest, ledger_header_digest, lock_before_bytes_digest,
  permit_digest, permit_envelope_bytes_digest, record_type, runtime_commit, runtime_digest,
  schedule_digest, schema_version, single_use_nonce_digest, slot_id, source_digest, transition_kind`.
  It is persisted as `N.first-reservation-intent.v1.json` before core/prepare. It is head-free and contains no
  core/prepare/candidate/marker/final/commit/proof digest or bytes.
- Dependency is one-way:
  `intent_digest -> core_digest -> Authority prepare(previous,reserved) -> candidate/marker/state/ledger ->
  first commit event -> history proof`. Ordinal 1 transition kind is exactly
  `reserve_first_e4_attempt`; generic `reserve_attempt` is only for later bound ordinals and can never emit a
  first-reservation commit event, bind permit/event/intent, or yield a permit-window/history proof.
- Exact first commit event `stage_d_e4_first_reservation_commit_event_v1` fields are
  `authority_prepare_record_digest, candidate_digest, committed_at_utc, core_digest, event,
  expected_previous_head, first_reservation_intent_digest, issue_event_digest, permit_digest,
  prepare_token_digest, previous_digest, record_digest, record_type, reserved_next_head, schema_version,
  transition_kind`. Under the serialized Authority lock, commit relocates the private issue event and enforces
  `issued_at_utc <= committed_at_utc <= expires_at_utc` before append/head advance.
- History request exact fields are
  `canonical_candidate, canonical_envelope, canonical_journal, operation, protocol`. The fixed read-only
  operation rebuilds its private audit/execution histories and returns exact
  `stage_d_e4_first_reservation_history_proof_v1` with fields
  `authority_audit_ledger_head, authority_current_execution_head, authority_prepare_record_digest,
  authorization_binding_digest, authorization_phase, candidate_bytes_digest, candidate_digest,
  commit_event_digest, committed_at_utc, core_digest, envelope_bytes_digest, expected_previous_head,
  experiment_generation, first_reservation_intent_digest, issue_event_digest, journal_bytes_digest,
  permit_digest, record_type, reserved_next_head, schema_version, verified`. `history_proof_digest` hashes those proof
  bytes without entering the proof. Response exact fields are `algorithm, authority_id, canonical_history_proof,
  commit_event_digest, committed_at_utc, history_proof_digest, key_id, ledger_head, status`.
- For phase namespace `N`, owner-only siblings have fixed names `N.first-reservation-permit.v1.json`,
  `N.first-reservation-intent.v1.json`, `N.first-reservation-journal.v1.json`, and
  `N.phase-permit-consume-marker.v1.json`; root/leaf modes are exact 0700/0600, descriptor-relative regular nofollow,
  nlink=1, with file and directory fsync.
- Journal exact fields are `active_state_before_bytes_digest, authority_expected_previous_head,
  authority_prepare_record_digest, authority_prepare_token_digest, authority_reserved_next_head, candidate_digest,
  commit_event_digest, committed_at_utc, core_digest, final_active_state_bytes_digest,
  final_ledger_head_bytes_digest, final_ledger_history_bytes_digest, final_ledger_snapshot_bytes_digest,
  final_lock_bytes_digest, first_reservation_intent_digest, issue_event_digest, journal_state,
  ledger_before_bytes_digest, lock_before_bytes_digest, permit_consume_marker_bytes_digest,
  permit_consume_marker_self_digest, permit_digest, permit_envelope_bytes_digest, publication_bitmap, record_type,
  schema_version, self_digest, single_use_nonce_digest`, with
  `record_type=stage_d_e4_first_reservation_journal_v1` and version 1. State advances only `prepared -> marker-planned ->
  marker-temp-created -> marker-bytes-fsynced -> marker-linked -> marker-directory-fsynced -> permit-consumed ->
  authority-committed -> publishing -> finalized`; commit event/time are jointly null only before commit.
- Consume marker exact fields are `authority_expected_previous_head, authority_prepare_record_digest,
  authority_reserved_next_head, core_digest, first_reservation_intent_digest, issue_event_digest, permit_digest,
  permit_envelope_bytes_digest, record_type, schema_version, self_digest, single_use_nonce_digest, status`, with
  `record_type=stage_d_e4_phase_permit_consume_marker_v1`, version 1 and
  `status=consumed-before-authority-commit`; it contains no candidate digest.
  The precommit marker, candidate and exact final state/ledger bytes bind only the already-known
  permit/event/intent/core/previous/reserved chain; none contains or binds `commit_event_digest`,
  `committed_at_utc` or a history proof. The commit event points one-way to candidate/intent/core/heads. Only after
  Authority commit may the journal advance to `authority-committed` and fill its formerly joint-null
  `commit_event_digest`/`committed_at_utc`; the read-only history proof and local recovery receipt then bind that
  event/time without rewriting marker/candidate/state/ledger. The exact marker schema above is unchanged and gains
  no candidate/event/time field. The marker uses no-replace temp+hardlink publication with fsync at every required
  prefix. Postcommit local publication recovery accepts only the fixed history proof; expiry after successful
  commit is allowed, while prepare-before-expiry/commit-after-expiry is terminal fail-closed evidence.

**Focused command used after every microcycle**

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
  tools.ghb_phase1b.tests.test_generation_contract \
  tools.ghb_phase1b.tests.test_auth_route \
  tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_manifest \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_coordinator \
  tools.ghb_phase1b.tests.test_adapter \
  tools.ghb_phase1b.tests.test_codex_bridge \
  tools.ghb_phase1b.tests.test_egress_guard \
  tools.ghb_phase1b.tests.test_egress_integration \
  tools.ghb_phase1b.tests.test_egress_receipt_v2 \
  tools.ghb_phase1b.tests.test_egress_receipt_v3 \
  tools.ghb_phase1b.tests.test_materials \
  tools.ghb_phase1b.tests.test_route_readiness \
  tools.ghb_phase1b.tests.test_readiness_manifest \
  tools.ghb_phase1b.tests.test_transport_canary \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_completion_authority_service
```

### 8.7.1 Historical e3 split and e4 downstream candidates

- [ ] In `test_generation_contract.py`, `test_auth_route.py`, `test_authorization_packet.py`,
      `test_manifest.py`, `test_live_boundary.py` and `test_coordinator.py`, add RED cases that require
      `LIVE=e3`, accept explicit historical e3 only on historical paths, reject e3 on every e4 candidate
      validator, and reject e4 on legacy v2 validators.
- [ ] Run the focused command; expected result is failure because e4-specific builders/validators and explicit
      historical split do not exist.
- [ ] Minimally implement named e3/e4 functions in `auth_route.py`, `authorization.py`, `manifest.py`,
      `live_boundary.py`, and `coordinator.py`; do not edit `generation_contract.py`.
- [ ] In receipt/readiness/canary/network/material tests, add RED coverage for Receipt v3, ledger/readiness v3,
      canary v3 plus receipt v2 handoff, e4 network/material/config bindings, while v2 historical parsers remain
      byte-compatible.
- [ ] Run the focused command; expected result is failure at the first missing V3 candidate interface.
- [ ] Minimally implement the explicit V3 candidate functions in `adapter.py`, `egress_guard.py`,
      `egress_receipt.py`, `transport_canary.py`, `route_readiness.py`, `readiness_manifest.py`,
      `codex_bridge.py`, `network_policy.py`, `materials.py`, and `config.example.json`.
- [ ] Run the focused command; expected PASS with global lock, Formal deny and all side-effect spies unchanged.
- [ ] Commit this microcycle as `feat(stage-d): prepare e4 downstream candidates`.

### 8.7.2 Dual ledgers, orphan recovery and Canary-to-Screen handoff

- [ ] In the three ledger/Authority test modules, add RED cases for same-root Canary and Screen ledgers,
      dormant/empty/null-permit initialization, active-state v2, exact-one-ordinal orphan recovery, and two-phase
      Canary-close/finalize to Screen-unopened handoff.
- [ ] Add RED crash/replay cases for every prepare/commit/publication prefix; bind schedule, caps
      (Canary 1, Screen 40, generation 41), prior count 1, headers and before/final ledger/history/snapshot/head
      bytes/digests. Reject missing/extra/reordered/version-drifted artifacts and a single active state reused
      across both phases.
- [ ] Run the focused command; expected failure because the current plural in-place recovery and single-phase
      transitions do not provide these contracts.
- [ ] Minimally implement exact `recover_orphan_attempt`, enumeration-only plural recovery,
      `handoff_canary_to_screen`, active-state v2 and the dual-ledger transaction/replay protocol in
      `execution_ledger.py`, `authority_deployment.py` and `completion_authority_service.py`.
- [ ] Run the focused command; expected PASS, including every partial publish, exact replay, foreign journal,
      ancestor/path drift and fail-closed ambiguity case.
- [ ] Commit this microcycle as `feat(stage-d): add e4 dual ledger handoff`.

### 8.7.3 Fixed permit issue event, envelope and sealed type

- [ ] Add RED schema/domain tests for every body/event/envelope/wire field above; cover wrong/missing/extra/order/
      type/version, signer/domain/key/signature, issue-event/head/binding drift, replay, expiry and test-only
      artifacts in production.
- [ ] Add RED append tests for before-write crash, every partial-write prefix, `EINTR`, zero/short write, fsync
      failure, durable-event-before-sign/response crash and restart/retry. Require deterministic byte-identical
      response from the one fsynced event and no duplicate. Reject symlink/FIFO/non-regular leaf, wrong parent or
      leaf owner/mode, `st_nlink!=1`, fd/name inode replacement, truncated/noncanonical tail and namespace drift.
- [ ] Add RED API tests proving public callers cannot inject signer, key, head, clock, verifier, Authority,
      transport, socket, history or a duck/subclass object; private test seams require exact test Authority,
      temporary root and literal `allow_test_seam is True`.
- [ ] Run the focused command; expected failure because the three fixed operations and issue event do not exist.
- [ ] Minimally add the closed schemas and fixed pinned issue/verify operations to
      `completion_authority_service.py` and private production wrappers to `authority_deployment.py`; issue
      event is durable before signing and verify is read-only.
- [ ] Implement exact frozen+slots `E4PhasePermit`; reject public construction, mutation, subclassing and any
      object that is not the exact fixed-wrapper result.
- [ ] Run the focused command; expected PASS for schemas, canonical base64, peer UID, fixed key/socket and zero
      execution-head change during issue/verify.
- [ ] Commit this microcycle as `feat(stage-d): add sealed e4 phase permits`.

### 8.7.4 Head-free intent and unique first reservation

- [ ] Add RED tests for the exact intent schema and one-way dependency. Recursively reject a head representation,
      raw bytes/object/tree, core/prepare/candidate/final/commit/proof field, or reverse digest in the intent/core.
- [ ] Add RED call-chain cases proving authorization → live boundary → coordinator invokes only
      `reserve_first_e4_attempt` for ordinal 1, consumes the exact sealed permit once, and rejects digest-only,
      generic-kind, duck permit, wrong phase/head/schedule/header/host/Authority/nonce/window and replay inputs
      before Adapter/Guard/Popen.
- [ ] Add RED later-reservation cases proving only `reserve_bound_e4_attempt` may use the already-bound digest,
      never consumes again, and generic `reserve_attempt` cannot create the first commit/event/proof.
- [ ] Run the focused command; expected failure because the current public `reserve_attempt(... permit_digest=)`
      is caller-forgeable and has no persisted head-free intent.
- [ ] Minimally implement the two exact public interfaces and private unforgeable digest capability in
      `execution_ledger.py`; wire the fresh verifier order through `authorization.py`, `live_boundary.py`
      and `coordinator.py`.
- [ ] Persist the exact intent sibling before core/prepare; make candidate, state, ledger and marker bind the
      one-way intent/core/previous/reserved chain.
- [ ] Run the focused command; expected PASS for first-consume exactly once and all lock-first effects=0 cases.
- [ ] Commit this microcycle as `feat(stage-d): bind e4 permit on first reservation`.

### 8.7.5 Commit-time validity, history proof and crash recovery

- [ ] Add RED tests for the exact first commit event and serialized commit-time clock check. A permit that expires
      after prepare but before commit must leave only terminal prepare/precommit evidence and must not advance
      execution head, publish final state/ledger, admit ordinal or reach any downstream side effect.
- [ ] Add RED history-operation tests for every exact request/proof field, canonical bytes and fixed private
      retrieval. Reject missing/foreign/incomplete/tampered/forked histories, current head other than H2/C2,
      mismatched intent/core/candidate/previous/reserved/event/permit, caller head/mode/verifier and generic
      transition events.
- [ ] Add RED recovery tests for marker create/write/fsync/link/dir-fsync and journal prepare/commit/publish
      prefixes. Precommit recovery is byte-identical or terminal fail-closed; postcommit recovery must use the
      historical proof, accept a now-expired but commit-time-valid permit, and never fresh-verify or reconsume it.
- [ ] Run the focused command; expected failure because commit-event/history-proof operations are absent.
- [ ] Minimally implement commit-time issue-event relocation and exact commit event in
      `completion_authority_service.py`, fixed history wrapper in `authority_deployment.py`, and
      journal/marker/publication recovery in `execution_ledger.py`.
- [ ] Run the focused command; expected PASS for every crash prefix, exact replay and no-cycle mutation.
- [ ] Commit this microcycle as `feat(stage-d): verify e4 reservation history`.

### 8.7.6 Historical Task8.7-only final lock and exact-equality scope verification

- [ ] Export `TASK8_7_BASE` as the full lowercase 40-hex commit authorized as the Task8.7 starting tree; reject an
      unset/abbreviated/non-commit value and record `git rev-parse "$TASK8_7_BASE^{tree}"` before any gate. Run the
      exact focused 23-module command above with `PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0`, then run:

      ```bash
      : "${TASK8_7_BASE:?exact authorized Task8.7 base commit required}"
      test "$(git rev-parse --verify "$TASK8_7_BASE^{commit}")" = "$TASK8_7_BASE"
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
        -s tools/ghb_phase1b/tests -p 'test_*.py' -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
        tools.ghb_phase1b.tests.test_external_execution_lock \
        tools.ghb_phase1b.tests.test_formal_hard_deny \
        tools.ghb_phase1b.tests.test_stage_d_security_regressions \
        tools.ghb_phase1b.tests.test_e4_phase_security_mutations -v
      ```

      All commands must PASS with Adapter, subprocess, socket, provider, network and model spies at exactly 0.
- [ ] Historical Task8.7 only: run the executable allowlist oracle below. `expected` is the union of the exact
      numbered 18 production and 23 test paths at the start of Task8.7; it must compare equal to the changed paths,
      not merely contain them. This equality oracle is superseded and MUST NOT be reused by reopened Task8.7R,
      whose executable subset oracle is defined below.

      ```bash
      TASK8_7_BASE="$TASK8_7_BASE" python3 - <<'PY'
      import os, subprocess
      plan = open("docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md", encoding="utf-8").read()
      task = plan.split("## Task 8.7", 1)[1].split("## Task 8.8", 1)[0]
      production = task.split("**Files — production allowlist exact 18**", 1)[1].split("**Files — test allowlist exact 23**", 1)[0]
      tests = task.split("**Files — test allowlist exact 23**", 1)[1].split("**Interfaces and exact artifacts**", 1)[0]
      expected = {line.split("`", 2)[1] for line in (production + tests).splitlines() if "`tools/ghb_phase1b/" in line}
      changed = set(subprocess.check_output(
          ["git", "diff", "--name-only", os.environ["TASK8_7_BASE"], "--"], text=True
      ).splitlines())
      assert len(expected) == 41 and changed == expected, (sorted(expected - changed), sorted(changed - expected))
      PY
      test "$(PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
      from tools.ghb_phase1b import generation_contract as g
      print(g.LIVE_SOL_HIGH_GENERATION == g.E3_SOL_HIGH_GENERATION)
      PY
      )" = True
      git diff --exit-code "$TASK8_7_BASE" -- tools/ghb_phase1b/generation_contract.py \
        tools/ghb_phase1b/frozen_inputs.py starter-pack experiments/generic-harness-benchmark
      ```

- [ ] Run `git diff --check`, inspect permit/intent/event/proof type consistency and search for stale
      `first_reservation_transaction_digest`, caller `permit_digest`, generic first
      `transition_kind="reserve_attempt"`, TODO/TBD/placeholder and secret material; expected no stale hit.
- [ ] Obtain fresh independent max review with Spec/Quality PASS and C/H/M=`0/0/0`; otherwise stop.
- [ ] Commit final Task8.7 review fixes, if any, as `fix(stage-d): close e4 downstream preparation`.
- [ ] Preserve the exact reviewed Task8.7 commit/tree as historical evidence；它不再是future Task8.8 direct input，
      必须先通过下述Task8.7R recovery；do not switch `LIVE` and do not perform any external action.

## Task 8.7R：恢复 historical e3 / current e4 public-selector compatibility（reopened / docs review pending）

**Current docs-only review boundary**

The first reopened Task8.7R plan candidate `b4c0f9b7bddeb1fea6e90133dce32ac4e520cbff` / tree
`2bd64173460742d2f2c176e93cb957d427838321` returned independent Spec/Plan FAIL、
Critical/High/Medium=`0/3/0`。All earlier implementation/review/artifact/scope-base identities remain truthful
historical evidence only and are non-authorizing for this recovery or future Task9. This cumulative exact-five
docs fix must receive a fresh context-isolated exact-commit Spec/Plan and Critical/High/Medium=`0/0/0` review before
any local TDD is separately authorized. `LIVE=e3`; runtime/tests、Task8.8
rebuild、Task9、Task10+、push and every external/model action remain blocked/0.

**Files and named-RED scope after separate authorization**

- Maximum write envelope remains the original numbered exact 18 production and 23 test paths above. This is a
  ceiling, not permission to manufacture changes: every changed path must be justified by a named failing RED.
- Confirmed production lower bound exact 11：`auth_route.py`、`authorization.py`、`manifest.py`、
  `live_boundary.py`、`coordinator.py`、`codex_bridge.py`、`egress_guard.py`、`materials.py`、`network_policy.py`、
  `route_readiness.py`、`readiness_manifest.py`。
- Test lower bound contains core paired `test_auth_route.py,test_authorization_packet.py,test_manifest.py,
  test_live_boundary.py,test_coordinator.py` and non-paired callers `test_adapter.py,test_codex_bridge.py,
  test_e4_phase_security_mutations.py,test_egress_guard.py,test_external_execution_lock.py,test_formal_hard_deny.py,
  test_materials.py,test_readiness_manifest.py,test_route_readiness.py`. Any other path under the 23-test ceiling may
  change only after a named failing call-graph test proves necessity.
- `generation_contract.py`、`frozen_inputs.py`、`test_frozen_inputs.py`、starter-pack、benchmark and Task9 selector
  edits remain forbidden; `LIVE_SOL_HIGH_GENERATION=E3_SOL_HIGH_GENERATION` throughout.

**Exact interfaces produced by reopened Task8.7R**

```python
def build_historical_e3_auth_route_contract_v1(
    *, provider_id: str, endpoint_contract_digest: str,
    auth_metadata: Mapping[str, object], provider_home_digest: str,
) -> dict[str, object]: ...

def validate_historical_e3_auth_route_contract_v1(value: object) -> dict[str, object]: ...
def validate_historical_e3_authorization_packet_v1(value: object) -> dict[str, object]: ...
def validate_historical_e3_manifest_v1(value: object) -> dict[str, object]: ...

def validate_historical_e3_live_boundary_v1(
    *, manifest: Mapping[str, object], authorization_packet: Mapping[str, object] | None,
    adapter_argv: Sequence[str],
) -> dict[str, object]: ...

def run_historical_e3_screen_locked_v1(
    *, manifest: Mapping[str, object], adapter: _Adapter, output_root: Path,
    projection_factory: _ProjectionFactory | None = None,
    evaluation_factory: _EvaluationFactory | None = None,
    live_permit: LiveRunPermit | None = None, source_root: Path | None = None,
    transport_canary_report: object = None,
) -> Mapping[str, object]: ...
```

These exact symbols preserve historical parsing/locked behavior only; they do not make e3 live-eligible. Global and
Formal locks stay hard deny. Each historical implementation binds literal `E3_SOL_HIGH_GENERATION` plus its explicit
v1/v2 schemas and never reads mutable/current `LIVE` or a public/current alias. E4 candidate paths call only explicit
e4/v2/v3 functions. Current public names continue pointing to historical implementations until Task9.

**Caller migration and behavioral closure**

- Every historical production/test caller outside final Task9 paired alias tests migrates from mutable public names
  to the exact historical symbols above; an e4 caller instead uses the already explicit e4 candidate symbol and its
  e4 contract. No dual dispatcher may accept both generations through a current public validator.
- RED signature/schema matrix covers each public e3 callable versus e4 candidate: historical fixtures are accepted
  only through historical APIs, e4 fixtures only through e4 APIs, and each opposite generation is rejected.
- RED poison/rebinds every public alias and `LIVE`: historical callers must not invoke public/current or e4 spies;
  e4 callers must not invoke historical spies. This is behavioral evidence, not a tautological source grep.
- Future-selector simulation consumes and rebinds the exact Task9 mapping below, including this exact Auth Route
  source→target list, and runs the complete focused caller matrix without editing selectors on disk:
  - `AUTH_ROUTE_RECORD_TYPE -> _DORMANT_E4_AUTH_ROUTE_RECORD_TYPE`
  - `AUTH_ROUTE_CONTRACT_ID -> _DORMANT_E4_AUTH_ROUTE_CONTRACT_ID`
  - `AUTH_ROUTE_EXPERIMENT_GENERATION -> _DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION`
  - `build_auth_route_contract -> build_e4_auth_route_contract_v2`
  - `validate_auth_route_contract -> validate_e4_auth_route_contract_v2`
  The simulation must remain generation-closed and may not replace this list with a shorthand or inferred targets.

**Executable reopened-scope oracle — lower bound subset changed subset ceiling**

The future implementation sets full lowercase `TASK8_7R_REOPENED_BASE_COMMIT` / `TASK8_7R_REOPENED_BASE_TREE` to
its separately authorized and independently reviewed docs-only base, and sets `TASK8_7R_IMPLEMENTER_REPORT` to the
ignored reopened implementation report. The report contains one JSON object between the exact marker lines
`<!-- TASK8_7R_NAMED_RED_SCOPE_JSON_BEGIN -->` and `<!-- TASK8_7R_NAMED_RED_SCOPE_JSON_END -->`; top-level key
`named_red_by_path` maps every and only changed runtime/test path to an object with non-empty exact fields
`red_id,command,expected_failure` and non-zero integer `observed_exit`. Run this executable oracle:

```bash
: "${TASK8_7R_REOPENED_BASE_COMMIT:?reviewed reopened Task8.7R docs-only base commit required}"
: "${TASK8_7R_REOPENED_BASE_TREE:?reviewed reopened Task8.7R docs-only base tree required}"
: "${TASK8_7R_IMPLEMENTER_REPORT:?ignored reopened Task8.7R implementation report required}"
TASK8_7R_REOPENED_BASE_COMMIT="$TASK8_7R_REOPENED_BASE_COMMIT" \
TASK8_7R_REOPENED_BASE_TREE="$TASK8_7R_REOPENED_BASE_TREE" \
TASK8_7R_IMPLEMENTER_REPORT="$TASK8_7R_IMPLEMENTER_REPORT" python3 - <<'PY'
import json, os, re, subprocess
from pathlib import Path

base = os.environ["TASK8_7R_REOPENED_BASE_COMMIT"]
tree = os.environ["TASK8_7R_REOPENED_BASE_TREE"]
report_path = Path(os.environ["TASK8_7R_IMPLEMENTER_REPORT"])
assert re.fullmatch(r"[0-9a-f]{40}", base) and re.fullmatch(r"[0-9a-f]{40}", tree)
assert subprocess.check_output(["git", "rev-parse", "--verify", f"{base}^{{commit}}"], text=True).strip() == base
assert subprocess.check_output(["git", "rev-parse", f"{base}^{{tree}}"], text=True).strip() == tree

prod_ceiling = {f"tools/ghb_phase1b/{name}" for name in (
    "auth_route.py authorization.py manifest.py live_boundary.py coordinator.py adapter.py egress_guard.py "
    "egress_receipt.py transport_canary.py route_readiness.py readiness_manifest.py codex_bridge.py "
    "network_policy.py materials.py config.example.json execution_ledger.py authority_deployment.py "
    "completion_authority_service.py"
).split()}
test_ceiling = {f"tools/ghb_phase1b/tests/{name}" for name in (
    "test_generation_contract.py test_auth_route.py test_authorization_packet.py test_manifest.py "
    "test_live_boundary.py test_coordinator.py test_adapter.py test_codex_bridge.py test_egress_guard.py "
    "test_egress_integration.py test_egress_receipt_v2.py test_egress_receipt_v3.py test_materials.py "
    "test_route_readiness.py test_readiness_manifest.py test_transport_canary.py "
    "test_stage_d_security_regressions.py test_e4_phase_security_mutations.py "
    "test_external_execution_lock.py test_formal_hard_deny.py test_execution_ledger.py "
    "test_authority_deployment.py test_completion_authority_service.py"
).split()}
prod_lower = {f"tools/ghb_phase1b/{name}" for name in (
    "auth_route.py authorization.py manifest.py live_boundary.py coordinator.py codex_bridge.py egress_guard.py "
    "materials.py network_policy.py route_readiness.py readiness_manifest.py"
).split()}
test_lower = {f"tools/ghb_phase1b/tests/{name}" for name in (
    "test_auth_route.py test_authorization_packet.py test_manifest.py test_live_boundary.py test_coordinator.py "
    "test_adapter.py test_codex_bridge.py test_e4_phase_security_mutations.py test_egress_guard.py "
    "test_external_execution_lock.py test_formal_hard_deny.py test_materials.py test_readiness_manifest.py "
    "test_route_readiness.py"
).split()}
changed = set(subprocess.check_output(["git", "diff", "--name-only", base, "--"], text=True).splitlines())
changed_prod, changed_tests = changed & prod_ceiling, changed & test_ceiling
assert len(prod_ceiling) == 18 and len(prod_lower) == 11 and prod_lower <= changed_prod <= prod_ceiling
assert len(test_ceiling) == 23 and len(test_lower) == 14 and test_lower <= changed_tests <= test_ceiling
changed_runtime_tests = {path for path in changed if path.startswith("tools/ghb_phase1b/")}
assert changed_runtime_tests == changed_prod | changed_tests

text = report_path.read_text(encoding="utf-8")
begin, end = "<!-- TASK8_7R_NAMED_RED_SCOPE_JSON_BEGIN -->", "<!-- TASK8_7R_NAMED_RED_SCOPE_JSON_END -->"
record = json.loads(text.split(begin, 1)[1].split(end, 1)[0])
named = record["named_red_by_path"]
assert set(named) == changed_runtime_tests
for path, red in named.items():
    assert set(red) == {"red_id", "command", "expected_failure", "observed_exit"}, path
    assert all(isinstance(red[key], str) and red[key] for key in ("red_id", "command", "expected_failure"))
    assert isinstance(red["observed_exit"], int) and not isinstance(red["observed_exit"], bool)
    assert red["observed_exit"] != 0
PY
git diff --exit-code "$TASK8_7R_REOPENED_BASE_COMMIT" -- \
  tools/ghb_phase1b/generation_contract.py tools/ghb_phase1b/frozen_inputs.py \
  tools/ghb_phase1b/tests/test_frozen_inputs.py starter-pack experiments/generic-harness-benchmark
```

The historical Task8.7 `changed == exact 18+23` oracle is forbidden here. A missing lower-bound path, a changed
path above the historical ceiling, an unnamed/non-failing RED, or any other runtime/test/forbidden diff stops the
implementation and review.

**Exact TDD and review order**

1. This docs chain receives a fresh context-isolated review with zero Critical/High；a sole non-load-bearing status
   Medium may be explicitly deferred by the user. The reviewed `d9c58e6` boundary meets that rule (`0/0/1`).
2. RED historical-`LIVE` independence for all six exact historical symbols and the v2 readiness paths.
3. RED callable-signature/schema matrix, public-alias poisoning and future-selector simulation across all confirmed
   non-paired callers.
4. GREEN exact historical functions plus caller migration within the original 18/23 ceiling；keep `LIVE=e3` and do
   not edit Task9 selectors.
5. Run original focused23, full discovery, security47, compile/diff/exact-scope/side-effect-zero and obtain a fresh
   independent implementation review `0/0/0`; otherwise stop.
6. Because at least `authorization.py`、`live_boundary.py` and `coordinator.py` selector-owner blobs change, rebuild
   and review a new Task8.8 baseline from the new implementation tree. `bc6689c`/`dcd81def` remains historical only.
7. Create/review a new docs-only Task9 scope base; `83bedc4`/`7ab3b914` remains historical only.
8. Start Task9 from scratch. Saved diagnostic patch/report may prove conflict history but may not be implementation
   input, artifact seed or authority. Tests/generator precede the exact mapping, which is the last runtime/test edit;
   post-switch checks are read-only.

### Task 8.7R-T：闭合 Transport Canary historical e3/v2 与真实 e4/v3 runner（final bounded addendum）

**Why this addendum is load-bearing**

The reviewed selector-compatibility implementation remains accepted for its exact scope. This addendum does not
reopen those paths. A fresh Task9 candidate reached the local exact gate but full discovery failed only after
`run_transport_canary` followed mutable `LIVE=e4` into an execution stack that still binds `LiveRunPermit`,
`EgressAttemptBinding` v2, egress receipt v2 and transport report/receipt v2/v1. Existing e4 report/receipt validators
and `_run_dormant_e4_locked_adapter` are validation/fake seams, not a production runner. Task13 therefore cannot be
source-none until the following explicit runners and their real adapter/ledger/persistence path exist and pass an
independent implementation review.

**Exact interfaces**

```python
def run_historical_e3_transport_canary_v2(
    *,
    adapter: AuthorizedCommandAdapter,
    permit: LiveRunPermit,
    root: Path,
    experiment_generation: str,
    source_root: Path,
) -> TransportCanaryResult: ...

def run_e4_transport_canary_v3(
    *,
    adapter: CommandAdapter,
    phase_permit: E4PhasePermit,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
    verification_time_utc: str,
    lock_root: Path,
    ledger_root: Path,
    evidence_root: TrialEvidenceRoot,
    source_root: Path,
) -> E4TransportCanaryResult: ...
```

Before Task9, `run_transport_canary` is an ordinary identity alias of
`run_historical_e3_transport_canary_v2`. Task9's seventh and last selector rebinds it to
`run_e4_transport_canary_v3`. There is no public dual-generation dispatcher and neither runner accepts a caller
mode/version callback. A module-private `_run_transport_canary_core` may share only root/workspace creation, one
adapter invocation and normalized stdout/stderr/outcome mechanics. Generation/schema selection, permit/ledger
binding, egress guard/receipt, report/receipt construction and persistence remain in exact generation-specific
closures; any private strategy object must be an exact module singleton unavailable to callers.

The e4 runner must validate the exact sealed `E4PhasePermit` and authorization context, validate the supplied
`TrialEvidenceRoot`, and prove that the canonical authorization-packet bytes digest equals the sealed permit
`signed_body.authorization_record_digest`. It internally recomputes the packet's authorization-scope digest for
the fixed validator; no digest is accepted from the caller, including a self-consistent alternate packet/digest pair.
It then reads the already-reserved Canary slot 1 created by Task13's sole `reserve_first_e4_attempt` call and derives
`EgressAttemptBindingV3` from the sealed permit, reservation ordinal, exact evidence root/trial/call identity and the
canonical reserved ledger `self_digest`. The binding and egress-receipt-v3 add the exact field
`reserved_generation_phase_ledger_digest`; it is the post-reservation/pre-start digest and cannot be supplied by the
caller. The runner may not accept caller-supplied generation, ordinal, any digest, attempt binding or receipt, and
it may not create a second reservation. Before any process/guard effect it proves the reservation is ordinal 1 for
the Canary slot and the same permit/evidence root.

The sealed production adapter entry independently re-reads that reservation. After every sandbox、bridge、route and
egress-guard preflight succeeds, its final action immediately before `subprocess.Popen` is exactly one internal
`mark_invocation_started(... attempt_ordinal=1)` call. No caller callback、result or flag controls this transition.
Failures before the mark commit the typed pre-Popen outcome with `invocation_started=False`/`popen_attempted=False`
and do not increment the conservative count. Once the mark persists, a crash before/during `Popen`, `Popen` raising,
or child failure is conservatively committed with `invocation_started=True`/`popen_attempted=True`; the mark cannot
be reverted and the runner never retries. The production adapter seam uses the V3 binding, e4 guard policy,
receipt-v3 validation and `persist_egress_receipt_v3`; the old dormant fake result seam cannot stand in for this path.

The egress receipt v3 binds the reserved-ledger digest above. After the adapter result, the runner commits exactly
the same ordinal through `commit_attempt`; the returned committed ledger `self_digest` is the sole
`generation_phase_ledger_digest` stored in the `stage-d-transport-canary-v3` report and
`stage-d-transport-canary-receipt-v2`. Reservation、start-mark and committed digests are distinct and may not be
substituted. The runner atomically persists/re-reads exactly one egress receipt, report and transport receipt, each
bound to the same attempt and appropriate ledger state.

**Exact bounded scope and TDD**

- Production lower bound: `tools/ghb_phase1b/transport_canary.py`, `adapter.py`, `egress_guard.py`,
  `egress_receipt.py`.
- Test lower bound: `test_transport_canary.py`, `test_adapter.py`, `test_egress_guard.py`,
  `test_egress_receipt_v3.py`, `test_egress_integration.py`, `test_e4_phase_security_mutations.py`.
- `authorization.py`, `live_boundary.py`, `coordinator.py`, `execution_ledger.py` and their tests
  are read-only unless a named failing call-graph RED proves that an already specified sealed input or transition
  cannot be formed. Such an expansion must remain inside the existing Task8.7 exact 18/23 ceiling and be recorded
  path-for-path in the ignored implementation report. `generation_contract.py`, Task9 selectors, freeze artifacts,
  starter-pack and benchmark remain forbidden; `LIVE=e3` throughout.
- RED first: historical runner survives public alias/LIVE poisoning and emits only e3 report-v2/receipt-v1 plus
  egress receipt v2; e4 runner rejects loose/mismatched permit, packet, root, slot, ordinal, reserved-ledger digest
  and V2 binding before guard/Popen, including a caller's self-consistent alternate packet/digest pair. Order spies
  prove every preflight failure occurs before mark, the mark is the final pre-Popen action, mark-after/pre-Popen
  crash and `Popen` exceptions count conservatively, and there is exactly one mark and one commit. Real e4 control
  produces report-v3, transport receipt-v2 and egress receipt-v3, commits ordinal 1, never reserves a second ordinal,
  persists each exactly once and leaves all external spies zero in locked/negative cases.
- GREEN minimally replaces the dormant V3 packaging seam with a sealed production adapter entry while preserving
  the explicit historical runner byte behavior. Run the changed tests, existing focused23, full discovery,
  security suite, compile/diff/scope/side-effect gates and one fresh context-isolated Spec/Quality review
  C/H/M=`0/0/0`. Any missing real V3 receipt, loose caller digest, duplicate reservation/commit/persistence, source
  switch or hidden fake result stops before Task8.8.

After that single review, rebuild Task8.8 once from the reviewed addendum tree with 7 immutable + 4 selectors, then
create/review one new Task9 scope base and proceed directly to the seven-selector Task9 exact-ten gate.

## Task 8.8：从 reviewed Task8.7R tree 重新冻结 exact 11-owner closure

**Historical implementation/review boundary — superseded for future Task9**

Task8.8 v3 exact `d3081a823f92cf6adaf8458178f10ccd8ea8cb54` / tree
`86a180ed65ee2e97b25620126c5587935a835cdb` completed fresh independent Spec/Quality PASS、
Critical/High/Medium=`0/0/0`; its six-field closure digest is
`sha256:35d4eccc1553aa9ee59fdd339bb4ea4e7a0bd10512aedb1efd005d9488a74571`. The later Task9 full-discovery
Transport Canary failure does not rewrite that historical verdict, but it proves `transport_canary.py` cannot remain
immutable. That baseline and its scope base `50cde356` are therefore non-authorizing for future Task9. A final
Task8.8 baseline may be built only after Task8.7R-T implementation and review `0/0/0`.

**Files after separate implementation authorization**

Tracked write scope is mandatory exact six because the owner partition changes from historical 8+3 to final 7+4:

- Modify: `tools/ghb_phase1b/frozen_inputs.py`
- Modify: `tools/ghb_phase1b/tests/test_frozen_inputs.py`
- Modify: `docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

The `frozen_inputs.py` change is semantic only: exact partition 7+4 and its validators. No other production behavior
may change. No-op、comment-only、whitespace-only、format-only or metadata-only changes remain prohibited. Ignored
handoff files remain `task-8.8-brief.md` and `task-8.8-report.md`.

**Input/output contract**

There are two deliberately distinct, future-parameterized bases:

1. `TASK8_7R_REVIEWED_COMMIT` / `TASK8_7R_REVIEWED_TREE` must be set to the exact future independently reviewed
   Task8.7R-T implementation commit/tree. They are the sole raw Git-object source for the six-field closure
   artifact and independent raw oracle, never the changed-path base or eventual Task8.8 direct parent. No historical
   Task8.7R identity may populate or authorize these variables.
2. `TASK8_8_SCOPE_BASE_COMMIT` / `TASK8_8_SCOPE_BASE_TREE` identify a future independently reviewed docs-only
   successor. That commit must descend from the future Task8.7R reviewed implementation commit through an explicitly
   enumerated docs-only chain, resolve to the supplied tree, be the exact clean `HEAD` before implementation, and
   become the eventual Task8.8 commit's exact direct parent. Comparing it to `$TASK8_7R_REVIEWED_COMMIT` is permitted
   only after proving zero diff for all `tools/ghb_phase1b`, the old Task8.8 artifact, the exact 11 owners,
   `starter-pack`, and `experiments/generic-harness-benchmark`.

Dirty worktree、unreviewed/abbreviated/mismatched scope base、historical Task8.6 `e8356e56` baseline, and old Task8.8
`d6194a0`/`32cdbb6` are rejected for future Task9. Read artifact inputs only from the fixed Task8.7R Git object-database
raw blobs with exact mode `100644`. The closure `files` array must use the literal `_STAGE_D_PROTOCOL_OWNER_PATHS`
order already frozen in `frozen_inputs.py`, exactly as follows (it is deliberately not alphabetically sorted):

```text
tools/ghb_phase1b/external_execution_lock.py
tools/ghb_phase1b/execution_ledger.py
tools/ghb_phase1b/generation_termination.py
tools/ghb_phase1b/completion_authority_service.py
tools/ghb_phase1b/authority_deployment.py
tools/ghb_phase1b/authority_deployment_cli.py
tools/ghb_phase1b/authorization.py
tools/ghb_phase1b/live_boundary.py
tools/ghb_phase1b/coordinator.py
tools/ghb_phase1b/adapter.py
tools/ghb_phase1b/transport_canary.py
```

The canonical closure record stays non-self-referential. The tracked artifact exact top-level fields remain
`record_type, schema_version, protocol_closure_record, protocol_closure_digest, immutable_owner_paths,
selector_owner_paths`; it contains no own commit/tree/OID. The partition is exact 7 immutable owners
(`external_execution_lock.py, execution_ledger.py, generation_termination.py,
completion_authority_service.py, authority_deployment.py, authority_deployment_cli.py, adapter.py`) plus exact 4
selectors (`authorization.py, live_boundary.py, coordinator.py, transport_canary.py`), each partition retaining the
literal owner-order projection. Only Task9's four-entry selector-change array is independently sorted
lexicographically by `path`: `authorization.py, coordinator.py, live_boundary.py, transport_canary.py`.

- [ ] After the scope-plan commit has fresh review `0/0/0` and a separate implementation authorization, confirm clean
      `HEAD == TASK8_8_SCOPE_BASE_COMMIT`, exact tree equality, the explicit docs-only ancestry chain, and protected
      zero diff relative to Task8.7R. The preserved ignored RED patch remains non-authoritative and must not be
      replayed before those gates close.
- [ ] Add RED tests that recompute all 11 entries from the exact reviewed Task8.7R tree and reject worktree bytes,
      wrong mode/type/path/literal-order/OID, missing/extra owner, alphabetic reordering, symlink, historical Task8.6 baseline and any artifact
      carrying its own commit/tree/OID.
- [ ] Add a nested owner-constant mutation and prove the raw-blob digest changes; add a second implementation
      recompute that shares neither production parser nor emitted record object.
- [ ] Run `python3 -m unittest tools.ghb_phase1b.tests.test_frozen_inputs`; expected failure because the
      post-migration reviewed baseline is not yet recorded.
- [ ] Generate the six-field tracked artifact from the exact reviewed Task8.7R commit tree.
- [ ] Change the production emitter and its independent test oracle from exact 8+3 to exact 7+4. RED must reject the
      old partition, missing/extra/reordered selector paths and treating `transport_canary.py` as immutable. Generate
      the artifact only after this RED, then rerun the same raw-object and emitter equality tests GREEN.
- [ ] Set `TASK8_7R_REVIEWED_COMMIT` to the full lowercase reviewed Task8.7R commit and
      `TASK8_7R_REVIEWED_TREE` to its exact tree; reject unset/abbreviated/unreviewed/mismatched inputs. Run this
      exact gate (the named test builds its expected value from independent raw `git cat-file` parsing before
      comparing both artifact and production emitter to that oracle):

      ```bash
      : "${TASK8_7R_REVIEWED_COMMIT:?reviewed Task8.7R commit required}"
      : "${TASK8_7R_REVIEWED_TREE:?reviewed Task8.7R tree required}"
      test "$(git rev-parse --verify "$TASK8_7R_REVIEWED_COMMIT^{commit}")" = "$TASK8_7R_REVIEWED_COMMIT"
      test "$(git rev-parse "$TASK8_7R_REVIEWED_COMMIT^{tree}")" = "$TASK8_7R_REVIEWED_TREE"
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
        TASK8_7R_REVIEWED_COMMIT="$TASK8_7R_REVIEWED_COMMIT" TASK8_7R_REVIEWED_TREE="$TASK8_7R_REVIEWED_TREE" \
        python3 -m unittest tools.ghb_phase1b.tests.test_frozen_inputs -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
        TASK8_7R_REVIEWED_COMMIT="$TASK8_7R_REVIEWED_COMMIT" TASK8_7R_REVIEWED_TREE="$TASK8_7R_REVIEWED_TREE" \
        python3 -m unittest \
        tools.ghb_phase1b.tests.test_frozen_inputs.Task88ProtocolClosureTests.test_independent_git_object_recompute -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
        -s tools/ghb_phase1b/tests -p 'test_*.py' -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
        tools.ghb_phase1b.tests.test_external_execution_lock \
        tools.ghb_phase1b.tests.test_formal_hard_deny \
        tools.ghb_phase1b.tests.test_stage_d_security_regressions \
        tools.ghb_phase1b.tests.test_e4_phase_security_mutations -v
      ```

      Expected PASS with exact literal 11-owner order, exact 7/4 projection, `LIVE=e3`, global/Formal locks and
      runtime side effects 0.
- [ ] Run the exact scope/diff gate:

      ```bash
      set -euo pipefail
      git diff --check
      : "${TASK8_8_SCOPE_BASE_COMMIT:?reviewed Task8.8 docs-only scope base required}"
      : "${TASK8_8_SCOPE_BASE_TREE:?reviewed Task8.8 docs-only scope tree required}"
      test "$(git rev-parse --verify "$TASK8_8_SCOPE_BASE_COMMIT^{commit}")" = "$TASK8_8_SCOPE_BASE_COMMIT"
      test "$(git rev-parse "$TASK8_8_SCOPE_BASE_COMMIT^{tree}")" = "$TASK8_8_SCOPE_BASE_TREE"
      test "$(git rev-parse HEAD)" = "$TASK8_8_SCOPE_BASE_COMMIT"
      printf '%s\n' docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md \
        docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md \
        findings.md progress.md task_plan.md | sort > /tmp/task8-8.docs-chain.allowed

      git merge-base --is-ancestor "$TASK8_7R_REVIEWED_COMMIT" "$TASK8_8_SCOPE_BASE_COMMIT"
      mapfile -t task8_8_docs_chain < <(
        git rev-list --reverse --ancestry-path \
          "$TASK8_7R_REVIEWED_COMMIT..$TASK8_8_SCOPE_BASE_COMMIT"
      )
      test "${#task8_8_docs_chain[@]}" -gt 0
      task8_8_previous="$TASK8_7R_REVIEWED_COMMIT"
      for task8_8_commit in "${task8_8_docs_chain[@]}"; do
        read -r task8_8_resolved task8_8_parent task8_8_extra <<< "$(
          git rev-list --parents -n 1 "$task8_8_commit"
        )"
        test "$task8_8_resolved" = "$task8_8_commit"
        test -n "${task8_8_parent:-}"
        test -z "${task8_8_extra:-}"
        test "$task8_8_parent" = "$task8_8_previous"
        git diff --name-only "$task8_8_parent" "$task8_8_commit" -- | sort -u \
          > /tmp/task8-8.docs-chain.step.actual
        test -s /tmp/task8-8.docs-chain.step.actual
        comm -23 /tmp/task8-8.docs-chain.step.actual /tmp/task8-8.docs-chain.allowed \
          > /tmp/task8-8.docs-chain.step.unexpected
        test ! -s /tmp/task8-8.docs-chain.step.unexpected
        task8_8_previous="$task8_8_commit"
      done
      test "$task8_8_previous" = "$TASK8_8_SCOPE_BASE_COMMIT"

      git diff --name-only "$TASK8_7R_REVIEWED_COMMIT" "$TASK8_8_SCOPE_BASE_COMMIT" -- | sort \
        > /tmp/task8-8.docs-chain.actual
      comm -23 /tmp/task8-8.docs-chain.actual /tmp/task8-8.docs-chain.allowed > /tmp/task8-8.docs-chain.unexpected
      test ! -s /tmp/task8-8.docs-chain.unexpected
      git diff --exit-code "$TASK8_7R_REVIEWED_COMMIT" "$TASK8_8_SCOPE_BASE_COMMIT" -- \
        tools/ghb_phase1b docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json \
        starter-pack experiments/generic-harness-benchmark
      git diff --name-only "$TASK8_8_SCOPE_BASE_COMMIT" -- | sort > /tmp/task8-8.actual
      printf '%s\n' docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json \
        findings.md progress.md task_plan.md tools/ghb_phase1b/frozen_inputs.py \
        tools/ghb_phase1b/tests/test_frozen_inputs.py | sort > /tmp/task8-8.expected
      diff -u /tmp/task8-8.expected /tmp/task8-8.actual
      git diff --exit-code "$TASK8_8_SCOPE_BASE_COMMIT" -- tools/ghb_phase1b/generation_contract.py \
        starter-pack experiments/generic-harness-benchmark
      ```

      Also scan the tracked artifact recursively for own commit/tree/OID fields and reject a source switch or any
      external action.
- [ ] Obtain independent max review C/H/M=`0/0/0`; otherwise stop before Task9.
- [ ] Commit exact reviewed baseline as `docs(stage-d): freeze postmigration protocol closure`.
- [ ] Verify the new commit's exact first parent equals `TASK8_8_SCOPE_BASE_COMMIT` and its changed paths equal the
      mandatory exact-six set with
      `test "$(git rev-parse HEAD^)" = "$TASK8_8_SCOPE_BASE_COMMIT"` and the same name-only comparison；otherwise
      reject the commit.
- [ ] Record that commit OID and `commit^{tree}` in the ignored Task8.8 report for Task9 review input only; never
      add Task8.8 own identity to its tracked artifact.

## Task 9：最终只切七个 public selectors/aliases，并冻结 exact-eight binding

**Current authorization boundary:** final Task8.7R-T `923efcc` and final Task8.8 `a403161` each passed fresh exact
review `0/0/0`. Only a single docs-only Task9 scope-base commit changing this active plan and root three is now
authorized. Task9 runtime/tests/artifacts remain unauthorized until that exact scope base passes fresh review
`0/0/0`；`LIVE=e3`. Historical Task8.8/scope-base identities and old Task9 artifacts/reports/patches may prove history
only and must not be input、seed or authority.

**Exact final public mapping — last Task9 runtime/test edit**

1. `generation_contract.LIVE_SOL_HIGH_GENERATION = E4_SOL_HIGH_GENERATION`.
2. `auth_route` uses this exact source→target list:
   - `AUTH_ROUTE_RECORD_TYPE -> _DORMANT_E4_AUTH_ROUTE_RECORD_TYPE`
   - `AUTH_ROUTE_CONTRACT_ID -> _DORMANT_E4_AUTH_ROUTE_CONTRACT_ID`
   - `AUTH_ROUTE_EXPERIMENT_GENERATION -> _DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION`
   - `build_auth_route_contract -> build_e4_auth_route_contract_v2`
   - `validate_auth_route_contract -> validate_e4_auth_route_contract_v2`
3. `authorization.validate_authorization_packet = validate_e4_authorization_packet_v2`.
4. `manifest.validate_manifest = validate_e4_manifest_v2`.
5. `live_boundary.validate_live_boundary = validate_e4_boundary_candidate_v2`.
6. `coordinator.run_screen = run_e4_downstream_candidate_v3`.
7. `transport_canary.run_transport_canary = run_e4_transport_canary_v3`.

This intentionally changes public callable signatures. By Task9, every historical/non-current caller must use the
exact historical symbols and every e4 caller must supply the e4 contract. A dual e3/e4 dispatcher is prohibited.

**Files — exact final selector edit**

- Modify: `tools/ghb_phase1b/generation_contract.py`
- Modify: `tools/ghb_phase1b/auth_route.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/transport_canary.py`

**Files — paired tests and one freeze gate**

- Modify: `tools/ghb_phase1b/tests/test_generation_contract.py`
- Modify: `tools/ghb_phase1b/tests/test_auth_route.py`
- Modify: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Modify: `tools/ghb_phase1b/tests/test_manifest.py`
- Modify: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Modify: `tools/ghb_phase1b/tests/test_coordinator.py`
- Modify: `tools/ghb_phase1b/tests/test_egress_integration.py`
- Modify: `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`
- Modify: `tools/ghb_phase1b/tests/test_transport_canary.py`
- Create exactly one independent freeze gate: `tools/ghb_phase1b/tests/test_task9_freeze.py`
- Create: `docs/superpowers/scripts/stage_d_e4_task9_freeze.py` — artifact generator only, outside production closure
- Create: `docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json`
- Create: `docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json`
- Create: `docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json`
- Create: `docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Modify ignored: `.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-9-report.md`

**Exact schedule and ledger-header freeze contracts**

All four Task9 JSON artifacts use UTF-8 canonical JSON with `sort_keys=True,separators=(",",":"),
ensure_ascii=False,allow_nan=False` and no trailing LF. The generator must call
`build_candidate_screen_schedule(generation=E4_SOL_HIGH_GENERATION,tasks=DEFAULT_TASKS,arms=DEFAULT_ARMS)`, validate
the returned value with `validate_candidate_screen_schedule`, and compare its exact canonical bytes with a second
fresh reconstruction. It must not accept a candidate file, cached object or previous artifact as input.

`stage-d-e4-task9-screen-schedule-freeze.json` is exact
`stage_d_e4_task9_screen_schedule_freeze_v1`, version exact integer 1, with lexicographic fields:

```text
authorization_phase
candidate_schedule
candidate_schedule_record_digest
experiment_generation
record_type
schedule_digest
schema_version
self_digest
slot_count
```

`authorization_phase=screen`, generation is exact e4, and `slot_count=40`. `candidate_schedule` is the exact fresh
Task4 `stage_d_screen_candidate_schedule_v1` object; its existing `candidate-not-finally-frozen` marker is retained
as source provenance while this outer reviewed record is the final freeze. Its 40 slots must be unique and retain
the Task4 task-major `DEFAULT_TASKS` then `DEFAULT_ARMS` order and exact decision-contract bytes.
`candidate_schedule_record_digest` hashes the full nested canonical object, `schedule_digest` equals the nested
validated schedule digest, and `self_digest` hashes the outer exact object with only `self_digest` omitted.

Each `*-ledger-header.json` is exact `stage_d_e4_task9_ledger_header_freeze_v1`, version exact integer 1, with
lexicographic fields:

```text
authorization_phase
first_reservation_intent_digest
issue_event_digest
ledger_header
ledger_header_digest
permit_consume_marker_self_digest
permit_digest
phase_id
phase_state
record_type
schema_version
self_digest
```

The nested `ledger_header` is the existing exact `stage_d_generation_phase_execution_ledger_header_v1` closed
object. `ledger_header_digest` equals its validated `self_digest`; outer `self_digest` hashes the outer object with
only itself omitted. Both outer records have `phase_state=unopened` and the four permit/issue/intent/marker fields
exact JSON null. Canary is exact phase/ID `canary` /
`ghb-stage-d-g10-gpt-5p6-sol-high-e4/canary`, one exact slot
`ghb-stage-d-g10-gpt-5p6-sol-high-e4/canary/1`, phase cap 1, prior generation count 0, attempt cap 1 and replacement
cap 0. Screen is exact phase/ID `screen` / `ghb-stage-d-g10-gpt-5p6-sol-high-e4/screen`, the exact 40 frozen slot
IDs from the schedule artifact, phase cap 40, prior generation count 1, attempt cap 80 and replacement cap 1.
Both nested headers have `generation_model_call_cap=41`, `dormant_only=true`; Screen `schedule_digest` equals the
schedule freeze value, while Canary digest is independently rebuilt from exact canonical
`{"authorization_phase":"canary","schedule_slots":["ghb-stage-d-g10-gpt-5p6-sol-high-e4/canary/1"]}`.
Missing/extra/order/type/version/digest/slot/cap/prior/phase-ID/nullability drift is a hard failure. Task12 may consume
only these three reviewed schedule/header artifacts and must reconstruct and revalidate them; it may not rebuild
from an unreviewed worktree candidate or trust artifact claims without recomputation.

**Exact-eight contract**

The evidence baseline is the exact independently reviewed Task8.8 commit/tree and six-field artifact. A later
docs-only prerequisite/scope-baseline commit MUST NOT replace that Task8.8 identity in the tracked artifact. Before
Task9 starts, independently review exact `TASK9_SCOPE_BASE_COMMIT` / `TASK9_SCOPE_BASE_TREE`: it must descend from the
reviewed Task8.8 commit through a linear single-parent chain whose every non-empty step changes only the active plan
and root three. The cumulative diff must contain exactly those four documents. It must leave the Task8.8 tracked
artifact and all `tools/ghb_phase1b` bytes unchanged, and reproduce all 11 owner raw blobs from Task8.8. It remains the
exact `HEAD` throughout the uncommitted Task9 implementation and becomes the Task9 freeze commit's direct parent. The
Task9 tracked artifact
has exactly these fields and no Task9 own commit/tree/OID:

```text
task8_8_baseline_commit_oid
task8_8_baseline_tree_oid
task8_8_baseline_protocol_closure_record
task8_8_baseline_protocol_closure_digest
task9_selector_change_record
task9_selector_change_digest
task9_post_switch_protocol_closure_record
task9_post_switch_protocol_closure_digest
```

The first two fields must equal the reviewed Task8.8 commit and `commit^{tree}`; recomputation from that exact tree
must equal its next two fields. Seven immutable owner raw blobs must be byte-identical to Task8.8. The four selector
entries are closed canonical JSON
`[{path,before_size,before_sha256,after_size,after_sha256}]`, lexicographically sorted by path, UTF-8 canonical
JSON and SHA-256. Their exact path order is `tools/ghb_phase1b/authorization.py`,
`tools/ghb_phase1b/coordinator.py`, `tools/ghb_phase1b/live_boundary.py`,
`tools/ghb_phase1b/transport_canary.py`; this lexicographic change-array order is the only order that differs from
`_STAGE_D_PROTOCOL_OWNER_PATHS`. Baseline and post-switch closure records/digests
are both bound but are not required to be equal.
The artifact cannot include its own staged tree, post-switch tree, freeze commit or any indirect own identity.

Generator/test semantic `SOURCE_FIELDS` 必须是下列 exact lexicographic tuple；不得按 payload 的叙述顺序或
旧 candidate iteration order 比较：

```text
task8_8_baseline_commit_oid
task8_8_baseline_protocol_closure_digest
task8_8_baseline_protocol_closure_record
task8_8_baseline_tree_oid
task9_post_switch_protocol_closure_digest
task9_post_switch_protocol_closure_record
task9_selector_change_digest
task9_selector_change_record
```

- [ ] RED: update only the nine paired test modules plus the chosen single freeze-test module to require the exact
      final mapping above, retain exact historical e3 APIs/fixtures, and reject mixed generation/V2/V3 objects and
      any current public validator that dispatches both generations.
      In `test_egress_integration.py` and `test_stage_d_security_regressions.py`, change only the respective public
      `LIVE` selector oracle from e3 to e4; retain their explicit historical e3 fixtures and regressions.
- [ ] RED: require exact reviewed Task8.8 commit/tree provenance, 7 immutable zero diff, exact 4 selector changes,
      exact-eight schema and independent raw-blob recompute. Reject wrong/unreviewed baseline commit, commit/tree
      mismatch, record from another tree, literal owner-order drift, missing/extra/reordered selector entry and any
      own-OID field.
- [ ] RED in `test_task9_freeze.py`: independently rebuild the Task4 candidate and both exact headers; reject a
      trusted/cached candidate, non-unique/not-40/task-arm reorder, slot/decision-contract drift, wrong phase ID,
      cap/prior/generation/null-permit drift, unknown/missing/reordered field and every digest mismatch.
- [ ] Run the exact ten test modules with reviewed Task8.8 commit/tree environment; expected failure because
      `LIVE` and aliases still select e3 and the four freeze artifacts do not exist.
- [ ] Pre-switch prerequisite: rerun the reopened Task8.7R complete caller matrix with every future public symbol
      rebound in memory to its exact e4 target. All historical/non-current callers must already use explicit
      historical symbols and all e4 callers explicit candidates; any mutable public caller or cross-generation spy
      hit reopens Task8.7R and blocks this Task.
- [ ] GREEN: change only the exact mappings in the seven production selector-owner files; do not change deep V3 logic, ledger, Authority,
      adapter, transport, closure machinery or any runtime/test file outside the exact lists above.
- [ ] Before the source switch, add the generator and all paired/freeze tests, including the corrected lexicographic
      `SOURCE_FIELDS`; prove their RED state against the new reviewed scope-base. Then make the exact public mapping the
      last runtime/test edit. Set the two environment variables to the full lowercase independently reviewed
      Task8.8 commit and its exact tree, and generate all four artifacts:

      ```bash
      : "${TASK8_8_REVIEWED_COMMIT:?reviewed Task8.8 commit required}"
      : "${TASK8_8_REVIEWED_TREE:?reviewed Task8.8 tree required}"
      test "$(git rev-parse --verify "$TASK8_8_REVIEWED_COMMIT^{commit}")" = "$TASK8_8_REVIEWED_COMMIT"
      test "$(git rev-parse "$TASK8_8_REVIEWED_COMMIT^{tree}")" = "$TASK8_8_REVIEWED_TREE"
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 \
        docs/superpowers/scripts/stage_d_e4_task9_freeze.py \
        --source-root "$PWD" --task8-8-commit "$TASK8_8_REVIEWED_COMMIT" \
        --task8-8-tree "$TASK8_8_REVIEWED_TREE" \
        --output-dir docs/superpowers/evidence
      ```

      The script refuses dirty selector/index drift, validates the staged tree without storing its OID, rebuilds
      the candidate rather than reading one, writes canonical bytes atomically, and performs no import-time or
      external side effect.
- [ ] Run the exact final gate and independent raw-object/artifact recompute:

      ```bash
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
        TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
        python3 -m unittest \
        tools.ghb_phase1b.tests.test_generation_contract \
        tools.ghb_phase1b.tests.test_auth_route \
        tools.ghb_phase1b.tests.test_authorization_packet \
        tools.ghb_phase1b.tests.test_manifest \
        tools.ghb_phase1b.tests.test_live_boundary \
        tools.ghb_phase1b.tests.test_coordinator \
        tools.ghb_phase1b.tests.test_egress_integration \
        tools.ghb_phase1b.tests.test_stage_d_security_regressions \
        tools.ghb_phase1b.tests.test_transport_canary \
        tools.ghb_phase1b.tests.test_task9_freeze -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
        TASK8_8_REVIEWED_COMMIT="$TASK8_8_REVIEWED_COMMIT" TASK8_8_REVIEWED_TREE="$TASK8_8_REVIEWED_TREE" \
        python3 -m unittest \
        tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest discover \
        -s tools/ghb_phase1b/tests -p 'test_*.py' -v
      PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -m unittest \
        tools.ghb_phase1b.tests.test_external_execution_lock \
        tools.ghb_phase1b.tests.test_formal_hard_deny \
        tools.ghb_phase1b.tests.test_stage_d_security_regressions \
        tools.ghb_phase1b.tests.test_e4_phase_security_mutations -v
      ```

      Expected PASS, `LIVE=e4`, e3 historical-only, authority execution still locked and all Adapter/subprocess/
      socket/provider/network/model side effects exactly 0.
- [ ] Verify exact 7 immutable owner byte zero-diff and exact 4 selector canonical diff; fail on any fifth selector
      mutation even if the resulting closure digest is internally consistent.
- [ ] Make the source switch the last runtime/test edit. After that point run only read-only checks and docs/report
      updates; any runtime/test byte change invalidates the freeze and restarts Task9.
- [ ] Run `git diff --check`, tracked-artifact recursive own-identity scan, secret scan, and this exact scope oracle:

      ```bash
      : "${TASK9_SCOPE_BASE_COMMIT:?reviewed Task9 scope-base commit required}"
      : "${TASK9_SCOPE_BASE_TREE:?reviewed Task9 scope-base tree required}"
      test "$(git rev-parse --verify "$TASK9_SCOPE_BASE_COMMIT^{commit}")" = "$TASK9_SCOPE_BASE_COMMIT"
      test "$(git rev-parse "$TASK9_SCOPE_BASE_COMMIT^{tree}")" = "$TASK9_SCOPE_BASE_TREE"
      test "$(git rev-parse HEAD)" = "$TASK9_SCOPE_BASE_COMMIT"
      git merge-base --is-ancestor "$TASK8_8_REVIEWED_COMMIT" "$TASK9_SCOPE_BASE_COMMIT"
      printf '%s\n' \
        docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md \
        findings.md progress.md task_plan.md | sort > /tmp/task9.scope-base.allowed
      previous="$TASK8_8_REVIEWED_COMMIT"
      commits="$(git rev-list --reverse --ancestry-path \
        "$TASK8_8_REVIEWED_COMMIT..$TASK9_SCOPE_BASE_COMMIT")"
      test -n "$commits"
      for commit in $commits; do
        test "$(git rev-list --parents -n 1 "$commit" | wc -w)" -eq 2
        test "$(git rev-parse "$commit^")" = "$previous"
        git diff-tree --no-commit-id --name-only -r "$commit" | sort \
          > /tmp/task9.scope-base.step
        test -s /tmp/task9.scope-base.step
        comm -23 /tmp/task9.scope-base.step /tmp/task9.scope-base.allowed \
          > /tmp/task9.scope-base.unexpected
        test ! -s /tmp/task9.scope-base.unexpected
        previous="$commit"
      done
      test "$previous" = "$TASK9_SCOPE_BASE_COMMIT"
      git diff --name-only "$TASK8_8_REVIEWED_COMMIT" "$TASK9_SCOPE_BASE_COMMIT" -- | sort \
        > /tmp/task9.scope-base.actual
      printf '%s\n' \
        docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md \
        findings.md progress.md task_plan.md | sort > /tmp/task9.scope-base.expected
      diff -u /tmp/task9.scope-base.expected /tmp/task9.scope-base.actual
      git diff --exit-code "$TASK8_8_REVIEWED_COMMIT" "$TASK9_SCOPE_BASE_COMMIT" -- \
        tools/ghb_phase1b docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json
      git diff --name-only "$TASK9_SCOPE_BASE_COMMIT" -- | sort > /tmp/task9.actual
      printf '%s\n' \
        docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json \
        docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json \
        docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json \
        docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json \
        docs/superpowers/scripts/stage_d_e4_task9_freeze.py findings.md progress.md task_plan.md \
        tools/ghb_phase1b/auth_route.py tools/ghb_phase1b/authorization.py \
        tools/ghb_phase1b/coordinator.py tools/ghb_phase1b/generation_contract.py \
        tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/manifest.py \
        tools/ghb_phase1b/tests/test_auth_route.py tools/ghb_phase1b/tests/test_authorization_packet.py \
        tools/ghb_phase1b/tests/test_coordinator.py tools/ghb_phase1b/tests/test_generation_contract.py \
        tools/ghb_phase1b/tests/test_egress_integration.py \
        tools/ghb_phase1b/tests/test_live_boundary.py tools/ghb_phase1b/tests/test_manifest.py \
        tools/ghb_phase1b/tests/test_stage_d_security_regressions.py \
        tools/ghb_phase1b/tests/test_task9_freeze.py \
        tools/ghb_phase1b/tests/test_transport_canary.py tools/ghb_phase1b/transport_canary.py \
        | sort > /tmp/task9.expected
      diff -u /tmp/task9.expected /tmp/task9.actual
      git diff --exit-code "$TASK9_SCOPE_BASE_COMMIT" -- tools/ghb_phase1b/adapter.py \
        tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/authority_deployment_cli.py \
        tools/ghb_phase1b/completion_authority_service.py tools/ghb_phase1b/execution_ledger.py \
        tools/ghb_phase1b/external_execution_lock.py tools/ghb_phase1b/generation_termination.py \
        starter-pack experiments/generic-harness-benchmark
      ```
- [ ] Obtain independent max source/freeze review C/H/M=`0/0/0`; otherwise do not commit or proceed.
- [ ] Commit as `feat(stage-d): freeze e4 source candidate`; write the resulting freeze commit/tree association
      plus the distinct Task8.8 evidence baseline and Task9 scope baseline associations only to the ignored
      non-authoritative Task9 report.
- [ ] Mandatory STOP: Task10 must independently bind the Task9 parent before push; Task11–15 remain externally
      blocked and e4 remains authority-execution-locked.

## Task 10：clean-checkout evidence 与独立源码复核

**Files**

- Create: e4 clean source/Test Receipt/handoff/review evidence under `docs/evidence/`
- Modify: root three
- Create ignored SDD reports
- Forbidden: `tools/ghb_phase1b/**`, runtime tests, starter-pack, benchmark

**RED**

在 detached、no-remote、no-branch clean checkout 中证明缺少 fresh e4 receipt/review 时不能进入 push gate；
对 source/manifest/test receipt 任一 mutation 必须复核失败。

**GREEN**

从 ignored handoff 指向的 candidate 开始，但只接受 independently resolved exact Task 9 freeze commit；在 detached
clean checkout 中重跑 full tests/receipt。第二实现不 import/call project closure helper，直接用 Git object DB
逐 blob 重建 Task8.8 baseline 与 Task9 post-switch exact 11-owner records/digests、7 immutable equality 和
4-selector canonical change record/digest；从 parent exact eight-field artifact 读取 baseline commit/tree，要求 commit
是 reviewed Task8.8 target、tree等于commit的`^{tree}`且record/digest从该tree重算。与 tracked freeze records逐字节相等后创建 child evidence commit，其 first
parent 必须是 exact freeze commit。evidence commit 中的 tracked closed binding record exact fields 为
`record_type,schema_version,git_object_format,freeze_commit_oid,freeze_tree_oid,task8_8_baseline_commit_oid,
task8_8_baseline_tree_oid,baseline_closure_digest,
selector_change_digest,post_switch_closure_digest`；type 为
`stage_d_authority_protocol_freeze_evidence_binding_v2`，version 2，object format `sha1`，parent commit/tree 为 exact
40 lowercase hex，三个 digest 为 canonical `sha256:<64-lowercase-hex>`。它绑定的是 parent freeze commit/tree，不得
含 evidence commit 自身 OID/tree。两个 baseline fields 必须与 parent eight-field artifact exact equal。独立 reviewer只从公开 typed evidence 给出 verdict；结论最多
`eligible-to-request-separate-push-authorization`。

Task10还必须从freeze commit直接解析parent list，要求exactly one parent且该first/only parent等于独立review的
`TASK9_SCOPE_BASE_COMMIT`、其tree等于`TASK9_SCOPE_BASE_TREE`。再从reviewed Task8.8 baseline到该scope-base独立
重放Task9规定的exact docs allowlist，并证明全部`tools/ghb_phase1b`、Task8.8 tracked artifact和11 owner raw blobs
零差异。scope-base只约束Git ancestry/diff边界，不进入Task9 exact-eight artifact或Task10 v2 binding字段。

**Commands**

重复 Task 9 全门禁；另验证 `git remote -v` 为空、detached HEAD 等于 freeze commit、freeze exact-one first parent/tree
等于reviewed Task9 scope-base且该base通过docs allowlist/runtime-artifact-owner零差异复算、Git object format/
commit/tree identity、ignored report 不作为输入 authority、第二实现逐 blob recompute equality、runtime/benchmark 相对
freeze 零差异、evidence canonical replay PASS。提交 evidence 后验证其 first parent exact 等于 freeze commit，binding
中的 freeze tree exact 等于 `freeze_commit^{tree}`，baseline commit/tree exact 等于 parent artifact 且通过 review-target/
tree/closure复验，并 scan 拒绝 evidence 自身 commit/tree identity。

**Commit**

`docs(stage-d): record e4 clean source evidence`

**Review gate**

独立 source/evidence reviewer C/I=`0`；review artifact 必须绑定 exact parent freeze commit/tree、reviewed baseline
commit/tree 与三个 canonical digests。Task9 ignored report 只能定位，不能满足该 gate。

**Allowed external actions**

无网络、无 push、无 Host/Home/Authority/Provider。

**Stop conditions**

clean checkout 不可复现、freeze parent数量不为1或first parent/tree不是reviewed Task9 scope-base、scope-base docs allowlist或
runtime/artifact/11-owner zero-diff不闭合、任一 raw blob/record/digest/selector change 与 tracked freeze evidence 不等、wrong/unreviewed
baseline commit、baseline commit/tree或closure/tree mismatch、evidence commit 不以 exact freeze commit 为 parent、
binding 嵌入 evidence 自身 identity、receipt count/skip 漂移、review 非 PASS，
源码发生变化、parent artifact不是exact Task8.8 eight-field schema、或错误接受superseded Task8.6 baseline。

## Task 11：单独 push 与远端源码审查

**Files**

- Local source changes: none
- Modify after external result only: non-secret push/remote-review evidence and root three
- Forbidden: runtime、tests、starter-pack、benchmark、host deployment、Authority、Provider

**RED**

预检证明 `push-authorized=false` 时 push 命令不执行；授权包必须精确列出 remote、ref、freeze commit、
evidence commit、allowed objects，并拒绝其他提交或 force push。

**GREEN**

仅在用户明确授权后 push exact reviewed commits；远端 reviewer 校验对象可达、diff scope 和 digest。pushed
tree 已含historical/non-authorizing remote-review record；随后以pushed commit为sole parent，只把该path替换为
fresh record，raw Git status必须exact `M`。parent/child均须为`100644`regular blob且bytes/OID/digest不同；拒绝
`A/D/R/C`、type/mode change、unchanged或extra path，只校验child record，parent record永不作admission authority。
record 的 remote/local tips 仍等于 pushed commit/tree，不得写 review child 自身 identity。任何 root3
bookkeeping 必须是另一个更晚的 docs-only child，且不得进入 packet provenance。不得顺便部署。

**Commands**

授权前只运行 read-only remote/ref/status checks；授权后使用 explicit remote/ref 的 non-force push，随后
验证远端 exact OID；远端 review PASS 后创建上述 exact-one status-`M` replacement child，并机械验证 child tree、
sole parent、both-tree blob type/mode、distinct bytes/OID/digest、record tips及无extra path。命令必须在执行前写入operator packet。

**Commit**

若需记录结果：`docs(stage-d): record e4 remote source review`

**Review gate**

远端源码 review PASS，exact pushed OID 与 freeze/evidence 绑定，且 sole-parent exact-one status-`M` replacement child 闭合；
否则不进入 packet。后续 root3 child 仅作 bookkeeping。

**Allowed external actions**

只有用户对 exact remote/ref 的单独 push 授权；禁止部署、Home/Authority 和模型调用。

**Stop conditions**

无授权、remote/ref/OID 不同、需 force、远端多余对象、review 未通过、review child 非 sole-parent/exact-one
status-`M` replacement、出现`A/D/R/C`/type/mode/unchanged/extra/parent-record admission、record tips 指向 child、
或把 root3 bookkeeping 当 packet provenance。

## Task 12P：successor dual-ledger/v2 pre-freeze closure

**Current disposition:** `PROVENANCE FIX2 COMPLETE / REVIEW-PENDING / RUNTIME NOT AUTHORIZED`. Initial amendment
`d0d0b4f` failed `1/1/0`; fix1 `ed8169c` failed `0/1/1`. Current scope is cumulative exact7, mode `plan-only`, write
authorization `none`; source fix, Task8.8 and external actions remain blocked/0 until fresh fix2 docs `0/0/0`. This is a successor source task, not
Task8.x and not an external Task12 action. Its sole design authority is the exact independently reviewed
`2026-08-11-stage-d-e4-dual-ledger-v2-successor-design.md`; the earlier single-ledger/v1 source and all Task8.8–11
identities remain historical/non-authorizing after this task changes any protocol owner.

**Required local deliverables after design and executable-plan review**

- exact non-injectable `publish_e4_initial_release(*, fixed_root)` and
  `verify_current_e4_external_execution_anchor(*, fixed_root)`;
- fixed-root `0600` sidecar, Authority-pinned Task12 packet; exact packet/root/core/candidate/journal/result schemas;
- exact no-argument `/etc/ghb-stage-d/e4-fixed-root` provider, 27-field packet including reviewed Authority-contract
  digest plus evidence-only Task11 review pair, exact 21-field stable host binding, and capability-guarded private
  publish/verify/seam wrappers without process-global Authority installation;
- one dual-ledger Authority prepare/commit grammar, persisted committed after-image and full 46-field active-state v2
  with independent Canary/Screen conservative counts;
- the eight-operation transition matrix preserving full v2 through first/bound reserve, start, commit, recover,
  close, handoff and open;
- exact connected caller stack `authorize_e4_first_reservation` → `issue_e4_first_reservation_permit` →
  return the exact sealed permit → `reserve_e4_first_attempt`; each seam independently obtains the pinned root and
  verifies the current anchor before Authority issue/return/reserve, while pure packet validators remain effect-free.
  The semantic artifact flow authorization-record → boundary-sealed permit → coordinator reservation is not the
  caller direction;
- first-reservation marker states are exact and adjacent: `permit-marker-linked` proves only link+bytes while bitmap
  stays false; `marker-directory-fsynced` is the sole durability point; only then bitmap becomes true and state advances
  to `permit-consumed`; Authority commit accepts only that exact state under the same candidate;
- historical v1 publisher/verifier production hard deny and no pseudo-v2 fallback.

The implementation plan must enumerate every modified production/test path and named RED. Every production path needs
a true nonzero RED before its first edit; later mutation-kill cannot backfill it. Only a named failing call-graph RED may
expand the reviewed lower bound. All positive tests use capability-guarded private wrappers, exact local fake Authority
and temporary owner-controlled roots; real socket/Authority/host/provider/model actions remain zero.

**Mandatory successor chain**

1. exact design review `0/0/0`;
2. executable TDD plan review `0/0/0`;
3. local implementation review `0/0/0`;
4. one new Task8.8 protocol closure from that reviewed tree;
5. one rebuilt Task9 freeze and Task10 detached clean-source evidence;
6. one newly authorized Task11 push/remote review;
7. fresh out-of-tree fixed Task12 packet review, then a separate Task12 action installs the exact fixed-root sidecar
   and different-UID Authority digest pin without changing the reviewed source tree.

Any schema ambiguity, v1 downgrade, alternate packet/artifact path, caller Authority/head/token/digest, missing earliest
verifier, real external action, or nonzero Critical/High/Medium review finding stops Task12P. Non-load-bearing findings
are recorded for the next phase only when they do not affect admission, atomicity, replay, evidence truth, secrets or
effect counts.

## Task 12：exact pushed host 上发布 same-root dual-ledger initial release

**Current disposition:** `DEFERRED / NOT AUTHORIZED`. The reviewed frozen source does not implement this Task's
dual-ledger/v2 atomic publication contract. Do not execute any command in this Task until the successor sequence in
`docs/evidence/20260811-ghb-stage-d-e4-task12-readiness-review.json` is closed by Task12P, refrozen, repushed and freshly reviewed.

**Authorization and files**

本 Task 是外部动作，必须在Task11 exact pushed OID通过、且仍有效的用户授权精确覆盖host/root/Authority后执行。
源码与测试均只读；不得提交runtime/test。Create only

- `docs/evidence/stage-d-e4-task12-authority-release.json`
- ignored `.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-12-report.md`

and modify only `task_plan.md`, `findings.md`, `progress.md` for repository state. Host artifacts stay under the approved host root；不得记录密码、
token、private key或socket secret。输入必须固定为Task11 reviewed pushed commit/tree、
host identity、same fixed root、pinned different-UID Authority contract、Task9 exact source freeze以及以下三个
reviewed tracked artifacts：`stage-d-e4-task9-screen-schedule-freeze.json`、
`stage-d-e4-task9-canary-ledger-header.json`、`stage-d-e4-task9-screen-ledger-header.json`。Task12只消费并独立
重算这三份artifact；禁止从Task4/worktree重新build、接受替代path或另造schedule/header。
Task12 packet在Task11 remote review后由read-only builder输出到Git checkout之外并完成fresh review；Task12 action
只把该exact canonical bytes安装到`<fixed_root>/task12-release-packet.json`（regular、single-link、owner/group exact、
`0600`）并让different-UID Authority配置pin同一self digest。该sidecar不进入source commit；v2
`runtime_commit`必须等于packet `pushed_commit_oid`。

**Produces**

- same-root Canary ledger：selected/open，`permit_digest=null`、`issue_event_digest=null`、
  `first_reservation_intent_digest=null`、attempt/reservation/call count均0；
- same-root Screen ledger：dormant/unopened，所有permit/first-reservation fields为null，counts为0；
- active-state v2选择Canary，并绑定两份ledger header/snapshot/history/head及fixed root；
- exact initial-release Authority transition、finalized dual-ledger transaction journal与host evidence。无permit、
  issue event、first-reservation intent/journal/marker、
  Adapter/Popen/provider/network/model effect。

- [ ] Verify Task10 source evidence and Task11 remote/host review are exact, worktree/code immutable, user
      authorization names the exact host/root/Authority and no secret is present in the packet.
- [ ] RED/read-only preflight: validate both Task9 frozen ledger headers against the same fixed root and show the
      publication interface rejects wrong root/owner/mode/symlink, wrong generation/schedule/header, non-null
      permit field, pre-opened Screen or any existing attempt/sibling.
- [ ] Run the frozen Task12P focused ledger/Authority tests against temporary local fixtures; expected PASS. A
      failing preflight is a STOP, not permission to patch source.
- [ ] Atomically install only the independently reviewed packet bytes at the fixed-root sidecar and the same digest in
      different-UID Authority configuration; reverify source HEAD/tree unchanged, file/root identity and both digests.
- [ ] On the approved host call only frozen `publish_e4_initial_release(*, fixed_root)`; it loads the fixed packet and
      Task9 artifacts, creates/verifies both unopened/null ledgers and uses the pinned Authority. No packet/artifact
      path, head, token, candidate, Authority or digest is a CLI/public argument.
- [ ] Verify byte/digest equality for lock before/final, Canary before/final, Screen before/final, active-state
      before/final and Authority previous/reserved/current heads; selected phase is Canary, Screen remains
      unopened and generation cap is 41.
- [ ] Independently review host identity, owner/mode, pinned socket peer UID, full replay/crash record and zero
      downstream side effects; require C/H/M=`0/0/0`.
- [ ] Validate the closed non-secret Task12 evidence JSON, update root three, run docs/evidence validators and
      commit only those tracked records as `docs(stage-d): record e4 authority release`.
- [ ] STOP before Canary. Task13 requires its own gate and still-valid exact user authorization (umbrella or itemized).

## Task 13：Canary already-open head 上签发、封装并消费一次 permit

**Authorization and files**

Task12 review and a still-valid user authorization exactly covering Canary are required. Source/tests are frozen and read-only. The
Canary ledger is already open at exact head `C1`; this Task must not call `open_execution_phase`.
Only frozen Task12P fixed v2 issue/verify/history/dual-ledger transition owners plus `run_e4_transport_canary_v3`
may execute. The source-none claim is valid only because Task12P's full-v2 continuity and real V3 runner path are
independently reviewed and bound by rebuilt Task8.8/Task9/Task10 evidence. Create only
`docs/evidence/stage-d-e4-task13-canary-result.json`, modify `task_plan.md`, `findings.md`, `progress.md`, and append ignored
`.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-13-report.md`;
runtime/tests remain byte-identical.

**Order and outputs**

`C1 -> issue event at C1 (audit only) -> issue/verify exact permit -> live_boundary seal ->
reserve_first_e4_attempt prepare/commit C1->C2 -> local publish/history recovery -> exactly one Canary call ->
receipt/review -> close/finalize -> handoff to Screen unopened H0`.

- [ ] Verify Task12 active-state/Canary C1 and the Screen namespace exactly as Task12 initially published it:
      dormant/unopened, all permit/issue/intent/marker fields null, phase count 0 and byte/digest-equal to the frozen
      Task9 Screen header. Do not call this initial namespace `H0`; exact `H0` is established for the first time by
      the reviewed Canary close/finalize + handoff at this Task's end. Also verify exact authorization/schedule/
      header/host, global call count 0, no reservation/journal/marker and current pinned Authority heads.
- [ ] RED/read-only negative matrix on frozen interfaces: pre-open/foreign-head permit, wrong phase/schedule/header/
      host/authorization, expired/replayed/duck permit, generic first `reserve_attempt`, direct digest/verifier,
      missing issue event, and any effects before lock/current-head checks must all reject with side effects 0.
- [ ] Run the frozen Task12P Canary/ledger/Authority focused suites against fixtures; expected PASS. Any failure
      stops external execution and cannot be repaired in this frozen tree.
- [ ] Call the fixed pinned Authority issue operation at current `C1`; verify the durable issue event, canonical
      envelope/signature/domain and exact `issue_event_digest`/`permit_digest`; then fixed verify and seal the
      exact `E4PhasePermit` at live boundary.
- [ ] Call `reserve_first_e4_attempt` once. Verify intent persisted before core/prepare, transition kind exactly
      `reserve_first_e4_attempt`, commit-time validity, exact commit event and Authority execution head `C2`.
- [ ] For each injected/observed publication-prefix crash, recover precommit only byte-identically and recover
      postcommit only with `verify_e4_first_reservation_history`; current-wall-clock expiry after commit must not
      invalidate a historically valid commit.
- [ ] Execute exactly one Canary invocation by calling the frozen `run_e4_transport_canary_v3` under the already
      reserved ordinal; independently verify report v3、transport receipt v2、egress receipt v3 and committed ledger
      binding, conservative count 1, no retry/replacement and no second permit consumption.
- [ ] Close/finalize Canary and call the frozen two-ledger handoff. Verify Screen remains unopened at `H0`,
      permit fields null, prior generation count 1, Screen cap 40 and generation cap 41.
- [ ] Obtain independent Canary result and handoff review C/H/M=`0/0/0`; validate the non-secret evidence JSON,
      update root three and commit only those tracked records as `docs(stage-d): record e4 canary result`.
- [ ] STOP. Task14 is risk/issuance authorization only and needs its own gate plus still-valid exact user authorization.

## Task 14：Screen risk 与 issuance authorization；不 open、不签 permit

**Authorization and files**

This is a bounded observation/decision task after Task13 review and exact user authorization. Source/tests are frozen. It may persist the
approved Screen risk/issuance authorization record only; it must not open Screen, issue/verify/seal a permit,
append a permit issue event, create envelope/intent/journal/marker, reserve an attempt or advance the Screen
execution head. Screen remains unopened at exact `H0`. Create only
`docs/evidence/stage-d-e4-task14-screen-admission.json`, modify `task_plan.md`, `findings.md`, `progress.md` and append ignored
`.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-14-report.md`.

- [ ] Verify Task13 reviewed artifacts, Screen H0/unopened/null permit, prior count 1, exact schedule/header/host,
      provider observation inputs and the user authorization scope for this Task only.
- [ ] Build and independently validate the short-lived risk/issuance authorization binding. If backend/epoch is
      unavailable, use only the exact accepted claim
      `short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity`.
- [ ] RED/read-only negative matrix: missing/expired/wrong-host/wrong-header/wrong-schedule authorization, any
      open/issue/verify/seal/issue-event/envelope/journal/marker attempt, or any head/count/ledger mutation must be
      rejected; all downstream effects remain 0.
- [ ] Run frozen authorization/ledger/Authority focused suites against fixtures; expected PASS. Any failure is a
      STOP and never authorizes a source patch.
- [ ] Persist only the exact signed risk/issuance authorization record and its digest in the approved evidence
      root; re-read it descriptor-bound and verify Screen is still H0/unopened/null.
- [ ] Obtain independent admission review C/H/M=`0/0/0`; validate the non-secret admission JSON, update root three
      and commit only those tracked records as `docs(stage-d): record e4 screen admission`.
- [ ] STOP. No Screen permit exists. Task15 needs its own gate plus still-valid exact user authorization.

## Task 15：先 open Screen，再签 H1 permit，执行 Screen40 并强制停止

**Authorization and files**

Task14 does not authorize execution. Task15 requires a still-valid user authorization exactly covering Screen40 plus reviewed Task14
record. Source/tests remain frozen. Input state is Screen unopened `H0`, permit null, prior generation count 1.
Create only `docs/evidence/stage-d-e4-task15-screen-shadow-result.json`, modify `task_plan.md`, `findings.md`, `progress.md` and append ignored
`.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-15-report.md`; no runtime/test edit is permitted.

**Normative order**

1. Fixed `open_execution_phase` Authority transaction moves `H0 -> H1`; no permit is issued during open.
2. Immediately at current H1, fixed pinned Authority appends the Screen permit issue event, issues/verifies the
   exact H1-bound envelope and live boundary seals exact `E4PhasePermit`.
3. `reserve_first_e4_attempt` persists the head-free intent, prepares/commits `H1 -> H2`, then publishes local
   artifacts. A postcommit crash may recover only through exact issue+commit Authority history proof.
4. Execute the first slot and at most 39 later slots through `reserve_bound_e4_attempt`; total Screen cap 40,
   generation cap 41. Review, then mandatory STOP.

- [ ] Verify Task14 record, current Screen H0/unopened/null state, prior count 1, exact Task9 source/schedule/header,
      host/Authority binding and separate Task15 user authorization.
- [ ] RED/read-only negative matrix: a permit issued at H0, any pre-open/old-H0 permit after open, open+issue in one
      transaction, caller head/mode/verifier/clock, open replay/fork or downstream action before H1 must reject
      with all model/network/provider effects 0.
- [ ] Run frozen Screen/ledger/Authority focused suites against fixtures; expected PASS. Any failure stops.
- [ ] Call the fixed open transaction only; verify exact journal/prepare/commit/replay and `H0 -> H1`, while
      permit/event/intent/journal/marker fields remain null/absent.
- [ ] At fresh current H1, call fixed issue then fixed verify; validate the durable H1 issue event, canonical
      signature envelope, risk/issuance authorization binding and sealed exact `E4PhasePermit`.
- [ ] Call `reserve_first_e4_attempt`; verify exact head-free intent, prepare/candidate, commit-time window,
      dedicated commit event and `H1 -> H2`. Generic `reserve_attempt` must not perform this transition.
- [ ] Exercise/observe every journal/consume-marker/publication prefix. Precommit recovery is exact byte replay or
      fail-closed; postcommit recovery supplies exact saved envelope+journal+candidate bytes to the fixed history
      operation and accepts only proof of issue at H1, commit H1→H2, same event/permit/intent/core/candidate and
      current H2. No fresh-current permit verify is allowed.
- [ ] Execute the first Screen slot, then use only `reserve_bound_e4_attempt` for remaining slots. Enforce at most
      40 Screen calls, at most 41 generation calls, per-slot replacement policy, V3 receipts and per-trial roots.
- [ ] After each call, verify current Authority/lock/ledger exact head at the earliest authorization,
      live-boundary and coordinator seams; stop on any drift, expiry requiring a new reservation, cap, receipt,
      provider, host or evidence uncertainty.
- [ ] Close/finalize Screen, generate the exact Screen report and obtain independent Screen review C/H/M=`0/0/0`.
- [ ] Validate the closed non-secret Screen result/review JSON, update root three and commit only those tracked
      records as `docs(stage-d): record e4 screen shadow result`; do not claim Formal/M1/M2/DEP/probation/production.
- [ ] Mandatory STOP regardless of result. Any future phase requires a new design, user authorization and review.

## 16. Traceability 与最终验收

| acceptance_id | scenario | owning tasks | evidence before claim |
|---|---|---|---|
| `e4-plan-contract` | Task0 只建立 e4 路线和 deny boundary | 0 | docs diff + traceability/migration/self-check；不构成 runtime PASS |
| `e4-generation-and-receipts` | e4-only live、e3 historical、Receipt v3/per-trial roots | 1, 2, 5, 6 | RED/GREEN logs + focused/full tests + independent reviews |
| `e4-risk-and-decision-contract` | operator risk acceptance, Formal hard deny and arm-specific decisions | 2, 3, 4, 8 | mutation matrix + claim-boundary review |
| `e4-authority-anchor-protocol` | production Authority不可注入；raw before bytes 仅作独立 fsync journal siblings，core 只含其 opaque SHA-256 digests 且递归 no-head/no-raw；独立 previous-head 参数、durable prepare tuple/reserved head、pre-commit final candidate 外部单调提交并闭合五窗口 recovery | 8.5 | focused/full TDD + raw-embed/digest-drift/nested-head-smuggling/tuple-binding/rollback/reserved-head/crash matrix + independent max review `0/0/0` |
| `e4-downstream-preparation` | LIVE保持e3时完整准备e4 V3/ledger/readiness/canary/receipt downstream，active orphan exact Authority recovery、Canary→Screen two-ledger handoff、fixed issue event/envelope、head-free intent、专用first-reservation commit event、consume-once与historical proof recovery；full suite/global lock/Formal deny/side-effects=0后重新冻结 | 8.7, 8.8 | exact 18/23 allowlists + focused/full GREEN + schema/domain/direct-injection/replay/commit-expiry/history/journal/handoff crash matrix + new reviewed exact-11 baseline；old e8356 baseline historical/superseded-for-Task9 |
| `e4-authority-source-closure` | exact 11-owner Git commit-tree raw blobs、canonical JSON/SHA-256；Task 9 partitions reviewed Task8.8 baseline as 7 immutable + 4 canonical selector changes and binds baseline/post-switch records | 8.6, 8.7R-T, 8.8, 9, 10 | API/CLI/bootstrap removal、tree mode/type/OID/worktree divergence、nested constant mutation、post-migration refreeze、clean-clone second implementation per-blob recompute + sequential reviews `0/0/0` |
| `e4-final-freeze` | all deep runtime changes occur by Task8.7R-T；Task9 final runtime/test edit只切七个public selectors/aliases | 9, 10 | exact-eight final Task8.8 7+4 binding + immutable commit + clean evidence + source review |
| `e4-push-host-authority` | exact remote and host-bound candidate | 11, 12 | exact still-valid umbrella/itemized user authorization + remote/host independent reviews |
| `e4-canary` | already-open C1签发/验证permit，首reservation C1→C2，exact one attempt/call/no retry | 13 | issue event + permit + intent/commit/history proof + receipts + result review；absent until executed |
| `e4-screen-shadow` | Task14只作risk/issuance authorization；Task15先H0→H1 open，再签H1 permit并首reservation H1→H2，at most 40 calls + independent review | 14, 15 | risk authorization + open/issue/commit/history proof + ledger/40 receipts/report/review；absent until executed |
| `post-screen-deny` | Formal/M1/M2/DEP/probation/production remain blocked | 15 | mandatory STOP state |

本地 implementation acceptance 要求所有 Task 1–9 的 tests/validators/reviews 完成，但不得因此把 Task
11–15 标为 PASS。整轮 acceptance 只在 Task 15 review 完成后成立，且名称必须保留 `Screen shadow`。

## 17. 唯一不可代理 handoff checklist

- [ ] 用户授权（逐项或仍有效且精确覆盖动作/target的umbrella）明确包含Task 11 push、Task 12
      host/root/Authority、Task 13 Canary、Task 14 risk/issuance authorization、Task 15 Screen
      open/permit/Screen40；任何勾选都不能由代理推断。
- [ ] 运维给出 exact remote/ref、host、owner、approved paths、bounded Home/CLI/config/resource typed facts 和
      Authority output；secret bytes 不进入仓库。
- [ ] 独立 reviewer 分别给出 source、remote、host、Canary、admission、Screen 结论。
- [ ] Provider backend/epoch 不可得时，用户只接受
      `short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity`。
- [ ] 未来 Formal/M2/probation 另行提供真实业务项目路径、样本、owner、rollback 与 DEP；本轮不准备假材料。
