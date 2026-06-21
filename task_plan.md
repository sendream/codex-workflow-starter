# Task Plan

## Active Task Snapshot
- Active task id: `20260621-requirement-reconciliation-oracle`
- Current task: add a lightweight requirement reconciliation and test-oracle independence guard so "tests pass" cannot hide a requirement mismatch.
- User request: implement the agreed optimization after multi-view research on PM / QA / acceptance roles, BDD / Example Mapping, and agent eval practices.
- Current phase: ready_to_submit.

## Workflow Routing
| item | value |
|---|---|
| Risk Tier | high |
| Impact Scope | cross-package |
| Repo Class | workflow-source-repo |
| Task path | complex-task path |
| Reason | Updates starter-pack templates, workflow references, code review guidance, traceability validator, smoke, and behavior evals. |

## Requirement Contract
| id | requirement | acceptance | evidence |
|---|---|---|---|
| R1 | Complex/high/release work should distinguish requirement correctness from test success. | `progress.md` exposes `Requirement Reconciliation`, and docs state mismatch / needs-human-check cannot be unconditional PASS. | smoke + diff |
| R2 | Test expected values should not be derived only from the implementation under test. | `task_plan.md` Verification Matrix records `test oracle / independence`; docs and review guidance describe acceptable oracle sources. | smoke + code_review diff |
| R3 | Existing `Requirement Contract`, `Behavior Scenarios`, `Verification Matrix`, and `Final Evidence Ledger` remain the single chain; no second ledger is introduced. | No new runner, memory, root state, scenario ledger, or separate test matrix added. | diff review |
| R4 | Deterministic validation should block explicit requirement mismatch with PASS evidence. | `validate-traceability.py --strict-trigger` rejects `Requirement Reconciliation` mismatch / needs-human-check conflicts with matching PASS ledger rows, rejects unlinked / unknown blocking reconciliation rows, and rejects unresolved `test oracle / independence` with PASS evidence. | behavior eval |
| R5 | Fast path and ordinary standard tasks should not gain mandatory product-role ceremony. | The root AGENTS route remains thin; requirement reconciliation lives in templates/details and is only checked when present or strict task uses the chain. | context-select smoke |

## Behavior Scenarios
| scenario_id | actor / context | given / state | when / action | then / observable outcome | case_class | acceptance_id | test layer | evidence method | status |
|---|---|---|---|---|---|---|---|---|---|
| S1 | main Codex | behavior task has tests passing but implementation drifts from requirement | closing task | workflow records requirement mismatch and does not allow unconditional PASS | negative | R1 | validator | behavior eval | pass |
| S2 | QA / coverage lens | expected output could be copied from implementation | planning verification | Verification Matrix records independent oracle source or needs-human-check / waiver | boundary | R2 | smoke / review | template assertion | pass |
| S3 | workflow maintainer | adding the guard | implementing docs/templates | no second ledger, runner, memory, or root state is created | boundary | R3 | diff review | diff | pass |
| S4 | traceability validator | progress has `Requirement Reconciliation` mismatch / needs-human-check, unlinked or unknown blocking reconciliation, or unresolved oracle with PASS ledger | strict validation runs | validator fails with a reconciliation / oracle conflict | negative | R4 | behavior eval | manifest | pass |
| S5 | fast path task | root AGENTS remains thin | context-select runs on fast/doc-only prompts | workflow-details is not pulled into must-read and budget stays within limit | regression | R5 | smoke | manifest | pass |

## Verification Matrix
| acceptance / risk | scenario_id | case_class | evidence method | required checks | test oracle / independence | blocking | evidence |
|---|---|---|---|---|---|---|---|
| R1 | S1 | negative | smoke / diff | progress template and workflow-details define requirement reconciliation | requirement-contract | block | `.agent-state/runs/20260621-requirement-reconciliation-round3-smoke/manifest.json` |
| R2 | S2 | boundary | smoke / diff | task plan template has `test oracle / independence`; code review checks oracle independence | requirement-contract / independent-fixture | block | `.agent-state/runs/20260621-requirement-reconciliation-round3-smoke/manifest.json` |
| R3 | S3 | boundary | diff review | no new second state source, runner, memory, or ledger | negative-constraints | block | `.agent-state/runs/20260621-requirement-reconciliation-round3-final5-diff-check/manifest.json` |
| R4 | S4 | negative | behavior eval | mismatch + PASS, needs-human-check + PASS, unlinked / unknown / partially unknown blocking reconciliation, acceptance-first matching, and unresolved oracle + PASS fixtures are covered | independent-fixture | block | `.agent-state/runs/20260621-requirement-reconciliation-round3-evals/manifest.json` |
| R5 | S5 | regression | py_compile / smoke / eval / source self-check / diff check | changed scripts compile; eval, smoke, starter-pack contract and root traceability pass; fast path budget preserved | existing-workflow-invariants | block | `.agent-state/runs/20260621-requirement-reconciliation-round3-pycompile/manifest.json`; `.agent-state/runs/20260621-requirement-reconciliation-round3-smoke/manifest.json`; `.agent-state/runs/20260621-requirement-reconciliation-round3-evals/manifest.json`; `.agent-state/runs/20260621-requirement-reconciliation-round3-self-check-pass/manifest.json`; `.agent-state/runs/20260621-requirement-reconciliation-round3-final5-root-traceability/manifest.json`; `.agent-state/runs/20260621-requirement-reconciliation-round3-final5-diff-check/manifest.json` |

## Scope
- In scope:
  - `starter-pack/project/.agents/templates/task_plan.md`
  - `starter-pack/project/.agents/templates/progress.md`
  - `starter-pack/project/.agents/references/workflow-details.md`
  - `starter-pack/project/.agents/references/validator-map.md`
  - `starter-pack/project/code_review.md`
  - `starter-pack/project/.agents/scripts/validate-traceability.py`
  - `starter-pack/project/.agents/scripts/run-workflow-evals.sh`
  - `starter-pack/project/.agents/scripts/verify-workflow-smoke.sh`
  - `starter-pack/scripts/verify-starter-pack-contract.sh`
  - `starter-pack/project/.agents/evals/behavior/run_behavior_evals.py`
  - `starter-pack/project/.agents/evals/case-51-test-evidence-diversity.md`
  - `starter-pack/project/.agents/evals/case-56-requirement-reconciliation.md`
  - `starter-pack/README.md`
  - `codex_multi_project_final_total_v5.md`
  - root three files
- Out of scope:
  - business project sync
  - default Cucumber / Gherkin / Pact setup
  - new role pipeline, runner, memory, or second state source
  - mandatory full PM / QA / Acceptance process for fast path

## Negative Constraints
- Do not make tests the source of truth for product intent.
- Do not add a second `Scenario Evidence Ledger`, test matrix, root workflow JSON, or memory runtime.
- Do not force all roles to participate in every task.
- Do not expand project `AGENTS.md` beyond thin-root budget.

## Execution Table
| slice_id | slice_type | files | action | acceptance | verify | done |
|---|---|---|---|---|---|---|
| E1 | templates | task_plan / progress | add oracle independence and Requirement Reconciliation | R1-R2 | smoke | done |
| E2 | docs/review | workflow-details / validator-map / code_review | document requirement reconciliation and test oracle checks | R1-R3 | smoke | done |
| E3 | validator | validate-traceability.py | reject explicit mismatch / needs-human-check with PASS ledger, unlinked blocking rows, and unresolved oracle PASS rows | R4 | py_compile + eval | done |
| E4 | eval/smoke | behavior runner / case docs / smoke | add negative fixtures and structural assertions | R4-R5 | eval + smoke | done |
| E5 | root state | root three files | switch active task and preserve evidence paths | handoff | diff check | done |

## Risks
- The validator only catches explicit mismatch / needs-human-check conflicts; it cannot automatically judge product semantics.
- Requirement Reconciliation is useful for complex/high/release behavior work, but should stay optional/omitted for fast path and ordinary standard tasks.
