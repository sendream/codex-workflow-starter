# Stage-D Provider Home and real executable zero-model probe

## Finding

The host `codex` command is an NVM symlink and the full `/home/lsy/.codex`
directory is approximately 41 GB, including sessions, logs, caches and other
historical state. The Stage-D safety contract intentionally rejects a symlink
executable and an unbounded home digest; this is not a reason to broaden the
mount or digest limits.

## Local remediation

`prepare_codex_home_snapshot()` creates a disposable, owner-controlled home
containing only:

- required `auth.json`;
- optional `config.toml`;
- no sessions, logs, caches, plugins, attachments or history.

The source files are copied through no-follow descriptors, bounded to the
existing home-file limit, checked for single-link regular-file identity, fsynced
and written with private permissions. The original home is never mounted.

The authorized executable must be the resolved regular file:

```text
/home/lsy/.nvm/versions/node/v22.22.2/lib/node_modules/@openai/codex/bin/codex.js
```

The original `.../bin/codex` symlink remains rejected by design.

With the disposable snapshot, a host-only `node codex.js --version` probe
returned exit code `0` (`codex-cli 0.146.0`), with `model_call_count=0`. Only
the bounded stderr byte count was retained; raw provider/CLI stderr was not
written to the ledger or this evidence file.

## Probe result

A host-only Route Readiness probe using the resolved executable and disposable
Provider Home passed all checks:

- generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e1`;
- model: `gpt-5.6-sol`;
- reasoning effort: `high`;
- `passed=true`;
- `model_call_count=0`;
- no `codex exec` invocation;
- no provider/network request.

This is stronger local route evidence, not authorization, a Transport Canary,
a Screen result, or M1 evidence. A fresh source-bound review must bind the new
implementation digest before any real endpoint call.
