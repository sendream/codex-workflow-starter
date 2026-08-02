# GHB r11 Reproducible Source Binding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Eliminate environment-dependent untracked-path data from formal Phase1A source bindings, preserve the failed r10 evidence safely, and rebuild only a clean, independently reviewable r11 handoff.

**Architecture:** Producer A and Verifier B remain independently implemented. They both reject any nonignored Git status untracked entry before source-binding canonicalization. The existing result field remains present but is empty for every valid binding. Operational evidence is copied to ignored historical storage before it is removed from the visible root; r11 is then re-frozen from a clean new commit rather than patching r10.

**Tech Stack:** Python 3 standard library, Git, JSON/JSONL canonical digests, existing Phase1A CLI, Verifier B, shell smoke scripts, unittest.

## Global Constraints

- Do not run a model, Phase 1B, M1/M2, Qualification, Promotion, production action or Attestation publisher.
- Do not overwrite or mutate r10 formal state, report, runtime, source bundle, handoff or failure review.
- Keep g9 immutable baseline bytes unchanged.
- Do not add dependencies, branches, worktrees, services, starter-pack or business-project changes.
- Use only a clean repository for the r11 formal freeze; ignored runtime directories remain permitted because Git does not report them.
- Before any completion claim, execute the specified fresh command and record the actual exit status and digest.

## File structure

| Path | Responsibility |
| --- | --- |
| runner/calibration/source_binding_v2.py | Producer A’s clean-source observation. |
| runner/verifier/source_binding_b.py | Verifier B’s independent recomputation. |
| tests/test_source_binding_v2.py | A-side rejection and ignored-runtime regression. |
| tests/test_source_binding_b_v2.py | B-side matching rejection regression. |
| .agent-state/experiments/ghb-calibration-v2-g10-task74-r10-failure/ | Ignored archival copy and integrity metadata for the stale r8 record. |
| docs/evidence/20260802-ghb-g10-r11-source-binding-remediation.md | Tracked, exact r11 operational handoff after fresh execution. |
| task_plan.md, findings.md, progress.md | Current state only; r10 is historical FAIL and r11 remains blocked pending independent review. |

---

### Task 1: Freeze the A/B fail-closed regression

**Files:**
- Modify: experiments/generic-harness-benchmark/tests/test_source_binding_v2.py
- Modify: experiments/generic-harness-benchmark/tests/test_source_binding_b_v2.py

**Interfaces:**
- Consumes: observe_clean_source_binding(repo_root, tracked_paths) and recompute_benchmark_source_binding(repo_root, benchmark_root).
- Produces: tests that prove visible untracked state cannot be canonicalized.

- [ ] **Step 1: Replace the obsolete A-side acceptance test with two explicit cases**

~~~python
def test_ignored_runtime_state_does_not_drift_binding(self):
    runtime = self.root / ".agent-state"
    runtime.mkdir()
    (runtime / "run.json").write_text("{}\n")
    binding = observe_clean_source_binding(self.root, self.paths)
    self.assertEqual(binding.unrelated_untracked_paths, ())

def test_visible_untracked_repository_state_is_rejected(self):
    (self.root / "notes.txt").write_text("review note\n")
    with self.assertRaisesRegex(SourceBindingError, "untracked repository state"):
        observe_clean_source_binding(self.root, self.paths)
~~~

- [ ] **Step 2: Add the matching independent B-side test**

~~~python
def test_visible_untracked_repository_state_is_rejected(self):
    (self.root / "notes.txt").write_text("review note\n")
    with self.assertRaisesRegex(
        source_binding_b.SourceBindingVerificationError,
        "untracked repository state",
    ):
        source_binding_b.recompute_benchmark_source_binding(
            self.root, self.root / "bench"
        )
~~~

- [ ] **Step 3: Run RED before production changes**

Run:

~~~bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_source_binding*_v2.py' -v
~~~

Expected: the two new visible-untracked tests fail because current code accepts notes.txt; pre-existing tests remain otherwise green.

- [ ] **Step 4: Commit the RED tests only**

~~~bash
git add experiments/generic-harness-benchmark/tests/test_source_binding_v2.py \
  experiments/generic-harness-benchmark/tests/test_source_binding_b_v2.py
git commit -m "test(ghb): require clean formal source binding"
~~~

### Task 2: Make both independent binders reject visible untracked state

**Files:**
- Modify: experiments/generic-harness-benchmark/runner/calibration/source_binding_v2.py
- Modify: experiments/generic-harness-benchmark/runner/verifier/source_binding_b.py
- Test: the two source-binding test modules from Task 1.

**Interfaces:**
- observe_clean_source_binding(...) returns ObservedSourceBinding, with unrelated_untracked_paths empty on every success.
- recompute_benchmark_source_binding(...) returns a mapping, with unrelated_untracked_paths empty on every success.

- [ ] **Step 1: Implement the smallest A-side rejection branch**

In the status == ?? branch, preserve the existing selected-tree error for a bound path and otherwise raise instead of appending:

~~~python
if status == "??":
    if path in bound or _inside_bound_tree(path, paths):
        raise SourceBindingError(f"untracked source: {path}")
    raise SourceBindingError(f"untracked repository state: {path}")
~~~

Remove the success-path accumulation; construct the dataclass with unrelated_untracked_paths=().

- [ ] **Step 2: Implement the independent B-side rejection branch**

In recompute_benchmark_source_binding, preserve the benchmark-prefix error and otherwise raise independently:

~~~python
if status == "??":
    if _under_prefix(path, prefixes):
        raise SourceBindingVerificationError(
            f"untracked benchmark source: {path}"
        )
    raise SourceBindingVerificationError(
        f"untracked repository state: {path}"
    )
~~~

Remove B-side accumulation and return unrelated_untracked_paths as an empty list. Do not import A-side code, shared business helpers, or a common status predicate.

- [ ] **Step 3: Run GREEN and regression checks**

Run the Task 1 command, then:

~~~bash
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 -m unittest discover \
  -s experiments/generic-harness-benchmark/tests \
  -p 'test_phase1a_v2.py' -v

python3 -m compileall -q experiments/generic-harness-benchmark/runner
git diff --check
~~~

Expected hard gate: source-binding tests, compileall and diff check return zero. The original in-tree untracked-source test still exercises the specific error, while the new root file exercises the general closure error.

The legacy `test_phase1a_v2.py` command is still required as a characterization command, but it is not a hard gate for this two-binder patch: its frozen g9 fixture currently fails before source binding against active g10 catalog/runtime/generation contracts. Record every failing test name and root exception. At this point the only permitted new source-binding error is the one visible stale record named in Task 4. Any additional failure, a different root exception, or a second source-binding traceback stops the plan. Task 4 must then establish a clean root, and Task 5 must use the current-generation Phase1A/Stage-C gate rather than treating this legacy fixture as a permanent allowlist.

- [ ] **Step 4: Commit the production repair**

~~~bash
git add experiments/generic-harness-benchmark/runner/calibration/source_binding_v2.py \
  experiments/generic-harness-benchmark/runner/verifier/source_binding_b.py
git commit -m "fix(ghb): require clean formal source closure"
~~~

### Task 3: Review the binding repair before formal evidence work

**Files:**
- Review: Task 1–2 diff and reports in this plan’s SDD workspace.

**Interfaces:**
- Consumes: the test-first commits and fresh command output.
- Produces: a task-scoped review with separate spec and quality verdicts.

- [ ] **Step 1: Create a review package from the commit before Task 1 to the Task 2 HEAD**
- [ ] **Step 2: Dispatch an isolated reviewer**

The reviewer must verify all of the following from source, not implementer assertions:

~~~text
A and B remain distinct implementations;
ignored .agent-state does not make Git status dirty;
all visible ?? paths fail before digest construction;
the wire field remains empty only after a clean observation;
no source-bundle or suite behavior is weakened.
~~~

- [ ] **Step 3: Resolve any Critical, High or Medium finding before continuing**

If review is clean, add its exact verdict and commit range to this plan’s SDD ledger. Do not run a formal freeze before this record exists.

### Task 4: Preserve the stale record and establish a clean r11 source root

**Files:**
- Create ignored: .agent-state/experiments/ghb-calibration-v2-g10-task74-r10-failure/stale-r8-review-record.json
- Create ignored: .agent-state/experiments/ghb-calibration-v2-g10-task74-r10-failure/archive-metadata.json
- Remove untracked: docs/evidence/20260802-ghb-g10-attestation-binding-rereview-record.json
- Modify: task_plan.md, findings.md, progress.md

**Interfaces:**
- Consumes: the stale record’s exact bytes and SHA-256 f7322266f1b70c88f1c16f334218eb90249738cbc46bff6af9b2bd0e082a8e7e.
- Produces: an ignored archival copy plus a Git-clean root for formal r11 freezing.

- [ ] **Step 1: Copy, verify, then remove the visible stale record**

Create archive-metadata.json with these exact data-only fields:

~~~json
{
  "archive_reason": "r10-source-binding-portability-failure",
  "original_path": "docs/evidence/20260802-ghb-g10-attestation-binding-rereview-record.json",
  "sha256": "f7322266f1b70c88f1c16f334218eb90249738cbc46bff6af9b2bd0e082a8e7e",
  "status": "historical-stale-not-formal-input"
}
~~~

Verify source and archived file SHA-256 equal the stated value before removing the original. Use a patch-based edit for the textual JSON so the operation is reviewable; do not delete it before the verified ignored copy exists.

- [ ] **Step 2: Verify clean source-binding behavior at the real root**

Run:

~~~bash
git status --porcelain=v1 --untracked-files=all
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=experiments/generic-harness-benchmark/runner \
python3 - <<'PY'
from pathlib import Path
from calibration.source_binding_v2 import observe_benchmark_source_binding
from verifier.source_binding_b import recompute_benchmark_source_binding

root = Path('.').resolve()
benchmark = root / 'experiments/generic-harness-benchmark'
a = observe_benchmark_source_binding(root, benchmark)
b = recompute_benchmark_source_binding(root, benchmark)
assert list(a.unrelated_untracked_paths) == []
assert b['unrelated_untracked_paths'] == []
assert b['head_commit'] == a.head_commit
assert b['implementation_tree_digest'] == a.implementation_tree_digest
print(a.head_commit)
PY
~~~

Expected: Git prints no nonignored row; both binders produce empty unrelated paths and identical source identity.

- [ ] **Step 3: Record the r10 failure and r11 stop boundary in root status**

The active root state must say r10 review failed because its formal binding included a non-bundled untracked file; r11 is planned/rebuilding; and all three flags remain false. Historical r10 facts stay labelled historical and may not be presented as handoff-ready.

- [ ] **Step 4: Commit the operational state transition**

~~~bash
git add task_plan.md findings.md progress.md
git commit -m "docs(ghb): record r10 source closure failure"
~~~

The ignored archival evidence is intentionally not staged.

### Task 5: Freeze a new r11 zero-model handoff from the clean commit

**Files:**
- Create ignored: .agent-state/experiments/ghb-calibration-v2-g10-task74-r11-*
- Create: docs/evidence/20260802-ghb-g10-r11-source-binding-remediation.md
- Modify: root status files only after actual fresh output is available.

**Interfaces:**
- Consumes: the post-Task4 clean source commit, clean A/B binding and only new empty output roots.
- Produces: r11 state/report/runtime/source bundle/handoff whose source binding contains no untracked paths.

- [ ] **Step 1: Run the pre-freeze suite and immutable baseline**

Run the source-binding focused tests, current Phase1A/Stage-C focused suite, g9 immutable baseline, repository self-check, compileall, script syntax checks and git diff --check. Record commands, exit codes and baseline digest. Stop on any nonzero result.

- [ ] **Step 2: Build fresh r11 runtime and Phase1A outputs**

Use the existing phase1a-v2 CLI with new, empty r11 state and report roots. Do not copy r10 results. Require zero model calls, the frozen 167-slot/95-vector contract and pre-I2 flags all false.

- [ ] **Step 3: Rebuild with Verifier B in a fresh private staging root**

Copy only r11 held input into a new 0700 directory. Run verify-phase1a-v2; require report byte equality and no original-root mutation. If r11 source Suite or Instrument Policy digest differs between Producer and B, stop and retain the failure evidence.

- [ ] **Step 4: Build and test a new Stage-C source bundle/handoff**

Generate a new r11 source bundle from the post-Task4 commit. Verify all tracked path/mode/blob entries, then run Producer A and Verifier B reopen/repack under umask 077. Require byte-identical archive and manifest digests. Record all exact paths and SHA-256 values in the tracked r11 handoff document.

- [ ] **Step 5: Commit only tracked handoff metadata and root state**

Do not commit runtime artifacts. The active state must remain global_m0_independent_established=false, attestation_allowed=false, and phase1b_ready=false pending a new independent review.

### Task 6: Obtain a fresh isolated r11 global-M0 review

**Files:**
- Create ignored: an isolated reviewer’s r11 read-only staging root.
- Create: docs/evidence/20260802-ghb-g10-r11-global-m0-review-record.json only if the reviewer returns PASS with all mandatory bindings.
- Modify: root status files only after a valid review result exists.

**Interfaces:**
- Consumes: exact r11 handoff archive, manifest, source bundle, runtime closure, report and source binding.
- Produces: either a bounded local-unsigned PASS record or a fail-closed review report; it never issues an Attestation.

- [ ] **Step 1: Dispatch a fresh isolated reviewer with no producer context**

It must independently reopen the r11 handoff under restrictive umask, check the clean binding and all source bundle entries, run Verifier B in private staging, prove r10 is stale, and verify the all-eight-task global-M0 review contract. It must not consume project self-reported Gate status as proof.

- [ ] **Step 2: Enforce the result boundary**

PASS requires every mandatory binding, fresh rebuild and no unresolved Critical/High finding. On PASS, record its exact input/output digests and keep phase1b_ready=false; only then may Task74 resume Task70 according to its existing plan. On FAIL or INCONCLUSIVE, preserve the report, keep all flags false and stop at the blocker.

---

## Completion audit

This plan is complete only when Tasks 1–6 have their ledger entries, task reviews and fresh evidence. A passing code test does not by itself close Task74: r11 must be source-reproducible and independently reviewed. A passing r11 review does not authorize Phase 1B; it only restores the existing Task70 precondition under the local-unsigned boundary.
