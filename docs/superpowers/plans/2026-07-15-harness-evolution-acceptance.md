# Harness Evolution Acceptance Implementation Plan

Date: 2026-07-15
Design: `docs/superpowers/specs/2026-07-15-harness-evolution-acceptance-design.md`

## Scope

Base project workflow source only. No global/full profile behavior change, business-project synchronization, dependency, branch, worktree, runner, or state source.

## Slice 1: Baseline Drift and Value Attribution

1. Add a failing regression for current cost/negative evidence accompanied only by structure or legacy positives.
2. Repair the optional P2 outcome fixture so it produces a digest-bound `workflow-candidate-evaluation` artifact.
3. Narrow mixed-signal logic to current outcome-positive evidence.
4. Add explicit report semantics that `keep` is observational and acceptance remains not evaluated.
5. Run focused behavior tests and the optional P2 branch.

## Slice 2: Acceptance Contract

1. Add failing tests for proposer contracts plus separately produced acceptor results in contract-only and paired modes.
2. Add negative tests for missing check results, digest tampering, binding mismatch, missing cohorts, unsafe protected-surface change, identical candidate/incumbent, configuration mismatch, and forged aggregate claims.
3. Implement `.agents/scripts/validate-harness-experiment.py` as a read-only deterministic validator over both artifacts.
4. Limit contract-only to `trial-eligible`; paired static artifacts may only become `paired-evidence-complete`; never emit adoption eligibility or an adoption decision.
5. Register the script in base smoke without adding it to hooks or default runtime paths.

## Slice 3: Evolution Chain Integration

1. Add schema-v2 evolution-chain fixtures while retaining schema-v1 explicit historical audit compatibility.
2. Bind schema-v2 adoption to candidate/incumbent acceptance evidence and fail closed while independent execution isolation is unverified.
3. Reconcile acceptance candidate/component/hash with the chain and recompute both experiment and acceptor-result inputs.
4. Update the workflow-source appendix trigger, evolution reference, validator map, and case 62/63 behavior contract.
5. Prove no hook, fast path, ship-check, closeout, or default business-task integration.

## Review Checkpoints

- Pre-review: completed by independent read-only agents for evidence semantics, compatibility, default-path cost, and security boundaries.
- Slice review: run focused deterministic tests and a read-only challenge after each slice.
- Final review: independent multi-view review of code, tests, docs, compatibility, and default-path boundaries.

## Verification Ladder

1. Python syntax for modified/new scripts.
2. Focused harness modularization tests.
3. Optional P2 behavior reports.
4. Base workflow smoke.
5. Complete workflow evals.
6. Starter-pack contract.
7. Temporary full-profile apply and self-check.
8. Source self-check.
9. `git diff --check` and worktree review.
