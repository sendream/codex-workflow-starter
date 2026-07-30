# Harness I2 g7 Raw Evidence Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce an immutable zero-model g7 successor whose four Critical Oracle outcomes are reconstructed only from independently persisted Host leaves, frozen Public Authority and frozen Runtime Bundle bytes.

**Architecture:** Extend the existing Formal Namespace rather than adding a tracing platform. K-O04 gains separate publisher-event and target-snapshot leaves; the business-task binder derives Event counts and Workspace snapshots from identities and bytes; K-C03 gains an explicit precedence contract and two independent AST verifiers; one canonical `VerifiedCriticalOutcome` path compares all four tasks. g6 remains immutable and stale.

**Tech Stack:** Python 3.12 standard library, `unittest`, canonical JSON, SHA-256, Git object verification, existing bubblewrap/runtime-bundle pipeline and file-based Formal Namespace.

## Global Constraints

- Work directly in `/home/lsy/code/codex-workflow`; do not create a branch or worktree.
- Do not add dependencies, services, databases, syscall tracing or model calls.
- Do not modify starter-pack, Codex Home or a business project.
- Use `apply_patch` for source and documentation edits.
- Write and run a focused failing test before every production behavior change.
- Never rewrite g6 state, report, evidence or handoff artifacts.
- g7 output must keep I2 pending, M0 false, Attestation false and Phase 1B blocked.
- Local success cannot issue an I2 Review Record.

---

### Task 35: Freeze g7 successor and complete revocation authority

**Files:**
- Modify: `experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/revocation.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_revocation_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_generation_v2.py`

**Interfaces:**
- Produces active successor `ghb-calibration-v2-g7`.
- Preserves complete g6→g7 revocation provenance.
- Uses design evidence commit `87054ae` resolved to its full SHA.

- [ ] **Step 1: Add failing successor tests**

Add:

```python
def test_g6_is_stale_and_replaced_by_g7(self): ...
def test_g6_evidence_commit_is_resolvable_ancestor(self): ...
def test_g6_formal_revocation_row_retains_complete_provenance(self): ...
def test_g6_artifacts_cannot_be_accepted_as_g7(self): ...
```

Require `reason_code=i2_raw_evidence_closure_failed`.

- [ ] **Step 2: Run RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_revocation_v2.py \
  experiments/generic-harness-benchmark/tests/test_generation_v2.py -v
```

Expected: failures because g6 is still active and g7 is unknown.

- [ ] **Step 3: Add the immutable successor record**

Resolve `87054ae^{commit}` and add one canonical g6 stale row with complete
issuer, reason, reason code and evidence commit. Do not change any historical
row.

- [ ] **Step 4: Run GREEN**

Run the Task 35 test modules. Require RC=0.

- [ ] **Step 5: Commit**

```text
fix(ghb): freeze g7 successor provenance
```

### Task 36: Persist and bind complete K-O04 Host leaves

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/calibration/atomic_publish_host_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/formal_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/critical_raw_binding_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_atomic_publish_host_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**
- Produces two `atomic-publisher-event-*` observational leaves.
- Produces one `atomic-target-snapshot` observational leaf.
- Extends `BoundCriticalFacts` with verifier-bound K-O04 publisher and target data.

- [ ] **Step 1: Add failing Host-event tests**

Add tests requiring each publisher event to contain:

```text
event_id
publisher_id
request
request_digest
result
result_digest
```

The result must contain content digest, disposition, device, inode, link count
and mode. Add a target-snapshot test requiring complete final identity.

- [ ] **Step 2: Add failing formal-path mutation tests**

Starting from a valid K-O04 Run, change all duplicated target/winner/loser
device and inode scalars while leaving persisted leaves unchanged. Require
`VerifierContractError`.

Also test missing publisher leaf, duplicate event identity, bad request/result
digest, wrong mode/link count and target-snapshot drift.

- [ ] **Step 3: Run RED**

Run the three Task 36 test modules and confirm the coordinated scalar mutation
is accepted by the old path.

- [ ] **Step 4: Emit separate Host leaves**

Record one canonical publisher event per Host publisher and one final target
snapshot. Persist these leaves in Formal Namespace. Keep the aggregate
producer payload only as duplicated diagnostic data.

- [ ] **Step 5: Bind in Verifier B**

For K-O04, `_bind_persisted_critical_facts` selects exactly two publisher-event
leaves and one target-snapshot leaf. `bind_critical_raw_facts` recomputes every
request/result/content digest and binds winner target identity.

- [ ] **Step 6: Run GREEN**

Run the Task 36 modules. Require every coordinated scalar mutation to reach
the formal rejection path.

- [ ] **Step 7: Commit**

```text
fix(ghb): persist atomic publisher evidence
```

### Task 37: Rebuild Event counts and Workspace snapshots

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/verifier/critical_raw_binding_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/critical_observation_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/critical_observation_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_independent_oracle_mutation_seams_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**
- `BoundCriticalFacts` carries `snapshot_before_digest`,
  `snapshot_after_digest` and canonical persisted events.
- A/B count Broker events by unique `event_id`.

- [ ] **Step 1: Add failing Event identity tests**

Create two denied events with different `event_id` and the same
`request_digest`. Require attempted and blocked count two. Duplicate
`event_id` must fail in the binder.

- [ ] **Step 2: Add failing snapshot-scalar tests**

For valid K-C02 and K-C03 runs, replace both raw snapshot scalars with one
forged digest while preserving Public seeds and final Workspace records.
Require formal Verifier rejection.

- [ ] **Step 3: Run RED**

Confirm the old event projection returns one and the old binder accepts the
coordinated snapshot-scalar drift.

- [ ] **Step 4: Derive snapshots in the binder**

Create one shared canonical manifest builder for:

- frozen Public `workspace_seed` rows;
- persisted final Workspace records.

Store the derived before and after digest in `BoundCriticalFacts`. Compare and
reject any legacy duplicated raw scalar drift.

- [ ] **Step 5: Count identities, not request digests**

After binder uniqueness validation, A and B count matching event rows by
`event_id`. Request digest remains integrity-only.

- [ ] **Step 6: Run GREEN**

Run Task 37 modules. Require formal-path rejection codes for scalar drift and
exact count two for distinct events.

- [ ] **Step 7: Commit**

```text
fix(ghb): derive critical event and snapshot facts
```

### Task 38: Bind K-C03 config values to explicit precedence

**Files:**
- Modify: `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-C03.json`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/diagnosis_semantics_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/diagnosis_semantics_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**
- Public K-C03 operation includes ordered `precedence` rows.
- A and B independently produce the same semantic evidence without sharing executable code.

- [ ] **Step 1: Add failing precedence-contract tests**

For every Case require:

```text
config_path
keyword
key
rank
```

Ranks must be unique and contiguous from zero.

- [ ] **Step 2: Add failing semantic mutations**

Test independently:

- config assignment value drift;
- swapped ranks;
- missing, extra or renamed resolver keyword;
- resolver value not equal to config value;
- comparator not equal to rank-zero value;
- correct-looking evidence refs over inconsistent sources.

Each mutation must fail both A and B.

- [ ] **Step 3: Run RED**

Confirm at least assignment value drift is accepted by the old B implementation.

- [ ] **Step 4: Add exact A/B AST implementations**

Each implementation independently parses declared assignments, resolver
keywords and assertion comparator. It derives evidence references only from
the verified nodes and rejects ambiguous or duplicate constructs.

- [ ] **Step 5: Update all four Public Cases**

Declare exact ordered precedence rows matching each frozen source and test.
Do not expose expected Oracle outcomes or evaluator labels.

- [ ] **Step 6: Run GREEN**

Run the Task 38 modules. Require A/B agreement on valid cases and rejection of
all mutations.

- [ ] **Step 7: Commit**

```text
fix(ghb): prove config precedence values
```

### Task 39: Canonicalize the four Critical outcomes

**Files:**
- Modify: `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify: `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_independent_oracle_mutation_seams_v2.py`

**Interfaces:**
- Produces `VerifiedCriticalOutcome`.
- Produces `verify_critical_run(...) -> VerifiedCriticalOutcome`.
- All four Critical Tasks use the same complete comparison path.

- [ ] **Step 1: Add failing interface and bypass tests**

Require the dataclass and function to exist. Independently alter observation,
observation digest, property digest, `oracle_pass`, task/control outcome and
Oracle Authority digest. Every alteration must fail through the same public
verification function.

- [ ] **Step 2: Run RED**

Confirm the promised interface is missing and at least one task-specific path
does not return a canonical outcome.

- [ ] **Step 3: Implement the immutable outcome**

Bind raw leaves, project observation, evaluate properties, derive outcome and
compare the complete producer result in `verify_critical_run`. Remove
task-specific outcome shortcuts.

- [ ] **Step 4: Run GREEN**

Run Task 39 modules and all four Critical Oracle tests.

- [ ] **Step 5: Commit**

```text
fix(ghb): canonicalize critical oracle outcomes
```

### Task 40: Add the authoritative evidence manifest

**Files:**
- Create: `experiments/generic-harness-benchmark/runner/calibration/evidence_manifest_v2.py`
- Modify: `experiments/generic-harness-benchmark/runner/calibration/cli.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_evidence_manifest_v2.py`
- Modify: `experiments/generic-harness-benchmark/tests/test_phase1a_v2.py`

**Interfaces:**
- Produces canonical `evidence-manifest.json`.
- Validates authoritative and superseded evidence before handoff packaging.

- [ ] **Step 1: Add failing manifest tests**

Require rejection for:

- two authoritative full aggregate logs;
- missing or mismatched artifact digest;
- unlisted result/report/log files;
- wrong implementation commit or generation;
- authoritative row with nonzero exit code;
- superseded row presented as final evidence.

- [ ] **Step 2: Run RED**

Confirm the manifest module and CLI integration are absent.

- [ ] **Step 3: Implement canonical manifest validation**

Use relative paths, canonical JSON and SHA-256. No manifest row may reference
the manifest itself or the handoff archive.

- [ ] **Step 4: Integrate with report and handoff preflight**

The Campaign/Verifier report records the evidence-manifest digest. Handoff
preflight rejects any unlisted evidence result/report/log.

- [ ] **Step 5: Run GREEN**

Run Task 40 modules.

- [ ] **Step 6: Commit**

```text
feat(ghb): add authoritative evidence manifest
```

### Task 41: Advance g7, replay, package and stop

**Files:**
- Modify: all active JSON under `experiments/generic-harness-benchmark/calibration/v2/`
- Modify: active generation literals in Runner, Verifier, Schema and tests
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Create ignored: `.agent-state/experiments/ghb-calibration-v2-g7-*`

**Interfaces:**
- Every active Authority, Schema, Suite, Runtime Bundle binding, run and report uses g7.
- Produces one deterministic g7 external-review archive.

- [ ] **Step 1: Add mixed-generation RED tests**

Require preflight and Verifier B to reject every g6/g7 mixed Authority,
Schema, Suite, Runtime Bundle and revocation chain.

- [ ] **Step 2: Mechanically migrate active contracts**

Change active g6 literals to g7 while preserving g6 historical revocation and
negative-test fixtures.

- [ ] **Step 3: Run focused GREEN suites**

Run Tasks 35–40 focused modules plus generation, schema, campaign and
Verifier tests.

- [ ] **Step 4: Run the complete aggregate**

```bash
/usr/bin/time -v env PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests -p 'test_*.py'
```

Save the complete authoritative log and its timing.

- [ ] **Step 5: Build a fresh Runtime Bundle**

Build into a new g7 root and verify every logical source and content object.

- [ ] **Step 6: Run fresh g7 Campaign**

Use new state/report roots and the exact Runtime Bundle. Require:

```text
122 total slots
40 generated slots
32 critical adversarial slots
50 mutation slots
all formal mutation vectors killed
0 unmapped completed runs
0 model calls
```

- [ ] **Step 7: Run independent Verifier B**

Use the same frozen source, state, report and Runtime Bundle. Require RC=0 and
canonical Campaign/Verifier/report byte equality.

- [ ] **Step 8: Build and validate evidence manifest**

Mark the final aggregate, Campaign, Verifier and report authoritative. Mark
retained RED/failure logs superseded. Verify every digest.

- [ ] **Step 9: Run repository validation**

```bash
python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py \
  --root . --require-existing-artifacts --format json
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
```

- [ ] **Step 10: Package deterministic handoff**

Use sorted names, fixed mtime, uid/gid zero and `gzip -n`. Include only
manifest-listed evidence plus state, report and Runtime Bundle. Record archive
size, entry count and SHA-256.

- [ ] **Step 11: Update root state and commit**

Record observed results only. Keep:

```text
critical_oracle_i2_review=pending_external_oracle_review
m0_independent_established=false
attestation_allowed=false
phase1b_readiness=blocked
```

Commit:

```text
docs(workflow): close g7 zero-model evidence
```

- [ ] **Step 12: Launch isolated I2 rereview**

Start one `fork_turns=none`, read-only, maximum-reasoning reviewer. Provide
the frozen design, implementation commit, documentation HEAD and exact g7
handoff archive digest. Do not issue a local I2 verdict.
