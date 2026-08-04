# GHB Stage-D Route Readiness and Failure Observability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` or `superpowers:subagent-driven-development`; use `superpowers:test-driven-development` for every behavior change and `superpowers:verification-before-completion` before completion claims.

**Goal:** 让 Stage-D 在创建新固定模型 Screen 前完成可诊断的失败记录、零模型路由预检、独立 transport canary 和新的 Sol/high Generation 绑定。

**Architecture:** 在现有 `tools/ghb_phase1b` 中增加小型、确定性的失败分类与 Route Readiness 模块。Bridge、Manifest、Authorization 和 Live Boundary 共享同一个精确 model/effort/experiment_generation 绑定；transport canary 复用已授权 Adapter 但使用独立 root 和独立报告，不进入 Screen/Formal ledger。G10/R21 benchmark subtree 保持不变。

**Tech Stack:** Python 3 标准库、`unittest`、canonical JSON、`subprocess`、现有 Bubblewrap/Sandbox、现有 Stage-D Adapter；不新增依赖、服务或数据库。

## Global Constraints

* 不修改 `experiments/generic-harness-benchmark/` 冻结 G10/R21 bytes。
* Terra/xhigh r2 Screen root 保持 immutable，不合并、不补跑、不重分类。
* 新 Generation 必须包含唯一 `experiment_generation`、精确 model、reasoning effort、Manifest、Authorization 和 source-bound prelive digest。
* 完整 Provider stderr 不进入 ledger；只能记录安全错误码、阶段、byte count、raw digest 和 retryable。
* Route Readiness 零模型阶段不得创建 Trial 或调用模型。
* Transport canary 不属于 Screen/Formal，不产生 M1。
* Screen 未通过时禁止 Formal；Formal 最多 120 次且需再次授权。
* 根三文件只收敛当前状态，历史证据不删除。

---

### Task 1: Add typed, redacted failure evidence

**Files:**
- Create: `tools/ghb_phase1b/failure_taxonomy.py`
- Modify: `tools/ghb_phase1b/adapter.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Test: `tools/ghb_phase1b/tests/test_failure_taxonomy.py`
- Test: `tools/ghb_phase1b/tests/test_adapter.py`

**Interfaces:**

```python
FailureStage = Literal[
    "launch", "cli_argument", "model_route", "authentication",
    "provider", "output_schema", "protocol", "candidate_output", "none",
]

@dataclass(frozen=True, slots=True)
class FailureEvidence:
    stage: str
    code: str
    retryable: bool
    return_code: int | None
    byte_count: int
    raw_digest: str

def classify_process_failure(
    *, stderr: bytes, return_code: int | None, timed_out: bool,
    overflow: bool = False, launch_error: bool = False,
) -> FailureEvidence: ...

def diagnostic_bytes(evidence: FailureEvidence) -> bytes: ...
```

- [ ] **Step 1: Write failing tests** for timeout, output overflow, launch failure, CLI argument rejection, model-route rejection, authentication, provider/rate-limit, invalid output, protocol error, candidate non-zero and unknown non-zero. Assert the diagnostic JSON contains no original stderr text.
- [ ] **Step 2: Run the focused tests and confirm RED** with the missing module/fields failure.
- [ ] **Step 3: Implement the closed taxonomy** with deterministic lowercase codes, bounded byte count and SHA-256 raw digest. Unknown non-zero must map to `provider/unknown_nonzero_exit` and `retryable=false`.
- [ ] **Step 4: Extend `AgentRun`** with defaulted `failure_stage`, `failure_code`, `failure_summary_digest`, and `failure_retryable`; preserve existing positional construction.
- [ ] **Step 5: Make `CommandAdapter` classify every non-success path** and make `coordinator` write only typed fields plus stderr/stdout digests to the ledger.
- [ ] **Step 6: Run focused adapter/coordinator tests and the full Stage-D suite; verify GREEN.**
- [ ] **Step 7: Commit** `feat(ghb): add redacted stage-d failure evidence`.

### Task 2: Parameterize model, effort and experiment generation

**Files:**
- Modify: `tools/ghb_phase1b/codex_bridge.py`
- Modify: `tools/ghb_phase1b/manifest.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Test: `tools/ghb_phase1b/tests/test_codex_bridge.py`
- Test: `tools/ghb_phase1b/tests/test_manifest.py`
- Test: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Test: `tools/ghb_phase1b/tests/test_live_boundary.py`

**Interfaces:**

```python
def build_codex_argv(
    *, codex_executable: str, codex_home: str | Path,
    schema_path: str | Path, output_path: str | Path,
    model: str, reasoning_effort: str,
    codex_script: str | Path | None = None,
) -> tuple[str, ...]: ...

def build_stage_d_manifest(
    *, frozen: FrozenInputs, experiment_generation: str,
    model: str, reasoning_effort: str, ...
) -> dict[str, object]: ...
```

- [ ] **Step 1: Add failing tests** for `gpt-5.6-sol/high`, exact argv binding, rejection of empty/`latest` model values, model/effort drift, and experiment generation mismatch.
- [ ] **Step 2: Run focused tests and confirm RED** against the current Terra/xhigh hard-coding.
- [ ] **Step 3: Parameterize the bridge**; retain Terra/xhigh only as test/default compatibility values, never as an implicit live fallback. Add `--model` and `--reasoning-effort` to the approved outer bridge argv.
- [ ] **Step 4: Add `experiment_generation` and route fields** to Manifest, Authorization, Live Boundary and permit digest. Keep Stage-C preflight projection limited to its existing accepted subset.
- [ ] **Step 5: Update all existing fixtures/tests** to state their exact route explicitly and add the Sol/high fixture.
- [ ] **Step 6: Run focused tests, full Stage-D tests and frozen benchmark-scope comparison; verify GREEN.**
- [ ] **Step 7: Commit** `feat(ghb): bind stage-d route generations`.

### Task 3: Implement zero-model Route Readiness

**Files:**
- Create: `tools/ghb_phase1b/route_readiness.py`
- Test: `tools/ghb_phase1b/tests/test_route_readiness.py`
- Modify: `tools/ghb_phase1b/preflight.py`

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class RouteReadiness:
    experiment_generation: str
    model: str
    reasoning_effort: str
    passed: bool
    checks: Mapping[str, bool]
    failure_code: str | None
    digest: str

def check_route_readiness(
    *, executable: Path, codex_home: Path, model: str,
    reasoning_effort: str, approved_argv: Sequence[str],
    workspace: Path,
) -> RouteReadiness: ...
```

- [ ] **Step 1: Write failing tests** for valid Sol/high route, missing executable, non-executable binary, missing Codex Home, `latest`, unsupported effort, argv model drift, and unavailable sandbox.
- [ ] **Step 2: Run focused tests and confirm RED.**
- [ ] **Step 3: Implement checks** using existing digest helpers and `sandbox_available()`/`build_sandbox_argv()`; do not invoke Codex or create a Trial directory.
- [ ] **Step 4: Add a JSON report writer** that stores only canonical checks, failure code and digest in a dedicated readiness root.
- [ ] **Step 5: Run focused tests and a real zero-model Sol/high-shaped readiness probe with a test executable only; verify GREEN and `model_call_count=0`.**
- [ ] **Step 6: Commit** `feat(ghb): add zero-model route readiness gate`.

### Task 4: Add independent transport canary

**Files:**
- Create: `tools/ghb_phase1b/transport_canary.py`
- Test: `tools/ghb_phase1b/tests/test_transport_canary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class TransportCanaryResult:
    experiment_generation: str
    authorization_id: str
    passed: bool
    model_call_count: int
    return_code: int | None
    failure_stage: str | None
    failure_code: str | None
    output_digest: str
    report_digest: str

def build_transport_canary_prompt(*, generation: str) -> bytes: ...

def run_transport_canary(
    *, adapter: AuthorizedCommandAdapter,
    permit: LiveRunPermit,
    root: Path,
    experiment_generation: str,
) -> TransportCanaryResult: ...
```

- [ ] **Step 1: Write failing tests** for a valid four-case synthetic envelope, malformed model output, non-zero bridge, stale generation, wrong permit, and assertion that no Screen ledger is created.
- [ ] **Step 2: Run the focused tests and confirm RED.**
- [ ] **Step 3: Implement a dedicated canary root** with one fresh workspace and one authorized adapter call; use the existing strict candidate-output parser, do not use any benchmark Task/Arm/Oracle.
- [ ] **Step 4: Persist only `canary-report.json`, bounded diagnostics, digests and call count**; never merge into Screen/Formal ledger.
- [ ] **Step 5: Add coordinator admission** requiring a passed canary report bound to the same experiment generation, manifest, route and permit before live Screen entry.
- [ ] **Step 6: Run focused tests and zero-model fake-canary tests; verify GREEN.** Do not call a real model without a new explicit authorization packet.
- [ ] **Step 7: Commit** `feat(ghb): gate screen on transport canary`.

### Task 5: Prepare the Sol/high Generation and converge active state

**Files:**
- Create: `docs/evidence/20260804-ghb-stage-d-sol-high-generation.md`
- Create: `docs/evidence/20260804-ghb-stage-d-route-readiness.md`
- Modify: `task_plan.md`
- Modify: `progress.md`
- Modify: `findings.md`
- Test: `tools/ghb_phase1b/tests/test_generation_contract.py`

**Interfaces:**

```text
experiment_generation = ghb-stage-d-g10-gpt-5p6-sol-high-e1
requested_model = gpt-5.6-sol
accepted_model = gpt-5.6-sol
reasoning_effort = high
screen_trial_cap = 40
formal_trial_cap = 120
```

- [ ] **Step 1: Write failing generation-contract tests** for old Terra root reuse, missing experiment generation, route drift and canary-generation mismatch.
- [ ] **Step 2: Run focused tests and confirm RED.**
- [ ] **Step 3: Create a new Generation manifest/authorization template** without credentials or fake pass status; leave actual user authorization and model call unperformed.
- [ ] **Step 4: Rewrite active root sections** to state current M0/Attestation/Stage-D status, Terra Screen `0/40` immutable failure, Sol/high readiness pending, Formal blocked and M1 unsupported. Replace stale active “no model run” text with links to historical records; preserve historical records in Git and evidence paths.
- [ ] **Step 5: Run root-state validators, full Stage-D tests, compile, diff-check and repository self-check.**
- [ ] **Step 6: Commit** `docs(ghb): prepare sol-high route generation and converge state`.

### Task 6: Review and handoff gate

**Files:**
- Modify: `docs/evidence/20260804-ghb-stage-d-sol-high-generation.md`
- Create: `.superpowers/sdd/20260804-ghb-stage-d-route-readiness-review.md`

- [ ] **Step 1: Recompute Stage-D source digest and confirm G10 benchmark subtree unchanged.**
- [ ] **Step 2: Run the complete local verification set**: Stage-D tests, compile, `git diff --check`, workflow self-check and generation-contract tests.
- [ ] **Step 3: Record the exact boundary:** no real Sol/high canary has run unless a fresh authorization is present; Terra r2 remains immutable; Formal/M1 remain blocked.
- [ ] **Step 4: Produce a third-party handoff packet** containing source digest, manifest digest, readiness report, canary contract, failed Terra Screen evidence and explicit stop conditions.
- [ ] **Step 5: Commit** `docs(ghb): close route readiness hardening handoff`.

## Verification checklist

Before completion claims, verify all of the following from fresh output:

* focused new tests fail before implementation and pass after it;
* Stage-D full suite has zero failures;
* Python compile succeeds;
* frozen benchmark scope is unchanged;
* workflow self-check exits 0;
* Terra r2 ledger digest/count remains unchanged;
* no readiness or canary test creates Screen/Formal Trial state;
* no raw provider stderr appears in any ledger/report;
* no real Sol/high call is claimed or executed without a new authorization packet;
* root state has one current status and links historical records instead of contradicting it.
