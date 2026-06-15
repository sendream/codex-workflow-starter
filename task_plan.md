# Task Plan

## Active Task Snapshot
- Active task id: `20260615-p1-closeout-ci-parser-docs`
- Current task: close the remaining P1 follow-up items from the tooling-router audit review.
- User request: implement the agreed fixes using the previous quality rules.
- Current phase: completed.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Changes affect CI contract, starter-pack onboarding documentation, parser migration governance, and root handoff files. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Add low-tax macOS / Windows CI coverage without running heavyweight browser or business-project tests. | Workflow includes a lightweight cross-platform job for `macos-14` and `windows-2022` that runs syntax, hook rendering, and starter-pack apply checks. | workflow contract + file review |
| R2 | Document starter-pack rollback usage. | README shows `--rollback <backup-manifest.json>`, explains changed-after-apply skip behavior, `--force`, and explicit `--global-dir` requirement. | workflow contract |
| R3 | Record parser migration follow-up without broad refactor. | A source-repo checklist lists remaining candidates, migration order, strictness guidance, and explicitly says it is not a gate or runtime state. | workflow contract |
| R4 | Preserve current workflow boundaries. | No business project changes, no full parser migration, no new runtime, no second state source. | diff review |

## Scope
- In scope:
  - `.github/workflows/workflow-contract.yml`
  - `starter-pack/README.md`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - `docs/parser-migration-follow-up.md`
  - root `task_plan.md`, `findings.md`, `progress.md`
- Out of scope:
  - full validator parser migration
  - live CI run confirmation through GitHub APIs
  - enterprise runtime / runner / external eval service
  - business project synchronization

## Negative Constraints
- Do not turn cross-platform CI into heavyweight full smoke.
- Do not claim GitHub Actions cloud success unless an actual run is observed.
- Do not make the parser follow-up checklist a delivery gate.
- Do not modify business projects or global Codex Home.

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | CI workflow | workflow is pushed or PR is opened | GitHub Actions runs | Ubuntu runs full contract/smoke/evals; macOS/Windows run lightweight syntax/render/apply checks | positive | R1 | workflow contract | grep + file review | pass |
| S2 | starter-pack user | apply writes a backup manifest | user needs to revert starter-pack overlay | README shows rollback command and safety notes | positive | R2 | workflow contract | grep | pass |
| S3 | workflow maintainer | remaining validators still have local table splitters | maintainer plans next parser migration | follow-up doc gives ordered candidates and says it is not a gate | boundary | R3 | workflow contract | grep | pass |
| S4 | workflow source repo | P1 closeout changes are complete | run validation | no business project writes, no runtime scope creep, no broad parser migration | boundary | R4 | validation | diff review | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | blocking | evidence |
|---|---|---|---|---|---|---|
| R1 | S1 | positive | workflow contract | `macos-14`, `windows-2022`, and cross-platform lightweight label are present | block | pass |
| R2 | S2 | positive | workflow contract | README contains rollback usage with backup manifest | block | pass |
| R3 | S3 | boundary | workflow contract | parser follow-up doc exists, is non-gate, and lists high-risk candidates | block | pass |
| R4 | S4 | boundary | validation | smoke/eval/contract/full profile/diff check pass | block | pass |

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | evidence | done |
|---|---|---|---|---|---|---|---|
| E1 | test-first | `verify-starter-pack-contract.sh` | added failing assertions for CI matrix, rollback docs, parser follow-up | R1/R2/R3 | RED contract | pass | yes |
| E2 | CI closeout | workflow file | added macOS/Windows lightweight job | R1 | contract | pass | yes |
| E3 | docs closeout | README + parser follow-up doc | documented rollback and parser migration plan | R2/R3 | contract | pass | yes |
| E4 | handoff | root three files | updated current task state | R4 | file review | pass | yes |
| E5 | final validation | scripts and full profile | run required checks | R4 | command results | pass | yes |

## Risks
- GitHub Actions cloud run cannot be confirmed locally without GitHub run access; push/PR should validate the new matrix.
- Windows GitHub runner behavior is only covered by lightweight syntax/render/apply checks, intentionally not full browser or shell-heavy regression.
