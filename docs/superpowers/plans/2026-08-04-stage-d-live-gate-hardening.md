# Stage-D Live Gate Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 Stage-D 的真实 Canary 入口收敛为分阶段、一次性、不可伪造且与当前 Sol/high generation、运行时闭包和实际 Provider 配置绑定的安全边界。

**Architecture:** 授权包增加 `canary`、`screen`、`formal` phase scope 和一次性消费语义；Transport Canary 只由受控执行路径发行 sealed receipt，Screen 只能消费一次，Formal 必须绑定 Screen 报告及独立复核。Provider Home、approved argv、generation、endpoint/config/resource artifacts 由同一组 fail-closed validators 在 readiness、live boundary 和 bridge/sandbox 入口重复校验；Provider 调用仍然后置到用户明确确认之后。

**Tech Stack:** Python 3 标准库、`unittest`、JSON canonical digest、现有 Stage-D `tools/ghb_phase1b` 包；不新增第三方依赖、不启用真实 Provider。

## Global Constraints

- 当前实现基线：HEAD `711c44b31cd56c597d48586a37e57594894a6047`，Stage-D source digest `sha256:76b9fc64e3961de69f72869fb3cca4be7db7d58ba627e99e1c72a57ad255ca20`。
- 目标 generation 固定为 `ghb-stage-d-g10-gpt-5p6-sol-high-e1`、model `gpt-5.6-sol`、reasoning `high`；旧 Terra generation 永不复用。
- Canary、Screen、Formal 各自授权；不得复用 authorization id、boundary digest 或一次性 receipt。
- Phase 0/本地测试可用 fake adapter；任何真实 Provider 调用必须继续 fail-closed，直到独立 review PASS 且用户确认。
- 每个行为修复先写失败测试并观察 RED，再写最小实现，最后运行相关测试和完整 Stage-D 测试。

---

### Task 1: Phase-scoped one-time authorization

**Files:**
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Test: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Test: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Test: `tools/ghb_phase1b/tests/test_coordinator.py`

**Interfaces:**
- Add `authorization_phase` with values `canary|screen|formal` to the closed packet.
- Add `authorization_scope_digest` and `single_use_nonce`; validation returns the normalized packet.
- `authorize_live_run(..., phase=...)` accepts only a packet for that phase.
- Canary authorization may issue only a Canary permit; Screen authorization must reference the consumed Canary receipt digest; Formal authorization must reference the Screen report and independent review digests.

- [ ] **Step 1: Write failing tests**

Add tests proving a packet without `authorization_phase` is rejected; a Screen packet cannot be used for Canary; two permits with the same phase packet cannot be issued; a Formal packet without Screen report/review binding is rejected; different phase packets may use different authorization ids.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest tools.ghb_phase1b.tests.test_authorization_packet tools.ghb_phase1b.tests.test_live_boundary tools.ghb_phase1b.tests.test_coordinator -v`

Expected: new phase/single-use tests fail because the current packet has no phase and the coordinator requires one shared authorization binding.

- [ ] **Step 3: Implement the smallest phase contract**

Keep the existing closed-field validation, add phase-specific required fields, derive a canonical authorization scope digest, and store a process-local consumed-token set in the permit boundary. Remove equality requirements that force Canary, Screen, and Formal to reuse the same authorization id; compare the frozen suite/source/model/effort/config bindings instead.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same focused command. Expected: all new and existing authorization/coordinator tests pass.

- [ ] **Step 5: Commit**

`git add tools/ghb_phase1b/authorization.py tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/coordinator.py tools/ghb_phase1b/tests && git commit -m "fix(ghb): scope live authorization by phase"`

### Task 2: Sealed, one-time Transport Canary receipt

**Files:**
- Modify: `tools/ghb_phase1b/transport_canary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Test: `tools/ghb_phase1b/tests/test_transport_canary.py`
- Test: `tools/ghb_phase1b/tests/test_coordinator.py`

**Interfaces:**
- `run_transport_canary()` returns a report plus a sealed receipt created only by the controlled runner.
- `_validate_transport_canary_report()` accepts only a receipt object with a fresh execution id, phase `canary`, source/manifest/boundary digests, output evidence digest and unconsumed nonce.
- Screen atomically consumes the receipt; replay, caller-synthesized `passed=true`, or a report without a runner-issued receipt is rejected.

- [ ] **Step 1: Write failing anti-forgery tests**

Add tests that a manually assembled passed Mapping is rejected, a copied receipt is rejected after first consumption, and a receipt with changed output evidence or phase is rejected.

- [ ] **Step 2: Run focused tests and verify RED**

Run: `python3 -m unittest tools.ghb_phase1b.tests.test_transport_canary tools.ghb_phase1b.tests.test_coordinator -v`

Expected: forged mappings currently pass and replay is not represented.

- [ ] **Step 3: Implement receipt issuance and consumption**

Create a canonical receipt payload containing execution id, phase, authorization id, generation, manifest/boundary digests, prompt/output/failure evidence digests, runner-issued nonce and receipt digest. Keep raw Provider output out of the receipt. Use an in-memory one-time registry for the local gate and persist the receipt under the dedicated Canary root for later review; reject any object not created by `run_transport_canary()`.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same command and confirm forged/replayed reports fail closed while valid fake-canary tests pass.

- [ ] **Step 5: Commit**

`git add tools/ghb_phase1b/transport_canary.py tools/ghb_phase1b/coordinator.py tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/tests && git commit -m "fix(ghb): require sealed one-time canary receipts"`

### Task 3: Enforce bounded Provider Home shape

**Files:**
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/sandbox_runtime.py`
- Test: `tools/ghb_phase1b/tests/test_codex_bridge.py`
- Test: `tools/ghb_phase1b/tests/test_route_readiness.py`
- Test: `tools/ghb_phase1b/tests/test_live_boundary.py`

**Interfaces:**
- Add `validate_provider_home_shape(path: Path) -> dict[str, object]`.
- The validator requires `auth.json`, permits only `auth.json` and optional `config.toml`, rejects sessions/logs/cache/plugins/history and all symlinks/hardlinks, enforces file count/byte/mode bounds, and returns a canonical shape digest.
- Readiness, live boundary, bridge and sandbox must call the same validator before digesting or mounting the home.

- [ ] **Step 1: Write failing shape tests**

Add cases for missing `auth.json`, extra `session.json`, nested cache directory, wrong mode, symlink, and a valid two-file home. Assert readiness/live validation rejects the invalid directory even when its digest is well-formed.

- [ ] **Step 2: Run focused tests and verify RED**

Run: `python3 -m unittest tools.ghb_phase1b.tests.test_codex_bridge tools.ghb_phase1b.tests.test_route_readiness tools.ghb_phase1b.tests.test_live_boundary -v`

Expected: current readiness accepts an arbitrary digestable directory.

- [ ] **Step 3: Implement one shared shape validator**

Validate the directory through descriptor-relative no-follow reads, require the exact allowlist and bounded regular files, and make `digest_codex_home()` call the validator. Do not copy credentials into the repository or test fixture output.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same command and confirm every invalid shape fails before readiness or sandbox mount construction.

- [ ] **Step 5: Commit**

`git add tools/ghb_phase1b/codex_bridge.py tools/ghb_phase1b/route_readiness.py tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/sandbox_runtime.py tools/ghb_phase1b/tests && git commit -m "fix(ghb): enforce bounded provider home shape"`

### Task 4: Validate exact approved bridge argv and runtime closure

**Files:**
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/sandbox_runtime.py`
- Test: `tools/ghb_phase1b/tests/test_route_readiness.py`
- Test: `tools/ghb_phase1b/tests/test_codex_bridge.py`
- Test: `tools/ghb_phase1b/tests/test_live_boundary.py`

**Interfaces:**
- `check_route_readiness()` receives the exact approved argv and expected entrypoint, not only model/effort.
- Readiness invokes `validate_live_bridge_argv()` and validates the exact bwrap/runtime closure digest before constructing the zero-model report.
- The report records argv digest, executable digest, home digest, runtime closure digest and `model_call_count=0`.

- [ ] **Step 1: Write failing argv tests**

Add negative tests for an extra flag, wrong entrypoint, wrong home, wrong model/effort, missing digest flag, and non-closed sandbox argv. Add a positive test for the exact bridge argv.

- [ ] **Step 2: Run focused tests and verify RED**

Run: `python3 -m unittest tools.ghb_phase1b.tests.test_route_readiness tools.ghb_phase1b.tests.test_codex_bridge -v`

Expected: junk argv can currently pass readiness because only `--version` and route fields are checked.

- [ ] **Step 3: Reuse the existing live argv validator**

Pass the exact expected entrypoint, executable, home and digest values into readiness; construct the same sandbox command used by live execution and reject any mismatch before a model-capable process is launched.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same command and confirm all argv mutations fail closed.

- [ ] **Step 5: Commit**

`git add tools/ghb_phase1b/route_readiness.py tools/ghb_phase1b/codex_bridge.py tools/ghb_phase1b/sandbox_runtime.py tools/ghb_phase1b/tests && git commit -m "fix(ghb): bind readiness to exact live argv"`

### Task 5: Make generation and runtime artifact bindings authoritative

**Files:**
- Modify: `tools/ghb_phase1b/generation_contract.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/route_readiness.py`
- Test: `tools/ghb_phase1b/tests/test_generation_contract.py`
- Test: `tools/ghb_phase1b/tests/test_manifest.py`
- Test: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Test: `tools/ghb_phase1b/tests/test_live_boundary.py`

**Interfaces:**
- All manifest, authorization, readiness and live-boundary validators call `validate_generation_name()` and require `SOL_HIGH_CONTRACT` for this campaign.
- Endpoint/configuration/resource digests must be derived from canonical runtime artifacts and compared with the manifest, permit and canary receipt.
- A missing or non-recomputable endpoint/epoch/config/resource artifact yields `inconclusive`/fail-closed, never a passed Canary.

- [ ] **Step 1: Write failing generation and artifact tests**

Add tests proving legacy Terra packets fail in manifest, authorization and live-boundary paths; add tests for changed endpoint/config/resource artifact bytes; add tests that a packet with metadata-only digests is rejected without the corresponding artifact evidence.

- [ ] **Step 2: Run focused tests and verify RED**

Run: `python3 -m unittest tools.ghb_phase1b.tests.test_generation_contract tools.ghb_phase1b.tests.test_manifest tools.ghb_phase1b.tests.test_authorization_packet tools.ghb_phase1b.tests.test_live_boundary -v`

Expected: legacy authorization currently passes and artifact digests are only format/equality checked.

- [ ] **Step 3: Implement shared generation/artifact validation**

Call the registry from every entry point; require the Sol/high generation and exact model/effort; add canonical JSON artifact digest helpers and require their source bytes in the live permit. Keep endpoint secrets out of logs and committed files.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same command and confirm legacy and drifted artifact packets are rejected.

- [ ] **Step 5: Commit**

`git add tools/ghb_phase1b/generation_contract.py tools/ghb_phase1b/manifest.py tools/ghb_phase1b/authorization.py tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/coordinator.py tools/ghb_phase1b/route_readiness.py tools/ghb_phase1b/tests && git commit -m "fix(ghb): enforce current generation and runtime bindings"`

### Task 6: Bound inner provider diagnostics and correct call accounting

**Files:**
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/transport_canary.py`
- Test: `tools/ghb_phase1b/tests/test_codex_bridge.py`
- Test: `tools/ghb_phase1b/tests/test_transport_canary.py`

**Interfaces:**
- Replace unbounded `communicate()` stderr capture with bounded streaming reader and process-group termination on overflow.
- Distinguish `attempt_count` from measured `model_call_count`; startup/argv failure must not be reported as a provider call.

- [ ] **Step 1: Write failing resource/accounting tests**

Add a fake bridge process that emits more than the frozen stderr bound and assert immediate typed failure and child-group cleanup. Add a pre-start failure case asserting `attempt_count=1` and `model_call_count=0`.

- [ ] **Step 2: Run focused tests and verify RED**

Run: `python3 -m unittest tools.ghb_phase1b.tests.test_codex_bridge tools.ghb_phase1b.tests.test_transport_canary -v`

Expected: current bridge buffers all stderr and the canary hard-codes `model_call_count=1` on startup errors.

- [ ] **Step 3: Implement bounded reader and typed counts**

Use a bounded reader thread or selector loop for stderr, terminate the process group at the bound, preserve only digest/count diagnostics, and set measured model calls only after the approved bridge reaches its provider-call boundary.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run the same command and verify bounded failure and accounting semantics.

- [ ] **Step 5: Commit**

`git add tools/ghb_phase1b/codex_bridge.py tools/ghb_phase1b/transport_canary.py tools/ghb_phase1b/tests && git commit -m "fix(ghb): bound provider diagnostics and call counts"`

### Task 7: Update evidence, state and review handoff

**Files:**
- Modify: `task_plan.md`
- Modify: `progress.md`
- Modify: `findings.md`
- Create: `docs/evidence/20260804-ghb-stage-d-live-gate-hardening.md`
- Create: `.superpowers/sdd/20260804-ghb-stage-d-live-gate-review.md`

**Interfaces:**
- Documentation records the current source digest, no real Provider call, current FAIL status until a fresh independent review, and the exact re-review checklist.
- Historical Terra route documents are explicitly marked immutable/historical and cannot be interpreted as the active Sol/high route.

- [ ] **Step 1: Add failing documentation consistency checks**

Use `rg` assertions in a shell test to ensure the active generation is Sol/high, `phase1b-blocked` remains true, no document claims a live Canary pass, and the handoff points to the current implementation digest.

- [ ] **Step 2: Run the checks and verify RED**

Run: `bash -n starter-pack/scripts/verify-workflow-self-check.sh && rg -n "ghb-stage-d-g10-terra-xhigh|real.*canary.*pass|phase1b_ready" task_plan.md progress.md findings.md docs/evidence docs/superpowers 2>/dev/null`

Expected: stale route language is found and the new handoff does not yet exist.

- [ ] **Step 3: Update only active state and handoff**

Do not rewrite historical evidence. Record the hardening scope, test evidence, remaining external materials, and explicit human-confirmation boundary.

- [ ] **Step 4: Run full verification**

Run:

```bash
python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' -v
python3 -m compileall -q tools/ghb_phase1b
git diff --check
bash starter-pack/scripts/verify-workflow-self-check.sh
```

Expected: all Stage-D tests pass, compile succeeds, diff check is clean, and repository self-check passes. No real Provider call is made.

- [ ] **Step 5: Commit**

`git add task_plan.md progress.md findings.md docs/evidence docs/superpowers/sdd && git commit -m "docs(ghb): record live gate hardening handoff"`

## Self-review checklist

- Phase-specific authorization, sealed receipt, bounded Home, exact argv, generation rejection, artifact recomputation and stderr bounds each have a failing test before implementation.
- No task introduces a real Provider call, credential file, database, new dependency, or production Canary.
- Existing fake-adapter and historical Terra evidence remain readable but cannot authorize current execution.
- Final PASS claims are withheld until fresh tests and an independent source-bound review produce evidence.
