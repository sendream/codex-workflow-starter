# GHB r13 Repack Mapping Recovery Design

## Decision

`r12` is failed, non-formal evidence. Its fresh zero-model Phase1A and
report-binding checks completed, but the Stage-C operator wrapper terminated
before either repackage because it required a parser-issued immutable mapping
to be a concrete `dict`.

`r13` is the only successor. It keeps active generation
`ghb-calibration-v2-g10` and the benchmark implementation unchanged. It does
not run a model, issue an Attestation, establish M0, or unblock Phase 1B.

## Root cause and consumer contract

Both Stage-C parsers validate a canonical JSON manifest and then publish it as
an immutable `MappingProxyType`. Their public `manifest` property is typed as
`Mapping[str, object]`; therefore the nested `logical_root_digests` value is a
non-empty `collections.abc.Mapping`, not a `dict`.

The r12 operator wrapper checked:

```python
assert isinstance(roots, dict) and roots
```

This is false for a valid parser-issued handoff. The r13 wrapper must instead
use:

```python
from collections.abc import Mapping

assert isinstance(roots, Mapping) and roots
```

This does not weaken the manifest contract: Producer A and Verifier B already
reject an empty, incomplete, extra-key, or wrong-digest JSON mapping before it
is frozen. r13 does not modify those production parsers or convert the
manifest back to a mutable object.

## Revision boundary

Every r12 root is immutable failed evidence and must not be removed, rerun,
extended, copied into r13, or provided as r13 review input:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-evidence-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-source-r12
.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r12
```

Before r13 starts, all eight new roots must be absent:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-evidence-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-source-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-a-r13
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-b-r13
```

The only r12 use permitted by this design is a read-only ignored regression
fixture proving the parser contract. It is not an r13 authority input.

## Required r13 sequence

1. Commit this design, its implementation plan, and root state before source
   binding; record the resulting clean `refs/heads/main` root commit.
2. From that clean root, rerun the current-generation 92-test preflight,
   compile check, shell syntax check, repository self-check, diff check, and
   immutable g9 baseline.
3. Create fresh r13 runtime/state/report roots and run Producer A then
   Verifier B exactly once. Require byte equality of their canonical report.
4. Reconstruct the report binding with both source binders and require the
   g10 report to retain zero model calls and all M0/Attestation/Phase1B flags
   false or blocked.
5. Build evidence, source bundle, and Stage-C handoff only from r13 roots and
   authorized static review files. Independently reopen/repack with A and B
   from distinct restrictive-permission roots, using the Mapping contract.
6. Only after all equality checks pass, write metadata stating
   `handoff-ready/pending isolated review`. A separate bounded reviewer may
   assess the new handoff, but a PASS still does not establish global M0,
   authorize an Attestation, or permit Phase 1B.

Any nonzero exit freezes r13 as failed evidence and requires a new revision.

## Non-goals

- No benchmark, schema, Authority, source-binder, evaluator, verifier, or
  test change.
- No reuse of r10, r11, or r12 output as r13 formal input.
- No Task70, Attestation publisher, model call, Phase 1B, Qualification,
  Promotion, or production action.
