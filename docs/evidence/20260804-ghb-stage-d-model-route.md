# Stage-D model route and upgrade policy

## Historical route record

本文件记录的是已废止的 Terra/xhigh 路线，保留用于解释旧 Screen，不是当前活动路由。
当前活动路线由
[`20260804-ghb-stage-d-sol-high-generation-e2.md`](20260804-ghb-stage-d-sol-high-generation-e2.md)
和 live-gate hardening evidence 维护。

## Historical route

The Stage-D fixed-model adapter uses the explicit route:

```text
model: gpt-5.6-terra
reasoning effort: xhigh
adapter: Codex CLI bridge
codex CLI: 0.146.0 (the locally approved binary is bound by digest in the live packet)
token accounting: unavailable until the provider usage channel is independently captured
```

The historical user-facing spelling was normalized to the available
`gpt-5.6-terra` model identifier. That route is not a floating `latest` alias,
but it is no longer eligible for new live runs:
the exact model, CLI binary, configuration, auth-home path, provider epoch and
resource contract must be frozen in the Stage-D authorization packet before a
Screen campaign.

The active replacement is a new generation using `gpt-5.6-sol/high`; it must not
reuse any Terra Screen/Formal trial or authorization.

## Upgrade rule

At the start of a future campaign, resolve the current model catalog and record
the selected exact identifier. If a newer GPT-5.6 route or GPT-6 route becomes
available, create a new generation with a new `provider_epoch`, model/config
digests and Stage-D authorization packet; rerun the 40-trial Screen. For a GPT-6
route, start at `high` reasoning effort unless the new model's official guidance
and a separately approved calibration justify another setting. Never change the
model or effort inside the existing 40/120 trial envelope.

## Security boundary

The bridge receives the Host-built Candidate bundle on stdin and emits exactly
one canonical `stage-d-candidate-output-v1` JSON object. It invokes Codex with
`--ignore-user-config`, `--ephemeral`, `--sandbox read-only`,
`--skip-git-repo-check`, an explicit model and effort, and a temporary output
schema/last-message file. Credentials are not stored in this repository; the
live packet only binds the approved absolute executable, argv, auth-home digest,
endpoint/provider epoch and configuration digest.

The live packet additionally binds the bridge entrypoint, Stage-D runtime source
digest and a fresh source-bound prelive review digest. Before a live permit is
issued, the boundary recomputes the approved executable/home digests, rejects
the test-only fake seam, and requires a closed bridge argv. The bridge runs the
inner process in its own process group, cleans descendants, and reads the final
response with a bounded `O_NOFOLLOW` descriptor. These are authorization and
evidence-boundary properties; they do not imply that a model trial has run.

This route document is a routing contract, not evidence of a model run. It does
not establish M1, authorize Phase 1B, or make a local-unsigned Attestation a
third-party certification.

## Canary-only model binding when the Provider has no immutable model artifact

OpenAI's public surface does not expose a verifiable immutable backend model
artifact or provider epoch for this route. That fact is represented explicitly;
it is never filled with `latest`, a guessed hash, or a digest of the model name.

The authorization and manifest contracts therefore support two distinct binding
kinds:

```text
immutable-artifact  → eligible for a future phase only when independently verified
route-contract      → one Canary only; never Screen, Formal, or Production
```

`route-contract` is the canonical digest of the exact provider id, logical
endpoint, exact model id, reasoning effort, provider observation and the explicit
`provider-immutable-artifact-unavailable` status. It is a route contract, not a
model binary digest and not evidence that the backend stayed unchanged. The
live validator rejects this kind for Screen/Formal before any process is
launched. The Canary pre-live review path also remains non-authorizing and must
not establish a new M0 or Attestation claim. If a legacy G10 result is included
in a Canary composite handoff, the composite must carry the canonical runtime
review record itself; a bare review digest is not enough to create a permit.
