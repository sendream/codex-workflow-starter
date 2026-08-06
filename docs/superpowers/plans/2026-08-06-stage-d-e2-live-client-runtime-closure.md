# Stage-D e2 Live Client Runtime Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让已绑定的 Stage-D e2 Canary 能在专用客户端身份下通过零模型启动预检，同时不继承 Host 环境、不读取用户目录，也不提前调用 Provider。

**Architecture:** Bridge 只接受并转发由 Bubblewrap 固定的 Node/System PATH 与本地 Egress Proxy 环境；任何漂移在 Codex 子进程启动前失败。Generation 状态根改为固定的 `/var/lib/ghb-stage-d/client-state/<uid>/termination`，不再依赖服务账号的 passwd Home。源码、Node Runtime、bounded Home 和状态根由运维部署到 `UID 997:GID 988` 可达的只读/私有路径；源码变化后必须重新提交、冻结、部署、source-bound review 和短时授权，才允许唯一一次 Provider Canary。

**Tech Stack:** Python 3.12 标准库、`unittest`、Bubblewrap、Unix UID/GID、Git、现有 Stage-D Completion Authority。

## Global Constraints

- 全部实现先写失败测试，再做最小修复；不得用 Provider 调用验证实现。
- 当前 e2 permit 已过期且未消费；不得复用 nonce、Attestation 或授权包。
- 不读取或提交凭据内容；只允许现有 bounded Home 形状和摘要。
- 不修改 G10/R21 benchmark，不启动 Screen/Formal，不声称 M0、Attestation 或生产资格。
- 不创建分支、worktree 或新依赖；提交/推送仍需用户单独指示。
- Runtime 源码变化后，旧 runtime commit、source digest、review 和授权全部 stale。

---

### Task 1: Close the Codex child environment

**Files:**
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/tests/test_codex_bridge.py`

**Interfaces:**
- Produces: `_closed_provider_environment(*, executable: Path, codex_home: Path, require_live_proxy: bool) -> dict[str, str]`
- Consumes: bound Node runtime from `_codex_runtime_read_root()`, fixed system PATH, fixed loopback proxy `http://127.0.0.1:18080`.

- [x] **Step 1: Write a failing shebang regression.** Build a temporary runtime containing `bin/node` and `lib/node_modules/@openai/codex/bin/codex.js`; the entrypoint must use `#!/usr/bin/env node`, assert the exact child PATH/proxy variables, and write a valid candidate-output file.
- [x] **Step 2: Run the focused test and verify RED.** Run `python3 -m unittest tools.ghb_phase1b.tests.test_codex_bridge.CodexBridgeTests.test_live_bridge_forwards_only_the_closed_runtime_environment -v`; expect `BridgeError` caused by `/usr/bin/env` not finding `node` or by missing proxy values.
- [x] **Step 3: Add a hostile-environment negative test.** Set Host PATH/proxy values to attacker-controlled strings and assert live mode rejects them before the fake Codex marker file is created.
- [x] **Step 4: Implement the minimal environment closure.** Require the outer live Bridge environment to equal `runtime/bin + fixed system PATH` and the four fixed loopback proxy values; construct the child environment from constants plus `CODEX_HOME`, `HOME`, `NO_COLOR`, and `TERM`. Test seams remain zero-network and do not require a live proxy.
- [x] **Step 5: Run focused and neighboring tests.** Run `test_codex_bridge.py`, `test_adapter.py`, `test_egress_guard.py`, and `test_transport_canary.py`; all must pass without Provider calls.

### Task 2: Move generation state out of the service-account Home

**Files:**
- Modify: `tools/ghb_phase1b/generation_termination.py`
- Modify: `tools/ghb_phase1b/tests/test_generation_termination.py`

**Interfaces:**
- Produces: `authority_root() == Path('/var/lib/ghb-stage-d/client-state') / str(os.getuid()) / 'termination'`.
- Preserves: packet/environment cannot select the root; root must be absolute, non-symlink, current-UID-owned and mode `0700` when present.

- [x] **Step 1: Update tests first.** Assert the fixed UID-scoped path, independence from `HOME` and passwd Home, and rejection of wrong-owner/permissive/symlink roots.
- [x] **Step 2: Run the focused tests and verify RED.** Run `python3 -m unittest tools.ghb_phase1b.tests.test_generation_termination -v`; expect old passwd-Home assertions to fail.
- [x] **Step 3: Implement the fixed root.** Remove passwd-Home derivation and compute the root from the fixed operator base plus numeric current UID.
- [x] **Step 4: Run generation/live/canary tests.** Run `test_generation_termination.py`, `test_live_boundary.py`, and `test_transport_canary.py` with explicit temporary roots where tests write state.

### Task 3: Freeze the operator deployment closure

**Files:**
- Create: `docs/evidence/20260806-ghb-stage-d-e2-live-client-runtime-runbook.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Source root: a clean, independent Git checkout under `/opt/ghb-stage-d/`, readable by `997:988`, including `.git`, at the new runtime commit.
- Node root: exact runtime tree under `/opt/ghb-stage-d/`, root-owned and read-only, with `bin/node` and the approved `codex.js`.
- Bounded Home: `/var/lib/ghb-stage-d/adapter-home/<generation>`, owner `997:988`, mode `0700`; allowlisted files mode `0600`.
- State root: `/var/lib/ghb-stage-d/client-state/997/termination`, owner `997:988`, mode `0700`.

- [x] **Step 0: Close root-owned Git checkout inspection.** Add a real temporary-repository test using `GIT_TEST_ASSUME_DIFFERENT_OWNER=1`; update the three read-only Git calls in `frozen_inputs.py` to pass only `-c safe.directory=<resolved source root>`. Do not write user/global Git configuration.

- [x] **Step 1: Document exact root-only staging commands.** Include clean checkout verification, recursive read-only permissions, runtime copy, bounded Home installation without displaying contents, and private state-root provisioning.
- [x] **Step 2: Add UID 997 zero-model probes.** The runbook must verify Git/source access, Python imports, Node shebang resolution, Home shape/digest, state-root ownership, Authority socket access, and `provider_calls=0`.
- [x] **Step 3: Add fail-closed cleanup and drift rules.** Any path/digest/UID/mode/commit change invalidates the deployment; no in-place repair of an issued generation is allowed.
- [x] **Step 4: Record the current blocker accurately.** The root state must say that the old permit expired unconsumed and the next gate is deployment + fresh source-bound review, not a Provider call.

### Task 4: Verify locally and prepare the new review boundary

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Generated only after a future commit: refreshed Stage-D receipt/readiness/materials artifacts.

**Interfaces:**
- Produces: a clean local test result and an explicit list of external/root actions still required.
- Does not produce: a live permit, Canary receipt, Screen/Formal evidence, M0, or Instrument Attestation.

- [x] **Step 1: Run the complete Stage-D test discovery.** Record discovered/executed/skipped counts and preserve the installed-Codex/Bubblewrap skip semantics. The pre-commit run correctly stopped at `360 total / 339 pass / 21 source-binding errors` because the changed runtime is not yet represented by a commit-bound materials generation.
- [x] **Step 2: Run static verification.** Run `python3 -m compileall -q tools/ghb_phase1b`, `git diff --check`, and `bash starter-pack/scripts/verify-workflow-self-check.sh`. All three passed; the final self-check log is `/tmp/ghb-e2-runtime-self-check-final.log` (`sha256:e46c8930…002e`).
- [x] **Step 3: Reproduce the original bug safely.** Demonstrate that the old empty child environment fails before Provider, and that the new closed environment resolves the bound Node runtime with a fake executable; record no credentials and no Provider output.
- [x] **Step 4: Stop before external execution.** A real Canary remains blocked until the implementation is committed/pushed, operator paths are provisioned, materials/digests are regenerated, an exact-HEAD source-bound review passes, and the user grants a new one-time authorization.

## Self-review

- Spec coverage: Node shebang, proxy propagation, UID-scoped durable state, Git source reachability, Runtime/Home staging, stale binding and zero-call gates are each owned by one task.
- Placeholder scan: no implementation step delegates an undefined policy decision; concrete paths, environment values and commands are fixed above.
- Type consistency: Task 1's environment helper consumes `Path` objects and returns `dict[str, str]`; Task 2 preserves the existing `authority_root() -> Path` API.
