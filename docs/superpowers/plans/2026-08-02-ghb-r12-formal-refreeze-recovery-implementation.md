# GHB r12 Formal Refreeze Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Correct the stopped r11 report-wrapper assertion, perform one fresh r12 zero-model freeze from a clean root, then obtain a bounded isolated global-M0 review without granting downstream authority.

**Architecture:** This is an operational recovery, not a benchmark change. An ignored test-first report-binding checker reconstructs the authority binding with both existing independent binders and compares its canonical digest to the bounded report. A new r12 namespace performs the whole freeze; r11 remains immutable stopped evidence.

**Tech Stack:** Python 3 standard library, existing GHB Producer A/Verifier B, Git, canonical JSON digests, shell, existing Phase1A CLI.

## Global Constraints

- Do not run a model, Task70, Attestation publisher, Phase1B, M1/M2, Qualification, Promotion, or production action.
- Do not modify r11, r10, g9 baseline, benchmark code, tests, Authority, schemas, starter-pack, business projects, Codex Home, branches, worktrees, dependencies, or services.
- Use `apply_patch` for every file edit. r12 state is ignored and never staged.
- Run only from a Git-clean visible root. Ignored `.agent-state` is permitted.
- A failed r12 root is retained and never rerun in place.
- A passing r12 and bounded review still leave M0, Attestation, and Phase1B false/blocked.

---

### Task 1: Test and implement the report-binding post-condition

**Files:**
- Create ignored: `.superpowers/sdd/2026-08-02-ghb-r11-reproducible-source-binding-implementation/r12_report_binding_check.py`
- Create ignored: `.superpowers/sdd/2026-08-02-ghb-r11-reproducible-source-binding-implementation/test_r12_report_binding_check.py`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: repository root, benchmark root, report path, state root, expected generation, expected implementation commit.
- Produces: `validate_report_binding(...) -> dict[str, str]`, or an `AssertionError` on any false binding fact.

- [ ] **Step 1: Write a failing test before the helper exists**

Create a unittest that imports `validate_report_binding` from the planned helper, uses retained r11 report/state only as a schema fixture, and asserts that changing `source_binding_digest` to `sha256:` plus 64 zeroes raises `AssertionError`.

Run: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=experiments/generic-harness-benchmark/runner:.superpowers/sdd/2026-08-02-ghb-r11-reproducible-source-binding-implementation python3 -m unittest .superpowers/sdd/2026-08-02-ghb-r11-reproducible-source-binding-implementation/test_r12_report_binding_check.py -v`

Expected: import failure because the helper does not exist. Record exact RED output in this plan's SDD ledger; do not alter r11 bytes.

- [ ] **Step 2: Commit the tracked r12 contract before clean-binding execution**

Update root state with the r11 stopped/r12 successor boundary, then commit the tracked design, plan, and root status files. This is a clean-checkpoint prerequisite: both binders reject visible untracked docs, so the genuine r11 schema probe must run only after this commit.

Commit only tracked design/plan/root files using `git add docs/superpowers/specs/2026-08-02-ghb-r12-formal-refreeze-recovery-design.md docs/superpowers/plans/2026-08-02-ghb-r12-formal-refreeze-recovery-implementation.md task_plan.md findings.md progress.md && git commit -m "docs(ghb): plan r12 formal refreeze recovery"`.

- [ ] **Step 3: Implement the minimal helper**

Implement:

```python
def validate_report_binding(
    *, repo_root: Path, benchmark_root: Path, report_path: Path,
    state_root: Path, expected_generation: str,
    expected_implementation_commit: str,
) -> dict[str, str]:
    ...
```

Load one report; locate exactly one `suite--*.json` whose raw SHA-256 equals `report["suite_manifest_digest"]`; call both `observe_benchmark_source_binding` and `recompute_benchmark_source_binding`; require empty untracked lists, identical head/tree/tracked paths, report/Suite generation and head agreement, expected implementation agreement, and `digest_value(B_binding) == report["source_binding_digest"]`. Return only stable path/digest identifiers. Do not read `report["source_binding"]` and do not mutate state.

- [ ] **Step 4: Verify GREEN and retained-r11 schema behavior**

Run the test again, then call the helper against genuine r11 state/report. It must return zero. This proves corrected wrapper semantics only; r11 remains `stopped/non-formal`.

- [ ] **Step 5: Append exact RED/GREEN evidence to the SDD ledger**

Record the import-failure RED command, clean-checkpoint commit, GREEN command, report path, and unchanged SHA-256. No tracked state claim may say that r11 became formal.

### Task 2: Review r12 recovery contract

**Files:**
- Review: Task 1 report, retained r11 report/state, and Task 1 tracked diff.

**Interfaces:**
- Consumes: r11 stopped reason and r12 checker.
- Produces: task-scoped separate spec and quality verdicts.

- [ ] **Step 1: Dispatch an isolated reviewer**

The reviewer must establish from source and retained r11 artifacts that r11 cannot be reused, the helper never reads a nonexistent report field, a forged binding digest is rejected, both independent binders plus Suite raw digest are checked, and tracked docs do not imply downstream authorization.

- [ ] **Step 2: Resolve all Critical, High, and Medium findings**

Do not create r12 output roots until review is Spec PASS and Quality PASS.

### Task 3: Create fresh r12 zero-model Phase1A namespace

**Files:**
- Create ignored: all eight `...task74-*-r12` roots named in the r12 design.
- Create ignored: fresh 0700 stdout captures under r12 report root.

**Interfaces:**
- Consumes: committed Task 1 root, current `refs/heads/main`, active g10 authority, and new empty r12 roots.
- Produces: fresh r12 runtime/state/report bytes plus valid checker output.

- [ ] **Step 1: Freeze clean source identity before output creation**

Capture `ROOT_COMMIT=$(git rev-parse refs/heads/main)`. Obtain `IMPL_COMMIT` with `observe_benchmark_source_binding` on the real root. Require empty `git status --porcelain=v1 --untracked-files=all`, `git merge-base --is-ancestor "$IMPL_COMMIT" "$ROOT_COMMIT"` RC=0, `git diff --quiet "$IMPL_COMMIT".."$ROOT_COMMIT" -- experiments/generic-harness-benchmark` RC=0, a 40-character implementation commit, and all eight r12 roots absent using `test ! -e`.

- [ ] **Step 2: Run pre-freeze gates**

Run the exact current-generation 92-test focused suite, `compileall`, `bash -n starter-pack/scripts/verify-workflow-self-check.sh`, repository self-check, `git diff --check`, and immutable g9 baseline recorded in `r11-freeze-recipe-recon.md`. Any nonzero exits before formal r12 output.

- [ ] **Step 3: Build runtime and execute A then B once**

Under `umask 077`, build fresh runtime binding through normal CLI Authority sources; create runtime/state/report roots at 0700; execute `phase1a-v2`, then `verify-phase1a-v2`, each once. Capture each stdout to fresh r12 files. Require A stdout, B stdout, and formal report byte equality.

- [ ] **Step 4: Apply corrected post-condition**

Run `validate_report_binding` against r12. Require g10, report head equal to `IMPL_COMMIT`, zero model calls, 167 logical slots, 63 mutation slots, 95 vectors, zero unmapped runs, and all pre-I2 flags false. Write checker output into r12 report root and record SHA-256. Failure stops r12 before source/handoff.

### Task 4: Build r12 source evidence and Stage-C handoff

**Files:**
- Create ignored: r12 evidence, source, handoff, repack-A, and repack-B roots.
- Create: `docs/evidence/2026-08-02-ghb-g10-r12-source-binding-remediation.md`
- Modify: `task_plan.md`, `findings.md`, `progress.md`

**Interfaces:**
- Consumes: only fresh r12 output and the three static task68-handoff-r53 files authorized by `r11-freeze-recipe-recon.md`.
- Produces: source-complete r12 handoff and tracked metadata-only note.

- [ ] **Step 1: Generate r12 source bundle**

Use current clean `refs/heads/main` as sole source ref. Verify each tracked path, Git-tree mode, and blob; record root/implementation commit, archive, manifest, inventory digests, and file count.

- [ ] **Step 2: Independently reopen and repack**

Run Producer A and Verifier B from separate new 0700 roots under `umask 077`. Require identical archive and manifest bytes and no mutation of original r12 roots during either reopen/repack.

- [ ] **Step 3: Write metadata only after equality passes**

The tracked note lists commands, roots, SHA-256 values, authorization flags, and r11 stopped status. It says only `handoff-ready/pending isolated review`, never M0/Attestation/Phase1B pass. Commit with `git add docs/evidence/2026-08-02-ghb-g10-r12-source-binding-remediation.md task_plan.md findings.md progress.md && git commit -m "docs(ghb): hand off r12 clean source freeze"`.

### Task 5: Obtain new isolated global-M0 review

**Files:**
- Create ignored: reviewer-owned 0700 staging root.
- Create tracked only on PASS: `docs/evidence/2026-08-02-ghb-g10-r12-global-m0-review-record.json`

**Interfaces:**
- Consumes: r12 source archive, manifest, fresh report/state/runtime, report-binding checker result, and active source tree.
- Produces: PASS record or fail-closed report; never an Attestation.

- [ ] **Step 1: Dispatch fresh isolated reviewer without producer context**

It must reopen r12 under restrictive permissions, rerun Verifier B, reconstruct source binding from source bundle/current source, prove r11 stale, and verify all-eight-task global-M0 review contract. It must not accept project Gate status as proof.

- [ ] **Step 2: Apply result boundary**

Only all-binding/no-C-H PASS creates local-unsigned record. Regardless of result preserve M0=false, Attestation=false, Phase1B=false. On FAIL/INCONCLUSIVE retain report and stop. On PASS mark Task74 complete as bounded source-reproducibility repair; do not start Task70.

## Completion audit

Complete only when all five tasks have ledger entries and fresh evidence. This proves no more than clean source reproducibility and bounded isolated review for g10; it does not issue Attestation or establish global M0.
