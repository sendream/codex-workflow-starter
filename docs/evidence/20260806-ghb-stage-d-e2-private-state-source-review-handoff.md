# Stage-D E2 Private-State Source Review Handoff

## Review scope

This handoff requests the Task 8 independent, source-bound, zero-model review
defined by
`docs/superpowers/plans/2026-08-06-stage-d-private-deployment-evidence-closure.md`.
It does not authorize Task 9, private-host execution, a Provider call, Canary,
Screen, Formal, M0, M1, M2, production, or any credential read.

The reviewer must treat all project-reported test and review outcomes below as
leads, not proof. The reviewer must inspect the frozen source, independently run
the bounded zero-model checks, and create the closed review record described
below.

## Frozen implementation

- Repository: `/home/lsy/code/codex-workflow`
- Implementation commit:
  `b08dde75b4c913051cbfa54cb6210c1aedab9745`
- Tracked worktree state before rebinding this handoff: clean
- Approved design:
  `docs/superpowers/specs/2026-08-06-stage-d-private-deployment-evidence-closure-design.md`
- Implementation plan:
  `docs/superpowers/plans/2026-08-06-stage-d-private-deployment-evidence-closure.md`
- Runner:
  `docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py`
  - SHA-256:
    `ffa80457a9d7f28e894afdd905ca289df59aa5bcdb53c1ae26d8444c986262c9`
- Verifier:
  `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py`
  - SHA-256:
    `1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c`
- Test:
  `docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py`
  - SHA-256:
    `2f9987ace27ba4b3929bb510c4e22d95622ac7828de6b9432135f0976ded7214`
- Frozen deployed Runtime commit:
  `bd619065577d2d4d5c6d6fb2b0d54161f9146d50`
- Frozen Test Receipt:
  `docs/evidence/20260805-ghb-stage-d-test-receipt.json`
- Required frozen-boundary command:

```bash
git diff --exit-code \
  bd619065577d2d4d5c6d6fb2b0d54161f9146d50 -- \
  tools/ghb_phase1b \
  docs/evidence/20260805-ghb-stage-d-test-receipt.json
```

Expected result: exit 0 and no output.

The root/operator invocation of the reviewed runner must additionally contain
this exact external provenance argument:

```text
--expected-implementation-commit
b08dde75b4c913051cbfa54cb6210c1aedab9745
```

Omission, malformed input, or any source-review record bound to a different
commit must fail before the verifier executor starts.

## Proposed child execution chain

`build_child_argv(verifier_fd=31, binding_fd=32,
deployment_record_fd=33)` is required to return exactly:

```text
/usr/bin/unshare
--net
--
/usr/bin/setpriv
--reuid=997
--regid=988
--clear-groups
--no-new-privs
--inh-caps=-all
--ambient-caps=-all
--bounding-set=-all
/usr/bin/env
-i
PYTHONDONTWRITEBYTECODE=1
PYTHONPATH=/opt/ghb-stage-d/live-source/bd619065577d2d4d5c6d6fb2b0d54161f9146d50
LC_ALL=C.UTF-8
/usr/bin/python3.12
/proc/self/fd/31
--binding-fd
32
--deployment-record-fd
33
```

The concrete descriptor integers are runtime allocations, not paths or
authorization. The invariant is three distinct inherited read-only descriptors
for reviewed verifier source, canonical input binding, and the frozen public
deployment record. The source review does not execute this root-owned chain.

## Project-reported TDD and verification leads

The reviewer must independently reproduce the applicable zero-model checks.

1. F81 strict RED before the source-only helper handoff:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py \
  IsolatedVerifierHelperSourceOnlyTests -v
```

Reported result before implementation: exit 1; 3 tests, 3 failures; every
isolated helper executed the matching timestamp-pyc marker.

2. F81/source/socket/CLI/architecture focused verification:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py \
  IsolatedVerifierHelperSourceOnlyTests \
  SourceOnlyModuleLoaderTests \
  SocketAuditHookTests \
  VerifierCliTests \
  RowWitnessArchitectureTests \
  AdversarialMatrixCoverageTests -q
```

Controller-reported result for the new implementation: exit 0; 40/40 in
13.686 seconds.

3. Full verifier test, two fresh controller runs:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py -q
```

Controller-reported results for the new implementation: exit 0; 248/248 twice,
in 21.209 and 19.921 seconds; zero failures, errors, or skips.

4. Source syntax without repository-local bytecode:

```bash
PYTHONPYCACHEPREFIX=/tmp/ghb-task8-review-pycache python3 -m py_compile \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py
```

Controller-reported result: exit 0.

5. Repository-level source self-check:

```bash
bash starter-pack/scripts/verify-workflow-self-check.sh
```

Controller-reported result: exit 0. This command contains a deliberate negative
eval that reports a missing case inside its own rejection test; the wrapper's
final exit code is the controlling result.

6. Additional static gates:

```bash
git diff --check
test ! -e \
  docs/evidence/__pycache__/20260806-ghb-stage-d-e2-private-state-verifier.cpython-312.pyc
git diff --exit-code \
  581507769ee3df8f3433254dcd4dfc56fa8f35da -- \
  experiments/generic-harness-benchmark
```

Controller-reported result: all exit 0.

7. F82/F83 exact regressions:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py \
  RootRunnerTests.test_review_record_commit_must_match_external_frozen_commit \
  RootRunnerTests.test_cli_returns_the_external_frozen_implementation_commit \
  RootRunnerTests.test_oversized_child_stream_fails_closed_and_bundle_is_frozen \
  RootRunnerTests.test_default_executor_caps_output_during_execution_and_reaps_process_group \
  -v
```

Controller-observed RED evidence before the fixes:

- the exact-commit interface was absent and a canonical all-zero commit was
  accepted by the old parser;
- a 64-byte limit froze a 65-byte synthetic stdout file;
- a real 1 MiB writer was only killed by the deadline and was reported as
  `deadline-exceeded`.

Controller-reported GREEN result: exit 0; 4/4 in 0.069 seconds. The synthetic
bundle persists at most 64 combined bytes. The real child returns
`output-limit-exceeded/confirmed/child-output-too-large`, the entire process
group is gone, and the persisted combined streams are at most 64 bytes.

8. Root runner lifecycle suite:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 \
  docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier-test.py \
  RootRunnerTests -v
```

Controller-reported result: exit 0; 64/64 in 6.090 seconds.

## Required independent review questions

The reviewer must independently determine at least the following:

1. Runner and verifier bytes match the frozen commit and digests above.
2. The source-review record parser is closed and fail-closed.
3. The child argv, descriptor inheritance, environment, UID/GID, capability,
   network and cwd boundaries match the approved design.
4. Private path inspection is descriptor-relative, no-follow, bounded, and does
   not emit credential content.
5. Success transcript facts and digests are recomputed rather than trusted from
   the child.
6. Process-group deadline, stream bounds, Git output/time bounds, Provider Home
   bounds, source identity and postflight checks are enforced.
7. F79/F80/F81 source-only execution boundaries prevent timestamp-pyc and
   dynamic-FD allowlist bypasses.
8. Task 6 remains exactly 28 regressions and the full zero-model suite passes.
9. `tools/ghb_phase1b`, the frozen Test Receipt and benchmark implementation are
   unchanged across the declared boundaries.
10. No unresolved S1 or S2 source finding remains.
11. F82 is closed by an external expected-commit input, not by a self-referential
    constant, and mismatch prevents executor invocation.
12. F83 is closed during runtime: a real output overflow terminates/reaps the
    process group and never persists more than the shared configured budget.

## Reviewer-owned record

Only after independent inspection and execution may the reviewer create:

`docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review.json`

The file must be canonical JSON with no extra fields and this exact schema:

```json
{
  "frozen_boundary": {
    "runtime_commit": "bd619065577d2d4d5c6d6fb2b0d54161f9146d50",
    "runtime_diff_status": "clean",
    "test_receipt_diff_status": "clean",
    "test_receipt_path": "docs/evidence/20260805-ghb-stage-d-test-receipt.json"
  },
  "implementation_commit": "b08dde75b4c913051cbfa54cb6210c1aedab9745",
  "record_type": "stage-d-private-deployment-source-review-v1",
  "reviewed_sources": {
    "runner": {
      "digest": "sha256:ffa80457a9d7f28e894afdd905ca289df59aa5bcdb53c1ae26d8444c986262c9",
      "tracked_path": "docs/evidence/20260806-ghb-stage-d-e2-private-state-runner.py"
    },
    "verifier": {
      "digest": "sha256:1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c",
      "tracked_path": "docs/evidence/20260806-ghb-stage-d-e2-private-state-verifier.py"
    }
  },
  "schema_version": 1,
  "unresolved_findings": [],
  "verdict": "PASS"
}
```

If the verdict is not PASS, the reviewer must not fabricate a PASS-shaped file.
It must instead return concrete findings and leave the review record absent.

## Unsupported claims and hard stop

Even a genuine Task 8 PASS supports only entry into a separately authorized
Task 9 zero-model host verification. It does not establish or authorize:

- execution of Task 9 or access to UID 997 private roots;
- closure of F74 or reconstruction of a host evidence bundle;
- Completion Authority refresh or Attestation;
- any Provider, Codex, model, network or credential use;
- Canary, Screen, Formal, M0, M1, M2, WorkBuddyBench, production or adoption.

Any commit drift in runner/verifier, any Runtime/Test Receipt drift, any
`INCONCLUSIVE`/`CHANGES_REQUIRED` verdict, or any unresolved S1/S2 finding blocks
Task 9 and requires a new implementation generation and review.
