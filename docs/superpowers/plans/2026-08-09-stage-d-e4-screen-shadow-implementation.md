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
review 留下两个 High 后触发 fix-loop breaker；Task 8.6 删除该 in-repo trust gate，改用 exact Git commit-tree
raw-blob protocol closure evidence。Task 9 scope audit 证明六个 selector 无法把 legacy e3/v1/v2 downstream
直接变成 e4 live。Task 8.7 因而先在 `LIVE=e3` 下准备完整 e4 production-candidate downstream，Task 8.8
从迁移后 tree 重新冻结/review exact 11 owners；Task 9 最后只切 public aliases/selectors 与非自引用 freeze，Task 10 的
child evidence commit 才正式绑定 parent freeze commit/tree/closure；authority lock 继续拒绝。Task 12 才在 exact pushed host 发布 different-UID Authority 锚定的部署态
release，Task 13/15 在每个 earliest seam 固定验证 current anchor，并为每个 ledger transition 提交和推进
Authority external head。

**Current plan-review status:** round4 commit `83fe20b` independent review FAIL Critical/High/Medium=`0/1/0`；本final
round5只闭合Task8.7 signed permit/envelope/Authority operation与consume-artifact docs合同，Task8.7/8.8/9
runtime/tests与全部external actions仍blocked；若本round fresh review仍非`0/0/0`则停止并请求architecture裁决。

**Tech Stack:** Python standard library、`unittest`、Git object database、canonical JSON/SHA-256、POSIX lock/fsync/atomic rename。

**Design:** `docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md`

**Target generation:** `ghb-stage-d-g10-gpt-5p6-sol-high-e4`

**Round endpoint:** 1 Canary + 40 Screen shadow + independent Screen review, then STOP

**Maximum model calls:** 41

**Not in this round:** Formal execution, M1, M2, DEP, probation, production

## 0. 全局执行协议

### 0.1 TDD 与提交纪律

Task 1–8.8 必须按以下顺序执行，不能把 RED 和 GREEN 合并为事后补测：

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
- Task 8.7 全程保持 `LIVE_SOL_HIGH_GENERATION=E3_SOL_HIGH_GENERATION`，完成 explicit historical e3 与 e4
  production-candidate downstream 分流；Task 8.7 implementation review `0/0/0` 后才能进入 Task 8.8。
- Task 8.8 不建立 launcher/API digest；从迁移后 exact commit tree 重新冻结/review exact 11 owners。Task 9 对
  Task 8.8 baseline 固定 8 immutable raw blobs zero diff + 3 canonical selector changes，分别绑定 baseline/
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
records exact equal。8 immutable owners要求Task8.8 baseline/post raw blob size+SHA256 exact equal；authorization/
coordinator/live_boundary生成lexicographic exact 3-element selector array，每项 exact keys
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
4. RED：8 immutable equality；3-selector canonical array拒绝fourth/omitted/wrong order/key/size/hash/non-selector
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
emitter未独立复算即受信、selector record或8 immutable equality失败、e3/e4解锁、side effect、scope越界均停止。
外部动作始终为0，不重开Task8.5 fix-loop。

## Task 8.7：在 `LIVE=e3` 下完成 e4 downstream production-candidate preparation

**Files — production allowlist exact**

- Modify: `tools/ghb_phase1b/auth_route.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Modify: `tools/ghb_phase1b/egress_guard.py`
- Modify: `tools/ghb_phase1b/egress_receipt.py`
- Modify: `tools/ghb_phase1b/transport_canary.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/readiness_manifest.py`
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/network_policy.py`
- Modify: `tools/ghb_phase1b/materials.py`
- Modify: `tools/ghb_phase1b/config.example.json`
- Modify: `tools/ghb_phase1b/execution_ledger.py`
- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Modify: `tools/ghb_phase1b/completion_authority_service.py`
- Forbidden production: `generation_contract.py`、`frozen_inputs.py`、其余 runtime、starter、benchmark、tracked evidence。

**Tests allowlist exact**

`test_generation_contract.py`、`test_auth_route.py`、`test_authorization_packet.py`、`test_manifest.py`、
`test_live_boundary.py`、`test_coordinator.py`、`test_adapter.py`、`test_codex_bridge.py`、`test_egress_guard.py`、
`test_egress_integration.py`、`test_egress_receipt_v2.py`、`test_egress_receipt_v3.py`、`test_materials.py`、
`test_route_readiness.py`、`test_readiness_manifest.py`、`test_transport_canary.py`、
`test_stage_d_security_regressions.py`、`test_e4_phase_security_mutations.py`、`test_external_execution_lock.py`、
`test_formal_hard_deny.py`、`test_execution_ledger.py`、`test_authority_deployment.py`、
`test_completion_authority_service.py`。`test_frozen_inputs.py` 不在 Task 8.7 scope。

**Interfaces and invariants**

- Consumes: Task 1 ledger/Receipt v3/global lock、Task 5/6 dormant e4 schemas、Task 8.5 transaction wrappers。Review
  已给出exact RED：active orphan recovery缺Authority transaction，且单phase active state不能表达Canary→Screen。
  只允许在本Task exact 18 production/23 tests scope内扩展这些owner interfaces。
- Produces: explicit e3 implementations and explicit e4 production-candidate implementations。Task 9 public aliases
  只选择已存在实现，不再迁移下游逻辑。
- `LIVE_SOL_HIGH_GENERATION` 与 `SOL_HIGH_CONTRACT` 全 Task 保持 e3。public e3 builders/validators/runners 行为不变；
  e4 candidate 必须通过显式 e4 functions/types 调用，不得借 `LIVE` alias。
- `EgressAttemptBinding` v2、readiness v2/readiness-manifest v2、Canary report v2/receipt v1 全部显式绑定
  `E3_SOL_HIGH_GENERATION`；historical parser 不得引用 `LIVE_SOL_HIGH_GENERATION`。
- e4 candidate exact uses: auth route v2；Route Readiness/Readiness Manifest v3；Execution Ledger v1；
  `EgressAttemptBindingV3` + `guard-receipt-v3.json`；Transport Canary report v3 + persisted receipt v2；
  network policy/egress guard v2 只在其 digest 显式绑定 e4 route v2 且拒绝 e3 current digest 时保留 schema v2。
- `validate_dormant_e4_*` 继续表示 pure dormant parsing。新增/提升的 e4 candidate admission 不得伪装成该
  dormant API；公开 alias 在 Task 9 前仍指向 e3 implementation。
- e3 `config.example.json` 内容移入明确 historical block；独立 e4 candidate config/materials fixture 使用 e4 route/
  readiness/V3 bindings，不能机械改写历史 fixture。
- Execution Ledger v1 `permit_digest`改为late-bound nullable field。Task12 ledger creation exact只接受null；null state
  仅允许dormant/unopened empty，或active `unopened|open` empty，且`attempts=[] / attempt_record_count=0 /
  conservative_model_call_count=0 / next_attempt_ordinal=1`、无reservation/pending prepare。Initial release与handoff
  不签phase permit并保持null；handoff core/record的`screen_permit_digest`及active-state v2 `permit_digest`必须null。
- `live_boundary.E4PhasePermit` 是 exact three-slot built-in closed type，只能由模块私有 seal 构造，拒绝
  mapping/Protocol/duck/subclass。Permit只能经fixed concrete CompletionAuthority专用closed issue/verify operation
  产生/验证；生产序固定为 `authorization` exact signed record → `live_boundary`
  fresh validate/seal → `coordinator` opaque pass-through → `execution_ledger.reserve_first_e4_attempt`。
- 唯一 production first owner exact 签名为
  `reserve_first_e4_attempt(*, phase_permit: E4PhasePermit, lock_root: Path, ledger_root: Path, slot_id: str,
  evidence_root_digest: str) -> dict[str, object]`。它不接受permit digest/generation/phase/schedule/header/host/
  Authority/head/verifier/callback/capability/replacement；内部重验generation/phase/schedule/header/host/Authority/
  expiry/replay/nonce/domain/key/signer/signature并从canonical full-envelope bytes派生digest，first Authority transaction
  用fixed saved envelope/journal/no-replace marker原子绑定core/candidate/active-state/ledger/ordinal=1并消费permit exactly once。
- 旧public `reserve_attempt(..., permit_digest=...)` 不得用于e4 production。Digest-only mutation 只是
  module-private primitive，要求不可导入/序列化/伪造的identity capability；只有模块内单一
  sealed reservation-owner closure持有/使用该capability。Public first function与
  `reserve_bound_e4_attempt(*, lock_root, ledger_root, slot_id, evidence_root_digest, replacement_of=None)` 都是不接受
  capability的fixed front door并委派给同一owner。Bound path从selected ledger读已绑digest，不再接受permit/
  digest或重复consume。
- Active `recover_orphan_attempts()`先证明worker lease已dead，再按ordinal升序为每个reserved attempt执行一个
  `recover_orphan_attempt` Authority transaction。该kind在service/deployment/ledger三处exact allowlist一致；绑定
  ordinal、原permit/evidence-root digest、receipt=`null`与fresh recovery epoch。每个core/candidate可byte-identical
  replay；conservative counters exact-once，已提交ordinal不能重复恢复。
- `handoff_canary_to_screen(*, lock_root: Path, ledger_root: Path)`是唯一phase handoff owner，签名不接受Authority/head/
  verifier/callback/binding。它要求Canary ledger closed/finalized、exact one committed conservative call、no active
  worker；Task12已在同一fixed root预置独立dormant/unopened/empty Screen ledger与exact Task9 frozen header，prior count=1。
  Handoff后Screen仅selected/active且`phase_state=unopened`，Task15才用冻结transition打开。
- Handoff core递归no-Authority-head/no-raw，只含closed business和before-sibling opaque digests；
  `expected_previous_head`仅为`execution_anchor_prepare(expected_previous_head, core)`独立参数并进入durable prepare
  tuple，`reserved_next_head`仅进入durable prepare record与final candidate。Final candidate显式绑定previous/reserved、
  core/prepare、全部before与final bytes/self digests；Authority commit只推进到已保留head且不改final bytes。
- Production e4 candidate issuer、live boundary、coordinator三个earliest entry，以及每个active
  open/reserve/start/commit/recover/close/handoff transition，使用现有固定
  `verify_current_external_execution_anchor(lock_root=...,ledger_root=...,expected_binding=...)` fresh核对current
  Authority/lock/selected ledger exact同一head；不缓存head，不接受caller Authority/head。正常locked path先拒绝且
  Authority/downstream spies=0；synthetic reviewed-release control越过lock后必须调用production verifier，失败时
  permit/ledger/Adapter/Guard/Popen/provider/network spies=0。

**Permit lifecycle / first-reservation transaction**

- Change `create_execution_ledger(..., permit_digest: str | None)` and v1 validation so production creation accepts only
  exact null. A null ledger is valid only as dormant `unopened` empty or active `unopened|open` empty；both require exact
  zero phase counters, ordinal=1, no attempts/reservations/recovery epoch/pending prepare. Screen generation prior count=1
  remains valid because its phase conservative count is zero. Closed/nonempty/prepared/bound→null is always invalid.
- Task12 creates both phase ledgers null. `initial-release` opens/selects Canary without binding a permit；handoff selects
  Screen but leaves it unopened and null. Handoff validates parsed Screen ledger null before core, carries exact
  `screen_permit_digest=null` in core/record, and publishes active-state v2 `permit_digest=null`.
- Implement exact `stage_d_e4_phase_permit_v1` canonical JSON using UTF-8, no BOM/newline,
  `sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False`, exact JSON builtins/NFC strings and rejection
  of duplicate/missing/extra keys, float/bytes/subclass. Its non-null signed-body fields in lexicographic order are:

```text
authority_contract_digest
authority_current_head
authorization_phase
authorization_record_digest
experiment_generation
expires_at_utc
host_binding_digest
issued_at_utc
ledger_header_digest
permit_id
record_type
schedule_digest
schema_version
single_use_nonce
test_only
```

  Freeze `record_type=stage_d_e4_phase_permit_body_v1`, `schema_version=1` exact int,
  `experiment_generation=ghb-stage-d-g10-gpt-5p6-sol-high-e4`, phase exact `canary|screen`, all digest/head fields as
  lowercase `sha256:` values, permit id/nonce as 16–256 `[A-Za-z0-9._:-]` strings, timestamps exact UTC whole seconds,
  `issued<=now<=expires` and `0<expires-issued<=900s`. Production requires `test_only=false`.
- Freeze the non-null envelope fields in lexicographic order as
  `algorithm,key_id,record_type,schema_version,signature,signed_body,signer_identity` with exact
  `external-hmac-sha256-v1 / stage_d_e4_phase_permit_v1 / 1 / ghb-completion-authority-v1`, pinned SHA-256 key id and
  64-lowercase-hex signature. Signature bytes are exactly
  `b"stage-d-e4-phase-permit-signature-v1\\0" + canonical_json({algorithm,key_id,signed_body,signer_identity})` where the
  braced object has those exact four fields; `permit_digest` is SHA-256 of exact canonical full-envelope bytes.
- Add closed `issue_e4_phase_permit` / `verify_e4_phase_permit` methods and socket operations to
  `CompletionAuthorityLedger`/`CompletionAuthorityServer` plus a module-private production wrapper in existing
  `authority_deployment.py`. That wrapper obtains exact concrete `ExternalCompletionAuthority` from
  `get_completion_authority()` and calls its existing internal `_request` only with compile-time constant operation names；
  it never exposes operation/client/transport. `generation_termination.py` and its test remain outside Task8.7 diff.
  Issue accepts only closed authorization/schedule/header/host/current-head bindings;
  service generates issued time/nonce/permit id, validates requested expiry and current execution head, signs and returns exact
  envelope bytes. Verify accepts only exact envelope bytes and revalidates schema/domain/key/signature/window/current head/
  replay. Both must come from `get_completion_authority()` via operator-owned pins, fixed socket and pinned `SO_PEERCRED`;
  no public signer/verifier/transport/key/socket/Authority injection and no generic sign/commit/verify/attest substitution.
  The only private `_..._for_test` seam requires exact `allow_test_seam is True`, concrete `_TestCompletionAuthority` and
  test-owned temporary root, signs `test_only=true`, and all production APIs/CLI reject it and its artifact.
- Close wire fields exactly. `e4_phase_permit_issue` request has
  `authority_contract_digest,authority_current_head,authorization_phase,authorization_record_digest,expires_at_utc,
  experiment_generation,host_binding_digest,ledger_header_digest,operation,protocol,schedule_digest`；protocol is
  `ghb-completion-authority-v1`, and service—not caller—adds issued time/permit id/nonce after validating requested expiry.
  Its response is existing exact common `status,authority_id,algorithm,key_id,ledger_head` plus base64
  `canonical_envelope,authority_current_head,permit_digest`. `e4_phase_permit_verify` request is exact
  `canonical_envelope,operation,protocol`; response is common plus `authority_current_head,permit_digest,verified=true`.
  Require standard padded base64 byte round-trip and append-only issue/verify events binding permit id/nonce/digest；unknown
  request/response fields or replay producing a second permit/different envelope fail closed.
- Add exact `E4PhasePermit` in `live_boundary.py` as `@dataclass(frozen=True, slots=True, init=False)` with slots only
  `(_canonical_envelope_bytes,_permit_digest,_snapshot)`. Read-only properties return immutable exact bytes/digest and a
  recursively deep-frozen `MappingProxyType`/tuple/scalar snapshot；there is no `__dict__`, setter, public constructor or
  pickle/copy reducer. A module-private seal fills slots only after fixed Authority verify and fresh lock/host/head checks.
  Every consumer validates exact type, private identity, slot bytes/digest/snapshot equality；mapping, Protocol/duck object,
  subclass and partial object fail before callbacks. `authorization.py` owns issue/verify, `live_boundary.py` owns sealing,
  `coordinator.py` treats the object as opaque, and the ledger owns consumption. These owners are already in exact 18 scope.
- Freeze the only production first-reservation interface exactly as:

```python
def reserve_first_e4_attempt(
    *,
    phase_permit: E4PhasePermit,
    lock_root: Path,
    ledger_root: Path,
    slot_id: str,
    evidence_root_digest: str,
) -> dict[str, object]: ...
```

  It accepts no caller-supplied permit digest, generation/phase/schedule/header/host/Authority/head/verifier/callback/
  capability or replacement. Inside the fixed owner, revalidate exact type, canonical envelope bytes, generation, phase,
  frozen schedule/header, pushed host, fresh Authority/lock/selected-ledger head, expiry window, replay registry, nonce,
  signature domain/key/signer/signature, then derive the permit digest internally. A direct `permit_digest=` or `verifier=` keyword is a TypeError and
  no fallback/overload/`**kwargs` may exist.
- Remove the public e4 digest mutation surface. Keep a digest-only mutation primitive module-private behind an identity
  capability that cannot be imported, serialized or passed by callers. One module-internal sealed reservation-owner closure
  is the only capability holder/caller; the fixed public `reserve_first_e4_attempt` and no-permit/no-digest
  `reserve_bound_e4_attempt(*, lock_root, ledger_root, slot_id, evidence_root_digest, replacement_of=None)` merely delegate
  to it and cannot accept the capability. The first path persists/consumes the sealed permit exactly once
  and binds one ordinal=1. Steady reservations read the immutable digest from the selected ledger and never read/reconsume
  the permit or nonce marker. `evidence_root_digest` is evidence identity, not a caller-supplied permit digest.
- For each existing phase namespace hash `N`, freeze the descriptor-relative names
  `N.first-reservation-permit.v1.json`, `N.first-reservation-journal.v1.json` and
  `N.phase-permit-consume-marker.v1.json`. Root is owner-only `0700`; all leaves are owner-only `0600`, regular,
  nofollow, nlink=1, accessed under the same root fd and file+directory fsynced. The permit sibling is exact canonical
  envelope bytes；journal stores only its bytes digest and head-free core stores only opaque `permit_digest`, never raw
  permit/nonce/signature/marker/journal.
- Freeze `stage_d_e4_first_reservation_journal_v1` / schema exact int 1 fields in lexicographic order:

```text
active_state_before_bytes_digest
authority_expected_previous_head
authority_prepare_record_digest
authority_prepare_token_digest
authority_reserved_next_head
candidate_digest
core_digest
final_active_state_bytes_digest
final_ledger_head_bytes_digest
final_ledger_history_bytes_digest
final_ledger_snapshot_bytes_digest
final_lock_bytes_digest
journal_state
ledger_before_bytes_digest
lock_before_bytes_digest
permit_consume_marker_bytes_digest
permit_consume_marker_self_digest
permit_digest
permit_envelope_bytes_digest
publication_bitmap
record_type
schema_version
self_digest
single_use_nonce_digest
transaction_digest
```

  All digests/heads are non-null canonical SHA-256；journal self digest removes only itself. `publication_bitmap` exact boolean keys are
  `active_state/ledger_head/ledger_history/ledger_snapshot/lock`. Journal state advances only adjacent
  `prepared -> marker-planned -> marker-temp-created -> marker-bytes-fsynced -> marker-linked ->
  marker-directory-fsynced -> permit-consumed -> authority-committed -> publishing -> finalized`; each replace is
  checked full-write, file fsync, atomic rename and parent dir fsync. Missing/extra/order/version/state skip/backtrack fail.
- Freeze fixed final marker path `N.phase-permit-consume-marker.v1.json` and exact
  `stage_d_e4_phase_permit_consume_marker_v1` / schema exact int 1 fields in lexicographic order:

```text
authority_expected_previous_head
authority_prepare_record_digest
authority_reserved_next_head
core_digest
permit_digest
permit_envelope_bytes_digest
record_type
schema_version
self_digest
single_use_nonce_digest
status
transaction_digest
```

  Status is exact `consumed-before-authority-commit`; self digest removes only itself. Define `transaction_digest` as the
  canonical SHA-256 of exact `{authority_expected_previous_head,authority_reserved_next_head,core_digest,permit_digest}`.
  Marker omits candidate digest to avoid a fixed point. Marker/candidate/active-state v2/ledger v1 carry the same
  transaction+permit digests；candidate additionally binds marker full-bytes+self digests, and state/ledger bind marker self
  digest. Extend final-candidate closed fields with `first_reservation_transaction_digest`,
  `permit_consume_marker_bytes_digest`, `permit_consume_marker_self_digest`, `permit_envelope_bytes_digest` and
  `single_use_nonce_digest`; add nullable `first_reservation_transaction_digest` and
  `permit_consume_marker_self_digest` to active-state v2 and ledger v1. Both are null only before first reservation, become
  non-null with `permit_digest` at ordinal=1, and all three remain immutable.
- Do not reuse old `consume_live_permit()` O_EXCL-existence semantics. After journal contains saved final marker bytes/
  digests, create a transaction-bound same-directory `0600 O_NOFOLLOW|O_CLOEXEC|O_CREAT|O_EXCL` temp only as staging,
  checked full-write and fd-fsync it, recheck regular/mode/inode/nlink/size, atomically no-replace hard-link it to the fixed
  final name, fsync the directory, advance journal to `permit-consumed`, unlink temp and fsync the directory again. Temp/
  O_EXCL/partial existence is never consumption evidence. Add crash injection after temp create, every short/partial write,
  file fsync, link, first dir fsync, journal advance, unlink and second dir fsync.
- The first Authority core carries exact null/empty before-ledger digest, internally derived permit digest, slot/root and
  ordinal=1；final ledger/history/head, active-state v2, candidate and first attempt carry the same permit/transaction/marker
  bindings. Persist/fsync exact envelope sibling, journal, candidate and saved marker bytes before consuming；then publish
  the no-replace marker within the valid window, Authority-commit one head and publish one reservation. Repeated permit is
  rejected; only this journal-bound transaction may return ordinal=1.
- Steady/new-reservation validation requires null/empty ledger to have no journal. The sole transitional recovery exception
  is exact active/open/null/empty/ordinal=1 before bytes plus the one fixed namespace artifact set. Recovery reads saved
  envelope bytes and repeats canonical/schema/domain/key/signature/current-binding/window/replay checks；it never accepts a
  replacement caller object/bytes. Unconsumed recovery continues once only while the same window is current and final
  marker absent；consumed recovery accepts only the complete fixed marker for the same transaction/permit/nonce/heads.
  A journal-owned temp/partial is completed byte-identically from saved marker bytes. Before Authority commit, inability to
  prove ownership/bytes/prefix fails closed before commit；after commit only saved candidate/final bytes may complete the
  same transaction, otherwise terminal uncertainty. At `permit-consumed`, current head equals previous；at
  `authority-committed|publishing|finalized`, it equals reserved. Missing saved permit bytes, foreign/incomplete/duplicate/
  ambiguous/tampered path/journal/marker/temp, mode/link/schema/status/selfdigest/head drift or ordinary/cross-phase replay
  fails before new ordinal/effect.
- Once non-null, `permit_digest` is immutable for the phase. Later reserve/start/commit/recover/close transactions bind the
  existing digest and every attempt must equal it；no operation can replace/clear it. A permit already bound to another
  phase/ledger, wrong/replayed/expired permit, direct digest injection or a second digest fails before journal creation,
  ordinal allocation, Adapter/Guard/Popen/provider/network effects.

**Handoff closed schemas / canonical order**

全部四类 object 必须使用
`json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")`，无 BOM/
newline；key UTF-8 byte lexicographic order、array schema order、lowercase `sha256:`，拒绝 float、duplicate/missing/
extra key与非exact scalar type。下列 exact fields 以 canonical key order 列出；self digest 对移除自身 digest 字段后的
canonical bytes计算。

`record_type=stage_d_canary_screen_handoff_core_v1` / `schema_version=1`（exact integer）：

```text
active_state_after_revision
active_state_before_bytes_digest
canary_conservative_model_call_count
canary_finalized
canary_ledger_after_revision
canary_ledger_before_revision
canary_ledger_head_before_bytes_digest
canary_ledger_head_self_digest
canary_ledger_header_digest
canary_ledger_history_before_bytes_digest
canary_ledger_self_digest
canary_ledger_snapshot_before_bytes_digest
canary_model_call_cap
canary_phase_state
canary_schedule_digest
generation_call_count_before_phase
generation_model_call_cap
lock_after_revision
lock_before_bytes_digest
record_type
runtime_commit
runtime_digest
schema_version
screen_ledger_after_revision
screen_ledger_before_revision
screen_ledger_head_before_bytes_digest
screen_ledger_head_self_digest
screen_ledger_header_before_bytes_digest
screen_ledger_header_digest
screen_ledger_history_before_bytes_digest
screen_ledger_self_digest
screen_ledger_snapshot_before_bytes_digest
screen_model_call_cap
screen_permit_digest
screen_phase_state
screen_schedule_digest
selected_phase
source_digest
transition_kind
```

Constants exact：kind `handoff_canary_to_screen`、selected phase `screen`、Canary `closed/finalized=true/call=1/cap=1`、
Screen `unopened/prior=1/cap=40/permit=null`、generation cap=41。Canary after revision equals before；Screen after=before+1。
`*_ledger_head_*_bytes_digest`只表示ledger-head artifact raw bytes的opaque digest，不是Authority head；closed recursive
validator必须同时拒绝任何known Authority head field/value/encoding、raw/object/tree/token/final material。

`record_type=stage_d_authority_execution_state_v2` / `schema_version=2`（exact integer）：

```text
attempt_ordinal
authority_uid
canary_conservative_model_call_count
canary_finalized
canary_ledger_head_self_digest
canary_ledger_header_digest
canary_ledger_revision
canary_ledger_self_digest
canary_model_call_cap
canary_phase_state
canary_schedule_digest
current_external_monotonic_head
evidence_root_digest
experiment_generation
first_reservation_transaction_digest
generation_call_count_before_phase
generation_model_call_cap
lock_after_revision
lock_after_self_digest
lock_before_revision
lock_before_self_digest
permit_consume_marker_self_digest
permit_digest
previous_external_monotonic_head
publication_status
receipt_digest
record_type
runtime_commit
runtime_digest
schema_version
screen_ledger_head_self_digest
screen_ledger_header_digest
screen_ledger_revision
screen_ledger_self_digest
screen_model_call_cap
screen_phase_state
screen_schedule_digest
selected_phase
self_digest
source_digest
state_revision
test_only
transition_core_digest
transition_kind
```

Task12 initial publication与之后每个active transition只写v2。Initial state selected Canary、Canary open、Screen
unopened/dormant、Canary not finalized且`permit_digest=null`；handoff final selected Screen、Canary closed/finalized、
Screen仍unopened且`permit_digest=null`。previous/current只是在commit后
验证的state facts；current exact等于Authority、lock与selected ledger head。Initial release/handoff/Task15 pre-reserve
Screen open时attempt/permit/root/receipt、`first_reservation_transaction_digest` 与
`permit_consume_marker_self_digest`全null；first reserve起三者为同一 transaction 的 immutable non-null bindings，
close只令attempt/root/receipt为null而必须保留permit/transaction/marker bindings。

`record_type=stage_d_canary_screen_handoff_record_v1` / `schema_version=1`（exact integer）：

```text
active_state_self_digest
canary_conservative_model_call_count
canary_finalized
canary_ledger_head_self_digest
canary_ledger_header_digest
canary_ledger_revision
canary_ledger_self_digest
canary_model_call_cap
canary_phase_state
canary_schedule_digest
core_digest
final_active_state_bytes_digest
final_canary_ledger_head_bytes_digest
final_canary_ledger_history_bytes_digest
final_canary_ledger_snapshot_bytes_digest
final_lock_bytes_digest
final_lock_self_digest
final_screen_ledger_head_bytes_digest
final_screen_ledger_header_bytes_digest
final_screen_ledger_history_bytes_digest
final_screen_ledger_snapshot_bytes_digest
generation_call_count_before_phase
generation_model_call_cap
handoff_digest
record_type
runtime_commit
runtime_digest
schema_version
screen_ledger_head_self_digest
screen_ledger_header_digest
screen_ledger_revision
screen_ledger_self_digest
screen_model_call_cap
screen_permit_digest
screen_phase_state
screen_schedule_digest
selected_phase
source_digest
transition_kind
```

Record无Authority head/token/raw/candidate digest；`handoff_digest`是self digest。它绑定closed Canary predecessor、
unopened Screen和exact null `screen_permit_digest`、两phase schedule/header、1/40/41与prior=1、core及所有final
artifact bytes，避免record↔candidate循环。

`record_type=stage_d_canary_screen_handoff_candidate_v1` / `schema_version=1`（exact integer）：

```text
active_state_before_bytes_digest
authority_prepare_record_digest
canary_ledger_head_before_bytes_digest
canary_ledger_history_before_bytes_digest
canary_ledger_snapshot_before_bytes_digest
candidate_digest
core_digest
expected_previous_head
final_active_state_bytes_digest
final_active_state_self_digest
final_canary_ledger_head_bytes_digest
final_canary_ledger_history_bytes_digest
final_canary_ledger_self_digest
final_canary_ledger_snapshot_bytes_digest
final_handoff_record_bytes_digest
final_lock_bytes_digest
final_lock_self_digest
final_screen_ledger_head_bytes_digest
final_screen_ledger_header_bytes_digest
final_screen_ledger_header_self_digest
final_screen_ledger_history_bytes_digest
final_screen_ledger_self_digest
final_screen_ledger_snapshot_bytes_digest
handoff_digest
lock_before_bytes_digest
prepare_token_digest
record_type
reserved_next_head
schema_version
screen_ledger_head_before_bytes_digest
screen_ledger_header_before_bytes_digest
screen_ledger_history_before_bytes_digest
screen_ledger_snapshot_before_bytes_digest
test_only
transition_kind
```

Candidate只在prepare record已durable后建立；`candidate_digest`为self digest。Commit须验证exact previous/reserved tuple、
core/prepare、before/final bytes/self和handoff digest，且不得生成/替换head或修改任何final bytes。

**Handoff journal / publication order**

Core前依次fsync exact siblings：
`lock-before.bin,canary-ledger-history-before.bin,canary-ledger-snapshot-before.bin,canary-ledger-head-before.bin,
screen-ledger-history-before.bin,screen-ledger-snapshot-before.bin,screen-ledger-head-before.bin,
screen-ledger-header-before.bin,active-state-before.bin`。Prepare后持久`prepare-record.json`，再依次fsync
`lock-after.bin,canary-ledger-history-after.bin,canary-ledger-snapshot-after.bin,canary-ledger-head-after.bin,
screen-ledger-history-after.bin,screen-ledger-snapshot-after.bin,screen-ledger-head-after.bin,
screen-ledger-header-after.bin,active-state-after.json,handoff-record.json,final-candidate.json`；这些`after` siblings就是
transaction的exact final artifacts。Canary三份after bytes与Screen header after必须分别exact等于before；每次写后重读重算并directory-fsync。

Commit后local publish fixed order为`lock → Canary immutable equality check → Screen history/snapshot/head → Screen
header immutable equality check → active state → handoff record → finalized journal`。pre-prepare/post-prepare/
post-candidate/post-commit和该publish order的每个one-file prefix均有crash injection；恢复只能使用相同saved core/
prepare/candidate并byte-identical replay，否则在下一Authority transition/local mutation前fail closed。

**RED → GREEN sequence**

1. RED historical binding：重签 v2 receipt/readiness/canary fixtures 后切换测试用 `LIVE`，证明三个 historical
   readers 与 `EgressAttemptBinding` 会错误改变含义；记录 exact failures。
2. GREEN historical binding：只把这些 owners 固定到 explicit E3，focused + full GREEN；commit
   `fix(stage-d): pin e3 historical runtime contracts`。
3. RED route/readiness：证明 bridge/network/materials/current config 没有显式 e4/v2 route path，current writers 仍产
   readiness v2；e3 artifacts 被 current candidate 接受或 e4 artifacts被 legacy validator拒绝。
4. GREEN route/readiness：建立 explicit e4 route consumers、readiness v3 writers/manifest 与独立 e4 fixture；
   `LIVE=e3` regression、focused + full GREEN；commit `feat(stage-d): prepare e4 route and readiness`。
5. RED V3/ledger：证明 Adapter/HostEgressGuard/Canary/Screen candidate 仍建立 v2 binding、
   `guard-receipt-v2.json`、Canary v2/receipt v1，且 Screen/Canary 未执行 ledger open/reserve/start/commit/close。
6. GREEN V3/ledger：explicit e4 Adapter/Guard/Canary/Screen candidate 只使用 Binding/Receipt v3、Canary v3/
   receipt v2 与两个独立phase ledger v1；crash/replacement/cap/receipt persistence tests GREEN。
7. RED active recovery：把 dormant ledger release 为synthetic reviewed active control，建立dead-worker reservation；
   现有`recover_orphan_attempts()`因没有Authority transition而RED。逐项注入live worker、wrong ordinal/order、epoch/
   permit/evidence drift、prepare/commit/local-publish crash、old-head replay与重复恢复，全部必须在下一local mutation前RED。
8. GREEN active recovery：service/deployment/ledger同时增加exact kind `recover_orphan_attempt`；active public recovery
   按ordinal升序逐项transaction，exact-once计数并逐head推进；所有journal窗口byte-identical replay。完成focused+
   full GREEN；commit `feat(stage-d): anchor e4 orphan recovery`。
9. RED sealed permit lifecycle：先保留creation/null-empty负例，再证明现有public
   `reserve_attempt(..., permit_digest=...)` 可直接注入digest。新增对 exact first-owner signature 的
   `permit_digest=`/`verifier=`/generation/phase/header/host/Authority/callback/`**kwargs` 调用，伪造
   capability、mapping/duck/subclass permit、wrong generation/phase/schedule/header/host/Authority、expired/replayed
   nonce、wrong nonce/signature，全部在journal/consume/ordinal/effect前RED。逐field测试body/envelope missing/extra/
   order/type/null/version/NFC/canonical bytes，wrong signer/domain/key/algorithm/signature、caller signer/verifier/
   transport/key/socket注入、通用sign/commit伪装、private seam/`test_only=true`、E4PhasePermit wrong slots/snapshot，
   并证明first reserve之后同phase steady reservation重复consume或仍接受permit/digest也必须RED。
10. RED first-journal recovery：steady/new null ledger只允许no journal。对唯一transitional
    first-reserve artifact set注入missing saved envelope bytes、foreign/incomplete/duplicate/ambiguous path/journal/
    marker/temp、before/envelope/nonce/signature/domain/key/core/prepare/candidate/final artifact/publication bitmap/
    marker status/transaction/selfdigest drift，以及`permit-consumed` current head非previous、`authority-committed|
    publishing|finalized` current head非reserved，全部RED。对marker temp create、每次short/partial write、file fsync、
    hard-link、first dir fsync、journal advance、unlink、second dir fsync与后续local publish每个prefix注入crash；正例
    必须从saved exact envelope/marker/candidate bytes恢复原transaction/ordinal=1，tamper/replay不得被当作recovery。
11. GREEN sealed permit lifecycle：在existing `authorization/live_boundary/coordinator/execution_ledger` owners内
    并复用existing `completion_authority_service/authority_deployment` owners，实现专用closed
    issue/verify operations、exact envelope/`E4PhasePermit`、fixed pinned transport、exact call order与上述唯first owner；移除e4 public digest surface，以
    closure-held identity capability锁住private digest primitive。First owner内部fresh重验、派生digest、持久
    envelope sibling/journal/candidate、以no-replace marker consume exactly once、绑定core/candidate/active-state/
    ledger/ordinal=1；exact every-prefix recovery 不建第二transaction。`reserve_bound_e4_attempt` 只从selected ledger
    引用immutable digest且不再consume。
    完成focused+full GREEN；commit `feat(stage-d): seal first reservation permit`。
12. RED phase handoff：证明closed Canary active ledger/state不能直接作为Screen ledger；Canary未finalized、0/2 calls、
   active worker、Screen非dormant/unopened/empty、wrong schedule/header/caps/prior-count/old-head/repeat均RED。对四schema
   逐项注入missing/extra/out-of-order key、wrong record type/version/type、raw/core head smuggling、before/final sibling
   digest drift及Screen permit非null；对pre-prepare/post-prepare/post-candidate/post-commit与local publish每个one-file
   prefix crash注入，任何partial publish/recovery/replay非byte-identical都RED。
13. GREEN phase handoff：实现fixed `handoff_canary_to_screen(*,lock_root,ledger_root)`和exact同名Authority transition，
    只使用head-free core、独立previous prepare参数、durable reserved head与closed final candidate，原子推进Authority
    head并replay-safe发布独立但仍unopened的Screen ledger/header、active-state v2和handoff record；closed Canary bytes
    保持immutable且Screen permit始终null。完成focused+full GREEN；commit
    `feat(stage-d): bind canary screen ledger handoff`。
14. RED admission/freshness：normal locked entry证明Authority/downstream spies=0；在temporary-root synthetic
    reviewed-release control中，三个earliest entry和每个open/reserve/start/commit/recover/close/handoff分别注入
    Authority unavailable/stale、lock-head/ledger-head mismatch，当前实现因未fresh调用production verifier而RED。
15. GREEN admission/freshness：显式e4 packet/manifest/boundary/coordinator candidate串到第13步路径；normal lock仍先
    deny，reviewed-release control必须调用fixed verifier且任何失败下游spies=0，不接受caller Authority/head。
    真实public e3/e4 entry仍由global lock earliest deny，Formal deny更早；focused+full GREEN；commit
    `feat(stage-d): prepare e4 candidate admission`。

**Focused commands after every relevant step**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tools.ghb_phase1b.tests.test_auth_route tools.ghb_phase1b.tests.test_codex_bridge \
  tools.ghb_phase1b.tests.test_egress_guard tools.ghb_phase1b.tests.test_egress_integration \
  tools.ghb_phase1b.tests.test_egress_receipt_v2 tools.ghb_phase1b.tests.test_egress_receipt_v3
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tools.ghb_phase1b.tests.test_route_readiness tools.ghb_phase1b.tests.test_readiness_manifest \
  tools.ghb_phase1b.tests.test_materials tools.ghb_phase1b.tests.test_manifest
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tools.ghb_phase1b.tests.test_authorization_packet tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_adapter tools.ghb_phase1b.tests.test_transport_canary \
  tools.ghb_phase1b.tests.test_execution_ledger tools.ghb_phase1b.tests.test_coordinator
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tools.ghb_phase1b.tests.test_execution_ledger tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_completion_authority_service tools.ghb_phase1b.tests.test_authorization_packet \
  tools.ghb_phase1b.tests.test_live_boundary tools.ghb_phase1b.tests.test_coordinator
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  tools.ghb_phase1b.tests.test_external_execution_lock tools.ghb_phase1b.tests.test_formal_hard_deny \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions tools.ghb_phase1b.tests.test_e4_phase_security_mutations
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
/usr/bin/python3 -I -S -m compileall -q tools/ghb_phase1b
git diff --check
```

**Review / stop**

Independent max reviewer reconstructs both current e3 and explicit e4 candidate paths, verifies exact allowlist, every
historical-E3/current-e4 split, V3/ledger/readiness/canary contracts, full GREEN, global lock/Formal earliest deny and
side-effects=0；另逐core/candidate重建active orphan recovery与Canary→Screen phase handoff，核验每个fresh verifier
seam、sealed exact-type first-reservation owner/call order、permit consume-once、journal recovery及Authority head
progression，并逐字节独立重算permit body/envelope/signature input/digest、journal、marker与每个publish prefix。
Verdict must Critical/High/Medium=`0/0/0`。Any historical reader using `LIVE`, e3
fixture reused as current, legacy v2 output on e4, active recovery未使用exact transaction或重复计数、single-phase state
跨Canary/Screen、Task12双ledger非null预置、first reserve不是唯一null→digest边/绑定后漂移/重复ordinal、
first owner接受digest/verifier/duck/subclass或未内部重验并派生digest、private primitive无identity
capability可调用、coordinator解包digest/单独consume、steady reserve重复consume、null ledger带非first或
missing/foreign/incomplete/drifted/ambiguous journal、journal recovery与current Authority head不闭合、
permit schema/domain/key/signer/fixed Authority operation/slots/snapshot/digest漂移、production接受test seam或caller
signer/verifier/transport/key、missing saved envelope、marker path/status/transaction/nonce/head/selfdigest或任一
create/write/fsync/link/dirfsync prefix不闭合、tamper/replay被当作recovery，
Task12同root双ledger预置无法由frozen interface承载、handoff Screen permit非null、handoff core含Authority head/raw、previous/
reserved越界、四closed schema/canonical order或siblings/digests漂移、Screen在handoff内被open、partial publish/recovery/
replay不闭合、locked path调用Authority、reviewed-release path不fresh verify、
Task13/15需要新runtime edit、scope drift、external action或non-GREEN commit stops Task8.7 and keeps Task8.8/9 blocked。

## Task 8.8：从迁移后 tree 重新冻结 exact 11-owner protocol closure

**Files**

- Create tracked runtime-closure-external baseline artifact:
  `docs/evidence/20260809-ghb-stage-d-e4-downstream-protocol-baseline.json`
- Modify: root three only for the separately authorized review transition
- Create ignored: `task-8.8-report.md`
- Forbidden: all `tools/ghb_phase1b/**` runtime/tests、starter、benchmark、其他 evidence。

**Baseline schema and partition**

Tracked artifact top-level exact fields are
`record_type,schema_version,protocol_closure_record,protocol_closure_digest,immutable_owner_paths,selector_owner_paths`；
type exact `stage_d_e4_downstream_protocol_baseline_v1`，version exact integer `1`。Closure record/digest reuse Task 8.6
canonical exact-11 schema but must be rebuilt from the post-Task8.7 staged/commit tree。Immutable paths exact are
`external_execution_lock.py,execution_ledger.py,generation_termination.py,completion_authority_service.py,
authority_deployment.py,authority_deployment_cli.py,adapter.py,transport_canary.py`；selector paths exact are
`authorization.py,live_boundary.py,coordinator.py` in protocol-owner order。No commit/tree OID appears in the tracked
artifact；the postcommit ignored report only locates the review candidate。

**RED / GREEN / commands**

RED rejects the old `e8356e56` triple as Task9 authority, any pre-Task8.7 commit, wrong review target, 11-owner or 8+3
drift, non-`100644 blob`, artifact unknown/missing key, own commit/tree identity, and any Task8.7 production/test delta
after its reviewed commit。GREEN computes the artifact from staged Git raw blobs, commits it, then independently recomputes
from exact commit tree and requires byte equality。

```bash
test "$(git rev-parse HEAD)" = "${TASK8_7_REVIEWED_COMMIT}"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
/usr/bin/python3 -I -S -m compileall -q tools/ghb_phase1b
TASK8_6_IMPLEMENTATION_COMMIT="${TASK8_7_REVIEWED_COMMIT}" python3 -m unittest \
  tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_independent_task8_6_commit_recompute -v
git diff --check
git diff --exit-code "${TASK8_7_REVIEWED_COMMIT}" -- tools/ghb_phase1b
git check-ignore .superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-8.8-report.md
```

Commit `docs(stage-d): refreeze e4 downstream protocol`。Postcommit ignored report records exact Task8.8 commit/tree/
closure only after commit。Independent reviewer uses a second Git-plumbing implementation, verifies Task8.7 review target,
full GREEN, 11 blobs/8+3 partition and side-effects=0, and must return `0/0/0`。Only that exact reviewed Task8.8 commit/tree
may be the Task9 baseline；the old Task8.6 triple remains historical and `superseded-for-Task9`。
上面现存测试的 legacy environment/method 名仅是通用 commit-tree recompute compatibility seam，不把 Task8.7 tree
重新解释为 Task8.6 baseline；tracked Task8.8 artifact 与 independent review 才建立新的 downstream baseline。

## Task 9：唯一冻结 Screen schedule，并最终切换 e4 source eligibility

**Files**

- Modify, as the final runtime/test byte change: `generation_contract.py`、`auth_route.py`、`authorization.py`、
  `manifest.py`、`live_boundary.py`、`coordinator.py`，仅各自 public selector/alias
- Modify before that final edit: `test_generation_contract.py`、`test_auth_route.py`、
  `test_authorization_packet.py`、`test_manifest.py`、`test_live_boundary.py`、`test_coordinator.py`
- Modify `test_frozen_inputs.py` or create one independent `test_task9_freeze.py` module, exactly one choice, before the final edit
- Create evidence outside runtime closure: unique schedule、baseline/post-switch closure records/digests、selector-change record/digest、
  source/runtime/materials/readiness/manifest/Test Receipt digests
- Forbidden: `frozen_inputs.py`、Task8.7 downstream implementation surfaces、其他8 immutable owners、active-state release、
  external actions，以及source switch后的任何runtime/test edit

**RED / GREEN**

Task8.7或Task8.8独立review非`0/0/0`、baseline不是exact reviewed Task8.8 target、tree不是该commit的`^{tree}`、
11-owner record/digest不是从该tree独立复算、错误复用superseded Task8.6 `e8356e56...` baseline、8 immutable owner
raw blobs漂移、3 selectors超出exact reviewed switch/canonical change record、staged/postcommit records不同、
post-switch record不是从final Task9 tree生成、错误要求baseline/post digest相等、source switch不是最后runtime/test编辑、
或authority lock变化，均先RED并停止。先把paired alias tests写成public selector仍指向e3时会RED、explicit e4 candidates
继续GREEN；再在chosen independent freeze test module写出baseline/selector/post-switch三项独立重算门禁。门禁未真实存在
或未RED不得继续。

GREEN先绑定并验证reviewed Task8.8 baseline commit/tree/record/digest，再冻结唯一40-slot schedule；全部tests、evidence、
recompute与commit schedule先准备好。最后一次runtime/test edit只改上述六个public selectors/aliases，不改deep logic。
对8 immutable owners比较baseline/post exact size+SHA256；对authorization/coordinator/live_boundary生成closed canonical
JSON三元素before/after array及digest；whole-source digest覆盖六个selector文件。对staged tree运行`git write-tree`并生成
post-switch record；提交后从exact Task9 commit tree重算并要求record/digest exact equal。再从post-switch tree重算
全部派生摘要。Baseline与post-switch closure digests分别绑定，不设相等条件；任何emitter输出仍只是candidate evidence。

Task9 tracked freeze source artifact 的 closed payload 只能包含以下 exact fields；它不绑定包含自身的 Git tree：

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

baseline commit exact 等于 Task8.8 implementation `0/0/0` review target；baseline tree exact 等于
`task8_8_baseline_commit_oid^{tree}`；baseline record/digest 必须从该 tree 的 exact 11 `100644 blob` entries 重算。
top-level 不含第九个 metadata 字段；OID exact 40 lowercase hex，records/digests 满足各自 closed schema，整个 payload
用同一 UTF-8 canonical JSON 参数且拒绝 missing/unknown keys。这是既有 reviewed ancestor identity，不是 Task9 own identity。

tracked freeze artifacts 中递归禁止 `task9_staged_tree_oid`、`task9_post_switch_tree_oid`、
`task9_post_switch_commit_oid`、`freeze_tree_oid`、`freeze_commit_oid` 或任何语义等价的 own-tree/own-commit 字段；
否则 artifact bytes 会改变 tree OID，形成无 fixed point 的自引用。precommit staged tree OID 只可作为进程内 oracle，
不得写入 tracked freeze artifact。提交后写 ignored `task-9-implementation-report.md`，记录 candidate freeze commit/
tree 与 tracked records/digests 的 association；必须以 `git check-ignore` 和 clean status 证明其 nontracked，且该报告
仅为 Task10 定位用 non-authoritative handoff。

先写 RED contract tests：wrong/unreviewed baseline commit、baseline commit/tree mismatch、baseline record/digest 来自
另一 tree、缺失/额外 eight-field key 均 fail closed。遍历 tracked freeze artifact 的每个 nested mapping/list，注入
上述任一 forbidden key、同义 `own_commit`/`own_tree` 字段或当前 Task9 staged/tree/commit identity 也必须 fail closed；
合法 exact eight-field payload 必须 canonical replay。另以 static scan 证明 tracked freeze artifact 不含 Task9 own
identity，且 ignored report 即使篡改也不能改变 source-qualified validator 结果。

**Commands**

```bash
# Choose exactly one real independent freeze gate before the selector edit.
FREEZE_TEST_MODULE=tools.ghb_phase1b.tests.test_frozen_inputs  # or ...test_task9_freeze
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
/usr/bin/python3 -I -S -m compileall -q tools/ghb_phase1b
# Independent reader A: baseline exact commit -> tree -> 11 raw blobs -> canonical record/digest.
TASK8_8_PROTOCOL_COMMIT="${TASK8_8_PROTOCOL_COMMIT}" python3 -m unittest \
  "${FREEZE_TEST_MODULE}.Task9FreezeEvidenceTests.test_independent_baseline_recompute" -v
# Compare exact 8 immutable file records and build exact 3-selector canonical before/after array.
TASK8_8_PROTOCOL_COMMIT="${TASK8_8_PROTOCOL_COMMIT}" TASK9_STAGED_TREE_OID="${TASK9_STAGED_TREE_OID}" \
  python3 -m unittest "${FREEZE_TEST_MODULE}.Task9FreezeEvidenceTests.test_independent_selector_change_recompute" -v
test "$(git write-tree)" = "${TASK9_STAGED_TREE_OID}"
# After commit, require the committed tree and recomputed record equal the staged values.
test "$(git rev-parse HEAD^{tree})" = "${TASK9_STAGED_TREE_OID}"
TASK9_POST_SWITCH_COMMIT="$(git rev-parse HEAD)" python3 -m unittest \
  "${FREEZE_TEST_MODULE}.Task9FreezeEvidenceTests.test_independent_post_switch_recompute" -v
git diff --check
git diff --exit-code "${TASK8_8_PROTOCOL_COMMIT}" HEAD -- \
  tools/ghb_phase1b/external_execution_lock.py tools/ghb_phase1b/execution_ledger.py \
  tools/ghb_phase1b/generation_termination.py tools/ghb_phase1b/completion_authority_service.py \
  tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/authority_deployment_cli.py \
  tools/ghb_phase1b/adapter.py tools/ghb_phase1b/transport_canary.py
git diff --exit-code HEAD -- starter-pack experiments/generic-harness-benchmark
# Reject self-referential identity fields in every tracked Task9 freeze artifact.
! git grep -n -E 'task9_(staged|post_switch)_(tree|commit)_oid|freeze_(tree|commit)_oid' HEAD -- docs/evidence
git check-ignore .superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-9-implementation-report.md
```

**Commit / review / stop**

`feat(stage-d): freeze e4 screen schedule`

独立 final source/security reviewer从Task8.8 baseline与Task9 post-switch commit trees重建11-owner records、8 immutable
zero-diff、canonical 3-selector record、schedule与全部post-switch摘要；不执行project digest API/launcher。对全部 tracked
freeze artifacts 做 recursive schema/static scan，任何 own tree/commit identity field 都失败。Verdict必须 C/H/M=`0/0/0`。
任一gate失败、selector change不是closed JSON、source switch后源码变化、evidence进入runtime closure、摘要来自
pre-switch/worktree、ignored report 变成 tracked/authoritative、authority lock改变或任何外部动作发生即停止。
Task9 freeze commit 只source-qualify并冻结非自引用记录，不正式绑定自身、不release/permit。Task8.7、Task8.8和Task9
必须依序独立授权；当前docs fix不授权其中任何runtime/test edit。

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
逐 blob 重建 Task8.8 baseline 与 Task9 post-switch exact 11-owner records/digests、8 immutable equality 和
3-selector canonical change record/digest；从 parent exact eight-field artifact 读取 baseline commit/tree，要求 commit
是 reviewed Task8.8 target、tree等于commit的`^{tree}`且record/digest从该tree重算。与 tracked freeze records逐字节相等后创建 child evidence commit，其 first
parent 必须是 exact freeze commit。evidence commit 中的 tracked closed binding record exact fields 为
`record_type,schema_version,git_object_format,freeze_commit_oid,freeze_tree_oid,task8_8_baseline_commit_oid,
task8_8_baseline_tree_oid,baseline_closure_digest,
selector_change_digest,post_switch_closure_digest`；type 为
`stage_d_authority_protocol_freeze_evidence_binding_v2`，version 2，object format `sha1`，parent commit/tree 为 exact
40 lowercase hex，三个 digest 为 canonical `sha256:<64-lowercase-hex>`。它绑定的是 parent freeze commit/tree，不得
含 evidence commit 自身 OID/tree。两个 baseline fields 必须与 parent eight-field artifact exact equal。独立 reviewer只从公开 typed evidence 给出 verdict；结论最多
`eligible-to-request-separate-push-authorization`。

**Commands**

重复 Task 9 全门禁；另验证 `git remote -v` 为空、detached HEAD 等于 freeze commit、Git object format/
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

clean checkout 不可复现、任一 raw blob/record/digest/selector change 与 tracked freeze evidence 不等、wrong/unreviewed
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
proposed-core/prepare/final-bytes/commit/local-publish 五个 crash windows；Task9 frozen Screen header未在同一fixed root
预置为canonical dormant/unopened/null-permit ledger，任一ledger提前non-null，或initial publication改变/激活Screen/
绑定phase permit，或任一phase namespace出现first-reservation permit sibling/journal/consume marker；试图 release e3；
创建第二 allowlist。

**GREEN**

在用户授权的 exact host 上只部署 Task 11 exact pushed commit，读取但不复制 bounded Home secret，生成 typed
host facts和独立 host review。先从Task9 exact frozen Canary/Screen headers在同一packet-bound fixed ledger root调用
Task8.7冻结的ledger creation interface，预置两个canonical `dormant_only=true / phase_state=unopened` namespace并逐字节
且`permit_digest=null`，逐字节复验schedule/header/prior/caps；Screen prior exact1、caps exact40/41。然后只能调用 Task8.7 冻结、生产签名中没有
Authority/head 参数的
`publish_authority_execution_state(...)` 或其 `authority_deployment_cli.py` operator 子命令；CLI 只能经固定
`get_completion_authority()` concrete client/pinned socket 调用 frozen `initial-release` transition transaction，
不得重实现协议。different-UID Completion Authority 把 exact commit/source/runtime、lock before+after
revision+self digest、两phase schedule/ledger headers 与 initial-release candidate 绑定到 fresh monotonic head；依次完成
exact raw-before journal siblings 独立 fsync、只含其两个 opaque SHA-256 digest 且 recursively no-head/no-raw 的 core
fsync、Authority prepare/token+reserved-head fsync、对 sibling/core/candidate digest equality 重算核对、exact final
bytes/self/candidate fsync、commit same head 与 exact local publication，原子推进部署态为
`locked_generations=[e3]`、`permanently_locked_generations=[e3]`、`dormant_only=false`，写出
`stage_d_authority_execution_state_v2`：selected Canary active/open，Screen仍dormant/unopened且其ledger/header bytes
不变，两个ledger及state selected-phase permit/transaction/consume-marker semantic仍exact null，且三个fixed
first-reservation artifact paths均absent。立即调用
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
validators；再从Task9 headers在packet exact fixed root预置并复验两个dormant/unopened ledger，以 packet 内 exact
roots/bindings 调用没有 Authority/head 参数的
`publish_authority_execution_state(...)`（或冻结 CLI 的同一 operation）；重启 client 后调用
`verify_current_external_execution_anchor(...)`；最后重放 unavailable/stale/rollback/old-head/e3-release/
Screen-preload/header/state-v2/non-null-preload/premature-permit/second-allowlist rejection matrix。packet 记录每条命令、UID、cwd、allowed path 和 expected digest；执行前逐字节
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
Task9 frozen Screen header未在same fixed root预置为dormant/unopened、initial publication未写active-state v2或改变了
Screen bytes、任一phase permit非null；permit/ledger attempt/Adapter/Popen/model effect；无独立 host review。

## Task 13：一次性 e4 Transport Canary

**Files**

- Runtime/source: none
- External private state: fresh Canary packet/permit/consumption/receipt/termination
- Repository: only approved non-secret result projection and root three

**RED**

在签发前证明缺 fresh explicit user authorization、current different-UID Authority anchor、exact host binding 或
exact route contract 时 permit 生成/启动失败；Authority unavailable/stale/rollback/old-head、过期/replay、
Screen permit 和 e3 permit 均拒绝。对 issuer、public coordinator、live boundary 三个 earliest seam，以及 ledger
open/reserve/start/commit/recover/close 的每个入口分别注入 stale/unavailable anchor，断言后续 permit/ledger/Adapter/Popen/
model spies=0；只在初始 admission 校验一次 anchor 的实现必须 RED。
另证明Task12 Canary ledger在first reserve前permit必须null；提前non-null、null但非empty、new/
steady null带journal、direct digest/verifier injection、duck/subclass、wrong/replayed/expired/other-phase permit、
nonce/signature/domain/key/envelope/slots drift、missing saved envelope、marker schema/path/status/transaction/selfdigest
drift、marker create/write/fsync/link/dirfsync每个prefix crash、prepare/consume/commit/每个publish-prefix crash重复ordinal、first commit后第二permit漂移
全部RED。唯一recovery正例必须从exact journal+Authority current head返回原ordinal=1；missing/
foreign/incomplete/drifted/ambiguous journal不得恢复。
另对每个 ledger operation 注入 raw before bytes/object/tree 进入 core、raw-before sibling digest drift 与 nested
Authority-head field/value smuggling，均须在 Authority prepare 和下游 effect 前拒绝。

**GREEN**

Runtime/source保持none；只调用Task8.7完成并经Task8.8/9冻结的接口。用户另行明确授权后签发并独立验证
one-time permit，执行 exactly 1 attempt / at most 1 model call /
120 seconds / no retry。issuer/coordinator/live boundary 每个 earliest seam，以及 generation ledger 的 reserve、
Popen 前 `mark_invocation_started`、终态 commit、phase close，都必须只使用 Task8.7 完成并经 Task8.8/9 冻结的
production interface；其内部复用 Task8.5 transaction primitive，不在 Task13 新增或改写 runtime。
Issuer只能经fixed `authority_deployment` production wrappers（内部取得`get_completion_authority()` exact concrete
client）的 closed `issue_e4_phase_permit`/`verify_e4_phase_permit` operations取得exact canonical signed envelope，禁止caller signer/verifier/transport/key/
socket与generic sign/commit。
Task12 active/open/empty/null Canary ledger的first reservation只能调用 exact frozen
`reserve_first_e4_attempt(phase_permit=sealed_canary, lock_root=..., ledger_root=..., slot_id=...,
evidence_root_digest=...)`。`authorization`签exact record、`live_boundary`封exact `E4PhasePermit`、
`coordinator`只opaque透传；ledger owner内部重验phase/generation/schedule/header/host/Authority/expiry/
replay/nonce/domain/key/signature、派生full-envelope digest，fsync saved envelope/journal/candidate并以fixed
no-replace marker consume exactly once，再原子写入同transaction的core/candidate/active-state/ledger/ordinal=1
attempt。任一crash只从saved exact bytes与完整journal/marker闭合同一Authority head并replay同一reservation。Canary
没有第二reservation；其后start/commit/close只引用该immutable bound digest，不再consume permit。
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
只有Canary local result exact PASS，且其ledger closed/finalized、exact one conservative call、no active worker后，
才调用冻结的`handoff_canary_to_screen(...)`。它以同名Authority transaction把closed Canary predecessor和Task9
冻结的Screen schedule/header/caps/prior-count绑定到新current head，使同root独立Screen ledger selected/active但仍
`phase_state=unopened`；不签发Screen permit、不执行Screen open transition。Canary失败/不确定、handoff crash不可
唯一恢复或binding drift均不得创建、激活或改变Screen state；Task15才调用冻结的open transition。

**Commands**

执行前再次运行 zero-model readiness、current-anchor negative matrix 和 permit verifier；执行命令固定 120 秒
硬超时；每个 open/reserve/start/commit/recover/close/handoff 通过冻结 transaction 记录 before/after Authority heads；执行后立即运行 anchor-chain、
receipt/termination/replay validator 和调用计数核对。

**Commit**

若公开投影获准：`docs(stage-d): record e4 transport canary outcome`

**Review gate**

独立 Canary reviewer 重建 result。只有 exact PASS 才能请求 Task 14；PASS 不自动授权 Screen。

**Allowed external actions**

仅用户对该 exact packet 明确授权的一次 Canary，最多 1 次模型调用。

**Stop conditions**

任何 Authority unavailable/stale/rollback/replay、anchor binding drift、失败或不确定结果使 e4 terminal；禁止
retry/replacement，Screen 永久阻塞。任一 seam 未 fresh revalidate、ledger transition/handoff 未 Authority commit 并推进
head，Canary first reserve未唯一绑定signed permit/重复ordinal/绑定后permit漂移，或超过/无法证明 1 call，
也立即 terminal。First owner接受direct digest/verifier/duck/subclass，未内部重验并派生，
coordinator解包/预消费，private primitive无identity capability可调用，或exact journal recovery不闭合
也同样terminal。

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
签发只能调用Task8.7 frozen fixed Authority `issue_e4_phase_permit`后立即调用其`verify_e4_phase_permit`，保存exact
canonical envelope bytes供Task15 seal，不接受caller signer/verifier/transport/key/socket，且production拒绝
`test_only=true`。本 Task不执行 trial，也不调用ledger open/reserve、不创建ledger-root permit sibling/journal/
marker、不改变handoff留下的Screen permit/transaction/marker null bindings，且不把900秒窗口解释为Provider freshness。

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
Task 9 schedule/decision digest 不完全相等；Task14若打开/reserve Screen ledger、把signed permit提前写入null
ledger、在ledger root创建first-reservation sibling/journal/marker，或绕过fixed Authority operation也停止。

## Task 15：执行 Screen40、独立复核并强制停止

**Files**

- Runtime/source: none
- External/private: 40 per-trial evidence roots、Receipt v3、Screen report、permit consumption
- Repository: approved non-secret Screen summary/review and root three only

**RED**

执行前验证第 41 个 counted Screen call、adaptive slot、重复 trial/root、index gap、wrong schedule、过期 risk acceptance、
permit replay、runtime drift、Authority unavailable/stale/rollback/old-head 都在出站前失败。每个 earliest seam 与
每个 ledger open/reserve/start/commit/recover/close 分别注入失败 anchor，后续 permit/ledger/Adapter/Popen/model spies=0。
对每个 ledger operation 另注入 core raw-before payload、sibling/core/candidate digest drift 与 nested head smuggling，
同样必须在 Authority prepare 和下游 effect 前失败。
另拒绝缺少/漂移的Canary→Screen handoff record、single-phase ledger跨用、Screen ledger不是Task9冻结header或
`generation_call_count_before_phase!=1`。
另拒绝Task15开始前Screen permit非null、Screen permit未由Task14签发，或first reserve时null ledger非empty；注入
direct digest/verifier、duck/subclass、wrong/replayed/expired/other-phase permit、wrong nonce/signature/signer/domain/key/
algorithm/canonical envelope/slots/snapshot、missing saved envelope、marker wrong path/status/transaction/nonce/heads/
selfdigest、marker create/write/fsync/link/dirfsync与first-binding prepare/consume/commit/每个publish-prefix crash、same
request second ordinal、第二permit drift与后续slot重复consume。
Exact journal+Authority head recovery必须返回同ordinal；missing/foreign/incomplete/drifted/ambiguous journal
必须在下游effect前失败。
任何 preflight 非 PASS 不启动 Screen。

**GREEN**

Runtime/source保持none；只调用Task8.7完成并经Task8.8/9冻结的fresh verifier、ledger transaction与phase-handoff
接口。用户另行明确授权后只运行冻结的40-slot schedule；先验证selected Screen ledger/head与closed Canary
predecessor/handoff record exact一致、ledger permit仍null且Task14 signed permit exact有效；调用frozen
`open_execution_phase`时保持null，随后将Task14 permit经`authorization`验证、`live_boundary`封为exact
`E4PhasePermit`（verification只经fixed Authority closed operation），`coordinator` opaque透传给唯一frozen
`reserve_first_e4_attempt(...)`。Owner内部fresh重验/派生full-envelope digest、保存exact envelope并以fixed
no-replace marker consume once，原子绑定同一transaction/marker/permit与Screen ordinal=1。以后每个新slot/replacement只调用无
permit/digest参数的`reserve_bound_e4_attempt(...)`，从selected ledger引用immutable digest，不再consume，
再分配唯一 root 并检查剩余 cap。禁止 retry/
追加；只有预注册且有持久 pre-Popen proof 的 `invocation_started=false` infrastructure failure 可在同一
slot 建立一次 replacement。每 slot 最多两个 attempt records/一个 replacement，而总 Screen conservative
model-call count 仍不超过 40。issuer/coordinator/live boundary 每个 earliest seam 调用冻结的无 Authority/head
参数 verifier；每次 ledger open、reserve、start、commit、recover、close 都执行 Task8.7冻结的full external transition
transaction，把 raw exact before bytes 作为独立 fsync 的 journal siblings，仅将其两个 exact opaque SHA-256
digests 放入 recursively no-head/no-raw core，并把 expected previous head 作为 prepare 独立参数；持久取得
reserved next head，重算核对 sibling/core/candidate digests 后，在 commit 前 fsync 显式绑定相同 before digests、
previous+reserved heads/core/final bytes+self 的 candidate，
并由 commit 推进到同一 head；禁止复用初始或上一 slot head，
也禁止只读校验后直接本地写入。
结束后关闭 workers，构造报告，独立 reviewer 分别重算 anchor heads、attempts、calls、receipts 与所有 digests。

**Commands**

执行 exact operator packet；先复验Task14 signed Screen permit与null/empty selected Screen ledger，每个 earliest seam
fresh verify Authority head；open保持permit null，first owner内部seal revalidation/digest derivation/consume完成
唯一null→digest binding，之后reserve只调用bound owner，start/commit/
recover/close分别以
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
Authority head、Screen first reserve非唯一null→signed digest binding、重复ordinal、second permit drift、ledger 不确定或 permit
问题，first owner接受direct digest/verifier/duck/subclass、后续slot重复consume或不走bound owner、
first-journal/Authority recovery不唯一闭合，立即在可验证 current anchor 下 close Screen phase 并停止剩余 slots；若 current anchor 不可验证则禁止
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
| `e4-downstream-preparation` | LIVE保持e3时完整准备e4 V3/ledger/readiness/canary/receipt downstream，active orphan exact Authority recovery、Canary→Screen two-ledger handoff、sealed first-reservation owner/consume-once/journal recovery与每seam fresh verifier；full suite/global lock/Formal deny/side-effects=0后重新冻结 | 8.7, 8.8 | exact 18/23 allowlists + focused/full GREEN + direct-injection/duck/replay/expiry/journal/recovery/handoff crash matrix + new reviewed exact-11 baseline；old e8356 baseline historical/superseded-for-Task9 |
| `e4-authority-source-closure` | exact 11-owner Git commit-tree raw blobs、canonical JSON/SHA-256；Task 9 partitions reviewed Task8.8 baseline as 8 immutable + 3 canonical selector changes and binds baseline/post-switch records | 8.6, 8.7, 8.8, 9, 10 | API/CLI/bootstrap removal、tree mode/type/OID/worktree divergence、nested constant mutation、post-migration refreeze、clean-clone second implementation per-blob recompute + sequential reviews `0/0/0` |
| `e4-final-freeze` | all deep runtime changes occur in Task8.7；Task9 final runtime/test edit只切public selectors/aliases | 9, 10 | exact-eight Task8.8 binding + immutable commit + clean evidence + source review |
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
