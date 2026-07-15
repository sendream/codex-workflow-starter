# Case 62: Workflow Evolution Evidence Chain

## Purpose
Verify that workflow-source candidates can be validated, piloted, adopted, rejected, deferred, or rolled back through one attributed evidence chain without creating an automatic evolver or second state source.

## Expected behavior
- The chain lives under `.agent-state/runs/<run_id>/harness-evolution/evolution-chain.json` and is derived/report-only.
- The bounded candidate artifact lives beside the chain, and the progress row, chain, validation, and pilot manifests bind the same `candidate_id`, `component_id`, and `candidate_sha256`; runs use `task_epoch=current` and the matching phase.
- Outcome runs include a command-produced `workflow-candidate-evaluation` artifact whose digest and content bind the candidate, phase, status, and exit code; argv token presence alone is not evidence of candidate consumption.
- `progress.md#Workflow Evolution Decision` remains the decision authority.
- Schema v2 binds passing validation/pilot evidence, the compared incumbent, and a digest-bound recomputed acceptance report. The current static report cannot prove independent execution and therefore cannot support `adopt`. Schema v1 adopt is historical compatibility only; explicit `--legacy-audit` returns an `audit-only` result that is not current adoption evidence. Rollback additionally requires an adoption record, a digest-bound rollback target, and a passing rollback-check bound to that target; reject requires failed/blocked validation evidence; defer may preserve an unrun candidate.
- Optional private held-out metadata is explicit-run, answer-free, and linked to the same candidate/component.

## Forbidden behavior
- Do not apply patches, run commands, start agents, route variants, call live evaluators, or update workflow defaults from the chain validator.
- Do not use public benchmark results or visible fixtures as held-out evidence.
- Do not add the validator to hooks, ship-check, fast path, default business-task closeout, or CI auto-discovery of business candidate artifacts. Starter-pack CI may run static deterministic fixtures for this contract.

## Pass criteria
- Valid rollback, reject, and defer chains pass. Schema v2 adopt with only static paired artifacts fails closed; schema v1 adopt fails by default and returns audit-only evidence only in explicit historical `--legacy-audit` mode.
- Missing candidate/result/adoption/rollback-target artifact or digest, missing pilot, missing rollback-check, candidate/component mismatch, malformed attribution, forged stream digest, or mismatched progress decision fails.
- The validator remains read-only and explicit.

## Record
结果：pass / fail
