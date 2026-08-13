# Stage-D e4 Pre-switch Restoration Design

**Status:** design specification complete / fresh no-context Design/Quality PASS，Critical/High/Medium=`0/0/0`

**Mode:** `plan-only` / write authorization `none`

**Review disposition:** exact commit `fe430dc3ffa93172a7b064cb91f75ac7189d101a` / tree
`951ff049763a3b0fa671d8223d2440c1aab9b88c` approved；implementation plan/amendment complete/review-pending

**Current boundary:** implementation、Task8.8、Task9/10/11 与全部 external actions blocked；the reviewed
plan/amendment commit may become `TASK9_RESTORATION_SCOPE_BASE_COMMIT/TREE` only after fresh `0/0/0`

## 1. 结论、目的与非目标

当前 source 已包含 Task12P 的 dual-ledger/v2 安全修复，但七组 public mappings 已经处于 e4。现有 Task8.8
若直接从这个 tree 重冻，Task9 之后再次“切到 e4”会成为 no-op；尤其 11-owner closure 中四个 selector owner
会出现 `before == after`，无法证明发生了真实、完整且仅一次的 public switch。

本设计采用已通过 fresh no-context Design/Quality review `0/0/0` 的 A-double-prime：在 current reviewed
Task12P source 上做一次选择性的、受审的 e4→e3 pre-switch restoration，只反转 exact 11 个 public
assignments，并同步 exact 九个既有 paired test modules 的 oracle。它保留每一个 Task12P 后增函数、测试方法和
安全修复。restoration 经独立 review 后成为新 Task8.8 的 raw Git-object source；Task8.8 再冻结真实 e3
baseline，Task9 最后把同一 exact 11 assignments 真实切回 e4。

本轮设计文档的终点只是 committed written spec 和它的独立 review gate。本设计不授权：

- 写 implementation plan 或修改现有 Stage-D design/plan/successor plan；这些属于随后单独的
  `writing-plans` 阶段；
- 修改 production、tests、Task8.8/Task9 artifacts、generator、verifier、starter-pack 或 benchmark；
- 执行 Task8.8、Task9、Task10、Task11、push、host/Home、真实 Authority/socket、provider/API/model、Canary、
  Screen 或 Formal execution；
- 从历史 commit 恢复整个文件、构造 synthetic tree、复用旧 artifact 作为 seed，或把 source eligibility
  解释为 execution authority。

### 1.1 已拒绝的替代方案

- **Design A：从 historical pre-Task9 commit 整文件恢复。** Fresh review `1/4/0` 拒绝。它会删除
  `authorization.py`、`live_boundary.py`、`coordinator.py` 等文件中 post-Task9 Task12P permit/anchor additions，
  同时让九 paired modules 少六个现有测试方法，破坏 exact 871 inventory。历史 blob 只能证明 mapping hunk，
  不能代表 current secure file。
- **Design A-prime：current-source selective restoration，但身份、evidence 与 artifact order 未闭合。** Fresh
  review `0/2/1` 拒绝。它没有固定完整 267-FQN inventory、restoration scope-base/direct parent 和 RED hashes，
  并错误地试图在 e4 production mappings staged 之前生成 post-switch artifacts；现有 no-overwrite publisher
  也不能直接覆盖 stale tracked artifacts。A-double-prime 正是对这些缺口的闭合，不增加第三种行为目标。
- **直接从 current e4 refreeze Task8.8。** 拒绝。四 selector owners 的 before/after raw blobs相等，Task9
  public switch 成为 no-op；即使人工写一个 internally consistent change record，也不代表实际 tree 发生变化。
- **构造未提交 synthetic tree 或伪造 selector difference。** 拒绝。它绕过 normal commit/direct-parent/
  worktree review chain，且无法作为后续 Task10/11 的正常 Git ancestry source。
- **整体回退 old Task9 后重放 Task12P。** 拒绝。范围远超 selector restoration，会重做已审安全修复并引入
  replay omission 风险。
- **沿用旧 Task8.8/Task9 artifacts 或 ignored reports 作为 seed。** 拒绝。它们绑定 old baseline 和 old
  post-switch tree；只能作为 stale sentinel/history，不能证明新 reviewed restoration→Task8.8→Task9 chain。

## 2. 固定身份与历史证据边界

### 2.1 当前唯一 source prerequisite

Task12P current-source prerequisite 固定为：

- commit：`83dc88c289184683b61981b6b3313d9cb9ef605f`
- tree：`2bc32d620e15c432a1f1f5e41c595457dccdc65b`
- subject：`fix(stage-d): close Task12P final review findings`
- sole parent：`9c09a5d9d9f59f5b3c42d9df77254f897716aa0a`
- fresh Spec/Quality verdict：PASS，Critical/High/Medium=`0/0/0`

本规格提交必须以该 commit 为 exact direct parent。它只记录设计，不把自身 OID/tree 填入任何 runtime
artifact。

### 2.2 只用于证明 assignment 语义的历史 pair

旧 Task9 的 scope base 与 freeze 是：

- pre-switch evidence commit/tree：
  `7534f461f8c5a5d69c7bd88b5d33c63c0bcb44f6` /
  `99a492977565890e1dd11c70bb2da09822b75ee1`
- historical Task9 freeze commit/tree：
  `25d0b3d7dfcffd992a535f017f5e8f565d64ad79` /
  `e6e50111dc79bffd3b73b6188174bcc68e5faf28`
- `25d0b3d...` 的 exact sole parent 是 `7534f461...`。

`git diff 7534f461... 25d0b3d...` 只可用来确认第 3 节的 exact assignment hunks。历史 commit、tree、
blob 或旧 patch 不是 current restoration 的文件内容来源、scope base、seed 或 authorization。所有恢复后的
完整文件必须从 reviewed current source 演进，并保留 `25d0b3d..83dc88c` 的合法后增字节。

旧 Task8.8 `a403161c9a8275b8202a2bbca39edc70711b1736` /
`dee41ecd3896bd82226e2d969b1f9fe2fddc1eb3` 以及现有四个 Task9 artifacts 仍是真实历史证据，但在
restoration 后立即属于 stale/non-current/non-authorizing；它们只可触发 phase sentinel，不可进入新 artifact
的 input 或 seed。

### 2.3 未来身份没有自引用

后续计划必须定义以下强类型参数；它们都在对应 commit 已产生并 fresh review 后从 Git object database 解析，
而不是在本规格中猜测未来 OID：

- `TASK9_RESTORATION_SCOPE_BASE_COMMIT/TREE`：reviewed implementation amendment 的 exact commit/tree；它是
  clean `HEAD`，也是 restoration commit 的 exact sole parent。
- `TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE`：fresh-reviewed restoration commit/tree；它只作为新 Task8.8
  artifact 的 raw Git-object source，不是 Task8.8 changed-path base 或 direct parent。
- `TASK8_8_SCOPE_BASE_COMMIT/TREE`：restoration review 后另建并 review 的 docs-only scope base；它是 Task8.8
  commit 的 exact sole parent。
- `TASK8_8_REVIEWED_COMMIT/TREE`：新 Task8.8 fresh-reviewed identity；它是新 Task9 exact-eight artifact 的
  baseline evidence identity。
- `TASK9_SCOPE_BASE_COMMIT/TREE`：Task8.8 review 后另建并 review 的 docs-only scope base；它是 Task9 freeze
  commit 的 exact sole parent。

任一参数未设置、不是 40 lowercase hex、commit/tree 解析不相等、review target 不相等、ancestry 非线性、
有 merge/side branch、或 direct parent 不相等，都必须在写 runtime/test bytes 前停止。tracked artifacts
不得包含自身 commit/tree/OID；postcommit association 只写 ignored report。

## 3. Exact 11 assignments：先恢复 e3，后由 Task9 反切 e4

七个 production paths 只允许下表中的 11 个 assignment hunks。restoration 的目标是中列；新 Task9 的唯一
inverse 是右列。函数体、签名、schema、imports、Task12P seams 和任何其他常量不得随 restoration 改动。

| path | restoration 后 exact e3 assignment | later Task9 exact e4 inverse |
|---|---|---|
| `tools/ghb_phase1b/generation_contract.py` | `LIVE_SOL_HIGH_GENERATION = E3_SOL_HIGH_GENERATION` | `LIVE_SOL_HIGH_GENERATION = E4_SOL_HIGH_GENERATION` |
| `tools/ghb_phase1b/auth_route.py` | `AUTH_ROUTE_RECORD_TYPE = "stage_d_auth_egress_route_contract_v1"` | `AUTH_ROUTE_RECORD_TYPE = _DORMANT_E4_AUTH_ROUTE_RECORD_TYPE` |
| `tools/ghb_phase1b/auth_route.py` | `AUTH_ROUTE_CONTRACT_ID = "stage-d-chatgpt-route-v1"` | `AUTH_ROUTE_CONTRACT_ID = _DORMANT_E4_AUTH_ROUTE_CONTRACT_ID` |
| `tools/ghb_phase1b/auth_route.py` | `AUTH_ROUTE_EXPERIMENT_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"` | `AUTH_ROUTE_EXPERIMENT_GENERATION = _DORMANT_E4_AUTH_ROUTE_EXPERIMENT_GENERATION` |
| `tools/ghb_phase1b/auth_route.py` | `build_auth_route_contract = build_historical_e3_auth_route_contract_v1` | `build_auth_route_contract = build_e4_auth_route_contract_v2` |
| `tools/ghb_phase1b/auth_route.py` | `validate_auth_route_contract = validate_historical_e3_auth_route_contract_v1` | `validate_auth_route_contract = validate_e4_auth_route_contract_v2` |
| `tools/ghb_phase1b/authorization.py` | `validate_authorization_packet = validate_historical_e3_authorization_packet_v1` | `validate_authorization_packet = validate_e4_authorization_packet_v2` |
| `tools/ghb_phase1b/manifest.py` | `validate_manifest = validate_historical_e3_manifest_v1` | `validate_manifest = validate_e4_manifest_v2` |
| `tools/ghb_phase1b/live_boundary.py` | `validate_live_boundary = validate_historical_e3_live_boundary_v1` | `validate_live_boundary = validate_e4_boundary_candidate_v2` |
| `tools/ghb_phase1b/coordinator.py` | `run_screen = run_historical_e3_screen_locked_v1` | `run_screen = run_e4_downstream_candidate_v3` |
| `tools/ghb_phase1b/transport_canary.py` | `run_transport_canary = run_historical_e3_transport_canary_v2` | `run_transport_canary = run_e4_transport_canary_v3` |

这里是 `1 + 5 + 1 + 1 + 1 + 1 + 1 = 11` assignments、七个 mapping groups、七个 production paths；
auth-route 五项已经是一个 group 的全部内容，不再重复计数。restoration 后 e3 仍被 global/Formal execution
lock 阻断；“public selector 指向 e3”不表示恢复 e3 live execution。

## 4. Exact restoration scope：7 production + 9 tests + root3 = 19

### 4.1 Exact 七个 production paths

```text
tools/ghb_phase1b/generation_contract.py
tools/ghb_phase1b/auth_route.py
tools/ghb_phase1b/authorization.py
tools/ghb_phase1b/manifest.py
tools/ghb_phase1b/live_boundary.py
tools/ghb_phase1b/coordinator.py
tools/ghb_phase1b/transport_canary.py
```

### 4.2 Exact 九个 existing paired test modules

```text
tools/ghb_phase1b/tests/test_generation_contract.py
tools/ghb_phase1b/tests/test_auth_route.py
tools/ghb_phase1b/tests/test_authorization_packet.py
tools/ghb_phase1b/tests/test_manifest.py
tools/ghb_phase1b/tests/test_live_boundary.py
tools/ghb_phase1b/tests/test_coordinator.py
tools/ghb_phase1b/tests/test_egress_integration.py
tools/ghb_phase1b/tests/test_stage_d_security_regressions.py
tools/ghb_phase1b/tests/test_transport_canary.py
```

测试只修改现有 method body/oracle，使它们在 restoration 阶段要求第 3 节 exact e3 assignments，同时保留显式
historical e3 fixtures、显式 e4 candidate tests、Task12P security tests、method 名称和所有后增 test bodies。
禁止新增、删除或重命名 `test_*` method，禁止整文件反向应用历史 Task9 diff。

### 4.3 Root three

```text
task_plan.md
findings.md
progress.md
```

因此 restoration commit 相对 `TASK9_RESTORATION_SCOPE_BASE_COMMIT` 的 changed-path set 必须 exact 等于上述
19 paths，而不是 subset 或 ceiling。不得制造 no-op、comment-only、whitespace-only、format-only 或 metadata-only
diff 以凑路径。

## 5. Exact 267-FQN inventory 与规范哈希

在 `83dc88c...` 上，按第 4.2 节 module order 使用 Python `unittest.TestLoader().loadTestsFromName(module)`；
递归深度优先展开嵌套 `TestSuite`，保持 loader 返回顺序；对每个 leaf 取 `test.id()`。不得排序、去重、缩写或
改写 module/class/method 名。九个 module 的 leaf counts 依次为：

```text
10, 21, 40, 27, 32, 35, 8, 20, 74
```

总数与唯一数都必须是 `267`。规范 preimage 是 loader 顺序下每个完整 FQN 的 UTF-8 bytes 后紧跟一个 LF，
包括最后一项后的终止 LF：

```text
fqn_1\n
fqn_2\n
...
fqn_267\n
```

该 preimage 的 SHA-256 必须 exact 等于：

```text
fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb
```

restoration 的 test-only RED tree、GREEN tree 和 final commit 都必须重算并得到同一 count、uniqueness、
per-module counts 与 hash。任何 add/delete/rename、loader-order drift、duplicate 或 hash mismatch 都在 production
edit 前失败。由此 restoration 阶段 full discovery 仍为 exact `871` tests；Task8.8 的 hardening 也必须强化现有
methods，不新增 test method，从而保持最终 exact `871`。

## 6. Restoration TDD、hash evidence 与 phase sentinel

### 6.1 RED 必须先于 production

在 clean exact scope base 上先只修改第 4.2 节九个 tests，形成对当前 e4 mappings 的真实 behavior RED。每个
将要修改的 production path 至少有一个现有 named FQN 非零失败，且 failure 必须是 selector identity/value/
callable contract mismatch；import、syntax、fixture、environment、unrelated lock 或 pre-existing freeze artifact
failure 不算 restoration RED。

在任何 production edit 之前，ignored restoration report 必须持久记录：

- exact scope-base commit/tree 和九模块 FQN inventory hash；
- test-only changed-path set；
- `git diff --binary --full-index --no-ext-diff` 对 exact 九模块的 raw bytes SHA-256，格式
  `sha256:<64-lowercase-hex>`；
- exact RED command、nonzero exit、raw combined stdout/stderr bytes SHA-256、完整 failing/error FQN set、每个
  planned production path 对应的 named failure 与零 external-effect counters；
- RED 后 production 七文件、四个旧 Task9 artifacts、generator、Task10 verifier 与全部 protected paths 的
  raw-blob zero diff。

这些 hash 是未来执行产生并由 review 绑定的事实，不可用 retrospective mutation、post-production replay 或
old log backfill。任一 planned path 没有 valid RED，必须恢复到 clean scope base 并重新进入 test-first 阶段。

### 6.2 GREEN 与 exact restoration commit

只有 RED evidence 闭合后，才可用选择性语义编辑把第 3 节 11 assignments 改成 e3；这七个 production files
是 restoration 的最后 runtime/test edit。GREEN 使用与 RED 完全相同的九模块命令，必须 exit `0`。ignored
report 记录 raw GREEN stdout/stderr SHA-256、exit、267-FQN hash、final exact-19 binary diff SHA-256 和
external/downstream counters。

随后运行 current Task12P cumulative focused/security gates；它们必须 GREEN，并证明所有 Task12P post-Task9
additions 仍存在、可导入且行为不变。全量 discovery 在 restoration 阶段不称作 all-green：旧 Task8.8/Task9
freeze artifacts 已 stale，必须得到一个 fresh phase-specific sentinel envelope。

### 6.3 Restoration phase sentinel

restoration phase sentinel 的固定外层合同是：

- unfiltered discovery runs exact `871` tests and exact `skipped=2`；
- 九 paired modules 全 GREEN，Task12P cumulative focused/security gates 全 GREEN；
- 非零项只能来自既有 `tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests` 中 stale Task8.8/Task9
  binding 检查；任何第三个 FQN、paired/Task12P failure、import/syntax error 或 external effect 都拒绝；
- 不复用 Task12P 在 `83dc88c` 上的 old stack/message digest。执行时保留 raw unfiltered log，记录它的 SHA-256、
  exit、count/skip、exact failure/error FQN set，并对每个 traceback 做去时间/临时绝对路径后的 normalized
  fingerprint；fresh reviewer 必须审查实际 raw log 与 normalized fingerprint `0/0/0` 后才能接受 restoration；
- sentinel 只证明“除 stale freeze binding 外 current source 仍闭合”，不证明 Task8.8/Task9 artifacts current，
  也不授权 Task8.8 或 external execution。

restoration commit 必须以 `TASK9_RESTORATION_SCOPE_BASE_COMMIT` 为 exact sole parent，subject 由 reviewed
implementation plan 固定。commit 后重算 exact19、binary diff hash、tree 和 protected-zero，再做 fresh
Spec/Quality review `0/0/0`。reviewed restoration identity 只写 ignored report/root authority，不反写已提交
runtime artifact。

## 7. Task8.8：独立 restoration raw source 与逐 selector 硬化

restoration fresh review 后，先建立并 fresh-review 一个独立 docs-only `TASK8_8_SCOPE_BASE_COMMIT/TREE`。它必须
从 reviewed restoration 线性 single-parent 后继、每步非空且只改 reviewed docs allowlist；endpoint 对所有
`tools/ghb_phase1b`、旧 Task8.8/Task9 artifacts、starter-pack 和 benchmark 与 restoration tree zero diff。它是
Task8.8 exact direct parent；reviewed restoration 才是 raw-object source。不得把 restoration identity 冒充
`TASK8_7R_REVIEWED_COMMIT/TREE`，现有 Task8.8 design/plan 必须在 writing-plans amendment 中改用
`TASK8_8_RESTORATION_REVIEWED_COMMIT/TREE`。

Task8.8 的 exact changed-path set 扩展为五个 hardening files、一个 closure artifact 和 root3，共九项：

```text
tools/ghb_phase1b/frozen_inputs.py
tools/ghb_phase1b/tests/test_frozen_inputs.py
tools/ghb_phase1b/tests/test_task9_freeze.py
docs/evidence/stage_d_e4_clean_source_verifier.py
docs/evidence/test_stage_d_e4_clean_source_verifier.py
docs/superpowers/evidence/stage-d-e4-task8-8-source-closure.json
task_plan.md
findings.md
progress.md
```

五文件的共同 invariant 是 exact four selector owners 中每一个都必须发生真实 raw-byte change：

```text
tools/ghb_phase1b/authorization.py
tools/ghb_phase1b/coordinator.py
tools/ghb_phase1b/live_boundary.py
tools/ghb_phase1b/transport_canary.py
```

`stage_d_protocol_selector_change_record(before_tree, after_tree)` 先要求 exact seven immutable owner blobs
byte-identical，再对每个 selector 直接比较两个 `100644 blob` raw payload；任一 `before_bytes == after_bytes`
立即失败。canonical entry 仍是 `path,before_size,before_sha256,after_size,after_sha256`，且必须满足每项
`(before_size,before_sha256) != (after_size,after_sha256)`。仅让 digest record 看起来 internally consistent、只改
三项、或额外改第五项都拒绝。

现有测试方法必须覆盖：四项全部变化的正例；四个 one-unchanged-selector 独立负例；wrong mode/type/order/
path/digest；七 immutable 任一 drift；production helper、Task9 independent test 和 Task10 independent verifier
的结果一致但实现不共享。Task12P `authority_deployment.py` 已独立拒绝 unchanged selector 且已有负测，本阶段
保持其 bytes zero，不重复修改。

Task8.8 closure artifact 仍是 exact six-field、non-self-referential 7+4 baseline，raw blobs 来自 reviewed
restoration tree。它不含 Task8.8 own OID/tree。Task8.8 完成后旧四个 Task9 artifacts 仍 stale，因此必须实跑并
独立 review 第二个 phase-specific sentinel：保持 exact `871/skipped=2`、所有新 hardening/Task12P tests GREEN，
非零只可位于 stale Task9 freeze binding FQNs；实际 raw/normalized fingerprints 必须重新绑定，不得照抄
restoration 或 Task12P sentinel。Task8.8 review 与 sentinel review 均须 `0/0/0`，否则 Task9 blocked。

## 8. Task9 corrected staged-tree → fresh-build 顺序

Task9 不得从旧 artifacts、旧 generator output、cached candidate、ignored report 或 historical tree 开始。新
Task8.8 reviewed identity 与后继 fresh-reviewed `TASK9_SCOPE_BASE_COMMIT/TREE` 分别承担 evidence baseline 和
Task9 direct-parent scope；两者之间按既有 exact docs allowlist 逐 commit 重放并证明所有 runtime、Task8.8
artifact 和 11 owners zero diff。

唯一允许的 runtime/artifact 顺序是：

1. 先修改 exact 九 paired modules、既有 `test_task9_freeze.py` 和 generator，使它们要求新 reviewed
   Task8.8 identity、correct lexicographic `SOURCE_FIELDS`、fresh four-artifact rebuild 和 exact 11 e4 mappings；
   保留 test-first RED、raw logs 与 hashes。
2. 第 3 节右列 exact 11 assignments、七个 production files 是最后一次 runtime/test edit。不得改 deep e4
   functions、ledger、Authority、adapter、closure owner logic 或其他 runtime path。
3. 在生成 artifact 之前，把真实 Task9 七 production、九 paired tests、`test_task9_freeze.py` 和
   `docs/superpowers/scripts/stage_d_e4_task9_freeze.py` 精确 stage。generator 必须从这个 real index/staged tree
   看到四个 selector 的 e3-before/e4-after raw blobs；unstaged selector 或 dirty index 拒绝。
4. 使用全新 `mktemp -d` output directory 一次性 build 四个 canonical artifacts。generator 必须 fresh rebuild
   schedule/header/source facts，不读取当前 tracked 四 artifacts、candidate file、cache 或 ignored report；现有
   `_publish_atomic` no-overwrite 规则在空目录内成立。
5. 独立 validator 不 import/call generator，不信任 generator record object，直接从 reviewed Task8.8 tree、真实
   staged tree、literal owner order、schedule constants 和 raw Git blobs 重建四个 artifacts。它要求 exact-eight
   source schema、7 immutable zero diff、exact four each-before!=after、40 unique Screen slots、two exact headers、
   canonical bytes/digests 全等。
6. 只有 independent validation 全通过，才把临时目录中的 exact four bytes 机械替换到下列 tracked paths；
   必须 exact-four、无第五文件、无 merge/seed：

   ```text
   docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json
   docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json
   docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json
   docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json
   ```

7. exact replacement 后重新独立验证 tracked bytes 与 fresh temp bytes、staged tree 和 reviewed baseline 全等，
   再 stage exact four artifacts。此后 production、tests、generator 或四 artifacts 的任何 byte change 都使
   candidate 失效并要求从 reviewed Task9 scope base 完整重启；只允许 ignored report 与 root3/docs bookkeeping。

Task9 full/focused/security gates 此时必须 all GREEN、`LIVE=e4`、e3 historical-only、Authority execution locked、
all external effects 0。Task9 source/freeze review 必须 fresh `0/0/0`，commit exact sole parent 为 reviewed Task9
scope base；commit/tree association 只写 ignored report。

## 9. 强制交付与 refreeze 顺序

顺序不可并行、跳过、折叠或用后序结果反向授权前序：

```text
本 written spec commit
  → fresh no-context spec Design/Quality review 0/0/0
  → writing-plans 产出 implementation plan/amendment，并同步现有 Stage-D design、active plan、
    Task12P successor plan 与 root3 的 authoritative order
  → fresh Spec/Plan/Quality review 0/0/0
  → reviewed amendment commit/tree 成为 TASK9_RESTORATION_SCOPE_BASE identity
  → restoration commit 以该 scope base 为 exact sole parent
  → restoration implementation + actual phase-sentinel fresh review 0/0/0
  → independent docs-only Task8.8 scope base review 0/0/0
  → Task8.8 commit + actual phase-sentinel review 0/0/0
  → independent docs-only Task9 scope base review 0/0/0
  → rebuilt Task9 source/freeze review 0/0/0
  → Task10 detached clean-source evidence/review 0/0/0
  → Task11 exact remote push/review gate 0/0/0（仅在其既有 separate external authorization 成立时）
  → unfiltered full discovery exact 871 / skipped=2 / exit 0 / no sentinel
  → 后续 external Task12–15 各自 gate
```

本规格提交后必须 STOP 等待 spec review；不得直接调用 writing-plans。spec review PASS 才允许下一阶段写
plan/amendment。即使上层已有 continue-through-Task15 authority，每个 `0/0/0` gate、Task11 external boundary 和
Task12–15 的既有 exact prerequisites 仍必须逐一满足。

## 10. Protected-zero 与 external-zero

### 10.1 Restoration protected-zero

从 `83dc88c...` 到 reviewed restoration scope base，只允许 reviewed docs chain；全部
`tools/ghb_phase1b/**`、tests、Task8.8/Task9 artifacts、generator/verifier、starter-pack、benchmark 必须 byte-zero。
restoration 相对 scope base 只允许 exact19。尤其以下必须保持 current bytes：

- Task12P exact8 production/10-test cumulative closure中不属于 exact19 assignment/test-oracle hunks的全部字节；
- `authority_deployment.py`、`authority_deployment_cli.py`、`completion_authority_service.py`、
  `execution_ledger.py`、`generation_termination.py`、`adapter.py` 及其 Task12P tests；
- existing Task8.8 closure artifact、four Task9 artifacts、Task9 generator、Task10 verifier 及 verifier test；
- `starter-pack/**`、`experiments/generic-harness-benchmark/**` 和所有非 root3 docs/evidence。

对 exact19 内的文件也必须做 hunk-level oracle：production 只有第 3 节 11 assignments；tests 只有现有 oracle
body；root3 只有 current authority/status。任何 post-Task9 Task12P symbol/test method 消失、test inventory hash
变化、unexpected path/hunk 或 protected path change 都拒绝。

### 10.2 External-zero

spec、plan/amendment、restoration、Task8.8、Task9 与 Task10 local chain 的 network、push、host/Home、real
Authority/socket、provider/API/model、Canary、Screen、Formal、sudo 与 model-call counts 必须 exact `0`。Task11
仍是既有 separate push boundary；本设计不授予或替代它的 external authorization。所有 local tests 只使用
existing capability-guarded temp roots/private fakes。

## 11. 失败、恢复与停止边界

- **Spec/plan review failure：** 保留 commit 与 verdict 作为历史，修规格/计划后重新 fresh review；不得提前创建
  scope base 或碰 runtime。
- **Scope/identity failure：** dirty HEAD、wrong tree/parent、merge、empty/docs-allowlist drift 或 protected-zero
  failure 时立即停止。只可通过 reviewed docs amendment 建立新 scope base；不得伪造变量或用旧 OID。
- **Restoration RED failure：** 任一 path 无 named behavior RED、FQN inventory drift、RED 由 import/fixture 引起，
  或 production 已提前修改，candidate 不可继续。保留 ignored evidence，使用可审计的 exact inverse patch
  回到 scope base 后重做 test-first；禁止 `git reset --hard`、历史 whole-blob restore 或 synthetic tree。
- **Restoration GREEN/sentinel failure：** 九模块或 Task12P cumulative gate 非绿、full 出现第三 FQN、count/skip
  漂移、post-Task9 symbol/test 丢失或 external effect 非零，均不提交或不接受 review。修正必须重新经过 RED，
  不能把异常加入 allowlist。
- **Task8.8 failure：** 任一 selector unchanged、第五 selector drift、immutable owner drift、artifact self-reference、
  wrong restoration raw source、wrong direct parent 或 phase sentinel 未受审，Task9 保持 blocked。修正 Task8.8
  hardening 必须走新的 reviewed amendment/scope base。
- **Task9 generation failure：** fresh temp build 或 independent validation 失败时丢弃该 temp output；tracked old
  artifacts 仍只是 stale bytes，不能作为 retry seed。若 exact replacement 后失败，机械恢复 scope-base tracked
  state并从 Task9 第一步重启。replacement 后任何 runtime/test/generator/artifact byte change 都必须重启 Task9。
- **Task10/11/full0 failure：** freeze/evidence/remote identity、direct-parent、review、871/skip2/exit0 任一不闭合，
  Task12–15 与所有 live/external actions继续 blocked；不得以 earlier sentinel 或 source-qualified claim越级。

## 12. Sudo deletion 特别规则

本地 spec→Task10 chain 不需要也不允许 sudo 或 deletion。上层 authority 虽已允许本地 sudo，但没有授予任何
具体删除动作。若未来 Task12–15 确实需要 `sudo` deletion，执行前必须另起一个独立 child-agent review，对 exact
命令、fully resolved narrow target、恢复性和 protected-zero 给出 PASS；该 PASS 必须紧邻并只授权那一次删除。
没有这个 separate PASS 时删除保持 blocked。不得使用 `~`、`$HOME`、workspace root、`/`、unresolved glob/
environment variable 或 recursive broad target。非 deletion 的 sudo 也不由本设计自动引入。

## 13. 验收合同

本 written spec 的验收只要求：

- 文件路径、Task12P identity、historical evidence pair、11 assignments、7/9/19 scopes、267-FQN algorithm/hash、
  phase sentinels、five-file Task8.8 hardening、Task9 staged-before-fresh-build order和完整 gate 顺序无歧义；
- 无未决标记、待补字段、自引用 Git identity 或旧 artifact seed；
- root3 一致声明 design spec complete/review-pending、`plan-only`/write `none`、implementation/Task8.8/external
  blocked；
- tracked diff exact 为本规格加 root3 四 paths，direct parent exact 为 `83dc88c...`，index/worktree 无其他
  tracked change；
- commit subject exact 为 `docs(stage-d): design pre-switch restoration`；
- commit 后 fresh no-context reviewer 必须返回 Design/Quality PASS、Critical/High/Medium=`0/0/0`，否则继续停在
  spec review gate。

长期收益是把“current secure source”与“pre-switch selector state”分成两个可审计维度：Task12P 安全修复不再因
恢复 selector 而被整文件回滚，Task8.8 baseline 与 Task9 switch 都有真实 raw-byte差异，后续 Task10/11/full0
可以沿正常 Git parent chain复算。影响范围仅为 Stage-D e4 refreeze governance；不修改 starter-pack、全局模板或
真实业务项目。
