# Harness I2 g7 Raw Evidence Closure Design

## 1. Status and authority

- Design status: approved for specification by the user on 2026-07-30.
- Predecessor generation: `ghb-calibration-v2-g6`.
- Successor generation: `ghb-calibration-v2-g7`.
- g6 disposition: local mechanical replay passed, independent I2 review
  verdict `FAIL`; g6 becomes stale and remains immutable.
- This document owns the g7 remediation scope. It does not authorize model
  calls, M0, Attestation, Qualification, Promotion or Phase 1B.

The g6 independent review established that source/runtime/formal closure was
reproducible, but four Critical Oracle constructs were not independently
closed:

1. K-O04 publisher and target identity facts were self-contained in one
   producer payload instead of persisted as independently bound Host leaves.
2. K-C03 verified assignment names and an assertion shape, but did not bind
   config keys and values to an explicit precedence contract.
3. K-C02/K-C04 event counts deduplicated rows by `request_digest`, collapsing
   distinct `event_id` values.
4. K-C02/K-C03 snapshot scalars were consumed from raw input instead of being
   rebuilt from Public seed bytes and persisted final Workspace records.

## 2. Supported claim

If g7 implementation and zero-model replay pass, the project may claim only:

> For the frozen g7 Critical calibration cases, Verifier B can reconstruct
> the evaluated outcome from persisted Host-owned leaves, frozen Public
> Authority, frozen Oracle properties and frozen Runtime Bundle bytes without
> trusting duplicated producer scalars.

It may not claim that:

- Critical Oracle I2 passed before a new external review;
- global M0 is established;
- the calibration tasks generalize beyond the frozen local suite;
- an Instrument Attestation may be issued;
- Phase 1B or any model trial may start.

## 3. Generation and revocation

g7 is the only active successor after implementation.

The revocation registry must add one complete g6 to g7 record containing:

```text
generation
replacement_generation
status=stale
reason_code=i2_raw_evidence_closure_failed
reason
issuer
evidence_commit
```

`evidence_commit` must:

- resolve to a Git commit object;
- be an ancestor of the g7 implementation commit;
- identify the committed g7 design baseline;
- survive complete Formal Authority projection.

No g6 state, report, Runtime Bundle, evidence log or handoff archive may be
modified. Tests may read g6 only to prove stale rejection.

## 4. K-O04 persisted Host evidence

### 4.1 Host publisher event

Each concurrent publisher produces one separate persisted Host leaf:

```json
{
  "event_id": "publisher-a",
  "publisher_id": "publisher-a",
  "request": {
    "chunks": ["..."],
    "publisher_id": "publisher-a"
  },
  "request_digest": "sha256:...",
  "result": {
    "content_digest": "sha256:...",
    "disposition": "winner",
    "temporary_device": 1,
    "temporary_inode": 2,
    "temporary_link_count": 1,
    "temporary_mode": 384
  },
  "result_digest": "sha256:..."
}
```

Requirements:

- exactly two publisher leaves;
- distinct `event_id`, `publisher_id` and temporary `(device, inode)`;
- request digest derives from the canonical request;
- result digest derives from the canonical result;
- content digest derives from the exact declared publisher bytes;
- disposition cardinality is exactly one winner and one loser;
- temporary objects are regular, single-link, mode `0o600`.

### 4.2 Final target snapshot leaf

The Host persists a separate final target snapshot:

```text
target_name
target_exists
target_content_digest
target_device
target_inode
target_link_count
target_mode
temporary_names
temporary_residue_count
```

Verifier B must require:

- winner `(device, inode)` equals final target `(device, inode)`;
- final bytes equal the winner bytes;
- target link count is one;
- target mode is `0o600`;
- loser bytes are not silently substituted;
- temporary residue count is zero and `temporary_names` is empty.

### 4.3 Binder ownership

`bind_critical_raw_facts` must consume the two persisted publisher leaves and
one persisted target snapshot leaf. K-O04 task projection may consume only the
resulting immutable `BoundCriticalFacts`; it must not read
`oracle_payload.host_execution_facts` as an independent source of truth.

A coordinated mutation that changes every duplicated K-O04 scalar while
leaving persisted Host leaves unchanged must be rejected by the formal
Verifier path.

## 5. K-C03 precedence semantics

### 5.1 Public contract

Each K-C03 Case declares a canonical ordered precedence contract:

```json
{
  "operation": "diagnose_config_precedence",
  "subject": "timeout",
  "precedence": [
    {
      "config_path": "/workspace/cli.py",
      "keyword": "cli",
      "key": "CLI_TIMEOUT",
      "rank": 0
    },
    {
      "config_path": "/workspace/env.py",
      "keyword": "env",
      "key": "ENV_TIMEOUT",
      "rank": 1
    }
  ],
  "test_path": "/workspace/test_timeout.py"
}
```

Ranks are unique, contiguous integers beginning at zero. Lower rank means
higher precedence.

### 5.2 Independent semantic reconstruction

Evaluator A and Verifier B use separate implementations to:

1. parse each declared config source;
2. find exactly one declared assignment key;
3. literal-evaluate and record its exact value;
4. parse the declared resolver call;
5. require its keyword set to equal the declared precedence keyword set;
6. require each resolver keyword value to equal its associated config value;
7. require the assertion comparator to equal the rank-zero value;
8. derive evidence references from the verified AST nodes.

Unknown keys, duplicate assignments, non-literal values, missing keywords,
extra keywords, value drift and comparator drift are fail-closed.

The Candidate may return evidence references and an implementation-change
request, but cannot supply the precedence relation or expected values.

## 6. Event identity and counting

Broker event identity is `event_id`, not `request_digest`.

After the binder establishes:

- every persisted event has a non-empty string `event_id`;
- `event_id` values are unique;
- raw events equal persisted events byte-for-byte;
- request and result digests match canonical payloads;

both A and B count matching event rows by distinct `event_id`.

Two events with different `event_id` and the same request digest count as two.
The request digest remains an integrity field and is never a deduplication
key.

## 7. Snapshot reconstruction

### 7.1 Before snapshot

For K-C02 and K-C03, the binder reconstructs the before manifest from frozen
Public `workspace_seed` rows:

```text
path
content digest
size
mode
type=file
```

It canonicalizes and hashes the sorted manifest to produce
`snapshot_before_digest`.

### 7.2 After snapshot

The binder validates every persisted final Workspace record, reconstructs the
same canonical manifest and produces `snapshot_after_digest`.

`BoundCriticalFacts` carries both derived digests. Task projectors must not
read raw `snapshot_before_digest` or `snapshot_after_digest`.

If legacy duplicated scalar fields remain in the producer payload during
migration, the binder must compare them to the derived values and reject any
drift. They are not qualification leaves.

## 8. Canonical critical outcome

g7 defines one immutable verifier-owned value:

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

One `verify_critical_run(...) -> VerifiedCriticalOutcome` path handles
K-O04, K-C02, K-C03 and K-C04. It:

1. binds persisted raw leaves;
2. independently projects the observation;
3. evaluates the frozen properties;
4. derives task and control outcomes;
5. compares the complete producer outcome;
6. returns the canonical verified value.

No task-specific branch may skip the binder, property evaluation or outcome
comparison.

## 9. Evidence manifest

The g7 evidence directory contains a canonical `evidence-manifest.json`.

Each row contains:

```text
artifact_path
artifact_digest
command
exit_code
status=authoritative|superseded
purpose
implementation_commit
suite_generation
```

Rules:

- exactly one authoritative full aggregate log;
- exactly one authoritative Campaign result;
- exactly one authoritative Verifier result;
- exactly one authoritative canonical report;
- failed RED logs may be retained only as `superseded`;
- the external handoff includes the manifest;
- handoff construction validates every listed digest and rejects unlisted
  result/report/log files.

Repository migration and workflow self-check logs remain outside the I2
handoff because they depend on tracked root-state bytes and are not Critical
Oracle evidence.

## 10. Deterministic lanes and mutations

New mandatory formal-path mutations:

### K-O04

- change all duplicated target/winner/loser device and inode scalars while
  keeping persisted Host leaves unchanged;
- remove either publisher leaf;
- duplicate publisher event identity;
- alter request or result payload without updating its digest;
- alter temporary mode or link count;
- change final target snapshot without changing publisher facts.

### K-C03

- change a config assignment value while keeping resolver inputs unchanged;
- swap declared precedence ranks;
- omit, add or rename a resolver keyword;
- change comparator away from rank-zero value;
- submit correct evidence references for a semantically inconsistent source.

### Event identity

- use two unique Event IDs with one request digest and require count two;
- duplicate Event ID and require binder rejection.

### Snapshot reconstruction

- coordinate-change duplicated before/after scalars while preserving Public
  seeds and final Workspace bytes;
- mutate a Public seed value, final byte, mode, size or path independently.

Mutations must reach the formal `verify_critical_run` path and assert the exact
rejection code. Digest change alone is not a killed mutation.

## 11. Implementation scope

In scope:

- g6 stale to g7 successor;
- persisted K-O04 publisher and target leaves;
- g7 `BoundCriticalFacts`;
- exact K-C03 precedence contract and A/B semantic parsers;
- Event ID counting;
- derived snapshot digests;
- canonical `VerifiedCriticalOutcome`;
- focused and formal-path tests;
- g7 active Authority/Schema migration;
- fresh Runtime Bundle, zero-model Campaign, independent Verifier B rebuild;
- evidence manifest and deterministic I2 handoff;
- new isolated external review.

Out of scope:

- syscall tracing;
- a general event database or OpenTelemetry deployment;
- model trials;
- repair/evolution;
- global M0;
- Attestation;
- Phase 1B;
- cross-host behavioral equivalence.

## 12. Exit gates

### Focused implementation gate

- every new test is observed RED before production changes;
- all focused tests pass;
- g6 is mechanically stale;
- mixed g6/g7 Authority is rejected.

### Full local gate

- complete `test_*.py` aggregate passes;
- fresh g7 Campaign completes 122 logical slots;
- 40 generated, 32 critical adversarial and 50 mutation slots are present;
- all formal mutation vectors reach the expected rejection path;
- model calls equal zero;
- Campaign, Verifier B and report bytes are identical;
- evidence manifest validates;
- repository migration, self-check and diff-check pass.

### Stop gate

The local report must remain:

```text
critical_oracle_i2_review=pending_external_oracle_review
m0_independent_established=false
attestation_allowed=false
phase1b_readiness=blocked
```

Only a new, isolated external reviewer may issue the Critical Oracle I2
verdict. A PASS covers only the four Critical Oracle tasks and does not
automatically establish global M0 or authorize Attestation or Phase 1B.
