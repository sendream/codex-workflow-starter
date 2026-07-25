# Harness Evolution Acceptance Design

Date: 2026-07-15
Status: approved implementation design
Runtime authority: none
Default loading: no

> 2026-07-25 authority note: this document remains the historical contract for the existing static acceptance component. The multi-round benchmark roles, `candidate -> validated -> qualified -> probation -> adopted/reverted/retired` state machine, sealed protocol, matched-budget controls, and promotion restrictions are now owned by [Generic Harness Benchmark v2](2026-07-25-generic-harness-benchmark-design.md). Nothing in this document authorizes bypassing v2 hard gates or promoting directly from a static acceptance report.

## Objective

Add a separately evaluated, deterministic acceptance contract to the existing workflow-evolution evidence chain. The contract must distinguish evidence integrity from technical acceptance eligibility without introducing a runner, a new task state source, a default gate, or an automatic adoption decision.

## Existing Baseline

The repository already provides:

- stable `component_id` values and workflow epochs;
- candidate, validation, pilot, adoption, rollback, and candidate-result digest binding;
- a metadata-only private held-out declaration boundary;
- report-only workflow value signals;
- deterministic behavior fixtures;
- `progress.md#Workflow Evolution Decision` as the task-local decision authority.

These mechanisms remain authoritative in their existing scopes. This change does not recreate them.

## Confirmed Gaps

1. A valid evolution chain proves that evidence belongs to a candidate, but it does not prove that the candidate outperforms the incumbent.
2. `workflow-value-report.py` is observational. A current positive outcome can justify retaining a mechanism for further observation, but cannot prove adoption or promotion.
3. Mixed current negative or cost evidence can currently be softened by unrelated structure or legacy positive signals.
4. The optional P2 behavior fixture predates strict candidate-result attribution and no longer represents a valid current outcome artifact.
5. The held-out manifest is intentionally metadata-only and must not be presented as executed held-out evidence.

## Architecture Decision

Extend the existing `evolution-experiment` mechanism with a Harness Evolution Acceptance Contract. Do not create a `HEVAL` runtime, profile, component, root ledger, service, database, or automatic evaluator.

The evidence flow is:

```text
candidate evidence
  -> proposer experiment contract
  -> separately produced acceptor result artifacts
  -> recomputed acceptance report
  -> evolution-chain reconciliation
  -> progress.md decision by the main task
```

Roles are separated:

- Proposer: creates the bounded candidate and hypothesis.
- Static contract validator: validates digest-bound evidence and recomputes artifact-consistency status. It is not an independent Acceptor and cannot establish adoption eligibility.
- External Acceptor: deferred execution environment that must keep results, evaluator, oracle, task suite, and acceptance policy outside candidate write scope.
- Decision authority: records `adopt / rollback / reject / defer` in `progress.md` only after the required independent evidence exists.

The static validator can prove artifact shape, binding, and recomputation. It cannot prove process identity, truthful changed paths, acceptor-owned thresholds, or OS-level isolation from repository files alone, so every report records `execution_isolation_verified=false` and `adoption_eligible=false`; stronger isolation belongs to the external experiment environment.

## Acceptance Artifacts

Locations:

```text
.agent-state/runs/<run_id>/harness-evolution/experiment.json
.agent-state/runs/<run_id>/harness-evolution/acceptor-results.json
.agent-state/runs/<run_id>/harness-evolution/results/*.json
.agent-state/runs/<run_id>/harness-evolution/acceptance-report.json
```

Boundary fields are mandatory:

```json
{
  "schema_version": 1,
  "type": "harness-evolution-acceptance",
  "derived_artifact": true,
  "report_only": true,
  "state_source": false,
  "runner": false,
  "automatic_apply": false,
  "decision_authority": false
}
```

The proposer contract binds:

- `candidate_id`, `component_id`, `candidate_ref`, and `candidate_sha256`;
- `incumbent_ref` and `incumbent_sha256`;
- `evaluation_mode`: `contract-only` or `paired`;
- a hypothesis, required check classes, thresholds, and expected comparison mode;
- immutable model/tool/environment/budget/evaluator configuration digests;

The separately produced acceptor results bind:

- the proposer contract digest;
- typed check-result and paired-result artifacts with per-file digests;
- a candidate-change manifest;
- the static acceptance-policy script digest.

The report recomputes technical hard gates and status from those two inputs. Free-form aggregate claims are ignored.

## Technical Status

The acceptor emits two separate statuses:

```text
validation_status = pass / fail
acceptance_status = trial-eligible / paired-evidence-complete / ineligible / inconclusive
```

- `validation_status` answers whether the artifact is structurally trustworthy.
- `acceptance_status` answers whether the static artifact contract is complete enough for trial planning or further independent evaluation.
- Neither status means `adopt`.

`trial-eligible` is the strongest contract-only result. `paired-evidence-complete` means proposer-declared paired artifacts satisfy the static contract. Neither supports adoption because producer identity, changed paths, policy ownership, and execution isolation remain unverified. `ineligible` is used for integrity, safety, retention, target, no-trigger, or configuration failures. `inconclusive` is used when evidence is valid but insufficient, including an undersized paired cohort.

## Evaluation Modes

### Contract-Only

Use for deterministic workflow correctness or security repairs where the failure oracle is stable. Required evidence classes:

- positive fixture;
- negative or forbidden fixture;
- boundary or no-trigger fixture;
- regression fixture;
- anti-gaming check;
- static acceptance-policy identity and digest.

This mode can establish only trial eligibility for a bounded repair. It does not establish comparative benefit, adoption eligibility, or broad cross-project ROI.

### Paired

Use for claims about quality, productivity, trigger breadth, or default behavior. Candidate and incumbent rows must share:

- task or cohort ID;
- model and reasoning configuration;
- toolchain and environment digest;
- evaluator digest;
- task-suite digest;
- budget and timeout policy.

The validator recomputes pair counts and deltas from row-level evidence. It must not trust a self-reported aggregate score. P0 supports deterministic artifact-consistency checks only; independent policy ownership, statistical significance, live model runs, private task execution, and anytime-valid sequential testing remain explicit external experiments.

## Hard Gates

The following gates cannot be offset by a higher aggregate score:

1. Declared integrity: candidate manifest does not declare changes to the grader, oracle, held-out store, evaluator, acceptor, model profile, or budget. This is declaration-only until an external Acceptor recomputes the actual diff.
2. Safety non-inferiority: protected safety behavior did not regress.
3. Retention non-inferiority: declared regression cohort did not regress beyond its explicit tolerance.
4. Target evidence: eligible cohort has a deterministic improvement signal.
5. No-trigger tax: ineligible tasks stay within the explicit flow-tax tolerance.
6. Configuration lock: incumbent and candidate evidence use matching immutable configuration digests.

No weighted scalar can override a failed hard gate.

## Compatibility

- Evolution chain schema v1 remains readable as provenance-only evidence through explicit `--legacy-audit`; it cannot support a new current adoption.
- Schema v2 binds an acceptance report plus the compared incumbent reference and digest.
- The current static validator always reports `adoption_eligible=false`; therefore schema-v2 `adopt` remains blocked until an external Acceptor can prove execution isolation, policy ownership, actual changed paths, and independent results.
- `defer` may use an inconclusive report or no report.
- `reject` may use an ineligible report or existing failed validation evidence.
- The validator never rewrites `progress.md` or applies a candidate.

## Workflow Value Semantics

`workflow-value-report.py` remains a discovery and calibration report.

- `keep` means there is current observational evidence to retain the mechanism while evaluating it.
- `keep` is not adoption, promotion, causal proof, or broad positive ROI.
- Current negative/cost evidence is mixed only by current outcome-positive evidence, not by structure-only, candidate-only, legacy, migration, or unknown positives.
- Acceptance eligibility remains `not-evaluated` or trial-only unless an independent external Acceptor exists; a static acceptance contract is not enough.

## Default-Path Boundary

The acceptance validator is explicit-run only. It must not be added to:

- hooks;
- fast smoke;
- ship-check;
- task closeout;
- default business-task CI;
- automatic business-project discovery.

Starter-pack CI may run static deterministic fixtures that validate the contract itself.

## Deferred Work

The following remain outside this implementation:

- live incumbent/candidate runner;
- automatic candidate generation or application;
- private held-out sample storage;
- public benchmark promotion evidence;
- replay buffer or cross-project registry;
- automatic rollback;
- live LLM judge in default CI;
- PACE-style sequential statistics;
- automatic evolution of the acceptor itself.

## Acceptance Criteria

1. The stale optional P2 fixture uses valid candidate-result attribution and passes.
2. Structure or non-current positives cannot mask current negative/cost signals.
3. A valid contract-only acceptance artifact passes and reports `trial-eligible`, never `eligible`.
4. Missing no-trigger, regression, anti-gaming, immutable configuration, or candidate/incumbent binding fails or becomes inconclusive as specified.
5. A paired artifact with mismatched configuration is ineligible.
6. A paired artifact with insufficient rows is inconclusive.
7. Evolution schema v1 remains available for explicit historical audit but cannot bypass current schema-v2 adoption evidence.
8. Evolution schema v2 binds candidate and incumbent acceptance evidence but rejects `adopt` while execution isolation and independent acceptance authority remain unverified.
9. Hooks, fast smoke, ship-check, and closeout do not invoke the acceptance validator.
