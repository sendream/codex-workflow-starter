# Harness I2 g9 Provenance Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the g8 runtime-provenance and Evidence-I/O findings, migrate atomically to one fresh g9 zero-model generation, and prepare a reproducible independent-review handoff.

**Architecture:** Keep Runtime Bundle payload bytes generation-neutral and add a canonical generation/commit binding envelope that both Campaign A and Verifier B independently verify and bind into the Suite. Replace path resolution in Evidence Manifest validation with a flat, descriptor-relative safe-file contract and reuse the shared canonical writer.

**Tech Stack:** Python 3 standard library, `unittest`, canonical JSON/SHA-256, descriptor-relative POSIX file I/O, Git object verification, existing bubblewrap/runtime-bundle lane.

## Global Constraints

- Do not create a branch, worktree, dependency or service.
- Do not modify `starter-pack/`, Codex Home or a business project.
- Preserve all g8 source-independent artifacts and the failed I2 report.
- No model call, Attestation, M1/M2, Qualification, Promotion or Phase 1B in this plan.
- Every production behavior change follows RED→GREEN TDD.
- A failed full aggregate is retained as evidence; do not rerun to select a peak.
- g8 becomes stale only in the atomic g9 migration task.

---

### Task 49: Record g8 failure and freeze the successor contract

**Files:**
- Create: `docs/superpowers/specs/2026-07-30-harness-i2-g9-provenance-closure-design.md`
- Create: `docs/superpowers/plans/2026-07-30-harness-i2-g9-provenance-closure-implementation.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Consumes: isolated g8 review report and exact implementation commit.
- Produces: one authoritative g9 scope with A→D stage boundaries.

- [ ] **Step 1: Record the three findings**

Add the runtime stale-replay, authoritative symlink and double-LF findings to
the active root ledger. Set g8 to `I2=fail`, M0 false, Attestation false and
Phase 1B blocked.

- [ ] **Step 2: Freeze design and implementation authority**

Verify the design contains no placeholder, no implied I2 pass and no model
authorization.

- [ ] **Step 3: Validate documentation**

Run:

```bash
git diff --check
rg -n 'TBD|TODO|I2=pending' \
  docs/superpowers/specs/2026-07-30-harness-i2-g9-provenance-closure-design.md \
  docs/superpowers/plans/2026-07-30-harness-i2-g9-provenance-closure-implementation.md \
  task_plan.md findings.md progress.md
```

Expected: no placeholders; any historical `I2=pending` is explicitly
historical, while current g8 is `fail`.

- [ ] **Step 4: Commit**

```text
docs(ghb): freeze g9 provenance closure
```

---

### Task 50: Add the runtime binding envelope

**Files:**
- Create: `experiments/generic-harness-benchmark/runner/calibration/runtime_binding_v2.py`
- Create: `experiments/generic-harness-benchmark/tests/test_runtime_binding_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/runtime_bundle_v2.py`

**Interfaces:**
- Consumes: `runtime_bundle_v2.runtime_bundle_identity(manifest)`.
- Produces:
  - `build_runtime_binding(...) -> dict[str, object]`
  - `write_runtime_binding(bundle_root: Path, binding: Mapping[str, object]) -> None`
  - `verify_runtime_binding(..., expected_generation: str, expected_implementation_commit: str) -> dict[str, object]`
  - identity field `runtime_bundle_binding_digest`.

- [ ] **Step 1: Write the failing binding tests**

Tests must cover exact fields, canonical raw bytes, missing binding,
generation/commit/role/content drift, symlink/hardlink/special binding files,
and a real g8 payload bound as g8 presented to expected g9.

- [ ] **Step 2: Verify RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_runtime_binding_v2.py -v
```

Expected: FAIL because `runtime_binding_v2` and the required public interface
do not exist.

- [ ] **Step 3: Implement the minimal envelope**

Use exact canonical fields from the design. The payload manifest and objects
remain unchanged. Read and write `binding.json` with shared safe canonical
primitives.

- [ ] **Step 4: Verify GREEN**

Run the new module plus existing runtime-bundle tests. Require RC=0.

- [ ] **Step 5: Commit**

```text
fix(ghb): bind runtime payload provenance
```

---

### Task 51: Bind runtime provenance into Suite, Campaign and Verifier

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/formal_closure.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify: `experiments/generic-harness-benchmark/schemas/v2/*.json`
- Modify: focused Suite/Campaign/Verifier tests.

**Interfaces:**
- Consumes: `runtime_bundle_binding_digest` from Task 50.
- Produces: exact Suite field and independent A/B binding verification.

- [ ] **Step 1: Write failing end-to-end tests**

Add tests proving:

```text
g9 source + g8 runtime binding -> reject
g9 source + g9 binding with wrong implementation commit -> reject
g9 source + exact g9 binding -> proceed
Suite binding digest drift -> reject in A and B
```

Exercise `run_phase1a_v2`/`verify_phase1a_v2` or their public preparation path,
not only the binding helper.

- [ ] **Step 2: Verify RED**

Run the focused generation, formal namespace, phase1a, runtime projection and
Verifier B modules. Confirm the stale-runtime cases are accepted or the new
field is missing for the expected reason.

- [ ] **Step 3: Implement minimal Suite integration**

Add one exact Suite field. Campaign A and Verifier B each recompute the
binding from raw `binding.json`, source Head and payload identity. Producer
status cannot authorize the result.

- [ ] **Step 4: Verify GREEN**

Run the same focused module set. Require all stale/mixed cases to reject.

- [ ] **Step 5: Commit**

```text
fix(ghb): enforce suite runtime provenance
```

---

### Task 52: Harden Evidence Manifest file access and canonical output

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/evidence_manifest_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_evidence_manifest_v2.py`

**Interfaces:**
- Consumes: `shared.canonical.digest_file_at`, `load_object`, and
  `write_once_json`.
- Produces: flat descriptor-relative evidence validation and one canonical
  raw representation.

- [ ] **Step 1: Write failing filesystem tests**

Add real filesystem tests for authoritative and superseded leaf symlinks,
Evidence-root symlink, hardlink, FIFO, nested path, check/open swap, unlisted
result entry and exact raw writer bytes.

- [ ] **Step 2: Verify RED**

Run `test_evidence_manifest_v2.py`. Confirm at least the authoritative
symlink and double-LF tests fail for the reviewer-reproduced reasons.

- [ ] **Step 3: Implement descriptor-relative validation**

Open the Evidence root with `O_DIRECTORY|O_NOFOLLOW`, require one-component
paths, hash with `digest_file_at`, and build the exact inventory from the held
root descriptor. Replace the writer with `write_once_json`.

- [ ] **Step 4: Verify GREEN and mutation strength**

Run the focused test. Then temporarily restore the old `resolve()` or
double-LF behavior and confirm the corresponding regression test fails;
restore the fix and rerun green.

- [ ] **Step 5: Commit**

```text
fix(ghb): harden evidence artifact io
```

---

### Task 53: Pre-freeze adversarial gate

**Files:**
- Modify only tests if a coverage gap is found.
- Create ignored pre-freeze logs under `.agent-state/experiments/`.

**Interfaces:**
- Consumes: Tasks 50–52 on the still-recorded g8 source generation.
- Produces: evidence that the kernel fixes reject real stale and unsafe
  inputs before g9 is minted.

- [ ] **Step 1: Run focused adversarial suites**

Run runtime binding, runtime bundle, Evidence Manifest, generation, formal
namespace, phase1a and Verifier B test modules together.

- [ ] **Step 2: Run a real stale payload construct**

Use the immutable g8 Runtime Bundle payload, attach a canonical g8 envelope,
and invoke the g9-expected verification seam. It must reject based on
generation provenance rather than payload digest.

- [ ] **Step 3: Run repository diff checks**

Require no write to any g8 ignored artifact and no starter-pack diff.

- [ ] **Step 4: Commit any test-only closure**

```text
test(ghb): close g9 prefreeze adversarial gate
```

If no test change is required, record the command evidence without an empty
commit.

---

### Task 54: Migrate the formal generation atomically to g9

**Files:**
- Modify: all frozen `calibration/v2` task, arm, oracle, policy, Crosswalk,
  Mutation and generation Authority files.
- Modify: generation constants in calibration/verifier implementations.
- Modify: exact g9 Schema constants and tests.
- Modify: `experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`.

**Interfaces:**
- Consumes: the passing pre-freeze kernel.
- Produces: only g9 active; g8 immutable and stale.

- [ ] **Step 1: Write failing migration tests**

Require:

```text
g8 status=stale
g8 replacement=g9
g9 is the only active generation
every frozen authority says g9
mixed g8/g9 inputs reject
```

- [ ] **Step 2: Verify RED**

Run revocation, source-binding, Schema, authority and generation tests.
Confirm they fail because g9 is not registered.

- [ ] **Step 3: Apply the exact migration**

Update all generation bindings as one mechanical change. Do not change task
semantics or add a second active generation.

- [ ] **Step 4: Verify GREEN**

Run migration validator plus the focused modules. Search for active g8
hardcodes; only historical fixtures and explicit stale tests may remain.

- [ ] **Step 5: Commit**

```text
fix(ghb): migrate provenance closure to g9
```

---

### Task 55: Run the complete g9 zero-model closure

**Files:**
- Create ignored g9 runtime/state/report/evidence roots under `.agent-state/`.
- Modify root state files only after raw results exist.

**Interfaces:**
- Fresh Runtime Bundle contains generation-neutral payload plus canonical g9
  binding.
- Campaign and Verifier B produce byte-identical canonical reports.
- No model call occurs.

- [ ] **Step 1: Run the full GHB aggregate once**

```bash
/usr/bin/time -v \
env PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*.py' -v
```

Retain the raw log and exact resources. A failure returns to RED→GREEN with a
new commit before any new full run.

- [ ] **Step 2: Freeze a clean g9 Runtime Bundle and binding**

Bind the exact implementation commit, g9 generation, role and payload
digests. Re-verify raw canonical bytes before campaign execution.

- [ ] **Step 3: Run one fresh zero-model campaign**

Require 122 logical slots, 40 generated, 32 Critical adversarial, 50 Mutation
rows, 82 vectors, zero model calls and zero unmapped completed runs.

- [ ] **Step 4: Run independent Verifier B**

Require RC=0 and byte equality for Campaign, Verifier and report output.

- [ ] **Step 5: Build canonical Evidence Manifest and deterministic handoff**

Require four exact authoritative purposes, no unsafe entry, canonical raw
manifest bytes, deterministic repack and recorded archive SHA-256.

- [ ] **Step 6: Run repository validation**

```bash
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
git status --short
```

Also run the migration/source-binding validator.

- [ ] **Step 7: Commit**

```text
docs(workflow): close g9 zero-model evidence
```

---

### Task 56: Independent g9 gate and Stage C transition

**Files:**
- Preserve the g9 handoff read-only.
- Modify root state files only with the exact independent verdict.
- If and only if PASS, create the Stage C global-M0 design and plan.

**Interfaces:**
- Consumes: exact implementation commit and complete deterministic g9
  handoff.
- Produces: independent verdict; a PASS permits Stage C, not Phase 1B.

- [ ] **Step 1: Submit exact g9 handoff**

The reviewer must independently verify archive safety, source ancestry,
Runtime binding, Evidence path safety, canonical bytes, 122/82/0 counts and
the four Critical task contracts.

- [ ] **Step 2: Apply verdict mechanically**

`FAIL` or `INCONCLUSIVE` keeps M0 false, Attestation false and Phase 1B
blocked. `PASS` establishes only bounded Critical Oracle I2 and permits a
separate global-M0 plan.

- [ ] **Step 3: Transition**

After a valid PASS, freeze the Stage C specification. Do not enter Phase 1B
until global M0 independently passes.

## Final acceptance checklist

- [ ] g8 I2 FAIL is the current recorded fact.
- [ ] Runtime payload and provenance envelope are separate.
- [ ] Real stale g8 provenance fails under g9 despite identical payload bytes.
- [ ] Suite, Campaign A and Verifier B bind the envelope digest.
- [ ] Evidence artifacts use flat descriptor-relative no-follow I/O.
- [ ] Evidence Manifest raw bytes equal the one canonical representation.
- [ ] g8 is immutable/stale and only g9 is active after migration.
- [ ] Full regression and fresh zero-model g9 replay pass.
- [ ] 122 slots, 82 vectors, zero model calls and no unmapped runs.
- [ ] No Attestation or Phase 1B action occurs in this plan.

