# GHB r19 Raw-Run Handoff Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 生成一个包含完整 raw Run/Run Manifest state/report 快照的 r19 Stage-C handoff，使隔离 reviewer 能离线重算 Phase1A，而不修改 benchmark 或放宽任何授权门。

**Architecture:** 保留 r18 immutable。r19 在 ignored operator space 使用 fresh `-r19` roots，从现有 frozen r16 state/report/runtime 以 descriptor-bound copy 建立 reservation-local snapshots，再把完整 snapshots 传给既有 `StageCHandoffInputs`。Stage-C public builder、Producer A、Verifier B 和 repack 逻辑保持同一 benchmark commit；只增加 raw evidence closure 和对应 TDD。

**Tech Stack:** Python 3.11+、POSIX descriptor-relative I/O、现有 Stage-C handoff builder、JSON canonical bytes、pytest/unittest、bash。

## Global Constraints

* 不修改 `experiments/generic-harness-benchmark/`；benchmark diff against `021ed4e0196d7149084f905453fae443510cf14e` 必须为零。
* 不运行模型、Phase 1B、Task70、`verify-global-m0-v2` 或 Attestation publisher。
* r18 全部 roots、report、archive、repack 和 review report immutable；r19 只使用 fresh `-r19` output roots。
* `global_m0_independent_established=false`、`attestation_allowed=false`、`phase1b_ready=false`、`phase1b_readiness=blocked` 在所有 r19 report 中固定。
* 所有 copied files 必须是 owner-owned regular files，目录 `0700`，文件 `0600`，拒绝 symlink、hardlink、special file、TOCTOU 和 unexpected inventory。
* Review 失败或工件缺失必须 fail-closed；不得创建 M0 review record 或 Attestation。

---

### Task 0: Freeze r18 and define fresh r19 authority

**Files:**
- Create: `docs/superpowers/specs/2026-08-03-ghb-r19-raw-run-handoff-closure-design.md`
- Create: `docs/superpowers/plans/2026-08-03-ghb-r19-raw-run-handoff-closure-implementation.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-operator-authorization.json`

**Interfaces:**
- Consumes: r18 report SHA `sha256:801f1998c4d9a83c7f6293bc57d9ca3937a742890dcc1849737083cb0f287513` and r18 archive/source/evidence digests.
- Produces: r19 path map, authorization record, and explicit `r18 immutable / r19 successor` boundary.

- [ ] **Step 1: Write the red test** that fails if any r19 output path already exists, if r18 is selected as input, or if r19 authorization does not bind all `-r19` roots.
- [ ] **Step 2: Run the test.** Expected: FAIL before implementation because the r19 authorization/path object does not exist.
- [ ] **Step 3: Create canonical r19 authorization** with fresh reservation/runtime/state/report/evidence/source/handoff/repack/capture/report paths, fixed implementation/source commits, r18 report digest, and explicit no-M0/no-Attestation scope.
- [ ] **Step 4: Run the test again.** Expected: PASS for exact path freshness and immutable r18 binding.
- [ ] **Step 5: Update root three files** with the r18 `INCONCLUSIVE` result and r19 active successor.

### Task 1: Add raw state/report snapshot contract tests

**Files:**
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-stage-c-worker.py`
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_task4a_stage_c_operator_contract.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_task4a_r19_raw_closure.py`

**Interfaces:**
- Consumes: existing `_copy_tree_bound`, `FrozenPaths`, `PreparedInputs` and `OperatorContract`.
- Produces: failing tests for full raw state/report closure and hostile filesystem inputs.

- [ ] **Step 1: Add RED tests** for: all raw state files copied byte-for-byte; report inventory includes all four report files; missing generation index; symlink; hardlink; FIFO; source leaf replacement between `fstat` and read; and unexpected extra file.
- [ ] **Step 2: Run only the new tests.** Expected: FAIL because r18 preparation still copies summary-only `validated-inputs`.
- [ ] **Step 3: Add tests for `PreparedInputs.state_root` and `.report_root`** asserting they are reservation-local and not the external source roots.
- [ ] **Step 4: Run the new tests again.** Expected: FAIL with the old summary-only roots or missing raw inventory.

### Task 2: Implement descriptor-bound full state/report snapshots

**Files:**
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-stage-c-worker.py`
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_task4a_stage_c_operator_contract.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-snapshot-inventory.json`

**Interfaces:**
- Consumes: r19 `FrozenPaths` and frozen r16 `state-r16`, `reports-r16`, `runtime-bundle-r16` inputs.
- Produces: `_copy_full_input_snapshot(source, destination, expected_inventory)` and r19 `PreparedInputs` whose `state_root`/`report_root` are complete reservation-local trees.

- [ ] **Step 1: Implement minimal snapshot helper** using descriptor-relative traversal and `_copy_tree_bound`; require owner `0600` regular leaves, `0700` directories, exact expected filenames/patterns, and one generation index.
- [ ] **Step 2: Run snapshot tests.** Expected: PASS for clean full copies and FAIL for all hostile mutations.
- [ ] **Step 3: Change r19 input preparation** so `state_root` points to a complete reservation-local raw state snapshot and `report_root` points to a complete reservation-local report snapshot; keep evidence manifest and runtime closure separate.
- [ ] **Step 4: Record `state_snapshot_digest`, `report_snapshot_digest`, file counts and raw file counts** in the r19 run report, without changing any pre-I2 authorization flags.
- [ ] **Step 5: Run the focused operator tests and Python compile check.** Expected: PASS; benchmark diff remains zero.

### Task 3: Bind r19 Stage-C paths and update A/B closure tests

**Files:**
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-stage-c-launcher.py`
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-stage-c-worker.py`
- Modify: `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_task4a_stage_c_operator_contract.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-review-package.md`

**Interfaces:**
- Consumes: Task 0 authorization and Task 2 snapshot helper.
- Produces: one-shot r19 launcher with fresh roots and A/B archive/repack byte equality.

- [ ] **Step 1: Add RED tests** rejecting any r18 path in r19 authorization or worker constants, and requiring the handoff logical manifest to contain raw `formal/state/run--*` entries.
- [ ] **Step 2: Run tests.** Expected: FAIL because current launcher is r18-bound and only reports scalar roots.
- [ ] **Step 3: Implement r19 path constants and exact authorization digest checks** without importing live Git or changing the benchmark source bundle.
- [ ] **Step 4: Make `StageCHandoffInputs.state_root`/`report_root` consume the complete snapshots and assert the generated handoff manifest contains raw state entries.
- [ ] **Step 5: Run focused tests, `bash -n`, `py_compile`, and benchmark-scope diff.** Expected: PASS.

### Task 4: Run the single fresh zero-model r19 formal handoff

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-launcher.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-entry.sh`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-worker.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-operator-authorization.json`

**Interfaces:**
- Consumes: reviewed r19 implementation bytes and frozen r16 provider roots.
- Produces: fresh r19 runtime/state/report/evidence/source/handoff/repack/capture roots and a run report.

- [ ] **Step 1: Preflight the exact r19 paths, source/benchmark binding, fixed helper/verifier digests, and no-model boundary.** Expected: PASS with all fresh roots absent.
- [ ] **Step 2: Execute the launcher exactly once** under `/usr/bin/env -i LC_ALL=C LANG=C TZ=UTC PATH=/usr/bin:/bin HOME=/nonexistent /usr/bin/python3 -I -B .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-launcher.py`; do not retry if it stops.
- [ ] **Step 3: Verify the report has `model_call_count=0`, all false/blocked flags, raw state/report snapshot digests, and A/B/original archive equality.
- [ ] **Step 4: Verify the archive contains complete `formal/state` raw files and no symlink/special entries.

### Task 5: Prepare independent global-M0 review handoff

**Files:**
- Create: `docs/superpowers/sdd/2026-08-03-ghb-r19-global-m0-review-request.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: r19 archive, source bundle, evidence/report roots, run report, and TDD results.
- Produces: a review request that explicitly requires offline `verify-phase1a-v2`, raw Run/Run Manifest inclusion/replacement replay, tamper probes, and a PASS/INCONCLUSIVE boundary.

- [ ] **Step 1: Write the review request** with exact r19 digests and commands; require reviewer to use a fresh `0700` root and not accept project flags as proof.
- [ ] **Step 2: Run a local non-authorizing extraction check** proving raw state entries are present; do not create M0/Attestation.
- [ ] **Step 3: Update root state** to `r19-stage-c-handoff-complete / global-m0-review-pending` only after the fresh handoff report passes local closure.

### Task 6: Independent review gate and stop boundary

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-global-m0-review.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: only the r19 review package and fresh archive/source/evidence roots.
- Produces: either a reviewer `PASS` report suitable for a later canonical local-unsigned record, or `INCONCLUSIVE/FAIL` with no M0/Attestation.

- [ ] **Step 1: Reviewer independently verifies archive/source/reports and executes the full 8-task/95-vector/tamper/replacement replay.**
- [ ] **Step 2: If any raw Run/Run Manifest is missing or any Critical/High finding remains, record `INCONCLUSIVE`/`FAIL` and keep all downstream flags false.
- [ ] **Step 3: Only if the reviewer independently returns PASS, request the separate canonical review-record/verify-global-M0 gate; do not combine review and authorization in this plan.

## Verification checklist

Before claiming this plan complete:

```bash
git diff --check
git diff --exit-code 021ed4e0196d7149084f905453fae443510cf14e -- experiments/generic-harness-benchmark
python3 -m py_compile \
  .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-worker.py \
  .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-launcher.py
bash -n .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-4a-r19-stage-c-entry.sh
```

The plan is complete only when an independent reviewer can consume the r19 archive
without access to the external `.agent-state` state/report roots. A local archive
reopen or matching digest is not sufficient to mark M0 or Attestation.
