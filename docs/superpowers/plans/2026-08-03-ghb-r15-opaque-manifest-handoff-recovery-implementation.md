# GHB r15 Opaque-Manifest Handoff Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete one fresh, fail-closed g10 r15 zero-model formal freeze and
one scalar-only Stage-C A/B handoff recovery without serializing a
parser-owned manifest.

**Architecture:** The formal wrapper remains thin and reuses the r12 report
binding adapter. A new ignored r15 helper owns only canonical scalar capture:
archive digest, manifest digest, source head, and sorted logical-root names.
The Stage-C parser keeps its immutable manifest private. Archive and manifest
equality are proven by A/B repack bytes and parser-issued scalar digests, not
by copying manifest data through an operator. A separate non-importing verifier
fail-closes Task 4 if the frozen helper source bytes drift.

**Tech Stack:** Bash, Python standard library, existing GHB CLI, canonical
JSON/digest helpers, Git, `unittest`.

## Global Constraints

- The user authorized work on `main`; do not create a branch, worktree,
  dependency, business-project, or Codex Home change.
- Use `apply_patch` for all edits. Do not force-add ignored `.superpowers/sdd`
  files; SDD reports and helper scripts remain ignored.
- r10-r14 roots are immutable historical or failed evidence. Do not rerun,
  mutate, delete, copy, or use them as r15 formal inputs.
- The implementation commit remains `021ed4e0196d7149084f905453fae443510cf14e`.
  The r15 root commit must descend from it and have no
  `experiments/generic-harness-benchmark` diff.
- Fresh output roots must use the eight exact r15 names in the r15 design and
  be absent before Task 3 starts.
- Operator code may never serialize or deep-convert `held.manifest`, access
  `_manifest_raw`, or publish `logical_root_digests` values. It may consume
  only parser-issued archive/manifest digest scalars and sorted root names.
- The r15 helper source digest is frozen as
  `sha256:09654369896012e1b808d5ff692dcbf9cfc1792d0ff471e7f5cdb2c1f8391a4a`.
  Its independent verifier must read helper bytes only, must not import the
  helper or accept an external expected digest, and Task 4 must invoke it
  before opening a Stage-C archive.
- No model, Task70, Attestation publisher, Phase 1B, M1/M2, Qualification,
  Promotion, or production action. All M0/Attestation/Phase1B flags stay
  false/blocked even after a bounded review PASS.

---

### Task 1: Freeze r15 authority, state, and opaque-manifest contract

**Files:**
- Create: `docs/superpowers/specs/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-design.md`
- Create: `docs/superpowers/plans/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Produces:** a committed r15 root ref and active task ID:
`20260803-ghb-g10-attestation-authority-repair-task74-r15-opaque-manifest-handoff-recovery`.

- [ ] **Step 1: Record the r14 stop boundary.** State that r14 Producer A
  completed archive repack but failed when `dict(held.manifest)` reached the
  canonical JSON writer; Producer B never ran, so all r14 roots are failed
  non-reusable evidence.
- [ ] **Step 2: Freeze the scalar-only interface.** Specify
  `write_repack_capture(output_path, archive_digest, manifest_digest,
  source_head, logical_root_digests) -> dict[str, object]`; its canonical
  output has exactly `archive_digest`, `logical_root_names`,
  `manifest_digest`, and `source_head`.
- [ ] **Step 3: Synchronize root state.** Make r15 the sole active route and
  preserve the four false/blocked authorization flags.
- [ ] **Step 4: Validate and commit.** Run:

  ```bash
  python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
  git diff --check
  git add task_plan.md findings.md progress.md \
    docs/superpowers/specs/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-design.md \
    docs/superpowers/plans/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation.md
  git commit -m "docs(ghb): plan r15 opaque handoff recovery"
  ```

### Task 2: TDD the parser-opaque scalar capture boundary

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/test_r15_handoff_capture_contract.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/r15_handoff_capture.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/test_r15_handoff_capture_verifier.py`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/r15_handoff_capture_verifier.py`

**Interfaces:**

```python
def write_repack_capture(
    *, output_path: Path, archive_digest: str, manifest_digest: str,
    source_head: str, logical_root_digests: object,
) -> dict[str, object]: ...
```

It imports `require_logical_root_mapping()` from the r13 ignored helper, uses
only root keys, and delegates bytes to `shared.canonical.write_once_json()`.

The independent verifier exposes:

```python
EXPECTED_HELPER_SOURCE_DIGEST = "sha256:09654369896012e1b808d5ff692dcbf9cfc1792d0ff471e7f5cdb2c1f8391a4a"

def verify_helper_source(*, helper_path: Path) -> dict[str, str]: ...
```

It must not import `r15_handoff_capture`, accept an expected-digest argument,
or inspect parser-owned structures.

- [ ] **Step 1: Write the failing contract test.** Build a nested
  `MappingProxyType` root map. The test must assert that the helper accepts it,
  writes only four scalar/list fields, excludes nested values and
  `logical_root_digests`, validates `sha256:<64 lower-hex>` digests and a
  40-lower-hex head, and produces byte-identical captures for identical A/B
  scalar inputs. It must statically reject `dict(held.manifest)`,
  `_manifest_raw`, deep conversion, and manifest serialization in r15 code.
- [ ] **Step 2: Run RED.**

  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 \
    .superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/test_r15_handoff_capture_contract.py
  ```

  Expected: import failure because `r15_handoff_capture.py` does not exist.
- [ ] **Step 3: Implement the minimum helper.** Validate only the four
  scalar inputs and Mapping contract. Sort root names, never root values, then
  call `write_once_json(output_path, capture)`.
- [ ] **Step 4: Run GREEN.** Re-run the contract test with explicit r13/r15
  `PYTHONPATH`. Add no generic serializer or parser change.
- [ ] **Step 5: Add the independent source-verifier RED/GREEN cycle.** First
  write a missing-module test that expects the exact frozen digest, an
  unmodified helper pass, a one-byte copied-helper mismatch rejection, and no
  helper import/expected-digest override. Then implement only byte hashing and
  fixed-literal comparison; run both helper and verifier tests green. Do not
  turn the verifier into a generic AST evaluator.

### Task 3: Preflight and fresh r15 zero-model formal freeze

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/task-3-r15-preflight.sh`
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/task-3-r15-formal-run.sh`
- Create (ignored): `.agent-state/experiments/ghb-calibration-v2-g10-task74-{runtime-bundle,state,reports}-r15/`

**Consumes:** the committed, current r15 authority root, g10 Authority, the r12 thin
report-binding adapter, and current-generation checks.

**Produces:** fresh r15 runtime/state/report roots and an r15 report-binding
result. Any nonzero formal result freezes r15; do not edit/re-run it.

- [ ] **Step 1: Write a failing preflight contract test.** It must reject a
  present r15 root, a dirty visible Git root, a benchmark diff from
  `021ed4e…`, or a non-descendant source commit.
- [ ] **Step 2: Implement the minimal preflight.** Verify eight roots absent,
  clean visible Git, ancestor/no-benchmark-diff constraints, current focused
  tests, `compileall`, shell syntax, self-check, diff check, and immutable g9
  baseline.
- [ ] **Step 3: Execute the one formal run under `umask 077`.** Build the
  runtime/source binding, run `phase1a-v2` and `verify-phase1a-v2` exactly
  once each, retain stdout in r15 reports, require Producer/Verifier/report
  byte equality, assert g10/`021ed4e…`/0 model calls/167 slots/63 mutation
  slots/95 vectors/0 unmapped, and call only the r12 report-binding adapter.
- [ ] **Step 4: Verify the bounded result.** Re-run read-only report facts,
  check false/blocked authorization fields, and write the Task 3 report.

### Task 4: Fresh r15 Stage-C handoff and scalar A/B repack proof

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-03-ghb-r15-opaque-manifest-handoff-recovery-implementation/task-4-r15-handoff.sh`
- Create (ignored): r15 evidence/source/handoff/repack roots and scalar capture files
- Create (tracked only after success): metadata-only r15 handoff note under `docs/evidence/`

**Consumes:** r15-only runtime/state/report roots, the r15 scalar capture
helper, and only the authorized static r53 pre-I2/profile/instruction files.

**Produces:** Stage-C archive, two byte-identical repacks, and two
byte-identical scalar captures without manifest serialization.

- [ ] **Step 1: Write failing script and capture tests.** Require an external
  evidence-manifest specification; both A/B consumers must call
  `require_logical_root_mapping()` and `write_repack_capture()`; reject
  `dict(held.manifest)`, raw manifest access, and non-r15 input/output roots.
- [ ] **Step 2: Implement the thin handoff script.** Build exactly five
  evidence files, a single-ref r15 source bundle rooted at the frozen current
  r15 authority commit used by Task 3,
  an offline checked inventory, and a Stage-C archive. Producer A/B may read
  only the parser-issued digest scalars and root-name Mapping keys.
- [ ] **Step 2a: Fail-close the helper before any archive open.** Invoke
  `r15_handoff_capture_verifier.py --helper <r15 helper path>` before Producer
  A opens the archive. Persist only its expected/actual helper digest result
  outside formal roots; do not add a manifest or root value to that result.
- [ ] **Step 3: Execute once.** In distinct mode-0700 r15 A/B roots, reopen
  and repack. Require archive bytes and manifest digest equality; write
  scalar captures; require their canonical JSON bytes equal. Do not write raw
  manifests or values anywhere.
- [ ] **Step 4: Publish only metadata after success.** Commit an r15 handoff
  note stating `handoff-ready/pending isolated review`; retain all
  authorization flags false/blocked.

### Task 5: Bounded isolated review and Task74 closeout

**Files:**
- Create (ignored): r15 isolated-review package and report
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Consumes:** completed r15 formal, evidence, source, handoff, A/B repack,
and scalar-capture roots.

**Produces:** `PASS`, `FAIL`, or `INCONCLUSIVE` for the r15 handoff boundary.

- [ ] **Step 1: Give a fresh isolated reviewer r15 only.** It must reopen the
  archive, rerun Verifier B, reconstruct source binding, compare A/B archive,
  manifest digest, and scalar captures, reject r10-r14 reuse, and issue C/H/M
  findings without accepting project status strings as proof.
- [ ] **Step 2: Preserve stop semantics.** On `FAIL` or `INCONCLUSIVE`, mark
  Task74 blocked and stop. On no-C/H `PASS`, record only local-unsigned
  handoff/review completion; never claim global M0, Attestation, or Phase 1B.

## Completion evidence

Task74 completes only after Tasks 1–5 have clean ledger entries, all r15
formal/handoff roots exist, both fresh A/B repacks and their scalar captures
are byte-identical, and a bounded isolated reviewer has no C/H finding. This
is only a reproducible r15 zero-model handoff proof.
