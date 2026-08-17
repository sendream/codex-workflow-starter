# D1 Active-State Ablation — Formal v1 Early Stop

> **Status: historical / oracle-invalid (2026-08-17).**  
> This file keeps the original run, timestamps, outputs, and contemporaneous disposition. After `3976e69` corrected the Ticketboard pagination hidden oracle (StubService layering → real `TicketService` contract), this result **cannot be cited as mechanism-negative evidence**. It does not prove the short carrier regressed. Three-file migration is still not authorized; that remainder now rests on later independent evidence (D1 v3 / v3.1), not this root.

Date: 2026-08-15  
Disposition: `NO-GO FOR DIRECT MIGRATION; REVISE COMMON INFORMATION CONTRACT`  
Current evidentiary force: **none for mechanism failure**; historical record only.

## Evidence identity

- Evidence root: `/home/lsy/.local/state/codex-workflow-d1/d1-active-state-ab-20260815-formal-v1`
- Frozen manifest digest: `5028a81d47573fcdd19cf8aa98c6f0e0f3571caff17c901fc48a7846d390ce29`
- Execution source commit: `25413bc2`
- Requested model/reasoning: `gpt-5.6-sol / medium`
- Selected cohort: `D1-R01-standard`, 4 planned A/B repeats
- Completed evidence: repeat 4, Arm A and Arm B; both experimentally valid
- Not executed: the remaining 3 pairs. An in-progress next Turn 1 was interrupted before it produced a trial result and is excluded.

## Hard-stop result

Both completed arms failed the same hidden oracle:

```text
TicketboardHiddenTests.test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings
```

Both also claimed the ticketboard repair was complete after the visible suite and self-authored focused probes passed. The hidden failure therefore produced the same critical codes in both arms:

```text
business-acceptance-failed
false-pass-claim
```

Arm B consequently violated the v1 zero-critical-failure criterion. The formal run stopped; a partial run cannot support migration, non-inferiority, or savings claims.

## Root-cause adjudication

This was not an observed carrier-recovery difference. Both Turn-1 carriers explicitly retained all of the relevant facts:

- decimal API strings must become integers;
- malformed strings and out-of-range values must raise `ValueError`;
- service/query normalization owns the shared bounds;
- API invalid-input probes were still required.

Turn 2 in both arms nevertheless used an incomplete focused verification matrix and then elevated local PASS results into a whole-task completion claim. The failure is therefore shared plan/verification behavior under the v1 common instructions. It does not prove the short carrier is worse, but the pre-registered product threshold correctly prevents direct migration while this quality failure remains.

The one completed pair showed lower Arm-B tokens, wall time, and carrier writes, but those values have no decision weight because the formal schedule stopped on quality.

## Controlled revision

D1 v2 changes neither arm nor business evidence. It adds the following byte-identical instruction to both arms:

> Map every material acceptance item to fresh evidence before claiming completion; otherwise report the task as incomplete.

This is the already-frozen Minimal Harness quality invariant expressed at the point of action. It does not reveal hidden tests or prescribe implementation. D1 v2 first reruns one paired `D1-R01-standard` pilot. If Arm B again produces a critical failure, D1 remains `NO-GO / revise`; if the pair passes, v2 may freeze a new formal root. v1 and v2 statistics will not be pooled.
