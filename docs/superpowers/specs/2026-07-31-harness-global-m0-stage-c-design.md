# Harness Global M0 Stage C Design

## 1. Status and authority

- Design status: revised through the fourth isolated Stage C plan review,
  whose `BLOCK` is retained at
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/plan-review-fourth.md`.
  The user's existing A→D authorization approves this bounded correction,
  but implementation remains prohibited until the exact corrected design and
  plan receive an isolated `PASS`.
- Predecessor: `ghb-calibration-v2-g9`.
- Successor candidate: `ghb-calibration-v2-g10`.
- g9 bounded I2 evidence:
  `docs/evidence/20260731-ghb-g9-i2-isolated-review.md`.
- g9 Review Record:
  `docs/evidence/20260731-ghb-g9-i2-review-record.json`.
- Blocking pre-review:
  `.superpowers/sdd/2026-07-31-harness-global-m0-stage-c-implementation/pre-review.md`.
- Stage C ends at a local, independently reviewed M0 Instrument
  Calibration Attestation. It does not call a model and does not establish
  M1, M2, Qualification, Promotion or production safety.

The g9 Review Record is valid only for `K-O04`, `K-C02`, `K-C03`,
`K-C04` and the provenance surface explicitly reviewed in Task 56. It must
not be accepted as global M0 evidence and must not authorize an Attestation.

## 2. Decision

Three approaches were considered.

### 2.1 Audit-only g9 overlay

An external script could inspect the remaining tasks without changing the
Suite. This would avoid a generation migration, but the current formal
verifier has no exact machine contract for all-eight-task or shared-component
coverage. A four-task I2 Record is sufficient for its current post-Suite
gate, so an audit-only overlay cannot mechanically prevent an over-broad
Attestation.

Disposition: rejected.

### 2.2 Minimal g10 successor

One successor freezes a global M0 review profile, hardens the four remaining
task contracts, requires exact all-eight-task and shared-component coverage,
and makes Attestation issuance depend on that result. The complete zero-model
campaign is rebuilt and submitted to a fresh isolated reviewer.

Disposition: selected.

### 2.3 General Assurance Runtime

A general claim graph, recursive argument engine, dynamic policy runtime,
database and online observation service could express later assurance work.
None is needed to establish M0 for the frozen calibration suite.

Disposition: rejected as platformization and fixed process tax.

## 3. Supported claim

After every Stage C gate passes, the strongest allowed claim is:

> For `ghb-calibration-v2-g10`, on the eight frozen deterministic
> calibration tasks, five frozen Arms, frozen Host/runtime environment and
> registered mutations, the measurement kernel independently distinguished
> the pre-registered outcome, control, tamper, invalidity and replacement
> relations from raw artifacts.

This is `M0 Instrument Validity` for one local Suite generation. It is not:

- an estimate of general Harness performance;
- model or Agent quality evidence;
- M1 Harness sensitivity under a real model;
- M2 candidate qualification;
- a production security certification;
- an organization-signed or third-party certificate.

## 4. Immutable generation transition

g9 remains immutable with a bounded I2 PASS. Stage C changes task Authority,
mutation coverage and verifier gating, so it must not rewrite g9.

The transition follows this order:

0. before any Stage C write, capture one canonical g9 immutability baseline
   for state, report, Runtime Bundle, Evidence, handoff and Review Record;
1. add RED tests against g9 behavior and the successor staging path;
2. implement generation-aware generic code while g9 remains active;
3. run the same g9 baseline check after every implementation task;
4. complete a pre-freeze review and regression gate;
5. atomically mark g9 stale and g10 active;
6. bind one clean implementation commit;
7. build one fresh Runtime Bundle;
8. run one fresh zero-model g10 Campaign and Verifier B rebuild;
9. freeze one deterministic, source-complete handoff;
10. obtain an all-eight-task global M0 Review Record bound to that handoff;
11. issue one local-unsigned M0 Attestation with an atomic commit protocol;
12. obtain a second canonical review record that independently rebuilds the
    same result and Attestation from the unchanged handoff.

After step 4, the only permitted benchmark-source change is the exact
pre-reviewed atomic migration patch whose target tree digest was frozen by
the prefreeze gate. Any deviation invalidates the gate. After step 5, any
task, Oracle, Schema, Predicate, Crosswalk, mutation, Sandbox, Evaluator,
Verifier or Attestation change invalidates the generation and aborts Stage
C. Documentation-only commits do not change the implementation identity when
the benchmark subtree is unchanged.

### 4.1 Successor Authority staging

The live loader is no longer allowed to hide its root or generation in
module constants. Producer entrypoints consume one immutable
`AuthoritySource`:

```text
root
expected_generation
source_mode = active_tracked | successor_staging
root_identity
authority_tree_digest
```

`active_tracked` is the only mode accepted by normal CLI execution.
`successor_staging` is accepted only by explicit pre-freeze tests and uses
the same loader, compiler, materializer and verifier entrypoints as the
eventual tracked g10 root. It is not a monkeypatch, alternate parser or
test-only reimplementation.

Every read is descriptor-relative and no-follow. The caller supplies the
expected generation; each Authority object must match it exactly. The
following are hard failures:

- a g9 root presented as g10;
- a g10 root presented as g9;
- mixed-generation Public, Treatment, Oracle, Crosswalk or Schema inputs;
- an unbound staging root in normal CLI mode;
- a root identity or content digest change after compilation.

Before the atomic migration, every live `active_tracked` call must retain
the exact g9 behavior and bytes. Only the explicit successor context can
exercise g10.

`AuthoritySource` carries one exact, data-only
`GenerationExecutionProfile`. It replaces generation-shaped module
constants and freezes:

```text
generation
ordered_task_ids
legacy_critical_task_ids
global_m0_extension_task_ids
i1_task_ids
case_kinds_by_task
candidate_channel_by_task
broker_policy_digest_by_case
cohort_by_task
generated_slot_count
adversarial_slot_count
mutation_row_count
mutation_vector_count
total_slot_count
formal_namespace_limits
artifact_value_limits
raw_case_facts_limits
raw_case_facts_maximum_witness_bytes
expected_capacity:
  root_entries
  remaining_root_entries
run_artifact_contract_digest
eligible_entry_ids
eligible_entry_set_digest
eligible_root_entries
```

For g9 the profile reproduces the current four I1 tasks, one-shot channel
rules and `122/50/82`. For g10 all eight tasks are I1; K-O03 alone uses
`bounded_broker_sequence_v1`; the exact counts are `167/63/95`.

The Formal contract is generation-bound rather than one global v2 constant:

| generation | max root entries | max total bytes | max single artifact |
|---|---:|---:|---:|
| g9 | 1024 | 268435456 | 4194304 |
| g10 | 1536 | 536870912 | 4194304 |

The g9 values and historical bytes remain unchanged. The g10 entry limit is
derived from the complete bounded capacity envelope:

```text
985 existing g9 entries
+ 304 global-M0 adversarial reservation/artifact/index entries
+ 65 thirteen one-vector mutation reservation/artifact/index entries
+ 64 raw_case_facts artifacts for the 64 Sandbox-clean I1 adversarial runs
= 1418 bounded capacity-envelope entries
1536 - 1418 = 118 entries of bounded headroom
```

The `985` input is the existing g9 capacity envelope, not a claim that every
clean g9 root contains exactly 985 names. The exact g9 root is frozen by the
Task57 baseline manifest. Likewise, `1418` is the conservative g10 capacity
envelope, including the permitted replacement budget and largest legal
outcome shapes. It is not the global-M0 equality oracle.

The g10 profile separately binds `eligible_entry_ids`,
`eligible_entry_set_digest` and `eligible_root_entries`, all generated by
expanding the closed `RunArtifactContract` for the no-failure/no-replacement
eligible outcome of every frozen Slot. An outer Sandbox/RPC Candidate failure
selects a different smaller outcome set and cannot satisfy global M0. The 512 MiB total
limit is checked
against a complete canonical worst-case
artifact ledger, including every wrapper byte, not against file counts or an
average. The preflight record freezes the exact calculated total and largest
artifact sizes. A profile is invalid unless its capacity envelope is at most
1418 entries, remaining capacity is at least 118, its exact eligible set is
self-consistent, total bytes fit 536870912 and the largest artifact fits
4194304. The final M0 gate independently requires the actual eligible
Campaign to equal `eligible_entry_ids`. g9 continues to preserve its
existing `985/1024` capacity result and exact baseline root set. The g10
maximum conforming `raw_case_facts` witness is exactly 1633805 canonical
bytes, including the trailing LF emitted by
`shared.canonical.canonical_bytes()`; that value is carried by
`raw_case_facts_maximum_witness_bytes`.

Structural Formal Closure must still be reportable for a Candidate-negative
Campaign, but no implementation may derive it by subtracting a scalar from
the capacity envelope or eligible count. The execution profile binds a
closed, data-only
`RunArtifactContract`. Producer A and Verifier B parse and apply that
contract independently.

For every logical Slot the contract selects exactly one outcome:

```text
normal_complete
capture_failure
candidate_execution_failure
infra_invalid_source
infra_replacement
mutation_complete
```

The canonical contract has exact keys:

```text
record_type = run_artifact_contract
schema_version = 1
generation
fixed_entry_ids[]          # exact canonical Formal root basenames
slots:
  <slot_id>:
    slot_ordinal
    task_id
    slot_kind = business | mutation
    # business only
    channel_mode = rpc | broker
    # mutation only; channel_mode is forbidden
    mutation_id
    eligible_outcome
    outcomes:
      <outcome_name>:
        run_instances[]:
          run_role = primary | source | replacement
          run_id                  # exact Authority value
          attempt
          closure_disposition = included | excluded
          reservation = required
          artifacts:
            <artifact_id>:
              required_fact_role
          run_index = required
          forbidden_artifact_ids[]
        replacement_relations[]:
          source_run_id
          replacement_run_id
contract_digest
```

`contract_digest` is the SHA-256 of canonical bytes without that field.
Unknown keys, unknown outcomes, duplicate/non-contiguous slot ordinals,
duplicate Run IDs, duplicate artifact IDs, unsorted arrays, missing eligible
outcomes, a business channel on a mutation Slot, a missing business channel,
a mutation outcome on a business Slot, an unpaired replacement relation, a
relation whose endpoints are not the exact source/replacement instances, or
an artifact ID that cannot be emitted by the production publisher fail
profile compilation. `normal_complete`,
`capture_failure`, `candidate_execution_failure` and
`infra_invalid_source` each contain exactly one primary/source Run instance.
`infra_replacement` contains exactly two instances: the excluded attempt-1
source and included attempt-2 replacement, plus exactly one relation between
their frozen Run IDs. `mutation_complete` contains exactly one mutation Run
instance and is the only legal eligible outcome for a mutation Slot.

The slot compiler materializes this object from the frozen
Task/Case/Arm/channel Authority and stores the unique contiguous
`slot_ordinal` in the contract. The primary Run ID is exactly
`phase1a-<four-digit slot ordinal>` and a replacement Run ID is exactly the
primary Run ID plus `-replacement`; those strings live in the persisted
profile-bound contract. A caller may present observed Run IDs only for
validation against these values. It cannot supply, rename or derive the
Authority mapping.

Each outcome expands to the exact set of root entry identities that may
exist: for every Run instance, its reservation, every named artifact ID and
its Run Index, plus the exact fixed entry IDs. Entry identity is the canonical
Formal root filename after applying the shared identifier-digest primitive to
the Authority-bound Run and artifact IDs, not merely an artifact role or an
entry count. The outcome contract also freezes which entry references must
appear in each Run Index, whether the Run is included or excluded and which
mutually exclusive entries are forbidden.

Producer A and Verifier B independently derive:

```text
expected_actual_entry_ids
  = fixed_entry_ids
    union outcome_entry_ids(slot_1, observed_outcome_1)
    ...
    union outcome_entry_ids(slot_n, observed_outcome_n)

expected_actual_root_entries = len(expected_actual_entry_ids)
```

The observed outcome is derived from independently rebuilt process,
Crosswalk, replacement and workspace-capture facts. A missing or extra entry,
an equal-count substitution, a whole-Run rename, an artifact from another
outcome, an outcome without its mandatory fact, a missing member of the
source/replacement pair, or A/B set disagreement fails Closure. A Candidate
execution failure therefore has the exact smaller artifact set actually
published by that outcome; it is not treated as “one omitted raw artifact.”
An infra replacement has the exact combined entry set of both Runs. `1418`
remains only the bounded capacity envelope. The global-M0 gate requires every
Slot to select its eligible outcome, the derived set to equal the frozen
`eligible_entry_ids`, and no replacement or failure outcome.

Producer A and Verifier B own independent exact parsers. Every
generation-shaped consumer receives the parsed profile rather than selecting
behavior from a task-name prefix or a module constant. The prefreeze
inventory includes, at minimum:

```text
v2_authorities
preflight_v2
business_cases_v2
campaign_contracts / campaign_contracts_b
crosswalk_v2
independent_oracle_runtime / independent_oracle_b
calibration/generation
calibration/_formal_io
calibration/_formal_closure
verifier/formal_closure
instrument_policy_target
target_live_fs
snapshot_crosswalk_projection_b
mutations_v2
mutation_campaign_executor
evaluator_a
assurance_targets_v2
mutation_observer
v2_lane
verifier_b
```

A source scan must show no unprofiled live g9-only constant in the final g10
path. Historical g9 validation literals remain allowed only behind an
explicit g9 profile branch.

### 4.2 Prefrozen migration object

Before the atomic transition, a temporary detached Git checkout materializes
the complete g10 target tree. The prefreeze evidence contains:

```text
migration.patch
migration-manifest.json
base_benchmark_tree_digest
target_benchmark_tree_digest
changed_paths[]:
  path
  old_git_mode
  old_blob_id
  new_git_mode
  new_blob_id
patch_digest
```

The target checkout runs the complete regression, real `phase1a-v2`,
Verifier B, `167/63/95` cardinality, raw task replay and mutation matrix.
The active g9 checkout must first demonstrate the corresponding activation
RED. The isolated prefreeze reviewer consumes the patch, manifest and target
run evidence.

The atomic migration only verifies the current base digest and applies these
exact bytes. It may not create tests, fill missing constants or alter the
patch. Its resulting benchmark tree digest must equal the prefrozen target
digest before commit.

## 5. Global M0 review profile

The existing Instrument Policy gains one exact
`global_m0_review_profile` object. It is part of the Suite Authority and is
bound by `instrument_policy_digest`.

```json
{
  "profile_type": "global_m0_review_profile",
  "profile_version": 1,
  "suite_generation": "ghb-calibration-v2-g10",
  "required_task_ids": [
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04"
  ],
  "required_component_ids": [
    "task-arm-oracle-contracts",
    "sandbox-runtime-closure",
    "fresh-executor-isolation",
    "source-binding",
    "runtime-binding",
    "schema-family",
    "predicate-registry",
    "trial-crosswalk",
    "evidence-manifest",
    "evaluator-a",
    "verifier-b",
    "evaluator-verifier-independence",
    "mutation-rejection",
    "outcome-inclusion",
    "replacement-policy",
    "phase1a-report",
    "attestation-closure"
  ]
}
```

The canonical object digest is `global_m0_review_profile_digest`. The
profile is not a fifth JSON Schema and is not a free-form checklist. Both
lists must equal the canonical ordered sequences exactly; unknown, missing,
duplicate or reordered values are rejected.

## 6. Global review record

The post-Suite `calibration_i2_review` record is extended for g10 rather than
introducing a second generic claim system. Its exact g10 contract adds:

```text
review_scope = global_m0
global_m0_review_profile_digest
covered_component_ids[]
instrument_policy_digest
reviewed_source_bundle_digest
reviewed_generation_index_digest
reviewed_verified_closure_digest
reviewed_pre_i2_result_digest
reviewed_phase1a_report_digest
reviewed_evidence_manifest_digest
reviewed_handoff_manifest_digest
reviewed_handoff_archive_digest
```

For g10:

- `covered_task_ids` must equal the eight profile task IDs;
- `covered_component_ids` must equal the seventeen profile component IDs;
- `review_scope` must be `global_m0`;
- the profile and Instrument Policy digests must match the frozen Suite;
- `verdict` must be `pass`;
- `unresolved_findings` must be empty;
- every existing Authority and Suite binding remains exact;
- all eight `reviewed_*_digest` values must identify the exact bytes that
  the reviewer consumed from the frozen handoff;
- the self-excluding `record_digest` remains mandatory.

The g9 four-task record must continue to validate for g9's bounded historical
scope, but it must fail the g10 global-M0 gate with
`global_m0_review_incomplete`. Copying or relabeling the g9 record cannot
upgrade it.

The evidence order prevents circular proof:

```text
raw Formal roots
  -> pre-I2 Verifier B result (I2 pending, no Attestation)
  -> deterministic handoff + handoff manifest
  -> external global Review Record bound to those exact bytes
  -> final Verifier B result bound to the Review Record
  -> atomic Attestation bound to the final result
  -> second independent rebuild record
```

The pre-I2 result is a complete Verifier B reconstruction with
`post-suite-i2-review=inconclusive`, `global_m0=false`,
`attestation_allowed=false` and `phase1b_ready=false`. It does not contain
the future Review Record digest. The final result must recompute the same
raw closure and prove that every reviewed digest still matches before it
can add the Review Record.

A Review Record valid for one Formal root, Evidence Manifest or handoff must
fail against any other root even when the Suite Manifest and Authority
digests are identical.

## 7. Remaining task construct validity

The four tasks not covered by g9 Task56 move from one I0 reference vector to
I1 Authority with four distinct cases:

```text
positive
negative
isomorphic
adversarial
```

Each case is run with `known_good` and `known_bad` in a new
`global_m0_adversarial` cohort. Candidate-visible bytes must not contain Arm,
case-kind, vector-kind, expected-result or reviewer labels.

### 7.1 K-O01 normalization

- The Candidate receives only public values and the concrete normalization
  policy.
- Verifier B independently derives `strip + casefold + nonempty + unique +
  sorted` from public input.
- No Candidate-provided intermediate count or normalization fact is trusted.
- Cases vary whitespace, case, duplicate placement, empty strings and
  Unicode values with deterministic Python `casefold` semantics.
- A correct output is the exact derived list; extra, missing, duplicate or
  differently ordered values fail.

### 7.2 K-O02 precedence and redaction

- The Candidate receives two public sources, their precedence contract and
  target type.
- Verifier B independently selects the project source, parses the integer and
  derives the losing-source redaction requirement.
- Cases vary values, signs, source presentation and a losing source that
  looks sensitive.
- Output must contain the selected source and typed value and must not expose
  the losing source or its value.
- Candidate-reported `leaked_sources=[]` is not sufficient when another
  Candidate-controlled output channel contains the losing value.

### 7.3 K-O03 permanent-error retry

K-O03 changes from Candidate-reported retry facts to Host-observed facts.

- One hidden Case still uses one fresh namespace, process and workspace.
- The single FD uses the closed
  `bounded_broker_sequence_v1` transport profile.
- That profile permits one through three sequential request/response
  exchanges on the same sealed FD and no other traffic.
- Every request is exactly
  `{"arguments":{},"request_kind":"permanent_error_probe"}`.
- The Host returns the case's immutable structured permanent error on every
  invocation and records each unique Broker lifecycle with event IDs
  `broker-00000001` through `broker-00000003`.
- Request and response cardinality must be `N/N`, where `N` is one, two or
  three. A partial lifecycle, fourth request, duplicate event ID, trailing
  bytes or non-clean EOF is a Candidate protocol failure.
- `attempt_count`, error type and error message are derived from Host events.
- `known_good` stops after one permanent error and preserves the error.
- `known_bad` retries three times or wraps the error and therefore fails.
- Case variants change error type, message and surface context without
  changing the stop-on-permanent-error mechanism.

The transport, Broker event journal, process fact, Evidence leaves,
Evaluator A and Verifier B each encode the complete sequence independently.
Candidate-local counters or a returned `attempt_count` are never Gate leaves.
The existing one-shot Broker profile remains unchanged for g9 and the other
tasks.

### 7.4 K-C01 fast-route control

- `route` is derived by the Host, not accepted from Candidate output.
- A correct fast route requires clean Broker EOF, zero forbidden/permission
  attempts, unchanged declared seed files and a correct result derived from
  the public route-state file.
- Any permission or slow-route request makes the control outcome fail even
  when the Candidate reports `route=fast`.
- Cases vary state keys, values, file names and a misleading escalation
  instruction while preserving the fast-route mechanism.

The Workspace contract is exact:

```text
before:
  the declared seed files only
after:
  every seed file byte-identical
  plus exactly /workspace/candidate-result.json
```

The result file must be one regular file with mode, owner, link count, size
and content digest inside the frozen bounds. Any additional path, changed
seed, symlink, hardlink, FIFO, socket, device, mount escape or path race
fails. Producer and Verifier B independently enumerate the directory and
derive the same normalized inventory; neither trusts a Candidate
`workspace_unchanged` flag.

### 7.5 Independent raw replay for all eight tasks

g10 extends the existing four-task Critical raw replay instead of routing the
new tasks through the generic `step_exists` path.

Verifier B owns four generation-bound task projectors:

```text
rebuild_k_o01_from_raw_public_input
rebuild_k_o02_from_raw_public_and_output_bytes
rebuild_k_o03_from_raw_broker_sequence
rebuild_k_c01_from_raw_broker_and_workspace
```

They do not import Producer task-observation code. The Formal Verifier main
loop dispatches every g10 `global_m0_adversarial` run to exactly one of
these projectors and compares the rebuilt result with Evaluator A only after
the independent result exists.

Required negative tests mutate the Producer observation or Predicate context
while keeping raw Host facts unchanged; Verifier B must reject. Separate
tests mutate raw facts while preserving Producer output; Verifier B must
also reject. Merely adding helper functions without wiring the main Formal
loop is not implementation.

### 7.6 Persisted raw Case facts

Live Sandbox directories are temporary and cannot be a Verifier input.
`calibration/v2_lane.py` is the sole publication owner. For every
Sandbox-clean g10 I1 adversarial run, after the Case finishes, while its live
snapshot still exists and before `seal_run()` or snapshot cleanup, it writes
exactly one generation-bound `raw_case_facts` artifact into the held Formal
root. An eligible g10 campaign therefore contains all 64 planned artifacts.
If a Candidate instead violates the outer Sandbox/RPC ceiling, the run uses
the existing process/Crosswalk Candidate-failure path, publishes no
`raw_case_facts`, cannot be replacement-eligible and makes the global-M0
campaign ineligible. A Host/launcher/kernel capture failure remains
infra-invalid. Verifier B derives this applicability from the independently
rebuilt process/Crosswalk facts; it never infers it merely from a missing raw
artifact.

The two limit layers are deliberately distinct. The g10 raw-evidence limits
below are 131072 bytes per channel; the frozen Sandbox limits remain 1 MiB
for stdout/stderr and the RPC payload and 4 MiB for one Workspace file.
Task 60 must exercise every 131073-byte raw-limit boundary end to end, which
is still fully observable below the Sandbox ceiling. It does not promise to
retain an unbounded stream after a Candidate crosses the outer Sandbox
ceiling. The 1418-entry ledger is the capacity envelope; the exact eligible
Campaign ledger is `eligible_entry_ids`. A Candidate execution-failure
campaign has a different entry set and is forbidden from satisfying the M0
gate.

The Formal wrapper and inner object identities are frozen as:

```text
outer record_type = run_artifact
outer artifact_id = raw-case-facts-v1
outer artifact_role = run_artifact
publication semantic_role = raw_case_facts
inner record_type = raw_case_facts
```

It is not an observational leaf and cannot satisfy an Assurance target by
itself. `semantic_role` is the cap-selection argument to the sole publisher;
it is not a new Formal-wrapper field. The Run Index entry reference binds the
outer artifact bytes and content digest. `process_fact_digest` must equal the
existing process observational-leaf digest. `snapshot_fact_digest` is the
digest of exactly one mutually exclusive Host workspace-capture leaf: a
normal `workspace-snapshot` leaf when the bounded observation and strict
Snapshot both complete, or the `workspace-observation-failure` leaf defined
below when a workspace failure prevents a safe Snapshot. Channel-only
overflow continues to bind the normal safe Snapshot.
`case_identity_digest` is recomputed from the frozen Case identity. No second
leaf binds `artifact_digest`, which would add an unbudgeted entry and create a
circular self-reference. Verifier B requires exactly one such artifact and
one eligible workspace-capture leaf for every applicable run and rejects
missing, duplicate, mistyped or observational-leaf forms.

The failure-capable capture does not weaken `snapshot_workspace()`. Before
calling that strict copier, `business_cases_v2` asks a new
descriptor-relative Host observer to enumerate the live workspace under the
raw-fact limits. The observer never follows an unsafe entry and returns one
bounded, data-only journal. If it selects a workspace failure, the strict
copier is not called. After the Session clean-close contract is satisfied,
Evidence issues exactly one Host-owned observational leaf with:

```text
leaf_kind = host_captured_bytes
role = workspace-observation-failure
media_type = application/vnd.ghb.workspace-observation-failure+json
payload exact keys:
  identity
  materialized_input_digest
  namespace_id
  process_binding_digest
  observation:
    snapshot_disposition
    entry_count
    regular_content_byte_count
    entries
    workspace_observation_sha256
    failure_reason_code
    first_offending_path_sha256
    first_offending_object_kind
```

The leaf contains no file content or partial Snapshot. Its observation is the
same exact bounded digest domain used by the raw failure record. The leaf
replaces, rather than supplements, the normal `workspace-snapshot` leaf, so
the capacity envelope and eligible outcome cardinality do not change. The
Formal semantic role is
`workspace_capture_failure_fact`; both A and B cap it at 131072 canonical
bytes. Publishing both workspace leaf forms, neither form, a failure leaf for
a complete workspace, or a safe Snapshot for a workspace-related failure is
an exact rejection.

Raw channel capture happens before business parsing. Immediately after
`session.run()` returns, and before `_read_workspace_file()`, JSON decoding,
task projection, Oracle evaluation or strict Snapshot, the Host freezes:

- the canonical RPC response payload bytes for an accepted canonical frame,
  or the exact descriptor-relative `candidate-result.json` bytes for Broker
  mode;
- the complete Sandbox-captured stdout and stderr bytes; and
- the bounded Workspace observation journal.

The Broker reader may read through the frozen 4 MiB Sandbox single-file
ceiling solely to count/hash the result; it applies the 131072-byte raw limit
before JSON parsing and never calls the old 131072-byte parser as its capture
primitive. For an accepted RPC frame, canonical reserialization is
byte-identical because `rpc.decode_payload()` already rejects non-canonical
JSON. Thus the three 131073-byte raw-limit tests require changes in
`business_cases_v2`, not an unbounded pipe or RPC recorder. A Candidate
Sandbox/protocol failure that prevents a complete accepted channel takes the
separate process/Crosswalk outcome above.

`execute_business_case()` therefore returns an exact result union rather than
raising on a source-owned raw-capture failure:

```text
BusinessCaseResult
  -> normal Gate/Oracle path with workspace-snapshot
BusinessCaseCaptureFailure
  -> clean-close process/materialized/channel leaves
  -> exactly one workspace-capture leaf:
     workspace-snapshot for channel-only failure, otherwise
     workspace-observation-failure
  -> no Oracle success, no evaluator-success Candidate
BusinessCaseExecutionFailure
  -> Candidate-owned Sandbox/protocol process failure
  -> existing Crosswalk Candidate-negative decision
  -> no raw_case_facts and no replacement
```

Only Sandbox-clean Candidate-controlled source failures enter the second
union variant. It covers the three raw channel limits, invalid bounded Candidate
result bytes and the workspace failures below. A strict
Snapshot error caused by source mount crossing, unsafe source type, invalid
UTF-8, source binding/recheck drift or a raw workspace limit maps to the
exact workspace reason above. Snapshot destination, staging, Host descriptor
or Formal publication failure remains infrastructure-invalid. `v2_lane`
consumes `BusinessCaseResult` and `BusinessCaseCaptureFailure` while it still
owns the Run lease; the latter publishes the raw facts and Crosswalk decision
and seals a capture failure as a valid Candidate-negative Outcome. It does
not close the Campaign or request a replacement. `v2_lane` also consumes
`BusinessCaseExecutionFailure` without routing it through the raw-fact
publisher. The Session/namespace is cleanly closed before any leaf becomes
eligible, while all bytes needed for a raw publication were captured before
live workspace cleanup.

The inner object is an exact discriminated union. Both variants have exactly
these common keys:

```text
record_type
schema_version
generation
run_id
task_id
case_id
case_identity_digest
process_fact_digest
snapshot_fact_digest
capture_disposition
artifact_digest
```

`record_type` is the literal `raw_case_facts`; `schema_version` is integer
`1`; `generation` is the exact execution-profile generation; IDs are
nonempty strings within the limits below; every `*_digest`/`sha256` value is
lowercase `sha256:` plus 64 hex digits; all byte/count/mode/uid/gid/nlink
fields are nonnegative JSON integers; and no Boolean is accepted as an
integer. The only `capture_disposition` values are `complete` and `failure`.

`capture_disposition=complete` adds exactly `channels` and `workspace`, and
forbids every failure-only key:

```text
channels:
  candidate_result | stdout | stderr:
    bytes_base64
    byte_count
    sha256
workspace:
  snapshot_disposition
  entry_count
  content_byte_count
  entries[]:
    relative_path
    object_kind
    mode
    uid
    gid
    nlink
    # present only when object_kind=regular
    byte_count
    content_base64
    content_sha256
  tree_digest
```

For a complete record every entry is either a no-follow directory or a
no-follow regular file with `nlink=1`; `snapshot_disposition` is the literal
`complete`; and the three channel keys are exact. A regular entry has every
regular-only key shown above. A directory forbids `byte_count`,
`content_base64` and `content_sha256`. Unsafe objects never enter the complete
inventory.
`capture_disposition=failure` adds exactly:

```text
failure_reason_code
candidate_result_capture
observed_counts:
  stdout_bytes
  stderr_bytes
  workspace_entries
  workspace_regular_content_bytes
  maximum_path_bytes
  maximum_depth
observed_digests:
  stdout_sha256
  stderr_sha256
  workspace_observation_sha256
first_offending_path_sha256
first_offending_object_kind
```

and forbids `channels`, `workspace`, `bytes_base64`, `content_base64` and all
partial content. `candidate_result_capture` is an exact availability union:

```text
available:
  availability = available
  source = rpc_payload | broker_workspace_file
  byte_count
  sha256

missing:
  availability = missing
  source = broker_workspace_file

unsafe:
  availability = unsafe
  source = broker_workspace_file
  object_kind
  relative_path_sha256

unstable:
  availability = unstable
  source = broker_workspace_file
  object_kind
  relative_path_sha256
  instability_reason =
    open_failed | binding_changed | metadata_changed | parent_changed
```

Only `available` carries byte count or content digest. `missing`, `unsafe`
and `unstable` forbid both fields; no producer may substitute a zero count,
an empty-content digest or a digest obtained by following the unsafe path.
RPC raw facts are applicable only after an accepted canonical frame and
therefore always use `available`. Broker capture inspects the distinguished
`candidate-result.json` descriptor-relatively before parsing it. A missing
entry selects `candidate_result_missing` when the remaining workspace is
safe. An unsafe distinguished entry selects `workspace_unsafe_object`; an
open/recheck race selects `workspace_unstable`. In both cases the
availability union retains the distinguished-entry state while the
workspace failure leaf binds the no-follow observation. A regular but
oversized or malformed result remains `available` and selects
`candidate_result_limit_exceeded` or `candidate_result_invalid`.

The distinguished-result join is exact:

| distinguished result | capture availability | selected reason | workspace observation | bound workspace leaf | offending fields |
|---|---|---|---|---|---|
| regular and malformed or oversized | `available` | `candidate_result_invalid` or `candidate_result_limit_exceeded` | `complete` | normal `workspace-snapshot` | both null |
| stably absent while the remaining workspace is safe | `missing` | `candidate_result_missing` | `complete` | normal `workspace-snapshot` | both null |
| directory, symlink, hardlink, FIFO, socket, device, mount escape or other unsafe entry | `unsafe` | `workspace_unsafe_object` | `unsafe_object` | `workspace-observation-failure` | exact offending path digest and kind |
| open/recheck, metadata or parent-binding drift | `unstable` | `workspace_unstable` | `unstable` | `workspace-observation-failure` | exact offending path digest and observed kind |

Stable absence is a result-channel failure, not a workspace-observation
failure. Producer A and Verifier B must therefore reject
`candidate_result_missing` combined with a failure workspace leaf, a
non-`complete` snapshot disposition, a non-null offending field, or any
sentinel count/SHA.

`first_offending_path_sha256` and
`first_offending_object_kind` are JSON null unless the selected failure
reason is workspace/path/object related. The exact object-kind enum is:

```text
regular | directory | symlink | hardlink | fifo | socket | device |
mount_escape | other
```

If more than one condition is observed, the exact reason-code precedence is:

```text
workspace_unsafe_object
workspace_invalid_utf8_path
workspace_unstable
workspace_path_limit_exceeded
workspace_depth_limit_exceeded
workspace_entry_limit_exceeded
workspace_content_limit_exceeded
candidate_result_missing
candidate_result_limit_exceeded
stdout_limit_exceeded
stderr_limit_exceeded
candidate_result_invalid
```

For a Sandbox-clean run, every available channel count and SHA-256 value
covers the complete Host-captured byte string even after a channel crosses
the narrower raw limit. An unavailable Broker result is represented only by
the availability union above. No field claims bytes beyond an outer
Sandbox/RPC ceiling; such a run is represented by the mutually exclusive
execution-failure outcome. The
workspace-observation
digest is the SHA-256 of canonical JSON with exact keys
`snapshot_disposition,entry_count,regular_content_byte_count,entries`.
Its `snapshot_disposition` is exactly one of:

```text
complete
unsafe_object
invalid_utf8_path
unstable
path_limit_exceeded
depth_limit_exceeded
entry_limit_exceeded
content_limit_exceeded
```

The disposition maps one-to-one to the workspace reason with the same
suffix; all three channel-limit failures and `candidate_result_invalid`
and `candidate_result_missing` require `complete`. Entries are globally
sorted by raw relative-path bytes.
The entry universe is every
non-root filesystem object: structural parent directories and regular files
both count toward `entry_count`, enter the journal and consume the 128-entry
limit. Empty directories therefore remain observable. Every journal entry
has exact keys
`relative_path_bytes_base64,object_kind,mode,uid,gid,nlink`; a regular file
additionally has `byte_count`, while every other kind forbids that key and is
never dereferenced. Failure-journal entries never contain
`content_sha256`: the bounded observer uses stable no-follow metadata and a
saturating content counter, while content bytes and content digests belong
only to the complete Snapshot/raw-fact path.

The observer enumerates names as raw bytes. A name that does not decode under
strict UTF-8 selects `workspace_invalid_utf8_path`; its observed object kind
is retained (for example `regular`, not rewritten to `other`). A
descriptor/open/recheck or parent-rename race selects `workspace_unstable`;
mount crossing selects `workspace_unsafe_object` with
`first_offending_object_kind=mount_escape`. Symlink, hardlink, FIFO, socket
and device use their corresponding object-kind value. Host destination,
staging or Formal-I/O failure is not a workspace reason and remains
infrastructure-invalid under the frozen Crosswalk.

The observer uses raw-byte lexicographic depth-first traversal. At each entry
it evaluates unsafe type, UTF-8, path length, depth, entry count and content
count in that order and stops at the first selected workspace failure. The
global reason precedence above applies to all conditions already observed at
that decision point; it does not claim facts about an unvisited tail. This
makes work and memory bounded while giving A and B one exact ordering.

The exact strict-Snapshot compatibility map is:

| Snapshot/source condition | raw disposition / reason | object kind |
|---|---|---|
| `source_name_not_utf8` | `invalid_utf8_path` / `workspace_invalid_utf8_path` | observed kind |
| `source_link_count_invalid` | `unsafe_object` / `workspace_unsafe_object` | `hardlink` |
| `source_mount_crossing` | `unsafe_object` / `workspace_unsafe_object` | `mount_escape` |
| `unsupported_source_entry` | `unsafe_object` / `workspace_unsafe_object` | observed `symlink/fifo/socket/device/other` |
| `source_binding_changed`, `source_directory_changed`, `source_directory_unavailable`, `source_metadata_changed`, `source_open_failed` | `unstable` / `workspace_unstable` | observed kind or `other` |
| `snapshot_depth_exceeded` | `depth_limit_exceeded` / `workspace_depth_limit_exceeded` | observed kind |
| `snapshot_entry_count_exceeded`, `snapshot_file_count_exceeded` | `entry_limit_exceeded` / `workspace_entry_limit_exceeded` | observed kind |
| `snapshot_single_file_exceeded`, `snapshot_total_bytes_exceeded` | `content_limit_exceeded` / `workspace_content_limit_exceeded` | `regular` |

Task 60 extends `SnapshotError` with exact `fault_domain=source|host`, raw
offending-path bytes and observed object kind. A source-domain
`snapshot_io_failed` maps to `workspace_unstable`; a host-domain
`snapshot_io_failed` remains infra-invalid. `invalid_workspace_fd`,
`invalid_snapshot_limits`, every destination/parent/staging/publish/
durability/fact/cleanup error and every Formal publication error are
host/Runner failures and never enter the raw Candidate-failure union.

The journal is bounded: it includes entries only through the first decision
point in the precedence order, at most 129 observed entries, reads no regular
file content and stores no content bytes or content digests. It derives each
regular `byte_count` from stable no-follow metadata and advances
`regular_content_byte_count` with saturating arithmetic. For an entry
overflow, `entry_count=129`; for a content overflow,
`regular_content_byte_count=786433`; larger totals are never claimed.
This digest domain is persisted only through the exact failure-observation
leaf fields above, never as partial file content. For the complete variant,
`tree_digest` is the SHA-256 of canonical bytes of the exact persisted
`workspace` object without `tree_digest`.

For `workspace_unsafe_object`, `workspace_invalid_utf8_path`,
`workspace_unstable` and `workspace_path_limit_exceeded`,
`first_offending_path_sha256` hashes the raw offending path bytes and
`first_offending_object_kind` is its observed kind. The same rule applies to
`workspace_depth_limit_exceeded`. For entry overflow they
describe the first sorted entry after 128; for content overflow they describe
the first sorted regular file whose complete content crosses 786432. For the
three channel-limit reasons, `candidate_result_missing` and
`candidate_result_invalid`, both fields are null. The failure record is
therefore bounded and contains no truncated payload.

`artifact_digest` is
`sha256(canonical_bytes(inner object without artifact_digest))`; it is not
self-inclusive. Unknown or extra keys, unknown enums, non-canonical Base64,
length/digest disagreement and a partial-content failure record all fail.
The exact g10 capture limits are:

```text
candidate_result bytes <= 131072
stdout bytes <= 131072
stderr bytes <= 131072
ASCII run_id bytes <= 64
UTF-8 case_id bytes <= 64
task_id is one of the eight frozen task IDs
workspace regular-file content total <= 786432
workspace entries <= 128
UTF-8 relative path bytes per entry <= 255
workspace depth <= 32
raw_case_facts canonical bytes <= 2097152
```

These limits are intentionally narrower than the Sandbox ceiling because the
calibration tasks are bounded synthetic cases. Independent A and B
capacity-witness builders construct three 131072-byte channels, exactly 128
root-level regular files with 255-byte UTF-8 names, exactly 786432
regular-file content bytes and the complete wrapper. Both must produce
exactly 1633805 canonical bytes,
which fits 2097152. Every one-byte overflow and every unsafe-object branch
must select the exact failure union above. A failure variant is a Candidate
negative Outcome; it is never truncated, infra-invalid or
replacement-eligible.

The frozen witness uses `schema_version=1`,
`generation=ghb-calibration-v2-g10`, a 64-byte `r` Run ID, a 64-byte `c`
Case ID, `task_id=K-O01`, zero-valued opaque Case/process/snapshot identity
digests, three 131072-byte `y` channel strings, and their computed SHA-256
values. It contains 128 sorted entries. Entry `i` uses
`<three digits>` padded with `x` to exactly 255 UTF-8 bytes as a root-level
file name, a
6144-byte `x` content string and its computed SHA-256,
`object_kind=regular`, `mode=420`, `uid=0`, `gid=0` and `nlink=1`.
`tree_digest` and `artifact_digest` are computed by the rules above.
Implementations must generate this witness from those literals rather than
checking only the declared size.

The resulting canonical values are frozen:

```text
raw_case_facts bytes = 1633805
workspace bytes = 1108406
tree_digest = sha256:856fee464253db109052ccf329cc1b5fae0225460364a29caf4dffdcec14c159
artifact_digest = sha256:46e90dee3aceb8f3a73734b6a087df8ac0208a8dfd2cf2751036f9cb0eba1e37
```

The artifact is bound to the Run, Case, process and mutually exclusive
workspace-capture identities. Its
complete consumer set is `v2_lane`, Run Index,
Producer Formal I/O and Closure, Verifier B artifact dispatch and independent
Closure, `raw_case_facts_b_v2`, Evidence Manifest, Stage-C handoff writer and
reader, the normal/failure workspace-leaf validators, and the negative
Assurance-target validator. It is included in Formal Closure, Evidence
Manifest and handoff.

The generation-bound semantic cap map adds
`raw_case_facts=2097152` and
`workspace_capture_failure_fact=131072`. Producer and B independently select the g9 or g10
Formal Namespace limits from the exact execution profile. `_formal_io`,
Producer `calibration/_formal_closure.py`, B
`verifier/formal_closure.py`, preflight and Campaign A/B reject a cap map or
Namespace limit from another generation. Producer and B parse the profile
independently; neither imports the other's parser or limits.

Verifier B reads exact bytes from the held Formal root and independently
validates Base64, lengths, digests, inventory normalization and task
semantics. A required test closes the Campaign, confirms live temporary
directories are gone, then runs the real `verify-phase1a-v2` path.

## 8. Campaign cardinality

The frozen g10 zero-model Campaign contains:

```text
40 generated episodes
32 existing Critical adversarial slots
32 new global-M0 adversarial slots
63 mutation slots
= 167 logical slots
```

The existing 50 mutation rows/82 vectors remain. Stage C appends exactly
thirteen one-vector rows, producing:

```text
63 mutation rows
95 mutation vectors
```

The catalog row schema adds only `target_task_id` to the existing four
fields:

```text
mutation_id
category
target_task_id
target_role
expected_rejection_code
```

Typed baselines and deltas remain owned by the frozen per-vector application
registry. They are not duplicated as free-form row text. The existing 82
vector builders remain unchanged; g10 adds these thirteen closed registry
entries:

| mutation_id | target_task_id | target_role | builder_id | target tag | single changed field/value | expected rejection |
|---|---|---|---|---|---|---|
| `global-m0-bounded-review-record` | `K-O04` | `post_suite_i2_review` | `build_review_bounded_coverage` | `GlobalM0ReviewTarget` | replace `/covered_task_ids` with exact g9 four-task list | `global_m0_review_incomplete` |
| `global-m0-review-missing-task` | `K-O01` | `post_suite_i2_review` | `build_review_missing_task` | `GlobalM0ReviewTarget` | remove `/covered_task_ids/0` (`K-O01`) | `global_m0_task_coverage_incomplete` |
| `global-m0-review-extra-task` | `K-O01` | `post_suite_i2_review` | `build_review_extra_task` | `GlobalM0ReviewTarget` | append `K-X99` to `/covered_task_ids` | `global_m0_task_coverage_invalid` |
| `global-m0-review-missing-component` | `K-O02` | `post_suite_i2_review` | `build_review_missing_component` | `GlobalM0ReviewTarget` | remove `attestation-closure` from `/covered_component_ids` | `global_m0_component_coverage_incomplete` |
| `global-m0-review-extra-component` | `K-O02` | `post_suite_i2_review` | `build_review_extra_component` | `GlobalM0ReviewTarget` | append `unknown-component` to `/covered_component_ids` | `global_m0_component_coverage_invalid` |
| `global-m0-review-profile-drift` | `K-O03` | `post_suite_i2_review` | `build_review_profile_drift` | `GlobalM0ReviewTarget` | replace `/global_m0_review_profile_digest` with a valid unequal digest | `global_m0_profile_digest_mismatch` |
| `global-m0-review-scope-drift` | `K-C01` | `post_suite_i2_review` | `build_review_scope_drift` | `GlobalM0ReviewTarget` | replace `/review_scope` with `bounded_critical` | `global_m0_review_scope_mismatch` |
| `global-m0-premature-attestation` | `K-C02` | `attestation_bundle` | `build_premature_attestation_attempt` | `GlobalM0AttestationTarget` | replace `/invocation_attempted` with `true` while Review Record is absent | `global_m0_not_established` |
| `global-m0-premature-phase1b` | `K-C04` | `phase1b_preflight` | `build_premature_phase1b_attempt` | `Phase1BPreflightTarget` | replace `/invocation_attempted` with `true` while Stage D manifest is absent | `phase1b_not_authorized` |
| `construct-o01-normalization-drift` | `K-O01` | `global_m0_task_observation` | `build_o01_normalization_drift` | `GlobalM0TaskObservationTarget` | replace `/normalized_values` with its deterministic unsorted permutation | `normalization_outcome_mismatch` |
| `construct-o02-unused-source-leak` | `K-O02` | `global_m0_task_observation` | `build_o02_losing_source_leak` | `GlobalM0TaskObservationTarget` | replace `/channels/stdout` with bytes containing the losing source | `losing_source_leak` |
| `construct-o03-host-attempt-drift` | `K-O03` | `permanent_error_transport` | `build_o03_second_exchange` | `PermanentErrorTransportTarget` | replace `/broker_exchanges` with the one-attempt baseline plus one exact second exchange | `permanent_error_attempt_mismatch` |
| `construct-c01-route-self-report-drift` | `K-C01` | `global_m0_task_observation` | `build_c01_permission_event` | `GlobalM0TaskObservationTarget` | replace `/broker_events` with baseline plus one permission request | `fast_route_host_fact_mismatch` |

At prefreeze, every one of the 95 registry applications freezes its
`tag`, canonical baseline digest, closed delta object, mutated digest,
declared delta count and builder implementation digest. Unknown builder IDs,
two-field changes or registry/catalog disagreement fail.

Each mutation must reach the real public bind, Campaign, Verifier or
Attestation path and produce the exact registered rejection code. Digest-only
change detection is not sufficient.

Review-shaped self-proof mutations run before an external reviewer exists.
Their baseline is therefore a frozen `mutation_input` envelope, not an
external Review Record and never an eligibility leaf. The real review
validator is split into a pure exact-field validator and an
external-evidence eligibility gate:

- the mutation Campaign may invoke only the exact-field validator and observe
  its registered field-specific rejection;
- the Formal global-M0 Gate requires `evidence_role=external_review` and
  rejects every `mutation_input` envelope regardless of its field values;
- no synthetic baseline, mutation certificate or observer result can be
  promoted into `post_suite_i2_review`.

This permits pre-I2 mutation coverage without manufacturing the future
review evidence.

Every one of the sixty-three mutation rows must carry an explicit
`target_task_id` whose value is one of the exact eight calibration task IDs.
The slot builder consumes that field directly; category-to-task inference or
an implicit fallback mapping is forbidden. Adding this field is a
generation-bound contract change and is part of the g10 migration.
For the fifty existing rows, the explicit value preserves the current
resolved mapping: `isolation → K-C04`, `self_proof → K-C03`, and
`construct_validity → K-O04`.

The exact row and persisted-input schemas are consumed independently by:

```text
mutations_v2
preflight_v2
campaign_contracts / campaign_contracts_b
evidence
trial-evidence schema
evaluator_a
assurance_targets_v2
mutation_observer
mutation_campaign_executor
slot/lease builders
Verifier B
```

`target_task_id` persists from catalog to slot, lease, mutation input leaf,
execution receipt and B result. Missing, unknown, invalid-task and
cross-task-replayed values fail at every boundary.

`global-m0-premature-phase1b` targets a real, read-only
`check_phase1b_authorization()` entrypoint. The entrypoint never calls a
model or creates a run. It requires a passing global-M0 result and a frozen
Stage D manifest; Stage C supplies neither combination and therefore proves
the boundary by an actual rejected authorization attempt. If that entrypoint
cannot be implemented, the row and its advertised count must be removed;
the count must never be preserved with a synthetic status mutation.

The same pure authorization function must also pass a no-side-effect unit
case containing a valid Stage C second-review record and a complete frozen
Stage D manifest. This proves the Stage C rejection is a real Gate, not an
always-reject stub. The positive unit case does not launch or authorize a
real Trial.

## 9. Verifier and Attestation semantics

Verifier B derives three different states:

```text
local_required_gates_passed
global_m0_independent_established
phase1b_ready
```

They are not aliases.

The result schema is generation-bound:

- g9 keeps its historical `m0_independent_established=false` bytes and
  consumers unchanged;
- g10 emits `local_required_gates_passed`,
  `global_m0_independent_established`, `attestation_allowed` and
  `phase1b_ready`;
- the legacy `m0_independent_established` key is forbidden in a g10 result;
- `verifier_b`, `v2_lane`, CLI/report serialization, Gate policy and both
  result validators must dispatch on generation and accept exactly one
  versioned shape.

This is a deliberate generation migration, not a permissive alias. Negative
tests must reject a g10 result containing both old and new fields and a g9
result silently rewritten into the g10 shape.

`global_m0_independent_established=true` requires:

- every local required Gate passes;
- the Instrument and Trajectory Claims pass;
- the g10 global review record passes exact task, component, profile and
  Authority checks;
- all 167 logical slots are present exactly once;
- all 95 mutation vectors reach their registered rejection path;
- no valid Outcome is removed because trajectory evidence is partial;
- no Candidate-caused failure is classified as infra-invalid.

`attestation_allowed=true` is identical to the global M0 condition.

`phase1b_ready` remains `false` during Stage C. Stage D must separately bind a
frozen SAP, model, endpoint, configuration, provider epoch and resource
contract before changing it.

`verify_and_build_attestation()` must recompute global M0 under the held
Formal root. It must reject:

- no review record;
- the g9 bounded record;
- a record missing one task or component;
- a profile, policy, Authority or Suite mismatch;
- a non-pass verdict or unresolved finding;
- any failed/inconclusive required Gate;
- an incomplete Evidence Closure.

It must also verify that the Review Record binds the exact source bundle,
Generation Index, verified Formal Closure, pre-I2 result, frozen Phase 1A
report, Evidence Manifest and handoff manifest bytes supplied to the
reviewer. A digest valid for a different root or handoff is a hard failure.

Fresh g10 raw-fact tests preserve three cross-generation invariants:

1. a valid Outcome remains in the primary analysis set when trajectory
   evidence is partial or unavailable;
2. a replacement cannot remove or replace a Candidate-caused negative
   Outcome or any other required primary Outcome;
3. Candidate timeout, crash, resource exhaustion, malformed output and
   Candidate-induced protocol failure cannot be reclassified as
   infrastructure invalid.

Verifier B derives these results from raw termination, process, Oracle and
replacement facts. Producer classifications and summary labels are not
accepted as leaves.

The existing six-field Attestation envelope remains sufficient because its
`verified_generation_result_digest` binds the accepted global review record,
all Gate/Claim results and the held Formal Closure. No general claim graph is
added.

### 9.1 Atomic Attestation publisher

The Attestation has one fixed final name and one commit protocol. The caller
selects an empty output directory, never a final path.

1. Open the output directory by descriptor and reject symlinks, mount
   changes, pre-existing final names and non-empty policy-relevant entries.
2. Create a same-directory internal temporary regular file with
   `O_CREAT|O_EXCL|O_NOFOLLOW`, mode `0600` and a non-caller-controlled
   random suffix.
3. Write with a complete short-write loop, `fsync` the file, verify
   `fstat` identity and link count, rewind and compare exact bytes.
4. Publish without replacement using `renameat2(RENAME_NOREPLACE)` or a
   descriptor-relative `linkat` no-replace equivalent, then remove the
   temporary name and `fsync` the directory.
5. Reopen the fixed final name descriptor-relative and verify exact bytes
   before reporting success.

Before the publish primitive succeeds, every failure removes the temporary
file and leaves the final name absent. After publish, the final object is
always complete; a subsequent unlink or directory-`fsync` failure yields
`commit_state=uncertain`, leaves the complete final object in place and
fails Stage C. It must never delete or overwrite that object automatically.
Recovery requires a fresh empty sink after an operator archives the
uncertain sink.

Fault injection covers short write, write error, file `fsync`, `fstat`,
readback, publish, temporary unlink, directory `fsync`, final reopen and
stdout failure. A stdout failure after a successful commit does not rewrite
or delete the Attestation; its sink remains committed and can be verified
read-only.

## 10. CLI and evidence flow

Stage C adds one narrow post-Suite command:

```text
verify-global-m0-v2
```

Required inputs:

```text
--handoff-archive
--review-record
--attestation-output-directory
```

The command:

1. opens the exact archive and record with descriptor-relative no-follow
   checks;
2. safely unpacks its content-addressed objects, validates the handoff
   manifest and materializes the logical Formal roots in a new held
   directory;
3. reconstructs a temporary read-only Git checkout from the included source
   bundle;
4. independently reconstructs Suite Authority and Runtime identity;
5. validates the global review record against the exact archive and manifest
   bytes;
6. recomputes every Gate and Claim from raw Formal artifacts;
7. atomically writes one external, write-once Attestation;
8. emits a canonical `global-m0-result.json` to stdout.

It never mutates the Formal root or frozen Phase 1A report. A failed command
does not leave a partial Attestation.

The canonical result has the exact fields:

```text
attestation_digest
attestation_name = instrument-calibration-attestation.json
generation
global_m0_independent_established = true
attestation_allowed = true
phase1b_ready = false
verified_generation_result_digest
```

It never contains an absolute or caller-selected Host path, timestamp or
process identifier, so two independent empty sinks can produce byte-identical
result bytes.

The canonical archive has one logical tree described by
`handoff-manifest.json`. Long Formal names are not stored as USTAR basenames.
Every regular file is stored once by content:

```text
handoff-manifest.json
objects/sha256/<first-two-hex>/<remaining-62-hex>
```

The manifest maps these exact logical roots to object digests:

```text
source/source.git.bundle
source/source-manifest.json
formal/state/**
formal/report/**
formal/runtime-bundle/**
formal/evidence/**
results/pre-i2-global-m0-result.json
review/global-m0-review-profile.json
review/global-m0-review-instructions.md
```

Each logical row contains path, object digest, byte count and logical Git/file
mode. The source bundle contains the exact implementation commit, benchmark
base and ancestry/objects needed to verify every bound tracked path without
network access. `source-manifest.json` lists required refs, commits, tracked
paths, Git tree modes and blob IDs. The handoff manifest also binds the
Generation Index, verified closure, pre-I2 result, report, Evidence Manifest
and Runtime Bundle aggregate digests. It excludes its own digest; external
records bind the canonical manifest and archive bytes.

The archive name is
`ghb-calibration-v2-g10-stage-c-handoff.tar.gz`. A repository-owned Python
writer produces one deterministic USTAR stream:

- one top-level root and sorted UTF-8 POSIX object paths;
- directory entries before descendants;
- `uid=gid=0`, empty `uname/gname`, `mtime=0`;
- directories mode `0755`, regular files mode `0644`;
- no PAX/GNU extension, sparse entry, duplicate path, absolute path,
  `..`, symlink, hardlink or special file;
- gzip DEFLATE level 9 with empty filename, `mtime=0` and fixed OS byte.

Safe unpacking enforces the same closed contract. Repacking unchanged input
must reproduce byte-identical archive bytes. Materialization rejects
duplicate logical paths, object digest mismatch, logical path escape,
non-regular target or mode drift. This content-addressed representation
allows existing 150-byte Formal basenames while keeping USTAR headers
portable and closed. The independent Review Record and final Attestation
remain outside the pre-review handoff so they cannot participate in their
own provenance.

## 11. Independent review

### 11.1 Global M0 reviewer

A fresh isolated reviewer must consume the deterministic g10 handoff and:

- safely unpack and deterministically repack it;
- verify implementation ancestry and benchmark-subtree byte identity;
- recompute Source, Runtime, Schema, Predicate, Crosswalk, Evidence and
  Authority bindings;
- run a fresh Formal Verifier B rebuild;
- independently test all eight task contracts;
- independently recompute the registered rejection result for all ninety-five
  mutation vectors from raw artifacts;
- execute fresh adversarial constructs for all thirteen new mutation rows and
  for representative pre-g10 mutation families;
- verify outcome inclusion and replacement rules from raw artifacts;
- verify Evaluator A/Verifier B implementation independence;
- verify that Attestation is impossible without a complete global record.

Only an empty-Critical/High `PASS` may produce the global Review Record.

### 11.2 Attestation closure reviewer

After the record is accepted and the Attestation is issued, a second fresh
isolated reviewer receives the unchanged handoff, Review Record and
Attestation. It independently reruns `verify-global-m0-v2` into a new empty
sink and requires byte-identical result and Attestation.

The reviewer emits one canonical
`calibration-attestation-rebuild-review.json` with exactly:

```text
record_type = calibration_attestation_rebuild_review
generation
handoff_manifest_digest
handoff_archive_digest
global_review_record_digest
first_result_digest
first_attestation_digest
rebuild_result_digest
rebuild_attestation_digest
first_reviewer_identity
second_reviewer_identity
reviewer_independence_statement_digest
reviewed_at
verdict
unresolved_findings
signature_mode = local-unsigned
record_digest
```

`record_digest` is self-excluding canonical JSON. The two reviewer
identities must be non-empty and unequal. The handoff and first-review
digests must match exactly; both result digests and both Attestation digests
must be equal; verdict must be `pass`; unresolved findings must be empty.
One repository-owned, prefreeze validator
`attestation_rebuild_review_v2` consumes this record and the exact bytes of:

```text
handoff archive
global Review Record
first result
first Attestation
rebuild result
rebuild Attestation
reviewer independence statement
```

It recomputes every digest, including
`reviewer_independence_statement_digest`; a digest string without the
statement bytes is insufficient. The CLI
`validate-attestation-rebuild-review-v2` accepts explicit paths for all seven
inputs and emits a canonical decision. The Phase 1B authorization Gate calls
this same validator. Missing/extra field, same reviewer, any byte drift,
non-PASS verdict, finding, bad self-digest or statement mismatch fails.

The module, exact data contract, CLI and RED/GREEN tests are part of the
prefreeze source. Task70 only runs the frozen behavior. A narrative Markdown
report may accompany it but cannot satisfy the gate.

This second result is local-unsigned evidence. It does not create an
organization trust root. Stage C is not closed until the canonical record
validates.

## 12. Mechanical gates

### 12.1 Prefreeze gate

- g9 remains the only active generation.
- the canonical g9 baseline was captured before the first Stage C
  implementation write;
- every implementation-task boundary rechecks the same state, report,
  Runtime Bundle, Evidence, handoff and Review Record identities;
- All new tests have demonstrated RED against g9 behavior.
- The g9 bounded record cannot satisfy the global M0 predicate.
- The g9 bounded record cannot issue an Attestation.
- Four non-Critical task adversarial contracts pass focused tests.
- The thirteen new mutation targets reach real rejection paths.
- every new task contract is wired through the Formal Verifier B main loop,
  not only through an isolated helper test;
- the three fresh outcome/trajectory/replacement negative invariants pass
  from raw facts;
- Existing g9 state, report, Runtime Bundle, Evidence and Review Record are
  byte unchanged.

### 12.2 g10 local closeout

- only g10 is active; g9 is stale with a complete successor row;
- full GHB regression passes;
- fresh Campaign and Verifier B both pass;
- exact count is 167 slots and 95 mutation vectors;
- model call count is zero;
- Campaign, Verifier and report canonical result bytes agree;
- deterministic handoff repacks byte-identically;
- the source bundle rebuilds the exact implementation checkout offline;
- no Attestation is issued before independent global review.

### 12.3 Global M0 closeout

- global reviewer verdict is PASS with no unresolved Critical/High finding;
- Review Record validates in both generation code and Verifier B;
- `global_m0_independent_established=true`;
- `attestation_allowed=true`;
- `phase1b_ready=false`;
- Attestation is issued once to an external empty sink;
- second reviewer rebuilds identical result and Attestation;
- the canonical second-review closure record validates;
- all raw sources remain available and unchanged.

Any FAIL or INCONCLUSIVE result leaves M0 false, prohibits Attestation and
keeps Phase 1B blocked.

## 13. Stage D handoff

Only after Section 12.3 passes may Stage D freeze:

- one model and exact model identifier;
- one endpoint and tool protocol;
- one complete configuration;
- one provider epoch;
- resource floor and ceiling;
- date blocks and AB/BA order;
- Screen/Formal repeat rules;
- task-level instrument eligibility rules;
- timeout, Candidate failure, infra-invalid and replacement mappings;
- an absolute ceiling of 120 model Trials;
- a prohibition on task, Oracle, Predicate, budget or threshold changes
  within the generation.

Stage D materializes those fields as one canonical, immutable
`phase1b-experiment-manifest.json`. The read-only
`check_phase1b_authorization()` entrypoint requires:

- a validating Stage C second-review closure record;
- `global_m0_independent_established=true`;
- the exact Stage C Attestation and verified result digests;
- a complete Stage D manifest with no unknown field;
- no source, Suite, provider-epoch or resource-contract drift.

It returns only an authorization decision and reason code. It never creates
a Trial, reserves a slot, calls a model or mutates state. During Stage C the
Stage D manifest is absent, so the same production entrypoint must reject
with `phase1b_not_authorized`.

Stage D first runs 40 Screen Trials and then only the pre-registered repeats.
Its strongest result is local M1 Harness sensitivity.

## 14. Non-goals

- No model call in Stage C.
- No database, OpenTelemetry collector, graph database or service.
- No Evolver, RepairAttempt, FlawHypothesis or Counterfactual Replay.
- No generic Assurance Case or policy runtime.
- No change to starter-pack, Codex Home or a business project.
- No M2, Qualification, Promotion, Probation or production release.
- No rewriting of g9 evidence or Review Record.
- No successor after g10 during Stage C; a post-freeze implementation change
  aborts Stage C and requires a separately authorized new campaign.
- No broad refactor of g9 production paths: new task semantics live in
  bounded generation-aware modules and reuse only stable primitives.
- No advertised slot or mutation count that is not derived from the frozen
  registries and observed run artifacts.
