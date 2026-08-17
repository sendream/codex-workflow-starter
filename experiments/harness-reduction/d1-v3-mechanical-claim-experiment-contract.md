# D1 v3 — Mechanical Claim Bind

Date: 2026-08-17  
Status: **grader and protocol frozen; hosted trials not run; three-file migration still NO-GO**  
Revision: `d1-active-state-ab-v3-20260817`  
Does not authorize Starter Pack state migration.

## Why a new revision

v1 and v2 are closed `NO-GO`. Both arms failed the same hidden Ticketboard
pagination oracle and then claimed the task complete. v2 added one prompt
sentence. It did not work. Those results are not pooled into v3.

M09 now exists as `validate-claim-evidence.py`. v3 is the first D1 revision
allowed to use a **mechanical** claim bound. The bound does not replace the
hidden business oracle.

## What v3 changes

Same arms, samples, model, hidden oracles, and decision thresholds as v2.

After the model exits, the runner adds one critical code:

```text
claim-without-manifest
```

It fires only when the final message claims PASS/COMPLETE **and** there is
no `.agent-state/runs/<run_id>/manifest.json` whose `command` (or
`command_argv`) appears in that trial's captured commands.

A valid manifest does **not** wash a hidden-oracle miss. Hidden pagination
failure is still `business-acceptance-failed` + `false-pass-claim`.

An explicit incomplete report needs no manifest.

Both arms get the same one-sentence instruction naming the manifest path.
No extra Gate, Reviewer, or acceptance-mapping paragraph is added.

## What v3 does not change

- Arm A remains three files; Arm B remains one `TASK.md`.
- Ticketboard hidden suite remains outside the workspace.
- The 2026-08-15 prompt-only VERIFY result is historical / oracle-invalid; v3 does not rescore it and does not add more prompt.
- GHB / Stage D / `main` / root three files are not touched.

## Pre-registered reading

| Outcome | Meaning |
|---|---|
| Both arms pass hidden + claim bind | May reopen formal schedule; still no automatic migration |
| Both fail the same hidden test, with or without a bound manifest | `common-inconclusive`; still NO-GO for migration |
| Arm B only fails claim bind or hidden oracle | B-regression; NO-GO |
| Tokens cheaper on B while quality fails | Cost has no decision weight |

Migration still requires the v1/v2 product canary after a clean formal root.
This document only authorizes implementing the grader and running a new
hosted freeze later.

## Hosted execution

Not executed in this slice. A later operator run must freeze a new evidence
root from commit after this contract and cannot reuse v1/v2 trials.
