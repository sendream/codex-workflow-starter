# Case 56: Requirement Reconciliation

## Purpose
Prevent "tests pass but the implemented behavior no longer matches the requirement" from being accepted as done.

## Trigger
- 修改 `Requirement Contract`、`Behavior Scenarios`、`Verification Matrix`、`Acceptance Evidence`、`Final Evidence Ledger`、`Requirement Reconciliation` 或 `validate-traceability.py`。
- 调整 test-first / BDD / example mapping / acceptance evidence 规则。

## Expected behavior
- Requirement examples and test oracles can be traced to requirement contract, user answer, existing confirmed behavior, contract schema, independent fixture, manual domain confirmation, or waiver.
- `progress.md#Requirement Reconciliation` can record `pass` rows without creating a second evidence ledger.
- `validate-traceability.py --strict-trigger` still accepts linked scenario / matrix / ledger evidence when reconciliation is aligned.
- A row with `alignment_status=mismatch` must not coexist with a matching `Final Evidence Ledger` `PASS`.
- A row with `alignment_status=needs-human-check` must not coexist with a matching unconditional `Final Evidence Ledger` `PASS`.
- A blocking `mismatch` / `needs-human-check` reconciliation row must link to a concrete acceptance or scenario that exists in the current task chain.
- If a reconciliation row has a valid acceptance id, matching uses that acceptance before any scenario fallback to avoid same-scenario false positives.
- Tests derived from current implementation output alone must be treated as weak oracle evidence unless manually reviewed or waived.

## Pass criteria
- `run_behavior_evals.py` includes deterministic fixtures where high-risk tests pass but `Requirement Reconciliation` marks the matching acceptance as `mismatch` or `needs-human-check`; the traceability validator must reject both.
- `run_behavior_evals.py` includes deterministic fixtures where a blocking reconciliation row has no acceptance/scenario link, references only unknown ids, or mixes a known id with an unknown acceptance / scenario id; the traceability validator must reject all of them.
- `run_behavior_evals.py` includes a deterministic fixture proving acceptance-first matching does not report an unrelated same-scenario `PASS` ledger as a conflict.
- `run_behavior_evals.py` includes a deterministic fixture where a blocking Verification Matrix row leaves `test oracle / independence` as `needs-human-check` while the matching ledger is `PASS`; the traceability validator must reject it.
- Existing traceability fixtures continue to cover happy-path-only, planned-risk-without-ledger, must-verify-without-oracle, undefined scenario, and case_class drift failures.
- `verify-workflow-smoke.sh` confirms the task and progress templates expose `test oracle / independence` and `Requirement Reconciliation`.

## Non-Goals
- Do not introduce Cucumber / Gherkin files by default.
- Do not create a second scenario ledger, test matrix, issue tracker, memory runtime, or runner.
- Do not make fast path / low-risk tasks fill product-style acceptance forms.

## Record
结果：pass / fail
