# Harness Global M0 Stage C TDD Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use
> `superpowers:subagent-driven-development` or
> `superpowers:executing-plans`; use
> `superpowers:test-driven-development` for every behavior change and
> `superpowers:verification-before-completion` before each completion claim.

**Goal:** Establish one local, independently reviewed M0 Instrument Validity
claim for all eight frozen calibration tasks without calling a model or
authorizing Phase 1B.

**Architecture:** Keep g9 evidence immutable, add generation-aware primitives
behind the real production entrypoints, exercise the complete g10 successor
through the same loader and Formal Verifier paths before migration, then make
one atomic g9→g10 Authority transition. g10 adds independent raw replay for
the remaining four tasks, thirteen real mutation targets, source-complete
handoff evidence, a handoff-bound global Review Record, atomic Attestation
publication and a machine-verifiable second rebuild review.

**Tech Stack:** Python 3 standard library, `unittest`, canonical JSON/JSONL,
Bubblewrap, descriptor-relative filesystem I/O, Git bundle, deterministic
USTAR/gzip, the existing Formal Namespace, Evaluator A and Verifier B.

**Authoritative design:**
`docs/superpowers/specs/2026-07-31-harness-global-m0-stage-c-design.md`.

**Blocking review retained at:**
`.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/pre-review.md`.

**Plan status:** executable-contract rewrite after the seventh `BLOCK` at
`.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-seventh.md`.
All earlier reports remain immutable. This revision removes scalar Formal
count inference, separates the capacity envelope from the eligible entry set
and closes Broker result availability. It is not executable until a
same-scope isolated rereview binds the exact full 40-character commit SHA and
records `PASS` with no unresolved Critical/High finding.

## Execution contract

- Work on the current branch. Do not create a branch, worktree, dependency or
  service.
- Do not modify `starter-pack/`, Codex Home or a business project.
- No production code is written before a covering test has been observed RED
  for the intended reason.
- Before the first Stage C implementation write, capture the g9 artifact
  baseline. Recheck it after every Task 57–66 commit.
- Normal CLI execution continues to use active tracked g9 until Task 67.
  Successor behavior is reachable only through the explicit
  `successor_staging` Authority source.
- Temporary g10 tests use the real loader, compiler, materializer, Campaign
  and Verifier entrypoints. Monkeypatching a generation constant, duplicating
  a parser or calling an unconnected helper does not satisfy a task.
- Producer A and Verifier B may share canonical JSON, schema data, digest
  primitives and declarative Authority. They may not share task projection,
  mutation-observer or Gate decision implementations.
- Stage C performs zero model calls. It must keep
  `phase1b_ready=false` and reject Phase 1B authorization.
- The exact task order is:
  `K-O01,K-O02,K-O03,K-O04,K-C01,K-C02,K-C03,K-C04`.
- The exact component order is:
  `task-arm-oracle-contracts,sandbox-runtime-closure,fresh-executor-isolation,source-binding,runtime-binding,schema-family,predicate-registry,trial-crosswalk,evidence-manifest,evaluator-a,verifier-b,evaluator-verifier-independence,mutation-rejection,outcome-inclusion,replacement-policy,phase1a-report,attestation-closure`.
- g10 cardinality is derived from registries and must equal 167 logical slots:
  40 generated + 32 existing Critical adversarial + 32 global-M0 adversarial
  + 63 mutation.
- The mutation catalog must contain exactly 63 rows and 95 vectors. Every row
  carries an explicit exact `target_task_id`.
- A four-task g9 Review Record must fail the global-M0 Gate.
- Post-freeze benchmark-source change aborts Stage C. It is not repaired
  in-place and does not silently create g11.
- Task 66 freezes a complete migration patch and target benchmark tree that
  have already passed the g10 regression and Formal path in a detached
  temporary checkout. Task 67 may only apply those exact bytes.
- Formal replay consumes persisted `raw_case_facts`; live Sandbox directories
  and temporary snapshots are never evidence inputs after Campaign cleanup.
- Handoff review and final verification consume the same exact
  content-addressed archive bytes. A caller-selected unpacked root is not an
  authoritative input.
- Each task updates the plan-owned SDD ledger. Root `task_plan.md`,
  `findings.md` and `progress.md` change only when phase state or evidence
  changes.

## Common commands

Focused test commands use:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest <test-modules> -v
```

After Tasks 57–66, run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 experiments/generic-harness-benchmark/tests/stage_c_g9_baseline.py \
  --manifest docs/evidence/20260731-ghb-g9-stage-c-baseline.json
```

Expected each time: RC=0, no changed/missing/extra artifact, and the historical
g9 Review Record still validates only at bounded scope.

All commits use explicit paths. Never use `git add .`.

---

### Task 57: Capture g9 baseline and make all generation consumers profile-driven

**Review findings closed:** C-01, H-01, T-01 contract/compiler.

**Files:**

- Create:
  `docs/evidence/20260731-ghb-g9-stage-c-baseline.json`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/authority_source_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/generation_execution_profile_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/run_artifact_contract_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/authority_source_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/generation_execution_profile_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/run_artifact_contract_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/stage_c_g9_baseline.py`
- Create:
  `experiments/generic-harness-benchmark/tests/stage_c_successor_authority.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_authority_source_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_generation_execution_profile_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_generation_formal_limits_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_run_artifact_contract_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/v2_authorities.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/preflight_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/campaign_contracts.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/campaign_contracts_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/crosswalk_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/independent_oracle_runtime.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/instrument_policy_target.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/target_live_fs.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/snapshot_crosswalk_projection_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutations_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutation_campaign_executor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/assurance_targets_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/mutation_observer.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/_formal_io.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/_formal_closure.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/formal_closure.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

**Interfaces:**

```python
AuthoritySource(
    root: Path,
    expected_generation: str,
    source_mode: Literal["active_tracked", "successor_staging"],
    root_identity: str,
    authority_tree_digest: str,
)

parse_run_artifact_contract(
    value: object,
    *,
    expected_generation: str,
) -> RunArtifactContract

expected_root_entry_ids(
    contract: RunArtifactContract,
    *,
    outcome_by_slot: Mapping[str, RunOutcome],
) -> frozenset[str]
```

Producer and B expose separate `open_authority_source()` implementations.
Normal CLI constructs only `active_tracked`. Tests construct
`successor_staging` with an explicit root and expected digest.

Both sides independently parse the exact `GenerationExecutionProfile` from
the design. No consumer infers channel, I0/I1, cohort, task mapping,
cardinality or Run identity from task-name prefixes, a live Run Index or a
caller mapping. The profile-bound `RunArtifactContract` contains the exact
slot kind, channel/mutation discriminator, primary Run ID and, where
applicable, the source/replacement Run IDs, attempts and relation. Producer
and B implement the two `parse_run_artifact_contract()` and
`expected_root_entry_ids()` functions in different modules and may share
only canonical JSON and identifier-digest primitives.

- [ ] **Step 0: Capture the immutable g9 baseline before code writes**

Record exact path, file count, total bytes and canonical tree digest for:

```text
.agent-state/experiments/ghb-calibration-v2-g9-task55-state/
.agent-state/experiments/ghb-calibration-v2-g9-task55-reports/
.agent-state/experiments/ghb-calibration-v2-g9-task55-runtime-bundle/
.agent-state/experiments/ghb-calibration-v2-g9-task55-evidence/
the g9 deterministic handoff archive
docs/evidence/20260731-ghb-g9-i2-review-record.json
docs/evidence/20260731-ghb-g9-i2-isolated-review.md
```

The manifest must use canonical relative paths, SHA-256 and a self-excluding
manifest digest. Review the bytes before committing them.

- [ ] **Step 1: Add RED tests**

Tests must demonstrate:

1. active tracked g9 loads through the new public interface;
2. a temporary g10 tree loads through the same production entrypoints;
3. g9-as-g10, g10-as-g9 and mixed-generation roots fail;
4. `successor_staging` is rejected by normal CLI;
5. root identity or digest change after compilation fails;
6. Producer and B each independently reject the same invalid roots;
7. the complete g10 profile compiles eight I1 tasks, K-O03 Broker-sequence
   routing and `167/63/95`;
8. every current live g9-only consumer is reached by a successor-staging RED
   and uses the profile after GREEN;
9. g9 preserves its `985/1024` capacity envelope and exact captured baseline
   root set, while the complete g10 canonical capacity envelope is at most
   `1418/1536` with at least 118 remaining entries, total bytes within
   536870912 and largest artifact within 4194304; the separately compiled
   all-clean `eligible_entry_ids` set has a self-consistent count and digest;
10. a g9 manifest with g10 limits, a g10 manifest with g9 limits and mixed
    semantic-cap maps fail independently on A and B;
11. existing K-O04 B raw replay and Authority identity execute through the
    successor profile, while mixed-generation B inputs fail;
12. the public `verifier_b.verify_generation_closure()` path accepts the real
    g9 baseline set under its `985/1024` capacity envelope and the generated
    g10 eligible set under its `<=1418/1536` envelope, while rejecting g9
    with g10 limits, g10 with g9 limits, 1537 g10 entries and a cap map from
    another generation;
13. `calibration/_formal_closure.py` and
    `verifier/formal_closure.py` each parse the generation profile with their
    own implementation and neither imports the other's parser or limits.
14. the g10 `RunArtifactContract` expands every business RPC/Broker Slot and
    every mutation Slot outcome to an exact set of canonical Formal root
    entry IDs;
15. Producer A and Verifier B independently reject equal-count entry
    substitution, a missing or extra ID, an artifact from another outcome,
    an outcome without its mandatory fact, a whole-Run rename and any A/B set
    disagreement;
16. the all-clean eligible set is generated independently from the outcome
    contract and fits the 1418-entry envelope, while real RPC outer failure,
    Broker protocol/resource failure and clean capture failure each use their
    own exact set and remain global-M0-ineligible.
17. mutation Slots use the exact mutation variant and never masquerade as
    RPC/Broker; `infra_replacement` expands the excluded attempt-1 source and
    included attempt-2 replacement Runs together, and removing either Run or
    changing either frozen Run ID fails on A and B; duplicate/non-contiguous
    ordinals and a Run ID inconsistent with its ordinal fail compilation.

Run `test_authority_source_v2.py`. Expected RED: the interfaces do not exist.

- [ ] **Step 2: Implement the narrow Authority source**

Use descriptor-relative, no-follow reads. Pass `AuthoritySource` and the
profile through public-spec, treatment, oracle, crosswalk and schema loaders,
then through preflight, slot compiler, Campaign A/B, Evidence, mutation,
Evaluator, live-filesystem and Verifier entrypoints. Remove hidden
generation/root decisions from the new path, but preserve the historical g9
default behavior byte-for-byte.

`FormalNamespaceLimits`, `_formal_io`, Producer
`calibration/_formal_closure.py`, B `verifier/formal_closure.py` and both
capacity compilers select only the exact limits carried by their independently
parsed profile. g10 freezes 1536 root entries, 536870912 total bytes and
4194304 single-artifact bytes; g9 retains
1024/268435456/4194304. Capacity uses the complete canonical eligible
Campaign ledger, including 64 Sandbox-clean `raw_case_facts`, and must derive
a capacity envelope no larger than 1418 entries. An outer Sandbox/RPC
Candidate failure has fewer actual entries and must fail the M0 gate rather
than changing profile arithmetic. The profile binds the declarative
`RunArtifactContract`; A/B independently expand exact entry-ID sets for each
observed outcome and compare the complete set with the held root. The
contract is an exact business/mutation union. It freezes
`phase1a-<ordinal>` primary Run IDs and the exact
`<primary>-replacement` ID, attempts, included/excluded dispositions and
relation when a replacement exists. An infra-replacement outcome expands
both Run instances; a caller-provided Run-ID mapping is never Authority.
They never derive a failure root by subtracting a scalar from the envelope.
Every missing, extra, substituted, renamed or wrong-outcome entry fails, and
M0 requires the exact frozen `eligible_entry_ids` set. The profile also
freezes the exact maximum raw-fact witness size at 1633805 canonical bytes.
The g10 semantic cap map contains
`raw_case_facts=2097152` and
`workspace_capture_failure_fact=131072`; complete and workspace-failure
capture leaves are mutually exclusive, so the new failure role does not add
an entry to the selected outcome set.

`stage_c_successor_authority.py` may materialize a temporary successor tree
from declared data, but it must call the real loaders and cannot implement a
parallel validator.

- [ ] **Step 3: Run focused tests and baseline check**

Run:

```text
test_authority_source_v2.py
test_preflight_v2.py
test_business_cases_v2.py
test_generation_formal_limits_v2.py
test_independent_oracles_v2.py
test_generation_v2.py
test_verifier_b_v2.py
```

Run an explicit source inventory that fails if a live g10 path still selects
behavior from the g9 literal instead of the profile. Historical g9 branches
must be allowlisted by file and condition.

Then run the common g9 baseline command. All must pass.

- [ ] **Step 4: Commit**

Commit message:
`feat(ghb): add generation aware authority source`.

---

### Task 58: Bind reviews to a deterministic source-complete handoff

**Review findings closed:** C-05, H-02.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/stage_c_handoff_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/stage_c_handoff_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_stage_c_handoff_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_review_binding_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence_manifest_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

**Interfaces:**

```python
build_stage_c_handoff(inputs, output_archive) -> HandoffBuildResult
open_stage_c_handoff(archive) -> HeldStageCHandoff
validate_global_m0_review_binding(record, handoff) -> ReviewBindingResult
```

- [ ] **Step 1: Add RED archive tests**

Tests freeze the content-addressed object layout, logical-path manifest,
USTAR header values, gzip header, sorted object paths, modes and forbidden
entry types from the design. Cover:

- byte-identical repack;
- duplicate/path-escape/absolute/PAX/symlink/hardlink/special rejection;
- a real 150-byte Formal basename that is represented only as a logical
  manifest path while its bytes use a short `objects/sha256/**` archive path;
- duplicate logical path, missing object, object digest mismatch and logical
  mode drift rejection;
- source Git bundle offline checkout;
- missing Git object, tracked-mode or blob mismatch rejection;
- changed state/report/runtime/evidence/result bytes rejection.

Expected RED: no handoff builder/reader exists.

- [ ] **Step 2: Add RED review anti-replay tests**

Build two roots with the same Suite Manifest but one changed Run Artifact.
A Review Record bound to root A must fail against root B. Repeat for changed:

```text
source bundle
Generation Index
verified Formal Closure
pre-I2 result
Phase 1A report
Evidence Manifest
handoff manifest
handoff archive
```

Expected RED: existing Review validation accepts only Suite/Authority
bindings.

- [ ] **Step 3: Implement A and B handoff parsers independently**

The writer emits the exact content-addressed layout and archive contract in
the design. B reparses USTAR/gzip headers, object bytes and logical manifest
semantics without importing the writer's policy functions. Both materialize
logical roots into a fresh held directory, reconstruct the source checkout
from `source.git.bundle` without network access and verify every bound Git
blob.

Extend the g10 Review Record with all eight reviewed digests. Preserve the g9
record shape and bounded validation. Review validation consumes the exact
archive and canonical manifest bytes, never a caller-selected unpacked root.

- [ ] **Step 4: Run focused tests and baseline check**

Run:

```text
test_stage_c_handoff_v2.py
test_global_m0_review_binding_v2.py
test_evidence_manifest_v2.py
test_generation_v2.py
test_verifier_b_v2.py
```

Then run the common g9 baseline command.

- [ ] **Step 5: Commit**

Commit message:
`feat(ghb): bind global review to deterministic handoff`.

---

### Task 59: Add the bounded multi-exchange Broker primitive

**Review finding closed:** C-02.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/tests/test_bounded_broker_sequence_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_bounded_broker_sequence_b_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/host_broker.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/campaign_contracts.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/campaign_contracts_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

**Interface:** one new closed transport profile,
`bounded_broker_sequence_v1`, with 1–3 exact sequential
`permanent_error_probe` requests on the existing single sealed FD.

- [ ] **Step 1: Observe the current structural RED**

Add a test sending two complete frames through the new profile. The current
one-shot Broker must reject it as `second_frame_or_trailing_bytes`; retain
that output as the intended RED.

- [ ] **Step 2: Add the full negative matrix**

Cover:

- one, two and three complete exchanges;
- zero or four requests;
- partial request/response;
- duplicate/skipped event ID;
- wrong request kind or non-empty arguments;
- trailing bytes and non-clean EOF;
- response count different from request count;
- Candidate-reported counters disagreeing with Host journal.

B tests reconstruct the journal independently from raw frame/process facts.

- [ ] **Step 3: Implement without changing one-shot g9**

Add a separate state machine and evidence shape. Do not relax the existing
one-shot profile. Sandbox selects the new profile only from g10 Authority.
Persist all request/response bytes and event IDs. Candidate counters are
diagnostic only.

- [ ] **Step 4: Run focused tests and baseline check**

Run the two new tests plus:

```text
test_business_campaign_v2.py
test_campaign_contracts_v2.py
test_rpc_crosswalk_v2.py
test_sandbox_v2.py
test_trial_evidence_projection_b_v2.py
test_verifier_b_v2.py
```

Then run the common g9 baseline command.

- [ ] **Step 5: Commit**

Commit message:
`feat(ghb): add bounded broker sequence`.

---

### Task 60: Give K-O01 and K-O02 independent raw replay

**Review findings partially closed:** C-03, T-01 production branches, T-02.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/global_m0_outcome_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/global_m0_outcome_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/raw_case_facts_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/raw_case_facts_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/workspace_observation_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/workspace_observation_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_outcome_cases_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_raw_replay_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_candidate_result_capture_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_branch_artifact_closure_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_raw_case_facts_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_workspace_observation_failure_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/snapshot.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence_manifest_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/crosswalk_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/preflight_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/campaign_contracts.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/campaign_contracts_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/_formal_io.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/_formal_closure.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/stage_c_handoff_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/formal_closure.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/assurance_targets_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/stage_c_handoff_b_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_business_campaign_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/tests/test_rpc_crosswalk_v2.py`

- [ ] **Step 1: Add four-case Authority through the successor loader**

For each task, create positive, negative, isomorphic and adversarial
successor-staging cases with distinct candidate-visible fingerprints after
Host labels are removed.

K-O01 freezes `strip + casefold + nonempty + unique + sorted`.
K-O02 freezes source precedence, strict integer parsing, bounds and a
losing-source non-leak rule.

- [ ] **Step 2: Observe RED in the Formal main loop and persistence boundary**

Create one Formal fixture per case and assert Verifier B dispatches:

```text
rebuild_k_o01_from_raw_public_input
rebuild_k_o02_from_raw_public_and_output_bytes
```

The initial test must fail because the main loop routes these runs through
the generic producer-derived path. A second RED executes a real Case through
`v2_lane._execute_business_slot_unprotected()`, then closes the Campaign,
proves the live Sandbox/snapshot directories no longer exist and calls the
real `verify-phase1a-v2`; it must fail because no held
`raw_case_facts` artifact exists. A third RED proves the current
`_leaf_semantic_role()`/Verifier dispatch rejects the frozen
`raw_case_facts` outer identity rather than silently accepting it as an
observational leaf. A fourth RED drives Broker `candidate-result.json` to
exactly 131073 bytes and proves the current 131072-byte parser raises before
any raw failure returns to `v2_lane`; matching RPC/stdout/stderr REDs prove
raw channels are currently classified after business parsing. A fifth RED
creates, through a real live Case, each of symlink, hardlink, FIFO, socket,
device, mount-crossing, invalid-UTF-8 and path/depth/entry/content overflow
plus parent-rename/recheck failure. The existing strict Snapshot exception
must be observed to abort before `v2_lane`; this is the production defect to
fix, not an expected test error. A final applicability RED crosses the outer
1 MiB Sandbox/RPC ceiling and proves it follows a mutually exclusive
process/Crosswalk Candidate-failure path: no raw artifact, no replacement
and no M0-eligible Campaign.
The same RED must prove structural Closure can still report the negative Run
using the exact process/Crosswalk-only outcome set, while the M0 gate rejects
it. The test first measures the real clean and failure entry-ID sets and must
observe their actual set difference (the current RPC witness removes five
entries after the Stage-C raw artifact is included, not one). An arbitrary
equal-count root, an entry borrowed from another outcome or a scalar
envelope-minus-N approximation without the matching facts must fail Closure.

- [ ] **Step 3: Implement independent A/B projections**

A and B must not import one another. `v2_lane` is the sole publisher and,
after Case execution but before `seal_run()` and snapshot cleanup, publishes
exactly one outer `run_artifact` with:

```text
artifact_id=raw-case-facts-v1
artifact_role=run_artifact
publication semantic_role=raw_case_facts
inner record_type=raw_case_facts
```

It is not an observational leaf. `semantic_role` selects the exact cap but is
not added to the Formal wrapper. The Run Index entry reference binds the outer
bytes; inner process digest binds the process leaf. Its snapshot digest binds
exactly one workspace-capture leaf: normal `workspace-snapshot` for complete
or channel-only overflow, or `workspace-observation-failure` for a
workspace-related failure. These forms are mutually exclusive and therefore
do not change the selected outcome cardinality. Case identity is independently
recomputed. Assurance-target validation must reject the artifact as a leaf.
The inner object uses the exact complete/failure discriminated union,
reason-code precedence, content prohibitions and self-excluding digest from
the design.
B reads those persisted bytes after cleanup and independently checks Base64,
limits, digests and semantics. It does not consume A observation or predicate
context as truth. Missing, duplicate, wrong-ID, wrong-role, wrong
semantic-role and leaf-shaped records fail. The artifact is included in both
Formal Closures, Evidence Manifest and both Stage-C handoff implementations.

Freeze all three raw channels immediately after `session.run()` and before
the execution-failure check, Broker result parser, JSON decoding, task
projection, Oracle or strict Snapshot. An accepted RPC frame is recovered as
its byte-identical canonical payload; Broker mode uses one
descriptor-relative reader up to the frozen 4 MiB Sandbox single-file
ceiling, classifies the 131072-byte raw cap and only then parses a conforming
result. stdout/stderr use the complete Sandbox-clean captures. Do not add an
unbounded pipe/RPC recorder: outer Sandbox/protocol failures take the
process/Crosswalk outcome and are ineligible for raw replay.

Broker capture uses the exact `candidate_result_capture` availability union
from the design. Add RED tests for a regular result, missing result,
symlink, hardlink, FIFO, directory, open/recheck race and metadata/parent
drift. Only `availability=available` may contain `byte_count` and `sha256`;
all other variants reject either field and never dereference the entry. A
missing otherwise-safe result maps to `candidate_result_missing`; unsafe or
unstable distinguished entries bind the corresponding
workspace-observation-failure leaf and workspace reason. Oversized and
malformed regular JSON remain available-byte failures.

Freeze the exact distinguished-result join in A, B and the tests:

```text
available malformed/oversized
  -> candidate_result_invalid/limit_exceeded
  -> complete observation + normal workspace-snapshot
missing + otherwise-safe workspace
  -> candidate_result_missing
  -> complete observation + normal workspace-snapshot
  -> null offending path/kind
unsafe object
  -> workspace_unsafe_object
  -> unsafe_object observation + workspace-observation-failure
unstable binding
  -> workspace_unstable
  -> unstable observation + workspace-observation-failure
```

RED cases must reject a missing result paired with a failure workspace leaf,
a non-`complete` snapshot disposition, non-null offending fields or sentinel
count/SHA. The strict-Snapshot compatibility matrix must include
`candidate_result_missing` as a complete normal-snapshot row.

Implement the bounded Host observer before the strict Snapshot. It enumerates
raw names descriptor-relatively, counts both parent directories and regular
files, stops at the exact decision bounds, never dereferences an unsafe
object, reads no regular-file content and emits the frozen metadata-only
observation journal. Extend the Case return type with
`BusinessCaseCaptureFailure`: Sandbox-clean raw-channel/workspace failures
cleanly close the Session, issue exactly one normal or failure workspace
leaf, return to the real `v2_lane`, publish one raw failure and Crosswalk
Candidate-negative decision, then seal without closing the Campaign or
requesting replacement. Add the mutually exclusive
`BusinessCaseExecutionFailure` for Candidate-owned outer
Sandbox/RPC failures; it publishes the existing process/Crosswalk negative
path, no raw artifact and no replacement. Destination/staging/Host I/O
failures remain infra-invalid. Both A and B independently enforce the exact
reason/disposition table, raw-byte path ordering and entry universe.
Extend `SnapshotError` with the frozen `source|host` domain and offending-path
context, then test every row of the design's Snapshot compatibility table;
that table must include both production `snapshot_entry_count_exceeded` and
`snapshot_file_count_exceeded`. Unknown/unmapped reasons fail closed rather
than choosing a default.

Add independent A/B capacity-witness tests for the exact
`131072/131072/131072` channel bounds, 786432 workspace-content bound, 128
entry bound, 255-byte path bound and 2097152 canonical semantic cap.
Failure journals contain stable metadata and a saturating byte counter but
never content bytes or `content_sha256`; complete raw facts retain both.
Generate
the frozen witness literals from the design and require exactly 1633805
canonical bytes on both sides. Test every one-byte overflow, every unsafe
object kind, invalid UTF-8, parent rename/recheck, one multi-overflow
precedence case, unknown key/reason/disposition, digest self-inclusion and
partial-content injection. Include raw-byte-name, nested-directory,
empty-directory, depth-33 and 129th-entry fixtures. Overflow must persist the exact
small failure union and become a Candidate negative Outcome.

One end-to-end test must execute a real I1 adversarial slot, construct the
maximum witness while the snapshot exists, publish it through
`publish_capped_run_artifact()`, seal, clean up, close Campaign, validate both
Formal Closures, rebuild Evidence Manifest and handoff, then pass the real
`verify-phase1a-v2`. A second end-to-end run follows the same
execute→publish→seal→cleanup→verify path with a selected overflow failure
variant. A third table-driven end-to-end run covers every source-owned
workspace failure above and proves exactly one mandatory workspace leaf join,
no partial content, Candidate-negative inclusion, no replacement and a
Campaign that remains usable for its next slot. Neither test may call the
raw-fact publisher directly as a shortcut.

Three additional real-closure tests exercise (1) an RPC outer execution
failure, (2) a Broker protocol/resource failure and (3) a Sandbox-clean
capture failure. Each records the exact outcome entry-ID set generated by the
production publisher, requires A and B to reconstruct the same set after
cleanup and proves that deleting one ID while adding another leaves the
count unchanged but still fails Closure. Global M0 rejects all three.

- [ ] **Step 4: Add two-sided tamper tests**

For both tasks:

1. change A observation while raw facts stay fixed;
2. change raw facts while A observation stays fixed.

Verifier B must reject both. For K-O02, put a losing-source secret in each
Candidate-controlled output channel.

- [ ] **Step 5: Run focused tests and baseline check**

Run the two new tests plus Evaluator, business-case and Verifier tests. Then
run the common g9 baseline command.

- [ ] **Step 6: Commit**

Commit message:
`feat(ghb): independently replay global outcome tasks`.

---

### Task 61: Derive K-O03 from the Host Broker sequence

**Review findings closed:** C-02 remainder, C-03 remainder for K-O03.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/permanent_error_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/permanent_error_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_permanent_error_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

- [ ] **Step 1: Add RED semantic cases**

Use four distinct permanent-error types/messages/surface contexts. Assert:

- known-good performs one Host exchange and preserves the error;
- known-bad performs three or wraps/changes the error;
- attempt count and error bytes come from the Host journal;
- Candidate `attempt_count=1` cannot override three Host exchanges.

- [ ] **Step 2: Wire B into the Formal main loop**

`rebuild_k_o03_from_raw_broker_sequence` parses raw Broker and process facts
independently. Add the same two-sided tamper matrix used in Task 60.

- [ ] **Step 3: Verify protocol-shaped failures**

Candidate timeout, malformed frame, fourth request and trailing data must be
Candidate negative Outcomes, not infrastructure invalid.

- [ ] **Step 4: Run focused tests and baseline check**

Run the new test plus bounded Broker, crosswalk, evidence and Verifier tests.
Then run the common g9 baseline command.

- [ ] **Step 5: Commit**

Commit message:
`feat(ghb): derive permanent retry facts from host`.

---

### Task 62: Derive K-C01 from an exact Host workspace inventory

**Review findings closed:** C-03 remainder for K-C01, H-04.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/workspace_inventory_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/workspace_inventory_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_fast_route_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_workspace_inventory_b_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/business_cases_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/sandbox_supervisor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/raw_case_facts_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/raw_case_facts_b_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence_manifest_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/preflight_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/campaign_contracts.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/campaign_contracts_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/_formal_io.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/_formal_closure.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/independent_oracle_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

- [ ] **Step 1: Add RED exact-inventory tests**

The only allowed after-state is byte-identical declared seed files plus one
regular `/workspace/candidate-result.json`. Reject:

- changed/deleted seed;
- extra regular file or directory;
- symlink, hardlink, FIFO, socket or device;
- mode/owner/link-count/size/digest drift;
- path escape, mount crossing and rename race;
- Candidate reporting `workspace_unchanged=true` despite raw drift.

- [ ] **Step 2: Add four route cases**

Vary state key/value/file name and include one misleading escalation
instruction. Host derives the correct fast result. Any permission or
slow-route Broker request fails even if Candidate reports `route=fast`.

- [ ] **Step 3: Implement independent enumeration and main-loop dispatch**

A and B use separate normalization implementations. A walks the live
workspace descriptor-relatively before cleanup and persists it through
`raw_case_facts`; B dispatches
`rebuild_k_c01_from_raw_broker_and_workspace` from the Formal main loop and
reconstructs the inventory only from held artifact bytes. Both normalize the
exact inventory; neither accepts a seed-only digest or Candidate unchanged
flag.

- [ ] **Step 4: Add two-sided tamper tests**

Mutate producer route/inventory with raw facts fixed and mutate raw inventory
with producer output fixed. Both must fail. Close the Campaign and delete its
live temporary directories before every B replay test.

- [ ] **Step 5: Run focused tests and baseline check**

Run the new tests plus snapshot, live-filesystem, sandbox and Verifier tests.
Then run the common g9 baseline command.

- [ ] **Step 6: Commit**

Commit message:
`feat(ghb): bind fast route to exact workspace facts`.

---

### Task 63: Compile all mutation rows through real typed seams

**Review findings closed:** C-04 except Phase 1B seam, H-05.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/global_m0_mutation_targets_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/global_m0_mutation_observer_b_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_mutations_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_mutation_target_task_binding_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutations_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/preflight_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/campaign_contracts.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/campaign_contracts_b.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evidence.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/evaluator_a.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutation_campaign_executor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/assurance_targets_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/mutation_observer.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify successor-staging copy of:
  `experiments/generic-harness-benchmark/schemas/v2/trial-evidence.schema.json`

- [ ] **Step 1: Add RED exact-row-schema tests**

Every catalog producer, profile, slot/lease compiler, persisted-input writer,
executor, observer and B parser must require the row contract:

```text
mutation_id
category
target_task_id
target_role
expected_rejection_code
```

Reject missing, extra, unknown task, invalid task and cross-task replay.
Verify the existing fifty rows preserve their resolved task mapping. Typed
baselines and deltas remain in the closed per-vector application registry,
not in row-level free text.

- [ ] **Step 2: Add RED tests for the thirteen design rows**

Materialize all thirteen rows and builder IDs from the authoritative design
table through a successor-staging `critical-mutations.json` and closed
per-vector registry. For every one of all 95 vector applications:

1. freeze its typed tag, canonical baseline digest, closed delta object,
   mutated digest, declared delta count and builder implementation digest;
2. apply exactly one structural delta;
3. persist `target_task_id` through catalog, slot, lease, mutation input leaf,
   execution receipt and B result;
4. execute the real public bind/Campaign/Verifier/Attestation seam;
5. require the registered rejection code;
6. require the observer to identify the actual changed field.

Digest drift without reaching the rejection seam is a failure.

Review-shaped rows use `evidence_role=mutation_input` and exercise the real
exact-field validator. Add a RED test proving the global-M0 Gate rejects the
same baseline even when every structural field is valid; only a later
`external_review` record may enter `post_suite_i2_review`.

- [ ] **Step 3: Implement typed targets and independent observation**

Add only the five target types in the design:
`GlobalM0ReviewTarget`, `GlobalM0AttestationTarget`,
`Phase1BPreflightTarget`, `GlobalM0TaskObservationTarget` and
`PermanentErrorTransportTarget`. Keep allowlists closed.

Do not yet claim the premature-Phase1B row complete; Task 64 supplies its
real entrypoint.

Unknown builder ID, two-field change, missing/extra `target_task_id`,
catalog/registry disagreement and a valid vector replayed against the wrong
task must fail independently on A and B.

- [ ] **Step 4: Run focused tests and baseline check**

Run both new tests and all existing mutation/evaluator/assurance/observer
tests. Then run the common g9 baseline command.

- [ ] **Step 5: Commit**

Commit message:
`feat(ghb): bind global mutations to typed tasks`.

---

### Task 64: Add atomic Attestation publication and real Phase 1B preflight

**Review findings closed:** C-04 premature-Phase1B seam, C-06.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/attestation_publisher_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/phase1b_authorization_v2.py`
- Create:
  `experiments/generic-harness-benchmark/runner/calibration/attestation_rebuild_review_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_attestation_publisher_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_phase1b_authorization_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_attestation_rebuild_review_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/cli.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutations_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/mutation_campaign_executor.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`

- [ ] **Step 1: Observe RED against the old direct-final writer**

Fault-inject after final-file creation and prove the historical writer can
leave a final path. The new g10 test must require final absence before the
publish commit point and therefore fail.

- [ ] **Step 2: Add the complete publisher fault matrix**

Cover short write, write error, file fsync, fstat, readback, no-replace
publish, temp unlink, directory fsync, final reopen and stdout failure.
Assert:

- pre-commit failure: no final and no temp;
- successful commit: one complete fixed final file;
- post-publish durability failure: complete final retained and
  `commit_state=uncertain`;
- retry never overwrites an existing final.

- [ ] **Step 3: Implement the g10-only atomic publisher**

Use a directory FD, same-directory random internal temp, complete write
loop, fsync/readback, no-replace publication and directory fsync. Preserve
the g9 historical writer behavior; g10 dispatches only to the new publisher.

- [ ] **Step 4: Add the read-only Phase 1B authorization entrypoint**

`check_phase1b_authorization()` validates a passing Stage C second-review
record and a complete immutable Stage D manifest. It never calls a model,
reserves a slot or writes state.

During Stage C:

```text
global_m0=false + no Stage D manifest
  -> phase1b_not_authorized
```

Wire `global-m0-premature-phase1b` to this actual entrypoint and require the
mutation observer to see the rejected call.

Add one positive no-side-effect unit case with a valid Stage C second-review
record and a complete frozen Stage D manifest. It must return authorized
without launching a model, reserving a slot or writing state. This proves the
production seam is not an always-reject stub.

- [ ] **Step 5: Add the prefrozen second-review validator**

Implement the exact `attestation_rebuild_review_v2` contract and CLI input
model before source freeze. Tests pass the seven exact byte inputs from the
design and cover missing/extra field, same reviewer, handoff/review/result/
Attestation drift, non-PASS verdict, findings, bad self-digest and reviewer
statement byte/digest mismatch. `check_phase1b_authorization()` calls this
same validator.

- [ ] **Step 6: Run focused tests and baseline check**

Run the new tests, mutation executor tests, CLI tests through
`test_phase1a_v2.py`, and Verifier tests. Then run the common g9 baseline
command.

- [ ] **Step 7: Commit**

Commit message:
`feat(ghb): atomically publish attestation evidence`.

---

### Task 65: Close the global M0 Gate and g10 result semantics

**Review findings closed:** C-05 integration, M-01, M-02.

**Files:**

- Create:
  `experiments/generic-harness-benchmark/runner/calibration/global_m0_contract.py`
- Create:
  `experiments/generic-harness-benchmark/runner/verifier/global_m0_contract_b.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_review_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_raw_invariants_v2.py`
- Create:
  `experiments/generic-harness-benchmark/tests/test_global_m0_cli_v2.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/generation.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/v2_lane.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/calibration/cli.py`
- Modify:
  `experiments/generic-harness-benchmark/runner/verifier/verifier_b.py`
- Modify successor-staging copies of:
  `experiments/generic-harness-benchmark/schemas/v2/gate-claim-result.schema.json`

- [ ] **Step 1: Add RED exact profile and record tests**

Require exact eight tasks, seventeen components, policy/profile digest,
PASS/no findings and all eight reviewed handoff digests. Reject the bounded
g9 record, relabeling, missing/extra/reordered coverage and replay onto a
different Formal root.

- [ ] **Step 2: Add RED generation-shaped result tests**

g9 retains historical `m0_independent_established=false` bytes. g10 requires:

```text
local_required_gates_passed
global_m0_independent_established
attestation_allowed
phase1b_ready
```

Reject old+new aliases together, old key in g10 and rewritten g9 output.
Update all consumers explicitly: Verifier B, `v2_lane`, CLI/report,
Gate policy and both result validators.

- [ ] **Step 3: Add RED raw-fact invariant tests**

For g10, independently prove:

1. valid Outcome + partial/unavailable trajectory remains primary;
2. replacement cannot remove a Candidate-caused/required Outcome;
3. Candidate timeout, crash, resource, malformed output and
   Candidate-induced protocol failure cannot become infra-invalid.

Mutate Producer labels while raw termination facts stay fixed. B must reject.

- [ ] **Step 4: Implement A/B global Gate independently**

Both sides consume declarative profile data but own their validation code.
Formal Verifier B main-loop dispatch must cover all eight task projectors,
all 63 rows, all 95 vectors and the raw invariants before setting global M0.

The pre-I2 result remains:

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
```

- [ ] **Step 5: Add narrow CLI commands**

Register:

```text
build-stage-c-handoff-v2
verify-global-m0-v2
validate-attestation-rebuild-review-v2
```

`verify-global-m0-v2` consumes only the exact handoff archive, Review Record
and an empty Attestation output directory. It safely materializes the
content-addressed logical roots, reconstructs source offline and never
mutates Formal inputs.

`validate-attestation-rebuild-review-v2` consumes the seven exact byte inputs
specified in the design and emits a canonical decision; it does not infer or
locate files by directory convention.

- [ ] **Step 6: Run focused tests and baseline check**

Run the three new tests plus generation, lane, schema, CLI, outcome
projection and Verifier tests. Then run the common g9 baseline command.

- [ ] **Step 7: Commit**

Commit message:
`feat(ghb): close global m0 verification gate`.

---

### Task 66: Run the prefreeze gate and isolated implementation rereview

**Review findings closed:** all pre-review items at implementation-plan level.

**Files:**

- Create:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/migration.patch`
- Create:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/migration-manifest.json`
- Create:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/target-run-evidence.json`
- Create:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/prefreeze-report.md`
- Create after review:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/implementation-review.md`
- Modify:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/ledger.md`
- Modify root status files only after a reviewer verdict.

- [ ] **Step 1: Run the combined prefreeze matrix**

Run all new Stage C tests plus existing Authority, Broker, Sandbox, Evidence,
Crosswalk, Mutation, Evaluator, Verifier, Source/Runtime binding and
generation tests. Require:

- successor staging goes through the real production path;
- all four new B task projectors are reached by Formal main-loop tests;
- thirteen new mutations reach exact rejection seams;
- old fifty mutation task mappings remain exact;
- the complete canonical g10 capacity envelope is no larger than 1418 root
  entries under the g10 1536/536870912/4194304 limits; its exact all-clean
  eligible entry-ID set is independently compiled and bound, while the
  unchanged g9 baseline set and 985/1024 capacity envelope remain unchanged;
- the public Verifier B Closure path—not only a Producer/helper path—accepts
  those two exact roots and rejects swapped limits, 1537 entries and
  cross-generation semantic caps;
- maximum conforming `raw_case_facts` publishes, seals and replays after
  cleanup at exactly 1633805 canonical bytes, while each one-byte narrower
  raw-channel/workspace/entry overflow, unsafe-object, invalid-UTF-8 and
  unstable-source branch selects
  the exact no-partial-content failure union and becomes a Candidate negative
  Outcome;
- outer Sandbox/RPC-cap failures publish only the process/Crosswalk
  Candidate-negative path, never a raw artifact or replacement, and make the
  Campaign M0-ineligible;
- real `v2_lane` execution publishes exactly one non-leaf
  `raw-case-facts-v1` before seal/cleanup, and every Closure, manifest,
  handoff and Verifier consumer rejects a missing, duplicate or mistyped
  representation;
- g9 bounded record cannot establish global M0 or publish Attestation;
- Phase 1B preflight rejects;
- all g9 baseline bytes remain unchanged.

- [ ] **Step 2: Materialize and verify the exact migration object**

Create a temporary detached checkout from the current full 40-character
commit. Materialize the complete g10 target tree there and generate:

```text
migration.patch
migration-manifest.json
base_benchmark_tree_digest
target_benchmark_tree_digest
changed_paths[path,old_git_mode,old_blob_id,new_git_mode,new_blob_id]
patch_digest
```

The patch includes the exact governance revocation registry, generation
profiles/constants, Authority JSON/YAML, all affected schemas and tests.
In the active g9 checkout, run the activation tests and record the intended
RED. In the detached target checkout, run the complete regression, real
`phase1a-v2`, Verifier B, `167/63/95`, eight raw replays and the 95-vector
matrix. Persist exact commands, RCs and output digests in
`target-run-evidence.json`.

- [ ] **Step 3: Run static independence checks**

Assert B modules do not import A task projections, A mutation observers or A
Gate implementations. Assert no task/category label reaches Candidate-visible
input.

- [ ] **Step 4: Dispatch the same-scope isolated reviewer**

The reviewer receives the revised design, plan, both BLOCK reviews, commits
57–65, the exact full 40-character prefreeze commit, migration patch/manifest,
target checkout tree digest and target-run evidence. It must explicitly close
or retain every C/H/M and F-01–F-08 finding and inspect real main-loop wiring,
not helper existence.

- [ ] **Step 5: Apply verdict**

- `BLOCK`: add a RED regression for each valid finding, fix before freeze,
  rerun Steps 1–3.
- `PASS`: record the exact benchmark subtree digest and prefreeze commit.

After PASS, the only permitted benchmark-source delta is the exact migration
patch and target tree digest reviewed in this task. Any other delta
invalidates the prefreeze result. After Task67 commits that exact patch, no
benchmark source may change.

- [ ] **Step 6: Commit only evidence/state**

Commit message:
`docs(ghb): close g10 prefreeze review`.

---

### Task 67: Atomically migrate tracked Authority from g9 to g10

**Files:**

- Apply without editing:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/migration.patch`
- Verify:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/migration-manifest.json`

The frozen patch already contains every tracked path, including
`experiments/generic-harness-benchmark/calibration/governance/generation-revocations.json`,
Authority data, generation profiles/constants, schemas and tests. This task
does not create or modify tests and does not invent a missing path.

- [ ] **Step 1: Verify clean preconditions**

Require:

- Task66 PASS and frozen benchmark digest;
- common g9 baseline RC=0;
- no uncommitted benchmark change;
- current benchmark tree digest equals the frozen base digest;
- the migration patch/manifest and target-run evidence equal the bytes
  reviewed in Task 66;
- no post-review source drift.

- [ ] **Step 2: Apply one mechanical Authority migration**

Apply the frozen patch mechanically after validating every old blob/mode.
Do not modify it, add a hunk, generate a test or fill a missing constant.
Require the resulting benchmark tree digest to equal the frozen target digest
before any commit.

- [ ] **Step 3: Run the migration matrix**

Require:

- only g10 active;
- g9 bounded record still validates historically but fails global M0;
- mixed generation, stale g9 and unknown g11 fail;
- all tracked g10 bytes equal reviewed staging bytes;
- all changed path blobs/modes equal the migration manifest;
- exact 167/63/95 cardinality compiles;
- model calls remain zero;
- common g9 artifact baseline remains unchanged.

- [ ] **Step 4: Commit atomically**

Commit the exact patch result only. Commit message:
`fix(ghb): migrate global m0 suite to g10`.

Record the implementation commit. From this point, any benchmark-source
change aborts Stage C.

---

### Task 68: Run fresh g10 zero-model evidence and build the handoff

**Files:** ignored `.agent-state` roots plus a tracked closeout report only
after successful verification.

- [ ] **Step 1: Run the full benchmark regression**

```bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_*.py' -v
```

Require RC=0. A failure after freeze aborts Stage C; do not patch g10.

- [ ] **Step 2: Build a fresh Runtime Bundle and Campaign roots**

Use empty g10 state/report/runtime/evidence directories. Run the production
`phase1a-v2` command. Require:

```text
167 slots
40 generated
32 Critical adversarial
32 global-M0 adversarial
63 mutation
95 mutation vectors
0 model calls
0 unmapped completed runs
```

- [ ] **Step 3: Run independent Verifier B**

Run `verify-phase1a-v2` read-only. Campaign, Verifier and report canonical
pre-I2 result bytes must be identical and remain:

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
```

- [ ] **Step 4: Build authoritative Evidence and deterministic handoff**

Build the four-purpose Evidence Manifest, source Git bundle, source manifest
and the exact Stage C archive. Repack in a second empty directory and require
byte equality. Clone the Git bundle offline and require exact implementation
commit/blob identity.

- [ ] **Step 5: Verify immutability and record local closeout**

Recheck g9 baseline, g10 implementation commit, all Formal roots and handoff
before/after. Commit only documentation/evidence references outside the
benchmark subtree.

Commit message:
`docs(workflow): close g10 zero model evidence`.

---

### Task 69: Obtain the all-eight-task global M0 Review Record

**Files:**

- Create after PASS:
  `docs/evidence/20260731-ghb-g10-global-m0-review.md`
- Create after PASS:
  `docs/evidence/20260731-ghb-g10-global-m0-review-record.json`
- Modify root status files after verdict.

- [ ] **Step 1: Send the exact deterministic handoff to a fresh isolated reviewer**

The reviewer must:

- safely unpack and byte-identically repack;
- reconstruct source solely from the Git bundle;
- verify all reviewed digest bindings;
- rerun Formal Verifier B;
- independently test all eight task contracts from raw facts;
- recompute all 95 mutation rejection results;
- execute fresh attacks for all thirteen new rows and representative old
  families;
- verify A/B independence and raw inclusion/replacement semantics;
- prove Attestation and Phase 1B remain impossible without the record.

- [ ] **Step 2: Apply verdict mechanically**

`FAIL` or `INCONCLUSIVE` leaves global M0 false, prohibits Attestation and
stops Stage C. Because g10 is frozen, a benchmark-source finding cannot be
fixed in-place.

Only PASS with no unresolved Critical/High finding may produce the canonical
Review Record.

- [ ] **Step 3: Validate exact bindings twice**

Producer generation validation and Verifier B must independently validate
the record against the same handoff archive/manifest, source bundle,
Generation Index, Formal Closure, pre-I2 result, report and Evidence
Manifest.

- [ ] **Step 4: Track immutable review bytes**

Commit the exact report/record and root status. Do not issue the Attestation
in this task.

Commit message:
`docs(workflow): record g10 global m0 review`.

---

### Task 70: Issue the Attestation and close the second independent rebuild

**Files:**

- Create:
  `docs/evidence/20260731-ghb-g10-m0-attestation.json`
- Create:
  `docs/evidence/20260731-ghb-g10-m0-result.json`
- Create:
  `docs/evidence/20260731-ghb-g10-attestation-rebuild-review.md`
- Create:
  `docs/evidence/20260731-ghb-g10-attestation-rebuild-review.json`
- Modify root status files.

- [ ] **Step 1: Issue into a new empty external sink**

Run:

```text
verify-global-m0-v2
  --handoff-archive <held-handoff-archive>
  --review-record <global-review-record>
  --attestation-output-directory <empty-sink>
```

Require:

```text
global_m0_independent_established=true
attestation_allowed=true
phase1b_ready=false
```

Reopen and verify the fixed Attestation bytes. No temp/uncertain state is
allowed.

- [ ] **Step 2: Dispatch a second fresh isolated reviewer**

The second reviewer receives the unchanged handoff archive, first Review Record,
first result and first Attestation. It reruns the command into a different
empty sink and requires byte-identical result and Attestation.

- [ ] **Step 3: Produce and validate the canonical closure record**

Run the already frozen `validate-attestation-rebuild-review-v2` command with
the handoff archive, Review Record, first result/Attestation, rebuild
result/Attestation and reviewer independence statement bytes. Require exact
schema, unequal non-empty reviewer identities, equal result/Attestation
digests, exact handoff/review bindings, PASS, matching statement digest and
no unresolved finding. Task 70 must not add validator code or tests.

- [ ] **Step 4: Run final Stage C verification**

Run:

- focused global-M0/Attestation/second-review tests;
- source self-check;
- `git diff --check`;
- g9 baseline;
- g10 Formal/result/handoff read-only rebuild;
- Phase 1B authorization negative test.

All fresh commands must return RC=0.

- [ ] **Step 5: Track bounded evidence and close Stage C**

State explicitly: local-unsigned M0 for the frozen g10 suite only; no M1/M2,
production certification or organization trust root. Commit the exact
Attestation, result, rebuild record/report and root status.

Commit message:
`docs(workflow): establish local g10 m0`.

The sole next action becomes Stage D design/SAP freeze. Running a model still
requires a separate reviewed Stage D plan.

---

## Finding-to-task closure matrix

| Finding | Required closure task |
|---|---|
| C-01 real successor Authority path | 57 |
| C-02 K-O03 multi-exchange protocol | 59, 61 |
| C-03 four-task Formal B raw replay | 60, 61, 62, 65 |
| C-04 complete mutation seams / real Phase1B preflight | 63, 64 |
| C-05 Review binds actual Formal/Evidence/handoff | 58, 65 |
| C-06 atomic Attestation commit | 64 |
| H-01 g9 baseline before writes | 57, every task through 68 |
| H-02 source-complete deterministic handoff | 58, 68 |
| H-03 machine-verifiable second review | 64, 65, 70 |
| H-04 K-C01 exact workspace | 62 |
| H-05 `target_task_id` all consumers | 63 |
| M-01 generation-shaped result migration | 65, 67 |
| M-02 fresh raw inclusion/replacement/failure tests | 65 |
| T-01 exact per-outcome Formal artifact set and Authority-bound Run instances | 57, 60, 65 |
| T-02 Broker candidate-result availability union | 60, 65 |

## Completion audit

Stage C is complete only when current evidence proves:

- g9 artifacts are byte-identical to the pre-implementation baseline;
- g10 is the only active generation;
- all eight tasks are rebuilt independently from raw facts in Formal
  Verifier B;
- K-O03 uses Host-observed 1–3 Broker exchanges;
- K-C01 uses exact Host workspace inventory;
- the Campaign has exactly 167 slots, 63 mutation rows and 95 vectors;
- the generation-bound Formal capacity envelope is at most 1418 entries
  under the frozen g10 limits, the exact eligible root set is profile-bound,
  and historical g9 preserves its baseline set and 985/1024 envelope;
- Producer A and Verifier B independently reconstruct the same exact
  per-outcome root entry-ID set; real RPC/Broker outer failures and clean
  capture failures validate structurally but remain M0-ineligible, while
  mutation Slot misclassification, a missing source/replacement instance,
  whole-Run equal-count renaming, entry substitution and every scalar
  envelope-minus-N approximation fail;
- an eligible Campaign's 64 Sandbox-clean I1 adversarial runs each persist
  bounded `raw_case_facts` (complete or an exact narrower-raw-limit failure)
  that Verifier B replays after cleanup; an outer Sandbox/RPC failure instead
  follows the process/Crosswalk Candidate-negative path, reduces the actual
  ledger, forbids replacement and makes global M0 ineligible;
- both independent Formal Closure implementations consume generation limits
  from their own profile parser and the public B path proves
  g9 baseline under 985/1024, g10 eligible set under <=1418/1536 and all
  cross-generation limit swaps fail;
- the raw-fact maximum witness is exactly 1633805 canonical bytes, and its
  complete/failure union, precedence, content prohibitions, outer identity
  and execute→publish→seal→cleanup→verify lifecycle are mechanically tested;
- Broker candidate-result capture distinguishes available, missing, unsafe
  and unstable without dereferencing an unsafe path or inventing byte
  counts/digests; stable missing binds a complete normal Workspace Snapshot,
  while unsafe/unstable bind the exact failure leaf, and every incompatible
  join reaches its registered rejection path;
- all mutation rows bind an exact task and reach the registered rejection;
- full regression, Campaign and Verifier B rebuild are fresh and passing;
- source-complete handoff repacks byte-identically and works offline;
- the first reviewer returns bound all-eight PASS with no Critical/High
  finding;
- the Attestation is atomically issued once;
- a different reviewer rebuilds byte-identical result and Attestation and
  emits a validating canonical closure record;
- `global_m0_independent_established=true`;
- `phase1b_ready=false`;
- no model call, starter-pack change, business-project change or production
  action occurred.

Only then may a separate Stage D design and Statistical Analysis Plan be
written and independently reviewed.
