# GHB Stage D Fixed-Model Sensitivity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:executing-plans` or `superpowers:subagent-driven-development`;
> use `superpowers:test-driven-development` for every behavior change and
> `superpowers:verification-before-completion` before completion claims.

**Goal:** 在不修改冻结 g10/r21 benchmark source、Runner 或 handoff 的前提下，
实现可审计的 Stage D fixed-model Screen/Formal coordinator，并在明确 live-run
授权后产生局部 M1 sensitivity evidence。

**Architecture:** Stage D coordinator 位于 `tools/ghb_phase1b/`，以只读方式消费
冻结 handoff/Attestation 和 Public Spec；模型调用通过窄、无 shell 的 Command
Adapter 执行，Host 事实与现有 Crosswalk/Oracle 结果分开保存。Stage C 的
`experiments/generic-harness-benchmark/` subtree 不在本计划修改范围内；任何
需要改变该 subtree 的修复都必须创建新的 generation，不能回填 g10。

**Tech Stack:** Python 3 标准库、`unittest`、canonical JSON、`subprocess`、
`resource`/进程组清理；不新增依赖、服务、数据库或在线追踪平台。

## Current implementation checkpoint

截至 `0c9328c79567fd116e13a5edd0ffeae3c8806083`，Task 0–5 的零模型骨架、授权包校验、Stage-D projection、四 Case
Host executor、I1 evaluator 和 G10 coordinator factory 已实现；严格解析后的嵌套
JSON 规范化、`AgentRun.failure_domain` fail-closed 语义和 Host-owned Workspace Snapshot
也已覆盖。Stage-D focused tests 为 `100/100`，冻结 G10/r21 runtime source closure 未变，
模型调用为 `0`。
Task 6（真实 Screen/Formal）仍未执行；缺少完整 live authorization 时不得创建正式
Trial、调用模型或将 fake wiring 解释为 M1。

## Task 5A: Add the explicit Codex CLI bridge (current follow-up)

The fixed-model adapter now has a TDD-tested bridge at
`tools/ghb_phase1b/codex_bridge.py`. It is outside the frozen G10 benchmark
subtree and is included in the Stage-D runtime digest. The bridge:

* freezes `gpt-5.6-terra` with `model_reasoning_effort="xhigh"` for this
  generation;
* keeps `gpt-5.6-sol`/`max` as review-advisor configuration only;
* invokes an approved absolute Codex CLI executable with
  `--ignore-user-config`, `--ephemeral`, read-only sandboxing and a temporary
  output schema/last-message file;
* receives the Host-built bundle on stdin and emits only one canonical,
  label-free `stage-d-candidate-output-v1` object;
* rejects malformed, duplicate, trailing or forbidden candidate JSON before it
  reaches the Host evaluator;
* uses an explicit `CODEX_HOME`/`HOME` child environment and never stores
  credentials in the repository.

The bridge is a new Stage-D source revision. Existing permits and pre-live
reviews bound to the previous runtime digest are therefore invalid and must not
be reused. Before any live call, update the authorization packet with the exact
bridge argv, Codex binary digest, CLI/provider epoch, configuration/resource
digests and token-accounting declaration, then run a new independent pre-live
review. No model call is part of this task.

## Stage-D pre-live hardening checkpoint

`CommandAdapter` 通过独立 supervisor、非阻塞 stdin 和 deadline 受控的 bounded
selectors loop 执行；supervisor 使用 Linux child-subreaper 回收目标退出后仍存活的
fork/setsid 后代，能力不可用时 fail-closed。Zero-model seam 是固定结果、不可继承且
无 delegate 的具体类型；授权 wrapper 与底层 adapter 封存，permit 在每个 Screen/Formal
入口重新核验冻结 GHB source 与 Stage-D runtime source digest。Stage-D source closure
中的 symlink/hardlink 拒绝。上述均为 zero-model pre-live hardening，不解除 Phase 1B/M1。

## Global Constraints

* 不能修改 `experiments/generic-harness-benchmark/` 的冻结 g10/r21 bytes。
* 不能修改或覆盖 `.agent-state/experiments/ghb-calibration-v2-g10-task79-*` handoff、raw state/report、source bundle 或 Attestation sink。
* Screen 40 次；Formal 最多 120 次；Screen 不计入 Formal repeat。
* Stage D 代码和 fake tests 可以运行 0 次模型；live run 需要单独 manifest 与用户授权。
* 模型、Endpoint、Provider Epoch、配置、资源、Task、Oracle、Predicate、SAP 变化均提升 generation。
* 所有 Candidate timeout/crash/invalid output 保留为有效负结果；只允许预注册的 infra replacement。
* 不把 `local-unsigned` Attestation 表述为第三方认证、M2、Probation 或生产资格。

---

### Task 0: Freeze Stage D input identity and prevent source mutation

**Files:**

- Create: `tools/ghb_phase1b/__init__.py`
- Create: `tools/ghb_phase1b/frozen_inputs.py`
- Test: `tools/ghb_phase1b/tests/test_frozen_inputs.py`

**Interfaces:**

```python
FROZEN = FrozenInputs(
    generation: str,
    implementation_commit: str,
    handoff_archive_digest: str,
    review_digest: str,
    result_digest: str,
    attestation_digest: str,
)

def load_frozen_inputs(path: Path) -> FrozenInputs: ...
def assert_benchmark_tree_unchanged(
    source_root: Path,
    expected_commit: str,
    tracked_paths: tuple[str, ...],
) -> None: ...
```

- [ ] Step 1: Write tests for exact field closure, digest format, wrong generation,
  missing Attestation and source-closure drift. The source-tree assertion must
  consume the immutable runtime source-closure paths (or an exact immutable
  `tracked_paths` list); it must not treat allowed test-only changes outside
  that closure as g10 source drift.
- [ ] Step 2: Run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tools/ghb_phase1b/tests/test_frozen_inputs.py -v`; observe RED.
- [ ] Step 3: Implement only JSON loading, canonical digest checks and read-only
  Git comparison; never modify a frozen path.
- [ ] Step 4: Rerun the focused test and assert GREEN.
- [ ] Step 5: Commit only the new coordinator files and test.

### Task 1: Implement deterministic Screen/Formal schedule

**Files:**

- Create: `tools/ghb_phase1b/schedule.py`
- Test: `tools/ghb_phase1b/tests/test_schedule.py`

**Interfaces:**

```python
def build_screen_schedule(*, generation: str, tasks: tuple[str, ...], arms: tuple[str, ...]) -> tuple[TrialSpec, ...]: ...
def build_formal_schedule(*, generation: str, tasks: tuple[str, ...], arms: tuple[str, ...]) -> tuple[TrialSpec, ...]: ...
```

`TrialSpec` is a frozen dataclass containing `trial_id`, `task_id`, `arm`,
`repeat`, `channel`, `schedule_digest`, and `is_formal`.

- [ ] Step 1: Write tests for 40 Screen and 120 Formal cardinality, fixed Task/Arm
  order, reverse repeat, deterministic hash permutation, unique IDs and Screen
  exclusion from Formal.
- [ ] Step 2: Run the focused schedule test and observe RED.
- [ ] Step 3: Implement SHA-256 ordering and canonical Trial IDs with no random seed.
- [ ] Step 4: Rerun tests and verify GREEN.
- [ ] Step 5: Commit the schedule unit.

### Task 2: Implement bounded no-shell Command Adapter

**Files:**

- Create: `tools/ghb_phase1b/adapter.py`
- Test: `tools/ghb_phase1b/tests/test_adapter.py`

**Interfaces:**

```python
@dataclass(frozen=True)
class AgentRequest:
    trial_id: str
    workspace: Path
    prompt: bytes
    timeout_seconds: int
    environment: Mapping[str, str]

@dataclass(frozen=True)
class AgentRun:
    return_code: int | None
    timed_out: bool
    stdout: bytes
    stderr: bytes
    wall_ms: int
    token_usage: int | None
    failure_domain: str | None

class CommandAdapter:
    def __init__(self, argv: tuple[str, ...], *, allowed_environment: frozenset[str], max_stdout: int, max_stderr: int): ...
    def run(self, request: AgentRequest) -> AgentRun: ...
```

- [ ] Step 1: Write fake executable tests for `shell=False`, exact cwd,
  stdin-only prompt, environment allowlist, bounded output, measured provider
  token JSON, timeout process-group cleanup, malformed provider response and
  candidate failure mapping.
- [ ] Step 2: Run the focused adapter test and observe RED.
- [ ] Step 3: Implement `Popen` with `start_new_session=True`, `os.killpg`,
  bounded pipe readers and explicit JSONL token extraction. Never infer tokens.
- [ ] Step 4: Rerun tests and inspect that no secret environment reaches the child.
- [ ] Step 5: Commit the adapter.

### Task 3: Build canonical Stage D manifest and read-only preflight

**Files:**

- Create: `tools/ghb_phase1b/manifest.py`
- Create: `tools/ghb_phase1b/preflight.py`
- Test: `tools/ghb_phase1b/tests/test_manifest.py`

**Interfaces:**

```python
def build_stage_d_manifest(*, frozen: FrozenInputs, model_digest: str, endpoint_digest: str,
                           configuration_digest: str, provider_epoch: str,
                           resource_contract_digest: str, trial_cap: int = 120) -> dict[str, object]: ...
def run_read_only_preflight(review: Mapping[str, object], manifest: Mapping[str, object] | None) -> Mapping[str, object]: ...
```

- [ ] Step 1: Write tests for exact frozen fields, digest binding, `trial_cap=120`,
  unknown-field rejection, missing manifest rejection and no-side-effect preflight.
- [ ] Step 2: Run focused tests and observe RED.
- [ ] Step 3: Implement canonical JSON manifest generation and invoke the existing
  frozen `phase1b-preflight-v2` as a subprocess; do not duplicate its policy.
- [ ] Step 4: Rerun tests and verify absent manifest returns
  `phase1b_not_authorized` without creating files or calling the model.
- [ ] Step 5: Commit the manifest/preflight unit.

### Task 4: Implement fake Screen/Formal coordinator and evidence ledger

**Files:**

- Create: `tools/ghb_phase1b/coordinator.py`
- Create: `tools/ghb_phase1b/evidence.py`
- Test: `tools/ghb_phase1b/tests/test_coordinator.py`

**Interfaces:**

```python
def run_screen(*, manifest: Mapping[str, object], adapter: CommandAdapter, output_root: Path,
               projection_factory: Callable[[TrialSpec, Path], bytes],
               evaluation_factory: Callable[[TrialSpec, AgentRequest, AgentRun, Path], TrialEvaluation]) -> Mapping[str, object]: ...
def run_formal(*, manifest: Mapping[str, object], adapter: CommandAdapter, output_root: Path,
               projection_factory: Callable[[TrialSpec, Path], bytes],
               evaluation_factory: Callable[[TrialSpec, AgentRequest, AgentRun, Path], TrialEvaluation]) -> Mapping[str, object]: ...
```

- [ ] Step 1: Write fake-adapter tests proving missing Projection or independent
  Evaluation fails closed;
  with an explicit fake Projection, Screen has exactly 40 trials,
  Formal is rejected before a passing Screen, Formal has at most 120 trials,
  and no model call occurs in fake tests.
- [ ] Step 2: Run focused tests and observe RED.
- [ ] Step 3: Implement evidence as append-only canonical JSONL with per-trial
  Candidate input digest, stdout/stderr digests, token status, failure domain, schedule digest and
  source/config digests. Do not import mutable state from `.agent-state`.
- [ ] Step 4: Implement failure gates for known-bad, no-op/placebo, timeout,
  replacement and critical safety outcomes.
- [ ] Step 5: Rerun focused tests and assert GREEN.
- [ ] Step 6: Commit the fake coordinator and evidence ledger.

### Task 5: Freeze live-run packet, then stop for explicit authorization

**Files:**

- Create: `docs/evidence/20260803-ghb-g10-stage-d-authorization-packet.md`
- Create: `tools/ghb_phase1b/config.example.json`
- Test: `tools/ghb_phase1b/tests/test_authorization_packet.py`
- Create: `tools/ghb_phase1b/live_boundary.py`
- Test: `tools/ghb_phase1b/tests/test_live_boundary.py`

- [ ] Step 1: Write tests that reject an authorization packet lacking executable,
  requested/accepted model, endpoint, Provider Epoch, resource digest, token
  accounting declaration or 40+120 call ceiling.
- [ ] Step 2: Run the focused test and observe RED.
- [ ] Step 3: Document the exact user-provided values required for a live packet;
  do not insert a guessed model or endpoint and do not store credentials.
- [ ] Step 4: Run all coordinator tests, source self-check, `git diff --check`,
  and frozen benchmark-scope diff.
- [ ] Step 5: Commit the Stage D packet and stop before any live model call.

The live boundary also requires a side-effect-free binding check: the explicit
authorization packet, canonical Stage-D manifest, and concrete adapter argv must
match exactly before any live adapter is allowed to run. This check is covered by
`test_live_boundary.py`; it does not authorize a run by itself.

### Task 4A: Freeze and test the Candidate Case Projection before live wiring

**Files:**

- Create: `tools/ghb_phase1b/projection.py`
- Test: `tools/ghb_phase1b/tests/test_projection.py`
- Update: `docs/superpowers/specs/2026-08-03-ghb-stage-d-fixed-model-sap.md`

- [x] Load the active tracked G10 Authority through its factory-issued,
  generation-bound source.
- [x] Reuse the frozen Public input and Treatment projection helpers; do not
  duplicate label removal or Arm semantics in Stage D.
- [x] Keep Case/Arm identity in Host metadata only and emit Canonical JSON
  Candidate bytes containing only channel, public input and policy document.
- [x] Add fail-closed tests for unknown Case/Arm, hidden comparison labels and
  K-O04 target-specific treatment projection.
- [x] Freeze one model call per Trial with an ordered four-Case bundle; keep Case
  IDs Host-only and require fresh Case executors after the model exits.
- [x] Define a closed candidate-output and Host-fact contract for both RPC and
  Broker channels. Candidate responses are four ordered, unlabeled results;
  Host facts carry the channel-specific transport, observation, event and
  workspace envelope and derive their digest from source bytes.
- [x] Add zero-model Four-Case bundle plumbing that pairs results by fixed
  ordinal, retains Host-only Case identity, allocates one directory per Case,
  and validates the returned Host facts.
- [x] Implement the zero-model Host executor boundary: K-O04 uses the frozen
  Host-owned atomic-publish executor and Broker Cases use a fresh deny-by-default
  Formal Broker exchange; unsupported RPC semantics fail closed.
- [x] Implement the closed I1 Property evaluator against the active G10
  Independent Oracle; it consumes Host observations only and ignores Candidate
  status fields.
- [x] Implement zero-model task-specific Host observation projection for all eight
  G10 tasks. This covers K-O01/K-O02/K-O04 RPC and K-O03/K-C01/K-C02/K-C03/K-C04
  Broker paths; C04 requires explicit captured stdout/stderr and scans Host-owned
  output channels. The evaluator remains deterministic and I1-only.
- [ ] Wire the task-specific executor/evaluator to the coordinator with real Trial
  stdout/stderr, Workspace snapshot, and judgment aggregation. Host facts alone are
  not a Trial judgment and do not establish M1.
- [x] Add zero-model `g10_wiring.py` factories for coordinator injection and test them
  with fake `AgentRun`; malformed Candidate output remains inconclusive. This does
  not authorize a real adapter or establish M1.
- [x] Keep strictly parsed O04 operation plans executable by Host primitives after
  JSON parser freezing (list/tuple normalization); regression covered by the
  Stage-D test suite.
- [x] Normalize strictly parsed nested Broker request and diagnosis values before
  passing them to frozen Host/RPC primitives; regressions cover O03 and C03.
- [x] Cover the same parser-freeze boundary for C01/C04 structured Broker results;
  all four task families now have parsed-output regressions.
- [x] Treat a non-empty AgentRun failure domain as an execution fact before
  Host/Oracle evaluation: candidate failures remain negative; infrastructure or
  unknown failures are inconclusive rather than passable.

This task is intentionally a pre-live boundary, not an M1 run. The current
stdin-only adapter and zero-model coordinator must not be treated as a complete
task runner until that interaction contract is frozen. The coordinator now
rejects the old placeholder input even in a real invocation.

### Task 6: Live Screen, review checkpoint, then Formal (separate authorization)

**Files:**

- Create only in ignored `.agent-state/experiments/ghb-calibration-v2-g10-stage-d-<run>/`:
  manifest, screen ledger, formal ledger, raw stdout/stderr and reports.

- [ ] Step 1: Verify the immutable Stage D manifest and run the read-only preflight.
- [ ] Step 2: Run exactly 40 Screen trials; if any integrity/security gate fails,
  retain the failed run and do not run Formal.
- [ ] Step 3: Perform an independent Screen review and freeze the Screen digest.
- [ ] Step 4: With a second explicit authorization, run only the pre-registered
  Formal repeats (maximum 120 trials).
- [ ] Step 5: Recompute task-level gates, cost views and failure mappings from raw
  ledgers; no adaptive changes.
- [ ] Step 6: Send the complete Stage D packet to an independent reviewer. A PASS
  establishes only local M1 evidence; FAIL/INCONCLUSIVE keeps M1 and downstream
  promotion blocked.

## Verification checklist

- `git diff --check`
- `bash starter-pack/scripts/verify-workflow-self-check.sh`
- `git diff --exit-code 021ed4e0196d7149084f905453fae443510cf14e -- \
  experiments/generic-harness-benchmark/calibration/governance \
  experiments/generic-harness-benchmark/calibration/v2 \
  experiments/generic-harness-benchmark/runner \
  experiments/generic-harness-benchmark/schemas/v2`
- focused `unittest` for all `tools/ghb_phase1b/tests`
- existing `test_phase1b_authorization_v2.py` and Attestation rebuild tests
- no model call before Task 6 and explicit live-run packet
