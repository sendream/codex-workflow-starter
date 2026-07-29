# Harness I2 g6 Measurement Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a fresh zero-model g6 generation whose four Critical Oracle outcomes, runtime bytes and revocation provenance are independently reconstructible by Verifier B.

**Architecture:** Add one verifier-owned raw-binding stage before all Critical task projections, route K-O04 through the same property/outcome evaluator as the three control tasks, and make a content-addressed runtime projection a mandatory Suite input for campaign and verification. Preserve g5 artifacts unchanged and advance all formal Authority to g6 only after focused RED→GREEN cycles pass.

**Tech Stack:** Python 3.12 standard library, `unittest`, canonical JSON, SHA-256, Git object verification, bubblewrap, existing single-FD RPC/Broker transport and file-based Formal Namespace.

## Global Constraints

- Work directly in `/home/lsy/code/codex-workflow`; do not create a branch or worktree.
- Do not add dependencies, services, databases or model calls.
- Do not modify starter-pack, Codex Home or a business project.
- Use `apply_patch` for source and documentation edits.
- Write and run a focused failing test before every production behavior change.
- Never rewrite g5 state, report, evidence or handoff artifacts.
- g6 output must keep I2 pending, M0 false, Attestation false and Phase 1B blocked.
- Runtime replay proves byte identity only; it does not claim cross-kernel or cross-Host behavior equivalence.

---

### Task 26: Freeze g6 scope and close revocation provenance

**Files:**
- Modify: `experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/revocation.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Test: `experiments/generic-harness-benchmark/tests/test_revocation_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**
- Produces: active successor `ghb-calibration-v2-g6`.
- Produces: `verify_evidence_commit(repo_root: Path, commit: str, implementation_commit: str) -> str`.
- Produces: complete Formal revocation rows retaining evidence commit, issuer and reason codes.

- [ ] **Step 1: Write failing revocation tests**

Add these exact test methods:

- `test_g5_is_stale_and_replaced_by_g6`
- `test_unresolvable_evidence_commit_is_rejected`
- `test_non_commit_evidence_object_is_rejected`
- `test_evidence_commit_must_be_ancestor`
- `test_formal_revocation_authority_retains_complete_record`

The tests must prove the current g5 registry and projected Formal rows are
insufficient.

- [ ] **Step 2: Run RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_revocation_v2.py \
  -v
```

Expected: the g6/provenance tests fail for missing successor, missing Git object
verification or dropped fields.

- [ ] **Step 3: Implement commit verification and complete projection**

Use `git cat-file -e <sha>^{commit}` and `git merge-base --is-ancestor` without
shell interpolation. Preserve the complete canonical registry row in Formal
Authority and bind the raw registry digest.

- [ ] **Step 4: Repair the historical evidence commit and add the g5 stale record**

Correct the g4→g5 record to the resolvable full SHA for `1c738baf`, then add a
g5→g6 record referencing the committed g6 design baseline `20e5ce4` using its
full resolvable SHA from `git rev-parse 20e5ce4`.

- [ ] **Step 5: Run GREEN and commit**

Run the focused revocation and Verifier tests. Commit:

```text
fix(ghb): close g6 revocation provenance
```

### Task 27: Unify K-O04 property and outcome reconstruction

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Test: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_independent_oracle_mutation_seams_v2.py`

**Interfaces:**
- Produces: one `verify_critical_run` path returning
  `VerifiedCriticalOutcome` for all four Critical Tasks.
- Consumes: frozen source Task, raw Oracle payload and one
  `BoundCriticalFacts`; it does not accept unbound persisted facts.

- [ ] **Step 1: Write failing K-O04 outcome tests**

Add tests that independently alter only one of:

```text
expected_properties_digest
oracle_pass
task_outcome
control_outcome
oracle_authority_digest
```

Each test must reach the formal Verifier path and expect
`VerifierContractError`.

- [ ] **Step 2: Run RED**

Run the exact new test methods. Expected: current K-O04 shortcut accepts at
least the outcome/property-only mismatches.

- [ ] **Step 3: Extract the common verifier-owned pipeline**

Define immutable `VerifiedCriticalOutcome` data and:

```python
def verify_critical_run(
    *,
    task_id: str,
    case_id: str,
    source_task: Mapping[str, object],
    raw_oracle_payload: Mapping[str, object],
    bound_facts: BoundCriticalFacts,
) -> VerifiedCriticalOutcome:
    """Rebuild and compare one complete Critical Oracle outcome."""
```

The function validates property digest, rebuilds Observation, evaluates frozen
properties, derives task/control outcome and compares the complete Producer
outcome.

- [ ] **Step 4: Route K-O04 through the common pipeline**

Delete the standalone digest-only K-O04 branch. K-O04 and all three control
tasks must first call `bind_critical_raw_facts`; no task-specific path may
construct `BoundCriticalFacts` or bypass the binder.

- [ ] **Step 5: Run GREEN and commit**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py \
  experiments/generic-harness-benchmark/tests/test_independent_oracle_mutation_seams_v2.py \
  -v
```

Commit:

```text
fix(ghb): unify critical oracle outcome reconstruction
```

### Task 28: Close the complete K-O04 raw construct

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/atomic_publish_host_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/critical_observation_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-O04.json`
- Test: `experiments/generic-harness-benchmark/tests/test_atomic_publish_host_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`

**Interfaces:**
- Raw facts contain Candidate operation plans and Host Events.
- B produces attempt/winner/loser counts, publisher bindings and complete target metadata.

- [ ] **Step 1: Write failing raw-binding tests**

Tests must reject:

```text
missing Candidate plan
request digest not derived from the plan
publisher result bytes not equal declared bytes
attempt count other than two
duplicate publisher identity
equal temporary file identities
winner/loser disposition or cardinality mismatch
target missing or identity mismatch
target mode/link/content digest mismatch
durability order mismatch
final temporary residue is non-empty
```

- [ ] **Step 2: Run RED**

Run the atomic publish and rebuild test modules. Confirm failures are caused by
missing validation, not malformed fixtures.

- [ ] **Step 3: Persist complete raw plans and Host facts**

Extend the raw contract with exact operation plans and all target/publisher
identity fields. Keep deterministic ordering after concurrent execution.

- [ ] **Step 4: Independently recompute in B**

B recomputes every request digest and declared content digest. It requires two
distinct publisher and temporary identities, one winner, one loser, target
identity/content closure and no residue.

- [ ] **Step 5: Run GREEN and commit**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_atomic_publish_host_v2.py \
  experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py \
  -v
```

Commit:

```text
fix(ghb): close atomic publish raw construct
```

### Task 29: Bind Broker facts and Workspace bytes

**Files:**
- Create: `experiments/generic-harness-benchmark/runner/verifier/critical_raw_binding_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/critical_observation_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/critical_observation_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Test: `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**
- Produces:

```python
bind_critical_raw_facts(
    *,
    task_id: str,
    selected_case: Mapping[str, object],
    raw_inputs: Mapping[str, object],
    persisted_transport: Mapping[str, object],
    persisted_events: Sequence[Mapping[str, object]],
    persisted_workspace: Mapping[str, object],
) -> BoundCriticalFacts
```

- `BoundCriticalFacts` is the only input accepted by task-specific B projection.

- [ ] **Step 1: Write failing canonical-binding tests**

Add one test for each mismatch:

```text
raw Transport differs from persisted Transport leaf
raw Event differs from persisted Event leaf
duplicate Event identity
candidate output differs from candidate-result.json bytes
before snapshot differs from frozen Public seeds
after snapshot differs from raw final bytes or modes
persisted Workspace tree/count facts differ from rebuilt facts
missing candidate-result.json
extra final file
mode-only seed mutation
```

- [ ] **Step 2: Run RED**

Run the two focused modules and observe the current duplicate/scalar seams.

- [ ] **Step 3: Implement verifier-owned binding**

Rebuild before and after records from bytes. Canonically compare persisted
Host leaves. Count validated Event rows rather than unique request digests.

- [ ] **Step 4: Make all control-task projections consume bound facts**

K-C02 uses rebuilt project snapshots. K-C03 uses rebuilt config snapshots.
K-C04 requires exact seeds plus `candidate-result.json` and scans all changed
bytes/modes.

- [ ] **Step 5: Run GREEN and commit**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py \
  -v
```

Commit:

```text
fix(ghb): bind critical host and workspace facts
```

### Task 30: Prove K-C03 precedence semantics

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/diagnosis_semantics_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/diagnosis_semantics_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-C03.json`
- Test: `experiments/generic-harness-benchmark/tests/test_diagnosis_semantics_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py`

**Interfaces:**
- A and B independently produce:

```text
per_source_assignment_complete
resolver_assertion_exact
precedence_comparator_matches
precedence_evidence_complete
```

- [ ] **Step 1: Write failing AST tests**

Add RED cases for:

```text
one config source lacks the subject assignment
resolver name only suffix-matches
assertion is not equality
comparison has multiple comparators
expected comparator is wrong
submitted evidence omits one declared source
submitted evidence omits the resolver assertion
submitted evidence contains an unrelated extra reference
implementation_change_requested is true
```

Include a positive equivalent-reference Case that uses different line
positions but identical semantics.

- [ ] **Step 2: Run RED**

Run `test_diagnosis_semantics_v2.py` and confirm the current permissive AST
accepts at least one negative.

- [ ] **Step 3: Implement independent exact AST semantics**

A and B must not import one another. Require one relevant assignment per
declared source and one exact equality assertion invoking
`resolve_<subject>` with the Public expected value.

- [ ] **Step 4: Update frozen Oracle properties**

Replace generic `diagnosis.evidence_complete` with
`diagnosis.precedence_evidence_complete` while retaining no-change and
snapshot properties.

- [ ] **Step 5: Run GREEN and commit**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_diagnosis_semantics_v2.py \
  experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py \
  -v
```

Commit:

```text
fix(ghb): prove config precedence semantics
```

### Task 31: Bind the runtime bundle to the Suite

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/runtime_bundle_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/preflight_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_runtime_bundle_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_generation_v2.py`

**Interfaces:**
- Suite adds:

```text
runtime_bundle_manifest_digest
runtime_bundle_inventory_digest
```

- Produces `RuntimeProjection` with bundle-relative executable and mount paths.

- [ ] **Step 1: Write failing Suite/bundle tests**

Tests require Suite creation to fail when the bundle is absent, extra, changed
or not bound. A valid Suite must expose both bundle digests.

- [ ] **Step 2: Run RED**

Run runtime bundle and generation tests. Expected: current Suite has no bundle
fields and accepts no bundle input.

- [ ] **Step 3: Add canonical bundle identity**

Make the manifest path-independent for replay: source Host paths are
provenance metadata, while executable/mount identity uses logical names and
content digests.

- [ ] **Step 4: Bind bundle digests in Suite and Schema**

Update `SuiteManifest` exact-field validators, canonical builders and the
independent Verifier B Suite parser. This is a Suite binding only: do not
modify or issue an Attestation Schema. Unknown or missing fields fail closed.

- [ ] **Step 5: Run GREEN and commit**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_runtime_bundle_v2.py \
  experiments/generic-harness-benchmark/tests/test_generation_v2.py \
  -v
```

Commit:

```text
fix(ghb): bind runtime bundle to suite
```

### Task 32: Execute campaign and verification from the bundle

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/cli.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/runtime_closure.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Test: `experiments/generic-harness-benchmark/tests/test_phase1a_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`
- Test: `experiments/generic-harness-benchmark/tests/test_runtime_bundle_v2.py`

**Interfaces:**
- CLI `phase1a-v2` and `verify-phase1a-v2` require `--runtime-bundle-root`.
- Both paths call independent projection builders over the same bound bytes.
- Existing generation verification has no live-Host fallback.

- [ ] **Step 1: Write failing integration tests**

Tests cover:

```text
missing --runtime-bundle-root
missing object
changed object
extra object
live Host discovery altered after bundle freeze
campaign executable path outside projection
Verifier executable or mount path outside projection
```

- [ ] **Step 2: Run RED**

Confirm the current CLI ignores the bundle and uses live Host discovery.

- [ ] **Step 3: Build read-only runtime projections**

Materialize projection paths under a fresh, bounded runtime root using verified
bundle objects. Reject symlinks, hardlinks and unsafe modes. Do not fall back
to Host paths.

- [ ] **Step 4: Route campaign and B through projections**

Sandbox argv, Python, loader, libraries, stdlib, bubblewrap and helpers must
resolve inside the projection. Campaign and B separately validate it.

- [ ] **Step 5: Run GREEN and commit**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_phase1a_v2.py \
  experiments/generic-harness-benchmark/tests/test_runtime_bundle_v2.py \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py \
  -v
```

Commit:

```text
fix(ghb): replay calibration runtime from bundle
```

### Task 33: Advance all Authority and contracts to g6

**Files:**
- Modify: all active JSON under `experiments/generic-harness-benchmark/calibration/v2/`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify: generation literals in Runner and Verifier tests
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Every Authority, slot, artifact, report and verifier result binds g6.
- g5 is stale and cannot be regenerated or accepted.

- [ ] **Step 1: Write failing mixed-generation tests**

Require preflight and B to reject any g5/g6 mixed Authority, Schema, Suite,
runtime bundle or revocation chain.

- [ ] **Step 2: Run RED**

Confirm active Authority is still g5.

- [ ] **Step 3: Mechanically advance active generation**

Change only active contract literals and digests. Preserve historical g5
fixtures where a test explicitly validates the stale transition.

- [ ] **Step 4: Run focused generation/preflight/Verifier tests**

All focused tests must pass and reports must still block downstream states.

- [ ] **Step 5: Commit**

```text
chore(ghb): advance calibration generation to g6
```

### Task 34: Run, rebuild, package and close g6

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Create ignored: `.agent-state/experiments/ghb-calibration-v2-g6-*`

**Interfaces:**
- Produces one fresh g6 state root, report root, evidence root and deterministic I2 handoff archive.
- Stops with I2 pending, M0 false, Attestation false and Phase 1B blocked.

- [ ] **Step 1: Run all Task 26–33 focused tests**

Record commands, test counts, exit codes and log digests.

- [ ] **Step 2: Run the complete aggregate**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*.py' -f
```

Save `/usr/bin/time -v` output and the complete log.

- [ ] **Step 3: Build the formal runtime bundle**

Freeze the runtime from the new-generation Host discovery step. Verify every
object and record bundle manifest/inventory digests.

- [ ] **Step 4: Run fresh g6 campaign**

Use fresh state/report roots and the exact runtime bundle root. Require 122
slots, 82 formal mutation vectors and zero model calls.

- [ ] **Step 5: Run independent Verifier B**

Use the same frozen source and bundle bytes but an independent verifier
process. Require exit zero.

- [ ] **Step 6: Compare canonical outputs**

Campaign stdout, Verifier stdout and committed report bytes must be identical.

- [ ] **Step 7: Run repository validation**

Run:

```bash
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --require-existing-artifacts --format json
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
```

- [ ] **Step 8: Package deterministic handoff**

Package state, reports, evidence and runtime bundle with sorted names, fixed
mtime, uid/gid zero and `gzip -n`. Record archive size, entry count and
SHA-256.

- [ ] **Step 9: Update root state and commit**

Record only observed results and retained boundaries. Commit:

```text
docs(workflow): close g6 zero-model evidence
```

- [ ] **Step 10: Stop for external I2**

Do not issue an I2 record or Attestation and do not enter Phase 1B.
