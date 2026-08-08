# Stage-D e4 Screen Shadow Gate Implementation Plan

> **Execution rule:** 本计划不是实施或外部执行授权。每个 Task 都需要任务级明确授权；Task 11–15
> 还分别需要对应外部动作的单独明确授权。实施时严格使用 TDD 和逐任务独立 review。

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

- 当前 live candidate 只允许 e4；e3=`superseded-before-live / historical-parse-only`。
- e3 可被历史 parser 读取，但任何 live validator、permit、manifest、readiness、policy 或 receipt 都不得
  接受 e3 作为当前 Generation。
- Task 9 是最终 runtime freeze。Task 10 起源码、runtime tests、starter-pack、benchmark 均只读。
- Canary 前完成所有 phase、Receipt v3、per-trial root、Screen/Formal admission 代码变化。
- Formal admission 只实现和零模型测试，不运行 Formal 120。
- 未提供真实业务项目路径；任何阶段都不得声称真实业务 production pilot。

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
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
git status --short
git diff --name-only c89670bbdfed74d2e72394ef8a1e40346383ac7b
```

另以 allowlist 检查 changed paths 只含五个 tracked 文档；检查 runtime/starter/benchmark/evidence JSON
相对初始 HEAD 零差异。

**Commit**

`docs(stage-d): plan e4 screen shadow gate`

**Review gate**

独立 design/plan review 要确认 Critical/Important=`0`，Task/phase 顺序、声明边界、调用上限和唯一外部
材料完整；若 review 在本提交之后执行，修复必须单独 docs-only 提交，不能改写 Task 0 历史。

**Allowed external actions**

无。禁止 push、host/Home/Provider、Authority、permit、模型调用和任何真实业务项目操作。

**Stop conditions**

任一 validator 失败、出现非 allowlist path、状态提前 PASS，或需要改变 runtime 才能完成 Task 0。

## Task 1：建立 e4 Generation 与 historical-only e3 分界

**Files**

- Modify: `tools/ghb_phase1b/generation_contract.py`
- Modify: `tools/ghb_phase1b/auth_route.py`
- Modify: `tools/ghb_phase1b/tests/test_generation_contract.py`
- Modify: `tools/ghb_phase1b/tests/test_auth_route.py`
- Modify only if the test proves necessary: generation-focused fixtures under `tools/ghb_phase1b/tests/`
- Forbidden: coordinator, authorization, receipt, benchmark, evidence, starter-pack

**RED**

新增测试要求 e4 exact identity、Route Contract v2、e3 historical parser 可读，以及所有 live constructors/
validators 拒绝 e3、未知 generation 和 e3/e4 digest 混配。确认测试因 e4 不存在或 e3 仍 active 而失败。

**GREEN**

最小实现 e4 常量和 route contract v2；把 historical parse API 与 current live API 分离。禁止 live
allowlist 同时包含 e3/e4。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_generation_contract tools.ghb_phase1b.tests.test_auth_route -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_g10_wiring -v
git diff --check
```

**Commit**

`feat(stage-d): start e4 historical generation split`

**Review gate**

独立 reviewer 必须证明 parser compatibility 不扩大 live admission；Critical/Important=`0`。

**Allowed external actions**

仅本地源码/测试和 fake data；模型调用=0。

**Stop conditions**

任何 live path 仍接受 e3、双 Generation union、或需要改 benchmark/evidence。

## Task 2：实现 phase/trial-bound Egress Receipt v3

**Files**

- Modify: `tools/ghb_phase1b/egress_receipt.py`
- Modify: `tools/ghb_phase1b/egress_guard.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Create: `tools/ghb_phase1b/tests/test_egress_receipt_v3.py`
- Modify: adapter/guard focused tests only
- Forbidden: coordinator, authorization, host materials, benchmark, evidence

**RED**

覆盖 exact v3 closed schema、`authorization_phase`、`trial_id_digest`、`call_index`、`schedule_digest`，
以及缺失/额外字段、phase mismatch、duplicate index、wrong schedule、existing root、symlink、owner/mode drift、
success/failure atomic persistence。先证明当前 v2 或共享 root 行为失败。

**GREEN**

新增 v3 canonical serializer/verifier；Adapter 强制接收 caller-provided evidence root；Guard 和 receipt
共同绑定 e4 route/phase/trial。保留 v2 historical parser，但 e4 live 禁止 v2。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_egress_receipt_v3 -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*adapter*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*egress_guard*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): bind e4 receipts to phase trials`

**Review gate**

独立 security/evidence review；重点审查 TOCTOU、failure receipt、closed schema 和 secret redaction。

**Allowed external actions**

本地临时目录和 fake upstream；不得读取真实 Home/credential，不得联网。

**Stop conditions**

任何调用可缺省 evidence root、共享 leaf 可覆盖、失败路径不产 receipt，或 v2 可进入 e4 live。

## Task 3：实现闭合 Phase Admission Bundle

**Files**

- Create: `tools/ghb_phase1b/phase_admission.py`
- Create: `tools/ghb_phase1b/tests/test_phase_admission.py`
- Modify: `tools/ghb_phase1b/provider_evidence.py`
- Modify: `tools/ghb_phase1b/tests/test_provider_evidence.py`
- Modify if required for normative consistency: `docs/superpowers/specs/2026-08-04-stage-d-conditional-provider-evidence.md`
- Forbidden: authorization consumption, coordinator, benchmark, live evidence JSON

**RED**

新增 bundle closed-schema、canonical/self digest、900 秒 freshness、future/expired/rollback clock、phase-specific
predecessor、all binding digests 和 exact claim 测试；mutation 删除/新增/换值必须 fail closed。

**GREEN**

实现纯函数 builder/parser/verifier。Provider epoch unavailable 只接受
`accepted-not-backend-verified`，不得生成 backend identity；Screen/Formal bundle 不可复用或跨 phase。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_phase_admission tools.ghb_phase1b.tests.test_provider_evidence -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*canonical*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): close e4 phase admission evidence`

**Review gate**

独立 contract review 逐字段重建 digest/freshness/predecessor；不得把 accepted claim 提升为 backend-verified。

**Allowed external actions**

仅 synthetic observation 和冻结时钟；真实 provider observation 禁止。

**Stop conditions**

存在开放字段、时钟窗口超过 900 秒、bundle 自身可授权，或 claim 超界。

## Task 4：实现 Canary/Screen/Formal 相位化授权

**Files**

- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: matching authorization/manifest/live-boundary tests
- Forbidden: coordinator execution, host materials, evidence JSON, benchmark

**RED**

建立三相 domain/nonce/permit tests：Canary=route-contract/no predecessor/no bundle；Screen=exact Canary+
fresh reviewed bundle/40；Formal=exact Screen report+independent review+fresh reviewed bundle/120。测试 cross-phase
nonce、replay、wrong cap、wrong predecessor、missing review 和 e3 inputs 全部拒绝。

**GREEN**

实现 phase-scoped packet/permit/consumption；解除旧代码对 Screen/Formal 的无条件拒绝，仅在完整前置满足时
允许验证。Formal 保持 dormant：有验证 API，无本轮 operator execution path。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_authorization_packet tools.ghb_phase1b.tests.test_manifest tools.ghb_phase1b.tests.test_live_boundary -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*replay*.py' -v
git diff --check
```

**Commit**

`feat(stage-d): scope e4 authorization by phase`

**Review gate**

独立 authorization/security review，逐相证明 default deny、domain separation、cap 与 predecessor binding。

**Allowed external actions**

仅本地 synthetic signing fixtures；禁止真实 Authority、permit issuance 或 Provider call。

**Stop conditions**

任何 phase 可继承上一 phase 权限、readiness/bundle 被当 permit、或 Formal execution 被意外开放。

## Task 5：升级 e4 Transport Canary v3

**Files**

- Modify: `tools/ghb_phase1b/transport_canary.py`
- Modify: `tools/ghb_phase1b/generation_termination.py` only if tests require e4 record binding
- Modify: Canary/termination focused tests
- Forbidden: Screen coordinator, materials, host/evidence, benchmark

**RED**

覆盖 Canary report v3、persisted receipt v2、Receipt v3 linkage、e4-only、1 attempt/1 call/120 seconds/no retry、
成功和所有失败 terminal、failure evidence persistence；历史 e3 report 只读。

**GREEN**

实现 e4 exact schemas 和 terminal derivation；成功 receipt 可成为唯一 Screen predecessor，失败永远不能。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_transport_canary -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_generation_termination -v
git diff --check
```

**Commit**

`feat(stage-d): freeze e4 transport canary receipts`

**Review gate**

独立 failure-path review；确认失败 receipt 保留且不泄密、success 不自动授权 Screen。

**Allowed external actions**

fake upstream only；模型调用=0。

**Stop conditions**

retryable Canary、失败 receipt 丢失、e3 live acceptance 或 success 自动 phase transition。

## Task 6：让 coordinator 分配真实 per-trial evidence roots

**Files**

- Modify: `tools/ghb_phase1b/coordinator.py`
- Create: `tools/ghb_phase1b/trial_evidence.py`
- Modify: `tools/ghb_phase1b/schedule.py` only for immutable call-index binding
- Create: `tools/ghb_phase1b/tests/test_trial_evidence.py`
- Modify: coordinator/schedule/adapter integration tests
- Forbidden: authorization schema, host evidence, benchmark

**RED**

先复现 Screen request 的 `evidence_root=None` 和 40 calls leaf collision；再覆盖 40 unique roots、fixed schedule、
index/trial digest、no adaptive retry、counter conservation、worker closure、existing/symlink root rejection。

**GREEN**

coordinator 在出站前确定 run root 与每 slot root，并显式传入 AgentRequest；汇总只引用 Receipt v3 digest。
Canary root 与 Screen roots 分离，Screen exactly 40 slots。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_coordinator tools.ghb_phase1b.tests.test_trial_evidence tools.ghb_phase1b.tests.test_schedule -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*adapter*.py' -v
git diff --check
```

**Commit**

`fix(stage-d): allocate e4 evidence per trial`

**Review gate**

独立 concurrency/evidence review，重放 40-slot fake run 并检查 root/receipt 一一对应。

**Allowed external actions**

本地 filesystem sandbox 和 fake upstream；不得使用真实 bounded Home。

**Stop conditions**

root 可重用、slot 可跳号、调用开始后才分配 root、或总调用 cap 无法在出站前强制。

## Task 7：升级 Materials、Readiness 与 operator 模板

**Files**

- Modify: `tools/ghb_phase1b/materials.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/readiness_manifest.py`
- Modify: `tools/ghb_phase1b/config.example.json`
- Create/modify: non-secret e4 operator template under `docs/evidence/` as Markdown or template JSON only
- Modify: matching tests
- Forbidden: real host evidence, credentials, authorization issuance, benchmark

**RED**

测试 e4 manifest/readiness v3、phase bundle/review digests、Receipt v3/per-trial root contract、e3/old schema
rejection、secret-key corpus、placeholder rejection 和 draft/runtime validation separation。

**GREEN**

实现 non-secret draft builder 和 runtime verifier；模板只含待运维填写的 digest/路径/状态，不含凭据、
token、cookie 或声称已采集的 host/provider facts。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools.ghb_phase1b.tests.test_materials tools.ghb_phase1b.tests.test_route_readiness tools.ghb_phase1b.tests.test_readiness_manifest -v
rg -n '(api[_-]?key|access[_-]?token|refresh[_-]?token|session[_-]?cookie|authorization:)' tools/ghb_phase1b/config.example.json docs/evidence/*e4* || true
git diff --check
```

**Commit**

`feat(stage-d): prepare e4 screen readiness contracts`

**Review gate**

独立 materials/secret-boundary review；确认模板没有 current PASS、permit 或 backend-verified claim。

**Allowed external actions**

仅本地 draft validation；不得读取真实 Host/Home 或刷新 Authority。

**Stop conditions**

模板含 secret/真实值、draft validation 访问 Home、或 readiness 可替代 authorization。

## Task 8：跨层安全 mutation 与调用上限回归

**Files**

- Modify: `tools/ghb_phase1b/tests/test_stage_d_security_regressions.py`
- Create if isolation is clearer: `tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py`
- Modify implementation only in Task 1–7 files when a new RED exposes a defect
- Forbidden: new feature scope, operator/evidence files, benchmark, starter-pack

**RED**

构造跨层 mutation matrix：generation/route/source/runtime/host/Authority/admission/predecessor/schedule/trial/
receipt/cap/nonce 任一 digest 改一位；e3 injection；expired bundle；cross-phase replay；root collision；第 42 次
调用。每个 mutation 必须先展示至少一个现有漏洞或验证其确实触达 fail-closed branch。

**GREEN**

只做关闭 mutation 所需的最小修复；不新增行为。所有攻击在出站前失败，失败不消费模型调用；若无法
证明未出站，则计入 cap 并停止。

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

任一 mutation fail open、完整 suite 不绿、或修复要求改变已接受设计。

## Task 9：最终候选重冻结

**Files**

- Modify: generation/readiness non-secret fixtures whose digests necessarily bind final source
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create: non-secret freeze recipe/record under `docs/evidence/`
- Forbidden: benchmark changes；外部动作；Task 9 review 结束后的任何 runtime/test changes

**RED**

先运行 final candidate validator，要求所有 e4 digest/schema/count 尚未填写时失败；验证任一 runtime byte
变化会令 source/manifest/route/readiness/test receipt binding stale。

**GREEN**

机械重算并冻结 exact implementation commit、source digest、manifest、route/policy/guard、test receipt、
40-slot schedule 和所有 non-secret templates。完成后标记 runtime immutable。

**Commands**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m compileall -q tools/ghb_phase1b
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
python3 starter-pack/project/.agents/scripts/validate-traceability.py --root . --task-plan task_plan.md --progress progress.md --strict-trigger --format json
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
git diff --exit-code 93f9997 -- experiments/generic-harness-benchmark
```

**Commit**

`chore(stage-d): freeze e4 screen shadow candidate`

**Review gate**

独立 final source/security review，记录 exact 40-char commit 和 digest set；C/I=`0` 后才可进入 Task 10。

**Allowed external actions**

无；模型调用=0，不 push。

**Stop conditions**

任一 gate 失败、benchmark drift、未解决 C/I，或 freeze 后仍需源码变化。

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

## Task 12：host-bound deployment、bounded Home 与 Completion Authority

**Files**

- Local source changes: none
- External host: only predeclared deployment/state/materials/Authority paths
- Repository after result: non-secret host evidence/review plus root three only
- Forbidden: runtime/test changes、secret bytes、permit issuance、Provider call

**RED**

root/operator preflight 必须在缺 owner/mode/path/CLI/Home/config/resource/route/policy/guard/Authority 任一绑定
时失败；历史 e2/e3 host evidence 和 Task 11 前 commit 必须拒绝。

**GREEN**

在用户授权的 exact host 上部署 pushed freeze commit，读取但不复制 bounded Home secret，生成 typed
host facts、fresh independent host review 和 Completion Authority attestation。状态最多 host-bound ready。

**Commands**

只执行 Task 12 operator packet 中冻结的 root/non-root命令；运行 materials runtime validation、readiness
v3、Authority reconstruction、restart/replay/rejection probes，并证明 model_call_count=0。

**Commit**

若记录公开结果：`docs(stage-d): record e4 host authority gate`

**Review gate**

host/root reviewer 与独立 verifier 均绑定 exact pushed commit；C/I=`0`。host PASS 不签发 Canary。

**Allowed external actions**

仅用户明确授权的 exact host/root deployment、bounded Home metadata read、Authority operation；无模型调用。

**Stop conditions**

secret 将写入仓库、host digest drift、Authority 不 fresh、模型调用非零或无独立 host review。

## Task 13：一次性 e4 Transport Canary

**Files**

- Runtime/source: none
- External private state: fresh Canary packet/permit/consumption/receipt/termination
- Repository: only approved non-secret result projection and root three

**RED**

在签发前证明缺 fresh explicit user authorization、fresh Authority、exact host binding 或 exact route contract
时 permit 生成/启动失败；过期、replay、Screen permit 和 e3 permit 均拒绝。

**GREEN**

用户另行明确授权后签发并独立验证 one-time permit，执行 exactly 1 attempt / at most 1 model call /
120 seconds / no retry。完整持久化 Canary v3、persisted receipt v2、Egress Receipt v3 和 consumption。

**Commands**

执行前再次运行 zero-model readiness 和 permit verifier；执行命令固定 120 秒硬超时；执行后立即运行
receipt/termination/replay validator 和调用计数核对。

**Commit**

若公开投影获准：`docs(stage-d): record e4 transport canary outcome`

**Review gate**

独立 Canary reviewer 重建 result。只有 exact PASS 才能请求 Task 14；PASS 不自动授权 Screen。

**Allowed external actions**

仅用户对该 exact packet 明确授权的一次 Canary，最多 1 次模型调用。

**Stop conditions**

任何失败或不确定结果使 e4 terminal；禁止 retry/replacement，Screen 永久阻塞。超过/无法证明 1 call
也立即 terminal。

## Task 14：fresh Screen admission、独立复核与一次性 Screen permit

**Files**

- Runtime/source: none
- External/private: provider observation、Screen admission bundle/review、Screen packet/permit
- Repository: approved non-secret projections and root three only

**RED**

证明没有 exact successful Canary predecessor、bundle 超过 900 秒、缺 provider observation/reviewer、claim
写成 backend-verified、digest drift 或 Screen permit 未单独授权时均不能签发/执行。

**GREEN**

在 Canary PASS 后 fresh 采集允许的 provider observation，构造
`accepted-not-backend-verified` Screen bundle，独立 reviewer 复算，再由用户单独授权签发 40-call Screen
permit。冻结 exact schedule 与 40 per-trial roots；本 Task 不执行 trial。

**Commands**

运行 bundle canonical/freshness verifier、review digest verifier、predecessor/host/Authority/permit verifier、
40-slot dry-run 和 call-cap preflight；要求 model_call_count 仍为 Canary 后的 1。

**Commit**

若公开投影获准：`docs(stage-d): admit e4 screen shadow`

**Review gate**

provider observation 与 admission bundle 独立 review PASS；authorization reviewer 验证 40 cap。两者不同于
Screen result reviewer。

**Allowed external actions**

只有用户分别授权的 provider observation intake 与 Screen permit issuance；本 Task 模型调用=0。

**Stop conditions**

bundle 过期/超界、Canary/host/source drift、review 非 PASS、缺用户授权，或 schedule/root 未完整预注册。

## Task 15：执行 Screen40、独立复核并强制停止

**Files**

- Runtime/source: none
- External/private: 40 per-trial evidence roots、Receipt v3、Screen report、permit consumption
- Repository: approved non-secret Screen summary/review and root three only

**RED**

执行前验证第 41 个 Screen call、adaptive slot、重复 trial/root、index gap、wrong schedule、过期 admission、
permit replay、runtime drift 都在出站前失败。任何 preflight 非 PASS 不启动 Screen。

**GREEN**

用户另行明确授权后只运行冻结的 40-slot schedule；每次调用先分配唯一 root 并检查剩余 cap。禁止 retry/
追加；只有预注册的、可证明模型调用未开始的基础设施 replacement 规则可生效，且总 Screen 模型调用仍
不超过 40。结束后关闭 workers，构造报告，独立 reviewer 重算 receipts、计数和所有 digests。

**Commands**

执行 exact operator packet；每 slot 后运行 receipt/cap checkpoint；批次后运行 40-slot conservation、
no-active-worker、permit consumption、admission freshness-at-start、runtime zero-diff 和 independent review
validator。总轮次调用上限验证为 Canary `<=1` + Screen `<=40` = `<=41`。

**Commit**

若公开投影获准：`docs(stage-d): record e4 screen shadow review`

**Review gate**

独立 Screen result reviewer 给出 PASS/FAIL/INCONCLUSIVE，列 C/I/M。只有 PASS 才可标记
`eligible-to-request-separate-formal-authorization`；其他结论均不得重跑。

**Allowed external actions**

仅用户对 exact Screen permit/schedule 明确授权的最多 40 次模型调用。

**Stop conditions**

任一证据不可归因、receipt 丢失、调用计数不确定/超过 40、digest drift、unreviewed replacement、secret
exposure 或 permit 问题，立即停止剩余 slots。无论 Screen/review 结果为何，Task 15 后都 mandatory STOP；
不得运行 Formal、M1/M2、DEP、probation 或 production。

## 16. Traceability 与最终验收

| acceptance_id | scenario | owning tasks | evidence before claim |
|---|---|---|---|
| `e4-plan-contract` | Task0 只建立 e4 路线和 deny boundary | 0 | docs diff + traceability/migration/self-check；不构成 runtime PASS |
| `e4-generation-and-receipts` | e4-only live、e3 historical、Receipt v3/per-trial roots | 1, 2, 5, 6 | RED/GREEN logs + focused/full tests + independent reviews |
| `e4-phase-admission` | closed Screen/Formal drift bundle and phase authorization | 3, 4, 7, 8 | mutation matrix + claim-boundary review |
| `e4-final-freeze` | all runtime changes precede Canary | 9, 10 | immutable commit + clean evidence + source review |
| `e4-push-host-authority` | exact remote and host-bound candidate | 11, 12 | separate user authorization + remote/host independent reviews |
| `e4-canary` | exact one attempt/call/120/no retry | 13 | permit, receipts, result review; absent until executed |
| `e4-screen-shadow` | fresh admission + at most 40 calls + independent review | 14, 15 | bundle/review/permit/40 receipts/report/review; absent until executed |
| `post-screen-deny` | Formal/M1/M2/DEP/probation/production remain blocked | 15 | mandatory STOP state |

本地 implementation acceptance 要求所有 Task 1–9 的 tests/validators/reviews 完成，但不得因此把 Task
11–15 标为 PASS。整轮 acceptance 只在 Task 15 review 完成后成立，且名称必须保留 `Screen shadow`。

## 17. 唯一不可代理 handoff checklist

- [ ] 用户逐项授权 Task 11 push、Task 12 host/root/Authority、Task 13 Canary、Task 14 observation/permit、
      Task 15 Screen40；任何勾选都不能由代理推断。
- [ ] 运维给出 exact remote/ref、host、owner、approved paths、bounded Home/CLI/config/resource typed facts 和
      Authority output；secret bytes 不进入仓库。
- [ ] 独立 reviewer 分别给出 source、remote、host、Canary、admission、Screen 结论。
- [ ] Provider backend epoch 不可得时，用户接受 claim 仅为 `accepted-not-backend-verified`。
- [ ] 未来 Formal/M2/probation 另行提供真实业务项目路径、样本、owner、rollback 与 DEP；本轮不准备假材料。
