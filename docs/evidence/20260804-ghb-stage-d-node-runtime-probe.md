# Stage-D Node runtime closure probe

## Scope

This is zero-model integration evidence for the Stage-D outer namespace. It
does not establish M1, issue an Attestation, or authorize Phase 1B.

## Finding and fix

The approved Codex executable is `codex.js` with an `#!/usr/bin/env node`
shebang. The first sandbox command contract exposed only the closed system
PATH, so a live invocation would not find the bound Node runtime. A focused
test was added and observed failing before the implementation change.

The fix keeps the system PATH closed and prepends only the `bin` directory of
the Node runtime discovered from the approved executable. The runtime root is
already bound read-only by the existing Stage-D namespace contract.

## Verification

- Focused regression: RED before the fix, GREEN after the fix.
- Stage-D unit suite: `117/117`.
- Python compile, `git diff --check`, frozen benchmark-scope check and repository
  self-check: pass.
- Zero-model Bubblewrap integration probe: the same namespace reached
  `codex-cli 0.146.0`; no model request was made.
- New Stage-D source digest:
  `sha256:6f46913013ba5c7c8f106e4aedd339d0c6d9a86eb940f5a95232f0124323c9b5`.

The source-bound pre-live review must be regenerated for this digest before a
new authorization packet or any model Screen run.
