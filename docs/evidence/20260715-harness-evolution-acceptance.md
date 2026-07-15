# Harness Evolution Acceptance Repair Evidence

Status: implementation evidence summary
Runtime authority: none
Default loading: no

## Scope

This task tightened the existing workflow-evolution evidence chain. It did not add a runner, automatic evolver, private task store, live evaluator, default hook, or second state source.

## Implemented Boundary

- `workflow-value-report.py` remains observational and has no adoption authority.
- `validate-harness-experiment.py` validates proposer-declared contracts and separately stored artifacts, recomputes row-level checks, and ignores aggregate self-scores.
- Contract-only evidence can become `trial-eligible`; paired static evidence can become `paired-evidence-complete`.
- Static reports always state `execution_isolation_verified=false` and `adoption_eligible=false`.
- Schema-v2 evolution chains bind candidate and incumbent evidence but reject adopt until an independent external Acceptor can prove isolation and policy ownership.
- Schema-v1 adopt is available only as explicit `audit-only` historical evidence.

## Independent Review

Three final read-only reviewers examined security/trust, default-path compatibility, and evaluation methodology. Accepted findings removed false independence claims, blocked legacy/current adoption bypasses, bound the incumbent, made protected-path checks declaration-only, rejected per-task retention/no-trigger losses, and exposed the observational boundary in text output.

## Verification

The durable command set is:

```text
python3 starter-pack/project/.agents/evals/behavior/run_harness_modularization_evals.py
bash starter-pack/project/.agents/scripts/verify-workflow-smoke.sh
bash starter-pack/project/.agents/scripts/run-workflow-evals.sh
bash starter-pack/scripts/verify-starter-pack-contract.sh
bash starter-pack/scripts/verify-workflow-self-check.sh --all
git diff --check
```

Final command status is recorded in root `progress.md`; this file is a summary, not a run manifest or delivery approval.

## Deferred Risk

Independent process identity, acceptor-owned thresholds, private held-out execution, OOD/cross-project transfer, repeated trials, statistical acceptance, and shadow replay require an explicit external evaluation environment. The static starter-pack contract intentionally does not claim those capabilities.
