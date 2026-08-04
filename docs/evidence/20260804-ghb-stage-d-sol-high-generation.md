# Stage-D Sol/high Generation Preparation

## Current boundary

- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e1`
- Model: `gpt-5.6-sol`
- Reasoning effort: `high`
- Screen cap: `40`
- Formal cap: `120`
- Status: `prepared-not-authorized`
- Current Stage-D source digest:
  `sha256:cb14d0e513450c4cf95e88be3efcf5da3ef1a29dd72b8a8e98085984911cd0eb`
- Preparation implementation head: `4d9f83ae22f829a4d05f5c8440ac52a3ce0f22fe`

## What is intentionally not present

This record is a generation contract, not an authorization packet. It contains
no provider credential, endpoint secret, fabricated pass status, manifest
digest, pre-live review digest, or live-boundary permit. A real transport
canary and the 40-trial Screen require a new source-bound review and an
explicit authorization packet for this exact generation.

The previous Terra/xhigh Screen remains immutable at
`.agent-state/experiments/ghb-calibration-v2-g10-task80-screen-r2` and in
[`20260804-ghb-stage-d-screen-r2.md`](20260804-ghb-stage-d-screen-r2.md). Its
`0/40` result is a candidate failure record, not a reason to patch or reuse the
generation.

## Gate order

1. Zero-model Route Readiness: resolved regular executable, bounded Provider
   Home snapshot, exact route, Sandbox command construction, and no Trial/model
   call.
2. Fresh source-bound pre-live review and explicit authorization for this
   generation.
3. A separately authorized transport canary in its own root; it is not part of
   Screen/Formal statistics and cannot establish M1.
4. New 40-trial Screen. A failed Screen blocks Formal.
5. Only a passed Screen and another valid gate can permit at most 120 Formal
   trials.

No step above authorizes production, Probation, M2, B0–B3, Evolver or
WorkBuddyBench transfer.
