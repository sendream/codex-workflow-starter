# GHB r12 Formal Refreeze Recovery Design

## Decision

`r11` is permanently stopped evidence, not a partial formal freeze. Its
Producer A and Verifier-B commands reached RC=0, but the enclosing operator
wrapper then read a report field that the report contract does not contain.
The nonzero wrapper exit means that r11 runtime, state, and report bytes cannot
be extended into a handoff.

The successor is operational revision `r12`. It keeps active generation
`ghb-calibration-v2-g10` and leaves the benchmark implementation unchanged. It
does not run a model, issue an Attestation, establish M0, or unlock Phase 1B.

## Correct report-binding contract

The Phase1A report intentionally exposes only these source-binding facts:

```text
benchmark_head_commit
source_binding_digest
```

The detailed `source_binding` mapping is an in-memory Instrument Policy input.
It is independently checked during the Producer A / Verifier B lane and is
represented in the report by `digest_value(source_binding)`. An operator wrapper
must not read `report["source_binding"]`.

The r12 post-condition reconstructs the binding from a clean source checkout
with both independent binders and proves:

```text
Producer A unrelated_untracked_paths == []
Verifier B unrelated_untracked_paths == []
Producer A and Verifier B have identical head/tree/tracked paths
Verifier B head == report.benchmark_head_commit
digest_value(Verifier B binding) == report.source_binding_digest
digest_file(the unique Suite manifest) == report.suite_manifest_digest
Suite generation/head == report generation/head
```

This verifies the actual report contract without treating a digest-bearing
summary as an Instrument Policy container.

## Revision boundary

These r11 roots are immutable stopped evidence. They may not be removed,
modified, completed, replayed, bundled, or passed to a reviewer:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r11
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r11
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r11
```

The r12 execution begins only when all eight new roots are absent:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-evidence-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-source-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-a-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-b-r12
```

Immediately before r12, capture `refs/heads/main`. It must descend from the
path-scoped implementation commit and have no diff below
`experiments/generic-harness-benchmark/`; otherwise stop before output creation.
All r11 `/tmp` captures are historical and cannot be reused.

## Evidence and stop boundary

Before r12, exercise the repaired wrapper against the retained r11 report. It
must accept the genuine digest-shaped report and reject a forged binding digest.
That proves only wrapper schema correctness; it never upgrades r11.

r12 requires fresh current-generation preflight, fresh runtime binding,
zero-model `phase1a-v2`, fresh `verify-phase1a-v2`, byte-equal reports, the
binding reconstruction above, a new source bundle, and restrictive-umask
Producer/Verifier-B reopen/repack equality. Any nonzero result retains r12 as
failed evidence and ends the revision.

If mechanics pass, only a fresh isolated global-M0 review may follow. Even a
bounded local-unsigned PASS leaves:

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
```

## Non-goals

- No retry or completion of r11.
- No benchmark, schema, Authority, test, model, Task70, Attestation, or Phase1B change.
- No use of r10, r11, or `/tmp` output as source-bundle input.
- No claim of M0, Qualification, Adoption, or production safety.
