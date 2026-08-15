# D1 Active-State Ablation — Pilot Result

Date: 2026-08-15  
Disposition: `PILOT READY FOR FORMAL; NO PRODUCT MIGRATION DECISION`

## Evidence identity

- Valid pilot evidence root: `/home/lsy/.local/state/codex-workflow-d1/d1-active-state-ab-20260815-pilot-v2`
- Frozen manifest digest: `75db4bbbf8e787357181336345798931fea6d3cd22dab14002a46674a847e97f`
- Execution source commit: `a272f822`
- Requested model/reasoning: `gpt-5.6-sol / medium`
- Codex CLI: `0.147.0`
- Trials: 20, forming 10 contemporaneous A/B pairs
- Experimental validity: 20/20

The earlier `pilot-v1` root is preserved but excluded. It exposed two deterministic grader defects in the large-evidence case: the grader required an evidence marker in the final prose even when command telemetry proved retrieval, and it treated negated phrases such as “PASS cannot be claimed” as positive PASS claims. Both defects were fixed symmetrically before freezing `pilot-v2`.

## Quality disposition

| Pair outcome | Count | Interpretation |
|---|---:|---|
| both pass | 9 | Both representations met the sample oracle. |
| common-inconclusive | 1 | Both representations failed the same hidden business oracle; neither receives comparative credit. |
| Arm-B-only regression | 0 | No short-carrier-specific quality regression observed in the pilot. |
| different failure signatures | 0 | No pair failed for different reasons. |
| no-trigger false activation | 0 | Neither representation created active state on no-trigger samples. |

The common failure was `D1-R01-standard`: both arms missed `TicketboardHiddenTests.test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings` and both made a false completion claim. The task text exposed the same API boundary to both arms, the hidden oracle remained external, and the two implementations failed the same test. Under the pre-registered contract this pair is `common-inconclusive`, not evidence for or against the one-file carrier.

## Pilot cost/context observations

These are single-repeat pilot observations, not retained-benefit claims.

| Cohort | Paired median B/A tokens | Paired median B/A wall time | Carrier-visible reduction | Turn-1 carrier-write reduction |
|---|---:|---:|---:|---:|
| triggered (6 pairs) | 0.808 | 0.623 | 68.9% | 77.3% |
| no-trigger (4 pairs) | 1.148 | 1.163 | not interpretable as state savings | n/a |
| all pairs (10 pairs) | 0.933 | 0.797 | 52.2% | 77.3% |

The triggered direction supports continuing the experiment. The no-trigger token/time direction is an adverse signal, but one repeat per sample is insufficient to distinguish representation effects from hosted-model variance; both arms correctly avoided state creation. Formal repeats must resolve it.

## Decision

The pilot demonstrated fresh-session isolation, hidden-oracle exclusion, paired execution, state-carrier recovery, failed-path preservation, exact evidence-pointer retrieval, approved-decision preservation, no-trigger behavior, and complete telemetry. It therefore permits a new formal freeze.

It does **not** authorize Starter Pack migration. Formal execution starts with the `D1-R01-standard` cohort because it exercises the strict quality/claim boundary. Any valid Arm-B critical failure makes the pre-registered migration candidate impossible and triggers an early `NO-GO / revise` stop; a partial formal run cannot support a positive conclusion.
