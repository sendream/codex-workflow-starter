# Findings

## Active Task
- Active task id: `20260715-harness-evolution-acceptance`

## Confirmed Baseline
| id | finding | disposition |
|---|---|---|
| F1 | Existing evolution evidence binds candidate, result, phase, adoption, rollback target, and optional held-out metadata. | Preserve and extend; do not rebuild. |
| F2 | Existing chain proves provenance/integrity but not incumbent-versus-candidate superiority. | Add independent acceptance contract. |
| F3 | Held-out report is correctly metadata-only and explicitly reports `held_out_verified=false`. | Preserve; do not claim executed held-out evidence. |
| F4 | `workflow-value-report.py` can label one current outcome-positive signal as `keep`. | Retain observational use but state that acceptance is not evaluated. |
| F5 | Mixed-signal logic uses any positive signal, allowing structure/legacy positives to soften current negative or cost evidence. | Require current outcome-positive evidence for mixed classification. |
| F6 | Optional P2 behavior fixture lacks the candidate/result digests required by the current attribution contract. | Repair fixture before adding new behavior. |
| F7 | Evolution `adopt` previously required passing validation and pilot but no separately evaluated acceptance artifact. | Schema v2 now binds candidate/incumbent acceptance evidence; static evidence still fails closed for adoption. |

## Independent Pre-Review
- Evidence reviewer: acceptance must be read-only and emit `eligible / ineligible / inconclusive`, never `adopt`.
- Compatibility reviewer: schema v1 must remain provenance-only compatible; stricter adoption belongs to schema v2.
- Cost reviewer: do not add a profile, default suite, hook, ship-check, or closeout requirement.
- Security reviewer: candidate self-report is not independence; protect evaluator/oracle/acceptor surfaces and bind immutable configuration.

## Decisions
- Extend existing `evolution-experiment`; do not create a new HEVAL component or runtime.
- Support `contract-only` for deterministic repairs and `paired` for comparative claims.
- Recompute row-level paired counts; do not trust aggregate scores.
- Keep real task execution, private held-out storage, sequential statistics, and live LLM evaluation deferred.
- Human/policy authority chooses scope, risk acceptance, and rollout; it does not replace technical evidence.
- Artifact separation and digest binding do not prove OS-level isolation; explicit paired experiments must enforce acceptor/evaluator/oracle write isolation outside this static validator.

## Final Review Findings
| id | severity | finding | disposition |
|---|---|---|---|
| FR1 | S1 | Static JSON/digest bindings cannot prove acceptor identity or OS-level isolation; paired artifacts could be produced by the proposer. | accepted; replaced `eligible` with `paired-evidence-complete`, added `adoption_eligible=false`, and blocked schema-v2 adopt. |
| FR2 | S1 | `--legacy-audit` returned ordinary pass/adopt semantics. | accepted; output is now explicit `audit-only`, with `current_adoption_eligible=false`. |
| FR3 | S1 | Candidate-declared `changed_paths` cannot prove the real diff avoided protected surfaces. | accepted; report labels the check declaration-only and does not use it as adoption proof. |
| FR4 | S1 | Paired thresholds/task-suite declarations remain proposer-controlled. | accepted boundary; no static status can authorize adoption; independent policy/task-store execution remains deferred. |
| FR5 | S1 | Schema v2 did not bind the incumbent used by the acceptance report. | accepted; schema v2 now requires and reconciles incumbent ref/digest. |
| FR6 | S2 | Retention/no-trigger aggregate failure counts could hide one candidate loss behind one candidate win. | accepted; either cohort now fails on any candidate loss. |
| FR7 | S2 | Default workflow-value text omitted the observational/no-adoption boundary present in JSON. | accepted; text now prints not-evaluated, false authority, and observational-only boundary. |
| FR8 | S2 | Legacy audit text output still printed only `status: pass`, allowing text-only callers to miss audit-only/no-authority semantics. | accepted; text output now includes decision, acceptance status, current adoption eligibility, and decision authority; red-green regression added. |
| FR9 | S2 | Root progress evidence still said the final packet was not created after the packet-compliant reviewer ran. | accepted; packet, strict validator artifact, result, retention, and disposition are now recorded explicitly. |

## Evidence Notes
- Prior task archive is retained at `.agents/tasks/20260710-harness-modularization-p0-p2/`.
- Baseline worktree was clean at `9c8ba65`.
- Implementation commit `8be126b` was pushed to `origin/main` on 2026-07-15; post-submit closeout is recorded separately.
- Optional P2 behavior command exited 1 before this task because its fixture lacked current candidate/result digest binding; the fixture was repaired and the optional behavior suite passes.

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | landing evidence | reason / owner |
|---|---|---|---|---|---|---|---|---|
| harness evolution acceptance | none | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | Canonical workflow references and validators already own the durable mechanism; no separate project-knowledge promotion is needed. |
