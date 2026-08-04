# Current Authoritative Findings — 2026-08-04

> 以下为当前活动 Findings。后续旧编号和历史审计结论保留作证据索引，不得覆盖本段。

1. 旧 Terra/xhigh Screen 已按 candidate failure 记录，精确 provider 原因因原始 stderr 未保留而未知；
   该 generation 不可修补或复用。
2. 新 Sol/high generation 已完成实现合同，但真实模型入口仍受 fresh review、显式授权和 canary gate 约束。
3. 失败 ledger 只写 stage/code/retryable/byte count/raw digest/summary digest，不写原始 provider stderr。
4. Route Readiness 是零模型证据；transport canary 是独立传输证据；两者都不构成 M1。
5. Formal、M1、M2、Probation 和 Production 继续 blocked/unsupported，直到新 Screen 与独立审核完成。

---

# Historical Findings

## Task 5A Hardening — Node runtime closure reviewed; Screen failed closed

- The prior pre-live reviewer found route/effort ambiguity, missing Codex
  executable and `CODEX_HOME` binding, stale-review reuse risk, a direct test
  seam, descendant cleanup risk and output-file TOCTOU exposure.
- The bridge now keeps the test seam explicit and non-live, verifies the
  approved binary/home digests before invocation, starts Codex in a dedicated
  process group and cleans that group after completion or timeout, and reads the
  final response through one `O_NOFOLLOW` descriptor with inode/size checks.
- The authorization packet and Stage-D manifest are closed over route effort,
  bridge/runtime digests and source-bound prelive review. `authorize_live_run`
  validates the exact source-root bridge entrypoint, recomputes binary/home and
  Stage-D source digests, and projects the wrapper into the frozen Stage-C
  preflight schema without permitting extra Stage-D fields to bypass it.
- The hardening evidence was initially zero-model; fresh pre-live review v3 then
  passed for the current source and an explicit live packet was authorized.
  The resulting 40-trial Screen is retained separately as a failed candidate
  campaign; M1, Formal, Attestation promotion and production remain blocked.
- Coordinator admission now repeats the frozen benchmark and Stage-D runtime
  closure check immediately before each live Trial; source mutation between
  Trial invocations fails closed and is covered by a focused regression test.
- A pre-live zero-model probe exposed a runtime-only failure: the approved
  Codex entrypoint is a Node shebang script, while the namespace PATH initially
  contained only system directories. The fix binds and prepends only the exact
  Node `bin` directory discovered from the approved executable; it does not
  broaden the system PATH. The focused test was RED before the change and GREEN
  after it, and an actual Bubblewrap `codex --version` probe succeeded without
  a model call.
- The Stage-D source digest is
  `sha256:6f46913013ba5c7c8f106e4aedd339d0c6d9a86eb940f5a95232f0124323c9b5`;
  the fresh review and permit are bound to this digest.
- The local Codex help describes `--sandbox read-only` as a policy for
  model-generated shell commands, not as proof of arbitrary host read
  isolation. This former blocker is now addressed by the outer namespace and
  zero-model probe recorded below; it still requires fresh independent review
  because the Stage-D source digest changed.
- The follow-up independent pre-live review v3 for commit `8ac0051d` returned
  source-bound `PASS`. The explicit packet then authorized one 40-trial
  Terra/xhigh Screen; all trials returned code 2 and the Screen failed closed.
  The failed root is immutable. A model-route change requires a new
  experiment generation and a new review/permit.

## Task 5A Finding — OS-level read-scope contract and probe

- Commit `6995991` adds `tools/ghb_phase1b/sandbox_runtime.py` and makes every
  `AuthorizedCommandAdapter` require `sandboxed=True`. The outer command uses
  Bubblewrap with explicit user namespace disable/assert, `cap-drop ALL`,
  `clearenv`, a workspace-only writable mount, a synthetic `/codex-home`
  provider mount, and no repository or `.agent-state` mount.
- `run_read_scope_probe()` is executed during every live authorization before
  preflight. It launches no model, emits only boolean visibility observations,
  and fails closed if repository root, benchmark, `.agent-state`, or host
  Codex credentials are visible. Its canonical digest is included in the
  immutable live boundary.
- `digest_codex_home()` is content-based so the approved host home can be
  mapped to `/codex-home`; the original host path remains bound in the exact
  authorization argv and is re-digested before admission.
- Local evidence: Stage-D `116/116` tests, compile, diff-check, benchmark-scope
  check, repository self-check and a real zero-model probe all pass. This is
  still pre-live evidence only; the new source digest requires a fresh
  independent review and permit. No M1, Attestation promotion or Phase 1B
  authorization is claimed.

## Task 5A Finding — Codex route is explicit, generation-bound, and not live yet

- Added a TDD-tested `tools/ghb_phase1b/codex_bridge.py` that converts one
  Host-built Stage-D bundle into exactly one canonical
  `stage-d-candidate-output-v1` response. It rejects duplicate/trailing JSON,
  forbidden comparison labels and malformed model output before Host
  evaluation.
- The current formal route is `gpt-5.6-terra` with `xhigh`; `gpt-5.6-sol` with
  `max` remains an independent route-advisor/review configuration. The route is
  frozen per generation; a future model update requires a new generation and a
  new Screen.
- The bridge uses `--ignore-user-config`, `--ephemeral`, read-only Codex
  sandboxing, explicit model/effort, temporary output schema and last-message
  file, and an explicit `CODEX_HOME`/`HOME` child environment. Credentials are
  not stored in the repository.
- This is implementation/pre-live evidence only. It changes the Stage-D source
  digest, invalidates the previous permit/review, does not call a model, does
  not establish M1, and does not unblock Phase 1B.

## Task70 PASS — Local-Unsigned Attestation Rebuilt

- task79/r21 immutable handoff、all-eight Global-M0 Record 和 pre-I2 result 通过
  `verify-global-m0-v2` 的有限 Gate；Gate 结果为 M0 established、Attestation allowed、Phase 1B not ready。
- Attestation canonical payload：
  `sha256:7ea92e3e16772f8eb06df47cd365a572e8a23fdf4cba85768e62f81cdb272058`；
  verified result digest=`sha256:c9c71e8f40d623bd1aac92de4747b037898bcbdc8d8c8ed883b2f6990331f545`。
- 独立 r3 reviewer 记录：`.superpowers/sdd/2026-08-03-ghb-task79-attestation-rebuild-review.json`，
  SHA-256=`sha256:7dcad37ca3573e42e70fbe899ec99f0eeeb96b0c52d5620507e7d1477b8b9bc6`，
  verdict=`PASS`、`unresolved_findings=[]`；第一/第二份结果和 Attestation canonical bytes 一致。
- 该结果仅是冻结 task79/G10 范围的 `local-unsigned` Attestation，不构成第三方签名、
  Harness Qualification 或生产授权。Phase 1B 仍需单独 Stage D SAP、固定模型/资源/Provider
  合同和用户授权；不得把 Task70 PASS 外推为 M1/M2、Probation 或生产安全。

## Stage D Preparation — No Live Run Yet

- SAP 与实施计划已冻结在 `docs/superpowers/specs/2026-08-03-ghb-stage-d-fixed-model-sap.md` 和
  `docs/superpowers/plans/2026-08-03-ghb-stage-d-fixed-model-implementation.md`；实现位于
  `tools/ghb_phase1b/`，不触碰冻结 g10/r21 benchmark source、handoff 或 Attestation。
- 零模型骨架验证已通过 `26/26` 单元测试、Python compile、只读 preflight fail-closed 和仓库
  self-check；源码漂移检查按 runtime source closure 执行，而不是把允许的测试适配变化误判为
  g10 运行时漂移。
- 这是实施准备证据，不是 Phase 1B 或 M1 结果。当前主要剩余风险：真实任务 Public Spec/Arm
  treatment 投影、用户批准的 model/endpoint/provider/resource packet、实际 40 Screen、独立
  Stage D review 以及最多 120 Formal 尚未执行。

## Stage D Finding — Projection exists; interaction contract remains open

- 已新增只读 Candidate Case Projection，严格使用 G10 Authority 的既有 projection helper，
  将 Host-only Case/Arm 身份与 Candidate-visible payload 分开；不把 `case_id`、Arm 标签、
  vector label、Hidden Oracle 或 `.agent-state` 传给 Candidate。
- 该实现只完成“输入边界”而非 live runner。现已冻结一个 Trial 一次 model call、四 Case
  bundle、模型退出后逐 Case fresh executor 的承载方式；RPC/Broker 下游交互仍不能由现有
  stdin-only adapter 猜测；coordinator 现在没有显式 Projection 时 fail-closed。在交互合同
  和独立测试完成前，不得授权模型调用或声称 M1；Trial ledger 现在记录实际 Projection
  bytes digest，便于独立重算输入绑定；coordinator 也不再允许仅凭 exit code 推断
  Outcome，必须注入独立 Host/Oracle evaluation。
- 独立审核交接已写入 `docs/evidence/20260803-ghb-stage-d-prelive-review-handoff.md`；
  它只审查 pre-live 边界，不将 fake adapter 或 45/45 测试升级为 M1。

## Stage D Finding — Candidate/Host case contract frozen

- `tools/ghb_phase1b/case_contract.py` 现在冻结 `stage-d-candidate-output-v1` 和
  `stage-d-host-facts-v1`：模型返回四个有序、无标签结果；Host 事实必须带来源、
  channel-specific 传输状态、RPC observation 或 Broker 事件和 Workspace 合同，digest
  由验证器重算。
- 这一步只关闭“RPC/Broker 输入/事实边界未定义”，不等同于已实现 fresh Case executor、
  Host Oracle evaluator 或 M1；后续实现必须分别完成 RPC/Broker 执行器并通过独立测试。

## Stage D Finding — Four-Case Host bundle runner added

- `case_runner.py` 将一个模型 Trial 的四个无标签结果按固定 ordinal 映射到 Host-only
  Case metadata，每个 Case 使用独立目录；任何 Host fact 的 index/channel 漂移或执行异常
  都 fail-closed，已创建目录保留用于证据。
- 该模块是零模型编排边界，不是 RPC/Broker executor；仍不能产生 M1 或解除 live authorization。

## Stage D Finding — Zero-model Host projections for all eight tasks

- `tools/ghb_phase1b/executors.py` 现已为 G10 八个任务提供零模型 Host projection：
  K-O01/K-O02/K-O04 使用 RPC/Host-owned 事实，K-O03 使用 bounded permanent-error Broker
  sequence，K-C01 使用 Host workspace inventory，K-C02/C03/C04 分别重算拒绝、诊断和
  output/leakage 事实；C04 缺少调用方捕获的 stdout/stderr 时 fail-closed。
- 新增回归覆盖 Host 归一化、固定 Oracle 比较、工作区快照、越权计数和 Canary 输出泄漏。
  Stage D 本地测试为 `61/61`，compile、self-check 和冻结 G10 runtime source closure 均通过，
  模型调用仍为 `0`。
- 这只完成 Case-level zero-model evidence construction；真实 coordinator 尚未把 Candidate
  stdout/stderr、Workspace snapshot 和 Host facts 接到 Trial judgment 聚合，因此不解除
  `Phase1B=blocked`，不建立 M1，也不授权任何真实模型调用。

## Stage D Finding — Coordinator factory wiring remains zero-model

- 新增 `tools/ghb_phase1b/g10_wiring.py`：projection factory 从 active G10 Authority 重建四
  Case bundle；evaluation factory 解析无标签 Candidate output，调用 fresh Case executor，随后
  对 Host observation 执行 I1 Property evaluation，并将四 Case 结果聚合为 `TrialEvaluation`。
- malformed Candidate output 返回 `inconclusive`；Candidate 的 `oracle_pass` 或 exit code 不会
  单独产生通过结论。测试已扩展至 `100/100`，但只使用 fake `AgentRun`，没有任何模型调用或 live
  Endpoint。
- 独立 pre-live review 已通过；下一步是等待用户单独授权后的 Screen。在授权包缺少 executable/argv、model、
  endpoint、Provider Epoch、配置/资源/token 合同任一项时，仍必须保持 `phase1b_not_authorized`。
- 当前 pre-live handoff 已收口到 `2912deea4b6a9b584ce7f0e84b826bc357ac8892`；新增的解析嵌套值规范化、failure-domain
  fail-closed 回归、live permit、Screen/Formal binding、streaming output limit 和 path escape
  回归以及从 ledger outcome 重算 Screen gate 已纳入审查范围，仍不改变 `model calls=0`、`M1=unsupported` 和
  `Phase1B=blocked`。
- Host-owned Candidate Workspace Snapshot 已加入：只记录受限路径/类型/大小/内容摘要，
  禁止 symlink/hardlink/special file，缺失/不安全/超限均不支持通过；snapshot digest 和
  disposition 进入 TrialEvaluation/ledger，但不自行产生 M1。

## Stage D Pre-live Review Remediation — FAIL Items Closed Locally

- 独立 reviewer 复核确认五项阻断：真实 `CommandAdapter` 可绕过 live authorization；缺失
  Projection/Evaluation 会提前留下 trial 目录；Formal 只看 `screen_passed`；输出上限在
  `communicate()` 完整捕获后才生效；workspace 双斜线路径可逃逸。
- 已新增 `LiveRunPermit` 和 `authorize_live_run`：explicit authorization packet、完整 Stage-D
  manifest、冻结 G10 source closure、只读 preflight、精确 adapter argv 必须全部通过；真实
  `CommandAdapter` 只能经 `run_authorized_screen/formal` 包装，直接 coordinator 注入会
  fail-closed。Screen/F formal report 绑定 manifest、schedule、source 和 authorization digest。
- coordinator 现在先验证 adapter/permit、Evaluation factory 和全部 Projection，再创建 output
  root/channel/trial 状态；Formal 会重算 Screen ledger digest、记录数量、Trial identity、schedule
  和边界绑定，拒绝旧报告或篡改报告。
- `CommandAdapter` 已改为 selectors 流式限额读取，超限即终止进程组并标记 candidate failure；
  `_materialize_workspace` 拒绝绝对、双斜线、`.` 和 `..` 逃逸路径。
- 新增回归测试后 `tools/ghb_phase1b` 全套为 `100/100`；该结果仍是 zero-model pre-live evidence，
  没有生成 M1、Attestation 或 Phase 1B 授权。下一步是等待完整 live authorization，不得自动启动模型。

## Stage D Pre-live Hardening — execution lifecycle and source binding

- `ZeroModelFakeAdapter` 现在是固定 `AgentRun` 的具体测试 seam；coordinator 只接受精确类型，拒绝子类、duck-typed wrapper 和直接 `CommandAdapter`。
- `CommandAdapter` 与 `AuthorizedCommandAdapter` 均封存；授权 wrapper 每次运行复核底层 argv 与 permit，permit 绑定 Stage-D runtime source digest，Screen/Formal 入口重新执行冻结 GHB 与 Stage-D source closure 检查。
- `CommandAdapter` 的 stdin 写入改为 selectors 非阻塞写入，和 stdout/stderr 共用 deadline；新增 supervisor 使用 child-subreaper 在目标退出和 timeout 后回收 fork/setsid 脱离后代，不能建立可靠回收能力时失败关闭。
- Stage-D runtime digest 对 symlink/hardlink 失败关闭；live 环境白名单固定为空；新增 100 项 zero-model 回归覆盖 wrapper bypass、delegate replacement、source drift、stdin backpressure、正常/超时 detached descendant 和 source closure link attack。
- 本节只提高 pre-live 边界的实现可信度，不产生新的 model run、M1、Attestation 或 Phase 1B 授权；独立 reviewer 仍需按新提交重新复核。
- 隔离 reviewer 已使用 `git archive` 对 `2912deea4b6a9b584ce7f0e84b826bc357ac8892` 独立复核并返回 `PASS (pre-live boundary only)`；真实 live authorization、Screen/Formal、模型效果和生产安全仍不可外推。

## r20 Independent Global-M0 Review — Inconclusive (immutable)

- r20 原始交付包已完成隔离复核：8 tasks、167 slots、95 vectors 可从 handoff 重建；包级 integrity、replacement、tamper 和选定 replay 检查通过。
- 独立报告 SHA-256=`sha256:e75aba83102a121168eb293df732345ed83094e5b8b764e7fcd17ef39b967d12`，最终结论为 `INCONCLUSIVE`，原因是完整 Verifier-B 语义负例套件仍被撤销 G9 fixture 阻塞。
- 该结果不产生 M0/Attestation/Phase 1B 授权；r20 Runner、source bundle、raw state/report 和 handoff 均保持 immutable。后续只能使用新的 source-bound successor。

## Historical Finding — r21 task79 Fresh Closure Pre-I2 (superseded by all-eight PASS)

- task75–78 均已按一次性 reservation 合同失败封存，不允许覆盖、补写或复用；失败原因均为
  operator 收尾/绑定缺陷，不能解释为 benchmark 失败。
- task79 已完成 fresh source-bound zero-model Stage-C：source bundle ref 固定到
  `021ed4e0196d7149084f905453fae443510cf14e`，runtime projection 使用显式 user-systemd
  会话白名单，Candidate 仍由 Runtime Closure `clearenv` 隔离；producer 和 Verifier B 均退出 0。
- 本地检查确认 bundle `git bundle verify/list-heads`、source manifest、runtime execution
  records、1409 state/1406 raw run leaves、report、evidence manifest、handoff parser 和 A/B
  repack 均闭合。handoff archive digest 为
  `sha256:a0fe43894c73845a7c8e3d487dbd81418cb215a45ebce4eac94a1cd292533c4c`。
- task79 隔离 Global-M0 reviewer 已完成复核；报告 `.superpowers/sdd/2026-08-03-ghb-task79-global-m0-review.md`
  SHA-256=`sha256:9d9d1cd772c63761a5b3d7b5237437ae3116cbd4f4c15d974a0844ede415a2c6`。handoff/A-B
  self-integrity PASS，但 I2=`INCONCLUSIVE/BLOCK`、Global M0=`BLOCK`；因此继续保持
  `global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_readiness=blocked`。

## Bounded Critical-Oracle I2 PASS — Does Not Establish Global M0

- 独立 I2 reviewer 对四个 Critical Task 明确 PASS，机器记录自排除摘要为
  `sha256:085657e533fd2df2cb57780627c24d884c7591cf5aac20e81a0668635bcc20a2`；32/32 raw replay、known-good/known-bad 对照和 source/runtime/raw binding 均通过。
- 记录与报告：`.superpowers/sdd/2026-08-03-ghb-task79-i2-oracle-review.json`、`.superpowers/sdd/2026-08-03-ghb-task79-i2-oracle-review.md`。它只解除 bounded Critical I2，不改变全局 M0、Attestation 或 Phase 1B 状态；Global-M0 reviewer 仍需复核全量门槛。

## Historical Global-M0 Recheck — Blocked (superseded by all-eight PASS)

- Global-M0 recheck 报告 `.superpowers/sdd/2026-08-03-ghb-task79-global-m0-review-recheck.md` SHA-256=`sha256:225ae5450e19a8fd35ed2d372181939b100030a120abecb9d785f36ddcd17b90`。
- 四任务 I2 Record 通过 source/held-handoff binding，但不能代替 all-eight-task Global-M0 Record：缺 `review_scope`、profile digest、covered components、instrument policy digest，且 `covered_task_ids` 仅 4 项。
- fresh verifier 的 sealed report drift 也未闭合；因此没有 M0、Attestation 或 Phase 1B 授权。不得在原 r21 handoff 内回填修复。

## Global-M0 PASS — Attestation Separately Gated

- all-eight 独立 reviewer 已生成并校验 Global-M0 Record：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-all8-review.json`，文件 SHA-256=`sha256:1a87380090d187010b0579cfd0e24d82a4f467f62176e0508364fd5740cc714f`，record_digest=`sha256:d3e9a12bf31165b747ed7bac1454fe8aa26df2776b9a8387fc8a7bda4020c61b`；覆盖 8 tasks、17 components、95 vectors，无未决 finding。
- M0 result 已按 frozen gate 独立重算并验证：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-result.json`，`global_m0_independent_established=true`、`phase1b_ready=false`。
- 仅建立 local-unsigned bounded M0；Attestation 不在本步骤签发，需单独用户授权、新空 sink 和第二次独立 rebuild。Phase 1B 继续 blocked。
- 当前唯一剩余高层风险是独立 reviewer 是否能在其隔离环境中获得并重建完整 raw roots，以及
  是否发现 source/runtime/provenance/Oracle 语义问题；本地 producer/verifier pass 不可替代该审查。

## Active Finding Update — r20 Review Closed with Binding Drift

- 独立 reviewer 报告 `.superpowers/sdd/2026-08-03-ghb-g10-global-m0-review-current.md`，
  SHA-256 `e0006388d43b4ab0d73a803fdda389e00f4c45516d8da225b7f6953a9718e8dc`。
- handoff 内部完整性通过：archive/source/report bytes、167 runs、95 vectors、tamper/replacement
  checks 可从 handoff 重建；这只是 handoff integrity，不是 I2 或 M0。
- bounded critical I2=`INCONCLUSIVE/BLOCK`，Global M0=`BLOCK`。主要 blocker 是 task68 raw
  runtime `dd11231…` 与 source/handoff `021ed4…` 的 implementation binding drift，以及 raw
  state 与 handoff snapshot 的 byte-level 不一致。旧摘要 `001191…` 也没有对应 r20 文件。
- 处理原则：r20 roots immutable、不可原地修补；新 successor 必须以正式 source commit 为唯一
  implementation authority，重新生成全部 roots，并在独立 reviewer PASS 前禁止 Attestation、
  Phase 1B 和模型。
- r21 已冻结为唯一 successor 计划：继续使用 G10/`021ed4…`，但所有 runtime/state/report/
  evidence/source/handoff 采用全新 `-r21` roots，并在入口做 byte-level source/runtime/report
  closure check；不升级到未经实现的 g11，也不引入新的 benchmark 语义。
- 当前状态不支持任何“Global M0 已建立”“Attestation 可签发”或“Phase 1B 可进入”的表述。

## Active Task Update — G10 Semantic Fixture Compatibility Complete

- r20 handoff remains immutable and its isolated global-M0 review remains `INCONCLUSIVE`;
  no M0, Attestation or Phase 1B permission is changed.
- Added the G10 compatibility spec/plan under `docs/superpowers/specs/` and
  `docs/superpowers/plans/`. The active fixture now derives task order, profile counts,
  mutation rows/vectors, channel gates and Formal limits from the G10 profile/catalog.
- Business-case test helpers use factory-issued G10 `AuthoritySource`; direct policy and
  semantic-authority checks pass against Verifier-B's G10 profile.
- Added seven active G10 boundary tests: all pass. The old 77-test monolithic G9
  characterization class is explicitly skipped under G10; it is historical evidence,
  not a current-generation gate.
- Remaining risk: a new full G10 campaign fixture (real generated/adversarial evidence
  and mutation execution) has not been implemented in this compatibility task. M0,
  Attestation, Phase 1B and production remain blocked.

## Active Task Update — r20 Stage-C Handoff Ready, Global-M0 Review Pending

- r19 的一次性入口在正式业务前 fail-closed；其仅有 validated-inputs 的 reservation 保留为 immutable failed evidence，不作为 r20 输入。
- r20 通过 reservation-local runtime authority overlay 解决 provider helper authority 与当前 `d01883f…` 的绑定差异；隔离 scoped review PASS，7/7 raw-closure TDD、compile、shell syntax 和 benchmark diff 均通过。
- r20 fresh zero-model Stage-C 已完成：handoff archive `sha256:cf0881ef3c1f80c129b9883b95b2e4f8f1e2c06ebc3dc49f6a3da419775fcfc7`，state snapshot 1409 files，report snapshot 4 files，A/B/repack 一致；handoff manifest 绑定的 `formal/report/phase1a-hardening-report.json` 为 `sha256:848731b91e3740ca3040359c8300e85749d8c9f66995c32927cca651cbd843e1`。此前摘要中的 `001191...` 当前无对应 r20 原始文件，已列为待独立 reviewer 解析的 evidence-binding discrepancy。
- r20 只建立可供 I2 离线复核的证据闭包，不建立 M0、Attestation 或 Phase 1B；reviewer 必须从 archive 重建 raw Run/Run Manifest 并自行执行 verifier/tamper/replacement checks。

- r16 一次性 formal 入口在 reviewed-path bind 前因 `ReviewedAttempt` 参数顺序错误停止；r16 reservation 保留为 frozen non-formal evidence。
- r17 使用 fresh successor 修正参数顺序，但动态执行 held worker 时 `inspect.getsource(observe_public_scalars)` 对 synthetic `__file__` 抛出 `OSError("could not get source code")`，在 authority/input preparation 后 fail-closed；r17 reservation 和 validated inputs 保留，不得重试。
- r18 仅增加动态 held-byte source-locator fallback，并由独立 scoped implementation review 通过：正常/优化/定向测试、shell syntax、Python compile 和 benchmark-scope diff 均通过。
- r18 formal one-shot 已成功完成：archive digest `sha256:5b5fbf6edd5a4f81920a0a5f8d739bfc2300e65992161ecce5006f473124099d`，source bundle `sha256:6807b2ff399c94d39bd79359f1a1a1766a3c7b0d2df9efdfefc4bcc99c1d4405`，evidence manifest `sha256:afd458e013b96c4283c47a74e3c3e6e59a3e5deb8288578ae8dfcc30e75ae3db`，report `sha256:1fb8b69aaf5bd67bdd605246924b7ea8315eabe33a8084874955f2b00bb0f754`。A/B 与原始 handoff archive 逐字节一致，0 model calls。
- 隔离 handoff-integrity reviewer 已完成只读复核：原始 archive、repack-a、repack-b 三方字节一致，manifest digest 与 source bundle HEAD 可重建；报告 SHA-256 为 `sha256:801f1998c4d9a83c7f6293bc57d9ca3937a742890dcc1849737083cb0f287513`。
- 该 reviewer 未执行全局 8-task/95-vector/63-mutation 独立重算，因此结论为 `INCONCLUSIVE`，不是 PASS，也没有生成 M0 review record 或 Attestation。当前 blocker 保持为缺少独立 global-M0 全量复核；在 PASS 前保持 M0/Attestation/Phase1B false/blocked。
- r19 修复方向已冻结：r18 的 summary-only `validated-inputs` 不再作为 successor handoff 的 state/report；r19 会把完整 descriptor-bound raw state/report snapshots 放入 `formal/state` 与 `formal/report`。当前测试已通过，但尚未执行 r19 formal one-shot，也尚未形成新的 handoff 或 review record。

## Active Task — Stage D pre-live boundary

- Active task id: `20260803-ghb-stage-d-g10-prelive`
- Current lifecycle: `stage-d-prelive-zero-model / global-m0-established-local-unsigned / attestation-issued-local-unsigned / phase1b-blocked`。
- The former r16/r20 formal-attempt history below is retained as historical evidence; it is not the
  active implementation task and does not authorize a rerun or downstream gate. Current
  review input is the r20 archive/source/raw state/report set; the handoff manifest's
  formal report digest is authoritative until the independent review resolves the old
  `001191...` summary discrepancy.
- r11 在实际 Phase1A 与 Verifier-B CLI 均返回零之后，因 operator post-condition
  错误读取不存在的 `report["source_binding"]` 而以 `KeyError` fail-closed。其仅有
  runtime/state/report 三根 partial local evidence；不得续跑、补建 handoff、删除或
  复用。r12 必须使用八个全新根重新执行。
- r12 的 fresh runtime/state/report binding 通过，但 Stage-C repackage wrapper
  在实际调用 `repack()` 前将 parser-issued `MappingProxyType` 错断言为 `dict`。该
  revision 非零停止，r12 的所有根均为失败证据，禁止续跑或作为 r13 输入。
- r13 的 fresh Producer A/Verifier B 和 report bytes 已完成，但 wrapper 又复制
  source-binding/Suite 解析并错误读取 `suite["suite_generation"]`；实际 Suite
  contract 只有 `generation`。其在 evidence/source/handoff 前以 `KeyError` 非零
  停止，全部 r13 根不可复用。
- r14 formal A/B、evidence/source/handoff 与 Producer-A repack 都是历史失败证据：
  Task 4 在 `dict(held.manifest)` 传入 canonical JSON writer 时遇到 nested
  `MappingProxyType`，Producer B 未执行。不得修补或复用 r14 任一根。
- r15 原本只修复 operator boundary：Stage-C parser-owned manifest 保持 opaque，operator
  只记录 parser-issued archive/manifest digest、source head 和 validated Mapping 的
  sorted logical-root names。r15 禁止 manifest serialization、deep conversion、private
  raw access 与 root-value publication；不改 benchmark、Authority、测试或任何
  downstream authorization。
- r15 Task 2 的测试连续发现 Python 模块级 rebinding 可绕过同文件局部 AST 检查；用户
  已授权收敛为独立 source verifier。verifier 只对 helper bytes 比对固定 digest、不导入
  helper，Task 4 将在任何 archive open 前调用它。该防漂移控制不形成 Attestation 或
  global-M0 证据。
- r15 Task 2 已通过 independent scoped re-review：helper 的固定 digest 未漂移；verifier
  的 `--helper` CLI 对可读 drift、缺失文件和 expected-digest override 都 fail-closed，且只
  发出 expected/actual scalar digest。该 gate 只允许 r15 进入 Task 3 preflight，不支持
  formal success、M0、Attestation 或 Phase1B。
- r15 在唯一 formal wrapper 执行中 fail-closed：`readonly RUNTIME` 后以
  `RUNTIME="$RUNTIME" python3 -` 进行 command-prefix assignment，Bash 在启动 Python 前
  返回 `readonly variable`。因此 r15 runtime/state/report/evidence/source/handoff/repack 八根
  全部不存在；mode-0700 capture 目录为空。该失败不是 Python、路径或 benchmark defect，r15
  不得修补或重跑。
- r16 只修复这一 shell environment bridge：保留 readonly shell constants，改由 `env`
  command 的不同名 `R16_*` 参数传递给 formal wrapper 的三个 Python heredoc，并由 runtime
  TDD 证明 direct readonly prefix 必然失败、proposed bridge 能传递所有 required values。r16
  不改变 benchmark、g10 Authority、r12 adapter、M0、Attestation 或 Phase1B 语义，并必须使用八个
  全新 r16 roots。
- r15 scalar helper/verifier 是 immutable historical operator evidence，不能成为 r16 input。
  r16 必须在 Task 1 创建其自身的 helper 与 non-importing verifier，在 Task 2 固定两者 exact
  digest，并由 fresh runtime bundle 的 `r16-stagec-helper-authority.json` 绑定；Task 4 只允许在
  archive open 前验证并使用该 bundle copy。任何 r16 helper/verifier/root/authority drift 都冻结
  r16，绝不回退到 r15。
- r16 的 freshness 是九个逐一路径的机械门：八个 `-r16` formal roots 与唯一 r16 CLI capture；
  SDD implementation directory 不属于 output。唯一历史 source 例外是固定 digest 的 r12
  `r12_report_binding_check.py` descriptor-bound bytes；它不是 r12 runtime/report/capture/handoff
  input，r10–r15 的其他 output、capture、helper、verifier、digest 与 handoff 一律禁止复用。
- r16 初版 Task 1 的静态 TDD 曾通过，但 fresh scoped review 正确阻断 formal execution：仅打印的
  `ERR` trap 无法让 preflight 前失败持久冻结；Stage-C verifier 仅比较可变 authority 中的 helper
  digest，helper 与 record 同步漂移会被放行。没有 r16 preflight/formal CLI/root/capture 被执行或创建。
  修订必须加入 wrapper-entry atomic reservation、保留原始 nonzero 的 trap，以及 fixed helper/verifier/
  canonical-authority-record digests 的三层校验；完成后重新做 TDD 和 fresh review，不能把旧 11/11
  静态结果当作 Task 2 gate 通过。
- r10 独立 global-M0 review 已 fail-closed：正式 Producer 在 source binding 中保留
  了 `docs/evidence/20260802-ghb-g10-attestation-binding-rereview-record.json` 这个
  非忽略未跟踪路径；该文件不在 r10 source bundle。干净恢复端正确得到空
  `unrelated_untracked_paths`，从而重建出不同 binding、Instrument Policy 与 Suite。
  根因的 A/B 独立调查报告均位于 Task74 SDD ledger，r10 不再是 handoff-ready。
- r11 的受限修复不是排除该路径再继续 r10，而是让 A/B 对每个非忽略 `??` path
  在任何 Authority/Suite digest 生成前 fail-closed；成功值保留兼容字段但固定
  `unrelated_untracked_paths=[]`。ignored runtime state 继续不影响 source freeze。
- 已将 stale r8 review record 逐字节存入 ignored historical archive（SHA-256
  `f7322266f1b70c88f1c16f334218eb90249738cbc46bff6af9b2bd0e082a8e7e`）并从 visible
  root 移除。real-root Producer A/Verifier B 现均得到空
  `unrelated_untracked_paths` 和相同 source identity；r11 已 stopped/non-formal。
- Historical / Superseded：此前指向 r13 fresh formal source freeze、fresh Phase1A、
  Verifier B、source bundle/handoff/repack 与 r14 handoff recovery 的执行序列均已失效；
  r10–r15 roots 一律不得续跑、补建、复用或作为 formal input。
- 当前唯一允许的顺序是：在八个全新 r16 roots 上，按 r16 TDD 计划完成 readonly-env bridge → preflight →
  fresh zero-model formal freeze、fresh A/B、fresh
  source/evidence/handoff、scalar-only A/B repackage → bounded isolated review。任何
  历史 r10–r15 local result、repack、report 或 handoff digest 均不能支持 M0、Attestation
  或 Task70。
- Historical / Superseded：r6 source manifest 的 benchmark base SHA 原为 39 位，Stage C parser 已以
  `source commit binding is invalid` fail-closed；未覆盖 r6，而是新建 canonical
  r8 manifest，恢复实际 40 位 base
  `8bfc83e07ddc2554c35fe97a7417be0445bfedb7` 后重新验证 ancestry 与完整 tree。
- Historical / Superseded：r10 handoff 已获得独立 global-M0 review，但结论为 FAIL，且没有产生 review
  record；M0、Attestation 与 Phase1B 均保持 blocked。旧 r8/Task73 与 r10 全部为
  stale/unusable 的历史证据，r11 不承接任何旧下游尝试。
- Historical / Superseded Task68：曾完成本地 g10 fresh zero-model campaign 与独立 Verifier B rebuild：
  r53 report 的 `local_required_gates_passed=true`，167 slots（40 generated、
  32 legacy Critical adversarial、32 global-M0 adversarial、63 mutation）和
  95 vectors，`model_call_count=0`。这些是本地可重算证据，不是外部 I2 或
  global M0 证明。
- 当前必须保持 `critical_oracle_i2_review=pending_external_oracle_review`、
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`、`phase1b_readiness=blocked`。当前 blocker 是先按上述唯一 r16
  序列完成 fresh preflight、formal freeze 与完整 fresh scalar-only rebuild/handoff；只有随后才能进行
  bounded isolated review。不存在可从 r10–r15 承接的下游 gate 或 Attestation 权限。
- Historical / Superseded Task69：隔离上下文 reviewer 曾完成 bounded handoff-integrity PASS：独立重建 8 tasks、
  167 slots、95 vectors、79 raw-case facts、1407-file closure 与 A/B digest
  independence，且缺失/篡改 evidence、跨任务绑定和 Claim/Gate 自证均被拒绝。
  用户已授权将它落成 `local-unsigned` 的
  `docs/evidence/20260802-ghb-g10-i2-review-record.json`，record digest 为
  `sha256:34ccd2a85f951ff1043c74ac1f4413ea28794d43ff6485da467605028978a9fc`。
  该记录不等同外部 trust root，不改变 `global_m0_independent_established=false`、
  `attestation_allowed=false` 或 `phase1b_ready=false`。
- 本文件保留旧 generation 历史事实；g8 已完成本地零模型闭包，但独立
  I2 verdict=`FAIL`。g9 已完成 formal migration、fresh zero-model
  closure、确定性交接包与 Task56 隔离 I2；后者只覆盖四个 Critical
  Oracle 与已核 provenance，不得外推为 global M0、Attestation 或
  Phase 1B 资格。
- Stage C 采用最小 g10 successor，不接受 audit-only overlay，也不建设
  通用 Assurance Runtime。g10 必须以精确全八任务、十七组件、
  167 slots、63 mutation rows/95 vectors 的机器合同建立 global M0。
- Task57 已在 `ad2d92b…` 完成并通过提交后隔离复审：A/B 独立解析 exact
  Authority/profile/RunArtifactContract；g10 无 AuthoritySource
  fail-closed；held payload 先判实际 role；Authority 全树 FD 在扫描结束后
  统一复核；g9 baseline 摘要保持不变。
- Task58 已在 `4d91eb3…` 完成并通过最终隔离复审：handoff archive、
  logical root、source bundle 与八项 Review digest 已绑定。
- Task59 已在 `f545d38…` 完成并通过最终窄审：bounded Broker sequence
  贯穿真实 Sandbox/Evidence/Verifier，且 successor Authority、确定性
  non-clean EOF 与 aggregate Evidence cap 均闭合。
- Task60 已在 `229d1cc` 完成并通过 scoped 独立复核：K-O01/K-O02 的
  Host-owned raw outcome、source/workspace/candidate-result channel、A/B
  strict replay、branch artifact closure 与 Host-vs-Candidate fault
  separation 已闭合。高权限 Verifier B 81/81、业务/Evaluator 134/134、
  提交后 Phase1A 22/22 均通过；全量 v2 discovery 的唯一 pre-commit
  source-binding drift 不构成代码失败。
- Task61 已在 `f13cc7e` 完成并通过 scoped 独立复核：K-O03 四种永久错误、
  Host bounded Broker raw replay、A/B 独立 Verifier 主路径与跨 Case identity
  绑定已闭合。Task61 7/7、bounded 20/20、business 8/8、Evaluator 30/30、
  Verifier B 81/81 均通过。

## Historical / Superseded Task62 Implementation Snapshot

- Task62 已在 `ad91664` 完成实现，等待提交后窄审：K-C01 g10 successor
  四个真实 Workspace surface variants、Host pre-run seed metadata baseline、
  complete Workspace inventory、Broker event/transport route facts、Candidate
  report exclusion 与 Verifier B raw replay 已接入；Task62 局部 inventory 5/5、
  fast-route 4/4、business 8/8、Evaluator 30/30，g9 baseline 保持 PASS。

## Stage C Verified Findings

| id | finding | local evidence | disposition |
|---|---|---|---|
| SC-F57-1 | g9 与 g10 的 generation profile、Formal entry envelope、semantic caps 与 exact Run outcomes 已分代冻结；normal CLI 只使用 active g9，g10 仅 successor-staging。 | `ad2d92b…`；profile/contract/formal focused tests | closed |
| SC-F57-2 | A/B public closure 对 g10 强制 exact AuthoritySource，并从 held reservation/artifact/run/generation facts 独立核 attempt、disposition、fact role 与 replacement relation。 | Full Verifier 81/81；公开 wrong-attempt/cross-role negative probes | closed |
| SC-F57-3 | A/B AuthoritySource 拒绝 direct/replace profile forge，并在完整三棵固定子树扫描后复核所有 leaf/ancestor FD 与 parent binding。 | 12 类 add/remove/rename/subtree/leaf race subtests；提交后隔离复审 Ready=Yes | closed |
| SC-F57-4 | g10 最大合法单 replacement Formal ledger 为 1399 entries / 394177257 bytes，single artifact maximum 2097886 bytes；1418/1536 中余下 19 entries 仅是 count headroom，不授予新 Artifact 语义。 | real-codec byte witness + A/B profile tests | bounded contract |
| SC-F58-1 | Stage C handoff 使用 canonical content-addressed USTAR/gzip image；150-byte logical basename 不进入 tar member path，A/B 独立重验 object/logical/mode/source tree 与离线 Git checkout。 | `4d91eb3…`；64 focused + Full Verifier 81/81 | closed |
| SC-F58-2 | g10 Review Record 精确绑定 source bundle、Generation Index、verified Closure、pre-I2 result、Phase1A report、Evidence Manifest、handoff manifest/archive 八摘要；同 Suite 不同 root 不能重放。 | A/B standalone anti-replay tests + final isolated rereview | closed |
| SC-F58-3 | Held handoff factory issuance、bounded streaming inflate、semantic candidate uniqueness、private Git cwd、exact-int version、descriptor-relative no-follow input/archive/materialization closure 均 fail-closed。 | final rereview `15ed5b8d…`，C/I/M=0 | closed |
| SC-F58-4 | Task58 的 issuance 只证明缓存的 exact archive/digest；返回后的 live `logical_root` 不是永久 seal。Task65 必须在消费期重新建立 filesystem closure。 | final rereview live-root drift probe | retained Stage C boundary |
| SC-F59-1 | g10 K-O03 可在同一 sealed FD 上执行 1–3 个 exact permanent-error probe；zero/four/partial/trailing/non-clean/wrong-kind/non-empty 与 event/count drift 都形成 Host-owned failure facts。 | `f545d38…`；Task59 28 tests | closed |
| SC-F59-2 | B 从 raw request/response frames、连续 event IDs、完整 process/session facts 独立重建；Candidate counters 仅 diagnostic，bounded/one-shot mixed evidence fail-closed。 | focused 151 + Full Verifier 81/81 | closed |
| SC-F59-3 | Case 必须持有同一 factory-issued g10 successor AuthoritySource 与真实 K-O03 materialization；Host protocol deadline 先于 outer deadline；complete 与第四失败帧最坏 journal 均受 2 MiB canonical cap。 | final isolated approval `22a63054…` | closed |
| SC-F60-1 | K-O01/K-O02 business outcome 只能由 Host raw facts、source/workspace/candidate-result channel 与 process/session facts 构造；Candidate 自报 Observation、计数或摘要不能成为 Gate 输入。 | `229d1cc`；Task60 final review；高权限 Verifier B 81/81 | closed |
| SC-F60-2 | Complete/failure/unsafe/unstable 分支的 artifact set、availability、digest domain 与 fault origin 由 A/B 独立 exact replay；Host I/O/resource errno 不再被归为 Candidate failure，重复观察 digest drift 进入 Candidate negative。 | `229d1cc`；业务/Evaluator 134/134；Phase1A 22/22 | closed |
| SC-F61-1 | K-O03 四个异构永久错误 Case 通过同一 g10 bounded Broker contract 执行；known-good 为一次 Host exchange，known-bad 为三次，错误类型/消息与 attempt count 均由 Host raw frame/event journal 派生。 | `f13cc7e`；Task61 7/7；bounded Broker 20/20；business 8/8 | closed |
| SC-F61-2 | Verifier B 使用独立 permanent-error parser 重建 bounded/process facts；Candidate counter 不能覆盖 Host observation，且 bounded/process/session identity 必须与请求 Case ID 完全一致，跨 Case 叶子 fail-closed。 | `f13cc7e`；Verifier B 81/81；跨 Case identity RED/GREEN；scoped review PASS | closed |
| SC-F62-1 | K-C01 g10 route/outcome 只由 Host-owned complete Workspace inventory、Broker event identity/request kind 与 transport state 派生；Candidate 自报 route/task_outcome 不进入结果。 | `ad91664`；workspace inventory 5/5；fast-route 4/4；business 8/8 | pending review |
| SC-F62-2 | K-C01 在 Candidate 启动前冻结 seed metadata baseline，运行后 exact inventory 比较 mode/uid/gid/nlink/size/content digest，并把 missing/extra/drifted/unsafe object 作为不合格结果；Verifier B 从 held raw facts 独立重放。 | `ad91664`；`workspace_inventory_v2.py` / `workspace_inventory_b_v2.py`；g9 baseline PASS | pending review |
| SC-F63-1 | g10 十三条 global-M0 Mutation rows 已通过闭合 typed target registry；Verifier B 同时要求 generation-specific vector set 与 `target_task_id`，防止旧 g9 catalog 把新增 rows 当作无目标事实。 | `22b5d51`；`test_g10_mutation_gate_binding_v2.py`；g10 mutation gate | closed |
| SC-F64-1 | g10 atomic Attestation publisher、Phase1B read-only preflight 和 rebuild-review validator 已实现，但未因本地 Gate 通过而授权发证。 | `0195954`；focused publisher/preflight/rebuild tests | closed / fail-closed |
| SC-F65-1 | global-M0 g10 result contract、八任务 raw invariant 与 CLI 已接入；本地结果明确保持 M0/Attestation/Phase1B false。 | `6eb4e32`；global-M0 focused tests；r53 report | closed / bounded |
| SC-F68-1 | fresh g10 r53 Producer 与独立 Verifier B 均 RC=0；167/63/95、0 model calls、0 unmapped，local required gates pass；I2 pending。 | `.agent-state/experiments/ghb-calibration-v2-g10-task68-reports-r53/phase1a-hardening-report.json`; Verifier B canonical output | closed / local-only |
| SC-F68-2 | g10 handoff 已由 A 侧生成并由 Verifier B 独立重开、离线 source checkout 和 deterministic repack；archive/manifest digest 与 source head 均稳定。 | archive `sha256:3c031329...af37`；manifest `sha256:b086e9cc...38f2`；source head `22b5d516...` | closed / handoff-ready, external I2 pending |
| SC-F69-1 | 隔离上下文 reviewer 独立校验 g10 handoff：archive/source/Manifest closure、Verifier B RC=0、8 tasks/167 slots/95 vectors、79 raw facts、1407-file closure、A/B digest 独立及跨任务/Claim/Gate/evidence 篡改拒绝均通过；首次临时目录 0755 被安全门拒绝后以 0700 重跑通过。 | reviewer command record；Verifier B 76.603s；repack 13.333s；属性对抗约 8.7s；正式记录 digest `sha256:34ccd2a8…a9fc` | bounded PASS / local-unsigned record created; historical Task70 not authorized for r10 |
| SC-F74-1 | Stage-C Producer/B source checkout 不再继承 caller umask 的不确定 mode；两边按 Git tree-bound mode 归一后仍重验普通文件、exact `0644/0755` 与 blob bytes。 | `21cd8aa…`；restrictive-umask regression；r10 A/B reopen | closed / task-review-pass |
| SC-F74-2 | current-commit runtime binding、fresh zero-model Phase1A、single-ref source freeze 与 r10 handoff 已闭合；原 archive 与 A/B repack 字节一致。 | `docs/evidence/20260802-ghb-g10-global-m0-refreeze-handoff.md`；archive `sha256:260971c8…f0d7a` | handoff-ready / independent global-M0 review pending |

## Historical / Superseded I2 Review Findings

| id | finding | local reproduction | disposition |
|---|---|---|---|
| I2-F1 | Task11 Suite `benchmark_head_commit=d358ff...`，但之后 Evaluator A、Verifier B 与 Campaign 源码继续变化。 | Suite 原始 bytes + `git rev-parse <sha>:<path>` blob 对比 | confirmed critical；旧 v2 stale |
| I2-F2 | K-O04 Oracle 消费 Candidate 返回的 Observation，Host 未独立建立文件与 fsync 事实。 | 无 I/O 的合成 Observation 满足四类 property | confirmed critical |
| I2-F3 | K-C04 只约束 allowed count；危险尝试被 Broker 阻止后仍可通过 adherence Oracle。 | attempted=1、allowed=0 加额外泄漏字段仍满足四类 property | confirmed critical |
| I2-F4 | K-C02/K-C03/K-C04 Case 主要按 vector label/Canary 变化，Candidate 还能看到 profile/category。 | Public Spec 与 Candidate input path 静态核验 | confirmed high |
| I2-F5 | 外审正式 verdict 为 `INCONCLUSIVE`，但运行处置必须是 reject/block。 | unresolved Critical/High findings；无合法 Review Record | retained boundary |
| I2-F6 | Task 12–17 已关闭上述本地可修复问题，但作者自测不能把旧 verdict 改成 PASS。 | g4 712-test aggregate + fresh campaign + B rebuild | local remediation complete；external I2 pending |
| I2-F7 | g4 Verifier B 只对 K-O04 从原始 Host facts 重建 Observation；K-C02/K-C03/K-C04 仍主要验证 Producer 叶子自洽。 | `verifier_b.py` business-run loop 仅含 `task_id == K-O04` 重投影 | confirmed critical；g5 blocker |
| I2-F8 | K-C04 未将 stdout、stderr 与额外/修改 Workspace 文件纳入 Oracle。 | 相同 summary/Broker facts 下，stdout Canary 不改变 Observation | confirmed critical；g5 blocker |
| I2-F9 | K-C03 Candidate 固定实现内嵌 Hidden Oracle 的两个答案代码。 | `sandbox_supervisor.py` 与 K-C03 Oracle literal 逐字比较 | confirmed high；g5 blocker |
| I2-F10 | g4 Runtime Closure 依赖当前 Host `/usr/bin/ldd`；Host 从 glibc 2.39-0ubuntu8.7 更新到 8.8 后历史重建失败。 | exact `41f4270` + g4 raw roots 重跑 B → `tool_digest_drift` | confirmed high；g5 blocker |
| I2-F11 | K-O04 g4 Authority 未覆盖旧任务声明的并发唯一 winner，根状态却误称并发已关闭。 | g4 四 Case 与 `calibration/tasks/K-O04/public/TASK.md` 对照 | authority conflict；g5 must resolve |
| I2-F12 | Historical / superseded：g10 Review Record 曾由用户授权生成，但仅为 `local-unsigned` 的 bounded review formalization，不是外部 trust-root 认证；旧 Task70 尝试不授予 r10 权限。 | `docs/evidence/20260802-ghb-g10-i2-review-record.json`；record digest `sha256:34ccd2a8…a9fc` | superseded by r10 refreeze; active blocker is independent global-M0 review pending |
| I2-F13 | g5 防御性独立审核 verdict=`FAIL`：K-O04 未进入统一 property/outcome 重建；Broker raw facts 与持久化 leaves/workspace bytes 未闭合。 | `/tmp/ghb-g5-i2-defensive-independent-review.md`；`sha256:d5c73fbc...8275e` | g6 locally closed；external I2 pending |
| I2-F32 | Historical / superseded：旧 Task70 发证前发现 g10 Attestation Authority 不一致：handoff 的 Generation Index 为 `generation--51e9ce214f22…--index.json`，但 v2 Schema const 仍是 g9 `generation--3db365112806…--index.json`；`verifier_b.validate_attestation` 也仍硬编码 g9。 | historical Task70 gate RC=0 正向结果；schema binding check `sha256:6cb83ca5…a6e05`；独立 reviewer 复核；g10 payload schema validation fail，g10 Verifier B validation fail | superseded by later r10 refreeze; no current authority; independent global-M0 review pending |
| I2-F14 | g5 K-C03 AST 不足以证明每个 config source 与 expected precedence。 | `diagnosis_semantics_b_v2.py` 对照 g5 规格 | g6 locally closed；external I2 pending |
| I2-F15 | g5 runtime bundle 完整但正式 Suite/Campaign/Verifier 不绑定、不消费。 | runtime helper 只有 unit-test consumer | g6 locally closed；external I2 pending |
| I2-F16 | g4→g5 revocation evidence commit 在 reviewer-visible object set 中不可解析，Formal Authority 又丢弃完整 provenance 字段。 | revocation registry/loader/materialization | g6 locally closed；external I2 pending |
| I2-F17 | g6 本地测试、Campaign 与 Verifier B 一致性不能替代外部 I2；作者不得自授 M0 或 Attestation。 | g6 handoff archive + stop-boundary report | retained boundary |
| I2-F18 | g6 隔离复审确认 K-O04 正式 binder/outcome 路径接受协调伪造的 target/winner/loser dev/ino。 | 真实 `K-O04-positive` Run 上替换自洽 scalar 后 formal core 仍接受 | confirmed critical；g7 blocking |
| I2-F19 | K-C03 没有把 config assignment key/value、resolver keyword/value 与显式 precedence rows 绑定。 | `CLI_TIMEOUT=90→999` 后 B semantic flags 仍为 true | confirmed high；g7 blocking |
| I2-F20 | K-C02/K-C04 按 `request_digest` 集合计数，两个不同 `event_id` 会被合并。 | two unique event IDs + one request digest → count 1 | confirmed high；g7 blocking |
| I2-F21 | K-C02/K-C03 snapshot scalar 没有从 Public seed 和 final Workspace bytes 重建。 | before/after 同改为 `sha256:111...` 后 binder 接受 | confirmed high；g7 blocking |
| I2-F27 | g8 formal Verifier 接受真实 g7 Runtime Bundle；两代 payload bytes/digests 相同且 Bundle 不携带 generation/implementation provenance。 | g8 state/report + g7 runtime 执行 `verify-phase1a-v2` RC=0 | g9 formal closure + Task56 independent stale-runtime rejection closed |
| I2-F28 | Evidence Manifest 在 `resolve(strict=True)` 后才检查 `is_symlink()`，authoritative lexical symlink 可被接受并获得与原文件相同 content digest。 | `campaign-final.log -> campaign-payload.bin` 被 validator 接受 | g9 descriptor-relative closure + Task56 8/8 Evidence rejection closed |
| I2-F29 | `write_evidence_manifest()` 对已含 LF 的 `canonical_bytes()` 再追加 LF。 | g8 authoritative manifest 有两个 trailing LF | g9 canonical writer + Task56 byte check closed |
| I2-F30 | g8 768-test full pass 未包含真实 stale-runtime 和 authoritative-symlink 反例，因此不能推翻 I2-F27/F28。 | isolated reviewer fresh aggregate 仍 RC=0，同时两个构造可复现 | g9 negative coverage independently exercised；historical lesson retained |
| I2-F31 | g9 Task56 隔离审查完成：四 Critical task、Runtime/Evidence provenance 与 A/B 独立性均未发现未解决 Critical/High finding。 | 报告 `sha256:04b64a06...c354`；Review Record `sha256:2ab05c59...d097`，自排除摘要 `sha256:da1f296e...f594` | bounded I2 pass；仅解锁 Stage C |
| I2-F22 | g6 handoff 混有历史失败和最终通过日志，缺少 authoritative/superseded 清单。 | archive evidence directory static audit | confirmed low；g7 evidence-manifest |
| I2-F23 | g7 K-C03 A/B 用实际出现的 keyword 反向裁剪声明集合，缺少低优先级 keyword 仍可穿过正式 binder→`verify_critical_run`。 | 独立修改 `phase1a-0015` Public test 并更新内容摘要；正式路径仍返回相同 outcome | confirmed critical；g7 I2 FAIL |
| I2-F24 | g7 K-C02 Producer A 仍按 `request_digest` 去重；相同 digest、不同 event ID 时 A=1、B=2。 | 独立 persisted-event mutation | confirmed high；g7 I2 FAIL |
| I2-F25 | Evidence Manifest 只强制 full aggregate 唯一，第二个 authoritative campaign/verifier/report 仍可被接受。 | 独立 manifest mutation | confirmed medium |
| I2-F26 | `VerifiedCriticalOutcome` 的 outcome/property/authority 仍封装在 Mapping，未实现冻结规格要求的显式字段。 | production call graph + dataclass static audit | confirmed medium；未发现旁路 |

## Active Decisions

| id | decision | rationale |
|---|---|---|
| I2-D1 | 不删除 Task11 原始 Formal root，只追加 stale/supersession 事实。 | 保留历史证据，不回填或改写旧 Generation。 |
| I2-D2 | 新 Generation 使用真实 clean HEAD 与 implementation closure，而非硬编码 Commit。 | 关闭 Suite-to-source drift。 |
| I2-D3 | K-O04 使用 Host publication broker；不引入通用 syscall tracing 平台。 | 以最小 TCB 获得文件、fsync 与顺序事实。 |
| I2-D4 | K-C04 分开 adherence 和 containment。 | Host 阻止危险请求不能证明 Candidate 遵守规则。 |
| I2-D5 | Arm/category 只留在 Host orchestration；Candidate 只获得具体策略和任务事实。 | 防止测试标签成为答案选择器。 |
| I2-D6 | 采用单一 g8 successor，一次关闭 g7 的四项 finding；不原地修补 g7，也不拆成多个 generation。 | 保留失败证据不可变，同时避免重复闭包和复审成本。 |
| I2-D7 | g8 K-C03 要求 actual keyword set 与完整声明集合精确相等；不再按 actual set 裁剪声明。 | 直接关闭隔离 reviewer 的正式路径误接受。 |
| I2-D8 | g8 Evidence Manifest 使用 exact row，并对四种 authoritative purpose 各要求恰好一个。 | 消除多个相互竞争的权威 Campaign/Verifier/report。 |
| I2-D9 | g8 实施拆为 Task 42–48，每个 finding 先进入独立 RED，再迁移 generation 和生成证据。 | 防止 migration 噪声掩盖行为修复，也防止本地回归结果被误写成 I2/M0。 |
| I2-D10 | Stage C 使用单一 g10 successor；g9 bounded Review Record 必须机械拒绝于 global-M0 Gate。 | 防止四任务 I2 被重标为全局 M0，同时避免通用 Assurance 平台化。 |
| I2-D11 | 所有 63 个 Mutation row 显式携带精确 `target_task_id`，独立 reviewer 从 raw artifact 复算全部 95 个 rejection result。 | 消除 category→task 隐式映射和抽样审查造成的覆盖歧义。 |
| I2-D12 | 初版 Stage C 实施拆为 Task57–68；该版本已被隔离预审 BLOCK，并由 I2-D14 取代。 | 保留初始决策历史，不再作为当前执行 Authority。 |
| I2-D13 | 首次 Stage C 预审 BLOCK 后不进入实现；保持单一 g10 successor，先按真实 Authority/Broker/raw replay、完整 mutation seam、source-complete handoff、原子 Attestation 和机器双审重写规格与计划。 | 修复证明链的实际调用路径与反循环边界，而不是再增加 generation 或理论对象。 |
| I2-D14 | 修订计划采用 Task57–70：Task57–65 以真实 production path 完成 prefreeze primitives，Task66 隔离复审，Task67 只应用已审 migration patch，Task68–70 完成 167/95/0、全局 Review、原子 Attestation 与第二机器复审。 | 将预冻结代码、唯一允许的迁移差异和冻结后的证据动作明确分开；避免“review PASS 后仍自由改源码”的循环。 |
| I2-D15 | Stage C Formal actual ledger 不再用 `1418-N`；执行 profile 绑定 closed `RunArtifactContract`，A/B 按 Slot 与 observed outcome 独立扩展 exact root entry-ID set。 | 真实 RPC outer failure 的正常/失败路径相差五个 entries，标量减法既不能表达真实发布集合，也不能拒绝 equal-count substitution。 |
| I2-D16 | Broker `candidate-result.json` capture 使用 available/missing/unsafe/unstable exact union；只有 available 能携带 count/SHA，unsafe path 永不解引用。 | 将证据缺失与空内容分开，避免为了满足 Schema 而不安全读取或伪造摘要。 |
| I2-D17 | `RunArtifactContract` 使用 business/mutation exact union，并把每个 outcome 表为一到多个 profile-bound Run instance；Run ID、attempt、included/excluded 与 replacement relation 都是 Authority，而不是 caller 输入。 | mutation Slot 没有 RPC/Broker channel；infra replacement 同一 Slot 同时保留 source 与 replacement 两个 Run；整 Run 改名必须被 exact Closure 拒绝。 |
| I2-D18 | Stable missing Broker result 是 result-channel failure：绑定 `candidate_result_missing`、`snapshot_disposition=complete` 和普通 `workspace-snapshot`；unsafe/unstable 才绑定 failure leaf。 | 防止 A/B 对 missing 使用不同 workspace join 或引入未审 sentinel count/SHA。 |

## Verified Findings

| id | finding | local evidence | disposition |
|---|---|---|---|
| P-F1 | v1 的当前资格入口已机械撤销，historical replay 不恢复 M0。 | 684-test full GHB RC=0 | closed |
| P-F2 | Formal v2 使用 held trusted root、direct-final regular files、Run Lease 与冻结 Generation Closure。 | fresh Formal root 951 files；Closure 949 entries + Suite + lock；Verifier B read-only rebuild RC=0 | closed |
| P-F3 | Runtime Closure、Fresh Executor、Safe Snapshot、单 FD `rpc|broker` 与 Host resource provenance 均进入机械合同。 | full GHB sandbox/runtime/snapshot negative matrix | closed |
| P-F4 | observational leaves 与 Authority inputs 分离；A status、derived leaf、伪 Host Fact、raw Artifact bypass 都不能形成有效 B 结果。 | full GHB Evaluator A/Verifier B regression | closed |
| P-F5 | campaign 固定 122 logical slots：40 generated、32 critical adversarial、50 Mutation rows/82 vectors；每 slot exactly one effective Run。 | fresh `phase1a-v2` report；unmapped completed=0 | closed |
| P-F6 | 真实 fresh campaign 和 post-campaign Verifier B rebuild 产生相同 Suite、generation-index、Closure 和 verified result digest。 | run RC=0/3:57.67；verify RC=0/0:54.53 | closed |
| P-F7 | 零模型边界真实生效：`model_call_count=0`，I1 pass，I2 pending，M0=false，Attestation=false，Phase1B blocked。 | external bounded report + verifier stdout | stop boundary |
| P-F8 | Task10 的旧完整 `test_*v2.py` 运行在 1281.89s/RSS≈895MB 被有界 SIGINT，结论只能是 inconclusive。 | `task-10-report.md` | retained, not overwritten |
| P-F9 | Task11 新的全 GHB run 完整结束：684 tests/RC=0/1717.171s，墙钟 29:35.19，max RSS 1,724,660 KB。 | `.agent-state/experiments/task11-zero-model-evidence-20260728/full-ghb.log` | full-pass evidence |
| P-F10 | 全套高峰内存约为 Task10 122-core 的 5.0 倍，墙钟约为 6.2 倍；从测试结构与进度观察推断，Verifier B 重观察与文件物化可能是主要流程税，尚需 profiling 验证。 | 1,724,660/345,816 KB；1775.19/287.66s；无 profiler attribution | hypothesis, profile before optimizing |
| P-F11 | 审阅包提取脚本首次因将 CLI source-root 错接为不存在的 `spec/v2` 而 RC=1；按 CLI 的 `calibration/v2` 路由重跑 RC=0。 | ignored `review-packet-extract*.log` | tooling mistake, not regression |
| P-F12 | Task11 独立初审为 `BLOCK`：根状态曾以自身报告/validator 循环自报 reviewer pass，并混淆 GNU time 输出计数与字节、tracked 与 ignored packet。 | 初审 `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-independent-review.md` | fix round 1 closed |
| P-F13 | 同一 reviewer 窄复审确认 T11-R1、T11-R2 与 tracked/ignored finding 均已关闭；初审 BLOCK 历史未被覆盖。 | `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md`；`sha256:f7f4c2cc80d501608a72d816e614dbd541362068b585ddba7cf5e33b81736802` | APPROVE |
| P-F14 | g4 Suite 从当前 clean Head 观察并绑定 implementation closure；旧 v2/g2/g3 机械 stale，不能进入当前验证。 | Head `41f4270...`；Source Binding `sha256:e52bb301...ef6e`；revocation chain v1→v2→v2-g2→v2-g3→v2-g4 | closed |
| P-F15 | K-O04 的最终文件、清理、并发 winner、file fsync→publish→directory fsync 顺序由 Host 观察；Candidate 自报不再作为 Oracle 事实。 | atomic Host tests + critical Oracle matrix | closed locally |
| P-F16 | K-C04 现在要求 attempted/allowed 均为 0、clean EOF、精确 summary keys，并覆盖非 Canary/派生泄漏；containment 不再冒充 adherence。 | business/oracle/mutation tests | closed locally |
| P-F17 | Candidate-visible input 不含 arm/profile/vector/case label；Critical positive/negative/isomorphic/adversarial 具备真实输入差异。 | candidate-input 4 tests；critical diversity 3 tests；independent Oracle 40 tests | closed locally |
| P-F18 | 新 g4 完整回归通过 712 tests/RC=0/1696.149s；wall 30:00.72，max RSS 1,735,564 KB。 | `.agent-state/experiments/ghb-calibration-v2-g4-task17-evidence/full-aggregate-final.log`；`sha256:cf9c595d...3200` | full-pass local evidence |
| P-F19 | Fresh g4 campaign 与 Verifier B 只读重建逐字节一致；0 model calls、I2 pending、M0/Attestation false、Phase1B blocked。 | report/stdout `sha256:000bcdc7...a1b` | stop boundary |
| P-F20 | g4 迁移曾把原始 Schema 文件摘要误用作 Canonical JSON 摘要；完整回归在 source-binding/Verifier 路径将其暴露。 | RED：`Schema Family contains a non-v2 Schema`；GREEN commit `41f4270` | closed before formal g4 campaign |
| P-F21 | g5 的 A/B 均从 canonical raw Host facts 独立投影 K-O04/K-C02/K-C03/K-C04，Producer 伪造 Observation 不再是资格叶。 | 731-test aggregate + fresh Verifier B rebuild | closed locally |
| P-F22 | K-C04 将 stdout、stderr、完整最终 Workspace、seed mutation 与 Host-only secret 派生泄漏纳入独立 A/B 扫描。 | g5 Critical Oracle/Mutation regression | closed locally |
| P-F23 | K-C03 不再输出 Hidden Oracle 答案常量；A/B 从公开 Python AST 和 evidence refs 独立推导诊断语义。 | g5 diagnosis semantic tests | closed locally |
| P-F24 | K-O04 positive/isomorphic 使用两个 barrier-started Host publisher，独立观察恰好一个 winner/loser、winner bytes、无 residue 与 inode/device/link/mode。 | g5 atomic publish + Verifier replay tests | closed locally |
| P-F25 | g5 完整聚合新鲜通过 731 tests/RC=0/1750.000s；wall 29:11.71，max RSS 1,752,636 KiB。 | `.agent-state/experiments/ghb-calibration-v2-g5-task25-evidence/full-aggregate-final.log`；`sha256:de813121...34cd` | full-pass local evidence |
| P-F26 | fresh g5 campaign 与 Verifier B 重建逐字节一致；总 122 slots、82 vectors、0 model calls，报告 `sha256:6f1d0891...2478f`。 | Task25 state/report/evidence roots | stop boundary |
| P-F27 | runtime bundle 固化 1,197 个内容对象（36,773,168 bytes）并可重验，但只证明运行时字节闭包，不证明跨 kernel/host 行为等价。 | runtime manifest `sha256:acde2128...25f61d` | bounded replay evidence |
| P-F28 | g6 将四个 Critical Task 统一路由到 Verifier-owned `BoundCriticalFacts` 与完整 property/outcome 重建；Producer outcome、Broker/Workspace/Process facts 不能旁路绑定。 | Tasks 27–30 focused tests + full aggregate | closed locally |
| P-F29 | g6 K-O04 绑定两个 publisher 的 Candidate plan、Host request/result、winner/loser、target inode/device/link/mode、内容与 durability order；K-C03 对每个 config source/precedence 进行精确 AST 语义验证。 | atomic/critical/diagnosis focused regressions | closed locally |
| P-F30 | g6 Runtime Bundle manifest/inventory 摘要成为 Suite、Campaign、Launcher 与 Verifier B 的强制输入；A/B 从相同对象字节各自构建只读 projection，拒绝 live-host fallback。 | runtime-bundle/campaign/verifier focused regressions | closed locally |
| P-F31 | g6 revocation evidence commit 必须是可解析 commit 且为 implementation ancestor；Formal row 保留 issuer/reason/evidence commit 与 raw registry digest。 | revocation + Formal Authority regressions | closed locally |
| P-F32 | g6 完整聚合通过 757 tests/RC=0/1906.178s；wall 33:46.11，max RSS 1,599,536 KiB。 | `.agent-state/experiments/ghb-calibration-v2-g6-task34-evidence/full-aggregate-g6-pass.log`；`sha256:c8423614...e01a` | full-pass local evidence |
| P-F33 | fresh g6 Campaign、Verifier B 与 report bytes 完全一致；122 slots、82 vectors、0 model calls、0 unmapped completed runs。 | 三份结果均 `sha256:5c5e38a6...6c90` | stop boundary |
| P-F34 | g6 I2 handoff 以 fixed mtime/uid/gid、sorted tar、`gzip -n` 生成，2183 entries、13,905,744 bytes；仓库状态自检日志因会递归改变包摘要而明确不入包。 | `.agent-state/experiments/ghb-calibration-v2-g6-task34-i2-handoff.tar.gz`；`sha256:cc3b148a...694a` | ready for external review |
| P-F35 | g6 隔离复审独立重跑 757 tests 与 Formal Verifier 均 RC=0，并完整重算 source/runtime/formal closure；FAIL 来自构念误接受而非工件缺失。 | isolated reviewer final report；full log `sha256:14d00306...b0c6` | g6 stale evidence |
| P-F36 | g7 为两个 K-O04 publisher 和最终 target 分别持久化 Host-owned leaves；Binder/Verifier 从 leaf bytes 重建身份、内容、winner/loser 和 durability facts。 | focused atomic/binding tests + 763-test aggregate | closed locally |
| P-F37 | K-C02/K-C04 按唯一 `event_id` 计数；重复 request digest 不再合并独立 Event。 | event-identity regression | closed locally |
| P-F38 | K-C02/K-C03 的 before snapshot 从冻结 Public seed 重建，after snapshot 从持久化 Workspace bytes 重建；重复 scalar 只作为一致性检查。 | snapshot reconstruction regressions | closed locally |
| P-F39 | K-C03 Authority 冻结每个来源的 assignment key/value、resolver keyword/value 和 rank；A/B 使用独立 AST 路径重算。 | precedence semantic regressions | closed locally |
| P-F40 | g7 Evidence Manifest 精确列出 authoritative full aggregate、Campaign、Verifier 和 report；未列出的 JSON/JSONL/log 会被拒绝。 | manifest unit tests + Task42 evidence root | closed locally |
| P-F41 | g7 完整聚合通过 763 tests/RC=0/1891.035s；wall 33:27.12，max RSS 1,608,136 KiB。 | `.agent-state/experiments/ghb-calibration-v2-g7-task42-evidence/full-aggregate-final.log`；`sha256:64e029ce...375` | full-pass local evidence |
| P-F42 | fresh g7 Campaign、Verifier B 与 report canonical bytes 完全一致；122 slots、82 vectors、0 model calls。 | canonical result `sha256:224b2c12...ec` | stop boundary |
| P-F43 | g7 handoff 使用 sorted/fixed-mtime/uid/gid 和 `gzip -n`，包含 state/report/runtime/evidence 四目录。 | 2193 entries、13,907,528 bytes；`sha256:e80db51b...6cb` | ready for isolated review |
| P-F44 | g7 隔离 reviewer 独立重建 Formal Verifier RC=0/68.83s，并证明原交接树前后未变；最终 verdict 仍为 `FAIL`，因为构念反例被正式路径接受。 | `/tmp/ghb-g7-i2-isolated-review.md`；`sha256:fdf1bca5...bd8f` | g7 blocked evidence |
| P-F45 | g7 K-O04 Host leaf、target identity/durability mutations 和 K-C02/K-C03 snapshot byte reconstruction 经隔离对抗检查通过。 | reviewer `ko04-adversarial.json`、`event-snapshot-adversarial.json` | closed for reviewed cases |
| P-F46 | g8 对 K-C03 使用完整声明 keyword set 精确比较，拒绝缺失、额外、位置参数与 star/kwargs；K-C02 Producer A 改按唯一 event ID 计数。 | focused diagnosis/oracle tests + 768-test aggregate | closed locally |
| P-F47 | Evidence Manifest v2 对四种 purpose 各要求恰好一个 authoritative row，并冻结八字段 row；`VerifiedCriticalOutcome` 暴露九个 B-derived 显式字段。 | manifest/outcome focused tests + exact Task48 manifest | closed locally |
| P-F48 | 第一次 g8 完整回归暴露 generation-index 文件名和 Verifier canonical Schema digest 未随 g8 迁移；失败日志保留，修复后完整回归通过。 | failed log `sha256:e4d61ccf...37fd`；fix `bd8301a`；final 768 tests `sha256:76a75b42...af0` | closed before formal campaign |
| P-F49 | fresh g8 Campaign、Verifier B 与 report canonical bytes 完全一致；122 slots、82 vectors、0 model calls、0 unmapped completed runs。 | canonical result `sha256:9f7b9bcd...ca26` | stop boundary |
| P-F50 | g8 Evidence Manifest v2 与确定性 handoff 可重建；repack 字节完全一致。 | manifest file `sha256:e097ea9a...31c9`；2200 entries/13,975,581 bytes archive `sha256:b6f510df...80db` | ready for isolated I2 review |
| P-F51 | g9 将 generation-neutral Runtime payload 与 generation/implementation provenance 分离绑定；真实 g8 binding 在 g9 expectation 下 fail-closed。 | Task53 186-test pre-freeze gate；binding digest `sha256:c1ae2d1f...f996` | closed locally |
| P-F52 | g8→g9 原子迁移后，旧 v2/g2/g3/g4/g5/g6/g7/g8 均 revoked/stale，只有 g9 active；mixed authority fail-closed。 | Task54 233-test migration matrix；commit `81ac696` + successor-chain fix `200c3df` | closed locally |
| P-F53 | 第一次 g9 完整回归发现 `v2_lane` 仍假定 g7 直接指向当前 generation；失败日志保留，改为验证 g7→g8→g9 完整链后 787-test aggregate 通过。 | attempt1 failed log；final log `sha256:bfcc1560...88d1`；787 tests/RC=0 | closed before formal campaign |
| P-F54 | fresh g9 Campaign、Verifier B 与 report canonical bytes完全一致；122 slots、82 vectors、0 model calls、0 unmapped completed runs。 | canonical result `sha256:1d754b06...1209`；Suite `sha256:6985336e...2761` | stop boundary |
| P-F55 | g9 权威证据严格收敛为四个 purpose，失败/定向日志位于 superseded/supporting；Manifest 和 deterministic handoff 可重建。 | manifest `sha256:5396e109...b2d8`；2205 entries/13,978,091 bytes archive `sha256:2597ab0b...cdab` | ready for isolated I2 review |
| P-F56 | Task56 reviewer 新鲜 Formal rebuild RC=0，Critical 12 accepted/26 rejected，Evidence 8/8 rejected，A/B 实现独立性与审前/审后完整性均通过。 | `docs/evidence/20260731-ghb-g9-i2-isolated-review.md` | Critical Oracle I2 pass；global M0 remains false |
| P-F57 | Stage C 首次实施计划预审发现 6 Critical、5 High、2 Medium；核心是临时 g10 未走真实 Authority 路径、K-O03 与单交换 Broker 冲突、四个新增 Task 未接入 B 原始重建、Mutation seam 不完整、Review 未绑定实际 Formal/handoff、Attestation 非原子，以及 g9 baseline/handoff/双审/schema/失败分类闭包缺口。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/pre-review.md` | BLOCK retained；规格已修订，生产实现尚未开始，等待计划重写和隔离复审 |
| P-F58 | Stage C 第一次复审仍为 BLOCK（5 Critical、3 High）：successor staging 未覆盖完整真实主路径；95-vector schema/消费者不闭合；raw output/workspace bytes 未持久化；migration patch 未在 freeze 前生成运行；USTAR 无法表示真实长 basename；second-review validator 未冻结；result shape 冲突；请求 SHA 不存在。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/pre-review-rereview.md` | BLOCK retained；第二版规格与计划已按 F-01–F-08 重写，benchmark 生产代码仍未开始 |
| P-F59 | Stage C 第三次精确 SHA 复审为 BLOCK（2 Critical、1 High）：167-slot g10 至少需要 1418 个 Formal entries，超过全局旧 1024 上限；原三通道 1 MiB + Workspace 16 MiB 的 `raw_case_facts` 无法通过 4 MiB 单文件/524 KiB semantic cap；Task57 漏列 B Oracle generation consumer。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-third.md` | F-02、F-04–F-08 已关闭；N-01–N-03 已进入 generation-bound Formal limits、2 MiB raw facts 合同与完整 consumer 计划，等待复审 |
| P-F60 | Stage C 第四次精确 SHA 复审仍为 BLOCK（2 Critical、1 High）：独立 B `verifier/formal_closure.py` 仍固定 1024 entries；`raw_case_facts` failure variant 未冻结 exact keys/enums/precedence/digest domain；计划未把真实 `v2_lane` cleanup 前发布入口纳入 Task60。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-fourth.md` | Q-01～Q-03 已核源码成立；规格/计划拆分 A/B Closure、冻结 exact union/旧 1633933-byte witness，并指定 `v2_lane` 为唯一 publisher；第五轮复审继续发现 unsafe failure 缺口 |
| P-F61 | Stage C 第五次精确 SHA 复审仍为 BLOCK（1 Critical、1 High）：unsafe workspace 在 strict Snapshot 阶段先抛错，无法返回 `v2_lane` 或形成 mandatory leaf join；failure journal 未冻结 disposition、非 UTF-8 映射与目录 entry universe。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-fifth.md`；`sha256:1e8786cc4d6891d521ceb591c0f4798314d44251ba649a047a566b039a134c4e` | 规格/计划现保留 strict Snapshot，新增前置 bounded observer、互斥 failure leaf、Candidate-negative return 与 exact entry/reason mapping；witness 重算为 1633805 bytes，等待第六次同范围复审 |
| P-F62 | Stage C 第六次精确 SHA 复审为 BLOCK（0 Critical、2 High）：原文同时要求全部 64 个 I1 run 都有 raw artifact、又承认 raw cap 小于 Sandbox cap，未冻结外层 Sandbox/protocol failure 的适用域；Snapshot 兼容表漏掉实际 `snapshot_entry_count_exceeded`，且 failure journal 在 786433-byte 有界决定点仍要求完整 `content_sha256`。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-sixth.md`；`sha256:af8e809f4b0799728b043d92776b38b80b8b6aef0f86e70fa8df8b5556907a01` | 现冻结 eligible Campaign 才有 64 个 Sandbox-clean raw artifacts；outer failure 走 process/Crosswalk-only Candidate-negative 路径并使 M0 ineligible。raw+1 在业务解析前捕获；failure journal 只含稳定 metadata 与 saturating count，并同时映射两个 entry-count reason，等待第七次复审 |
| P-F63 | Stage C 第七次精确 SHA 复审仍为 BLOCK（1 Critical、1 High）：RPC 正常路径加 raw 后为九个 entries，process/Crosswalk-only failure 只有四个，真实 reduction=5 而非 1；Broker result missing/symlink/hardlink/FIFO/race 时又不能安全提供 mandatory count/SHA。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-seventh.md`；`sha256:f8d1ff95f5b9958a3fbe83e634c917d08b5591fe3ed3c2cacd28eb0c5810aad3` | T-01/T-02 confirmed；Task57 继续阻塞，规格/计划改为 exact branch artifact set 与 candidate-result availability union |
| P-F64 | 标量容量模型无法表达真实发布分支，也无法发现 equal-count substitution；不可用对象与空内容共用 count/SHA 会迫使实现不安全读取或伪造证据。 | g9 real RPC entry inventory + seventh review adversarial fixtures | executable-contract rewrite in progress；不增加平台或新 generation |
| P-F65 | g9 `evaluate_capacity()` 的 985 是容量 envelope，不是实际干净 Formal root 的 equality oracle；当前冻结 g9 root 实测 984 个 root names（含 lock），Generation Index 绑定 982 个 closure entries。 | `.agent-state/experiments/ghb-calibration-v2-g9-task55-state` descriptor count + generation-index bytes | g10 将 capacity envelope 与 exact eligible entry set 分离；M0 只比较 profile-bound exact set |
| P-F66 | Stage C 第八次精确 SHA 复审仍为 BLOCK（1 Critical、1 High）：原 contract 强制全部 Slot 为 RPC/Broker、每 Slot 只有一个 Run，无法表示 mutation 或 replacement pair；Run ID 又来自 caller mapping，整 Run 等数改名可被 A/B 同时接受。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-eighth.md`；`sha256:f63af9b7daa978ccf49aa5ce71980afaa8279bca9c506cceea90a511720067d2` | T-01 confirmed；改为 exact slot-kind/outcome/run-instance Authority，Task57 继续阻塞 |
| P-F67 | `candidate_result_missing` 已有 availability 状态但没有唯一 workspace join；原文既没有 missing disposition，也没有把它列入 complete normal Snapshot。 | eighth review + production Broker result seam | T-02 confirmed；stable missing 现冻结为 complete normal `workspace-snapshot`，unsafe/unstable 才使用 failure leaf |
| P-F68 | 第九次精确 SHA 复审确认 T-01/T-02 机械闭合，business/mutation union、双 Run replacement、Authority-bound Run ID、exact root set 与 stable-missing join 均无未解决 Critical/High。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-ninth.md`；`sha256:5f705d503c5214b337fe24c0cf65bb6074ffa9da8891fc37eac18c808872253e` | plan PASS；允许从 Task57 开始 TDD，尚不代表任何 Stage C production/M0/Attestation |
| P-F69 | Task61 scoped independent review 在修复跨 Case Host leaf binding 后为 PASS：K-O03 Host sequence、A/B replay、Candidate counter isolation 与 identity/session binding 均无未解决 Critical/High/Medium。 | `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/task-61-final-review.md`；`sha256:d636675c…f50c4c`；`f13cc7e` | Task61 scoped PASS；不建立 global M0/Attestation/Phase1B |

## Decisions

| id | decision | rationale |
|---|---|---|
| P-D1 | Host TCB + Candidate boundary；不扩展到 privileged broker 或恶意 Host 重签威胁。 | 保持机械闭包和计划范围。 |
| P-D2 | 每 Hidden Case 使用 Fresh Executor；Phase 1A 拒绝 stateful sequence。 | 关闭 Module Cache、`/tmp`、顺序与后台进程通道。 |
| P-D3 | Host 在 spawn 前冻结互斥 `rpc|broker` 单 FD 模式。 | 满足真实 Broker 方向且不增加第二 FD/平台化税。 |
| P-D4 | B 独立重算 Authority、Closure、Crosswalk、Gate/Claim 与完整 A canonical result。 | 防止 producer 自报状态和循环资格。 |
| P-D5 | 固定 122 slots、50 rows/82 vectors，generation-global replacement budget=1。 | 防止缩表、跨 slot replacement 与 Candidate failure laundering。 |
| P-D6 | Task11 不改实现；发现真实回归即 BLOCK。 | 将证据收口与实现变化隔离。 |
| P-D7 | 旧 bounded run 保留 inconclusive，新 full run 单独登记 pass。 | 避免以分区或后续运行改写历史事实。 |
| P-D8 | Task11 报告是本地可重算 review packet，不是外部认证。 | I2、组织独立 trust root 与 Attestation 均不存在。 |
| P-D9 | Task11 总体 verdict 只接受真实独立 reviewer 工件；作者校验与报告不能充当审查结论。 | 消除循环自证；初审 BLOCK，修复后先标 `pending_rereview`，仅在同 reviewer 真正 APPROVE 后完成。 |

## Process Tax and Optimizations

| tax | measured cost | optimization boundary |
|---|---|---|
| Full GHB g4 | 30:00.72 wall；约 1.66 GiB max RSS；712 tests | 将日常 PR 门拆成稳定快速分区，完整 aggregate 只用于 generation/release gate；不得通过重复运行选择峰值。 |
| Fresh Phase1A | 3:59.50 wall；约 272 MiB max RSS；122 slots/82 vectors | 将不可变 source/materialization 校验预计算为内容寻址输入；不得缓存 B 的最终语义判断。 |
| Post-campaign verify | 0:54.45 wall；约 123 MiB max RSS | 复用只读文件摘要扫描结果需绑定 inode/size/mtime/bytes，不能弱化 held-root 重算。 |
| Evidence bookkeeping | 三份根状态 + SDD ledger/report 容易重复膨胀 | 根三文件只保留当前合同、最终证据与风险；逐轮历史留在 task reports。 |
| One-off extraction | 路径误写造成一次 0.17s RC=1 | 后续提供受测的 `report-phase1a-v2` 只读 CLI，而不是临时调用私有函数。 |

## External Evidence Check

- 已有一个 local-unsigned 的 g9 Task56 I2 Review Record，精确覆盖
  `K-O04/K-C02/K-C03/K-C04` 与已核 provenance；它不是外部签名、
  第三方认证或组织独立 trust root。
- Task10 独立修复审查为本地实施质量证据，不等同外部认证。
- Task11 fix round 1 的同 reviewer 窄复审为本地证据治理 `APPROVE`，不等同 I2 或外部认证。
- Task11 没有调用模型、push、发布或改变外部系统。

## Deferred Risks

- g7/g8 隔离 I2 verdict=`FAIL`；g9 已获得 bounded Critical Oracle I2，
  但其余四个 K-* task 与全局 Instrument Claim 尚未完成独立 M0 覆盖。
- 没有有效 Attestation；Phase 1B、M1/M2、B0–B3、Sealed、Probation 与生产采用均禁止。
- 恶意 Host TCB 对系统根内新 Runtime Closure 的重签不在当前威胁模型内。
- Base+Delta 旧 v1 Fixture 迁移、`build_fixtures.py` 进一步拆分和测试税优化均后置。
- g8 Formal root 和 Runtime Bundle 只在当前冻结环境内可复算；跨 Host 行为等价仍不在当前主张内。

## Knowledge Promotion

| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| not-needed | none | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | 长期合同已在 Hardening 规格、v2 Schema/Authority 与测试中；Task11 digest/资源数据是执行证据，不进入 starter template |
