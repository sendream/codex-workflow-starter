# Stage-D E4 Dual-Ledger V2 Successor Design

**Status:** Task12P final current-source commit `ff379c37904f7013bf7b6eafdc38147fcece42e7`, tree
`4d813c57762cf31838831b22248638d3a0b84c4d`, received fresh Spec/Quality FAIL with Critical/High/Medium `4/2/0`.
The follow-up architecture adjudication isolated three underspecified provenance/host interfaces plus a separately
defined real-Authority packet-pin implementation finding. This docs-only amendment closes those interfaces and is
review-pending. It does not authorize the source fix, Task8.8, packet installation, or any external action; the exact
amended design and plan require fresh Spec/Plan/Quality PASS with `0/0/0` first.

**Goal:** close the frozen Task12 readiness findings without creating another authority path, then preserve the same
dual-ledger active-state v2 contract through Tasks 13–15 so the repository needs only one new pre-freeze source cycle.

**Executable-plan candidate:**
`docs/superpowers/plans/2026-08-11-stage-d-e4-dual-ledger-v2-successor-implementation.md`.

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
    *, fixed_root: Path
) -> dict[str, object]: ...

def verify_current_e4_external_execution_anchor(
    *, fixed_root: Path
) -> dict[str, object]: ...
```

They accept no Authority object, UID/GID, head, token, candidate, transport, socket, verifier, callback, transition
kind, ledger-root tuple, packet/artifact path, digest, `test_only`, mode, or recovery hint. Production obtains the exact
concrete `ExternalCompletionAuthority` internally through `get_completion_authority()`.

Positive local tests never install a process-local Authority. The only full-transaction test entry is private
`_publish_e4_initial_release_for_test(*, fixed_root: Path, authority: _TestCompletionAuthority,
allow_test_seam: object) -> dict[str, object]`; the matching read-only entry is
`_verify_current_e4_external_execution_anchor_for_test(...)` with the same three keyword-only arguments. Both require
`type(authority) is _TestCompletionAuthority` and `allow_test_seam is True`, are absent from `__all__`, and share every
packet/root/Git/schema/journal/publication/recovery step with the public functions except the final concrete-Authority
lookup. They reject `ExternalCompletionAuthority`, Protocol/duck objects and subclasses. Production never calls them,
and `install_completion_authority()` remains a hard deny.

`tools/ghb_phase1b/generation_termination.py` is the sole non-caller runtime-root owner. Exact
`configured_e4_fixed_root() -> Path` accepts no argument and reads only
`/etc/ghb-stage-d/e4-fixed-root`: a root-owned, root-group, regular single-link `0444` file reached through the existing
non-replaceable/no-symlink pin-parent checks. Its bytes are exact canonical absolute UTF-8 POSIX path plus one LF; empty,
non-NFC, relative, `..`, alternate newline, environment/cwd override or unsafe owner/mode/type fails with
`GenerationTerminationError`. Private `_configured_e4_fixed_root_for_test(*, fixed_root: Path,
allow_test_seam: object) -> Path` accepts only an owner-controlled exact `0700` temporary directory and literal `True`,
is not exported, and is used only by the capability-guarded transaction/seam wrappers. Task12 installation must pin
the same normalized path before any Task13–15 process starts; callers cannot choose a second root.

The four Task9 inputs are fixed repo-relative tracked paths:

```text
docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json
docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json
docs/superpowers/evidence/stage-d-e4-task9-canary-ledger-header.json
docs/superpowers/evidence/stage-d-e4-task9-screen-ledger-header.json
```

The Task12 packet is loaded only from exact descriptor-relative sidecar
`<fixed_root>/task12-release-packet.json`; it is not tracked in the reviewed runtime tree and is not a caller argument.
The caller cannot substitute this name or any Task9 path. The wrapper opens the root then the sidecar with no symlink
following, requires a regular single-link file owned by the packet `repository_uid/repository_gid` with mode `0600`,
validates its exact closed schema, and recomputes its canonical digest. It likewise reopens the four tracked Task9
artifacts from the exact pushed Git tree rather than trusting packet copies. The reviewed packet binds those digests
but is not trusted as their source. A different-UID Completion Authority configuration
pins the exact approved packet `self_digest`; `execution_anchor_prepare` rejects every e4 core whose
`task12_packet_digest` differs from that independently installed pin. A self-consistent replacement packet therefore
cannot authorize itself.

The current `publish_authority_execution_state(...)` and `verify_current_external_execution_anchor(...)` symbols are
removed from `__all__` and become effect-free historical hard-deny stubs. Private historical v1 builders/validators
remain available to historical tests only. `build_e4_authority_execution_state_v2(...)` and
`validate_e4_authority_execution_state_v2(...)` keep their names but are replaced by the full 46-field v2 contract in
section 4; no ten-field pseudo-v2 is accepted by a production e4 caller.

### 3.2 Exact operator CLI

`tools/ghb_phase1b/authority_deployment_cli.py` exposes only this release command:

```text
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  e4-initial-release \
  --fixed-root <exact-approved-absolute-root> \
  --output <non-secret-result.json>
```

The command calls `publish_e4_initial_release(...)` and contains no release, prepare or commit logic. It has no packet
or artifact option. Existing raw prepare/commit commands are diagnostic historical surfaces and must reject
`initial-release` and all e4 v2 core/candidate record types;
they cannot be used as a Task12 operator path.

### 3.3 Task12 packet

The packet is canonical JSON with exact fields:

```text
approved_fixed_root
authority_contract_digest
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
task11_review_commit_oid
task11_review_digest
task11_review_tree_oid
task9_canary_header_file_digest
task9_screen_header_file_digest
task9_screen_schedule_file_digest
task9_source_freeze_file_digest
```

Exact identity is `record_type=stage_d_e4_task12_release_packet_v1`, `schema_version=1`. `repository_uid`,
`repository_gid`, `expected_authority_peer_uid`, `expected_authority_peer_gid` and `lock_before_revision` are exact
non-negative integers; `approved_fixed_root` and
`authority_socket_path` are normalized absolute UTF-8 paths without `..`; all three commit/tree pairs are lowercase
40-hex Git OIDs; every `*_digest` is exact
`sha256:` plus 64 lowercase hex. Unknown/missing fields, bool-as-int, float, subclass, non-NFC string and noncanonical
JSON are rejected. `self_digest` equals SHA-256 of canonical JSON after removing only `self_digest`.

The packet contains no credential, token, key, secret or raw socket material. `authority_contract_digest` is the exact
reviewed `AuthorityDeploymentContract.digest()` and production independently rebuilds the contract from fixed
socket/key/UID/GID pins before use; no hard-coded identity or caller value participates. UID/GID/path fields are
expected facts only. Production independently validates the Git/evidence leaves in sections 3.3.1–3.3.2 and the fixed
host/pin facts in section 3.3.3 before any Authority or downstream call. The packet's `approved_fixed_root` must equal
the sole public `fixed_root` argument byte-for-byte after normalization.

Packet lifecycle is non-circular: build/review/push the exact source pair, whose tree already contains the historical
non-authorizing Task11 record; independently review that remote source; then replace exactly that one tracked record in
a sole-parent evidence child with raw Git status `M`. Optional
root3 bookkeeping is a separate later docs-only child and is never packet provenance. Only after that separation may a
local read-only builder emit canonical packet bytes containing both the executable pushed pair and evidence-only Task11
review pair into an owner-controlled staging directory outside the Git checkout. A fresh independent packet review fixes
those bytes and `self_digest`. The later, separately authorized Task12 host action atomically installs only those reviewed
bytes at `<approved_fixed_root>/task12-release-packet.json`, independently installs the same digest in the different-UID
Authority configuration, and installs the same normalized `approved_fixed_root` at the fixed root pin before invoking
the fixed CLI. The deployed source checkout stays at `pushed_commit_oid/pushed_tree_oid`; the review pair and any later
bookkeeping commit are not executed. Installing the sidecar does not create a source commit or alter Git identity. Any
tracked post-action receipt is output evidence only and is never an admission input.

The packet relationships are closed rather than merely well-typed. A field that is internally self-consistent but not
equal to an independently reconstructed fact below is rejected.

#### 3.3.1 Exact Task10 and Task11 evidence leaves

Production reads these three exact Task10 paths only as raw blobs from `pushed_tree_oid`, never from the worktree:

```text
docs/evidence/20260811-ghb-stage-d-e4-freeze-evidence-binding.json
docs/evidence/20260811-ghb-stage-d-e4-clean-source-evidence.json
docs/evidence/20260811-ghb-stage-d-e4-clean-source-review.json
```

The binding is exact `record_type=stage_d_authority_protocol_freeze_evidence_binding_v2`, `schema_version=2`, and has
only these fields:

```text
baseline_closure_digest
freeze_commit_oid
freeze_tree_oid
git_object_format
post_switch_closure_digest
record_type
schema_version
selector_change_digest
task8_8_baseline_commit_oid
task8_8_baseline_tree_oid
```

`git_object_format=sha1`; OIDs are lowercase 40-hex and digests are canonical `sha256:` values. Its raw blob must
already equal canonical JSON of the entire parsed value using UTF-8, sorted keys, separators `(',', ':')`,
`ensure_ascii=False`, `allow_nan=False`. `task10_binding_digest` is SHA-256 of exactly those canonical/raw bytes. The
same value must be `binding_digest` in both remaining Task10 records.

The clean-source evidence is exact `stage_d_e4_clean_source_evidence_v1`, version 1, with only
`binding_digest,clean_checkout,digest,executed_count,freeze_commit_oid,freeze_tree_oid,procedure_boundary,record_type,
schema_version,skip_count,source_digest,test_count,test_receipt_digest`. `clean_checkout` has only
`detached_head,git_status_clean,local_branch_count,remote_count`; `procedure_boundary` has only
`authority_actions,canary_runs,local_clone_only,model_calls,network_actions,provider_calls,push_actions,screen_runs`.
Its raw blob is canonical; `digest` is canonical SHA-256 after removing only `digest`. All counters are exact built-in
non-negative integers, booleans are exact built-in booleans, and the procedure boundary requires every external-action
counter to be zero and `local_clone_only=true`. `clean_checkout` requires exact `detached_head=true`,
`git_status_clean=true`, `local_branch_count=0`, and `remote_count=0`.

The clean-source review is exact `stage_d_e4_clean_source_evidence_review_v1`, version 1, with only
`baseline_closure_digest,binding_digest,critical_findings,digest,eligible_to_request_separate_push_authorization,
evidence_commit_oid,evidence_tree_oid,external_actions_performed,freeze_commit_oid,freeze_tree_oid,important_findings,
post_switch_closure_digest,push_authorized,record_type,reviewer_id,schema_version,selector_change_digest,
source_manifest_digest,task8_8_baseline_commit_oid,task8_8_baseline_tree_oid,test_receipt_digest,unresolved_findings,
verdict`. Its raw blob is canonical and `digest` is canonical SHA-256 after removing only `digest`. It requires
`verdict=PASS`, exact built-in `critical_findings=0`, `important_findings=0`, `unresolved_findings=[]`,
`eligible_to_request_separate_push_authorization=true`, `push_authorized=false`, and
`external_actions_performed=false`. Its freeze/baseline/selector/post-switch/binding/Test Receipt values equal the
binding and clean-source evidence; `source_manifest_digest` equals the clean-source evidence `digest`.

`task11_review_digest` has one source, the raw blob
`docs/evidence/20260811-ghb-stage-d-e4-remote-source-review.json:digest` read only from
`task11_review_tree_oid`, never from `pushed_tree_oid` or the worktree. Production first requires
`task11_review_commit_oid^{tree}=task11_review_tree_oid`, exactly one review-commit parent equal to
`pushed_commit_oid`, and `pushed_commit_oid^{tree}=pushed_tree_oid`. The parent-to-review raw diff must contain exactly
that one path with status `M`; the path is an exact `100644` regular blob in both trees and its raw bytes, blob OID and
canonical digest all differ. Only the fresh child record is validated below; the parent record is never current
authority. Status `A`, `D`, `R` or `C`, type/mode change, unchanged bytes, or any additional path rejects; source,
runtime, prior evidence, artifacts, root3, starter-pack and benchmark drift all reject. The exact
`stage_d_e4_remote_source_review_v1`, version 1, has only:

```text
allowed_commit_count
allowed_object_count
allowed_object_manifest_digest
authority_actions
canary_actions
critical_findings
digest
evidence_commit_oid
evidence_tree_oid
fast_forward
force_push
freeze_commit_oid
freeze_tree_oid
host_actions
important_findings
local_review_commit_oid
local_review_tree_oid
model_actions
provider_actions
push_performed
record_type
remote_clone_verified
remote_name
remote_ref
remote_tip_oid
remote_tip_tree_oid
remote_url
reviewer_id
schema_version
screen_actions
starting_remote_oid
unresolved
verdict
```

The raw record is canonical and `digest` is canonical SHA-256 after removing only `digest`. It requires `verdict=PASS`,
`unresolved=[]`, critical/important `0/0`, `fast_forward=true`, `force_push=false`, `remote_clone_verified=true`, and
`push_performed=true`; authority/Canary/host/model/provider/Screen actions are all zero. `remote_tip_oid/tree` and
`local_review_commit_oid/tree` equal the packet pushed pair, never the Task11 review pair. Its evidence pair equals the Task10 clean-source review
pair, and its freeze pair equals the Task10 binding/review and packet freeze pair. Task8.8/selector/post-switch closure
relations are validated from the Task10 records and section 3.3.2 runtime gate, not inferred as absent Task11 fields.
The evidence commit has exactly one parent, the freeze commit; the evidence commit is an ancestor of the pushed commit;
and every named commit resolves to its named tree. The Task11 review pair is evidence-only; runtime state
`runtime_commit` remains exactly `pushed_commit_oid`. `allowed_object_manifest_digest` remains integrity-bound by this
reviewed Task11 record but is not a separately recomputed packet-admission leaf; section 3.3.2 raw reconstruction is the
independent admission evidence.

#### 3.3.2 Exact source and runtime digests

`source_digest` is independently rebuilt from raw Git objects under `tools/ghb_phase1b` at `pushed_tree_oid`; no
worktree byte is read. Recursively walk the tree, exclude only paths whose exact UTF-8 segments are `tests` or
`__pycache__`, and include only `.py`/`.json` regular blobs with mode `100644` or `100755`. Reject an empty closure,
non-UTF-8, duplicate or illegal path, submodule/symlink/foreign leaf object type, or foreign mode. Tree objects are only
recursion containers and never digest leaves. Sort entries by exact UTF-8 path bytes. For every entry feed
`UTF8(path) || NUL || SHA256(raw_blob_payload).digest() || NUL` to one SHA-256
context and prefix the lowercase result with `sha256:`. This is the adopted historical Task10 verifier algorithm; the
result must equal both packet `source_digest` and validated Task10 clean-source evidence `source_digest`.

`runtime_digest` has one artifact source, exact raw pushed-tree blob
`docs/superpowers/evidence/stage-d-e4-task9-source-freeze.json:task9_post_switch_protocol_closure_digest`. Production
validates the artifact's exact eight top-level fields:

```text
task8_8_baseline_commit_oid
task8_8_baseline_protocol_closure_digest
task8_8_baseline_protocol_closure_record
task8_8_baseline_tree_oid
task9_post_switch_protocol_closure_digest
task9_post_switch_protocol_closure_record
task9_selector_change_digest
task9_selector_change_record
```

It independently rebuilds `task9_post_switch_protocol_closure_record` with exact top-level fields
`record_type,schema_version,files`; each file element has only `path,size,sha256` with exact built-in types. Owners are
in this literal order:

```text
tools/ghb_phase1b/external_execution_lock.py
tools/ghb_phase1b/execution_ledger.py
tools/ghb_phase1b/generation_termination.py
tools/ghb_phase1b/completion_authority_service.py
tools/ghb_phase1b/authority_deployment.py
tools/ghb_phase1b/authority_deployment_cli.py
tools/ghb_phase1b/authorization.py
tools/ghb_phase1b/live_boundary.py
tools/ghb_phase1b/coordinator.py
tools/ghb_phase1b/adapter.py
tools/ghb_phase1b/transport_canary.py
```

Each owner is an exact `100644` raw blob from `pushed_tree_oid`; `size` and `sha256` are recomputed from its payload.
Canonical SHA-256 of the rebuilt closure record must equal the artifact record, artifact
`task9_post_switch_protocol_closure_digest`, Task10 binding/review `post_switch_closure_digest`, and packet
`runtime_digest`. The artifact's four fixed Task9 file relations and Task8.8/selector relations remain mandatory. A
self-consistent artifact unequal to raw Git objects rejects.

#### 3.3.3 Exact host binding and independent packet pin

The single non-caller host-binding configuration path is
`/etc/ghb-stage-d/e4-task12-host-binding.json`. It is reached through a root-owned, non-group/world-writable,
non-symlink parent chain and is a root-owned/root-group regular single-link file with mode `0444`. No environment, cwd,
packet or ordinary caller selects it; the private test capability may supply canonical in-memory bytes only. The pin is
at most 16 KiB, has no BOM or trailing LF, has matching open-time `lstat`/`fstat` identity, and its raw UTF-8 bytes must
equal canonical JSON. Identity is `record_type=stage_d_e4_task12_host_binding_v1`, `schema_version=1`, with only:

```text
authority_socket_group_id
authority_socket_mode
authority_socket_owner_id
authority_socket_path
expected_authority_peer_gid
expected_authority_peer_uid
fixed_root_device_id
fixed_root_group_id
fixed_root_inode
fixed_root_mode
fixed_root_owner_id
fixed_root_path
record_type
repository_device_id
repository_group_id
repository_inode
repository_mode
repository_owner_id
repository_root_path
schema_version
self_digest
```

Every numeric field is an exact built-in non-negative integer; repository/fixed-root device/inode values are positive; paths are absolute,
normalized NFC UTF-8 without `..`; modes are `stat.S_IMODE(st_mode)`. Repository/fixed-root are real non-symlink
directories, the repository rejects group/world write, fixed-root mode is exact `448` (`0700`), and the Authority path
is a real non-symlink Unix socket with exact mode `432` (`0660`). Unknown/missing fields, bool-as-int, float, subclass,
or noncanonical JSON reject. `self_digest` is canonical SHA-256 after removing only `self_digest`.

Before any Authority operation, production safely opens and holds no-follow repository and fixed-root directory fds and
reconstructs the exact 21-field host record from their kernel facts plus the stable socket path/mode/owner/group and peer
pins. Repository path is
the code-derived repository root and owner/group equal packet repository UID/GID. Fixed-root path equals packet
`approved_fixed_root` and `configured_e4_fixed_root()`, with the same owner/group pair. Socket path equals packet and
rebuilt Authority-contract paths; socket owner/group equal fixed service-UID/socket-access-GID pins. Expected peer
UID/GID equal packet, host record, service pins and rebuilt contract. Packet `host_binding_digest`, pinned
`self_digest`, and reconstructed-record digest are identical. Re-`fstat` repository/fixed-root after Git validation and
immediately before the first Authority call; retain the same fixed-root fd and recheck it at every transaction boundary.
Freshly `lstat` the socket before every request and require exact Unix-socket type/path/mode/owner/group; record its
device/inode only in runtime/output evidence, never in the host digest or packet admission. Recheck that same request's
metadata for replacement drift and require actual Unix `SO_PEERCRED` in `ExternalCompletionAuthority` on every
connection. Checkout or fixed-root replacement invalidates the packet. Within-request socket replacement rejects, while
an ordinary service restart with unchanged stable pins does not require a new host binding or packet review.

The approved packet digest has one fixed path,
`/etc/ghb-stage-d/completion-authority.task12-packet-digest`, under the same immutable-pin rules. Its bytes are exactly
one `sha256:<64 lowercase hex>` plus one LF; no `.strip()`, alternate whitespace or fallback to the packet under review
is allowed. Production service launch loads and retains it in the different-UID Authority ledger across restart; the
client independently loads the same pin into `ExternalCompletionAuthority`. Missing/different pins reject before
current/prepare/commit/reservation/append. Every e4 prepare core `task12_packet_digest` must equal the service-side pin
before head mutation; client comparison cannot substitute. Private test Authorities explicitly carry the approved
digest through the existing private capability seam, never via a public argument or implicit default.

Before packet comparison, production builds exact
`record_type=stage_d_e4_fixed_root_binding_v1`, `schema_version=1`, with fields:

```text
absolute_path
device_id
group_id
inode
mode
owner_id
record_type
schema_version
self_digest
```

`absolute_path` is the normalized packet path; `device_id` and `inode` are exact positive built-in integers;
`owner_id/group_id` equal the repository UID/GID and are exact non-negative built-in integers; `mode=448` (`0700`) is
an exact built-in integer. The root is a real directory opened descriptor-relatively with no symlink ancestor and the
descriptor's facts must remain equal at every publication boundary. `self_digest` follows section 5.1 canonical
self-digest rules; that value is the only allowed `fixed_root_binding_digest` everywhere below.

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

The old mutating `prepare_e4_first_reservation` / `commit_e4_first_reservation` wire operations become effect-free
historical hard denials. First reservation is an exact `transition_kind` branch inside
`execution_anchor_prepare/commit`; the read-only `verify_e4_first_reservation_history` operation remains, but verifies
the new dual-ledger commit event and candidate. Thus first reservation retains signed-issue/history proof semantics
without retaining a second head-advancing protocol.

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
screen_conservative_model_call_count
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
- Screen is dormant/unopened with byte-identical header/snapshot/history/head, conservative count `0`, cap `40`;
- generation count before phase is `0`, generation cap is `41`;
- attempt ordinal, permit, issue event, first-reservation intent, consume marker, evidence root and receipt are all null;
- Authority UID and previous/current heads come only from the fixed concrete Authority;
- current head equals the committed Authority head, final lock head and active Canary ledger head;
- Screen remains dormant and its ledger external head remains null.

Both header digests bind the Task9 files. Both ledger self digests bind canonical snapshots; both head self digests bind
canonical ledger-head files, whose history-file digests bind history bytes. `transition_core_digest` binds the exact
Task12 packet digest, fixed-root binding, source/runtime identity, both headers and all raw before-byte digests.

Exact scalar rules apply to every v2 state: `authority_uid`, revisions, both conservative counts, caps and
`state_revision` are built-in
non-negative integers (revisions/state revision are positive after initial release); `attempt_ordinal` is null or a
positive built-in integer; `canary_finalized` and `test_only` are exact built-in booleans; `runtime_commit` is lowercase
40-hex; `experiment_generation` is the exact reviewed e4 generation; `selected_phase` is `canary|screen`;
`canary_phase_state` and `screen_phase_state` are `unopened|open|closed` only; `publication_status=committed`;
`transition_kind` is one row from section 6; every head/self/header/schedule/source/runtime/core/capability/evidence/
receipt field is a canonical digest except the explicitly nullable fields. `lock_after_revision=state_revision`, every
selected-ledger revision equals that transaction's after revision, and all before/after revision, count and head
relationships must match the section 6 row. Unknown fields and values valid only under another row are rejected.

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
9. for first reservation only, writes/fsyncs/links the saved final permit marker, fsyncs its directory and records exact
   `permit-consumed` before Authority commit; non-first transitions initialize the marker bitmap as skipped/true;
10. calls `execution_anchor_commit(token, candidate)` exactly once logically;
11. after commit, publishes saved bytes in fixed order: lock, Canary history/snapshot/head, Screen equality checks,
    both header equality checks, active-state v2, finalized journal;
12. rechecks Authority current/history, candidate digest, root identity and every local byte before returning a
    non-secret result.

The candidate binds all lock/Canary/Screen/header before and final byte digests, their self digests, active-state bytes
and self digest, packet digest, previous/reserved heads, core digest, prepare-token digest and Authority prepare-record
digest. Core recursively rejects Authority head/token/candidate/final material and embedded raw-before data.

### 5.1 Canonical and closed transaction records

All records in this section use UTF-8 without BOM/newline and
`json.dumps(sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)`. Only exact built-in
`dict/list/str/int/bool/null` values are accepted; all strings are NFC. Every field named `*_digest` is null only where
explicitly allowed, otherwise exact `sha256:` plus 64 lowercase hex. Every `self_digest` or `candidate_digest` is the
SHA-256 of the same canonical object after removing only that field.

The head-free core is exact `record_type=stage_d_e4_dual_ledger_transition_core_v1`, `schema_version=1`, fields:

```text
active_state_before_bytes_digest
canary_head_before_bytes_digest
canary_header_before_bytes_digest
canary_history_before_bytes_digest
canary_snapshot_before_bytes_digest
first_reservation_intent_bytes_digest
fixed_root_binding_digest
lock_before_bytes_digest
permit_envelope_bytes_digest
proposed_after_business
record_type
schema_version
screen_head_before_bytes_digest
screen_header_before_bytes_digest
screen_history_before_bytes_digest
screen_snapshot_before_bytes_digest
task12_packet_digest
test_only
transition_kind
```

`active_state_before_bytes_digest` is null only for `initial-release`; the two first-reservation byte digests are
non-null only for `reserve_first_e4_attempt`. `proposed_after_business` is an exact dict with fields:

```text
attempt_ordinal
canary_conservative_model_call_count
canary_finalized
canary_ledger_header_digest
canary_ledger_revision
canary_model_call_cap
canary_phase_state
canary_schedule_digest
evidence_root_digest
experiment_generation
first_reservation_intent_digest
generation_call_count_before_phase
generation_model_call_cap
issue_event_digest
lock_after_revision
permit_consume_marker_self_digest
permit_digest
receipt_digest
runtime_commit
runtime_digest
screen_conservative_model_call_count
screen_ledger_header_digest
screen_ledger_revision
screen_model_call_cap
screen_phase_state
screen_schedule_digest
selected_phase
source_digest
state_revision
transition_kind
```

Its generation, runtime/source, schedules, headers and caps are immutable after initial release. The nullable fields and
transition-specific values follow the matrix in section 6, with one necessary acyclic projection: for
`reserve_first_e4_attempt`, the core/business `permit_consume_marker_self_digest` is exact null because the exact v1
marker binds the Authority prepare record and reserved head that do not exist until after prepare. The final active
state carries the non-null exact marker self digest. Neither core level may contain a key or value representing
an Authority head, token, candidate, final bytes/self digest, raw before data, encoded raw data or serialization tree.
The outer `test_only` is exact false in production and equals no caller input; all revision/count/ordinal/bool/enum/
commit/digest values obey the section 4 scalar rules. Each before digest hashes the named saved raw sibling exactly;
the core digest is SHA-256 of the full canonical core bytes and is not a self field inside the core.

The final candidate is exact `record_type=stage_d_e4_dual_ledger_transition_candidate_v1`, `schema_version=1`, fields:

```text
active_state_before_bytes_digest
authority_prepare_record_digest
canary_head_before_bytes_digest
canary_header_before_bytes_digest
canary_history_before_bytes_digest
canary_snapshot_before_bytes_digest
candidate_digest
core_digest
expected_previous_head
final_active_state
final_active_state_bytes_digest
final_active_state_self_digest
final_canary_head
final_canary_head_bytes_digest
final_canary_head_self_digest
final_canary_header
final_canary_header_bytes_digest
final_canary_history_bytes_digest
final_canary_snapshot
final_canary_snapshot_bytes_digest
final_canary_snapshot_self_digest
final_lock
final_lock_bytes_digest
final_lock_self_digest
final_permit_consume_marker_bytes_digest
final_screen_head
final_screen_head_bytes_digest
final_screen_head_self_digest
final_screen_header
final_screen_header_bytes_digest
final_screen_history_bytes_digest
final_screen_snapshot
final_screen_snapshot_bytes_digest
final_screen_snapshot_self_digest
first_reservation_intent_bytes_digest
fixed_root_binding_digest
lock_before_bytes_digest
permit_envelope_bytes_digest
prepare_token_digest
record_type
reserved_next_head
schema_version
screen_head_before_bytes_digest
screen_header_before_bytes_digest
screen_history_before_bytes_digest
screen_snapshot_before_bytes_digest
task12_packet_digest
test_only
transition_kind
```

`final_active_state` is the exact section 4 built-in dict; `final_lock` is the existing exact external-lock dict;
each `final_*_header`, `final_*_snapshot` and `final_*_head` is the existing closed Task9 header, execution-ledger state
and ledger-head dict. The Authority validates their schemas and recomputes every canonical bytes/self digest. Each
phase history artifact is exactly the same canonical bytes as that revision's snapshot, so its history bytes digest is
also independently recomputed rather than trusted. The active-state ledger/count/head fields must equal these nested
objects. The marker/intent/envelope fields are null outside first reservation. For first reservation, the candidate's
`final_permit_consume_marker_bytes_digest` and final active state's `permit_consume_marker_self_digest` bind one exact
v1 marker generated only after the prepare response; they do not feed back into the prepared core. Candidate before digests exactly equal the core;
final Screen byte digests equal their before digests during initial release. `expected_previous_head`,
`reserved_next_head`, prepare-token digest and prepare-record digest are allowed only here and in the saved prepare
record, never in core/business input.

The root journal is exact `record_type=stage_d_e4_dual_ledger_transition_journal_v1`, `schema_version=1`, fields:

```text
authority_expected_previous_head
authority_prepare_record_digest
authority_prepare_token_digest
authority_reserved_next_head
candidate_digest
core_digest
fixed_root_binding_digest
journal_state
prepare_attempted
publication_bitmap
record_type
schema_version
self_digest
task12_packet_digest
transition_kind
```

The four Authority/candidate values are null until their corresponding durable stage. `publication_bitmap` has exact
boolean keys `lock`, `canary_header`, `canary_history`, `canary_snapshot`, `canary_head`, `screen_header`,
`screen_history`, `screen_snapshot`, `screen_head`, `permit_marker`, `active_state`. For first reservation,
`permit_marker` alone changes false→true after `marker-directory-fsynced` and before Authority commit, then the remaining keys change false→true in exact
`lock`, Canary header/history/snapshot/head, Screen header/history/snapshot/head, active-state order. For all non-first
transitions `permit_marker` is initialized skipped/true and never changes. `journal_state` advances only through the
following sequence; the six `permit-marker-*`/`permit-consumed` states occur only for first reservation and are skipped
as one edge for every other transition:

```text
journal-created
ledgers-created
before-persisted
prepare-attempted
authority-prepared
candidate-persisted
permit-marker-planned
permit-marker-temp-created
permit-marker-bytes-fsynced
permit-marker-linked
marker-directory-fsynced
permit-consumed
authority-committed
lock-published
canary-published
screen-verified-or-published
active-state-published
finalized
```

First reservation reuses the active design's exact `stage_d_e4_phase_permit_consume_marker_v1` schema and fixed
`status=consumed-before-authority-commit`; its permit/issue-event/intent/core/previous/reserved bindings are identical
to the dual core/candidate. `permit-marker-linked` means only that the final hard link exists and its bytes exactly
match `final_permit_consume_marker_bytes_digest`; it makes no directory-durability claim and leaves
`publication_bitmap.permit_marker=false`. `marker-directory-fsynced` is the sole marker-durability linearization point:
the containing-directory fsync has succeeded, after which the owner sets `permit_marker=true` and advances exactly to
`permit-consumed`. Authority commit rejects a first-reservation candidate without the exact marker digest binding and
cannot be called from any state other than exact `permit-consumed`; the local transaction owner is the sole caller.
For that commit only, Authority reconstructs the prepared core from the candidate after normalizing the final active
state's marker field back to exact null; every other business field remains byte-for-byte equal to the candidate after
image. Independently, under the same serialized Authority lock, it reconstructs the exact v1 marker from the durable
issue event, prepared record, reserved head and candidate bindings, then requires its canonical bytes digest to equal
`final_permit_consume_marker_bytes_digest` and its self digest to equal the final active-state marker field. This
one-way `core -> prepare -> marker -> candidate` binding is mandatory; placeholder marker digests and a simplified v2
marker are forbidden.

Exact allowed siblings are `journal.json`, `core.json`, `prepare-record.json`, `final-candidate.json`,
`fixed-root-binding.json`, `task12-packet.bin`, `lock-before.bin`, `lock-after.bin`, `active-state-before.bin`,
`active-state-after.bin`, `canary-header-before.bin`, `canary-header-after.bin`, `canary-snapshot-before.bin`,
`canary-snapshot-after.bin`, `canary-history-before.bin`, `canary-history-after.bin`, `canary-head-before.bin`,
`canary-head-after.bin`, `screen-header-before.bin`, `screen-header-after.bin`, `screen-snapshot-before.bin`,
`screen-snapshot-after.bin`, `screen-history-before.bin`, `screen-history-after.bin`, `screen-head-before.bin`, and
`screen-head-after.bin`; first reservation alone also allows `permit-envelope.bin`,
`first-reservation-intent.bin` and `permit-marker-after.bin`. Initial release omits `active-state-before.bin`. Any other
sibling or state/bitmap mismatch is fatal. Every file is canonical or raw bytes already named by the core/candidate;
recovery never re-derives a committed suffix from a mutable repository path.

The public result is exact `record_type=stage_d_e4_initial_release_result_v1`, `schema_version=1`, fields:

```text
active_state_self_digest
authority_uid
canary_conservative_model_call_count
canary_ledger_head_self_digest
canary_ledger_self_digest
candidate_digest
current_external_monotonic_head
fixed_root_binding_digest
previous_external_monotonic_head
publication_status
record_type
schema_version
screen_conservative_model_call_count
screen_ledger_head_self_digest
screen_ledger_self_digest
self_digest
task12_packet_digest
```

`publication_status=committed`; IDs/heads/digests must equal the full v2 state and final artifacts. The result contains
no packet path, secret, token, raw candidate or prepare record.

The verifier returns exact `record_type=stage_d_e4_current_anchor_verification_v1`, `schema_version=1`, fields:

```text
active_state_self_digest
authority_uid
canary_conservative_model_call_count
canary_ledger_head_self_digest
canary_ledger_self_digest
current_external_monotonic_head
fixed_root_binding_digest
publication_status
record_type
schema_version
screen_conservative_model_call_count
screen_ledger_head_self_digest
screen_ledger_self_digest
selected_phase
self_digest
task12_packet_digest
transition_core_digest
verified
```

`verified=true` and `publication_status=committed`; every field is recomputed from the fixed root, packet and concrete
Authority at that call. No production caller accepts this object as input or can substitute it for a verifier call.

### 5.2 Authority dispatch and durable replay binding

The existing wire operations remain unchanged. `execution_anchor_prepare` dispatches on core `record_type`; the new
validator requires the service-pinned `approved_task12_packet_digest` and validates the full core/business schema.
It appends exact `record_type=stage_d_e4_dual_ledger_prepare_event_v1`, `schema_version=1`, fields:

```text
canary_ledger_before_aggregate_digest
core_digest
event
expected_previous_head
first_reservation_intent_digest
fixed_root_binding_digest
issue_event_digest
lock_before_bytes_digest
permit_digest
prepare_token_digest
previous_committed_candidate_digest
previous_digest
record_digest
record_type
reserved_next_head
schema_version
screen_ledger_before_aggregate_digest
task12_packet_digest
transition_kind
```

`event=execution_anchor_prepare`. The Authority's private prepared record additionally retains the two ledger
before-byte aggregate digests, where each aggregate is canonical SHA-256 over that phase's ordered
header/snapshot/history/head before digests. The tuple key is exact `(expected_previous_head, core_digest)`.

Each aggregate hashes an exact canonical object with fields `head_before_bytes_digest`,
`header_before_bytes_digest`, `history_before_bytes_digest`, `phase`, `record_type`, `schema_version`,
`snapshot_before_bytes_digest`; `record_type=stage_d_e4_ledger_before_aggregate_v1`, `schema_version=1`, and
`phase=canary|screen`. No aggregate object contains a head/token or raw bytes.

That private state is exact `record_type=stage_d_e4_dual_ledger_prepared_state_v1`, `schema_version=1`, fields:

```text
authority_prepare_record_digest
canary_ledger_before_aggregate_digest
candidate_digest
committed_candidate
core_digest
expected_previous_head
first_reservation_intent_digest
fixed_root_binding_digest
issue_event_digest
lock_before_bytes_digest
permit_digest
prepare_token_digest
previous_committed_candidate_digest
record_type
reserved_next_head
schema_version
screen_ledger_before_aggregate_digest
state
task12_packet_digest
transition_kind
```

The three first-reservation binding digests are non-null together only for `reserve_first_e4_attempt`; for every other
transition they are null. `previous_committed_candidate_digest` is null only for initial release and otherwise equals
the candidate at the Authority's current head. `state=prepared|committed`; `candidate_digest` and
`committed_candidate` are null only while prepared and become the one committed candidate digest/exact canonical dict
when state advances to committed; every other field remains unchanged. Its append-chain `record_digest` is
returned as `authority_prepare_record_digest`; the raw token never appears
in an event or this private state. The exact client prepare response fields are `authority_prepare_record_digest`,
`core_digest`, `prepare_token`, `prepare_token_digest`, `reserved_next_head`; only the descriptor-private transaction
journal may persist the raw token.

`execution_anchor_commit` dispatches on candidate `record_type`, verifies every repeated binding against the prepared
record, and appends exact `record_type=stage_d_e4_dual_ledger_commit_event_v1`, `schema_version=1`, with fields:

```text
authority_prepare_record_digest
canary_ledger_before_aggregate_digest
candidate_digest
committed_at_utc
committed_candidate
core_digest
event
expected_previous_head
first_reservation_intent_digest
fixed_root_binding_digest
issue_event_digest
permit_digest
prepare_token_digest
previous_committed_candidate_digest
previous_digest
record_digest
record_type
reserved_next_head
schema_version
screen_ledger_before_aggregate_digest
task12_packet_digest
transition_kind
```

`event=execution_anchor_commit`. Exact prepare or commit replay returns the same record/head; any different core,
candidate or packet digest for the same previous/token is rejected. Only commit changes the Authority execution head.
`committed_at_utc` is an Authority-generated whole-second UTC `YYYY-MM-DDTHH:MM:SSZ` value and is identical on replay.
The exact client commit response fields are `authority_uid`, `candidate_digest`, `current_external_monotonic_head`,
`previous_external_monotonic_head`, `publication_status`; it contains neither raw token nor caller-selectable state.

For every non-initial prepare, the Authority resolves `expected_previous_head` to the prior dual commit event, validates
its exact nested `committed_candidate` and `final_active_state`, and requires the new core's lock, active-state,
Canary and Screen before-byte digests to equal that candidate's final bindings. It derives the allowed section 6
business delta from the prior full v2 object itself, including both conservative counts, caps, immutable capability
bindings and selected/non-selected ledger rules; caller-supplied proposed values cannot replace this derivation. At
commit it requires every final candidate binding and nested v2 object to equal that prepared delta. The commit event
persists the full canonical candidate, so service restart/replay retains enough after-image evidence for the next
transaction; a digest-only self-consistent fork is rejected.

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

Every row below uses the section 5 dual-ledger core/candidate/journal, binds both ledgers, advances the Authority head
once, increments lock revision and v2 `state_revision` once, sets v2 previous/current heads to the prepare/committed
heads, and sets `transition_core_digest` to the current core digest. “Unchanged” means exact raw header/snapshot/history/
head bytes and every corresponding v2 digest remain equal. Both conservative count fields always equal their ledger
snapshots, their sum never exceeds `generation_model_call_cap=41`, and the non-selected count never changes. A phase's
capability bindings are immutable from its first reservation through close; handoff clears only the selected-phase
projection while the closed Canary ledger/history/digests continue to bind its capability history.

| transition | selected ledger after | non-selected ledger after | full-v2 field delta | Authority validity branch |
|---|---|---|---|---|
| `initial-release` | Canary dormant/unopened→active/open, revision +1, external head=reserved, null/empty/count0 | Screen remains byte-identical dormant/unopened with null external head/count0 | create v2; selected=Canary; Canary/Screen counts `0/0`; all permit/intent/marker/attempt/evidence/receipt null; `canary_finalized=false` | generic dual prepare/commit; service requires pinned Task12 packet digest; one fresh previous head |
| `reserve_first_e4_attempt` | selected open/null/empty→same phase with exact permit+issue-event+intent+marker and ordinal1 reserved, revision +1, head=reserved | unchanged | final v2's four capability digests become non-null together, while the prepared core's marker field alone remains null; attempt=1; evidence root non-null; receipt null; Canary/Screen counts unchanged | specialized validation branch inside generic dual `execution_anchor_prepare/commit`; reconstruct exact envelope from durable issue event, revalidate digest/single-use nonce/Authority UTC window under serialized Authority lock, project the final marker field back to null for core equality, independently reconstruct and require the exact precommit v1 marker, append the dual commit event with first-reservation bindings and retain fixed history proof |
| `reserve_attempt` | selected open/already-bound→append one ordinal>1 or permitted replacement, revision +1, head=reserved | unchanged | capability digests unchanged; attempt/evidence select appended attempt; receipt null; both counts unchanged | generic dual prepare/commit; reject ordinal1 and any capability rebinding |
| `mark_invocation_started` | selected reserved attempt marks invocation started and increments its exact conservative count, revision +1, head=reserved | unchanged | Canary start changes counts `c/s→c+1/s`; Screen start changes `c/s→c/s+1`; capability and attempt/evidence bindings unchanged; receipt null | generic dual prepare/commit; reject duplicate/start-after-terminal, phase cap (`c<=1`,`s<=40`) or generation cap (`c+s<=41`) overflow |
| `commit_attempt` | selected attempt becomes committed with exact outcome/proof and optional exact receipt, revision +1, head=reserved | unchanged | both counts unchanged; attempt/evidence unchanged; receipt equals ledger attempt receipt or null only when contract permits no receipt | generic dual prepare/commit; candidate binds final receipt-bearing ledger bytes |
| `recover_orphan_attempt` | selected orphan becomes committed failure and count is conserved, revision +1, head=reserved | unchanged | both counts unchanged; attempt/evidence unchanged; receipt remains null; capability bindings immutable | generic dual prepare/commit; fixed recovery proof only, no caller mode/head/history |
| `close_execution_phase` | selected open→closed after all attempts terminal, revision +1, head=reserved | unchanged | counts unchanged and exact (`Canary=1`; `Screen=40` at final Screen close); current attempt/evidence/receipt become null; capability bindings remain in the closed ledger; closing Canary sets `canary_finalized=true` | generic dual prepare/commit; reject unfinished workers/attempts or any ledger/v2 count mismatch |
| `handoff_canary_to_screen` | Screen dormant/unopened→active/unopened, revision +1, head=reserved | Canary remains byte-identical closed/finalized with count1 | selected=Screen; current selected-phase capability/attempt/evidence/receipt projection becomes null; Canary count remains1, Screen count remains0; generation-before-phase=1 | generic dual prepare/commit with both ledger after images; no separate wire operation or hard-coded runtime identity |
| `open_execution_phase` | selected Screen active/unopened→open, revision +1, head=reserved | Canary unchanged | selected remains Screen; counts stay `1/0`; all Screen capability/attempt/evidence/receipt fields remain null | generic dual prepare/commit; only Screen and only once after reviewed handoff |

The first-reservation branch is not split into “Authority commit then local bind/reserve”. Its existing issue-event,
permit window, commit event and history proof remain specialized checks, but the only committed candidate includes final
lock, both final ledgers, consume marker and full final v2 bytes. Postcommit recovery proves that one candidate and then
publishes its saved suffix; it never leaves `final_active_state_bytes_digest` equal to the before digest.

### 6.1 Earliest current-anchor seams

The fixed verifier is called by one real, locked-but-reachable production chain. None of these interfaces accepts
`fixed_root`, packet path, head, ledger identity, Authority, clock, verifier or callback:

```python
# authorization.py
def issue_e4_first_reservation_permit(
    *, authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object]
) -> E4PhasePermit: ...

# live_boundary.py
def authorize_e4_first_reservation(
    *, authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object]
) -> E4PhasePermit: ...

# coordinator.py — existing public signature remains exact
def reserve_e4_first_attempt(
    *, phase_permit: object, lock_root: Path, ledger_root: Path,
    slot_id: str, evidence_root_digest: str
) -> dict[str, object]: ...
```

The live-boundary result is the only object admitted by the coordinator entry; the three functions therefore form the
real first-reservation production chain rather than disconnected validators. The order is:

1. the coordinator's existing global/Formal lock check rejects the normal frozen source before root lookup, verifier,
   Authority or downstream effects;
2. on the capability-guarded released control, live boundary validates the exact built-in packet/context, obtains
   `configured_e4_fixed_root()`, calls `verify_current_e4_external_execution_anchor` exactly once, then calls the
   authorization issue entry;
3. authorization independently validates the same closed packet/context, obtains the same configured root, calls the
   verifier exactly once, reopens the Task12 packet/current full-v2 state, derives the scope digest and current UTC
   internally, derives Authority contract/host/current-head/phase/schedule/header bindings from those verified bytes,
   then calls fixed Authority issue and verify and returns the exact sealed `E4PhasePermit`;
4. live boundary revalidates the exact sealed object and returns it; it never constructs or accepts a duck permit;
5. coordinator verifies exact permit identity, obtains the configured root, requires both supplied `lock_root` and
   `ledger_root` to normalize to that same path and device/inode, calls the verifier exactly once, then alone enters
   first/bound ledger reservation, Adapter construction, process creation or transport.

Private `_issue_e4_first_reservation_permit_for_test` and `_authorize_e4_first_reservation_for_test` add only exact
keyword-only `fixed_root: Path, authority: _TestCompletionAuthority, now_utc: datetime,
allow_test_seam: object` to their respective public inputs. Private `_reserve_e4_first_attempt_for_test` adds only exact
keyword-only `authority: _TestCompletionAuthority, allow_test_seam: object` to the public coordinator inputs. They
accept only the validated temporary root returned by `_configured_e4_fixed_root_for_test`, an exact built-in aware UTC
datetime and literal `True`; they share the production cores, are not exported, reject production/duck/subclass inputs,
and never patch or install global Authority state. The public chain is separately tested for exact signatures,
non-injectability and use of the configured provider.

The verifier loads the fixed packet and both ledgers, validates the full v2 state, root/lock/current Authority head and
selected phase, and returns the section 5.1 closed verification record; no caller accepts a prebuilt record. Released
controls require one verifier call at each seam in the order above. Stale/unavailable Authority, wrong packet pin,
wrong root, lock/state/ledger/head drift or phase mismatch must leave Authority mutation, permit continuation, ledger
continuation, Adapter, process, provider, network and model counts at zero. Pure packet parser/validator functions remain
effect-free and never call this verifier.

## 7. Crash and replay semantics

- Before `prepare_attempted=true`, an incomplete dormant-ledger creation may only be completed from the same Task9
  frozen bytes or discarded as a whole while Authority state is proven unchanged.
- After `prepare_attempted=true` but before a saved response, recovery replays the same previous/core tuple and must
  receive the same token/reserved head.
- After prepare, missing final siblings are rebuilt only from saved before/core/prepare bytes.
- After candidate fsync but before first-reservation marker link, recovery may create only the saved marker bytes.
- After a first-reservation marker is linked/fsynced as `consumed-before-authority-commit`, recovery may only replay
  the same prepare/candidate and must never remove/replace the marker, issue another permit or reserve another head.
- For non-first transitions, after candidate fsync recovery may submit only the saved candidate.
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
tools/ghb_phase1b/authorization.py
tools/ghb_phase1b/live_boundary.py
tools/ghb_phase1b/coordinator.py
```

Test lower-bound files:

```text
tools/ghb_phase1b/tests/test_authority_deployment.py
tools/ghb_phase1b/tests/test_authority_deployment_cli.py
tools/ghb_phase1b/tests/test_completion_authority_service.py
tools/ghb_phase1b/tests/test_execution_ledger.py
tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py
tools/ghb_phase1b/tests/test_task12_initial_release.py
tools/ghb_phase1b/tests/test_authorization.py
tools/ghb_phase1b/tests/test_live_boundary.py
tools/ghb_phase1b/tests/test_coordinator.py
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
   cross-transaction tampering of prior committed candidate/state, either conservative count/cap, capability binding,
   non-selected ledger bytes or v1/pseudo-v2 history is independently rejected by the Authority;
7. keeping the historical v1 transaction or short pseudo-v2 in any e4 caller is killed by a named test;
8. the three earliest verifier seams call exact-once/in-order on released control, while stale/unavailable/head/ledger
   drift is rejected with all downstream spies zero;
9. import-time and all rejection paths have zero socket, Authority, adapter, process, provider, network and model effects.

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
6. Push the newly reviewed source exactly once under a fresh Task11 authorization and remote review; replace its stale
   historical record with the fresh record as a sole-parent, exact-one-path status-`M` evidence child. Any root3
   bookkeeping is a separate later child.
7. Build a non-secret exact Task12 packet outside the Git checkout from the executable pushed pair, evidence-child review
   pair and stable read-only host facts; require fresh packet review and fix its bytes/digest.
8. Under a separate Task12 external-action authorization, install those exact bytes at the fixed-root sidecar and the
   same digest in different-UID Authority configuration, verify both without changing the reviewed source tree, then
   invoke the exact initial release.
9. Tasks 13–15 retain separate action/review gates.

Nonessential findings that do not affect admission, atomicity, replay, evidence integrity, secret boundaries or effect
counts are recorded for a later phase. They do not expand this successor scope.
