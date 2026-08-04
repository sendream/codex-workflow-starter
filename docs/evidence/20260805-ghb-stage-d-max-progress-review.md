# Stage-D max independent progress review

这是只读、非授权的独立审查摘要，不是 Canary 许可，也不是 Provider 调用证明。

## Review identity

- Reviewer: isolated Codex subagent, `gpt-5.6-sol`, reasoning `max`
- Reviewed commit: `eda1e305e8111b68ed83d8da5b0c5bceb1f964a2`
- Review scope: current Stage-D runtime, network boundary, root-state gate, pre-Canary readiness
- Provider/API calls: `0`
- Credentials read: `false`
- Verdict: `NO-GO`

## Evidence boundary

- Independently checked the committed runtime source, egress guard, sandbox construction, local test/compile/diff evidence, and phase gate documents.
- The reviewer did not treat project-reported Provider, Gate, Attestation, or `.agent-state` summaries as independent proof.
- The reviewer did not run Screen/Formal or the e2 Transport Canary.

## Blocking findings

| id | finding | disposition |
|---|---|---|
| F34 | Guard `max_connections=8` is currently a listen backlog, not an enforced connection/concurrency/byte/time budget. | hard-blocked |
| F35 | No complete zero-model `bwrap --unshare-net -> loopback proxy -> Unix socket -> Host Guard -> fake upstream` integration test. | hard-blocked |
| F36 | Bounded Codex Home authentication-material visibility to Candidate/tool subprocesses is not proven. | hard-blocked |
| F37 | Strict root-state task/run/reviewer traceability gate is not closed. | hard-blocked |
| F38 | Exact implementation has not been pushed to the remote review target. | hard-blocked |

## Review boundary

The current generation remains `prepared-not-authorized`. The historical e1 Canary is terminal and must not be retried. The e2 Canary, Screen, Formal, M0, Attestation, M1, M2, WorkBuddyBench, Evolver, Probation, and production claims remain blocked or unsupported.

## Required next order

1. Enforce Guard quotas.
2. Add the zero-model fake-upstream integration and bypass negatives.
3. Prove or remove bounded-Home credential visibility.
4. Make the root-state strict gate pass and rebind all digests.
5. Push the exact implementation.
6. Run a fresh source-bound max review against the remote HEAD.

No real Provider call is authorized by this document.

## Local closure after this review (non-authorizing)

The reviewed `eda1e30` findings were addressed locally with TDD before the next remote review:

| finding | local disposition | evidence |
|---|---|---|
| F34 | fixed locally; bounded worker/connection/byte/time limits, close budget, receipt validation and wrong-SNI accounting added | `tools/ghb_phase1b/egress_guard.py`, focused guard tests |
| F35 | fixed locally; zero-model fake-upstream relay, wrong-SNI, IPv4/IPv6/UDP direct-bypass and proxy-cap tests added | `tools/ghb_phase1b/tests/test_egress_integration.py` |
| F36 | fixed locally; nested local Codex sandbox probe verifies workspace access without credential readability and with zero model calls | `tools/ghb_phase1b/sandbox_runtime.py`, credential-boundary tests |
| F37 | fixed locally; current task/run manifest and strict root-state gate now pass | `.agent-state/runs/20260805-ghb-stage-d-pre-canary-hardening/manifest.json` (ignored local artifact), root self-check |
| F38 | fixed locally; commit `9477b2253701cbcce0dfede6acba5f812a1457cf` is pushed; fresh remote review pending | `git rev-list --left-right --count origin/main...HEAD` |

Local verification currently reports `269/269` tests passing, compileall passing, `git diff --check` passing, and strict root-state self-check passing. Commit `9477b2253701cbcce0dfede6acba5f812a1457cf` is pushed to `origin/main`; these remain local facts until a new isolated `gpt-5.6-sol/max` reviewer confirms the exact remote source and evidence. No e2 authorization or Provider call is implied. The historical e1 generation remains terminal and is not retried.

## Fresh remote review of `4ba75fe` (non-authorizing)

A new isolated `gpt-5.6-sol/max` reviewer independently bound its review to
remote `4ba75feb60d439f9d8ca11508c133f36c90a9bfc`. It reproduced `274/274`
Stage-D tests, the egress/credential boundary checks, compileall,
`git diff --check`, and the strict root-state checks without Provider/API
calls, credential reads, Canary, Screen, or Formal execution.

The verdict was `NO-GO` for e2 Canary. It found:

| finding | disposition |
|---|---|
| Canary success did not require a valid closed positive Egress Receipt, and `model_call_count` was inferred from `failure_domain` | fixed locally in `f7977d9`; fresh remote review required |
| Receipt limits were not compared field-by-field with the current Policy after digest recomputation | fixed locally in `f7977d9`; all limit mutation tests added |
| Readiness JSON/Markdown and e2 materials still referenced stale runtime/source evidence and omitted the current credential-boundary check | refreshed locally to runtime `f7977d9`, source `sha256:b65cc1…`, and 274 tests; fresh remote review required |

The local fixes are not a Canary authorization and are not yet an independent
PASS. The exact current runtime commit is `f7977d98d1ac91f7414d10cafbd0d82c648ebc19`;
the next safe action is to push the runtime and evidence updates, then request a
new source-bound max review. e2, Screen, Formal, M0 and Attestation remain
blocked.
