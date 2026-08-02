# GHB r14 Suite Contract Recovery Design

## Decision

`r13` is failed, non-formal evidence. Its fresh zero-model Producer A and
Verifier B runs wrote byte-identical formal reports, but the r13 operator
wrapper then duplicated the already-reviewed report/Suite binding logic and
looked up a non-existent `suite["suite_generation"]` key. The canonical Suite
field is `generation`; the wrapper therefore terminated with `KeyError`
before evidence, source, handoff, or repackage creation.

`r14` is the only successor. It keeps the active generation
`ghb-calibration-v2-g10` and benchmark implementation unchanged. It uses a
thin, ignored operator adapter over r12's reviewed
`validate_report_binding()` checker rather than copying Source Binding or
Suite parsing into another formal-run wrapper.

## Root cause and chosen boundary

The failure was not a Suite schema, source binding, Producer A, or Verifier B
failure. It came from duplicated operator-only parsing after the CLI pair had
already completed successfully:

```text
formal report -> copied r13 parser -> suite["suite_generation"] -> KeyError
```

The canonical r12 helper instead validates:

```text
report["generation"] == Suite["generation"]
report["benchmark_head_commit"] == Suite["benchmark_head_commit"]
recomputed A/B source binding == report["source_binding_digest"]
```

r14 therefore has exactly two operator responsibilities:

1. check r14-specific bounded report facts; and
2. call the canonical checker through `reconstruct_and_write()`.

It must not read a Suite JSON object, name a Suite field, compute a source
binding, or interpret any source-binding/Suite semantic itself. The adapter
does not change benchmark production code, schema, Authority, builder,
Evaluator A, or Verifier B.

## Revision boundary

All r10, r11, r12, and r13 roots are immutable historical or failed evidence.
They must not be rerun, amended, deleted, copied into r14 formal roots, or
used as r14 formal input. r13 may be read only by the ignored unit test that
demonstrates the canonical Suite field and adapter contract; it is never an
authority input.

Before formal execution, all fresh r14 roots must be absent:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-evidence-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-source-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-a-r14
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-b-r14
```

## Required sequence

1. Commit this design, its plan, and the synchronized root state. The clean
   commit is r14's only candidate source ref.
2. In ignored r14 space, prove the adapter uses the r12 checker and that the
   obsolete `suite_generation` field is absent from a real r13 Suite
   manifest. The test must reject forged source binding and Suite generation
   drift without writing an output result.
3. Run a fresh preflight from a Git-clean visible root: relevant
   current-generation tests, compile check, script syntax, repository
   self-check, diff check, and the immutable g9 baseline.
4. Under `umask 077`, create r14 runtime/state/report roots and execute
   Producer A and Verifier B exactly once. The three formal report byte
   streams must match. Check only r14 report facts locally, then call the
   thin adapter to reconstruct the binding result.
5. Only if step 4 succeeds, build r14 evidence, source bundle, Stage-C
   handoff, and fresh A/B repackage roots. Each consumer accepts the
   parser-issued non-empty `collections.abc.Mapping` contract.
6. Only if step 5 succeeds, request a bounded isolated review. A PASS can
   record handoff/review completion only; it cannot establish global M0,
   authorize an Attestation, or unblock Phase 1B.

## Non-goals

- No model call, Task70, Attestation publisher, Phase 1B, M1/M2,
  Qualification, Promotion, or production action.
- No changes to benchmark source, tests, schemas, Authority, source binders,
  Evaluator A, Verifier B, starter-pack, dependencies, branches, worktrees,
  business projects, or Codex Home.
- No reuse or repair of r10-r13 output.

## Safety invariants

Every nonzero formal command freezes r14 as failed evidence and requires a
new revision. A successful bounded operation still leaves:

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
phase1b_readiness=blocked
```
