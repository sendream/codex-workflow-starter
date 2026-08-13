# Stage-D e4 Operator Qualification Narrowing Design

**Status:** architecture approved by delegated expert / written-spec review-pending

**Mode:** `design-only` / executable-byte write authorization `none`

**Parent designs:**

- `docs/superpowers/specs/2026-08-13-stage-d-e4-convergence-continuation-design.md`
- `docs/superpowers/specs/2026-08-13-stage-d-e4-live-screen-execution-closure-design.md`

**Rejected plan history:**

- `docs/superpowers/plans/2026-08-13-stage-d-e4-convergence-continuation-implementation.md`
- C0 review sequence `80369f2` R0, `792f6b5` R1 and `20bfcc5` R2

**Decision:** replace the exhausted C0 plan-repair line with one newly named, bounded design/plan cycle, `C0N`, and
insert a tracked local operator-qualification milestone, `CO`, after the Screen callable milestone `CS` and before
the source-freeze milestone `C1`.

## 1. Conclusion

The rejected C0 plan tried to freeze a security-sensitive C9–C11 operator as an ignored documentation-packet
program. Review proved that its file hashes were disconnected from the values it consumed, its exception paths could
leave mutations without a durable STOP result, its Screen close accepted an inline PASS object instead of an
independently reviewed exact-40 aggregate, and its C10 path passed a string into an API requiring an exact UTC
`datetime`.

Those failures cannot be repaired as a third C0 fix. C0's `R0 + R1 + R2` budget is exhausted. They require a tracked,
test-first operator whose exact bytes become part of the source tree later frozen, pushed, installed and replayed.

The sole active dependency chain becomes:

```text
C0N written design and sole-plan review
  -> CS local Screen callable implementation and review
  -> CO local operator/CLI qualification and review
  -> C1 source hardening and replacement baseline
  -> C2 ... C11 in their reviewed order
```

`20bfcc5` remains truthful rejected history in Git ancestry. It is not a seed, fixture, packet, implementation
authority or external-action authority. Neither CO's local PASS nor possession of the operator program authorizes a
push, host change, Authority call, provider/model call, Canary, Screen or close.

## 2. Why this is a new milestone, not Fix3

The parent convergence design gives every milestone one initial review plus at most two repair reviews. After R2,
the only exits are a strictly narrower, newly designed milestone or BLOCKED. C0 R2 returned Spec/Plan/Quality FAIL
with Critical/High/Medium `0/3/2`. Its remaining defects were not wording defects; they showed that an executable
subsystem had been guessed inside a docs packet.

This design applies the approved `NARROWED_NEW_MILESTONE` exit:

1. C0 remains closed and rejected. There is no Fix3, renamed R3 or supplemental C0 verdict.
2. C0N receives a new design identity, a new sole operational plan, a fresh acceptance packet and its own bounded
   `R0/R1/R2` review budget.
3. CO owns only the fixed operator surface, its local fake-only tests and the handoff evidence needed by C1.
4. The ignored R2 operator, its `.pyc` files, outputs and observations are diagnostic history only and may not be
   copied, imported, hashed as a trusted input or used as a test oracle.

The cost of this narrowing is one additional local source milestone. The benefit is that later external commands are
the same reviewed tracked bytes that source qualification and clean-host replay protect.

## 3. Scope and non-goals

### 3.1 In scope

- One tracked, fixed-interface e4 operator implementation below `tools/ghb_phase1b`.
- One fixed CLI surface owned by the existing exact-eleven owner
  `tools/ghb_phase1b/authority_deployment_cli.py`.
- Four closed operations corresponding to C9, C10, C11 pre-close and C11 close.
- Canonical input/envelope/review/result schemas with duplicate-key rejection and raw-byte digest binding.
- Durable SUCCESS/STOP result journaling and deterministic recovery classification.
- Exact UTC parsing to a built-in `datetime` whose `tzinfo is datetime.timezone.utc`.
- Exact-40 selected-slot aggregation and independent review while Screen remains open at H2.
- Local TDD with fake Authority/adapter behavior, temporary roots and instrumented zero external effects.
- Independent CO source/behavior review `0/0/0` before C1.
- Explicit inclusion of every CO production blob and fresh post-CO test/FQN inventory in C1/C3.

### 3.2 Out of scope

- No new protocol owner and no change to the exact-eleven owner array.
- No Authority, ledger, permit, schedule, decision-contract or Task9 artifact schema redesign.
- No change to the CS callable contract or its owner split.
- No provider/backend implementation, dynamic plugin, import string, callback, eval or caller-selected verifier.
- No actual push, host install, Completion Authority/socket access, provider/API/model call, Canary, Screen or close.
- No reuse of fixed test counts such as `881`, `879` or the historical `267` inventory without fresh enumeration.
- No retry permission. A STOP or partial mutation requires a separately reviewed recovery decision.
- No Task8.8/Task9 implementation, artifact rebuild or public e3→e4 selector switch in this design milestone.

## 4. Authority and ordering

### 4.1 C0N

C0N is docs-only. It creates exactly one new implementation plan that supersedes the rejected C0 plan as current
operational authority. The plan must map every task and interface in the linear chain
`C0N -> CS -> CO -> C1 -> ... -> C11`, include mechanical commands and parsers, and label all earlier unexecuted tails
historical/non-authorizing.

C0N review has R0 plus at most R1/R2. A failed R2 must choose one strictly smaller named milestone or BLOCKED. It may
not reopen C0 or begin CS/CO implementation.

### 4.2 CS

CS remains exactly the approved local Screen execution-closure milestone. It creates and independently reviews the
fixed non-injectable Screen attempt callable before CO can orchestrate it. CS uses only fake adapter results and
temporary roots. A reviewed CS commit/tree is CO's direct source prerequisite.

### 4.3 CO

CO implements and reviews the tracked operator/CLI locally. Its positive paths use an exact-type private test
Authority and fake adapter results. Its public execution path remains denied before effects while the live Screen
selector is still e3. CO review has R0 plus at most R1/R2 and must return Spec/Quality PASS with Critical/High/Medium
`0/0/0` before C1.

### 4.4 C1 and downstream

C1's source base is the independently reviewed CO commit/tree. C1 and C3 must bind every CO production blob, including
any non-owner helper, and freshly enumerate all affected test FQNs after CS/CO add tests. C3's final tree, C4's
independent digest, C5's push, C6's clean replay and later host/action packets must all preserve the exact reviewed
operator bytes.

Any operator production change after CO creates a new source change and requires a new local successor plus source
qualification. It cannot be introduced by a docs-only or external milestone.

## 5. Production ownership

The operator uses a public-owner/helper split:

| file | responsibility |
|---|---|
| `tools/ghb_phase1b/authority_deployment_cli.py` | own the fixed public CLI grammar, operation dispatch, exact exit/result contract and production-only denial boundary |
| `tools/ghb_phase1b/e4_operator.py` | own closed schema parsing, byte-to-value binding, operation orchestration, durable journal helpers and result validation |

`authority_deployment_cli.py` already belongs to `_STAGE_D_PROTOCOL_OWNER_PATHS`; its position and the exact eleven
owners do not change. `e4_operator.py` is an orchestration helper, not a protocol owner. It is nevertheless covered by
the Stage-D runtime source digest and must be explicitly blob-bound by C1/C3 and all later operator packets.

The helper path is fixed as `tools/ghb_phase1b/e4_operator.py`; the plan may not rename or split it without a reviewed
design successor. It may not move the public CLI into a twelfth owner.

## 6. Fixed public interface

The CLI exposes one operator command with exactly four operation names:

```text
stage-d-e4-operator c9-canary
stage-d-e4-operator c10-screen-admission
stage-d-e4-operator c11-screen-preclose
stage-d-e4-operator c11-screen-close
```

Every invocation accepts only:

```text
--envelope <absolute canonical execution-envelope-v1.json>
--result-root <absolute private result directory>
```

No operation accepts a Python callable, import string, module name, phase, slot, permit, digest, result value,
verification time, head, PASS decision, fake-mode flag or arbitrary output filename as a separate command-line or
environment value. Operation, inputs and outputs are derived from the closed envelope. Unknown flags, unknown fields,
subclasses, duplicate JSON keys, noncanonical bytes, symlinks, path traversal and repeated output names fail before
effects.

The public Python dispatch accepts closed built-in values produced by the parser, not caller-defined mappings or
objects with behavior. Test seams are private, exact-type gated and unreachable from CLI flags, environment variables,
import strings or production manifests.

## 7. Closed execution package

An external action uses three acyclic canonical records:

1. `operator-action-manifest-v1.json` contains the action-specific values and a closed ordered `input_files` list.
2. `operator-action-review-v1.json` is produced by an independent expert review. It binds the manifest raw digest,
   exact source commit/tree, operator/CLI blob digests, literal argv, target identity, allowed effects and terminal
   decision.
3. `operator-execution-envelope-v1.json` binds the exact manifest path/digest, review path/digest, source and operator
   identities, literal argv, result-root identity and one-use action id.

The CLI reads only the envelope path. It opens each referenced file through descriptor-relative, no-follow reads,
verifies raw SHA-256 before parsing, rejects duplicate roles/paths/digests and derives every consumed value from those
verified bytes. A value may appear in only one authoritative input location. Repeating an inline value as a second
source is forbidden even if both values happen to be equal.

The package binds at least:

- exact operation and one-use action id;
- source commit/tree and clean-host object proof;
- CLI and helper Git blob OIDs plus raw SHA-256;
- literal Python executable, module/entrypoint, argv and cwd;
- manifest, review and every referenced input raw digest;
- fixed root, Authority/socket identity where applicable, UID/GID and target host identity;
- result root and expected no-replace journal names;
- exact allowed effect classes and expected before state;
- expiration and replay-denial identity;
- for close, the aggregate, independent pre-close review and open-H2 head identities.

CO itself uses deterministic fake packages with temporary roots. They prove the parser and operation contracts but do
not create an external authorization record.

## 8. Durable result and STOP protocol

Before an operation can mutate state, the operator validates and opens one private result journal below the bound
result root. It requires an absolute safe root, no symlink component, expected owner/mode, no existing result name and
descriptor-relative no-replace writes. Every record is canonical JSON, reread, validated, file-fsynced and
directory-fsynced.

The journal is append-only and monotonically records:

- package validation and verified before identities;
- each completed transition and effect classification;
- observed Authority/ledger heads before and after each transition;
- invocation-start and counted-call facts;
- aggregate/review identities where applicable;
- terminal `SUCCESS` or `STOP`, never both.

If a caught exception occurs after the first mutation, the operator must persist a canonical STOP record containing
the last verified heads, completed transitions, effects, typed failure and recovery classification before returning a
nonzero exit. A result write failure never converts a partial mutation to success.

Abrupt process death cannot be promised an in-process record. On the next separately authorized observation, the
operator uses the existing worker-lease, execution-ledger and Authority journal recovery facts to classify the
partial action and write a deterministic STOP without starting another invocation. It never silently retries or
reuses a positive result.

## 9. Operation contracts

### 9.1 `c9-canary`

This operation owns one exact Canary sequence: verify the package, issue/seal the one-time Canary permit through the
fixed production path, reserve the first Canary attempt, invoke the reviewed Canary path at most once, persist and
validate its receipt, terminalize/close Canary, perform the reviewed Canary→Screen handoff, and end with mandatory
STOP for further execution. Every mutation advances the reviewed external Authority transaction or fails before the
mutation.

No internal loop or retry exists. A counted invocation remains consumed on every started failure. The result binds
all before/after heads, permit/attempt/receipt identities and whether the handoff occurred.

### 9.2 `c10-screen-admission`

This operation is read-only. It recomputes host/source/route/operator-risk inputs from the bound files, parses the
canonical UTC timestamp, and passes an exact built-in `datetime` whose `tzinfo is datetime.timezone.utc` to
`verify_operator_risk_acceptance`.

The accepted timestamp grammar is canonical `YYYY-MM-DDTHH:MM:SSZ`; offsets, naive values, subclasses, leap-smearing
forms, fractional seconds and noncanonical equivalents are rejected unless the parent API later adopts one exact
replacement grammar through a reviewed design successor.

The operation snapshots and rechecks Authority, Canary and Screen ledger bytes/heads before and after verification.
They must be byte-identical. It issues no permit, opens no phase, reserves no attempt, calls no adapter/model and
writes only its result journal.

### 9.3 `c11-screen-preclose`

This operation may perform the separately authorized Screen sequence but cannot close Screen. It opens Screen,
issues/verifies/seals the exact H1 permit, reserves/runs selected slots through the reviewed CS callable, applies only
the single existing proven-pre-Popen replacement rule, and stops with Screen open at H2.

The terminal aggregate contains exactly 40 ordered **selected schedule-slot results**, one for every frozen schedule
slot. It is not an assertion that the ledger contains exactly 40 attempt records. Each selected result binds its
original attempt and an optional single replacement chain. The aggregate independently verifies:

- 40 unique ordered schedule slot ids and their selected terminal reports/receipts;
- every original/replacement attempt chain and replacement eligibility proof;
- exactly 40 counted Screen calls and Generation count exactly 41, including Canary;
- the frozen schedule, decision contract, source/operator blobs and route/permit identities;
- open Screen phase H2 plus exact Authority and ledger heads;
- absence of Generation 42, a 41st Screen call, a third per-slot attempt or second replacement;
- raw artifact bytes and canonical aggregate digest.

Pre-Popen replacement can make attempt-record count greater than 40 and does not invalidate a correct selected-slot
aggregate. Any missing/duplicate/out-of-order slot, unclosed attempt, invalid receipt, cap drift or review-precondition
drift produces STOP and leaves Screen open.

### 9.4 `c11-screen-close`

This operation has no adapter, permit issue, open, reserve, recovery or model-call capability. It consumes the frozen
pre-close aggregate and a separate independent review record whose exact bytes/digests are bound by its action package.
The review must say PASS with Critical/High/Medium `0/0/0` while the bound Screen state is still open at H2.

The operation revalidates the aggregate, review, operator/source blobs, current Authority/ledger heads and exact-40
selected-slot facts. Only then may it perform one reviewed close transition and persist the final SUCCESS result. An
inline mapping, caller boolean, exit-zero assumption or reconstructed review cannot substitute for the bound review
record. Any drift writes STOP and makes no close call.

## 10. Local-only CO qualification

CO follows tests-first RED→GREEN. The new plan must freeze exact named test FQNs and derive the expected RED/GREEN
envelopes from the committed pre-production tree before editing production. Tests independently prove:

- no public operator/CLI before implementation;
- four exact operations and rejection of every other operation/flag/field;
- bound raw bytes are the actual values consumed, including forged equal-looking inline controls;
- exact program/blob/argv/cwd/input/review/result-root binding;
- exact UTC parsing and rejection of a string at the verifier boundary;
- SUCCESS/STOP journaling before and after every simulated mutation window;
- abrupt-death recovery classification without a second invocation;
- C10 byte-equal state and zero Authority/ledger mutation;
- exact-40 selected-slot aggregation with 40 attempts, with approved replacements, and all boundary failures;
- pre-close cannot close and close cannot execute/generate/repair its inputs;
- no callback, import string, environment switch or fake-mode reachability from public CLI;
- production selector still denies external execution before C3;
- exact-eleven owner array and all CS/Canary behavior unchanged.

All positive tests use temporary roots, an exact private fake Authority and fake adapter outputs. Effect
instrumentation must prove zero network connect, remote/Git push, real Authority/socket, provider/API/model call,
Canary, Screen, host/Home write, sudo and deletion outside temporary roots. Any real effect is a hard failure and
invalidates the run.

GREEN runs the identical named set first, then affected modules, security modules, syntax/compile/static gates and a
freshly enumerated FQN inventory. No historical test count is normative after CS/CO add tests. The plan records the
new count and FQN-list digest only after enumeration from the exact candidate tree.

## 11. Review and acceptance

### 11.1 Design and plan

This written design requires an independent expert review. Approval requires Design/Architecture/Security/Convergence
PASS and Critical/High/Medium `0/0/0`. Its PASS is the delegated user approval for writing the new implementation plan.

The implementation plan then receives its own independent Spec/Plan/Quality review at `0/0/0`. Only that reviewed
plan may authorize CS. Neither review authorizes executable bytes by itself beyond the next explicitly named local
milestone.

### 11.2 CS and CO

CS and CO each have an implementer self-review, a fresh independent source/behavior review, and at most R1/R2 fixes.
The reviewer must receive exact base/head, changed paths, named RED/GREEN evidence, effect evidence, inventory and
closed handoff artifacts. Only `0/0/0` advances to the next milestone.

### 11.3 External actions

C5 push, C8 host installation, C9, C10, C11 pre-close and C11 close each require a separate action-specific expert
review. A PASS is valid only for the exact commit/tree, CLI/helper blobs, argv/cwd, manifest/review/envelope digests,
target identity, effect classes and one-use action id in that package. Approval of one action never authorizes the
next.

## 12. Failure, recovery and convergence

Each C0N/CS/CO task has `R0 + at most R1/R2`. A failed R2 cannot trigger another same-scope repair. The controller must
either identify one strictly smaller, newly named milestone with a new design and review budget or declare BLOCKED.

External actions are one-shot. Any package drift, ambiguous result, partial mutation, nonzero exit, missing terminal
record or recovery requirement freezes the evidence and stops. A new recovery action needs a fresh exact package and
expert approval. It never inherits retry permission from the failed action.

The monotonic close order is:

```text
tracked operator qualification
  -> source freeze and publication
  -> one Canary action and STOP
  -> read-only Screen admission
  -> Screen execution ending open at H2
  -> exact-40 independent review
  -> one separately authorized close
  -> mandatory final STOP
```

`c11-screen-preclose` cannot close; `c11-screen-close` cannot generate, repair or re-review its prerequisites. This
capability split prevents a failed review from cycling back into execution.

## 13. Root-state and provenance closure

The new plan and root `task_plan.md`, `findings.md`, `progress.md` must name only
`C0N -> CS -> CO -> C1 -> ... -> C11` as the current chain. Old C0/Fix1/Fix2 order and authority statements remain only
inside explicitly historical sections.

Every docs candidate must keep each root file below 36,000 bytes, preserve exact 17/17/17 scenario/verification/ledger
traceability, pass strict review-authorization and root-state self-checks, and change no protected executable, oracle,
artifact, starter-pack or benchmark bytes.

C0N packets must be freshly generated from recorded absolute or repository-relative paths with explicit cwd and
literal argv. They bind raw input/result/parser digests and never include timestamp-dependent `.pyc` files. The
rejected R2 packet is not an input to any equality or PASS gate.

## 14. Acceptance criteria

The design is complete only when all of the following are true:

1. A new design commit and fresh expert review return all dimensions PASS with Critical/High/Medium `0/0/0`.
2. A new sole implementation plan explicitly contains C0N, CS, CO and C1–C11 with mechanical task commands/parsers.
3. The plan has a fresh independent `0/0/0` review and no dependency on `20bfcc5` or ignored R2 bytes.
4. CS is reviewed before CO; CO is reviewed before C1.
5. CO exposes only the four fixed operations and passes local fake-only TDD with zero external effects.
6. C10 passes exact `datetime.timezone.utc`, not a string or merely timezone-aware substitute.
7. Pre-close proves 40 ordered selected-slot results and replacement chains, not an exact attempt count.
8. Close consumes a frozen aggregate and independent review; no inline PASS substitute or execution capability exists.
9. Exact-eleven ownership remains unchanged while all CO source blobs enter C1/C3 and downstream source binding.
10. Every external action remains separately expert-reviewed and one-shot.
11. Root state names one current chain, remains below byte caps and passes strict 17/17/17/full self-check.
12. No production, tests, artifacts or external effects occur during this design milestone.

## 15. Current authority after this design

After the design commit, the only permitted next action is a fresh independent written-spec review. A clean delegated
expert verdict permits authoring the new C0N implementation plan. CS, CO, C1+, push, host, Authority, provider/model,
Canary, Screen and close remain blocked until their named downstream gates are separately satisfied.
