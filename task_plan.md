# Task Plan

## Active Task Snapshot
- Active task id: `20260715-harness-evolution-acceptance`
- Current task: add an independent acceptance contract to the existing workflow-evolution evidence chain.
- User request: implement the approved repair using the established evidence-first, test-first, independent-review process without repeating already completed work.
- Current phase: ready to submit after implementation, independent review repairs, and full verification.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes evolution evidence, value semantics, validators, evals, templates, and workflow references. |

## Requirement Contract
| id | requirement | acceptance |
|---|---|---|
| R1 | Preserve existing component, epoch, candidate-result, held-out metadata, and evolution-chain behavior. | No replacement subsystem; schema v1 remains available for explicit historical audit. |
| R2 | Stop observational value signals from being mistaken for causal adoption evidence. | Value report labels acceptance as not evaluated; non-current/structure positives cannot mask current cost or negatives. |
| R3 | Add a read-only independent acceptance contract. | Validator separates artifact validity from technical eligibility and never emits `adopt`. |
| R4 | Prevent static acceptance artifacts from authorizing adoption. | Schema v2 binds candidate and incumbent evidence, but adopt fails while independent execution isolation is unverified. |
| R5 | Keep the mechanism explicit and low-tax. | No hooks, fast smoke, ship-check, closeout, default business CI, runner, or state-source integration. |

## Negative Constraints
- No HEVAL runtime/profile/component, automatic evolver, candidate runner, default live eval, private sample store, replay buffer, or root state JSON.
- No automatic adopt, rollback, workflow edit, tool invocation, reviewer startup, deploy, push, or business-project write.
- No weighted scalar that can offset integrity, safety, retention, no-trigger, or configuration failures.
- No branch, worktree, dependency, global Codex Home change, or full-profile behavior change.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | negative / boundary | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|---|
| not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed | not-needed |

## Execution Slices
| slice | deliverable | pre-review | post-review | status |
|---|---|---|---|---|
| S1 | optional P2 fixture repair + value attribution hardening | complete | complete | complete |
| S2 | acceptance contract validator + deterministic fixtures | complete | complete | complete |
| S3 | schema-v2 chain integration + docs/default-path proof | complete | complete | complete |
| S4 | full verification + multi-view final review | not-needed | complete | complete |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| R1 | not-needed | compatibility | command + source inspection | schema-v1 audit-only compatibility and existing P2 fixtures | deterministic focused fixtures | yes | `starter-pack/project/.agents/evals/behavior/run_harness_modularization_evals.py` |
| R2 | not-needed | regression | positive / negative / boundary fixtures | current mixed signals; observational text boundary; stale optional fixture | report JSON/text assertions | yes | `starter-pack/project/.agents/evals/behavior/run_harness_modularization_evals.py` |
| R3 | not-needed | contract | adversarial fixtures | digest binding, declared protected surfaces, no aggregate trust, explicit unverified independence | validator recomputation plus independent read-only review | yes | `starter-pack/project/.agents/evals/case-63-harness-evolution-acceptance.md` |
| R4 | not-needed | permission-deny | v1/v2 chain fixtures | audit-only legacy path; incumbent binding; static paired adopt denial | digest/field reconciliation and fail-closed adoption test | yes | `starter-pack/project/.agents/evals/behavior/run_harness_modularization_evals.py` |
| R5 | not-needed | boundary | source inspection + smoke | hooks/fast/ship/closeout unchanged | deterministic forbidden-reference checks | yes | `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh` |
