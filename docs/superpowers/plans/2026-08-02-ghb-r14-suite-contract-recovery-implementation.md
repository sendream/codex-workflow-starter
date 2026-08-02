# GHB r14 Suite Contract Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` or
> `superpowers:executing-plans` to implement this plan task-by-task.

**Goal:** Complete one fresh, fail-closed r14 zero-model formal freeze and,
only if it succeeds, a reproducible Stage-C handoff plus bounded isolated
review without changing benchmark implementation authority.

**Architecture:** Keep the r14 formal-run shell wrapper deliberately thin.
It owns only fixed report-fact assertions and delegates all report/Suite and
Source Binding semantics to the existing r12 `validate_report_binding()`
checker through an ignored r14 adapter. This removes the duplicated parser
that caused r13's post-CLI `KeyError`.

**Tech stack:** Bash, Python standard library, existing GHB CLI, canonical
JSON/digest utilities, Git, `unittest`.

## Global constraints

- The user has authorized work on `main`; repository instructions prohibit a
  branch, worktree, dependency, business-project, or Codex Home change.
- Use `apply_patch` for all file edits. Require a clean visible Git root
  before every formal source-binding operation.
- r10-r13 roots are historical or failed evidence: never rerun, mutate,
  delete, or use them as r14 formal inputs.
- The only r13 use is an ignored read-only regression fixture proving the
  actual Suite field is `generation`; it does not authorize r14.
- The implementation commit remains `021ed4e0196d7149084f905453fae443510cf14e`.
  The r14 root commit must descend from it and have no benchmark-scoped diff.
- Fresh r14 output roots must use the exact names in the r14 design and be
  absent before Task 3 starts.
- Do not run a model, Task70, Attestation publisher, Phase 1B, M1/M2,
  Qualification, Promotion, or production action.
- All success paths preserve `global_m0_independent_established=false`,
  `attestation_allowed=false`, `phase1b_ready=false`, and
  `phase1b_readiness=blocked`.

---

### Task 1: Freeze r14 authority and state

**Files:**
- Create: `docs/superpowers/specs/2026-08-02-ghb-r14-suite-contract-recovery-design.md`
- Create: `docs/superpowers/plans/2026-08-02-ghb-r14-suite-contract-recovery-implementation.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Produces:** a committed r14 root ref and an active task ID:
`20260802-ghb-g10-attestation-authority-repair-task74-r14-suite-contract-recovery`.

- [ ] Write the r14 failure boundary: r13 stopped after A/B because its copied
  parser used `suite_generation`; every r13 root is failed/non-reusable.
- [ ] State that r14 delegates `generation`/source-binding validation to the
  existing r12 helper and makes no benchmark source change.
- [ ] Synchronize all three root state files to the r14 active ID and retain
  all M0/Attestation/Phase1B flags as false/blocked.
- [ ] Run
  `python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json`.
- [ ] Commit only the five tracked authority/state documents with
  `git commit -m "docs(ghb): plan r14 suite contract recovery"`.

### Task 2: TDD the thin report-binding adapter and wrapper boundary

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/test_r14_report_binding_runner.py`
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/r14_report_binding_runner.py`
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/test_r14_formal_script_contract.py`
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/task-3-r14-formal-run.sh`

**Consumes:** r12 `validate_report_binding()`.

**Produces:** `reconstruct_and_write(...) -> dict[str, str]` and a formal
shell wrapper that never parses a Suite JSON object itself.

- [ ] Write the adapter test first. It must demonstrate that a real retained
  r13 Suite has `generation` and lacks `suite_generation`, and must reject
  forged source binding and changed Suite generation without writing output.
- [ ] Run the adapter test before the adapter exists; expect import failure.
- [ ] Implement only `reconstruct_and_write()`: call
  `validate_report_binding()` and persist the returned canonical mapping with
  `write_once_json()`.
- [ ] Run the adapter test green using the explicit runner, r12, and r14
  `PYTHONPATH` directories.
- [ ] Write the wrapper-contract test before the wrapper exists; it must
  require `reconstruct_and_write(` and reject both
  `suite['suite_generation']` and direct Suite JSON parsing in the formal
  script.
- [ ] Run it red, then implement the wrapper and run both tests green.
- [ ] Run `bash -n` on the formal wrapper.

### Task 3: Run r14 preflight and one formal zero-model freeze

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/task-3-r14-preflight.sh`
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/task-3-r14-formal-run.sh`
- Create (ignored): `.agent-state/experiments/ghb-calibration-v2-g10-task74-{runtime-bundle,state,reports}-r14/`

**Consumes:** the committed r14 root, existing generation g10 Authority, the
thin adapter, and current-generation test suite.

**Produces:** fresh r14 runtime/state/report roots and
`r14-report-binding-check.json`; any nonzero result stops r14 permanently.

- [ ] Verify all eight r14 output roots and captures are absent, visible Git
  is clean, the implementation commit is an ancestor, and the benchmark diff
  is empty.
- [ ] Run the exact current-generation focused tests, `compileall`, shell
  syntax, source self-check, `git diff --check`, and immutable g9 baseline.
- [ ] Under `umask 077`, build and verify the runtime bundle/binding, execute
  `phase1a-v2` then `verify-phase1a-v2` once each, and install their stdout
  into the report root.
- [ ] Require byte equality of Producer A stdout, Verifier B stdout, and
  `phase1a-hardening-report.json`.
- [ ] Assert the fixed report facts: g10, implementation commit, zero model
  calls, 167 logical slots, 63 mutation slots, 95 vectors, zero unmapped
  runs, and every M0/Attestation/Phase1B flag false or blocked.
- [ ] Invoke `reconstruct_and_write()`; it alone reconstructs report/Suite
  binding. Do not read Suite JSON in the formal wrapper.

### Task 4: Build r14 evidence, source bundle, handoff, and A/B repackage

**Files:**
- Create (ignored): `.superpowers/sdd/2026-08-02-ghb-r14-suite-contract-recovery-implementation/task-4-r14-handoff.sh`
- Create (ignored): r14 evidence/source/handoff/repack roots
- Create (tracked only after success): metadata-only r14 handoff note under
  `docs/evidence/`

**Consumes:** r14-only formal roots plus the authorized static r53
pre-I2/profile/instructions files.

**Produces:** a deterministic Stage-C archive whose Producer A and Verifier B
repackages are byte-identical.

- [ ] Keep evidence-manifest specification outside the evidence root; its
  inventory contains exactly g9 baseline, g10 campaign, g10 verifier,
  Phase1A report, and final evidence manifest.
- [ ] Build a single-ref source bundle from the committed r14 root, use an
  offline checkout, and compare full tracked path/mode/blob inventory.
- [ ] Build Stage-C handoff from r14 output plus only the three authorized
  static r53 files.
- [ ] Open/repack once with Producer A and once with Verifier B in distinct
  0700 r14 roots. Each uses
  `require_logical_root_mapping(held.manifest['logical_root_digests'])`, not a
  concrete `dict` assertion.
- [ ] Require archive and manifest byte equality, then write a tracked note
  marked `handoff-ready/pending isolated review`; never call it M0,
  Attestation, or Phase1B readiness.

### Task 5: Bounded isolated review and Task74 closeout

**Files:**
- Create (ignored): an r14 isolated-review report/package
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Consumes:** completed r14 source, report, evidence, and handoff roots.

**Produces:** a bounded isolated verdict; only a no-C/H PASS may be recorded
as local-unsigned handoff/review completion.

- [ ] Give a fresh isolated reviewer the r14 archive/manifest, all r14 roots,
  binding result, and current source. It must reopen the handoff, rerun
  Verifier B, reconstruct source binding, check old revisions are stale, and
  assess only the all-eight-task handoff/global-M0 review contract.
- [ ] The reviewer must not treat project status strings as proof and must
  issue only `PASS`, `FAIL`, or `INCONCLUSIVE` with C/H/M findings.
- [ ] On `FAIL` or `INCONCLUSIVE`, preserve the report, mark Task74 blocked,
  and stop. On `PASS`, record the bounded handoff completion only; all
  downstream authorization flags remain false/blocked.

## Completion evidence

Task74 completes only after Tasks 1–5 have ledger entries, fresh r14 formal
and handoff artifacts exist, and the bounded isolated reviewer has produced
a no-C/H result. This proves only a reproducible r14 zero-model handoff
operation; it does not establish global M0 or authorize any downstream stage.
