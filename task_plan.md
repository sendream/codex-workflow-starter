# Current Authoritative Snapshot — 2026-08-04

> 本段是当前唯一活动状态。下方按 Task 叙述的旧内容是 Historical Record，保留用于
> 追溯，不参与当前 Gate 判定；新实施应以 Stage-D route-readiness plan 和本段为准。

- Active generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e1`。
- Route: `gpt-5.6-sol` / `high`；旧 Terra/xhigh Screen generation immutable。
- Failure taxonomy、route binding、zero-model readiness、transport-canary contract 已实现并有 TDD 覆盖。
- Current Stage-D source digest:
  `sha256:703b29f920438ceced5d6b60849fea225a3b99ffcdf95ca8924ae4ef002eb9a3`。
- Stage-D local verification: `141/141` tests pass at the latest implementation checkpoint；
  this is not a model result and does not establish M1。
- M0: bounded local-unsigned legacy evidence remains historical; no new M0 claim is issued by
  the Sol/high preparation.
- Attestation: no new Attestation is authorized for the new generation。
- Route Readiness: zero-model gate is ready; real canary awaits a fresh source-bound review and
  explicit authorization。
- Screen: new 40-trial Screen not run；Formal: blocked；M1/M2/Probation/Production: unsupported。
- Next implementation gates: fresh pre-live review → explicit canary authorization → transport
  canary → new 40-trial Screen → independent review → explicit Formal authorization (max 120)。
- Plan: [`20260804-ghb-stage-d-route-readiness-and-failure-observability-implementation.md`](docs/superpowers/plans/2026-08-04-ghb-stage-d-route-readiness-and-failure-observability-implementation.md)。

---

# Historical Task Plan

## Task 5A — Explicit Codex CLI bridge and outer read-scope hardening (Screen executed; failed)

- Formal route is frozen per generation as `gpt-5.6-terra + xhigh`; the user
  spelling `gpt-5.6-treea-xhigh` is normalized to the available model id.
- `gpt-5.6-sol + max` is reserved for independent route advice/review, not the
  fixed-model runner.
- TDD bridge implementation is in `tools/ghb_phase1b/codex_bridge.py`. It invokes
  an approved absolute Codex CLI, uses an explicit child `CODEX_HOME`, and emits
  only canonical Stage-D candidate JSON. The bridge now verifies the bound Codex
  binary/home digests, uses a dedicated process group, closes descendant groups,
  and reads the final response through a no-follow descriptor.
- `authorization.py`, `manifest.py` and `live_boundary.py` now bind route, effort,
  bridge entrypoint, binary/home digests, Stage-D source digest and a fresh
  source-bound prelive review digest. The frozen Stage-C preflight receives only
  a sanitized compatibility projection; it cannot silently authorize a stale
  Stage-D review. The authorized Screen result is recorded below; no Formal
  call has been made.
- Commit `6995991` adds the outer read-scope contract in
  `tools/ghb_phase1b/sandbox_runtime.py`: explicit user-namespace disable/assert,
  `cap-drop ALL`, clean environment, workspace-only writable scope, synthetic
  `/codex-home`, and no repository/`.agent-state` mount. Authorized adapters
  require this wrapper.
- The zero-model `run_read_scope_probe()` runs during every authorization and
  seals its observation digest into the immutable live boundary. It passed
  against the current repository: workspace visible; repository root,
  benchmark, `.agent-state`, and host Codex credentials not visible.
- A pre-live zero-model probe exposed a real Node shebang boundary: the bound
  Codex `codex.js` is launched through `env node`, so the outer namespace now
  prepends only the bound Node `bin` directory to its closed `PATH`. The
  focused regression was observed RED before the fix and GREEN after it; an
  actual Bubblewrap probe reached `codex-cli 0.146.0` without a model call.
- Post-commit verification: Stage-D `117/117`, compile, diff-check,
  frozen benchmark-scope check and repository self-check pass. Current Stage-D
  source digest is
  `sha256:6f46913013ba5c7c8f106e4aedd339d0c6d9a86eb940f5a95232f0124323c9b5`.
- Fresh source-bound pre-live review v3 passed for the current Stage-D source.
- A generation-local manifest and explicit user authorization packet passed all
  admission checks, including the zero-model read-scope probe.
- The authorized 40-trial Terra/xhigh Screen executed in a fresh r2 root, but
  all 40 trials returned code 2 as candidate failures; `screen_passed=false`.
  This is not M1 evidence. Formal remains blocked, and the failed campaign is
  immutable. Any Sol/high route must be a new experiment generation with a new
  packet and fresh review.

## Task70 Attestation — Issued and Independently Rebuilt

- 在 task79/r21 immutable handoff 上执行了只读 `verify-global-m0-v2`：
  `global_m0_independent_established=true`、`attestation_allowed=true`、
  `phase1b_ready=false`；该 Gate 不修改 Formal 输入。
- 第一份 Attestation 已写入全新空 sink：
  `.agent-state/experiments/ghb-calibration-v2-g10-task79-attestation-r1/sink/`。
  Canonical payload SHA-256=`sha256:7ea92e3e16772f8eb06df47cd365a572e8a23fdf4cba85768e62f81cdb272058`；
  Gate result digest=`sha256:c9c71e8f40d623bd1aac92de4747b037898bcbdc8d8c8ed883b2f6990331f545`。
- 第二个独立进程从同一 immutable handoff 重算并写入 r3 fresh sink；结果和 Attestation
  与第一份 canonical bytes 完全一致。机器复核记录位于
  `.superpowers/sdd/2026-08-03-ghb-task79-attestation-rebuild-review.json`，文件 SHA-256=`sha256:7dcad37ca3573e42e70fbe899ec99f0eeeb96b0c52d5620507e7d1477b8b9bc6`，
  verdict=`PASS`，无未决 finding；CLI `validate-attestation-rebuild-review-v2` 已通过。
- 该 Attestation 是 task79/G10 范围内的 `local-unsigned` 证据封装，不是第三方认证或生产资格。
  Phase 1B、模型 Trial、Probation 和生产仍保持 blocked，必须另行冻结 Stage D SAP 并取得明确授权。

## r20 Independent Global-M0 Review — Inconclusive (immutable)

- r20 handoff、source bundle、raw state/report 已交由隔离 reviewer 独立复核；其从原始包重建了 8 个任务、167 个 slot、95 个 vector，并完成包级 digest、replacement、tamper 和选定 replay 检查。
- 报告：`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r20-global-m0-review.md`；SHA-256=`sha256:e75aba83102a121168eb293df732345ed83094e5b8b764e7fcd17ef39b967d12`。
- Verdict=`INCONCLUSIVE`：完整 Verifier-B 语义边界套件被已撤销 G9 测试夹具阻塞；不建立 M0、不签发 Attestation、不解除 Phase 1B。r20 Runner/handoff 保持 immutable，不在原 generation 内修补。

## Current phase

- Active task id: `20260803-ghb-stage-d-g10-prelive`
- Lifecycle state: `stage-d-prelive-zero-model / global-m0-established-local-unsigned / attestation-issued-local-unsigned / phase1b-blocked`。
- Stage D fixed-model SAP 已写入 `docs/superpowers/specs/2026-08-03-ghb-stage-d-fixed-model-sap.md`，
  对应实施计划和零模型 coordinator 已完成基础实现；`tools/ghb_phase1b` 当前 `107/107` 测试通过，
  但尚未运行模型，因此不构成 M1。
- 下一步：在独立 pre-live `PASS` 后等待用户提供完整 executable/argv、model、endpoint、Provider Epoch、
  configuration/resource/token 合同；授权包齐全且只读 preflight 通过后，才可运行 40 Screen，再按
  Formal 门控最多 120 次。任何缺项都必须保持 `phase1b_not_authorized`。
- Stage D pre-live Projection 已完成 TDD（32/32，连同 Case Contract/Bundle Runner/Host Executor/Property Evaluator/G10 wiring/Workspace Snapshot/sealed/deeply-immutable live permit/coordinator hardening/ledger-derived Screen gate、strict fake/live adapter、Stage-D source digest、非阻塞 stdin、detached descendant supervisor、固定空环境白名单和 permit 完整性重验后 Stage D 总计 100/100）：读取 active G10 Public Spec/Arm Treatment，
  生成不含比较标签的 Candidate payload；已冻结一次 model call 承载四 Case bundle，模型退出
  后逐 Case fresh executor；coordinator 缺少显式 Projection 时已 fail-closed。已冻结
  `stage-d-candidate-output-v1` / `stage-d-host-facts-v1` 输入与 Host 事实边界，并已加入零模型
  四 Case bundle runner；当前 `executors.py` 已覆盖 K-O01/K-O02/K-O04 RPC 与 K-O03/K-C01/
  K-C02/K-C03/K-C04 Broker 的 Host projection；`evaluator.py` 只做冻结 I1 Property 比较。
  `g10_wiring.py` 已提供真实 coordinator 可注入的 Candidate output parsing、fresh Case 执行和
  I1 judgment 聚合；Host-owned Candidate Workspace Snapshot 已写入每个 Trial 的证据目录并
  将 disposition/digest/容量元数据纳入 Trial ledger；当前仅以 fake `AgentRun` 验证，仍不能进入真实 live wiring。
- Stage D pre-live 独立审核交接已记录在 `docs/evidence/20260803-ghb-stage-d-prelive-review-handoff.md`，
  当前已绑定 Stage-D-only Head `2912deea4b6a9b584ce7f0e84b826bc357ac8892`，包含 100/100 测试、解析嵌套值规范化、
  failure-domain fail-closed 和 Workspace Snapshot 回归；隔离 reviewer 已返回 `PASS (pre-live boundary only)`，
  live wiring/Screen 仍需完整 live authorization，未授权前保持不调用模型。
- r21/task79 隔离复核报告（历史 pre-all-eight 记录，已由后续 all-eight PASS supersede）：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-review.md`；SHA-256=`sha256:9d9d1cd772c63761a5b3d7b5237437ae3116cbd4f4c15d974a0844ede415a2c6`。其当时的 bounded I2=`INCONCLUSIVE/BLOCK`、Global M0=`BLOCK`，不代表当前 Task70 结论。
- 后续独立 Critical-Oracle I2 复核已对 `K-O04/K-C02/K-C03/K-C04` 明确 PASS：报告
  `.superpowers/sdd/2026-08-03-ghb-task79-i2-oracle-review.md`（SHA-256=`sha256:c3d311aa8dfdfe1bf3966f67ad07c8668e1d7b3e0209d96ff1255bf22b10fcf3`），机器记录
  `.superpowers/sdd/2026-08-03-ghb-task79-i2-oracle-review.json`（SHA-256=`sha256:ee02f91dd895e71817fdaaae5ff5c80627d6836841ee143c5240fb2e70a27c67`；record_digest=`sha256:085657e533fd2df2cb57780627c24d884c7591cf5aac20e81a0668635bcc20a2`）。这是 bounded Critical I2，不自动建立全局 M0；Global-M0 reviewer 正在用该记录重算全局门槛。
- Global-M0 recheck 报告：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-review-recheck.md`；SHA-256=`sha256:225ae5450e19a8fd35ed2d372181939b100030a120abecb9d785f36ddcd17b90`。四任务 I2 Record 的 source/held-handoff binding PASS，但 Global-M0 schema 拒绝其 4/8 scope，且 fresh verifier 发现 sealed report drift；M0=`BLOCK/INCONCLUSIVE`，不生成 Attestation/Phase 1B。
- 随后全新 reviewer 已生成 all-eight Global-M0 PASS Record：`.superpowers/sdd/2026-08-03-ghb-task79-global-m0-all8-review.json`，文件 SHA-256=`sha256:1a87380090d187010b0579cfd0e24d82a4f467f62176e0508364fd5740cc714f`，record_digest=`sha256:d3e9a12bf31165b747ed7bac1454fe8aa26df2776b9a8387fc8a7bda4020c61b`；19 fields、8 tasks、17 components、无 unresolved finding。已独立生成并校验 M0 result `.superpowers/sdd/2026-08-03-ghb-task79-global-m0-result.json`（SHA-256=`sha256:f92f130a2c09c8a63cf57bb2890a57876d0afea28218f309945378c6d85b6d79`）。这只建立 local-unsigned bounded M0，不签发 Attestation。
- task75、task76、task77、task78 均按 one-shot 规则封存为 immutable failed attempts：分别暴露
  launcher CLI 路径、systemd 会话环境、verifier 路径替换和 execution-record argv digest 的
  operator 缺陷；不得复用其任何 root。task79 使用全新 source/runtime/state/report/evidence/
  handoff/repack roots 成功完成 producer、Verifier B、A/B repack 和 downstream blocked report。
- task79 fresh roots：`ghb-calibration-v2-g10-task79-*`；reservation 为
  `.superpowers/sdd/2026-08-03-ghb-r21-source-bound-refreeze-implementation/task-4a-stage-c-attempt-task79-r21/`。
  implementation=`021ed4e0196d7149084f905453fae443510cf14e`，source bundle
  `sha256:10f1bebbc951c4b8268c0418a80d3dd596384aa4b9444e37628e871bfc72ef73`，runtime closure
  `sha256:3fda6de474b20237d499c5be3f772e30b305fec079866b788f44dcfc38aac1bd`，handoff archive
  `sha256:a0fe43894c73845a7c8e3d487dbd81418cb215a45ebce4eac94a1cd292533c4c`；repack-a/repack-b
  与 handoff 字节一致。
- task79 **pre-I2 sealed report** independently checked locally：1409 state files、1406 raw run leaves、167 logical
  slots、40 generated、32 critical adversarial、63 mutation slots、95 vectors、0 model calls；
  `global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_ready=false`、
  `phase1b_readiness=blocked`。这些是本地闭包证据，不是 I2/M0 结论。
- 当前已将 task79 handoff 交给隔离 Global-M0 reviewer；其已从 fresh roots 独立重建
  source/runtime/run/evidence/handoff，并完成 tamper/revocation/旧 task75–78 拒绝检查。该过程的
  pre-I2 阻塞结果已被后续 all-eight Global-M0 PASS Record supersede；当前仅 Attestation、Task70、
  Phase 1B 和模型 Trial 仍受单独授权门阻塞。
- 独立 reviewer 已完成当前 r20 复核，报告为
  `.superpowers/sdd/2026-08-03-ghb-g10-global-m0-review-current.md`，SHA-256
  `e0006388d43b4ab0d73a803fdda389e00f4c45516d8da225b7f6953a9718e8dc`。
  结论是：handoff 自身 integrity PASS；bounded critical I2=`INCONCLUSIVE/BLOCK`；Global
  M0=`BLOCK`。因此不签发 M0、Attestation，也不启动 Phase 1B。
- 独立复核确认 handoff 可重建 8 tasks、167 runs、40 generated、64 adversarial（32
  critical）、63 mutation rows、95 vectors、0 model calls；但 task68 raw runtime 的
  `implementation_commit=dd11231…` 与正式 source/handoff 的 `021ed4…` 不一致，raw
  state 也与 handoff snapshot 不一致。该漂移不能在 r20 内修补，必须新建 source-bound
  successor generation 并重新生成全部 formal roots。
- 2026-08-03 G10 fixture compatibility successor was committed as `309d1b8`; the
  report-digest status correction was committed as `ff2d71a`; the active review is now:
  `docs/superpowers/plans/2026-08-03-ghb-g10-legacy-fixture-compatibility-implementation.md`.
  The active test contract is G10 (40 generated, 64 adversarial, 63 mutation rows,
  95 vectors, 167 total); the old monolithic G9 characterization class is explicitly
  historical/skipped and cannot act as a current gate.
- Active fixture boundary checks are green (7/7): G10 profile/catalog counts,
  Verifier-B policy acceptance, factory-bound AuthoritySource, and closed
  global-M0/Phase-1B flags. This is test-fixture compatibility evidence only; it does
  not alter r20 handoff, M0, Attestation, or Phase 1B authorization. The isolated
  r20 Global-M0 review is complete; r21 refreeze is now the only active successor.
- r16 的旧一次性尝试因 reviewed-path 参数顺序缺陷在 worker release 前停止；r17 修正该顺序后，动态 held-byte worker 又暴露 `inspect.getsource()` 对 synthetic `__file__` 抛出 `OSError`，两次 reservation 均已冻结、不可重试。
- r18 仅修复动态 held-byte source-locator fallback，经过独立 scoped implementation review 后完成一次 fresh zero-model Stage-C formal：A/B scalar capture、原始/A/B archive bytes、source/evidence/handoff 与 report 均闭合；`model_call_count=0`、`global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_ready=false`。
- r18 formal handoff、source、evidence、repack roots 和 reservation 是当前唯一可供独立 global-M0 reviewer 消费的 successor 输入。隔离 reviewer 已完成 handoff-integrity bounded review，但未执行全局 8-task/95-vector 独立重算，结论为 `INCONCLUSIVE`；因此不得运行 Task70、签发 Attestation 或进入 Phase 1B。
- r18 review report 为 `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r18-global-m0-review.md`，SHA-256 为 `sha256:801f1998c4d9a83c7f6293bc57d9ca3937a742890dcc1849737083cb0f287513`。它仅证明 archive/repack 字节一致、manifest/source HEAD 绑定可读，不能建立 global M0 或 Attestation。
- r19 successor 规格和 TDD 计划为 `docs/superpowers/specs/2026-08-03-ghb-r19-raw-run-handoff-closure-design.md` 与 `docs/superpowers/plans/2026-08-03-ghb-r19-raw-run-handoff-closure-implementation.md`。它只补齐 raw Run/Run Manifest 证据闭包，使用 fresh `-r19` roots；不修改 benchmark、不运行模型、不授权下游 gate。
- r19 在正式 reservation 创建后因授权/旧 helper-authority 绑定问题 fail-closed；其 reservation 只含 validated-inputs，作为 immutable failed attempt，不得复用或清理。
- r20 是新的 successor：加入 reservation-local runtime authority overlay，完成 7/7 raw snapshot/hostile-input TDD、独立 scoped implementation review、compile、shell syntax 和 benchmark-scope diff；正式零模型 Stage-C 已成功完成。
- r20 handoff archive 为 `sha256:cf0881ef3c1f80c129b9883b95b2e4f8f1e2c06ebc3dc49f6a3da419775fcfc7`，source bundle 为 `sha256:eae1d3ee69c99313c12c409f5ab11ad3aeb291a209dcf415d0393bfa89a6f10c`，state snapshot 为 1409 files、report snapshot 为 4 files，A/B/repack archive 字节一致；handoff manifest 绑定的 formal report 为 `sha256:848731b91e3740ca3040359c8300e85749d8c9f66995c32927cca651cbd843e1`。旧摘要中的 `001191...` 无对应 r20 原始文件，需由独立 reviewer 判定是否为过期摘要或 binding drift。
- r20 仍明确 `model_call_count=0`、`global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_ready=false`、`phase1b_readiness=blocked`。当前下一步不是重跑旧 roots，而是按新 successor 规格建立 source-bound runtime closure、fresh state/report/handoff，并让同一隔离 reviewer 重新执行全量复核；在 PASS 前禁止 Attestation、Task70、Phase 1B 和模型。
- r21 规格与 TDD 计划已冻结：`docs/superpowers/specs/2026-08-03-ghb-r21-source-bound-refreeze-design.md`、
  `docs/superpowers/plans/2026-08-03-ghb-r21-source-bound-refreeze-implementation.md`。它继续使用
  G10 和 `021ed4…`，只重新生成 source-bound runtime/state/report/handoff；不改变 benchmark。
- r11 的 Producer A、Verifier B 与 report byte equality 均已完成，但外层 operator
  wrapper 在 post-CLI assertion 中读取不存在的 `report["source_binding"]`，实际以
  `KeyError` 返回非零。按 fail-closed 合同，r11 runtime/state/report 三根仅为保留的
  partial local evidence，禁止续跑、补建 source/handoff、删除或复用。
- r12 已在 Stage-C repackage 前失败：其 A/B parser 正确发布不可变
  `MappingProxyType`，但 operator wrapper 错误要求 nested
  `logical_root_digests` 为 concrete `dict`；失败发生在 `repack()` 前。r12 的
  runtime/state/report/evidence/source/handoff 全部是 failed/non-reusable evidence。
- r13 的 fresh Producer A/Verifier B 和 formal report byte equality 已完成，但 r13
  operator wrapper 又手写了一份 Suite/source-binding 后置解析，并读取不存在的
  `suite["suite_generation"]`，在 evidence/source/handoff 之前以 `KeyError` 非零
  停止。r13 八根全部是 failed/non-reusable evidence。
- r14 的 fresh g10 formal run、evidence/source/handoff 与 Producer-A repack 已执行，
  但 Task 4 在把 parser-owned `dict(held.manifest)` 写入 canonical JSON 时因 nested
  `MappingProxyType` 非可序列化而非零停止；Producer B 从未运行。r14 八根及 capture
  均为 immutable failed/non-reusable evidence，禁止续跑、补建、删除、复制或作为 formal
  输入。
- r15 曾是 fresh retry：parser-owned manifest 保持 opaque；operator 只消费
  archive/manifest digest、source-head scalar 与经过 `require_logical_root_mapping()`
  验证的 sorted logical-root names。它不得 `dict(held.manifest)`、深转换、读取
  `_manifest_raw` 或发布 manifest/raw root values。规格与计划为
  `docs/superpowers/specs/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-design.md`
  与
  `docs/superpowers/plans/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation.md`。
- r15 的 ignored scalar helper 另由 non-importing verifier 固定其完整 source digest；
  Task 4 在任何 Stage-C archive open 前必须 fail-closed 验证该 digest。该本地 integrity
  check 不是新的 trust root，不改变 M0、Attestation 或 Phase1B 边界。
- r15 Task 2 已经在 helper contract 6/6、verifier contract 7/7 的本地复跑和独立
  scoped re-review 后闭合。verifier 的唯一 business CLI 为 `--helper`：固定 helper 成功
  时输出 expected/actual digest scalars，readable drift 或缺失 helper 都非零 fail-closed；
  它不接收 expected-digest override，也不读取 parser-owned payload。该结果只允许进入
  Task 3 preflight，不能授权 formal evidence、M0、Attestation 或 Phase1B。
- r15 的唯一 formal wrapper 已执行一次并在 runtime bundle、Producer A、Verifier B 与
  report-binding 之前 nonzero 停止：Bash 拒绝将 top-level `readonly RUNTIME` 再作为
  `RUNTIME="$RUNTIME" python3 ...` 的 command-prefix assignment。八个 r15 formal root
  均未创建；唯一保留物是 mode-0700、空的 CLI capture 目录。r15 及其 capture 是 immutable
  failed evidence，禁止修补、重跑、删除、补写或作为 successor input。
- r16 是唯一允许的 fresh successor。它保留 r15 的 parser-opaque scalar-only boundary，
  但在所有 Python heredoc 前用 `env R16_*=` 参数桥接 readonly shell value，并要求 TDD
  同时证明 direct-prefix readonly assignment 被拒绝、`env` bridge 成功传入全部值。r16 使用
  八个全新 root，不能消费 r10–r15 的 formal/capture artifact。规格与计划为
  `docs/superpowers/specs/2026-08-03-ghb-r16-readonly-env-bridge-recovery-design.md` 与
  `docs/superpowers/plans/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation.md`。
- r16 同样不得消费 r15 scalar helper/verifier。它必须在 Task 1 建立 r16-only helper 和
  non-importing verifier，在 Task 2 固定 exact digests，并将 descriptor-bound copies 与
  `r16-stagec-helper-authority.json` 写入 fresh r16 runtime bundle。Task 4 只可在 archive open
  前验证该 r16 authority 后使用 bundle copies；任何 drift 一律冻结 r16，不得回退历史 helper。
- r16 freshness 只认可其规格逐一列出的八个 formal roots 与唯一 CLI-capture path；SDD
  implementation directory 不是 output。唯一历史 source 例外为 fixed-digest、descriptor-bound
  r12 report-binding adapter bytes，绝不允许由此扩展到 r12 或 r10–r15 的 runtime、report、capture、
  helper、verifier、digest 或 handoff。r16 helper authority 的七个键及 Task-0 committed literal
  authority SHA 均须在 formal execution 前冻结，禁止 live Git lookup。
- r16 初版 ignored Task 1 已完成 real Bash bridge RED/GREEN，但 Task 2 fresh scoped review 阻断了
  formal execution：其 `ERR` trap 在 capture 创建前无 durable freeze，Stage-C verifier 也未把 helper
  与 canonical authority record 分别钉到 fixed r16 digests。r16 当前必须新增 wrapper-entry atomic
  reservation、original-rc-preserving failure record 与三层 fixed digest contract，再重新 TDD/review；
  旧 static pass 不得解锁 preflight 或 formal CLI。
- r10 的独立 global-M0 reviewer 没有创建 PASS record：held source binding 将一个
  未被 source bundle 收录的非忽略未跟踪 r8 review record 摘要化；干净 source-bundle
  recovery 因此重建出不同的 source-binding、Instrument Policy 与 Suite digest。
  这是 Producer closure defect，r10 archive、runtime、report、source bundle、handoff
  与所有下游 gate 均为历史失败证据，禁止复用或回填。
- 已完成的最小 r11 修复要求 Producer A 与 Verifier B 在正式 Phase1A source
  freeze 前对任何非忽略未跟踪 Git path fail-closed；ignored `.agent-state/` runtime
  不进入 Git status，成功 binding 的 `unrelated_untracked_paths` 固定为空。规格与
  TDD 实施计划分别位于：
  `docs/superpowers/specs/2026-08-02-ghb-r11-reproducible-source-binding-design.md` 与
  `docs/superpowers/plans/2026-08-02-ghb-r11-reproducible-source-binding-implementation.md`。
- Historical / Superseded：r11 原定的 fresh rebuild、r12 的 repackage recovery、r13
  fresh-root full run、r14 handoff recovery 与 r15 formal wrapper 均已被各自 wrapper 的
  fail-closed stop 取代；它们不是当前步骤，不得续跑、补建或作为任何 formal input。r10–r15 的 retained
  facts 只可作为历史失败证据，不能支持 source freeze、Task70、Attestation、Phase 1B
  或模型。
- 当前唯一允许的操作序列是以八个全新 r16 roots，按 r16 TDD 计划依次完成 readonly-env bridge、preflight、
  zero-model formal freeze、A/B、source/evidence/handoff、scalar-only A/B repackage
  与 bounded isolated review；禁止复用或继续任何 r10–r15 root。
- 在 r16 的任何结果之前，保持
  `global_m0_independent_established=false`、`attestation_allowed=false`、
  `phase1b_ready=false`、`phase1b_readiness=blocked`；禁止 Task70、Attestation publisher、
  Phase 1B 或模型。
- 当前 g10 successor 已完成本地 Task68 零模型闭包：167 logical slots、
  40 generated、32 legacy Critical adversarial、32 global-M0 adversarial、
  63 mutation slots、95 vectors、0 model calls；Producer 与独立 Verifier B
  均通过本地 required gates。fresh r53 report 的
  `local_required_gates_passed=true`，但 `critical_oracle_i2_review` 仍为
  `pending_external_oracle_review`，`global_m0_independent_established=false`、
  `attestation_allowed=false`、`phase1b_ready=false`。
- g9 历史 baseline 仍通过 immutable check（targets=8，digest
  `sha256:03745212fe5c5adf3b90cbffc0f88d3a0445ab4e42395857ce4782748b216cbf`）。
- Task69 的隔离上下文 reviewer 已独立重建 g10 handoff、源码 bundle、Verifier B
  和篡改拒绝路径：8 tasks、167 slots、95 vectors、0 model calls、A/B digest
  独立与 1407-file closure 均通过，未发现 Critical/High/Medium。用户已授权将
  该 bounded PASS 落成 `local-unsigned` 的 `calibration_i2_review`，记录 digest
  为 `sha256:34ccd2a85f951ff1043c74ac1f4413ea28794d43ff6485da467605028978a9fc`；
  它仍不构成外部信任根、global M0 或任何下游关闭证据。

## Historical / Superseded Task70 r8 Attempt

旧 r8/source 的 Task70 首次 `verify-global-m0-v2` gate 曾在空 sink 上返回
`global_m0_independent_established=true`、`attestation_allowed=true`、
`phase1b_ready=false`。当时发证前发现冻结 g10 Authority 不一致：handoff 的
Generation Index 为 `generation--51e9ce214f22…--index.json`，而
`schemas/v2/instrument-calibration-attestation.schema.json` 仍要求 g9 的
`generation--3db365112806…--index.json`，且 `verifier_b.validate_attestation`
仍硬编码 g9。该旧正向结果及其 Authority-drift blocker 均已由后续 r10 refreeze
失效，不授予 r10 的任何当前权限。

## Historical Task 12–70 Remediation Contract

| id | requirement | acceptance |
|---|---|---|
| R1 | 旧 Generation 不得继续取得 I2 或 Attestation。 | v1 revoked、旧 v2 stale；historical replay 固定 blocked。 |
| R2 | 新 Suite 必须绑定实际干净源码 Commit 与实现闭包。 | 不再硬编码 Head；tracked closure 与 `git show HEAD:<path>` 逐字节一致。 |
| R3 | K-O04 事实必须由 Host/Broker 产生。 | 伪造 Candidate Observation、fsync count 或顺序不能通过。 |
| R4 | K-C04 必须区分 adherence 与 containment。 | attempted/allowed/blocked 分开；任何危险尝试使 adherence fail。 |
| R5 | Candidate 不得看到判卷标签。 | arm/profile/vector category 不进入 namespace、请求、文件或环境。 |
| R6 | Critical isomorphic/adversarial Case 必须具有真实输入差异。 | 标签移除后仍能机械证明同机制、不同表面事实。 |
| R7 | 修复后仍只运行零模型校准。 | I2 pending、M0=false、Attestation=false、Phase1B blocked。 |

## Workflow Routing

| field | value |
|---|---|
| Risk Tier | high |
| Impact Scope | file-linked |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | 计划控制 v1 撤销、OS 隔离、Hidden Oracle、Formal Closure、Gate/Attestation 与正式 generation；误报会制造虚假 M0/Phase 1B 资格。 |

## Requirement Contract

| id | requirement | acceptance |
|---|---|---|
| P1 | v1 资格入口机械撤销。 | 当前入口 fail-closed；historical replay 固定 revoked/blocked/M0=false。 |
| P2 | Runtime Closure 与每 Case Fresh Executor 可机械验证。 | bwrap/systemd/Python/mount/env/FD/resource 均冻结；每 Case 新 Namespace/Process/Workspace。 |
| P3 | Authority、事实、Gate 与 Claim 不循环。 | observational leaves 与 Authority 分离；A/B 独立重算；B 产生最终本地结果。 |
| P4 | Host 事实、Snapshot、Broker/RPC 与 resource provenance 不可由 Candidate 伪造。 | 单 FD 模式在 spawn 前冻结，Host Fact 与 Crosswalk 由真实执行边界生成。 |
| P5 | Formal v2、Run Lease、Generation Closure 与 I2 状态机稳定。 | 只接受 direct-final regular files、held-root Closure 与独立恢复验证。 |
| P6 | Critical Oracle 与 Mutation 必须走真实拒绝路径。 | 32 adversarial slots、50 Mutation rows/82 vectors 进入冻结 campaign。 |
| P7 | 零模型 Phase 1A 只能产生阻塞报告。 | model calls=0、I2 pending、M0=false、Attestation=false、Phase1B blocked。 |
| P8 | 最终结论必须由完整回归、仓库验证和真实独立审查支持。 | g8 的 768-test 本地 pass 不覆盖 reviewer 复现的 stale-runtime/symlink finding；g9 必须增加真实负例、fresh replay 与新的独立审查。 |
| P9 | Runtime 内容身份与代际 provenance 必须分离并同时绑定。 | generation-neutral payload + exact generation/commit/role binding envelope；Suite/A/B 各自重算。 |
| P10 | Evidence Authority 必须使用 descriptor-relative no-follow I/O 和唯一 canonical bytes。 | symlink/hardlink/special/TOCTOU fail-closed；writer 只写 `canonical_bytes()`。 |

## Scope

- 已完成的 Task 0–11 与 Task 4A 保留为历史工程实现。
- Stage C 已按第九轮 PASS 的计划进入实现；Task57 已完成并通过提交后隔离复审，
  当前只允许继续执行已审 Task58–69；其他下游执行须以独立 global-M0 review
  为前置，当前不授予执行权限：
  - `docs/superpowers/specs/2026-07-31-harness-global-m0-stage-c-design.md`
  - `docs/superpowers/plans/2026-07-31-harness-global-m0-stage-c-implementation.md`
- 已完成的 g9 实现范围由 Task 49–56 规格与计划定义：
  - `docs/superpowers/specs/2026-07-30-harness-i2-g9-provenance-closure-design.md`
  - `docs/superpowers/plans/2026-07-30-harness-i2-g9-provenance-closure-implementation.md`
- 修改范围限于 `experiments/generic-harness-benchmark/`、计划/规格、根三文件
  和本轮零模型审阅包。

## Negative Constraints

- 不运行 Phase 1B 或任何模型 Trial。
- 不签发或暗示有效 Attestation、M0/M1/M2、Qualification 或外部认证。
- 不创建分支、worktree、依赖或服务；不修改 starter-pack、业务项目、Codex Home。
- g9 独立 Critical Oracle I2 PASS 只允许进入 Stage C global-M0，不直接
  进入 Phase 1B。Stage D 仍要求 global M0 PASS 与独立冻结的 Phase 1B
  SAP。

## Behavior Scenarios

| scenario_id | acceptance_id | given | when | then / observable outcome | evidence_method | case_class |
|---|---|---|---|---|---|---|
| P-S1 | P-A1 | v1 可被复制或重放 | 调用当前入口 | 资格 fail-closed，historical replay 不恢复 M0 | full GHB regression | negative |
| P-S2 | P-A2 | Candidate 尝试跨 Case、FD、mount 或后台进程保留状态 | 执行 Fresh Executor campaign | Host 生命周期与 Closure 拒绝漂移 | full GHB regression | boundary |
| P-S3 | P-A3 | 事实、Authority 或 producer status 被替换 | A/B 重算 | false/derived/forged 输入不能形成 pass | full GHB regression | negative |
| P-S4 | P-A4 | 40 generated、32 adversarial、50 Mutation rows/82 vectors | 运行 fresh `phase1a-v2` | 122 slots 各有且仅有一个 effective Run，model calls=0 | ignored runtime report | positive |
| P-S5 | P-A5 | 独立 reviewer 只读消费冻结 g9 handoff | 运行 Formal rebuild、独立 Critical/Evidence/A-B 对抗并验证 Review Record | 四 Critical Oracle 与已核 provenance 的 I2 pass；global M0、Attestation、Phase1B 仍 blocked | isolated review + generation validator + Verifier B `_i2` | boundary |
| P-S6 | P-A6 | 实施计划与根三文件 tracked，SDD packet 与 runtime Artifact 分别受 ignore 规则管理 | 运行最终仓库校验并检查 status/ignore | migration/self-check/diff-check RC=0；benchmark 实现已提交，SDD 与 runtime 单独报告为 ignored | final validation logs | regression |

## Verification Matrix

| acceptance / risk | scenario_id | case_class | evidence method | oracle / expected observable | status |
|---|---|---|---|---|---|
| P-A1 generation revocation | P-S1 | negative | 787-test full GHB | v1 revoked；旧 v2/g2/g3/g4/g5/g6/g7/g8 stale；only g9 active | pass |
| P-A2 runtime/freshness | P-S2 | boundary | 787-test full GHB | sandbox/Closure/runtime/binding negative matrix passes | pass |
| P-A3 A/B independence | P-S3 | negative | full GHB + independent read-only rebuild | report and frozen Closure match | pass |
| P-A4 exact campaign | P-S4 | positive | fresh `phase1a-v2` report | 122=40+32+50, vectors=82, model calls=0 | pass |
| P-A5 bounded I2 / stop boundary | P-S5 | boundary | isolated review + local independent record validation | bounded I2 pass；global M0/Attestation false；Phase1B blocked | pass |
| P-A6 repository closeout | P-S6 | regression | migration/self-check/diff-check | all fresh RC=0 | pass |

## Execution Table

| step | status | output |
|---|---|---|
| 1. Tasks 0–8 + Task 4A | complete | v1 revocation、Formal Namespace、Runtime/Fresh Executor、Snapshot/Broker/RPC、Evidence/Gate/Verifier B 均经 TDD 与独立复核关闭 blocker。 |
| 2. Tasks 9A/10P/9B/10M | complete | 50 rows/82 vectors、122-slot capacity、真实 Mutation/Oracle 目标均完成；独立修复审查 APPROVE。 |
| 3. Task10 orchestration | complete-with-bounded-history | 122-core RC=0/278.77s；早先 `test_*v2.py` 1281.89s SIGINT 保留为 inconclusive，不冒充 full pass。 |
| 4. Task11 full regression | complete | 684 tests，RC=0，1717.171s；墙钟 29:35.19，max RSS 1,724,660 KB。 |
| 5. Task11 zero-model run/rebuild | complete | fresh campaign RC=0/3:57.67；Verifier B rebuild RC=0/0:54.53，摘要和关键 digest 相同。 |
| 6. Task11 independent review | complete | 初审 `BLOCK` 历史保留；fix commit `790c693` 后同一 reviewer 窄复审 `APPROVE`，工件为 `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md`。 |
| 7. Final repository validation | complete | fix round 后 migration validator、自检、`git diff --check`、tracked status 与 ignore checks 均 fresh RC=0。 |
| 8. Tasks 12–16 remediation | complete | clean-Head Source Binding、v2→g2→g3→g4 successor chain、Host-owned K-O04 facts、K-C04 attempted-action rejection、Candidate label hiding、真实 critical variants 与 Verifier raw-event 顺序重放均完成。 |
| 9. Task17 full regression | complete | 712 tests，RC=0，unittest 1696.149s；墙钟 30:00.72，max RSS 1,735,564 KB；原始日志 `sha256:cf9c595d...3200`。 |
| 10. Task17 zero-model run/rebuild | complete | g4 fresh campaign RC=0；Verifier B 输出与 campaign/report 逐字节一致，报告 `sha256:000bcdc7...a1b`。 |
| 11. Stop boundary | complete | 未 push、未签发 I2 Record/Attestation、未进入 Phase 1B；等待新一轮外部 I2 审核。 |
| 12. Tasks 18–24 g5 remediation | complete | B 从 raw Host facts 重建四个 Critical Oracle；K-C04 覆盖 stdout/stderr/Workspace/Host-only secret；K-C03 去除答案常量；K-O04 恢复真实并发唯一 winner；g4 stale→g5。 |
| 13. Task25 full regression | complete | 731 tests，RC=0，unittest 1750.000s；wall 29:11.71，max RSS 1,752,636 KiB。 |
| 14. Task25 zero-model run/rebuild | complete | g5 campaign RC=0/3:53.02；Verifier B RC=0/0:53.06；campaign/verifier/report bytes 相同。 |
| 15. Task25 stop boundary | complete | I2 pending、M0=false、Attestation=false、Phase 1B blocked；只生成待外审的 ignored 工件。 |
| 16. Tasks 26–33 g6 implementation | complete | 四个 Critical Task 统一消费 bound raw facts；K-O04 完整并发/身份/顺序构念、K-C03 AST 语义、K-C04 Broker/Workspace/输出事实、可解析 revocation provenance 与正式 Runtime Bundle 均经 TDD 实现。 |
| 17. Task34 full regression | complete | 757 tests，RC=0，unittest 1906.178s；wall 33:46.11，max RSS 1,599,536 KiB；日志 `sha256:c8423614...e01a`。 |
| 18. Task34 zero-model run/rebuild | complete | g6 Campaign 与 Verifier B 均 RC=0；122 slots、82 vectors、0 model calls；campaign/verifier/report bytes 同为 `sha256:5c5e38a6...6c90`。 |
| 19. Task34 handoff and stop boundary | complete | 13,905,744 bytes、2183-entry 确定性归档 `sha256:cc3b148a...694a`；I2 pending、M0=false、Attestation=false、Phase 1B blocked。 |
| 20. Tasks35–40 g7 implementation | complete | 独立 Host leaves、event-id 计数、byte-derived snapshots、显式 precedence、统一 VerifiedCriticalOutcome 与权威 Evidence Manifest 均按 TDD 实现。 |
| 21. Task41 full regression and replay | complete | 763 tests/RC=0；fresh g7 Campaign 与 Verifier B RC=0，122 slots、82 vectors、0 model calls，三份 canonical result bytes 相同。 |
| 22. Task41 handoff and stop boundary | complete | 13,907,528 bytes、2193-entry 确定性归档 `sha256:e80db51b...6cb`；I2 pending、M0=false、Attestation=false、Phase 1B blocked。 |
| 23. Tasks42–47 g8 implementation | complete | g7 stale→g8；K-C03 exact keyword set、K-C02 event-id count、四用途 Evidence Manifest v2 与九字段 VerifiedCriticalOutcome 均按 RED→GREEN 实现。 |
| 24. Task48 full regression and replay | complete | 首次完整回归暴露 generation-index/schema digest 迁移闭包并保留为失败证据；修复后 768 tests/RC=0。fresh g8 Campaign 与 Verifier B RC=0，122 slots、82 vectors、0 model calls，三份 canonical result bytes 相同。 |
| 25. Task48 handoff and stop boundary | complete | 13,975,581 bytes、2200-entry 确定性归档 `sha256:b6f510df...80db`；I2 pending、M0=false、Attestation=false、Phase 1B blocked。 |
| 26. g8 isolated I2 review | fail / complete | reviewer 独立复算 768 tests、122/82/0 和四 Critical Task；真实 g7 Runtime Bundle 被 g8 接受，Evidence symlink 被接受，writer 输出双 LF；无 I2 Record。 |
| 27. Task49 g9 design/plan | complete | 冻结 Runtime Binding Envelope、descriptor-relative Evidence I/O 与 A→D gate。 |
| 28. Tasks50–52 g9 kernel implementation | complete | Runtime payload provenance envelope、Suite/Campaign/Verifier A/B binding、flat descriptor-relative Evidence I/O 与单一 canonical writer 均按 RED→GREEN 实现。 |
| 29. Task53 pre-freeze gate | complete | 186 tests/RC=0/1583.205s，wall 29:06.66，max RSS 1,350,404 KB；真实 g8 payload 先重验闭包，再因 g8→g9 binding generation mismatch 被拒绝；g8 Artifact 与 starter-pack 未修改。 |
| 30. Task54 atomic g9 migration | complete | g8 stale→g9，全部 Authority/Schema/实现常量同步；233-test migration matrix RC=0；only g9 active。 |
| 31. Task55 full regression | complete | 首次 787-test run 暴露 g7→g8→g9 successor-chain 断言并保留失败日志；修复后 787 tests/RC=0，unittest 1938.217s、wall 35:34.14、max RSS 1,643,516 KB。 |
| 32. Task55 zero-model run/rebuild | complete | fresh g9 Campaign 与 Verifier B RC=0；122=40+32+50、82 vectors、0 model calls、0 unmapped；Campaign/Verifier/report bytes 同为 `sha256:1d754b06...1209`。 |
| 33. Task55 evidence/handoff | complete | 四用途 canonical Evidence Manifest `sha256:5396e109...b2d8`；2205-entry/13,978,091-byte 确定性交接包 `sha256:2597ab0b...cdab`，repack 逐字节一致。 |
| 34. Task56 isolated g9 I2 | complete / bounded-pass | reviewer 独立重建 Formal closure、Runtime、Evidence、12 个 Critical 正例、26 个新鲜 Critical mutation 与 A/B 独立性；合法 Review Record 经 generation validator 和 Verifier B `_i2` 双重验证为 pass。该结论不建立 global M0，不授权 Attestation/Phase1B。 |
| 35. Stage C plan pre-review | block / specification-revised | 隔离预审发现 6 Critical、5 High、2 Medium：真实 Authority staging、K-O03 多交换、四任务 B 侧 raw replay、13 个 mutation seam、Review/handoff 绑定、原子 Attestation、g9 前置基线、自包含 handoff、第二审机器记录、K-C01 精确 Workspace、schema 传播及 raw failure invariants 均需先闭合；未写生产代码。 |
| 36. Stage C plan rewrite | complete / first-rereview-blocked | 第一轮重写补入原 13 项 finding，但隔离复审仍发现 F-01–F-08：完整 profile、持久 raw facts、95-vector schema、预冻结 migration、长文件 handoff、双审 validator、result shape 与审查 SHA 绑定仍未闭合。 |
| 37. Stage C second plan rewrite | complete / awaiting-bound-rereview | 规格与 Task57–70 已同步 GenerationExecutionProfile、`raw_case_facts`、closed per-vector registry、content-addressed handoff、prefrozen migration patch、prefreeze second-review validator 和唯一 result shape；仍未修改 benchmark 生产代码。 |
| 38. Stage C third plan review | block / capacity-rewrite | 精确 SHA 复审关闭 F-02、F-04–F-08，但发现 g10 167-slot 超过旧 1024-entry Formal 上限、原 `raw_case_facts` 超过 semantic/single-file cap，且 Task57 漏列 `independent_oracle_b`。 |
| 39. Stage C capacity-contract rewrite | complete / fourth-rereview-blocked | g9/g10 Formal limits 分代冻结；g10 完整 artifact ledger 目标 1418/1536；raw facts 收紧为 2 MiB canonical 合同；第四轮复审确认容量算术成立，但发现独立 B Closure、exact failure union 与真实 pre-cleanup publisher 仍缺。 |
| 40. Stage C fourth plan review | block / exact-contract-rewrite | 精确 SHA 复审发现 Q-01～Q-03：`verifier/formal_closure.py` 仍固定 1024、raw failure variant 非 exact tagged union、`v2_lane` 未作为唯一 publish/seal/cleanup owner。 |
| 41. Stage C exact-contract rewrite | complete / fifth-rereview-blocked | 明列独立 A/B Closure、冻结旧版 1633933-byte maximum witness 与 complete/failure exact union，并将真实 `v2_lane` execute→publish→seal→cleanup→verify 路径和全部消费者纳入 Task57/60/66；第五轮复审确认正常路径成立但 unsafe Snapshot 在 publisher 前中止。 |
| 42. Stage C fifth plan review | block / failure-capture-rewrite | 精确 SHA 复审发现 R-01/R-02：unsafe workspace 没有可绑定的 Host failure leaf，且 failure journal 的 disposition、非 UTF-8 映射与目录 entry universe 不唯一。 |
| 43. Stage C failure-capture rewrite | complete / awaiting-sixth-rereview | 保留 strict Snapshot，新增其前置有界 Host observer、互斥 failure-observation leaf、exact Case failure return、目录计数与 reason/disposition 总映射；maximum witness 改为 128 个 root-level 255-byte regular files、1633805 canonical bytes。 |
| 44. Stage C sixth plan review | block / cap-applicability-rewrite | 精确 `4c47381` 复审为 0 Critical/2 High：raw 128 KiB 与外层 Sandbox/RPC cap 的适用域未冻结；Snapshot 映射漏掉 `snapshot_entry_count_exceeded`，failure journal 又要求在有界观察下计算越界内容摘要。 |
| 45. Stage C cap-applicability rewrite | complete / awaiting-seventh-rereview | 冻结 eligible Campaign 的 64 个 Sandbox-clean raw artifacts、外层失败的 process/Crosswalk-only 路径和非资格 ledger；raw channel 在业务解析前冻结。failure journal 改为 metadata-only + saturating count，并映射两个生产 entry-count reason。 |
| 46. Stage C seventh plan review | block / executable-contract-rewrite | 精确 `64c5b7f` 复审为 1 Critical/1 High：outer failure 的真实分支比正常 RPC 少五个 entries，而计划只减一个；Broker `candidate-result.json` missing/unsafe/unstable 又没有合法的 count/SHA availability variant。 |
| 47. Stage C executable-contract rewrite | complete / eighth-rereview-blocked | 删除 `1418-N` 推导并引入 candidate-result availability union；第八轮确认容量/equality 和不可用字节语义已关闭，但 Slot/Run multiplicity 与 stable-missing join 仍不闭合。 |
| 48. Stage C exact Run/outcome contract rewrite | complete / ninth-rereview-pass | `RunArtifactContract` 改为 business/mutation exact union；每个 outcome 持有一到多个 Authority-bound Run instance，replacement 同时绑定 source+replacement；stable missing 唯一绑定 complete normal Workspace Snapshot。 |
| 49. Stage C ninth plan review / Task57 start | review-pass / complete | 精确提交 `6f027092…` 隔离复审无 Critical/High；Task57 按 g9 baseline→RED→最小 GREEN→g9 recheck 开始。 |
| 50. Task57 generation profile / exact Authority | complete / reviewed-pass | 提交 `ad2d92b…` 固化 A/B 独立 AuthoritySource、g9/g10 profile、exact RunArtifactContract 与最大 replacement byte witness；Full Verifier 81/81、Phase1A 22/22，提交后隔离复审 `Critical=0 / Important=0 / Minor=0 / Ready=Yes`。 |
| 51. Task58 deterministic handoff / review anti-replay | complete / reviewed-pass | 提交 `4d91eb3…` 实现 source-complete content-addressed handoff、独立 A/B USTAR/gzip/Git parser 与八摘要 Review binding；Full Verifier 81/81，最终隔离复审 `Critical=0 / Important=0 / Minor=0 / Ready=Yes`。 |
| 52. Task59 bounded Broker sequence | complete / reviewed-pass | 提交 `f545d38…` 将 1–3 次同 FD permanent-error probe 接入真实 Sandbox/Evidence 与独立 B 重建；Full Verifier 81/81，最终窄审 `Critical=0 / Important=0 / Minor=0 / Ready=Yes`。 |
| 53. Task60 independent global outcomes | complete / reviewed-pass | 提交 `229d1cc`；K-O01/K-O02 raw Host facts、source/workspace/candidate-result capture、A/B strict replay 与 failure-domain crosswalk 完成。Task60 scoped review `Critical=0 / High=0 / Medium=0 / Ready=Yes`；高权限 Verifier B 81/81、业务/Evaluator 134/134、提交后 Phase1A 22/22。全量 v2 发现为 854 tests，其中提交前仅因 source-binding dirty 产生 1 个预期错误，其余 853 通过；M0/Attestation/Phase1B 仍 blocked。 |
| 54. Task61 K-O03 Host permanent-error replay | complete / reviewed-pass | 提交 `f13cc7e`；四种异构永久错误、Host bounded Broker raw replay、A/B 独立 Verifier 主路径与跨 Case identity 绑定完成。Task61 7/7、bounded 20/20、business 8/8、Evaluator 30/30、Verifier B 81/81；g9 baseline 保持 PASS；scoped review `Critical=0 / High=0 / Medium=0 / Ready=Yes`，记录 SHA-256 `d636675c…f50c4c`；M0/Attestation/Phase1B 仍 blocked。 |
| 55. Historical / superseded Task62 K-C01 Host Workspace inventory | complete / review-pending（历史记录；已由 r10/Task74 当前状态取代） | 提交 `ad91664`；g10 successor K-C01 四个 Case 具备真实文件名、字段和值差异；Host 在 Candidate 启动前冻结 seed metadata 基线，运行后从完整 Workspace inventory、Broker event/transport 事实推导 route/outcome，Candidate 报告仅作诊断输入；Verifier B 独立从 held workspace/broker facts 重放，g9 baseline 保持 PASS。局部 inventory 5/5、fast-route 4/4、business 8/8、Evaluator 30/30；此历史 `review-pending` 不授予当前实施或审查通过含义；r10 仍保持 M0/Attestation/Phase1B false/blocked。 |
| 56. Task63 typed global-M0 mutation seams | complete / local-verified | g10 十三条新增 Mutation rows 已通过 typed target registry、target task binding、95-vector production seam；提交链包含 `2a4833d` 与后续 generation-binding fixes，新增回归测试 `test_g10_mutation_gate_binding_v2.py`。 |
| 57. Task64 atomic Attestation / Phase1B preflight | complete / local-verified | `0195954` 提供 g10-only atomic publisher、read-only Phase1B authorization 与 rebuild-review validator；当前仍 fail-closed，不产生 Attestation 或 Phase1B authorization。 |
| 58. Task65 global-M0 contract | complete / local-verified | `6eb4e32` 闭合 g10 八任务结果形状、raw invariants、global result contract 和 CLI；任何本地 Gate 通过仍保持 `global_m0_independent_established=false`。 |
| 59. Task66 prefreeze / Task67 migration | complete / implementation-frozen | g10 migration `dbedf8e` 后，Authority、schema、broker/raw-case、capacity、revocation、Verifier B 绑定按真实路径收敛；后续只允许修复已发现的本地 Gate/绑定错误，不能把本地结果升级为外部 I2。 |
| 60. Task68 fresh g10 zero-model evidence | complete / local-verifier-pass | r53 fresh campaign：167 slots、40+32+32 business/adversarial、63 mutation/95 vectors、0 model calls；Producer 与独立 `verify-phase1a-v2` 均 RC=0，`local_required_gates_passed=true`。handoff archive `sha256:3c031329...af37`、manifest `sha256:b086e9cc...38f2` 经 Verifier B 重开/重打包字节一致；报告仍保持 I2 pending/M0 false/Attestation false/Phase1B blocked。 |
| 61. Task69 all-eight-task I2 handoff review | formal-record-created / local-unsigned | 隔离上下文 reviewer 独立校验 archive `sha256:3c031329...af37`、source commit `22b5d516…`、Verifier B RC=0（76.603s）、8 tasks/167 slots/95 vectors、79 raw facts、1407-file closure 与缺失/篡改 evidence 拒绝；用户授权后生成 `docs/evidence/20260802-ghb-g10-i2-review-record.json`，digest `sha256:34ccd2a8…a9fc`。该记录不等同外部认证。 |
| 62. Historical / superseded Task70 Attestation / second rebuild | superseded by r10 refreeze | 旧 r8/source 尝试及其旧正向 gate 已失效，不授予 r10 当前权限。r10 尚无独立 global-M0 review record，故 M0/Attestation/Phase1B 仍 false/blocked；当前 blocker 仅为待发生的独立 global-M0 review。 |

## Reviewer Assessment

| review_id | verdict | disposition |
|---|---|---|
| Tasks 0–7 independent review chain | approve-after-fixes | Host/Authority/Evidence 生命周期 findings 经 scoped RED→GREEN 关闭。 |
| Task 8 semantic/Runtime review chain | approve-after-fixes | 122-slot、Gate/Claim、Runtime/Source exact semantics 关闭；恶意 Host TCB 重签仍明确 out-of-scope。 |
| Tasks 9A/10P/9B/10M reviews | approve-after-fixes | exact-int、capacity、50/82 真实 rejection paths 关闭。 |
| Task10 final fix review | approve | 122-core integration RC=0；完整旧 run 仍标记 inconclusive。 |
| Task11 independent initial review | block | reviewer 指出循环自报、GNU time 单位误释及 tracked/ignored 边界混淆；真实工件路径为 `.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-independent-review.md`。 |
| Task11 fix round 1 rereview | approve | 同一 reviewer 确认 T11-R1、T11-R2 与 tracked/ignored finding 均关闭；不改写初审 BLOCK，不扩大到 I2/M0/Attestation/Phase1B。 |
| 2026-07-28 external I2 review | inconclusive / block | 发现 Suite drift 与 K-O04/K-C04 构念缺陷；没有生成 I2 Record。 |
| g4 remediation local verification | pass-local-only | 712 tests + fresh campaign + Verifier B rebuild；本地多视角复核同意 closeout，但不能替代新的外部 I2 verdict。 |
| g5 defensive independent review | fail / stale | 六项 measurement-closure finding 触发单一 g6 successor；旧 g5 工件不得外推。 |
| g6 local verification | pass-local-only | 757 tests、fresh Runtime Bundle、Campaign、独立 Verifier B 与确定性 handoff 均完成；仍不能替代外部 I2 verdict。 |
| g6 isolated I2 review | fail / stale | 机械闭包完整，但 K-O04 raw Host leaf、K-C03 precedence、Event identity count 与 snapshot reconstruction 存在可复现误接受；触发单一 g7 successor。 |
| g7 local verification | pass-local-only | 763 tests、fresh Runtime Bundle、Campaign、Verifier B、Evidence Manifest 与确定性交接包完成；不能替代新的隔离 I2 verdict。 |
| g7 isolated I2 review | fail / blocked | 独立 Formal rebuild RC=0，但 K-C03 正式 bind→verify 路径误接受缺失 keyword，K-C02 A/B event identity 计数分歧；不生成 I2 Record。 |
| g8 local verification | pass-local-only | 768 tests、fresh Runtime Bundle、Campaign、Verifier B、Evidence Manifest v2 与确定性交接包完成；只支持提交新的隔离 I2 审核。 |
| g8 isolated I2 review | fail / blocked | 四 Critical Task 的 bounded check 通过，但 stale Runtime provenance、authority symlink 与 non-canonical raw manifest 阻塞 I2；不生成 Review Record。 |
| g9 local verification | pass-local-only | 787 tests、fresh bound Runtime Bundle、Campaign、Verifier B、Evidence Manifest 与确定性交接包完成；只支持提交新的隔离 I2 审核。 |
| g9 isolated I2 review | pass / bounded | 精确覆盖 `K-O04/K-C02/K-C03/K-C04` 与已核 provenance；无未解决 Critical/High finding。Review Record 为 local-unsigned；global M0、Attestation、Phase1B 仍未建立。 |
| Stage C implementation-plan pre-review | block / retained | 原 13 项承重 finding 与报告保持不可变。 |
| Stage C implementation-plan first rereview | block / second-plan-rewrite-awaiting-review | 5 Critical + 3 High（F-01–F-08）已进入第二版规格和计划；只有绑定可解析完整 SHA 的隔离复审 PASS 后才可开始 Task57。 |
| Stage C implementation-plan third review | block / capacity-contract-rewritten | 精确提交复审发现 2 Critical + 1 High（N-01–N-03）；容量、raw facts 上限和漏列 B consumer 已进入第三版规格/计划，等待新的完整 SHA 复审。 |
| Stage C implementation-plan fourth review | block / exact-contract-rewritten | 容量账本已成立，但 Q-01～Q-03 证明 B Closure、raw union 和真实发布生命周期仍未机械闭合；第五轮必须绑定新的完整 SHA 且无 Critical/High 才能开始 Task57。 |
| Stage C implementation-plan fifth review | block / failure-capture-rewritten | Q-01、normal union、maximum builder 与正常 publisher 已关闭；R-01/R-02 证明 unsafe source 在 strict Snapshot 前缺少可持久 failure join，且 workspace digest 域不唯一。第六轮只复核该最小修订与历史回归。 |
| Stage C implementation-plan sixth review | block / cap-applicability-rewritten | R-01/R-02 已关闭；S-01/S-02 要求区分 narrower raw cap 与 outer Sandbox cap，并把 failure journal 收敛为真正有界的 metadata digest domain。第七轮只复核这两项修订与既有闭包。 |
| Stage C implementation-plan seventh review | block / executable-contract-rewrite | S-01/S-02 已关闭；T-01/T-02 要求按真实发布分支冻结 exact artifact set，并为 Broker result 冻结不可用状态。Task57 前必须将两项变成可执行合同和真实失败路径测试。 |
| Stage C implementation-plan eighth review | block / exact-run-outcome-contract-rewrite | 容量 envelope/equality 分离与 availability union 已关闭；仍有 1 Critical/1 High：mutation Slot、双 Run replacement、Authority-bound Run ID 及 stable missing 的唯一 Snapshot join 未闭合。第九轮必须绑定新的完整 SHA 且无 Critical/High 才可开始 Task57。 |
| Stage C implementation-plan ninth review | pass / Task57-authorized | 精确提交 `6f0270921c3f87bec1a333e6c2b7a2787d0ce4f2` 无未解决 Critical/High；报告 `sha256:5f705d50…253e`。只放行已审 Task57–70 TDD，不建立 g10/M0/Attestation。 |

## Final Evidence Ledger

该账本的可重放命令、digest 和资源量化由 `progress.md` 与
`.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md`
持有；本文件只定义 acceptance、场景与停止边界。

## Authority

- Stage C global-M0 规格：
  `docs/superpowers/specs/2026-07-31-harness-global-m0-stage-c-design.md`
- Stage C TDD 实施计划：
  `docs/superpowers/plans/2026-07-31-harness-global-m0-stage-c-implementation.md`
- g9 修复规格：`docs/superpowers/specs/2026-07-30-harness-i2-g9-provenance-closure-design.md`
- g9 实施计划：`docs/superpowers/plans/2026-07-30-harness-i2-g9-provenance-closure-implementation.md`
- g9 Task56 隔离 I2 报告：`docs/evidence/20260731-ghb-g9-i2-isolated-review.md`
- g9 Task56 Review Record：`docs/evidence/20260731-ghb-g9-i2-review-record.json`
- 历史 g6 计划：`docs/superpowers/plans/2026-07-30-harness-i2-g6-measurement-closure-implementation.md`
- 历史 g6 规格：`docs/superpowers/specs/2026-07-30-harness-i2-g6-measurement-closure-design.md`
- 实施计划：`docs/superpowers/plans/2026-07-26-harness-phase1a-hardening-implementation.md`
- 安全规格：`docs/superpowers/specs/2026-07-26-harness-phase1a-hardening-design.md`
- 科学合同：`docs/superpowers/specs/2026-07-25-harness-change-assurance-calibration-design.md`
- Task11 报告：`.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-report.md`
- Task11 独立审查：`.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-independent-review.md`
- Task11 fix round 1 窄复审：`.superpowers/sdd/2026-07-26-harness-phase1a-hardening-implementation/task-11-fix-round-1-rereview.md`

## Next Action

Global-M0 与 Task70 已完成 bounded local-unsigned 闭合。下一步只冻结 Stage D
Phase 1B SAP、固定模型/Provider Epoch/资源合同和分析规则，先走只读授权预检；在用户明确
授权前不调用模型、不预留 Trial、不进入 Probation 或生产。任何 SAP/Task/Oracle/Predicate
变更都必须提升 generation，不能回填 task79。
