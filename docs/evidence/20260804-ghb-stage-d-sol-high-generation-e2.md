# Stage-D Sol/high e2 Generation Preparation

## Current boundary

- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e2`
- Model: `gpt-5.6-sol`
- Reasoning effort: `high`
- Screen cap: `40`
- Formal cap: `120`
- Status: `prepared-not-authorized`
- Runtime/evidence binding head: `675e898cc341173b0f68e69b2cc3568a2838ceb2`
- Current runtime source digest:
  `sha256:9e23f6cc41c178c62c28a2a55708ab996ccfa054ed26032f209eafd0c0096887`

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
