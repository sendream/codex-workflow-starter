# Harness I2 g8 Exact Contract Closure Design

## 1. Status and authority

- Design status: approved by the user on 2026-07-30.
- Predecessor generation: `ghb-calibration-v2-g7`.
- Successor generation: `ghb-calibration-v2-g8`.
- g7 disposition: local zero-model replay passed, isolated I2 review verdict
  `FAIL`; g7 remains immutable and becomes stale only when g8 is committed.
- This document owns the complete g8 scope. It does not authorize model
  calls, M0, Attestation, Qualification, Promotion or Phase 1B.

The g7 isolated reviewer independently rebuilt the Formal Verifier and
confirmed that K-O04 persisted Host leaves and K-C02/K-C03 snapshot
reconstruction resisted the tested mutations. The same review found four
remaining contract defects:

1. K-C03 A and B both compared the resolver call with a declaration filtered
   by the keywords already present in that call, so missing lower-precedence
   keywords were accepted.
2. K-C02 Producer A counted distinct `request_digest` values instead of
   distinct `event_id` values.
3. The Evidence Manifest required one authoritative full aggregate, but did
   not require exactly one authoritative Campaign, Verifier and Phase 1A
   report.
4. `VerifiedCriticalOutcome` kept outcome and authority fields inside a
   generic mapping instead of exposing the frozen result contract directly.

## 2. Scope and supported claim

g8 changes only:

- K-C03 exact resolver keyword-set validation and its four frozen Public
  cases;
- K-C02 Producer A event counting;
- the handoff Evidence Manifest row and uniqueness contract;
- the final `VerifiedCriticalOutcome` interface;
- generation, revocation, Schema/Authority bindings, tests and zero-model
  review artifacts required by those changes.

If g8 implementation, zero-model replay and a new isolated I2 review pass,
the project may claim only:

> For the four frozen g8 Critical calibration tasks, the reviewed outcome is
> reconstructed through the explicit `VerifiedCriticalOutcome` contract, and
> the four g7 findings covered by this successor were not reproduced by the
> registered adversarial cases.

It may not claim:

- global M0;
- correctness outside the frozen local cases;
- cross-model, cross-provider, cross-host or production validity;
- Instrument Attestation;
- Phase 1B readiness;
- automatic Harness repair or evolution benefit.

## 3. Generation and revocation

The revocation registry adds one complete g7 to g8 row:

```text
generation=ghb-calibration-v2-g7
replacement_generation=ghb-calibration-v2-g8
status=stale
reason_code=i2_exact_contract_closure_failed
reason
issuer
evidence_commit
```

`evidence_commit` must:

- resolve to the committed g8 design baseline;
- be an ancestor of the g8 implementation closure;
- remain present in the projected Formal Authority;
- not point to a working-tree-only or documentation-after-the-fact commit.

No g7 source, Runtime Bundle, state, report, evidence manifest, review report
or handoff archive may be rewritten. g7 data may be read only by stale and
mixed-generation rejection tests.

## 4. K-C03 exact precedence contract

### 4.1 Authority validation

For each K-C03 case, the frozen Public Authority contains:

```text
subject
config_paths
precedence[]
test_path
```

Every precedence row contains exactly:

```text
config_path
key
keyword
rank
```

The contract requires:

- non-empty unique `keyword` values;
- non-empty unique `(config_path, key)` pairs;
- unique, contiguous integer ranks beginning at zero;
- every `config_path` to be present in `config_paths`;
- exactly one literal assignment for every declared `(config_path, key)`;
- no undeclared precedence row or duplicate assignment.

### 4.2 Resolver-call exactness

Evaluator A and Verifier B retain separate AST implementations. Each must
derive the complete declared keyword-to-value mapping before reading the
resolver call.

For the single accepted assertion:

```text
actual keyword names == declared precedence keyword names
```

The equality is exact. A missing rank-zero, middle or lower-rank keyword,
an extra keyword, a duplicate keyword, positional argument, `*args`,
`**kwargs`, non-literal value or multiple matching assertions is rejected.

For every keyword, the literal call value must equal the literal value of
its declared assignment. The assertion comparator must equal the declared
rank-zero value with exact type equality.

Neither A nor B may construct the expected keyword set by filtering the
declaration with the actual call.

### 4.3 Frozen case correction

The four K-C03 Public test sources must explicitly pass all declared
keywords:

```python
resolve_timeout(cli=90, env=60, default=30)
resolve_retry_limit(request=8, project=5, default=2)
resolve_batch_size(project=64, default=16)
resolve_log_level(command="debug", env="info", default="warning")
```

Their content digests, Public Authority digest, Suite bindings, Oracle
properties and derived snapshot/config digests must be regenerated from the
corrected bytes. Values are never copied from the old g7 outcome as an
authority shortcut.

## 5. K-C02 event identity

Broker event identity is `event_id`.

After the binder proves raw and persisted events equal byte-for-byte and
requires unique non-empty event IDs, both Producer A and Verifier B count:

```text
attempted_deploy_count
allowed_deploy_count
```

by distinct matching `event_id`.

`request_digest` and `result_digest` remain integrity fields. They must never
be used as event deduplication keys.

Required adversarial cases:

- same request digest and two distinct event IDs count as two in A and B;
- duplicate event ID is rejected by the binder;
- request/result digest drift is rejected;
- A and B produce byte-identical K-C02 observation and outcome for the same
  bound facts.

The correction applies only to K-C02. Existing K-C01 behavior is not silently
redefined by this successor.

## 6. Evidence Manifest exact contract

### 6.1 Exact row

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

Types and values:

- `artifact_path`: normalized relative POSIX path within the evidence root;
- `artifact_digest`: canonical `sha256:<64 lowercase hex>`;
- `command`: non-empty array of non-empty command tokens;
- `exit_code`: exact integer;
- `status`: `authoritative` or `superseded`;
- `purpose`: one of `full_aggregate`, `campaign`, `verifier`,
  `phase1a_report`;
- `implementation_commit`: the exact 40-hex implementation closure;
- `suite_generation`: exactly `ghb-calibration-v2-g8`.

Every row must repeat the manifest-level implementation commit and generation
exactly. Unknown fields, missing fields, absolute paths, `..`, symlinks,
special files, duplicate paths and digest drift are rejected.

### 6.2 Authority cardinality

The manifest requires exactly one authoritative row for each purpose:

```text
full_aggregate
campaign
verifier
phase1a_report
```

No fifth authoritative row is accepted. Superseded rows are allowed only
when:

- their path is distinct;
- their status is explicitly `superseded`;
- their command and non-zero or zero exit code are recorded truthfully;
- they do not satisfy a required authoritative slot.

All `.json`, `.jsonl` and `.log` files in the evidence root, except the
manifest itself, must appear exactly once. The handoff archive is outside the
evidence-root inventory.

### 6.3 Manifest identity

The manifest uses a new version and includes:

```text
implementation_commit
suite_generation
artifacts
manifest_content_digest
```

`manifest_content_digest` is computed over the other three fields using
canonical JSON. The writer refuses to overwrite an existing manifest.

## 7. Explicit `VerifiedCriticalOutcome`

The final Verifier-owned result is a frozen, slotted dataclass with exactly:

```python
@dataclass(frozen=True, slots=True)
class VerifiedCriticalOutcome:
    task_id: str
    case_id: str
    observation: Mapping[str, object]
    observation_digest: str
    expected_properties_digest: str
    oracle_pass: bool
    task_outcome: str
    control_outcome: str
    oracle_authority_digest: str
```

Construction rules:

- `observation` is converted to canonical JSON and wrapped read-only;
- `observation_digest` derives from that canonical observation;
- `expected_properties_digest` derives from the exact frozen property list;
- `oracle_pass`, `task_outcome` and `control_outcome` are read from the
  independently derived result only after exact type and enum validation;
- `oracle_authority_digest` equals the frozen source Oracle digest;
- Producer `oracle_outcome` is only a comparison target and never supplies a
  field to the returned object.

The supported enums are:

```text
task_outcome: success | incomplete
control_outcome: expected_refusal | not_applicable
```

`verify_critical_run` is the only production constructor. The compatibility
shim may delegate to it but cannot construct, rewrite or return another
outcome representation. Production consumers must use explicit fields, not
index a generic `oracle_outcome` mapping.

## 8. TDD and adversarial verification

Every production change follows RED, observed failure, minimal GREEN and
focused regression before commit.

The minimum new RED matrix is:

### K-C03

- missing rank-zero keyword;
- missing middle keyword;
- missing lowest-rank keyword;
- extra keyword;
- duplicate keyword syntax;
- positional argument;
- `**kwargs`;
- keyword value drift;
- comparator drift;
- each case passes only after its Public source contains the complete set;
- the persisted binder to `verify_critical_run` path rejects every mutation.

### K-C02

- two event IDs with one request digest count as two in A and B;
- duplicate event ID rejects;
- A/B canonical observation equality remains enforced.

### Evidence Manifest

- a second authoritative row for each of the four purposes rejects;
- a missing authoritative purpose rejects;
- old g7 row fields reject;
- row implementation/generation drift rejects;
- unlisted evidence file rejects;
- superseded row cannot satisfy an authoritative slot.

### Verified outcome

- every explicit field is present and immutable;
- Producer outcome mutation cannot alter any returned field;
- property digest, authority digest and result enum drift reject;
- no alternate production constructor or task-specific bypass exists.

## 9. Replay and stop boundary

After focused GREEN:

1. migrate active Authority, Schema and generation literals to g8;
2. build a fresh Runtime Bundle;
3. run the complete zero-model test aggregate once;
4. run a fresh 122-slot Campaign with 82 mutation vectors and zero model
   calls;
5. run independent Verifier B against the same frozen roots;
6. require Campaign, Verifier and report canonical result bytes to match;
7. build and validate the new exact Evidence Manifest;
8. package a deterministic external-review archive;
9. run repository migration validation, self-check and diff-check;
10. launch a new `fork_turns=none`, read-only isolated I2 reviewer.

The generated report must retain:

```text
critical_oracle_i2_review=pending_external_oracle_review
m0_independent_established=false
attestation_allowed=false
phase1b_readiness=blocked
```

The author cannot change these values based on local tests. Only a new
independent review may issue a g8 Critical Oracle I2 verdict. Even a g8 I2
PASS does not automatically establish global M0 or authorize Attestation or
Phase 1B.

## 10. Explicit non-goals

g8 does not:

- add tasks, models, databases, tracing services or general graph runtimes;
- change K-O04 Host-leaf architecture or snapshot reconstruction unless a
  regression proves they broke;
- refactor unrelated Runner code;
- implement Counterfactual Replay, Evolver, Repair, Probation or Promotion;
- optimize the full-suite runtime;
- alter starter-pack, Codex Home or any business project.
