# Stage-D Private Deployment Evidence Design Review

## Review identity

- Reviewer: isolated Codex subagent
- Model: `gpt-5.6-sol`
- Reasoning effort: `max`
- Mode: read-only, zero-model
- Base: `bd619065577d2d4d5c6d6fb2b0d54161f9146d50`
- Reviewed head: `510b212e6bf9c44032ffba9e06ec4bad3854beb9`
- Provider/API/model calls: `0`
- Canary/Screen/Formal: not executed
- Credential content: not read

## Verdict

`REVIEWER_VERDICT: CHANGES_REQUIRED`

The reviewer found no S0 issue and independently observed no change under
`tools/ghb_phase1b/` or the frozen Test Receipt between the base and reviewed
head. The approach remains valid, but the written design was not ready for
`writing-plans`.

## Accepted blocking findings

1. The verifier digest needed an external pre-execution anchor, a new
   fail-if-exists root-owned run directory, and a binding between the bytes
   actually executed and the bytes later included in the evidence pack.
2. Process identity needed all real/effective/saved/filesystem UID/GID values,
   an empty supplementary group set, all five Linux capability sets including
   `CapBnd`, `NoNewPrivs`, cwd, environment and exact launch arguments.
3. Private path checks needed safe parent traversal, no-follow descriptor
   operations, stable double scans for the Provider Home, and a reconstructible
   closed Authority probe projection rather than a bare `pass` string.
4. `provider_calls=0`, `canary_executed=false` and
   `canary_authorized=false` were too broad for this verifier. The verifier
   must run without external networking and report only its own non-invocation
   plus the absence of exact run targets.

## State consistency finding

Some historical root-state paragraphs still described push/deployment as
pending, while the current deployment is already present. The approach had
been approved, but the reviewed written design had not passed review. Current
state must therefore distinguish:

```text
approach = approved
written_design_review = changes-required
runtime = deployed
private_evidence_implementation = pending
canary = blocked
```

## Disposition

The findings are accepted for the written-design revision. They do not modify
the deployed Runtime and do not authorize implementation, Canary, Provider
calls, Screen, Formal, M0, Attestation or production.
