# R5 M14-S1 Post-commit Wording Retirement Result

Date: 2026-08-15  
Status: implemented; retained as the next Minimal Harness candidate slice  
Baseline revision: `118a0ebc`

## Decision

Retire the post-commit wording/lifecycle sub-protocol.

Git `HEAD`, index, upstream and the delivery result remain the facts for commit,
push and delivery. Task Markdown no longer mirrors those facts through a separate
validator, Workflow Trace row, post-submit status field or lifecycle transition.

This is a mechanism retirement, not a replacement Runtime. No new state source,
Gate, validator or compatibility database was added.

## Removed

- deleted `validate-post-commit-closeout.py` (15,389 bytes at the baseline);
- removed its focused and strict orchestration paths from
  `validate-task-closeout.py`;
- removed the post-submit status and Workflow Trace fields from the full progress
  template;
- removed commit/push-to-`submitted` and lifecycle-to-Git-cleanliness coupling;
- removed the dedicated behavior fixtures, expectations and source-closeout
  contract tests;
- removed active Gate/reference/eval/smoke/self-check references and refreshed the
  frozen assurance inventory.

The implementation patch spans 18 source/product-assurance assets and, before
this result note, removes 1,265 net lines (1,338 deletions, 73 insertions).

## Preserved boundaries

- user authorization for commit, push, deploy and external writes;
- staged workflow-overlay, secret and runtime-data delivery checks;
- fresh evidence and bounded completion claims;
- concrete `Next Action` quality;
- task handoff/archive lifecycle semantics;
- release provenance, reviewer, Workflow Trace and Final Evidence Ledger contracts
  that still have active owners.

Workflow Trace and Final Evidence Ledger are explicitly **not** retired by this
slice. The latter waits for the Minimal VERIFY hidden-oracle canary because D1
exposed a shared false-PASS failure.

## Verification

- focused retirement regression: pass;
- validation coverage inventory: pass;
- Python compile and Shell syntax checks: pass;
- modularization suite: 130 tests, pass;
- behavior suite: pass;
- Base package-contract smoke: pass;
- deterministic workflow eval positive: pass (56 required cases);
- missing Case 52 negative control: expected nonzero, pass;
- source self-check `--base`: pass;
- active reference scan: retired names remain only in negative regression
  assertions and the frozen C02/M05 baseline evidence.

No business repository was used, so this result does not claim business-task
quality, token or latency improvement. The direct product gain is a smaller
installed/maintained validation surface and removal of one duplicate Git-state
representation.

## Compatibility residue

The installer copies and overwrites managed files but does not delete an old
managed path. An upgraded existing installation can therefore retain an inert
orphan copy of `validate-post-commit-closeout.py`. New installs do not distribute
or route to it. Safe stale-file cleanup remains deferred to a future,
rollback-capable installer slice; this retirement does not add an automatic
deletion mechanism.

GHB content was neither read nor changed.
