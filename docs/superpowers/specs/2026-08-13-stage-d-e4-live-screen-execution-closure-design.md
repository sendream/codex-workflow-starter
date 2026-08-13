# Stage-D e4 Live Screen Execution Closure Design

**Status:** architecture approved in chat / written design review-pending

**Mode:** `design-only` / executable-byte write authorization `none`

**Parent design:**
`docs/superpowers/specs/2026-08-13-stage-d-e4-convergence-continuation-design.md`

**Decision:** approved option A. Insert one local-only Screen execution-closure milestone, `CS`, before C1 and before
the replacement Task8.8 baseline is built.

## 1. Conclusion

The current e4 source is not ready for a real Screen run even after the planned selector switch. Its only real V3
egress path is `run_e4_transport_canary_v3`, which is sealed to `authorization_phase="canary"` and ordinal 1. The
current coordinator Screen path is historical e3 and accepts caller-provided projection and evaluation factories.
The dormant e4 candidate is intentionally execution-locked. None is a non-injectable production Screen runner.

Option A closes that architectural gap locally before any new freeze, push, host release, Completion Authority call
or model call. It adds one real but still externally blocked e4 Screen candidate entrypoint. The entrypoint consumes
one already-reserved Screen attempt, derives all trial identity from frozen source plus the sealed ledger/evidence
state, invokes the existing V3 adapter path once, evaluates the result through the fixed G10 Host/Oracle wiring,
persists a closed result and commits the same attempt.

No caller may supply phase, ordinal, slot, call index, digest, prompt, projection function, evaluation function,
decision rule or receipt parser. The existing Authority state machine, H0→H1→H2 permit protocol, attempt/call caps,
replacement policy and Canary runner remain behaviorally unchanged.

This design is docs-only. It does not authorize implementation, Task8.8, Task9, push, host installation, a real
Authority or socket, provider/API/model calls, Canary, Screen, Formal, sudo or deletion.

## 2. Why this amendment is required

The parent convergence design assumed no Screen behavior needed redesign. Fresh interface inspection disproved that
assumption:

1. `tools/ghb_phase1b/adapter.py::_run_e4_authorized` accepts only a sealed Canary permit, loads only the Canary
   ledger, selects attempt ordinal 1 and requires `call_index == 1`.
2. `tools/ghb_phase1b/transport_canary.py::run_e4_transport_canary_v3` constructs only the Canary request and report.
3. `tools/ghb_phase1b/coordinator.py::run_authorized_screen` delegates to the historical e3 schedule runner and takes
   caller-provided `projection_factory` and `evaluation_factory` callables.
4. `run_e4_downstream_candidate_v3` proves locked packet/ledger behavior but never invokes the adapter.
5. `tools/ghb_phase1b/g10_wiring.py` already contains the correct label-free projection and independent Host/Oracle
   evaluation, but exposes them as factories that the historical coordinator expects a caller to inject.

Therefore a C11 operator packet cannot name a reviewed real e4 Screen callable today. Deferring this discovery to
C11 would invalidate the freeze and all publication evidence built before it. The runner must exist and be reviewed
before C1 establishes the replacement Task8.8 baseline.

## 3. Scope and non-goals

### 3.1 In scope

- One e4 Screen candidate entrypoint with an exact keyword-only signature.
- Phase-neutral internal V3 adapter validation for the existing Canary and new Screen paths.
- Fixed source-bound G10 projection and evaluation functions that return values, not caller-injectable factories.
- One-attempt Screen report/receipt persistence and exact execution-ledger commit semantics.
- Local TDD using only temporary roots, a test Completion Authority and a fake adapter result.
- Independent source/behavior review `0/0/0` before C1.
- Rebuilding the Task8.8 baseline only after the reviewed CS implementation pair exists.

### 3.2 Out of scope

- No change to H0→H1→H2, permit issue/verify/seal, first reservation or history-proof schemas.
- No change to 40 scheduled Screen slots, at most 40 counted Screen calls, at most 41 counted Generation calls, at
  most two attempts per slot or the sole pre-Popen replacement rule.
- No adaptive retry, dynamic task/arm selection, caller-selected evaluator, caller-selected prompt or mutable policy.
- No new provider route, argv, credential source, host path or effect-producing CLI.
- No new protocol owner. The exact eleven-owner Task8.8 partition remains intact.
- No Task9 artifact rebuild or public e3→e4 selector switch in CS.
- No actual Screen execution during CS; fake results are the only positive-path input.

## 4. Ordering and authority

The revised dependency chain is:

```text
C0 written design review
  -> C0 Fix1 implementation-plan rewrite and R1 0/0/0
  -> CS local-only TDD implementation
  -> CS independent source/behavior review 0/0/0
  -> C1 Task8.8 raw hardening and replacement baseline
  -> C2 ... C11 unchanged in order
```

The current uncommitted C0 Fix1 plan draft is not authority and must be rewritten after this written design is
approved. C1 must name the reviewed CS commit/tree as its raw source. It may not use `cfd9ada`, `80369f2`, the
rejected `618b8c5`, an ignored patch or an old Task8.8 artifact as the new baseline.

The CS review is a new bounded milestone with R0 plus at most R1/R2 under the parent convergence budget. A failed R2
must narrow or block; it cannot silently reopen C1 or external work.

## 5. Production ownership

CS reuses existing owner files rather than adding a twelfth protocol owner:

| file | responsibility after CS |
|---|---|
| `tools/ghb_phase1b/adapter.py` | validate and execute one sealed e4 V3 attempt for either exact phase `canary` or `screen`; phase and ordinal come from the sealed permit/binding/ledger |
| `tools/ghb_phase1b/transport_canary.py` | retain Canary entrypoint and provide phase-neutral internal V3 packet/root/egress helpers; Canary output remains byte/schema compatible |
| `tools/ghb_phase1b/coordinator.py` | own the real Screen candidate entrypoint, derive one frozen slot, construct the request, invoke the adapter, evaluate, persist and terminalize the attempt |
| `tools/ghb_phase1b/g10_wiring.py` | expose fixed source-bound projection/evaluation functions used internally by the Screen entrypoint; historical factories remain compatibility-only |

`adapter.py`, `coordinator.py` and `transport_canary.py` are already members of the exact eleven-owner protocol
closure. Their final CS bytes are captured by the later Task8.8 baseline. `g10_wiring.py` is not a protocol owner; its
bytes are protected by the final Stage-D source digest and may not change after CS without a new local successor.

The public live Screen selector remains historical/locked during CS. Task9 later changes the reviewed public selector
to the CS candidate in the same final selector switch that changes the other e4 public identities.

## 6. Exact candidate interface

The plan must implement and freeze this callable identity and signature in `coordinator.py`:

```python
def run_e4_screen_attempt_candidate_v1(
    *,
    adapter: CommandAdapter,
    phase_permit: E4PhasePermit,
    authorization_packet: Mapping[str, object],
    validation_context: Mapping[str, object],
    verification_time_utc: str,
    lock_root: Path,
    ledger_root: Path,
    evidence_root: TrialEvidenceRoot,
    source_root: Path,
) -> E4ScreenAttemptResult:
    ...
```

`E4ScreenAttemptResult` is a frozen exact-type result containing only persisted identities and terminal facts. At
minimum it binds generation, authorization id/phase, manifest, source commit and Stage-D source digest, schedule and
decision-contract digests, slot id, task, arm, repeat, evidence call index, ledger attempt ordinal, replacement
ordinal if any, prompt digest, V3 egress receipt digest if an invocation started, pre/post ledger digests, evaluation
judgment, eligibility, report/receipt digests and paths, and typed failure facts.

The signature intentionally has no `authorization_phase`, `slot_id`, `task_id`, `arm`, `repeat`, `call_index`,
`attempt_ordinal`, `schedule_digest`, `decision_contract`, `prompt`, `projection_factory`, `evaluation_factory`,
`parser`, `verifier`, `receipt_digest` or arbitrary callback argument.

The function is a candidate, not a current live selector. Possessing its Python identity is not execution authority;
a valid Screen permit, open ledger, reservation, safe evidence root and fixed route are still mandatory.

The same module also owns a non-executing postcommit evidence recovery callable:

```python
def recover_e4_screen_attempt_evidence_v1(
    *,
    ledger_root: Path,
    evidence_root: TrialEvidenceRoot,
    source_root: Path,
) -> E4ScreenAttemptResult:
    ...
```

It never accepts an adapter or permit and can never start/commit an invocation. It reseals the evidence root, requires
one matching terminal Screen ledger attempt, revalidates the immutable core and source/schedule bindings, then
reconstructs only missing final report/receipt bytes or accepts byte-identical existing files. An uncommitted attempt
must first be resolved by the existing worker-lease orphan recovery; this function does not replace that protocol.

`g10_wiring.py` adds two fixed value-returning seams used only inside the candidate/recovery implementation:

```python
def project_e4_screen_trial_from_source(
    *, source_root: Path, source_commit: str, task_id: str, arm: str
) -> CandidateTrialProjection:
    ...

def evaluate_e4_screen_trial_from_source(
    *,
    source_root: Path,
    source_commit: str,
    task_id: str,
    arm: str,
    request: AgentRequest,
    result: AgentRun,
    trial_root: Path,
) -> TrialEvaluation:
    ...
```

They derive the benchmark root internally, recheck the source binding on every call and never return a factory.
`source_commit`, `task_id` and `arm` are derived by the Screen runner before these helpers are called; none appears in
the live candidate signature as an independent caller choice.

## 7. Fixed input derivation

The entrypoint derives every mutable-looking input as follows:

1. Canonically snapshot exact built-in JSON from `authorization_packet` and `validation_context`; reject subclasses,
   duplicate/extra structure, floats where forbidden and caller objects with callbacks.
2. Validate one exact e4 sealed permit whose signed body says `authorization_phase="screen"`; bind its digest to the
   packet, manifest, route, Screen schedule, ledger header and current authorization scope.
3. Require absolute safe `lock_root`, `ledger_root`, `evidence_root` and `source_root`; reject symlinks, identity drift,
   split lock/ledger roots and a source tree that differs from its bound commit.
4. Load exactly the Screen ledger. Locate exactly one currently reserved attempt whose evidence-root digest equals
   the resealed evidence root, whose permit and schedule equal the sealed body, and whose invocation has not started.
5. Derive `attempt_ordinal`, `replacement_of` and `slot_id` from that attempt. Derive evidence `call_index` from the
   allocation journal and require it equals the attempt ordinal. The model-call cap remains ledger-derived; evidence
   allocation count never substitutes for counted calls.
6. Load the Task9 Screen schedule only from the fixed tracked path
   `docs/superpowers/evidence/stage-d-e4-task9-screen-schedule-freeze.json`, parse canonical bytes, validate its 40
   slots and require its digest and ordered slot ids equal the permit, packet, header and ledger. Select the sole slot
   matching the reserved `slot_id`.
7. Derive the request trial identity exactly as
   `screen-{attempt_ordinal:02d}-{task_id}-{arm}` and require the evidence journal's trial-id digest to match it.
8. Derive the benchmark root only as
   `source_root / "experiments" / "generic-harness-benchmark"`. No alternate benchmark root is accepted.
9. Build the label-free prompt from that bound root using the frozen task/arm projection and require the resulting
   task, arm, ordered four public cases and payload digest to match the selected schedule/decision contract.
10. Build the fixed Host/Oracle evaluator internally from the same bound root. The caller never chooses an evaluator
    or decision rule.

Any mismatch before the runner proves ownership of the exact reservation fails without adapter invocation or an
unrelated ledger mutation. Once exact reservation ownership is proven, all later terminal paths must either commit
that attempt or leave recoverable orphan evidence governed by the existing worker-lease recovery protocol.

## 8. Adapter generalization

`CommandAdapter._run_e4_authorized` becomes phase-neutral but not phase-selectable by its caller:

- Read phase from the exact sealed permit body; allow only `canary` or `screen`.
- Require the V3 attempt binding phase to equal the permit phase.
- Load that phase's ledger and select `binding.ledger_attempt_ordinal`; never assume the first list element.
- Require the selected attempt to be reserved, bound to the same evidence root, permit, schedule and reserved-ledger
  digest.
- Require the resealed evidence root call index, trial-id digest and request workspace to match the V3 binding.
- Let the execution ledger, not a caller count, enforce Canary/Screen/Generation caps when invocation starts.
- Preserve exact Canary behavior: Canary remains phase `canary`, ordinal 1 and call index 1.

Negative controls must prove that a forged phase, ordinal, call index, source, schedule, evidence root, ledger digest,
route digest or permit cannot reach `_run_core`, `mark_invocation_started` or `Popen`.

## 9. One-attempt execution and evaluation

After all bindings pass, the Screen candidate performs one attempt only:

1. Create exactly one private `workspace` under the sealed evidence root using descriptor-relative, no-follow
   operations.
2. Build `EgressAttemptBindingV3` from the sealed packet, permit, route, selected ledger attempt and evidence journal.
3. Construct one `AgentRequest` from the fixed prompt, fixed timeout/environment policy and derived trial identity.
4. Call `_run_e4_authorized` once. No loop or retry exists inside the runner.
5. If invocation started, require and independently validate the V3 guard receipt against the exact binding and fixed
   egress policy. If invocation did not start, require no positive receipt and build a closed pre-Popen proof.
6. Run the fixed G10 evaluator only against the selected trial, request, `AgentRun` and same evidence root. Candidate
   output never supplies its own status, case labels, oracle inputs or pass/fail decision.
7. Persist bounded raw stdout/stderr plus a head-free `screen-attempt-core-receipt-v1.json` through
   descriptor-relative no-replace writes. The core binds all request, run, egress and evaluation facts known before
   commit, but contains no future ledger head or final report digest. Reread and validate its exact bytes.
8. Commit the same ledger attempt exactly once, using the core-receipt bytes digest as the attempt receipt binding.
9. Build the final Screen report from the immutable core plus the committed ledger state, then persist the report and
   compact final receipt through the same no-replace/reread/validate path.

The ledger `outcome="success"` means the invocation/egress transaction completed; it does not imply the benchmark
episode passed. The Screen report separately records `pass`, `fail` or `inconclusive` plus eligibility. A started
provider/infrastructure failure is terminal. Only an existing ledger-proven pre-Popen infrastructure failure may be
replaced, once, by the separate reservation API. The runner itself never allocates a replacement.

## 10. Closed artifacts

CS introduces versioned validators and closed artifacts for one attempt:

- `candidate-stdout.bin` and `candidate-stderr.bin` preserve the bounded raw process result when an invocation starts.
- `screen-attempt-core-receipt-v1.json` is the precommit, head-free receipt whose raw digest is bound by the ledger.
- `screen-attempt-report-v1.json` contains the full source/permit/schedule/slot/request/run/evaluation/ledger binding.
- `screen-attempt-receipt-v1.json` contains the compact report digest, raw report-bytes digest, ledger after-digest,
  core-receipt digest, egress receipt digest or null pre-Popen proof, terminal judgment and typed failure facts.

Both records are written only below the sealed per-attempt evidence root. CS does not create tracked Task9 artifacts
or write `docs/evidence`. C11 later aggregates exactly 40 terminal selected-slot reports into the Screen result and
may close the phase only when every required slot has one accepted terminal result, counted-call caps remain valid
and the independent Screen review passes.

The implementation plan must freeze exact field sets, order-independent canonical serialization, validators,
duplicate-key rejection, raw byte reread and negative controls before implementation begins.

## 11. Failure and recovery semantics

| point | required behavior |
|---|---|
| before exact reservation ownership | reject; adapter, invocation counter and unrelated ledger bytes unchanged |
| after ownership, before invocation start | persist typed pre-Popen proof and commit `validation_failure` or `infrastructure_failure` when safe; otherwise existing orphan recovery owns resolution |
| after invocation start, before V3 receipt | counted call remains consumed; terminal infrastructure/provider failure; never replace |
| V3 receipt invalid or missing | counted call remains consumed; terminal validation/infrastructure failure |
| fixed evaluation fails or is inconclusive | execution receipt remains truthful; Screen judgment fail/inconclusive; never infer pass from exit 0 |
| core persisted, ledger not committed | existing orphan recovery may conservatively classify the attempt; it never reuses the positive result or invokes the model again |
| ledger committed, final report/receipt absent | recovery deterministically rebuilds them from the immutable core/raw artifacts and committed ledger; it cannot invoke the model again |
| process death with reserved or started attempt | existing worker-lease orphan recovery classifies and commits once; no implicit rerun |

CS must not redesign the recovery protocol. If implementation shows the existing schema cannot represent one of
these states, stop at design/plan amendment rather than widening the code ad hoc.

## 12. TDD and local-effect boundary

The future implementation plan must create a mechanical tests-only RED before changing production bytes. Its exact
FQNs and envelope are derived and frozen during plan preflight, not guessed in this design. The RED must independently
witness:

- missing candidate interface and Screen adapter support;
- rejection of caller callbacks and all forged bindings listed in section 8;
- fixed source-root projection and fixed evaluator selection;
- successful fake one-attempt persistence/ledger commit;
- candidate fail, evaluator inconclusive, pre-Popen failure and started failure classifications;
- Canary behavior unchanged;
- no internal retry and caps/replacement ownership unchanged.

GREEN must run the identical named set, then affected modules, security modules, a freshly enumerated exact FQN
inventory frozen by C0 plan preflight and a parsed full sentinel. The historical 267-method inventory may be used as
an input to enumeration but not as an expected count after CS adds tests. Existing expected stale Task9 bindings may
be allowlisted only by exact FQN and exact terminal envelope; class-prefix or nonzero-exit checks are forbidden.

All CS commands run locally with fake Authority/adapter results and temporary roots. Effect instrumentation must
prove zero network connect, real Completion Authority/socket access, provider/API/model call, Canary call, Screen
call, push, host/Home write, sudo and deletion. A mocked adapter method is not counted as a Screen call; any real
`Popen` or socket attempt is a blocking failure.

## 13. Acceptance packet and review

Before CS review, freeze one immutable packet containing:

- reviewed parent design/plan commit and tree;
- exact CS production and existing-test path set;
- tests-only RED patch, raw RED log, exit and parsed witness JSON;
- production diff, identical GREEN and affected/security/inventory/sentinel raw logs plus parser outputs;
- exact callable signatures and public-selector state before/after CS;
- phase/ordinal/source/evidence/callback negative-control matrix;
- side-effect counters and changed-path/protected-path report;
- eleven-owner raw closure record showing how the later Task8.8 baseline will consume CS;
- canonical artifact field manifests and raw reread results;
- commit/tree/parent/subject and clean tracked/index evidence.

Independent review must assess the approved design, the implementation quality and the actual raw evidence. Only
Critical/High/Medium `0/0/0` closes CS. A review finding cannot be answered by rerunning unchanged heavy commands;
the prior raw packet is reused when code, test oracle, parser and environment contract are byte-identical.

## 14. Downstream amendments

After the written design is approved:

1. Rewrite the C0 implementation plan so all R0 findings and CS steps have exact commands, parsers, files, interfaces,
   failure branches and commit scopes.
2. C0 R1 reviews the entire combined design/plan, not the current prose draft.
3. Implement and review CS locally.
4. Rebuild C1's Task8.8 baseline from the reviewed CS commit/tree. The baseline captures final CS bytes of all eleven
   protocol owners before Task9 changes the four selectors.
5. Task9 changes the public Screen selector to `run_e4_screen_attempt_candidate_v1` together with the approved e4
   selector set and regenerates artifacts from the real staged tree.
6. C7's immutable operator packet records the exact reviewed Screen callable signature and fixed runner identity.
7. C11 may invoke it only after C8 release, C9 Canary/handoff, C10 admission, fresh Screen40 authorization and H1
   permit/reservation gates all pass.

All other C2–C11 external boundaries and the mandatory post-Screen STOP remain unchanged.

## 15. Decision record

Approved option A provides the smallest closure that makes the future external Screen phase real without moving live
effects earlier. It reuses the reviewed state machine and V3 egress path, removes caller-controlled behavioral
factories at the live boundary, keeps the exact eleven-owner freeze model, and forces the final baseline to include
the runner that C11 will actually call.

The next authorized action after this design commit is written-design review only. Implementation-plan rewrite and
all executable work remain blocked until the user approves this written specification.
