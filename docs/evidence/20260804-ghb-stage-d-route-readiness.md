# Stage-D Route Readiness Evidence Boundary

## Zero-model scope

`tools/ghb_phase1b/route_readiness.py` performs only deterministic host checks:

- exact `gpt-5.6-sol` / `high` route and non-floating generation name;
- executable, Node shebang/runtime (when required), and Codex Home/configuration shape plus bounded digests;
- approved bridge argv route equality;
- Workspace shape and Bubblewrap command construction.

The readiness result has `model_call_count=0`. It does not create a Screen or
Formal ledger, load a hidden Oracle, or contact a provider. Its report belongs
in a dedicated readiness root and is not an M1 result.

The latest local Sol/high-shaped probe used a disposable test executable (not
Codex and not a provider) and returned `passed=true`, `model_call_count=0`,
with readiness digest
`sha256:5976f04982dcdaa65c3658ed69b687d7b2fa75bccc2172ccd3b2fa12c618a0c1`.

## Transport canary scope

`tools/ghb_phase1b/transport_canary.py` is a separate, four-case RPC envelope
using a sealed `AuthorizedCommandAdapter`. Its report is bound to the exact
experiment generation, manifest digest, live-boundary digest, model and
authorization id. It records only bounded output digests and typed failure
fields; raw provider stderr is not copied into the report.

The coordinator rejects an authorized Screen unless a passed canary report is
provided and all of those bindings match. The canary has its own root and does
not populate `screen/`, `formal/`, or any benchmark ledger. A canary pass is a
transport readiness fact, not Harness sensitivity and not M1.

## Stop conditions

- No real Sol/high canary has been run by this preparation change.
- No new model Screen has been run.
- Formal remains blocked until a fresh Screen passes.
- M1, M2, Production, Probation and external transfer remain unsupported.
