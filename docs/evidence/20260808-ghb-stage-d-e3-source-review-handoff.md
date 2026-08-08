# Stage-D e3 Local Source Evidence Review Handoff

## Frozen identity

- Implementation commit: `244ca630d0d314372dd46cf1a79cba331f61b4e9`
- Benchmark baseline: `93f99979d84ebf0b31ac8897dffa25cfc8fefaa5`
- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e3`
- Evidence mode: local source-only, zero-model

## Artifact bindings

- Stage-D source digest: `sha256:7632b987cd2df86540707e07c7f663e545bf990a078bda014bb9c64e4fbc8d87`
- Test Receipt canonical digest: `sha256:03bf0b0f7a4954065486b824bd777f3299517992f0a9913cf9806abcc39716b0`
- Test Receipt file digest: `sha256:eed128f09cae5b4c7b8863e7828dd3d0b4e8d363a9a8584719bb426ad165bbd7`
- Source-evidence canonical digest: `sha256:b10836b9464363f606e5fce877adacf8218d1711e4d8387adee8c82964a024ce`
- Source-evidence file digest: `sha256:39406583d38c35db8cffc669db85ad2197befb0868bd1550c1df9003857c85fd`
- Observed tests: `test_count=558`, `executed_count=557`, `skip_count=1`

## Generation commands and results

The producer used a new local clone under an owner-controlled, non-group/world-writable parent. Expanded temporary paths are intentionally excluded from this handoff.

```bash
git clone --local --no-hardlinks --no-checkout --no-tags "$SRC" "$CHECKOUT"
git -C "$CHECKOUT" checkout --detach 244ca630d0d314372dd46cf1a79cba331f61b4e9
git -C "$CHECKOUT" remote remove origin
git -C "$CHECKOUT" for-each-ref --format='delete %(refname)' refs/heads |
  git -C "$CHECKOUT" update-ref --stdin
```

Result: each command exited `0`; HEAD was detached at the implementation commit, Git status was clean, remote count was `0`, and local branch count was `0`.

The Test Receipt was emitted and replayed with `/usr/bin/python3.12`, `PYTHONDONTWRITEBYTECODE=1`, and `PYTHONPATH=.` through:

```python
receipt = emit_test_receipt(root, output)
validate_test_receipt_against_root(receipt, root)
```

Result: exit `0`; 558 tests were discovered, 557 executed, and one was skipped with the recorded reason.

The source manifest was then built from `stage_d_source_digest(root)`, `stage_d_source_digest_at_commit(root, implementation_commit)`, Git observations, and the replayed Test Receipt. Result: exit `0`; worktree and committed source digests matched, and runtime and benchmark diffs were clean.

## Independent reviewer checklist

The reviewer must use a second local detached clone and independently establish all of the following instead of trusting producer booleans:

1. The evidence commit has exactly one parent, equal to the implementation commit.
2. Only the design, implementation plan, three evidence artifacts, and root `task_plan.md`, `findings.md`, and `progress.md` changed.
3. `tools/ghb_phase1b/` has zero diff from the implementation commit.
4. `experiments/generic-harness-benchmark/` has zero diff from the benchmark baseline.
5. The checkout starts clean and has no remote or local branch refs.
6. Worktree and committed Stage-D source digests both equal the recorded digest.
7. The Test Receipt has the closed schema, correct canonical and file digests, and replays in full with the recorded counts.
8. The source-evidence manifest has its exact closed shape and a valid self-digest.
9. No forbidden artifact, external action, or unsupported root-state claim is present.

Any mismatch, replay failure, source drift, unexpected path, unsupported claim, or missing evidence requires `FAIL` or `INCONCLUSIVE`.

## Explicitly absent by design

This package does not contain or establish:

- bounded Home or credential evidence;
- Materials, Route Readiness, or a Readiness Manifest;
- deployment or Completion Authority evidence;
- authorization or permit issuance;
- Canary, Screen, Formal, Provider, API, or model execution;
- M0, Instrument Attestation, Phase 1B, or production readiness;
- push or published-review authority.

The maximum allowed claim before independent review is `e3-local-source-evidence-generated / local-source-review-pending`.
