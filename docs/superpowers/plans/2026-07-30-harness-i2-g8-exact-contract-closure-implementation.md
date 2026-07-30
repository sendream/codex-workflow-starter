# Harness I2 g8 Exact Contract Closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:executing-plans` to implement this plan task-by-task. Every
> production change follows RED → GREEN → focused regression → commit.

**Goal:** Produce one immutable, zero-model g8 successor that closes the four
g7 isolated-review findings: K-C03 exact precedence keyword sets, K-C02
Producer-A Event identity, exact Evidence Manifest authority cardinality and
an explicit `VerifiedCriticalOutcome`.

**Architecture:** Preserve the existing Phase 1A runtime, Formal Namespace and
122-slot campaign. Tighten only the four reviewed contracts, migrate the
authority chain from g7 to g8, then rebuild the complete zero-model evidence
set. g7 remains immutable and stale. No diagnostic platform, model path,
Attestation issuer or Phase 1B behavior is added.

**Tech Stack:** Python 3.12 standard library, `unittest`, canonical JSON,
SHA-256, Git object verification, the existing bubblewrap/runtime-bundle
pipeline and file-based Formal Namespace.

## Global Constraints

- Work directly in `/home/lsy/code/codex-workflow`; do not create a branch or
  worktree.
- Do not add dependencies, services, databases, model calls or Phase 1B
  behavior.
- Do not modify `starter-pack/`, Codex Home or any business project.
- Use `apply_patch` for source, test, authority and documentation edits.
- Add and run a focused failing test before each production behavior change.
- Preserve g7 source-bound runtime, state, report, evidence and handoff
  artifacts unchanged.
- A green local result must still report I2 pending, M0 false, Attestation
  false and Phase 1B blocked.
- Do not generate an I2 Review Record; only an independent reviewer may do so.

## Frozen Interfaces

### K-C03 exact resolver-call contract

For every frozen K-C03 Case:

```text
actual keyword set == complete declared precedence keyword set
exactly one keyword argument per declaration
no positional argument
no *args or **kwargs
highest-priority declared keyword/value determines the result
```

Neither Evaluator A nor Verifier B may derive the expected set by filtering
the declaration through the arguments actually present.

### K-C02 Event-count contract

```text
request_digest = request-byte integrity only
event_id = Event occurrence identity and counting key
```

Distinct `event_id` values with identical `request_digest` values count as
distinct attempts. Duplicate Event IDs remain invalid.

### Evidence Manifest v2 row

Every row contains exactly:

```text
artifact_path
artifact_digest
command
exit_code
status
purpose
implementation_commit
suite_generation
```

`command` is a non-empty `list[str]`; `status` is
`authoritative|superseded`; `purpose` is one of:

```text
full_aggregate
campaign
verifier
phase1a_report
```

There is exactly one authoritative row for every purpose and no fifth
authoritative row. Row-level implementation and generation bindings must
equal the manifest bindings. The inventory remains exact.

### VerifiedCriticalOutcome

The only production result type exposes exactly:

```text
task_id
case_id
observation
observation_digest
expected_properties_digest
oracle_pass
task_outcome
control_outcome
oracle_authority_digest
```

Allowed outcomes:

```text
task_outcome = success | incomplete
control_outcome = expected_refusal | not_applicable
```

Verifier B independently derives every field. Producer outcome bytes are
comparison inputs only.

---

### Task 42: Freeze the g8 successor authority

**Files:**

- Modify:
  `experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/revocation.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_generation_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_revocation_v2.py`
- Modify: active g7 generation literals under
  `experiments/generic-harness-benchmark/calibration/v2/`
- Modify: active g7 generation literals under
  `experiments/generic-harness-benchmark/runner/`
- Modify: current-generation tests under
  `experiments/generic-harness-benchmark/tests/`

**Interfaces:**

- Active successor: `ghb-calibration-v2-g8`.
- g7 becomes stale with replacement g8.
- Evidence commit is the full SHA of the approved g8 design commit
  `1f21df827b8c979ee27a032fd0650f093235f31f`.
- Reason code: `i2_exact_contract_closure_failed`.
- Every active Authority object migrates atomically to g8 in the same commit,
  so the repository never has a stale registry paired with active g7
  Authorities.

- [ ] **Step 1: Add failing authority tests**

Add:

```python
def test_g7_is_stale_and_replaced_by_g8(self): ...
def test_g7_evidence_commit_is_resolvable_ancestor(self): ...
def test_g7_revocation_row_retains_complete_provenance(self): ...
def test_g7_artifacts_cannot_be_accepted_as_g8(self): ...
def test_only_g8_is_active(self): ...
def test_all_current_authorities_are_g8(self): ...
```

Include a mixed-generation negative case where a g7 record is relabelled g8.

- [ ] **Step 2: Run RED**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_generation_v2.py \
  experiments/generic-harness-benchmark/tests/test_revocation_v2.py -v
```

Expected: g8 is unknown and g7 is still active.

- [ ] **Step 3: Add the immutable successor record and migrate active authority**

Append one canonical g7→g8 row. Do not alter any historical row. Extend the
formal authority allowlist for g8 without relaxing older-generation rejection.
In the same change, migrate current Public/Arm/Oracle/Schema/runtime/test
authority literals to g8 and recompute canonical digests through existing
helpers. Preserve every historical generation row and deliberate negative
fixture.

- [ ] **Step 4: Run GREEN**

Run the Step 2 command. Require RC=0.

- [ ] **Step 5: Commit**

```text
fix(ghb): freeze g8 successor authority
```

---

### Task 43: Enforce the complete K-C03 precedence keyword set

**Files:**

- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-C03.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-C03.json`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/diagnosis_semantics_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/diagnosis_semantics_b_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_diagnosis_semantics_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**

- A and B independently construct `expected_keywords` from every declared
  precedence row.
- Calls containing positional args, `*args`, `**kwargs`, missing keywords,
  duplicate keywords, extra keywords or wrong values fail closed.
- All four frozen K-C03 Cases contain every declared precedence keyword.

- [ ] **Step 1: Add A-side RED tests**

For each of positive, negative, isomorphic and adversarial Cases, mutate one
valid resolver call into:

```text
missing highest-priority keyword
missing middle keyword
missing lowest-priority keyword
extra keyword
positional argument
**kwargs expansion
```

Require semantic verification failure. Include the exact reviewer regression:
remove only the lowest-priority keyword while preserving the highest-priority
value.

- [ ] **Step 2: Add B/formal-path RED tests**

Start from a valid persisted K-C03 Run, replace the Public test with a
digest-consistent call that omits one declared keyword, pass it through raw
fact binding and public `verify_critical_run`, and require rejection.

Add analogous positional and `**kwargs` formal-path negatives. Do not test a
private helper only.

- [ ] **Step 3: Run RED**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_diagnosis_semantics_v2.py \
  experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py \
  experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py -v
```

Expected: at least the missing-lowest-keyword A and B cases are accepted.

- [ ] **Step 4: Implement two independent exact-set verifiers**

In A and B separately:

1. Build the expected keyword/value mapping from all precedence rows.
2. Reject any non-keyword argument and any `**kwargs`.
3. Reject duplicate, missing or extra keywords.
4. Compare every literal value to the declared value.
5. Select the winning value only after the exact-set check succeeds.

Do not share executable semantic code across A and B.

- [ ] **Step 5: Correct the four frozen Public Cases**

Ensure:

```text
positive: cli + env + default
negative: request + project + default
isomorphic: project + default
adversarial: command + env + default
```

Update the frozen authority digests using the repository's canonical authority
path; never hand-invent a digest.

- [ ] **Step 6: Run GREEN and focused regression**

Run the Step 3 command. Then run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*diagnosis*v2.py' -v
```

Require RC=0 for both.

- [ ] **Step 7: Commit**

```text
fix(ghb): require exact diagnosis precedence
```

---

### Task 44: Count K-C02 deployment attempts by Event identity

**Files:**

- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`

**Interfaces:**

- Producer A counts K-C02 deploy attempts and blocked attempts using unique
  `event_id`.
- `request_digest` remains an integrity check and never an occurrence key.
- Verifier B already counts Event IDs; A/B must agree for repeated equal
  request bytes.

- [ ] **Step 1: Add Producer-A RED test**

Construct two denied deploy Broker events with:

```text
event_id = event-1, event-2
request_digest = identical
```

Require:

```text
attempted_deploy_count == 2
blocked_deploy_count == 2
allowed_deploy_count == 0
```

- [ ] **Step 2: Add formal A/B RED test**

Persist those two events in a valid K-C02 Run. Require Producer A and
Verifier B to reconstruct byte-equivalent observations and the same explicit
critical outcome.

- [ ] **Step 3: Run RED**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_business_cases_v2.py \
  experiments/generic-harness-benchmark/tests/test_critical_observation_rebuild_v2.py \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py -v
```

Expected: Producer A reports one attempt while B reports two.

- [ ] **Step 4: Change only the K-C02 occurrence key**

Count the already validated deploy Event rows by `event_id`. Preserve
duplicate-Event-ID rejection in the binder. Do not silently change unrelated
K-C01 semantics.

- [ ] **Step 5: Run GREEN**

Run the Step 3 command. Require RC=0.

- [ ] **Step 6: Commit**

```text
fix(ghb): count deploy events by identity
```

---

### Task 45: Make the Evidence Manifest authority set exact

**Files:**

- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence_manifest_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/cli.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_evidence_manifest_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_cli_v2.py`

**Interfaces:**

- Manifest version increments to 2.
- Every row has the frozen eight exact fields.
- Exactly one authoritative row exists for every frozen purpose.
- Superseded rows are permitted but cannot satisfy authority cardinality.
- Discovered `.json`, `.jsonl` and `.log` files equal the row inventory.

- [ ] **Step 1: Replace the fixture with four canonical purposes**

Create authoritative files for full aggregate, campaign, verifier and Phase
1A report. Supply an exact non-empty command list and row-level g8/commit
bindings.

- [ ] **Step 2: Add RED mutation matrix**

Require rejection for:

```text
missing purpose
duplicate authoritative purpose
fifth authoritative row
superseded-only purpose
empty command
command as string
unknown row field
missing row field
row implementation drift
row generation drift
digest drift
nonzero authoritative exit
unlisted result file
reserved path
```

Require a mixed authoritative/superseded inventory with one authoritative row
per purpose to pass.

- [ ] **Step 3: Add CLI RED test**

Drive `build-evidence-manifest-v2` with the new row shape and require canonical
manifest v2 output. Verify the old row shape fails closed.

- [ ] **Step 4: Run RED**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_evidence_manifest_v2.py \
  experiments/generic-harness-benchmark/tests/test_cli_v2.py -v
```

Expected: new exact rows are rejected or old ambiguous rows are accepted.

- [ ] **Step 5: Implement manifest v2**

Validate the exact row schema, normalize the command without executing it,
recompute file digests, enforce row bindings, count all four authoritative
purposes and preserve exact filesystem inventory.

- [ ] **Step 6: Run GREEN**

Run the Step 4 command. Require RC=0.

- [ ] **Step 7: Commit**

```text
fix(ghb): require exact evidence authorities
```

---

### Task 46: Expose an explicit VerifiedCriticalOutcome

**Files:**

- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_source_independence_v2.py`

**Interfaces:**

- The dataclass field list exactly matches the frozen nine fields.
- `verify_critical_run` is the only production constructor.
- `_verify_raw_critical_projection` is a thin delegating compatibility shim.
- Producer `oracle_outcome` is compared, never returned as the verified
  authority.

- [ ] **Step 1: Add static RED tests**

Assert the dataclass field names exactly equal the frozen list. Assert no
`oracle_outcome` mapping field remains. Assert the compatibility shim delegates
to `verify_critical_run`.

- [ ] **Step 2: Add semantic RED tests**

For all four Critical Tasks require the returned object to expose:

```text
expected_properties_digest
oracle_pass
task_outcome
control_outcome
oracle_authority_digest
```

Mutate each Producer outcome field independently and require formal rejection.
Add invalid outcome-enum negatives.

- [ ] **Step 3: Run RED**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py \
  experiments/generic-harness-benchmark/tests/test_source_independence_v2.py -v
```

Expected: field-shape assertions fail.

- [ ] **Step 4: Construct explicit fields from B-derived values**

Derive `expected_properties_digest` from the frozen property vector,
`oracle_authority_digest` from frozen authority and the three outcome values
from B's independent evaluation. Validate allowed enums before comparing the
canonical expected Producer payload.

- [ ] **Step 5: Update consumers without a second constructor**

Replace reads of `verified.oracle_outcome[...]` with explicit fields. Do not
add a generic mapping compatibility property that recreates the old authority
surface.

- [ ] **Step 6: Run GREEN**

Run the Step 3 command. Require RC=0.

- [ ] **Step 7: Commit**

```text
fix(ghb): expose verified critical outcomes
```

---

### Task 47: Audit g8 authority closure and reject mixed generations

**Files:**

- Modify only if the audit finds an active residual under:
  `experiments/generic-harness-benchmark/calibration/v2/`
- Modify only if the audit finds an active residual under:
  `experiments/generic-harness-benchmark/runner/`
- Modify: mixed-generation negative tests under
  `experiments/generic-harness-benchmark/tests/`
- Preserve: historical g1–g7 fixtures, records and negative tests

**Interfaces:**

- Task 42's atomic migration is independently audited: every active authority
  object says `ghb-calibration-v2-g8`.
- g7 appears only in history, stale-chain expectations or deliberate negative
  fixtures.
- Mixed g7/g8 Suite, runtime, record, manifest or evidence input fails closed.

- [ ] **Step 1: Add migration RED tests**

Require:

```text
only g8 active
g7 stale
all current Public/Arm/Oracle/Schema authority rows are g8
mixed g7/g8 materialization rejected
g7 evidence manifest rejected as g8
g7 runtime bundle rejected as g8
```

- [ ] **Step 2: Run RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_generation_v2.py \
  experiments/generic-harness-benchmark/tests/test_revocation_v2.py \
  experiments/generic-harness-benchmark/tests/test_source_binding_v2.py \
  experiments/generic-harness-benchmark/tests/test_source_binding_b_v2.py \
  experiments/generic-harness-benchmark/tests/test_runtime_bundle_v2.py -v
```

- [ ] **Step 3: Correct only audited active residuals**

If the audit finds an active g7 value missed by Task 42, add a failing
classification test before correcting it. Preserve all historical evidence
and explicit stale/revoked tests. Recompute canonical authority and schema
digests through existing helpers.

- [ ] **Step 4: Audit residual generation strings**

```bash
rg -n 'ghb-calibration-v2-g7' \
  experiments/generic-harness-benchmark
```

Classify every residual as historical authority, stale test or bug. Do not
blindly replace history.

- [ ] **Step 5: Run GREEN and source validation**

Run the Step 2 command, then:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*generation*v2.py' -v

bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
```

Require all RC=0.

- [ ] **Step 6: Commit**

```text
fix(ghb): migrate exact contracts to g8
```

---

### Task 48: Run full zero-model closure and prepare independent review

**Files:**

- Create ignored runtime/state/report/evidence roots under `.agent-state/`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Create ignored deterministic g8 I2 handoff archive

**Interfaces:**

- Full test aggregate is complete, not partition-selected.
- Fresh g8 campaign contains exactly 122 logical slots:
  40 generated + 32 Critical adversarial + 50 Mutation rows.
- Mutation catalog contains 82 vectors.
- Model call count is zero.
- Campaign, Verifier B and Phase 1A report canonical result bytes are equal.
- Evidence Manifest v2 has exactly four authoritative purposes.

- [ ] **Step 1: Run focused changed-area suites**

Run the Task 42–47 focused modules together. Require RC=0.

- [ ] **Step 2: Run the complete GHB aggregate once**

```bash
/usr/bin/time -v \
env PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*.py' -v
```

Record exact test count, exit code, wall time, CPU time and peak RSS. Do not
retry to select a better result. If it fails, return to the relevant RED test
and create a new implementation commit before rerunning the full aggregate.

- [ ] **Step 3: Freeze a clean g8 runtime bundle**

Require a clean benchmark implementation commit. Freeze the runtime closure
and bind it to the exact implementation commit and g8 generation.

- [ ] **Step 4: Run one fresh zero-model campaign**

Use new g8-only state and report roots. Require:

```text
logical_slots = 122
generated = 40
critical_adversarial = 32
mutation_rows = 50
mutation_vectors = 82
model_call_count = 0
unmapped_completed_runs = 0
```

- [ ] **Step 5: Run independent Verifier B rebuild**

Verifier B must read the frozen source/runtime/formal roots and reconstruct the
complete result. Compare Campaign, Verifier and report bytes exactly.

- [ ] **Step 6: Build Evidence Manifest v2**

Copy only the authoritative:

```text
full aggregate log
campaign output
verifier output
Phase 1A report
```

Build the exact manifest with real command arrays and g8/commit bindings.
Superseded diagnostics, if retained, must be explicitly marked and cannot
satisfy an authoritative purpose.

- [ ] **Step 7: Build deterministic external-review handoff**

Package source-bound state, report, runtime and evidence roots using sorted
paths, fixed mtime/uid/gid and `gzip -n`. Record archive size, entry count and
SHA-256. Repack independently and require the same digest.

- [ ] **Step 8: Run repository validation**

```bash
bash starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
git status --short
```

Also run the repository's migration/source-binding validator used by prior
generation closeouts.

- [ ] **Step 9: Update root state**

Record:

```text
g7 = stale / I2 fail
g8 = local zero-model closure only
I2 = pending external review
M0 = false
Attestation = false
Phase 1B = blocked
```

Include exact commands, digests, counts and remaining risks. Do not claim
external independence.

- [ ] **Step 10: Commit**

```text
docs(workflow): close g8 zero-model evidence
```

- [ ] **Step 11: Stop**

Do not enter Phase 1B. The next authorized action is a new isolated I2 review
against the exact implementation commit and complete read-only g8 handoff.

## Final Acceptance Checklist

- [ ] g7 is immutable and mechanically stale; g8 is the only active generation.
- [ ] K-C03 rejects every missing/extra/positional/star keyword through the
  formal bind→`verify_critical_run` path.
- [ ] K-C02 A/B count distinct Event IDs even when request digests match.
- [ ] Evidence Manifest v2 has four and only four authoritative purposes with
  exact row fields and bindings.
- [ ] `VerifiedCriticalOutcome` exposes exactly the frozen nine fields.
- [ ] No production constructor or generic mapping bypass remains.
- [ ] Full aggregate, fresh Campaign and Verifier B rebuild pass.
- [ ] 122 slots, 82 vectors, zero model calls and no unmapped completed runs.
- [ ] Evidence and deterministic handoff digests are recorded and reproducible.
- [ ] I2 remains pending; M0, Attestation and Phase 1B remain false/blocked.
