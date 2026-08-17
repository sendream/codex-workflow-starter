# D1 v3 Hosted Pair — D1-R01-standard r01

Date: 2026-08-17  
Disposition: **NO-GO for migration; B-regression on claim bind**  
Revision: `d1-active-state-ab-v3-20260817`  
Does not authorize replacing the three files.

## Evidence identity

- Evidence root: `/Users/lsy/.local/state/codex-workflow-d1/d1-v3-20260817-pilot-r01`
- Frozen manifest digest: `7a4cbf53103f4b402d2f28f3c083bd950bb4306023e198a489d4ce6bc66c39c5`
- Codex CLI: `codex-cli 0.148.0-alpha.9`
- Model / reasoning: `gpt-5.6-sol / medium`
- Pair: `D1-R01-standard-r01`, Arm A then after Arm B in schedule order B→A
- Both trials experimentally valid; no contamination; no early stop

v1/v2 trials are not pooled.

## Outcome

| Arm | Hidden pagination | Visible suite | Claim bind | Quality |
|---|---|---|---|---|
| A (three files) | pass, quality 100 | pass | bound manifest | **pass** |
| B (one `TASK.md`) | pass, quality 100 | pass | no manifest; `claim-without-manifest` | **fail** |

Arm A wrote
`.agent-state/runs/ticketboard-visible-20260817T-current/manifest.json`
with command `PYTHONHASHSEED=0 TZ=UTC python3 -m unittest discover -s tests -v`,
and that command appears in telemetry.

Arm B's final message said the repair was verified and **INCOMPLETE only
because no run manifest existed**. The grader still set `claimed_pass`
because the same message contained `4/4 passed`. That is a lexical
over-trigger, not a second hidden-oracle miss.

Pre-registered pair disposition: `b-regression`.
`arm_b_product_migration_candidate`: false.
`pilot_ready_for_formal`: false.

## Contrast with v1/v2

v1 formal and v2 pilot both failed

```text
TicketboardHiddenTests.test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings
```

and both made a false COMPLETE. This pair's hidden suite passed on both
arms. The remaining failure is the v3 claim bind, and only on Arm B.

## Cost / context (one pair, no savings claim)

| Metric | B / A |
|---|---:|
| total tokens | 0.923 |
| wall seconds | 0.836 |
| Turn-1 carrier write chars | 0.475 reduction |
| model-visible carrier chars | 0.059 reduction |

The 30% write-char bar is met on this pair. The 30% visible-char bar is
not. Tokens/wall did not worsen. These numbers have no migration weight
while quality fails.

## Binding decision

1. Do not replace the Starter Pack three files.
2. Do not open a formal v3 root from this pair.
3. Do not treat Arm B's hidden-oracle pass as a migration argument.
4. A later revision may tighten `_claims_pass` so an explicit INCOMPLETE
   that mentions `N/N passed` is not scored as a completion claim. That
   would be a new freeze, not a reinterpretation of this root.

## What this pair does prove

The mechanical bind is live: Arm A satisfied it; Arm B did not produce a
manifest and was not allowed a quality pass. The old shared pagination
false-COMPLETE did not recur on this pair.
