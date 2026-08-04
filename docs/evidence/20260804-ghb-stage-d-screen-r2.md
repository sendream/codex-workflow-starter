# Stage-D G10 Screen execution record

## Scope

- Suite generation: `ghb-calibration-v2-g10`
- Experiment output: `.agent-state/experiments/ghb-calibration-v2-g10-task80-screen-r2`
- Frozen benchmark implementation: `021ed4e0196d7149084f905453fae443510cf14e`
- Stage-D source digest: `sha256:6f46913013ba5c7c8f106e4aedd339d0c6d9a86eb940f5a95232f0124323c9b5`
- Model route: `gpt-5.6-terra` / `xhigh`
- Authorization id: `stage-d-g10-screen-20260804-user-authorized-r1`
- Manifest digest: `sha256:dc50d565aa9bf7d94841bd35e215c33b54d7d3a54f76cd8b5ef7676ba8f54b19`
- Live-boundary digest: `sha256:d67e799b541b1e4fe42bf3c483e40491f62b5eb996f03aec9a436ff09800cc8f`
- Read-scope probe digest: `sha256:3cd24a65df16ca8baf0a1abd1afcc434faa3a862097fb2dec14bbe03e875ffec`

## Result

The authorized coordinator executed all 40 scheduled Screen trials in a fresh
output root. The ledger was independently re-read and its digest matched the
report:

```text
trial_count=40
unique_trial_ids=40
passed_count=0
screen_passed=false
return_code=2 for all 40 trials
failure_domain=candidate for all 40 trials
timed_out=false for all 40 trials
token_status=unavailable for all 40 trials
records_digest=sha256:584f0b20be01cdcf2e37de6336bf3655057ea1e145c6047df0f878e33867a7a5
schedule_digest=sha256:7738e201044f9462be848e3ef64aeb432d3c37134077ba0eab0d08521b226b22
```

This is a **failed Screen execution**, not M1 evidence. No Formal trials were
started, no Attestation was promoted, and no result from this campaign may be
reclassified as an infrastructure replacement or merged into another model
generation.

## Setup attempt before r2

The first authorized launch root (`task80-screen-r1`) stopped before any model
invocation because the shell environment omitted
`experiments/generic-harness-benchmark/runner` from `PYTHONPATH`. The failure
is recorded in that root as `setup-failure.json`; it is not part of the 40-trial
Screen ledger. A 40-trial projection-only preflight then passed before r2.

## Boundary and next action

The authorization, source, manifest, and read-scope bindings were stable for
all 40 trials. The observed exit code is retained as a candidate failure; the
bridge does not retain raw provider stderr in the ledger, so the precise local
CLI/provider cause is not inferred from this record. A different model route
must use a new experiment generation, new manifest, new authorization packet,
and a fresh pre-live review; the failed Terra campaign is immutable and must
not be patched or reused.

