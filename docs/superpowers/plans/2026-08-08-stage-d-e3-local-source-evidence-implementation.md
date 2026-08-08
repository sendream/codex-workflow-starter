# Stage-D e3 Local Source Evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate and locally review a source-only, clean-checkout evidence package for the exact e3 implementation commit without touching host-bound or live systems.

**Architecture:** Evidence is generated from a detached local clone of the immutable implementation commit. Existing source-digest and Test Receipt owners produce the typed facts; a canonical source-evidence manifest and handoff bind them. A second isolated clone independently replays the package before a separate local review-record commit.

**Tech Stack:** Git, Python 3.12 standard library, `tools.ghb_phase1b.frozen_inputs`, `tools.ghb_phase1b.test_receipt`, canonical JSON, SHA-256, `unittest`.

## Global Constraints

- Exact implementation commit: `244ca630d0d314372dd46cf1a79cba331f61b4e9`.
- Exact benchmark baseline: `93f99979d84ebf0b31ac8897dffa25cfc8fefaa5`.
- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e3`.
- Use a local clone, detached HEAD, no Git worktree, no branch and no network remote.
- Do not modify `tools/ghb_phase1b/`, `starter-pack/`, `experiments/generic-harness-benchmark/`, or old e1/e2 evidence.
- Do not read bounded Home or credentials.
- Do not call Provider/API/model, deploy, operate Authority, issue authorization/permit, execute Canary/Screen/Formal, claim M0/Attestation/production, or push.
- Materials, Route Readiness and Readiness Manifest are not part of this source-only package.

---

### Task 0: Freeze the source-only evidence contract

**Files:**
- Create: `docs/superpowers/specs/2026-08-08-stage-d-e3-local-source-evidence-design.md`
- Create: `docs/superpowers/plans/2026-08-08-stage-d-e3-local-source-evidence-implementation.md`

**Interfaces:**
- Consumes: immutable implementation HEAD and source-only authorization.
- Produces: exact artifact schemas, claim boundary and two-commit sequence.

- [ ] **Step 1: Verify the immutable stop**

Run:

```bash
test "$(git rev-parse HEAD)" = "244ca630d0d314372dd46cf1a79cba331f61b4e9"
git diff --exit-code 93f99979d84ebf0b31ac8897dffa25cfc8fefaa5 -- experiments/generic-harness-benchmark
git diff --exit-code 244ca630d0d314372dd46cf1a79cba331f61b4e9 -- tools/ghb_phase1b
```

Expected: exit 0 and no output. The only allowed uncommitted files at this point are this design and plan.

- [ ] **Step 2: Check the written scope**

Run:

```bash
rg -n "T[B]D|T[O]DO|implemen[t] later|fil[l] in" \
  docs/superpowers/specs/2026-08-08-stage-d-e3-local-source-evidence-design.md \
  docs/superpowers/plans/2026-08-08-stage-d-e3-local-source-evidence-implementation.md
```

Expected: no matches.

---

### Task 1: Generate and commit clean-checkout source evidence

**Files:**
- Create: `docs/evidence/20260808-ghb-stage-d-e3-test-receipt.json`
- Create: `docs/evidence/20260808-ghb-stage-d-e3-source-evidence.json`
- Create: `docs/evidence/20260808-ghb-stage-d-e3-source-review-handoff.md`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Consumes: `stage_d_source_digest()`, `stage_d_source_digest_at_commit()`, `emit_test_receipt()`, `validate_test_receipt_against_root()`.
- Produces: one evidence commit whose direct parent is the immutable implementation commit.

- [ ] **Step 1: Create a detached local clean checkout**

Run from the implementation repository:

```bash
IMPL=244ca630d0d314372dd46cf1a79cba331f61b4e9
SRC=/home/lsy/code/codex-workflow
ROOT="$(mktemp -d /home/lsy/code/.ghb-e3-clean-evidence.XXXXXX)"
CHECKOUT="$ROOT/repo"
STAGING="$ROOT/staging"
mkdir -m 700 "$STAGING"
git clone --local --no-hardlinks --no-checkout --no-tags "$SRC" "$CHECKOUT"
git -C "$CHECKOUT" checkout --detach "$IMPL"
git -C "$CHECKOUT" remote remove origin
git -C "$CHECKOUT" for-each-ref --format='delete %(refname)' refs/heads | git -C "$CHECKOUT" update-ref --stdin
test "$(git -C "$CHECKOUT" rev-parse HEAD)" = "$IMPL"
test -z "$(git -C "$CHECKOUT" status --porcelain=v1 --untracked-files=all)"
test -z "$(git -C "$CHECKOUT" for-each-ref refs/heads refs/remotes)"
```

Expected: exit 0. The parent chain is owner-controlled and not group/world writable, so the frozen authority-pin safety test remains valid. Preserve `ROOT`, `CHECKOUT`, and `STAGING` through Task 1.

- [ ] **Step 2: Emit and replay the frozen Test Receipt**

Run:

```bash
cd "$CHECKOUT"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /usr/bin/python3.12 - "$STAGING/test-receipt.json" <<'PY'
import json
import sys
from pathlib import Path
from tools.ghb_phase1b.test_receipt import emit_test_receipt, validate_test_receipt_against_root

root = Path.cwd()
output = Path(sys.argv[1])
receipt = emit_test_receipt(root, output)
validate_test_receipt_against_root(receipt, root)
print(json.dumps({
    "test_count": receipt["test_count"],
    "executed_count": receipt["executed_count"],
    "skip_count": receipt["skip_count"],
    "digest": receipt["digest"],
}, sort_keys=True, separators=(",", ":")))
PY
```

Expected: exit 0 and a replayed machine-observed count.

- [ ] **Step 3: Build the closed manifest in staging**

Run:

```bash
cd "$CHECKOUT"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /usr/bin/python3.12 - \
  "$STAGING/test-receipt.json" "$STAGING/source-evidence.json" <<'PY'
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest, stage_d_source_digest_at_commit
from tools.ghb_phase1b.test_receipt import validate_test_receipt_against_root

IMPL = "244ca630d0d314372dd46cf1a79cba331f61b4e9"
BENCH = "93f99979d84ebf0b31ac8897dffa25cfc8fefaa5"
root = Path.cwd()
receipt_bytes = Path(sys.argv[1]).read_bytes()
receipt = json.loads(receipt_bytes)
validate_test_receipt_against_root(receipt, root)

def git(*args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)

worktree_digest = stage_d_source_digest(root)
committed_digest = stage_d_source_digest_at_commit(root, IMPL)
body = {
    "record_type": "stage-d-e3-local-source-evidence-v1",
    "schema_version": 1,
    "generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
    "implementation_commit": IMPL,
    "benchmark_baseline_commit": BENCH,
    "clean_checkout": {
        "detached_head": git("symbolic-ref", "-q", "HEAD").returncode != 0,
        "git_status_clean": git("status", "--porcelain=v1", "--untracked-files=all").stdout == b"",
        "remote_count": len(git("remote").stdout.splitlines()),
        "local_branch_count": len(git("for-each-ref", "--format=%(refname)", "refs/heads").stdout.splitlines()),
    },
    "source": {
        "worktree_digest": worktree_digest,
        "committed_digest": committed_digest,
        "digests_match": worktree_digest == committed_digest,
        "runtime_diff_clean": git("diff", "--exit-code", IMPL, "--", "tools/ghb_phase1b").returncode == 0,
        "benchmark_diff_clean": git("diff", "--exit-code", BENCH, "--", "experiments/generic-harness-benchmark").returncode == 0,
    },
    "test_receipt": {
        "path": "docs/evidence/20260808-ghb-stage-d-e3-test-receipt.json",
        "canonical_digest": receipt["digest"],
        "file_digest": "sha256:" + hashlib.sha256(receipt_bytes).hexdigest(),
        "test_count": receipt["test_count"],
        "executed_count": receipt["executed_count"],
        "skip_count": receipt["skip_count"],
        "replayed": True,
    },
    "procedure_boundary": {
        "local_clone_only": True,
        "bounded_home_read": False,
        "credential_read": False,
        "provider_calls": 0,
        "model_calls": 0,
        "deployment_performed": False,
        "authority_operation_performed": False,
        "authorization_or_permit_issued": False,
        "canary_executed": False,
    },
}
canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
body["digest"] = "sha256:" + hashlib.sha256(canonical(body)).hexdigest()
Path(sys.argv[2]).write_bytes(canonical(body))
print(body["digest"])
PY
```

Expected: exit 0; source digests match; every clean-checkout and source observation is true.

- [ ] **Step 4: Materialize evidence and handoff**

Use `apply_patch` to add the exact staged canonical JSON bytes to the two evidence JSON paths. Create the handoff with implementation/baseline commits, canonical and file digests, exact commands/exit codes, the reviewer checklist, and explicit absent host/live artifacts. Do not include temporary paths or future commit SHAs.

- [ ] **Step 5: Update root state to review-pending**

Use `apply_patch` so `task_plan.md`, `findings.md`, and `progress.md` say:

```text
e3-local-source-evidence-generated
local-source-review-pending
push-not-authorized
host-bound-prelive-not-established
```

Do not record review PASS, push eligibility or live readiness.

- [ ] **Step 6: Verify and commit**

Run traceability, active-task migration, repository self-check, `git diff --check`, runtime diff against the implementation commit, benchmark diff against the baseline, and require current HEAD still equals the implementation commit. Then commit only the design, plan, three evidence files and root three:

```bash
git commit -m "docs(stage-d): record e3 local source evidence"
```

Require one direct parent equal to the implementation commit and a clean worktree.

---

### Task 2: Independently review the evidence commit

**Files:**
- Reviewer output only; no repository write during review.

**Interfaces:**
- Consumes: exact evidence commit, implementation commit, source manifest, Test Receipt and handoff.
- Produces: bounded verdict plus canonical candidate review-record bytes.

- [ ] **Step 1: Create a second detached local clone**

Clone locally under a fresh `/home/lsy/code/.ghb-e3-source-review.XXXXXX` directory at the evidence commit, remove origin and branch refs, and require clean status. Do not use `/tmp`, whose shared-writable parent is intentionally rejected by the frozen authority-pin tests.

- [ ] **Step 2: Reconstruct evidence leaves**

The isolated reviewer must independently verify the direct parent, zero runtime/benchmark diff, exact manifest shape and self-digest, source digest equality, Test Receipt file/canonical digests and full replay, procedure boundary, allowed changed paths, and absence of host/live artifacts or unsupported root claims.

- [ ] **Step 3: Return a bounded verdict**

Only a finding-free `PASS` may return canonical candidate bytes for `20260808-ghb-stage-d-e3-source-review.json` with:

```text
eligible_to_request_separate_push_authorization = true
push_authorized = false
host_bound_prelive_ready = false
canary_authorized = false
```

`FAIL` or `INCONCLUSIVE` blocks Task 3.

---

### Task 3: Record the local review and stop

**Files:**
- Create: `docs/evidence/20260808-ghb-stage-d-e3-source-review.json`
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

**Interfaces:**
- Consumes: isolated reviewer `PASS` and exact candidate record bytes.
- Produces: local review-record commit and read-only stop before push.

- [ ] **Step 1: Materialize reviewer-owned bytes**

Use `apply_patch` to add exactly the canonical JSON returned by the reviewer. Independently recompute its self-digest and require byte equality with the candidate.

- [ ] **Step 2: Update bounded root state**

Record only:

```text
local-source-evidence-review=pass
eligible-to-request-separate-push-authorization=true
push-authorized=false
host-bound-prelive-ready=false
canary-authorized=false
```

Do not edit reviewed evidence bytes.

- [ ] **Step 3: Verify, commit and stop**

Run traceability, active-task migration, repository self-check, diff check, zero runtime/benchmark diff, and clean status. Commit only the review JSON and root three:

```bash
git commit -m "docs(stage-d): record e3 local source review"
```

Stop with a clean local HEAD. Do not push or enter any host-bound/live phase.

## Self-review

- Spec coverage: clean checkout, source digest, Test Receipt, canonical manifest, direct-parent evidence commit, isolated replay, bounded claim and two-commit stop each have an owner.
- Placeholder scan: no placeholder markers or unspecified producers remain.
- Type consistency: paths, commit IDs and digest fields match the design.
- Scope: host-bound Materials/Readiness and all external/live actions are explicitly excluded.
- Completion boundary: local review PASS only makes a separate push authorization request eligible.
