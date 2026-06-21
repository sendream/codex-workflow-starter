# Findings

## Active Task
- Active task id: `20260621-requirement-reconciliation-oracle`
- Status: ready_to_submit

## Context
- Source: user asked whether PM / QA / Developer / Acceptance roles should participate end-to-end, and whether tests can pass while drifting from requirements.
- Research basis: multi-view review plus official / practice sources around Codex planning, agent eval trajectory, BDD / Example Mapping, acceptance criteria, traceability, and contract testing.
- Boundary: workflow source repo only; no business project sync in this task.

## Findings Disposition
| id | finding | severity | disposition | evidence |
|---|---|---|---|---|
| F1 | Tests can pass while encoding a wrong interpretation of the requirement. | S1 | accepted / add Requirement Reconciliation guard | research + behavior eval |
| F2 | Test expected values need an explicit oracle source to avoid implementation-shadow tests. | S1 | accepted / add `test oracle / independence` guidance | task_plan template + code_review |
| F3 | A new scenario ledger or role pipeline would duplicate current Requirement Contract / Final Evidence Ledger and add process tax. | S2 | accepted / reuse existing templates and validators | diff review |
| F4 | Root AGENTS route additions can break fast-path context budget. | S2 | accepted / keep reconciliation details in workflow-details and templates, not root route | smoke failure and fix |
| F5 | New eval case files must keep standard headings or workflow eval fails. | S3 | accepted / fixed case-56 format | workflow eval |
| F6 | Blocking `Requirement Reconciliation` rows without acceptance/scenario links can bypass the mismatch-with-PASS guard. | S1 | accepted / strict validator now fails unlinked blocking rows | multi-agent post-review + behavior eval |
| F7 | Reconciliation scenario fallback could over-match unrelated PASS rows in the same scenario. | S2 | accepted / acceptance id now takes priority; scenario is fallback only | multi-agent post-review + validator diff |
| F8 | `needs-human-check` and unresolved test oracle cases need direct behavior fixtures. | S2 | accepted / added deterministic negative fixtures | behavior eval |
| F9 | README and total design doc lagged the new oracle/reconciliation guard. | S2 | accepted / add high-level canonical pointer without embedding templates | docs diff |
| F10 | Blocking reconciliation rows with non-empty but unknown acceptance / scenario ids could bypass the PASS-conflict guard. | S2 | accepted / strict validator now requires links to known current-task acceptance or scenario ids | multi-agent post-review + behavior eval |
| F11 | Case 56 existed but was not registered in the workflow eval required-case list. | S2 | accepted / add case-56 to required cases and smoke assertion | multi-agent post-review + workflow eval |
| F12 | `git-slice-ledger` was referenced as if it were an active state source but is not a defined canonical source. | S2 | accepted / remove undefined source and assert absence in smoke | multi-agent post-review + smoke |
| F13 | Requirement Contract and Behavior Scenario trigger wording drifted in cold-start docs. | S2 | accepted / align README and total doc with canonical templates and trigger scope | multi-agent post-review + docs diff |
| F14 | Partially unknown reconciliation links such as `A404 + S1` could still pass strict validation if one linked id existed. | S2 | accepted / every declared acceptance and scenario id in blocking reconciliation rows must resolve to current task chain | final multi-agent post-review + behavior eval |
| F15 | Source repo contract self-check still expected four Requirement Contract fields after docs moved to five fields. | S2 | accepted / update starter-pack contract assertion and run source self-check | final multi-agent post-review + self-check |

## Decisions
| decision_id | decision | reason |
|---|---|---|
| D1 | Add `Requirement Reconciliation` to `progress.md`, not a new ledger file. | Keeps Final Evidence Ledger as the only final acceptance evidence surface. |
| D2 | Add `test oracle / independence` to Verification Matrix. | Makes expected-result provenance visible before tests are treated as evidence. |
| D3 | Extend `validate-traceability.py` only for explicit mismatch / needs-human-check conflicts with PASS. | Prevents the dangerous over-claim without requiring semantic LLM judging or extra forms for fast path. |
| D4 | Keep root `AGENTS.md` unchanged after testing showed budget pressure. | Thin-root is a higher-priority invariant; detailed rules belong in references/templates. |
| D5 | Harden validator semantics instead of downgrading checks after eval fixture failures. | Old high-risk fixtures were upgraded to include test oracle sources; the rule remains strict for closeout. |
| D6 | Treat pre-existing dirty files as out-of-scope boundary in current handoff. | Prevents the active task from implying all dirty worktree changes were validated by this repair. |
| D7 | Treat unknown reconciliation links as invalid in strict mode. | A non-empty id is not enough evidence; the link must exist in the current task chain. |
| D8 | Remove undefined `git-slice-ledger` instead of documenting it. | The current workflow should keep three files plus evidence ledger as canonical surfaces rather than introduce another state-source label. |
| D9 | Reject partial unknown reconciliation links, not only fully unknown link sets. | Mixed known/unknown links are still ambiguous evidence routing and can hide a typo in acceptance or scenario ids. |
| D10 | Add source self-check to this task's final evidence. | Cold-start docs and starter-pack contract assertions must move together or the source repo self-check becomes stale. |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| `workflow-details.md` | promote | updates | updated | F1-F3 | high | behavior/evidence contract changes | Defines requirement reconciliation and oracle independence boundaries. |
| `task_plan.md` template | promote | updates | updated | F2 | high | verification matrix changes | Records test oracle independence. |
| `progress.md` template | promote | updates | updated | F1 | high | acceptance closeout changes | Adds Requirement Reconciliation. |
| `validate-traceability.py` | promote | updates | updated | F1,F6-F8,F10,F14 | high | traceability validator changes | Blocks explicit mismatch / needs-human-check with PASS ledger, unlinked / unknown / partially unknown blocking reconciliation rows, and unresolved oracle PASS rows. |
| `run_behavior_evals.py` / case 56 | promote | updates | updated | F1-F8,F10,F14 | high | behavior eval changes | Adds deterministic regression coverage for mismatch, needs-human-check, unlinked / unknown / partially unknown reconciliation, acceptance-first matching, and unresolved oracle cases. |
| `starter-pack/README.md` / `codex_multi_project_final_total_v5.md` | promote | updates | updated | F9 | medium | cold-start docs changes | Adds high-level pointers without embedding canonical templates. |
| `run-workflow-evals.sh` / smoke | promote | updates | updated | F11,F12 | high | eval registry or state-source boundary changes | Registers case-56 and prevents undefined `git-slice-ledger` references from returning. |
| `verify-starter-pack-contract.sh` | promote | updates | updated | F15 | high | starter docs contract changes | Keeps source repo self-check aligned with five-field Requirement Contract wording. |

## Real Task Feedback Loop
| signal | decision | target | attribution_type | source evidence | expected behavior | observed behavior | task_epoch | mechanism_id | introduced_at | applies_from | source_baseline | eval guard | candidate artifact | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| validator false-negative | already-covered | behavior eval | validator-gap | user scenario + research synthesis | tests passing cannot override explicit requirement mismatch | previous workflow had evidence linkage but no explicit reconciliation conflict check | current | requirement-reconciliation-oracle | 2026-06-21 | future complex/high/release behavior tasks | current workflow source task | already-covered:case-56-requirement-reconciliation | not-needed | fixed through template + validator + eval |

## Reboot Facts
- Current active task is `20260621-requirement-reconciliation-oracle`.
- Main repair: add a lightweight requirement reconciliation and test-oracle independence guard.
- Validation passed via py_compile, behavior eval, workflow smoke, source self-check, root traceability, and diff check, captured under `.agent-state/runs/20260621-requirement-reconciliation-round3-*`.
- Post-review repairs accepted and closed: unlinked, unknown, or partially unknown blocking reconciliation rows fail; acceptance matching no longer broadens through scenario fallback when acceptance is present; `needs-human-check` and unresolved test oracle PASS cases have behavior fixtures; case-56 is registered; undefined `git-slice-ledger` references were removed from starter docs; source contract self-check now expects five Requirement Contract fields.
