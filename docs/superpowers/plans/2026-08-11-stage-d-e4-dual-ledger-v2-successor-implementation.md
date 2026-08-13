# Stage-D E4 Dual-Ledger V2 Successor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement one local-only, non-injectable Task12P source closure that atomically publishes and preserves the
same-root Canary+Screen dual-ledger active-state v2 contract without performing a real Task12 release.

**Architecture:** `authority_deployment.py` owns packet/root validation, the one local transaction journal and the two
public fixed-root APIs. `completion_authority_service.py` owns the only head-advancing prepare/commit grammar;
`execution_ledger.py` owns pure dual-ledger mutations and delegates every e4 transition to that grammar. The three
earliest live callers invoke the fixed current-anchor verifier before their first downstream effect.

**Tech Stack:** Python 3 standard library, `unittest`, canonical JSON/SHA-256, Git object database, POSIX
descriptor-relative files, `flock`, full-write/fsync/hard-link/rename recovery, private in-memory Authority fakes.

## Global Constraints

- `TASK12P_PLAN_BASE_COMMIT/TREE` is the fixed cumulative runtime/test provenance base
  `80de1da468fd0015f689ef9d045c8e0a012ed98f` / `1af2e8a6cc7d27b70534ab3298ac6d3470f91517`.
  The successor design and implementation plan were independently repaired and reviewed at
  `a3f0ac3a22c9e2466df8459b99843bd7defe59c0` / `71105a7b2095cf6d3d68cb61ab3f9f9869b43cfb` after Task4 began;
  predecessor `8322174f41bb67a4734d24997e2049e1741efde7` remains historical design evidence and cannot authorize
  implementation after the fixed-root/seam amendment.
- `TASK12P_SCOPE_BASE_COMMIT/TREE` is supplied only after the independently reviewed docs-only Task5 scope repair;
  it is the reviewed direct-parent scope base when Task5 starts. This plan must not embed that future Git identity.
- Local TDD only. Real host, Home, socket service, Completion Authority, provider/API/model, Canary, Screen, sudo,
  push and network actions remain zero. Positive tests use only capability-guarded private wrappers with exact
  `_TestCompletionAuthority` and owner-controlled temp roots; process-local Authority installation remains hard-denied.
- Production public signatures are exactly `publish_e4_initial_release(*, fixed_root: Path) -> dict[str, object]` and
  `verify_current_e4_external_execution_anchor(*, fixed_root: Path) -> dict[str, object]`; neither accepts a packet,
  artifact path, Authority, UID/GID, head, token, digest, callback, verifier, mode, recovery hint or `test_only`.
- The Task12 packet exists only at descriptor-relative `<fixed_root>/task12-release-packet.json`, mode `0600`, regular
  single-link, expected repository owner/group. Its exact 27 fields, including reviewed `authority_contract_digest` and
  the evidence-only Task11 review commit/tree pair, and all canonical/type/cross-binding rules are
  section 3.3 of the design; `runtime_commit` is absent and runtime v2 must equal packet `pushed_commit_oid`.
- Exact `configured_e4_fixed_root() -> Path` accepts no arguments and reads only the safely pinned
  `/etc/ghb-stage-d/e4-fixed-root`; environment, cwd, packet, permit and ordinary caller values cannot select it. The
  three production seams accept no root/head/digest/clock/Authority/verifier. Their private test wrappers require exact
  `_TestCompletionAuthority`, `_configured_e4_fixed_root_for_test(...)`, exact UTC where needed and literal
  `allow_test_seam is True`; none is exported.
- The four Task9 inputs are the exact tracked paths in design section 3.1. No caller or packet may replace those paths.
- Packet provenance uses the pushed-tree Task9/10 blobs, the evidence-child review-tree Task11 blob, raw Git objects and
  fixed stable host pins in design sections 3.3.1–3.3.3. Worktree bytes, caller paths/digests, optional later root3
  bookkeeping, implicit defaults and self-authorizing packet fallbacks are forbidden.
- `/etc/ghb-stage-d/e4-task12-host-binding.json` and
  `/etc/ghb-stage-d/completion-authority.task12-packet-digest` are the only production configuration paths for their
  records. Private tests carry canonical host-binding bytes and the approved packet digest only through exact
  `_TestCompletionAuthority`; public release/operator signatures remain unchanged.
- Production e4 active state is exact 46-field `stage_d_authority_execution_state_v2`, version 2. The ten-field
  pseudo-v2 and historical v1 publisher/verifier are production hard denials.
- Every transaction uses the exact core/business/candidate/journal/result/verification/prepare/prepared/commit schemas
  in design sections 4–5.2. Canonical encoding is UTF-8, no BOM/newline, sorted compact keys, NFC, no NaN.
- `permit-marker-linked` proves final link+exact bytes only and leaves marker bitmap false;
  `marker-directory-fsynced` is the sole marker durability point; only then may bitmap become true and journal advance
  to `permit-consumed`; Authority commit accepts first reservation only from exact `permit-consumed`.
- Initial release opens only Canary, preserves Screen header/snapshot/history/head byte-for-byte, publishes count `0/0`
  and caps `1/40/41`. All eight continuation operations preserve the non-selected ledger and the full v2 schema.
- No public generation dispatcher, dual-schema acceptor, caller-supplied digest path or second Authority protocol is
  allowed. Existing e3/v1 parsing remains explicit historical-only.
- Any additional runtime/test path requires a named failing call-graph RED before edit and an updated reviewed plan;
  without that review, stop and leave the candidate uncommitted.
- Every changed production path must have a named nonzero RED recorded before that path's first production edit, then a
  GREEN run after the minimal implementation. A test that is already GREEN is not RED evidence. Mutation-kill is only
  supplementary evidence for an already-recorded pre-edit RED and can never replace or backfill it.
- For the completed P01–P08 edits only, the one-time disposition below governs the unprovable historical chronology;
  it does not relax this rule for any new path.
- One-time Task12P P01–P08 provenance disposition: the original contemporaneous test-only hash/chronology is
  `unproven / unrecoverable / deferred-to-next-phase provenance debt`. Retrospective mutation/replay never proves,
  recovers, or backfills original test-first chronology. Tasks 1–4 current behavior remains governed by their committed
  diffs, current GREENs, and fresh reviews; no report may claim the original TDD gate passed. Task5 instead requires the
  closed retrospective regression-kill evidence below, current named GREEN, full verification, and current-source review.
- Do not commit generated caches or temp artifacts. Use `PYTHONDONTWRITEBYTECODE=1` for every Python command.

## File Map and Exact Ceiling

Production exact lower-bound and ceiling:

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

Test exact lower-bound and ceiling:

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
tools/ghb_phase1b/tests/test_egress_guard.py
```

`test_task12_initial_release.py` and `test_authorization.py` are created; the other eight modules are existing tests.
`test_egress_guard.py` is scope-added only for existing
`test_host_guard_enforces_total_bytes_across_connections`; no other method in it and no new `test_*` method is allowed.
From `TASK12P_PLAN_BASE_COMMIT`, the permitted cumulative protocol-doc delta is exact four reviewed parent/successor
plan/spec paths. Every commit from fixed historical `TASK12P_SCOPE_BASE_COMMIT` through the reviewed
`TASK12P_SOURCE_RESUME_BASE_COMMIT` is audited as a contiguous nonempty exact8/10/root3/four-doc subset. Only from the
source-resume base through the final source must all plan/spec/evidence/starter/benchmark paths be byte-identical.

## Historical Intended P01–P08 Mapping

| id | changed production path | named failing behavior |
|---|---|---|
| P01 | `authority_deployment.py` | `test_packet_root_git_artifact_and_schema_matrix_fail_before_authority` |
| P02 | `authority_deployment_cli.py` | `test_e4_initial_release_cli_is_the_only_noninjectable_release_surface` |
| P03 | `completion_authority_service.py` | `test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks` |
| P04 | `execution_ledger.py` | `test_dual_ledger_helpers_construct_exact_initial_pair_without_effects` |
| P05 | `generation_termination.py` | `test_fixed_root_provider_and_external_client_responses_are_closed` |
| P06 | `authorization.py` | `test_authorization_revalidates_current_anchor_before_issue_or_audit` |
| P07 | `live_boundary.py` | `test_live_boundary_revalidates_current_anchor_before_sealing_permit` |
| P08 | `coordinator.py` | `test_coordinator_revalidates_current_anchor_before_ledger_adapter_or_transport` |

This is the historical intended P01–P08 mapping, not a claim that original test-first chronology was proved. The
current Task5 gate is uniformly eight isolated retrospective regression-kills plus current named GREENs and the
unresolved provenance debt, recorded in `.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task12p-report.md`.

## Test Fixture Contract

The new Task12 test module imports `hashlib`, `inspect`, `json`, `os`, `stat`, `tempfile`, `unittest`,
`contextmanager`, `datetime`, `timezone`, `Path`, `Mapping`, `get_type_hints`, `mock`, and the production modules rather than individual new
symbols. It defines `class Task12InitialReleaseTests(unittest.TestCase)`. The new authorization module defines
`class Task12AuthorizationAnchorTests(unittest.TestCase)`. This keeps missing-symbol REDs as assertions rather than
import errors. The two modules define these independent helpers:

- `packet_root_git_artifact_mutations()` yields named functions; each copies the valid fixture and changes exactly one
  packet/root/Git/artifact fact listed in Task 1, without calling production builders.
- `invoke_local_release(*, mutate, effects)` builds the sidecar and four Git-derived expected blobs under a temp root,
  constructs the exact private `_TestCompletionAuthority`, applies one mutation, and calls
  `_publish_e4_initial_release_for_test(fixed_root=..., authority=..., allow_test_seam=True)`. It never calls
  `install_completion_authority`, patches `get_completion_authority`, opens a socket or mutates process-global state.
- `build_local_initial_state()` constructs the expected binding independently from literal Task9 fixture bytes and
  calls the production v2 builder; the expected field tuple and scalar values remain test literals.
- `test_execution_ledger.py` defines literal closed Canary/Screen header dicts and a local effect-counter fixture for
  the pure helper RED; it does not import expectations from `test_task12_initial_release.py` or production builders.
- `initial_core` and `initial_candidate` are independent canonical literal records using the reviewed field tuples;
  `last_dual_commit_event()` parses only the private fake's append ledger.
- `next_core_forks()` yields named one-leaf mutations of the previous committed candidate/next core; it never invokes a
  production candidate builder for expected values.
- `fixed_root_pin_mutations()` covers missing/extra argument, relative/`..`/non-NFC/newline/env/cwd input,
  unsafe pin parent/file owner/group/mode/type/link and private-seam false/duck/subclass capability; it uses only
  temporary files plus restored module constants and never touches `/etc`.
- `prepare_and_commit_response_mutations()` independently returns exact fake wire responses with one missing/extra key,
  bool-as-int, subclass, wrong type/digest/head/token/status and inconsistent previous/reserved/current head.
- `capture_screen_bytes()` returns an ordered tuple of header/snapshot/history/head bytes;
- `released_control(anchor=...)` constructs only a private temp root, exact `_TestCompletionAuthority` and exact UTC;
  `call_authorization`, `call_live_boundary` and `call_coordinator` invoke the three exact private wrappers above with
  literal `allow_test_seam=True`. Locked-control variants call the public chain and assert the global/Formal deny occurs
  before the configured-root provider or any verifier/effect.
  `load_active_state()` validates canonical bytes independently before returning the dict.
- `initial_release_failpoints()` returns every ordered prefix named in Task 3; `crash_once(prefix)` injects exactly one
  exception and records Authority prepare/commit counts; `distinct_reserved_heads` is a set computed by the fake.
- `run_cli(*argv)` patches only `publish_e4_initial_release`, invokes `authority_deployment_cli.main(list(argv))`, and
  returns its integer exit without a subprocess or socket.
- `reviewed_transition_matrix()` returns nine immutable rows: initial release and the eight section 6 continuation
  operations. Each row names selected/non-selected phase, exact allowed field delta and a private-fake invocation.
- `capture_both_ledgers()` returns raw ordered bytes for both phases; `crash_after(label)`, `load_journal()` and
  `recover()` operate only on a temp root and private fake.
- Each `released_control(*, anchor: str)` context manager configures the exact private fake ledger/root bytes for that
  anchor result and returns exact integer counters; it does not replace a production verifier or install global state.
  `call_authorization`, `call_live_boundary` and `call_coordinator` use the exact private wrappers, existing valid e4
  fixtures and a temp fixed root with no real process/network/model action.

Existing test modules may keep their established fixture helpers, but every new expected record, digest and mutation
oracle above is independent of the production builder/validator under test.

---

### Task 1: Closed Packet, Fixed Root, Git Inputs, and Full V2 State

**Files:**

- Create: `tools/ghb_phase1b/tests/test_task12_initial_release.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment.py`
- Modify: `tools/ghb_phase1b/tests/test_execution_ledger.py`
- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Modify: `tools/ghb_phase1b/execution_ledger.py`

**Interfaces:**

- Produces private `_validate_task12_release_packet(value: object, *, canonical_bytes: bytes) -> dict[str, object]`;
  the bytes must exactly equal canonical encoding of the validated object.
- Produces private `_open_e4_fixed_root(fixed_root: Path, packet: Mapping[str, object]) -> tuple[int, dict[str, object]]`.
- Produces private `_load_fixed_task9_inputs(*, pushed_commit_oid: str) -> dict[str, bytes]` using exact Git-tree paths.
- Replaces `build_e4_authority_execution_state_v2(*, binding: Mapping[str, object]) -> dict[str, object]` and
  `validate_e4_authority_execution_state_v2(value: object, *, expected_binding: Mapping[str, object]) -> dict[str, object]`
  with the exact 46-field contract.
- Produces pure ledger helpers
  `_build_dormant_e4_dual_ledgers(*, canary_header: Mapping[str, object], screen_header: Mapping[str, object]) -> dict[str, object]`
  and `_derive_e4_dual_ledger_after_images(*, before: Mapping[str, object], transition_kind: str) -> dict[str, object]`;
  neither calls Authority nor publishes files.

- [ ] **Step 1: Add exact shared test constants and a side-effect recorder**

In `test_task12_initial_release.py`, define literal tuples `PACKET_FIELDS`, `ACTIVE_STATE_V2_FIELDS`,
`CORE_FIELDS`, `BUSINESS_FIELDS`, `CANDIDATE_FIELDS`, `JOURNAL_FIELDS`, `RESULT_FIELDS`, and
`VERIFICATION_FIELDS` by copying the reviewed design field lists in lexicographic order. Add this recorder:

```python
class _Effects:
    def __init__(self) -> None:
        self.authority = 0
        self.socket = 0
        self.adapter = 0
        self.process = 0
        self.provider = 0
        self.network = 0
        self.model = 0

    def all_zero(self) -> bool:
        return not any(vars(self).values())
```

Add canonical helper `_canonical(value)` using exactly
`json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")` and
`_self_digest(value)` that removes only `self_digest` before hashing.

- [ ] **Step 2: Write packet/root/Git/active-state RED tests**

Add the first two named tests to `test_task12_initial_release.py`; add the third to `test_execution_ledger.py`:

```python
def test_packet_root_git_artifact_and_schema_matrix_fail_before_authority(self) -> None:
    function = getattr(authority_deployment, "publish_e4_initial_release", None)
    self.assertTrue(callable(function))
    signature = inspect.signature(function)
    self.assertEqual(tuple(signature.parameters), ("fixed_root",))
    self.assertEqual(signature.parameters["fixed_root"].kind, inspect.Parameter.KEYWORD_ONLY)
    self.assertEqual(get_type_hints(function),
                     {"fixed_root": Path, "return": dict[str, object]})
    effects = _Effects()
    for mutate in self.packet_root_git_artifact_mutations():
        with self.subTest(mutate=mutate.__name__):
            with self.assertRaises(AuthorityDeploymentError):
                self.invoke_local_release(mutate=mutate, effects=effects)
            self.assertTrue(effects.all_zero())

def test_active_state_v2_is_exact_46_and_initial_release_values_are_closed(self) -> None:
    state = self.build_local_initial_state()
    self.assertEqual(tuple(sorted(state)), ACTIVE_STATE_V2_FIELDS)
    self.assertEqual(len(state), 46)
    self.assertEqual((state["canary_conservative_model_call_count"],
                      state["screen_conservative_model_call_count"]), (0, 0))
    self.assertEqual((state["canary_model_call_cap"], state["screen_model_call_cap"],
                      state["generation_model_call_cap"]), (1, 40, 41))

def test_dual_ledger_helpers_construct_exact_initial_pair_without_effects(self) -> None:
    build = getattr(execution_ledger, "_build_dormant_e4_dual_ledgers", None)
    derive = getattr(execution_ledger, "_derive_e4_dual_ledger_after_images", None)
    self.assertTrue(callable(build))
    self.assertTrue(callable(derive))
    before = build(canary_header=self.literal_canary_header,
                   screen_header=self.literal_screen_header)
    after = derive(before=before, transition_kind="initial-release")
    self.assertEqual(after["screen_raw_bytes"], before["screen_raw_bytes"])
    self.assertEqual(after["canary_state"]["phase_state"], "open")
    self.assertEqual(after["screen_state"]["phase_state"], "unopened")
    self.assertTrue(self.effects.all_zero())
```

The mutation generator must independently cover unknown/missing fields, bool-as-int, float, subclass, non-NFC,
noncanonical bytes, self-digest drift, commit/tree mismatch, Task9 byte digest drift, Authority-contract digest drift,
alternate path, configured-root pin path/owner/group/mode/link/newline drift, root path/device/inode/owner/group/mode/link/
symlink drift and absent/different Authority packet pin.

- [ ] **Step 3: Run the Task 1 RED**

Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_root_git_artifact_and_schema_matrix_fail_before_authority \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_active_state_v2_is_exact_46_and_initial_release_values_are_closed \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_dual_ledger_helpers_construct_exact_initial_pair_without_effects
```

Expected: nonzero; the new public function/closed packet/full 46-field state and pure dual-ledger helpers are absent or
the old ten-field pseudo-v2 is observed. Syntax, import and fixture-construction errors are not acceptable RED evidence.

- [ ] **Step 4: Implement the exact packet/root/Git and v2 validators**

Implement the private interfaces above. Enforce exact built-in types by accepting only `dict`, `list`, `str`, `int`,
`bool` and `None` at their declared leaves, NFC strings, 40-hex
OIDs, `sha256:` digests, canonical packet bytes, descriptor-relative no-follow root/sidecar reads, mode/owner/link/inode/
device equality, and exact four Task9 blobs from `pushed_commit_oid`. Remove the historical publisher/verifier from
`__all__`; keep their public names as effect-free `AuthorityDeploymentError` hard-deny stubs. The new public functions
may exist but must still stop before Authority until Tasks 2–3 complete.

Replace the pseudo-v2 builder/validator with the exact 46-field state and implement the pure dormant/initial after-image
ledger helpers. Do not publish files or call an Authority in these helpers.

- [ ] **Step 5: Run Task 1 GREEN and mutation checks**

Run the two named tests above, then:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_task12_initial_release
```

Expected: all tests pass; all mutation subtests reject before `_TestCompletionAuthority` increments its call counter.

- [ ] **Step 6: Commit Task 1**

```bash
git add -- tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/execution_ledger.py \
  tools/ghb_phase1b/tests/test_authority_deployment.py tools/ghb_phase1b/tests/test_execution_ledger.py \
  tools/ghb_phase1b/tests/test_task12_initial_release.py
git commit -m "feat(stage-d): add closed dual-ledger v2 contracts"
```

---

### Task 2: One Authority Grammar and Durable Cross-Transaction Continuity

**Files:**

- Modify: `tools/ghb_phase1b/completion_authority_service.py`
- Modify: `tools/ghb_phase1b/generation_termination.py`
- Modify: `tools/ghb_phase1b/tests/test_completion_authority_service.py`
- Modify: `tools/ghb_phase1b/tests/test_task12_initial_release.py`

**Interfaces:**

- `CompletionAuthorityLedger.execution_anchor_prepare(expected_previous_head, proposed_after_core)` dispatches the
  exact dual core alongside retained historical grammars.
- `CompletionAuthorityLedger.execution_anchor_commit(prepare_token, final_candidate)` persists the exact full
  `committed_candidate` and one dual commit event.
- Existing `ExternalCompletionAuthority.execution_anchor_prepare/commit` transport those exact objects without new
  public arguments or wire operations.
- `generation_termination.configured_e4_fixed_root() -> Path` reads only the exact fixed pin described by the design;
  private `_configured_e4_fixed_root_for_test(*, fixed_root: Path, allow_test_seam: object) -> Path` is capability
  guarded, unexported and accepts only an owner-controlled exact `0700` temporary root.
- Client prepare and commit responses are closed exact five-field mappings; missing/extra keys, bool-as-int, subclass,
  wrong digest/head/token/status or inconsistent previous/reserved/current head fail before a result is returned.
- Old `prepare_e4_first_reservation` and `commit_e4_first_reservation` server operations become effect-free denials;
  read-only `verify_e4_first_reservation_history` remains.

- [ ] **Step 1: Write service/client RED tests**

Add:

```python
def test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks(self) -> None:
    prepared = self.ledger.execution_anchor_prepare(self.previous_head, self.initial_core)
    committed = self.ledger.execution_anchor_commit(prepared["prepare_token"], self.initial_candidate)
    replay = self.ledger.execution_anchor_commit(prepared["prepare_token"], self.initial_candidate)
    self.assertEqual(replay, committed)
    event = self.last_dual_commit_event()
    self.assertEqual(event["committed_candidate"], self.initial_candidate)
    for candidate in self.next_core_forks():
        with self.subTest(candidate=candidate.name):
            with self.assertRaises(AuthorityProtocolError):
                self.ledger.execution_anchor_prepare(committed["current_external_monotonic_head"], candidate.value)

def test_fixed_root_provider_and_external_client_responses_are_closed(self) -> None:
    provider = getattr(generation_termination, "configured_e4_fixed_root", None)
    private_provider = getattr(generation_termination, "_configured_e4_fixed_root_for_test", None)
    with self.subTest(contract="root-provider"):
        self.assertTrue(callable(provider))
        self.assertTrue(callable(private_provider))
        self.assertEqual(tuple(inspect.signature(provider).parameters), ())
        self.assertEqual(get_type_hints(provider), {"return": Path})
        for mutation in self.fixed_root_pin_mutations():
            with self.assertRaises(GenerationTerminationError):
                mutation.invoke(provider, private_provider)
    prepared = self.client.execution_anchor_prepare(self.previous_head, self.initial_core)
    committed = self.client.execution_anchor_commit(self.prepare_token, self.initial_candidate)
    self.assertEqual(self.operations, ["execution_anchor_prepare", "execution_anchor_commit"])
    self.assertEqual(tuple(sorted(self.requests[0])), ("expected_previous_head", "operation", "proposed_after_core"))
    self.assertEqual(tuple(sorted(self.requests[1])), ("final_candidate", "operation", "prepare_token"))
    self.assertEqual(tuple(sorted(prepared)),
                     ("authority_prepare_record_digest", "core_digest", "prepare_token",
                      "prepare_token_digest", "reserved_next_head"))
    self.assertEqual(tuple(sorted(committed)),
                     ("authority_uid", "candidate_digest", "current_external_monotonic_head",
                      "previous_external_monotonic_head", "publication_status"))
    for response in self.prepare_and_commit_response_mutations():
        with self.subTest(response=response.name):
            with self.assertRaises(GenerationTerminationError):
                response.invoke(self.client)
```

`next_core_forks()` must independently mutate prior final lock/state bytes, Canary count/cap, Screen count/cap,
capability binding, selected ledger, non-selected ledger, packet digest and v1/pseudo-v2 history.

- [ ] **Step 2: Run Task 2 RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_completion_authority_service.CompletionAuthorityLedgerTests.test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_fixed_root_provider_and_external_client_responses_are_closed
```

Expected: nonzero because old dispatch lacks the reviewed dual core/candidate and full committed after-image; P05 also
fails because the no-argument configured-root provider is absent and the current client drops `prepare_token_digest`, `previous_external_monotonic_head` and
`publication_status` and does not enforce missing/extra/subclass/type drift in the exact five-field responses. An
unexpected socket connection or fixture/import error is a test failure, not RED evidence.

- [ ] **Step 3: Implement exact dispatch, records and continuity**

Implement exact validators for the 19-field core, 30-field business object, 49-field candidate, 19-field prepare event,
20-field prepared state and 22-field commit event. The prepare tuple is exactly `(expected_previous_head, core_digest)`;
the raw token appears only in the response and local journal. Persist `previous_committed_candidate_digest` plus the
full `committed_candidate`, and derive every non-initial allowed delta from that prior nested state. Commit must compare
every repeated binding and return the exact five-field non-secret response.

In `generation_termination.py`, add the no-argument fixed-root provider and private capability seam, then retain only
the current/prepare/commit client methods for the dual grammar with exact response closure. Do not add a new wire
operation or caller-selected record type. In the server dispatch, hard deny the old mutating first-reserve operations
before ledger mutation; keep the history operation read-only.

- [ ] **Step 4: Run Task 2 GREEN**

Run the two named tests and the entire service module:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_task12_initial_release
```

Expected: pass; exact replay returns the same token/head/event/time; every fork preserves the Authority head and append
length.

- [ ] **Step 5: Commit Task 2**

```bash
git add -- tools/ghb_phase1b/completion_authority_service.py tools/ghb_phase1b/generation_termination.py \
  tools/ghb_phase1b/tests/test_completion_authority_service.py \
  tools/ghb_phase1b/tests/test_task12_initial_release.py
git commit -m "feat(stage-d): add dual-ledger authority grammar"
```

---

### Task 3: Atomic Initial Release Journal and Exact CLI

**Files:**

- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Modify: `tools/ghb_phase1b/authority_deployment_cli.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment.py`
- Modify: `tools/ghb_phase1b/tests/test_authority_deployment_cli.py`
- Modify: `tools/ghb_phase1b/tests/test_task12_initial_release.py`

**Interfaces:**

- Completes `publish_e4_initial_release(*, fixed_root)` and
  `verify_current_e4_external_execution_anchor(*, fixed_root)`.
- Adds private `_publish_e4_initial_release_for_test(*, fixed_root: Path,
  authority: _TestCompletionAuthority, allow_test_seam: object) -> dict[str, object]` and matching private read-only
  verifier wrapper. They reuse the complete public transaction core, are not exported, require exact fake+literal
  capability, and reject production/duck/subclass Authority values.
- Adds private `_commit_e4_dual_ledger_transition(*, fixed_root: Path, transition_kind: str,
  proposed_after_business: Mapping[str, object], first_reservation_intent_bytes: bytes | None,
  permit_envelope_bytes: bytes | None, permit_marker_bytes: bytes | None) -> dict[str, object]`; it owns the root mutex,
  concrete Authority lookup, exact journal/siblings, prepare/commit, fixed publication order and recovery.
- Adds capability-guarded `_commit_e4_dual_ledger_transition_for_test` with the same arguments plus exact
  `_TestCompletionAuthority`; it is private, not exported and rejects production Authority types.
- CLI adds only `e4-initial-release --fixed-root PATH --output PATH` and calls the public wrapper once.

- [ ] **Step 1: Write journal, crash and CLI RED tests**

Add these named tests:

```python
def test_initial_release_is_one_candidate_and_screen_is_byte_identical(self) -> None:
    before = self.capture_screen_bytes()
    result = authority_deployment._publish_e4_initial_release_for_test(
        fixed_root=self.fixed_root, authority=self.authority, allow_test_seam=True)
    self.assertEqual(result["publication_status"], "committed")
    self.assertEqual(self.authority.prepare_calls, 1)
    self.assertEqual(self.authority.commit_calls, 1)
    self.assertEqual(self.capture_screen_bytes(), before)
    self.assertEqual(self.load_active_state()["selected_phase"], "canary")

def test_every_initial_release_crash_prefix_replays_one_candidate_or_fails_closed(self) -> None:
    for prefix in self.initial_release_failpoints():
        with self.subTest(prefix=prefix):
            self.crash_once(prefix)
            recovered = authority_deployment._publish_e4_initial_release_for_test(
                fixed_root=self.fixed_root, authority=self.authority, allow_test_seam=True)
            self.assertEqual(recovered["candidate_digest"], self.expected_candidate_digest)
            self.assertEqual(self.authority.distinct_reserved_heads, 1)

def test_e4_initial_release_cli_is_the_only_noninjectable_release_surface(self) -> None:
    self.assertEqual(self.run_cli("e4-initial-release", "--fixed-root", str(self.root),
                                  "--output", str(self.output)), 0)
    for forbidden in ("--packet", "--authority", "--head", "--digest", "--test-only"):
        self.assertNotEqual(self.run_cli("e4-initial-release", forbidden, "x"), 0)
```

The failpoint set is exact: root/ledger creation, each before sibling fsync, core fsync, prepare-attempted fsync,
prepare response save, each final sibling fsync, candidate fsync, each publication boundary and final journal fsync.
Initial release skips marker states and initializes marker bitmap skipped/true.

- [ ] **Step 2: Run Task 3 RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_initial_release_is_one_candidate_and_screen_is_byte_identical \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_every_initial_release_crash_prefix_replays_one_candidate_or_fails_closed \
  tools.ghb_phase1b.tests.test_authority_deployment_cli.AuthorityDeploymentCliTests.test_e4_initial_release_cli_is_the_only_noninjectable_release_surface
```

Expected: nonzero because the atomic public transaction and fixed CLI do not yet exist.

- [ ] **Step 3: Implement the journal, publication, recovery and verifier**

Implement the exact 15-field journal and allowed sibling set. Journal replacement is full-write/fsync/rename/dir-fsync.
Persist `prepare_attempted=true` before the first Authority call. Save all final bytes and candidate before commit.
Publish only after commit in exact lock, Canary history/snapshot/head, Screen equality checks, header equality checks,
active-state order. Recovery uses only saved bytes and exact Authority history; it never obtains a second head or
rebuilds from a mutable repository path after commit.

The verifier reopens the fixed root/packet/ledgers/state, calls exact current Authority once, and returns only the
18-field verification record. Both private wrappers reuse those same cores without process-global installation. Public
signature/non-injectability tests patch only the concrete lookup to assert it is selected; they do not run a socket.
Implement the CLI as a thin caller and atomic non-secret JSON result writer; raw
prepare/commit CLI commands reject dual initial-release objects.

- [ ] **Step 4: Run Task 3 GREEN**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_authority_deployment_cli \
  tools.ghb_phase1b.tests.test_task12_initial_release
```

Expected: pass; every crash prefix either recovers the same candidate/head or fails before any new Authority call;
screen bytes remain exact.

- [ ] **Step 5: Commit Task 3**

```bash
git add -- tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/authority_deployment_cli.py \
  tools/ghb_phase1b/tests/test_authority_deployment.py \
  tools/ghb_phase1b/tests/test_authority_deployment_cli.py \
  tools/ghb_phase1b/tests/test_task12_initial_release.py
git commit -m "feat(stage-d): add atomic e4 initial release"
```

---

### Task 4: Full-V2 Continuation and Earliest Verifier Seams

**Files:**

- Modify: `tools/ghb_phase1b/authority_deployment.py`
- Modify: `tools/ghb_phase1b/completion_authority_service.py`
- Modify: `tools/ghb_phase1b/execution_ledger.py`
- Modify: `tools/ghb_phase1b/authorization.py`
- Modify: `tools/ghb_phase1b/live_boundary.py`
- Modify: `tools/ghb_phase1b/coordinator.py`
- Modify: `tools/ghb_phase1b/tests/test_execution_ledger.py`
- Create: `tools/ghb_phase1b/tests/test_authorization.py`
- Modify: `tools/ghb_phase1b/tests/test_live_boundary.py`
- Modify: `tools/ghb_phase1b/tests/test_coordinator.py`
- Modify: `tools/ghb_phase1b/tests/test_completion_authority_service.py`
- Modify: `tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py`
- Modify: `tools/ghb_phase1b/tests/test_task12_initial_release.py`

**Interfaces:**

- Every existing e4 operation delegates to `_commit_e4_dual_ledger_transition` after its current specialized
  permit/history rules. Exact public→transition mapping is `reserve_first_e4_attempt→reserve_first_e4_attempt`,
  `reserve_bound_e4_attempt→reserve_attempt`, `mark_invocation_started→mark_invocation_started`,
  `commit_attempt→commit_attempt`, `recover_orphan_attempt→recover_orphan_attempt`,
  `close_execution_phase→close_execution_phase`, `handoff_canary_to_screen→handoff_canary_to_screen`, and
  `open_execution_phase→open_execution_phase`.
- Task 3 intentionally creates this sole transaction owner in `authority_deployment.py` with an initial-release-only
  gate. Task 4 therefore extends that same owner for the seven continuation transition kinds and marker durability;
  callers in `execution_ledger.py` may not duplicate the candidate, Authority or publication transaction. The Task 4
  exact scope is thirteen paths: `completion_authority_service.py` and its existing test are included solely to close
  first-reservation core/marker verification. Both already belong to the cumulative Task12P set, so the ceiling remains
  Task4's then-current exact 8 production/9 tests. The current final-fix amendment below raises only the test ceiling to 10.
- The first-reservation prepared core carries exact null `permit_consume_marker_self_digest`. After prepare, the owner
  builds the exact reviewed v1 marker from the returned prepare record/reserved head plus issue/permit/intent/core
  bindings, persists it before commit, and puts its real self digest only in the final active state. Authority commit
  projects that one final marker field back to null when reconstructing the prepared core, and separately reconstructs
  the same exact v1 marker from durable issue/prepared/candidate evidence. It rejects a simplified v2 marker, a
  placeholder core digest, any mismatch between marker bytes/self digest and final candidate/active state, or commit
  before the marker directory fsync.
- Exact real production entries are:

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

  # coordinator.py; preserves the existing exact signature
  def reserve_e4_first_attempt(
      *, phase_permit: object, lock_root: Path, ledger_root: Path,
      slot_id: str, evidence_root_digest: str
  ) -> dict[str, object]: ...
  ```

  The live-boundary output is the only object admitted by coordinator; live boundary calls the authorization issue
  entry. This is one real first-reservation chain, not three uncalled helpers.
- Each module obtains `configured_e4_fixed_root()` itself and calls
  `verify_current_e4_external_execution_anchor(*, fixed_root)`; no caller can pass root, verification record, clock,
  head, digest, Authority or verifier. Coordinator additionally requires its legacy `lock_root` and `ledger_root`
  arguments to resolve to the configured path and same device/inode before reservation.
- Private test signatures are exact:

  ```python
  def _issue_e4_first_reservation_permit_for_test(
      *, authorization_packet: Mapping[str, object], validation_context: Mapping[str, object],
      fixed_root: Path, authority: _TestCompletionAuthority,
      now_utc: datetime, allow_test_seam: object
  ) -> E4PhasePermit: ...

  def _authorize_e4_first_reservation_for_test(
      *, authorization_packet: Mapping[str, object], validation_context: Mapping[str, object],
      fixed_root: Path, authority: _TestCompletionAuthority,
      now_utc: datetime, allow_test_seam: object
  ) -> E4PhasePermit: ...

  def _reserve_e4_first_attempt_for_test(
      *, phase_permit: object, lock_root: Path, ledger_root: Path, slot_id: str,
      evidence_root_digest: str, authority: _TestCompletionAuthority,
      allow_test_seam: object
  ) -> dict[str, object]: ...
  ```

  They require the capability-validated temporary root, exact fake type, exact built-in aware UTC and literal `True`;
  they share production cores, are not exported, and reject production/duck/subclass inputs.

- [ ] **Step 1: Write all-eight-transition and marker RED tests**

Add:

```python
def test_all_eight_transitions_preserve_full_v2_and_nonselected_ledger(self) -> None:
    for row in self.reviewed_transition_matrix():
        with self.subTest(transition=row.name):
            before = self.capture_both_ledgers()
            after = row.invoke()
            self.assertEqual(len(after.active_state), 46)
            self.assertEqual(after.nonselected_raw_bytes, before[row.nonselected_phase])
            self.assertEqual(after.authority_head_advances, 1)
            self.assertEqual(after.state_revision_delta, 1)

def test_first_reservation_marker_has_one_durability_linearization_point(self) -> None:
    self.crash_after("permit-marker-linked")
    linked = self.load_journal()
    self.assertFalse(linked["publication_bitmap"]["permit_marker"])
    self.assertEqual(linked["journal_state"], "permit-marker-linked")
    self.recover()
    consumed = self.load_journal()
    self.assertTrue(consumed["publication_bitmap"]["permit_marker"])
    self.assertGreaterEqual(self.events.index("marker-directory-fsynced"), 0)
    self.assertLess(self.events.index("marker-directory-fsynced"), self.events.index("authority-committed"))
```

The transition matrix asserts the exact section 6 row for initial release, first/bound reserve, start, commit, orphan
recovery, close, handoff and open. It independently mutates non-selected bytes, counts/caps, capability digests,
selected phase, revision, head and prior candidate.

Add three review-fix REDs before any further production edit:

```python
def test_dual_first_reservation_core_is_marker_free_and_commit_binds_exact_v1_marker(self) -> None:
    prepared = self.prepare_dual_first_reservation(core_marker_digest=None)
    candidate = self.exact_v1_marker_candidate(prepared)
    self.assertEqual(self.commit_dual(prepared, candidate)["candidate_digest"], candidate["candidate_digest"])
    self.reject_marker_or_final_state_mutations(prepared, candidate)

def test_full_v2_continuation_crash_reuses_saved_candidate_and_head(self) -> None: ...
def test_full_v2_first_reservation_marker_retry_fsyncs_directory_before_commit(self) -> None: ...
```

The service test must be a real pre-edit RED against the current non-null core requirement and must verify exact v1
marker reconstruction plus effect-free rejection of bytes/self/final-state mutations. The two security tests cover
pre-prepare through partial-publication crash prefixes and the link-before-directory-fsync prefix through the real
public continuation caller. They require one durable mutex/journal created before Authority prepare, one saved
core/prepare/candidate, at most one prepare and commit, retry of the same candidate/head, a real directory `fsync`, and
no second Authority mutation.

- [ ] **Step 2: Write the three earliest-seam RED tests**

Add exact tests P06–P08:

Before invoking behavior, each test obtains its public and private symbol through `getattr(..., None)`, asserts callable,
then checks `inspect.signature` and `get_type_hints` against the exact interfaces above. Missing symbols therefore fail
as assertions, not import/fixture errors. It also asserts the public functions reject every added `fixed_root`,
`authority`, `now_utc`, `head`, `digest`, `verifier`, `callback` or prebuilt verification keyword.

```python
def test_authorization_revalidates_current_anchor_before_issue_or_audit(self) -> None:
    with self.released_control(anchor="stale") as effects:
        with self.assertRaises(AuthorizationError):
            self.call_authorization()
        self.assertEqual(effects, {"verify": 1, "issue": 0, "audit": 0})

def test_live_boundary_revalidates_current_anchor_before_sealing_permit(self) -> None:
    with self.released_control(anchor="unavailable") as effects:
        with self.assertRaises(LiveBoundaryError):
            self.call_live_boundary()
        self.assertEqual(effects, {"verify": 1, "seal": 0, "ledger": 0})

def test_coordinator_revalidates_current_anchor_before_ledger_adapter_or_transport(self) -> None:
    with self.released_control(anchor="ledger-drift") as effects:
        with self.assertRaises(CoordinatorError):
            self.call_coordinator()
        self.assertEqual(effects, {"verify": 1, "reserve": 0, "adapter": 0,
                                   "process": 0, "network": 0, "model": 0})
```

Released controls also assert exact one verifier call followed by the existing specialized action. Locked controls keep
the earlier global lock as the first rejection and require verifier/downstream calls all zero.

- [ ] **Step 3: Run Task 4 RED**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_all_eight_transitions_preserve_full_v2_and_nonselected_ledger \
  tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_first_reservation_marker_has_one_durability_linearization_point \
  tools.ghb_phase1b.tests.test_completion_authority_service.CompletionAuthorityLedgerTests.test_dual_first_reservation_core_is_marker_free_and_commit_binds_exact_v1_marker \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations.E4PhaseSecurityMutationTests.test_full_v2_continuation_crash_reuses_saved_candidate_and_head \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations.E4PhaseSecurityMutationTests.test_full_v2_first_reservation_marker_retry_fsyncs_directory_before_commit \
  tools.ghb_phase1b.tests.test_authorization.Task12AuthorizationAnchorTests.test_authorization_revalidates_current_anchor_before_issue_or_audit \
  tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_live_boundary_revalidates_current_anchor_before_sealing_permit \
  tools.ghb_phase1b.tests.test_coordinator.CoordinatorTests.test_coordinator_revalidates_current_anchor_before_ledger_adapter_or_transport
```

Expected: nonzero because current e4 transitions still select the one-ledger/v1 or pseudo-v2 path and the three callers
do not make the fixed verifier call. Fixture/import errors are invalid RED evidence.

- [ ] **Step 4: Implement continuation and seam migration**

Route all eight operations through the private dual owner. Preserve first-reservation issue event, Authority UTC window,
marker and history proof inside the generic prepare/commit branch. For all non-first transitions initialize marker
bitmap skipped/true and skip marker states as one edge. Derive the selected change from current validated ledger state;
bind the raw non-selected ledger in core/candidate and publish it unchanged.

Before any Authority prepare, create and fsync the exact generic journal plus mutex and before siblings. Persist each
prepare response and final candidate before the next effect. Recovery must load those exact bytes and continue the same
tuple; it may neither recompute from live paths nor prepare/commit a second candidate. For first reservation, keep the
core marker field null, build and persist the exact v1 marker only after prepare, hard-link it without replacement,
fsync the containing directory, set the marker bitmap, then commit. Implement the one-field core projection and
independent exact-marker reconstruction in `completion_authority_service.py`; do not add a second Authority round trip.

Implement the exact production sequence from design section 6.1. Normal global/Formal lock denial is first and calls
the root provider/verifier/downstream zero times. Released control is: live boundary closed packet/context validation →
configured root → verifier → authorization entry; authorization independently revalidates → configured root → verifier
→ reopen fixed Task12 packet/full-v2 state → internally derive scope/current UTC and
Authority-contract/host/current-head/phase/schedule/header fields → fixed Authority issue+verify; live boundary exact
sealed-object validation → coordinator exact identity/configured-root/path+inode equality → verifier → ledger reserve.
Do not accept a verifier callback, prebuilt record, root, clock or packet/head/digest. Pure packet parsers/validators stay
effect-free and must not call the verifier. Keep historical e3 callers bound to explicit historical functions and keep
all existing public e4 selectors unchanged.

- [ ] **Step 5: Run Task 4 GREEN and affected suites**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_authorization \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_coordinator \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  tools.ghb_phase1b.tests.test_task12_initial_release
```

Expected: pass; all eight rows advance exactly one head, preserve the non-selected ledger, and the three earliest seams
fail before downstream effects on every stale/unavailable/drift mutation.

- [ ] **Step 6: Commit Task 4**

```bash
git add -- tools/ghb_phase1b/authority_deployment.py tools/ghb_phase1b/completion_authority_service.py tools/ghb_phase1b/execution_ledger.py tools/ghb_phase1b/authorization.py \
  tools/ghb_phase1b/live_boundary.py tools/ghb_phase1b/coordinator.py \
  tools/ghb_phase1b/tests/test_execution_ledger.py tools/ghb_phase1b/tests/test_authorization.py \
  tools/ghb_phase1b/tests/test_live_boundary.py tools/ghb_phase1b/tests/test_coordinator.py \
  tools/ghb_phase1b/tests/test_completion_authority_service.py \
  tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py \
  tools/ghb_phase1b/tests/test_task12_initial_release.py
git commit -m "feat(stage-d): preserve dual-ledger v2 through e4 transitions"
```

---

### Task 5: Adversarial Closure, Full Verification, and Handoff

**Files:**

- Modify only if a named existing-path RED fails: the exact 8 production and exact 10 test paths above.
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`
- Create ignored: `.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task12p-report.md`

**Interfaces:**

- Produces one cumulative reviewed implementation range from `TASK12P_PLAN_BASE_COMMIT` through the final source commit.
- Takes `TASK12P_SCOPE_BASE_COMMIT/TREE` only from the fresh no-context review of this docs-only repair. Immediately
  before Task5 begins, `HEAD` must equal that supplied commit and its tree must equal the supplied tree; Task5 is
  read-only until that disposition is Spec/Plan PASS and Critical/High/Medium `0/0/0`.
- Does not publish, push, install the Task12 packet, or execute Task12.

- [ ] **Step 1: Run the one-time P01–P08 retrospective regression-kill disposition**

The contemporaneous P01–P08 test-only diff/path SHA and test-first chronology are `unproven / unrecoverable /
deferred-to-next-phase provenance debt`: P01–P05 have no stored at-the-time fixed test-only object, P06–P08 stash
`676eb8e0...` is a combined test+production tree, and later Task4 fix RED `bb0dd0d...` cannot backfill them. This is
not evidence of broken current behavior. Do not call the following evidence RED, TDD chronology, or a recovered
snapshot. It is a fresh, isolated, reversible **retrospective regression-kill** supplement to the committed diffs,
current named GREENs, full verification, and final current-source review.

Run this closed oracle exactly once for P01–P08 before the focused suites. It first archives the exact current `HEAD`
into a fresh `TemporaryDirectory`; every named GREEN, mutation kill and restoration occurs only in that extracted tree.
The main worktree is checked before and after each row by current blob plus path status only and is never written by this
oracle. Each row records its historical parent and production commit/blob, current committed blob, normalized GREEN
output, mutation SHA, normalized failure fingerprint, exact fingerprint regex, required side-effect assertion and
post-restoration GREEN result in the ignored implementation report. A mutation is a one-symbol call-graph or public
contract kill; no import, syntax, or fixture failure is an accepted fingerprint.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import hashlib, io, json, os, re, subprocess, tarfile, tempfile
from pathlib import Path

rows = (
    ('P01', 'tools/ghb_phase1b/authority_deployment.py',
     'publish_e4_initial_release',
     'd262682f79ba8124ad2dc2ecf7ff07e7857c0833', '80de1da468fd0015f689ef9d045c8e0a012ed98f',
     'tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_root_git_artifact_and_schema_matrix_fail_before_authority',
     'def publish_e4_initial_release(*, fixed_root: Path) -> dict[str, object]:',
     'def publish_e4_initial_release(*, retrospective_fixed_root: Path) -> dict[str, object]:',
     r"^AssertionError: Tuples differ: \('retrospective_fixed_root',\) != \('fixed_root',\)$",
     'signature tuple rejects renamed fixed_root'),
    ('P02', 'tools/ghb_phase1b/authority_deployment_cli.py',
     'main',
     '045b2aa52ccd3ce7523a2184781ed70e99d9dd7f', 'f83b71f8bea9ada162c0725fbfdcebba4e05c063',
     'tools.ghb_phase1b.tests.test_authority_deployment_cli.AuthorityDeploymentCliTests.test_e4_initial_release_cli_is_the_only_noninjectable_release_surface',
     '        return 0\n    if arguments and arguments[0] in {\n        "execution-anchor-current", "execution-anchor-prepare", "execution-anchor-commit"\n    }:',
     '        return 1\n    if arguments and arguments[0] in {\n        "execution-anchor-current", "execution-anchor-prepare", "execution-anchor-commit"\n    }:',
     r'^AssertionError: 1 != 0$',
     'named CLI test rejects nonzero initial-release return'),
    ('P03', 'tools/ghb_phase1b/completion_authority_service.py',
     'CompletionAuthorityLedger.execution_anchor_prepare',
     '21b727ef2e76707fda90c6d9a3345da986e779c6', '27454356c44864a4b402d444d3e44b7be5874734',
     'tools.ghb_phase1b.tests.test_completion_authority_service.CompletionAuthorityLedgerTests.test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks',
     '            return self._execution_anchor_prepare_e4_dual(\n                expected_previous_head, proposed_after_core\n            )',
     '            raise AuthorityProtocolError("retrospective P03 regression kill")',
     r'^tools\.ghb_phase1b\.completion_authority_service\.AuthorityProtocolError: retrospective P03 regression kill$',
     'dual prepare raises the explicit regression-kill error'),
    ('P04', 'tools/ghb_phase1b/execution_ledger.py',
     '_derive_e4_dual_ledger_after_images',
     'd262682f79ba8124ad2dc2ecf7ff07e7857c0833', '80de1da468fd0015f689ef9d045c8e0a012ed98f',
     'tools.ghb_phase1b.tests.test_execution_ledger.ExecutionLedgerTests.test_dual_ledger_helpers_construct_exact_initial_pair_without_effects',
     '        phase_state="open",\n        revision=int(canary_before["revision"]) + 1,',
     '        phase_state="unopened",\n        revision=int(canary_before["revision"]) + 1,',
     r"^AssertionError: 'unopened' != 'open'$",
     'named canary after-image assertion requires open'),
    ('P05', 'tools/ghb_phase1b/generation_termination.py',
     'configured_e4_fixed_root',
     '21b727ef2e76707fda90c6d9a3345da986e779c6', '27454356c44864a4b402d444d3e44b7be5874734',
     'tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_fixed_root_provider_and_external_client_responses_are_closed',
     'def configured_e4_fixed_root() -> Path:',
     'def configured_e4_fixed_root(retrospective_argument: object = None) -> Path:',
     r"^AssertionError: Tuples differ: \('retrospective_argument',\) != \(\)$",
     'provider signature must have zero parameters'),
    ('P06', 'tools/ghb_phase1b/authorization.py',
     '_issue_e4_first_reservation_permit_for_test verifier edge',
     '59454a60b4210fc4a205c32efeae39ad85b1ce2b', '4e969c407d01eac41f0701ca6082bdee4080817b',
     'tools.ghb_phase1b.tests.test_authorization.Task12AuthorizationAnchorTests.test_authorization_revalidates_current_anchor_before_issue_or_audit',
     '            verification = _verify_current_e4_external_execution_anchor_for_test(\n                fixed_root=fixed_root,\n                authority=authority,\n                allow_test_seam=True,\n            )',
     '            verification = {"current_external_monotonic_head": "retrospective-verifier-bypass"}',
     r"^AssertionError: \{'verify': 0, 'issue': 0, 'audit': 0\} != \{'verify': 1, 'issue': 0, 'audit': 0\}$",
     'named test requires verify=1 before issue/audit and leaves issue=audit=0'),
    ('P07', 'tools/ghb_phase1b/live_boundary.py',
     '_authorize_e4_first_reservation_for_test verifier edge',
     '59454a60b4210fc4a205c32efeae39ad85b1ce2b', '4e969c407d01eac41f0701ca6082bdee4080817b',
     'tools.ghb_phase1b.tests.test_live_boundary.LiveBoundaryTests.test_live_boundary_revalidates_current_anchor_before_sealing_permit',
     '        _verify_current_e4_external_execution_anchor_for_test(\n            fixed_root=root, authority=authority, allow_test_seam=True\n        )',
     '        _retrospective_verifier_bypassed = (root, authority)',
     r'^AssertionError: seal ran after unavailable verifier$',
     'named test observes patched seal after verifier bypass'),
    ('P08', 'tools/ghb_phase1b/coordinator.py',
     '_reserve_e4_first_attempt_for_test verifier edge',
     '59454a60b4210fc4a205c32efeae39ad85b1ce2b', '4e969c407d01eac41f0701ca6082bdee4080817b',
     'tools.ghb_phase1b.tests.test_coordinator.CoordinatorTests.test_coordinator_revalidates_current_anchor_before_ledger_adapter_or_transport',
     '        _verify_current_e4_external_execution_anchor_for_test(\n            fixed_root=fixed_root, authority=authority, allow_test_seam=True\n        )',
     '        _retrospective_verifier_bypassed = (fixed_root, authority)',
     r'^AssertionError: reserve ran after drift verifier$',
     'named test observes patched reserve after verifier bypass'),
)

def git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()

def normalized(output):
    return re.sub(r'\s+', ' ', output).strip()

def command_result(root, test):
    command = ['python3', '-m', 'unittest', test]
    completed = subprocess.run(
        command, cwd=root, text=True, capture_output=True,
        env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': str(root)},
    )
    return command, completed, completed.stdout + completed.stderr

def fingerprint(output, expected_regex):
    matches = [line.strip() for line in output.splitlines()
               if re.fullmatch(expected_regex, line.strip())]
    assert len(matches) == 1, (expected_regex, output)
    return matches[0]

head = git('rev-parse', 'HEAD')
archive = subprocess.check_output(['git', 'archive', '--format=tar', head])

def assert_main_unchanged(path_text, current_blob):
    assert git('rev-parse', f'{head}:{path_text}') == current_blob
    assert git('hash-object', path_text) == current_blob
    assert git('status', '--porcelain=v1', '--', path_text) == ''

def run(row):
    (ident, path_text, symbol, commit, parent, test, needle, replacement,
     expected_regex, side_effect_assertion) = row
    assert git('rev-parse', f'{commit}^') == parent
    historical_parent_blob = git('rev-parse', f'{parent}:{path_text}')
    production_blob = git('rev-parse', f'{commit}:{path_text}')
    current_blob = git('rev-parse', f'{head}:{path_text}')
    assert_main_unchanged(path_text, current_blob)
    with tempfile.TemporaryDirectory(prefix=f'task12p-{ident.lower()}-') as temporary:
        root = Path(temporary)
        with tarfile.open(fileobj=io.BytesIO(archive), mode='r:') as artifact:
            artifact.extractall(root, filter='data')
        path = root / path_text
        before = path.read_bytes()
        assert subprocess.check_output(['git', 'hash-object', '--stdin'], input=before, text=False).decode().strip() == current_blob
        needle_bytes, replacement_bytes = needle.encode('utf-8'), replacement.encode('utf-8')
        assert before.count(needle_bytes) == 1, (ident, symbol, 'closed mutation needle drifted')
        green_command, green, green_raw_output = command_result(root, test)
        green_output = normalized(green_raw_output)
        assert green.returncode == 0, (ident, 'pristine named GREEN failed', green_output)
        mutated = before.replace(needle_bytes, replacement_bytes)
        patch_sha256 = hashlib.sha256(path_text.encode('utf-8') + b'\0' + before + b'\0' + mutated).hexdigest()
        path.write_bytes(mutated)
        mutation_command, killed, kill_raw_output = command_result(root, test)
        kill_output = normalized(kill_raw_output)
        assert killed.returncode != 0, (ident, 'mutation unexpectedly GREEN', kill_output)
        failure_fingerprint = fingerprint(kill_raw_output, expected_regex)
        path.write_bytes(before)
        assert path.read_bytes() == before
        assert subprocess.check_output(['git', 'hash-object', '--stdin'], input=path.read_bytes(), text=False).decode().strip() == current_blob
        restored_command, restored, restored_raw_output = command_result(root, test)
        restored_output = normalized(restored_raw_output)
        assert restored.returncode == 0, (ident, 'restored named GREEN failed', restored_output)
    assert_main_unchanged(path_text, current_blob)
    return {
        'id': ident, 'path': path_text, 'symbol': symbol, 'historical_parent': parent,
        'historical_parent_blob': historical_parent_blob, 'production_commit': commit,
        'production_blob': production_blob, 'current_blob': current_blob,
        'green_command': green_command, 'green_exit': green.returncode, 'green_output': green_output,
        'mutation_patch_sha256': patch_sha256, 'mutation_command': mutation_command,
        'mutation_exit': killed.returncode, 'normalized_failure_fingerprint': failure_fingerprint,
        'expected_failure_regex': expected_regex, 'side_effect_assertion': side_effect_assertion,
        'restored_green_command': restored_command, 'restored_green_exit': restored.returncode,
        'restored_green_output': restored_output, 'restored_clean': True,
    }

records = [run(row) for row in rows]
print(json.dumps(records, sort_keys=True))
PY
```

After the oracle confirms the final main-worktree status remains clean, append the emitted JSON records to the ignored
implementation report with `apply_patch`; no oracle path writes a tracked worktree file. Expected: exactly eight
retrospective regression-kills, eight current named GREENs and eight restored-clean records. The original
contemporaneous chronology remains deferred provenance debt; a new path still requires a genuine pre-edit named RED
and reviewed plan amendment.

- [ ] **Step 2: Run exact focused suites**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_authority_deployment_cli \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_execution_ledger \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations \
  tools.ghb_phase1b.tests.test_task12_initial_release \
  tools.ghb_phase1b.tests.test_authorization \
  tools.ghb_phase1b.tests.test_live_boundary \
  tools.ghb_phase1b.tests.test_coordinator
```

Expected: pass with no skipped load-bearing test and no real socket/service call.

- [ ] **Step 3: Run the pre-refreeze full-sentinel, security, compile and side-effect gates**

Before Task8.8 is rebuilt, do not call this full discovery all-green and do not weaken or filter its command. Its
only allowed result is the closed pre-refreeze envelope below: it proves **all non-freeze-sentinel discovery behavior
green**, not current freeze validity or full all-green. A third failure/error, either sentinel's absence, name/status/
fingerprint drift, a changed test/skip count, or a non-`1` exit is a stop; do not write a freeze artifact, revert the
Task12P source, or start an external action.

The retained rejected full log has SHA-256
`ed5c6a228e8dd30defeefb4e4a6e23ce82a95c614eca0077413e9f0f83362b6e` and a third ERROR independently classified as
existing scheduling race `B/0-0-1`. It remains rejected and does not widen this parser. Source work is paused pending
fresh review of the ignored egress-stabilization scope brief. Only after docs PASS `0/0/0` may existing
`test_egress_guard.py::test_host_guard_enforces_total_bytes_across_connections` be modified, without production or new
test-method edits, followed by exactly one remedial unfiltered rerun. That run must be exact `Ran 871 tests`, exit `1`,
`FAILED (failures=1, errors=1, skipped=2)` and only the two frozen sentinels below; any third item or other drift still
fails closed. Retain/hash the fresh raw log before the unchanged parser runs.

Capture the raw unfiltered output in the explicit ignored Task12P workspace path below. Print its absolute path, the
captured discovery exit and its SHA-256 before parsing; retain that file whether the parser accepts or rejects it, at
least through the resulting review. The parser is fail-closed: a parser rejection exits this whole block before the
security or compile gates begin. The high-level named-test FQNs remain authoritative below; unittest discovery emits
short module IDs in raw headers, so the executable parser names those values `*_DISCOVERY_ID` and never treats them as
the test FQNs.

```bash
set -euo pipefail
report_dir="$(git rev-parse --show-toplevel)/.superpowers/sdd/2026-08-11-stage-d-e4-dual-ledger-v2-successor-implementation"
mkdir -p "$report_dir"
full_log="$report_dir/task-5-prefreeze-full-gate-unittest.log"
printf 'Task12P pre-refreeze full log: %s\n' "$full_log"
if PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghb_phase1b/tests -p 'test_*.py' >"$full_log" 2>&1; then
  full_exit=0
else
  full_exit=$?
fi
printf 'Task12P pre-refreeze full exit: %s\n' "$full_exit"
sha256sum "$full_log"
TASK12P_FULL_LOG="$full_log" TASK12P_FULL_EXIT="$full_exit" PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path

ERROR_NAME = 'test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate'
ERROR_DISCOVERY_ID = 'test_task9_freeze.Task9FreezeTests.' + ERROR_NAME
FAIL_NAME = 'test_independent_raw_git_and_artifact_recompute'
FAIL_DISCOVERY_ID = 'test_task9_freeze.Task9FreezeTests.' + FAIL_NAME
ERROR_HEADER = f'ERROR: {ERROR_NAME} ({ERROR_DISCOVERY_ID})'
FAIL_HEADER = f'FAIL: {FAIL_NAME} ({FAIL_DISCOVERY_ID})'
HEADER = re.compile(r'^(ERROR|FAIL): ([A-Za-z_][A-Za-z0-9_]*) \(([^)]+)\)$', re.MULTILINE)

def parse_pre_refreeze_full_gate(log: str, exit_code: int) -> None:
    assert exit_code == 1, exit_code
    ran_lines = re.findall(r'^Ran .+$', log, re.MULTILINE)
    assert len(ran_lines) == 1 and re.fullmatch(r'Ran 871 tests in [0-9.]+s', ran_lines[0]), 'test count drift'
    assert re.findall(r'^(?:OK|FAILED)(?: .*)?$', log, re.MULTILINE) == [
        'FAILED (failures=1, errors=1, skipped=2)'
    ], 'summary/skip drift'
    assert re.findall(r'^ERROR: .+$', log, re.MULTILINE) == [ERROR_HEADER], 'unexpected or missing ERROR sentinel'
    assert re.findall(r'^FAIL: .+$', log, re.MULTILINE) == [FAIL_HEADER], 'unexpected or missing FAIL sentinel'
    assert HEADER.findall(log) == [
        ('ERROR', ERROR_NAME, ERROR_DISCOVERY_ID),
        ('FAIL', FAIL_NAME, FAIL_DISCOVERY_ID),
    ], 'unittest header/name/discovery-id drift'
    assert re.search(
        re.escape(ERROR_HEADER)
        + r'.*?test_task9_freeze\.py", line 333, in '
          r'test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate'
        + r'.*?stage_d_e4_task9_freeze\.py", line 266, in build_artifacts'
        + r'.*?frozen_inputs\.py", line 601, in stage_d_protocol_selector_change_record'
        + r'.*?FrozenInputError: Stage-D protocol immutable owner drifted',
        log, re.DOTALL,
    ), 'ERROR sentinel fingerprint drift'
    assert re.search(
        re.escape(FAIL_HEADER)
        + r'.*?test_task9_freeze\.py", line 198, in _assert_source'
        + r'.*?self\.assertEqual\(source\["task9_post_switch_protocol_closure_record"\], post\)'
        + r'.*?AssertionError:',
        log, re.DOTALL,
    ), 'FAIL sentinel fingerprint drift'

POSITIVE = f'''E\n{'=' * 70}\n{ERROR_HEADER}\n{'-' * 70}\nTraceback (most recent call last):\n  File "/tmp/tools/ghb_phase1b/tests/test_task9_freeze.py", line 333, in test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate\n  File "/tmp/docs/superpowers/scripts/stage_d_e4_task9_freeze.py", line 266, in build_artifacts\n  File "/tmp/tools/ghb_phase1b/frozen_inputs.py", line 601, in stage_d_protocol_selector_change_record\ntools.ghb_phase1b.frozen_inputs.FrozenInputError: Stage-D protocol immutable owner drifted\n{'=' * 70}\n{FAIL_HEADER}\n{'-' * 70}\nTraceback (most recent call last):\n  File "/tmp/tools/ghb_phase1b/tests/test_task9_freeze.py", line 198, in _assert_source\n    self.assertEqual(source["task9_post_switch_protocol_closure_record"], post)\nAssertionError: historical task9_post_switch_protocol_closure_record != current staged-tree raw closure\n{'-' * 70}\nRan 871 tests in 0.312s\n\nFAILED (failures=1, errors=1, skipped=2)\n'''

def assert_rejected(label: str, candidate: str) -> None:
    try:
        parse_pre_refreeze_full_gate(candidate, 1)
    except AssertionError:
        return
    raise AssertionError(f'{label} unexpectedly accepted')

def assert_exit_rejected(label: str, exit_code: int) -> None:
    try:
        parse_pre_refreeze_full_gate(POSITIVE, exit_code)
    except AssertionError:
        return
    raise AssertionError(f'{label} unexpectedly accepted')

def assert_bad_parser_stops_before_security() -> None:
    with tempfile.TemporaryDirectory(prefix='task12p-prefreeze-parser-') as directory:
        root = Path(directory)
        failure_log = root / 'full-unittest.log'
        security_marker = root / 'security-ran'
        failure_log.write_text(POSITIVE, encoding='utf-8')
        expected_sha = hashlib.sha256(failure_log.read_bytes()).hexdigest()
        command = '\n'.join((
            'set -euo pipefail',
            'full_log="$1"',
            'security_marker="$2"',
            'printf "Task12P pre-refreeze full log: %s\\n" "$full_log"',
            'sha256sum "$full_log"',
            "python3 -c 'raise SystemExit(1)'",
            'printf "security ran\\n" > "$security_marker"',
        ))
        result = subprocess.run(
            ['bash', '-c', command, 'task12p-parser-negative', str(failure_log), str(security_marker)],
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0, result.returncode
        assert failure_log.is_file(), 'failure log removed'
        assert str(failure_log) in result.stdout, 'failure-log path was not printed'
        assert expected_sha in result.stdout, 'failure-log SHA was not printed'
        assert not security_marker.exists(), 'security gate ran after parser failure'

def assert_good_parser_retains_log() -> None:
    with tempfile.TemporaryDirectory(prefix='task12p-prefreeze-parser-') as directory:
        root = Path(directory)
        success_log = root / 'full-unittest.log'
        security_marker = root / 'security-ran'
        success_log.write_text(POSITIVE, encoding='utf-8')
        expected_sha = hashlib.sha256(success_log.read_bytes()).hexdigest()
        command = '\n'.join((
            'set -euo pipefail',
            'full_log="$1"',
            'security_marker="$2"',
            'printf "Task12P pre-refreeze full log: %s\\n" "$full_log"',
            'sha256sum "$full_log"',
            "python3 -c 'raise SystemExit(0)'",
            'printf "security ran\\n" > "$security_marker"',
        ))
        result = subprocess.run(
            ['bash', '-c', command, 'task12p-parser-positive', str(success_log), str(security_marker)],
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, result.returncode
        assert success_log.is_file(), 'success log removed before review'
        assert str(success_log) in result.stdout, 'success-log path was not printed'
        assert expected_sha in result.stdout, 'success-log SHA was not printed'
        assert security_marker.is_file(), 'security gate did not run after parser success'

parse_pre_refreeze_full_gate(Path(os.environ['TASK12P_FULL_LOG']).read_text(encoding='utf-8'),
                             int(os.environ['TASK12P_FULL_EXIT']))
parse_pre_refreeze_full_gate(POSITIVE, 1)
assert_rejected('third failure', POSITIVE.replace(FAIL_HEADER, FAIL_HEADER + '\nFAIL: third failure (x.y.Z.test)'))
assert_rejected('wrong fingerprint', POSITIVE.replace('Stage-D protocol immutable owner drifted', 'different drift'))
assert_rejected('wrong status', POSITIVE.replace(ERROR_HEADER, ERROR_HEADER.replace('ERROR:', 'FAIL:')))
assert_rejected('wrong header shape', POSITIVE.replace(ERROR_HEADER, f'ERROR: ({ERROR_DISCOVERY_ID})'))
assert_rejected('wrong discovery ID', POSITIVE.replace(ERROR_DISCOVERY_ID, 'wrong.module.Class.test_generator'))
assert_rejected('missing sentinel', POSITIVE.replace(FAIL_HEADER, 'FAIL: wrong_test (x.y.Z.test)'))
assert_rejected('skip drift', POSITIVE.replace('skipped=2', 'skipped=3'))
assert_rejected('test count drift', POSITIVE.replace('Ran 871 tests', 'Ran 872 tests'))
assert_rejected('duplicate test count', POSITIVE + 'Ran 871 tests in 0.400s\n')
assert_rejected('contradictory test count', POSITIVE + 'Ran 872 tests in 0.400s\n')
assert_rejected('duplicate summary', POSITIVE + 'FAILED (failures=1, errors=1, skipped=2)\n')
assert_rejected('contradictory summary/skip', POSITIVE + 'FAILED (failures=1, errors=1, skipped=3)\n')
assert_rejected('contradictory OK summary', POSITIVE + 'OK\n')
assert_exit_rejected('exit drift', 2)
assert_bad_parser_stops_before_security()
assert_good_parser_retains_log()
print('Task12P pre-refreeze full-sentinel parser PASS')
PY
printf 'Task12P pre-refreeze parser accepted; security gate begins\n'
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_stage_d_security_regressions \
  tools.ghb_phase1b.tests.test_e4_phase_security_mutations
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from pathlib import Path
for path in sorted(Path('tools/ghb_phase1b').rglob('*.py')):
    compile(path.read_bytes(), str(path), 'exec')
print('compile PASS')
PY
```

Side-effect named controls must patch `socket.socket`, `subprocess.Popen`, concrete Authority request, Adapter, provider,
network and model entrypoints and assert exact zero for import-time and every rejection path. Released positive controls
may increment only the private in-memory Authority fake; process/network/model stay zero.

The two allowed pre-refreeze sentinels are exactly: `ERROR`
`tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate`
with `FrozenInputError: Stage-D protocol immutable owner drifted` through `test_task9_freeze.py:333` →
`stage_d_e4_task9_freeze.py:266` → `frozen_inputs.py:601`; and `FAIL`
`tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute`, where
`task9_post_switch_protocol_closure_record` is unequal to the current staged-tree raw closure at
`test_task9_freeze.py:198`. The historical Task9 closure is `sha256:caa109cf...1331f46`; the current HEAD closure is
`sha256:a8abe651...cfa3ce3`. The exact closure drift is the Task12P plan's eight changed owner paths (five immutable and
three selectors), so the historical Task8.8/Task9 artifacts remain truthful but non-current until refreeze.

The final current-source no-context implementation review may return Spec/Quality PASS and C/H/M `0/0/0` only if this
exact sentinel exception is disclosed. That review is now historical-complete at exact source
`83dc88c289184683b61981b6b3313d9cb9ef605f`; the approved authoritative successor order is: fresh combined
pre-switch plan/amendment review; exact-19 selective e4→e3 restoration and actual phase-sentinel review; one reviewed
docs-only Task8.8 scope base; exact-nine hardened Task8.8 refreeze and newly observed phase-sentinel review; one reviewed
docs-only Task9 scope base; real staged e3→e4 Task9 rebuild/review; Task10 detached clean-clone evidence/review; Task11
exact non-force push/remote review; then fresh unfiltered discovery with exact `871` tests, `skipped=2`, exit `0`, both
named tests PASS and no sentinel exception. The exact contracts and commands are in
`docs/superpowers/plans/2026-08-13-stage-d-e4-preswitch-restoration-implementation.md`. Only that post-refreeze all-green
gate permits packet or external work to advance; the Task12P implementation and its historical review remain unchanged.

- [ ] **Step 4: Run the dual-base exact scope and protected-zero oracle**

```bash
TASK12P_FINAL_SOURCE_COMMIT=HEAD python3 - <<'PY'
import os, subprocess
def output(*args):
    return subprocess.check_output(args, text=True).strip()

def rev_parse(revision):
    return output('git', 'rev-parse', revision)

plan_base = os.environ['TASK12P_PLAN_BASE_COMMIT']
scope_base = os.environ['TASK12P_SCOPE_BASE_COMMIT']
scope_tree = os.environ['TASK12P_SCOPE_BASE_TREE']
source_resume_base = os.environ['TASK12P_SOURCE_RESUME_BASE_COMMIT']
source_resume_tree = os.environ['TASK12P_SOURCE_RESUME_BASE_TREE']
final_source = rev_parse(os.environ['TASK12P_FINAL_SOURCE_COMMIT'])
assert plan_base == '80de1da468fd0015f689ef9d045c8e0a012ed98f'
assert rev_parse(f'{plan_base}^{{tree}}') == '1af2e8a6cc7d27b70534ab3298ac6d3470f91517'
assert scope_base == '5617a5d8504203c8fe8c7ddc01a3e91b86076a60'
assert scope_tree == 'ee6d188c4f36e6ae65a635577cf265a1e23c8763'
assert rev_parse(f'{scope_base}^{{tree}}') == scope_tree
assert rev_parse(f'{source_resume_base}^{{tree}}') == source_resume_tree
subprocess.run(['git', 'merge-base', '--is-ancestor', plan_base, scope_base], check=True)
production = {
 'tools/ghb_phase1b/authority_deployment.py',
 'tools/ghb_phase1b/authority_deployment_cli.py',
 'tools/ghb_phase1b/completion_authority_service.py',
 'tools/ghb_phase1b/execution_ledger.py',
 'tools/ghb_phase1b/generation_termination.py',
 'tools/ghb_phase1b/authorization.py',
 'tools/ghb_phase1b/live_boundary.py',
 'tools/ghb_phase1b/coordinator.py',
}
tests = {
 'tools/ghb_phase1b/tests/test_authority_deployment.py',
 'tools/ghb_phase1b/tests/test_authority_deployment_cli.py',
 'tools/ghb_phase1b/tests/test_completion_authority_service.py',
 'tools/ghb_phase1b/tests/test_execution_ledger.py',
 'tools/ghb_phase1b/tests/test_e4_phase_security_mutations.py',
 'tools/ghb_phase1b/tests/test_task12_initial_release.py',
 'tools/ghb_phase1b/tests/test_authorization.py',
 'tools/ghb_phase1b/tests/test_live_boundary.py',
 'tools/ghb_phase1b/tests/test_coordinator.py',
 'tools/ghb_phase1b/tests/test_egress_guard.py',
}
assert len(production) == 8
assert len(tests) == 10
root = {'task_plan.md','findings.md','progress.md'}
reviewed_docs = {
 'docs/superpowers/plans/2026-08-09-stage-d-e4-screen-shadow-implementation.md',
 'docs/superpowers/specs/2026-08-09-stage-d-e4-screen-shadow-design.md',
 'docs/superpowers/plans/2026-08-11-stage-d-e4-dual-ledger-v2-successor-implementation.md',
 'docs/superpowers/specs/2026-08-11-stage-d-e4-dual-ledger-v2-successor-design.md',
}
protected_prefixes = (
 'docs/superpowers/plans', 'docs/superpowers/specs', 'docs/evidence', 'starter-pack', 'benchmark',
)
changed = set(output('git', 'diff', '--name-only', plan_base, final_source, '--').splitlines())
assert changed == production | tests | root | reviewed_docs, sorted(changed ^ (production | tests | root | reviewed_docs))
assert {path for path in changed if path in root} == root
assert {path for path in changed if path.startswith('tools/ghb_phase1b/')} == production | tests
assert {path for path in changed if any(path == prefix or path.startswith(prefix + '/') for prefix in protected_prefixes)} == reviewed_docs
subprocess.run(['git', 'merge-base', '--is-ancestor', scope_base, source_resume_base], check=True)
commits = output('git', 'rev-list', '--reverse', f'{scope_base}..{source_resume_base}').splitlines()
assert commits
previous = scope_base
for commit in commits:
    assert output('git', 'show', '-s', '--format=%P', commit).split() == [previous]
    commit_paths = set(output('git', 'diff-tree', '--no-commit-id', '--name-only', '-r', commit).splitlines())
    assert commit_paths and commit_paths <= production | tests | root | reviewed_docs, sorted(
        commit_paths - (production | tests | root | reviewed_docs)
    )
    previous = commit
assert previous == source_resume_base
assert output('git', 'show', '-s', '--format=%P', final_source).split() == [source_resume_base]
assert output('git', 'show', '-s', '--format=%s', final_source) == 'fix(stage-d): close Task12P final review findings'
final_paths = set(output('git', 'diff-tree', '--no-commit-id', '--name-only', '-r', final_source).splitlines())
assert final_paths and final_paths <= production | tests | root, sorted(final_paths - (production | tests | root))
for prefix in protected_prefixes:
    subprocess.run(['git', 'diff', '--quiet', source_resume_base, final_source, '--', prefix], check=True)
print('Task12P dual-base exact scope PASS')
PY
```

The historical Task5 start check established `HEAD == TASK12P_SCOPE_BASE_COMMIT` before the original source wave. After
this docs fix is committed and independently reviewed, its exact commit/tree are supplied as the fixed
`TASK12P_SOURCE_RESUME_BASE_*` pair; the oracle audits every intervening
commit from the historical scope base as a contiguous single-parent, nonempty subset of exact8/10/root3/four reviewed
protocol docs,
then requires the final source fix to be the sole child of `source_resume_base` and limited to exact8/10/root3. Run the
full oracle after that final commit; no exception environment variable or unreviewed side branch is accepted.

Expected: cumulative runtime/tests/root3 and the exact four reviewed parent/successor protocol docs are exact; protected
paths are byte-identical from the reviewed source-resume base. Any new path requires a stopped candidate and a reviewed plan
amendment.

- [ ] **Step 5: Update root state and run workflow gates**

Using `apply_patch`, set Task12P implementation to complete/review-pending, keep Task12–15 and all external actions
blocked/zero, and record eight retrospective regression-kills, current named GREENs, unresolved provenance debt and
the exact pre-refreeze `871` / `1F+1E` / `skipped=2` sentinel-parser result in the ignored report. Run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 starter-pack/project/.agents/scripts/validate-traceability.py --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 starter-pack/project/.agents/scripts/validate-review-authorization.py --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 starter-pack/project/.agents/scripts/validate-reviewer-assessment.py --root . --strict-trigger --format json
PYTHONDONTWRITEBYTECODE=1 python3 starter-pack/project/.agents/scripts/validate-active-task-migration.py --root . --require-existing-artifacts --format json
PYTHONDONTWRITEBYTECODE=1 bash starter-pack/scripts/verify-workflow-self-check.sh --root-state
PYTHONDONTWRITEBYTECODE=1 bash starter-pack/scripts/verify-workflow-self-check.sh --all
```

Expected: all commands exit 0, traceability remains `17/17/17`, root files remain below 36KB, and the final wrapper ends
with `Workflow source self-check passed`.

- [ ] **Step 6: Commit and stop for implementation review**

Stage only actually changed paths within the exact 8 production, 10 tests and root3 allowlist; do not manufacture
no-op changes to untouched ceiling paths. Commit:

```bash
git commit -m "fix(stage-d): close Task12P final review findings"
```

Postcommit verify exact subject, the dual-base scope oracle, tracked clean worktree, and protected-zero. Record
commit/tree/report SHA-256, then mandatory stop. A new no-context implementation review must return Spec/Quality PASS
and Critical/High/Medium `0/0/0` with the disclosed pre-refreeze sentinel exception before Task8.8 refreeze; Task8.8,
Task9/10 and Task11 must then each rebuild/review before the required unfiltered all-green gate or any external action.

---

### Task 6: Final-Review Provenance Interface Fix Wave

This task is the one concentrated source/test fix wave governed by the ignored
`task-5-final-review-fix-brief.md`. The final current-source review of `ff379c37904f7013bf7b6eafdc38147fcece42e7`
remains Spec/Quality FAIL with C/H/M `4/2/0`; initial amendment `d0d0b4f` failed `1/1/0` and fix1 `ed8169c` failed
`0/1/1`; fix2 `849db2c` then passed `0/0/0`. Egress scope fix1 `f1c47ae` passed `0/0/0` and the remedial full restored
the exact two-sentinel envelope. Source remains paused until the fixed-target source-resume ancestry oracle review is
fresh Spec/Plan/Quality PASS `0/0/0`. Task8.8 and every external action remain blocked.

**Files:**

- Modify within the existing ceiling only:
  `tools/ghb_phase1b/authority_deployment.py`, `tools/ghb_phase1b/completion_authority_service.py`,
  `tools/ghb_phase1b/generation_termination.py` and, only where the other five final-review findings require them, the
  remaining already-listed 8 production paths.
- Strengthen only existing methods in the exact 10 listed test modules. The tenth is existing
  `test_egress_guard.py`, where only `test_host_guard_enforces_total_bytes_across_connections` may stabilize the audited
  race; it authorizes no production change or new test method. For the three provenance interfaces, use
  `Task12InitialReleaseTests.test_packet_root_git_artifact_and_schema_matrix_fail_before_authority`,
  `Task12InitialReleaseTests.test_fixed_root_provider_and_external_client_responses_are_closed`,
  `CompletionAuthorityLedgerTests.test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks`,
  and `CompletionAuthorityLedgerTests.test_default_authority_loads_key_uid_and_gid_pins`.
- Do not add a test module or `test_*` method; discovery remains exactly `871` until the separately reviewed refreeze.

**Exact source-to-target helper contract:**

- In `authority_deployment.py`, replace partial `_git_commit_tree_oid` / `_git_blob_bytes` admission with:
  `_git_commit(*, commit_oid: str) -> tuple[str, tuple[str, ...]]`,
  `_git_blob_at_tree(*, tree_oid: str, path: str, required_mode: str | None = None) -> bytes`, and
  `_git_tree_blobs(*, tree_oid: str, root: str) -> tuple[tuple[bytes, str, bytes], ...]`.
  `_git_commit` returns exactly `(tree_oid, parent_oids)`; every tree tuple is `(UTF8_path_bytes, mode, raw_payload)`.
  These helpers use only the local object database with replacement/lazy-fetch/config influence disabled, parse
  NUL-delimited object metadata, validate exact object type/mode/path, and never read the worktree.
- Add `_validate_task10_evidence(*, pushed_tree_oid: str) -> dict[str, object]` and
  `_validate_task11_review(*, task11_review_commit_oid: str, task11_review_tree_oid: str,
  pushed_commit_oid: str, pushed_tree_oid: str, task10: Mapping[str, object]) -> dict[str, object]`.
  Task10 reads only its three literal pushed-tree paths. Task11 reads its one literal record only from the review tree;
  it resolves both packet pairs, requires the review commit's sole parent to be the pushed commit, and requires the raw
  parent-to-review diff to be exactly that record with status `M`. The path must be a `100644` regular blob in both
  trees; raw bytes, blob OID and canonical digest must differ. Reject `A/D/R/C`, type/mode change, unchanged bytes and
  every extra path. Validate only the fresh child record; the historical parent record is never admission authority.
  They enforce the exact closed schemas/raw
  canonical bytes/top-level digests and all actual ancestry/cross-record relations, returning only validated values
  needed downstream. Task10 clean checkout is exact detached/status-clean true and local-branch/remote counts zero;
  Task11 requires `push_performed=true`, requires its remote/local record tips to equal the pushed pair, binds only its
  actual freeze/evidence/pushed fields, and does not invent Task8.8/selector/post-switch fields. The review pair is
  evidence-only, never a source/runtime identity; optional later root3 bookkeeping is not provenance. They do not treat
  `allowed_object_manifest_digest` as a separately recomputed admission leaf.
- Add `_task12_source_digest_from_tree(*, pushed_tree_oid: str) -> str` implementing the exact segment exclusion,
  mode/type/path ordering and `path\0blob-sha256\0` algorithm in design section 3.3.2, and
  `_task12_runtime_digest_from_tree(*, pushed_tree_oid: str, task10: Mapping[str, object]) -> str` rebuilding the literal
  11-owner closure from `100644` blobs and validating the exact eight-field Task9 artifact and Task8.8/selector/file
  relations.
- Add `_load_task12_host_binding() -> tuple[bytes, dict[str, object]]`,
  `_validate_task12_host_binding(*, canonical_bytes: bytes) -> dict[str, object]`, and
  `_rebuild_task12_host_binding(*, repository_fd: int, fixed_root_fd: int, socket_path: Path,
  pins: Mapping[str, object]) -> dict[str, object]`. Production loads only the fixed 16 KiB host-binding path; the private
  `_TestCompletionAuthority` carries canonical in-memory bytes. The rebuilt exact 21-field record uses held-fd kernel
  facts plus stable socket path/mode/owner/group and peer pins; it contains no socket device/inode and must be byte/digest/
  cross-field equal to the pin and packet before any Authority call. Add
  `_validate_authority_socket_for_request(*, socket_path: Path, pins: Mapping[str, object]) -> dict[str, int]`; every
  request freshly verifies type/path/mode/owner/group, returns device/inode only as runtime evidence, rechecks that same
  identity for within-request replacement and then validates the connected peer with real `SO_PEERCRED`.
- In `generation_termination.py`, add fixed `_DEFAULT_AUTHORITY_TASK12_PACKET_DIGEST` and exact
  `_read_approved_task12_packet_digest() -> str`. `get_completion_authority()` reads it independently and constructs
  `ExternalCompletionAuthority(..., approved_task12_packet_digest=...)`; every `_request` revalidates socket metadata and
  `SO_PEERCRED`, and e4 requests reject a different core digest before sending. No `.strip()` or packet fallback exists.
- In `completion_authority_service.py`, add the same fixed pin path and
  `_read_approved_task12_packet_digest() -> str`. `_service_main()` reads it without a caller/CLI option and constructs
  `CompletionAuthorityLedger(..., approved_task12_packet_digest=...)`. The ledger validates/stores the exact digest on
  construction/restart and rejects absent/different e4 `task12_packet_digest` before current, prepare, commit,
  reservation or append can mutate state. `_TestCompletionAuthority` must receive the approved digest explicitly via
  its existing private capability construction; there is no public or implicit default.

- [ ] **Step 1: Strengthen existing tests before production edits**

Within the existing four named methods, build one complete valid baseline from raw temporary Git objects: seed the
pushed tree with a stale historical canonical Task11 record, then create its sole child by replacing exactly that path
with the fresh canonical record and raw status `M`. Also include exact Task9/10 blobs, canonical host-binding bytes/
kernel facts and one explicit private approved packet digest.
Then add subtests that mutate exactly one leaf for:

1. each Task10/Task11 unknown/missing/extra/type/canonical/digest/verdict/action/identity/ancestry/cross-record relation,
   including review tree, sole parent, exact-one status-`M` path, `A/D/extra/unchanged`, mode/type, accidental parent-
   record admission and remote/local record-tip mutations;
2. source tree path encoding, exact-segment exclusion, duplicate/illegal path, mode/type, blob payload and empty closure;
3. Task9 eight-field schema, literal owner order, owner mode/size/hash, four file relations, Task8.8/selector relations,
   rebuilt closure and Task10/packet runtime-digest equality;
4. exact 21-field host pin path/owner/group/mode/link/BOM/LF/size/schema/type/self-digest and every stable
   path/UID/GID/mode/kernel cross-equality, including missing/extra/type cases, repository/fixed-root replacement, an
   ordinary service restart with unchanged stable pins, and within-request socket replacement/device/inode drift;
5. missing/different service/client packet pins, restart retention, and e4 current/prepare/commit/reservation/append attempts whose
   core digest differs from the service-side pin.

Every rejection asserts the exact admission phase/message and real private fake counters: Authority current/prepare/
commit/reservation/append, socket, subprocess, provider, model, Adapter and downstream all remain zero. Each mutation
starts from the successful complete baseline; no unused `_Effects` object or unrelated lock rejection counts.

- [ ] **Step 2: Run the exact named RED gate**

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_packet_root_git_artifact_and_schema_matrix_fail_before_authority \
  tools.ghb_phase1b.tests.test_task12_initial_release.Task12InitialReleaseTests.test_fixed_root_provider_and_external_client_responses_are_closed \
  tools.ghb_phase1b.tests.test_completion_authority_service.CompletionAuthorityLedgerTests.test_dual_prepare_commit_persists_full_candidate_and_rejects_cross_transaction_forks \
  tools.ghb_phase1b.tests.test_completion_authority_service.CompletionAuthorityLedgerTests.test_default_authority_loads_key_uid_and_gid_pins
```

Expected before any production edit: nonzero behavior failures showing that the current implementation accepts at least
one incomplete evidence/source/runtime/host/pin case or lacks the fixed service/client pin. Import, fixture, syntax,
unrelated missing-lock and already-GREEN failures are invalid. Record clean parent/tree, test-only path list and binary
diff SHA-256, exact command/exit/failure fingerprints, and zero-effect counters in the ignored final-fix report. Do not
edit production until every interface has one valid named RED.

- [ ] **Step 3: Implement one ordered admission pipeline**

Implement the helpers above and make `_validate_task12_release_inputs` the sole coordinator in this exact order:

1. retain the safely opened repository/fixed-root descriptors and validate the canonical packet/sidecar;
2. load and validate fixed host-binding bytes plus the independently configured client approved-packet digest;
3. resolve every named commit/tree; require the review commit's sole parent and exact-one status-`M` record replacement
   from the pushed commit, with distinct parent/child blob bytes/OIDs/digests; reject parent-record admission and any
   optional bookkeeping commit as provenance;
4. read/validate Task9/10 only from `pushed_tree_oid`, Task11 only from `task11_review_tree_oid`, and close all evidence
   cross-relations including pushed record tips;
5. independently rebuild `source_digest` and the 11-owner `runtime_digest` from raw objects;
6. rebuild `AuthorityDeploymentContract` from real fixed pins and reconstruct the 21-field host record from held-fd and
   stable socket facts; keep fresh socket device/inode only as per-request runtime evidence;
7. compare every packet digest/path/UID/GID/tree/evidence/host/contract field, re-`fstat` repository/fixed-root, then and
   only then obtain the concrete Authority;
8. before every request recheck socket metadata/peer credentials and fixed-root identity; the service independently
   checks its approved packet pin before any head mutation or append.

The first mismatch raises the closed module error and preserves all Authority/downstream counts at zero. No packet,
caller, worktree or `getattr(..., packet_digest)` fallback may satisfy an independent leaf.

- [ ] **Step 4: Run named GREEN and exact affected modules**

Run the Step 2 command unchanged; expected exit `0`. Then run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tools.ghb_phase1b.tests.test_task12_initial_release \
  tools.ghb_phase1b.tests.test_completion_authority_service \
  tools.ghb_phase1b.tests.test_authority_deployment \
  tools.ghb_phase1b.tests.test_generation_termination
```

Expected: all affected tests pass with no real socket/service/process/provider/model action. Complete the other five
final-review findings in the same test-first wave, then run only the verification envelope fixed by the ignored final
fix brief plus the reviewed egress scope amendment. Do not add methods or expand the exact 8/10 ceiling.

- [ ] **Step 5: Close locally and stop**

Update root3 to final source fix complete/review-pending, keep mode `plan-only`, write authorization `none`, Task8.8 and
external actions blocked/0. Commit the whole concentrated source/test fix with exact subject from the final-fix brief,
record identities/hashes, and stop for one fresh current-source review. This amendment itself authorizes none of those
implementation steps until its own fresh docs review is PASS `0/0/0`.

## Task12P Workspace Ledger

| entry | source | status | authority | next action |
|---|---|---|---|---|
| Task4 final completion | `97a723723c1f8ca9686ce97037794438562d52c0` / `1292cd50b5b47f3e9e286715664b2750deefca91` | fresh Spec/Quality PASS; C/H/M `0/0/0` | Task4 complete-reviewed; external actions remain blocked/0 | docs-only Task5 scope repair |
| Task5 scope repair candidate | current docs-only repair; identity intentionally supplied after review as `TASK12P_SCOPE_BASE_COMMIT/TREE` | review-pending | read-only; does not authorize Task5 execution | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task5 scope repair fix round1 | explicit scope-base-to-final ancestry and contiguous-parent exception chain | review-pending | read-only; does not authorize Task5 execution | fresh no-context review required |
| Task5 P01–P08 provenance disposition | contemporaneous chronology `unproven / unrecoverable / deferred-to-next-phase provenance debt`; closed retrospective regression-kill substitute | review-pending | read-only; does not authorize Task5 execution | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task5 provenance disposition fix round1 | `git archive HEAD` isolated current named GREEN → regression-kill → restored GREEN and exact fingerprints | review-pending | read-only; does not authorize Task5 execution | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task5 pre-refreeze full-gate repair | `871`, exit `1`, exactly one ERROR plus one FAIL freeze sentinel, `skipped=2`; post-refreeze requires unfiltered exit `0` | review-pending | read-only; no refreeze or external action | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task5 pre-refreeze full-gate fix round2 | retained ignored raw log with printed path/SHA; real unittest headers; parser failure short-circuits security and compile | review-pending | read-only; no refreeze or external action | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task5 pre-refreeze parser fix round1 | count and terminal summary lines are exact singletons; duplicate or contradictory `Ran`/`OK`/`FAILED` lines reject | review-pending | read-only; no refreeze or external action | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task5 pre-refreeze parser fix round2 | empirical raw discovery headers bind to short `test_task9_freeze...` discovery IDs; high-level test FQNs remain distinct | review-pending | read-only; no refreeze or external action | fresh no-context Spec/Plan PASS and C/H/M `0/0/0` required |
| Task12P final current-source review | `ff379c3` / `4d813c5`; fixed package `sha256:2b7f2143...a5df8d` | Spec/Quality FAIL; C/H/M `4/2/0` | non-authorizing; source fix/Task8.8/external blocked | exact provenance-interface amendment |
| Task12P final-fix scope amendment | fix2 `849db2c` PASS `0/0/0`; retained full `sha256:ed5c…62b6e`, third ERROR `B/0-0-1` | complete/review-pending | `plan-only`; write none; existing source diff read-only; Task8.8/external blocked/0 | fresh docs `0/0/0`, then one egress-method stabilization and one remedial full rerun |
| Task12P egress scope fix1 | `f1c47ae` fresh Spec/Plan/Quality PASS `0/0/0`; remedial full `sha256:79d41e…31b6e` exact 871/1F+1E/skip2 | gate-complete | one existing egress method only; production unchanged; source commit/Task8.8/external blocked | review source-resume ancestry oracle, then close final source commit |
| Task12P source-resume oracle fix | reviewed post-fix commit/tree parameter plus linear `5617a5d..SOURCE_RESUME_BASE` cumulative audit | review-pending | docs-only; existing source diff read-only | fresh no-context Spec/Plan PASS `0/0/0` required |

## Final Self-Review Checklist

- [ ] Every design section 3–7 requirement maps to Tasks 1–4 and a named test.
- [ ] Packet has exact 27 fields; v2/core/business/candidate/journal/result/verification counts are
  `46/19/30/49/15/17/18`; Authority prepare/prepared/commit counts are `19/20/22`.
- [ ] All nine transition rows are tested, including initial release plus eight continuation operations.
- [ ] Marker link, directory fsync, consumed and Authority commit are four distinct ordered states.
- [ ] Eight P01–P08 retrospective regression-kill records include Git parent/production/current blobs, isolated reversible
  mutation patch SHA, named-test nonzero classification, and restored-clean proof; they are not called original RED or TDD chronology.
- [ ] The original P01–P08 contemporaneous test-only hash/chronology remains explicitly recorded as unresolved,
  unrecoverable deferred-to-next-phase provenance debt; no report claims it was recovered or passed.
- [ ] Changed paths stay within exact 8 production and 10 test ceiling; egress scope changes only its named existing method.
- [ ] Every action names exact files, interfaces, commands, failure evidence and expected result; no unresolved marker remains.
- [ ] Function names, signatures, record types and field counts agree with design commit `8322174`.
- [ ] Pre-refreeze discovery at the reviewed Task12P source had exactly `871` tests, exit `1`, the two named freeze
  sentinels and `skipped=2`; it proved only all non-freeze-sentinel behavior green. Follow the authoritative reviewed
  pre-switch chain—restoration→Task8.8 scope/refreeze→Task9 scope/rebuild→Task10→Task11—then require fresh unfiltered
  discovery exact `871`, `skipped=2`, exit `0`, with both named tests PASS and no sentinel exception.
- [ ] Task12–15, packet install, push, host, Authority, socket, provider/model and live actions remain blocked/zero.
