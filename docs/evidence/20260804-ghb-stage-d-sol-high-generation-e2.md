# Stage-D Sol/high e2 Generation Preparation

## Current boundary

- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e2`
- Model: `gpt-5.6-sol`
- Reasoning effort: `high`
- Screen cap: `40`
- Formal cap: `120`
- Status: `prepared-not-authorized`
- Runtime implementation head: `eef3c2f72a43761c1023dee3e867080a2c709e00`
- Current runtime source digest:
  `sha256:dc3099df51e1230ffb054dc02eed35578257f9b9d2fee7c6dc4a7889941f2a76`

This is a successor-generation preparation record, not an authorization
packet. It contains no provider credential, endpoint secret, permit, nonce,
manifest digest, or live-boundary authorization.

## Gate order

1. Zero-model Route Readiness: resolved regular executable, bounded Provider
   Home snapshot, exact route, Sandbox command construction, and zero model
   calls.
2. Fresh source-bound independent review and explicit authorization for this
   exact e2 generation.
3. A separately authorized one-attempt Transport Canary in its own root. It is
   not part of Screen/Formal statistics and cannot establish M0, Attestation,
   or M1.
4. Only a successful Canary and a later independent gate can permit a new
   40-trial Screen; Formal remains separately authorized and blocked otherwise.

Provider Epoch is currently unavailable on the public OpenAI surface. This
keeps the route contract Canary-only; it is not evidence that Screen or Formal
is ready.
