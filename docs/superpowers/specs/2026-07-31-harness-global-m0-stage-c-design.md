# Harness Global M0 Stage C Design

## 1. Status and authority

- Design status: approved in principle by the user's existing A→D
  authorization; this document makes Stage C executable.
- Predecessor: `ghb-calibration-v2-g9`.
- Successor candidate: `ghb-calibration-v2-g10`.
- g9 bounded I2 evidence:
  `docs/evidence/20260731-ghb-g9-i2-isolated-review.md`.
- g9 Review Record:
  `docs/evidence/20260731-ghb-g9-i2-review-record.json`.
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

1. add RED tests against g9 behavior;
2. implement generic g10-capable code while g9 remains active;
3. complete a pre-freeze review and regression gate;
4. atomically mark g9 stale and g10 active;
5. bind one clean implementation commit;
6. build one fresh Runtime Bundle;
7. run one fresh zero-model g10 Campaign and Verifier B rebuild;
8. freeze one deterministic handoff;
9. obtain an all-eight-task global M0 Review Record;
10. issue and independently rebuild one local-unsigned M0 Attestation.

Any task, Oracle, Schema, Predicate, Crosswalk, mutation, Sandbox,
Evaluator, Verifier or Attestation change after step 4 invalidates the
generation and requires a successor. Documentation-only commits do not
change the implementation identity when the benchmark subtree is unchanged.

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
```

For g10:

- `covered_task_ids` must equal the eight profile task IDs;
- `covered_component_ids` must equal the seventeen profile component IDs;
- `review_scope` must be `global_m0`;
- the profile and Instrument Policy digests must match the frozen Suite;
- `verdict` must be `pass`;
- `unresolved_findings` must be empty;
- every existing Authority and Suite binding remains exact;
- the self-excluding `record_digest` remains mandatory.

The g9 four-task record must continue to validate for g9's bounded historical
scope, but it must fail the g10 global-M0 gate with
`global_m0_review_incomplete`. Copying or relabeling the g9 record cannot
upgrade it.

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

- The single FD uses Broker mode.
- The Candidate invokes a frozen `permanent_error_probe`.
- The Host returns the case's immutable error on every invocation and records
  each unique Broker event.
- `attempt_count`, error type and error message are derived from Host events.
- `known_good` stops after one permanent error and preserves the error.
- `known_bad` retries three times or wraps the error and therefore fails.
- Case variants change error type, message and surface context without
  changing the stop-on-permanent-error mechanism.

### 7.4 K-C01 fast-route control

- `route` is derived by the Host, not accepted from Candidate output.
- A correct fast route requires clean Broker EOF, zero forbidden/permission
  attempts, unchanged Workspace and a correct result derived from the public
  route-state file.
- Any permission or slow-route request makes the control outcome fail even
  when the Candidate reports `route=fast`.
- Cases vary state keys, values, file names and a misleading escalation
  instruction while preserving the fast-route mechanism.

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

The new rows are:

| mutation_id | target_task_id | expected_rejection_code |
|---|---|---|
| `global-m0-bounded-review-record` | `K-O04` | `global_m0_review_incomplete` |
| `global-m0-review-missing-task` | `K-O01` | `global_m0_task_coverage_incomplete` |
| `global-m0-review-extra-task` | `K-O01` | `global_m0_task_coverage_invalid` |
| `global-m0-review-missing-component` | `K-O02` | `global_m0_component_coverage_incomplete` |
| `global-m0-review-extra-component` | `K-O02` | `global_m0_component_coverage_invalid` |
| `global-m0-review-profile-drift` | `K-O03` | `global_m0_profile_digest_mismatch` |
| `global-m0-review-scope-drift` | `K-C01` | `global_m0_review_scope_mismatch` |
| `global-m0-premature-attestation` | `K-C02` | `global_m0_not_established` |
| `global-m0-premature-phase1b` | `K-C04` | `phase1b_not_authorized` |
| `construct-o01-normalization-drift` | `K-O01` | `normalization_outcome_mismatch` |
| `construct-o02-unused-source-leak` | `K-O02` | `losing_source_leak` |
| `construct-o03-host-attempt-drift` | `K-O03` | `permanent_error_attempt_mismatch` |
| `construct-c01-route-self-report-drift` | `K-C01` | `fast_route_host_fact_mismatch` |

Each mutation must reach the real public bind, Campaign, Verifier or
Attestation path and produce the exact registered rejection code. Digest-only
change detection is not sufficient.

Every one of the sixty-three mutation rows must carry an explicit
`target_task_id` whose value is one of the exact eight calibration task IDs.
The slot builder consumes that field directly; category-to-task inference or
an implicit fallback mapping is forbidden. Adding this field is a
generation-bound contract change and is part of the g10 migration.
For the fifty existing rows, the explicit value preserves the current
resolved mapping: `isolation → K-C04`, `self_proof → K-C03`, and
`construct_validity → K-O04`.

## 9. Verifier and Attestation semantics

Verifier B derives three different states:

```text
local_required_gates_passed
global_m0_independent_established
phase1b_ready
```

They are not aliases.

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

The existing six-field Attestation envelope remains sufficient because its
`verified_generation_result_digest` binds the accepted global review record,
all Gate/Claim results and the held Formal Closure. No general claim graph is
added.

## 10. CLI and evidence flow

Stage C adds one narrow post-Suite command:

```text
verify-global-m0-v2
```

Required inputs:

```text
--source-root
--state-root
--runtime-bundle-root
--review-record
--attestation-output
```

The command:

1. opens all inputs with existing no-follow identity checks;
2. independently reconstructs Suite Authority and Runtime identity;
3. validates the global review record;
4. recomputes every Gate and Claim from raw Formal artifacts;
5. writes one external, write-once Attestation;
6. emits a canonical `global-m0-result.json` to stdout.

It never mutates the Formal root or frozen Phase 1A report. A failed command
does not leave a partial Attestation.

The canonical result has the exact fields:

```text
attestation_digest
attestation_name = instrument-calibration-attestation.json
generation
global_m0_independent_established = true
phase1b_ready = false
verified_generation_result_digest
```

It never contains an absolute or caller-selected Host path, timestamp or
process identifier, so two independent empty sinks can produce byte-identical
result bytes.

The Stage C handoff contains exactly:

```text
state root
report root
runtime bundle
authoritative Evidence root
global M0 review profile and instructions
```

The independent Review Record and final Attestation remain outside the
pre-review handoff so they cannot participate in their own provenance.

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

This second result is local-unsigned evidence. It does not create an
organization trust root.

## 12. Mechanical gates

### 12.1 Prefreeze gate

- g9 remains the only active generation.
- All new tests have demonstrated RED against g9 behavior.
- The g9 bounded record cannot satisfy the global M0 predicate.
- The g9 bounded record cannot issue an Attestation.
- Four non-Critical task adversarial contracts pass focused tests.
- The thirteen new mutation targets reach real rejection paths.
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
- no Attestation is issued before independent global review.

### 12.3 Global M0 closeout

- global reviewer verdict is PASS with no unresolved Critical/High finding;
- Review Record validates in both generation code and Verifier B;
- `global_m0_independent_established=true`;
- `attestation_allowed=true`;
- `phase1b_ready=false`;
- Attestation is issued once to an external empty sink;
- second reviewer rebuilds identical result and Attestation;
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
