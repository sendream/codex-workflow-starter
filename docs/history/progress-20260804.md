# Current Authoritative Snapshot — 2026-08-04

> 本段是当前唯一活动状态；其后的历史条目仅用于审计追溯，不覆盖本快照。

- Sol/high Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e1`，模型 `gpt-5.6-sol`，effort `high`。
- 已完成：脱敏失败阶段分类；Manifest/Authorization/Bridge/Permit 精确 route 绑定；
  zero-model Route Readiness；独立 transport canary contract 与 live Screen admission gate；
  generation contract 和交接证据文档。
- 最新本地 Stage-D 测试：`141/141` pass；没有模型调用。
- Terra/xhigh `task80-screen-r2` 的 `0/40` 是 immutable candidate-failure evidence，不重分类、不补跑。
- 新 generation 尚无真实 canary、Screen、Formal；M1/M2/生产仍不成立。
- 下一步：为新 generation 生成 source-bound pre-live review，取得显式 canary authorization；
  canary 通过后再由用户显式授权 40 Screen，并把结果交独立 reviewer。

---

# Historical Progress

## Current Status — Task 5A 40-trial Screen executed and failed closed

- The explicit route for the recorded campaign was `gpt-5.6-terra + xhigh`;
  `gpt-5.6-sol + max` remains reserved for independent route advice/review.
  The bridge does not float a `latest` alias. The 40-trial Screen was executed
  and failed closed; no Formal call has been made.
- The hardening pass binds the authorization packet and manifest to the exact
  bridge argv, model effort, Codex executable digest, Codex home digest,
  Stage-D runtime source digest and a fresh source-bound prelive review digest.
  The live bridge verifies those bindings, uses a dedicated process group and
  no-follow bounded output reads.
- The frozen Stage-C preflight is called only with a sanitized compatibility
  projection. A stale or mismatched Stage-D review cannot authorize a run.
- The coordinator now rechecks the benchmark and Stage-D source closure before
  every live Trial, not only at Screen/Formal admission. Local focused tests
  cover source drift between two Trial invocations.
- Commit `6995991` now wraps every authorized live command in an outer
  Bubblewrap namespace with explicit user-namespace disable/assert flags,
  `cap-drop ALL`, clean environment, workspace-only writable mount, synthetic
  provider-only Codex Home, and source/runtime mounts that exclude the
  repository and `.agent-state`.
- `run_read_scope_probe()` is a zero-model authorization prerequisite. It runs
  the same namespace shape and records only boolean visibility facts; the
  resulting digest is sealed into the immutable live boundary. A real probe
  confirmed workspace visibility and non-visibility of repository root,
  benchmark, `.agent-state`, and host Codex credentials.
- A zero-model integration probe found that the bound `codex.js` uses an
  `env node` shebang. The outer namespace now prepends only the bound Node
  `bin` directory to its closed PATH; the focused regression was observed RED
  before the fix and GREEN after it, and the same namespace reached
  `codex-cli 0.146.0` without a model call.
- Post-hardening verification is complete: Stage-D tests `117/117`, Python
  compile, `git diff --check`, frozen benchmark-scope check and repository
  self-check pass. Current Stage-D source digest is
  `sha256:6f46913013ba5c7c8f106e4aedd339d0c6d9a86eb940f5a95232f0124323c9b5`.
- Fresh pre-live review v3 passed and was bound to the current Stage-D source.
- The generation-local manifest and explicit authorization packet passed
  admission, including the zero-model read-scope probe.
- The 40-trial Screen then executed in a fresh r2 root. All 40 trials returned
  code 2 with `failure_domain=candidate`; `passed_count=0` and
  `screen_passed=false`. The report and ledger digest were independently
  rechecked. This does not establish M1 and does not unlock Formal.
- Evidence record: `docs/evidence/20260804-ghb-stage-d-screen-r2.md`.
- The r1 launch setup failure (missing benchmark runner on `PYTHONPATH`) is
  recorded separately and did not enter the 40-trial ledger. Any change to
  `sol/high` requires a new experiment generation; the failed Terra root is
  immutable and not reusable.

## Current Status — Task70 Attestation Closed; Phase 1B Still Blocked

- task79/r21 全八任务 Global-M0 已有独立 PASS Record；Task70 只读 gate 输出
  `global_m0_independent_established=true`、`attestation_allowed=true`、`phase1b_ready=false`。
- 第一份 local-unsigned Attestation 的 canonical SHA-256 为
  `sha256:7ea92e3e16772f8eb06df47cd365a572e8a23fdf4cba85768e62f81cdb272058`；对应 Gate
  result digest 为 `sha256:c9c71e8f40d623bd1aac92de4747b037898bcbdc8d8c8ed883b2f6990331f545`。
- 独立 r3 rebuild reviewer 记录：`.superpowers/sdd/2026-08-03-ghb-task79-attestation-rebuild-review.json`，
  SHA-256=`sha256:7dcad37ca3573e42e70fbe899ec99f0eeeb96b0c52d5620507e7d1477b8b9bc6`，
  `PASS`、无未决 finding；重建结果和 Attestation 与首份 canonical bytes 一致。
- 当前边界：`global_m0=established (local-unsigned)`、`Attestation=issued (local-unsigned)`、
  `Phase1B=blocked`、`Probation/production=unsupported`。下一步是冻结 Stage D SAP 和只读
  `phase1b-preflight-v2` 输入，不自动调用模型。
- 已执行只读 `phase1b-preflight-v2` 负例：缺少符合 Stage C 字段合同的审查记录/Stage D
  manifest 时返回 `phase1b_not_authorized`，无模型调用、无状态写入。

## Stage D Preparation — SAP Frozen Candidate; Zero-Model Coordinator Ready

- 已写入 `docs/superpowers/specs/2026-08-03-ghb-stage-d-fixed-model-sap.md` 与对应 TDD
  实施计划；Stage D 仍只允许在用户明确提供模型、Endpoint、Provider Epoch、配置/资源摘要和
  live-run authorization 后运行，当前没有模型调用。
- 新增 `tools/ghb_phase1b/` 的冻结输入、确定性 40/120 调度、无 shell Command Adapter、
  manifest/preflight、fake coordinator、Evidence Ledger 和授权包校验；当前仅是零模型执行骨架，
  尚不产生 M1 sensitivity evidence。
- Stage D 单元测试 `26/26` 通过；Python compile、只读 `phase1b-preflight-v2` 负例和仓库
  `verify-workflow-self-check.sh` 通过。冻结 g10 runtime source closure 校验使用
  governance/calibration-v2/runner/schemas-v2 四个声明路径，已通过；后续测试适配文件不改变
  冻结运行时闭包。
- 当前边界保持：`global_m0=established (local-unsigned)`、`Attestation=issued
  (local-unsigned)`、`Phase1B=blocked`、`M1/M2/production=unsupported`。下一步是独立复核
  Stage D manifest/adapter 后，再由用户提供完整 live authorization；不得用 fake coordinator
  或旧 Attestation 代替真实模型实验。

## Stage D Task Projection — Pre-live boundary added

- 新增 `tools/ghb_phase1b/projection.py` 与 3 个 TDD 测试：从 active tracked G10
  Authority 读取 Public Spec/Arm Treatment，复用冻结的 Candidate projection helper，
  生成不含 Case/Arm/vector 标签的 canonical Candidate payload。
- K-O04 的 target-specific Treatment 投影已覆盖；未知 Case/Arm fail-closed；该层只生成
  Host metadata 和 Candidate bytes，不启动模型、不创建 trial state、不判断 Outcome。
- 当前 Stage D 测试为 `100/100`；已冻结“每个 40/120 Trial 一次 model call + 四 Case
  bundle，模型退出后每个 Case 独立执行”的承载方式。Projection 尚未接入 coordinator，
  因为 RPC/Broker 下游交互合同仍需分别冻结；coordinator 已禁止缺省占位输入。Phase 1B/M1
  继续 blocked；Trial ledger 已增加实际 Candidate bundle digest，并要求独立
  Host/Oracle evaluation 才能形成 Trial judgment。

- 已新增并更新 `docs/evidence/20260803-ghb-stage-d-prelive-review-handoff.md`，当前绑定
  Stage-D-only Head `2912deea4b6a9b584ce7f0e84b826bc357ac8892`，覆盖 Projection、coordinator fail-closed、Trial digest、
  100/100 测试、嵌套 JSON Host 规范化、failure-domain 语义、Workspace Snapshot、sealed/deeply-immutable live permit、Stage-D source digest、Screen/Formal binding、非阻塞 stdin、supervisor 后代回收、streaming output limit、path escape、固定空环境白名单、ledger-derived Screen gate 和明确的未支持主张；该 handoff
  不授权模型调用。

## Stage D Task 4A — RPC/Broker boundary contract frozen (zero-model)

- 新增 `tools/ghb_phase1b/case_contract.py` 及 10 个 TDD 测试：模型一次 Trial 只能返回
  四个按固定顺序排列、无 Case/Arm/vector/Hidden 标签的 JSON `result`；重复 key、尾随
  JSON、错误数量和未知 channel 均 fail-closed。
- 同一模块冻结 `stage-d-host-facts-v1`：RPC/Broker 的 Host 事实必须由 Host 来源发出，
  分别携带 channel-specific transport 状态、RPC observation 或 Broker 事件以及 Workspace
  前后摘要；摘要 digest
  由验证器从原始事实重算，不能接受 Candidate、Runner 或派生 status 自证。
- 新增 `case_runner.py`，只负责四 Case 的固定 ordinal、Host-only identity、独立目录和
  Host-fact 校验；新增 `executors.py`，以零模型方式接入 K-O01/K-O02/K-O04 RPC 与
  K-O03/K-C01/K-C02/K-C03/K-C04 Broker 的 task-specific Host projection；C04 还要求显式
  捕获 stdout/stderr 后由 Host 检查泄漏。新增 `evaluator.py`，只按冻结 G10 I1 Oracle 的
  有限属性做确定性比较，不读取 Candidate 自报状态；`g10_wiring.py` 已将 projection、四 Case
  fresh executor 和 I1 evaluator 组成可注入 coordinator 的零模型 factory。Stage D 全套测试为
  `100/100`，模型调用仍为 `0`，Phase 1B/M1 继续 blocked。
- coordinator wiring 目前只通过 fake `AgentRun` 回归验证；尚未获得真实 live authorization，不能
  将 Host facts、fake wiring 或本次测试通过误报为 M1。

## Stage D Pre-live Hardening — current code checkpoint

- 实现提交 `0c9328c79567fd116e13a5edd0ffeae3c8806083` 已收紧 adapter 信任边界：零模型 seam 只接受
  固定结果的具体 `ZeroModelFakeAdapter`，`CommandAdapter`/`AuthorizedCommandAdapter` 封存，
  permit 每次入口复核 argv、边界摘要、冻结 GHB source 和 Stage-D runtime source digest。
- `CommandAdapter` 采用非阻塞 stdin；新增 `process_supervisor.py` 使用 Linux child-subreaper
  回收目标退出或超时后的 fork/setsid 后代，能力不可用时 fail-closed；runtime source 的
  symlink/hardlink 也 fail-closed。
- Stage-D tests 当前 `100/100`、compile、git diff-check 和冻结 G10/r21 runtime closure 均通过；
  仍为 zero-model pre-live evidence，未执行真实 Screen/Formal，不产生 M1、Attestation 或
  Phase 1B 授权。隔离 reviewer 已对精确 `2912deea4b6a9b584ce7f0e84b826bc357ac8892`
  返回 `PASS (pre-live boundary only)`；下一步只接受完整 live authorization 后的 Screen。

## r20 Independent Global-M0 Review — Inconclusive (immutable)

- 独立 reviewer 已从 r20 原始 handoff 重建 8 tasks、167 slots、95 vectors，并检查 archive/source/state/report 的 digest、replacement、tamper 与选定 replay。
- 报告路径：`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r20-global-m0-review.md`；报告 SHA-256=`sha256:e75aba83102a121168eb293df732345ed83094e5b8b764e7fcd17ef39b967d12`。
- 完整语义套件因旧 G9 fixture 与现行 G10 Authority 不兼容而无法闭合，Verdict=`INCONCLUSIVE`；M0、Attestation、Phase 1B 继续 blocked。r20 Runner/handoff 不修改、不复用。

## Historical Pre-I2 Review — r21 task79 (superseded by Global-M0 PASS)

- task75–78 已分别失败封存，旧 roots 不可重试；task79 使用全新 roots 成功完成 producer、
  Verifier B、evidence、handoff 和 A/B repack。
- task79 reservation：`.superpowers/sdd/2026-08-03-ghb-r21-source-bound-refreeze-implementation/task-4a-stage-c-attempt-task79-r21/`。
  handoff archive=`sha256:a0fe43894c73845a7c8e3d487dbd81418cb215a45ebce4eac94a1cd292533c4c`，
  source bundle=`sha256:10f1bebbc951c4b8268c0418a80d3dd596384aa4b9444e37628e871bfc72ef73`，
  runtime closure=`sha256:3fda6de474b20237d499c5be3f772e30b305fec079866b788f44dcfc38aac1bd`。
- fresh report：167 slots、40 generated、32 critical adversarial、63 mutation slots、95 vectors、
  1409 state files、1406 raw run leaves、0 model calls；本地重建和 A/B repack 字节一致。
- downstream flags 继续为：`global_m0_independent_established=false`、
  `attestation_allowed=false`、`phase1b_ready=false`、`phase1b_readiness=blocked`。
- 隔离 Global-M0 reviewer 已完成 task79 exact roots 的 source binding、runtime closure、raw run
  provenance、tamper/revocation、A/B repack 和旧 task75–78 拒绝路径检查。报告为
  `.superpowers/sdd/2026-08-03-ghb-task79-global-m0-review.md`，SHA-256=`sha256:9d9d1cd772c63761a5b3d7b5237437ae3116cbd4f4c15d974a0844ede415a2c6`；handoff/A-B self-integrity PASS，I2=`INCONCLUSIVE/BLOCK`，Global M0=`BLOCK`。
- 未生成 M0、Attestation 或 Phase 1B 授权；下游继续 blocked。

## Bounded Critical-Oracle I2 — PASS; Global M0 Still Pending

- 全新隔离 I2 reviewer 已独立复核 `K-O04/K-C02/K-C03/K-C04`：32/32 critical raw replay 正常，known-good 16/16 通过，known-bad 16/16 按预期拒绝，无 unresolved finding。
- 报告 `.superpowers/sdd/2026-08-03-ghb-task79-i2-oracle-review.md`，SHA-256=`sha256:c3d311aa8dfdfe1bf3966f67ad07c8668e1d7b3e0209d96ff1255bf22b10fcf3`；机器 I2 Record `.superpowers/sdd/2026-08-03-ghb-task79-i2-oracle-review.json`，SHA-256=`sha256:ee02f91dd895e71817fdaaae5ff5c80627d6836841ee143c5240fb2e70a27c67`。
- 该 PASS 只覆盖四个 Critical Oracle；Global-M0 reviewer 正在将 Record 绑定到 task79 全量 handoff 并复核 8 tasks/167 slots/95 vectors。M0、Attestation、Phase 1B 在其明确 PASS 前继续 blocked。

## Historical Global-M0 Recheck — Blocked (superseded by all-eight PASS)

- recheck 报告：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-review-recheck.md`，SHA-256=`sha256:225ae5450e19a8fd35ed2d372181939b100030a120abecb9d785f36ddcd17b90`。
- I2 Record 的 source-side 与 held-handoff binding 通过；但 Global-M0 verifier 要求 `review_scope`、`global_m0_review_profile_digest`、`covered_component_ids`、`instrument_policy_digest` 及 8 个 task，当前记录只覆盖 4 个 Critical Task，因此不能生成 all-eight-task M0 Review Record。
- fresh `verify-phase1a-v2` 另发现 sealed report drift；M0、Attestation、Phase 1B 继续 blocked。

## Global-M0 Established — Attestation Not Issued

- 全新 all-eight reviewer 已 PASS：8 tasks、167 slots、95 vectors、17 components、0 unresolved finding；Record SHA-256=`sha256:1a87380090d187010b0579cfd0e24d82a4f467f62176e0508364fd5740cc714f`，record_digest=`sha256:d3e9a12bf31165b747ed7bac1454fe8aa26df2776b9a8387fc8a7bda4020c61b`。
- 独立 frozen-contract gate 重算结果：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-result.json`，SHA-256=`sha256:f92f130a2c09c8a63cf57bb2890a57876d0afea28218f309945378c6d85b6d79`；`global_m0_independent_established=true`、`phase1b_ready=false`。
- M0 为 local-unsigned、冻结 G10/task79 范围；Attestation 尚未签发，必须等待单独授权并写入新的空 sink。Phase 1B、模型 Trial、Probation/生产仍未授权。

## Local Validation — r21 task79

- r21 operator合同单元测试：5/5；Python compile：通过。
- `git bundle verify/list-heads`：通过，唯一 ref 为
  `refs/heads/r21-stage-c-source -> 021ed4e0196d7149084f905453fae443510cf14e`。
- report/source/runtime/evidence/handoff bindings：本地闭合；旧 task75–78 marker 在 fresh-root
  contract 中拒绝。

## Active Review Result — r20 Global-M0 Independent Review Complete

- 隔离 reviewer 报告：`.superpowers/sdd/2026-08-03-ghb-g10-global-m0-review-current.md`。
  SHA-256：`e0006388d43b4ab0d73a803fdda389e00f4c45516d8da225b7f6953a9718e8dc`。
- Verdict：handoff integrity `PASS`（仅限交付包自身）；bounded critical I2
  `INCONCLUSIVE/BLOCK`；Global M0 `BLOCK`。没有生成 M0 review record、Attestation 或
  Phase 1B 授权。
- 独立重建 handoff 计数：8 tasks、167 runs、40 generated、64 adversarial（32 critical）、
  63 mutation rows、95 vectors、0 model calls；Verifier-B/CLI exit 0，篡改、重复、缺失和
  gzip/绑定拒绝路径通过。
- 阻断事实：raw task68 runtime 的 `implementation_commit=dd11231…` 与正式
  source/handoff `021ed4…` 漂移；raw state 1132 files 与 handoff state 1409 files 不一致。
  因此不能把 raw closure 与 handoff 混为一套可审计证据，也不能在 r20 内修补。
- 后续必须建立 source-bound successor generation，使用全新 roots 重新生成 runtime/state/report/
  evidence/source/handoff，并重新送同一隔离 reviewer；在 PASS 前继续保持
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`。

## 2026-08-03 G10 Semantic Fixture Compatibility — Local Boundary Complete

- Active task: `20260803-ghb-g10-source-bound-refreeze-r21`；G10 fixture compatibility was
  committed as `309d1b8`, and report-digest status correction as `ff2d71a`。
- G10 compatibility spec/plan created; active profile is 40 generated slots, 64
  adversarial slots, 63 mutation rows, 95 vectors and 167 total slots.
- Added generation-aware fixture guards and factory-bound G10 AuthoritySource wiring;
  active boundary suite passes 7/7.
- `test_verifier_b_v2.py`'s legacy G9 characterization class is explicitly skipped
  under G10 (77 historical skips). Its old campaign builder is not treated as active
  evidence and cannot authorize a gate.
- Formal r20 handoff remains immutable; the independent review is complete with
  `global_m0_independent_established=false`, `attestation_allowed=false`,
  `phase1b_ready=false`, `phase1b_readiness=blocked`。
- Next: create a source-bound successor generation and re-run the full offline review. No model,
  Attestation, or Phase 1B run is authorized.

## Stage D Pre-live Review Remediation — Coordinator Boundary Closed

- 独立 pre-live reviewer 发现并已修复五项实现级问题：真实 `CommandAdapter` 未经用户授权即可被 coordinator 直接使用；缺失 Projection/Evaluation 时仍提前创建 trial 状态；Formal 未绑定 Screen 的 manifest/ledger；输出上限在 `communicate()` 之后才截断；workspace 双斜线路径可逃逸。
- 现在新增 `LiveRunPermit`/`authorize_live_run`，强制 explicit authorization packet、冻结 source closure、只读 preflight、精确 argv 和 manifest 绑定；真实适配器只能通过 `run_authorized_screen/formal` 进入。
- coordinator 在任何输出目录前预构造全部 Projection，Screen report/ledger 绑定 manifest、schedule、source 和 authorization digest；Formal 对 Screen ledger 完整性与 digest 做 fail-closed 重算。
- `CommandAdapter` 改为 selectors 流式有界读取并在超限时终止进程组；workspace materialization 拒绝绝对/双斜线/`.`/`..` 路径。随后补齐 source digest、stdin deadline、detached descendant cleanup 和固定空环境白名单后，Stage D 测试为 `100/100`，compile、diff-check 和冻结 G10 runtime closure 已复跑。
- 仍未调用模型；`global_m0=established (local-unsigned)`、`Attestation=issued (local-unsigned)` 保持历史边界，`Phase1B/M1/Probation/production` 继续 blocked/unsupported，下一步是独立复审新提交。

## Current Phase — Stage D pre-live boundary

- Active task id: `20260803-ghb-stage-d-g10-prelive`
- Lifecycle state: `stage-d-prelive-zero-model / global-m0-established-local-unsigned / attestation-issued-local-unsigned / phase1b-blocked`。
- Next Action: `等待完整 live authorization；缺少授权时保持 phase1b_not_authorized，不调用模型。`

## 2026-08-03 r20 Raw-Run Handoff Closure — Formal Complete, Review Pending

- r19 在 reservation 创建后因授权权限与旧 helper-authority 绑定差异 fail-closed；该 reservation 仅含 validated-inputs，保留为 immutable failed attempt。
- r20 使用 fresh roots 和 reservation-local runtime authority overlay；隔离 scoped reviewer 报告 `task-4a-r20-authority-overlay-review.md`，SHA-256 `sha256:db14005b6ada4a6697698444cae5fae55776bfcd7034ab28dd3d8d4d8b0c5d9a`，结论为 PASS（仅 implementation/path scope）。
- r20 7/7 raw snapshot/hostile-input 测试、py_compile、bash -n、benchmark diff 均通过；正式 Stage-C exit 0，0 model calls。
- handoff archive：`sha256:cf0881ef3c1f80c129b9883b95b2e4f8f1e2c06ebc3dc49f6a3da419775fcfc7`；source bundle：`sha256:eae1d3ee69c99313c12c409f5ab11ad3aeb291a209dcf415d0393bfa89a6f10c`；evidence manifest：`sha256:afd458e013b96c4283c47a74e3c3e6e59a3e5deb8288578ae8dfcc30e75ae3db`；handoff manifest 绑定的 formal report：`sha256:848731b91e3740ca3040359c8300e85749d8c9f66995c32927cca651cbd843e1`。旧摘要中 `001191...` 无法在 r20 原始目录定位，保持为待复核差异。
- archive manifest 显示 `formal/state` 1409 个 regular leaves（含完整 raw Run/Run Manifest）和 `formal/report` 4 个权威报告；repack-a/repack-b 与 handoff archive 字节一致。该结果仍不是 M0 或 Attestation。

## 2026-08-03 r19 Raw-Run Handoff Closure — TDD Green, Formal Pending

- r18 reviewer 的 `INCONCLUSIVE` 原因已定位为证据闭包缺口：r18 handoff 仅包含 scalar summary，未把原始 `Run/Run Manifest` 纳入 `formal/state`，因此无法独立重算 inclusion/replacement 和全局 tamper gate。
- r19 规格/计划：`docs/superpowers/specs/2026-08-03-ghb-r19-raw-run-handoff-closure-design.md`、`docs/superpowers/plans/2026-08-03-ghb-r19-raw-run-handoff-closure-implementation.md`。
- r19 TDD 已通过 5/5：完整 raw state copy、report inventory、缺 generation index、symlink/hardlink/FIFO 拒绝、r19/r18 路径隔离；实际 provider state snapshot 为 1409 files、report snapshot 为 4 files。worker/launcher compile、entry `bash -n`、benchmark diff 也通过。
- r19 fresh roots 尚未执行正式 launcher。r18 archive/review 不变，M0/Attestation/Phase1B 仍 false/blocked。

## 2026-08-03 r18 Bounded Global-M0 Review — Inconclusive

- 隔离 reviewer 只读检查了 r18 handoff archive、两份 repack、manifest 和 source bundle：三份 archive 字节一致，digest 为 `sha256:5b5fbf6edd5a4f81920a0a5f8d739bfc2300e65992161ecce5006f473124099d`；manifest digest 为 `sha256:ff0d85d9bed780ada01c49d0215fae2403d298e13ba87ba009a453346d1c328c`；source bundle 为 `sha256:6807b2ff399c94d39bd79359f1a1a1766a3c7b0d2df9efdfefc4bcc99c1d4405`。
- Review report：`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r18-global-m0-review.md`，SHA-256 `sha256:801f1998c4d9a83c7f6293bc57d9ca3937a742890dcc1849737083cb0f287513`。
- 由于未执行 8 个任务、95 个向量和全量篡改/替换语义的独立重算，Verdict 为 `INCONCLUSIVE`。当前只证明 handoff integrity，不证明 global M0、Attestation 或 Phase 1B readiness；不创建 review record、不运行 verify-global-m0-v2、不签发 Attestation。

## 2026-08-03 Task74 r18 Stage-C Formal Handoff Complete

- r16 的 reviewed-path 参数顺序缺陷和 r17 的动态 held-byte `inspect.getsource()` 缺陷均已作为 immutable successor failure 保留；两次 reservation 不得重试或清理。
- r18 经过独立 scoped implementation review 后，唯一 formal launcher 返回 `exit_code=0`。它在 clean `/usr/bin/env -i ... python3 -I -B` 边界完成 fresh zero-model Stage-C：A/B scalar capture 相同、原始/A/B handoff archive 相同、source/evidence/handoff/repack roots 均建立，`model_call_count=0`。
- r18 run report：`sha256:1fb8b69aaf5bd67bdd605246924b7ea8315eabe33a8084874955f2b00bb0f754`；handoff archive：`sha256:5b5fbf6edd5a4f81920a0a5f8d739bfc2300e65992161ecce5006f473124099d`；source bundle：`sha256:6807b2ff399c94d39bd79359f1a1a1766a3c7b0d2df9efdfefc4bcc99c1d4405`；evidence manifest：`sha256:afd458e013b96c4283c47a74e3c3e6e59a3e5deb8288578ae8dfcc30e75ae3db`。
- r18 仍明确输出 `global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_ready=false`、`phase1b_readiness=blocked`。当前只允许独立 global-M0 review，不允许把本地 handoff success 当成 M0 或 Attestation。

## 2026-08-03 Task74 r15 Formal Wrapper Stop / r16 Readonly-Environment Recovery Planned

- r15 Task 3 的 one-shot wrapper 在一次已授权 execution 中，完整 preflight 通过后在
  `build_runtime_bundle()` 入口 nonzero 停止：shell top-level 的 `readonly RUNTIME` 又被
  command-prefix `RUNTIME="$RUNTIME" python3 -` 赋值。Bash 在 Python 启动前报
  `readonly variable`，所以 runtime bundle、Producer A、Verifier B、report 与
  report-binding 均未创建或运行。
- 八个 exact r15 formal root 全部仍不存在；唯一 r15 新路径是 empty、mode-0700 的
  `task-3-r15-cli-captures`。它属于 immutable failure evidence，不得补写、清理、删除、
  续跑或作为 r16 input。
- 两个隔离审查均复现相同 Bash 语义，并识别同类后续变量：`GENERATION`、
  `IMPLEMENTATION_COMMIT`、`REPORT`、`STATE` 与 `R12_ADAPTER`。r16 不能只改第一处；
  必须用 `env R16_*=` command arguments 覆盖三个 Python heredoc 的完整 bridge。
- r16 不改 benchmark、Authority/Schema 或 r12 adapter；r15 scalar helper/verifier 保持
  historical-only，不能作为 r16 input。r16 Task 1 会创建自己的 helper/non-importing verifier，
  Task 2 将其 fixed digest 写入 fresh runtime-bundle authority，再以 TDD 验证 readonly
  direct-prefix RED、`env` bridge GREEN、exact key sets、root freshness、r16-only helper sealing 与
  no-formal-call boundary。独立 scoped review 后才允许一次新的 formal execution。M0、Attestation、
  Task70 和 Phase1B 一直 false/blocked。
- r16 Task 0 还冻结了八个 exact formal root 加唯一 CLI capture 的 freshness list（SDD
  implementation directory 不在其中），以及唯一 r12 adapter descriptor-bound source exception；
  除该固定 bytes/digest 外，r10–r15 的任何 output、capture、helper、verifier、digest、handoff
  都不得成为 r16 input。
- r16 初版 Task 1 的 normal/-O 11/11 static contract、bash syntax 与 Python parse 都通过，但
  Task 2 fresh scoped reviewer 发现两个真实 gate gap：preflight 前 nonzero 没有 durable freeze，
  且 helper/authority 同步漂移没有独立 fixed digest。formal execution 保持未启动。当前回到
  Task 1，补入 atomic `task-3-r16-formal-attempt` reservation、original-rc-preserving trap 与 fixed
  helper/verifier/canonical-authority-record digest contract；修订版必须重新 RED/GREEN/review。

## 2026-08-03 Task74 r14 Opaque-Manifest Stop / r15 Recovery Planned

- r14 的 fresh g10 Producer A、Verifier B、report byte equality、evidence/source/handoff
  与 Producer-A repackage 已完成，但 Task 4 试图把 parser-owned
  `dict(held.manifest)` 交给 canonical JSON writer。nested `MappingProxyType` 非
  可序列化，故 Task 4 非零停止、Producer B 未运行。r14 所有 formal/handoff/capture
  roots 保留为 immutable failed evidence，禁止续跑、补建、删除、复制或作为 successor
  formal input。
- r15 不再把 immutable manifest 当作 operator payload。新 helper 只写 archive digest、
  manifest digest、source head 与 sorted logical-root names；A/B archive bytes、parser
  digest 与 scalar-capture bytes 同时一致才构成 bounded handoff proof。不会递归 thaw、
  序列化 manifest 或读取 `_manifest_raw`。
- Task 2 的两个 scoped review 证明，函数体 AST 黑名单/allowlist 都无法完整约束 Python
  模块加载期 rebinding。用户已确认采用独立 source verifier：它不 import helper，只把
  helper bytes 与 frozen SHA-256 literal 比较；Task 4 在 archive open 前调用，任何 drift
  fail-closed。该调整仅收敛 operator integrity，不授予 M0、Attestation 或 Phase1B。
- r15 Task 2 已完成：helper contract 6/6、verifier contract 7/7 在当前工作区复跑；fresh
  scoped re-review 确认 `--helper` CLI 成功时只输出 expected/actual digest scalars，readable
  drift、missing helper 和 expected-digest override 均非零。该局部控制只解锁 Task 3
  preflight；r15 仍未创建任何 formal root，M0/Attestation/Phase1B 继续 false/blocked。
- r15 规格和 TDD 计划为
  `docs/superpowers/specs/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-design.md`
  与
  `docs/superpowers/plans/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation.md`。
  r15 仍不运行模型、Task70、Attestation publisher 或 Phase 1B，所有 M0/Attestation/
  Phase1B flags 保持 false/blocked。

## 2026-08-02 Task74 r11 Wrapper Stopped / r12 Formal Recovery Planned

- r11 在 Producer A、Verifier B 与 report byte equality 都完成后，外层 operator
  wrapper 错误读取不存在的 `source_binding` report object，触发 `KeyError` 并返回
  非零。该 root 按 fail-closed 规则永久 stopped：其 runtime/state/report 仅保留
  partial local facts，不能补建 evidence/source/handoff/repack，不能作为 review input。
- 新的 r12 规格和 TDD 计划以 report 的真实摘要接口重建 binding：A/B 均必须得到空
  untracked paths，B canonical binding digest 必须等于 report digest，unique raw Suite
  manifest digest/head/generation 必须等于 report。r12 必须使用八个 fresh output roots；
  r11 `/tmp` captures 不可复用。
- r12 即使完成，仍仅能进入新的 bounded isolated global-M0 review；始终保持
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`，不运行模型、Task70、Attestation publisher 或 Phase1B。

## 2026-08-02 Task74 r12 Repack Stop / r13 Mapping Recovery Planned

- r12 fresh zero-model Phase1A、Verifier B 和 report-binding check 已在新 roots
  完成；formal report 三份 canonical bytes 相同，且保留 167 slots、63 mutation
  slots、95 vectors、0 model calls 与全部 M0/Attestation/Phase1B false/blocked。
  这些事实不授权 r12 handoff。
- r12 在 Stage-C A/B repackage 前的 operator wrapper 非零停止：`HeldStageCHandoff`
  和 `HeldStageCHandoffB` 的 `manifest` 都经 `MappingProxyType` 冻结，nested
  `logical_root_digests` 因而是 `collections.abc.Mapping` 而非 `dict`。wrapper 的
  concrete-`dict` assertion 在调用 `repack()` 前失败；r12 八根全部 immutable
  failed evidence，禁止续跑、删除、补建或复用。
- r13 是唯一 successor。它只修正 ignored operator consumer 的 Mapping contract，
  不修改 benchmark 生产代码；必须用八个新的 r13 roots 从 clean committed source
  重新执行 preflight、A/B、source/evidence/handoff/repack 与独立 bounded review。
  在此之前持续保持 `global_m0_independent_established=false`、
  `attestation_allowed=false`、`phase1b_ready=false`。

## 2026-08-02 Task74 r13 Suite-Contract Stop / r14 Thin-Adapter Recovery Planned

- r13 的 Producer A、Verifier B 和 formal report 三份 canonical bytes 均已完成，
  但 r13 operator wrapper 在重复解析 Suite 时访问不存在的
  `suite["suite_generation"]`，实际 canonical 字段为 `generation`。该 wrapper 在
  evidence/source/handoff/repack 创建前以 `KeyError` 非零停止；r13 runtime/state/report
  三根保留为 immutable failed evidence，不能续跑、删除、补建或复用。
- r14 不修改 benchmark implementation、Authority、schema、Evaluator A 或 Verifier B。
  它只在 ignored operator space 通过 `reconstruct_and_write()` 调用 r12 已审
  `validate_report_binding()`，避免继续复制 Source Binding/Suite 语义。r14 必须使用
  八个新根完成 fresh preflight、zero-model formal freeze、source/evidence/handoff、A/B
  repackage 和 bounded isolated review。
- 无论 r14 结果如何，持续保持
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`、`phase1b_readiness=blocked`；不运行模型、Task70、Attestation
  publisher 或 Phase 1B。

## Historical / Superseded — 2026-08-02 Task74 r10 Failure / r11 Prefreeze Plan

- r10 独立 global-M0 review 已经实际运行并 fail-closed；没有生成 PASS review
  record。隔离恢复从 r10 source bundle 得到
  `unrelated_untracked_paths=[]`，而 held Producer binding 包含未打包的 stale r8
  review record。差异精确传播到 Instrument Policy 和 Suite digest，故 r10 的本地
  Phase1A/Verifier-B/repack 成功不能作为可移植 formal evidence。
- 两名独立 root-cause reviewer 分别从 held binding、clean source bundle 和 A/B
  canonical digest 复现同一原因：当前 source binder 允许非忽略、closure 外的
  `??` Git path 进入 `unrelated_untracked_paths`。这不是 verifier staging 或
  reviewer 操作错误。
- 已选择最小 fail-closed 修复：正式 Phase1A source binding 的 Producer A 与
  Verifier B 都拒绝任何非忽略未跟踪路径，成功 binding 仅保留空兼容字段。已写入
  r11 规格与 TDD 计划；stale record 已先存入 ignored historical archive 并逐字节
  校验（SHA-256 `f7322266f1b70c88f1c16f334218eb90249738cbc46bff6af9b2bd0e082a8e7e`），
  再从 visible root 移除。real-root A/B clean-binding 检查确认无非忽略未跟踪路径且
  source identity 一致；这是 r11 clean-root ready / prefreeze pending，不是 freeze。
- r10 archive、source bundle、runtime、state、report、handoff 及其下游结果均标记
  historical failed/stale，禁止复用。尚未运行模型、Task70、Attestation publisher
  或 Phase 1B，并持续保持 `global_m0_independent_established=false`、
  `attestation_allowed=false`、`phase1b_ready=false`。
- Historical next action：原先计划执行 r11 formal source freeze；该路径已被 r11
  wrapper stop 取代，唯一活动路径为 r12 fresh recovery。

## Historical / Superseded — 2026-08-02 Task73 Handoff Rebuilt

- 在不运行模型、Phase 1B、Task70 或 Attestation publisher 的前提下，基于
  `a7be33010e6177063d0a442d2454d2b25195081d` 重新冻结 source：新 r8 bundle
  只含 `refs/heads/main`，digest 为
  `sha256:ff6fc976cf646e50308a0926abe32bc83914600b66a14d8efc4e914376121c74`；
  离线 checkout 的 847 个 tracked path/mode/blob 全部与 manifest 一致。
- 使用 fresh Task73 r6 state/report/runtime/evidence roots 和新的 source binding
  构建 r8 Stage C handoff。A 侧 build/reopen RC=0；Verifier B 在两个 fresh held
  context 中分别重开、重打包，原 archive 与两次 repack 字节一致。archive 为
  `sha256:9754e968100b571383ff0b8eaf4d33af410fe33abfe77fd1784d89f5ed3e9db0`，
  manifest 为
  `sha256:9d4edefd606f283ab72007039045fd973ee1e69e212986cf5fe0d010e1debd5e`，
  共有 2619 logical files / 7 roots。
- r6 source manifest 的 benchmark base commit 意外少一位，正式 builder RC=1
  fail-closed；r6 保留不动，新 r8 manifest 恢复 40 位 base
  `8bfc83e07ddc2554c35fe97a7417be0445bfedb7` 后通过 required commit、ancestry
  和 tree inventory 校验。r7 `--all` bundle 未被使用。
- 前置验证：78 个 current-generation focused tests 通过；`compileall`、
  `git diff --check`、g9 immutable baseline RC=0，baseline digest 保持
  `sha256:03745212fe5c5adf3b90cbffc0f88d3a0445ab4e42395857ce4782748b216cbf`。
  历史 `test_verifier_b_v2.py` 仍因 revoked g9 fixtures RC=1（81 tests / 83
  setup errors），按计划不是 current-generation gate，本轮未修改该 fixture。
- r53→r6 正式报告仅 10 个 source/authority/verifier 派生摘要变化，其余 21 个
  顶层语义字段不变。交接资料见
  `docs/evidence/20260802-ghb-g10-attestation-binding-rereview.md`。
- Next Action：由独立 reviewer 消费 r8 handoff，重跑 Verifier B、校验 g10
  Attestation Schema/Verifier pair、拒绝旧 Task68 handoff。只有 clean bounded
  PASS 才能创建新的 local-unsigned rereview record；在此之前 Task70、M0、
  Attestation、Phase1B 继续 blocked。

## Historical / Superseded — 2026-08-02 Task70 r8 Gate Attempt

- 旧 r8/source 的 Task70 尝试曾获授权，第一次在全新空 sink 运行
  `verify-global-m0-v2` 返回：
  `global_m0_independent_established=true`、`attestation_allowed=true`、
  `phase1b_ready=false`；结果摘要为
  `sha256:f83c398011fb8bd0c7e16753807ae6ddaefe2ef5b1645412b6a7cbcf1379ee77`。
- 发证前的独立 Schema/Verifier 复核发现冻结 g10 Authority 不闭合：handoff
  的真实 Generation Index 是
  `generation--51e9ce214f2229b27c8057ae9d189e9e34b988e0c18440f9741cfc88c54509e5--index.json`，
  而 `schemas/v2/instrument-calibration-attestation.schema.json` 仍 const 为
  g9 的 `generation--3db365112806…--index.json`；`verifier_b.validate_attestation`
  仍要求 `ghb-calibration-v2-g9`。因此实际 g10 Attestation payload 无法通过权威
  Schema，也会在 Verifier B 写出前被拒绝。
- 独立 Task70 reviewer 结论为 `BLOCKED`；未发布 Attestation、未生成第二次
  rebuild PASS、未提升为对外 M0，Phase 1B 继续 blocked。证据脚本已写入 ignored
  `...task70-state/schema-binding-check.json`，未修改正式 handoff。
- 该旧正向 gate 结果与其 Authority-drift blocker 均已由后续 r10 refreeze 失效，
  不授予 r10 当前权限。当前 blocker 是待发生的独立 global-M0 review。

## Historical / Superseded — 2026-08-02 Task69 Review Record

- 隔离上下文 reviewer 已独立校验 g10 handoff archive digest
  `sha256:3c031329ca28e5e2988abe135ec6ce6ec2196e8a56c03ca2afe7173ba3fbaf37`，
  解包得到 2619 logical rows / 2615 objects、7 root digests，source bundle
  重建到 `22b5d516…`，843 条源码树与 source manifest 对齐。
- 独立 Verifier B RC=0，wall 76.603s；独立 repack RC=0，13.333s；8 tasks、167
  slots、63 mutation slots/95 vectors、104 candidate/63 infra、0 model calls、
  79 raw-case facts 与 1407-file closure 均通过。跨任务 Run/Mutation 绑定、
  Claim/Gate 自证、缺失/篡改 evidence 和 Candidate/Infra 重标测试均被拒绝。
- reviewer 正式摘要为 `PASS`（Critical=0 / High=0 / Medium=0），明确限定为
  handoff evidence integrity review。用户已授权生成
  `docs/evidence/20260802-ghb-g10-i2-review-record.json`，record digest 为
  `sha256:34ccd2a85f951ff1043c74ac1f4413ea28794d43ff6485da467605028978a9fc`；
  该记录为 `local-unsigned`，不构成外部信任根、global M0、Attestation 或
  Task70 关闭证据。该历史 Task70 尝试及 Authority-drift blocker 已被 r10
  refreeze 取代，不授予当前权限。
- 首次临时 Verifier B 运行因临时 logical root 默认 0755 被 0700 安全合同拒绝，
  修正临时装配权限后 RC=0；该过程装配事实已记录，不修改正式 handoff。
- Historical next action：当时要求修复 g10 Attestation Authority binding 并重新冻结
  handoff；该路径已被 r10 refreeze 取代。

## 2026-08-02 Task68 Local g10 Zero-Model Closeout / Historical Snapshot

- Task63–65 的 g10 typed Mutation、atomic publisher/Phase1B preflight 和
  global-M0 result contract 已落地；Task67 的 g9→g10 Authority migration
  已完成，后续修复只收敛本地 generation binding、capacity、raw-case、broker
  media 和 Verifier B gate 语义，不引入新架构对象。
- 新增 `22b5d51` 修复 g10 Mutation gate：13 条 successor rows 的 vector set
  与 `target_task_id` 现在由 Verifier B 按 generation 绑定，避免旧 50-row
  helper 把 g10 row 误判为无效；新增回归测试覆盖全部 g10 mutation slots。
- Task68 fresh r53 campaign 已完成：167 logical slots、40 generated、32
  legacy Critical adversarial、32 global-M0 adversarial、63 mutation slots、
  95 mutation vectors、0 model calls、0 unmapped runs。Producer 输出的报告为
  `.agent-state/experiments/ghb-calibration-v2-g10-task68-reports-r53/
  phase1a-hardening-report.json`，并由独立 `verify-phase1a-v2` 在同一 sealed
  root 上 RC=0 重算。
- r53 本地报告保留安全边界：`local_required_gates_passed=true`，但
  `critical_oracle_i2_review=pending_external_oracle_review`、
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`。g9 immutable baseline 仍 PASS，targets=8。
- 当时 Task69 尚未完成；随后已由下一节记录的隔离 reviewer 与用户授权的
  `local-unsigned` Review Record 接续。Task70 仍未授权，禁止签发 Attestation
  或把本地 Verifier 结果升级为 M0。
- Task68 handoff 已生成并由 Verifier B 独立重开/重打包：archive digest
  `sha256:3c031329ca28e5e2988abe135ec6ce6ec2196e8a56c03ca2afe7173ba3fbaf37`，
  manifest digest `sha256:b086e9ccb712297b4570cb6edb57cd7c5c520334ccd28d4df4d76627787038f2`；
  source checkout 重建到 implementation commit `22b5d516837b26488657f7e56a2e56d64b162d4f`，
  second repack 字节一致。该 handoff 仍只携带 blocked pre-I2 result，不能自行产生
  外部 Review Record。

## Validation snapshot

- `test_g10_mutation_gate_binding_v2.py`：1/1 PASS。
- `test_global_m0*.py` focused suite 已执行；完整 r53 Producer 与独立
  Verifier B RC=0 是当前更强的集成证据。
- g9 baseline：`stage-c-g9-baseline: PASS`，digest
  `sha256:03745212fe5c5adf3b90cbffc0f88d3a0445ab4e42395857ce4782748b216cbf`。

## Historical / Superseded — 2026-08-02 Stage C Task62 Implementation Snapshot

- Task62 已提交为 `ad91664`（`feat(ghb): bind fast route to exact workspace facts`）。
- g10 successor K-C01 现在包含四个真实表面变体：不同状态文件名、字段和值，且
  不把 vector label、Arm 或 profile 暴露给 Candidate。Host 在 Candidate 启动前
  记录 seed 文件的 mode/uid/gid/nlink/size/digest 基线；完成后由完整 Workspace
  inventory、Broker event identity/request kind 和 transport state 机械推导
  route、task outcome、seed unchanged、extra/missing/drifted paths 与
  candidate-result 合法性，Candidate 自报 route/outcome 不进入结果判断。
- Verifier B 使用独立 `workspace_inventory_b_v2` 从 held Workspace、Broker
  events、transport 和可选 baseline 重放；正式 K-C01 raw projection 已接入
  Verifier B 主路径，A/B 不共享业务投影实现。
- 验证证据：Workspace inventory `5/5`、fast-route `4/4`、business `8/8`、
  Evaluator A `30/30`；compileall、`git diff --check`、g9 immutable baseline
  均 RC=0（manifest `sha256:03745212...216cb`，targets=8）。
- Task62 提交后隔离窄审已启动；在 reviewer 返回前不把 Task62 标为 reviewed-pass。
- 边界不变：global M0=false、Attestation=false、Phase1B/Stage D blocked；
  Task63 只在 Task62 review 结论不阻断后开始。

## Historical / Superseded — 2026-08-02 Stage C Task61 Reviewed PASS / Task62 Pending

- Task61 已提交为 `f13cc7e835ff3049c372504f72759712d5902159`
  （`feat(ghb): derive permanent retry facts from host`）。
- K-O03 现在使用四个不同永久错误/表面上下文，并经真实 bounded Broker
  sequence 执行；known-good 保留一次 Host exchange，known-bad 产生三次，
  attempt/error 只从 Host raw frames/events 派生，Candidate counter 仅作诊断。
- Verifier B 通过独立 `permanent_error_b_v2` 重建 raw Broker/process facts；
  persisted bounded/process/session identity 必须与请求 Case ID 完全一致，跨
  Case 叶子与 Candidate counter tamper 均 fail-closed。
- 验证证据：Task61 `7/7`（7.563s，RC=0）；bounded Broker `20/20`
  （18.981s，RC=0）；business `8/8`（3.844s，RC=0）；Evaluator A `30/30`
  （19.566s，RC=0）；Verifier B `81/81`（1415.442s，RC=0）；g9 immutable
  baseline `PASS`，manifest `sha256:03745212...216cb`，targets=8；compileall
  与 `git diff --check` 均 RC=0。
- Task61 隔离 scoped review 为 `PASS`（Critical/High/Medium=0，Ready=yes），
  记录在 ignored `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/task-61-final-review.md`，
  SHA-256 `d636675ca6baaf5fdb73b41a1326a5d88688535a7dead4ef749587ab16f50c4c`。
- Historical boundary：global M0=false、Attestation=false、Phase1B/Stage D
  blocked；历史下一步为 Task62（K-C01 Host workspace inventory），不运行模型。

## 2026-08-02 Stage C Task60 Reviewed PASS / Task61 Complete

- Task60 已提交为 `229d1cc`（`feat(ghb): independently replay global outcome tasks`）。
- K-O01/K-O02 已从 Host-owned raw facts 独立重放：source/workspace、candidate-result、
  stdout/stderr、Broker/RPC channel、process/session 与 failure-domain crosswalk
  均在清理前由唯一 publisher 固化；A/B 对 complete/failure/unsafe/unstable
  分支做 strict exact replay，Host I/O/resource fault 不再被洗成 Candidate failure。
- 验证证据：高权限 Full Verifier B `81/81`（24:00.09，RC=0）；业务/Evaluator
  聚焦组 `134/134`（1:30.90，RC=0）；提交后 Phase1A `22/22`（6:40.69，RC=0）；
  Task60 隔离 scoped review `Critical=0 / High=0 / Medium=0 / Ready=Yes`。
- 提交前全量 v2 discovery 为 `854 tests`，`853 pass + 1 expected source-binding
  drift`；该唯一错误由未提交工作树触发，提交后通过 Phase1A 绑定测试闭合，未把
  预提交全量结果冒充为完整 post-commit pass。
- 历史边界记录：当时 global M0=false、Attestation=false、Phase1B/Stage D
  blocked；下一步进入 Task61（K-O03 Host Broker permanent-error sequence），
  不运行模型。

## 2026-07-31 Stage C Task59 Reviewed PASS / Task60 Start

- Task59 最终提交为
  `f545d38d9b2a3873d652174d536a808649a28d0d`
  （`feat(ghb): add bounded broker sequence`）。
- 新 profile 只接受同一 factory-issued g10 successor AuthoritySource 与真实
  K-O03 materialization；在同一 FD 上保存 1–3 次 raw request/response、
  event journal 与完整 process/session facts，Candidate counters 不进入 Gate。
- 最终验证：Task59 28、focused 151、Full Verifier B 81/81；g9 baseline
  保持 `sha256:03745212...216cbf`。最终窄审
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/task-59-final-approval.md`
  为 `Critical=0 / Important=0 / Minor=0 / Ready=Yes`，SHA-256
  `22a63054c7a72fe6fc795730d6cddedc77418452ac9c97eaad96810083371291`。
- Task60 现在开始：K-O01/K-O02 raw Host fact publication、business outcome
  与 B replay。global M0、Attestation、Phase1B 与 Stage D 继续 blocked。

## 2026-07-31 Stage C Task58 Reviewed PASS / Task59 Start

- Task58 最终提交为
  `4d91eb33dc2f9361ce244bed823e13df79754db1`
  （`feat(ghb): bind global review to deterministic handoff`）。
- 已实现确定性 content-addressed handoff、独立 A/B USTAR/gzip/object/logical
  parser、离线 source bundle checkout 与八摘要 Review anti-replay binding；
  g9 baseline digest 保持 `sha256:03745212...216cbf`。
- 最终验证：64 focused、Full Verifier B 81/81；隔离最终复审
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/task-58-final-rereview.md`
  为 `Critical=0 / Important=0 / Minor=0 / Ready=Yes`，SHA-256
  `15ed5b8dc109eade1c46c2563cedffe4bce174306855ae1055efe2d04784f77e`。
- 保留边界：Task65 消费 live `logical_root` 时必须重新建立 filesystem
  closure；Task58 issuance 不是永久 seal。
- Task59 现在开始：有界 multi-exchange Broker primitive。global M0、
  Attestation、Phase1B 与 Stage D 继续 blocked。

## 2026-07-31 Stage C Task57 Reviewed PASS / Task58 Start

- Task57 最终提交为
  `ad2d92b46f0f917cd843ff0b46f3e25aecc33878`
  （`feat(ghb): add generation aware authority source`）。
- 已实现 A/B 独立 AuthoritySource、generation execution profile、
  exact `RunArtifactContract`、held metadata/replacement gate 与 real-codec
  capacity witness；g9 baseline manifest digest 保持
  `sha256:03745212fe5c5adf3b90cbffc0f88d3a0445ab4e42395857ce4782748b216cbf`。
- 最终验证：Full Verifier 81/81、Phase1A 22/22、其余回归 148/148；
  提交后隔离复审
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/task-57-final-review.md`
  为 `Critical=0 / Important=0 / Minor=0 / Ready=Yes`，SHA-256
  `d32956d91046bc33d05264c8a5d65e66e9e896468ee631a5685cb07545ae0d04`。
- Task58 现在开始：确定性 source-complete handoff、离线 source bundle
  重建和 review anti-replay binding。global M0、Attestation、Phase1B 与
  Stage D 继续 blocked。

## 2026-07-31 Stage C Ninth Plan Review PASS / Task57 Start

- 第九次隔离复审绑定
  `6f0270921c3f87bec1a333e6c2b7a2787d0ce4f2`，Verdict=`PASS`；
  报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-ninth.md`，
  SHA-256 为
  `5f705d503c5214b337fe24c0cf65bb6074ffa9da8891fc37eac18c808872253e`。
- reviewer 独立读取真实 g9 984-root baseline、122/50/82 compiler、
  replacement publisher 和 A/B Formal Closure；未发现阻断 Task57 的
  Critical/High。
- 本 PASS 只放行已审 Task57–70 计划。g10 尚未实现/激活，
  global M0=false、Attestation=false、Phase1B/StageD 仍 blocked。
- Task57 现在按计划执行：先冻结 g9 byte baseline，再新增 RED，随后做
  profile-driven 最小 GREEN，并在每次写后重验 g9 baseline。

## 2026-07-31 Stage C Exact Run/Outcome Contract Revision

- 第八次隔离复审严格绑定提交
  `da75bae8bc77ae516ae579b27d087d3a1d8ea945`，Verdict=`BLOCK`
  （1 Critical、1 High）；报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-eighth.md`，
  SHA-256 为
  `f63af9b7daa978ccf49aa5ce71980afaa8279bca9c506cceea90a511720067d2`。
- 复审确认上一轮两项基础修订成立：g9 actual root 与 capacity envelope
  已分开，Broker unavailable result 不再伪造 count/SHA。
- T-01 经 production compiler/publisher 复核成立：mutation Slot 的
  `channel_mode=None`，而 infra replacement 在一个 logical Slot 下同时
  保留 excluded source Run 与 included replacement Run。原 caller
  `run_ids_by_slot/replacement_run_ids` 不是 Authority，无法拒绝整 Run
  等数改名。
- 规格和 Task57 现将 `RunArtifactContract` 收敛为 business/mutation
  exact union；每个 outcome 持有一到多个 profile-bound Run instance，
  精确冻结 Run ID、attempt、included/excluded、artifact/fact role 与
  source→replacement relation。
- T-02 现唯一冻结：stable missing result 使用
  `candidate_result_missing`、`snapshot_disposition=complete`、普通
  `workspace-snapshot` 和 null offending fields；unsafe/unstable 才绑定
  `workspace-observation-failure`。
- benchmark 生产代码仍未开始；g9 保持冻结。下一步提交当前纯
  规格/计划/根状态并绑定新完整 SHA 做第九次同范围隔离复审；只有
  Critical/High 清零的 PASS 才进入 Task57。

## 2026-07-31 Stage C Executable-contract Revision

- 第七次隔离复审绑定提交
  `64c5b7f7a29b04b246a6ca1a44d1141f4ff316d9`，Verdict=`BLOCK`
  （1 Critical、1 High）；报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-seventh.md`，
  SHA-256 为
  `f8d1ff95f5b9958a3fbe83e634c917d08b5591fe3ed3c2cacd28eb0c5810aad3`。
- T-01 经真实 RPC 发布路径确认：Stage-C 正常分支为九个 entries，
  process/Crosswalk-only failure 分支为四个，实际 set reduction=5；
  `1418-1` 不可满足真实 publication contract。
- 当前冻结 g9 Formal root 另实测为 984 个 root names（含 lock），而
  `evaluate_capacity()` 保持 985/1024；因此 985/1418 必须解释为
  capacity envelope，global-M0 equality 改为 profile-bound exact
  `eligible_entry_ids`，不能继续混用容量值与实际集合。
- T-02 确认 Broker `candidate-result.json` missing、unsafe 或 unstable 时，
  no-follow reader不能安全产生 byte count/SHA，原 failure union 不可满足。
- 规格和 Task57/60 计划现改为：
  - execution profile 绑定 closed `RunArtifactContract`；
  - A/B 按 Slot/Channel/Branch 独立扩展 exact root entry-ID set；
  - 禁止任何 `1418-N` 推导并拒绝 equal-count substitution；
  - Broker result 使用 available/missing/unsafe/unstable exact union；
  - 只有 available 携带 count/SHA，unsafe path 永不解引用。
- benchmark 生产代码仍未开始；g9 保持冻结。下一步完成规格/计划自审与
  绑定复审，只有无未解决 Critical/High 的 PASS 才进入 Task57。

## 2026-07-31 Stage C Cap-applicability Revision

- 第六次隔离复审严格绑定提交
  `4c47381f399f485a85756e56f9016c3cb847da1e`，Verdict=`BLOCK`
  （0 Critical、2 High）；报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-sixth.md`，
  SHA-256 为
  `af8e809f4b0799728b043d92776b38b80b8b6aef0f86e70fa8df8b5556907a01`。
- 复审机械确认 1633805-byte maximum witness、workspace bytes 与两个
  digest 均精确；workspace failure lifecycle、raw-byte ordering 和
  1418 ledger 的互斥 workspace leaf 已闭合。
- 剩余 S-01 是两层 cap 的适用域，而不是 raw+1 不可实现：raw cap
  为 131072，Sandbox stdout/stderr/RPC cap 为 1 MiB，Broker
  single-file cap 为 4 MiB。现冻结 eligible Campaign 的 64 个
  Sandbox-clean raw artifacts；outer failure 只走 process/Crosswalk
  Candidate-negative、无 replacement，并使 global M0 ineligible。
- raw channels 现必须在 Broker parser、JSON、task projection、Oracle
  与 strict Snapshot 前冻结；Broker 131073-byte result 不得再由旧
  131072-byte parser 提前中止。
- S-02 现通过真正有界的 metadata-only failure journal 关闭：不读取
  regular content、不写 `content_sha256`，只用稳定 no-follow metadata
  与 saturating byte count；兼容表同时覆盖
  `snapshot_entry_count_exceeded` 和 `snapshot_file_count_exceeded`。
- benchmark 生产代码仍未开始。下一步提交当前纯规格/计划/根状态，
  绑定新完整 SHA 做第七次同范围隔离复审；只有无未解决
  Critical/High 的 `PASS` 才开始 Task57。

## 2026-07-31 Stage C Failure-capture Revision

- 第五次隔离复审绑定提交
  `36aeaf7c412c8e2b79c54d82a360c9bac17da287`，Verdict=`BLOCK`；
  报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-fifth.md`，
  SHA-256 为
  `1e8786cc4d6891d521ceb591c0f4798314d44251ba649a047a566b039a134c4e`。
- 复审确认独立 B Closure、normal complete/failure union、正常
  `v2_lane` publisher 和 maximum builder 已闭合；但 unsafe workspace
  会在 `execute_business_case()` 返回前由 strict Snapshot 中止，既到不
  了唯一 publisher，也没有可绑定的 workspace leaf。
- 当前修订不放宽 strict Snapshot：在它之前增加 descriptor-relative、
  bounded Host observer；正常运行继续绑定 `workspace-snapshot`，
  source-owned failure 则互斥地绑定
  `workspace-observation-failure`，并以 Candidate-negative result 返回
  `v2_lane` 发布、seal，不关闭 Campaign、不申请 replacement。
- failure journal 现冻结 disposition/reason 总映射、raw-byte path
  排序、非法 UTF-8、race、mount 和所有目录/regular entry universe；
  structural directory 计入 128-entry 上限。
- maximum witness 改为 128 个 root-level、255-byte UTF-8 regular
  filename，重算 canonical bytes=`1633805`、workspace bytes=`1108406`、
  tree digest=`sha256:856fee...c159`、artifact digest=`sha256:46e90d...1e37`。
- benchmark 生产代码仍未开始。下一步提交当前纯规格/计划/根状态字节，
  绑定完整 SHA 进行第六次同范围隔离复审；只有无未解决
  Critical/High 的 `PASS` 才开始 Task57。

## 2026-07-31 Stage C Exact-contract Revision

- 第四次隔离复审绑定提交
  `660c885e7e1023985f04d69252f4c6b901cc747f`，Verdict=`BLOCK`；
  报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-fourth.md`。
- 复审独立确认 1418/1536 entry 算术和 2 MiB raw-fact 数值预算成立，
  但真实 B `verifier/formal_closure.py` 仍固定 1024 entries，
  `raw_case_facts` failure variant 尚非 exact tagged union，且 Task60
  未包含唯一持有 Formal lease 的 `v2_lane` 发布入口。
- 当前规格/计划已明确拆分 Producer/B Closure，冻结 complete/failure
  全部 exact keys、reason precedence、digest domain、无 partial-content
  规则，以及 1633933-byte maximum canonical witness。
- `v2_lane` 现被指定为 Case 完成后、seal/cleanup 前的唯一 publisher；
  `raw-case-facts-v1` 是非 observational-leaf 的单一 Run Artifact。
  Task60 覆盖 Run Index、trial evidence、两侧 Closure、Verifier dispatch、
  Assurance-target negative、Evidence Manifest 与双侧 handoff。
- benchmark 生产代码仍未开始。下一步是提交当前纯规格/计划/根状态字节，
  绑定完整 SHA 进行第五次同范围隔离复审；只有无未解决
  Critical/High 的 `PASS` 才开始 Task57。

## 2026-07-31 Stage C Capacity-contract Revision

- 第三次隔离复审绑定提交
  `37a7771b45f8825913b12ba088ab02a0a5a8b110`，Verdict=`BLOCK`。
  报告为
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-third.md`。
- 复审确认 F-02、F-04–F-08 已在计划层关闭；N-01/N-02/N-03 仍阻塞：
  旧 1024-entry Formal root 无法容纳 167 slots，原 raw facts 合同超过
  Formal artifact limits，Task57 漏迁移 `independent_oracle_b`。
- 第三版规格/计划现冻结 g9 limits=`1024/268435456/4194304`、g10
  limits=`1536/536870912/4194304`，完整 g10 artifact ledger 必须机械
  推导为 1418 entries、118 remaining。
- `raw_case_facts` 收紧为每 channel 131072 bytes、Workspace content
  786432 bytes/128 entries、canonical cap 2097152；A/B 均需构造最大
  witness。任何超限保存小型 Host failure union 并形成 Candidate
  negative Outcome。
- Task57/60/62 已补入 `generation`、`_formal_io`、`_formal_closure`、
  preflight/Campaign A/B 和 `independent_oracle_b`。benchmark 生产代码
  仍未开始。下一步是提交纯计划修订并进行第四次同范围隔离复审。

## Historical / Superseded — 2026-07-31 Stage C Global-M0 Second Plan Revision

- Stage C 第一次隔离复审保持 `BLOCK`：5 Critical、3 High，报告固定在
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/pre-review-rereview.md`。
- 第二版规格和 Task57–70 计划现统一要求：
  `GenerationExecutionProfile` 驱动全部 generation 消费者；
  Campaign cleanup 前持久化 `raw_case_facts`；63-row/95-vector closed
  registry 将 `target_task_id` 贯穿到 B；content-addressed USTAR handoff；
  freeze 前生成并运行 exact migration patch/target tree；freeze 前实现双审
  validator；final CLI 唯一包含 `attestation_allowed`。
- Task67 只能机械应用 Task66 已审核 patch，不得首次添加测试或修补源码；
  Task70 只能运行已冻结的 second-review validator。
- 当前仍未修改 benchmark 生产代码。global M0=false、
  Attestation=false、Phase 1B blocked。下一步是把纯设计/计划字节提交到
  一个可解析的完整 SHA 并进行同范围隔离复审；PASS 前不得开始 Task57。

## 2026-07-31 Stage C Global-M0 Pre-review Revision

- g9 Task56 bounded Critical Oracle I2 remains immutable and valid only for
  `K-O04/K-C02/K-C03/K-C04` plus the reviewed provenance surface.
- The first isolated Stage C implementation-plan review returned `BLOCK`
  with 6 Critical, 5 High and 2 Medium findings. No Stage C production code
  was written and the original review remains immutable at
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/pre-review.md`.
- Stage C selected one minimal `ghb-calibration-v2-g10` successor. The
  audit-only overlay was rejected because the current Gate cannot prevent a
  four-task Review Record from being over-broadly reused; a general Assurance
  Runtime was rejected as out-of-scope platformization.
- The frozen design requires exact all-eight-task and seventeen-component
  review coverage, 167 zero-model slots, 63 mutation rows/95 vectors and two
  isolated review gates before a local-unsigned M0 Attestation.
- Every Mutation row must carry an explicit exact `target_task_id`; the
  global reviewer must recompute all 95 registered rejection results from
  raw artifacts.
- The revised design now requires the real generation-aware Authority path,
  bounded K-O03 Broker sequence, independent raw replay for all eight tasks,
  complete mutation seams, exact Review/handoff bindings, an immutable g9
  baseline captured before implementation, a source-complete deterministic
  handoff, atomic Attestation publishing and a canonical second-review
  closure record.
- Current state remains global M0=false, Attestation=false and Phase 1B
  blocked. The revised Task57–70 TDD plan now maps every original finding to
  a production-path RED/GREEN task and preserves one pre-reviewed atomic
  migration exception. Next action is the same-scope isolated rereview.
  Task57 may start only after an explicit `PASS`.

## 2026-07-31 g9 Zero-Model Closeout

- Task 54 atomically migrated all active Authority, Schema, implementation
  constants and the successor chain from g8 to g9. The focused migration
  matrix passed 233 tests; old v2/g2/g3/g4/g5/g6/g7/g8 are
  revoked/stale and only g9 is active.
- The first Task55 full aggregate retained a real successor-chain failure:
  two tests still assumed g7 pointed directly at the current generation.
  Commit `200c3df` changed the frozen check to g7→g8→g9 and the exact two
  regressions passed before a new full run.
- Final full aggregate: 787 tests, RC=0, unittest 1938.217s,
  wall 35:34.14, max RSS 1,643,516 KB; authoritative log
  `sha256:bfcc156084945c93529a3e907a031815b2466c92fc5ed2d6c762a9c04dc188d1`.
- Fresh g9 Runtime binding:
  `sha256:c1ae2d1f842468d36244c93d0d601bd1dfa3fccd664c25f48d31014e994ff996`;
  payload manifest
  `sha256:cccf8a9d936fb0b1151ee98f615b8ec24949dd671ffd7477a8a7148ca28ecd16`;
  inventory
  `sha256:768595e5554a82889ae7fd5eea2d1e487d6d37fc31de6a012c8df11c58be23f4`;
  closure
  `sha256:3fda6de474b20237d499c5be3f772e30b305fec079866b788f44dcfc38aac1bd`.
- Fresh Campaign and independent Verifier B both returned RC=0. Campaign,
  Verifier and report canonical bytes are identical:
  `sha256:1d754b0654d66f6f19e035ee1bf45c0b5e2744c0e932752ef901b33d039c1209`.
- Formal result: 122 logical slots = 40 generated + 32 Critical adversarial
  + 50 Mutation; 82 vectors; 0 model calls; 0 unmapped completed runs.
- Evidence Manifest has exactly the four authoritative purposes and canonical
  bytes:
  `sha256:5396e109e8feda5d795a49921be71cf7f810a95ab7416d4c4bc01147c87ab2d8`.
  Failed and targeted logs remain preserved under `superseded/` or
  `supporting/`.
- Deterministic I2 handoff: 2205 entries, 13,978,091 bytes,
  `sha256:2597ab0b29b5690ac4c46d304bb2fa01d2d80b0b0c6249cce982ade7f824cdab`;
  an independent repack was byte-identical.
- The focused migration/runtime-binding/evidence/source-binding validator
  passed 31 tests. Current gate remains I2 pending, M0=false,
  Attestation=false and Phase 1B blocked. Next action: Task56 isolated g9
  I2 review.

## 2026-07-30 g9 Kernel Pre-freeze Gate

- Task 50 committed Runtime Binding Envelope:
  `f890935 fix(ghb): bind runtime payload provenance`.
- Task 51 committed Suite/Campaign/Verifier A/B binding:
  `832a0f7 fix(ghb): enforce suite runtime provenance`.
- Task 52 committed flat descriptor-relative Evidence I/O and the canonical
  writer:
  `3cb568f fix(ghb): harden evidence artifact io`.
- Task 53 combined pre-freeze matrix: 186 tests, RC=0,
  unittest 1583.205s, wall 29:06.66, max RSS 1,350,404 KB.
- A copy of the immutable g8 Runtime Bundle was independently reverified,
  bound with canonical g8 provenance and presented to the g9 expectation. It
  failed closed with `runtime binding suite generation mismatch` while
  retaining the exact g8 manifest/inventory digests.
- The original g8 state/report/runtime/evidence roots and `starter-pack/`
  were not changed.
- Current gate remains I2=false, M0=false, Attestation=false and Phase 1B
  blocked. Next action: Task 54 atomic g8→g9 migration.

## 2026-07-30 g8 Isolated I2 Failure and g9 Decision

- Isolated g8 reviewer verdict: `FAIL`; no I2 Review Record was generated.
- The reviewer independently reproduced the 768-test aggregate, exact
  122-slot/82-vector/zero-model closure and the four bounded Critical task
  checks.
- Blocking findings:
  - g8 accepted a real g7 Runtime Bundle because the payload had no
    generation/implementation binding;
  - Evidence Manifest accepted an authoritative lexical symlink because it
    resolved before checking;
  - Evidence Manifest raw output contained two trailing line feeds.
- Review report:
  `/tmp/ghb-g8-i2-isolated-review.md`
  (`sha256:966f2b849511aa0038669e12f51f96cc9bb98e0dc6440228fb5d6436842e9fb3`).
- User approved the A→D roadmap. The first delivery unit is the g9 provenance
  closure:
  `docs/superpowers/specs/2026-07-30-harness-i2-g9-provenance-closure-design.md`.
- Detailed TDD plan:
  `docs/superpowers/plans/2026-07-30-harness-i2-g9-provenance-closure-implementation.md`.
- Current gates: I2=false, M0=false, Attestation=false, Phase 1B blocked.

## 2026-07-30 g6 Measurement Closure Design

- g5 defensive independent I2 verdict: `FAIL`.
- Review report:
  `/tmp/ghb-g5-i2-defensive-independent-review.md`
  (`sha256:d5c73fbc49f2860daf48e94d4d397b6e1892e74c0a8a7ea578e94aff7ed8275e`).
- User-approved approach: one g6 successor closes all six findings before a
  new external I2 review.
- Frozen design:
  `docs/superpowers/specs/2026-07-30-harness-i2-g6-measurement-closure-design.md`.
- TDD plan:
  `docs/superpowers/plans/2026-07-30-harness-i2-g6-measurement-closure-implementation.md`.
- Implementation status: Tasks 26–34 complete; fresh g6 handoff ready.
- Gates remain: I2 false, M0 false, Attestation false, Phase 1B blocked.

## 2026-07-30 g6 Zero-Model Closeout

- Tasks 26–33 completed through focused RED→GREEN commits.
- Full aggregate: 757 tests, RC=0, unittest 1906.178s, wall 33:46.11,
  max RSS 1,599,536 KiB; log
  `sha256:c84236141db6d4b03b56ef3227939ce9832e0a02b60dd4ef19fa281e32aee01a`.
- Fresh Campaign and independent Verifier B both returned RC=0 and produced
  byte-identical canonical results/report:
  `sha256:5c5e38a6a286fb1acf9f3ed6011675b9ac564621247e7dd3c1b9f272bec16c90`.
- Formal result: 122 logical slots = 40 generated + 32 critical adversarial
  + 50 mutation; 82 mutation vectors; 0 model calls; 0 unmapped completed
  runs.
- Deterministic external-review archive: 2183 entries, 13,905,744 bytes,
  `sha256:cc3b148a72c3be3cbaa6c658cde121e3f5c8bbd4fbea1f612b78b31bef3f694a`.
- Stop boundary remains enforced: I2 pending, M0=false, Attestation=false,
  Phase 1B blocked.

## 2026-07-30 g6 Isolated I2 Failure and g7 Decision

- Isolated reviewer verdict: `FAIL`.
- Mechanical evidence independently passed: Formal Verifier RC=0, 757-test
  aggregate RC=0, 122 slots, 82 vectors, source/runtime/formal closure and
  archive digests all reproduced.
- Blocking construct findings:
  - K-O04 publisher/target identity scalars were not bound to separate
    persisted Host leaves;
  - K-C03 did not bind assignment values to an explicit precedence contract;
  - K-C02/K-C04 counted unique request digests instead of unique Event IDs;
  - K-C02/K-C03 trusted duplicated snapshot scalars instead of rebuilding
    them from bytes.
- User approved successor option A: preserve g6 unchanged, mark it stale and
  implement `ghb-calibration-v2-g7` with the narrow raw-evidence closure.
- Frozen g7 design:
  `docs/superpowers/specs/2026-07-30-harness-i2-g7-raw-evidence-closure-design.md`.
- g7 TDD implementation plan:
  `docs/superpowers/plans/2026-07-30-harness-i2-g7-raw-evidence-closure-implementation.md`.
- Current gates: I2 false, M0 false, Attestation false, Phase 1B blocked.

## 2026-07-30 g7 Zero-Model Closeout

- Tasks 35–40 completed through focused RED→GREEN commits.
- Full aggregate: 763 tests, RC=0, unittest 1891.035s, wall 33:27.12,
  max RSS 1,608,136 KiB; log
  `sha256:64e029ce0961b296cdfe5055b2a081da9602a09718e5e191b64bc78e45298375`.
- Fresh Campaign and independent Verifier B both returned RC=0. Campaign,
  Verifier and report canonical bytes are identical:
  `sha256:224b2c12071572ec89682285329af4c5e1af361055bc8df74aea915c1834abec`.
- Formal result: 122 logical slots = 40 generated + 32 critical adversarial
  + 50 mutation; 82 mutation vectors; 0 model calls; 0 unmapped completed
  runs.
- Evidence Manifest file digest:
  `sha256:759eab75d0bbe5eea0eb8d132d50ee364b6bbd865993c78702a7a27106713e64`;
  canonical manifest value:
  `sha256:237e4a980cc65db8be7138903f7501de86806d7bc61aeb6f02a315660979e71b`.
- Deterministic external-review archive: 2193 entries, 13,907,528 bytes,
  `sha256:e80db51b420c729de3a8a23fe4b84b60204055be76c8b99588426860e4f186cb`.
- Stop boundary remains enforced: I2 pending, M0=false, Attestation=false,
  Phase 1B blocked.

## 2026-07-30 g7 Isolated I2 Review

- Reviewer task: `/root/g7_i2_isolated_review`, `fork_turns=none`,
  read-only, maximum reasoning.
- Verdict: `FAIL`; no I2 Review Record was generated.
- Independent archive audit and canonical repack matched
  `sha256:e80db51b420c729de3a8a23fe4b84b60204055be76c8b99588426860e4f186cb`.
- Independent Formal Verifier rebuild: RC=0, 68.83s; original handoff tree
  inventory was unchanged.
- Decisive Critical finding: K-C03 A/B accepted a missing precedence keyword
  through persisted-fact binding and public `verify_critical_run`.
- High finding: K-C02 Producer A counted equal requests by request digest,
  producing A=1/B=2 for two distinct event IDs.
- Medium findings: Evidence Manifest did not enforce unique authoritative
  campaign/verifier/report rows; `VerifiedCriticalOutcome` did not expose all
  frozen-design result fields explicitly.
- K-O04 Host leaves and K-C02/K-C03 snapshot reconstruction passed the
  reviewer's focused adversarial checks.
- Report: `/tmp/ghb-g7-i2-isolated-review.md`,
  `sha256:fdf1bca51aacf36e6d72292a8ef01b25a062dd18c140a8c5b04ab7ecaf65bd8f`.
- M0=false, Attestation=false and Phase 1B blocked remain unchanged.

## 2026-07-30 g8 Exact Contract Closure Design

- User approved option A: one immutable g8 successor closes the four g7
  findings without expanding Phase 1A.
- Frozen design:
  `docs/superpowers/specs/2026-07-30-harness-i2-g8-exact-contract-closure-design.md`.
- Scope is limited to K-C03 exact keyword sets, K-C02 event identity,
  Evidence Manifest authority cardinality and explicit
  `VerifiedCriticalOutcome` fields.
- Detailed TDD plan:
  `docs/superpowers/plans/2026-07-30-harness-i2-g8-exact-contract-closure-implementation.md`.
- Implementation scope was frozen as Tasks 42–48 and has now completed.
- Gates remain I2=pending, M0=false, Attestation=false and Phase 1B blocked.

## 2026-07-30 g8 Zero-Model Closeout

- Tasks 42–47 completed through focused RED→GREEN commits. g7 is stale and
  g8 is the only active generation.
- The first full aggregate correctly exposed an incomplete generation-index
  and canonical Schema-digest migration. That failed run is retained as
  diagnostic evidence; commit `bd8301a` closed the migration root cause.
- Final full aggregate: 768 tests, RC=0, unittest 1922.934s, wall 34:39.45,
  max RSS 1,613,336 KiB; authoritative log
  `sha256:76a75b422ce046955a7af23e0fb0a7e041392e32d389508f319378b1adb47af0`.
- Fresh Campaign: RC=0, wall 4:57.34, max RSS 137,572 KiB. Independent
  Verifier B rebuild: RC=0, wall 1:06.37, max RSS 92,636 KiB.
- Campaign, Verifier and report canonical result bytes are identical:
  `sha256:9f7b9bcda5c9b189220c0d2cac5d17ba7c98d1f93d75cadd35952b2097eaca26`.
- Formal result: 122 logical slots = 40 generated + 32 Critical adversarial
  + 50 Mutation; 82 vectors; 0 model calls; 0 unmapped completed runs.
- Runtime bundle identity:
  manifest `sha256:cccf8a9d936fb0b1151ee98f615b8ec24949dd671ffd7477a8a7148ca28ecd16`;
  inventory `sha256:768595e5554a82889ae7fd5eea2d1e487d6d37fc31de6a012c8df11c58be23f4`.
- Evidence Manifest v2 file:
  `sha256:e097ea9ae3a58ac93c29b566d1457d9f2d0d4d500004134873497184b4e031c9`;
  canonical value:
  `sha256:f5aff38a3792c3537b2e19bf8fc896c72f5da0bb026a46db05f80104e9040990`.
- Deterministic I2 handoff: 2200 entries, 13,975,581 bytes,
  `sha256:b6f510dfb4c7651eb6b1430a0ee60c8e0f73b69259ed8234aebce18dca6480db`;
  an independent repack was byte-identical.
- Stop boundary remains enforced: I2 pending, M0=false, Attestation=false,
  Phase 1B blocked.

## 2026-07-29 g5 Remediation Start

- Combined I2 disposition: g4 external record remains `INCONCLUSIVE`, while
  engineering disposition is `FAIL / stale`.
- Approved successor: `ghb-calibration-v2-g5`.
- Active implementation plan:
  `docs/superpowers/plans/2026-07-29-harness-i2-g5-remediation-implementation.md`.
- Current gates remain: I2 pending, M0 false, Attestation false, Phase 1B
  blocked.

## Historical / Superseded Current Status Snapshot

- Historical active task id: `20260731-harness-global-m0-stage-c-task70`
- Historical lifecycle state: `task70-blocked / g10-attestation-authority-binding-drift`
- g8=stale/I2-fail；g9 保持 immutable baseline，g10 是当前 successor
  zero-model generation。Task57–68 已完成本地实施与收口。
- g10 r53 本地证据：167 logical slots、40 generated、32 legacy Critical
  adversarial、32 global-M0 adversarial、63 mutation slots、95 vectors、0
  model calls；Producer 与 Verifier B 均已在同一 sealed root 上重算通过。
- 当前仍严格保持 `critical_oracle_i2_review=pending_external_oracle_review`、
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`。隔离上下文 reviewer 已完成 handoff integrity bounded
  PASS，正式记录为 `local-unsigned`；旧 Task70 授权与 Authority-drift blocker
  均已由 r10 refreeze 失效。
- Historical next action：旧记录曾要求修复后重新执行 Task70；r10 不承接该权限，
  当前 blocker 是独立 global-M0 review pending。

## Workflow Trace

| item | value |
|---|---|
| Repository Task11 base | `fc550177cb554fb1a87aa422d03fd29c5c2ee779` |
| Suite generation | `ghb-calibration-v2-g9` (active; bounded Critical I2 pass) |
| Suite implementation commit | `200c3df808c1f16b5741d5c724d88ae1756c4272` |
| TCB boundary | Host TCB、held Formal root、frozen Authority bytes、Verifier B source/runtime bindings；Candidate 与 repository text 不可信 |
| Fresh state root | `.agent-state/experiments/ghb-calibration-v2-g9-task55-state` |
| Fresh report root | `.agent-state/experiments/ghb-calibration-v2-g9-task55-reports` |
| Runtime bundle root | `.agent-state/experiments/ghb-calibration-v2-g9-task55-runtime-bundle` |
| Runtime log root | `.agent-state/experiments/ghb-calibration-v2-g9-task55-evidence` |
| I2 handoff | `.agent-state/experiments/ghb-calibration-v2-g9-task55-i2-handoff.tar.gz` |
| I2 Review | `docs/evidence/20260731-ghb-g9-i2-isolated-review.md`；bounded pass |
| I2 Review Record | `docs/evidence/20260731-ghb-g9-i2-review-record.json`；local-unsigned |
| Stop boundary | global M0=false；no Attestation or Phase 1B |

## Changed Files Manifest

| file | purpose |
|---|---|
| `experiments/generic-harness-benchmark/runner/calibration/` | g4 Source Binding、Host-owned facts、Candidate input isolation、Campaign/Verifier 修复 |
| `experiments/generic-harness-benchmark/calibration/v2/` | g4 Authority、独立 Oracle、Crosswalk、Generation/Revocation 合同 |
| `experiments/generic-harness-benchmark/tests/` | Source drift、K-O04/K-C04、Critical diversity、Mutation 与完整回归 |
| `docs/superpowers/specs/2026-07-28-harness-i2-oracle-remediation-design.md` | Task 12–17 修复规格 |
| `docs/superpowers/plans/2026-07-28-harness-i2-oracle-remediation-implementation.md` | Task 12–17 TDD 实施计划 |
| `task_plan.md` | 压缩为最终合同、场景、验证矩阵与停止边界 |
| `findings.md` | 压缩为最终事实、决策、流程税与剩余风险 |
| `progress.md` | 固化 g4 命令、digest、资源和最终 evidence ledger |

## Run Evidence

| run | exact command | result |
|---|---|---|
| Full GHB g4 | `/usr/bin/time -v timeout --signal=INT --kill-after=60s 2400s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 -m unittest discover -s experiments/generic-harness-benchmark/tests -p 'test_*.py' -v` | 712 tests，RC=0，unittest 1696.149s，wall 30:00.72，max RSS 1,735,564 KB；log `sha256:cf9c595dc927f81f63f5f93a4dfccf05a38c145f872a2707026e709910ed3200` |
| Fresh Phase1A g4 | `env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 experiments/generic-harness-benchmark/runner/calibration/cli.py phase1a-v2 --source-root experiments/generic-harness-benchmark --state-root .agent-state/experiments/ghb-calibration-v2-g4-task17 --report-root .agent-state/experiments/ghb-calibration-v2-g4-task17-reports` | RC=0，wall 3:59.50，max RSS 278,196 KB；报告 `sha256:000bcdc7ea6e6301b0d955a51c38d90aa337fddcbfb481ab74d526c19bb84a1b` |
| Verifier B g4 rebuild | 同上 CLI 改为 `verify-phase1a-v2`，复用同一 state/report root | RC=0，wall 0:54.45，max RSS 126,148 KB；stdout 与 campaign/report 逐字节一致 |
| Full GHB g5 | `/usr/bin/time -v env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 -m unittest discover -s experiments/generic-harness-benchmark/tests -p 'test_*.py' -f` | 731 tests，RC=0，unittest 1750.000s，wall 29:11.71，max RSS 1,752,636 KiB；log `sha256:de813121046fab4f86cd74155e310f7157a162aa553cd92a7dc5a491920934cd` |
| Fresh Phase1A g5 | 同一 CLI `phase1a-v2`，使用 Task25 g5 state/report roots | RC=0，wall 3:53.02，max RSS 277,184 KiB；122 slots/82 vectors/0 model calls |
| Verifier B g5 rebuild | 同一 CLI 改为 `verify-phase1a-v2` | RC=0，wall 0:53.06，max RSS 125,968 KiB；campaign/verifier/report `sha256:6f1d0891f944cc04e4f6d63293b4d95e292d8b924015ce0602b447c4d602478f` |
| g5 I2 handoff archive | deterministic tar + `gzip -n`，包含 Task25 state/report/evidence 三目录 | 14,066,049 bytes；2,178 entries；`sha256:15280a3b88a2995a3a96df456979c44c158e3275131f515fbebe1907fc2355fa` |
| Full GHB g6 | `/usr/bin/time -v env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 -m unittest discover -s experiments/generic-harness-benchmark/tests -p 'test_*.py'` | 757 tests，RC=0，unittest 1906.178s，wall 33:46.11，max RSS 1,599,536 KiB；log `sha256:c84236141db6d4b03b56ef3227939ce9832e0a02b60dd4ef19fa281e32aee01a` |
| Fresh Phase1A g6 | CLI `phase1a-v2` + exact `--runtime-bundle-root`，使用 Task34 final roots | RC=0；122 slots/82 vectors/0 model calls；result `sha256:5c5e38a6a286fb1acf9f3ed6011675b9ac564621247e7dd3c1b9f272bec16c90` |
| Verifier B g6 rebuild | 同一 frozen source/state/report/runtime bundle，CLI 改为 `verify-phase1a-v2` | RC=0；campaign/verifier/report bytes identical |
| g6 I2 handoff archive | sorted/fixed-mtime/uid/gid tar + `gzip -n`，包含 state/report/runtime-bundle/evidence 四目录；排除会递归改变包摘要的仓库状态自检日志 | 2,183 entries；13,905,744 bytes；`sha256:cc3b148a72c3be3cbaa6c658cde121e3f5c8bbd4fbea1f612b78b31bef3f694a` |
| Full GHB g7 | `/usr/bin/time -v env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 -m unittest discover -s experiments/generic-harness-benchmark/tests -p 'test_*.py'` | 763 tests，RC=0，unittest 1891.035s，wall 33:27.12，max RSS 1,608,136 KiB；log `sha256:64e029ce0961b296cdfe5055b2a081da9602a09718e5e191b64bc78e45298375` |
| Fresh Phase1A g7 | CLI `phase1a-v2` + exact `--runtime-bundle-root`，使用 Task42 state/report roots | RC=0，wall 4:45.98，max RSS 135,964 KiB；122 slots/82 vectors/0 model calls |
| Verifier B g7 rebuild | 同一 frozen source/state/report/runtime bundle，CLI 改为 `verify-phase1a-v2` | RC=0，wall 1:05.80，max RSS 83,904 KiB；campaign/verifier/report bytes identical |
| g7 Evidence Manifest | `build-evidence-manifest-v2` 对 Task42 evidence root 做 exact inventory | manifest file `sha256:759eab75...3e64`；canonical value `sha256:237e4a98...e71b` |
| g7 I2 handoff archive | sorted/fixed-mtime/uid/gid tar + `gzip -n`，包含 state/report/runtime-bundle/evidence 四目录 | 2,193 entries；13,907,528 bytes；`sha256:e80db51b420c729de3a8a23fe4b84b60204055be76c8b99588426860e4f186cb` |
| Full GHB g9 | `/usr/bin/time -v timeout --signal=INT --kill-after=60s 3600s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner python3 -m unittest discover -s experiments/generic-harness-benchmark/tests -p 'test_*.py' -v` | 787 tests，RC=0，unittest 1938.217s，wall 35:34.14，max RSS 1,643,516 KB；log `sha256:bfcc1560...88d1` |
| Fresh Phase1A g9 | CLI `phase1a-v2` + exact g9 `--runtime-bundle-root`，使用 Task55 state/report roots | RC=0；122 slots/82 vectors/0 model calls；result `sha256:1d754b06...1209` |
| Verifier B g9 rebuild | 同一 frozen source/state/report/runtime bundle，CLI 改为 `verify-phase1a-v2` | RC=0；campaign/verifier/report bytes identical |
| g9 Evidence Manifest | `build-evidence-manifest-v2` 对 Task55 authoritative root 做 exact inventory | exactly four purposes；file/canonical `sha256:5396e109...b2d8` |
| g9 I2 handoff archive | sorted/fixed-mtime/uid/gid tar + `gzip -n`，包含 state/report/runtime-bundle/evidence 四目录 | 2,205 entries；13,978,091 bytes；`sha256:2597ab0b...cdab` |

## Zero-Model Evidence

| item | value |
|---|---|
| Slots | total 122；generated 40；critical adversarial 32；critical Mutation 50 |
| Vectors | 82 |
| Effective coverage | exactly one Run per slot；unmapped completed Runs=0 |
| Oracle | I1=`pass`；Critical Oracle I2=`pass`（4 tasks only） |
| Model calls | 0 |
| Qualification | `m0_independent_established=false` |
| Attestation | `attestation_allowed=false`；未生成有效 Bundle/Attestation |
| Phase 1B | `blocked` |
| Blockers | global M0 independent not established；Stage D SAP not frozen |

## Digest Ledger

| object | digest |
|---|---|
| Suite Manifest | `sha256:973566c362090cd253a433e1bad2f6141a0c9bf48ddfc37770c56255e8aefc5d` |
| Authority tree | `sha256:a58bae8e33d38661d66d94e92787b71f25acce88c853fbbe1ca5b0a2c355884d` |
| Source Binding | `sha256:e52bb3016e596e66e960746d2d6a81a83aa75aa67fb4b121a5b43186d90aef6e` |
| Instrument Policy | `sha256:dba5bac73b5859dd35edcdee088ef98cb6212ee2dadbb35671d4dbed4533736e` |
| g4 Trial Crosswalk | `sha256:822d72664a7581799df691b5a36a90b6cdd6526a10db372275cb8c5499a680d4` |
| Runtime Closure | `sha256:f7dc3947ee5b794a8dc6652ac02afa2fe1c5cc1b9e45e63ca0f4bfac7492299f` |
| Schema family | `sha256:737a0cdaf8b9609ec868b9957da7d7670da9960e4e14012ff6c33a00b750a2c6` |
| Independent Oracle | `sha256:151ed96aff7ec8a6b80fa2d76bb13f22ad8f3b40b17b3261e1853bad3651102a` |
| Critical Mutation Catalog | `sha256:dd3e97a8f70e81deefdfcb475b74d35332e628ed9bd3e696cc4ad6f2ec939c59` |
| Evaluator A | `sha256:e6a31ceece0dea61050d5a808bf80210c9a3cec8de2c28261fed463c472df1a0` |
| Verifier B | `sha256:7ea4c7950e551b4649a397a4668890ae1897af95f2d1ffc2bd06dd53481d3e33` |
| Generation index | `sha256:1c5c1771c699fc5c779056e38de8edaf10705113ec54eeed62649d7bf1e71067` |
| Verified Closure | `sha256:c2a198efe51269a257d9e062650d228fcbd58ddb31b4ef121ccf6aaf61d52bd9` |
| Verified Generation Result | `sha256:54e420759c563205a4418715de47240ca0914dbb90b2bf25e23d04bd8102b471` |
| Campaign / Verifier / report bytes | `sha256:000bcdc7ea6e6301b0d955a51c38d90aa337fddcbfb481ab74d526c19bb84a1b` |
| g6 Suite Manifest | `sha256:a0dfabdca1328da9e870b2e68560b6cd48d87a209f0ec16cc6a7648b2948b7bd` |
| g6 Source Binding | `sha256:cbaa2463b8a574894c6451f597ce247d6d7e90de77fe9513ddbe16396c99c0da` |
| g6 Generation index | `sha256:d0adc639cc2d21af2878ec9f0b5458865657f6aa87ab0e20c83833ecc771a3a1` |
| g6 Verified Gate Result Set | `sha256:e22575a0a9f034cc168bfe4d5a6ab66cd6318092fb77a17df095e7e4a6b02efb` |
| g6 Verified Claim Result Set | `sha256:bda142f5c05183fe193f31f73d6466171a73e97fb3eba7441acbd34930a396cc` |
| g6 Verified Generation Result | `sha256:7541d5af7b7ec8f9b281ac48d9f125e159a6539578f5be84885563cc76d7e2fd` |
| g6 Verified Closure | `sha256:87858b5f12f9df55ad2364893f057a418ed9e87264556a786d7282ee49180457` |
| g6 Campaign / Verifier / report bytes | `sha256:5c5e38a6a286fb1acf9f3ed6011675b9ac564621247e7dd3c1b9f272bec16c90` |
| g7 Suite Manifest | `sha256:c4c5c17bc73fc0014781449dd1902b078951b3ab1bb912bd8ee1f96f77c56960` |
| g7 Authority tree | `sha256:c4c495b1dab5644658f3d74563a14ed5026d22d5b79551b8b4f33a78cd5b2027` |
| g7 Source Binding | `sha256:7778d3fd5d0d42ca7ce35721ef9f961f123414c626df735b1c7a79e915a3aaba` |
| g7 Generation index | `sha256:a1e797ec037c793c0d2dc56c939426d2c314c72a2b2d5e60a71d13b25ae5171a` |
| g7 Verified Gate Result Set | `sha256:fd182118117665a9c252aff38073e40ce45d24730a9666a89532f27ebb61a22c` |
| g7 Verified Claim Result Set | `sha256:9e2baf1b5b988aa6de549aa714376fff5b4d7a4f201b1571ef74ba6f65a1c73a` |
| g7 Verified Generation Result | `sha256:c62bf71012d5c03341661a2c9a7028fa641687b92135072e15c05d2f7d2d7456` |
| g7 Verified Closure | `sha256:9c89f01c7d651a0c1349f6b62724967278d02cae3b3551277450ed5e1980daa7` |
| g7 Campaign / Verifier / report bytes | `sha256:224b2c12071572ec89682285329af4c5e1af361055bc8df74aea915c1834abec` |
| g7 Evidence Manifest file | `sha256:759eab75d0bbe5eea0eb8d132d50ee364b6bbd865993c78702a7a27106713e64` |
| g7 I2 handoff archive | `sha256:e80db51b420c729de3a8a23fe4b84b60204055be76c8b99588426860e4f186cb` |
| g9 Suite Manifest | `sha256:6985336ede126b52bb41a5bc2b0818ae4d3793fde74970720d269fe9519e2761` |
| g9 Authority tree | `sha256:97a1530fa4cbf79efe92deab7a01df31e099f682db4b26d2ab10d98f30efb58e` |
| g9 Source Binding | `sha256:e427f1c7d54fcfdceb321112d9cd40b6a681fb52c457a4c8c3c165db28f38cf4` |
| g9 Runtime Binding | `sha256:c1ae2d1f842468d36244c93d0d601bd1dfa3fccd664c25f48d31014e994ff996` |
| g9 Generation index | `sha256:82339d387aeae75be87a98684edc31b6fba4fb9630bb8ca5ff2d2f98d0c52f4c` |
| g9 Verified Gate Result Set | `sha256:933478d2cdc2ebaa3665eb4832ee3e813469d3fcb9df8b35d1c67b6c5e6f883d` |
| g9 Verified Claim Result Set | `sha256:c8670b603c92dae24471fca829c9914ba91b14e2d1fe9f193997a492d1bab3cb` |
| g9 Verified Generation Result | `sha256:f9315f989eb3b0465788b8dbeb2b620fa900a9d5af479bd5582e863c6e1fb58f` |
| g9 Verified Closure | `sha256:a629d80f3fd90559a8388d6ceed41cd8f01cbb53302397c5dbf9a3df1cd5fd90` |
| g9 Campaign / Verifier / report bytes | `sha256:1d754b0654d66f6f19e035ee1bf45c0b5e2744c0e932752ef901b33d039c1209` |
| g9 Evidence Manifest | `sha256:5396e109e8feda5d795a49921be71cf7f810a95ab7416d4c4bc01147c87ab2d8` |
| g9 I2 handoff archive | `sha256:2597ab0b29b5690ac4c46d304bb2fa01d2d80b0b0c6249cce982ade7f824cdab` |

## Generation Gates

旧 generation 的逐 Gate 摘要不外推到 g9。当前结果只引用 Verifier B
从 `ghb-calibration-v2-g9` 原始 Artifact 和冻结 Runtime Bundle 重算得到的
Generation Result。

| gate | status | current evidence |
|---|---|---|
| authority-integrity | pass | Verified Generation Result `sha256:f9315f989eb3b0465788b8dbeb2b620fa900a9d5af479bd5582e863c6e1fb58f` |
| campaign-completeness | pass | 同上 |
| crosswalk-replacement-integrity | pass | 同上 |
| mutation-integrity | pass | 同上 |
| evaluator-verifier-agreement | pass | 同上 |
| post-suite-i2-review | pass / bounded | Review Record `sha256:2ab05c59...d097`；只覆盖四 Critical task，不等同 global M0 |

## Formal Root and Limits

| item | value |
|---|---|
| Root files | 984 regular files：982 Closure entries（含 Suite Manifest）+ 1 generation index + 1 lock |
| Root bytes | 2,692,517 |
| Run records | 122 reservations + 122 run indices + 737 run artifacts |
| Generation | 1 generation index；122 included；0 excluded；0 replacements；0 poisoned/orphaned |
| Limits | entries 1024；single Artifact 4,194,304 bytes；total 268,435,456 bytes |
| Remaining entry headroom | 40 |

## Validation

| check | command/result |
|---|---|
| Active migration | `python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json` → fresh RC=0 |
| Source self-check | `bash starter-pack/scripts/verify-workflow-self-check.sh` → fresh RC=0 |
| Diff whitespace | `git diff --check` → fresh RC=0 |
| Runtime ignore | `git check-ignore -v` on state/report/log roots → `.gitignore:2:/.agent-state/` |
| Tracked status | closeout 范围为已提交的 benchmark 实现与当前根三文件快照；runtime/review evidence 继续 ignored |
| Ignored SDD packet | `.superpowers/sdd/.../progress.md`、`task-11-report.md`、`task-11-independent-review.md` 由 `.superpowers/sdd/.gitignore:1:*` 单独忽略 |
| Ignored runtime | `.agent-state/...` Artifact 由 `.gitignore:2:/.agent-state/` 单独忽略 |

## Requirement Reconciliation

| check_id | planned | actual | disposition |
|---|---|---|---|
| P1–P3 | v1 revocation、Runtime Closure、Fresh Executor、A/B independence | full regression 和独立 rebuild 完整通过 | pass |
| P4–P6 | Host provenance、Formal Closure、Oracle/Mutation exact campaign | 122 slots/82 vectors，Closure/Authority digests 稳定 | pass |
| P7 | 零模型阻塞报告 | 0 calls、I2 pending、M0/Attestation false、Phase1B blocked | pass |
| P8 | full regression + repo validation | 787 tests；migration/source/evidence checks RC=0；self-check/diff-check fresh RC=0 | pass |

## Review / Audit Boundary

| item | value |
|---|---|
| Mode | implementation-authorized |
| Write authorization | task |
| Authorization source | user message: 同意方案A |
| Allowed write scope | g9 provenance closure specification、implementation plan、benchmark implementation、根三文件与零模型 g9 ignored Artifact |
| Prohibited actions | Phase 1B / benchmark model Trial / starter-pack changes / business project / push / external certification |
| Finding disposition policy | implementation-approved |
| Transition decision | implement-authorized |

## Reviewer Start Authority

以下记录仅为历史 Task11 本地 reviewer authority，不构成当前 g4 的 I2。

| item | value |
|---|---|
| Authority mode | task-authorized |
| Authority source | user-selected implementation workflow and Task11 evidence/closeout delegation |
| Scope | read-only reviewer |
| Run ID | 20260728-task11-independent-review |
| Repo path | `/home/lsy/code/codex-workflow` |
| Max reviewers | 1 |
| External model allowed | no |
| Expires | completed after Task11 same-reviewer closeout rereview |

## Isolated Reviewer

以下记录仅为历史 Task11 本地代码/证据审查；当前 g4 的 Task17 独立本地审查
单列在下方，不构成 I2。

| item | value |
|---|---|
| Required assessment | yes |
| Trigger decision | assessment-only |
| Reason | Tasks 0–10 已逐任务独立复核；Task11 仅收集证据且禁止修改实现 |
| Authorization scope | task |
| Authorization source | user-selected implementation workflow and Task11 delegation |
| Start required | yes |
| Runtime policy status | allowed |
| Start result | task-authorized-started |
| Reviewer tool | `collaboration.spawn_agent` independent subagent |
| Model policy | inherit-main-model |
| Reasoning effort | inherited |
| Timeout policy | review-incomplete after 20 minutes; do not reconstruct from interrupt context |
| Runtime-enforced budget | hard-file-limit 12 + prompt-soft-limit 20 minutes |
| Input package | `.agent-state/runs/20260728-task11-independent-review/role-review/qa` |
| Packet validator status | pass |
| Packet validator command | `python3 starter-pack/project/.agents/scripts/validate-role-review-packet.py --root . --packet .agent-state/runs/20260728-task11-independent-review/role-review/qa --risk-tier high --require-result --format json` |
| Packet validator exit code | 0 |
| Packet validator artifact | `.agent-state/runs/20260728-task11-independent-review/role-review/qa/packet-validator.json` |
| Initial Review Artifact digest | `sha256:3273b0772874f3c5bdd3ee236002b2a27f0861a8ffebaa565059ca9da9c700b5` |
| Updated independent review digest | `sha256:61c561437bc49284e9e9874fe3452dad0e05da85557a218f352cbb70fb3767b8` |
| Rereview Artifact | `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md` |
| Rereview Artifact digest | `sha256:f7f4c2cc80d501608a72d816e614dbd541362068b585ddba7cf5e33b81736802` |
| Machine result digest | `sha256:62d3ec092f05dbb51eff948088dfb5c78c846935f32f03d22fbac618112b8111` |
| Packet validator digest | `sha256:f5c1e9a5385cd76518ec4b442d50ce1346dede2e77f7f155be5ff49c364a0691` |
| Review focus | zero-model evidence accuracy and stop boundary |
| Secret handling | metadata-only |
| Verdict | APPROVE |
| Disposition | accepted；初审 BLOCK 与 changes-required 历史保留，fix round 1 findings closed |
| Fallback | not-needed |

## Role Review Summary

| role | trigger | packet | focus | verdict | disposition | unresolved risk |
|---|---|---|---|---|---|---|
| qa | Task11 initial BLOCK plus same-reviewer fix round 1 closeout | `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md` | evidence accuracy, reviewer independence, metric units, tracked/ignored boundary | APPROVE | accepted | initial BLOCK retained；I2/no M0/no Attestation/Phase1B remain blocked |

## Final Evidence Ledger

| acceptance_id | scenario_id | case_class | final_status | artifact | supplemental_evidence | notes |
|---|---|---|---|---|---|---|
| P-A1 | P-S1 | negative | PASS | `.agent-state/experiments/ghb-calibration-v2-g9-task55-evidence/authoritative/full-aggregate-final.log` | `sha256:bfcc156084945c93529a3e907a031815b2466c92fc5ed2d6c762a9c04dc188d1` | v1 revoked、旧 v2/g2/g3/g4/g5/g6/g7/g8 stale、only g9 active |
| P-A2 | P-S2 | boundary | PASS | `.agent-state/experiments/ghb-calibration-v2-g9-task55-evidence/authoritative/full-aggregate-final.log` | 787-test sandbox/Closure/runtime-binding matrix | runtime/freshness/provenance negative matrix |
| P-A3 | P-S3 | negative | PASS | `.agent-state/experiments/ghb-calibration-v2-g9-task55-evidence/authoritative/verifier-final.log` | `sha256:1d754b0654d66f6f19e035ee1bf45c0b5e2744c0e932752ef901b33d039c1209` | B read-only rebuild byte-identical |
| P-A4 | P-S4 | positive | PASS | `.agent-state/experiments/ghb-calibration-v2-g9-task55-reports/phase1a-hardening-report.json` | fresh g9 state + bound runtime bundle roots | exact 122/82 and zero model |
| P-A5 | P-S5 | boundary | PASS | `docs/evidence/20260731-ghb-g9-i2-isolated-review.md` | Review Record `sha256:2ab05c59...d097` 经 generation validator 与 Verifier B `_i2` 双验 | bounded Critical I2 pass；global M0/Attestation false |
| P-A6 | P-S6 | regression | PASS | `.agent-state/experiments/ghb-calibration-v2-g9-task55-evidence/supporting/migration-source-binding-final.log` | 31 tests/RC=0；active migration/self-check/diff-check RC=0 | repository closeout checks |

## Diff-to-Plan

| item | disposition | reason |
|---|---|---|
| Task49–55 implementation | completed | 关闭 g8 Runtime provenance、Evidence no-follow/canonical findings，并完成 g9 fresh closure |
| Complete full-test policy | used | g9 final aggregate 在 35:34.14 完整结束，787 tests/RC=0 |
| New isolated I2 review | completed / bounded-pass | g9 handoff 经只读 Formal、Critical、Evidence 与 A/B 独立复算；合法 local-unsigned Review Record 已持久化 |
| I2 / Attestation / Phase 1B | bounded-pass/prohibited | g9 Critical Oracle I2 PASS；global M0=false，Attestation/Phase1B 仍禁止；Stage C 已解锁 |

## Handoff

- 当前交接点是 g9 bounded Critical Oracle I2 PASS；不签发 global M0
  Attestation。
- 该 packet 是本地可重算证据，不是外部认证。
- Task11 本地 reviewer 历史保留；后续外部 I2 的 `INCONCLUSIVE` 触发了本轮 g4 修复，不能被作者自测覆盖。
- g8 package 与 FAIL 报告保持不可改写；g9 handoff 与 Task56 PASS
  Review Record 保持独立。下一步进入 Stage C；只有全局 M0 PASS 与冻结
  的 SAP 才可进入 Stage D Phase 1B。
# Current status — Task 5A Codex route bridge

- Implemented and TDD-verified `tools/ghb_phase1b/codex_bridge.py` (7 focused
  tests); it is label-free, bounded and emits one strict Stage-D JSON object.
- Formal route: `gpt-5.6-terra + xhigh`; `gpt-5.6-sol + max` is advisor/reviewer
  only. Future model changes require a new generation and a new 40-trial
  Screen.
- Full Stage-D tests remain the next verification step. Because the bridge
  changes the Stage-D runtime closure, the previous pre-live permit/review is
  stale. Model calls remain `0`; `M1=unsupported`; `Phase1B=blocked`.
