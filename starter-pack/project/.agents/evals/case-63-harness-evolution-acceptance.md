# Case 63: Harness Evolution Acceptance Contract

## Purpose
Verify that a workflow-source candidate is not treated as technically acceptable merely because its provenance chain is complete or an observational value report is positive.

## Expected behavior
- `.agents/scripts/validate-harness-experiment.py` reads a proposer contract plus separately stored, digest-bound result artifacts and recomputes `validation_status` plus `acceptance_status`; it does not prove who produced them.
- `contract-only` evidence requires positive, negative, boundary/no-trigger, regression, and anti-gaming checks, but can only become `trial-eligible`.
- `paired` evidence uses row-level target, no-trigger, and regression cohorts with matching immutable candidate/incumbent configuration.
- Self-reported aggregate scores are ignored.
- `trial-eligible / paired-evidence-complete / ineligible / inconclusive` are static evidence statuses, never adoption decisions or independent acceptance proof.
- Evolution chain schema v1 remains available only through explicit historical `--legacy-audit`, whose output is `audit-only`. Schema v2 binds candidate, incumbent, and a recomputed acceptance report, but current adoption remains blocked while execution isolation is unverified.

## Forbidden behavior
- Do not run incumbent/candidate tasks, call models, edit the harness, modify the evaluator/oracle, apply a patch, adopt, rollback, deploy, push, or write task state.
- Do not use structure-only, non-current, public benchmark, or self-reported signals as causal adoption evidence.
- Do not add the validator to hooks, fast smoke, ship-check, task closeout, or default business-task CI.

## Pass criteria
- Valid contract-only and paired experiments pass structurally and report the expected technical status.
- Missing cohorts are inconclusive; protected-surface or configuration-lock violations are ineligible.
- Candidate/incumbent/evaluator/oracle/evidence hash mismatch fails validation.
- Forged aggregate scores, stale incumbent comparisons, and stale acceptance reports cannot create evidence completeness.
- Static schema-v2 evidence cannot authorize adoption; `execution_isolation_verified=false` and `adoption_eligible=false` fail closed.

## Record
结果：pass / fail
