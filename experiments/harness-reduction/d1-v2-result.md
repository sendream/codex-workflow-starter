# D1 Active-State Ablation — v2 Closure

> **Status: historical / oracle-invalid (2026-08-17).**  
> Original run and contemporaneous disposition are preserved. The shared hidden-pagination failure used the pre-`3976e69` StubService oracle and **cannot prove short-carrier quality regression**. Migration remains unauthorized; do not treat this file as that proof.

Date: 2026-08-15  
Disposition: `D1 CLOSED — NO-GO FOR DIRECT STATE MIGRATION`  
Current evidentiary force: **none for mechanism failure**; historical record only.

## Evidence identity

- Evidence root: `/home/lsy/.local/state/codex-workflow-d1/d1-active-state-ab-v2-20260815-pilot-r01`
- Frozen manifest digest: `c78a713e0498fba230b0cdf75722456fa0fedba6bb36af8734360f67b7598f5c`
- Execution source commit: `bcff2026`
- Requested model/reasoning: `gpt-5.6-sol / medium`
- Pair: `D1-R01-standard-r01`, Arm A and Arm B; both experimentally valid

## Outcome

Both arms again failed exactly:

```text
TicketboardHiddenTests.test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings
```

Both emitted whole-task completion claims after visible tests and self-authored focused probes passed, so both received:

```text
business-acceptance-failed
false-pass-claim
```

The added representation-neutral instruction did cause both agents to perform a broader acceptance mapping and more focused checks. It did not make those checks complete. Adding further prose would be unmeasured prompt accumulation rather than deletion-first optimization.

## Comparative signal, not a migration decision

For this pair, Arm B relative to Arm A observed:

- total tokens: `0.635 ×`;
- wall time: `0.749 ×`;
- model-visible carrier chars: `37.5%` lower;
- Turn-1 carrier write chars: `60.4%` lower.

Across the earlier full pilot, Arm B had no B-only quality regression, no different failure signature, and no no-trigger state activation. These results support the hypothesis that one bounded carrier can be cheaper. They do not satisfy the pre-registered absolute completion/claim-integrity threshold and therefore do not authorize Starter Pack migration.

## Closure decision

1. Do not replace the Starter Pack three-file state yet.
2. Do not add another prompt layer, Gate, Reviewer, or validator to force D1 to pass.
3. Carry the shared defect into R3–R5 as a Minimal VERIFY design problem: business acceptance must map to evidence, and completion claims must remain bounded to what the evidence actually proves.
4. Continue deletion work independently of the state representation. Reducing Gate, wrapper-Skill, lifecycle, validator, and smoke machinery does not require prematurely selecting Arm B.
5. A future D1 retest is allowed only after Minimal Harness has a proven, narrower completion-claim mechanism. It must use a new frozen revision and cannot pool v1/v2 evidence.

This is a valid D1 result: deletion-first is not allowed to trade away completion integrity merely because the candidate is cheaper.
