# Harness I2 g9 Provenance Closure Design

## 1. Status and authority

- Design status: approved by the user on 2026-07-30 as the first delivery
  unit of the A→D assurance roadmap.
- Failed predecessor: `ghb-calibration-v2-g8`.
- Successor candidate: `ghb-calibration-v2-g9`.
- g8 independent I2 verdict: `FAIL`; no I2 Review Record was issued.
- This document owns stages A and B only: record the g8 failure, close its
  three measurement-kernel findings, publish one fresh zero-model g9
  generation, and submit it to independent review.
- This document does not by itself establish global M0 or authorize
  Attestation, Phase 1B, M1, M2, Qualification, Promotion or production use.

The g8 independent review reproduced two High findings and one Medium
finding:

1. a real g7 Runtime Bundle was accepted by the g8 formal verifier because
   the content-addressed bundle had no generation or implementation
   provenance;
2. an authoritative Evidence Manifest row could name a symbolic link because
   the validator resolved the path before checking its lexical type;
3. the Evidence Manifest writer appended a second line feed after
   `canonical_bytes()`.

The four frozen Critical task oracles passed the reviewer's bounded
task-specific attacks. g9 therefore changes the measurement kernel and
generation bindings, not the task semantics.

## 2. A→D roadmap

The approved roadmap is decomposed into independently gated delivery units:

| stage | result | hard gate |
|---|---|---|
| A | g8 I2 failure is recorded as current truth | no stale `I2=pending` or Phase 1B readiness claim remains |
| B | g9 closes provenance and Evidence I/O, then produces one fresh zero-model handoff | independent Critical Oracle I2 review must pass |
| C | the complete M0 surface is independently audited, including the remaining four tasks and shared measurement kernel | global M0 must be established from raw artifacts |
| D | one fixed-model Phase 1B campaign runs under the frozen SAP | explicit M0 pass, immutable model/config/provider epoch, and no adaptive task changes |

Stages C and D receive their own specifications and implementation plans after
the preceding gate passes. A later stage may not reinterpret a failed or
inconclusive earlier result as pass.

## 3. Runtime identity model

### 3.1 Separate content identity from provenance

The Runtime Bundle keeps its generation-neutral content-addressed payload:

```text
manifest.json
objects/<sha256>
```

The payload identity remains:

```text
runtime_bundle_manifest_digest
runtime_bundle_inventory_digest
runtime_closure_digest
```

A separate canonical `binding.json` is required for every formal campaign:

```json
{
  "artifact_role": "phase1a_runtime_bundle",
  "binding_type": "ghb_runtime_bundle_binding",
  "binding_version": 1,
  "implementation_commit": "<40 lowercase hex>",
  "runtime_bundle_inventory_digest": "sha256:<64 lowercase hex>",
  "runtime_bundle_manifest_digest": "sha256:<64 lowercase hex>",
  "runtime_closure_digest": "sha256:<64 lowercase hex>",
  "suite_generation": "ghb-calibration-v2-g9"
}
```

The binding digest is `digest_value(binding)`. `SuiteManifest` adds the exact
field `runtime_bundle_binding_digest`. The complete runtime identity is:

```text
content digest
+ artifact role
+ suite generation
+ implementation commit
+ binding contract version
```

Content equality across generations is allowed. Provenance equality is not.

### 3.2 Build and verification order

The formal build order is:

1. verify the generation-neutral payload from the frozen Runtime Closure;
2. load `binding.json` as exact canonical JSON;
3. verify role, version, generation, implementation commit and all three
   content/closure digests;
4. independently derive the clean source-binding Head;
5. require the binding implementation commit to equal that Head;
6. bind the envelope digest into the Suite Manifest;
7. let Campaign A and Verifier B independently repeat the same checks.

The verifier must reject:

- a Runtime Bundle with no binding;
- a binding with unknown or missing fields;
- a g8 binding presented to g9, even when every payload byte is identical;
- a binding with a different implementation commit, role, closure, manifest
  or inventory digest;
- a binding whose raw JSON is not canonical;
- a symlink, hardlink or special-file `binding.json`.

The old g8 Runtime Bundle remains immutable. Tests may read it only as a stale
input.

## 4. Evidence artifact I/O

### 4.1 Flat evidence namespace

Phase 1A Evidence Manifest artifact paths are exactly one POSIX path
component. Nested paths, absolute paths, `.`, `..`, separators and reserved
output names are rejected.

The Evidence root is opened once with:

```text
O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW
```

Every declared artifact is hashed relative to that held directory descriptor
using the shared safe regular-file primitive. The lexical directory entry,
opened descriptor and final binding must all identify the same regular file
with `st_nlink == 1`.

This rejects:

- leaf symbolic links before resolution;
- a symbolic-link Evidence root;
- hardlinks;
- FIFOs, sockets and devices;
- replacement between check, open and final verification.

Inventory discovery uses the held root descriptor and the same lexical
entries. The validator never calls `resolve()` on an untrusted artifact path.

### 4.2 Canonical writer

`write_evidence_manifest()` publishes exactly:

```python
canonical_bytes(manifest)
```

It reuses the shared write-once canonical JSON primitive. The produced raw
bytes must equal `canonical_bytes(load_object(output))`; one and only one
trailing LF is present.

## 5. Generation transition

g8 remains the recorded active-but-I2-failed generation while generic kernel
fixes are developed and their negative tests are reviewed. No existing g8
artifact is rewritten.

Only after all pre-freeze tests pass may one atomic migration:

1. add the complete g8→g9 stale row;
2. migrate every frozen task, arm, oracle, Crosswalk, Mutation, Schema,
   policy, evaluator and verifier generation binding to g9;
3. register the g9 formal Authority profile;
4. bind the exact clean implementation commit;
5. create fresh Runtime Bundle payload plus g9 binding;
6. run one fresh zero-model campaign and independent Verifier B rebuild.

The migration must reject mixed g8/g9 Suite, runtime binding, state, report,
Evidence and review inputs. Failed pre-freeze runs do not mint a generation.

## 6. Required adversarial tests

The following tests are release gates:

1. actual g8 payload plus a canonical g8 binding fails under g9;
2. the same payload plus a canonical g9 binding and exact commit passes;
3. binding generation, commit, role and each content digest drift fail
   independently;
4. authoritative leaf symlink, Evidence-root symlink, hardlink and special
   file fail;
5. check/open replacement and parent-entry replacement fail or become
   inconclusive, never pass;
6. Evidence Manifest raw bytes equal `canonical_bytes(manifest)`;
7. Campaign A and Verifier B rebuild the binding digest independently;
8. stale g8 state/report/evidence combined with g9 components fail closed.

Tests must exercise the public bind→Campaign/Verifier path, not only helper
functions or digest changes.

## 7. g9 supported claim and stop boundary

If local regression, fresh zero-model replay and independent Critical Oracle
I2 review pass, g9 may support only:

> For the four frozen Critical calibration tasks and the reviewed shared
> provenance/Evidence contracts, the g9 generation rejected the registered
> stale-runtime, unsafe-path and non-canonical-byte counterexamples.

It still does not establish global M0. The four non-Critical tasks, complete
Sandbox/Source/Schema/Predicate/Crosswalk closure, Attestation policy and
end-to-end generation integrity remain Stage C work.

No model call occurs in Stage B. Phase 1B remains blocked until Stage C
establishes global M0 and the user-approved Stage D SAP is frozen.

## 8. Stage C and D boundaries

### Stage C: global M0

The global audit must independently cover:

- all eight task/arm/oracle contracts;
- Sandbox Runtime Closure and fresh-executor isolation;
- Source, Runtime, Schema, Predicate, Crosswalk and Evidence bindings;
- Evaluator A/Verifier B implementation independence;
- all registered mutation rejection paths;
- outcome inclusion and replacement rules;
- report and Attestation closure.

It must consume raw artifacts rather than project-authored pass flags.

### Stage D: Phase 1B

Phase 1B may begin only after a global M0 pass. Its plan must freeze:

- one model, endpoint, configuration and provider epoch;
- resource floor/ceiling and date blocks;
- screen/formal repeat rules and exact task-level gates;
- candidate/infra classification and replacement policy;
- no adaptive modification within a Suite generation;
- 40 Screen trials followed by only the pre-registered formal repeats, with
  an absolute ceiling of 120 model trials.

Phase 1B produces local M1 evidence only. It cannot issue M2 Qualification or
production authorization.

## 9. Non-goals

- No database, OpenTelemetry collector, graph engine or online service.
- No FlawHypothesis, RepairAttempt, Evolver or Counterfactual Replay.
- No new dependency.
- No starter-pack, Codex Home or business-project change.
- No reuse of a failed generation's report as successor evidence.

