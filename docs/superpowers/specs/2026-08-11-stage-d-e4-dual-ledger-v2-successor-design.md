# Stage-D E4 Dual-Ledger V2 Successor Design

**Status:** candidate design; runtime implementation and every external action remain unauthorized until this exact
design commit receives an independent review with Critical/High/Medium=`0/0/0`.

**Goal:** close the frozen Task12 readiness findings without creating another authority path, then preserve the same
dual-ledger active-state v2 contract through Tasks 13–15 so the repository needs only one new pre-freeze source cycle.

## 1. Current evidence and boundary

The current reviewed source is insufficient for Task12:

- `publish_authority_execution_state(...)` accepts exactly one ledger root and publishes
  `stage_d_authority_execution_state_v1`;
- the existing ten-field object named v2 is only a phase-qualified binding and is not the closed dual-ledger active
  state required by the Stage-D design;
- `authority_deployment_cli.py` exposes raw current/prepare/commit operations, but no non-injectable Task12 operator
  command consuming the reviewed Task9 freezes;
- later `_commit_authority_ledger_transition(...)` calls the same single-ledger/v1 transaction, so a Task12-only v2
  patch would downgrade the state again when Task13 reserves or updates Canary.

The authoritative blocker is
`docs/evidence/20260811-ghb-stage-d-e4-task12-readiness-review.json`, verdict `FAIL`,
Critical/High/Medium=`2/2/0`. This successor is local-only until it has passed source review, Task8.8 refreeze,
Task9/10 evidence rebuild, Task11 repush/remote review, and a fresh Task12 packet review. It does not authorize host,
socket, Authority, provider, model, Canary, Screen, sudo, or network activity.

## 2. Options considered

### A. Dedicated initial release plus a shared v2 continuation owner — selected

Add one closed dual-ledger `initial-release` transaction to the existing Authority transaction owner. Reuse the
existing owner/mode/inode checks, mutex, canonical JSON, fsync, prepare/commit and fixed production Authority client.
After initial release, every e4 ledger transition must call a single internal v2 continuation owner that always reads,
validates and republishes the same Canary+Screen state. Historical v1 remains parse-only and cannot be selected by an
e4 production caller.

This keeps initial release independently auditable while preventing Task13–15 from reverting to v1.

### B. Initial release only — rejected

This is the smallest Task12 diff, but the next e4 ledger operation still invokes the current v1 transaction. It would
force another source review and another Task8.8–11 evidence rebuild before Task13.

### C. Generic ordered N-ledger transaction framework — rejected

This could unify all transaction variants, but it reopens the proof surface for historical single-ledger operations,
handoff and first reservation. Two phases are fixed by contract; a general N-ledger abstraction adds no required
capability.

## 3. Components and responsibilities

### 3.1 Production publication owner

`tools/ghb_phase1b/authority_deployment.py` owns both public production functions:

```python
def publish_e4_initial_release(
    *, fixed_root: Path, task12_packet_path: Path
) -> dict[str, object]: ...

def verify_current_e4_external_execution_anchor(
    *, fixed_root: Path, task12_packet_path: Path
) -> dict[str, object]: ...
```

They accept no Authority object, UID/GID, head, token, candidate, transport, socket, verifier, callback, transition
kind, ledger-root tuple, artifact path, digest, `test_only`, mode, or recovery hint. Production obtains the exact
concrete `ExternalCompletionAuthority` internally through `get_completion_authority()`.

The four Task9 inputs are fixed repo-relative tracked paths:

```text
docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json
docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json
docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json
docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json
```

The caller cannot substitute those paths. The wrapper reopens them descriptor-relatively, rejects symlinks and
non-regular files, validates their exact closed schemas, and recomputes each canonical file digest. The reviewed
packet binds those digests but is not trusted as their source.

### 3.2 Exact operator CLI

`tools/ghb_phase1b/authority_deployment_cli.py` exposes only this release command:

```text
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  e4-initial-release \
  --fixed-root <exact-approved-absolute-root> \
  --task12-packet <exact-reviewed-packet.json> \
  --output <non-secret-result.json>
```

The command calls `publish_e4_initial_release(...)` and contains no release, prepare or commit logic. Existing raw
prepare/commit commands are diagnostic historical surfaces and must reject `initial-release` and all v2 candidates;
they cannot be used as a Task12 operator path.

### 3.3 Task12 packet

The packet is canonical JSON with exact fields:

```text
approved_fixed_root
authority_socket_path
expected_authority_peer_gid
expected_authority_peer_uid
freeze_commit_oid
freeze_tree_oid
host_binding_digest
lock_before_revision
lock_before_self_digest
pushed_commit_oid
pushed_tree_oid
record_type
repository_gid
repository_uid
runtime_digest
schema_version
self_digest
source_digest
task10_binding_digest
task11_review_digest
task9_canary_header_file_digest
task9_screen_header_file_digest
task9_screen_schedule_file_digest
task9_source_freeze_file_digest
```

Exact identity is `record_type=stage_d_e4_task12_release_packet_v1`, `schema_version=1`. The packet contains no
credential, token, key, secret or raw socket material. UID/GID/path fields are expected facts only; production rechecks
Git objects, filesystem identity, owner/mode and kernel socket peer facts. Any mismatch is rejected before an Authority
or downstream call.

### 3.4 Ledger owner

`tools/ghb_phase1b/execution_ledger.py` provides pure/private helpers to:

- construct both dormant/unopened ledgers from the fixed Task9 headers;
- validate the exact null/empty state;
- compute an active/open Canary after image;
- preserve Screen header, snapshot, history and head byte-for-byte during initial release;
- publish saved canonical artifacts descriptor-relatively after Authority commit.

It does not obtain Authority state, choose paths, parse the Task12 packet, or expose a second public release function.

### 3.5 Authority protocol owner

`tools/ghb_phase1b/completion_authority_service.py` keeps the existing wire operations
`execution_anchor_current`, `execution_anchor_prepare`, and `execution_anchor_commit`. Prepare/commit select a closed
validator by exact `record_type`; they do not add a new public wire operation. The new initial-release core and
candidate are the only additional accepted types. Replay of an existing `(previous_head, core_digest)` returns the
same token/reserved head; a different core for that previous head fails closed.

`tools/ghb_phase1b/generation_termination.py` continues to own the concrete client. It transports the new exact core
and candidate through the existing prepare/commit methods without adding caller-controlled protocol fields.

## 4. Closed active-state v2

The short pseudo-v2 is historical-only. Production e4 uses exact
`record_type=stage_d_authority_execution_state_v2`, `schema_version=2`, with these fields:

```text
attempt_ordinal
authority_uid
canary_conservative_model_call_count
canary_finalized
canary_ledger_head_self_digest
canary_ledger_header_digest
canary_ledger_revision
canary_ledger_self_digest
canary_model_call_cap
canary_phase_state
canary_schedule_digest
current_external_monotonic_head
evidence_root_digest
experiment_generation
first_reservation_intent_digest
generation_call_count_before_phase
generation_model_call_cap
issue_event_digest
lock_after_revision
lock_after_self_digest
lock_before_revision
lock_before_self_digest
permit_consume_marker_self_digest
permit_digest
previous_external_monotonic_head
publication_status
receipt_digest
record_type
runtime_commit
runtime_digest
schema_version
screen_ledger_head_self_digest
screen_ledger_header_digest
screen_ledger_revision
screen_ledger_self_digest
screen_model_call_cap
screen_phase_state
screen_schedule_digest
selected_phase
self_digest
source_digest
state_revision
test_only
transition_core_digest
transition_kind
```

For initial release:

- `selected_phase=canary`, `transition_kind=initial-release`, `publication_status=committed`, `test_only=false`;
- Canary is `open`, not finalized, phase count `0`, cap `1`;
- Screen is dormant/unopened with byte-identical header/snapshot/history/head, phase count `0`, cap `40`;
- generation count before phase is `0`, generation cap is `41`;
- attempt ordinal, permit, issue event, first-reservation intent, consume marker, evidence root and receipt are all null;
- Authority UID and previous/current heads come only from the fixed concrete Authority;
- current head equals the committed Authority head, final lock head and active Canary ledger head;
- Screen remains dormant and its ledger external head remains null.

Both header digests bind the Task9 files. Both ledger self digests bind canonical snapshots; both head self digests bind
canonical ledger-head files, whose history-file digests bind history bytes. `transition_core_digest` binds the exact
Task12 packet digest, fixed-root binding, source/runtime identity, both headers and all raw before-byte digests.

## 5. One Authority transaction

Before any Authority/socket call, the public wrapper validates the packet, exact Git identities, fixed Task9 artifacts,
host/root facts, existing lock and both null/empty/count-zero ledger states. It then:

1. acquires one root-level owner/mode/inode-checked mutex;
2. creates or verifies both dormant ledgers under the same root and records their creation prefixes in one journal;
3. saves and fsyncs exact raw siblings for the lock and both ledgers' header/snapshot/history/head bytes;
4. writes a head-free core containing only closed business values and opaque digests for every saved sibling;
5. fsyncs `prepare_attempted=true` before obtaining the concrete Authority current head;
6. calls `execution_anchor_prepare(previous_head, core)` exactly once logically;
7. derives final lock, active/open Canary, byte-identical Screen, full active-state v2 and final candidate from saved
   inputs plus the reserved head;
8. fsyncs every final sibling and the candidate;
9. calls `execution_anchor_commit(token, candidate)` exactly once logically;
10. after commit, publishes saved bytes in fixed order: lock, Canary history/snapshot/head, Screen equality checks,
    both header equality checks, active-state v2, finalized journal;
11. rechecks Authority current/history, candidate digest, root identity and every local byte before returning a
    non-secret result.

The candidate binds all lock/Canary/Screen/header before and final byte digests, their self digests, active-state bytes
and self digest, packet digest, previous/reserved heads, core digest, prepare-token digest and Authority prepare-record
digest. Core recursively rejects Authority head/token/candidate/final material and embedded raw-before data.

## 6. V2 continuity through Tasks 13–15

Every e4 operation after initial release must enter one private `_commit_e4_dual_ledger_transition(...)` owner. Its
transition-specific mutation changes only the selected ledger and state fields allowed for that transition, while the
non-selected ledger remains an explicitly bound sibling. It always republishes the full v2 state and never calls the
historical v1 builder.

The owner covers `reserve_first_e4_attempt`, `reserve_attempt`, `mark_invocation_started`, `commit_attempt`,
`recover_orphan_attempt`, `close_execution_phase`, `handoff_canary_to_screen`, and `open_execution_phase`. Existing
public phase owners keep their signatures; they delegate internally after their current permit/history checks.

The fixed handoff implementation is migrated onto this owner or proves byte-for-byte equivalent core/candidate/state
semantics. It may not retain the current short pseudo-v2 or hard-coded runtime identity. Historical e3/v1 state remains
available only through explicit historical validators; no e4 public caller may select it by record type or fallback.

## 7. Crash and replay semantics

- Before `prepare_attempted=true`, an incomplete dormant-ledger creation may only be completed from the same Task9
  frozen bytes or discarded as a whole while Authority state is proven unchanged.
- After `prepare_attempted=true` but before a saved response, recovery replays the same previous/core tuple and must
  receive the same token/reserved head.
- After prepare, missing final siblings are rebuilt only from saved before/core/prepare bytes.
- After candidate fsync, recovery may submit only the saved candidate.
- After Authority commit, local recovery proves the same committed candidate/reserved head from Authority history and
  publishes only saved final bytes.
- After partial local publication, already published bytes must equal the saved bytes; recovery publishes only the
  missing suffix.
- After all publication, recovery may only verify equality and finalize the journal.

Any foreign sibling, missing required sibling, unsafe owner/mode/type, symlink, root device/inode drift, file digest
drift, alternate Task9 input, head/token/core/candidate drift, local-ahead state, ambiguous journal or unavailable
Authority fails closed. Recovery never rolls back, obtains a new head, opens Screen, signs a permit, reserves an attempt,
or invokes a downstream effect.

## 8. Test strategy and scope

Production lower-bound files:

```text
tools/ghb_phase1b/authority_deployment.py
tools/ghb_phase1b/authority_deployment_cli.py
tools/ghb_phase1b/completion_authority_service.py
tools/ghb_phase1b/execution_ledger.py
tools/ghb_phase1b/generation_termination.py
```

Test lower-bound files:

```text
tools/ghb_phase1b/tests/test_authority_deployment.py
tools/ghb_phase1b/tests/test_authority_deployment_cli.py
tools/ghb_phase1b/tests/test_completion_authority_service.py
tools/ghb_phase1b/tests/test_execution_ledger.py
tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py
tools/ghb_phase1b/tests/test_task12_initial_release.py
```

Additional production or test paths require a named failing call-graph RED before modification.

Required RED groups:

1. current one-ledger API and short pseudo-v2 fail the exact Task12 contract;
2. exact public signature and CLI reject every injectable field and alternate artifact path;
3. wrong Git identity/root/device/inode/owner/mode/symlink/schema/digest/null/count/header/schedule fails before
   Authority calls;
4. initial release records one logical prepare and commit, produces full v2, opens only Canary and leaves Screen bytes
   unchanged;
5. every crash prefix recovers to one candidate/head or fails closed on mutation;
6. every e4 continuation transition preserves the non-selected ledger and full v2 schema;
7. keeping the historical v1 transaction or short pseudo-v2 in any e4 caller is killed by a named test;
8. import-time and all rejection paths have zero socket, Authority, adapter, process, provider, network and model effects.

GREEN requires the named tests, affected Authority/ledger/CLI suites, Stage-D focused suite, full discovery, security
regressions, compile/static checks, side-effect spies and root workflow self-check. No production test may contact a real
socket or service; positive Authority behavior uses only the private exact `_TestCompletionAuthority` seam and temporary
owner-controlled roots.

## 9. Delivery sequence

1. Independently review this exact design commit; require `0/0/0`.
2. Write and independently review an executable TDD plan with exact file and command gates.
3. Implement the successor locally; require fresh implementation review `0/0/0`.
4. Rebuild Task8.8 from the reviewed successor tree, including every changed protocol owner.
5. Rebuild Task9 freezes/selectors and Task10 clean-source evidence from the new baseline.
6. Push the newly reviewed source exactly once under a fresh Task11 authorization and remote review.
7. Build a non-secret exact Task12 packet from the reviewed remote source and host facts; require fresh packet review.
8. Only then may Task12 perform the exact external initial release. Tasks 13–15 retain separate action/review gates.

Nonessential findings that do not affect admission, atomicity, replay, evidence integrity, secret boundaries or effect
counts are recorded for a later phase. They do not expand this successor scope.
