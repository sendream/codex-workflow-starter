# Stage-D Sol/high Generation Preparation

## Current boundary

- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e1`
- Model: `gpt-5.6-sol`
- Reasoning effort: `high`
- Screen cap: `40`
- Formal cap: `120`
- Status: `prepared-not-authorized`
- Current Stage-D source digest:
  `sha256:008de19aedf16d031e253aec65de61c11820699459e1b790aa844878a939abfb`
- Preparation implementation head: `7a90b60b98a42e4a29eba46034daa365dbd00ca9`
- Review checkout head: `bab625806784b58b5dab68a1b15488c36ff8f38e`

本记录只表示当前非授权 Generation 准备状态；任何 source-bound review 只覆盖其明确
绑定的 runtime/source digest，旧 review 不得复用。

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
