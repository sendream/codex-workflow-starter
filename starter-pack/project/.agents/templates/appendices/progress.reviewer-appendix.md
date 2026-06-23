# Progress Appendix: Role Reviewer

> Snippet only. Copy relevant sections into root `progress.md` when Role Reviewer assessment is triggered. This file is not task state.

## Isolated Reviewer
> Legacy-compatible heading for validator support; semantically this is the Role Reviewer assessment. New prose should use `Role Reviewer`.

| item | value |
|---|---|
| Required assessment | yes / no |
| Trigger decision | not-needed / assessment-only / preferred |
| Reason | 待填写 |
| Authorization scope | none / policy-auto / task / session / external-standing-opt-in / revoked |
| Start required | yes / no |
| Runtime policy status | allowed / runtime-policy-blocked / explicit-delegation-required / not-needed |
| Start result | not-needed / policy-auto-started / task-authorized-started / session-authorized-started / external-opt-in-started / tool-unavailable / runtime-policy-blocked / explicit-delegation-required / packet-invalid / brief-invalid / validator-failed / review-incomplete / reviewer-timeout / budget-exceeded / explicit-denied |
| Packet validator status | pass / fail / not-run / not-needed |
| Fallback | local S0/S1 red-team / not-needed |

## Role Review Summary
| role | trigger | packet | verdict | evidence level | main disposition |
|---|---|---|---|---|---|
| requirements / architecture / qa / security / release / knowledge / mixed | 待填写 | `.agent-state/runs/<run_id>/role-review/<role>/` / not-needed | pass / needs-more-evidence / blocking / incomplete / not-needed | direct / indirect / unverified / not-needed | accepted / rejected / needs-more-evidence / deferred / not-needed |
