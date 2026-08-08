# Stage-D e3 Local Source Evidence Design

## Status and authority

This design implements the separately authorized gate that follows the immutable e3 local implementation commit.

- Implementation commit: `244ca630d0d314372dd46cf1a79cba331f61b4e9`
- Frozen benchmark baseline: `93f99979d84ebf0b31ac8897dffa25cfc8fefaa5`
- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e3`
- Allowed: local clean-checkout source evidence, a local evidence commit, isolated local review, and a local review-record commit.
- Prohibited: push, network/Provider/API/model calls, bounded Home or credential reads, deployment, Authority operations, authorization or permit issuance, Canary, Screen, Formal, M0, Instrument Attestation, and production actions.

The user approved **source-only Scheme A**. This gate deliberately excludes host-bound Materials, Route Readiness, and Readiness Manifest artifacts.

## Goal

Create a replayable, non-authorizing evidence package showing that the exact e3 implementation source closure and its frozen zero-model tests can be reconstructed from a detached local clean checkout. Then obtain an isolated local review of the evidence commit.

The strongest allowed result is:

```text
LOCAL_SOURCE_EVIDENCE_PASS
eligible_to_request_separate_push_authorization = true
```

It does not mean the evidence has been published, and it does not establish pre-live readiness or any live-phase authority.

## Why the scope is source-only

The current repository has complete source-digest and Test Receipt interfaces:

- `stage_d_source_digest()` and `stage_d_source_digest_at_commit()`;
- `emit_test_receipt()` and `validate_test_receipt_against_root()`.

The host-bound layer is not portable at this gate:

- the tracked Materials template is an e2 artifact and there is no public e3 Materials emitter;
- Route Readiness reads bounded Home authentication metadata and depends on host CLI/runtime paths;
- Readiness Manifest v2 requires Authority deployment evidence that does not exist for e3;
- reusing e2 host or Authority artifacts would violate generation isolation.

Therefore this gate must not manufacture or inherit those artifacts.

## Architecture and data flow

```text
exact local implementation commit 244ca630...
  -> detached local clone, no remote/branch refs, clean status
  -> source digest from worktree and from committed bytes
  -> frozen Test Receipt emitted and replayed
  -> canonical source-evidence JSON + review handoff
  -> local evidence commit, direct child of 244ca630...
  -> second detached local clone of the evidence commit
  -> isolated reviewer independently recomputes every source/test fact
  -> local review record commit
  -> stop before push or any host/live gate
```

No Git worktree or branch is created. The clean checkout is a local `git clone --no-hardlinks --no-checkout --no-tags`, detached at the exact commit, with its origin and local branch refs removed before evidence generation. Its temporary root is created under the owner-controlled `/home/lsy/code/` parent chain, not shared-writable `/tmp`, because the frozen authority-pin tests intentionally reject replaceable ancestors.

## Evidence commit

The evidence commit must be the direct single-parent child of `244ca630d0d314372dd46cf1a79cba331f61b4e9`. It may change only:

- `docs/superpowers/specs/2026-08-08-stage-d-e3-local-source-evidence-design.md`
- `docs/superpowers/plans/2026-08-08-stage-d-e3-local-source-evidence-implementation.md`
- `docs/evidence/20260808-ghb-stage-d-e3-test-receipt.json`
- `docs/evidence/20260808-ghb-stage-d-e3-source-evidence.json`
- `docs/evidence/20260808-ghb-stage-d-e3-source-review-handoff.md`
- `task_plan.md`
- `findings.md`
- `progress.md`

It must not modify `tools/ghb_phase1b/`, `starter-pack/`, `experiments/generic-harness-benchmark/`, any old e1/e2 evidence, or any host/runtime contract.

### Test Receipt

`20260808-ghb-stage-d-e3-test-receipt.json` is emitted by `emit_test_receipt()` in the clean checkout. Its schema and self-digest remain owned by `tools/ghb_phase1b/test_receipt.py`. The test count is observed, never prefilled.

### Source evidence manifest

`20260808-ghb-stage-d-e3-source-evidence.json` is canonical JSON with exactly these top-level fields:

```text
record_type
schema_version
generation
implementation_commit
benchmark_baseline_commit
clean_checkout
source
test_receipt
procedure_boundary
digest
```

Closed nested fields:

```text
clean_checkout:
  detached_head
  git_status_clean
  remote_count
  local_branch_count

source:
  worktree_digest
  committed_digest
  digests_match
  runtime_diff_clean
  benchmark_diff_clean

test_receipt:
  path
  canonical_digest
  file_digest
  test_count
  executed_count
  skip_count
  replayed

procedure_boundary:
  local_clone_only
  bounded_home_read
  credential_read
  provider_calls
  model_calls
  deployment_performed
  authority_operation_performed
  authorization_or_permit_issued
  canary_executed
```

The manifest has no producer-controlled `pass` field. Its `digest` is SHA-256 over canonical JSON bytes of the other fields.

### Handoff

The handoff binds the exact implementation commit, source and Test Receipt digests, evidence artifact file digests, exact commands and claim boundary. It must explicitly state that Materials, Route Readiness, Readiness Manifest, deployment and live artifacts are absent by design.

## Independent local review

The reviewer receives the evidence commit SHA, implementation commit SHA, artifact paths, and exact commands. It must use a second local detached clone and must not accept the manifest's booleans or root-document summaries as proof.

The reviewer independently verifies:

1. the evidence commit has one direct parent equal to the implementation commit;
2. the evidence commit has zero diff under `tools/ghb_phase1b/` and the benchmark tree;
3. the checkout has no remote or local branch refs and starts clean;
4. worktree and committed Stage-D source digests are equal to the recorded digest;
5. Test Receipt schema, canonical digest, file digest, test count and full replay all match;
6. the source-evidence manifest has the exact closed shape and valid canonical digest;
7. no forbidden artifact or external action is introduced;
8. root state makes only a local source-evidence claim.

The reviewer returns `PASS`, `FAIL`, or `INCONCLUSIVE`. Any mismatch, replay failure, source/runtime drift, unexpected file, or unsupported claim blocks the review.

## Review record commit

Only after a genuine reviewer `PASS`, create:

- `docs/evidence/20260808-ghb-stage-d-e3-source-review.json`
- updated `task_plan.md`, `findings.md`, and `progress.md`.

The review record is canonical JSON with an independently recomputed self-digest and records:

```text
record_type
schema_version
reviewer_id
implementation_commit
evidence_commit
evidence_parent_verified
clean_checkout_verified
source_digest
source_digest_recomputed
test_receipt_digest
test_receipt_replayed
runtime_diff_clean
benchmark_diff_clean
forbidden_actions_absent
unresolved_findings
verdict
limitations
eligible_to_request_separate_push_authorization
review_record_digest
```

The review-record commit may not edit the already reviewed evidence bytes.

## Failure handling

- Evidence-generation failure: preserve no tracked partial evidence; report the failing command and stop.
- Evidence commit with wrong parent or source drift: reject it and return to the owning implementation stage.
- Reviewer `FAIL` or `INCONCLUSIVE`: keep push and all host/live gates blocked; fix only the owning evidence or implementation stage and require a new exact review.
- Any request for Home, credentials, Authority, deployment or live execution: stop and request separate authorization.

## Final boundary

After local review `PASS`, the repository may state only that the local source evidence is reconstructible and that a separate push authorization may be requested. Push, published review, host-bound pre-live evidence and every live phase remain blocked.
