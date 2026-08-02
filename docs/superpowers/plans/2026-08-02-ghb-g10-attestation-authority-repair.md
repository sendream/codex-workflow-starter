# GHB g10 Attestation Authority Repair Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复冻结 g10 Attestation 的 Generation Index Schema/Verifier 绑定，并在不复用旧 handoff、不运行模型的前提下重新建立可独立复核的 Task70 证据链。

**Architecture:** 保留 g10 的任务、Arm、Oracle、Runner 和零模型结果语义；只修复尚未成功发证的 Attestation consumer binding。任何源码变化都使旧 handoff 失效，先生成新的 source bundle/handoff revision，再重新验证 Review Record，最后重跑 Task70；旧 handoff 与旧记录只作为历史证据保留。

**Tech Stack:** Python 3、JSON Schema 本地校验器、Verifier B、content-addressed Stage C handoff、原子 Attestation publisher、unittest。

## Global Constraints

- 不运行模型、Phase 1B、M1/M2、Probation 或生产流程。
- 不覆盖旧 g10 handoff、旧 Review Record 或旧 blocked 结果。
- g9 immutable baseline 必须保持字节不变。
- g10 的任务/Arm/Oracle/Runner 语义不变；仅修复 Attestation schema 与 validator 的代际绑定。
- 修复后的 source bundle、handoff、Review Record 和 Attestation 必须重新绑定实际源码摘要。
- 在第二次独立重建 PASS 前，不宣称对外 M0、Attestation 或 Phase 1B 资格。

---

### Task 71: Freeze the regression for g10 Attestation binding

**Files:**
- Create: `experiments/generic-harness-benchmark/tests/test_g10_attestation_authority_repair_v2.py`
- Test: `experiments/generic-harness-benchmark/schemas/v2/instrument-calibration-attestation.schema.json`
- Test: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

**Interfaces:**
- Consumes: the g10 index-name rule `generation--sha256(generation)--index.json`.
- Produces: failing tests that distinguish a real g10 index from the stale g9 index and require Verifier B to accept only the exact generation/index pair.

- [x] **Step 1: Write the failing tests**

```python
def test_g10_schema_accepts_the_actual_g10_generation_index_name():
    payload = valid_g10_attestation()
    issues = validate_schema(payload, load_g10_schema())
    assert issues == ()


def test_verifier_accepts_g10_and_rejects_a_stale_index_name():
    payload = valid_g10_attestation()
    verifier_b.validate_attestation(
        payload,
        expected_result_digest=payload["verified_generation_result_digest"],
    )
    stale = dict(payload)
    stale["generation_index_name"] = g9_index_name()
    with pytest.raises(verifier_b.VerifierContractError):
        verifier_b.validate_attestation(stale)
```

- [x] **Step 2: Run the focused test and verify RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_g10_attestation_authority_repair_v2.py' -v
```

Expected: FAIL because the Schema still expects the g9 index name and Verifier B still rejects `ghb-calibration-v2-g10`.

### Task 72: Make Schema and Verifier generation-aware

**Files:**
- Modify: `experiments/generic-harness-benchmark/schemas/v2/instrument-calibration-attestation.schema.json`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_g10_attestation_authority_repair_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_generation_migration_g9.py`

**Interfaces:**
- `verifier_b.validate_attestation(value, expected_result_digest=None) -> Attestation` must derive the expected index name from `value["generation"]`, allow only registered g9/g10 generation literals, and reject every mismatched index.
- The v2 Schema must accept the registered g9/g10 generation/index envelope; the Verifier remains the exact generation-to-index enforcement point.

- [x] **Step 1: Update the Schema with a closed generation/index envelope**

Replace the stale single `const` index with a closed `enum`/conditional-compatible shape that accepts only the registered g9 and g10 literals and their 64-hex index names. Keep `additionalProperties=false` and keep `schema_version` forbidden.

- [x] **Step 2: Implement the minimal Verifier fix**

Use the existing `_identifier_key`/SHA rule:

```python
_ATTESTATION_GENERATIONS = frozenset({"ghb-calibration-v2-g9", "ghb-calibration-v2-g10"})

if generation not in _ATTESTATION_GENERATIONS:
    _fail("Attestation generation is not registered")
expected_index_name = (
    "generation--" + hashlib.sha256(generation.encode("utf-8")).hexdigest()
    + "--index.json"
)
if selected["generation_index_name"] != expected_index_name:
    _fail("Attestation generation index binding is invalid")
```

Do not weaken digest, key, or generation revocation checks.

- [x] **Step 3: Run the focused tests and the existing Schema/Verifier migration tests**

The dedicated g10 binding tests, the g9→g10 migration tests and the four
Schema tests pass. The historical `test_verifier_b_v2.py` module still
constructs revoked g9 fixtures and is not treated as a current-generation
regression gate; it remains a pre-existing historical fixture mismatch until
its generation is deliberately migrated in a separate task.

Run the new test, `test_generation_migration_g9.py`, `test_verifier_b_v2.py`, and `test_schemas.py`. Require g9 historical tests and g10 binding tests to pass together.

### Task 73: Re-freeze source and rebuild the g10 handoff

**Files:**
- Create ignored evidence under `.agent-state/experiments/ghb-calibration-v2-g10-task73-*`
- Create: `docs/evidence/20260802-ghb-g10-attestation-binding-rereview.md`
- Create: `docs/evidence/20260802-ghb-g10-attestation-binding-rereview-record.json`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: the corrected source tree, existing Task68 evidence roots, and the old handoff only as read-only historical input.
- Produces: a new source bundle/handoff revision with updated source and schema/verifier digests; no old archive is overwritten.

- [ ] **Step 1: Run the complete focused regression and g9 baseline**

Run the g10 authority/Schema/Verifier tests, Stage C focused tests, `compileall`, `git diff --check`, and the immutable g9 baseline. Record all RCs and digests before rebuilding.

- [ ] **Step 2: Rebuild the source bundle from the new full commit**

Use the existing Stage C source-bundle builder with the corrected commit. Verify every tracked source blob and mode, including the updated Schema and Verifier, and record a new source bundle digest. Do not copy the old source bundle.

- [ ] **Step 3: Rebuild and re-open the g10 handoff**

Materialize the existing deterministic logical roots into a new empty handoff root, bind the new source bundle and implementation head, repack twice, and require byte-identical archive/manifest digests. If any formal result or source binding changes unexpectedly, stop and keep Task70 blocked.

- [ ] **Step 4: Obtain an independent rereview**

The isolated reviewer must inspect the new source binding, rerun Verifier B, validate the g10 Attestation Schema/Verifier pair, and reject the stale old handoff. Only a clean bounded PASS may produce the new local-unsigned rereview record.

### Task 74: Re-run Task70 and close only if the second rebuild is exact

**Files:**
- Create: `docs/evidence/20260802-ghb-g10-m0-result.json`
- Create: `docs/evidence/20260802-ghb-g10-m0-attestation.json`
- Create: `docs/evidence/20260802-ghb-g10-attestation-rebuild-review.md`
- Create: `docs/evidence/20260802-ghb-g10-attestation-rebuild-review.json`
- Modify: root status files after all gates pass.

**Interfaces:**
- Consumes: only the new corrected handoff, new rereview record, and fresh empty Attestation sinks.
- Produces: byte-identical first/rebuild result and Attestation, validated by `validate-attestation-rebuild-review-v2`.

- [ ] **Step 1: Run `verify-global-m0-v2` into a fresh empty sink**

Require `global_m0_independent_established=true`, `attestation_allowed=true`, and `phase1b_ready=false`. Construct the six-key g10 Attestation with the actual g10 index filename and validate it against the corrected Schema and Verifier.

- [ ] **Step 2: Run a second independent rebuild**

Use a different empty sink and a fresh verifier process. Require byte-identical result and Attestation bytes, no temp files, no replacement, and unchanged handoff roots.

- [ ] **Step 3: Validate the exact second-review record**

Run `validate-attestation-rebuild-review-v2`; require `PASS`, equal result/Attestation digests, exact handoff/review bindings, and no unresolved findings.

- [ ] **Step 4: Keep Phase 1B blocked and run final repository checks**

Run focused tests, source self-check, g9 baseline, `git diff --check`, and the Phase 1B negative preflight. Do not run any model.
