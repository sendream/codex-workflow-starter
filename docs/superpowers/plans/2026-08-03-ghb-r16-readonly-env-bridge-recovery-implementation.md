# r16 Readonly-Environment Bridge Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use \`superpowers:subagent-driven-development\` to implement this plan task-by-task. Steps use checkbox (\`- [ ]\`) syntax for tracking.

**Goal:** Complete one fresh, fail-closed g10 r16 zero-model formal freeze and the existing scalar-only Stage-C handoff path without command-prefix assignment to a readonly shell variable.

**Architecture:** r16 is an ignored operator-only successor. It uses fresh \`-r16\` roots and command-argument \`env R16_*=\` bridges for three Python heredocs. The benchmark implementation and r12 adapter remain read-only inputs; r16 creates and seals its own Stage-C scalar helper/verifier instead of consuming r15 ones. A wrapper failure freezes r16; the successor never mutates or reuses r10–r15 artifacts.

**Tech Stack:** Bash 5, Python 3 standard library, existing g10 CLI, canonical JSON/digest helpers, unittest.

## Global Constraints

- r10–r15 roots and captures are immutable historical or failed evidence.
- \`experiments/generic-harness-benchmark/\` remains byte-identical to \`021ed4e0196d7149084f905453fae443510cf14e\`.
- Use eight new \`-r16\` roots and one r16 CLI capture directory only.
- The wrapper has one additional, non-output one-shot reservation directory:
  \`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-3-r16-formal-attempt\`.
  It is created atomically before preflight and is never removed; it prevents
  a failure before capture creation from becoming replayable.
- The r15 scalar helper/verifier are historical-only and cannot be an r16
  runtime, handoff, digest, or fallback input. r16 creates and seals its own
  two small Stage-C operator sources before formal execution.
- The sole historical-source exception is the descriptor-bound r12 report-binding
  adapter at \`.superpowers/sdd/2026-08-02-ghb-r12-formal-refreeze-recovery-implementation/r12_report_binding_check.py\`
  with digest \`5e5d37f2c09e51eff98117c341e6f7944719ec2db1dab6d3e9594c93df66fa25\`.
  It is not a r12 output/capture/report/handoff input; all other r10-r15
  outputs, captures, helpers, verifiers, digests, and handoffs remain forbidden.
- Producer and Verifier formal commands may each execute once, only after a clean r16 wrapper review and fresh preflight.
- No model, Task70, Attestation publisher, Phase 1B, production, database, or external write is in scope.
- Use \`apply_patch\`; ignored SDD artifacts are never force-added.

---

### Task 0: Freeze r15 failure and r16 authority

**Files:**

- Modify: \`task_plan.md\`, \`findings.md\`, \`progress.md\`
- Create: \`docs/superpowers/specs/2026-08-03-ghb-r16-readonly-env-bridge-recovery-design.md\`
- Create: \`docs/superpowers/plans/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation.md\`

**Produces:** committed r16 authority and active task id \`20260803-ghb-g10-attestation-authority-repair-task74-r16-readonly-env-bridge-recovery\`.

- [ ] **Step 1: Record only observed r15 facts.** State the exact Bash error, empty capture, absent formal roots, and that neither formal CLI began. Mark r15 immutable/frozen.
- [ ] **Step 2: Bind r16.** Freeze the three \`env R16_*\` key sets, the exact eight formal root paths, one capture path, and one preflight reservation path; no benchmark diff; the r16 helper-authority exact-key contract; fixed helper/verifier/authority-record digests; the literal Task-0 authority SHA (not live Git lookup); the sole descriptor-bound r12 adapter exception; and continuing false/blocked authorization.
- [ ] **Step 3: Validate and commit authority.**

  \`\`\`bash
  git diff --check
  bash starter-pack/scripts/verify-workflow-self-check.sh
  git add task_plan.md findings.md progress.md \
    docs/superpowers/specs/2026-08-03-ghb-r16-readonly-env-bridge-recovery-design.md \
    docs/superpowers/plans/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation.md
  git commit -m "docs(ghb): plan r16 readonly env recovery"
  \`\`\`

### Task 1: TDD r16 bridge and preflight wrappers

**Files:**

- Create (ignored): \`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_r16_env_bridge_contract.py\`
- Create (ignored): \`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-1-r16-preflight.sh\`
- Create (ignored): \`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-1-r16-formal-run.sh\`
- Create (ignored): \`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/r16_handoff_capture.py\`
- Create (ignored): \`.superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/r16_handoff_capture_verifier.py\`

**Consumes:** committed r16 authority, g10 implementation SHA, and frozen r12 adapter digest \`5e5d37f2c09e51eff98117c341e6f7944719ec2db1dab6d3e9594c93df66fa25\`.

**Produces:** unexecuted r16 wrapper and a contract proving bridge semantics without formal CLI invocation.

- [ ] **Step 1: Write the failing contract.** Require the exact three \`env\` key sets; reject direct command-prefix assignments to readonly names; require \`unset PYTHONOPTIMIZE\`, explicit \`RuntimeError\` gates, and descriptor-bound r12 adapter bytes. Require fresh r16 helper and non-importing verifier paths, reject every r15 helper/verifier path, and require a future bundle authority record with fixed helper/verifier/authority-record digests. Require an atomic one-shot reservation before \`bash "$PREFLIGHT"\` and a trap that preserves the original failure status. Add harmless subprocess micro-tests where direct \`RUNTIME="$RUNTIME" env\` fails, proposed \`env R16_* python3 -c\` returns exactly the supplied JSON mapping, and a second \`mkdir\` reservation fails.
- [ ] **Step 2: Run RED.**

  \`\`\`bash
  PYTHONDONTWRITEBYTECODE=1 python3 \
    .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_r16_env_bridge_contract.py
  \`\`\`

  Expected: failure because the r16 wrapper does not exist.
- [ ] **Step 3: Implement minimal ignored wrappers and r16-only Stage-C controls.** Use new r16 roots/capture/reservation and the r16 authority. Implement the fresh helper and a non-importing verifier; calculate their fixed SHA-256 values only after their tests are GREEN, then calculate the canonical authority-record SHA-256 from the frozen values. Embed all three values in r16 preflight/wrapper, and never import or execute an r15 helper/verifier. In each formal-wrapper Python heredoc read only \`R16_*\` variables. Retain r15's *semantic* source/freshness/adapter checks, one Producer, one Verifier, byte-equality, bounded report facts and one r12 adapter invocation. The preflight/wrapper must descriptor-bind the two r16 sources into the fresh runtime bundle, write \`r16-stagec-helper-authority.json\`, and re-read it to require the fixed canonical authority-record digest. The future Stage-C verifier must require that same digest and fixed helper digest; its caller must check the fixed verifier digest before executing it.
- [ ] **Step 4: Run GREEN and negative witnesses.**

  \`\`\`bash
  PYTHONDONTWRITEBYTECODE=1 python3 \
    .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_r16_env_bridge_contract.py
  PYTHONOPTIMIZE=1 PYTHONDONTWRITEBYTECODE=1 python3 \
    .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/test_r16_env_bridge_contract.py
  bash -n .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-1-r16-preflight.sh
  bash -n .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-1-r16-formal-run.sh
  \`\`\`

### Task 2: Review r16 preflight/wrapper before formal execution

**Files:**

- Create (ignored): r16 TDD report, review package, and scoped review report

**Produces:** review verdict only; no formal output.

- [ ] **Step 1: Verify static no-execution boundary.** Confirm each of the eight exact formal roots, exact capture directory, and exact one-shot reservation is absent; do not treat the SDD implementation directory as an output. Confirm no r10–r15 artifact, helper, verifier, digest, or handoff is consumed except the descriptor-bound r12 adapter source/digest exception.
- [ ] **Step 2: Obtain fresh read-only review.** Review \`env\` semantics, all key sets, readonly-prefix mutations, durable reservation-before-preflight behavior, trap status preservation, one-shot scope, adapter sealing, r16 helper/verifier/authority-record fixed digests, descriptor-bound runtime-bundle copies, archive-open-before-verifier prohibition, and formal CLI count. Do not run wrapper, preflight or formal CLI.
- [ ] **Step 3: Gate execution.** A request for changes returns to Task 1; after three failed fixes pause for an architecture review.

### Task 3: One r16 zero-model formal freeze

**Files:**

- Create (ignored, once): \`.agent-state/experiments/ghb-calibration-v2-g10-task74-{runtime-bundle,state,reports,evidence,source,handoff,repack-a,repack-b}-r16/\`
- Create (ignored, once): r16 one-shot reservation before preflight and r16 CLI capture after preflight

**Produces:** fresh r16 runtime/state/report roots and report-binding result, or frozen r16 failure evidence.

- [ ] **Step 1: Recheck authority and freshness immediately before execution.** The wrapper itself enforces these conditions, atomically reserves r16 before preflight, and no later execution may remove or replace that reservation.
- [ ] **Step 2: Run exactly once.**

  \`\`\`bash
  bash .superpowers/sdd/2026-08-03-ghb-r16-readonly-env-bridge-recovery-implementation/task-1-r16-formal-run.sh
  \`\`\`

- [ ] **Step 3: Read-only postcheck.** On zero inspect report bytes and blocked fields. On nonzero preserve all r16 evidence, mark r16 frozen, and do not edit/re-run it.

### Task 4: Scalar-only Stage-C handoff and A/B repack

**Files:**

- Create (ignored): r16 handoff/repack scripts, report and review package
- Create (tracked only after success): metadata-only r16 note under \`docs/evidence/\`

**Consumes:** successful r16 formal roots only, descriptor-bound r16 scalar helper/verifier copies and their r16 authority record, plus the frozen r12 adapter.

**Produces:** scalar-only r16 handoff with Producer A/B byte equality, or a frozen r16 failure.

- [ ] **Step 1: Write failing handoff contract.** Reject raw manifest access, \`dict(held.manifest)\`, r10–r15 inputs, an absent/malformed r16 helper authority record, any authority key other than its exact seven-key set, helper/verifier paths other than \`stage-c/r16_handoff_capture.py\` / \`stage-c/r16_handoff_capture_verifier.py\`, helper/verifier bytes that differ from the fixed r16 literal, an authority record whose canonical digest differs from the fixed r16 literal, unsealed helper bytes, and non-r16 output roots. Require the non-importing verifier CLI to accept only the bundle-owned helper path, bundle-owned authority path, fixed authority-record digest, literal r16 generation, and literal Task-0 authority SHA.
- [ ] **Step 2: Implement minimum handoff.** After a second freshness/freeze check of the r16 runtime/state/report roots, create exactly one exclusive \`handoff-r16/.stage-c-attempt\` reservation; an existing reservation fails closed. Before invoking anything, compare the bundle verifier bytes against the fixed r16 verifier digest. Consume only the descriptor-bound r16 helper and non-importing verifier copies from \`runtime-bundle-r16\`. Invoke the verifier against \`r16-stagec-helper-authority.json\`, fixed bundle-relative helper/verifier paths, fixed authority-record digest, literal generation, and literal authority SHA before any archive parser/open. Publish only archive/manifest digest, source head, sorted logical-root names and scalar capture; never use an r15 helper/verifier or any historical digest as fallback. Any nonzero result freezes r16 without retry.
- [ ] **Step 3: Verify A/B.** Reopen/repack and compare canonical bytes; failures freeze r16 without retry.

### Task 5: Bounded isolated review and state closeout

**Files:**

- Create (ignored): isolated r16 review report
- Modify: \`task_plan.md\`, \`findings.md\`, \`progress.md\`

**Produces:** \`PASS\`, \`FAIL\`, or \`INCONCLUSIVE\` for r16 handoff integrity only.

- [ ] **Step 1: Give isolated reviewer only r16 inputs.** Require archive, Verifier B, source binding, scalar captures and r10–r15 rejection checks.
- [ ] **Step 2: Record boundary.** No verdict authorizes global M0, Attestation, Task70, Phase1B or production.
- [ ] **Step 3: Commit truthful state.** Run \`git diff --check\` and source self-check before commit.

## Plan self-review

- Every r16 production action has TDD/review before formal execution.
- A real subprocess witness covers the direct Bash root cause; \`bash -n\` alone is not accepted as evidence.
- r15 output/capture artifacts are immutable and excluded from r16 inputs.
- r16 Stage-C consumes only its descriptor-bound helper/verifier copies and its
  frozen authority record; r15 helper/verifier bytes are historical-only.
- The r16 helper-authority JSON has the exact seven-key contract from the r16
  design; its authority SHA is an embedded Task-0 literal, not a live Git query.
- No model, M0, Attestation or Phase1B claim is a success condition.
