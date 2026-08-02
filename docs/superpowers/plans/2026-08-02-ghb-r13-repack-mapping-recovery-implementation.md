# GHB r13 Repack Mapping Recovery Implementation Plan

> Execute in the current repository only. The user has authorized work on
> `main`; repository rules prohibit creating a branch or worktree. All r13
> runtime output is ignored and must remain outside Git.

**Goal:** Replace r12's invalid concrete-`dict` operator assertion with the
published read-only `Mapping` contract, then perform one wholly fresh r13
zero-model source freeze and bounded handoff review.

## Global constraints

- Treat r10, r11, and r12 output as historical or failed; never rerun, amend,
  delete, or use it as r13 formal input.
- Do not modify benchmark production code, tests, schemas, Authority,
  starter-pack, business projects, Codex Home, dependencies, branches, or
  worktrees.
- Use `apply_patch` for edits. Require a Git-clean visible root before every
  formal source-binding operation. Ignored `.agent-state` and SDD artifacts
  are permitted.
- Do not run a model, Task70, Attestation publisher, Phase 1B, M1/M2,
  Qualification, Promotion, or production action.
- A passing r13 and a bounded reviewer PASS leave
  `global_m0_independent_established=false`, `attestation_allowed=false`, and
  `phase1b_ready=false`.

## Task 1 — Freeze r13 recovery authority

1. Record r12's exact stopped point: evidence/source/handoff may exist, but
   no r12 repackage was run because the `dict` assertion failed before
   `repack()`.
2. Add this r13 design/plan and synchronize the three root state files to the
   r13 active ID.
3. Commit the tracked documents before any r13 source binding. The resulting
   root commit is the only candidate source ref for r13.

## Task 2 — TDD the Mapping consumer boundary

1. In ignored r13 SDD space, add a failing test that opens the retained r12
   handoff read-only with Producer A and Verifier B, proves both nested
   `logical_root_digests` values are non-`dict` `Mapping` objects, and expects
   the r13 consumer helper to accept them.
2. Implement the minimal helper: accept only non-empty
   `collections.abc.Mapping`; leave manifest key/value validation to the
   parsers that already enforce it.
3. Run the ignored test green and retain the independent read-only review.

## Task 3 — Fresh r13 preflight and Phase1A

1. Require all eight r13 roots absent, a clean visible Git root, and no
   benchmark-scoped diff between the active implementation commit and the
   current root commit.
2. Run the exact current-generation 92-test focus, compileall, shell syntax,
   workflow self-check, diff check, and immutable g9 baseline. Stop before
   output creation on any nonzero exit.
3. Under `umask 077`, create new r13 runtime/state/report roots; execute
   `phase1a-v2` then `verify-phase1a-v2` exactly once; capture both stdout and
   require those reports plus the formal report to be byte-identical.
4. Run the existing report-binding checker. Require g10, 167 logical slots,
   63 mutation slots, 95 vectors, zero model calls, zero unmapped runs, and
   every M0/Attestation/Phase1B state false or blocked.

## Task 4 — Fresh source, evidence, handoff, and A/B repack

1. Build r13 evidence from r13 output only. Keep the evidence-manifest
   specification outside the evidence root so its JSON does not invalidate
   the evidence inventory.
2. Build and verify a single-ref source bundle from the committed r13 root;
   independently clone/checkout and compare its full tracked inventory.
3. Build the Stage-C handoff from r13 output and only authorized static r53
   review files. Open/repack it once through Producer A and once through
   Verifier B in distinct 0700 roots.
4. Each opener must verify the implementation commit and use
   `require_logical_root_mapping(held.manifest['logical_root_digests'])`.
   Require A/B archive and manifest byte equality. Only then create a tracked
   metadata-only handoff note and synchronize root status.

## Task 5 — Bounded isolated review and Task74 closeout

1. Give a fresh isolated reviewer the r13 source archive, manifest, all r13
   report/state/runtime/evidence roots, report-binding result, and current
   source checkout. The reviewer must not treat project gate strings as proof.
2. It must independently reopen the handoff, rerun Verifier B, reconstruct
   source binding, prove r10/r11/r12 are stale or failed, and assess the
   all-eight-task global-M0 review contract. It may issue only a local,
   unsigned review record on a no-C/H result.
3. On any FAIL or INCONCLUSIVE, retain the reviewer report and stop. On PASS,
   record only bounded handoff/review completion; do not emit an Attestation
   or flip M0/Phase1B flags.

## Completion evidence

Task74 is complete only after Tasks 1–5 have fresh ledger entries and all
pre-I2 authority flags remain false/blocked. It proves only r13 source and
handoff reproducibility plus a bounded isolated review, not broader benchmark
validity or deployment readiness.
