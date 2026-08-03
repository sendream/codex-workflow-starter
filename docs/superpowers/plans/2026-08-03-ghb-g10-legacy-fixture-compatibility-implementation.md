# G10 Semantic Fixture Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将仓库内的 Verifier-B 语义测试夹具从已撤销的 G9 固定值迁移为当前 G10 生成契约，使完整测试套件不再因旧 generation、slot 数量、mutation 数量或 Authority 默认值而在 setup 阶段失败。

**Architecture:** 不修改 G10 Runner、Authority、Schema、Verifier 实现和 r20 原始工件。仅修改 `tests/` 中的 characterization/semantic fixture：所有数量、任务顺序、mutation row/vector、Formal limits 和 AuthoritySource 都从 `generation_execution_profile_v2` 与当前 G10 Authority 派生；保留 G9 旧测试为显式 historical characterization，不允许其输出资格或 Attestation。

**Tech Stack:** Python 3 `unittest`、G10 generation profile、factory-issued `AuthoritySource`、现有 Verifier-B test helpers；不新增依赖，不调用模型，不运行 Phase 1B。

## Global Constraints

- r20 Stage-C handoff archive、report、source bundle 和 ignored raw roots 不得修改、覆盖或复用。
- `experiments/generic-harness-benchmark/runner`、`calibration/v2`、`calibration/governance`、`schemas/v2` 不在本任务写入范围。
- 任何 G10 夹具变更只影响 tests；重新验证后仍必须保持 `global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_ready=false`。
- G9 已撤销；历史 G9 test 只能作为 characterization，不能作为当前 generation gate。
- 每个行为修改必须遵循 TDD：先添加失败测试，确认 RED，再写最小夹具实现并确认 GREEN。

### Task 75: Freeze the compatibility contract and write the failing guard

**Files:**
- Create: `experiments/generic-harness-benchmark/tests/test_verifier_b_g10_fixture_contract.py`
- Create: `docs/superpowers/specs/2026-08-03-ghb-g10-legacy-fixture-compatibility-design.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: `generation_execution_profile_v2.profile_for_generation(G10)` and active G10 Authority files.
- Produces: a deterministic guard that rejects revoked-G9 constants in the active semantic fixture and proves the compatibility task is test-only.

- [x] **Step 1: Write the failing guard**

  Assert that `test_verifier_b_v2.py` declares the active generation as G10, uses profile-derived limits, and does not hard-code the revoked G9 fixture generation.

- [x] **Step 2: Run the guard and confirm RED**

  Run:

  ```bash
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner \
    python3 -m unittest \
    experiments.generic-harness-benchmark.tests.test_verifier_b_g10_fixture_contract -v
  ```

  Expected: FAIL because the current semantic fixture still declares `ghb-calibration-v2-g9` and G9 limits.

- [x] **Step 3: Record the contract**

  Freeze these machine-checkable facts in the spec and root state: G10 has 8 ordered tasks, 40 generated slots, 64 adversarial slots, 63 mutation rows, 95 mutation vectors, 167 total slots, and Formal limits `1536/536870912/4194304`; no test fixture may issue an Attestation or enable Phase 1B.

### Task 76: Make the semantic fixture generation-aware

**Files:**
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_g10_fixture_contract.py`

**Interfaces:**
- Consumes: G10 profile, `critical-mutations.json`, `global_m0_mutation_targets_v2.design_rows()`, and a factory-issued G10 `AuthoritySource`.
- Produces: generation-aware constants/helpers for the existing semantic tests.

- [x] **Step 1: Add tests for profile-derived counts and mutation rows**

  The guard must compare fixture task order, slot counts, mutation row/vector counts, and Formal limits to `profile_for_generation(G10)` rather than literals.

- [x] **Step 2: Run the focused guard and confirm RED**

- [x] **Step 3: Replace G9 constants with G10 profile-derived values**

  Set `GENERATION = G10`; derive `TASK_IDS`, critical tasks, adversarial case coverage, Formal limits, and mutation rows/vector suffixes from the active profile/catalog. Replace the default mutation observer call with `observe_for_generation(..., expected_generation=GENERATION)`.

- [x] **Step 4: Bind business-case leaf construction to a factory-issued G10 AuthoritySource**

  Open the active G10 source through the existing producer authority factory and pass it to `execute_business_case`; do not bypass source binding or construct an AuthoritySource directly.

- [x] **Step 5: Run focused fixture tests and confirm GREEN**

  Run the new guard and the existing G10-specific tests. Expected: no revoked-generation setup error and no G9 default-authority error.

### Task 77: Close the compatibility regression boundary

**Files:**
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_g10_fixture_contract.py`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: generation-aware fixture and existing G10 tests.
- Produces: a reviewer-readable compatibility result; it does not produce M0/Attestation.

- [x] **Step 1: Add negative tests for revoked-G9 and stale counts**

  Verify that a copied G9 fixture is rejected as historical and that a G10 fixture cannot silently use 122 slots, 50 rows, 82 vectors, or G9 Formal limits.

- [x] **Step 2: Run the semantic fixture boundary suite**

  Run:

  ```bash
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner \
    python3 -m unittest discover \
    -s experiments/generic-harness-benchmark/tests \
    -p 'test_verifier_b*.py' -v
  ```

  The former monolithic G9 characterization class is explicitly skipped under G10 and cannot affect the active result. The active G10 contract suite is the executable boundary; it must report the historical skip rather than silently treating it as a G10 pass.

- [x] **Step 3: Run repository validation**

  Run `python3 -m compileall -q experiments/generic-harness-benchmark/tests`, `git diff --check`, and `bash starter-pack/scripts/verify-workflow-self-check.sh`.

- [x] **Step 4: Update status without authorizing downstream gates**

  Record the compatibility result as local test-fixture evidence only. Keep M0, Attestation, Phase 1B, model calls, and production claims blocked pending a new independent review of the refreshed evidence boundary.
