# Stage-D e4 Screen Shadow Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or
> `superpowers:executing-plans` to execute one authorized Task at a time with its review checkpoint.

> **Execution rule:** 本计划不是实施或外部执行授权。每个 Task 都需要任务级明确授权；Task 11–15
> 还分别需要对应外部动作的单独明确授权。实施时严格使用 TDD 和逐任务独立 review。

**Goal:** 在唯一最终冻结的 e4 candidate 上建立可审计的 1 Canary + 40 Screen shadow 路径并强制停止。

**Architecture:** Task 1 先在三个最早入口建立同时锁住 e3/e4 的 global external-execution lock，再以
dormant APIs 建立 execution ledger、evidence、Formal deny、operator risk acceptance 与 arm-specific decision
contracts；每个提交保持完整 Stage-D GREEN。Task 8.5 以 local-only TDD 建立 authority-backed active-state /
external monotonic anchor 协议而不调用真实 Authority、不 release。Task 8.5 reflection/bootstrap digest 在最终
review 留下两个 High 后触发 fix-loop breaker；Task 8.6 以 fixed owner source closure 和 Python 解析前 isolated
launcher 替代该权威 gate。Task 9 只做最终 source eligibility switch
与 freeze，authority lock 继续拒绝；Task 12 才在 exact pushed host 发布 different-UID Authority 锚定的部署态
release，Task 13/15 在每个 earliest seam 固定验证 current anchor，并为每个 ledger transition 提交和推进
Authority external head。

**Tech Stack:** Python standard library、`unittest`、canonical JSON/SHA-256、POSIX fd/lock/fsync/atomic rename。

**Design:** `docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`

**Target generation:** `ghb-stage-d-g10-gpt-5p6-sol-high-e4`

**Round endpoint:** 1 Canary + 40 Screen shadow + independent Screen review, then STOP

**Maximum model calls:** 41

**Not in this round:** Formal execution, M1, M2, DEP, probation, production

## 0. 全局执行协议

### 0.1 TDD 与提交纪律

Task 1–8 必须按以下顺序执行，不能把 RED 和 GREEN 合并为事后补测：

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
- Task 8.5 的旧 reflective fingerprint/direct Python bootstrap 不再是 authority。Task 8.6 docs review
  Critical/High/Medium=`0/0/0` 后才可实施；Task 8.6 implementation review 同样 `0/0/0` 后才可重启 Task 9。
- Task 8.6 digest branch 必须在任何 project package/import/pyc 前 stdlib-only 完成。Task 9 对 closure 的 gate
  固定为 10 immutable owners zero diff + 3 exact reviewed selector diffs，并分别绑定 baseline 与 post-switch tree digests，不要求两者相等。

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
- Wire `reserve_attempt`, `mark_invocation_started`, `commit_attempt`, and `close_execution_phase` through the frozen
  production transaction wrapper. Wire the existing Canary owner in `transport_canary.py` and the earliest
  issuer/coordinator/live-boundary/adapter semantics to those transaction-enabled operations. Rename active Task 9
  “unlock” identifiers/docstrings in `external_execution_lock.py` and `adapter.py` to the three-layer source eligibility /
  authority-state release / one-time permit terminology. All production e3/e4 paths still hit
  `generation-execution-locked` first in Task 8.5.

**Frozen external transition transaction**

Every `initial-release`, `reserve_attempt`, `mark_invocation_started`, `commit_attempt`, and
`close_execution_phase` uses one transaction, never a standalone “fresh check” or a commit-time head patch:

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

## Task 8.6：以固定 owner source closure 替换权威 digest gate

**Purpose and prerequisite gate**

Task 8.5 fix round 5 已耗尽 fix-loop，最终 review 仍有两个 High：反射式 code fingerprint 漏掉 nested global
constants；direct Python bootstrap 可在包解析前被 `sitecustomize` 预载 ambient regular `tools`。Controller 采用
successor A；继续反射（B）和手写 manifest（C）均拒绝。本节先接受独立 docs review，只有
Critical/High/Medium=`0/0/0` 才授权另一个 implementation Task；implementation review 再达到 `0/0/0` 后
Task 9 才能重启。当前 docs commit 本身不得修改下列 runtime/tests。

Current planning commit: `docs(stage-d): replace authority digest gate`.
Fix-round commit target: `docs(stage-d): close source closure review gaps`.

Independent docs review round 0 against `8067ec3` returned FAIL, Critical/High/Medium=`1/2/1`: digest-path project
imports、Task 9 owner zero-diff contradiction、cross-exec root/interpreter identity gap、blocking special-file open。
This docs fix round 1 must close all four before rereview; it does not authorize implementation.

**Files for the separately authorized implementation**

- Create: `tools/ghb_phase1b/protocol-api-digest` — executable no-argument pre-Python launcher
- Modify: `tools/ghb_phase1b/authority_deployment.py` — delete old reflective authority or retain it only as explicitly
  non-authoritative ordinary-CLI diagnostics; it is never imported by the digest branch
- Modify: `tools/ghb_phase1b/authority_deployment_cli.py` — pre-`__package__`, stdlib-only source-closure record、
  descriptor reader and exact digest branch；all ordinary CLI project imports move below its exact exit
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment_cli.py`
- Read-only closure owners: `tools/__init__.py`、`external_execution_lock.py`、`execution_ledger.py`、
  `generation_termination.py`、`completion_authority_service.py`、`authorization.py`、`live_boundary.py`、
  `coordinator.py`、`adapter.py`、`transport_canary.py`
- Modify after implementation review only: `task_plan.md`, `findings.md`, `progress.md` and ignored Task 8.6 report
- Forbidden: every other runtime/test path、starter-pack、benchmark、`docs/evidence/**`、Task 9 selectors/schedule、
  deployed/operator state、real Authority/socket/host、permit、Adapter/Popen/model/network action

**Exact authoritative owner order**

The source closure is a literal tuple, not glob/import/reflection discovery, and contains exactly these deduplicated
checkout-relative production paths in this order:

```text
tools/__init__.py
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
tools/ghb_phase1b/protocol-api-digest
```

The 11 Python owners are the original Task 8.5 production Files allowlist; `tools/__init__.py` is the round-5 bootstrap
owner and the launcher is self-bound. Tests, evidence, `tools/ghb_phase1b/__init__.py`, imported dependencies, mtimes,
absolute checkout names and an expected digest are not members. Changing owner order/count/path/bytes changes the gate;
no runtime code may supply or extend the tuple.

**Exact closure schema and digest**

Produce only an exact built-in JSON tree with top-level keys:

```text
record_type          exact "stage_d_authority_protocol_source_closure_v1"
schema_version       exact integer 1
operating_system     exact "linux"
shell_path           exact "/bin/sh"
shell_real_target    exact "/usr/bin/dash"
python_path          exact "/usr/bin/python3"
python_real_target   exact "/usr/bin/python3.12"
python_implementation exact "cpython" from sys.implementation.name
python_major_minor   exact "3.12" from sys.version_info.major/minor
files                exact 13-element list in the frozen order
```

Each `files` element has exact keys `path`, `size`, `sha256`: `path` is the corresponding ASCII checkout-relative
literal with no empty/`.`/`..` component, backslash, NUL or absolute prefix; `size` is an exact non-negative int equal to
the complete stable descriptor read; `sha256` is `sha256:<64 lowercase hex>` over those exact bytes. Reject bool-as-int,
unknown/missing keys, non-built-in containers/scalars, duplicate paths and any order drift. Linux、shell/python requested
paths and their real targets are top-level closed fields; resolve/revalidate targets from inherited descriptors and
`/proc`, not caller strings. This frozen host binds `/bin/sh -> /usr/bin/dash` and
`/usr/bin/python3 -> /usr/bin/python3.12`.

Canonical bytes are UTF-8 JSON with `sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False` and no
trailing LF. The authority value is `sha256:` plus lowercase SHA-256 of those canonical record bytes; stdout is exactly
that value plus one LF and stderr is empty. The closure contains launcher source bytes but neither the launcher nor any
owner contains the expected closure digest, so no self-reference/fixed point exists. CPython implementation or
major/minor drift changes/fails the Task 9 gate; this checkout binds `/usr/bin/python3` reporting exact CPython 3.12.

**Descriptor and launcher trust boundary**

The digest branch is textually and dynamically before `__package__` assignment, `sys.path` mutation and every project
import. Its module top may import only stdlib needed by the same-file reader. Exact digest success exits before ordinary
CLI imports; every other CLI operation performs its project imports afterward. Launcher/direct digest execution must
therefore execute neither `tools/ghb_phase1b/__init__.py` nor the `generation_termination -> generation_contract` chain,
and must not create/read checkout `.pyc`/`__pycache__`.

Pin inherited checkout root fd 7 and canonical CLI fd 9, recording their device/inode. For each frozen relative path,
open intermediate components descriptor-relative with `O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC`, then leaf with
`O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC`; first `fstat`, require regular file and `st_nlink==1`, then and only then read.
Loop across `EINTR` and arbitrary short reads until EOF. Before the first byte read, capture device/inode/type for every
physical ancestor from `/` to checkout root and every closure component/parent/leaf. After all 13 reads, re-open from `/`
and root fd and compare the complete ancestor/component/leaf graph plus inherited CLI fd identity. Before/after size,
type, link count and actual byte count must agree. `O_NONBLOCK` makes FIFO/device/socket rejection bounded without a
writer. Missing path, symlink, hardlink, FIFO/non-regular, ancestor/root/parent/leaf rename or replace, truncate/grow,
incomplete read, inherited CLI mismatch or checkout physical-path drift fails closed. Do not use `Path.resolve()`/
`read_bytes()`, cwd/module discovery, import metadata or caller-supplied root/fd/path as authority.

`tools/ghb_phase1b/protocol-api-digest` is a no-argument Linux `/bin/sh` launcher. Before Python it uses shell builtins and
`/proc` to reject launcher symlink/extra tokens, `cd -P` to the checkout, and opens fixed inherited descriptors:

```text
fd 6 = /proc/$$/exe current shell real target
fd 7 = physical checkout root directory
fd 8 = /usr/bin/python3 current real target
fd 9 = checkout tools/ghb_phase1b/authority_deployment_cli.py
```

It then uses `/usr/bin/env -i LC_ALL=C` so HOME/PATH/all `PYTHON*` and caller variables are absent, and executes already
opened targets rather than resolving them again:

```text
/proc/self/fd/8 -I -S /proc/self/fd/9 protocol-api-digest
```

The stdlib-only CLI branch requires Linux, verifies `/proc/self/exe` identity equals fd 8, fd 9 equals the nofollow CLI
leaf under fd 7, current `/bin/sh` and `/usr/bin/python3` resolution still matches fd 6/8, and runtime is CPython 3.12.
Interpreter symlink or target replacement between launcher open, exec, digest read and final revalidation fails closed.
`-I` ignores caller Python/user-site/cwd search state and `-S` prevents `site`/`sitecustomize`. The launcher accepts no
output/manifest/root/fd/interpreter/digest/callback arguments. Direct Python/module form lacks trusted inherited fds and
must fail; it is not even a convenience authority path.

**RED**

1. Run a real subprocess with a real attacker `sitecustomize.py` that writes a marker and preloads an ambient regular
   `tools` package which forges `authority_protocol_api_digest`; invoke the current direct Python command with controlled
   cwd/`PYTHONPATH` and reproduce the forged/preloaded behavior, then show the not-yet-created launcher gate is absent.
2. Mutate an actual owner by adding/changing a nested global immutable constant referenced through nested helper code;
   prove the old reflection digest is unchanged. The new expected oracle is source byte sensitivity, not another semantic
   mirror.
3. Put source markers in excluded `tools/ghb_phase1b/__init__.py` and `generation_contract.py`, plus a valid poisoned
   timestamp/hash pyc marker under checkout `__pycache__`; real launcher success must leave every marker absent and create
   no checkout pyc. A direct/module form without inherited fds must fail before project import.
4. Add focused failures for launcher extra args; owner symlink/hardlink; FIFO/device/directory/non-regular leaf with bounded
   timeout; missing file; ancestor/root/parent/leaf rename and replace; interpreter symlink/real-target drift; truncate/grow
   during read; injected `EINTR` and 1-byte short reads; Linux/shell target/CPython implementation/major.minor drift;
   closure path/order/count/field/type drift; different cwd/env/`HOME`/all `PYTHON*`/hashseed; independent recomputation
   mismatch; stdout/stderr shape; and any filesystem/network/Authority/permit/Adapter/Popen/model side effect. Initial
   focused tests must fail for the exact missing successor interfaces/launcher.

**GREEN**

Implement the literal tuple, exact schema, pre-project-import same-file descriptor reader, canonical CLI branch and
isolated launcher.
Delete `_protocol_code_record`, `_protocol_owner_validator` and related reflection from the authority path, or rename and
mark it diagnostic-only with no call edge from launcher/CLI/Task 9. Owner imports are allowed only after `-I -S` has
established the canonical checkout, and only for non-digest ordinary operations; digest inputs remain bytes read from the
frozen descriptors, never imported objects.
The launcher must produce identical canonical output from different cwd, caller environments and hash seeds while the
attacker marker remains absent and the ambient `tools` module is never present. Every one-byte owner/launcher mutation,
including nested-constant changes, changes the independently recomputed digest. e3/e4 stay locked and all action spies
remain zero.

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_authority_deployment_cli -v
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
/usr/bin/python3 -I -S -m compileall -q tools/ghb_phase1b
test "$(tools/ghb_phase1b/protocol-api-digest)" = "${INDEPENDENT_SOURCE_CLOSURE_DIGEST}"
git diff --check
git diff --name-only "${TASK8_5_FIX5_COMMIT}" -- tools/ghb_phase1b tools/__init__.py | sort
git diff --exit-code HEAD -- starter-pack experiments/generic-harness-benchmark docs/evidence
```

The changed path subset must be exactly the three implementation paths and at most the two paired tests listed above.
Run the real `sitecustomize`/ambient-package/excluded-init/generation-contract/poisoned-pyc subprocesses, nested-owner
mutation, symlink/hardlink/FIFO-timeout/short-read/ancestor-path/interpreter-target race probes, independent recomputation
and static/dynamic side-effect counters separately; record exact commands,
counts and output in the ignored Task 8.6 implementation report. Verify owner bytes other than
`authority_deployment.py`, `authority_deployment_cli.py` and the new launcher remain byte-identical to Task 8.5 fix5.

**Commit**

`fix(stage-d): replace authority digest gate`

**Review gate**

Round 0 failed `1/2/1`; after this docs fix round 1, independent max rereview of design/plan/root state must return Spec
PASS、Quality PASS、Critical/High/Medium=`0/0/0`; that verdict authorizes implementation but not Task 9. After implementation, a fresh
independent max source/security review must recompute the exact 13-file record without importing project packages, invoke
only the isolated launcher, replay every RED boundary, and return `0/0/0`. Only then is Task 9 unblocked.

**Allowed external actions**

None. Local temporary copies and real local subprocesses only; Authority/socket/host/network/permit/Adapter/Popen model
execution and Provider/model calls remain 0.

**Stop conditions**

Either review is not `0/0/0`; closure is dynamic/incomplete; owner order/schema/canonical JSON/Linux shell/interpreter
binding drifts; launcher or owner embeds expected digest; digest branch executes project init/import/pyc; any symlink/
hardlink/FIFO/non-regular/ancestor-path/interpreter-target/short-read race is accepted or hangs; any caller cwd/env/
`PYTHON*`/ambient `tools`/`sitecustomize` influences load or output; extra args emit digest/help; old reflection or
handwritten semantic manifest remains authority; owner mutation does not change the independent digest; e3/e4 unlock or
any side effect occurs; changed paths exceed the allowlist. Stop Task 9 and design another successor; do not reopen the
Task 8.5 fix-loop.

## Task 9：唯一冻结 Screen schedule，并最终切换 e4 source eligibility

**Files**

- Modify: `tools/ghb_phase1b/generation_contract.py` — live Generation version/eligibility selector only
- Modify: `tools/ghb_phase1b/auth_route.py` — live Auth Route generation/version selector only
- Modify: `tools/ghb_phase1b/authorization.py` — authorization packet live-generation selector only
- Modify: `tools/ghb_phase1b/live_boundary.py` — dormant/current-generation eligibility selector only
- Modify: `tools/ghb_phase1b/manifest.py` — live manifest generation/schema selector only
- Modify: `tools/ghb_phase1b/coordinator.py` — public Canary/Screen dispatch generation selector only
- Modify: exact paired tests `test_generation_contract.py`, `test_auth_route.py`, `test_authorization_packet.py`,
  `test_live_boundary.py`, `test_manifest.py`, and `test_coordinator.py` only for those selectors
- Create after source switch: runtime-closure-external schedule and derived-summary fixtures under `docs/evidence/`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create: one canonical non-secret e4 schedule/decision freeze record under `docs/evidence/`
- Forbidden: any runtime/test path outside this allowlist、benchmark/starter changes、real Authority/host/socket,
  active-state publication、e4/e3 authority release、permit/Adapter/Popen/model/network action、10 个 Task 8.6
  immutable owner byte drift、3 个 closure selector 超出 exact reviewed Task 9 patch、Task 9 source switch 后的任何
  runtime/test changes

**RED**

先证明 source switch 前所有 public e4 paths 都因 authority lock 拒绝；final candidate validator 对未冻结/
重复冻结 schedule、40-slot 或 arm decision digest 不全、ledger header 不匹配、Task 1–8.6 review 缺失或
Task 8.6 docs/implementation review Critical/High/Medium 非 `0/0/0`、baseline launcher digest 不可从 Task 8.6
commit 重算、10 immutable owner bytes 漂移、3 selector diff 超出 exact Task 9 review、selector-diff digest 漂移、
post-switch 13-path digest 不是从 final Task 9 tree 重算，或错误要求 baseline/post-switch digest 相等、
lock/ledger active schema 与 Authority transcript 合同不一致都失败。mutation 证明先切
live constant 再补 bindings 会被测试抓住。再证明 source switch 后 issuer/coordinator/live boundary 仍对 e4
返回 exact `generation-execution-locked`，permit/ledger/Adapter/Popen/model spies=0；Formal 始终 hard deny。

**GREEN**

同一提交中按顺序：冻结唯一 40-slot schedule/arm decision/oracle exclusion/threshold digests，并记录已通过
独立 `0/0/0` review 的 Task 8.6 source-closure implementation commit/baseline launcher digest；确认 Task 1–8.6
reviews/full suites；以最后一次源码编辑把 live Generation/schema/validators 切到 e4。Task 9 只能调用 Task 8.6
冻结的 `tools/ghb_phase1b/protocol-api-digest`。相对 Task 8.6 implementation commit：以下 10 paths 必须 byte-for-byte
zero diff：`tools/__init__.py`、`external_execution_lock.py`、`execution_ledger.py`、`generation_termination.py`、
`completion_authority_service.py`、`authority_deployment.py`、`authority_deployment_cli.py`、`adapter.py`、
`transport_canary.py`、`protocol-api-digest`；`authorization.py`、`live_boundary.py`、`coordinator.py` 只允许本 Task
Files/selector purpose 的 exact reviewed diff。记录该 three-file canonical diff SHA-256。
source switch 是最后源码编辑；随后从 Task 9 final tree 执行 unchanged launcher 并由 independent reader 重算
新的 13-path post-switch digest。freeze record exact fields
`task8_6_baseline_source_closure_commit`、`task8_6_baseline_source_closure_digest`、
`task9_selector_diff_digest`、`task9_post_switch_source_closure_digest` 必须同时存在。baseline 与 post-switch digest
描述不同 source trees，不要求相等。旧 reflection/direct Python/module output 不得作为替代 gate。
不得改变 authority deployment state：lock record 仍为 `locked=[e3,e4]`、`permanently_locked=[e3]`、
`dormant_only=true`、null external head，e3/e4 均拒绝；不得保留第二 allowlist 或 release flag。source switch 后
不得再改任何 runtime/test code；必须从 post-switch tree 机械重算 source/runtime/materials/readiness/manifest/
Test Receipt/route/policy/guard/lock-protocol/ledger-header 全部摘要，把 schedule 与 derived-summary fixture 写在
runtime closure 外，再运行完整 suite、compileall、所有 validators 和零 drift checks。提交后从 exact commit
tree 重算 runtime/source closure bytes，并证明与 working-tree 生成值逐项相等；review packet 绑定该
post-switch commit，不用 self-referential commit hash 代替 closure digest。最终状态必须逐字记录为
`e4-final-candidate-frozen / source-qualified / authority-execution-locked`。Task 12 才可发布 authority-state
release，Task 14 只能 validate/bind 此 schedule。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_generation_contract \
  tools.ghb_phase1b.tests.test_auth_route \
  tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_manifest \
  tools.ghb_phase1b.tests.test_coordinator -v
PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q tools/ghb_phase1b
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
python3 starter-pack/project/.agents/scripts/validate-traceability.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
git diff --exit-code 93f9997 -- experiments/generic-harness-benchmark
git diff --exit-code HEAD -- starter-pack
rg -n "locked_generations|permanently_locked_generations|dormant_only|external_monotonic_head_digest" tools/ghb_phase1b/external_execution_lock.py tools/ghb_phase1b/execution_ledger.py
git diff --exit-code "${TASK8_6_PROTOCOL_COMMIT}" -- \
  tools/__init__.py \
  tools/ghb_phase1b/external_execution_lock.py tools/ghb_phase1b/execution_ledger.py \
  tools/ghb_phase1b/generation_termination.py tools/ghb_phase1b/completion_authority_service.py \
  tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/authority_deployment_cli.py \
  tools/ghb_phase1b/adapter.py tools/ghb_phase1b/transport_canary.py \
  tools/ghb_phase1b/protocol-api-digest
test "$(git diff --name-only "${TASK8_6_PROTOCOL_COMMIT}" -- \
  tools/ghb_phase1b/authorization.py tools/ghb_phase1b/live_boundary.py \
  tools/ghb_phase1b/coordinator.py | sort | tr '\n' ' ')" = \
  "tools/ghb_phase1b/authorization.py tools/ghb_phase1b/coordinator.py tools/ghb_phase1b/live_boundary.py "
test "${TASK9_SELECTOR_DIFF_DIGEST}" = "$(LC_ALL=C git -c core.abbrev=40 diff --binary --no-ext-diff --no-textconv "${TASK8_6_PROTOCOL_COMMIT}" -- \
  tools/ghb_phase1b/authorization.py tools/ghb_phase1b/live_boundary.py \
  tools/ghb_phase1b/coordinator.py | sha256sum | sed 's/ .*//; s/^/sha256:/')"
test "${TASK8_6_BASELINE_SOURCE_CLOSURE_DIGEST}" = \
  "${INDEPENDENT_TASK8_6_BASELINE_SOURCE_CLOSURE_DIGEST}"
test "$(tools/ghb_phase1b/protocol-api-digest)" = "${TASK9_POST_SWITCH_SOURCE_CLOSURE_DIGEST}"
test "${TASK9_POST_SWITCH_SOURCE_CLOSURE_DIGEST}" = \
  "${INDEPENDENT_TASK9_POST_SWITCH_SOURCE_CLOSURE_DIGEST}"
```

**Commit**

`chore(stage-d): freeze e4 screen shadow candidate`

**Review gate**

独立 final source/security reviewer 只从 Task 8.6 baseline commit 与 post-switch Task 9 commit 重建唯一 schedule、
baseline/post-switch source-closure digests、10 immutable owner zero-diff、3-selector exact diff/digest 和全部
摘要，证明 source switch 是最后一次源码编辑、摘要产生在 switch 后且 fixture 在 runtime closure 外、
e3/readiness v2 live 拒绝、e4 authority lock 仍拒绝、Formal hard deny、双 ledger counters/caps 生效；任何
pre-switch tree/review 一律无效。Critical/High/Medium=`0/0/0` 后才可进入 Task 10。

**Allowed external actions**

无；模型调用=0，不 push。

**Stop conditions**

任一 gate 失败、schedule 曾在 Task 9 外冻结/重冻、source switch 不是最后源码变化、任何摘要来自 pre-switch
tree、fixture 进入 runtime closure、benchmark/starter drift、10 immutable owner 变化、3 selector 超出 exact
reviewed diff、baseline/selector-diff/post-switch digest gate 失败、误要求两个 closure digest 相等、Task 9 改变
authority lock/release e4、状态不是
exact frozen/source-qualified/authority-locked、未解决 C/H/M，或 freeze 后仍需源码变化。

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

从 exact Task 9 commit 重跑 full tests/receipt，独立 reviewer 只从公开 typed evidence 重建并给出 verdict；
结论最多 `eligible-to-request-separate-push-authorization`。

**Commands**

重复 Task 9 全门禁；另验证 `git remote -v` 为空、detached HEAD 等于 freeze commit、runtime/benchmark
相对 freeze 零差异、evidence canonical replay PASS。

**Commit**

`docs(stage-d): record e4 clean source evidence`

**Review gate**

独立 source/evidence reviewer C/I=`0`；review artifact 必须绑定 exact freeze commit。

**Allowed external actions**

无网络、无 push、无 Host/Home/Authority/Provider。

**Stop conditions**

clean checkout 不可复现、receipt count/skip 漂移、review 非 PASS，或源码发生变化。

## Task 11：单独 push 与远端源码审查

**Files**

- Local source changes: none
- Modify after external result only: non-secret push/remote-review evidence and root three
- Forbidden: runtime、tests、starter-pack、benchmark、host deployment、Authority、Provider

**RED**

预检证明 `push-authorized=false` 时 push 命令不执行；授权包必须精确列出 remote、ref、freeze commit、
evidence commit、allowed objects，并拒绝其他提交或 force push。

**GREEN**

仅在用户明确授权后 push exact reviewed commits；远端 reviewer 校验对象可达、diff scope 和 digest，记录
非机密结果。不得顺便部署。

**Commands**

授权前只运行 read-only remote/ref/status checks；授权后使用 explicit remote/ref 的 non-force push，随后
验证远端 exact OID 和 review record。命令必须在执行前写入 operator packet。

**Commit**

若需记录结果：`docs(stage-d): record e4 remote source review`

**Review gate**

远端源码 review PASS 且 exact pushed OID 与 freeze/evidence 绑定；否则不进入 host。

**Allowed external actions**

只有用户对 exact remote/ref 的单独 push 授权；禁止部署、Home/Authority 和模型调用。

**Stop conditions**

无授权、remote/ref/OID 不同、需 force、远端多余对象或 review 未通过。

## Task 12：exact pushed host 部署与 Completion Authority state release

**Files**

- Local source changes: none
- External host: only operator-packet exact deployment/state/materials/Authority/lock/ledger paths
- Repository after result: non-secret host evidence/review plus root three only
- Forbidden: runtime/test/starter/benchmark changes、secret bytes、permit issuance/consumption、Adapter/Popen/Provider/model

**RED**

在 local fake transcript 与 host preflight 分别证明以下任一条件都使 publication/permit/ledger/Adapter/Popen/model
spies=0：owner/mode/path/CLI/Home/config/resource/route/policy/guard 任一缺失；Authority unavailable；same-UID；
stale/rollback/old-head replay；历史 e2/e3 host evidence；Task 11 前 commit；anchor 未绑定 exact pushed commit、
source/runtime digest、lock revision/self digest、schedule digest、ledger-header digest；全量恢复本地 lock/ledger；
raw before bytes/object/tree 嵌入 core、raw-before sibling/core/candidate digest drift、nested head smuggling；
proposed-core/prepare/final-bytes/commit/local-publish 五个 crash windows；试图 release e3；创建第二 allowlist。

**GREEN**

在用户授权的 exact host 上只部署 Task 11 exact pushed commit，读取但不复制 bounded Home secret，生成 typed
host facts和独立 host review。只能调用 Task 8.5 冻结、生产签名中没有 Authority/head 参数的
`publish_authority_execution_state(...)` 或其 `authority_deployment_cli.py` operator 子命令；CLI 只能经固定
`get_completion_authority()` concrete client/pinned socket 调用 frozen `initial-release` transition transaction，
不得重实现协议。different-UID Completion Authority 把 exact commit/source/runtime、lock before+after
revision+self digest、schedule/ledger header 与 initial-release candidate 绑定到 fresh monotonic head；依次完成
exact raw-before journal siblings 独立 fsync、只含其两个 opaque SHA-256 digest 且 recursively no-head/no-raw 的 core
fsync、Authority prepare/token+reserved-head fsync、对 sibling/core/candidate digest equality 重算核对、exact final
bytes/self/candidate fsync、commit same head 与 exact local publication，原子推进部署态为
`locked_generations=[e3]`、`permanently_locked_generations=[e3]`、`dormant_only=false`。立即调用
`verify_current_external_execution_anchor(...)` 重建 current head。此 release 仍不签发 permit、不 reserve ledger、
不调用模型；状态只能是 `e4-host-bound-and-authority-state-released / permit-not-issued`。

**Commands**

```bash
test "$(git rev-parse HEAD)" = "${TASK11_EXACT_PUSHED_OID}"
git diff --quiet "${TASK11_EXACT_PUSHED_OID}" -- tools/ghb_phase1b starter-pack experiments/generic-harness-benchmark
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_external_execution_lock \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_generation_termination \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_authority_deployment -v
```

随后只执行已冻结、带 sha256 digest 的 Task 12 operator packet：先运行 materials/readiness v3/host identity
validators；再以 packet 内 exact roots/bindings 调用没有 Authority/head 参数的
`publish_authority_execution_state(...)`（或冻结 CLI 的同一 operation）；重启 client 后调用
`verify_current_external_execution_anchor(...)`；最后重放 unavailable/stale/rollback/old-head/e3-release/
second-allowlist rejection matrix。packet 记录每条命令、UID、cwd、allowed path 和 expected digest；执行前逐字节
校验 packet digest。最终断言 permit issued/consumed、ledger attempts、Adapter、Popen、Provider/model calls 全为 0。

**Commit**

若记录公开结果：`docs(stage-d): record e4 host authority gate`

**Review gate**

host/root reviewer 与独立 verifier 从 Authority current head 和 local published state 双向重建 exact bindings，
并复核 crash/replay/rejection matrix；Critical/High/Medium=`0/0/0`。Task 12 PASS 不签发 Canary。

**Allowed external actions**

仅用户明确授权的 exact host/root deployment、bounded Home metadata read、Authority operation；无模型调用。

**Stop conditions**

secret 将写入仓库；host/commit/source/runtime/lock/schedule/ledger binding drift；Authority unavailable/same-UID/
stale/rollback/replay；local/Authority state 不一致或 crash recovery 不唯一；e3 被 release；第二 allowlist；任何
permit/ledger attempt/Adapter/Popen/model effect；无独立 host review。

## Task 13：一次性 e4 Transport Canary

**Files**

- Runtime/source: none
- External private state: fresh Canary packet/permit/consumption/receipt/termination
- Repository: only approved non-secret result projection and root three

**RED**

在签发前证明缺 fresh explicit user authorization、current different-UID Authority anchor、exact host binding 或
exact route contract 时 permit 生成/启动失败；Authority unavailable/stale/rollback/old-head、过期/replay、
Screen permit 和 e3 permit 均拒绝。对 issuer、public coordinator、live boundary 三个 earliest seam，以及 ledger
reserve/start/commit/close 的每个入口分别注入 stale/unavailable anchor，断言后续 permit/ledger/Adapter/Popen/
model spies=0；只在初始 admission 校验一次 anchor 的实现必须 RED。
另对每个 ledger operation 注入 raw before bytes/object/tree 进入 core、raw-before sibling digest drift 与 nested
Authority-head field/value smuggling，均须在 Authority prepare 和下游 effect 前拒绝。

**GREEN**

用户另行明确授权后签发并独立验证 one-time permit，执行 exactly 1 attempt / at most 1 model call /
120 seconds / no retry。issuer/coordinator/live boundary 每个 earliest seam，以及 generation ledger 的 reserve、
Popen 前 `mark_invocation_started`、终态 commit、phase close，都必须使用 Task 8.5 冻结的 production wrapper。
每个 earliest seam 先调用无 Authority/head 参数的 `verify_current_external_execution_anchor(...)`；每个 ledger
operation 则执行完整 external transition transaction，把 raw exact before bytes 作为独立 fsync 的 journal siblings，
只把其 exact `lock_before_bytes_digest` / `ledger_before_bytes_digest` opaque SHA-256 scalars 放入 recursively
no-head/no-raw core，并把 expected previous Authority head 仅作为 prepare 独立参数；由 prepare 持久绑定 tuple 并
返回 token+reserved next head，重算核对 sibling/core/candidate digests 后 fsync exact final after bytes/candidate，
再由 commit 推进到同一 head。
不得缓存初始 anchor，也不得把 transition 降级为
只读 revalidation。
完整持久化 Canary v3、persisted receipt v2、
Egress Receipt v3 和 permit consumption。crash/orphan 按已调用保守计数并使 e4 terminal。

**Commands**

执行前再次运行 zero-model readiness、current-anchor negative matrix 和 permit verifier；执行命令固定 120 秒
硬超时；每个 reserve/start/commit/close 通过冻结 transaction 记录 before/after Authority heads；执行后立即运行 anchor-chain、
receipt/termination/replay validator 和调用计数核对。

**Commit**

若公开投影获准：`docs(stage-d): record e4 transport canary outcome`

**Review gate**

独立 Canary reviewer 重建 result。只有 exact PASS 才能请求 Task 14；PASS 不自动授权 Screen。

**Allowed external actions**

仅用户对该 exact packet 明确授权的一次 Canary，最多 1 次模型调用。

**Stop conditions**

任何 Authority unavailable/stale/rollback/replay、anchor binding drift、失败或不确定结果使 e4 terminal；禁止
retry/replacement，Screen 永久阻塞。任一 seam 未 fresh revalidate、ledger transition 未 Authority commit 并推进
head，或超过/无法证明 1 call，
也立即 terminal。

## Task 14：绑定 short-lived operator risk acceptance 并签发一次性 Screen permit

**Files**

- Runtime/source: none
- External/private: non-secret acquisition record、operator risk acceptance/review、Screen packet/permit
- Repository: approved non-secret projections and root three only

**RED**

证明没有 exact successful Canary predecessor、risk acceptance 超过 900 秒、collector/operator/reviewer/
method/raw artifact/verdict/independence 任一缺失、claim 写成 provider freshness/backend identity、Task 9
schedule/decision digest 漂移或 Screen permit 未单独授权时均不能签发/执行。

**GREEN**

在 Canary PASS 后由具名 collector 按批准方法形成 retained raw non-secret acquisition record，具名 operator
签署 `short-lived-same-route-risk-accepted`，独立 reviewer 复算后，再由用户单独授权签发 40-call Screen
permit。本 Task 只 validate/bind Task 9 的唯一 schedule/decision digests，禁止生成、排序、替换或重冻结；
不执行 trial，也不把 900 秒窗口解释为 Provider freshness。

**Commands**

运行 risk record canonical/window/identity/method/raw-artifact/verdict/independence verifier、review digest verifier、
predecessor/host/Authority/permit verifier、Task 9 schedule equality 和 ledger-cap preflight；model-call count 仍为 1。

**Commit**

若公开投影获准：`docs(stage-d): accept bounded e4 screen risk`

**Review gate**

risk acquisition/acceptance 独立 review PASS；authorization reviewer 验证 Task 9 schedule 和 ledger 40 cap。
两者不同于 Screen result reviewer，且都不提供 provider freshness/backend identity claim。

**Allowed external actions**

只有用户分别授权的 non-secret acquisition/risk acceptance 与 Screen permit issuance；本 Task 模型调用=0。

**Stop conditions**

risk record 过期/超界、身份/方法/raw artifact/review 不闭合、Canary/host/source drift、缺用户授权，或
Task 9 schedule/decision digest 不完全相等。

## Task 15：执行 Screen40、独立复核并强制停止

**Files**

- Runtime/source: none
- External/private: 40 per-trial evidence roots、Receipt v3、Screen report、permit consumption
- Repository: approved non-secret Screen summary/review and root three only

**RED**

执行前验证第 41 个 counted Screen call、adaptive slot、重复 trial/root、index gap、wrong schedule、过期 risk acceptance、
permit replay、runtime drift、Authority unavailable/stale/rollback/old-head 都在出站前失败。每个 earliest seam 与
每个 ledger reserve/start/commit/close 分别注入失败 anchor，后续 permit/ledger/Adapter/Popen/model spies=0。
对每个 ledger operation 另注入 core raw-before payload、sibling/core/candidate digest drift 与 nested head smuggling，
同样必须在 Authority prepare 和下游 effect 前失败。
任何 preflight 非 PASS 不启动 Screen。

**GREEN**

用户另行明确授权后只运行冻结的 40-slot schedule；每次调用先分配唯一 root 并检查剩余 cap。禁止 retry/
追加；只有预注册且有持久 pre-Popen proof 的 `invocation_started=false` infrastructure failure 可在同一
slot 建立一次 replacement。每 slot 最多两个 attempt records/一个 replacement，而总 Screen conservative
model-call count 仍不超过 40。issuer/coordinator/live boundary 每个 earliest seam 调用冻结的无 Authority/head
参数 verifier；每次 ledger reserve、start、commit、close 都执行 Task 8.5 冻结的 full external transition
transaction，把 raw exact before bytes 作为独立 fsync 的 journal siblings，仅将其两个 exact opaque SHA-256
digests 放入 recursively no-head/no-raw core，并把 expected previous head 作为 prepare 独立参数；持久取得
reserved next head，重算核对 sibling/core/candidate digests 后，在 commit 前 fsync 显式绑定相同 before digests、
previous+reserved heads/core/final bytes+self 的 candidate，
并由 commit 推进到同一 head；禁止复用初始或上一 slot head，
也禁止只读校验后直接本地写入。
结束后关闭 workers，构造报告，独立 reviewer 分别重算 anchor heads、attempts、calls、receipts 与所有 digests。

**Commands**

执行 exact operator packet；每个 earliest seam fresh verify Authority head；reserve/start/commit/close 分别以
冻结 external transaction 完成 raw-before siblings 独立 fsync、digest-only core fsync、Authority prepare/reserved
head、sibling/core/candidate digest 重算核对、final-byte fsync、commit 和 exact local publication，Popen 前写
`invocation_started`，每个终态 commit Receipt/typed failure；每 slot 后运行
anchor/ledger/receipt/cap checkpoint。批次后运行 40-slot conservation、
no-active-worker、permit consumption、risk-acceptance-window-at-start、runtime zero-diff 和 independent review
validator。负例固定第 41 个 counted Screen call、单 slot 第三个 attempt、第二个 replacement；总调用上限
验证为 Canary conservative calls `<=1` + Screen conservative calls `<=40` = `<=41`。

**Commit**

若公开投影获准：`docs(stage-d): record e4 screen shadow review`

**Review gate**

独立 Screen result reviewer 给出 PASS/FAIL/INCONCLUSIVE，列 C/I/M。只有 PASS 才可标记
`screen-shadow-reviewed / mandatory-stop`，并可请求新的 Formal design/Generation review；e4 本轮仍不能
请求或签发 Formal authorization。其他结论同样不得重跑。

**Allowed external actions**

仅用户对 exact Screen permit/schedule 明确授权的最多 40 次模型调用。

**Stop conditions**

任一证据不可归因、receipt 丢失、调用计数不确定/超过 40、digest drift、unreviewed replacement、secret
exposure、Authority unavailable/stale/rollback/replay、任一 anchor revalidation 缺失、ledger transition 未推进
Authority head、ledger 不确定或 permit
问题，立即在可验证 current anchor 下 close Screen phase 并停止剩余 slots；若 current anchor 不可验证则禁止
继续写入并记录 terminal uncertainty；closed 不可跨 permit/
restart 重开。无论 Screen/review 结果为何，Task 15 后都 mandatory STOP；
不得运行 Formal、M1/M2、DEP、probation 或 production。

## 16. Traceability 与最终验收

| acceptance_id | scenario | owning tasks | evidence before claim |
|---|---|---|---|
| `e4-plan-contract` | Task0 只建立 e4 路线和 deny boundary | 0 | docs diff + traceability/migration/self-check；不构成 runtime PASS |
| `e4-generation-and-receipts` | e4-only live、e3 historical、Receipt v3/per-trial roots | 1, 2, 5, 6 | RED/GREEN logs + focused/full tests + independent reviews |
| `e4-risk-and-decision-contract` | operator risk acceptance, Formal hard deny and arm-specific decisions | 2, 3, 4, 8 | mutation matrix + claim-boundary review |
| `e4-authority-anchor-protocol` | production Authority不可注入；raw before bytes 仅作独立 fsync journal siblings，core 只含其 opaque SHA-256 digests 且递归 no-head/no-raw；独立 previous-head 参数、durable prepare tuple/reserved head、pre-commit final candidate 外部单调提交并闭合五窗口 recovery | 8.5 | focused/full TDD + raw-embed/digest-drift/nested-head-smuggling/tuple-binding/rollback/reserved-head/crash matrix + independent max review `0/0/0` |
| `e4-authority-source-closure` | exact 13-owner bytes、canonical JSON/SHA-256、Linux shell/CPython 3.12 real targets、pre-project-import isolated launcher；Task 9 partitions 10 immutable + 3 reviewed selectors and binds baseline/post-switch digests | 8.6, 9 | real sitecustomize/ambient tools/excluded init+generation+pyc markers、nested constant mutation、nofollow/nonblock/single-link/short-read/full ancestor/interpreter-target race、independent dual recompute + sequential docs/implementation reviews `0/0/0` |
| `e4-final-freeze` | all runtime changes precede Canary | 9, 10 | immutable commit + clean evidence + source review |
| `e4-push-host-authority` | exact remote and host-bound candidate | 11, 12 | separate user authorization + remote/host independent reviews |
| `e4-canary` | exact one attempt/call/120/no retry | 13 | permit, receipts, result review; absent until executed |
| `e4-screen-shadow` | bounded risk acceptance + at most 40 calls + independent review | 14, 15 | risk/review/permit/ledger/40 receipts/report/review; absent until executed |
| `post-screen-deny` | Formal/M1/M2/DEP/probation/production remain blocked | 15 | mandatory STOP state |

本地 implementation acceptance 要求所有 Task 1–9 的 tests/validators/reviews 完成，但不得因此把 Task
11–15 标为 PASS。整轮 acceptance 只在 Task 15 review 完成后成立，且名称必须保留 `Screen shadow`。

## 17. 唯一不可代理 handoff checklist

- [ ] 用户逐项授权 Task 11 push、Task 12 host/root/Authority、Task 13 Canary、Task 14 observation/permit、
      Task 15 Screen40；任何勾选都不能由代理推断。
- [ ] 运维给出 exact remote/ref、host、owner、approved paths、bounded Home/CLI/config/resource typed facts 和
      Authority output；secret bytes 不进入仓库。
- [ ] 独立 reviewer 分别给出 source、remote、host、Canary、admission、Screen 结论。
- [ ] Provider backend/epoch 不可得时，用户只接受
      `short-lived-same-route-risk-accepted-not-provider-freshness-or-backend-identity`。
- [ ] 未来 Formal/M2/probation 另行提供真实业务项目路径、样本、owner、rollback 与 DEP；本轮不准备假材料。
