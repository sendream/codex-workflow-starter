# Findings

## Active Task
- Active task id: `20260609-test-evidence-diversity-hardening`

## External Research Findings
| finding | source | decision |
|---|---|---|
| BDD value comes from concrete examples and shared understanding, not mandatory Cucumber files. | Cucumber BDD / Example Mapping / Gherkin docs; subagent BDD review. | Accepted; keep Markdown Behavior / Example tables, no default `.feature`. |
| A single happy path test can overfit implementation and miss boundary/negative behavior. | Google Testing Blog, Google SWE Book, Fowler, subagent TDD review. | Accepted; add `case_class` and anti-overfit review checks. |
| Coverage score alone does not prove test quality. | Google coverage best practices, Fowler coverage, Microsoft testing concepts. | Accepted; do not use coverage as sufficient evidence. |
| Parameterized/property/contract/mutation testing are useful but should be risk-based. | pytest/JUnit/Hypothesis/fast-check/Pact/PIT/Stryker docs. | Accepted; document as optional risk-class evidence, not default gates. |

## Decisions
| decision | result | reason |
|---|---|---|
| Add `case_class / case_type` to existing tables | accepted | avoids second test matrix while making risk coverage explicit |
| Add `Test-first decision` | accepted | clarifies when TDD/characterization/pre-fix reproduction is expected without forcing TDD globally |
| Extend `validate-traceability.py` | accepted | structural validator can catch happy-path-only and missing must-verify oracle without judging business semantics |
| Add `case-51-test-evidence-diversity.md` | accepted | makes this behavior part of deterministic workflow evals |
| Make mutation/property testing default gate | rejected | high cost and project-specific tooling; keep optional for core/rule-dense modules |

## Knowledge Promotion
| target | decision | relation | action | source | trust level | refresh when | reason / owner |
|---|---|---|---|---|---|---|---|
| Test evidence diversity workflow | promote | new | updated | official docs + subagent research + multi-agent review | high | test strategy rules change | prevents AI-generated tests from overfitting one happy path; details in task_plan/progress |
| Global TDD mandate | none | not-needed | rejected | external research | high | if project explicitly asks TDD-only | risk-scaled evidence is better for mixed business projects |

## Review Findings Disposition
| finding | severity | disposition | action |
|---|---|---|---|
| Validator counted planned/example risk classes instead of Final Evidence Ledger coverage | S1 | accepted | `validate-traceability.py` now bases positive-plus-risk on PASS/MANUAL/WAIVED ledger rows |
| Optional Example Table risk case could bypass happy-path-only guard | S1 | accepted | optional examples no longer count as risk evidence; added regression fixture |
| `case_class` mixed risk class and coverage strategy values | S2 | accepted | `Test Evidence Gate` uses `coverage_type`; `case_class` remains risk-class enum |
| `covered_by verification_id` source unclear | S2 | accepted | wording changed to `covered_by acceptance/risk id`; validator keeps backward compatibility |
| Root task state said executing after completion | S1 | accepted | Reboot Facts updated to completed |
| Current worktree contains archived prior task plus current task | S1 | accepted | progress records pending commit bundle and links archived task evidence |
| `/tmp` logs were the only evidence path | S1 | accepted | copied validation logs into `.agent-state/runs/20260609-test-evidence-diversity-hardening/` with manifest |

## Reboot Facts
- Current active task: `20260609-test-evidence-diversity-hardening`.
- Current phase: completed.
- Goal: harden workflow test design against happy-path-only overfitting without adding a second test matrix or global TDD mandate.
- Scope: starter-pack templates, skills, validator, eval, smoke, root three files.
- Prohibited: business repo edits, default Cucumber/Gherkin, default mutation/property/contract gate, second evidence ledger.
- Validation: completed; durable local evidence manifest is `.agent-state/runs/20260609-test-evidence-diversity-hardening/manifest.json`.
