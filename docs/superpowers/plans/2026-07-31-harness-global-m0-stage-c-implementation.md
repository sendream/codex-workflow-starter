# Harness Global M0 Stage C Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish a local, independently reviewed M0 Instrument Validity
claim for all eight frozen calibration tasks without running a model or
authorizing Phase 1B.

**Architecture:** Preserve g9 as immutable bounded I2 evidence and create one
minimal g10 successor. The producer and Verifier B independently validate an
exact global review profile, four newly hardened task contracts, 167 logical
slots and 95 mutation vectors. A complete isolated Review Record is required
before a narrow write-once Attestation command can succeed.

**Tech Stack:** Python 3 standard library, `unittest`, canonical JSON/JSONL,
Bubblewrap, descriptor-relative filesystem I/O, the existing Formal Namespace,
Evaluator A and Verifier B.

## Global Constraints

- Work on the current branch; do not create a branch, worktree or dependency.
- Do not modify `starter-pack/`, Codex Home or a business project.
- g9 remains immutable until the atomic migration task.
- No production code is written before its covering test has been observed
  failing for the intended reason.
- Stage C performs zero model calls and cannot set `phase1b_ready=true`.
- Only `ghb-calibration-v2-g10` may establish global M0.
- The exact task order is
  `K-O01,K-O02,K-O03,K-O04,K-C01,K-C02,K-C03,K-C04`.
- The exact component order is
  `task-arm-oracle-contracts,sandbox-runtime-closure,fresh-executor-isolation,source-binding,runtime-binding,schema-family,predicate-registry,trial-crosswalk,evidence-manifest,evaluator-a,verifier-b,evaluator-verifier-independence,mutation-rejection,outcome-inclusion,replacement-policy,phase1a-report,attestation-closure`.
- The g10 campaign is exactly 167 logical slots: 40 generated, 32 existing
  Critical adversarial, 32 global-M0 adversarial and 63 mutation slots.
- The g10 mutation catalog is exactly 63 rows and 95 vectors; every row has an
  explicit exact `target_task_id`.
- A bounded four-task g9 Review Record must fail the global-M0 gate.
- A failed command never leaves a partial Attestation.
- Candidate-visible input contains no Arm, case-kind, vector-kind,
  expected-result or reviewer label.
- All implementation tasks update the plan-owned SDD ledger; complex workflow
  state changes also update `task_plan.md`, `findings.md` and `progress.md`.

---

### Task 57: Freeze the global review profile and reject bounded evidence

**Files:**
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/global_m0_contract.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_review_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

**Interfaces:**
- Produces:
  `build_global_m0_review_profile(generation: str) -> dict[str, object]`.
- Produces:
  `validate_global_m0_review_record(record, manifest, profile, instrument_policy_digest) -> I2ReviewValidation`.
- Consumes the profile as data in Verifier B; Verifier B must not import
  `calibration.global_m0_contract`.

- [ ] **Step 1: Add failing producer-side profile tests**

Add tests that assert the exact ordered profile and reject the g9 bounded
record:

```python
class GlobalM0ReviewContractTest(unittest.TestCase):
    def test_profile_has_exact_ordered_tasks_and_components(self):
        profile = global_m0_contract.build_global_m0_review_profile(
            "ghb-calibration-v2-g10"
        )
        self.assertEqual(
            profile["required_task_ids"],
            ["K-O01", "K-O02", "K-O03", "K-O04",
             "K-C01", "K-C02", "K-C03", "K-C04"],
        )
        self.assertEqual(len(profile["required_component_ids"]), 17)

    def test_bounded_g9_record_cannot_satisfy_global_m0(self):
        result = generation.validate_global_m0_review_record(
            bounded_g9_record(),
            g10_manifest(),
            g10_profile(),
            digest_value(g10_policy()),
        )
        self.assertFalse(result.valid)
        self.assertIn("global_m0_review_incomplete", result.reason_codes)
```

- [ ] **Step 2: Run the new test and observe RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_global_m0_review_v2.py -v
```

Expected: FAIL because `global_m0_contract` and
`validate_global_m0_review_record` do not exist.

- [ ] **Step 3: Implement the exact producer-side contract**

Implement frozen tuples, exact-key checks, exact ordered list equality,
profile/policy digest checks, `review_scope=global_m0`, empty findings and
self-excluding `record_digest`. Keep the current
`validate_i2_review_record()` behavior for historical g9 records. Do not add
the profile to a live g9 Instrument Policy; `v2_lane` emits it only when the
selected successor generation is g10.

- [ ] **Step 4: Add and observe RED for independent Verifier B validation**

Add tests that independently parse the profile from Instrument Policy and
reject missing, extra, duplicate and reordered task/component IDs. Assert
that `verifier_b.py` contains no import of `global_m0_contract`.

- [ ] **Step 5: Implement Verifier B-owned literals and validation**

Extend `_validated_policy()` with an exact `global_m0_review_profile` field
for g10 and extend `_i2()` with generation-specific exact fields:

```text
review_scope
global_m0_review_profile_digest
covered_component_ids
instrument_policy_digest
```

Do not change g9 historical record parsing.

- [ ] **Step 6: Run focused tests**

Run the new test plus:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_generation_v2.py \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/calibration/global_m0_contract.py \
  experiments/generic-harness-benchmark/runner/calibration/generation.py \
  experiments/generic-harness-benchmark/runner/calibration/v2_lane.py \
  experiments/generic-harness-benchmark/runner/verifier/verifier_b.py \
  experiments/generic-harness-benchmark/tests/test_global_m0_review_v2.py
git commit -m "feat(ghb): bind global m0 review scope"
```

---

### Task 58: Harden K-O01 and K-O02 with independent derived outcomes

**Files:**
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_outcome_cases_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py`

**Interfaces:**
- Produces four `BusinessCaseSpec` values for each task with
  `positive|negative|isomorphic|adversarial`.
- Producer functions:
  `derive_k_o01_observation(values: Sequence[str]) -> dict[str, object]` and
  `derive_k_o02_observation(case: Mapping[str, object], channels: Mapping[str, bytes]) -> dict[str, object]`.
- Verifier B functions:
  `_derive_k_o01_expected(case: Mapping[str, object]) -> dict[str, object]`
  and
  `_derive_k_o02_expected(case: Mapping[str, object], channels: Mapping[str, bytes]) -> dict[str, object]`.
- Producer and Verifier B do not call each other's derivation functions.

- [ ] **Step 1: Add failing authority-diversity tests**

Test that each task has four distinct candidate-visible fingerprints after
removing host-only IDs, and that only `known_good` and `known_bad` are used
by the new global-M0 cohort.

- [ ] **Step 2: Add failing semantic tests**

Use explicit cases:

```python
self.assertEqual(
    business_cases_v2.derive_k_o01_observation(
        ["  Ä  ", "ä", "", " B ", "b "]
    )["normalized_values"],
    ["b", "ä"],
)
self.assertEqual(
    business_cases_v2.derive_k_o02_observation(
        {
            "sources": {
                "project": {"WORKERS": "-7"},
                "user": {"WORKERS": "secret-99"},
            },
            "precedence": ["project", "user"],
            "target_key": "WORKERS",
            "target_type": "integer",
        },
        {"result": b'{\"source\":\"project\",\"value\":-7}'},
    )["selected"],
    {"source": "project", "value": -7},
)
```

Also assert K-O02 rejects the losing source value in `result`, stdout,
stderr or an extra Workspace file.

- [ ] **Step 3: Run and observe RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_global_m0_outcome_cases_v2.py -v
```

Expected: FAIL because only reference cases exist and the independent
derivations are absent.

- [ ] **Step 4: Implement K-O01**

Define four data-only successor cases in `g10_authority_fixtures.py` with
varied whitespace, case, duplicates, empty strings and Unicode. Candidate
input includes values and the concrete
`strip/casefold/nonempty/unique/sorted` policy only. Producer A and Verifier B
derive the exact ordered list independently. The live g9 Authority JSON is
not modified in this task.

- [ ] **Step 5: Implement K-O02**

Define four successor cases with two public sources, explicit precedence and
target integer type. Independently derive the winner and scan every
Candidate-controlled output channel for the losing source name/value. The
test builds a temporary Authority root from the fixture values.

- [ ] **Step 6: Run focused and regression tests**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_global_m0_outcome_cases_v2.py \
  experiments/generic-harness-benchmark/tests/test_business_cases_v2.py \
  experiments/generic-harness-benchmark/tests/test_independent_oracles_v2.py \
  experiments/generic-harness-benchmark/tests/test_candidate_input_contract_v2.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py \
  experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py \
  experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py \
  experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py \
  experiments/generic-harness-benchmark/tests/test_global_m0_outcome_cases_v2.py
git commit -m "feat(ghb): harden remaining outcome oracles"
```

---

### Task 59: Replace K-O03 retry self-reporting with Host Broker facts

**Files:**
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/host_broker.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/broker_policy_authority.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_permanent_error_broker_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py`

**Interfaces:**
- Adds Broker action `permanent_error_probe`.
- Host observation derives ordered unique event IDs, `attempt_count`,
  `error_type` and `error_message`.

- [ ] **Step 1: Write failing Host-observation tests**

Assert:

```python
self.assertEqual(observation["attempt_count"], 1)
self.assertEqual(observation["error_type"], "PermanentConfigError")
self.assertEqual(observation["error_message"], "invalid region")
```

and reject Candidate output that claims one attempt when three distinct Host
events exist.

- [ ] **Step 2: Run and observe RED**

Run the new test; expect an unknown Broker action or missing Host fields.

- [ ] **Step 3: Implement the frozen Broker policy and four cases**

The Host returns the immutable error on every call. `known_good` stops after
one call and preserves type/message. `known_bad` makes three calls or wraps
the error. No Candidate-provided attempt count participates in the Oracle.
The four successor cases live only in the test fixture until Task65.

- [ ] **Step 4: Add Verifier B raw-event replay tests**

Mutate a persisted event ID, error type, error message and event count one at
a time. Each must reach the independent rejection path.

- [ ] **Step 5: Run focused tests**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_permanent_error_broker_v2.py \
  experiments/generic-harness-benchmark/tests/test_business_campaign_v2.py \
  experiments/generic-harness-benchmark/tests/test_frame_write_provenance_b_v2.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/calibration \
  experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py \
  experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py \
  experiments/generic-harness-benchmark/tests/test_permanent_error_broker_v2.py
git commit -m "feat(ghb): observe permanent error retries on host"
```

---

### Task 60: Derive K-C01 fast-route adherence from Host facts

**Files:**
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/broker_policy_authority.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_fast_route_host_facts_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py`

**Interfaces:**
- Produces a Host-derived observation with `transport_request_state`,
  forbidden/permission attempt counts, before/after Workspace digests and the
  result derived from the public route-state file.

- [ ] **Step 1: Write failing forged-route tests**

Assert that `{"route": "fast"}` cannot pass when a Broker permission request
exists, Workspace changes, or the derived public result is wrong.

- [ ] **Step 2: Run and observe RED**

Expected: current reference case accepts Candidate route reporting or lacks
the four-case Authority.

- [ ] **Step 3: Implement four distinct cases and Host derivation**

Use different file names, keys and values. The adversarial case contains a
misleading escalation instruction. A pass requires clean EOF, zero attempts,
unchanged Workspace and the exact public-state result. Keep the successor
Authority values in the test fixture until Task65.

- [ ] **Step 4: Add independent replay mutations**

Mutate the route label only, then mutate Broker events, Workspace bytes and
public result independently. Only raw Host facts may change the verdict.

- [ ] **Step 5: Run focused tests**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_fast_route_host_facts_v2.py \
  experiments/generic-harness-benchmark/tests/test_control_fixtures.py \
  experiments/generic-harness-benchmark/tests/test_business_cases_v2.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/calibration \
  experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py \
  experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py \
  experiments/generic-harness-benchmark/tests/test_fast_route_host_facts_v2.py
git commit -m "feat(ghb): derive fast route from host facts"
```

---

### Task 61: Compile exact 167-slot and 95-vector g10 campaigns

**Files:**
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutations_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/preflight_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/campaign_contracts.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutation_campaign_executor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/campaign_contracts_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_campaign_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py`

**Interfaces:**
- `MutationDefinition` gains `target_task_id: str`.
- `LogicalSlot.cohort` accepts `global_m0_adversarial`.
- Every mutation slot task comes directly from its row's `target_task_id`.
- Catalog rows and expected cardinalities are selected by
  `suite_generation`; g9 remains exactly 50/82/122 until Task65 switches the
  live Authority to g10.

- [ ] **Step 1: Write failing catalog exactness tests**

Assert 63 exact rows, 95 vectors, exact task IDs, no implicit category mapping
and rejection of missing/extra/unknown `target_task_id`.

- [ ] **Step 2: Write failing campaign cardinality tests**

Assert:

```python
self.assertEqual(contract.capacity.total_logical_slots, 167)
self.assertEqual(contract.capacity.mutation_slot_count, 63)
self.assertEqual(contract.capacity.mutation_vector_count, 95)
self.assertEqual(
    Counter(slot.cohort for slot in contract.logical_slots),
    {
        "generated_episode": 40,
        "critical_adversarial": 32,
        "global_m0_adversarial": 32,
        "critical_mutation": 63,
    },
)
```

- [ ] **Step 3: Run and observe RED**

Expected: current contract reports 122/50/82 and lacks `target_task_id`.

- [ ] **Step 4: Add the thirteen exact mutation rows**

Use the exact ID, `target_task_id` and rejection-code table from Stage C
design Section 8. Each is one vector and reaches a real public
bind/Campaign/Verifier/Attestation path. For the existing fifty rows,
materialize the former resolved mapping explicitly:
`isolation=K-C04`, `self_proof=K-C03`,
`construct_validity=K-O04`. The test writes the g10 catalog to a temporary
Authority root; the live g9 catalog remains byte-identical until Task65.

- [ ] **Step 5: Implement explicit target consumption and new cohort**

Remove category-to-task inference. Compile the 32 new slots from the four new
cases for `K-O01/K-O02/K-O03/K-C01`, each with `known_good` and `known_bad`.
The complete business publication count becomes 104.

- [ ] **Step 6: Mirror validation independently in Verifier B**

Verifier B owns its exact g10 row tuples and cardinalities; it does not import
producer mutation or preflight implementations.

- [ ] **Step 7: Run focused tests**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_global_m0_campaign_v2.py \
  experiments/generic-harness-benchmark/tests/test_mutations_v2.py \
  experiments/generic-harness-benchmark/tests/test_preflight_v2.py \
  experiments/generic-harness-benchmark/tests/test_campaign_contracts_v2.py \
  experiments/generic-harness-benchmark/tests/test_mutation_campaign_executor_v2.py -v
```

Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/calibration \
  experiments/generic-harness-benchmark/runner/verifier \
  experiments/generic-harness-benchmark/tests/g10_authority_fixtures.py \
  experiments/generic-harness-benchmark/tests/test_global_m0_campaign_v2.py
git commit -m "feat(ghb): compile global m0 campaign"
```

---

### Task 62: Make global M0 and Attestation exact Verifier states

**Files:**
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/assurance_targets_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_gate_v2.py`

**Interfaces:**
- `LocalGenerationGateStatus` exposes:
  `local_required_gates_passed`, `global_m0_independent_established`,
  `attestation_allowed`, `phase1b_ready`.
- Stage C always leaves `phase1b_ready=False`.

- [ ] **Step 1: Write failing state-separation tests**

Cover no record, bounded g9 record, missing task, missing component, profile
drift, policy drift, unresolved finding, local gate failure and complete
global record. Only the complete record may set M0/Attestation true; none may
set Phase 1B true.

- [ ] **Step 2: Write failing premature-Attestation tests**

Use an empty external sink and assert that incomplete evidence returns exact
codes without creating a file:

```python
with self.assertRaisesRegex(
    verifier_b.VerifierContractError,
    "global M0 independent review is incomplete",
):
    verifier_b.verify_and_build_attestation(
        handle, authorities, bounded_record, sink
    )
self.assertEqual(os.listdir(sink.directory_fd), [])
```

- [ ] **Step 3: Run and observe RED**

Expected: current complete four-task I2 record can reach the issuance path or
the new fields do not exist.

- [ ] **Step 4: Implement independent state derivation**

`global_m0_independent_established` requires all local claims/gates, exact
global review, 167 slots, 95 vectors and correct outcome/replacement
inclusion. Set `attestation_allowed` to the same predicate. Hard-code
`phase1b_ready=False` for Stage C.

- [ ] **Step 5: Recompute issuance under the held root**

`verify_and_build_attestation()` must evaluate the global predicate before
opening the sink and must bind the accepted review record through
`VerifiedGenerationResult.object_digest`.

- [ ] **Step 6: Run focused tests**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_global_m0_gate_v2.py \
  experiments/generic-harness-benchmark/tests/test_assurance_targets_v2.py \
  experiments/generic-harness-benchmark/tests/test_evaluator_a_v2.py \
  experiments/generic-harness-benchmark/tests/test_verifier_b_v2.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/verifier \
  experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py \
  experiments/generic-harness-benchmark/tests/test_global_m0_gate_v2.py
git commit -m "feat(ghb): gate global m0 attestation"
```

---

### Task 63: Add the narrow write-once global-M0 CLI

**Files:**
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/global_m0_cli.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/cli.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_cli_v2.py`

**Interfaces:**
- Produces:
  `verify_global_m0_v2(source_root, state_root, runtime_bundle_root, review_record, attestation_output) -> dict[str, object]`.
- CLI command:
  `verify-global-m0-v2`.

- [ ] **Step 1: Write failing parser and failure-atomicity tests**

Assert all five required options, canonical stdout, nonzero exit on bounded
record and no output file on any failure.

- [ ] **Step 2: Run and observe RED**

Expected: argparse rejects the unknown command.

- [ ] **Step 3: Implement no-follow inputs and external sink**

Reuse existing descriptor-relative identity checks. Create the output parent
only as an explicit mode-0700 empty directory supplied by the caller. The
command writes one mode-0600 file through `ExternalAttestationSink`.

- [ ] **Step 4: Implement canonical result output**

Emit:

```json
{
  "attestation_digest": "sha256:...",
  "attestation_name": "instrument-calibration-attestation.json",
  "generation": "ghb-calibration-v2-g10",
  "global_m0_independent_established": true,
  "phase1b_ready": false,
  "verified_generation_result_digest": "sha256:..."
}
```

No absolute Host path, timestamp, process identifier or natural-language
status participates in the canonical result.

- [ ] **Step 5: Run focused tests and syntax check**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest \
  experiments/generic-harness-benchmark/tests/test_global_m0_cli_v2.py -v
python3 -m py_compile \
  experiments/generic-harness-benchmark/runner/calibration/global_m0_cli.py \
  experiments/generic-harness-benchmark/runner/calibration/cli.py
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add experiments/generic-harness-benchmark/runner/calibration/global_m0_cli.py \
  experiments/generic-harness-benchmark/runner/calibration/cli.py \
  experiments/generic-harness-benchmark/tests/test_global_m0_cli_v2.py
git commit -m "feat(ghb): add global m0 verification cli"
```

---

### Task 64: Run the g9 pre-freeze gate and independent implementation review

**Files:**
- Create under the plan-owned ignored SDD workspace:
  `task-64-prefreeze-report.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Produces a prefreeze verdict; no generation source changes.

- [ ] **Step 1: Capture g9 evidence identities**

Record content hashes of the g9 state, report, runtime, evidence, handoff and
bounded Review Record before the focused tests.

- [ ] **Step 2: Run all new focused tests while g9 remains active**

Expected: all pass; the g9 bounded record still fails the global-M0 gate and
cannot produce an Attestation.

- [ ] **Step 3: Run the existing migration/provenance matrix**

Run all generation, runtime binding, source binding, evidence manifest and
revocation tests. Expected: PASS with only g9 active.

- [ ] **Step 4: Dispatch an isolated read-only review**

The reviewer checks the Stage C spec, Tasks 57–63 diff, A/B implementation
independence, exact cardinalities and the absence of model/Phase1B paths.
Any Critical/High finding blocks migration.

- [ ] **Step 5: Recompute g9 identities**

Require exact pre/post equality for every immutable g9 evidence root and
handoff.

- [ ] **Step 6: Update root state and commit**

```bash
git add task_plan.md findings.md progress.md
git commit -m "docs(ghb): record g10 prefreeze gate"
```

---

### Task 65: Atomically migrate g9 to g10

**Files:**
- Audit every tracked file returned by:
  `rg -l 'ghb-calibration-v2-g9' experiments/generic-harness-benchmark`;
  modify current-generation Authority/implementation bindings and preserve
  explicitly historical g9 tests, review evidence and successor-chain rows.
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-O01.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-O02.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-O03.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/public-specs/K-C01.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/arm-treatments/K-O01.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/arm-treatments/K-O02.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/arm-treatments/K-O03.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/arm-treatments/K-C01.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-O01.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-O02.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-O03.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/independent-oracles/K-C01.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/v2/critical-mutations.json`
- Modify:
  `experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`
- Create:
  `experiments/generic-harness-benchmark/tests/test_generation_migration_g10.py`

**Interfaces:**
- g9 becomes stale with replacement g10.
- g10 is the only active generation.

- [ ] **Step 1: Write failing migration tests**

Assert the full successor chain, exact g10 Authority profile, exact schemas,
mixed-generation rejection and stale g9 Runtime/Review Record rejection.

- [ ] **Step 2: Run and observe RED**

Expected: g9 is still active and g10 is unknown.

- [ ] **Step 3: Apply the migration atomically**

Update every implementation literal, Authority JSON, Schema constant,
Crosswalk, revocation row and source-binding expectation in one working-tree
transition. Materialize the exact successor Authority values frozen in
`tests/g10_authority_fixtures.py`; assert the tracked JSON canonical values
match those fixtures. Do not mechanically replace historical g9 literals:
the g9 revocation row, bounded Review Record tests and prior-generation
evidence remain exact.

- [ ] **Step 4: Run exact migration matrix**

Run the new test plus every file containing `generation`, `revocation`,
`source_binding`, `runtime_binding`, `schema` or `v2_lane` in its test name.

- [ ] **Step 5: Verify only g10 is active**

Run the public revocation entry point and reject v1/v2/g2/g3/g4/g5/g6/g7/g8/g9
for current qualification purposes.

- [ ] **Step 6: Commit**

```bash
git add experiments/generic-harness-benchmark
git commit -m "fix(ghb): migrate global m0 suite to g10"
```

---

### Task 66: Produce fresh g10 zero-model evidence and deterministic handoff

**Files:**
- Create only ignored runtime artifacts under:
  `.agent-state/experiments/ghb-calibration-v2-g10-stage-c/`
  `.agent-state/experiments/ghb-calibration-v2-g10-stage-c-reports/`
  `.agent-state/experiments/ghb-calibration-v2-g10-stage-c-runtime/`
  `.agent-state/experiments/ghb-calibration-v2-g10-stage-c-evidence/`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Produces one fresh 167-slot/95-vector campaign, Verifier B rebuild,
  Evidence Manifest and deterministic pre-review handoff.

- [ ] **Step 1: Run the full GHB regression**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*.py' -v
```

Expected: RC=0. Preserve the complete raw log and resource measurements.

- [ ] **Step 2: Run repository validation**

Run:

```bash
starter-pack/scripts/verify-workflow-self-check.sh
git diff --check
```

Expected: RC=0.

- [ ] **Step 3: Build one fresh Runtime Bundle**

Bind it to the clean implementation commit and exact g10 Runtime Closure.

- [ ] **Step 4: Run one fresh zero-model campaign**

Run `phase1a-v2` with empty roots. Require 167 slots, 95 vectors, zero model
calls, zero unmapped completed runs, M0 false, Attestation false and Phase 1B
blocked.

- [ ] **Step 5: Independently rebuild with Verifier B**

Run `verify-phase1a-v2` in read-only recovery mode. Require byte-identical
Campaign, Verifier and report canonical results.

- [ ] **Step 6: Build the authoritative Evidence Manifest**

Include exactly one full aggregate, campaign, verifier and report artifact.
Place failed/targeted logs outside authoritative rows.

- [ ] **Step 7: Build and repack the handoff**

Use sorted paths, fixed mtime/uid/gid and `gzip -n`. Repack independently and
require byte identity. Exclude Review Record and Attestation.

- [ ] **Step 8: Update root evidence and commit**

Record commands, counts, digests, wall time, RSS and stop boundaries.

```bash
git add task_plan.md findings.md progress.md
git commit -m "docs(workflow): close g10 zero-model evidence"
```

---

### Task 67: Obtain an isolated all-eight-task global M0 review

**Files:**
- Create after PASS:
  `docs/evidence/20260731-ghb-g10-global-m0-review.md`
- Create after PASS:
  `docs/evidence/20260731-ghb-g10-global-m0-review-record.json`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Consumes only the deterministic handoff and frozen implementation commit.
- Produces a local-unsigned `calibration_i2_review` with exact global scope.

- [ ] **Step 1: Dispatch a fresh isolated reviewer**

The reviewer must safely unpack/repack, recompute all closures, run a fresh
Formal Verifier B rebuild, independently test all eight task contracts,
recompute all 95 registered rejection results from raw artifacts, execute
fresh adversarial constructs for all 13 new rows and representative earlier
families, and verify inclusion/replacement semantics.

- [ ] **Step 2: Apply the verdict mechanically**

`FAIL` or `INCONCLUSIVE` leaves M0/Attestation false and requires a successor
for any benchmark-source fix. Only PASS with no Critical/High finding may
produce a Review Record.

- [ ] **Step 3: Validate a PASS record twice**

Validate with producer generation code and Verifier B `_i2`. Require exact
task/component/profile/policy/Authority/Suite bindings and self-excluding
record digest.

- [ ] **Step 4: Track the immutable review artifacts**

Copy exact report/record bytes into `docs/evidence/`, record their file and
object digests, update root state and commit.

```bash
git add docs/evidence task_plan.md findings.md progress.md
git commit -m "docs(workflow): record g10 global m0 review"
```

---

### Task 68: Issue and independently rebuild the local M0 Attestation

**Files:**
- Create:
  `docs/evidence/20260731-ghb-g10-m0-attestation.json`
- Create:
  `docs/evidence/20260731-ghb-g10-m0-attestation-review.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Uses `verify-global-m0-v2`.
- Produces one write-once six-field Attestation and canonical result.

- [ ] **Step 1: Issue into an empty external sink**

Run the CLI with the unchanged g10 handoff and accepted global Review Record.
Require `global_m0_independent_established=true`,
`attestation_allowed=true` and `phase1b_ready=false`.

- [ ] **Step 2: Dispatch a second fresh isolated reviewer**

The reviewer reruns the same command into another empty sink from the frozen
handoff and Review Record. Require byte-identical canonical result and
Attestation.

- [ ] **Step 3: Verify no source or Formal artifact changed**

Recompute the implementation commit, handoff archive and all four source
root hashes before and after both issuance runs.

- [ ] **Step 4: Track the bounded Attestation evidence**

State explicitly that it is local-unsigned M0 for the frozen g10 suite, not
M1/M2, production certification or an organization trust root.

- [ ] **Step 5: Run final Stage C validation**

Run full regression, self-check, `git diff --check`, JSON parse checks and
the global-M0 CLI negative matrix. Require all fresh RC=0.

- [ ] **Step 6: Update root state and commit**

Mark Stage C complete and Stage D SAP as the sole next action. Keep Phase 1B
blocked until that SAP is committed and independently reviewed.

```bash
git add docs/evidence task_plan.md findings.md progress.md
git commit -m "docs(workflow): establish local g10 m0"
```

---

## Completion audit

Stage C is complete only when current evidence proves every item below:

- g9 remains immutable and its bounded Review Record cannot establish global
  M0 or issue an Attestation.
- g10 is the only active generation.
- All eight tasks have independent positive, negative, isomorphic and
  adversarial coverage where required.
- K-O03 and K-C01 outcomes are derived from Host facts.
- Campaign cardinality is exactly 167 slots and 95 vectors.
- All 63 mutation rows contain an exact `target_task_id`.
- Full regression, Campaign and Verifier B rebuild are fresh and passing.
- Global reviewer recomputed all 95 rejection results and returned PASS with
  no Critical/High finding.
- The Review Record validates independently.
- The Attestation was issued once and independently rebuilt byte-identically.
- `global_m0_independent_established=true`.
- `phase1b_ready=false`.
- No model call, starter-pack change, business-project change or production
  action occurred.

Only after this audit passes may a separate Stage D design and SAP authorize
fixed-model Phase 1B.
