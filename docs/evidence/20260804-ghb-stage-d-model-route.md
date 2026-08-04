# Stage-D model route and upgrade policy

## Frozen route for the current campaign

The Stage-D fixed-model adapter uses the explicit route:

```text
model: gpt-5.6-terra
reasoning effort: xhigh
adapter: Codex CLI bridge
codex CLI: 0.146.0 (the locally approved binary is bound by digest in the live packet)
token accounting: unavailable until the provider usage channel is independently captured
```

The user-facing `gpt-5.6-treea-xhigh` spelling is normalized to the available
`gpt-5.6-terra` model identifier. The route is not a floating `latest` alias:
the exact model, CLI binary, configuration, auth-home path, provider epoch and
resource contract must be frozen in the Stage-D authorization packet before a
Screen campaign.

`gpt-5.6-sol` with `max` reasoning is reserved for the independent route advisor
and review context. It is not the fixed-model runner for this generation and it
must not be substituted into an in-progress Screen/Formal campaign.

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
