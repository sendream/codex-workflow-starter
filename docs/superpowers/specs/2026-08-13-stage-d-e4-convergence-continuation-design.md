# Stage-D e4 Convergence Continuation Design

**Status:** user-approved architecture / written design review-pending

**Mode:** `plan-only` / executable-byte write authorization `none`

**Current base:** commit `cfd9adab6503b53cb003d5607ed3bea999c91204` / tree
`cf667d93dcbe967fc7dbecb3edbe2453cefbe376`

**Behavior authority:**
`docs/superpowers/specs/2026-08-13-stage-d-e4-preswitch-restoration-design.md` and the reviewed Task12P / Screen
Shadow specifications remain unchanged. This design changes execution governance, not protocol behavior.

**Approved architecture amendment:**
`docs/superpowers/specs/2026-08-13-stage-d-e4-live-screen-execution-closure-design.md` supersedes only the claim that
no Screen behavior needs redesign, inserts local-only milestone `CS` between C0 and C1, and requires the replacement
Task8.8 baseline to be built from the reviewed CS implementation. All external gates remain unchanged.

## 1. Conclusion

The remaining Stage-D e4 work will use one compact convergence continuation plan instead of incrementally repairing
the unexecuted tail of several large historical plans. Completed and reviewed Task12P, restoration Task1 and scope-base
Task2 stay accepted. Rejected Task3 commit `618b8c5b334c8691ace912bd26bda08554ee94e3` remains history-only and is not
an ancestor, seed, PASS substitute or authority.

The continuation is split into twelve independently admissible milestones. Every milestone freezes one acceptance
packet before review, receives one initial review and at most two fix rereviews, and ends in PASS, a narrower new
milestone, or BLOCKED. There is no fix round 3. Local source qualification completes before any push or host action;
push, release, Canary, risk authorization and Screen retain separate external hard gates.

This design is docs-only. It does not authorize Task8.8 production/oracle/artifact changes, Task9, push, packet
installation, host/Home mutation, real Completion Authority or socket access, provider/API/model calls, Canary,
Screen, Formal, sudo or deletion.

## 2. Verified baseline

| unit | commit / tree | disposition |
|---|---|---|
| Task12P secure source prerequisite | `83dc88c289184683b61981b6b3313d9cb9ef605f` / `2bc32d620e15c432a1f1f5e41c595457dccdc65b` | complete-reviewed `0/0/0` |
| pre-switch restoration design | `fe430dc3ffa93172a7b064cb91f75ac7189d101a` / `951ff049763a3b0fa671d8223d2440c1aab9b88c` | complete-reviewed `0/0/0` |
| pre-switch implementation plan | `428fe0cecfca97033a42032ea53ba76a9b2d6094` / `b0d4cf238cc8aca66d3eea71cc92345f504f9920` | Task1/2 historical execution authority; unexecuted tail frozen |
| Task1 selective restoration | `79dc7f3adedce60d69c9d9c725798a036ee9e3ea` / `85c8b74c466b90e55d6de2ac733e1aa7d3effb03` | complete-reviewed `0/0/0` |
| Task2 Task8.8 docs base | `ee693c7517ba73cd38abdb41f1d51a486296938b` / `e65c9cdfda11869d89eeb673ad24e353d79c3f26` | complete-reviewed `0/0/0` |
| rejected Task3 implementation | `618b8c5b334c8691ace912bd26bda08554ee94e3` / `a5a8252b97fd7bc174c8daa2450f1bc2f4027007` | rejected `0/1/0`; recovered; history-only |
| first H1 docs amendment | `cfd9adab6503b53cb003d5607ed3bea999c91204` / `cf667d93dcbe967fc7dbecb3edbe2453cefbe376` | review FAIL `0/1/0`; current safe docs-only base |

At `cfd9ada`, tracked/index state is clean and executable/oracle/artifact bytes equal the reviewed Task2 base. Host,
Authority, socket, sudo, provider, model, Canary, Screen and all other external mutations remain exactly zero.

## 3. Why the old execution shape did not converge

### 3.1 Contradictory command envelopes

Task8.8 must leave two old Task9 bindings stale until Task9, but the old Task3 Step 4 runs the module containing those
checks as a plain `set -e` GREEN. The same task later permits those failures in the full phase sentinel. A command
cannot simultaneously require exit zero and preserve one FAIL plus one ERROR.

### 3.2 Prose where an exact parser was required

The old sentinel gate accepted any non-empty Task9Freeze class-prefix header set. It did not require exact exit `1`,
one terminal summary, `Ran 871`, `skipped=2`, exact `failures=1, errors=1`, or the exact two known FQNs. That parser
could accept a missing approved failure, an unrelated member of the same class, or additional failures.

### 3.3 RED contaminated by pre-existing stale failures

The old Task3 RED ran the whole three-module set and asserted only nonzero exit. The two stale Task9 checks already
made that true, so the wrapper did not independently prove the new raw-payload controls failed before production
changed.

### 3.4 Milestones mixed too many rejection surfaces

One Task3 review package combined test-first provenance, three independent implementations, artifact generation,
security, inventory, full sentinel, scope, root state and source review. A single finding invalidated evidence that was
unrelated to its root cause and encouraged broad replay.

### 3.5 Identity and authority were correct but scattered

Raw evidence source, docs direct parent, artifact baseline, reviewed source, pushed source and evidence-only review
child must remain distinct. The old chain represented these facts across three plans and root state. The absence of
one current authority table made docs-only transitions repeatedly reopen ancestry and scope questions.

### 3.6 Review rounds lacked one shared budget

Contract adjudication, sentinel classification, root-state correction and final review sometimes became separate
reviewer rounds. This design treats all review activity for one frozen packet as one disposition and makes the budget
explicit.

## 4. Goals and non-goals

### 4.1 Goals

1. Establish one operational plan for all work after reviewed Task2.
2. Make every command expectation mechanically decidable before executable bytes change.
3. Keep Task8.8 raw hardening, Task9 refreeze, independent evidence, publication and live phases independently
   rejectable.
4. Preserve all approved security, data-integrity, external-effect and sudo-deletion gates.
5. Bound review and repair work so no milestone can enter an unbounded fix loop.
6. Avoid unnecessary full-suite reruns when the reviewed tree, parser and acceptance packet are byte-identical.

### 4.2 Non-goals

- No protocol, schema, source selector, Authority transaction, ledger, permit, Canary or Screen behavior is redesigned.
- No completed Task1, Task2 or Task12P code is replayed or re-reviewed.
- No historical artifact, candidate patch or ignored log becomes a new input or PASS authority.
- No starter-pack base/full/global file, Codex Home, dependency, branch, Git worktree or real business project is
  introduced.
- No external action is inferred from source qualification or from the user's approval of this planning architecture.

## 5. Single operational authority

The future convergence implementation plan is the sole operational authority for milestones C0–C11. It will preserve
the approved behavior requirements by reference and explicitly supersede only unexecuted instructions:

| existing document | future disposition |
|---|---|
| 2026-08-13 pre-switch implementation plan Tasks1–2 | completed historical execution record |
| 2026-08-13 pre-switch implementation plan Tasks3–8 | reference-only; replaced by the convergence plan |
| 2026-08-11 dual-ledger successor implementation plan | completed Task12P source history; not a current live operator plan |
| 2026-08-09 Screen Shadow plan Task12–15 | normative behavior source; exact operational commands move into C7–C11 |
| root `task_plan.md`, `findings.md`, `progress.md` | current state and handoff only; never packet provenance |

The reviewed convergence-plan commit/tree becomes the new Task8.8 hardening docs scope base and exact direct parent.
This is the reviewed-amendment recovery permitted by pre-switch design section 11. The current failed `cfd9ada`
amendment remains its docs-only ancestor and never becomes implementation authority by itself.

## 6. Milestones and dependency chain

| id | milestone | execution class | independent terminal condition |
|---|---|---|---|
| C0 | convergence design and single implementation plan | docs-only | written design user-approved; plan fresh-reviewed `0/0/0`; reviewed plan pair becomes the sole scope base |
| C1 | Task8.8 raw-payload hardening and refreeze | local executable | exact-nine commit, fresh artifact, fixed local envelopes, source/sentinel rereview PASS |
| C2 | Task9 direct-parent scope authorization | docs-only | exact reviewed docs successor with executable/artifact bytes zero |
| C3 | real e3→e4 Task9 switch and four-artifact rebuild | local executable | exact25, real staged tree, four fresh artifacts, full `871/skip2/exit0`, source/freeze review PASS |
| C4 | Task10 detached clean evidence | local evidence | no-remote detached replay, `871/869/2` receipt, evidence child and separate reviewed child |
| C5 | Task11 publication and remote proof | external network | one separately authorized non-force push, exact remote tip, fresh clone proof, exact-one review child |
| C6 | post-publication full0 and source handoff | local/read-only | detached full0 plus security/compile/evidence gates and reviewed handoff |
| C7 | Task12 immutable packet build and review | local/out-of-tree | exact packet bytes and manifest independently reviewed; nothing installed |
| C8 | Task12 host release | external host/Authority/data | one separately authorized dual-ledger/v2 initial release and host review, then STOP |
| C9 | Task13 Canary | external execution | one separately authorized Canary, no retry, handoff review, then STOP |
| C10 | Task14 risk/issuance authorization | external authorization only | reviewed authorization record; Screen stays unopened with null permit, then STOP |
| C11 | Task15 Screen40 | external execution | H0→H1→H2, at most 40 Screen calls, independent review, mandatory STOP regardless of result |

Dependencies are strictly linear. C1 cannot begin until C0 plan review passes. C5, C8, C9, C10 and C11 each require
a still-valid authorization that names the exact action, target and immutable input packet; an earlier local PASS or
umbrella statement is revalidated but never silently broadened.

## 7. Convergence state machine

Every milestone uses exactly these states:

```text
DRAFT
  -> PREFLIGHT_PASS
  -> EXECUTED
  -> ACCEPTANCE_PACKET_FROZEN
  -> R0
     -> PASS -> CLOSED
     -> FAIL -> FIX1 -> R1
        -> PASS -> CLOSED
        -> FAIL -> FIX2 -> R2
           -> PASS -> CLOSED
           -> FAIL -> CONVERGENCE_DECISION
              -> NARROWED_NEW_MILESTONE | BLOCKED
```

Rules:

1. R0, R1 and R2 are the entire review budget. No supplemental reviewer, adjudication review or renamed fix round may
   bypass it.
2. A review-incomplete result caused by a missing/corrupt packet or controller timeout is not PASS or FAIL. The same
   immutable packet may be completed or delivered again; its executable bytes and expected envelope cannot change.
3. The accepted finding key is `(milestone_id, requirement_id, invariant, root_cause)`. A duplicate only verifies
   closure and cannot consume another finding slot under a new label.
4. Findings must cite an approved requirement or demonstrate a concrete security/correctness violation. Wording,
   historical narrative and unrelated baseline tooling issues are debt, not a blocking finding.
5. R1/R2 review scope is the previous accepted finding, its repair diff and affected acceptance commands. It does not
   reopen the full historical project.
6. The existing rejected Task3 source review is historical root-cause evidence only. It was based on a different,
   non-ancestor candidate and did not freeze the packet defined in section 8, so it consumes no C1 review round. C1
   starts with a new C0-based R0 packet and may use only R1 and R2 for accepted C1 findings. The failed `cfd9ada` docs
   review remains C0 history and cannot substitute for review of the future convergence-plan packet.
7. Any R2 failure receives a controller decision in the next controller turn: define one genuinely narrower milestone
   with a new scope, or mark BLOCKED. No executable edit occurs before that decision.

## 8. Frozen acceptance packet

Each milestone has one ignored SDD packet directory bound to its candidate commit/tree. Before review it contains:

| entry | required content |
|---|---|
| `manifest.json` | milestone ID, base/candidate commit/tree, parent count, exact subject, exact changed paths, review round |
| `commands.json` | ordered argv arrays, cwd, relevant environment, expected exit/count/skip/header envelope |
| `raw/` | unmodified stdout/stderr bytes for each executed command |
| `scope.txt` | exact status/name/mode/type result and protected-zero result |
| `effects.json` | network, push, host, Authority, socket, provider, model, Canary, Screen, sudo/deletion counters |
| `SHA256SUMS` | digest of every packet file except the manifest digest field itself |
| `report.md` | concise observed facts, accepted prior findings and remaining concerns |

The packet manifest is frozen before R0. A fix round creates a new round directory and records the previous packet
digest; it never edits the old packet. Reviewers receive only the approved specs, current convergence plan, candidate
diff and packet. Historical reports may be read for provenance but are not acceptance inputs.

## 9. Command envelope rules

Every command row in the implementation plan must define all applicable fields:

```text
gate_id, base_commit, base_tree, argv, cwd, environment,
expected_exit, expected_ran, expected_skipped,
exact_fail_fqns, exact_error_fqns, forbidden_patterns,
effect_counters, raw_log_path, parser_result_path
```

- A parser requires exactly one `Ran ...` line and exactly one terminal `OK` or `FAILED` summary.
- An expected nonzero command names the exact FAIL and ERROR FQN sets separately. Prefix or class allowlists are
  insufficient.
- RED cannot share a command with pre-existing stale sentinels unless the exact witness set independently distinguishes
  every planned failure. C1 therefore uses a dedicated hardening RED and a separate stale-binding phase envelope.
- GREEN means exit zero and no FAIL/ERROR header. A phase sentinel with approved nonzero headers is never called GREEN.
- Raw logs are authoritative; normalized fingerprints may replace only duration and explicitly listed temporary
  absolute paths.
- A heavy full run executes once per candidate byte identity. It is repeated only if executable/oracle bytes, the
  parser, or the bound target tree changes. Review delivery and docs-only status updates reuse the frozen packet.

## 10. C1 fixed acceptance contract

C1 closes the already accepted raw-payload H1 without reopening unrelated behavior.

### 10.1 Dedicated RED

Before production changes, only the four existing methods below are selected:

```text
tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_record_requires_seven_immutable_owners_and_exact_four_changes
tools.ghb_phase1b.tests.test_frozen_inputs.ProtocolCommitTreeEvidenceTests.test_selector_digest_rejects_shape_order_and_value_drift
tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_closed_artifacts_reject_schema_order_digest_and_binding_drift
docs.evidence.test_stage_d_e4_clean_source_verifier.StageDE4CleanSourceVerifierTests.test_raw_git_recompute_matches_exact_task9_freeze
```

The C1 plan must freeze test-only mutations in exactly three oracle paths:
`tools/ghb_phase1b/tests/test_frozen_inputs.py`, `tools/ghb_phase1b/tests/test_task9_freeze.py` and
`docs/evidence/test_stage_d_e4_clean_source_verifier.py`. The constructor method creates four trees with one selector
raw payload unchanged while forging only that selector's after-closure digest to a different valid lowercase SHA-256,
plus one tree whose `tools/ghb_phase1b/external_execution_lock.py` raw payload really drifts while its after-closure
entry is forged back to the before entry. That fifth case uses exact subtest metadata
`control='hidden immutable raw drift'` and the literal path. The digest method adds one before/after pair-equality
mutation for `tools/ghb_phase1b/authorization.py`, with exact subtest path and an `assertRaisesRegex` expectation for
`did not change`. The Task9 and Task10 methods add four independently attributable unchanged-selector controls each.
The RED delta must not contain the later GREEN-only Task9 `_assert_source` relation check; that independent check is
applied only after the RED packet is frozen.

That fresh test-only tree must produce exact `Ran 4`, `failures=14`, `errors=0`, `skipped=0`: five constructor raw
controls, one pair-equality validation control, four Task9 independent controls and four Task10 independent controls.
Each subtest path and intended message is parsed. The historical 42-test RED is not evidence for this envelope. If the
fresh four-method raw log does not prove exactly these fourteen failures, C1 has an invalid RED and stops before any
production write. At RED time only the three named oracle/test paths may differ; production runtime, tracked artifacts,
root three, Task9 generator, Task12P source, starter-pack and benchmark must remain byte-identical to the reviewed C0
base. Import, fixture, historical artifact and environment failures are forbidden.

### 10.2 GREEN and phase envelopes

After the minimal raw-read implementation and fresh artifact generation:

| gate | exact envelope |
|---|---|
| dedicated four-method GREEN | exit `0`, `Ran 4`, `OK`, no skip/header |
| affected production/verifier set | exit `0`, `Ran 38`, `OK (skipped=2)` |
| security set | exit `0`, `Ran 140`, `OK`, no FAIL/ERROR header |
| restoration inventory | total/unique `267`, module counts `10,21,40,27,32,35,8,20,74`, SHA-256 `fc45d2055108f6be5f13012dda63acd11259980c82a5062c3bf873cdaaeed1eb` |
| three-module phase envelope | exit `1`, `Ran 42`, `FAILED (failures=1, errors=1, skipped=2)`, exact one FAIL plus exact one ERROR below |
| full phase sentinel | exit `1`, `Ran 871`, `FAILED (failures=1, errors=1, skipped=2)`, the same exact two FQNs |

The only nonzero FQNs are:

```text
FAIL: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_independent_raw_git_and_artifact_recompute
ERROR: tools.ghb_phase1b.tests.test_task9_freeze.Task9FreezeTests.test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate
```

The final diff is exact nine paths from the reviewed C0 scope base. The seven restoration production assignments,
four stale Task9 artifacts, Task9 generator, Task12P source, starter-pack and benchmark remain byte-identical. C1
review verifies the original H1 repair plus the frozen envelopes; it does not invent a new requirement.

## 11. Later local acceptance lower bounds

The implementation plan must turn the following lower bounds into complete executable commands, not prose:

| milestone | required mechanical envelope |
|---|---|
| C2 | exact named docs paths; sole parent C1 reviewed commit; all executable/oracle/artifact paths zero; combined docs gate once; review `0/0/0` |
| C3 | named test-only RED covering all 11 assignments and fresh artifact requirements; exact 18 staged inputs; one fresh empty-directory build; exact four canonical artifacts; exact25 final diff; seven immutable raw equal and four selector raw unequal; full exit `0`, `Ran 871`, `OK (skipped=2)`, no headers; security/compile/effects zero |
| C4 | detached no-remote/branch clean clone; explicit six identity arguments; receipt `test_count=871`, `executed_count=869`, `skip_count=2`, `exit_code=0`; exact evidence and review child scopes; all mutation controls reject |
| C6 | detached exact pushed source; exit `0`, `Ran 871`, `OK (skipped=2)`, no headers; security, compile, side-effect and Task8.8/9/10/11 provenance recomputation all pass |
| C7 | out-of-checkout packet exact closed schema/canonical bytes; source/review/remote/host pins exact; independent review; installation and Authority counters zero |

C3 plan authoring must derive and freeze an exact RED FQN/header set before C3 is authorized. A generic “nonzero” RED,
an unparsed full run, or a prose-only exact25 claim makes the plan review fail.

## 12. External hard gates

External milestones cannot use narrowing, warning acceptance or a local review to bypass their gate.

### C5 — publication

- Resolve and display exact remote name, URL, `refs/heads/main`, starting OID and reviewed source OID/tree.
- Require separate authorization for that exact push.
- Prove fast-forward before mutation; perform one `--no-force` push; verify the remote tip immediately.
- A changed remote tip, force requirement, retry requirement or ambiguous object range stops without another push.
- Fresh remote clone proof and the exact-one status-`M` review child are mandatory.

### C8 — Task12 release

- Consume only the reviewed C7 packet and the exact pushed/reviewed source identities.
- Revalidate host, owner/group/mode, fixed root, pinned socket peer and Authority packet digest before the first effect.
- Publish only the same-root dual-ledger/v2 initial release. Canary becomes the selected/open phase with zero calls;
  Screen remains unopened with null permit; caps remain `1/40/41`.
- Independent host/data/recovery review must pass, then STOP before Canary.

### C9 — Canary

- Require the reviewed C8 state and a separate exact Canary authorization.
- Issue, verify, seal and consume one permit at the current Canary head; execute exactly one invocation with no retry.
- Close/finalize Canary and perform the reviewed Canary-to-Screen handoff; Screen remains H0/unopened/null permit.
- Independent Canary/handoff review must pass, then STOP.

### C10 — risk authorization

- Persist only the short-lived risk/issuance authorization record.
- Do not open Screen, issue or seal a permit, create a reservation, advance Authority, or change call counts.
- Independent admission review must pass, then STOP.

### C11 — Screen40

- Require separate exact Screen40 authorization and reviewed C10 record.
- Perform open H0→H1 first; only at H1 issue/verify/seal the Screen permit; first reservation advances H1→H2.
- Use only bound reservations afterward. Screen calls are at most 40 and total Generation calls at most 41; existing
  per-slot attempt/replacement caps remain load-bearing.
- Independent Screen review closes the milestone. STOP regardless of PASS or failure; no Formal/M1/M2/DEP/probation/
  production inference is allowed.

Any future sudo deletion additionally requires an immediately preceding independent review of one fully resolved,
narrow and recoverable command. No broad path, unresolved variable, glob, home directory or recursive workspace target
is permitted.

## 13. Stop and rollback rules

| trigger | immediate action | recovery/decision |
|---|---|---|
| identity, parent, scope, mode/type or protected-zero mismatch | stop before the next write; freeze raw evidence | return with `apply_patch` exact inverse to the last reviewed base; prove byte-zero |
| invalid RED | stop before production | discard candidate tests only after preserving their packet; restart test-first from reviewed base |
| local GREEN/sentinel drift | no commit or review request | repair only an accepted requirement; rerun affected gates and one full bound to changed bytes |
| artifact build/validation failure | abandon the fresh output | never seed from stale tracked or failed candidate artifacts |
| R0/R1 failure | accept only deduplicated approved findings | Fix1/R1 or Fix2/R2 within the same milestone budget |
| R2 failure | no further edit/reviewer | next controller turn chooses narrower milestone or BLOCKED |
| external/security/data-integrity failure | fail closed; no opportunistic retry | use only a previously reviewed recovery procedure; otherwise BLOCKED for user/external state |
| abnormal controller/environment interruption | classify as invalid acquisition, not test failure | one replacement is allowed only when executable bytes are unchanged and the packet records both fingerprints |

`git reset --hard`, historical whole-file restoration, synthetic trees, cached candidate reuse and unreviewed artifact
seeding remain forbidden. Recovery is exact, auditable and limited to the current milestone allowlist.

## 14. Root-state and documentation policy

- Root three carry only current authority, open findings, milestone status, review budget and next transition.
- Closed detail stays in Git history, the existing root-state archive and ignored SDD packets. It is not repeatedly
  copied into current status.
- Root files stay below 36,000 bytes and strict traceability remains 17/17/17.
- Each docs-only transition runs traceability, review authorization, reviewer assessment, active migration, root-state
  self-check, byte budgets and `git diff --check` once as one combined docs gate.
- Legacy archive warnings remain non-blocking debt unless a new changed archive violates its applicable schema.
- The future convergence plan must contain no `TBD`, `TODO`, “similar to”, generic GREEN/nonzero expectation, prefix-only
  failure allowlist or unresolved future identity default.

## 15. Design acceptance and next authority

This written design is acceptable only if:

1. Its tracked commit changes exactly this design plus root `task_plan.md`, `findings.md` and `progress.md`.
2. Relative to `cfd9ada`, all executable/oracle/artifact/evidence/starter-pack/benchmark bytes remain zero.
3. Root three truthfully record the `cfd9ada` review failure `0/1/0`, user approval of option B, design user-review
   pending, executable writes none, and all external actions zero.
4. Root budgets, strict 17/17/17, review/migration/root-state validators and `git diff --check` pass.
5. The user reviews this committed design and approves it before `writing-plans` creates the convergence implementation
   plan.

After user approval, plan authoring is docs-only. Only a fresh no-context Spec/Plan/Quality `0/0/0` review of that
complete plan may establish the C0 reviewed scope-base identity and authorize C1 R0 implementation. No design or plan
PASS authorizes C2+, push or live execution.

The long-term benefit is a finite review state machine, one operational authority, exact machine-verifiable envelopes
and a clean local/external boundary. The impact is limited to Stage-D e4 governance in this repository; starter-pack,
Codex Home and real business projects are unaffected.
