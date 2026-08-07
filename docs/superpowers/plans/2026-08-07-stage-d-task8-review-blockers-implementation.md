# Stage-D Task 8 Review Blockers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close F82/F83 fail-closed, freeze a new implementation commit, and repeat the independent Task 8 source review without entering Task 9.

**Architecture:** The root runner consumes an externally supplied expected commit and compares it with the reviewer record. Child output is captured through parent-drained pipes and bounded sinks so disk usage is capped during execution; overflow terminates and reaps the process group.

**Tech Stack:** Python 3 standard library, `unittest`, subprocess process groups, nonblocking pipes/selectors, canonical JSON, Git.

## Global Constraints

- Do not modify `starter-pack/` base, full, or global profiles.
- Do not call a model or Provider and do not execute Canary, Screen, Formal, or Task 9.
- Do not change the deployed Stage-D Runtime closure.
- Use `apply_patch` for edits and TDD for both findings.
- Preserve raw bounded evidence and fail closed on any ambiguity.
- Update `task_plan.md`, `findings.md`, and `progress.md` together.

---

### Task 1: Bind the review record to the externally frozen commit

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py`
- Test: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- Consumes: required lowercase 40-hex `expected_implementation_commit` from the root/operator CLI.
- Produces: `RunnerConfig.expected_implementation_commit: str`; `_parse_review_record(data, *, expected_implementation_commit)` rejects mismatch with `review-implementation-commit-mismatch`.

- [ ] **Step 1: Add a failing mismatch regression**

Create a canonical PASS record whose commit differs from the expected commit and assert that the runner raises `review-implementation-commit-mismatch` before invoking the executor.

- [ ] **Step 2: Run the focused test and observe RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py \
  -k implementation_commit
```

Expected: failure because the expected commit is not yet an enforced input.

- [ ] **Step 3: Implement the minimal external binding**

Add the required config field and CLI option, validate both commit values, and compare them exactly. Update existing runner CLI tests to supply the fixture commit; add malformed and omitted-option negatives.

- [ ] **Step 4: Run the focused tests and observe GREEN**

Run the same focused command and the runner CLI test subset. Expected: all pass with no executor invocation on mismatch.

- [ ] **Step 5: Commit the F82 fix**

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "fix(stage-d): bind task8 review to exact commit"
```

### Task 2: Enforce the child-output cap during execution

**Files:**
- Modify: `docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py`
- Test: `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`

**Interfaces:**
- Consumes: `_MAX_CHILD_STREAM_BYTES`, child stdout/stderr, existing process-group supervisor.
- Produces: bounded stream sinks and production pipe drain; overflow result `output-limit-exceeded/confirmed/child-output-too-large`.

- [ ] **Step 1: Strengthen the existing synthetic overflow test**

After overflow, assert both persisted stream sizes and their sum are at most the patched limit, and assert the execution record reports `child-output-too-large`.

- [ ] **Step 2: Add a real subprocess overflow regression**

Launch a fresh-session Python child that creates a descendant, writes at least 1 MiB, and sleeps. Patch the limit to 64 bytes. Assert prompt output-limit termination, confirmed process-group disappearance, and persisted bytes no larger than 64.

- [ ] **Step 3: Run both tests and observe RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py \
  -k output
```

Expected: current implementation writes more than the limit before rejecting.

- [ ] **Step 4: Implement bounded sinks and concurrent pipe draining**

Use a shared byte budget for both streams. The real executor uses nonblocking pipes and a selector; every chunk is written through the bounded sink. On overflow, terminate and reap the complete process group before returning the closed error result.

- [ ] **Step 5: Run focused lifecycle and transcript regressions**

Run focused output, deadline, process-group, transcript, and immutable-bundle tests. Expected: all pass.

- [ ] **Step 6: Commit the F83 fix**

```bash
git add docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
git commit -m "fix(stage-d): cap task8 child output at runtime"
```

### Task 3: Verify, document, freeze, and repeat Task 8

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Replace/rebind: `docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review-handoff.md`

**Interfaces:**
- Consumes: the two implementation commits and fresh verification output.
- Produces: one new frozen implementation commit and a source-bound handoff for an isolated reviewer.

- [ ] **Step 1: Run fresh verification**

Run the exact focused suite, complete verifier test file twice, `py_compile` with a temporary cache root, repository self-check, frozen Runtime/Test Receipt diff, and tracked/untracked cache scan.

- [ ] **Step 2: Update root state without claiming Task 8 PASS**

Mark F82/F83 fixed locally and Task 8 awaiting fresh review. Keep Task 9, F74, Canary, Screen, Formal, and Provider calls blocked.

- [ ] **Step 3: Commit the implementation evidence state**

Commit only tracked implementation and root-state files. Compute the resulting exact commit and runner/verifier/test digests.

- [ ] **Step 4: Rebind the Task 8 handoff**

Overwrite the failed-generation handoff with the exact new commit, source digests, verification commands/results, and strict reviewer-owned record schema.

- [ ] **Step 5: Dispatch a fresh isolated reviewer**

Use a context-isolated `gpt-5.6-sol` reviewer at `max` effort. It must independently inspect and execute the source-bound checks, explicitly mutate F82/F83, create the canonical review JSON only on PASS, and return `TASK9_ENTRY_ELIGIBLE=YES|NO`.

- [ ] **Step 6: Stop at the Task 8 verdict**

Record the reviewer result in all three root files. Do not execute Task 9 or any external action in this plan.
