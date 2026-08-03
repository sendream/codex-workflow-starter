# GHB r15 Opaque-Manifest Handoff Recovery Design

## Decision

`r14` is frozen failed evidence. Its fresh g10 Producer A / Verifier B
zero-model formal run, evidence root, source bundle, Stage-C archive, and
Producer-A repackage completed, but its Task 4 operator attempted to publish
`dict(held.manifest)` through canonical JSON. The parser deliberately exposes
nested immutable `MappingProxyType` values, so the post-repack capture failed
before Producer B could run. The r14 roots must never be rerun, amended,
deleted, copied into a successor, or consumed as r15 formal input.

`r15` is the only successor. It keeps the active generation
`ghb-calibration-v2-g10` and benchmark implementation unchanged. It removes
the architectural boundary violation rather than trying to recursively thaw
or serialize parser-owned manifest data.

## Root cause and chosen boundary

The repeated operator failures have a common cause: an operator wrapper
reinterpreted, transformed, or serialized a structured value owned by a
canonical parser. In r14 the precise failing path was:

```text
Stage-C parser-owned immutable manifest
  -> operator dict(held.manifest)
  -> canonical JSON writer
  -> nested MappingProxyType serialization error
```

The r15 boundary is deliberately narrower:

```text
parser-owned manifest remains opaque
  -> parser-issued scalar archive_digest + manifest_digest
  -> validated logical-root Mapping used only to obtain sorted root names
  -> canonical scalar capture
```

The r15 operator may use only:

- `held.archive_digest` / `result.archive_digest`;
- `held.manifest_digest` / `result.manifest_digest`;
- the r15 source-head scalar; and
- `require_logical_root_mapping(held.manifest["logical_root_digests"])` to
  read logical-root **names**.

It must not call `dict(held.manifest)`, deep-convert any part of the manifest,
read private parser state such as `_manifest_raw`, write the manifest through
`write_once_json()`, or create a second semantic serialization rule. The
repack equality proof is instead:

```text
original archive bytes == Producer-A archive bytes == Verifier-B archive bytes
AND original manifest_digest == Producer-A manifest_digest == Verifier-B manifest_digest
AND Producer-A scalar capture bytes == Verifier-B scalar capture bytes
```

Every archive already contains the canonical internal manifest. r15 therefore
does not need, and must not publish, raw manifest bytes outside that archive.

## Helper source sealing

The scalar helper is a deliberately tiny operator artifact, but a test in the
same ignored directory cannot by itself establish a non-circular trust root
for arbitrary future Python edits. r15 therefore uses a separate,
non-importing source verifier:

```text
r15_handoff_capture.py bytes
  -> SHA-256 compared to a fixed verifier-owned literal
  -> fail closed before any Stage-C A/B repackage
```

The verifier must not import the helper, accept an externally supplied
expected digest, or serialize any parser-owned value. It only reads the helper
as bytes, computes `sha256:<64 lower-hex>`, and rejects a mismatch. The
expected helper digest is frozen as:

```text
sha256:09654369896012e1b808d5ff692dcbf9cfc1792d0ff471e7f5cdb2c1f8391a4a
```

Task 4 invokes the verifier before it opens the Stage-C archive, writes its
scalar verification result outside formal roots, and records the verifier and
helper digests in the bounded handoff metadata. Any future helper byte change
requires a new reviewed successor; it cannot be silently admitted by r15.

This is a local operator-integrity control, not a signed trust root, M0
evidence, Attestation, or Phase 1B authorization. The bounded isolated review
must still inspect the verifier, the helper, and the Task 4 invocation.

## Revision boundary

All r10 through r14 output roots are immutable historical or failed evidence.
They cannot be rerun, deleted, changed, repaired in place, or used as formal
r15 input. r14 may be read only by an ignored regression test that proves the
failure mode; it never supplies a r15 formal artifact, source bundle, report,
archive, manifest, or logical-root value.

Before r15 formal execution, these eight fresh roots must be absent:

```text
.agent-state/experiments/ghb-calibration-v2-g10-task74-runtime-bundle-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-state-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-reports-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-evidence-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-source-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-handoff-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-a-r15
.agent-state/experiments/ghb-calibration-v2-g10-task74-repack-b-r15
```

The ignored r15 SDD capture directory is not a formal root and may contain
only r15 scalar captures, test records, and review reports.

## Required sequence

1. Commit this design, its TDD plan, and synchronized root state. That commit
   is r15's only candidate source root; it must descend from implementation
   commit `021ed4e0196d7149084f905453fae443510cf14e` and have no benchmark
   implementation diff.
2. In ignored r15 space, write RED tests for a scalar-only capture helper and
   its independent source verifier. The helper must accept a nested immutable
   root Mapping but publish only archive digest, manifest digest, source head,
   and sorted root names. The verifier must accept only the frozen helper
   bytes and reject a one-byte helper mutation without importing it.
3. From a clean visible Git root, run the fixed preflight and exactly one
   fresh zero-model Producer-A / Verifier-B formal freeze in the r15 runtime,
   state, and report roots. The report bytes must agree and every downstream
   authorization flag remains false or blocked.
4. Build fresh r15 evidence, source, and Stage-C handoff roots from r15-only
   formal inputs plus the existing authorized static r53 files. Repack once
   in each new r15 A/B root. Write A/B scalar captures through the new helper;
   compare archive bytes, manifest digests, and capture bytes.
5. Only if step 4 succeeds, request a bounded isolated handoff review. A PASS
   may record a local-unsigned r15 handoff proof only. It never establishes
   global M0, authorizes an Attestation, or unblocks Phase 1B.

## Non-goals

- No model call, Task70, Attestation publisher, Phase 1B, M1/M2,
  Qualification, Promotion, or production action.
- No benchmark source, schema, Authority, Stage-C parser, builder, Evaluator
  A, Verifier B, starter-pack, dependency, branch, worktree, business project,
  or Codex Home modification.
- No deep-copy helper, manifest exporter, generic serializer, database, or
  abstraction beyond the scalar capture needed for r15.

## Safety invariants

Any nonzero formal r15 command freezes every r15 root it created as failed
evidence and requires a later successor. A successful bounded r15 operation
still leaves:

```text
global_m0_independent_established=false
attestation_allowed=false
phase1b_ready=false
phase1b_readiness=blocked
```
